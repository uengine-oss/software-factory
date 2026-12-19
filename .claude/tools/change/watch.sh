#!/bin/bash
# change 보드 감시 — 오케스트레이터(채팅 세션)가 회차 시작에 백그라운드로 띄워 둔다(Claude Code 의 Monitor · 백그라운드 명령).
# 한 줄씩 찍는다:
#   change 보드: <종류> <key> — <처리 결과>[ · 글: <앞 300자>]   ← 수집기가 inbox.jsonl 에 남긴 사건(대시보드에서 누른 것)
#   change 수집기: <오류 줄>                                       ← collector.log 의 오류 · 실패
# 종류: propose(새 요청) · approve · plan-approved(구현 시작) · reject · accept(진행 · 병합 · 멈춤) · drop · feedback · hold · unhold
# 상태 폴더는 수집기 config 를 따른다(환경 변수 > 작업 공간 .env 의 CHANGEBOARD_STATE_DIR > <작업 공간>/.change-board/state).
#   bash .claude/tools/change/watch.sh            지금부터 새 줄만
#   bash .claude/tools/change/watch.sh --since N  inbox 의 마지막 N 줄부터(놓친 사건 다시 보기)
#   bash .claude/tools/change/watch.sh --once [--since N]  지금까지 쌓인 것만 찍고 끝냄(기본 N=20 · 수집기 오류는 최근 200줄에서)
#        — headless(`claude -p`) · 한 번에 끝나는 회차용. 끝나지 않는 감시를 띄우면 그 회차가 끝나지 않는다.
set -u
. "$(dirname "$0")/_env.sh"
SINCE=0; ONCE=0
while [ $# -gt 0 ]; do
  case "$1" in
    --since) SINCE="${2:-0}"; shift 2 ;;
    --once) ONCE=1; [ "$SINCE" = 0 ] && SINCE=20; shift ;;
    *) shift ;;
  esac
done
STATE="$(python3 -c 'import os,sys; sys.path.insert(0, os.path.dirname(sys.argv[1])); from changeboard import config; print(config.STATE_DIR)' "$CHANGEBOARD_COLLECT" 2>/dev/null)"
[ -n "$STATE" ] || { echo "change 보드 상태 폴더를 찾지 못함(수집기 $CHANGEBOARD_COLLECT)" >&2; exit 2; }
mkdir -p "$STATE"
touch "$STATE/inbox.jsonl" "$STATE/collector.log"
echo "감시: $STATE (inbox.jsonl · collector.log)$([ $ONCE = 1 ] && echo " — 한 번만(--once)")"
FOLLOW="-F"; [ $ONCE = 1 ] && FOLLOW=""
fmt() { python3 -u -c '
import json, sys
for line in sys.stdin:
    try:
        d = json.loads(line)
    except ValueError:
        continue
    t = (" · 글: " + str(d["text"])[:300].replace("\n", " ")) if d.get("text") else ""
    fp = (" · fp=" + d["fp"]) if d.get("kind") == "propose" and d.get("fp") else ""
    print("change 보드: %s %s — %s%s%s" % (d.get("kind") or "", d.get("key") or "", d.get("result") or "", fp, t), flush=True)
'; }
errs() { grep --line-buffered -E "오류|Traceback|실패|Error" \
  | grep --line-buffered -v -E "git status: 시간 초과|앞 자료를 씀|앞 결과 유지" | sed -u "s/^/change 수집기: /"; }
if [ $ONCE = 1 ]; then
  tail -n "$SINCE" "$STATE/inbox.jsonl" 2>/dev/null | fmt
  tail -n 200 "$STATE/collector.log" 2>/dev/null | errs
  exit 0
fi
tail -n "$SINCE" $FOLLOW "$STATE/inbox.jsonl" 2>/dev/null | fmt &
tail -n 0 $FOLLOW "$STATE/collector.log" 2>/dev/null | errs &
trap 'kill $(jobs -p) 2>/dev/null' EXIT INT TERM
wait
