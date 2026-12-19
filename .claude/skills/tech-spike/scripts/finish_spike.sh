#!/bin/bash
# 기술 검증(tech-spike) 한 바퀴를 닫는다 — 보고서가 다 찼는지 보고, record.md 「## 연구」 줄을 결론으로 바꾼다.
#
#   finish_spike.sh <change 폴더> <짧은 이름> <가능|조건부 가능|불가|중단> [--date YYYYMMDD] [--at "YYYY-MM-DD HH:MM"]
#
# 보는 것: research/<날짜>-<이름>.md 가 있음 · 채우지 않은 자리 표시가 없음(결론이 「중단」이면 봐줌) · 「- 결론: <결론>」 줄 ·
#          스파이크 저장소에 커밋 안 한 변경이 없음(보고서가 가리키는 커밋이 실제와 같게).
# 바꾸는 줄: `- 연구 · <시각> · <이름> · <결론> · research/<날짜>-<이름>.md`(진행 중 줄이 없으면 더한다).
# --date 를 안 주면 research/ 에서 <이름> 으로 끝나는 가장 늦은 보고서를 쓴다.
# 종료 코드: 0 · 2 잘못된 인자 · 3 보고서 · 스파이크가 없음 · 4 보고서가 덜 참 · 스파이크에 커밋 안 한 변경
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REC="$HERE/spike_record.py"

CH="" NAME="" RESULT="" DATE="" AT=""
while [ $# -gt 0 ]; do
  case "$1" in
    --date) DATE="${2:-}"; shift 2;;
    --at) AT="${2:-}"; shift 2;;
    -*) echo "모르는 인자: $1" >&2; exit 2;;
    *) if [ -z "$CH" ]; then CH="$1"; elif [ -z "$NAME" ]; then NAME="$1"; elif [ -z "$RESULT" ]; then RESULT="$1"; else echo "인자가 너무 많음: $1" >&2; exit 2; fi; shift;;
  esac
done
[ -n "$CH" ] && [ -n "$NAME" ] && [ -n "$RESULT" ] || { echo "쓰는 법: finish_spike.sh <change 폴더> <짧은 이름> <가능|조건부 가능|불가|중단>" >&2; exit 2; }
case "$RESULT" in 가능|"조건부 가능"|불가|중단) ;; *) echo "결론은 가능 · 조건부 가능 · 불가 · 중단 가운데 하나: $RESULT" >&2; exit 2;; esac
[ -d "$CH" ] || { echo "change 폴더 없음: $CH" >&2; exit 2; }
CH="$(cd "$CH" && pwd)"
case "$NAME" in *[!a-z0-9-]*|-*|*-) echo "짧은 이름은 kebab: $NAME" >&2; exit 2;; esac
[ -n "$AT" ] || AT="$(date '+%Y-%m-%d %H:%M')"
if [ -z "$DATE" ]; then
  R="$(ls -1 "$CH/research/" 2>/dev/null | grep -E "^[0-9]{8}-$NAME\.md$" | sort | tail -1 || true)"
  [ -n "$R" ] || { echo "보고서 없음: $CH/research/<날짜>-$NAME.md" >&2; exit 3; }
  DATE="${R%%-*}"
fi
REL="research/$DATE-$NAME.md"
[ -f "$CH/$REL" ] || { echo "보고서 없음: $CH/$REL" >&2; exit 3; }
python3 -I "$REC" check-report "$CH/$REL" "$RESULT" || exit 4

ROOT="${TECH_SPIKE_ROOT:-$HOME/spikes}"
case "$ROOT" in '~'|'~/'*) ROOT="$HOME${ROOT#\~}";; esac
SPIKE="$ROOT/$(basename "$CH")-$NAME"
if [ -d "$SPIKE/.git" ]; then
  DIRTY="$(git -C "$SPIKE" status --porcelain)"
  [ -z "$DIRTY" ] || { echo "스파이크 저장소에 커밋 안 한 변경이 있음 — 커밋하고 그 커밋을 보고서에: $SPIKE" >&2; echo "$DIRTY" >&2; exit 4; }
  COMMIT="$(git -C "$SPIKE" rev-parse --short HEAD)"
  grep -q "$COMMIT" "$CH/$REL" || echo "알림: 보고서에 스파이크 최신 커밋 $COMMIT 이 없음 — 결론을 낸 커밋이 맞는지 확인" >&2
elif [ "$RESULT" != "중단" ]; then
  echo "스파이크 저장소 없음: $SPIKE" >&2; exit 3
fi

HOW="$(python3 -I "$REC" finish "$CH/record.md" "$NAME" "$REL" "$RESULT" "$AT")"
echo "record.md($HOW): - 연구 · $AT · $NAME · $RESULT · $REL"
echo "design.md: $(python3 -I "$REC" design-state "$CH")"
