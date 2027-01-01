#!/bin/bash
# 검수 요청 — 일을 마친 change 를 「검수 대기」로 올리는 신호(change 보드 약속 v1.3 「검수 요청」 — change-board/docs/CONTRACT.md).
# 열린 PR 이 없는 change(원격 없는 저장소 · 코드 없는 change)는 record.md 가 있다는 것만으로는 「검수 대기」가 아니다 —
# 작업 중에도 record.md 를 쓰기 때문이다. 일을 마친 오케스트레이터가 이 도구로 record.md 에 아래 줄을 쓰면 수집기가
# 그 change 를 「검수 대기」로 보고, 그때부터만 대시보드 Accept 가 열린다(다른 단계의 Accept 는 「거절: 아직 검수 대기가 아님(…)」).
#
#   review-request.sh <change 폴더(…/openspec/changes/<이름>)> [--at "YYYY-MM-DD HH:MM"]   줄을 쓴다(있으면 시각만 바꿈)
#   review-request.sh <change 폴더> --clear                                                  줄을 지운다(다시 일을 시작할 때)
#
# 쓰는 줄(글자 그대로 — 수집기 collector/changeboard/textutil.py REVIEW_REQUEST_PREFIX 와 같아야 한다.
# change-board/collector/tests/test_newchange.py 가 둘을 견준다):
#   ## 검수 요청
#
#   - 검수 요청 · 2026-12-06 10:30
# record.md 가 없으면 「# 기록 — <이름>」 머리와 함께 만든다. 커밋하지 않는다(작업 커밋에 함께 넣는다 — 원격 없는 저장소의
# Accept 는 change 폴더 안의 미커밋 파일을 archive 커밋에 함께 넣는다). PR 이 있는 change 는 이 줄과 상관없이 PR 로 본다
# (열린 PR · 초안 아님 = 검수 대기).
#
# archive 미리 보기(수집기 accept 가 archive 에서 멈추지 않게 — CONTRACT 「검수 요청」):
#   줄을 쓰기 전에 그 change 가 든 저장소의 openspec/ 를 임시 폴더에 복사하고, 거기서 `openspec archive <이름> --yes` 를
#   돌려 본다(stdin /dev/null · NO_COLOR=1 CI=1 — 수집기 accept 와 같은 부름). 복사는 openspec 이 읽는 글 파일
#   (.md · .yaml · .yml)만 하고, 다른 change 는 빼며, archive 아래는 같은 이름의 빈 폴더만 만든다(날짜 폴더 겹침 검사용).
#   openspec 은 검증에 걸려 멈춰도 종료 코드 0 을 주므로 출력의 멈춤 신호(OPENSPEC_ABORT_MARKS — 수집기
#   collector/changeboard/actions.py OPENSPEC_ABORT_MARKS 와 같은 글자, 시험이 견준다)와 「archive 뒤에도 change 폴더가
#   남음」으로 판단한다. 실패하면 스펙 이름 · ✗ 줄 · 고칠 곳을 stderr 에 찍고 종료 코드 2 — 줄은 쓰지 않는다.
#   실제 파일은 바꾸지 않고, 임시 폴더는 지운다. 미리 보기를 건너뛰는 인자는 없다(검수 대기에 올라간 뒤
#   Accept 가 archive 에서 멈추면 사람이 한 번 더 눌러야 하기 때문).
#   openspec CLI(CHANGEBOARD_OPENSPEC → <저장소>/node_modules/.bin/openspec → PATH)를 찾지 못하면 알리고 건너뛴다
#   (예전처럼 줄을 쓴다). --clear 는 미리 보지 않는다.
#
# deploy.json 미리 보기(약속 v1.6 「운영 반영」 — CONTRACT):
#   change 폴더에 deploy.json 이 있으면(Accept 하면 운영에 나가는 것 — 운영 SQL · 홈페이지 가지 · k8s PR · 배포 확인)
#   archive 미리 보기보다 먼저 본다. 실패하면 까닭을 stderr 에 찍고 종료 코드 2 — 줄은 쓰지 않는다. 보는 것:
#   - 꼴: 수집기 collector/changeboard/deployplan.py parse_deploy 와 같은 규칙 · 같은 까닭 글(시험이 견준다).
#   - prod_sql 의 file · verify 가 저장소에 있는지(저장소 뿌리 기준 상대 경로 — openspec/ 의 부모).
#   - 결과 표시 낱말(DEPLOY_SQL_MARKS — 수집기 deploys.SQL_MARKS 와 같은 글자)이 SQL 에 없는지(있으면 수집기가 멈춤).
#   - file 이 두 번 돌려도 되는 꼴인지: create … if not exists · create or replace · drop … if exists · add column if not exists ·
#     insert … on conflict(또는 where not exists) · 이름 있는 제약은 먼저 drop constraint if exists. do 블록 · 함수 본문 안은 보지 않는다
#     (거기서 있는지 보고 하면 된다). 도구 꼴만 본다 — SQL 의 뜻은 읽지 않는다.
#   - verify 가 raise exception 을 가지는지(틀리면 실패해야 수집기가 안다) · 바꾸는 문장이 없는지.
#   git 에 아직 없는 파일 · verify 없는 SQL 은 알리기만 한다. deploy.json 이 없으면 아무것도 보지 않는다.
set -euo pipefail

# shellcheck source=_env.sh
. "$(dirname "$0")/_env.sh"   # 작업 공간 설정 · 보드 폴더, Windows Git Bash 의 python3 도

