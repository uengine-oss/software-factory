#!/usr/bin/env python3
"""피드백으로 「구현 중」에 돌아간 change 를, 그 피드백이 질문이었을 때 원래 검수 요청 시각 그대로 「검수 대기」로 되돌린다.

  feedback-undo.py                                   지금 돌아가 있는 change 와 걸린 피드백을 보인다
  feedback-undo.py <약칭/이름> [--pick N] [--by 이름]   그 피드백 하나를 취소한다(걸린 것이 여럿이면 --pick)

고칠 것을 이미 고쳤으면 쓰지 않는다 — review-request.sh 로 검수를 다시 요청한다. 답은 먼저 카드에 남긴다.
record.md 는 건드리지 않는다. 다음 회차(1분 안)에 카드가 옮겨 간다. 끝 코드: 0 됨 · 1 되돌릴 것이 없음 · 2 골라야 함 · 인자 틀림.
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "collector"))
from changeboard import config, events, returns  # noqa: E402
from changeboard.sheet import load_json, save_json  # noqa: E402


def lines(entries, request):
    return ["  %d) %s · %s" % (i, e["at"], e.get("by") or "?") for i, e in enumerate(returns.live(entries, request), 1)]


def main(argv=None):
    p = argparse.ArgumentParser(description="질문이었던 피드백을 취소해 검수 대기로 되돌림")
    p.add_argument("key", nargs="?", help="<약칭>/<이름>")
    p.add_argument("--pick", type=int, help="걸린 피드백이 여럿일 때 몇째 것인지(1부터)")
    p.add_argument("--by", default="오케스트레이터")
    a = p.parse_args(argv)
    cards = {c["key"]: c for c in (load_json(config.SNAPSHOT_FILE, {}) or {}).get("changes") or []}
    with events.ActionsLock():
        ev = load_json(config.events_file(), {}) or {}
        book = returns.book_of(ev)
        ask = lambda k: (cards.get(k) or {}).get("reviewRequest")
        if not a.key:
            for k in sorted(book):
                on = lines(book[k], ask(k))
                if on:
                    print("%s\n%s" % (k, "\n".join(on)))
            return 0
        on = returns.live(book.get(a.key), ask(a.key))
        try:
            e = returns.undo(on, ask(a.key), a.by, time.time(), a.pick)
        except ValueError as x:
            print("%s: %s" % (a.key, x), file=sys.stderr)
            print("\n".join(lines(on, ask(a.key))), file=sys.stderr)
            return 2 if on else 1
        save_json(config.events_file(), ev)
    left = len(on) - 1
    print("%s: %s 피드백을 질문으로 침 — %s" % (a.key, e["at"], "아직 걸린 피드백 %d개가 있어 구현 중 그대로" % left if left else "다음 회차에 검수 대기로"))
    c = cards.get(a.key) or {}
    if not left and not ask(a.key) and (c.get("pr") or {}).get("state") != "OPEN":
        print("알림: record.md 에 검수 요청 줄이 없음 — 검수 대기로 오려면 review-request.sh 로 다시 요청", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
