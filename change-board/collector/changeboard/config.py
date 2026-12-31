"""경로 · 주기 설정. 시험은 환경 변수로 모든 경로를 임시 폴더로 돌린다.

설정은 이 차례로 정한다: 환경 변수 `CHANGEBOARD_*` > 작업 공간 `.env`(이 폴더의 두 단계 위, 또는 CHANGEBOARD_ENV_FILE)의
`CHANGEBOARD_*` 줄 > 아래 기본값. `.env` 에서는 이름이 `CHANGEBOARD_` 로 시작하고 비밀값 낱말(KEY · TOKEN · SECRET · PASS)이
없는 줄만 읽어 환경 변수로 올린다(그래서 launchd.py install 이 plist 에 그대로 옮기고, 하위 프로세스도 같은 값을 본다).
기본값은 모두 작업 공간 안(`<작업 공간>/.change-board/`, git 이 무시함)이라 한 맥에 작업 공간이 여럿이어도 섞이지 않는다.
"""
import json
import os
import re

HOME = os.path.expanduser("~")
COLLECTOR_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOARD_DIR = os.path.dirname(COLLECTOR_DIR)                 # <작업 공간>/change-board
WORKSPACE_DIR = os.path.dirname(BOARD_DIR)                 # <작업 공간>
_SECRET_WORDS = re.compile(r"KEY|TOKEN|SECRET|PASS", re.I)


def load_workspace_env(path=None):
    """작업 공간 .env 의 CHANGEBOARD_* 줄(비밀값 아님 · 자리표시자 아님 · 빈 값 아님)을 아직 없는 환경 변수로 올린다.
    → 올린 이름 목록(값은 돌려주지 않는다)."""
    path = path or os.environ.get("CHANGEBOARD_ENV_FILE") or os.path.join(WORKSPACE_DIR, ".env")
    loaded = []
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except (OSError, UnicodeDecodeError):
        return loaded
    for line in lines:
        s = line.strip()
        if s.startswith("export "):
            s = s[7:].strip()
        if not s.startswith("CHANGEBOARD_") or "=" not in s:
            continue
        key, val = s.split("=", 1)
        key, val = key.strip(), val.strip()
        if not re.match(r"^CHANGEBOARD_[A-Z0-9_]+$", key) or _SECRET_WORDS.search(key[len("CHANGEBOARD_"):]):
            continue
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "'\"":
            val = val[1:-1]
        if not val or re.search(r"<[A-Z][A-Z0-9_]*>", val) or key in os.environ:
            continue
        os.environ[key] = val
        loaded.append(key)
    return loaded


load_workspace_env()


def _env_path(name, default):
    v = os.environ.get(name)
    return os.path.abspath(os.path.expanduser(v)) if v else default


# 수집기의 상태(스냅숏 · 캐시 · 로그 · inbox)
STATE_DIR = _env_path("CHANGEBOARD_STATE_DIR", os.path.join(WORKSPACE_DIR, ".change-board", "state"))
# 시트 ID(sheet.json) · OAuth 토큰(token.json) · 클라이언트(client_secret.json) · owners.json — 비밀값이 있어 0700
CONFIG_DIR = _env_path("CHANGEBOARD_CONFIG_DIR", os.path.join(WORKSPACE_DIR, ".change-board", "config"))
# 토큰 원본을 다른 곳에서 읽기만 할 때(예: 이미 쓰던 도구의 자격 증명 폴더). 기본은 CONFIG_DIR 그 자체(auth.py 가 씀)
SOURCE_CRED_DIR = _env_path("CHANGEBOARD_SOURCE_CRED_DIR", CONFIG_DIR)
REPOS_FILE = _env_path("CHANGEBOARD_REPOS", os.path.join(COLLECTOR_DIR, "repos.json"))
# change 도구(new-change.sh · review-request.sh · attach.py · transcribe.py)가 있는 곳
TOOLS_DIR = _env_path("CHANGEBOARD_TOOLS", os.path.join(WORKSPACE_DIR, ".claude", "tools", "change"))
# launchd 라벨(작업 공간마다 달라야 한다 — 한 맥에 수집기가 둘이면 라벨도 둘)
LABEL = os.environ.get("CHANGEBOARD_LABEL") or "local.changeboard." + (
    re.sub(r"[^A-Za-z0-9-]+", "-", os.path.basename(WORKSPACE_DIR)).strip("-").lower() or "workspace")

