#!/usr/bin/env python3
"""(change 보드 v1.8.1) 이미 「버림」인 change 의 작업 트리 · 가지를 한꺼번에 정리 — 기본은 목록만(dry-run).

  sweep-dropped.py              버림 change 가운데 작업 트리가 남은 것: key · 작업 트리 · 크기 · 안전 확인 결과
  sweep-dropped.py --apply      같은 길(보관본 14일 → 안전 확인 → 작업 트리 · 로컬 가지 · 원격 가지 → 흔적)로 지운다
  sweep-dropped.py --done       끝난(종료) 작업 트리: 저장소마다 끝난 수 · 지울 것 · 미룰 것 · 크기(수집기가 회차마다 하는 정리)
  sweep-dropped.py --done --apply   그 정리를 지금 한 번 돈다

읽는 것: 수집기 스냅숏(CHANGEBOARD_STATE_DIR/snapshot.json) · repos.json · 각 저장소의 git worktree 목록 · lsof · ps.
--apply 는 수집기 회차 잠금을 잡고 한다.
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "collector"))
from changeboard import config, discard  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description="버림 · 끝난 작업 트리 정리(기본은 목록만)")
    ap.add_argument("--apply", action="store_true", help="목록이 아니라 실제로 지운다(보관본 14일)")
    ap.add_argument("--done", action="store_true", help="버림 대신 끝난(종료) 작업 트리 — 저장소마다 최근 N개만")
    ap.add_argument("--no-size", action="store_true", help="크기를 재지 않음(du 가 오래 걸릴 때)")
    args = ap.parse_args(argv)
    snap = discard.load_json(config.SNAPSHOT_FILE, None)
    if not snap:
        print("스냅숏이 없음 — 수집기를 한 번 돌린 뒤에 다시(%s)" % config.SNAPSHOT_FILE)
        return 1
    repos = config.load_repos()
    changes = snap.get("changes") or []
    now = time.time()
    print("스냅숏 %s · change %d건" % (snap.get("generatedAt"), len(changes)))
    fn = discard.done_report if args.done else discard.sweep
    if not args.apply:
        fn(repos, changes, now, apply=False, sizes=not args.no_size)
        return 0
    with discard.collector_lock():
        fn(repos, changes, now, apply=True, sizes=not args.no_size, log=print)
    return 0


if __name__ == "__main__":
    sys.exit(main())
