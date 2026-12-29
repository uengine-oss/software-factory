#!/usr/bin/env python3
"""스펙 문서 도구 — Spec Kit 꼴의 spec.md 를 확인하고 본 스펙에 합친다(꼴과 합치는 규칙: collector/changeboard/specmerge.py).

    spec.py check   <change 폴더>                      꼴 · 번호 · 표시를 본다. 고칠 것이 있으면 끝 코드 3
    spec.py take    <change 폴더> <스펙> <항목>…        본 스펙의 항목을 델타로 옮겨 [MODIFIED] 를 붙인다(US1 · FR-003 · EC-002 …)
    spec.py stamp   <change 폴더>                      손으로 쓴 [MODIFIED] · [REMOVED] 에 지금 본 스펙의 지문을 넣는다
    spec.py preview <change 폴더>                      합친 본 스펙을 찍는다(파일은 그대로)
    spec.py kit     <change 폴더>                      이 도구가 합칠 스펙(Spec Kit 꼴)의 이름을 한 줄씩 찍는다
    spec.py archive <이름> [--root <저장소>]            본 스펙에 합치고 change 폴더를 archive 로 옮긴다

archive 는 `openspec archive <이름> --yes` 자리에 쓴다. 옛 꼴끼리만 있는 스펙은 openspec CLI 가 전과 같이 합치고, 나머지는 이 도구가 합친다.
합칠 수 없으면 아무 파일도 바꾸지 않고 「Aborted. No files were changed.」와 까닭(✗)을 찍고 끝 코드 1 로 끝난다."""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "collector"))
from changeboard import prior, specmerge as sm  # noqa: E402


def read(p):
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def specs_of(cdir):
    root = os.path.join(cdir, "specs")
    return [(c, os.path.join(root, c, "spec.md")) for c in (sorted(os.listdir(root)) if os.path.isdir(root) else [])
            if os.path.isfile(os.path.join(root, c, "spec.md"))]


def main_path(cdir, cap):
    return os.path.join(os.path.dirname(os.path.dirname(cdir)), "specs", cap, "spec.md")


def ours(cdir):
    """이 도구가 합칠 스펙 — 델타나 본 스펙이 Spec Kit 꼴인 것. 나머지는 openspec CLI."""
    return [(c, p) for c, p in specs_of(cdir) if sm.is_story(read(p)) or sm.is_story(read(main_path(cdir, c)) or "")]


def merge(cdir, cap, p):
    """델타 하나를 본 스펙에 합친다 — 더하고 바꾼 항목에 이 change 의 이름이 남는다(이름이 없던 항목은 archive 에서 센 앞선 change 들과 함께)."""
    root, name = os.path.dirname(os.path.dirname(os.path.dirname(cdir))), os.path.basename(cdir)
    hist = []

    def known(item):
        if not hist:
            hist.append(prior.History(root))
        return [n for n in hist[0].trace(cap, item) if n != name]
    return sm.merge(read(p), read(main_path(cdir, cap)), cap, change=name, known=known)


def problems(cdir):
    out = []
    for cap, p in ours(cdir):
        text, main = read(p), read(main_path(cdir, cap))
        bad = sm.check(text, main) if sm.is_story(text) else []
        if not bad:
            try:
                merge(cdir, cap, p)
            except sm.SpecError as e:
                bad = [str(e)]
        out += [(cap, b) for b in bad]
    return out


