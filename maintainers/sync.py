#!/usr/bin/env python3
"""원본에서 바뀐 것을 이 템플릿으로 옮긴다(관리자용). 원본은 읽기만 한다.

  python3 maintainers/sync.py plan   --src <원본 보드 저장소> [--to main]      바뀐 파일을 세어 보이기만
  python3 maintainers/sync.py apply  --src <원본 보드 저장소> [--to main]      파일마다 3-way 병합
  python3 maintainers/sync.py mark   --src <원본 보드 저장소> [--to main]      다 맞춘 뒤 기준 커밋을 적음
  python3 maintainers/sync.py check                                            남은 충돌 표시 · 「같아야 하는 파일」 · 시험 제외 목록

옮기는 법: 지난 기준 커밋(sync-map.json `base`)의 파일과 새 파일에 **같은 글자 바꾸기**(회사 값 → 일반 값)를 먼저 하고, 그 차이만
템플릿 파일에 합친다. 그래서 회사 값만 다른 줄은 충돌하지 않고, 템플릿에서 일부러 다르게 쓴 줄은 그대로 남는다.
합치지 못한 곳은 충돌 표시를 남기고 이름을 알린다. 원본에서 지운 파일은 지우지 않고 알리기만 한다.

처음 옮기는 폴더나 파일은 `--fresh <원본 경로>` 로 준다. 기준 커밋 뒤에 바뀌지 않은 파일까지 모두 새 파일로 가져온다. 다음부터는 바뀐 것만 합친다.

바꿀 글자 목록에는 회사 이름 · 주소가 들어 있으므로 공개 저장소에 두지 않는다: `maintainers/private/replace.json`(비공개 사본에만 있음)
또는 `--rules <파일>`(여러 번 — 차례로 이어 붙인다). 꼴: [["찾을 글자", "바꿀 글자"], …] — 위에서부터 차례로, 글자 그대로 견준다.
짧은 이름은 「낱말:이름」 으로 적으면 다른 낱말 안에 든 것은 건드리지 않는다. 파일 이름에도 같은 바꾸기를 한다(회사 이름이 든 파일 이름).
"""
import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MAP = os.path.join(HERE, "sync-map.json")
RULES = os.path.join(HERE, "private", "replace.json")
MARKS = (b"<<<<<<< ", b">>>>>>> ")


