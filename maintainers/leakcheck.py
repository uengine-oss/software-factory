#!/usr/bin/env python3
"""새는 값 검사 — 공개 저장소에 두면 안 되는 글자가 있는지 커밋할 모든 파일(또는 이력)에서 찾는다.

  python3 maintainers/leakcheck.py                       추적하는 파일 + 아직 추적하지 않는 새 파일
  python3 maintainers/leakcheck.py --range origin/main..HEAD   그 커밋들에서 더한 줄 · 커밋 글 · 작성자까지
  python3 maintainers/leakcheck.py --strict              이름 목록이 없으면 실패(관리자가 올리기 전에 쓰는 꼴)

누구나 볼 수 있는 규칙은 여기에 있다: 메일, 사용자 홈 경로, 구글 문서 · 드라이브 주소, 유튜브 영상 주소(일부 공개 영상도 주소를 알면 열린다), OAuth 클라이언트 ID, 키 꼴.
회사 · 고객 · 사람 · 내부 저장소의 이름은 이 파일에 적지 않는다. 비공개 목록(maintainers/private/names.txt 또는 --names)에서 읽고,
찾으면 이름 대신 「목록의 N번째」로만 알린다. 목록은 한 줄에 하나, # 으로 시작하면 설명, 「낱말:」 로 시작하면 앞뒤가 영문 · 숫자가 아닌 곳만.
허용할 곳은 maintainers/leak-allow.json 에 까닭과 함께 적는다. 이 검사는 글자만 견준다. 처음 보는 이름은 찾지 못하므로 사람이 한 번 더 읽는다.
종료 코드: 0 통과 · 1 찾음 · 2 이름 목록 없음(--strict) · 인자 오류
"""
import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NAMES = os.path.join(HERE, "private", "names.txt")
ALLOW = os.path.join(HERE, "leak-allow.json")

RULES = [
    ("메일", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")),
    ("홈 경로", re.compile(r"(?:/Users/|/home/|[A-Za-z]:\\+Users\\+)([A-Za-z0-9._-]+)")),
    ("구글 문서 주소", re.compile(r"(?:docs|drive)\.google\.com/[A-Za-z0-9/_?=&.-]*?([A-Za-z0-9_-]{25,})")),
    ("영상 주소", re.compile(r"(?:youtu\.be/|youtube(?:-nocookie)?\.com/(?:watch\?v=|embed/|shorts/))[A-Za-z0-9_-]{11}(?![A-Za-z0-9_-])")),
    ("OAuth 클라이언트 ID", re.compile(r"\b\d{6,}-[a-z0-9]{20,}\.apps\.googleusercontent\.com")),
    ("키 꼴", re.compile(r"\b(?:sk-(?:proj-|ant-)?[A-Za-z0-9_-]{24,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|AIza[A-Za-z0-9_-]{35}|"
                        r"ya29\.[A-Za-z0-9_-]{20,}|1//[A-Za-z0-9_-]{30,}|GOCSPX-[A-Za-z0-9_-]{20,}|xox[abp]-[A-Za-z0-9-]{20,}|AKIA[A-Z0-9]{16})")),
    ("개인 키", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
]


def git(*a):
    p = subprocess.run(["git", "-C", ROOT] + list(a), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode:
        raise SystemExit("git %s 실패: %s" % (a[0], p.stderr.decode("utf-8", "replace")[:300]))
    return p.stdout.decode("utf-8", "replace")


def load_names(path):
    """[(줄 번호, 정규식)] — 글자 그대로 견준다. 영문은 대소문자를 가리지 않는다."""
    out = []
    with open(path, encoding="utf-8") as f:
        for i, ln in enumerate(f, 1):
            t = ln.strip()
            if not t or t.startswith("#"):
                continue
            word = t.startswith("낱말:")
            pat = re.escape(t[3:] if word else t)
            out.append((i, re.compile((r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % pat) if word else pat, re.I)))
    return out


def allowed(rule, path, hit, allow):
    return any(a["rule"] == rule and fnmatch.fnmatch(path, a.get("path", "*")) and fnmatch.fnmatchcase(hit, a["text"]) for a in allow)


def scan(path, text, names, allow):
    """(파일, 줄, 규칙, 보일 글) — 이름과 키는 글자를 보이지 않는다."""
    found = []
    for n, line in enumerate(text.split("\n"), 1):
        for rule, rx in RULES:
            for m in rx.finditer(line):
                hit = m.group(0)
                if not allowed(rule, path, hit, allow):
                    found.append((path, n, rule, "" if rule in ("키 꼴", "개인 키") else hit))
        for i, rx in names:
            m = rx.search(line)
            if m and not allowed("이름", path, m.group(0), allow):
                found.append((path, n, "이름", "목록의 %d번째 줄" % i))
    return found


def tree():
    for p in git("ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0"):
        f = os.path.join(ROOT, p)
        if not p or not os.path.isfile(f):
            continue
        with open(f, "rb") as h:
            data = h.read()
        yield "(파일 이름)", p
        if b"\0" not in data[:4096]:
            yield p, data.decode("utf-8", "replace")


def commits(rng):
    """커밋마다 글 · 작성자와 더한 줄. 나중 커밋에서 지워도 이력에는 남으므로 커밋마다 본다."""
    for c in git("rev-list", rng).split():
        yield "커밋 %s(글 · 작성자)" % c[:9], re.sub(r"\d+\+[\w-]+(?=@users\.noreply\.github\.com)", "0+user", git("show", "-s", "--format=%an <%ae>%n%cn <%ce>%n%B", c))   # 답장 없는 주소의 계정 이름은 이미 공개된 것
        path = ""
        lines = {}
        for ln in git("show", "--format=", "--no-color", "-U0", "-m", "--first-parent", c).split("\n"):
            if ln.startswith("+++ "):
                path = ln[6:] if ln.startswith("+++ b/") else ""
            elif ln.startswith("+") and path:
                lines.setdefault(path, []).append(ln[1:])
        for p, ls in lines.items():
            yield p, "\n".join(ls)


def main(argv=None):
    ap = argparse.ArgumentParser(description="새는 값 검사")
    ap.add_argument("--range", help="커밋 범위(예: origin/main..HEAD)")
    ap.add_argument("--names", default=os.environ.get("FACTORY_LEAK_NAMES") or NAMES, help="비공개 이름 목록")
    ap.add_argument("--strict", action="store_true", help="이름 목록이 없으면 실패")
    a = ap.parse_args(argv)
    names = []
    if os.path.isfile(a.names):
        names = load_names(a.names)
    elif a.strict:
        print("이름 목록이 없음 — 비공개 사본의 maintainers/private/names.txt 를 --names 로 주세요.", file=sys.stderr)
        return 2
    allow = []
    if os.path.exists(ALLOW):
        with open(ALLOW, encoding="utf-8") as f:
            allow = json.load(f)
    found, n = [], 0
    for path, text in (commits(a.range) if a.range else tree()):
        n += 1
        found += scan(path, text, names, allow)
    for path, line, rule, hit in found[:400]:
        print("%s:%d  %s%s" % (path, line, rule, "  " + hit if hit else ""))
    print("%s — 본 것 %d · 이름 %d개와 견줌%s" % ("찾음 %d곳" % len(found) if found else "통과", n, len(names),
                                          "" if names else "(이름 목록이 없어 회사 · 고객 · 사람 이름은 보지 않음)"))
    return 1 if found else 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    sys.exit(main())
