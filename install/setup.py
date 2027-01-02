#!/usr/bin/env python3
"""초기 설정 안내 — 지금 무엇이 되어 있고, 다음에 무엇을 누가 하고, 어떻게 확인하고, 안 되면 무엇을 할지 차례로 보인다.

    bash install/setup.sh                     지금 상태와 「지금 할 일」 하나(아무것도 바꾸지 않음)
    bash install/setup.sh go                  묻지 않고 할 수 있는 단계를 차례로 끝까지(이미 된 것은 건너뜀)
    bash install/setup.sh practice            연습용 저장소를 만들고 등록(go 가 저장소가 하나도 없을 때 부름)
    bash install/setup.sh repo <경로> [--short <약칭>]    내 저장소 등록(원격 · 약칭은 알아서 읽음)
    bash install/setup.sh role <이름>         대시보드에 보일 내 이름(기본: 이 컴퓨터를 쓰는 사람이 세 역할을 모두 맡음)
    bash install/setup.sh later [<번호>]      나중에 해도 되는 것 — 무엇이 좋아지고 어떻게 켜는지
    bash install/setup.sh ai-cto [on|off|status|stt]   (선택) AI CTO — 말이나 글로 묻고 영상 · 그림에 표시해 고칠 점을 남기는 화면
    bash install/setup.sh company [on|open|stop|auto|link site|off]   서로 연결된 학습용 제품 셋으로 그로스 해킹 실습(선택)
    … --json                                  상태를 JSON 으로

꼭 필요한 단계만 「필수」다. 구글 · 음성 · 영상 · 운영 반영은 나중에 켜도 요청 → 구현 → 검수 → 병합이 모두 된다.
값(.env · 토큰 · 메일 주소)은 읽어서 보여 주지 않는다. 다른 작업 공간의 수집기는 건드리지 않는다.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "change-board", "collector"))
from changeboard import config, localdash, scheduler  # noqa: E402
import claude_paths  # noqa: E402

PYC = scheduler.py_cmd()
WINDOWS = os.name == "nt"
SETUP = PYC + " install/setup.py" if WINDOWS else "bash install/setup.sh"
COLLECTOR = os.path.join(ROOT, "change-board", "collector")
PRACTICE = "practice"
SAMPLE = "sample-"                       # 학습용 회사(company.py)의 약칭 첫머리
PRACTICE_REQUEST = "hello.py 가 이름을 받아 「안녕하세요, <이름>님」이라고 인사하게 해 줘. 이름이 없으면 지금처럼 「안녕하세요」만."
FRESH_SEC = 300


def run(cmd, cwd=None, timeout=60, show=False):
    try:
        if show:
            return subprocess.run(cmd, cwd=cwd, timeout=timeout).returncode, ""
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, encoding="utf-8", errors="replace", timeout=timeout)
        return p.returncode, ((p.stdout or "") + (p.stderr or "")).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, type(e).__name__


def exe(name):
    return shutil.which(name) or name        # Windows 의 openspec.cmd · claude.cmd


def repos_or_none():
    try:
        return config.load_repos()
    except (OSError, ValueError, KeyError, TypeError):
        return None


def real_repos(repos):
    """견본의 자리표시자 줄을 뺀 저장소."""
    return [r for r in repos or [] if not any(re.search(r"<[A-Z][A-Z0-9_]*>", p) for p in r["paths"])]


# ---------------------------------------------------------------- 단계마다: (됐나, 지금 상태 한 줄, 더 할 일 덮어쓰기)
def st_tools():
    missing = [t for t in ("claude", "git", "node", "openspec") if not shutil.which(t)]
    if sys.version_info < (3, 9):
        missing.append("python 3.9 이상")
    if missing:
        how = {"claude": "https://code.claude.com/docs/en/setup 를 보고 Claude Code 설치", "git": "git 2.38 이상 설치", "node": "Node 20 이상 설치",
               "openspec": "npm i -g @fission-ai/openspec@1.3.1"}
        return False, "없음: " + " · ".join(missing), {"do": " / ".join(how.get(m, m) for m in missing), "who": "사람과 Claude"}
    rc, out = run([exe("claude"), "auth", "status"], timeout=30)
    try:
        logged = json.loads(out).get("loggedIn")          # 로그인 여부만 본다(계정은 읽지 않음)
    except (ValueError, AttributeError):
        logged = None                                      # 이 명령이 없는 판 — 지금 Claude 안이면 이미 로그인된 것
    if logged is False:
        return False, "Claude Code 에 로그인하지 않음", {"do": "터미널에서 claude 를 열고 안내대로 로그인", "who": "사람"}
    return True, "Claude Code(로그인됨) · git · node · openspec" if logged else "Claude Code · git · node · openspec(로그인은 확인하지 못함)", {}


def st_base():
    lack = [n for n, ok in ((".env", os.path.isfile(os.path.join(ROOT, ".env"))), ("상태 · 설정 폴더", os.path.isdir(config.STATE_DIR) and os.path.isdir(config.CONFIG_DIR))) if not ok]
    mem, _ = claude_paths.memory_dir(ROOT)
    if mem and not os.path.isdir(mem):
        lack.append("메모리")
    return not lack, "없음: " + " · ".join(lack) if lack else "작업 규칙 · 상태 폴더 · .env", {}


def st_repo():
    repos = repos_or_none()
    if repos is None:
        return False, "저장소 목록(repos.json)을 읽지 못함", {"do": "change-board/collector/repos.json 의 JSON 형식을 고쳐요."}
    good = real_repos(repos)
    bad = [r["short"] for r in good if not any(os.path.isdir(os.path.join(p, "openspec")) for p in r["paths"])]
    if bad:
        return False, "openspec 폴더가 없는 저장소: " + ", ".join(bad), {"do": "%s repo <그 저장소 경로>" % SETUP}
    return bool(good), "등록: " + ", ".join(r["short"] for r in good) if good else "등록한 저장소가 없음", {}


def snapshot_age():
    try:
        return time.time() - os.path.getmtime(config.SNAPSHOT_FILE)
    except OSError:
        return None


def st_collector():
    d, age = scheduler.describe(), snapshot_age()
    if d["installed"] and COLLECTOR.lower() not in (d["target"] or "").lower():
        return False, "같은 이름(%s)을 다른 작업 공간이 쓰고 있음" % config.LABEL, {"do": "%s install/envset.py --replace CHANGEBOARD_LABEL=local.changeboard.<다른 이름> 뒤 %s go" % (PYC, SETUP)}
    if d["via"] is None:
        return False, "이 컴퓨터에는 정기 실행 방법이 없음", {"do": "%s change-board/collector/schedule.py loop (창을 열어 둔 동안만 돎)" % PYC}
    if not (d["installed"] and d["active"]):
        return False, "아직 켜지 않음" if not d["installed"] else "등록됐지만 멈춰 있음", {}
    if age is None or age > FRESH_SEC:
        return False, "켜졌지만 최근 자료가 없음", {"do": "%s change-board/collector/collect.py --gh-now 를 실행해 오류를 확인해요." % PYC, "check": "오류 없이 끝나면 1분 뒤 이 줄이 [됨]으로 바뀌어요."}
    return True, "1분마다 도는 중 · %d초 전에 모음" % age, {}


def st_dashboard():
    ok = run([sys.executable, os.path.join(COLLECTOR, "dashboard.py"), "status"], timeout=20)
    return ok[0] == 0, ok[1].splitlines()[0].split(" — ")[-1] if ok[0] == 0 and ok[1] else "꺼져 있음", {}


def st_role():
    name = (os.environ.get("CHANGEBOARD_LOCAL_NAME") or "").strip()
    return True, "%s — PO · UI/UX · 아키텍트를 모두 맡음%s" % (name or "이 컴퓨터를 쓰는 사람", "" if name else "(기본값)"), {}


def watching():
    """요청을 받는 Claude 의 감시가 켜져 있나 — True · False · None(모름: Windows 의 Git Bash 번호는 여기서 볼 수 없다)."""
    if WINDOWS:
        return None
    try:
        with open(os.path.join(config.STATE_DIR, ".watch-pid"), encoding="utf-8") as f:
            os.kill(int(f.read()), 0)
        return True
    except (OSError, ValueError):
        return False


RESUME = "Claude 창이 닫혀 요청이 멈췄다면 이 설치 폴더에서 터미널에 claude 를 입력해 열고 「소프트웨어 공장 실행해」라고 말해요. 이미 보낸 요청은 남아 있으니 다시 보내지 않아도 이어서 처리해요."


def practice_state():
    """첫 요청이 어디까지 갔나 → (끝남, 상태, 다음 할 일)."""
    try:
        v = localdash.view()
    except (OSError, ValueError, KeyError):
        v = {}
    ch = (v.get("snapshot") or {}).get("changes") or []
    if any(c.get("stage") == "종료" for c in ch):
        return True, "요청 하나를 병합까지 마침", {}
    live = [c for c in ch if c.get("stage") not in ("종료", "버림")]
    if live:
        c = next((c for c in live if c.get("stage") in ("검수 대기", "병합 실패")), live[0])
        title = "「%s」" % (c.get("title") or c.get("key"))
        if (c.get("action") or {}).get("step") not in (None, "stopped", "blocked"):
            return False, title + " 병합하는 중", {"who": "수집기", "do": "Accept 를 받아 병합하고 있어요. 기다리면 돼요.", "check": "3분쯤 뒤 카드가 「종료」로 옮겨 가요."}
        if c.get("stage") == "검수 대기":
            return False, title + " 검수 대기", {"who": "사람", "do": "대시보드에서 카드를 열어 바뀐 것을 보고 「Accept」를 눌러요.", "check": "3분쯤 뒤 카드가 「종료」로 옮겨 가요."}
        if c.get("stage") == "병합 실패":
            return False, title + " 병합 실패", {"who": "Claude", "do": "main 을 작업 중인 브랜치에 병합하고 테스트를 다시 실행한 뒤 사람에게 Accept 를 눌러 달라고 해요.", "check": "카드가 「종료」로 옮겨 가요."}
        return False, "%s %s" % (title, c.get("stage")), {"who": "Claude", "do": "요청대로 구현하고 테스트한 뒤 bash .claude/tools/change/review-request.sh <change 폴더> 로 검수를 요청해요.",
                                                          "check": "카드가 「검수 대기」로 옮겨 가요.", "fail": RESUME}
    sent = [r for r in v.get("events") or [] if r[3] == "propose"]
    if sent and watching() is False:
        return False, "요청을 보냄 — 처리할 Claude 가 꺼져 있음", {"who": "사람", "do": RESUME, "check": "대시보드에서 카드가 「접수」 열에서 「구현 중」 열로 옮겨 가요."}
    if sent:
        return False, "요청을 보냄 — Claude 가 change 로 만들 차례", {"who": "Claude", "do": "bash .claude/tools/change/check.sh 로 들어온 요청을 보고 new-change.sh 로 change 를 만들어요.",
                                                         "check": "대시보드에 카드가 생겨요.", "fail": RESUME}
    return False, "아직 보내지 않음", {}


def st_own():
    own = [r for r in real_repos(repos_or_none()) if r["short"] != PRACTICE and not r["short"].startswith(SAMPLE)]
    remote, own = [r for r in own if r["repo"]], [r["short"] for r in own]
    if remote and (not shutil.which("gh") or run([exe("gh"), "auth", "status"], timeout=20)[0]):
        return False, "등록: " + ", ".join(own) + " — GitHub 로그인이 필요함", {"who": "사람", "do": "gh 를 설치하고 터미널에서 gh auth login", "check": "gh auth status 에 로그인됨이 보여요."}
    return bool(own), "등록: " + ", ".join(own) if own else "연습용 저장소만 있음", {}


# 번호 · 이름 · 왜 · 누가 · 무엇을 · 확인 · 안 되면 · 살피는 함수
STEPS = [
    ("tools", "준비물", "Claude Code 에 로그인하고 git · Node · OpenSpec 이 있어야 요청을 코드로 만들 수 있어요.", "사람과 Claude", "빠진 것을 설치하고 Claude Code 에 로그인",
     "claude --version · git --version · node --version · openspec --version 을 각각 실행하면 버전이 나와요.", "설치한 뒤에도 못 찾으면 터미널을 새로 열어요. 운영체제별 명령은 docs/tutorial/01-prerequisites.md", st_tools),
    ("base", "기본 설치", "Claude 가 기억할 작업 규칙을 저장하고, 이 컴퓨터에 상태 폴더와 .env 를 만들어요.", "Claude", "bash install/install.sh --no-video --no-code-graph",
     "bash install/doctor.sh --quick 의 「메모리」 · 「.env」가 [통과]", "화면에서 ! 표시가 있는 항목을 확인해 문제를 고치고 같은 명령을 다시 실행해요. 이미 끝난 단계는 건너뛰어요.", st_base),
    ("repo", "저장소 등록", "공장은 등록한 저장소의 작업(change)만 확인해요. 처음에는 연습용 저장소를 만들어 드려요.", "Claude", SETUP + " practice",
     "대시보드 「새 요청」의 저장소 목록에 practice 가 보여요.", "git · openspec 이 설치됐는지 1번부터 다시 확인해요.", st_repo),
    ("collector", "수집기 켜기", "1분마다 저장소의 변경 사항과 대시보드에서 누른 단추를 확인해 화면을 갱신해요.", "Claude", PYC + " change-board/collector/schedule.py install",
     PYC + " change-board/collector/schedule.py status 에 「스냅숏 … 초 전」이 보여요.", "상태 폴더의 collector.log 끝부분을 확인해요. WSL · 리눅스에서 cron 이 꺼져 있으면 sudo service cron start", st_collector),
    ("dashboard", "대시보드 열기", "요청을 보내고 진행을 보고 Accept 를 누르는 화면이에요. 구글 없이 이 컴퓨터에서 열려요.", "Claude", PYC + " change-board/collector/dashboard.py open",
     "브라우저에 보드가 열려요.", "열리지 않으면 --no-browser 를 붙여 나온 주소를 브라우저에 붙여 넣어요.", st_dashboard),
    ("role", "역할", "PO 는 요청과 Accept, 아키텍트는 설계 승인, UI/UX 는 화면 승인을 맡아요. 혼자면 세 역할을 모두 맡아요.", "Claude", SETUP + " role <이름>",
     "대시보드에서 카드의 단추에 「누르면 … 보내는 사람 <이름>」이 보여요.", "다른 사람에게 역할을 나눠 주려면 구글 시트가 필요해요: %s later 1" % SETUP, st_role),
    ("first", "첫 요청 연습", "요청 하나를 보내고 완성된 코드가 병합되는 것까지 확인해 봐요.", "사람", "대시보드 「새 요청」에서 저장소 practice 를 고르고 이렇게 보내요: " + PRACTICE_REQUEST,
     "1분 안에 「수집기가 받음」으로 바뀌고 Claude 가 change 를 만들어요.", "요청이 그대로면 4번(수집기)을 보고, Claude 가 움직이지 않으면 「소프트웨어 공장 실행해」라고 말해요.", practice_state),
    ("own", "내 저장소 등록", "연습이 끝나면 실제로 일할 저장소를 등록해요.", "사람과 Claude", "저장소 폴더 경로를 알려 주면 Claude 가 %s repo <경로> 를 실행해요." % SETUP,
     "대시보드 「새 요청」의 저장소 목록에 그 이름이 보여요.", "원격 저장소를 쓰면 openspec 폴더를 기본 브랜치에 올려야 해요. 실행 결과에 방법이 나와요.", st_own),
]

LATER = [
    ("구글 시트 · 로그인", "여러 사람이 각자 계정으로 같은 보드를 보고 역할을 나눠요. 파일 · 음성 첨부와 휴대폰 접속도 돼요.",
     "사람: 구글 클라우드에서 Sheets · Drive API 를 켜고 OAuth 클라이언트(데스크톱 앱) JSON 을 받아요 → %s change-board/collector/auth.py login --client-json <JSON> → 브라우저에서 「허용」" % PYC,
     PYC + " change-board/collector/auth.py status", "google", "docs/tutorial/04-change-board.md"),
    ("GitHub 연결", "원격 저장소의 change 를 PR 로 올리고 CI 가 통과하면 병합해요. 원격이 없으면 이 컴퓨터의 main 에 병합해요.", "사람: gh auth login", "gh auth status", "gh", "docs/tutorial/01-prerequisites.md"),
    ("AI CTO", "보드 옆에서 말이나 글로 묻고, 데모 영상 · 그림 · 붙인 화면 위에 동그라미나 글자로 표시해 고칠 점을 재작업으로 보내요. 이 컴퓨터에서만 열리고 키 없이 써요. 디스크를 약 1GB 써요. 맥과 리눅스에서 켜지고, 아직 Windows 에서는 쓸 수 없어요.",
     "Claude 에게 「AI CTO 켜 줘」 또는 %s ai-cto on (uv 가 필요해요) · 끄기는 %s ai-cto off" % (SETUP, SETUP), SETUP + " ai-cto status", "aicto", "docs/tutorial/14-ai-cto.md"),
    ("음성 · 나레이션", "말로 남긴 요청을 받아쓰고, 설명 영상에 목소리를 넣어요.", "받아쓰기: pip install openai-whisper · 나레이션: 사람이 .env 의 ELEVENLABS_API_KEY 를 직접 채워요",
     "bash install/doctor.sh --quick 의 whisper · .env 비밀값", "voice", "docs/tutorial/10-videos.md"),
    ("영상 만들기", "기능마다 구현 설명 · 데모 영상을 만들어 카드에 붙여요.", "ffmpeg 설치 → bash install/install.sh", "bash install/doctor.sh 의 ffmpeg", "video", "docs/tutorial/10-videos.md"),
    ("운영 반영", "켜면 Accept 가 곧 운영 반영 승인이에요. 꺼져 있으면 Accept 는 병합만 해요.", "Claude 에게 「운영 반영 켜 줘」", "bash install/doctor.sh 의 「운영 반영」", "deploy", "docs/tutorial/11-deploy.md"),
    ("CS · 영업", "고객 문의를 처리하거나 사이트를 고치는 일도 공장에 요청해요.", "Claude 에게 「공장돌려」 — 별도 컴퓨터 계정에 CS 판을 설치", "change-board-cs/docs/CS.md 의 점검", None, "change-board-cs/docs/CS.md"),
    ("코드 · 스펙 그래프", "「이 기능 어디 있어」라고 물으면 코드 파일과 기능 명세를 찾아 답해요. 디스크 공간이 수 GB 필요해요.", "bash install/install.sh --with-code-graph", "bash install/doctor.sh --quick 의 「코드 그래프」", None, "docs/tutorial/02-install.md"),
    ("조사 에이전트", "매일 새벽 시장 · 화면 · 기술 소식을 찾아 보드에 올려요. 모델 비용이 들어요(맥만).", "bash change-board/tools/scout/install.sh", PYC + " change-board/tools/scout/run.py status", None, "change-board/docs/CONTRACT.md 의 「조사」"),
    ("아키텍처 화면", "저장소마다 구조 · 스펙 · 데이터 지도를 만들어 대시보드 「아키텍처」 · 「스펙」 칸에 보여요. 설명 글에 모델 비용이 들어요(정기 실행은 맥만).", PYC + " change-board/collector/atlas.py setup(도구 받기) → " + PYC + " change-board/collector/atlas.py install",
     "대시보드 「아키텍처」에 저장소가 보여요.", None, "change-board/docs/CONTRACT.md 의 「아키텍처」"),
    ("자동 채점", "AI 모델이 새 요청의 비즈니스 가치를 점수로 매기고 작업 시간을 예상해요. 모델 사용료가 들어요.", PYC + " install/envset.py CHANGEBOARD_VALUE_AUTO=on CHANGEBOARD_EFFORT_AUTO=on → " + PYC + " change-board/collector/schedule.py install",
     "다음 요청의 카드에 가치 · 예상 시간이 보여요.", "score", "change-board/docs/CONTRACT.md 의 「예상 시간」 · 「비즈니스 가치」"),
    ("진행 훅", "Claude 가 작업하는 동안 진행 상황과 테스트 결과를 카드에 바로 보여 줘요.", PYC + " change-board/collector/progress_install.py --help 를 보고 켜요.", "구현 중 카드의 진행 막대가 움직여요.", None, "change-board/docs/CONTRACT.md"),
    ("회사 값 채우기", "영상 · 배포 스킬이 쓰는 회사 이름과 주소를 채워요. 비워 두면 그 스킬만 쓸 수 없어요.", "install/checklist.md 를 보고 필요한 항목만 채워요.", "bash install/doctor.sh --quick 의 「자리표시자」", None, "install/checklist.md"),
    ("학습용 회사", "지어낸 회사 「두잎상회」의 제품 셋(회사 서버에 설치하는 기업용 · 온라인 서비스 · 웹사이트)을 내 컴퓨터에 설치해 그로스 해킹을 실습해요. 그로스 해킹은 제품을 만들고 홍보한 뒤 사용자 반응을 숫자로 확인해 제품을 고치고 가입과 이용을 늘리는 방법이에요. 만든 기능을 홈페이지에서 홍보하고, 동의한 방문자의 기록을 분석해 개선안을 정해요. 사람이 승인하면 개선안을 적용하고, 개선 전후를 비교해 효과를 측정해요. Node 20.19 이상이 필요해요. 기업용까지 만들려면 Java 17 이상(JDK)도 필요해요.",
     "Claude 에게 「학습용 회사 켜 줘」 또는 %s company on → %s company open · 끄기는 %s company off" % (SETUP, SETUP, SETUP), SETUP + " company", "company", "docs/tutorial/15-company-loop.md"),
]


def later_on(kind):
    """켜져 있나 — True · False · None(알아보지 않음)."""
    if kind == "google":
        return localdash.google_linked()
    if kind == "gh":
        return bool(shutil.which("gh")) and run([exe("gh"), "auth", "status"], timeout=20)[0] == 0
    if kind == "aicto":
        import ai_cto
        return bool(ai_cto.running())
    if kind == "company":
        return any(r["short"].startswith(SAMPLE) for r in repos_or_none() or [])
    if kind == "voice":
        return bool(shutil.which("whisper"))
    if kind == "video":
        return bool(shutil.which("ffmpeg")) and os.path.isdir(os.path.join(ROOT, ".claude", "tools", "video", "node_modules", "playwright"))
    if kind == "deploy":
        return os.path.exists(config.deploy_config_file())
    if kind == "score":
        return "on" in (os.environ.get("CHANGEBOARD_VALUE_AUTO"), os.environ.get("CHANGEBOARD_EFFORT_AUTO"))
    return None


def status():
    out = []
    for i, (sid, name, why, who, do, check, fail, fn) in enumerate(STEPS, 1):
        ok, now, over = fn()
        d = {"n": i, "id": sid, "name": name, "ok": bool(ok), "now": now, "why": why, "who": who, "do": do, "check": check, "fail": fail}
        d.update(over)
        out.append(d)
    return out


def show(steps=None):
    steps = steps or status()
    done, nxt = sum(s["ok"] for s in steps), next((s for s in steps if not s["ok"]), None)
    print("소프트웨어 공장 초기 설정 — 필수 %d단계 가운데 %d단계 됨\n" % (len(steps), done))
    for s in steps:
        print("  %s %d. %s — %s" % ("[됨]  " if s["ok"] else "[지금]" if s is nxt else "[다음]", s["n"], s["name"], s["now"]))
    if nxt:
        print("\n지금 할 일: %d. %s (%s)" % (nxt["n"], nxt["name"], nxt["who"]))
        for k, label in (("why", "왜"), ("do", "할 일"), ("check", "확인"), ("fail", "안 되면")):
            print("  %-4s %s" % (label, nxt[k]))
        if nxt["id"] in ("base", "repo", "collector", "dashboard"):
            print("\n  Claude 가 할 수 있는 단계를 한꺼번에: %s go" % SETUP)
    else:
        print("\n필수 설정이 모두 끝났어요. 이제 채팅이나 대시보드 「새 요청」으로 일을 맡기세요.")
        if not later_on("company"):
            print("\n이어서 해 볼 것: %s\n  %s\n  켜는 법  %s" % LATER[-1][:3])
    left = [x[0] for x in LATER if not later_on(x[4])]
    print("\n나중에 해도 되는 것 %d가지: %s\n  설명과 켜는 법: %s later" % (len(left), ", ".join(left), SETUP))
    return 0 if not nxt else 1


def later(arg):
    pick = [int(arg)] if arg and arg.isdigit() and 1 <= int(arg) <= len(LATER) else range(1, len(LATER) + 1)
    if arg and not isinstance(pick, list):
        print("번호는 1~%d 예요" % len(LATER))
        return 2
    print("나중에 해도 되는 것 — 켜지 않아도 요청 → 구현 → 검수 → 병합은 모두 돼요.")
    for i in pick:
        name, gain, how, check, kind, doc = LATER[i - 1]
        on = later_on(kind)
        print("\n%d. %s%s\n   좋은 점  %s\n   켜는 법  %s\n   확인     %s\n   자세히   %s" % (i, name, " [켜짐]" if on else "", gain, how, check, doc))
    return 0


# ---------------------------------------------------------------- 하는 일
def fail(msg, fix=""):
    print("  멈춤 — " + msg + (("\n  할 일: " + fix) if fix else ""))
    raise SystemExit(1)


def git(path, *args, must=True):
    rc, out = run(["git", "-C", path] + list(args), timeout=60)
    if rc and must:
        fail("git %s 실패: %s" % (args[0], out[-200:]))
    return out if not rc else ""


def write_repos(entry):
    """repos.json 에 한 줄 — 견본의 자리표시자 줄은 걷어 내고, 있는 줄은 그대로 둔다."""
    try:
        with open(config.REPOS_FILE, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        data = {"repos": []}
    except ValueError:
        fail("%s 를 읽을 수 없음" % config.REPOS_FILE, "JSON 꼴을 고친 뒤 다시")
    data = data if isinstance(data, dict) else {"repos": data}
    rows = [r for r in data.get("repos") or [] if not re.search(r"<[A-Z][A-Z0-9_]*>", json.dumps(r, ensure_ascii=False))]
    same = [r for r in rows if entry["paths"][0] in [os.path.realpath(os.path.expanduser(p)) for p in r.get("paths") or []]]
    if same:
        print("  이미 등록됨: %s" % same[0]["short"])
        return same[0]["short"]
    if any(r.get("short") == entry["short"] for r in rows):
        fail("약칭 %s 를 다른 저장소가 쓰고 있음" % entry["short"], "--short <다른 약칭> 을 붙여 다시")
    data["repos"] = rows + [entry]
    data.pop("comment", None)
    os.makedirs(os.path.dirname(config.REPOS_FILE), exist_ok=True)
    tmp = config.REPOS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, config.REPOS_FILE)
    print("  등록함: %s → %s" % (entry["short"], entry["paths"][0]))
    return entry["short"]


def openspec_skeleton(path):
    """openspec/ 뼈대 — 빈 폴더는 git 에 안 남으므로 .gitkeep 을 둔다. → 새로 만들었나."""
    made = not os.path.isdir(os.path.join(path, "openspec"))
    if made:
        rc, out = run([exe("openspec"), "init", "--tools", "claude", path], timeout=120)
        if rc or not os.path.isdir(os.path.join(path, "openspec")):
            fail("openspec init 실패: " + out[-200:], "openspec --version 이 설치됐는지 확인하고 다시 실행해요")
    for d in ("specs", os.path.join("changes", "archive")):
        full = os.path.join(path, "openspec", d)
        os.makedirs(full, exist_ok=True)
        if not os.listdir(full):
            open(os.path.join(full, ".gitkeep"), "w").close()
    return made


def practice():
    path = os.path.join(ROOT, ".change-board", PRACTICE)
    if not os.path.isdir(os.path.join(path, ".git")):
        os.makedirs(path, exist_ok=True)
        run(["git", "init", "-q", "-b", "main", path])
        if not git(path, "config", "user.email", must=False):        # 이 컴퓨터에 git 이름이 없을 때만, 이 저장소 안에서만
            git(path, "config", "user.name", "practice")
            git(path, "config", "user.email", "practice@example.invalid")
        files = {"README.md": "# 연습용 저장소\n\n소프트웨어 공장의 첫 요청을 보내 보는 곳이에요. 원격이 없어 이 컴퓨터 밖으로 나가지 않아요.\n\n- 실행: `python3 hello.py`\n- 시험: `python3 -m unittest`\n",
                 "hello.py": "def greet():\n    return \"안녕하세요\"\n\n\nif __name__ == \"__main__\":\n    print(greet())\n",
                 "test_hello.py": "import unittest\n\nfrom hello import greet\n\n\nclass HelloTest(unittest.TestCase):\n    def test_greet(self):\n        self.assertEqual(greet(), \"안녕하세요\")\n\n\nif __name__ == \"__main__\":\n    unittest.main()\n",
                 ".gitignore": "__pycache__/\n"}
        for n, body in files.items():
            with open(os.path.join(path, n), "w", encoding="utf-8", newline="\n") as f:
                f.write(body)
    openspec_skeleton(path)
    if git(path, "status", "--porcelain"):
        git(path, "add", "-A")
        git(path, "commit", "-q", "-m", "연습용 저장소 시작")
    write_repos({"short": PRACTICE, "repo": None, "paths": [os.path.realpath(path)]})


def default_short(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:24] or "app"


def github_name(url):
    m = re.search(r"github\.com[:/]([\w.-]+)/([\w.-]+?)(?:\.git)?/?$", url)
    return "%s/%s" % m.groups() if m else None


def add_repo(path, short=None):
    path = os.path.realpath(os.path.expanduser(path))
    if not os.path.isdir(path):
        fail("폴더가 없음: " + path)
    if git(path, "rev-parse", "--is-inside-work-tree", must=False) != "true":
        fail("git 저장소가 아님: " + path, "저장소를 받은 폴더의 경로를 알려 주세요")
    path = os.path.realpath(git(path, "rev-parse", "--show-toplevel"))
    url = git(path, "remote", "get-url", "origin", must=False)
    repo = github_name(url)
    if url and not repo:
        print("  원격이 GitHub 가 아니라서 PR 은 만들지 않고 이 컴퓨터의 main 에 병합해요")
    short = short or default_short(os.path.basename(path))
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", short) or short == config.AUTO_KEY:
        fail("약칭은 영문 소문자 · 숫자 · - 만(auto 는 쓰지 않음)", "--short <약칭>")
    made = openspec_skeleton(path)
    write_repos({"short": short, "repo": repo, "paths": [path]})
    if made or git(path, "status", "--porcelain", "--", "openspec"):
        print("  openspec 폴더를 만들었어요. 작업용 폴더에는 커밋한 파일만 들어가므로 기본 브랜치에 커밋해야 해요%s:" % (" (원격에 올리는 것은 사람이 승인한 뒤)" if repo else ""))
        print("    git -C '%s' add openspec .claude && git -C '%s' commit -m 'openspec 시작'" % (path, path))


def go():
    """묻지 않고 할 수 있는 단계만 차례로. 사람이 할 단계에 닿으면 상태를 보여 주고 끝난다."""
    ok, now, over = st_tools()
    if not ok:
        return show()
    if not st_base()[0]:
        print("== 기본 설치", flush=True)
        if WINDOWS:
            cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(HERE, "install.ps1"), "-NoVideo", "-NoCodeGraph"]
        else:
            cmd = ["bash", "install/install.sh", "--no-video", "--no-code-graph"]
        if run(cmd, cwd=ROOT, timeout=900, show=True)[0]:
            fail("기본 설치가 끝나지 않음", "위 오류를 고친 뒤 다시")
        config.ensure_dirs()
    if not real_repos(repos_or_none()):
        print("== 연습용 저장소", flush=True)
        practice()
    if not st_collector()[0]:
        print("== 수집기", flush=True)
        if config.LABEL and scheduler.describe()["installed"] and "다른 작업 공간" in st_collector()[1]:
            return show()
        if run([sys.executable, os.path.join(COLLECTOR, "schedule.py"), "install"], timeout=120, show=True)[0]:
            fail("정기 실행을 켜지 못함", "%s change-board/collector/schedule.py loop 를 실행하면 창을 열어 둔 동안 돌아요" % PYC)
        for _ in range(45):
            age = snapshot_age()
            if age is not None and age < FRESH_SEC:
                break
            time.sleep(2)
        else:
            fail("90초를 기다렸지만 자료가 생기지 않음", "%s change-board/collector/collect.py --gh-now 를 실행해 오류를 확인해요." % PYC)
        print("  첫 자료를 모았어요")
    if not st_dashboard()[0]:
        print("== 대시보드", flush=True)
        a = [sys.executable, os.path.join(COLLECTOR, "dashboard.py"), "open"] + (["--no-browser"] if "--no-browser" in sys.argv else [])
        if run(a, timeout=60, show=True)[0]:
            fail("대시보드를 열지 못함", "상태 폴더의 dashboard.log 를 확인해요")
    import ai_cto
    if os.path.isfile(ai_cto.run_file()) and not ai_cto.running():        # 켜 두었는데 컴퓨터를 다시 켜 꺼진 것 — 끄고 싶었으면 off 가 이 파일을 지운다
        print("== AI CTO", flush=True)
        run([sys.executable, os.path.join(HERE, "ai_cto.py"), "on", "--no-browser"], timeout=900, show=True)
    print()
    show()
    return 0


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    cmd = a[0] if a else "status"
    if cmd == "status":
        if "--json" in sys.argv:
            s = status()
            print(json.dumps({"steps": s, "next": next((x for x in s if not x["ok"]), None),
                              "later": [{"name": x[0], "on": later_on(x[4])} for x in LATER]}, ensure_ascii=False, indent=1))
            return 0
        show()
        return 0
    if cmd == "go":
        return go()
    if cmd == "later":
        return later(a[1] if len(a) > 1 else "")
    if cmd == "practice":
        practice()
        return 0
    if cmd == "repo" and len(a) > 1:
        short = sys.argv[sys.argv.index("--short") + 1] if "--short" in sys.argv[:-1] else None
        add_repo(a[1], short)
        return 0
    if cmd == "role" and len(a) > 1:
        return run([sys.executable, os.path.join(HERE, "envset.py"), "--replace", "CHANGEBOARD_LOCAL_NAME=" + a[1]], cwd=ROOT, show=True)[0]
    if cmd in ("ai-cto", "ai_cto"):
        import ai_cto
        return ai_cto.main(sys.argv[sys.argv.index(cmd) + 1:])
    if cmd == "company":
        import company
        return company.main(sys.argv[sys.argv.index(cmd) + 1:])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
