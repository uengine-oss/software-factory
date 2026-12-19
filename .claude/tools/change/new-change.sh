#!/bin/bash
# 요청 하나 = OpenSpec change 하나(사람이 정한 규칙 — 메모리 change-first-requests).
# 채팅에서 받은 요청을 저장소의 새 작업 트리(브랜치 feat/<이름>, 기준은 원격이 있으면 origin/<기본 브랜치>, 없으면 로컬 main)에
# openspec/changes/<이름>/ 로 만들고, proposal.md 맨 앞 「요청」 절에 요청 내용을 넣는다.
# 설정(작업 공간 .env 의 CHANGEBOARD_* · CHANGE_*)은 같은 폴더의 _env.sh 가 읽는다.
#
#   new-change.sh --repo <저장소 경로> --name <kebab-이름> --title "<한 줄 제목>" --request-file <요청 글 파일> \
#                 [--transcript <받아쓴 글 파일>] [--proposal-file <해석 · 맥락 md>] \
#                 [--source 채팅] [--attach "<녹화 · 첨부 경로나 링크>"]... [--base <기준>] [--no-worktree] \
#                 [--review-plan] [--event-fp <행 지문> [--board <collect.py 경로>]]
#
# --transcript:  (change 보드 약속 v1.4 「음성 요청」) 음성으로 받은 요청을 transcribe.py 로 받아쓴 글 파일. 「요청」 절에
#                요청 글 뒤(글이 없으면 혼자) 「(음성 받아쓰기 — …)」 머리와 함께 인용으로 넣는다. 이것을 주면 --request-file 은 없어도 된다
#                (음성만 보낸 요청). 음성 파일의 드라이브 주소는 --attach "[<파일 이름>](<주소>)" 로 — 링크는 그대로 「- 첨부:」 줄이 된다.
#
# --base:        작업 트리를 가를 기준. 안 주면 원격 origin 이 있으면 fetch 뒤 origin/<기본 브랜치>(origin/HEAD, 없으면 origin/main),
#                원격이 없으면 로컬 main(없으면 master · 지금 브랜치) — 원격 없는 저장소에서도 그대로 된다.
#
# --proposal-file: (사람이 정한 규칙 「원문만 넣지 말고 의도를 해석해 맥락을 보강해서」) 오케스트레이터가 요청을 읽고 쓴
#                proposal 본문 md. 「## 요청」(원문 · 받은 때 · 첨부 — 이 도구가 씀, 글자 그대로) 아래에 그대로 붙는다.
#                꼴: ## 해석한 의도 · ## Why · ## What Changes · ## 범위 밖 · ## 확인할 것 · 위임 판단
#                (## Why · ## What Changes 는 꼭 있어야 한다 — openspec 검증 · PO 승인 관문). 없으면 자리 글과 경고를 남긴다 —
#                그때는 구현을 맡기기 전에 오케스트레이터가 proposal.md 를 채운다(채우기 전까지 보드 단계는 「접수」 — PO 는 원문만 보고 승인할 수도 있다).
#
# --no-worktree: 작업 트리를 만들지 않고 그 저장소 폴더에 바로 만든다(코드 없는 요청 등).
# --review-plan: (change 보드 약속 v1.3 「계획 검토」) proposal.md 「받은 때」 줄 아래에 계획 표시 줄을 쓴다 —
#                change 보드가 그 change 를 「계획 검토」에 두고, 문서 세 개(proposal · spec · design)의 승인(approve)이 모두 모여야
#                「작업 중」으로 간다(그때 inbox 에 plan-approved 한 줄).
#                (대시보드 「새 요청」에서 「스펙 · 설계를 먼저 검토하고 구현」을 체크한 요청 — inbox 줄의 review: true)
# --event-fp:    (약속 v1.3 「새 요청」) 대시보드 새 요청(inbox 의 propose 줄 fp)에서 만든 change 면, 만든 뒤
#                `collect.py link-request --fp <fp> --key <약칭>/<이름>` 으로 이어 대시보드 줄이 「change 만듦 — <key>」가 되게 한다.
#                약칭은 그 collect.py 옆 repos.json(CHANGEBOARD_REPOS 가 있으면 그것)에서 --repo 와 같은 저장소를 찾아 쓴다.
#                collect.py 는 --board > 환경 변수 · .env 의 CHANGEBOARD_COLLECT > 이 작업 공간의 change-board/collector/collect.py >
#                launchd 수집기 plist(라벨 CHANGEBOARD_LABEL)의 ProgramArguments 끝 순으로 찾는다. 잇기에 실패해도 change 만들기는 실패로 치지 않는다(경고만 — 손으로 다시 이으면 된다).
#                (약속 v1.4) 그 collect.py 가 link-request --add 를 알면 덧붙여 잇는다 — 요청 하나를 change 여럿으로 나눌 때
#                같은 --event-fp 로 여러 번 부르면 key 가 쌓여 「change 만듦 — <key1> · <key2>」가 된다(v1.3 수집기면 예전처럼 덮어씀).
# 끝나면 change 경로 · 작업 트리 · 브랜치를 찍는다. 푸시 · PR 은 하지 않는다.
# (약속 v1.3 「검수 요청」) 일을 마치면 같은 폴더의 review-request.sh <change 폴더> 로 record.md 에 「- 검수 요청 · <시각>」을 쓴다 —
# PR 없는 change 는 그 줄이 있어야 change 보드 「검수 대기」가 되고, 대시보드 Accept 는 「검수 대기」에서만 받는다.
set -euo pipefail
# shellcheck source=_env.sh
. "$(dirname "$0")/_env.sh"

