#!/bin/bash
# 기술 검증(tech-spike) 한 바퀴의 자리를 한 번에 만든다.
#
#   new_spike.sh <change 폴더(…/openspec/changes/<이름>)> <짧은 이름(kebab)> \
#                [--questions <질문 · 가설 · 판정 기준 md>] [--concern <우려 원문 md>] [--date YYYYMMDD] [--at "YYYY-MM-DD HH:MM"]
#
# 만드는 것
#   1. 독립 프로토타입 저장소  <스파이크 루트>/<change 이름>-<짧은 이름>/   (git init · 원격 없음 · 첫 커밋)
#      README.md(우려 · 질문 · 가설 · 규칙) · proto/ · bench/env.sh · results/ · data/(커밋 안 함)
#      스파이크 루트 = 환경 변수 TECH_SPIKE_ROOT(작업 공간 .env 에 적어 둔다 — 세션 훅이 넘김) > ~/spikes.
#      값이 ~ 로 시작하면 홈 폴더로 바꾼다. 루트가 어떤 git 작업 트리 안이면 거절한다(제품 저장소 안에 만들지 않게).
#   2. change 폴더의 research/<날짜>-<짧은 이름>.md   (references/report-template.md 견본을 채워서)
#      와 갈래 폴더 research/<날짜>-<짧은 이름>/ — brief.md(모든 갈래에 똑같이 주는 글: 우려 · 질문 · 설계 발췌 자리)와
#      갈래별 결과(web.md · oss.md · gemini.md · codex.md · codex2.md)가 들어갈 곳
#   3. record.md 「## 연구」 절에 줄 자리  `- 연구 · <시각> · <짧은 이름> · 진행 중 · research/<날짜>-<짧은 이름>.md`
#      — 끝나면 finish_spike.sh 가 결론으로 바꾼다.
# 그리고 design.md 의 승인 여부(record.md 「## 승인」)를 알려 준다 — 승인 전이면 「## 연구 반영(<날짜>)」,
# 승인됐으면 「## 연구 결과(<날짜>) — 다시 승인이 필요할 수 있음」 절만.
#
# 커밋은 스파이크 저장소에만 한다. change 저장소는 커밋하지 않는다(작업 커밋에 함께 넣는다).
# 종료 코드: 0 · 2 잘못된 인자 · 3 이미 있음(스파이크 폴더 · 보고서) · 4 스파이크 루트가 git 작업 트리 안
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
REC="$HERE/spike_record.py"
TPL="$HERE/../references/report-template.md"

CH="" NAME="" QUESTIONS="" CONCERN="" DATE="" AT=""
while [ $# -gt 0 ]; do
  case "$1" in
    --questions) QUESTIONS="${2:-}"; shift 2;;
    --concern) CONCERN="${2:-}"; shift 2;;
    --date) DATE="${2:-}"; shift 2;;
    --at) AT="${2:-}"; shift 2;;
    -*) echo "모르는 인자: $1" >&2; exit 2;;
    *) if [ -z "$CH" ]; then CH="$1"; elif [ -z "$NAME" ]; then NAME="$1"; else echo "인자가 너무 많음: $1" >&2; exit 2; fi; shift;;
  esac
