"""이 맥의 git 읽기 — 작업 트리 목록 · 기본 브랜치 · 작업 트리가 「가진」 change · 미커밋 · 안 올린 커밋.

모든 git 호출은 읽기만 한다. `GIT_OPTIONAL_LOCKS=0` 으로 `git status` 가 다른 일꾼의 색인(index)을 잠그거나 고쳐 쓰지 않게 한다.
"""
import os
import re
import subprocess

from . import config

CHANGES = "openspec/changes"
ARCHIVE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-(.+)$")
PROMPTS_FILE, PROMPT_RUN_FILE = "prompts.json", "prompt-run.json"        # (v1.39) 모델을 부르는 차례와 프롬프트의 자리 · 실제로 부른 기록 한 벌(prompts.py)
DOC_FILES = ("proposal.md", "design.md", "tasks.md", "record.md", ".openspec.yaml", "deploy.json", PROMPTS_FILE, PROMPT_RUN_FILE)   # (v1.6 deploy.json)
# (v1.8) research/ — tech-spike 보고서 research/<YYYYMMDD>-<이름>.md 와 근거 research/<YYYYMMDD>-<이름>/*.md(두 단까지 · .md 만)
RESEARCH_DIR = "research"
RESEARCH_MAX = 60
_RESEARCH_REL = re.compile(r"^research/([^/]+\.md|[^/]+/[^/]+\.md)$")


def research_rel(path):
    """change 폴더 안 상대 경로 → research/ 아래 상대 경로(보고서 · 근거) 또는 None."""
    m = _RESEARCH_REL.match(path or "")
    return m.group(1) if m else None


class GitError(Exception):
    pass


