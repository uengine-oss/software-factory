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
PUSH_SETTLE_SEC = 50           # 푸시 직후 검사가 붙기 전에 「검사 없음」으로 보지 않는 시간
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


def holds_file():
    return os.path.join(STATE_DIR, "holds.json")


def inbox_file():
    return os.path.join(STATE_DIR, "inbox.jsonl")


def feedback_dir():
    return os.path.join(STATE_DIR, "feedback")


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
PROD_SQL_TIMEOUT = 300          # run_prod_sql.py 한 번의 상한
DEPLOY_CMD_TIMEOUT = 300        # 대시보드 빌드 같은 명령의 상한


def deploy_config_file():
    """(v1.6) 이 맥의 반영 설정(운영 SQL 프로젝트 ref · 홈페이지 저장소 · 대시보드 빌드 인자) — 저장소에 커밋하지 않는다."""
    return os.path.join(CONFIG_DIR, "deploy.json")


def prod_sql_ledger():
    """(v1.6) 운영 SQL 「적용함」 기록 — 같은 파일(같은 내용)을 두 번 돌리지 않게."""
    return os.path.join(STATE_DIR, "prod_sql.json")


def deploy_work_dir():
    """(v1.6) 운영 SQL 사본 · 스크린샷 · 수집기 전용 홈페이지 작업 트리(기본)가 놓이는 곳."""
    return os.path.join(STATE_DIR, "deploy")


def load_repos(path=None):
    """repos.json: [{"short","repo"(owner/name 또는 null),"paths":[로컬 경로…],"enabled"(기본 true),
    "direct_archive"(기본 false — 참인 저장소만 코드 없는 change 의 archive 커밋을 원격 main 에 바로 푸시),
    "dashboard"((v1.6) 이 저장소 안 change 보드 대시보드 폴더 — 그 폴더를 바꾼 change 의 Accept 는 대시보드를 홈페이지에 낸다)}]"""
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
            "dashboard": (r["dashboard"].strip("/") or None) if isinstance(r.get("dashboard"), str) else None,
        })
    return out


def ensure_dirs():
    for d in (STATE_DIR, CONFIG_DIR):
        os.makedirs(d, exist_ok=True)
        try:
            os.chmod(d, 0o700)
        except OSError:
            pass
