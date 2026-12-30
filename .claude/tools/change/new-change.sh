#!/bin/bash
# 요청 하나 = OpenSpec change 하나(사람이 정한 규칙 — 메모리 change-first-requests).
# 채팅에서 받은 요청을 저장소의 새 작업 트리(브랜치 feat/<이름>, 기준은 원격이 있으면 origin/<기본 브랜치>, 없으면 로컬 main)에
# openspec/changes/<이름>/ 로 만들고, proposal.md 맨 앞 「요청」 절에 요청 내용을 넣는다.
# 설정(작업 공간 .env 의 CHANGEBOARD_* · CHANGE_*)은 같은 폴더의 _env.sh 가 읽는다.
#
#   new-change.sh --repo <저장소 경로> --name <kebab-이름> --title "<한 줄 제목>" --request-file <요청 글 파일> \
#                 [--transcript <받아쓴 글 파일>] [--proposal-file <해석 · 맥락 md>] \
#                 [--source 채팅] [--attach "<녹화 · 첨부 경로나 링크>"]... [--base <기준>] [--no-worktree] \
#                 [--review-plan] [--event-fp <행 지문> [--board <collect.py 경로>]] [--type <유형>] [--follows <key>]
#                 [--follows-kind same-problem|same-request] [--follows-why "<한 줄 까닭>"]
#                 [--link "고객=CU-0007 영업기회=OP-0031 이슈=IS-0123"]
#                 [--requester <이름>] [--request-id <요청 번호>] [--no-ledger]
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
# --type:        (change 보드 약속 v1.13 「유형」) change 의 유형 하나 — 결함 수정 · 기능 추가 · 개선 · 운영 · 「문서 · 영상」 · 조사
#                (「문서」 · 「영상」만 써도 「문서 · 영상」). 오케스트레이터(모델)가 요청을 읽고 정한다 — 이 도구는 약속한 낱말인지만 본다.
#                proposal.md 「## 요청」에 `- 유형: <유형>` 한 줄. 보드 · 시트 「유형」 칸에 보이고, 시트 주인이 칸에서 바꾸면 그 값이 이긴다.
# --follows:     (약속 v1.13 「재작업」) 이 change 가 이미 끝난(또는 진행 중인) change 를 고치는 일이면 그 key(<약칭>/<이름>).
#                proposal.md 「## 요청」에 `- 고치는 change: <key>` 한 줄 — 보드가 그 change 의 재작업(후속 change)으로 센다.
# --follows-kind · --follows-why: (약속 v1.15 「같은 이슈」) --follows 와 함께 — 같은 이슈의 갈래(same-problem 같은 증상 · 결함이 다시 /
#                same-request 같은 것을 다시 요청)와 한 줄 까닭. 받을 때 change-board 의 tools/same-issue.py --request-file 이 낸
#                newChangeArgs 를 그대로 붙인다. proposal.md 「## 요청」에 `- 같은 이슈: <같은 문제 다시|같은 요청 다시> · <까닭>` 한 줄 —
#                보드가 재작업 줄 · 「같은 이슈 묶음」에 그 갈래 · 까닭을 보인다(이 줄이 없어도 --follows 는 재작업으로 셈).
# --no-worktree: 작업 트리를 만들지 않고 그 저장소 폴더에 바로 만든다(코드 없는 요청 등).
# --link:        (약속 v1.22 「영업 연결」) 영업 비서의 고객 · 영업기회 · 이슈 ID — proposal.md 「## 요청」에
#                `- 고객: CU-0007 · 영업기회: OP-0031 · 이슈: IS-0123` 한 줄(연결의 원천 — 보드 「연결」 탭 · 영업 반영 알림이 이 줄을 읽는다).
#                --event-fp 를 주면 inbox 의 propose 줄 link 로 저절로 정한다(영업 「개발로 보내기」). ID 꼴(CU- · OP- · IS- + 숫자 4자리 이상)이
#                아니면 거절(종료 코드 2). 고객 이름 · 연락처는 쓰지 않는다 — ID 만.
# --review-plan: (change 보드 약속 v1.3 「계획 검토」) proposal.md 「받은 때」 줄 아래에 계획 표시 줄을 쓴다 —
#                change 보드가 그 change 를 「계획 검토」에 두고, 문서 세 개(proposal · spec · design)의 승인(approve)이 모두 모여야
#                「작업 중」으로 간다(그때 inbox 에 plan-approved 한 줄).
#                (대시보드 「새 요청」에서 「스펙 · 설계를 먼저 검토하고 구현」을 체크한 요청 — inbox 줄의 review: true)
# --po-request:  (약속 v1.18) 요청자가 PO — proposal.md 에 PO 요청 줄을 써 보드가 proposal 승인 없이 곧바로 구현으로 둔다.
#                --event-fp 를 주면 inbox 의 propose 줄 po 값으로 저절로 정한다(대시보드 요청). 「스펙 · 설계 먼저」(--review-plan)와 함께면
#                proposal 만 건너뛰고 spec(비즈니스) · design(아키텍트) 승인은 그대로 받는다.
# --event-fp:    (약속 v1.3 「새 요청」) 대시보드 새 요청(inbox 의 propose 줄 fp)에서 만든 change 면, 만든 뒤
#                `collect.py link-request --fp <fp> --key <약칭>/<이름>` 으로 이어 대시보드 줄이 「change 만듦 — <key>」가 되게 한다.
#                약칭은 그 collect.py 옆 repos.json(CHANGEBOARD_REPOS 가 있으면 그것)에서 --repo 와 같은 저장소를 찾아 쓴다.
#                collect.py 는 --board > 환경 변수 · .env 의 CHANGEBOARD_COLLECT > 이 작업 공간의 change-board/collector/collect.py 순으로 찾는다. 잇기에 실패해도 change 만들기는 실패로 치지 않는다(경고만 — 손으로 다시 이으면 된다).
#                (약속 v1.4) 그 collect.py 가 link-request --add 를 알면 덧붙여 잇는다 — 요청 하나를 change 여럿으로 나눌 때
#                같은 --event-fp 로 여러 번 부르면 key 가 쌓여 「change 만듦 — <key1> · <key2>」가 된다(v1.3 수집기면 예전처럼 덮어씀).
# (요청 장부)    (약속 v1.20) --event-fp 가 없으면(채팅 ·
#                음성 · 끝난 change 피드백의 후속 change 등) change 를 만든 뒤 `collect.py add-request --proposal <proposal.md> --key <약칭>/<이름>`
#                으로 change 보드의 요청 장부(이 맥의 requests.json — link-request 와 같은 장부)에 원문 · 받은 때 · 받은 곳 · 요청자 · key 를
#                남긴다 — 시트 「요청」 탭 · 대시보드 「요청」 칸에 보인다. collect.py · 약칭은 --event-fp 와 같은 방법으로 찾고, 그 collect.py 가
#                add-request 를 모르면(v1.19 까지) 건너뛰고 손으로 할 명령만 찍는다. 실패해도 change 만들기는 성공(경고만).
#                번호: 음성은 받은 곳의 접수 번호(V-MMDD-NN), 채팅은 C-MMDD-NN — 같은 날 같은 요청 글로 change 를 여럿 만들면 같은 번호에 쌓인다.
# --requester:   요청자 이름(「역할」 탭 이름 — 메일 주소 아님). 없으면 채팅 · PO 요청은 「PO」.
# --request-id:  앞서 남긴 요청 번호(C-MMDD-NN 등)에 이 change 를 덧붙일 때(요청 글을 change 마다 다르게 나눠 쓴 때).
# --no-ledger:   요청 장부에 남기지 않는다(요청이 아닌 change — 시험 등).
# 끝나면 change 경로 · 작업 트리 · 브랜치를 찍는다. 푸시 · PR 은 하지 않는다.
# (약속 v1.3 「검수 요청」) 일을 마치면 같은 폴더의 review-request.sh <change 폴더> 로 record.md 에 「- 검수 요청 · <시각>」을 쓴다 —
# PR 없는 change 는 그 줄이 있어야 change 보드 「검수 대기」가 되고, 대시보드 Accept 는 「검수 대기」에서만 받는다.
set -euo pipefail
# shellcheck source=_env.sh
. "$(dirname "$0")/_env.sh"

