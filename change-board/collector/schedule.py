#!/usr/bin/env python3
"""수집기를 1분마다 돌리는 주기 실행 — 운영체제마다 알맞은 방법(macOS launchd · Linux systemd 사용자 타이머 또는 crontab ·
Windows 작업 스케줄러). 옛 이름 collector/launchd.py 도 같은 명령이다.

  python3 collector/schedule.py install [--via launchd|systemd|cron|schtasks] [--print]
  python3 collector/schedule.py uninstall
  python3 collector/schedule.py status
  python3 collector/schedule.py run [--env <파일>]   한 회차(작업 스케줄러가 부름)
  python3 collector/schedule.py loop                  이 창이 열려 있는 동안 1분마다(주기 실행이 없는 곳)

(Windows 는 python3 대신 python 또는 py -3.) 자세히: collector/changeboard/scheduler.py 머리.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

if __name__ == "__main__" and sys.argv[1:2] == ["run"] and "--env" in sys.argv[2:-1]:
    # install 때 적어 둔 CHANGEBOARD_* 를(이미 있는 이름은 그대로) config 가 경로를 정하기 전에 올린다
    import json
    try:
        with open(sys.argv[sys.argv.index("--env") + 1], encoding="utf-8") as f:
            for k, v in (json.load(f) or {}).items():
                if isinstance(v, str) and k not in os.environ:
                    os.environ[k] = v
    except (OSError, ValueError):
        pass

from changeboard import scheduler  # noqa: E402

if __name__ == "__main__":
    sys.exit(scheduler.main(sys.argv))