def copy_for_cli(root, name, skip, tmp):
    """openspec CLI 가 일할 사본 — 본 스펙과 이 change 의 글 파일만(우리가 합칠 스펙은 빼고). archive 에는 이름이 같은 빈 폴더만."""
    src, dst = os.path.join(root, "openspec"), os.path.join(tmp, "openspec")
    text = lambda d, names: [n for n in names if not os.path.isdir(os.path.join(d, n)) and not n.endswith((".md", ".yaml", ".yml"))]
    os.makedirs(os.path.join(dst, "changes", "archive"))
    for n in os.listdir(src):
        if n.endswith((".yaml", ".yml", ".md")):
            shutil.copy(os.path.join(src, n), dst)
    for d in ("specs", "schemas"):
        if os.path.isdir(os.path.join(src, d)):
            shutil.copytree(os.path.join(src, d), os.path.join(dst, d), ignore=text, ignore_dangling_symlinks=True)
    shutil.copytree(os.path.join(src, "changes", name), os.path.join(dst, "changes", name), ignore=text, ignore_dangling_symlinks=True)
    for c in skip:
        shutil.rmtree(os.path.join(dst, "changes", name, "specs", c))
    adir = os.path.join(src, "changes", "archive")
    for n in os.listdir(adir) if os.path.isdir(adir) else []:
        if os.path.isdir(os.path.join(adir, n)):
            os.makedirs(os.path.join(dst, "changes", "archive", n))
    return dst


def apply(root, cdir, home, texts):
    """합친 본 스펙을 쓰고 change 폴더를 archive 로 옮긴다. 도중에 실패하면 쓴 것을 되돌린다."""
    old = {c: read(os.path.join(root, "openspec", "specs", c, "spec.md")) for c in texts}
    try:
        for c, text in texts.items():
            write(os.path.join(root, "openspec", "specs", c, "spec.md"), text)
        os.makedirs(os.path.dirname(home), exist_ok=True)
        os.rename(cdir, home)
    except OSError:
        for c, text in old.items():
            p = os.path.join(root, "openspec", "specs", c, "spec.md")
            if text is not None:
                write(p, text)
            elif os.path.exists(p):
                os.unlink(p)
        raise


NO_DELTA = "Change must have at least one delta. No deltas found"
CLI_HEAD = "Proposal warnings in proposal.md"


def cli_words(text):
    """openspec CLI 에는 폴더를 옮기는 일만 맡겼을 때의 출력 — 스펙을 못 찾았다는 말만 바로잡는다. 다른 경고와 오류는 그대로 둔다."""
    lines = [x for x in text.splitlines(True) if NO_DELTA not in x]
    out = []
    for i, x in enumerate(lines):
        if x.startswith(CLI_HEAD) and not (i + 1 < len(lines) and lines[i + 1].startswith("  ")):
            continue                                             # 그 경고 하나뿐이었으면 머리도 뺀다
        out.append("스펙은 아래에 적은 대로 이 도구가 합친다(openspec CLI 는 폴더만 옮김).\n" if x.startswith("Skipping spec updates") else x)
    return "".join(out)


