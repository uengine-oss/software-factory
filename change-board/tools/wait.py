#!/usr/bin/env python3
"""(change 보드 v1.30) change 사이의 기다림을 적고 푼다 — 앞 change 의 설계 승인 · 병합을 기다리는 change.

  python3 tools/wait.py list [--all]                          열린 기다림 · 영향 알림(--all 은 풀린 것도 30일)
  python3 tools/wait.py add <key> --on <앞 key> --until design|merge --why "<까닭>" [--what "<무엇이 바뀌나>"]
  python3 tools/wait.py notify <key> --on <앞 key> --why "<까닭>" [--what …]    멈추지 않고 영향만 알림
  python3 tools/wait.py release <key|W-번호> [--on <앞 key>] --why "<까닭>"      기다림을 푼다
  python3 tools/wait.py release --on <앞 key> [--until design|merge] --why "…"   그 change 를 기다리던 것을 모두 푼다
                                                              (채팅에서 승인한 설계는 수집기가 모른다 — --until design 으로 이것을 부른다)

푼 기다림마다 inbox.jsonl 에 한 줄(kind wait)이 남아 감시(watch.sh)에 보인다. 조건이 이뤄지면 수집기가 저절로 푼다 — 이 명령은 그 밖의 때.
이미 검수 대기인 change 를 멈추기 · 서로 기다리는 고리 · 끝난 change · 보드가 모르는 change 는 거절한다(종료 코드 2). 파일이 깨졌으면 1.
사람이 누른 「보류」와는 따로다. 상태 폴더: CHANGEBOARD_STATE_DIR(기본 <상태 폴더>)의 waits.json.
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "collector"))

from changeboard import config, waits, walls  # noqa: E402
from changeboard.sheet import load_json  # noqa: E402


def snapshot_changes():
    return {c["key"]: c for c in (load_json(config.SNAPSHOT_FILE, {}) or {}).get("changes") or []}


def pair(changes, key, on):
    """기다리는 change · 앞 change — 보드가 알고, 한 기록에 함께 둬도 되는 것만."""
    for k in (key, on):
        if k not in changes:
            raise waits.Refused("보드가 모르는 change: %s (방금 만들었으면 1분 뒤 다시)" % k)
    if not walls.Walls(config.load_repos()).same_room(key, on):
        raise waits.Refused("고객 비공개 저장소의 change 는 다른 저장소의 change 와 한 기록에 두지 않음")
    return changes[key], changes[on]


def show(w):
    tail = "풀림 %s · %s" % (w["closedAt"], w.get("closedWhy")) if w.get("closedAt") else waits.STUCK_KO.get(w.get("stuck")) or ""
    return "%s %s %s — %s · %s · %s부터%s" % (w["id"], "대기" if w["mode"] == "wait" else "알림", w["change"], waits.phrase(w) if w["mode"] == "wait" else w["on"] + " 의 영향",
                                          w["why"], w["at"], (" · " + tail) if tail else "")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="wait.py", description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split("\n\n", 1)[1])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list")
    p.add_argument("--all", action="store_true")
    for name in ("add", "notify"):
        p = sub.add_parser(name)
        p.add_argument("key")
        p.add_argument("--on", required=True)
        p.add_argument("--until", choices=waits.UNTILS, required=name == "add", default="merge")
        p.add_argument("--why", required=True)
        p.add_argument("--what", default="")
        p.add_argument("--by", default="오케스트레이터")
    p = sub.add_parser("release")
    p.add_argument("target", nargs="?")
    p.add_argument("--on")
    p.add_argument("--until", choices=waits.UNTILS)
    p.add_argument("--why", required=True)
    p.add_argument("--by", default="오케스트레이터")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "list":
            rows = [w for _, w in sorted(waits.load()["waits"].items()) if a.all or waits.is_open(w)]
            print("\n".join(show(w) for w in rows) or "열린 기다림이 없음")
            return 0
        changes = snapshot_changes()
        if a.cmd == "release":
            if not (a.target or a.on):
                ap.error("풀 것을 key · 번호 · --on 으로")
            with waits.editing() as data:
                hit = [w for w in waits.open_of(data, on=a.on) if a.target in (None, w["id"], w["change"]) and a.until in (None, w["until"])]
                if not hit:
                    raise waits.Refused("그런 열린 기다림이 없음")
                for w in hit:
                    waits.close(data, w, a.by, a.why, time.time(), on=changes.get(w["on"]))
            print("\n".join(show(w) for w in hit))
            return 0
        me, on = pair(changes, a.key, a.on)
        with waits.editing() as data:
            w, _ = waits.add(data, me, on, a.until, a.why, a.by, time.time(), mode="wait" if a.cmd == "add" else "notify", what=a.what)
        print(show(w))
        if waits.needs_release(w):
            print("참고: " + waits.RELEASE_NOTE % a.on)
        return 0
    except waits.Refused as e:
        print("거절: %s" % e, file=sys.stderr)
        return 2
    except waits.Broken as e:
        print(str(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