# 바꾸면 docs/CONTRACT.md · 수집기 textutil.REVIEW_REQUEST_PREFIX · 이 줄을 함께.
REVIEW_REQUEST_PREFIX='- 검수 요청 · '
REVIEW_REQUEST_HEAD='## 검수 요청'
# 바꾸면 수집기 actions.OPENSPEC_ABORT_MARKS 와 함께(| 로 나눔). openspec 이 찍는 고정 영어 문구의 줄 머리.
OPENSPEC_ABORT_MARKS='Aborted|Validation errors'
# 바꾸면 수집기 deploys.SQL_MARKS 와 함께(| 로 나눔). run_prod_sql.py 가 결과로 찍는 낱말 — SQL 파일에 있으면 결과를 가릴 수 없다.
DEPLOY_SQL_MARKS='Success|No rows returned|ERROR|error:|Failed'
ARCHIVE_CHECK_TIMEOUT=180

DIR="" AT="" CLEAR=0 SKIP_VERIFY=""
while [ $# -gt 0 ]; do
  case "$1" in
    --at) AT="$2"; shift 2;;
    --skip-verify) SKIP_VERIFY="$2"; shift 2;;
    --clear) CLEAR=1; shift;;
    -*) echo "모르는 인자: $1" >&2; exit 2;;
    *) [ -z "$DIR" ] || { echo "change 폴더는 하나만: $1" >&2; exit 2; }; DIR="$1"; shift;;
  esac