# change 보드 약속 v1.3 「계획 검토」의 표시 줄 — 글자 그대로. 수집기 collector/changeboard/textutil.py PLAN_REVIEW_LINE 과 같아야 한다
# (change-board 저장소의 tests/test_newchange.py 가 둘을 견준다). 바꾸면 docs/CONTRACT.md · 수집기 · 이 줄을 함께.
PLAN_REVIEW_LINE='- 계획 검토: 먼저(스펙 · 설계 승인 뒤 구현)'

REPO="" NAME="" TITLE="" REQ="" TRANSCRIPT="" PROPOSAL="" SOURCE="채팅" BASE="" WORKTREE=1 REVIEW_PLAN=0 EVENT_FP="" BOARD=""
ATTACH=()
while [ $# -gt 0 ]; do
  case "$1" in
    --repo) REPO="$2"; shift 2;;
    --name) NAME="$2"; shift 2;;
    --title) TITLE="$2"; shift 2;;
    --request-file) REQ="$2"; shift 2;;
    --transcript) TRANSCRIPT="$2"; shift 2;;
    --proposal-file) PROPOSAL="$2"; shift 2;;
    --source) SOURCE="$2"; shift 2;;
    --attach) ATTACH+=("$2"); shift 2;;
    --base) BASE="$2"; shift 2;;
    --no-worktree) WORKTREE=0; shift;;
    --review-plan) REVIEW_PLAN=1; shift;;
    --event-fp) EVENT_FP="$2"; shift 2;;
    --board) BOARD="$2"; shift 2;;
    *) echo "모르는 인자: $1" >&2; exit 2;;
  esac
done
[ -n "$REPO" ] && [ -n "$NAME" ] && [ -n "$TITLE" ] && { [ -n "$REQ" ] || [ -n "$TRANSCRIPT" ]; } ||
  { echo "--repo --name --title --request-file(음성 요청이면 --transcript 로도 됨) 필요" >&2; exit 2; }
[ -z "$REQ" ] || [ -f "$REQ" ] || { echo "요청 글 파일 없음: $REQ" >&2; exit 2; }
[ -z "$TRANSCRIPT" ] || [ -s "$TRANSCRIPT" ] || { echo "받아쓴 글 파일이 없거나 비었음: $TRANSCRIPT" >&2; exit 2; }
if [ -n "$PROPOSAL" ]; then
  [ -s "$PROPOSAL" ] || { echo "proposal 본문 파일이 없거나 비었음: $PROPOSAL" >&2; exit 2; }
  grep -q '^## Why[[:space:]]*$' "$PROPOSAL" && grep -q '^## What Changes[[:space:]]*$' "$PROPOSAL" ||
    { echo "proposal 본문에 「## Why」 · 「## What Changes」 절이 꼭 있어야 함: $PROPOSAL" >&2; exit 2; }
  grep -q '^## 요청[[:space:]]*$' "$PROPOSAL" && { echo "proposal 본문에 「## 요청」 절을 넣지 않는다(원문은 이 도구가 씀): $PROPOSAL" >&2; exit 2; }
fi
case "$NAME" in *[!a-z0-9-]*|-*|*-) echo "이름은 영문 소문자 · 숫자 · - 만(kebab): $NAME" >&2; exit 2;; esac
if [ -n "$EVENT_FP" ]; then
  case "$EVENT_FP" in *[!0-9a-f]*) echo "--event-fp 는 40자 16진(inbox 줄의 fp): $EVENT_FP" >&2; exit 2;; esac
  [ "${#EVENT_FP}" = 40 ] || { echo "--event-fp 는 40자 16진(inbox 줄의 fp): $EVENT_FP" >&2; exit 2; }
