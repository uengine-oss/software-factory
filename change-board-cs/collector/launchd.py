#!/usr/bin/env python3
"""1분마다 수집기를 돌리는 launchd 작업(라벨 local.changeboard.collector — 옛 수신기와 별개).

  python3 collector/launchd.py install     plist 를 쓰고 올림(이 파일 옆 collect.py 를 가리킴)
  python3 collector/launchd.py uninstall   내리고 plist 를 지움
  python3 collector/launchd.py status      올라 있는지 · 마지막 종료 코드 · 스냅숏 나이 · 로그 끝
"""
import json
import os
import plistlib
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from changeboard import config  # noqa: E402

LABEL = config.LAUNCHD_LABEL     # local.changeboard.collector
PLIST = os.path.expanduser("~/Library/LaunchAgents/%s.plist" % LABEL)
PYTHON = "/usr/bin/python3"
COLLECT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "collect.py")


def _domain():
    return "gui/%d" % os.getuid()


def _launchctl(*args):
    return subprocess.run(["launchctl"] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def plist_dict():
    return {
        "Label": LABEL,
        "ProgramArguments": [PYTHON, "-W", "ignore", COLLECT],
        "StartInterval": 60,
        "RunAtLoad": True,
        # Background · LowPriorityIO 로 두면 GitHub 을 읽는 회차가 4초 → 18초로 늘어 Standard + nice 5 로 둔다
        "ProcessType": "Standard",
        "Nice": 5,
        "WorkingDirectory": os.path.dirname(COLLECT),
        "StandardOutPath": config.LAUNCHD_OUT,
        "StandardErrorPath": config.LAUNCHD_OUT,
        "EnvironmentVariables": {
            "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
            "HOME": config.HOME,
            "CHANGEBOARD_DOMAIN": config.DOMAIN,
            "LANG": "ko_KR.UTF-8",
            "PYTHONDONTWRITEBYTECODE": "1",
        },
    }


def install():
    config.ensure_dirs()
    os.makedirs(os.path.dirname(PLIST), exist_ok=True)
    if os.path.exists(PLIST):
        _launchctl("bootout", "%s/%s" % (_domain(), LABEL))
    with open(PLIST, "wb") as f:
        plistlib.dump(plist_dict(), f)
    r = _launchctl("bootstrap", _domain(), PLIST)
    if r.returncode != 0:
        print("올리기 실패: %s" % r.stderr.strip())
        return 1
    print("올림: %s → %s (1분마다)" % (LABEL, COLLECT))
    return 0


def uninstall():
    r = _launchctl("bootout", "%s/%s" % (_domain(), LABEL))
    if os.path.exists(PLIST):
        os.remove(PLIST)
    print("내림: %s%s" % (LABEL, "" if r.returncode == 0 else " (올라 있지 않았음)"))
    return 0


def status():
    r = _launchctl("print", "%s/%s" % (_domain(), LABEL))
    if r.returncode != 0:
        print("%s: 올라 있지 않음 (plist %s)" % (LABEL, "있음" if os.path.exists(PLIST) else "없음"))
    else:
        keep = ("state =", "runs =", "last exit code", "run interval", "program =")
        for line in r.stdout.splitlines():
            s = line.strip()
            if any(s.startswith(k) for k in keep):
                print("  " + s)
        print("%s: 올라 있음 · plist %s" % (LABEL, PLIST))
    try:
        with open(config.SNAPSHOT_FILE, encoding="utf-8") as f:
            snap = json.load(f)
        age = time.time() - os.path.getmtime(config.SNAPSHOT_FILE)
        print("스냅숏: %d건 · %s · %d초 전" % (len(snap.get("changes", [])), snap.get("generatedAt"), age))
    except (OSError, ValueError):
        print("스냅숏: 없음")
    try:
        with open(config.SHEET_FILE, encoding="utf-8") as f:
            print("시트: %s" % json.load(f).get("url"))
    except (OSError, ValueError):
        print("시트: 아직 없음")
    try:
        with open(config.LOG_FILE, encoding="utf-8") as f:
            tail = f.readlines()[-3:]
        print("로그 끝:\n" + "".join("  " + x for x in tail).rstrip())
    except OSError:
        pass
    return 0


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "status"
    fn = {"install": install, "uninstall": uninstall, "status": status}.get(cmd)
    if not fn:
        print(__doc__)
        return 2
    return fn()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