done
[ -n "$CH" ] && [ -n "$NAME" ] || { echo "쓰는 법: new_spike.sh <change 폴더> <짧은 이름> [--questions <md>] [--concern <md>] [--date YYYYMMDD]" >&2; exit 2; }
[ -d "$CH" ] || { echo "change 폴더 없음: $CH" >&2; exit 2; }
CH="$(cd "$CH" && pwd)"
case "$CH" in
  */openspec/changes/archive/*) echo "archive 된 change 임 — 새 change 로: $CH" >&2; exit 2;;
  */openspec/changes/*) ;;
  *) echo "openspec/changes/<이름> 폴더가 아님: $CH" >&2; exit 2;;
esac
[ -f "$CH/proposal.md" ] || { echo "proposal.md 없음(change 폴더가 아님): $CH" >&2; exit 2; }
case "$NAME" in *[!a-z0-9-]*|-*|*-|"") echo "짧은 이름은 영문 소문자 · 숫자 · - 만(kebab): $NAME" >&2; exit 2;; esac
[ "${#NAME}" -le 40 ] || { echo "짧은 이름은 40자까지: $NAME" >&2; exit 2; }
[ -z "$QUESTIONS" ] || [ -s "$QUESTIONS" ] || { echo "질문 파일이 없거나 비었음: $QUESTIONS" >&2; exit 2; }
[ -z "$CONCERN" ] || [ -s "$CONCERN" ] || { echo "우려 파일이 없거나 비었음: $CONCERN" >&2; exit 2; }
[ -n "$DATE" ] || DATE="$(date +%Y%m%d)"
case "$DATE" in [0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]) ;; *) echo "--date 는 YYYYMMDD: $DATE" >&2; exit 2;; esac
[ -n "$AT" ] || AT="$(date '+%Y-%m-%d %H:%M')"
case "$AT" in *$'\n'*|*' · '*) echo "--at 은 한 줄 · 「 · 」 없이: $AT" >&2; exit 2;; esac

CNAME="$(basename "$CH")"
ROOT="${TECH_SPIKE_ROOT:-$HOME/spikes}"
case "$ROOT" in '~'|'~/'*) ROOT="$HOME${ROOT#\~}";; esac
SPIKE="$ROOT/$CNAME-$NAME"
REL="research/$DATE-$NAME.md"
REPORT="$CH/$REL"
[ -e "$SPIKE" ] && { echo "스파이크 폴더가 이미 있음: $SPIKE" >&2; exit 3; }
BR="$CH/research/$DATE-$NAME"
[ -e "$REPORT" ] && { echo "보고서가 이미 있음: $REPORT" >&2; exit 3; }
[ -e "$BR" ] && { echo "갈래 폴더가 이미 있음: $BR" >&2; exit 3; }
mkdir -p "$ROOT"
if git -C "$ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "스파이크 루트가 git 작업 트리 안임(제품 저장소와 섞임): $ROOT — TECH_SPIKE_ROOT 를 저장소 밖으로" >&2; exit 4
fi
DESIGN_STATE="$(python3 -I "$REC" design-state "$CH")"

# ---- 1. 독립 프로토타입 저장소 ----
mkdir -p "$SPIKE/proto" "$SPIKE/bench" "$SPIKE/results" "$SPIKE/data"
{
  echo "# 스파이크 — $CNAME / $NAME"
  echo
  echo "기술 검증용 아주 작은 프로토타입이다. **제품 저장소와 무관**하고 원격이 없다. 우려의 핵심만 최소 코드로 구현해 보고, 다른 제품 · 오픈소스와 같은 조건에서 잰다."
  echo
  echo "- change: \`$CH\`"
  echo "- 보고서: \`$REPORT\`"
  echo "- 만든 때: $AT"
  echo
  echo "## 우려(검토자 원문)"
  echo
  if [ -n "$CONCERN" ]; then awk '{print "> " $0}' "$CONCERN"; else echo "(보고서 1절에 적는다)"; fi
  echo
  echo "## 질문 · 가설 · 판정 기준"
  echo
  if [ -n "$QUESTIONS" ]; then cat "$QUESTIONS"; else echo "(보고서 1절 표를 옮겨 적는다)"; fi
  echo
  echo "## 폴더"
  echo
  echo "- \`proto/\` — 프로토타입 코드(우려의 핵심만)"
  echo "- \`bench/\` — 데이터 만들기 · 벤치 · 요약 스크립트. \`bench/env.sh\` 가 기기 정보를 찍는다"
  echo "- \`results/\` — 원본 수치(\`<날짜>-<대상>-<지표>.csv|jsonl\`, 커밋함)"
  echo "- \`data/\` — 만든 데이터(커밋 안 함 — 만드는 스크립트만 커밋)"
  echo
  echo "## 규칙"
  echo
  echo "- 제품 저장소의 코드를 가져다 붙이지 않는다(필요하면 최소한으로 다시 쓴다)."
  echo "- 원격을 만들지 않는다. 비밀값 · 토큰 · 개인 정보를 커밋하지 않는다."
  echo "- 벤치는 tech-spike 스킬 references/bench-guide.md(같은 조건 · 데움 · 반복 · 중앙값 · p95 · 기기 정보 · 공개 수치 표시)를 따른다."
} > "$SPIKE/README.md"
cat > "$SPIKE/bench/env.sh" <<'ENV'
#!/bin/bash
# 벤치 결과 머리에 붙일 기기 · 런타임 정보(tech-spike bench-guide 4절)
echo "# 잰 때: $(date '+%Y-%m-%d %H:%M:%S %z')"
echo "# OS: $(sw_vers -productName 2>/dev/null) $(sw_vers -productVersion 2>/dev/null) ($(uname -sm))"
echo "# CPU: $(sysctl -n machdep.cpu.brand_string 2>/dev/null) · 코어 $(sysctl -n hw.ncpu 2>/dev/null)"
echo "# 메모리: $(( $(sysctl -n hw.memsize 2>/dev/null || echo 0) / 1073741824 ))GB"
echo "# 전원: $(pmset -g batt 2>/dev/null | head -1 | sed "s/.*'\(.*\)'.*/\1/")"
for c in "python3 --version" "node --version" "rustc --version" "go version" "java -version"; do
  v="$($c 2>&1 | head -1)" && echo "# ${c%% *}: $v"
