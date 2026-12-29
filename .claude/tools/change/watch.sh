#!/bin/bash
# change 보드 감시 — 오케스트레이터(채팅 세션)가 회차 시작에 백그라운드로 띄워 둔다(Claude Code 의 Monitor · 백그라운드 명령).
# 한 줄씩 찍는다:
#   change 보드: <종류> <key> — <처리 결과>[ · 글: <앞 300자>]   ← 수집기가 inbox.jsonl 에 남긴 사건(대시보드에서 누른 것)
#   change 수집기: <오류 줄>                                       ← collector.log 의 오류 · 실패
#   병합 실패 점검: <N>건 — …                                      ← 감시를 켤 때 한 번(main 을 합쳐 다시 Accept 할 것)
#   질문 동기화: <N>건을 올림 — …                                   ← 채팅에만 남은 물음을 승인 요청에 올렸을 때(켰을 때만)
# 종류: propose(새 요청) · approve · plan-approved(구현 시작) · reject · accept(진행 · 병합 · 멈춤) · drop · feedback · hold · unhold ·
#       answer(승인 요청의 답) · qa · qa-ask(카드에서 물은 것) · research · video · marketing · scout
# 상태 폴더는 수집기 config 를 따른다(환경 변수 > 작업 공간 .env 의 CHANGEBOARD_STATE_DIR > <작업 공간>/.change-board/state).
#   bash .claude/tools/change/watch.sh            지난 감시가 본 다음 줄부터(처음이면 지금부터) — 다시 켜는 사이에 들어온 사건을 놓치지 않는다
#   bash .claude/tools/change/watch.sh --since N  inbox 의 마지막 N 줄부터(놓친 사건 다시 보기)
#   bash .claude/tools/change/watch.sh --once [--since N]  지금까지 쌓인 것만 찍고 끝냄(기본 N=20 · 수집기 오류는 최근 200줄에서)
#        — headless(`claude -p`) · 한 번에 끝나는 회차용. 끝나지 않는 감시를 띄우면 그 회차가 끝나지 않는다. 본 자리는 옮기지 않는다.
# 질문 동기화(change-board/tools/pending-asks.py)는 모델을 부르므로 .env 의 CHANGEBOARD_ASK_SYNC=on 일 때만 10분마다 돈다.
set -u
. "$(dirname "$0")/_env.sh"
SINCE=""; ONCE=0; MAX_CATCHUP=50
while [ $# -gt 0 ]; do
  case "$1" in
    --since) SINCE="${2:-0}"; shift 2 ;;
    --once) ONCE=1; shift ;;
    *) shift ;;
  esac
done
STATE="$(python3 -c 'import os,sys; sys.path.insert(0, os.path.dirname(sys.argv[1])); from changeboard import config; print(config.STATE_DIR)' "$CHANGEBOARD_COLLECT" 2>/dev/null)"
[ -n "$STATE" ] || { echo "change 보드 상태 폴더를 찾지 못함(수집기 $CHANGEBOARD_COLLECT)" >&2; exit 2; }
mkdir -p "$STATE"
INBOX="$STATE/inbox.jsonl"; SEEN="$STATE/.watch-seen"
touch "$INBOX" "$STATE/collector.log"
echo "감시: $STATE (inbox.jsonl · collector.log)$([ $ONCE = 1 ] && echo " — 한 번만(--once)")"
count() { wc -l < "$INBOX" | tr -d ' '; }
total=$(count)
if [ -z "$SINCE" ]; then
  if [ $ONCE = 1 ]; then SINCE=20
  else
    seen=$total; [ -f "$SEEN" ] && seen="$(cat "$SEEN" 2>/dev/null)"
    case "$seen" in ''|*[!0-9]*) seen=$total ;; esac
    SINCE=$(( total - seen )); [ $SINCE -lt 0 ] && SINCE=0      # 누가 inbox 를 줄였으면 지금부터
    if [ $SINCE -gt $MAX_CATCHUP ]; then echo "change 보드: 놓친 사건 ${SINCE}줄 — 마지막 ${MAX_CATCHUP}줄만 보임(앞부분은 inbox.jsonl)"; SINCE=$MAX_CATCHUP
    elif [ $SINCE -gt 0 ]; then echo "change 보드: (지난 감시 뒤 놓친 사건 ${SINCE}줄부터 다시 보임)"; fi
  fi
