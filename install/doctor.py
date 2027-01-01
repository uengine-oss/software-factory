#!/usr/bin/env python3
"""작업 공간 점검 — 설치가 끝났는지, change 보드 하네스가 도는지 한 번에 본다. 아무것도 바꾸지 않는다(여러 번 돌려도 된다).

    bash install/doctor.sh            전부(구글 토큰 갱신 · 시트 읽기 · 대시보드 빌드 포함)
                                      (Windows PowerShell: powershell -File install/doctor.ps1 · 직접: python install/doctor.py)
    bash install/doctor.sh --quick    네트워크 · 빌드는 건너뜀
    bash install/doctor.sh --json     결과를 JSON 한 덩어리로

줄마다 하나:  [통과]  [경고](돌기는 하지만 고칠 것)  [실패](하네스가 안 돎)  [사람](사람만 할 수 있는 일)  [선택](안 써도 됨)
[실패] · [사람] 이 하나라도 있으면 종료 코드 1. 값(.env 값 · 토큰 · 비밀번호)은 출력하지 않는다 — 이름 · 있음/없음 · 개수 · 경로만.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUICK = "--quick" in sys.argv
AS_JSON = "--json" in sys.argv
SECRET = re.compile(r"KEY|TOKEN|SECRET|PASS", re.I)
PH = re.compile(r"<(?:YOUR|CHROME|DECISION|HUMAN)_[A-Z0-9_]+>")
PH_ANY = re.compile(r"<[A-Z][A-Z0-9_]*>")
from placeholders import counts
import claude_paths
sys.path.insert(0, os.path.join(ROOT, "change-board", "collector"))
from changeboard.privacy import redact
from changeboard import scheduler

WINDOWS = os.name == "nt"
PYC = scheduler.py_cmd()          # 안내 글에 쓰는 파이썬 명령 이름(Windows python · 그 밖 python3)

RESULTS = []


def say(level, area, msg, fix=""):
    msg, fix = redact(msg), redact(fix)
    RESULTS.append({"level": level, "area": area, "msg": msg, "fix": fix})
    if not AS_JSON:
        print("[%s] %s — %s%s" % (level, area, msg, ("\n        → " + fix) if fix else ""), flush=True)


def head(t):
    if not AS_JSON:
        print("\n== %s" % t, flush=True)


def run(cmd, cwd=None, timeout=60, env=None):
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, encoding="utf-8", errors="replace", timeout=timeout, env=env)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, str(e.__class__.__name__)


def have(x):
    return shutil.which(x) is not None


def bash_exe():
    """change 도구(.sh)를 돌릴 bash. Windows 는 Git Bash(System32 의 bash.exe 는 WSL 이라 쓰지 않는다)."""
    if not WINDOWS:
        return shutil.which("bash")
    cands = [os.environ.get("CLAUDE_CODE_GIT_BASH_PATH")]
    g = shutil.which("git")
    if g:
        top = os.path.dirname(os.path.dirname(g))                 # …\Git\cmd\git.exe → …\Git
        cands += [os.path.join(top, "bin", "bash.exe"), os.path.join(top, "usr", "bin", "bash.exe")]
    cands += [os.path.join(os.environ.get(v, ""), "Git", "bin", "bash.exe") for v in ("ProgramFiles", "ProgramW6432", "LOCALAPPDATA")]
    cands.append(os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Git", "bin", "bash.exe"))
    b = shutil.which("bash")
    if b and "system32" not in b.lower():
        cands.append(b)
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


BASH = bash_exe()


# ---------------------------------------------------------------- 1. 준비물
def check_prereqs():
    head("1. 준비물")
    need = [("claude", "Claude Code", "https://code.claude.com/docs/en/setup 에서 설치(Windows: irm https://claude.ai/install.ps1 | iex)"),
            ("git", "저장소 · 작업 트리", "git 2.38 이상 설치(Windows: winget install Git.Git)"),
            ("node", "대시보드 빌드 · 시험 · 녹화", "Node 20 이상 설치(Ubuntu/Debian: NodeSource · Windows: winget install OpenJS.NodeJS.LTS)"),
            ("openspec", "change 만들기 · archive", "npm i -g @fission-ai/openspec@1.3.1")]
    say("통과", "python", "%s %d.%d.%d — 수집기 · change 도구" % ((PYC,) + tuple(sys.version_info[:3])))
    for cmd, what, fix in need:
        if have(cmd):
            say("통과", cmd, what)
        else:
            say("실패", cmd, "없음 — " + what, fix)
    if have("node"):
        rc, out = run(["node", "-p", "process.versions.node"])
        major = int((out.strip().split(".") or ["0"])[0] or 0) if rc == 0 and out.strip()[:1].isdigit() else 0
        if major and major < 20:
            say("실패", "node", "버전 %s — 20 이상 필요" % out.strip(), "Node 20 이상으로")
    if sys.version_info < (3, 9):
        say("실패", "파이썬", "버전 %d.%d — 3.9 이상 필요" % sys.version_info[:2])
    if have("git"):
        rc, out = run(["git", "--version"])
        m = re.search(r"(\d+)\.(\d+)", out or "")
        if rc == 0 and m and (int(m.group(1)), int(m.group(2))) < (2, 38):
            say("경고", "git", "%s — 원격 없는 저장소의 Accept(충돌 미리 보기 merge-tree --write-tree)에 2.38 이상이 필요" % out.strip(),
                "Ubuntu 22.04: sudo add-apt-repository ppa:git-core/ppa && sudo apt install git · macOS: brew install git")
    if WINDOWS:
        b = bash_exe()
        say("통과" if b else "경고", "Git Bash", b or "없음 — change 도구(.sh) · 훅(load-env.sh) · Claude Code 의 Bash 도구가 Git Bash 를 쓴다",
            "" if b else "winget install Git.Git (또는 WSL2 로 설치 — docs/windows.md)")
    fb = os.environ.get("DOCTOR_PY_FALLBACK")
    if fb and not WINDOWS:
        # doctor.sh 가 PATH 의 python3 대신 다른 파이썬으로 이 점검을 돌렸다 — change 도구 · 수집기도 python3 를 부르므로 고쳐야 한다
        say("경고", "파이썬", "PATH 의 python3 가 표준 모듈(plistlib — pyexpat)을 못 읽음 · 이 점검은 %s 로 돌림" % fb,
            "사람: 맥 전체의 파이썬을 고친다(예: brew reinstall python@3.x). 급하면 작업 공간만 — PATH 앞에 되는 파이썬을 세운다")
    if have("openspec"):
        rc, out = run(["openspec", "--version"])
        say("통과" if rc == 0 else "실패", "openspec 버전", out.strip().splitlines()[-1] if out.strip() else "모름")
    for cmd, what in (("gh", "PR · CI(원격 저장소를 쓸 때 필수 — 아래 저장소 점검에서 다시 봄)"),
                      ("ffmpeg", "영상 · 녹화 받아쓰기"), ("whisper", "녹화 받아쓰기(screen-review-ship)"),
                      ("codex", "한국어 윤문")):
        say("통과" if have(cmd) else "선택", cmd, what if have(cmd) else "없음 — " + what)


# ---------------------------------------------------------------- 2. .env
def env_lines(path):
    out = {}
    try:
        for line in open(path, encoding="utf-8").read().splitlines():
            s = line.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            if s.startswith("export "):
                s = s[7:].strip()
            k, v = s.split("=", 1)
            v = v.strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
                v = v[1:-1]
            out[k.strip()] = v
    except OSError:
        return None
    return out


def check_env():
    head("2. .env (이름만 — 값은 보지 않음)")
    envf = os.path.join(ROOT, ".env")
    have_env = env_lines(envf)
    if have_env is None:
        say("실패", ".env", "없음", "bash install/install.sh")
        return {}
    ex = env_lines(os.path.join(ROOT, "install", "env.example")) or {}
    missing = [k for k in ex if k not in have_env]
    say("경고" if missing else "통과", ".env 이름", ("env.example 에 있는데 .env 에 없는 이름 %d개: %s" % (
        len(missing), ", ".join(missing[:12]))) if missing else "env.example 의 이름이 모두 있음",
        PYC + " install/envset.py <이름>=<값> (비밀값은 사람이 직접)" if missing else "")
    ph = sorted(k for k, v in have_env.items() if PH_ANY.search(v))
    if ph:
        say("경고", ".env 자리표시자", "아직 <…> 인 이름 %d개: %s" % (len(ph), ", ".join(ph[:12])),
            PYC + " install/envset.py --replace <이름>=<값>  ·  안 쓰는 기능이면 그대로 둬도 됨")
    secrets_empty = sorted(k for k, v in have_env.items() if SECRET.search(k) and not v)
    if secrets_empty:
        say("선택", ".env 비밀값", "비어 있는 비밀값 이름 %d개: %s" % (len(secrets_empty), ", ".join(secrets_empty)),
            "쓰는 기능(나레이션 등)이 있으면 사람이 .env 를 직접 열어 넣는다")
    rc, _ = run(["git", "-C", ROOT, "check-ignore", "-q", ".env"])
    say("통과" if rc == 0 else "실패", ".env git 무시", "커밋되지 않음" if rc == 0 else ".gitignore 에 .env 가 없음",
        "" if rc == 0 else "echo .env >> .gitignore")
    try:
        mode = os.stat(envf).st_mode & 0o777
        if mode & 0o077 and not WINDOWS:               # Windows 는 권한 비트가 없다(사용자 폴더 ACL 로 지킴)
            say("경고", ".env 권한", "다른 사용자가 읽을 수 있음(%o)" % mode, "chmod 600 .env")
    except OSError:
        pass
    return have_env


# ---------------------------------------------------------------- 3. 자리표시자 · 메모리 · 설정
def check_placeholders():
    head("3. 자리표시자 · 메모리 · 훅")
    files = counts(ROOT)
    count = sum(files.values())
    if count:
        top = sorted(files.items(), key=lambda x: -x[1])[:5]
        say("경고", "자리표시자", "%d개 남음(파일 %d개 — %s …)" % (count, len(files), ", ".join("%s %d" % t for t in top)),
            "install/checklist.md 를 보고 install/values.txt → " + PYC + " install/fill-placeholders.py install/values.txt --write")
    else:
        say("통과", "자리표시자", "본문에 남은 <YOUR_…> 없음")
    # Claude Code 와 같은 규칙(저장소 경로 → 이름, Windows C--Users-…, CLAUDE_CONFIG_DIR · autoMemoryDirectory) — install/claude_paths.py
    mem, note = claude_paths.memory_dir(ROOT)
    seeds = [os.path.basename(p) for p in glob.glob(os.path.join(ROOT, ".claude", "memory", "*.md"))]
    if mem is None:
        say("경고", "메모리", note)
        mem = ""
    missing = [s for s in seeds if not os.path.exists(os.path.join(mem, s))]
    if not mem:
        pass
    elif not os.path.isdir(mem):
        say("실패", "메모리", "자동 메모리 폴더가 없음(%s)" % mem, "bash install/install.sh")
    elif missing:
        say("경고", "메모리", "씨앗 %d개 가운데 %d개가 없음: %s" % (len(seeds), len(missing), ", ".join(missing[:6])),
            "bash install/install.sh (바뀐 씨앗까지 덮으려면 --force)")
    else:
        say("통과", "메모리", "씨앗 %d개 → %s%s" % (len(seeds), mem, (" (%s)" % note) if note else ""))
    try:
        st = json.load(open(os.path.join(ROOT, ".claude", "settings.json"), encoding="utf-8"))
    except (OSError, ValueError) as e:
        say("실패", "설정", ".claude/settings.json 을 읽지 못함(%s)" % e.__class__.__name__)
        return
    text = json.dumps(st.get("hooks") or {}, ensure_ascii=False)
    if "load-env.sh" in text:
        say("통과", "훅", "SessionStart load-env.sh(.env 설정값 → Bash)")
    else:
        say("경고", "훅", "SessionStart load-env.sh 가 없음 — .env 설정값이 명령에 안 넘어감")
    if "work-board" in text or "board.py" in text:
        say("실패", "훅", "옛 작업 보드(work-board) 훅이 남아 있음", ".claude/settings.json 의 hooks 에서 work-board 줄을 지운다")
    check_trust()


def check_trust():
    """Claude Code 가 이 폴더를 「신뢰」했는지 — 안 했으면 프로젝트 settings.json 의 권한 허용 줄이 무시된다.
    사용자 설정 파일에서 이 폴더(와 위 폴더)의 hasTrustDialogAccepted 하나만 읽는다. 다른 값은 보지도 찍지도 않는다."""
    cfg_dir = os.environ.get("CLAUDE_CONFIG_DIR")
    path = os.path.join(cfg_dir, ".claude.json") if cfg_dir else os.path.expanduser("~/.claude.json")
    try:
        projects = (json.load(open(path, encoding="utf-8")) or {}).get("projects") or {}
    except (OSError, ValueError):
        say("경고", "신뢰", "Claude Code 사용자 설정을 읽지 못해 폴더 신뢰를 확인하지 못함",
            "이 폴더에서 claude 를 한 번 열고 「신뢰」를 고른다")
        return
    p = os.path.realpath(ROOT)
    while True:
        # Windows 는 사용자 설정의 폴더 키가 C:/Users/… 꼴(앞 슬래시)일 수 있다
        for key in {p, ROOT, p.replace("\\", "/"), ROOT.replace("\\", "/")}:
            if (projects.get(key) or {}).get("hasTrustDialogAccepted"):
                say("통과", "신뢰", "이 폴더를 Claude Code 가 신뢰함(프로젝트 권한 · 훅 적용)")
                return
        up = os.path.dirname(p)
        if up == p:
            break
        p = up
    say("경고", "신뢰", "이 폴더의 신뢰 기록이 없음 — 신뢰하지 않은 폴더면 프로젝트 권한 허용 줄이 무시된다",
        "사람: 이 폴더에서 claude 를 열 때 「신뢰」를 물으면 예를 고른다(묻지 않는 판 · 권한 모드면 그대로 두어도 된다)")


# ---------------------------------------------------------------- 4. change 도구 · 보드 설정
def board_config():
    sys.path.insert(0, os.path.join(ROOT, "change-board", "collector"))
    from changeboard import config  # noqa: E402
    return config


def check_tools():
    head("4. change 도구")
    tools = os.path.join(ROOT, ".claude", "tools", "change")
    bad = []
    for f in ("_env.sh", "new-change.sh", "review-request.sh", "watch.sh", "check.sh", "ask.sh", "qa.sh", "spec-check.sh", "video.sh"):
        p = os.path.join(tools, f)
        if not os.path.exists(p):
            bad.append(f + " 없음")
            continue
        rc, _ = run([BASH, "-n", p]) if BASH else (0, "")
        if rc:
            bad.append(f + " 문법 오류")
        with open(p, "rb") as fh:
            if b"\r\n" in fh.read():
                bad.append(f + " 줄바꿈이 CRLF(git 의 autocrlf — docs/tutorial/13)")
    for f in ("attach.py", "transcribe.py", "spec-check.py"):
        p = os.path.join(tools, f)
        if not os.path.exists(p):
            bad.append(f + " 없음")
            continue
        rc, _ = run([sys.executable, "-m", "py_compile", p])
        if rc:
            bad.append(f + " 문법 오류")
    # (보드 v1.8 · v1.8.1) 승인 요청 · 질문 큐와 버림 정리 도구 — 몸통은 change-board/tools/, ask.sh · qa.sh 가 부른다
    btools = os.path.join(ROOT, "change-board", "tools")
    for f in ("ask.py", "qa.py", "sweep-dropped.py", "restore-dropped.py", "preflight.py", "same-issue.py", "constitution.py", "impact-level.py", "wait.py", "prior.py", "prompts.py", "spec.py"):
        p = os.path.join(btools, f)
        if not os.path.exists(p):
            bad.append("change-board/tools/" + f + " 없음")
            continue
        rc, _ = run([sys.executable, "-m", "py_compile", p])
        if rc:
            bad.append("change-board/tools/" + f + " 문법 오류")
    if not bad and BASH:
        for f in ("ask.sh", "qa.sh"):
            rc, out = run([BASH, os.path.join(tools, f), "list"])
            if rc:
                bad.append(f + " list 실패(%s)" % (out.strip().splitlines() or ["?"])[-1][:80])
    if bad:
        say("실패", "change 도구", " · ".join(bad))
    else:
        say("통과", "change 도구", "new-change · review-request · watch · check · spec-check · ask · qa · attach · transcribe")
    skills = os.path.join(ROOT, ".claude", "skills")
    lack = [s for s in ("change-board", "software-factory", "tech-spike") if not os.path.isfile(os.path.join(skills, s, "SKILL.md"))]
    if lack:
        say("실패", "스킬", "없음: " + " · ".join(lack))
    elif os.path.isdir(os.path.join(skills, "work-board")):
        say("경고", "스킬", "옛 work-board 스킬이 함께 있음 — change 보드와 섞이지 않게 지운다")
    else:
        say("통과", "스킬", "change-board · software-factory · tech-spike")
    # (선택) 추가 연구(tech-spike) — 스파이크 저장소 자리는 git 작업 트리 밖이어야 한다
    root = os.path.expanduser(os.environ.get("TECH_SPIKE_ROOT") or "~/spikes")
    probe = root
    while probe and not os.path.exists(probe) and os.path.dirname(probe) != probe:
        probe = os.path.dirname(probe)
    rc, _ = run(["git", "-C", probe, "rev-parse", "--is-inside-work-tree"])
    if rc == 0:
        say("경고", "추가 연구", "스파이크 자리 %s 가 git 작업 트리 안 — 연구를 시작하면 멈춤" % root,
            PYC + " install/envset.py TECH_SPIKE_ROOT=<저장소 밖 폴더>")
    else:
        say("통과", "추가 연구", "스파이크 자리 %s(TECH_SPIKE_ROOT) · 웹 조사 Chrome 포트 %s" % (
            root, os.environ.get("CHROME_DEBUG_PORT") or "없음(웹 딥리서치는 쓰지 않음)"))


def check_board(env):
    head("5. change 보드 설정")
    try:
        config = board_config()
    except Exception as e:  # noqa: BLE001
        say("실패", "수집기", "설정을 읽지 못함(%s)" % e.__class__.__name__)
        return None
    say("통과", "폴더", "상태 %s · 설정 %s" % (config.STATE_DIR, config.CONFIG_DIR))
    say("통과", "수집기 라벨", config.LABEL)
    if os.path.isdir(config.CONFIG_DIR) and not WINDOWS:
        mode = os.stat(config.CONFIG_DIR).st_mode & 0o777
        if mode & 0o077:
            say("경고", "설정 폴더 권한", "%o — 토큰이 있으니 0700 으로" % mode, "chmod 700 '%s'" % config.CONFIG_DIR)
    tok_paths = [config.TOKEN_FILE]
    if config.SOURCE_CRED_DIR != config.CONFIG_DIR:
        tok_paths.append(os.path.join(config.SOURCE_CRED_DIR, "token.json"))
    tok = None
    for p in tok_paths:
        try:
            d = json.load(open(p, encoding="utf-8"))
            if d.get("refresh_token"):
                tok = p
                break
        except (OSError, ValueError):
            continue
    if not tok:
        say("선택", "구글 연결", "연결하지 않음 — 이 컴퓨터의 대시보드(dashboard.py open)로 요청 · 검수를 모두 할 수 있음",
            "여럿이 보거나 파일 · 음성을 첨부하려면 사람: Google Cloud 콘솔에서 Sheets · Drive API 켜기 → OAuth 클라이언트(데스크톱 앱) JSON 내려받기 → "
            + PYC + " change-board/collector/auth.py login --client-json <JSON> 을 돌리면 열리는 브라우저에서 「허용」")
        return config
    say("통과", "구글 연결", "토큰 있음(%s)" % ("이 작업 공간" if tok == config.TOKEN_FILE else "원본 폴더에서 읽기만 — 첫 사용 때 사본"))
    if not QUICK:
        try:
            from changeboard.sheet import TokenStore
            TokenStore().access_token()
            say("통과", "토큰 갱신", "구글이 받아 줌")
        except Exception as e:  # noqa: BLE001
            say("실패", "토큰 갱신", str(e)[:120], PYC + " change-board/collector/auth.py login --client-json <JSON>")
            return config
    try:
        sheet = json.load(open(config.SHEET_FILE, encoding="utf-8"))
    except (OSError, ValueError):
        sheet = {}
    sid = sheet.get("spreadsheetId")
    if not sid:
        say("경고", "시트", "아직 없음 — 첫 수집 회차가 만든다(제목 「%s」)" % config.SHEET_TITLE,
            PYC + " change-board/collector/collect.py --gh-now --print")
    else:
        if QUICK:
            say("통과", "시트", "연결됨(주소 숨김)")
        else:
            try:
                from changeboard.sheet import TokenStore, RestSheets
                meta = RestSheets(TokenStore()).get_meta(sid)
                tabs = [s["properties"]["title"] for s in meta.get("sheets") or []]
                need = ["변경", "문서", "받은 사건", "정보", "역할"]
                lack = [t for t in need if t not in tabs]
                say("경고" if lack else "통과", "시트", "%s — 탭 %s%s" % ("연결됨(주소 숨김)", " · ".join(tabs),
                    (" (없음: %s — 다음 회차가 만든다)" % ", ".join(lack)) if lack else ""))
            except Exception as e:  # noqa: BLE001
                say("실패", "시트", "%s 를 읽지 못함(%s)" % ("시트", e.__class__.__name__))
    owners = os.path.join(config.CONFIG_DIR, "owners.json")
    try:
        n = len(json.load(open(owners, encoding="utf-8")).get("owners") or [])
    except (OSError, ValueError, AttributeError):
        n = 0
    say("통과" if n else "경고", "역할", ("owners.json %d명 — 첫 회차에 「역할」 탭을 채운다(그 뒤로는 탭이 기준)" % n) if n else
        "owners.json 이 없음 — 「역할」 탭이 비면 아무나 대시보드 단추를 누를 수 있음",
        "" if n else "사람이 PO · UI/UX · 아키텍트 계정을 정하면 Claude 가 <설정 폴더>/owners.json {\"owners\": [...]} 로 넣는다")
    say("통과", "도메인", ("회사 도메인 %s — 첨부를 이 도메인에 보기로 연다(시트 편집 공유는 sheet.json domain_edit)" % config.DOMAIN)
        if config.DOMAIN else "없음 — 첨부 · 시트를 공유하지 않음(나만 봄)")
    return config


def check_deploy(config):
    """(선택) 운영 반영 — 이 맥 설정 <설정 폴더>/deploy.json 이 있으면 켜짐. 없으면 꺼짐(반영 항목이 있는 Accept 만 멈춘다)."""
    if not config:
        return
    try:
        from changeboard import deployplan
    except Exception as e:  # noqa: BLE001
        say("실패", "운영 반영", "수집기 deployplan 을 읽지 못함(%s)" % e.__class__.__name__)
        return
    path = config.deploy_config_file()
    if not os.path.exists(path):
        say("선택", "운영 반영", "꺼짐 — 이 맥 설정 %s 이 없음. deploy.json 항목이 있는 Accept 는 「실패: 반영 준비 — 설정 없음」으로 멈추고, "
            "나머지 Accept 는 병합만 한다" % path, "켜려면 software-factory 12 「운영 반영(선택)」(모양은 install/deploy.example.json)")
        return
    try:
        mc = deployplan.machine_config()
    except deployplan.ConfigError as e:
        say("실패", "운영 반영", str(e), "JSON 을 고친다(모양은 install/deploy.example.json)")
        return
    on, bad = [], []
    refs = {k: (v or {}).get("project_ref") for k, v in (mc.get("prod_sql") or {}).items()}
    if refs:
        on.append("운영 SQL(%s)" % ", ".join(sorted(refs)))
        if not all(refs.values()) or any(re.search(r"<[A-Z_]+>", str(v)) for v in refs.values()):
            bad.append("project_ref 가 비었거나 자리표시자")
        runner = deployplan.expand(mc.get("sql_runner") or deployplan.DEFAULT_SQL_RUNNER)
        if not runner or not os.path.isfile(runner):
            bad.append("운영 SQL 도구 없음(%s)" % runner)
        if not deployplan.cdp_port(mc)[0]:
            bad.append("cdp(운영 SQL 을 돌릴 Chrome 주소)가 없거나 틀림")
        py = mc.get("sql_python") or sys.executable
        if not QUICK:
            rc, _ = run([py, "-c", "import playwright"])
            if rc:
                bad.append("%s 에 playwright 가 없음" % py)
    hc = mc.get("homepage")
    if hc:
        on.append("홈페이지")
        repo = deployplan.homepage_cfg(mc)["repo"]
        if not repo or not os.path.isdir(os.path.join(repo, ".git")):
            bad.append("홈페이지 저장소가 git 체크아웃이 아님(%s)" % repo)
    if mc.get("dashboard") is not None:
        on.append("대시보드")
        if not re.match(r"^[\w.-]+\.apps\.googleusercontent\.com$", deployplan.dashboard_cfg(mc)["client_id"]):
            bad.append("대시보드 client_id 없음(이 맥 설정 dashboard.client_id 또는 .env CHANGEBOARD_CLIENT_ID)")
    k8s = deployplan.k8s_repos(mc)
    if k8s:
        on.append("k8s PR %d곳" % len(k8s))
    if bad:
        say("경고", "운영 반영", "켜짐(%s) — 고칠 것: %s" % (" · ".join(on) or "항목 없음", " · ".join(bad)),
            "이 맥 설정 %s 을 고친다 — 그 항목이 있는 Accept 는 「실패: 반영 준비 — …」로 멈춘다" % path)
    else:
        say("통과", "운영 반영", "켜짐 — %s(Accept 가 곧 운영 반영 승인)" % (" · ".join(on) or "항목 없음"))


# ---------------------------------------------------------------- 6. 저장소
def check_repos(config):
    head("6. 지켜볼 저장소(repos.json)")
    if not config:
        return []
    if not os.path.exists(config.REPOS_FILE):
        say("실패", "저장소", "등록한 저장소가 없음(%s)" % config.REPOS_FILE, "bash install/setup.sh go (연습용) 또는 bash install/setup.sh repo <경로>")
        return []
    raw = open(config.REPOS_FILE, encoding="utf-8").read()
    if PH_ANY.search(raw.split('"repos"', 1)[-1]):
        say("실패", "repos.json", "아직 <자리표시자> 가 있음", "약칭 · owner/name(원격 없으면 null) · 로컬 경로로 바꾸기")
        return []
    try:
        repos = config.load_repos()
    except Exception as e:  # noqa: BLE001
        say("실패", "repos.json", "읽지 못함(%s)" % e.__class__.__name__)
        return []
    if not repos:
        say("실패", "repos.json", "켜진 저장소가 없음")
    for r in repos:
        name = r["short"]
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name or ""):
            say("실패", name, "약칭은 영문 소문자 · 숫자 · -")
        if r["repo"] and not re.fullmatch(r"[\w.-]+/[\w.-]+", r["repo"]):
            say("실패", name, "repo 는 owner/name 또는 null")
        for p in r["paths"]:
            if not os.path.isdir(p):
                say("실패", name, "경로 없음: %s" % p)
                continue
            rc, _ = run(["git", "-C", p, "rev-parse", "--git-dir"])
            if rc:
                say("실패", name, "git 저장소가 아님: %s" % p)
                continue
            rc, _ = run(["git", "-C", p, "remote", "get-url", "origin"])
            kind = ("원격 %s" % r["repo"]) if r["repo"] else "원격 없음(로컬 main 으로 병합)"
            if r["repo"] and rc:
                say("경고", name, "repo 를 적었는데 origin 원격이 없음: %s" % p)
            if not os.path.isdir(os.path.join(p, "openspec")):
                say("실패", name, "openspec/ 이 없음: %s" % p, "cd '%s' && openspec init --tools claude (사람에게 알리고 커밋)" % p)
                continue
            # 작업 트리는 커밋된 것만 보인다 — openspec/ 뼈대가 기준 가지에 없으면 new-change.sh 가 작업 트리에서 못 찾는다
            rc2, out2 = 1, ""
            for base in (["origin/HEAD"] if r["repo"] and not rc else []) + ["HEAD"]:
                rc2, out2 = run(["git", "-C", p, "ls-tree", "-r", "--name-only", base, "--", "openspec"])
                if not rc2:
                    break
            if rc2 or not out2.strip():
                say("실패", name, "openspec/ 뼈대가 커밋되어 있지 않음(작업 트리에 안 보임): %s" % p,
                    "touch openspec/specs/.gitkeep openspec/changes/archive/.gitkeep 뒤 openspec/ 를 main 에 커밋"
                    + (" · 원격이면 사람 승인 뒤 올림" if r["repo"] else ""))
            else:
                say("통과", name, "%s · %s" % (p, kind))
    if any(r["repo"] for r in repos):
        rc, _ = run(["gh", "auth", "status"]) if have("gh") else (1, "")
        say("통과" if rc == 0 else "사람", "GitHub", "gh 로그인됨" if rc == 0 else "gh 로그인이 필요함(원격 저장소의 PR · 병합)",
            "" if rc == 0 else "사람: 터미널에서 gh auth login (Claude Code 안이면 「! gh auth login」)")
    rc, out = run(["git", "config", "user.email"])
    if rc or not out.strip():
        say("경고", "git", "user.email 이 없음 — 커밋이 안 됨", "git config --global user.email <메일>")
    return repos


# ---------------------------------------------------------------- 7. 1분마다 · 스냅숏
def check_runtime(config, repos):
    head("7. 수집기가 도는지")
    if not config:
        return
    # 1분마다 — macOS launchd · Linux systemd 사용자 타이머(없으면 crontab) · Windows 작업 스케줄러(change-board/collector/schedule.py)
    install_cmd = PYC + " change-board/collector/schedule.py install"
    d = scheduler.describe()
    loaded = bool(d["installed"] and d["active"])
    kind = {"launchd": "launchd", "systemd": "systemd 타이머", "cron": "crontab", "schtasks": "작업 스케줄러"}.get(d["via"], "주기 실행")
    if d["via"] is None:
        say("실패" if repos else "경고", "주기 실행", "이 컴퓨터에 쓸 방법이 없음(사용자 systemd · crontab 모두 없음)",
            "cron 설치(sudo apt install cron && sudo service cron start) 뒤 " + install_cmd
            + " · 또는 창을 열어 둔 동안만: " + PYC + " change-board/collector/schedule.py loop")
    elif not d["installed"]:
        say("실패" if repos else "경고", kind, "%s 가 등록되지 않음" % config.LABEL, install_cmd)
    else:
        mine = os.path.join(ROOT, "change-board", "collector")
        target = d["target"] or ""
        if d["via"] == "schtasks":                     # 작업 XML 은 \ 를 그대로 · 대소문자는 가리지 않음
            same = mine.lower() in target.lower()
        else:
            same = mine in target
        if not same:
            say("실패", kind, "%s 가 다른 작업 공간의 수집기를 부름" % config.LABEL,
                ".env 의 CHANGEBOARD_LABEL 을 이 작업 공간만의 이름으로 → " + install_cmd)
        elif not d["active"]:
            extra = " — " + " · ".join(d["lines"]) if d["lines"] else ""
            say("실패", kind, "등록은 됐는데 돌지 않음%s" % extra,
                install_cmd + (" · sudo service cron start" if d["via"] == "cron" else ""))
        else:
            say("통과", kind, "%s 올라감 · %d초마다" % (config.LABEL, scheduler.INTERVAL))
    try:
        snap = json.load(open(config.SNAPSHOT_FILE, encoding="utf-8"))
        age = time.time() - os.path.getmtime(config.SNAPSHOT_FILE)
        n = len(snap.get("changes") or [])
        lvl = "통과" if age <= 180 else ("실패" if loaded and age > 900 else "경고")
        say(lvl, "스냅숏", "%d초 전 · change %d건 (%s)" % (age, n, snap.get("generatedAt", "")),
            "" if lvl == "통과" else "tail <상태 폴더>/collector.log · " + PYC + " change-board/collector/collect.py --print")
    except (OSError, ValueError):
        say("실패" if loaded else "경고", "스냅숏", "아직 없음", PYC + " change-board/collector/collect.py --gh-now --print")
    try:
        lines = open(config.LOG_FILE, encoding="utf-8", errors="replace").read().splitlines()[-200:]
        cut = time.strftime("%Y-%m-%d %H:%M", time.localtime(time.time() - 600))
        errs = [l for l in lines if re.search(r"오류|Traceback|실패|Error", l) and l[:16] >= cut
                and not re.search(r"git status: 시간 초과|앞 자료를 씀|앞 결과 유지", l)]
        if errs:
            say("경고", "수집기 로그", "최근 10분 오류 %d줄 — 마지막: %s" % (len(errs), errs[-1][:160]))
        elif lines:
            say("통과", "수집기 로그", "최근 10분 오류 없음")
    except OSError:
        pass


# ---------------------------------------------------------------- 8. 대시보드
def check_dashboard(config):
    head("8. 대시보드")
    if not config:
        return
    rc, out = run([sys.executable, os.path.join(ROOT, "change-board", "collector", "dashboard.py"), "status"])
    say("통과" if rc == 0 else "선택", "이 컴퓨터의 대시보드", out.strip().splitlines()[0] if out.strip() else "꺼져 있음",
        "" if rc == 0 else PYC + " change-board/collector/dashboard.py open")
    build = os.path.join(ROOT, "change-board", "dashboard", "tools", "build.mjs")
    if QUICK or not have("node"):
        say("선택", "대시보드 빌드", "건너뜀(--quick)" if QUICK else "node 가 없음")
        return
    tmp = tempfile.mkdtemp(prefix="ax-doctor-")
    try:
        if os.path.exists(config.SNAPSHOT_FILE):
            out = os.path.join(tmp, "preview")
            rc, log = run(["node", build, out, "--preview", config.SNAPSHOT_FILE], timeout=120)
            ok = rc == 0 and os.path.exists(os.path.join(out, "index.html"))
            say("통과" if ok else "실패", "미리 보기판", "빌드됨(로컬 전용 — 로그인 없음)" if ok else log.strip()[-160:])
        else:
            say("경고", "미리 보기판", "스냅숏이 없어 건너뜀")
        cid = os.environ.get("CHANGEBOARD_CLIENT_ID")
        if not cid:
            say("선택", "배포판", "CHANGEBOARD_CLIENT_ID 가 없음 — 여럿이 로그인해 여는 대시보드를 쓸 때만 필요",
                "사람: Google Cloud 에서 OAuth 클라이언트(웹 애플리케이션 · 승인된 JavaScript 원본 = 대시보드 주소)를 만들어 ID 를 알려 줌 → "
                + PYC +" install/envset.py CHANGEBOARD_CLIENT_ID=<ID>")
        else:
            out = os.path.join(tmp, "deploy")
            rc, log = run(["node", build, out, "--base", "/change-board/"], timeout=120)
            ok = rc == 0 and os.path.exists(os.path.join(out, "index.html"))
            say("통과" if ok else "실패", "배포판", "빌드됨(올릴 곳은 사람이 정함)" if ok else log.strip()[-160:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------- 7b. 코드 · 스펙 그래프(선택)
def check_code_graph():
    head("7b. 코드 · 스펙 그래프(선택)")
    cg = os.path.join(ROOT, "change-board", "tools", "code-graph", "bin", "code-graph")
    if not os.path.isfile(cg):
        say("선택", "코드 그래프", "도구가 없음(change-board/tools/code-graph) — 안 써도 됨")
        return
    install = PYC + " change-board/tools/code-graph/install.py  (또는 bash install/install.sh --with-code-graph)"
    env = dict(os.environ)
    env.setdefault("PYTHONIOENCODING", "utf-8")
    rc, out = run([sys.executable, cg, "status"], timeout=60, env=env)
    if rc == 0:
        say("통과", "코드 그래프", "code-graph status 가 돎")
    elif rc == 3:
        say("경고", "코드 그래프", "설치는 됐지만 아직 그래프가 없음", PYC + " change-board/tools/code-graph/bin/code-graph build")
    else:
        say("경고", "코드 그래프", "설치되지 않았거나 status 가 안 돎(안 써도 됨)", install)


# ---------------------------------------------------------------- 7c. AI CTO(선택)
def check_ai_cto():
    head("7c. AI CTO(선택)")
    import ai_cto
    how = PYC + " install/ai_cto.py on"
    if ai_cto.WINDOWS:
        say("선택", "AI CTO", ai_cto.NO_WINDOWS)
        return
    if not ai_cto.ready():
        say("선택", "AI CTO", "켜지 않음 — 안 써도 됨", how)
        return
    r = ai_cto.running()
    if r:
        say("통과", "AI CTO", "켜져 있음 — " + ai_cto.url(r))
    elif os.path.isfile(ai_cto.run_file()):
        say("경고", "AI CTO", "켜 두었는데 지금은 꺼져 있음", how)
    else:
        say("선택", "AI CTO", "설치됐지만 꺼져 있음", how)
    ok, why = ai_cto.stt_state()
    say("통과" if ok else "선택", "로컬 받아쓰기", "쓸 수 있음" if ok else why)


def main():
    check_prereqs()
    env = check_env()
    check_placeholders()
    check_tools()
    config = check_board(env)
    check_deploy(config)
    repos = check_repos(config)
    check_runtime(config, repos)
    check_code_graph()
    check_ai_cto()
    check_dashboard(config)
    n = {k: sum(1 for r in RESULTS if r["level"] == k) for k in ("통과", "경고", "실패", "사람", "선택")}
    if AS_JSON:
        print(json.dumps({"summary": n, "results": RESULTS}, ensure_ascii=False, indent=1))
    else:
        print("\n합계: 통과 %(통과)d · 경고 %(경고)d · 실패 %(실패)d · 사람 %(사람)d · 선택 %(선택)d" % n)
        if n["실패"] or n["사람"]:
            print("남은 일: [실패] 는 Claude 가 고칠 수 있는 것, [사람] 은 사람만 할 수 있는 것(설치 스킬 software-factory 이 차례로 안내) · 다음 할 일 하나만: bash install/setup.sh")
    return 1 if (n["실패"] or n["사람"]) else 0


if __name__ == "__main__":
    sys.exit(main())