# change 보드 약속 v1.3 「계획 검토」의 표시 줄 — 글자 그대로. 수집기 collector/changeboard/textutil.py PLAN_REVIEW_LINE 과 같아야 한다
# (change-board 저장소의 tests/test_newchange.py 가 둘을 견준다). 바꾸면 docs/CONTRACT.md · 수집기 · 이 줄을 함께.
PLAN_REVIEW_LINE='- 계획 검토: 먼저(스펙 · 설계 승인 뒤 구현)'
# (약속 v1.18 · 2026-12-11) 요청자가 PO 인 change — 보드가 proposal 승인 없이 곧바로 구현으로(수집기 textutil.PO_REQUEST_LINE 과
# 글자 그대로 같아야 한다 — tests/test_newchange.py 가 견준다). --event-fp 의 inbox 줄이 po: true 면 저절로, 아니면 --po-request.
PO_REQUEST_LINE='- 요청자 역할: PO(proposal 승인 없이 곧바로 구현)'
# (약속 v1.13) 유형 낱말 · 줄 머리 — 수집기 collector/changeboard/people.py TYPES · textutil.py TYPE_PREFIX · FOLLOWS_PREFIX 와 같아야 한다
# (tests/test_newchange.py 가 견준다)
CHANGE_TYPES=('결함 수정' '기능 추가' '개선' '운영' '문서 · 영상' '조사')
TYPE_PREFIX='- 유형: '
FOLLOWS_PREFIX='- 고치는 change: '
# (약속 v1.15) 같은 이슈 줄 머리 — 수집기 textutil.py SAME_ISSUE_PREFIX 와 같아야 한다(tests/test_newchange.py 가 견준다)
SAME_ISSUE_PREFIX='- 같은 이슈: '
# (약속 v1.22) 영업 연결 줄 — 수집기 textutil.link_line 과 같은 꼴(tests/test_sales_link.py · test_newchange.py 가 견줌)