PROMPTS_DIR = _env_path("CHANGEBOARD_PROMPTS_DIR", os.path.join(COLLECTOR_DIR, "prompts"))   # (v1.39) 이 기능 전에 끝난 change 의 보충 프롬프트 기록

SNAPSHOT_FILE = os.path.join(STATE_DIR, "snapshot.json")
CACHE_FILE = os.path.join(STATE_DIR, "cache.json")
SHEET_STATE_FILE = os.path.join(STATE_DIR, "sheet_state.json")
LOG_FILE = os.path.join(STATE_DIR, "collector.log")
LOCK_FILE = os.path.join(STATE_DIR, "collector.lock")
LAUNCHD_OUT = os.path.join(STATE_DIR, "launchd.out")

SHEET_FILE = os.path.join(CONFIG_DIR, "sheet.json")
TOKEN_FILE = os.path.join(CONFIG_DIR, "token.json")

SHEET_TITLE = os.environ.get("CHANGEBOARD_SHEET_TITLE") or "소프트웨어 공장"
# (v1.3) 회사 Google Workspace 도메인 — domain_edit 가 편집을 여는 곳 · 첨부 폴더를 보기로 여는 곳(sheet.json "domain" 이 먼저).
# 비면 도메인 공유를 하지 않는다(domain_edit 를 켜도 넓히지 않음).
DOMAIN = (os.environ.get("CHANGEBOARD_DOMAIN") or "").strip().lower()

GH_INTERVAL_SEC = int(os.environ.get("CHANGEBOARD_GH_INTERVAL", "300"))   # GitHub 은 5분에 한 번
HEARTBEAT_SEC = 600            # 바뀐 게 없어도 「정보」 탭 마지막 수집 시각은 10분마다
FULL_RESYNC_SEC = 6 * 3600     # 시트를 통째로 다시 쓰는 주기(손으로 고친 칸이 있으면 되돌림)
KEEP_DAYS = 30                 # 종료 · 버림이 보이는 날 수
REQUEST_MAX = 2000
DOC_CELL_MAX = 45000
LOG_MAX_BYTES = 1_000_000
LOG_KEEP_BYTES = 256_000
GIT_TIMEOUT = 30
GH_TIMEOUT = 90
WORKERS = 8

# ---- 2단계: 「받은 사건」 처리 ----------------------------------------------------------------------
ACCEPT_CI_TIMEOUT_SEC = 3600   # 새 head 의 CI 를 기다리는 상한
MERGEABLE_WAIT_SEC = 600       # GitHub 이 mergeable 을 계산하는 동안 기다리는 상한
BLOCKED_WAIT_SEC = 3 * 86400   # (v1.11) 검수 끝 · 병합 실패(충돌 · CI 실패)가 풀리기를 기다리는 상한
PUSH_SETTLE_SEC = 50           # 푸시 직후 검사가 붙기 전에 「검사 없음」으로 보지 않는 시간
CI_APPEAR_SEC = 600            # (v1.17) 검수한 head 에 검사가 있었어도 archive 커밋에 검사가 이만큼 안 붙으면 「검사 없음」
CI_BASE_LOOKBACK = 10          # (2026-12-18) 원래 깨진 검사 — 기준 가지 최근 커밋 몇 개까지 그 검사의 결과를 찾나
READ_ERROR_LIMIT = 5           # 읽기 오류가 이만큼 이어지면 멈춤
ACTION_KEEP_DAYS = 7           # 끝난 accept 상태를 남기는 날 수
OPENSPEC_TIMEOUT = 180
OPENSPEC_BIN = os.environ.get("CHANGEBOARD_OPENSPEC")   # 시험 · 다른 판을 쓸 때만
# (v1.4) propose 줄의 key 가 이것이면 저장소 미정(「알아서 정하기」) — 오케스트레이터가 내용으로 저장소를 정한다.
# 그래서 등록 저장소의 약칭으로는 쓰지 않는다(repos.json 에 있으면 load_repos 가 건너뜀).
AUTO_KEY = "auto"