done
ENV
chmod +x "$SPIKE/bench/env.sh"
printf 'data/\n*.db\n*.db-wal\n*.db-shm\n__pycache__/\nnode_modules/\ntarget/\n.venv/\n' > "$SPIKE/.gitignore"
touch "$SPIKE/proto/.keep" "$SPIKE/results/.keep"
git -C "$SPIKE" init -q
git -C "$SPIKE" add -A
if ! git -C "$SPIKE" commit -q -m "스파이크 시작 — $CNAME / $NAME: 우려 · 질문 · 가설" 2>/dev/null; then
  git -C "$SPIKE" -c user.name="tech-spike" -c user.email="tech-spike@localhost" commit -q -m "스파이크 시작 — $CNAME / $NAME: 우려 · 질문 · 가설"
fi
COMMIT="$(git -C "$SPIKE" rev-parse --short HEAD)"

# ---- 2. 보고서 견본 ----
mkdir -p "$CH/research"
TMPQ="$(mktemp)"; TMPC="$(mktemp)"; trap 'rm -f "$TMPQ" "$TMPC"' EXIT
if [ -n "$QUESTIONS" ]; then cat "$QUESTIONS" > "$TMPQ"; else echo "‹채움: 우려를 검증 가능한 질문으로 — 아래 표›" > "$TMPQ"; fi
if [ -n "$CONCERN" ]; then awk '{print "> " $0}' "$CONCERN" > "$TMPC"; else echo "‹채움: 검토자가 적은 우려를 글자 그대로 인용›" > "$TMPC"; fi
python3 -I "$REC" fill "$TPL" "$REPORT" "NAME=$NAME" "CHANGE=$CNAME" "CHANGE_DIR=$CH" "DATE=$DATE" \
  "SPIKE_DIR=$SPIKE" "SPIKE_COMMIT=$COMMIT" "DESIGN_STATE=$DESIGN_STATE" "QUESTIONS=파일:$TMPQ" "CONCERN=파일:$TMPC"

mkdir -p "$BR"
{
  echo "# 조사 요청 — $CNAME / $NAME"
  echo
  echo "이 글만 보고 조사한다. 다른 갈래(웹 · 제품 · 오픈소스 · Gemini · codex)의 결론은 일부러 주지 않는다."
  echo
  echo "## 우려(검토자 원문)"
  echo
  cat "$TMPC"
  echo
  echo "## 질문 · 가설 · 판정 기준"
  echo
  cat "$TMPQ"
  echo
  echo "## 설계 발췌(design.md 에서 우려와 닿는 결정만)"
  echo
  echo "‹채움: 결정 · 가정 · 제약 몇 줄 — 제품 이름 · 고객 이름 · 비밀값은 빼거나 중립적으로›"
  echo
  echo "## 바라는 답"
  echo
  echo "- 질문마다 가능 · 조건부 가능 · 불가 · 모름과 근거. 수치에는 출처(링크 · 날짜 · 조건)를, 직접 잰 값과 남이 발표한 값을 나눠서."
  echo "- 같은 문제를 푼 제품 · 오픈소스(라이선스 · 성숙도 · 공개 성능 수치)."
} > "$BR/brief.md"

# ---- 3. record.md 줄 자리 ----
LINE="- 연구 · $AT · $NAME · 진행 중 · $REL"
python3 -I "$REC" add "$CH/record.md" "$CNAME" "$LINE"

echo "스파이크 저장소: $SPIKE (커밋 $COMMIT · 원격 없음)"
echo "보고서: $REPORT"
echo "갈래 폴더: $BR (brief.md 의 설계 발췌를 채운 뒤 갈래마다 이 글만 준다)"
echo "record.md: $LINE"
echo "design.md: $DESIGN_STATE"
DAY="${DATE:0:4}-${DATE:4:2}-${DATE:6:2}"
case "$DESIGN_STATE" in
  승인됨*) echo "  → 승인된 본문은 고치지 않는다. 끝나면 「## 연구 결과($DAY) — 다시 승인이 필요할 수 있음」 절만 더한다";;
  "승인 전") echo "  → 끝나면 「## 연구 반영($DAY)」 절을 더하고 결론에 맞게 해당 결정을 고친다(보고서 7절에 전 → 후)";;
  *) echo "  → design.md 가 아직 없다 — 결론을 design.md 를 쓸 때 반영한다";;
esac
echo "끝나면: $HERE/finish_spike.sh $CH $NAME <가능|조건부 가능|불가|중단>"