fi
fmt() { python3 -u -c '
import json, sys
for line in sys.stdin:
    try:
        d = json.loads(line)
    except ValueError:
        continue
    t = (" · 글: " + str(d["text"])[:300].replace("\n", " ")) if d.get("text") else ""
    fp = (" · fp=" + d["fp"]) if d.get("kind") == "propose" and d.get("fp") else ""
    who = d.get("key") or d.get("id") or ""
    res = d.get("result") or d.get("decision") or ""
    if d.get("kind") == "answer":
        res = "%s — %s" % (d.get("decision") or "", d.get("title") or "")
        if d.get("held"): res += " · 보류 중 — 보류를 풀면 처리"
    if d.get("kind") == "propose" and d.get("scout"):
        res += " · 조사 %s 채택(%s)" % (d["scout"], "데모 · 예제" if d.get("scoutAs") == "demo" else "새 기능")
    if d.get("kind") == "scout" and d.get("items"):
        res += " · 항목 " + ", ".join(d["items"][:5])
    if d.get("kind") == "qa-ask":
        res += " · %s 은 작업 지시가 아님 — qa.sh start/answer 로 답" % (d.get("qa") or "질문")
    print("change 보드: %s %s — %s%s%s" % (d.get("kind") or "", who, res, fp, t), flush=True)
'; }
errs() { grep --line-buffered -E "오류|Traceback|실패|Error" \
  | grep --line-buffered -v -E "git status: 시간 초과|앞 자료를 씀|앞 결과 유지" | sed -u "s/^/change 수집기: /"; }
stuck() { python3 - "$STATE/snapshot.json" <<'PY' 2>/dev/null || true
import json, sys
try:
    with open(sys.argv[1], encoding="utf-8") as f:
        s = json.load(f)
except (OSError, ValueError):
    sys.exit(0)
rows = []
for c in s.get("changes") or []:
    if c.get("stage") != "병합 실패":
        continue
    pr, act = c.get("pr") or {}, c.get("action") or {}
    why = (act.get("result") or "").split(" — ")[0] if act.get("kind") == "accept" else ""
    rows.append("%s(PR #%s%s)" % (c.get("key"), pr.get("number", "-"), (" · " + why[:40]) if why else ""))
if rows:
    print("병합 실패 점검: %d건 — %s" % (len(rows), " · ".join(rows)))
PY
}
stuck
if [ $ONCE = 1 ]; then
  tail -n "$SINCE" "$INBOX" 2>/dev/null | fmt
  tail -n 200 "$STATE/collector.log" 2>/dev/null | errs
  exit 0
fi
echo $$ > "$STATE/.watch-pid"                 # check.sh 가 이 작업 공간의 감시만 알아보게
trap 'kill $(jobs -p) 2>/dev/null; rm -f "$STATE/.watch-pid"' EXIT INT TERM
[ -f "$SEEN" ] || echo "$total" > "$SEEN"
(
  # 본 자리는 30초 늦게 적는다(그 사이 tail 이 이미 찍은 줄만 「봄」으로) — 다시 켤 때 조금 겹쳐 보일 뿐 빠지지 않는다.
  prev=$total
  while kill -0 $$ 2>/dev/null; do          # 감시가 강제로 꺼지면 이것도 끝난다
    sleep 30
    kill -0 $$ 2>/dev/null || break
    echo "$prev" > "$SEEN.tmp" && mv "$SEEN.tmp" "$SEEN"
    prev=$(count)
  done
) &
ASKS="${CHANGEBOARD_PENDING_ASKS:-$CHANGEBOARD_ROOT/tools/pending-asks.py}"
if [ "${CHANGEBOARD_ASK_SYNC:-off}" = on ] && [ -f "$ASKS" ]; then
  (
    p=""
    trap '[ -n "$p" ] && kill "$p" 2>/dev/null; exit 0' INT TERM
    while kill -0 $$ 2>/dev/null; do
      python3 -u "$ASKS" --every "${PENDING_ASKS_EVERY:-600}" --watch-pid $$ 2>/dev/null &
      p=$!; wait "$p"
      sleep 60 &
      p=$!; wait "$p"
    done
  ) &
fi
tail -n "$SINCE" -F "$INBOX" 2>/dev/null | fmt &
tail -n 0 -F "$STATE/collector.log" 2>/dev/null | errs &
wait
