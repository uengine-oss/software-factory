#!/usr/bin/env python3
"""(change 보드 v1.39) 프롬프트 기록 — 모델을 쓰는 기능을 만들거나 고친 change 가 어떤 프롬프트를 어떤 차례로 부르는지 적고 확인한다. 모델을 부르지 않는다.

  prompts.py new <change 폴더> [--add <경로>[#<이름>] …]   prompts.json 뼈대를 만든다. 이 change 가 바꾼 프롬프트를 채워 두고, 이미 있으면 빠진 것만 더한다
                                                          --add: 앞선 기록이나 저장소의 프롬프트 폴더로 알 수 없는 것(코드 안의 프롬프트는 #이름)
  prompts.py check <change 폴더> [--seen]                 빈 자리 · 코드에 없는 것 · 기록에 빠진 것을 알린다. 검수 요청 때 review-request.sh 가 부른다(막지 않음)
                                                          --seen: 지금 프롬프트에 기록을 맞춰 봤다고 남긴다(뒤에 프롬프트가 바뀌면 다시 알린다)
  prompts.py show <change 폴더 | 약칭/이름> [--text]       흐름을 글로 본다(--text 면 프롬프트 전문까지)
끝 코드: 0 됨 · 2 인자 · 4 알릴 것 있음(check).
꼴과 실제로 부른 기록(prompt-run.json): collector/changeboard/prompts.py 머리말, docs/CONTRACT.md 「프롬프트」.
"""
import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "collector"))
from changeboard import config, gitlocal, prompts  # noqa: E402

ABOUT = ("이 change 가 만든 기능이 모델을 어떻게 부르는지 적은 기록. 전문은 적지 않는다(보드가 path 에서 읽는다). after 는 바로 앞 단계의 id 들 — 앞이 같으면 나란히 부른다. "
         "when 은 그때만 부르는 조건, retry 는 다시 부르는 때, kind 가 person 이면 사람이 끼는 자리. in 의 limit 은 넣는 자료의 한도.")


def change_dir(path):
    cdir = os.path.realpath(os.path.expanduser(path))
    m = re.fullmatch(r"(.+)/openspec/changes/([^/]+)", cdir.replace(os.sep, "/"))
    return (cdir, m.group(1), m.group(2)) if m and m.group(2) != "archive" and os.path.isfile(os.path.join(cdir, "proposal.md")) else None


def repo_of(root):
    """작업 트리 → repos.json 의 항목(등록되지 않은 저장소면 빈 것)."""
    common = lambda p: os.path.realpath(os.path.join(p, gitlocal.git(["rev-parse", "--git-common-dir"], p).strip()))        # noqa: E731
    try:
        mine = common(root)
    except gitlocal.GitError:
        return {}
    for r in config.load_repos():
        for p in r["paths"]:
            try:
                if os.path.isdir(p) and common(p) == mine:
                    return r
            except gitlocal.GitError:
                pass
    return {}


def source_of(root, repo):
    base = gitlocal.base_ref(root, bool(repo.get("repo") or gitlocal.git(["remote"], root).strip()))[1]
    return prompts.Source.worktree(root, base, gitlocal.git(["rev-parse", "HEAD"], root).strip())


def docs_of(cdir):
    return {f: gitlocal.read_text(os.path.join(cdir, f), gitlocal.RUN_BYTES) for f in (prompts.FILE, prompts.RUN_FILE)}


def write(cdir, data):
    with open(os.path.join(cdir, prompts.FILE), "w", encoding="utf-8") as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def new(cdir, root, name, add):
    repo, text = repo_of(root), docs_of(cdir)[prompts.FILE]
    src = source_of(root, repo)
    data = json.loads(text) if text else {"about": ABOUT, "features": [{"name": "", "note": "", "steps": []}]}
    rec, bad = prompts.parse(json.dumps(data))
    if rec is None or not data["features"]:
        print("%s 를 읽지 못함: %s" % (prompts.FILE, " · ".join(bad) or "기능이 없음"), file=sys.stderr)
        return 2
    refs = prompts.touched(src, root, repo.get("prompts") or (), repo.get("short", ""), name)
    for a in add:
        path, _, part = a.partition("#")
        refs.append({"path": path, "name": part})
        if prompts.look(refs[-1], src)["text"] is None:
            print("코드에 없음: %s" % a, file=sys.stderr)
            return 2
    have = {prompts.key_of(r) for s in prompts.calls(rec) for r in s["prompts"]}
    ids = {s["id"] for f in rec["features"] for s in f["steps"]}
    fresh = [r for i, r in enumerate(refs) if prompts.key_of(r) not in have and prompts.key_of(r) not in {prompts.key_of(x) for x in refs[:i]}]
    for r in fresh:
        base = sid = r["name"] or os.path.splitext(os.path.basename(r["path"]))[0]
        n = 1
        while sid in ids:
            n += 1
            sid = "%s-%d" % (base, n)
        ids.add(sid)
        data["features"][-1].setdefault("steps", []).append({
            "id": sid, "name": "", "after": [], "when": "", "retry": "", "model": "", "maxTokens": None, "temperature": None, "called": {"path": "", "name": ""},
            "prompts": [dict({"path": r["path"]}, **({"name": r["name"]} if r["name"] else {}), seen=prompts.finger(prompts.look(r, src)["text"]))],
            "in": [{"what": "", "limit": ""}], "out": {"what": "", "schema": ""}, "change": ""})
    if not fresh and not text:
        print("이 change 가 바꾼 프롬프트를 찾지 못함. 모델을 쓰면 `--add <경로>#<이름>` 으로 더하고, 쓰지 않으면 이 기록을 만들지 않는다")
        return 0
    write(cdir, data)
    print("%s — 단계 %d개를 더함%s\n채울 것: 이름 · 앞 단계(after) · 넣는 것(in) · 받는 것(out) · 모델. 사람이 끼는 자리는 {\"id\", \"name\", \"kind\": \"person\", \"after\"} 로 더한다. 다 쓰면 `prompts.py check`"
          % (prompts.FILE, len(fresh), "".join("\n  - " + prompts.key_of(r) for r in fresh)))
    return 0


