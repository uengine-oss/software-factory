#!/usr/bin/env python3
"""(옛 이름 — 그대로 쓸 수 있다) 1분마다 수집기를 돌리는 주기 실행. 이제 운영체제마다 알맞은 방법을 쓴다(collector/schedule.py 와 같음).

  python3 collector/launchd.py install     맥은 launchd plist(예전 그대로) · Linux 는 systemd 사용자 타이머(없으면 crontab) · Windows 는 작업 스케줄러
  python3 collector/launchd.py uninstall   내림
  python3 collector/launchd.py status      올라 있는지 · 마지막 종료 코드 · 스냅숏 나이 · 로그 끝
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from changeboard import config, scheduler  # noqa: E402

LABEL = config.LAUNCHD_LABEL
PLIST = scheduler.plist_path()
COLLECT = scheduler.COLLECT
plist_dict = scheduler.plist_dict


def main(argv):
    return scheduler.main(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
