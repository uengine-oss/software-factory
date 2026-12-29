#!/usr/bin/env python3
"""(v1.26) 작업 진행 훅 설치 · 제거 · 상태 — Claude Code 설정(기본 ~/.claude/settings.json)의 hooks 에 한 줄씩.

    python3 collector/progress_install.py install   [--settings <파일>] [--python <인터프리터>] [--dry-run]
    python3 collector/progress_install.py uninstall [--settings <파일>] [--dry-run]
    python3 collector/progress_install.py status    [--settings <파일>]

- 거는 곳: PostToolUse 와 PostToolUseFailure(실측 2026-12-25 — 끝 코드가 0 이 아닌 Bash 는 PostToolUse 가 아니라
  PostToolUseFailure 로만 온다). matcher "*" · "async": true(에이전트가 훅을 기다리지 않음) · timeout 5초.
- 몇 번을 돌려도 같다: 이 훅의 항목(명령 글에 표지 MARKER)이 이미 같으면 그대로, 경로가 바뀌었으면 그 항목만 바꾼다.
  다른 훅(rtk · orca · work-board …)은 건드리지 않는다. 고치기 전에 설정 파일을 `<파일>.bak-progress-hook-<시각>` 으로 복사한다.
- 설정 파일이 JSON 이 아니면 아무것도 쓰지 않고 끝 코드 2. Windows 에서는 설치 · 제거를 거절한다(끝 코드 2 — 명령이 POSIX 셸).
- 명령은 POSIX 셸 한 줄: 훅 파일이나 파이썬이 없으면(작업 트리를 지움 · brew 판 바꿈 등) 입력만 비우고 0 으로 끝난다. 표준 출력은 늘 비어 있다.
- 파이썬은 빨리 뜨는 것을 고른다(실측 2026-12-25: 맥 기본 /usr/bin/python3 3.9 는 json → re 를 읽느라 훅 하나에 약 55~60ms,
  /opt/homebrew/bin/python3 3.14 는 약 20ms). --python 을 주지 않으면 지금 이 파이썬.
"""
import argparse
import json
import os
import shutil
import sys
import time

MARKER = "changeboard-progress-hook"
EVENTS = ("PostToolUse", "PostToolUseFailure")
TIMEOUT = 5
HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SCRIPT = os.path.join(HERE, "progress_hook.py")


def default_settings():
    return os.path.join(os.path.expanduser("~"), ".claude", "settings.json")


def _q(s):
    return "'" + str(s).replace("'", "'\"'\"'") + "'"


def hook_command(script, python):
    """설정에 넣는 명령 한 줄(POSIX 셸). -S -E: site · PYTHON* 환경 변수를 읽지 않아 빨리 뜨고 다른 파이썬 설정에 흔들리지 않음."""
    return ("f=%s; p=%s; if [ -f \"$f\" ] && [ -x \"$p\" ]; then exec \"$p\" -S -E \"$f\"; else cat >/dev/null 2>&1; fi; exit 0 # %s"
            % (_q(script), _q(python), MARKER))


def entry(script, python):
    return {"matcher": "*", "hooks": [{"type": "command", "command": hook_command(script, python), "async": True, "timeout": TIMEOUT}]}


def _ours(group):
    hs = group.get("hooks") if isinstance(group, dict) else None
    return isinstance(hs, list) and any(isinstance(h, dict) and MARKER in str(h.get("command") or "") for h in hs)


def load(path):
    """→ (설정 사전, 원래 글). 파일이 없으면 ({}, None). JSON 이 아니면 ValueError."""
    if not os.path.exists(path):
        return {}, None
    with open(path, encoding="utf-8") as f:
        text = f.read()
    data = json.loads(text) if text.strip() else {}
    if not isinstance(data, dict):
        raise ValueError("설정 파일 맨 위가 객체가 아님")
    return data, text


def plan_install(data, script, python):
    """→ (새 설정, 바뀌었는지). 우리 항목만 더하거나 바꾼다."""
    new = json.loads(json.dumps(data))
    hooks = new.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        raise ValueError("hooks 가 객체가 아님")
    want = entry(script, python)
    changed = False
    for ev in EVENTS:
        groups = hooks.get(ev)
        if groups is None:
            groups = hooks[ev] = []
        if not isinstance(groups, list):
            raise ValueError("hooks.%s 가 목록이 아님" % ev)
        mine = [i for i, g in enumerate(groups) if _ours(g)]
        if len(mine) == 1 and groups[mine[0]] == want:
            continue
        keep = [g for g in groups if not _ours(g)]
        hooks[ev] = keep + [want]
        changed = True
    return new, changed