REPO="" NAME="" TITLE="" REQ="" TRANSCRIPT="" PROPOSAL="" SOURCE="채팅" BASE="" WORKTREE=1 REVIEW_PLAN=0 PO_REQUEST=0 EVENT_FP="" BOARD="" TYPE="" FOLLOWS=""
FOLLOWS_KIND="" FOLLOWS_WHY="" SOURCE_SET=0 REQUESTER="" REQUEST_ID="" LEDGER=1 LINK="" LINK_LINE=""
ATTACH=()
while [ $# -gt 0 ]; do
  case "$1" in
    --repo) REPO="$2"; shift 2;;
    --name) NAME="$2"; shift 2;;
    --title) TITLE="$2"; shift 2;;
    --request-file) REQ="$2"; shift 2;;
    --transcript) TRANSCRIPT="$2"; shift 2;;
    --proposal-file) PROPOSAL="$2"; shift 2;;
    --source) SOURCE="$2"; SOURCE_SET=1; shift 2;;
    --attach) ATTACH+=("$2"); shift 2;;
    --base) BASE="$2"; shift 2;;
    --no-worktree) WORKTREE=0; shift;;
    --review-plan) REVIEW_PLAN=1; shift;;
    --po-request) PO_REQUEST=1; shift;;
    --event-fp) EVENT_FP="$2"; shift 2;;
    --board) BOARD="$2"; shift 2;;
    --type) TYPE="$2"; shift 2;;
    --follows) FOLLOWS="$2"; shift 2;;
    --follows-kind) FOLLOWS_KIND="$2"; shift 2;;
    --follows-why) FOLLOWS_WHY="$2"; shift 2;;
    --requester) REQUESTER="$2"; shift 2;;
    --request-id) REQUEST_ID="$2"; shift 2;;
    --no-ledger) LEDGER=0; shift;;
    --link) LINK="$2"; shift 2;;
    *) echo "모르는 인자: $1" >&2; exit 2;;
  esac
