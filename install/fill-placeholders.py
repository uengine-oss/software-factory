#!/usr/bin/env python3
"""자리표시자(<YOUR_…>)를 우리 회사 값으로 한꺼번에 바꾼다.

    python3 install/fill-placeholders.py install/values.txt          바꿀 곳만 보여 준다(파일은 그대로)
    python3 install/fill-placeholders.py install/values.txt --write  실제로 바꾼다

values.txt 는 한 줄에 하나씩 `<YOUR_ORG>=가나소프트` 처럼 쓴다(# 은 주석, 값이 빈 줄은 건너뛴다).
install/checklist.md 의 표를 보고 채운다. 비밀값(키 · 토큰 · 비밀번호)은 여기 쓰지 않는다 — .env 에만 둔다.
설명용 자리표시자가 남아야 하는 곳(docs/tutorial/, install/checklist.md, 이 파일)과 .git 은 건드리지 않는다.
바꾸기 전에 커밋해 두면 git diff 로 확인하고 git checkout 으로 되돌릴 수 있다.
"""
import os
import re
import sys
if sys.platform == "win32":  # Windows: 파이프 출력이 cp1252 · cp949 여도 한국어가 죽지 않게(changeboard/textio.py 와 같은 뜻)
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from placeholders import PH, texts, counts

NAME = re.compile(r"^<[A-Z][A-Z0-9_]*>$")


def load(path):
    vals = {}
    with open(path, encoding="utf-8") as stream:
        lines = stream.readlines()
    for n, line in enumerate(lines, 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        k, sep, v = line.partition("=")
        k, v = k.strip(), v.strip()
        if not sep or not NAME.match(k):
            sys.exit(f"{path}:{n}: `<NAME>=값` 모양이 아니에요")
        if v:
            vals[k] = v
    return vals


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    write = "--write" in sys.argv
    if len(args) != 1:
        sys.exit(__doc__)
    vals = load(args[0])
    if not vals:
        sys.exit("값이 하나도 없어요")
    before = sum(counts(ROOT).values())
    total = 0
    for path, rel, original in texts(ROOT):
        n = 0
        def replace(match):
            nonlocal n
            key = match.group(0)
            if key in vals and vals[key] != key:
                n += 1
                return vals[key]
            return key
        changed = PH.sub(replace, original)
        if n:
            total += n
            print(f"{n:4d}  {rel}")
            if write:
                with open(path, "w", encoding="utf-8") as stream:
                    stream.write(changed)
    after = sum(counts(ROOT).values())
    print(f"{'바꿈' if write else '바꿀 곳'}: {total}개")
    print(f"자리표시자: 실행 전 {before}개 → 현재 {after}개" + (" (미리 보기 — 파일 그대로)" if not write else ""))
    if not write:
        print("--write 를 붙이면 실제로 바꿔요")


if __name__ == "__main__":
    main()