# 경로는 부를 때 계산한다(시험이 STATE_DIR · CONFIG_DIR 을 바꾸면 따라가게)
def events_file():
    return os.path.join(STATE_DIR, "events.json")


def actions_file():
    return os.path.join(STATE_DIR, "actions.json")


def actions_lock():
    return os.path.join(STATE_DIR, "actions.lock")


HOLD_RELEASED_KEEP_DAYS = 7             # holds.json 의 released(재생한 때) — 자동 진행의 시계를 새로 센 뒤에는 쓰이지 않는다


def holds_file():
    return os.path.join(STATE_DIR, "holds.json")


def inbox_file():
    return os.path.join(STATE_DIR, "inbox.jsonl")


def feedback_dir():
    return os.path.join(STATE_DIR, "feedback")


def waits_file():
    """(v1.30) change 사이의 기다림 · 영향 알림 — waits.py 가 읽고 쓴다(수집기 회차 · tools/wait.py · tools/impact.py)."""
    return os.path.join(STATE_DIR, "waits.json")


def requests_file():
    """(v1.3) 대시보드 새 요청(propose) 줄 → 만든 change 를 잇는 기록(link-request 가 씀)."""
    return os.path.join(STATE_DIR, "requests.json")


def tmp_worktrees_dir():
    return os.path.join(STATE_DIR, "worktrees")


def owners_file():
    return os.path.join(CONFIG_DIR, "owners.json")


# ---- (v1.8) 승인 요청 · 질문 — 오케스트레이터가 올리고(tools/ask.py · tools/qa.py) 수집기가 시트에 비추는 두 줄 ----------------
LAUNCHD_LABEL = LABEL   # 수집기 launchd 라벨(collector/launchd.py 와 같음) — 도구가 깨운다


def asks_file():
    """(v1.8) 승인 요청(A-MMDD-NN) — tools/ask.py 가 올리고, 수집기가 대시보드 답(answer 사건)을 적는다."""
    return os.path.join(STATE_DIR, "asks.json")


def auto_answer_sec():
    """(v1.31) 답이 없는 물음을 추천안으로 진행하기까지의 시간(초) · 0 = 하지 않음. 기본 1시간. CONFIG_DIR/auto-answer.json
    {"on": true, "minutes": 60} 으로 바꾼다. 꼴이 틀리면 하지 않는다(사람이 끄려다 틀린 것일 수 있다)."""
    try:
        with open(os.path.join(CONFIG_DIR, "auto-answer.json"), encoding="utf-8") as f:
            d = json.load(f)
        m = d.get("minutes", 60)
        return int(m * 60) if d.get("on", True) is True and type(m) in (int, float) and m >= 1 else 0
    except FileNotFoundError:
        return 3600
    except (OSError, ValueError, AttributeError):
        return 0


def qa_file():
    """(v1.8) 질문 · 단순 작업(Q-MMDD-NN) — tools/qa.py 가 올리고 답하며, 수집기가 확인함(qa-ack)을 적는다."""
    return os.path.join(STATE_DIR, "qa.json")


def queues_lock():
    """(v1.8) asks.json · qa.json 을 고치는 동안 잡는 잠금(도구와 수집기가 함께)."""
    return os.path.join(STATE_DIR, "queues.lock")


# ---- (v1.6) Accept = 운영 반영 ------------------------------------------------------------------------
DEPLOY_RUN_APPEAR_SEC = 900     # 병합 뒤 배포 실행(GitHub Actions)이 보이기까지 기다리는 상한
DEPLOY_RUN_TIMEOUT_SEC = 3600   # 배포 실행이 끝나기까지 기다리는 상한
DEPLOY_BUNDLE_WAIT_SEC = 600    # 배포가 끝난 뒤 운영 번들에 글이 보이기까지 기다리는 상한
# (2026-12-25) 병합 뒤 배포 실행이 성공 말고 끝나(failure · cancelled …) 멈춘 accept — 사람이 그 실행을 다시 돌릴 수 있으니
# (gh run rerun: 실행 번호는 그대로 · 시도만 늘어남) 멈춘 때부터 이만큼 같은 실행을 다시 본다. 그 사이 한 항목은 이 간격에 한 번만 읽는다.
DEPLOY_RECHECK_SEC = 24 * 3600
DEPLOY_RECHECK_EVERY_SEC = GH_INTERVAL_SEC      # GitHub 은 5분에 한 번(읽기 실패도 이 간격을 지킨다)
PROD_SQL_TIMEOUT = 300          # run_prod_sql.py 한 번의 상한
DEPLOY_CMD_TIMEOUT = 300        # 대시보드 빌드 같은 명령의 상한