fi

REPO="$(cd "$REPO" && pwd)"
if [ "$WORKTREE" = 1 ]; then
  BR="feat/$NAME"
  WT="$(dirname "$REPO")/$(basename "$REPO")-$NAME"
  [ -e "$WT" ] && { echo "작업 트리 자리가 이미 있음: $WT" >&2; exit 3; }
  git -C "$REPO" rev-parse --verify -q "refs/heads/$BR" >/dev/null && { echo "브랜치가 이미 있음: $BR" >&2; exit 3; }
  if git -C "$REPO" remote get-url origin >/dev/null 2>&1; then
    git -C "$REPO" fetch -q origin || echo "경고: origin 에서 받아 오지 못함 — 있는 것으로 진행" >&2
    if [ -z "$BASE" ]; then
      BASE="$(git -C "$REPO" symbolic-ref -q --short refs/remotes/origin/HEAD 2>/dev/null || true)"
      [ -n "$BASE" ] || BASE="origin/main"
    fi
  elif [ -z "$BASE" ]; then
    # 원격 없는 저장소: 로컬 기본 브랜치에서 가른다
    for b in main master; do
      git -C "$REPO" rev-parse --verify -q "refs/heads/$b" >/dev/null && { BASE="$b"; break; }
    done
    [ -n "$BASE" ] || BASE="$(git -C "$REPO" branch --show-current 2>/dev/null || true)"
    [ -n "$BASE" ] || { echo "기준 브랜치를 찾지 못함(main · master 없음) — --base 로 주세요" >&2; exit 2; }
  fi
  git -C "$REPO" rev-parse --verify -q "$BASE^{commit}" >/dev/null || { echo "기준이 없음: $BASE — --base 로 주세요" >&2; exit 2; }
  git -C "$REPO" worktree add -q -b "$BR" "$WT" "$BASE"
else
  WT="$REPO"; BR="$(git -C "$REPO" branch --show-current 2>/dev/null || echo -)"
fi

[ -d "$WT/openspec" ] || { echo "openspec/ 가 없는 저장소: $WT — 저장소에서 openspec init 뒤 openspec/ 뼈대(.gitkeep)를 main 에 커밋해야 작업 트리에 보인다(bash install/doctor.sh 「저장소」)" >&2; exit 4; }
CH="$WT/openspec/changes/$NAME"
[ -e "$CH" ] && { echo "change 가 이미 있음: $CH" >&2; exit 3; }
(cd "$WT" && openspec new change "$NAME" --description "$TITLE" >/dev/null)

NOW="$(date '+%Y-%m-%d %H:%M')"
# 파일로 준 첨부(녹화 · 그림)는 드라이브 「작업 요청 첨부/<이름>」(회사 도메인 CHANGEBOARD_DOMAIN 에 보기 공유)에 올리고 그 주소를
# 적는다 — 데스크톱 파일 이름만 남기면 나중에 아무도 못 연다. 실패하면 경로만 적고 알린다.
ATTACH_LINES=()
FOLDER=""
for a in "${ATTACH[@]+"${ATTACH[@]}"}"; do
  if [ -f "$a" ] && J="$(python3 "$(dirname "$0")/attach.py" --change "$NAME" --title "$TITLE" "$a" 2>/dev/null | tail -1)" && [ -n "$J" ]; then
    U="$(printf '%s' "$J" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["files"][0]["url"])')"
    FOLDER="$(printf '%s' "$J" | python3 -c 'import json,sys; print(json.load(sys.stdin)["folder"])')"
    ATTACH_LINES+=("[$(basename "$a")]($U)")
  else
    [ -f "$a" ] && echo "드라이브에 올리지 못함(경로만 적음): $a" >&2
    ATTACH_LINES+=("$a")
  fi
