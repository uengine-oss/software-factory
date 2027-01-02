#!/bin/bash
# change 보드 감시 — 오케스트레이터(채팅 세션)가 회차 시작에 백그라운드로 띄워 둔다(Claude Code 의 Monitor · 백그라운드 명령).
# 한 줄씩 찍는다:
#   change 보드: <종류> <key> — <처리 결과>[ · 글: <앞 300자>]   ← 수집기가 inbox.jsonl 에 남긴 사건(대시보드에서 누른 것)
#   change 수집기: <오류 줄>                                       ← collector.log 의 오류 · 실패
#   병합 실패 점검: <N>건 — …                                      ← 감시를 켤 때 한 번(main 을 합쳐 다시 Accept 할 것)
#   음성: <번호> — <글>[ · 검토: … · 묶음 <폴더>]                  ← AI CTO(선택)에서 되읽고 확인받은 일 · 표시한 장면(voice-inbox.jsonl)
#   음성 글: <번호> — <글>[ · 검토: …][ · 붙인 것: …]              ← AI CTO 「음성 입력」의 원문 그대로 — 질문인지 일인지는 읽고 정한다
#   음성 질문: <번호> — <글>                                       ← AI CTO 가 답하지 못해 넘긴 질문
#   음성 논의 기록: <번호> — <change> — <제목>                      ← 아키텍처 논의. 일도 질문도 아님
#   질문 동기화: <N>건을 올림 — …                                   ← 채팅에만 남은 물음을 승인 요청에 올렸을 때(켰을 때만)
#   루프: 알릴 것 1건(<key>) · 답이 온 초안 1건(<번호>) …            ← 학습용 회사(선택)를 켰을 때만. 10분마다 보고 달라졌을 때만 찍음 — growth-loop 스킬
# 종류: propose(새 요청) · approve · plan-approved(구현 시작) · reject · accept(진행 · 병합 · 멈춤) · drop · feedback · hold · unhold ·
#       answer(승인 요청의 답) · qa · qa-ask(카드에서 물은 것) · research · video · marketing · scout
# 상태 폴더는 수집기 config 를 따른다(환경 변수 > 작업 공간 .env 의 CHANGEBOARD_STATE_DIR > <작업 공간>/.change-board/state).
#   bash .claude/tools/change/watch.sh            지난 감시가 본 다음 줄부터(처음이면 지금부터) — 다시 켜는 사이에 들어온 사건을 놓치지 않는다
#   bash .claude/tools/change/watch.sh --since N  inbox 의 마지막 N 줄부터(놓친 사건 다시 보기)
#   bash .claude/tools/change/watch.sh --once [--since N]  지금까지 쌓인 것만 찍고 끝냄(기본 N=20 · 수집기 오류는 최근 200줄에서)
#        — headless(`claude -p`) · 한 번에 끝나는 회차용. 끝나지 않는 감시를 띄우면 그 회차가 끝나지 않는다. 본 자리는 옮기지 않는다.
# 루프 살핌(change-board/loop/loop.py due)은 파일만 읽고 모델을 부르지 않는다.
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
VINBOX="$STATE/voice-inbox.jsonl"; VSEEN="$STATE/.watch-voice-seen"      # AI CTO 를 켜지 않았으면 파일이 없고, 아무 줄도 보이지 않는다
touch "$INBOX" "$STATE/collector.log"
echo "감시: $STATE (inbox.jsonl · collector.log)$([ $ONCE = 1 ] && echo " — 한 번만(--once)")"
count() { wc -l < "$INBOX" | tr -d ' '; }
vcount() { [ -f "$VINBOX" ] && wc -l < "$VINBOX" | tr -d ' ' || echo 0; }
total=$(count); vtotal=$(vcount)
VSINCE=$SINCE
if [ -z "$VSINCE" ]; then
  if [ $ONCE = 1 ]; then VSINCE=20
  else
    vseen=0; [ -f "$VSEEN" ] && vseen="$(cat "$VSEEN" 2>/dev/null)"
    case "$vseen" in ''|*[!0-9]*) vseen=$vtotal ;; esac
    VSINCE=$(( vtotal - vseen )); [ $VSINCE -lt 0 ] && VSINCE=0; [ $VSINCE -gt $MAX_CATCHUP ] && VSINCE=$MAX_CATCHUP
  fi