def plan_uninstall(data):
    new = json.loads(json.dumps(data))
    hooks = new.get("hooks")
    changed = False
    if isinstance(hooks, dict):
        for ev in EVENTS:
            groups = hooks.get(ev)
            if isinstance(groups, list) and any(_ours(g) for g in groups):
                rest = [g for g in groups if not _ours(g)]
                if rest:
                    hooks[ev] = rest
                else:
                    del hooks[ev]
                changed = True
    return new, changed


def status(data):
    hooks = data.get("hooks") if isinstance(data.get("hooks"), dict) else {}
    out = {}
    for ev in EVENTS:
        cmds = [h.get("command") for g in (hooks.get(ev) or []) if _ours(g) for h in g.get("hooks") or [] if MARKER in str(h.get("command"))]
        out[ev] = cmds
    return out


def write(path, data, original, dry=False):
    """설정을 쓴다 — 먼저 원래 파일을 복사해 두고, 임시 파일에 쓴 뒤 바꿔 끼운다(권한은 원래 파일 그대로). → 복사본 경로."""
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if dry:
        return None
    backup = None
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    mode = 0o600
    if original is not None:
        backup = "%s.bak-progress-hook-%s" % (path, time.strftime("%Y%m%d-%H%M%S"))
        n = 1
        while os.path.exists(backup):
            n += 1
            backup = "%s.bak-progress-hook-%s-%d" % (path, time.strftime("%Y%m%d-%H%M%S"), n)
        shutil.copy2(path, backup)
        mode = os.stat(path).st_mode & 0o777
    tmp = path + ".tmp-progress-hook"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.chmod(tmp, mode)
    os.replace(tmp, path)
    return backup


def main(argv=None):
    ap = argparse.ArgumentParser(prog="progress_install.py", description="작업 진행 훅 설치 · 제거 · 상태")
    ap.add_argument("what", choices=("install", "uninstall", "status"))
    ap.add_argument("--settings", default=None, help="Claude Code 설정 파일(기본 ~/.claude/settings.json)")
    ap.add_argument("--python", default=None, help="훅을 돌릴 파이썬(기본 지금 이 파이썬)")
    ap.add_argument("--script", default=DEFAULT_SCRIPT, help=argparse.SUPPRESS)
    ap.add_argument("--dry-run", action="store_true", help="쓰지 않고 바뀔 것만 보임")
    a = ap.parse_args(argv)
    path = os.path.abspath(os.path.expanduser(a.settings or default_settings()))
    try:
        data, original = load(path)
    except (OSError, ValueError) as e:
        print("설정 파일을 읽지 못함 — 아무것도 바꾸지 않음: %s (%s)" % (path, e), file=sys.stderr)
        return 2
    if a.what != "status" and os.name == "nt":
        print("훅 명령은 POSIX 셸 한 줄이라 맥 · 리눅스에서만 설치해요 — Windows 는 아직 지원하지 않아요(수집기는 그대로 돌고 진행은 비어 있음).", file=sys.stderr)
        return 2
    if a.what == "status":
        st = status(data)
        on = all(st[ev] for ev in EVENTS)
        print("작업 진행 훅: %s · %s" % ("켜짐" if on else ("일부만" if any(st.values()) else "꺼짐"), path))
        for ev in EVENTS:
            for c in st[ev]:
                print("  %s: %s" % (ev, c))
        return 0
    try:
        if a.what == "install":
            script = os.path.realpath(a.script)
            if not os.path.isfile(script):
                print("훅 파일이 없음: %s" % script, file=sys.stderr)
                return 2
            # 파이썬은 abspath 만(심볼릭 링크를 풀지 않음) — /opt/homebrew/bin/python3 같은 이름은 brew 가 판을 올려도 그대로 산다
            python = os.path.abspath(os.path.expanduser(a.python)) if a.python else sys.executable
            if not os.access(python, os.X_OK):
                print("파이썬을 찾지 못함: %s" % python, file=sys.stderr)
                return 2
            new, changed = plan_install(data, script, python)
        else:
            new, changed = plan_uninstall(data)
    except ValueError as e:
        print("설정 모양이 예상과 다름 — 아무것도 바꾸지 않음: %s" % e, file=sys.stderr)
        return 2
    if not changed:
        print("그대로 — 이미 %s" % ("설치됨" if a.what == "install" else "없음"))
        return 0
    if a.dry_run:
        print(json.dumps(new.get("hooks", {}), ensure_ascii=False, indent=2))
        return 0
    backup = write(path, new, original)
    print("%s 함 · %s%s" % ("설치" if a.what == "install" else "제거", path, (" · 복사본 " + backup) if backup else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