def git(src, *a):
    p = subprocess.run(["git", "-C", src] + list(a), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode:
        raise SystemExit("git %s 실패: %s" % (a[0], p.stderr.decode("utf-8", "replace").strip()[:300]))
    return p.stdout


def show(src, commit, path):
    p = subprocess.run(["git", "-C", src, "show", "%s:%s" % (commit, path)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    return p.stdout if p.returncode == 0 else None


def match(path, pats):
    return any(fnmatch.fnmatch(path, p) for p in pats)


def target(path, m, rules=()):
    """원본 경로 → 템플릿 경로(이름도 바꾸기). 옮기지 않는 파일은 None."""
    if match(path, m["exclude"]):
        return None
    for frm, to in m["paths"]:
        if path == frm or path.startswith(frm.rstrip("/") + "/"):
            return to + rewrite(path[len(frm):].encode("utf-8"), rules).decode("utf-8")
    return None


def rewrite(data, rules):
    """글자 그대로 바꾼다. 「낱말:」 로 시작하면 앞뒤가 영문 · 숫자가 아닌 곳만. 이진 파일은 그대로."""
    if data is None or b"\0" in data[:4096]:
        return data
    for a, b in rules:
        if a.startswith("낱말:"):
            data = re.sub((r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(a[3:])).encode("utf-8"), b.encode("utf-8"), data)
        else:
            data = data.replace(a.encode("utf-8"), b.encode("utf-8"))
    return data


def merge(ours, base, theirs):
    """(합친 내용, 충돌 수)"""
    with tempfile.TemporaryDirectory() as d:
        names = []
        for n, v in (("template", ours), ("base", base), ("source", theirs)):
            p = os.path.join(d, n)
            with open(p, "wb") as f:
                f.write(v)
            names.append(p)
        p = subprocess.run(["git", "merge-file", "-p", "-L", "template", "-L", "base", "-L", "source"] + names,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if p.returncode < 0 or p.returncode > 127:
            raise SystemExit("git merge-file 실패: " + p.stderr.decode("utf-8", "replace")[:200])
        return p.stdout, p.returncode


def steps(src, to, m, rules, fresh=()):
    """바뀐 파일마다 (할 일, 원본 경로, 템플릿 경로, 새 내용 또는 None, 충돌 수, 실행 비트)."""
    base = m["base"]
    whole = [p for f in fresh for p in git(src, "ls-tree", "-r", "--name-only", "-z", to, "--", f).decode("utf-8").split("\0") if p]
    raw = git(src, "diff", "--name-status", "--no-renames", "-z", base, to).decode("utf-8").split("\0")
    for st, path in [("새", p) for p in whole] + [(st, p) for st, p in zip(raw[0::2], raw[1::2]) if p not in set(whole)]:
        t = target(path, m, rules)
        if not t:
            continue
        dest = os.path.join(ROOT, t)
        if st == "D":
            yield ("원본에서 지움", path, t, None, 0, False) if os.path.exists(dest) else ("없음", path, t, None, 0, False)
            continue
        theirs = rewrite(show(src, to, path), rules)
        old = None if st == "새" else rewrite(show(src, base, path), rules)
        exe = git(src, "ls-tree", to, "--", path).startswith(b"100755")
        if not os.path.exists(dest):
            # 기준에 있던 파일인데 템플릿에 없으면 일부러 뺀 것이다
            yield ("일부러 뺀 것" if old is not None else "새 파일", path, t, theirs, 0, exe)
            continue
        with open(dest, "rb") as f:
            ours = f.read()
        if ours == theirs:
            yield ("같음", path, t, None, 0, exe)
            continue
        if b"\0" in theirs[:4096]:
            yield ("이진 파일", path, t, theirs, 0, exe)
            continue
        new, n = merge(ours, old if old is not None else b"", theirs)
        yield ("충돌" if n else "합침", path, t, new, n, exe)


def load_rules(paths):
    out = []
    for path in paths or [RULES]:
        if not os.path.exists(path):
            raise SystemExit("바꿀 글자 목록이 없음: %s — 비공개 사본의 maintainers/private/ 를 쓰거나 --rules 로 주세요." % path)
        with open(path, encoding="utf-8") as f:
            out += json.load(f)
    return out


def cmd_steps(a, m):
    rules = load_rules(a.rules)
    to = git(a.src, "rev-parse", a.to).decode().strip()
    n, bad = {}, []
    for kind, path, t, data, c, exe in steps(a.src, to, m, rules, a.fresh or ()):
        n[kind] = n.get(kind, 0) + 1
        if kind in ("충돌", "원본에서 지움", "일부러 뺀 것"):
            bad.append("%s%s  %s" % (kind, " %d곳" % c if c else "", t))
        if a.cmd == "apply" and data is not None and kind != "일부러 뺀 것":
            dest = os.path.join(ROOT, t)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "wb") as f:
                f.write(data)
            if exe:
                os.chmod(dest, 0o755)
    print("%s → %s" % (m["base"][:9], to[:9]))
    for k in sorted(n):
        print("  %s %d" % (k, n[k]))
    for b in bad:
        print("  - " + b)
    return 1 if any(b.startswith("충돌") for b in bad) else 0


def cmd_mark(a, m):
    m["base"] = git(a.src, "rev-parse", a.to).decode().strip()
    with open(MAP, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(m, ensure_ascii=False, indent=2) + "\n")
    print("기준 커밋을 적음: " + m["base"][:9])
    return 0


def tracked():
    out = subprocess.run(["git", "-C", ROOT, "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                         stdout=subprocess.PIPE, check=True).stdout.decode("utf-8")
    return [p for p in out.split("\0") if p]


def cmd_check(a, m):
    bad = []
    for p in tracked():
        try:
            with open(os.path.join(ROOT, p), "rb") as f:
                lines = f.read().split(b"\n")
        except OSError:
            continue
        for i, ln in enumerate(lines, 1):
            if ln.startswith(MARKS):
                bad.append("%s:%d 충돌 표시가 남음" % (p, i))
    if a.src:
        rules = load_rules(a.rules)
        for p in m["identical"]:
            t = target(p, m, rules)
            with open(os.path.join(ROOT, t), "rb") as f:
                if f.read() != rewrite(show(a.src, m["base"], p), rules):
                    bad.append("%s 가 원본과 다름(같아야 하는 파일)" % t)
    print("\n".join(bad) if bad else "통과 — 충돌 표시 없음" + (" · 같아야 하는 파일 %d개 같음" % len(m["identical"]) if a.src else ""))
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="원본 → 템플릿 옮기기")
    ap.add_argument("cmd", choices=("plan", "apply", "mark", "check"))
    ap.add_argument("--src", help="원본 보드 저장소(읽기만)")
    ap.add_argument("--to", default="main", help="맞출 원본 커밋(기본 main)")
    ap.add_argument("--rules", action="append", help="바꿀 글자 목록(json) — 여러 번 쓸 수 있다. 없으면 maintainers/private/replace.json")
    ap.add_argument("--fresh", action="append", help="처음 옮기는 원본 폴더 · 파일 — 바뀌지 않은 것까지 가져온다(여러 번)")
    a = ap.parse_args(argv)
    if a.cmd != "check" and not a.src:
        ap.error("--src 가 필요해요")
    with open(MAP, encoding="utf-8") as f:
        m = json.load(f)
    return {"plan": cmd_steps, "apply": cmd_steps, "mark": cmd_mark, "check": cmd_check}[a.cmd](a, m)


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    sys.exit(main())