done
[ -n "$DIR" ] || { echo "쓰는 법: review-request.sh <change 폴더> [--at \"YYYY-MM-DD HH:MM\"] [--clear] [--skip-verify \"<까닭>\"]" >&2; exit 2; }
[ -d "$DIR" ] || { echo "change 폴더 없음: $DIR" >&2; exit 2; }
DIR="$(cd "$DIR" && pwd)"
case "$DIR" in
  */openspec/changes/archive/*) echo "archive 된 change 임: $DIR" >&2; exit 2;;
  */openspec/changes/*) ;;
  *) echo "openspec/changes/<이름> 폴더가 아님: $DIR" >&2; exit 2;;
esac
[ -f "$DIR/proposal.md" ] || { echo "proposal.md 없음(change 폴더가 아님): $DIR" >&2; exit 2; }
[ -n "$AT" ] || AT="$(date '+%Y-%m-%d %H:%M')"
case "$AT" in *$'\n'*|"") echo "--at 은 한 줄: $AT" >&2; exit 2;; esac

# ---- 검증 관문(2026-12-09 사용자 「specify 때 … 기존 spec 들과의 충돌, 모순 등을 검증하는가? design 때 … 재사용, 충돌, 아키텍처 (컨스티튜션) 검증
# … 안거친다면 뭔가 조치가 필요」) — spec-check.sh 가 쓴 verify.md 가 지금 문서(proposal · specs · design)를 본 것이고 「판정: 통과」여야 받는다.
# 통과가 아니어도 record.md 「## 승인」에 proposal · spec · design 승인이 다 있으면 받는다(사람이 지적을 보고 승인함).
# --skip-verify "<까닭>": 스펙 델타가 없는 문서 · 데모 change — record.md 에 「- 검증 생략 · <시각> · <까닭>」 줄을 남기고 건너뜀.
if [ "$CLEAR" = 0 ]; then
  if [ -n "$SKIP_VERIFY" ]; then
    case "$SKIP_VERIFY" in *$'\n'*) echo "--skip-verify 까닭은 한 줄" >&2; exit 2;; esac
    grep -qF -- "- 검증 생략 · " "$DIR/record.md" 2>/dev/null || printf '%s\n' "- 검증 생략 · $AT · $SKIP_VERIFY" >> "$DIR/record.md"
  else
python3 -I - "$DIR" <<'PY' || exit $?
import hashlib, os, re, sys
cdir = sys.argv[1]
PLAN = "- 계획 검토: 먼저(스펙 · 설계 승인 뒤 구현)"   # spec-check.py PLAN_REVIEW_LINE 과 같게
def docs_hash():   # spec-check.py docs_hash 와 같은 방법
    h = hashlib.sha256()
    files = [os.path.join(cdir, "proposal.md"), os.path.join(cdir, "design.md")]
    for root, _, names in os.walk(os.path.join(cdir, "specs")):
        files += [os.path.join(root, n) for n in names if n.endswith(".md")]
    for f in sorted(files):
        if not os.path.isfile(f):
            continue
        t = open(f, encoding="utf-8").read()
        t = "\n".join(l for l in t.split("\n") if l.strip() != PLAN)
        h.update(os.path.relpath(f, cdir).encode() + b"\0" + t.encode() + b"\0")
    return h.hexdigest()[:16]
def approved_all():
    p = os.path.join(cdir, "record.md")
    if not os.path.isfile(p):
        return False
    t = open(p, encoding="utf-8").read()
    m = re.search(r"(?ms)^## 승인\s*$(.*?)(?=^## |\Z)", t)
    got = set()
    for l in (m.group(1).splitlines() if m else []):
        # 줄 꼴은 수집기 approval_line 「- <시각> · <문서> · <그룹> · <이름>」(12-12 고침 — 첫 칸만 보던 탓에 승인을 하나도 못 셈),
        # 옛 꼴 「- <문서> · …」도 받는다. 거절 줄(「거절」이 든 줄)은 세지 않는다.
        parts = [x.strip() for x in l.strip().lstrip("-").strip().split(" · ")]
        if any("거절" in x for x in parts):
            continue
        for k in parts[:2]:
            if k in ("proposal", "spec", "design"):
                got.add(k)
                break
    return got >= {"proposal", "spec", "design"}
v = os.path.join(cdir, "verify.md")
tool = "bash .claude/tools/change/spec-check.sh " + cdir
if not os.path.isfile(v):
    if approved_all():
        sys.exit(0)
    print("검수 요청 거절 — 검증(verify.md)이 없음. 먼저: " + tool + "  (스펙 없는 문서 · 데모 change 면 --skip-verify \"<까닭>\")", file=sys.stderr)
    sys.exit(4)
t = open(v, encoding="utf-8").read()
mh = re.search(r"docs=([0-9a-f]{16})", t)
lines = [l.strip() for l in t.split("\n") if l.strip() and not l.strip().startswith("<!--")]
verdict = lines[-1] if lines else ""
if not re.match(r"^판정:\s*통과\s*$", verdict):
    if approved_all():
        sys.exit(0)
    print("검수 요청 거절 — 검증 판정이 통과가 아님(%s). 고칠 것을 반영하고 다시 검증하거나, 대시보드에서 proposal · spec · design 승인을 받으세요: %s" % (verdict, v), file=sys.stderr)
    sys.exit(4)
if not mh or mh.group(1) != docs_hash():
    if approved_all():
        sys.exit(0)
    print("검수 요청 거절 — 검증 뒤 proposal · specs · design 이 바뀌었음. 다시: " + tool, file=sys.stderr)
    sys.exit(4)
PY
  fi
fi

# ---- 구현 전 확인(2026-12-27 · 약속 v1.35) — new-change.sh 가 record.md 에 둔 「아직」 줄이 그대로면 거절한다. 절이 없는 change(그 전에 만든 것)는 지나간다.
if [ "$CLEAR" = 0 ] && [ -f "$DIR/record.md" ] && python3 -I - "$DIR/record.md" <<'PY'
import re, sys
m = re.search(r"(?ms)^## 구현 전 확인\s*$(.*?)(?=^## |\Z)", open(sys.argv[1], encoding="utf-8").read())
sys.exit(0 if m and m.group(1).strip() == "- 아직 하지 않음" else 1)
PY
then
  echo "검수 요청 거절 — 구현 전 확인을 하지 않음. 먼저: python3 <change 보드>/tools/preflight.py $DIR" >&2
  exit 4
fi

# ---- 기존 설계와의 관계(2026-12-27 · 약속 v1.36) — 앞선 설계를 조사한 change 는 design.md 에 이어 씀 · 넓힘 · 바꿈과 까닭이 있어야 한다.
# 조사가 없던 때 만든 change 와 앞선 설계가 없는 change 는 지나간다. 판단은 보드의 도구가 한다(도구가 없는 맥에서는 보지 않음).
PRIOR_TOOL="$CHANGEBOARD_ROOT/tools/prior.py"
if [ "$CLEAR" = 0 ] && [ -f "$PRIOR_TOOL" ]; then
  PRIOR_SAYS="$(python3 "$PRIOR_TOOL" check "$DIR" 2>&1)" || {
    [ "$?" = 4 ] && { printf '검수 요청 거절 — 기존 설계와의 관계가 design.md 에 없거나 덜 됨.\n%s\n' "$PRIOR_SAYS" >&2; exit 4; }
    printf '알림: 기존 설계 확인을 돌리지 못함 — %s\n' "$(printf '%s' "$PRIOR_SAYS" | tail -1)" >&2
  }
fi

# ---- 프롬프트 기록(2026-12-28 · 약속 v1.39) — 모델을 부르는 change 의 prompts.json 이 코드와 맞는지 보고 알린다. 거절하지 않는다(까닭: change-prompts design.md 2.3).
PROMPTS_TOOL="$CHANGEBOARD_ROOT/tools/prompts.py"
if [ "$CLEAR" = 0 ] && [ -f "$PROMPTS_TOOL" ]; then
  PROMPTS_SAYS="$(python3 "$PROMPTS_TOOL" check "$DIR" 2>&1)" ||
    printf '알림: 프롬프트 기록을 확인해 주세요(검수 요청은 그대로 합니다).\n%s\n' "$PROMPTS_SAYS" >&2
fi

# ---- 다른 change 폴더 미리 보기(2026-12-27 — 되돌아보기 시험이 끝난 change 의 e2e 사진을 옛 자리에 다시 만들어 PR 에 섞였고,
# Accept 때에야 「PR 에 다른 change 도 있음」으로 멈췄다). origin/main 과 견줘 이 가지가 다른 change 폴더를 가지면:
#   main 에서 이미 archive 된 change → 거절(끝 코드 2 · 섞여 든 파일이다) · 아직 열린 change(앞 change 위에 쌓음) → 알리기만.
# origin/main 이 없으면(원격 없는 저장소) 보지 않는다. 받아 오지(fetch) 않는다.
if [ "$CLEAR" = 0 ]; then
python3 -I - "$DIR" <<'PY' || exit $?
import os, re, subprocess, sys
cdir = sys.argv[1]
me = os.path.basename(cdir)
repo = os.path.dirname(os.path.dirname(os.path.dirname(cdir)))
def git(*a):
    r = subprocess.run(["git", "-C", repo, "-c", "core.quotepath=off", *a], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None
diff = git("diff", "--no-renames", "--relative", "--name-only", "--diff-filter=d", "origin/main...HEAD", "--", "openspec/changes")
if diff is None:
    sys.exit(0)
arch = {re.sub(r"^\d{4}-\d\d-\d\d-", "", x) for x in (git("ls-tree", "--name-only", "origin/main:./openspec/changes/archive") or "").split("\n") if x}
others = {}
for f in diff.split("\n"):
    parts = f.split("/")
    if len(parts) > 3 and parts[2] not in ("archive", me):
        others.setdefault(parts[2], []).append(f)
stray = {k: v for k, v in others.items() if k in arch}
for k in sorted(set(others) - set(stray)):
    print("알림: 이 가지에 다른 열린 change 도 있음(%s) — 그 change 가 먼저 병합돼야 Accept 된다" % k, file=sys.stderr)
if stray:
    print("검수 요청 거절 — 이미 archive 된 change 의 파일이 이 가지에 섞임(Accept 가 멈춘다). 빼고 다시 부른다:", file=sys.stderr)
    for k, v in sorted(stray.items()):
        print("  - openspec/changes/%s — 파일 %d개(예: %s)" % (k, len(v), v[0]), file=sys.stderr)
    sys.exit(2)
PY
fi

# ---- 영향 수준(2026-12-27 · 약속 v1.38) — 만든 에이전트가 record.md 「## 영향 수준」에 적었는지만 본다(보드의 카드에 신호로 보인다). 모델을 부르지 않는다.
# 줄이 없거나 꼴이 틀리거나 피드백 뒤에 다시 보지 않았으면 거절하고, 적는 명령을 보인다. 도구가 돌지 못하면 알리고 지나간다.
IMPACT_TOOL="$CHANGEBOARD_ROOT/tools/impact-level.py"
if [ "$CLEAR" = 0 ] && [ -f "$IMPACT_TOOL" ]; then
  IMPACT_SAYS="$(python3 "$IMPACT_TOOL" gate "$DIR" 2>&1)" || {
    [ "$?" = 4 ] && { printf '검수 요청 거절 — %s\n' "$IMPACT_SAYS" >&2; exit 4; }
    printf '알림: 영향 수준 확인을 돌리지 못함 — %s\n' "$(printf '%s' "$IMPACT_SAYS" | tail -1)" >&2
    IMPACT_SAYS=""
  }
  [ -z "$IMPACT_SAYS" ] || printf '%s\n' "$IMPACT_SAYS" >&2
fi

# ---- 검수 결과물(2026-12-30) — 검수자가 열어 볼 영상 · 사진 · 문서나 없는 까닭이 record.md 에 있는지 본다. 모델 · 네트워크를 쓰지 않는다.
# 둘 다 없으면 거절하고 적는 법을 보인다. 피드백 뒤에 새 결과물이나 고친 것이 없으면 알리기만 한다. 도구가 돌지 못하면 알리고 지나간다.
RESULTS_TOOL="$CHANGEBOARD_ROOT/tools/results.py"
if [ "$CLEAR" = 0 ] && [ -f "$RESULTS_TOOL" ]; then
  RESULTS_SAYS="$(python3 "$RESULTS_TOOL" check "$DIR" 2>&1)" || {
    [ "$?" = 4 ] && { printf '검수 요청 거절 — %s\n' "$RESULTS_SAYS" >&2; exit 4; }
    printf '알림: 검수 결과물 확인을 돌리지 못함 — %s\n' "$(printf '%s' "$RESULTS_SAYS" | tail -1)" >&2
    RESULTS_SAYS=""
  }
  [ -z "$RESULTS_SAYS" ] || printf '%s\n' "$RESULTS_SAYS" >&2
fi

if [ "$CLEAR" = 0 ] && [ -f "$DIR/deploy.json" ]; then
python3 -I - "$DIR" "$DEPLOY_SQL_MARKS" <<'PY' || exit $?
import json, os, re, subprocess, sys
cdir, marks = sys.argv[1], tuple(m for m in sys.argv[2].split("|") if m)
repo = os.path.dirname(os.path.dirname(os.path.dirname(cdir)))   # …/<저장소>/openspec/changes/<이름>


def say(*lines):
    for x in lines:
        print(x, file=sys.stderr)


# ---- 꼴: 수집기 collector/changeboard/deployplan.py parse_deploy 와 같은 규칙 · 같은 까닭 글(시험이 견준다) ----
TOP_KEYS = ("prod_sql", "homepage", "k8s_prs", "deploy_check")
PATH_RE = re.compile(r"^[\w.@+/-]+$")
BRANCH_RE = re.compile(r"^[\w.@+/-]+$")
PR_RE = re.compile(r"^([\w.-]+/[\w.-]+)#([1-9][0-9]{0,6})$")
MAX_ITEMS = 20


def _bad_path(p, ext):
    if not isinstance(p, str) or not p.strip():
        return "이 비었음"
    if p.startswith("/") or "\\" in p or any(x in ("", ".", "..") for x in p.split("/")):
        return "은 저장소 안 상대 경로여야 함(%s)" % p
    if not PATH_RE.match(p):
        return "에 쓸 수 없는 글자가 있음(%s)" % p
    if ext and not p.endswith(ext):
        return "은 %s 파일이어야 함(%s)" % (ext, p)
    return None


def _bad_branch(b):
    if not isinstance(b, str) or not b:
        return "가지 이름이 비었음"
    if (not BRANCH_RE.match(b) or b.startswith(("-", "/")) or b.endswith(("/", ".lock", "."))
            or ".." in b or "//" in b or b in ("HEAD", "main", "master")):
        return "쓸 수 없는 가지 이름(%s)" % b
    return None


def parse_deploy(text):
    try:
        d = json.loads(text)
    except ValueError as e:
        return None, "JSON 이 아님(%s)" % str(e).split(":")[0]
    if not isinstance(d, dict):
        return None, "맨 위가 객체가 아님"
    bad = sorted(k for k in d if k not in TOP_KEYS)
    if bad:
        return None, "모르는 칸: %s" % ", ".join(bad)
    out = {"prod_sql": [], "homepage": [], "k8s_prs": [], "deploy_check": None}
    sql = d.get("prod_sql", [])
    if not isinstance(sql, list):
        return None, "prod_sql 은 목록이어야 함"
    for i, it in enumerate(sql):
        if not isinstance(it, dict) or not set(it) <= {"file", "verify"}:
            return None, "prod_sql[%d] 은 {\"file\", \"verify\"(선택)}" % i
        err = _bad_path(it.get("file"), ".sql")
        if err:
            return None, "prod_sql[%d].file %s" % (i, err)
        v = it.get("verify")
        if v is not None:
            err = _bad_path(v, ".sql")
            if err:
                return None, "prod_sql[%d].verify %s" % (i, err)
            if v == it["file"]:
                return None, "prod_sql[%d].verify 가 file 과 같음" % i
        if any(x["file"] == it["file"] for x in out["prod_sql"]):
            return None, "prod_sql 에 같은 파일이 두 번(%s)" % it["file"]
        out["prod_sql"].append({"file": it["file"], "verify": v})
    hp = d.get("homepage", [])
    if not isinstance(hp, list):
        return None, "homepage 는 목록이어야 함"
    for i, it in enumerate(hp):
        if not isinstance(it, dict) or set(it) != {"branch"}:
            return None, "homepage[%d] 은 {\"branch\": 가지}" % i
        err = _bad_branch(it["branch"])
        if err:
            return None, "homepage[%d] %s" % (i, err)
        if it["branch"] in out["homepage"]:
            return None, "homepage 에 같은 가지가 두 번(%s)" % it["branch"]
        out["homepage"].append(it["branch"])
    k8s = d.get("k8s_prs", [])
    if not isinstance(k8s, list):
        return None, "k8s_prs 는 목록이어야 함"
    for i, it in enumerate(k8s):
        if not isinstance(it, str) or not PR_RE.match(it):
            return None, "k8s_prs[%d] 은 \"owner/repo#번호\"" % i
        if it not in out["k8s_prs"]:
            out["k8s_prs"].append(it)
    dc = d.get("deploy_check")
    if dc is not None:
        if not isinstance(dc, dict) or not set(dc) <= {"workflow", "url", "bundle_text"}:
            return None, "deploy_check 는 {\"workflow\", \"url\"(선택), \"bundle_text\"(선택)}"
        wf = dc.get("workflow")
        if not isinstance(wf, str) or not wf.strip() or "\n" in wf or len(wf) > 200:
            return None, "deploy_check.workflow 가 비었거나 한 줄이 아님"
        url, txt = dc.get("url"), dc.get("bundle_text")
        if url is not None and (not isinstance(url, str) or not re.match(r"^https://[^\s\"'<>]+$", url)):
            return None, "deploy_check.url 은 https:// 주소"
        if txt is not None and (not isinstance(txt, str) or not txt.strip() or "\n" in txt or len(txt) > 200):
            return None, "deploy_check.bundle_text 는 한 줄 글(200자까지)"
        if txt is not None and url is None:
            return None, "deploy_check.bundle_text 는 url 과 함께"
        out["deploy_check"] = {"workflow": wf.strip(), "url": url, "text": txt}
    n = len(out["prod_sql"]) + len(out["homepage"]) + len(out["k8s_prs"])
    if n > MAX_ITEMS:
        return None, "항목이 너무 많음(%d — %d개까지)" % (n, MAX_ITEMS)
    return out, None


# ---- 운영 SQL 이 두 번 돌려도 되는 꼴인지(도구 꼴만 — 뜻은 보지 않는다) ----
DOLLAR = re.compile(r"\$(?:[A-Za-z_][A-Za-z0-9_]*)?\$")


def strip_sql(text, keep_bodies=False):
    """주석을 지우고 '글자'는 '' 로. 달러 따옴표 본문(함수 본문 · do 블록)은 자리표 $body$ 하나로(keep_bodies 면 본문을 남김)."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if text.startswith("--", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            out.append(" ")
            i = n if j < 0 else j + 2
            continue
        if c == "'":
            j = i + 1
            while j < n:
                if text[j] == "'" and text[j + 1:j + 2] == "'":
                    j += 2
                    continue
                if text[j] == "'":
                    break
                j += 1
            out.append("''")
            i = j + 1
            continue
        m = DOLLAR.match(text, i)
        if m:
            j = text.find(m.group(0), m.end())
            body = text[m.end():n if j < 0 else j]
            out.append(" " + strip_sql(body, True) + " " if keep_bodies else " $body$ ")
            i = n if j < 0 else j + len(m.group(0))
            continue
        out.append(c)
        i += 1
    return "".join(out)


def statements(text):
    return [s for s in (" ".join(x.split()).lower() for x in strip_sql(text).split(";")) if s]


NAME = r'("[^"]+"|[\w.]+)'
CREATE_HEAD = re.compile(r"^create (?:(?:unique|temp|temporary|unlogged|materialized|constraint|or replace) )*(\w+) (?:concurrently )?" + NAME)


def sql_problems(text):
    """두 번 돌리면 실패하거나 줄이 늘어나는 문장 → [까닭]. do 블록 · 함수 본문 안은 보지 않는다(거기서 있는지 보고 하면 됨)."""
    out, seen = [], []
    for k, s in enumerate(statements(text), 1):
        short = s[:70] + ("…" if len(s) > 70 else "")
        why = None
        if s.startswith("do ") or s in ("do", "begin", "commit", "rollback") or s.startswith(("begin ", "commit ", "start transaction")):
            why = None
        elif s.startswith("create "):
            m = CREATE_HEAD.match(s)
            kind, name = (m.group(1), m.group(2)) if m else ("?", "?")
            dropped = any(re.match(r"^drop %s if exists %s(?:\s|$)" % (re.escape(kind), re.escape(name)), x) for x in seen)
            if not (s.startswith("create or replace ") or " if not exists " in " " + s + " " or dropped):
                why = "create %s — if not exists · or replace 가 없음(없으면 먼저 drop %s if exists %s, 아니면 do 블록 안에서)" % (kind, kind, name)
        elif s.startswith("drop ") and not re.match(r"^drop (?:materialized view|\w+) (?:concurrently )?if exists ", s):
            why = "drop — if exists 가 없음"
        elif s.startswith("alter table "):
            if re.search(r"\badd column (?!if not exists)", s) or re.search(r"\badd (?!column\b|constraint\b|if\b|primary\b|unique\b|foreign\b|check\b|exclude\b)\w", s):
                why = "add column — if not exists 가 없음"
            elif re.search(r"\b(?:drop column|drop constraint) (?!if exists)", s) or re.search(r"\bdrop (?!column\b|constraint\b|not\b|default\b|identity\b|expression\b)\w", s):
                why = "drop column · constraint — if exists 가 없음"
            elif re.search(r"\badd (?:primary key|unique|foreign key|check|exclude)\b", s):
                why = "이름 없는 제약 — add constraint <이름> 으로 쓰고 먼저 drop constraint if exists <이름>"
            elif re.search(r"\brename\b", s):
                why = "rename — 두 번 돌리면 실패(do 블록에서 있을 때만)"
            else:
                for c in re.findall(r"\badd constraint " + NAME, s):
                    if not re.search(r"\bdrop constraint if exists %s\b" % re.escape(c), " ".join(seen + [s.split("add constraint " + c)[0]])):
                        why = "add constraint %s — 먼저 drop constraint if exists %s" % (c, c)
                        break
        elif re.match(r"^alter type \S+ add value (?!if not exists)", s):
            why = "alter type … add value — if not exists 가 없음"
        elif re.match(r"^alter publication \S+ add table ", s):
            why = "alter publication … add table — 이미 들어 있으면 실패(do 블록에서 pg_publication_tables 를 보고)"
        elif s.startswith("insert ") and not re.search(r"\bon conflict\b|\bwhere not exists\b", s):
            why = "insert — on conflict · where not exists 가 없어 두 번 돌리면 줄이 늘어남"
        if why:
            out.append("%d번째 문장 「%s」: %s" % (k, short, why))
        seen.append(s)
    return out


WRITE = re.compile(r"\b(insert|update|delete|truncate|create|alter|drop|grant|revoke)\b")


def verify_problems(text):
    body = " ".join(strip_sql(text, keep_bodies=True).split()).lower()
    out = []
    if "raise exception" not in body:
        out.append("raise exception 이 없음 — 확인 질의는 틀리면 do 블록에서 raise exception 으로 실패해야 수집기가 안다(select 만으로는 늘 성공)")
    w = sorted(set(WRITE.findall(body)))
    if w:
        out.append("확인 질의가 바꾸는 문장을 가짐(%s) — 읽기만" % ", ".join(w))
    return out


def tracked(path):
    try:
        return subprocess.run(["git", "-C", repo, "ls-files", "--error-unmatch", "--", os.path.relpath(path, repo)],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    except OSError:
        return True


rel = lambda p: os.path.relpath(p, repo).replace(os.sep, "/")   # 보이는 경로는 / (Windows 도)
dj = os.path.join(cdir, "deploy.json")
spec, err = parse_deploy(open(dj, encoding="utf-8").read())
bad, notes = [], []
if err:
    bad.append("deploy.json 꼴 틀림 — %s" % err)
else:
    for s in spec["prod_sql"]:
        for key, p in (("file", s["file"]), ("verify", s["verify"])):
            if not p:
                continue
            full = os.path.join(repo, p)
            if not os.path.isfile(full):
                bad.append("운영 SQL %s 없음 — %s" % ("파일" if key == "file" else "확인 질의 파일", p))
                continue
            text = open(full, encoding="utf-8", errors="replace").read()
            hit = [w for w in marks if w in text]
            if hit:
                bad.append("%s — 결과 표시 낱말(%s)이 있음: 수집기가 실행 결과를 가릴 수 없어 멈춘다(주석 · 글자에서도 빼기)" % (p, ", ".join(hit)))
            for why in (sql_problems(text) if key == "file" else verify_problems(text)):
                bad.append("%s — %s" % (p, why))
            if not tracked(full):
                notes.append("%s 이 아직 git 에 없음 — 작업 커밋에 넣어야 Accept 때 수집기가 읽는다" % p)
        if not s["verify"]:
            notes.append("%s 에 확인 질의(verify)가 없음 — 적용 뒤 확인 없이 지나간다" % s["file"])
    if not tracked(dj):
        notes.append("%s 이 아직 git 에 없음 — 작업 커밋에 넣어야 Accept 때 수집기가 읽는다" % rel(dj))
if bad:
    say("검수 요청 거절 — deploy.json 미리 보기 실패(Accept 하면 운영에 나가는 것)", *["  - " + x for x in bad])
    say("  고친 뒤 다시 부른다. 검수 요청 줄은 쓰지 않았다(약속 v1.6 「운영 반영」).")
    sys.exit(2)
for x in notes:
    say("  알림: " + x)
items = (["운영 SQL %s(병합 전)" % os.path.basename(s["file"]) for s in spec["prod_sql"]] + ["k8s PR %s" % p for p in spec["k8s_prs"]]
         + ["홈페이지 %s" % b for b in spec["homepage"]] + (["배포 확인 %s" % spec["deploy_check"]["workflow"]] if spec["deploy_check"] else []))
print("deploy.json 미리 보기 통과 — Accept 하면 운영에 나가는 것: %s" % (" · ".join(items) or "없음"))
PY
fi

if [ "$CLEAR" = 0 ]; then
python3 -I - "$DIR" "$(basename "$DIR")" "$OPENSPEC_ABORT_MARKS" "$ARCHIVE_CHECK_TIMEOUT" <<'PY' || exit $?
import json, os, re, shutil, subprocess, sys, tempfile
cdir, name, marks, limit = sys.argv[1], sys.argv[2], tuple(m for m in sys.argv[3].split("|") if m), int(sys.argv[4])
osdir = os.path.dirname(os.path.dirname(cdir))          # …/openspec
repo = os.path.dirname(osdir)
ERR = "✗"
REBUILT = re.compile(r"^Validation errors in rebuilt spec for ([^\s:(]+)")
TEXT = (".md", ".yaml", ".yml")                          # openspec 이 읽는 글 파일 — 그림 · 영상은 복사하지 않음


def say(*lines):
    for x in lines:
        print(x, file=sys.stderr)


def find_bin():
    env = os.environ.get("CHANGEBOARD_OPENSPEC")
    if env:
        return env if os.path.isfile(env) and os.access(env, os.X_OK) else None
    p = os.path.join(repo, "node_modules", ".bin", "openspec")
    if os.access(p, os.X_OK):
        return p
    return shutil.which("openspec")


def board_tool(name):
    """change 보드의 tools/<name> — CHANGEBOARD_ROOT(_env.sh 가 정함). 없으면 None(그 확인은 건너뜀)."""
    p = os.path.join(os.environ.get("CHANGEBOARD_ROOT") or "", "tools", name)
    return p if os.path.isfile(p) else None


def spec_kit(tool):
    """이 change 에서 보드의 도구가 합칠 스펙(Spec Kit 꼴) 이름들 — 판단은 그 도구(spec.py kit)가 한다. 도구가 없으면 schema 이름으로 있는지만 본다."""
    if tool:
        p = subprocess.run([sys.executable, tool, "kit", cdir], stdout=subprocess.PIPE, text=True)
        return p.stdout.split() if p.returncode == 0 else None
    for f in (os.path.join(cdir, ".openspec.yaml"), os.path.join(osdir, "config.yaml")):
        try:
            m = re.search(r"(?m)^schema:\s*(\S+)", open(f, encoding="utf-8").read())
        except OSError:
            continue
        if m:
            return [m.group(1)] if m.group(1).endswith("-stories") else []
    return []


def copy_openspec(dst):
    changes = os.path.realpath(os.path.join(osdir, "changes"))
    archive = os.path.join(changes, "archive")

    def ignore(path, names):
        here = os.path.realpath(path)
        if here == changes:
            return [n for n in names if n not in (name, "archive")]
        if here == archive:
            return list(names)
        return [n for n in names if not os.path.isdir(os.path.join(path, n)) and not n.endswith(TEXT)]
    # symlinks=False: 링크를 따라가 내용을 복사한다(사본에 쓴 것이 링크 너머 실제 파일로 가지 않게)
    shutil.copytree(osdir, dst, symlinks=False, ignore=ignore, ignore_dangling_symlinks=True)
    if os.path.isdir(archive):
        for n in os.listdir(archive):
            if os.path.isdir(os.path.join(archive, n)):
                os.makedirs(os.path.join(dst, "changes", "archive", n), exist_ok=True)


def requirement_names(path):
    """본 스펙의 「## Requirements」 아래 「### Requirement: …」 머리를 차례대로(코드 울타리 밖)."""
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return []
    out, inside, fence = [], False, False
    for ln in text.splitlines():
        s = ln.strip()
        if s.startswith("```"):
            fence = not fence
            continue
        if fence:
            continue
        if re.match(r"^##\s+Requirements\s*$", s):
            inside = True
        elif re.match(r"^##\s+\S", s) and not s.startswith("###"):
            inside = False
        elif inside:
            m = re.match(r"^###\s+Requirement:\s*(.+)$", s)
            if m:
                out.append(m.group(1).strip())
    return out


def main_spec_issues(exe, tmp, spec):
    """임시 사본(archive 가 멈춰 본 스펙은 그대로)에서 본 스펙만 검증 → [(요구사항 이름 | None, 오류)] · 본 스펙 없으면 None."""
    path = os.path.join(tmp, "openspec", "specs", spec, "spec.md")
    if not os.path.isfile(path):
        return None
    try:
        p = subprocess.run([exe, "validate", spec, "--type", "spec", "--json"], cwd=tmp, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=limit,
                           env=dict(os.environ, NO_COLOR="1", CI="1"))
        raw = p.stdout.decode("utf-8", "replace")
        data = json.loads(raw[raw.index("{"):])
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []
    names = requirement_names(path)
    found = []
    for item in data.get("items") or []:
        for i in item.get("issues") or []:
            if i.get("level") != "ERROR":
                continue
            m = re.match(r"^requirements[.\[](\d+)", i.get("path") or "")
            n = int(m.group(1)) if m else None
            label = ("%d번째 「%s」" % (n + 1, names[n])) if n is not None and n < len(names) else None
            found.append((label, i.get("message") or ""))
    return found


def report(out, why, exe, tmp):
    lines = [x.strip() for x in out.splitlines() if x.strip()]
    spec = next((m.group(1) for m in map(REBUILT.match, lines) if m), None)
    errs = list(dict.fromkeys(x for x in lines if x.startswith(ERR)))
    rel = lambda p: os.path.relpath(p, repo).replace(os.sep, "/")   # 보이는 경로는 / (Windows 도)
    say("검수 요청 거절 — archive 미리 보기 실패(%s)" % why,
        "  openspec archive %s --yes 를 openspec/ 임시 사본에서 돌렸다. 실제 파일은 그대로다." % name)
    if spec:
        say("  스펙: %s" % spec)
    if errs:
        say(*["  " + x for x in errs])
    else:
        tail = [x for x in lines if not x.startswith(("Task status", "Warning:", "Proposal warnings", "⚠"))][-6:]
        say("  openspec 출력(끝):", *["    " + x for x in tail or ["(출력 없음)"]])
    say("  고칠 곳:")
    delta_dir = os.path.join(cdir, "specs")
    if spec:
        main = os.path.join(repo, "openspec", "specs", spec, "spec.md")
        delta = os.path.join(delta_dir, spec, "spec.md")
        found = main_spec_issues(exe, tmp, spec)
        if found:
            say("    - 본 스펙 %s — 본 스펙만 검증해도 걸린다(이 change 밖의 기존 요구사항일 수 있음):" % rel(main))
            for label, msg in found:
                say("        %s: %s" % (label or "요구사항", msg))
        elif found is not None:
            say("    - 본 스펙 %s (혼자서는 통과 — 아래 delta 를 합친 결과에서 걸림)" % rel(main))
        say("    - 이 change 의 delta %s" % rel(delta))
    else:
        say("    - 이 change 의 delta %s/<스펙>/spec.md (위 ✗ 줄의 요구사항 — SHALL · MUST 문장 · Scenario)" % rel(delta_dir))
    say("  고친 뒤 다시 부른다. 검수 요청 줄은 쓰지 않았다.")


exe = find_bin()
if not exe:
    say("openspec CLI 를 찾지 못함 — archive 미리 보기를 건너뜀(CHANGEBOARD_OPENSPEC · node_modules/.bin · PATH)")
    sys.exit(0)
tool = board_tool("spec.py")
kit, cmd = spec_kit(tool), [exe, "archive", name, "--yes"]
if kit is None or kit and not tool:      # Spec Kit 꼴은 보드의 도구가 합친다(openspec CLI 는 이야기 · 가정을 버린다)
    say("검수 요청 거절 — Spec Kit 꼴 스펙%s을 합칠 change 보드의 tools/spec.py 를 %s(CHANGEBOARD_ROOT)" % ((" ", "돌리지 못함") if kit is None else ("(%s)" % ", ".join(kit), "찾지 못함")))
    sys.exit(2)
tmp = tempfile.mkdtemp(prefix="cb-archive-check-")
if kit:
    cmd = [sys.executable, tool, "archive", name, "--root", tmp]
try:
    copy_openspec(os.path.join(tmp, "openspec"))
    try:
        p = subprocess.run(cmd, cwd=tmp, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=limit, env=dict(os.environ, NO_COLOR="1", CI="1", CHANGEBOARD_OPENSPEC=exe))
    except subprocess.TimeoutExpired:
        report("", "openspec archive 가 %d초 안에 끝나지 않음" % limit, exe, tmp)
        sys.exit(2)
    except OSError as e:
        say("openspec CLI 를 부를 수 없음(%s) — archive 미리 보기를 건너뜀" % e)
        sys.exit(0)
    out = p.stdout.decode("utf-8", "replace")
    aborted = any(x.strip().startswith(marks) for x in out.splitlines())
    left = os.path.isdir(os.path.join(tmp, "openspec", "changes", name))
    if aborted or left or p.returncode != 0:
        why = ("openspec 이 멈춤 — 종료 코드 %d" % p.returncode) if aborted else (
            "archive 뒤에도 change 폴더가 남음" if left else "openspec 종료 코드 %d" % p.returncode)
        report(out, why, exe, tmp)
        sys.exit(2)
    print("archive 미리 보기 통과 — openspec archive %s --yes(임시 사본, 실제 파일은 그대로)" % name)
finally:
    shutil.rmtree(tmp, ignore_errors=True)
PY
fi

python3 -I - "$DIR/record.md" "$(basename "$DIR")" "$CLEAR" "$AT" "$REVIEW_REQUEST_PREFIX" "$REVIEW_REQUEST_HEAD" <<'PY'
import os, sys
path, name, clear, at, prefix, head = sys.argv[1], sys.argv[2], sys.argv[3] == "1", sys.argv[4], sys.argv[5], sys.argv[6]
text = open(path, encoding="utf-8").read() if os.path.exists(path) else None
if text is None and clear:
    print("record.md 없음 — 지울 줄 없음")
    sys.exit(0)
lines = (text or "").splitlines()
# 앞 줄 · 절 머리를 지운다(코드 울타리 안은 그대로 — 설명에 예로 적은 줄).
out, fence, removed = [], False, 0
for ln in lines:
    s = ln.strip()
    if s.startswith("```"):
        fence = not fence
    if not fence and (s.startswith(prefix) or s == head):
        removed += 1
        continue
    out.append(ln)
# 빈 줄이 겹치지 않게 끝 정리
while out and not out[-1].strip():
    out.pop()
if not clear:
    if not out:
        out = ["# 기록 — " + name]
    out += ["", head, "", prefix + at]
new = "\n".join(out) + "\n"
if text is not None and new == text:
    print("바뀐 것 없음")
    sys.exit(0)
with open(path, "w", encoding="utf-8") as f:
    f.write(new)
if clear:
    print("검수 요청 지움 — %s (%d줄)" % (path, removed))
else:
    print("검수 요청 — %s%s → %s" % (prefix, at, path))
PY