fi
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
vfmt() { VINBOX="$STATE/voice-inbox.jsonl" python3 -u -c '
import json, os, shlex, sys
LINE_MAX = 1500  # 한 줄이 이보다 길면 앞부분과 전체를 읽는 명령만
def full(vid):
    return "전체 읽기: grep -F %s %s | tail -1 | python3 -m json.tool --no-ensure-ascii" % (shlex.quote("\"id\": \"%s\"" % vid), shlex.quote(os.environ.get("VINBOX") or ""))
def one(x):
    return " ".join(str(x or "").split())
for line in sys.stdin:
    try:
        d = json.loads(line)
    except ValueError:
        continue
    if not isinstance(d, dict) or not d.get("id"):
        continue
    kind = str(d.get("kind") or "")
    if kind.startswith("discussion"):  # 아키텍처 논의 기록 — 일도 질문도 아님
        x = d.get("discussion") if isinstance(d.get("discussion"), dict) else {}
        if kind == "discussion-removed":
            print("음성 논의 기록 지움: %s — %s(%s) · record.md 에 넣었으면 빼기" % (d["id"], one(x.get("ref")), one(x.get("change"))), flush=True)
        else:
            print("음성 논의 기록: %s — %s — %s · %s마디(%s~%s) · 파일 %s · 누가: %s" % (
                d["id"], one(x.get("change")), one(x.get("title"))[:200], x.get("turns"), one(x.get("from")), one(x.get("to")), one(x.get("file")), one(d.get("who"))), flush=True)
        continue
    raw = d.get("raw") is True
    text = str(d.get("text") or "").replace("\n", " ")[:1000 if raw else 300]
    heard = str(d.get("heard") or "").replace("\n", " ")[:200]
    extra = (" · 받아쓴 말: 「%s」" % heard) if heard and heard != text else ""
    who = (" · 누가: %s" % d["who"]) if d.get("who") else ""
    head = "음성 글" if raw else ("음성 질문" if d.get("kind") == "question" else "음성")
    if raw:
        who += " · 입력: %s" % ("말(받아쓰기)" if d.get("via") == "voice" else "글")
    sc = d.get("screen") if isinstance(d.get("screen"), dict) else {}
    if sc.get("label"):
        who += " · 화면: %s" % one(sc["label"])
    said = [x for x in d.get("said") or [] if isinstance(x, dict) and x.get("text")]
    if said:  # 앞단의 기록에서 온 사람 말 전부 — 엔진이 정리한 글보다 먼저 보인다
        words = " / ".join("[%s%s] %s" % (one(x.get("at")), " · 그만둔 일" if x.get("dropped") else "", one(x["text"])) for x in said)
        cut = d.get("saidCut") if isinstance(d.get("saidCut"), dict) else None
        if cut:
            words = "(길어서 앞의 %s마디 · %s자 빠짐) " % (cut.get("turns"), cut.get("chars")) + words
        text2 = "원래 말(%d마디): %s" % (len(said), words)
        extra = " · AI CTO 정리: %s" % one(d.get("text"))
        if d.get("added"):
            extra += " · AI CTO 가 덧붙임(사람 말 아님): %s" % one(d["added"])
        if d.get("prev"):
            who += " · 앞줄: %s" % one(d["prev"])
        if len(text2) + len(extra) > LINE_MAX:
            who += " · " + full(d["id"])
            extra = extra[:LINE_MAX // 2]
            text2 = text2[:LINE_MAX - len(extra)] + " …(줄임)"
        text = text2
    ps = [x for x in d.get("pictures") or [] if isinstance(x, dict) and x.get("name")]
    if ps:  # 띄운 그림을 보며 한 말 — 고칠 점이면 review-feedback 으로 그 change 의 피드백에 넣는다
        who += " · 띄운 그림: %s · 피드백이면: change-board/voice/bin/review-feedback %s%s" % (", ".join("%s 「%s」" % (one(x.get("change")), one(x["name"])) for x in ps[:4]), d["id"], " --take" if raw else "")
    at = [x for x in d.get("attachments") or [] if isinstance(x, dict) and x.get("name")]
    if at:  # 질문에 붙인 그림 · 파일(표시했으면 표시한 그림)
        who += " · 붙인 것: %s" % ", ".join(one(x["name"])[:80] + ("(표시함)" if x.get("marked") else "") for x in at[:6])
    rv = d.get("review") if isinstance(d.get("review"), dict) else None
    if rv:  # 판서 · 말로 짚은 장면 — 시점 · 합성 그림 · 묶음 폴더
        ms = [m for m in rv.get("moments") or [] if isinstance(m, dict)]
        ats = ", ".join("%s %s" % (m.get("id") or "", m.get("at") or "") for m in ms[:6])
        who += " · 검토: %s %s %d장면(%s) · 묶음 %s" % (rv.get("change") or "", rv.get("label") or "영상", len(ms), ats, rv.get("bundle") or "")
    print("%s: %s — %s%s%s" % (head, d["id"], text, extra, who), flush=True)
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
LOOP="$CHANGEBOARD_ROOT/loop/loop.py"
loop_due() { [ -d "$CHANGE_WS_ROOT/company" ] && [ -f "$LOOP" ] && python3 "$LOOP" due --line 2>/dev/null || true; }
stuck
if [ $ONCE = 1 ]; then
  tail -n "$SINCE" "$INBOX" 2>/dev/null | fmt
  [ -f "$VINBOX" ] && tail -n "$VSINCE" "$VINBOX" 2>/dev/null | vfmt
  loop_due
  tail -n 200 "$STATE/collector.log" 2>/dev/null | errs
  exit 0
fi
echo $$ > "$STATE/.watch-pid"                 # check.sh 가 이 작업 공간의 감시만 알아보게
trap 'kill $(jobs -p) 2>/dev/null; rm -f "$STATE/.watch-pid"' EXIT INT TERM
[ -f "$SEEN" ] || echo "$total" > "$SEEN"
[ -f "$VSEEN" ] || echo "$(( vtotal - VSINCE ))" > "$VSEEN"
(
  # 본 자리는 30초 늦게 적는다(그 사이 tail 이 이미 찍은 줄만 「봄」으로) — 다시 켤 때 조금 겹쳐 보일 뿐 빠지지 않는다.
  prev=$total; vprev=$vtotal
  while kill -0 $$ 2>/dev/null; do          # 감시가 강제로 꺼지면 이것도 끝난다
    sleep 30
    kill -0 $$ 2>/dev/null || break
    echo "$prev" > "$SEEN.tmp" && mv "$SEEN.tmp" "$SEEN"
    echo "$vprev" > "$VSEEN.tmp" && mv "$VSEEN.tmp" "$VSEEN"
    prev=$(count); vprev=$(vcount)
  done
) &
(
  said=""; p=""; left=0                         # 켠 뒤 처음 한 번은 남은 것을 모두 알리고, 그 뒤로는 달라졌을 때만
  trap '[ -n "$p" ] && kill "$p" 2>/dev/null; exit 0' INT TERM
  while kill -0 $$ 2>/dev/null; do              # 30초씩 나누어 쉰다 — 감시가 강제로 꺼지면 이것도 곧 끝나게
    if [ "$left" -le 0 ]; then
      line="$(loop_due)"
      [ -n "$line" ] && [ "$line" != "$said" ] && printf '%s\n' "$line"
      said="$line"; left="${LOOP_DUE_EVERY:-600}"
    fi
    nap=$(( left < 30 ? left : 30 )); left=$(( left - nap ))
    sleep "$nap" &
    p=$!; wait "$p"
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
tail -n "$VSINCE" -F "$VINBOX" 2>/dev/null | vfmt &
tail -n 0 -F "$STATE/collector.log" 2>/dev/null | errs &
wait