def deploy_config_file():
    """(v1.6) 이 맥의 반영 설정(운영 SQL 프로젝트 ref · 홈페이지 저장소 · 대시보드 빌드 인자) — 저장소에 커밋하지 않는다."""
    return os.path.join(CONFIG_DIR, "deploy.json")


def prod_sql_ledger():
    """(v1.6) 운영 SQL 「적용함」 기록 — 같은 파일(같은 내용)을 두 번 돌리지 않게."""
    return os.path.join(STATE_DIR, "prod_sql.json")


DASHBOARD_RETRY_SEC = 600       # 게시된 대시보드를 main 에 맞추다 실패하면 같은 상태로 다시 해 보기까지의 간격


def dashboard_ledger():
    """(2026-12-30) 마지막으로 게시한 대시보드가 무엇인지 — 만든 재료(git tree) · 홈페이지에 놓인 폴더(git tree) · 실패 기록."""
    return os.path.join(STATE_DIR, "dashboard.json")


def deploy_work_dir():
    """(v1.6) 운영 SQL 사본 · 스크린샷 · 수집기 전용 홈페이지 작업 트리(기본)가 놓이는 곳."""
    return os.path.join(STATE_DIR, "deploy")


# ---- (v1.26) 작업 진행 — 훅(progress_hook.py)이 쓴 진행 파일 → 시트 「작업 진행」 칸 · 카드 ---------------------------------
def progress_dir():
    """진행 파일 · 색인(index.json) · 올린 사진 기록(uploads.json) 폴더 — 훅(progress_event.progress_dir)과 같은 규칙."""
    v = os.environ.get("CHANGEBOARD_PROGRESS_DIR")
    return os.path.abspath(os.path.expanduser(v)) if v else os.path.join(STATE_DIR, "progress")


PROGRESS_STALE_SEC = int(os.environ.get("CHANGEBOARD_PROGRESS_STALE_MIN", "30")) * 60   # 구현 중인데 이만큼 움직임이 없으면 「멈춘 듯」
PROGRESS_RECENT = 8                 # 칸 · 자세히에 보이는 최근 일 줄 수(묶은 뒤)
PROGRESS_SAY_SEC = 600              # 마지막 움직임보다 이만큼 넘게 묵은 설명 글은 「지금 하는 일」로 쓰지 않음(그 뒤에 한 일을 씀)
PROGRESS_PLAN_SEC = int(os.environ.get("CHANGEBOARD_PROGRESS_PLAN_MIN", "20")) * 60   # 첫 움직임에서 이만큼 지났는데 계획 보고가 없으면 「계획 보고 없음」
PROGRESS_PLAN_REPORTS = 12          # 칸 · 자세히의 「계획이 바뀌어 온 차례」 — 보고는 최근 12개
PROGRESS_PLAN_TRACES = 8            # 같은 곳 — 기계로 잡은 것(할 일 목록 · 문서)은 최근 8개
PROGRESS_KEEP_DAYS = 14             # 보드에서 빠진 change 의 진행 파일 · 올린 기록을 지우기까지
PROGRESS_UPLOAD_SEC = 600           # 한 change 의 새 사진은 10분에 한 번 묶어 올린다
PROGRESS_UPLOAD_BATCH = 4           # 한 번에 올리는 사진 수(최근 것부터)
PROGRESS_UPLOAD_MAX = 40            # change 하나에 올리는 사진의 상한
PROGRESS_UPLOAD_BYTES = 8 * 1024 * 1024   # 이보다 큰 사진은 올리지 않음
PROGRESS_UPLOAD_PER_RUN = 3         # 한 회차에 올리기를 부르는 change 수
ATTACH_TIMEOUT = 180                # attach.py 한 번의 상한(초)


