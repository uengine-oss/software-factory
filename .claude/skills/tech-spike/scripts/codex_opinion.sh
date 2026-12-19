#!/bin/bash
# codex 독립 의견(tech-spike 스킬의 「codex 의견」 갈래) — 반대 의견 · 위험 · 대안 · 판정.
#
#   codex_opinion.sh <질문 · 맥락 md> <출력 md> [--cd <읽기만 할 폴더>] [--timeout <초, 기본 900>] [--model <모델>] [--effort <low|medium|high>]
#
# 맥락 md 에는 우려 · 질문 · 가설 · 판정 기준 · (있으면) 설계 발췌와 조사 결과 요약을 넣는다. 다른 갈래의 결론을 섞을지는
# 부르는 쪽이 정한다 — 1차(독립)는 결론 없이, 2차(교차 검토)는 「갈래별 결론 표」를 넣어 반론을 받는다(SKILL.md 「의견 조율」).
#
# 부르는 꼴(memory korean-polish-codex · 지시를 인자로 줄 때는 stdin 을 /dev/null 로 — 없으면 「Reading additional
# input from stdin」에서 멈춘다):
#   codex exec -m <모델> -s read-only --skip-git-repo-check --ephemeral -C <폴더> -o <마지막 답> "<지시 + 맥락>" < /dev/null
# --cd 를 주면 그 폴더(예: 스파이크 저장소)를 읽기 전용으로 볼 수 있게 한다. 안 주면 빈 임시 폴더(제품 저장소를 뒤지지 않게).
# 모델은 --model > 환경 변수 TECH_SPIKE_CODEX_MODEL(작업 공간 .env — 회사의 윤문 모델) > gpt-6-astra. codex 실행 파일은 PATH 의 codex(시험은 가짜 codex 를 PATH 앞에).
#
# 종료 코드: 0 의견 씀 · 2 잘못된 인자 · 3 codex 없음 · 4 codex 실패(종료 코드 ≠ 0 이거나 답이 빔) · 5 시간 초과
# 실행 기록: <출력 md>.log(codex 의 stdout · stderr). 비밀값은 넣지 않는다 — 맥락 md 에 토큰 · .env 값을 넣지 말 것.
set -uo pipefail

CTX="" OUT="" CD="" TIMEOUT=900 MODEL="${TECH_SPIKE_CODEX_MODEL:-gpt-6-astra}" EFFORT="high"
while [ $# -gt 0 ]; do
  case "$1" in
    --cd) CD="${2:-}"; shift 2 || { echo "--cd 에 폴더가 필요" >&2; exit 2; };;
    --timeout) TIMEOUT="${2:-}"; shift 2 || { echo "--timeout 에 초가 필요" >&2; exit 2; };;
    --model) MODEL="${2:-}"; shift 2 || { echo "--model 에 이름이 필요" >&2; exit 2; };;
    --effort) EFFORT="${2:-}"; shift 2 || { echo "--effort 에 값이 필요" >&2; exit 2; };;
    -*) echo "모르는 인자: $1" >&2; exit 2;;
    *) if [ -z "$CTX" ]; then CTX="$1"; elif [ -z "$OUT" ]; then OUT="$1"; else echo "인자가 너무 많음: $1" >&2; exit 2; fi; shift;;
  esac
done
[ -n "$CTX" ] && [ -n "$OUT" ] || { echo "쓰는 법: codex_opinion.sh <질문 · 맥락 md> <출력 md> [--cd <폴더>] [--timeout <초>] [--model <모델>] [--effort <값>]" >&2; exit 2; }
[ -s "$CTX" ] || { echo "맥락 파일이 없거나 비었음: $CTX" >&2; exit 2; }
CTX="$(cd "$(dirname "$CTX")" && pwd)/$(basename "$CTX")"
case "$TIMEOUT" in ''|*[!0-9]*) echo "--timeout 은 초(정수): $TIMEOUT" >&2; exit 2;; esac
case "$EFFORT" in low|medium|high|xhigh) ;; *) echo "--effort 는 low · medium · high · xhigh: $EFFORT" >&2; exit 2;; esac
! grep -q '‹채움' "$CTX" || { echo "맥락 파일에 채우지 않은 자리(‹채움…›)가 남아 있음 — 먼저 채운다: $CTX" >&2; exit 2; }
SIZE=$(wc -c < "$CTX" | tr -d ' ')
[ "$SIZE" -le 200000 ] || { echo "맥락 파일이 너무 큼(${SIZE}B > 200000B) — 요약해서 다시" >&2; exit 2; }
[ -z "$CD" ] || [ -d "$CD" ] || { echo "--cd 폴더 없음: $CD" >&2; exit 2; }
command -v codex >/dev/null 2>&1 || { echo "codex CLI 를 찾지 못함(PATH)" >&2; exit 3; }