done
# (v1.17 · 2026-12-10) 받은 곳 = 채팅이면 보드가 proposal 승인 없이 곧바로 「구현 중」에 둔다(수집기 textutil.from_chat).
# 대시보드 새 요청(--event-fp)은 --source 를 따로 주지 않았으면 「대시보드」 — 기본값 「채팅」이 대시보드 요청의 승인을 건너뛰지 않게.
if [ -n "$EVENT_FP" ] && [ "$SOURCE_SET" = 0 ]; then SOURCE="대시보드"; fi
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
if [ -n "$TYPE" ]; then
  # 가운뎃점 앞뒤 빈칸 모양은 가리지 않는다 · 「문서」 · 「영상」은 「문서 · 영상」
  T="$(printf '%s' "$TYPE" | sed -e 's/[[:space:]]*·[[:space:]]*/ · /g' -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//')"
  case "$T" in 문서|영상|"문서 · 영상") T="문서 · 영상";; 결함수정) T="결함 수정";; 기능추가) T="기능 추가";; esac
  OK=0; for t in "${CHANGE_TYPES[@]}"; do [ "$t" = "$T" ] && OK=1; done
  [ "$OK" = 1 ] || { echo "모르는 유형: $TYPE — 고를 수 있는 것: 결함 수정 · 기능 추가 · 개선 · 운영 · 「문서 · 영상」 · 조사" >&2; exit 2; }
  TYPE="$T"
fi
if [ -n "$FOLLOWS" ]; then
  printf '%s' "$FOLLOWS" | grep -Eq '^[A-Za-z0-9._-]+/[a-z0-9][a-z0-9-]*$' ||
    { echo "--follows 는 change key(<저장소 약칭>/<change 이름>): $FOLLOWS" >&2; exit 2; }
fi
SAME_LINE=""
if [ -n "$FOLLOWS_KIND" ] || [ -n "$FOLLOWS_WHY" ]; then
  [ -n "$FOLLOWS" ] || { echo "--follows-kind · --follows-why 는 --follows 와 함께" >&2; exit 2; }
  case "$FOLLOWS_KIND" in
    same-problem|"같은 문제 다시") SAME_LINE="같은 문제 다시";;
    same-request|"같은 요청 다시") SAME_LINE="같은 요청 다시";;
    *) echo "--follows-kind 는 same-problem · same-request(related 는 고치는 change 가 아님 — set-follows.py 로 기록만): $FOLLOWS_KIND" >&2; exit 2;;
  esac
  W="$(printf '%s' "$FOLLOWS_WHY" | tr '\n\r' '  ' | sed -e 's/[[:space:]][[:space:]]*/ /g' -e 's/^ //' -e 's/ $//' | cut -c1-200)"
  [ -n "$W" ] && SAME_LINE="$SAME_LINE · $W"
fi
if [ -n "$REQUEST_ID" ]; then
  printf '%s' "$REQUEST_ID" | grep -Eq '^[CDEV]-[0-9]{4}-[0-9]{2,3}$' ||
    { echo "--request-id 는 요청 번호(C-MMDD-NN · D- · E- · V-): $REQUEST_ID" >&2; exit 2; }