def check(cdir, root, name, seen):
    repo = repo_of(root)
    src, docs = source_of(root, repo), docs_of(cdir)
    if seen and docs[prompts.FILE]:
        data = json.loads(docs[prompts.FILE])
        for f in data.get("features") or []:
            for s in f.get("steps") or []:
                for r in s.get("prompts") or []:
                    got = prompts.look(prompts._ref(r), src)["text"]
                    if got is not None:
                        r["seen"] = prompts.finger(got)
        write(cdir, data)
        docs = docs_of(cdir)
    says = prompts.problems(docs, src, root, repo.get("prompts") or (), repo.get("short", ""), name)
    for x in says:
        print("- " + x)
    if not says:
        print("프롬프트 기록 없음(바꾼 프롬프트도 없음)" if docs[prompts.FILE] is None else "프롬프트 기록이 코드와 맞음 — 호출 %d개%s"
              % (len(prompts.calls(prompts.parse(docs[prompts.FILE])[0])), " · 실제로 부른 기록 있음" if docs[prompts.RUN_FILE] else ""))
    return 4 if says else 0


def show(target, full):
    got = change_dir(target)
    if got:
        cdir, root, name = got
        docs, src, short = docs_of(cdir), source_of(root, repo_of(root)), ""
    else:
        short, _, name = target.partition("/")
        repo = next((r for r in config.load_repos() if r["short"] == short), None)
        if not repo or not re.fullmatch(r"[\w.-]+", name) or not os.path.isfile(prompts.extra_file(short, name)):
            print("change 폴더도, 보드의 보충 기록(collector/prompts/<약칭>/<이름>.json)도 아님: %s" % target, file=sys.stderr)
            return 2
        root = next(p for p in repo["paths"] if os.path.isdir(p))
        base = gitlocal.base_ref(root, bool(repo["repo"]))[1]
        arch = [d for d in gitlocal.ls_tree_dirs(root, base, prompts.CHANGES + "/archive") if d[11:] == name]
        docs, src = {}, prompts.Source.merged(root, base, name, "%s/archive/%s" % (prompts.CHANGES, arch[-1]) if arch else "")
    text, extra = prompts.raw(docs, short, name)
    if text is None:
        print("프롬프트 기록 없음")
        return 0
    rec, bad = prompts.parse(text)
    for f in (rec or {}).get("features") or []:
        print("■ %s%s" % (f["name"], " — " + f["note"] if f["note"] else ""))
        for s in f["steps"]:
            print("  %s %s [%s]%s%s%s" % ({"person": "○", "code": "□"}.get(s["kind"], "●"), s["name"], s["id"], " ← " + ", ".join(s["after"]) if s["after"] else "",
                                          " · 조건: " + s["when"] if s["when"] else "", " · 다시: " + s["retry"] if s["retry"] else ""))
            for x in s["in"]:
                print("      넣음: %s%s" % (x["what"], " (%s)" % x["limit"] if x["limit"] else ""))
            if s["out"]["what"]:
                print("      받음: %s%s" % (s["out"]["what"], " · 답 한도 %s 토큰" % format(s["maxTokens"], ",") if s["maxTokens"] else ""))
            for r in s["prompts"]:
                x = prompts.look(r, src)
                print("      프롬프트: %s — %s" % (prompts.key_of(r), prompts.STATE_KO[x["state"]]))
                if full and x["text"]:
                    print("\n".join("        | " + y for y in x["text"].splitlines()))
    for x in bad:
        print("- " + x)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["new", "check", "show"])
    ap.add_argument("target")
    ap.add_argument("--add", action="append", default=[], metavar="경로[#이름]")
    ap.add_argument("--seen", action="store_true")
    ap.add_argument("--text", action="store_true")
    a = ap.parse_args(argv)
    if a.what == "show":
        return show(a.target, a.text)
    got = change_dir(a.target)
    if not got:
        print("openspec/changes/<이름> 폴더가 아님: %s" % a.target, file=sys.stderr)
        return 2
    try:
        return new(*got, a.add) if a.what == "new" else check(*got, a.seen)
    except (gitlocal.GitError, ValueError) as e:
        print("프롬프트 기록을 보지 못함 — %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