def archive(name, root):
    """본 스펙에 합치고 change 폴더를 옮긴다. 오래 걸리는 일(openspec CLI)은 임시 사본에서 하므로, 도중에 강제로 꺼져도 저장소는 그대로다."""
    stop = "\nAborted. No files were changed."
    cdir = os.path.join(root, "openspec", "changes", name)
    if not os.path.isdir(cdir):
        print("change 폴더가 없음: %s%s" % (cdir, stop))
        return 1
    mine, bad = ours(cdir), problems(cdir)
    if bad:
        print("\n".join(["Validation errors in rebuilt spec for %s (will not write changes):" % bad[0][0]] + ["  ✗ %s: %s" % x for x in bad]) + stop)
        return 1
    local = os.path.join(root, "node_modules", ".bin", "openspec")
    exe = os.environ.get("CHANGEBOARD_OPENSPEC") or (local if os.access(local, os.X_OK) else shutil.which("openspec"))
    if not exe:
        print("✗ openspec CLI 를 찾을 수 없음" + stop)
        return 1
    done = {c: merge(cdir, c, p) for c, p in mine}
    rest = [c for c, _ in specs_of(cdir) if c not in done]
    tmp = tempfile.mkdtemp(prefix="cb-spec-")
    try:
        dst = copy_for_cli(root, name, list(done), tmp)
        adir = os.path.join(dst, "changes", "archive")
        before = set(os.listdir(adir))
        try:
            r = subprocess.run([exe, "archive", name, "--yes"] + ([] if rest else ["--skip-specs"]), cwd=tmp, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=dict(os.environ, NO_COLOR="1", CI="1"))
        except OSError as e:
            print("✗ openspec 을 실행하지 못함(%s)%s" % (type(e).__name__, stop))
            return 1
        said = r.stdout.decode("utf-8", "replace")
        new = sorted(set(os.listdir(adir)) - before)
        failed = r.returncode or os.path.isdir(os.path.join(dst, "changes", name)) or len(new) != 1
        sys.stdout.write(cli_words(said) if done and not rest and not failed else said)
        if failed:
            return r.returncode or 1
        texts = {c: text for c, (text, _) in done.items()}
        texts.update({c: read(os.path.join(dst, "specs", c, "spec.md")) for c in rest if read(os.path.join(dst, "specs", c, "spec.md"))})
        try:
            apply(root, cdir, os.path.join(root, "openspec", "changes", "archive", new[0]), texts)
        except OSError as e:
            print("✗ 쓰지 못함(%s) — 되돌림%s" % (e, stop))
            return 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for c, (_, ids) in done.items():
        print("  %s: 합침%s" % (c, " · 번호 옮김 " + ", ".join("%s → %s" % x for x in ids.items()) if ids else ""))
    return 0


def take(cdir, cap, ids):
    main = read(main_path(cdir, cap))
    if not main or not sm.is_story(main):
        print("본 스펙이 없거나 옛 꼴임: %s" % cap, file=sys.stderr)
        return 2
    p = os.path.join(cdir, "specs", cap, "spec.md")
    m, d = sm.parse(main), sm.parse(read(p) or "# Feature Specification: \n")
    d["title"] = d["title"] or m["title"]
    for i in ids:
        x = next((x for x in m["items"] if x["id"] == i), None)
        if not x or any(y["id"] == i for y in d["items"]):
            print("본 스펙에 없거나 이미 옮김: %s" % i, file=sys.stderr)
            return 2
        d["items"].append(dict(x, mark="MODIFIED", base=sm.digest(x)))
    write(p, sm.render(d, mark=True))
    print(p)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], epilog=__doc__.split("\n\n", 1)[1], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("check", "take", "stamp", "preview", "kit", "archive"))
    ap.add_argument("target")
    ap.add_argument("rest", nargs="*")
    ap.add_argument("--root", default=".")
    a = ap.parse_args(argv)
    if a.cmd == "archive":
        return archive(a.target, os.path.realpath(a.root))
    cdir = os.path.realpath(a.target)
    if not os.path.isfile(os.path.join(cdir, "proposal.md")):
        print("change 폴더가 아님: %s" % cdir, file=sys.stderr)
        return 2
    if a.cmd == "kit":
        print("\n".join(c for c, _ in ours(cdir)))
        return 0
    if a.cmd == "take":
        return take(cdir, a.rest[0], a.rest[1:]) if len(a.rest) > 1 else ap.error("take <change 폴더> <스펙> <항목>…")
    if a.cmd == "stamp":
        for cap, p in ours(cdir):
            old, main = read(p), read(main_path(cdir, cap))
            new = sm.stamp(old, main) if main and sm.is_story(old) else old
            if new != old:
                write(p, new)
                print("지문 넣음: %s" % cap)
    bad = problems(cdir)
    if a.cmd == "preview" and not bad:
        for cap, p in ours(cdir):
            print(merge(cdir, cap, p)[0])
    for cap, b in bad:
        print("고칠 것 · %s — %s" % (cap, b))
    if not bad and a.cmd == "check":
        print("꼴 확인 통과 — Spec Kit 꼴 %d개 · 옛 꼴 %d개" % (len(ours(cdir)), len(specs_of(cdir)) - len(ours(cdir))))
    return 3 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
