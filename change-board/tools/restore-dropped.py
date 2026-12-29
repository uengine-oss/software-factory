#!/usr/bin/env python3
"""(change 보드 v1.8.1) 지운 작업 트리를 보관본(14일)에서 되살린다.

  restore-dropped.py --list                 보관본 목록(폴더 · key · 가지 · 남은 날 · 크기)
  restore-dropped.py <key|보관본 폴더>       bundle 로 가지를 되살리고 git worktree add → 커밋 안 한 변경(패치) · 추적 안 된 파일
                                            (2026-12-19) 아직 지우지 못한 버림(정리 남음 — 보관본 없음)이면 버림 흔적만 푼다
  restore-dropped.py <key|폴더> --dry-run   할 일만

원격 가지는 되살리지 않는다(필요하면 사람이 push). 되살린 작업 트리는 끝난 작업 트리 정리에서 빠진다(cleanup.json pins).
보관본: CHANGEBOARD_STATE_DIR(기본 <작업 공간>/.change-board/state)/discarded/<저장소>-<이름>-<시각>/
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "collector"))
from changeboard import discard  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description="보관본에서 작업 트리 되살리기")
    ap.add_argument("target", nargs="?", help="change key(예: app/foo) 또는 보관본 폴더")
    ap.add_argument("--list", action="store_true", help="보관본 목록")
    ap.add_argument("--dry-run", action="store_true", help="할 일만 보인다")
    args = ap.parse_args(argv)
    if args.list or not args.target:
        discard.list_backups(time.time())
        return 0
    if args.dry_run:
        return discard.restore(args.target, dry_run=True)
    with discard.collector_lock():
        return discard.restore(args.target)


if __name__ == "__main__":
    sys.exit(main())