mkdir -p "$(dirname "$OUT")"
LOG="$OUT.log"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/tech-spike-codex.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT
WORK="${CD:-$TMP/work}"
mkdir -p "$TMP/work"
LAST="$TMP/last.md"

read -r -d '' INSTR <<'EOS'
너는 독립 검토자다. 아래 「맥락」은 어떤 설계의 기술적 우려와, 그것을 검증하려는 질문 · 가설 · 판정 기준이다.
다른 사람의 결론에 기대지 말고 너의 지식과 추론으로 답하라. 파일을 고치지 말고(읽기 전용) 명령을 돌려 무언가를 설치하지 마라.

한국어 마크다운으로, 아래 절을 이 순서대로 쓴다(절 제목 그대로):
## 한 줄 판정
가능 · 조건부 가능 · 불가 · 모름 가운데 하나와 한 줄 까닭.
## 반대 의견
설계 · 가설이 틀렸을 수 있는 가장 강한 논거 3~5개. 각 논거에 「무엇을 재면 가려지는가」를 붙인다.
## 위험
기술 · 성능 · 운영 · 라이선스 · 보안 위험. 각각 가능성(높음/중간/낮음)과 영향, 줄이는 법.
## 대안
같은 목표를 이루는 다른 방법 2~4개(제품 · 오픈소스 · 다른 구조). 각각 장단점과 언제 고르는지.
## 프로토타입 · 벤치 제안
우려의 핵심만 가리는 가장 작은 실험(무엇을 · 어떤 데이터 크기로 · 무엇과 견주어 · 통과 기준).
## 확신이 낮은 곳
네가 모르는 것 · 확인이 필요한 수치. 수치를 쓸 때는 기억에서 온 값인지 표시한다(추측한 출처를 지어내지 마라).
EOS

PROMPT="$INSTR

---
## 맥락
$(cat "$CTX")"

START=$(date +%s)
STARTED="$(date '+%Y-%m-%d %H:%M:%S')"
echo "[$STARTED] codex exec -m $MODEL -s read-only (effort $EFFORT · 상한 ${TIMEOUT}초 · 폴더 ${CD:-임시})" > "$LOG"
codex exec -m "$MODEL" -c "model_reasoning_effort=\"$EFFORT\"" -s read-only --skip-git-repo-check --ephemeral \
  --color never -C "$WORK" -o "$LAST" "$PROMPT" < /dev/null >> "$LOG" 2>&1 &
PID=$!
# 지킴이: codex 가 끝나면 2초 안에 저절로 끝난다(죽일 것이 남지 않게)
( END_AT=$((SECONDS + TIMEOUT))
  while kill -0 "$PID" 2>/dev/null; do
    if [ "$SECONDS" -ge "$END_AT" ]; then
      echo "[$(date '+%H:%M:%S')] 시간 초과 — codex 를 멈춤" >> "$LOG"; kill -TERM "$PID" 2>/dev/null; break
    fi
    sleep 2
  done ) &
WATCH=$!
wait "$PID"; RC=$?
wait "$WATCH" 2>/dev/null
END=$(date +%s); SEC=$((END - START))

if [ "$RC" -ne 0 ] && grep -q "시간 초과 — codex 를 멈춤" "$LOG" 2>/dev/null; then
  echo "codex 시간 초과(${TIMEOUT}초) — 기록: $LOG" >&2; exit 5
fi
if [ "$RC" -ne 0 ] || [ ! -s "$LAST" ]; then
  echo "codex 실패(종료 코드 $RC, 답 $( [ -s "$LAST" ] && echo 있음 || echo 없음)) — 기록: $LOG" >&2; exit 4
fi

{
  echo "# codex 독립 의견 — $(head -n 1 "$CTX" | sed 's/^#* *//')"
  echo
  echo "- 갈래: codex 의견(반대 의견 · 위험 · 대안)"
  echo "- 모델: $MODEL · 추론 $EFFORT · 읽기 전용(-s read-only)"
  echo "- 맥락 파일: $CTX"
  echo "- 시작: $STARTED · 걸린 시간: ${SEC}초"
  echo "- 도구: tech-spike/scripts/codex_opinion.sh"
  echo
  cat "$LAST"
  echo
} > "$OUT"
echo "[$(date '+%H:%M:%S')] 끝 · ${SEC}초 · $OUT" >> "$LOG"
echo "$OUT"