def git(args, cwd, timeout=None, check=True):
    env = dict(os.environ)
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env["GIT_TERMINAL_PROMPT"] = "0"
    env.pop("GIT_DIR", None)
    env.pop("GIT_WORK_TREE", None)
    try:
        p = subprocess.run(
            ["git", "-c", "core.quotepath=off"] + list(args), cwd=cwd, env=env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout or config.GIT_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        raise GitError("git %s: 시간 초과" % args[0])
    except OSError as e:
        raise GitError("git %s: %s" % (args[0], e))
    if check and p.returncode != 0:
        raise GitError("git %s (%s): %s" % (" ".join(args[:3]), cwd, p.stderr.decode("utf-8", "replace").strip()[:300]))
    return p.stdout.decode("utf-8", "replace")


def list_worktrees(repo_path):
    out = git(["worktree", "list", "--porcelain"], repo_path)
    wts, cur = [], None
    for line in out.splitlines():
        if line.startswith("worktree "):
            cur = {"path": os.path.normpath(line[9:]), "head": None, "branch": None, "bare": False, "prunable": False, "detached": False}
            wts.append(cur)
        elif cur is None:
            continue
        elif line.startswith("HEAD "):
            cur["head"] = line[5:]
        elif line.startswith("branch "):
            b = line[7:]
            cur["branch"] = b[len("refs/heads/"):] if b.startswith("refs/heads/") else b
        elif line == "bare":
            cur["bare"] = True
        elif line == "detached":
            cur["detached"] = True
        elif line.startswith("prunable"):
            cur["prunable"] = True
    return [w for w in wts if not w["bare"] and not w["prunable"] and os.path.isdir(w["path"])]


def base_ref(repo_path, has_remote):
    """기본 브랜치(원격 있으면 origin/HEAD → origin/main → origin/master, 없으면 main → master) → (ref, sha)."""
    refs = ["refs/remotes/origin/HEAD", "refs/remotes/origin/main", "refs/remotes/origin/master"] if has_remote else []
    refs += ["refs/heads/main", "refs/heads/master"]
    out = git(["for-each-ref", "--format=%(refname) %(objectname) %(symref)"] + refs, repo_path)
    found = {}
    for line in out.splitlines():
        parts = line.split(" ")
        if len(parts) >= 2:
            found[parts[0]] = (parts[1], parts[2] if len(parts) > 2 else "")
    for r in refs:
        if r in found:
            sha, symref = found[r]
            name = symref or r
            short = name.replace("refs/remotes/", "").replace("refs/heads/", "")
            return short, sha
    return None, None


def _gitdir(wt_path):
    dotgit = os.path.join(wt_path, ".git")
    if os.path.isdir(dotgit):
        return dotgit
    try:
        with open(dotgit, encoding="utf-8") as f:
            line = f.read().strip()
        if line.startswith("gitdir:"):
            g = line[7:].strip()
            return g if os.path.isabs(g) else os.path.normpath(os.path.join(wt_path, g))
    except OSError:
        pass
    return None


def _stat_sig(path):
    try:
        st = os.stat(path)
        return [st.st_mtime_ns, st.st_size]
    except OSError:
        return None


def worktree_signature(wt, base_sha):
    """바뀌었는지 값싸게 알아보는 지문: HEAD · 기본 브랜치 · 색인 mtime · change 폴더 파일들의 mtime/크기."""
    root = os.path.join(wt["path"], CHANGES)
    files = []
    if os.path.isdir(root):
        for dirpath, dirnames, filenames in os.walk(root):
            rel = os.path.relpath(dirpath, root)
            if rel == "archive":
                dirnames[:] = []          # archive 아래는 폴더 자체 mtime 만(새 항목 = archive 로 옮김)
            dirnames.sort()
            st = _stat_sig(dirpath)
            files.append([rel, st])
            for fn in sorted(filenames):
                files.append([os.path.join(rel, fn), _stat_sig(os.path.join(dirpath, fn))])
    gd = _gitdir(wt["path"])
    idx = _stat_sig(os.path.join(gd, "index")) if gd else None
    return {"head": wt["head"], "base": base_sha, "index": idx, "files": files, "merging": merge_head(wt)}


def merge_head(wt):
    """합치는 중(아직 커밋하지 않은 merge)이면 들어오는 커밋, 아니면 None."""
    gd = _gitdir(wt["path"])
    return ((read_text(os.path.join(gd, "MERGE_HEAD")) or "").split() or [None])[0] if gd else None


def _parse_status_z(out):
    """`git status --porcelain -z` → 경로 목록(이름 바뀜은 새 경로)."""
    paths, toks, i = [], out.split("\0"), 0
    while i < len(toks):
        t = toks[i]
        i += 1
        if len(t) < 4:
            continue
        xy, path = t[:2], t[3:]
        paths.append(path)
        if xy[0] in "RC":
            i += 1  # 원래 경로 건너뜀
    return paths


def _change_of(path):
    """openspec/changes/<이름>/… → ("active", 이름) · …/archive/<날짜>-<이름>/… → ("archive", 날짜-이름)."""
    if not path.startswith(CHANGES + "/"):
        return None
    parts = path[len(CHANGES) + 1:].split("/")
    if len(parts) < 2 or not parts[0]:
        return None  # changes/ 바로 아래 파일
    if parts[0] == "archive":
        if len(parts) < 3 or not ARCHIVE_RE.match(parts[1]):
            return None
        return ("archive", parts[1])
    return ("active", parts[0])


def scan_ownership(wt, base):
    """이 작업 트리가 가진 change: 미커밋 파일이 그 폴더에 있거나 `<base>...HEAD` 차이에 그 폴더가 있음."""
    st = git(["status", "--porcelain=v1", "-z", "-uall", "--", CHANGES], wt["path"])
    dirty = {}
    for p in _parse_status_z(st):
        c = _change_of(p)
        if c:
            dirty[c[0] + ":" + c[1]] = dirty.get(c[0] + ":" + c[1], 0) + 1
    committed = set()
    if base and wt["head"]:
        out = git(["diff", "--name-only", "-z", "%s...HEAD" % base, "--", CHANGES], wt["path"], check=False)
        for p in out.split("\0"):
            c = _change_of(p)
            if c:
                committed.add(c[0] + ":" + c[1])
    incoming = merge_head(wt)
    if incoming:   # 합치는 중이면 들어온 쪽의 change 도 미커밋으로 보인다 — 이 가지가 만든 것이 아니면 뺀다(끝난 change 가 「구현 중」으로 되살아나지 않게)
        dirs = {k: CHANGES + ("/archive/" if k.startswith("archive:") else "/") + k.split(":", 1)[1] for k in dirty if k not in committed}
        there = set(git(["ls-tree", "-d", "--name-only", "-z", incoming, "--"] + sorted(dirs.values()), wt["path"], check=False).split("\0")) if dirs else set()
        for k, d in dirs.items():
            if d in there:
                del dirty[k]
    # 이미 기본 가지의 보관 폴더에 있는 change 는 끝난 것이다. 다른 가지가 그 문서에 덧쓰기만 해도 이 가지의 change 로 보여,
    # 「종료」가 되살아나고 그 카드의 Accept 가 이 가지를 병합하려 했다(2026-12-30). 제 이름의 가지(feat/<이름>)만 그대로 둔다.
    mine = (wt.get("branch") or "").rsplit("/", 1)[-1]
    arch = sorted(CHANGES + "/archive/" + k.split(":", 1)[1] for k in set(dirty) | committed
                  if k.startswith("archive:") and ARCHIVE_RE.match(k.split(":", 1)[1]).group(2) != mine)
    ended = set(git(["ls-tree", "-d", "--name-only", "-z", base, "--"] + arch, wt["path"], check=False).split("\0")) if base and arch else set()
    owned = {}
    for k in set(dirty) | committed:
        kind, name = k.split(":", 1)
        if kind == "archive" and CHANGES + "/archive/" + name in ended:
            continue
        rel = CHANGES + "/" + name if kind == "active" else CHANGES + "/archive/" + name
        if not os.path.isdir(os.path.join(wt["path"], rel)):
            continue  # 지워졌거나 옮겨진 폴더
        owned[k] = {"kind": kind, "dir": rel, "dirty": dirty.get(k, 0)}
    return owned


def worktree_details(wt, has_remote, base):
    """change 를 가진 작업 트리만: 전체 미커밋 수 · 안 올린 커밋 수 · (v1.5 구현 흔적) 기본 브랜치보다 앞서고 openspec/ 밖을
    바꾼 커밋 수 · openspec/ 밖의 미커밋 항목 수. (proposal · spec 만 커밋한 change 는 아직 구현 전으로 본다.)"""
    st = git(["status", "--porcelain=v1", "-z"], wt["path"])
    paths = _parse_status_z(st)
    dirty_all = len(paths)
    work_dirty = sum(1 for p in paths if not (p == "openspec" or p.startswith("openspec/")))
    ahead = commits = None
    if wt["head"]:
        if has_remote:
            out = git(["rev-list", "--count", "HEAD", "--not", "--remotes"], wt["path"], check=False)
        elif base:
            out = git(["rev-list", "--count", "%s..HEAD" % base], wt["path"], check=False)
        else:
            out = ""
        ahead = int(out.strip()) if out.strip().isdigit() else None
        if base:
            out = git(["rev-list", "--count", "%s..HEAD" % base, "--", ".", ":(exclude)openspec"], wt["path"], check=False)
            commits = int(out.strip()) if out.strip().isdigit() else None
        else:
            commits = 0
    return {"dirtyAll": dirty_all, "ahead": ahead, "commits": commits, "workDirty": work_dirty}


def last_own_commit(wt, base):
    """(v1.27) 기본 브랜치에는 없는 이 작업 트리의 마지막 커밋(병합 커밋 빼고) → {"at","subject"} 또는 None(제 커밋이 아직 없음)."""
    if not wt["head"] or not base:
        return None
    out = git(["log", "-1", "--no-merges", "--format=%cI%x09%s", "%s..HEAD" % base], wt["path"], check=False).strip()
    at, _, subj = out.partition("\t")
    return {"at": at, "subject": subj} if at and subj else None


def last_commit_time(wt_path, rel_dir):
    out = git(["log", "-1", "--format=%cI", "HEAD", "--", rel_dir], wt_path, check=False).strip()
    return out or None


def read_text(path, limit=2_000_000):
    try:
        with open(path, "rb") as f:
            data = f.read(limit)
        return data.decode("utf-8", "replace").replace("\r\n", "\n")
    except OSError:
        return None


RUN_BYTES = 20_000_000      # (v1.39) 실제로 부른 기록 — 크면 싣기 전에 본문을 빼므로 넉넉히 읽는다


def read_change_dir(abs_dir):
    """작업 트리의 change 폴더를 파일 그대로 읽는다(미커밋 포함)."""
    docs = {"specs": {}}
    mtime = 0.0
    for fn in DOC_FILES:
        p = os.path.join(abs_dir, fn)
        docs[fn] = (read_text(p, RUN_BYTES) if fn == PROMPT_RUN_FILE else read_text(p)) if os.path.isfile(p) else None
    for dirpath, dirnames, filenames in os.walk(abs_dir):
        for fn in filenames:
            try:
                mtime = max(mtime, os.stat(os.path.join(dirpath, fn)).st_mtime)
            except OSError:
                pass
    # (v1.5) 문서마다 마지막으로 고친 때 — 거절 뒤 「고침」 표시(spec 은 specs/*/spec.md 가운데 가장 늦은 것)
    mtimes = {}
    for doc, fn in (("proposal", "proposal.md"), ("design", "design.md")):
        try:
            mtimes[doc] = os.stat(os.path.join(abs_dir, fn)).st_mtime
        except OSError:
            pass
    specs_dir = os.path.join(abs_dir, "specs")
    if os.path.isdir(specs_dir):
        for cap in sorted(os.listdir(specs_dir)):
            sp = os.path.join(specs_dir, cap, "spec.md")
            if os.path.isfile(sp):
                docs["specs"][cap] = read_text(sp)
                try:
                    mtimes["spec"] = max(mtimes.get("spec", 0.0), os.stat(sp).st_mtime)
                except OSError:
                    pass
    docs["mtime"] = mtime or None
    docs["mtimes"] = mtimes
    docs["research"] = _read_research(abs_dir)
    return docs


def _read_research(abs_dir):
    rdir = os.path.join(abs_dir, RESEARCH_DIR)
    out = {}
    if not os.path.isdir(rdir):
        return out
    for ent in sorted(os.listdir(rdir)):
        p = os.path.join(rdir, ent)
        if os.path.isfile(p) and ent.endswith(".md"):
            out[ent] = read_text(p)
        elif os.path.isdir(p):
            for fn in sorted(os.listdir(p)):
                fp = os.path.join(p, fn)
                if fn.endswith(".md") and os.path.isfile(fp):
                    out[ent + "/" + fn] = read_text(fp)
        if len(out) >= RESEARCH_MAX:
            break
    return {k: v for k, v in out.items() if v is not None}


# ---- 원격 없는 저장소: 로컬 기본 브랜치를 main 으로 -------------------------------------------

def ls_tree_dirs(repo_path, rev, path):
    """`<rev>:<path>` 아래 폴더 → {이름: tree oid}."""
    out = git(["ls-tree", "-z", rev, path.rstrip("/") + "/"], repo_path, check=False)
    res = {}
    for ent in out.split("\0"):
        if not ent:
            continue
        meta, _, p = ent.partition("\t")
        parts = meta.split()
        if len(parts) == 3 and parts[1] == "tree":
            res[p.rsplit("/", 1)[-1]] = parts[2]
    return res


def read_tree_docs(repo_path, tree_oid):
    """tree oid(change 폴더) → 문서들(로컬 git 객체에서)."""
    out = git(["ls-tree", "-r", "-z", tree_oid], repo_path, check=False)
    docs = {"specs": {}, "mtime": None, "research": {}}
    for fn in DOC_FILES:
        docs[fn] = None
    for ent in out.split("\0"):
        if not ent:
            continue
        meta, _, p = ent.partition("\t")
        parts = meta.split()
        if len(parts) != 3 or parts[1] != "blob":
            continue
        if p in DOC_FILES:
            docs[p] = git(["cat-file", "blob", parts[2]], repo_path, check=False)
        else:
            m = re.match(r"^specs/([^/]+)/spec\.md$", p)
            if m:
                docs["specs"][m.group(1)] = git(["cat-file", "blob", parts[2]], repo_path, check=False)
            rel = research_rel(p)
            if rel and len(docs["research"]) < RESEARCH_MAX:
                docs["research"][rel] = git(["cat-file", "blob", parts[2]], repo_path, check=False)
    return docs


def last_commit_time_rev(repo_path, rev, path):
    out = git(["log", "-1", "--format=%cI", rev, "--", path], repo_path, check=False).strip()
    return out or None