fi
case "$REQUESTER" in *@*) echo "--requester 는 이름(메일 주소 아님): $REQUESTER" >&2; exit 2;; esac
if [ -n "$EVENT_FP" ]; then
  # 시트에서 온 줄은 40자 16진, 이 컴퓨터의 대시보드에서 온 줄은 local:<12자 16진>
  FP_HEX="${EVENT_FP#local:}"; FP_LEN=40; [ "$FP_HEX" = "$EVENT_FP" ] || FP_LEN=12
  case "$FP_HEX" in *[!0-9a-f]*) FP_LEN=-1;; esac
  [ "${#FP_HEX}" = "$FP_LEN" ] || { echo "--event-fp 는 inbox 줄의 fp(40자 16진 또는 local:<12자>): $EVENT_FP" >&2; exit 2; }
  # (v1.18) 수집기가 propose 줄에 적은 po(요청자가 「역할」 탭의 PO 인지)가 참이면 PO 요청 — proposal 승인 생략
  INBOX="${CHANGEBOARD_STATE_DIR:-$CHANGE_WS_ROOT/.change-board/state}/inbox.jsonl"
  if [ "$PO_REQUEST" = 0 ] && [ -f "$INBOX" ] && python3 - "$INBOX" "$EVENT_FP" <<'PY'
import json, sys
po = None
for line in open(sys.argv[1], encoding="utf-8"):
    try:
        d = json.loads(line)
    except ValueError:
        continue
    if d.get("kind") == "propose" and d.get("fp") == sys.argv[2] and "po" in d:
        po = bool(d["po"])
sys.exit(0 if po else 1)
PY
  then PO_REQUEST=1; fi
fi

# (약속 v1.22) 영업 연결: --link 를 받았거나, --event-fp 의 inbox propose 줄에 link 가 있으면 proposal 연결 줄을 만든다(ID 꼴만 본다)
INBOX="${CHANGEBOARD_STATE_DIR:-$CHANGE_WS_ROOT/.change-board/state}/inbox.jsonl"
if [ -n "$LINK" ] || { [ -n "$EVENT_FP" ] && [ -f "$INBOX" ]; }; then
  LINK_LINE="$(python3 - "$LINK" "${EVENT_FP:-}" "$INBOX" <<'PY'
import json, re, sys
spec, fp, inbox = sys.argv[1], sys.argv[2], sys.argv[3]
ids = {}
if spec.strip():
    for tok in spec.split():
        k, _, v = tok.partition("=")
        ids[k] = v
elif fp:
    try:
        for line in open(inbox, encoding="utf-8"):
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("kind") == "propose" and d.get("fp") == fp and isinstance(d.get("link"), dict):
                l = d["link"]
                ids = {"고객": l.get("customer", ""), "영업기회": l.get("opportunity", ""), "이슈": l.get("issue", "")}
    except OSError:
        pass
ids = {k: v for k, v in ids.items() if v}
pat = {"고객": r"CU-\d{4,}", "영업기회": r"OP-\d{4,}", "이슈": r"IS-\d{4,}"}
bad = [k for k, v in ids.items() if k not in pat or not re.fullmatch(pat[k], v)]
if bad:
    print("BAD " + ",".join(bad))
    sys.exit(0)
if not ("고객" in ids or "이슈" in ids):
    sys.exit(0)
parts = ["고객: " + ids.get("고객", "-")]
if "영업기회" in ids:
    parts.append("영업기회: " + ids["영업기회"])
if "이슈" in ids:
    parts.append("이슈: " + ids["이슈"])
print("- " + " · ".join(parts))
PY
)"
  case "$LINK_LINE" in BAD*) echo "--link 의 ID 꼴이 맞지 않음(고객=CU-0007 영업기회=OP-0031 이슈=IS-0123): $LINK_LINE" >&2; exit 2;; esac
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