def attach_script():
    """(v1.26) 진행 사진을 change 의 드라이브 첨부 폴더에 올리는 도구 — 기본 <작업 공간>/.claude/tools/change/attach.py(CHANGEBOARD_DOMAIN 에만 열람).
    CHANGEBOARD_ATTACH 로 바꾸고, 빈 값 · off 면 올리지 않는다(사진 수는 그대로 셈). 파일이 없으면(software-factory 사본 등) 올리지 않는다."""
    v = os.environ.get("CHANGEBOARD_ATTACH")
    if v is not None:
        v = v.strip()
        return None if v in ("", "off", "0") else os.path.abspath(os.path.expanduser(v))
    return os.path.join(TOOLS_DIR, "attach.py")


def load_repos(path=None):
    """repos.json: [{"short","repo"(owner/name 또는 null),"paths":[로컬 경로…],"enabled"(기본 true),
    "direct_archive"(기본 false — 참인 저장소만 코드 없는 change 의 archive 커밋을 원격 main 에 바로 푸시),
    "dashboard"((v1.6) 이 저장소 안 change 보드 대시보드 폴더 — 그 폴더를 바꾼 change 의 Accept 는 대시보드를 홈페이지에 낸다),
    "atlas"((v1.29) 기본 true — false 면 이 저장소의 「아키텍처」 자료와 (v1.36) 앞선 설계의 사본을 만들지도 싣지도 않음),
    "customer_private"((v1.30) 기본 false — true 면 이 저장소의 글을 다른 저장소 change 의 판정 재료 · 기다림 기록에 넣지 않음),
    "recall"((design-recall) 기본 false — true 면 끝난 change 의 까닭 기록을 남기고 찾음. 고객 비공개 저장소는 켜도 꺼진 것으로 봄),
    "prompts"((v1.39) 이 저장소가 프롬프트 파일을 두는 자리들(skills/*/prompts/*.md 꼴) — 바꾼 프롬프트가 기록에 빠졌는지 검수 요청 때 견줌),
    "tests"((v1.26) 시험 명령 앞 낱말들 — 진행 훅이 그 명령의 끝 코드를 「시험」으로 보임)}]"""
    if path is None and not os.path.exists(REPOS_FILE):      # 갓 설치한 곳 — 아직 저장소를 등록하지 않음(설치 안내가 다음 할 일로 알린다)
        return []
    with open(path or REPOS_FILE, encoding="utf-8") as f:
        data = json.load(f)
    repos = data["repos"] if isinstance(data, dict) else data
    out = []
    for r in repos:
        if r.get("enabled", True) is False or r.get("short") == AUTO_KEY:   # (v1.4) auto 는 「알아서」 자리 — 저장소 약칭이 아님
            continue
        paths = r.get("paths") or ([r["path"]] if r.get("path") else [])
        out.append({
            "short": r["short"],
            "repo": r.get("repo") or None,
            "paths": [os.path.abspath(os.path.expanduser(p)) for p in paths],
            "direct_archive": r.get("direct_archive") is True,
            "atlas": r.get("atlas", True) is not False,          # (v1.29) false 면 「아키텍처」 자료를 만들지 않음
            "customer_private": r.get("customer_private") is True,
            "recall": r.get("recall") is True and r.get("customer_private") is not True,   # (design-recall) 까닭 기록을 남기고 찾는 저장소
            "prompts": [g.strip("/") for g in r.get("prompts") or [] if isinstance(g, str) and g.strip("/")],   # (v1.39) 프롬프트를 두는 폴더 약속
            "dashboard": (r["dashboard"].strip("/") or None) if isinstance(r.get("dashboard"), str) else None,
            # (v1.26) 이 저장소의 시험 명령(앞 낱말들) — 진행 훅이 「시험」으로 셈(알려진 실행기에 더함)
            "tests": [t.strip() for t in r.get("tests") or [] if isinstance(t, str) and t.strip()],
        })
    return out


def ensure_dirs():
    for d in (STATE_DIR, CONFIG_DIR):
        os.makedirs(d, exist_ok=True)
        try:
            os.chmod(d, 0o700)
        except OSError:
            pass
