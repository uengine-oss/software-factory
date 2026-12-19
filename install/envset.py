#!/usr/bin/env python3
""".env 에 설정값(비밀값이 아닌 것)을 넣는다 — 설치 스킬(software-factory)이 .env 를 열어 보지 않고 쓰는 길.

    python3 install/envset.py NAME=값 [NAME2=값 …]            비었거나 <자리표시자> 인 줄만 채운다(이미 값이 있으면 그대로)
    python3 install/envset.py --replace NAME=값 …               이미 있는 값도 바꾼다
    python3 install/envset.py --check NAME [NAME2 …]            이름마다 「있음 · 비어 있음 · 자리표시자 · 줄 없음」만 보인다

- 이름에 KEY · TOKEN · SECRET · PASS 가 든 줄(비밀값)은 받지 않는다 — 사람이 .env 를 직접 열어 넣는다.
- 값은 출력하지 않는다(이름과 결과만). .env 가 없으면 install/env.example 에서 만든다.
- 여러 번 돌려도 된다: 같은 값이면 「이미 같음」, 다른 값이 있으면 「그대로」(--replace 일 때만 바꿈).
"""
import os
import re
import sys
if sys.platform == "win32":  # Windows: 파이프 출력이 cp1252 · cp949 여도 한국어가 죽지 않게(changeboard/textio.py 와 같은 뜻)
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV = os.environ.get("AX_ENV_FILE") or os.path.join(ROOT, ".env")
EXAMPLE = os.path.join(ROOT, "install", "env.example")
NAME = re.compile(r"^[A-Z][A-Z0-9_]*$")
SECRET = re.compile(r"KEY|TOKEN|SECRET|PASS", re.I)
PLACEHOLDER = re.compile(r"<[A-Z][A-Z0-9_]*>")


def _unquote(v):
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
        return v[1:-1]
    return v


def _quote(v):
    if v == "" or re.fullmatch(r"[A-Za-z0-9_./:@,+%~-]+", v):
        return v
    if '"' in v or "\n" in v or "$" in v or "`" in v or "\\" in v:
        raise SystemExit('값에 " · 줄바꿈 · $ · ` · \\ 는 넣을 수 없어요')
    return '"%s"' % v


def _lines():
    if not os.path.exists(ENV):
        with open(EXAMPLE, encoding="utf-8") as f:
            text = f.read()
        with open(ENV, "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(ENV, 0o600)
        print(".env 를 install/env.example 에서 만들었어요")
    with open(ENV, encoding="utf-8") as f:
        return f.read().split("\n")


def _find(lines, name):
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("export "):
            s = s[7:].strip()
        if s.startswith(name + "=") or s.split("=", 1)[0].strip() == name:
            return i, _unquote(s.split("=", 1)[1]) if "=" in s else ""
    return None, None


def state(v):
    if v is None:
        return "줄 없음"
    if v == "":
        return "비어 있음"
    if PLACEHOLDER.search(v):
        return "자리표시자"
    return "있음"


def main(argv):
    replace = "--replace" in argv
    check = "--check" in argv
    args = [a for a in argv if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 2
    lines = _lines()
    if check:
        for name in args:
            _, v = _find(lines, name)
            print("%s: %s" % (name, state(v)))
        return 0
    changed, code = False, 0
    for a in args:
        if "=" not in a:
            print("%s: NAME=값 모양이 아니에요" % a)
            code = 2
            continue
        name, val = a.split("=", 1)
        name = name.strip()
        if not NAME.match(name):
            print("%s: 이름은 영문 대문자 · 숫자 · _" % name)
            code = 2
            continue
        if SECRET.search(name):
            print("%s: 비밀값 이름이라 받지 않아요 — 사람이 .env 를 직접 열어 넣어 주세요" % name)
            code = 2
            continue
        val = os.path.expanduser(val.strip()) if val.strip().startswith("~") else val.strip()
        i, cur = _find(lines, name)
        if cur is not None and cur == val:
            print("%s: 이미 같음" % name)
            continue
        if cur is not None and state(cur) == "있음" and not replace:
            print("%s: 다른 값이 이미 있음 — 그대로(--replace 로 바꿈)" % name)
            continue
        new = "%s=%s" % (name, _quote(val))
        if i is None:
            if lines and lines[-1] == "":
                lines.insert(len(lines) - 1, new)
            else:
                lines.append(new)
            print("%s: 넣음(새 줄)" % name)
        else:
            lines[i] = new
            print("%s: %s" % (name, "바꿈" if cur else "채움"))
        changed = True
    if changed:
        tmp = ENV + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        os.chmod(tmp, 0o600)
        os.replace(tmp, ENV)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