[ -d "$WT/openspec" ] || { echo "openspec/ 가 없는 저장소: $WT" >&2; exit 4; }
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
  [ "$PO_REQUEST" = 1 ] && echo "$PO_REQUEST_LINE"
  [ -n "$TYPE" ] && echo "${TYPE_PREFIX}${TYPE}"
  [ -n "$FOLLOWS" ] && echo "${FOLLOWS_PREFIX}${FOLLOWS}"
  [ -n "$SAME_LINE" ] && echo "${SAME_ISSUE_PREFIX}${SAME_LINE}"
  [ -n "$LINK_LINE" ] && echo "$LINK_LINE"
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
[ "$REVIEW_PLAN" = 1 ] && echo "계획 검토: 먼저 — change 보드 「계획 검토」, 대시보드에서 proposal · spec · design 승인을 모두 받은 뒤 구현"
[ "$PO_REQUEST" = 1 ] && echo "요청자 역할: PO — proposal 승인 없이 곧바로 구현(보드가 proposal 을 승인된 것으로 셈)"
[ -n "$TYPE" ] && echo "유형: $TYPE"
[ -n "$FOLLOWS" ] && echo "고치는 change: $FOLLOWS — 보드가 그 change 의 재작업(후속 change)으로 셈"
[ -n "$SAME_LINE" ] && echo "같은 이슈: $SAME_LINE"
echo "검수 요청: 일을 마치면 $(dirname "$0")/review-request.sh $CH — 그 전에는 change 보드 「구현 중」(Accept 는 거절됨)"

# (약속 v1.35) 구현 전 확인 — 보드에 도구가 있으면 record.md 에 「아직」 줄을 둔다. 도구가 돌면 그 자리에 결과를 쓰고, 이 줄이 남아 있으면 review-request.sh 가 거절한다
PRE_COLLECT="${BOARD:-${CHANGEBOARD_COLLECT:-}}"
PREFLIGHT="${PRE_COLLECT:+$(dirname "$(dirname "$PRE_COLLECT")")/tools/preflight.py}"
if [ -n "$PREFLIGHT" ] && [ -f "$PREFLIGHT" ]; then
  printf '# 기록 — %s\n\n## 구현 전 확인\n\n- 아직 하지 않음\n' "$NAME" > "$CH/record.md"
  echo "구현 전 확인: proposal 을 채운 뒤, 구현을 시작하기 전에 — python3 $PREFLIGHT $CH"
fi

# (약속 v1.3) 대시보드 새 요청이면 그 줄을 이 change 에 잇는다 · (약속 v1.20) 아니면 요청 장부에 남긴다 — 실패해도 change 는 그대로(경고만)
if [ -n "$EVENT_FP" ] || [ "$LEDGER" = 1 ]; then
  COLLECT="${BOARD:-${CHANGEBOARD_COLLECT:-}}"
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
  if [ -n "$EVENT_FP" ]; then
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
  else
    # (약속 v1.20) 채팅 · 음성 요청 — 요청 장부(시트 「요청」 탭)에 원문 · 받은 때 · 받은 곳 · 요청자 · key
    LEDGER_ARGS=(add-request --proposal "$CH/proposal.md" --key "$SHORT/$NAME")
    [ -n "$REQUESTER" ] && LEDGER_ARGS+=(--requester "$REQUESTER")
    [ -n "$REQUEST_ID" ] && LEDGER_ARGS+=(--id "$REQUEST_ID")
    if [ -z "$COLLECT" ] || [ ! -f "$COLLECT" ]; then
      echo "경고: change 보드 수집기(collect.py)를 찾지 못해 요청 장부에 남기지 못함 — --board 로 주고 손으로: python3 <collect.py> add-request --proposal $CH/proposal.md --key <약칭>/$NAME" >&2
    elif [ -z "$SHORT" ]; then
      echo "요청 장부: $REPO 는 change 보드 등록 저장소가 아니라 남기지 않음"
    elif ! grep -q -- '"add-request"' "$COLLECT" 2>/dev/null; then
      echo "경고: 이 change 보드 수집기는 요청 장부(약속 v1.20 add-request)를 모름 — 수집기를 올린 뒤 손으로: python3 $COLLECT ${LEDGER_ARGS[*]}" >&2
    elif python3 "$COLLECT" "${LEDGER_ARGS[@]}"; then
      :
    else
      echo "경고: 요청 장부에 남기지 못함(위 까닭) — change 는 만들었음. 손으로: python3 $COLLECT ${LEDGER_ARGS[*]}" >&2
    fi
  fi
fi
exit 0