done
{
  echo "# $TITLE"
  echo
  echo "## 요청"
  echo
  HAVE_REQ=0
  if [ -n "$REQ" ] && [ -s "$REQ" ]; then awk '{print "> " $0}' "$REQ"; HAVE_REQ=1; fi
  if [ -n "$TRANSCRIPT" ]; then
    [ "$HAVE_REQ" = 1 ] && echo ">"
    echo "> (음성 받아쓰기 — whisper 로 자동, 틀린 낱말이 있을 수 있음)"
    awk '{print "> " $0}' "$TRANSCRIPT"
  fi
  echo
  echo "- 받은 때: $NOW · 받은 곳: $SOURCE"
  [ "$REVIEW_PLAN" = 1 ] && echo "$PLAN_REVIEW_LINE"
  for a in "${ATTACH_LINES[@]+"${ATTACH_LINES[@]}"}"; do echo "- 첨부: $a"; done
  [ -n "$FOLDER" ] && echo "- 첨부 폴더: $FOLDER (구글 드라이브, ${CHANGEBOARD_DOMAIN:-회사 계정} 만 열람)"
  echo
  if [ -n "$PROPOSAL" ]; then
    cat "$PROPOSAL"
  else
    echo "## 해석한 의도"
    echo
    echo "(오케스트레이터가 원문을 읽고 채운다 — 채우기 전까지 보드 단계는 「접수」)"
    echo
    echo "## Why"
    echo
    echo "(오케스트레이터가 채운다 — 지금 무엇이 불편하고 왜 필요한가 · 관련 기존 기능)"
    echo
    echo "## What Changes"
    echo
    echo "(오케스트레이터가 채운다 — 바꿀 것 목록 · 범위 밖 · 확인할 것)"
  fi
} > "$CH/proposal.md"

echo "change: $CH"
[ -n "$PROPOSAL" ] || echo "proposal 보강 필요: 원문만 들어감 — 구현을 맡기기 전에 「해석한 의도 · Why · What Changes · 범위 밖 · 확인할 것」을 채운다(다음부터 --proposal-file)" >&2
echo "작업 트리: $WT"
echo "브랜치: $BR"
[ "$REVIEW_PLAN" = 1 ] && echo "계획 검토: 먼저 — change 보드 「proposal 검토」 → 「spec 검토」 → 「design 검토」, 대시보드에서 세 문서 승인을 모두 받은 뒤 구현"
echo "검수 요청: 일을 마치면 $(dirname "$0")/review-request.sh $CH — 그 전에는 change 보드 「구현 중」(Accept 는 거절됨)"

# (약속 v1.3) 대시보드 새 요청이면 그 줄을 이 change 에 잇는다 — 실패해도 change 는 그대로(경고만)
if [ -n "$EVENT_FP" ]; then
  COLLECT="${BOARD:-${CHANGEBOARD_COLLECT:-}}"
  PLIST="$HOME/Library/LaunchAgents/${CHANGEBOARD_LABEL:-local.changeboard.collector}.plist"
  if { [ -z "$COLLECT" ] || [ ! -f "$COLLECT" ]; } && [ -z "$BOARD" ] && [ -f "$PLIST" ]; then
    COLLECT="$(python3 -c 'import plistlib,sys; print(plistlib.load(open(sys.argv[1],"rb"))["ProgramArguments"][-1])' "$PLIST" 2>/dev/null || true)"
  fi
  SHORT=""
  if [ -n "$COLLECT" ] && [ -f "$COLLECT" ]; then
    # --repo 와 같은 저장소(같은 경로, 또는 같은 git 공통 폴더 — 작업 트리를 준 때)를 repos.json 에서 찾는다
    SHORT="$(python3 - "$(dirname "$COLLECT")" "$REPO" <<'PY' 2>/dev/null || true
import os, subprocess, sys
sys.path.insert(0, sys.argv[1])
from changeboard import config
want = os.path.realpath(sys.argv[2])
def common(p):
    try:
        out = subprocess.run(["git", "-C", p, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True).stdout.strip()
        return os.path.realpath(out) if out else None
    except OSError:
        return None
wc = common(want)
for r in config.load_repos():
    for p in r["paths"]:
        if os.path.realpath(p) == want or (wc and common(p) == wc):
            print(r["short"]); sys.exit(0)
PY
)"
  fi
  if [ -z "$COLLECT" ] || [ ! -f "$COLLECT" ]; then
    echo "경고: change 보드 수집기(collect.py)를 찾지 못해 대시보드 줄을 잇지 못함 — --board 로 주고 손으로: python3 <collect.py> link-request --fp $EVENT_FP --key <약칭>/$NAME" >&2
  elif [ -z "$SHORT" ]; then
    echo "경고: change 보드 등록 저장소(repos.json)에 $REPO 가 없어 잇지 못함 — 손으로: python3 $COLLECT link-request --fp $EVENT_FP --key <약칭>/$NAME" >&2
  elif ADD=""; grep -q -- '"--add"' "$COLLECT" 2>/dev/null && ADD="--add"
       python3 "$COLLECT" link-request --fp "$EVENT_FP" --key "$SHORT/$NAME" ${ADD:+"$ADD"}; then
    :
  else
    echo "경고: 대시보드 줄을 잇지 못함(위 까닭) — change 는 만들었음. 손으로: python3 $COLLECT link-request --fp $EVENT_FP --key $SHORT/$NAME" >&2
  fi
fi
exit 0
