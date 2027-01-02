#!/usr/bin/env python3
"""학습용 회사 켜기 · 끄기 — 지어낸 회사의 제품 셋(기업용 서버 · 온라인 서비스 · 웹사이트)을 저장소로 만들어 보드에 올린다. 쓰고 싶을 때만 켠다.

    bash install/setup.sh company                     학습용 회사의 상태와 추가로 설치할 프로그램 확인
    bash install/setup.sh company on                  company/ 에 저장소 셋을 만들고 대시보드에 등록(다시 실행하면 빠진 것만 추가)
    bash install/setup.sh company open [--no-browser] 제품 셋과 방문 기록 수집 시작 및 준비된 제품부터 접속 주소 안내
    bash install/setup.sh company stop                실행 중인 학습용 제품과 방문 기록 수집 중지
    bash install/setup.sh company auto on|off         기능 병합 후 Claude 의 홍보 글 자동 작성 설정(기본 꺼짐 · AI 모델 사용료 발생)
    bash install/setup.sh company link site           내 GitHub 에 웹사이트 공개 전 검사 및 공개 후 대시보드에 원격 저장소 연결
    bash install/setup.sh company off                 학습용 제품과 방문 기록 수집 중지 및 대시보드 등록 해제(폴더·방문 기록 보관 및 남은 자료 안내)

- 무엇이 필요한지는 templates/company/company.json 의 needs 가 정한다. Java(JDK)가 없으면 Java 제품만 빼고 만든다.
  Node 가 아예 없으면 저장소를 만드는 OpenSpec 도 돌지 않아 아무것도 만들지 않는다.
- 모두 이 컴퓨터에서만(127.0.0.1) 열린다. 포트를 다른 프로그램이 쓰고 있으면 그대로 두고 다음 빈 번호로 연다.
- 원본은 templates/company 이고 고치는 곳은 company/ 다. 이미 있는 폴더는 덮어쓰지 않는다. 바깥으로 보내는 일은 하지 않는다.
"""
import argparse
import contextlib
import json
import os
import re
import shutil
import signal
import socket
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "change-board", "loop"), os.path.join(ROOT, "maintainers")]
import setup  # noqa: E402
from setup import WINDOWS, config, exe, git, run  # noqa: E402
import loop  # noqa: E402  change-board/loop/loop.py — 글 자동 작성 설정
from changeboard import filelock  # noqa: E402
from changeboard.sheet import load_json, save_json  # noqa: E402

TEMPLATES = os.path.join(ROOT, "templates", "company")
HOME = os.path.join(ROOT, "company")                          # 저장소 셋이 생기는 곳
STATE = os.path.join(ROOT, ".change-board", "company")        # 켠 프로그램의 번호와 로그
GROWTH = os.path.join(ROOT, "change-board", "growth", "growth.mjs")
ME = setup.SETUP + " company"
MARK = "factory.company"                                      # 우리가 만든 저장소라는 표시(그 저장소의 git 설정)
HOST, GROWTH_PORT, TRIES = "127.0.0.1", 4350, 50
WAIT = 900                                                    # 켠 것이 답할 때까지 기다리는 가장 긴 시간(초)
GET = {"java": "Java {min} 이상(JDK) https://adoptium.net", "node": "Node {min} 이상 https://nodejs.org"}


def projects():
    return loop.company()["projects"]


def project(pid):
    return next(p for p in projects() if p["id"] == pid)


def folder(p):
    return os.path.join(HOME, p["dir"])


def ours(p):
    return os.path.isdir(os.path.join(folder(p), ".git")) and git(folder(p), "config", "--local", "--get", MARK, must=False) == p["id"]


# ---------------------------------------------------------------- 준비물
def version(tool):
    """(큰 번호, 작은 번호) — 없으면 (0, 0). Java 는 만드는 도구(JDK)가 있는지 본다."""
    if tool == "java":
        home = os.path.join(os.environ.get("JAVA_HOME") or "-", "bin", "javac.exe" if WINDOWS else "javac")
        cmd = [home if os.path.isfile(home) else exe("javac"), "-version"]
    else:
        cmd = [exe(tool), "--version"]
    rc, out = run(cmd, timeout=30)
    m = re.search(r"(\d+)(?:\.(\d+))?", out) if not rc else None
    return (int(m.group(1)), int(m.group(2) or 0)) if m else (0, 0)


def lacking(p):
    need = [GET[n["tool"]].format(**n) for n in p["needs"] if version(n["tool"]) < tuple(int(x) for x in (n["min"] + ".0").split(".")[:2])]
    if "mvnw" in p["start"] and not WINDOWS and not shutil.which("unzip"):     # 없으면 Maven 을 내려받다가 SHA-256 이 다르다며 멈춘다
        need.append("unzip(우분투 · 데비안에서 sudo apt install unzip 으로 설치)")
    if not ours(p) and not need_node(p) and version("node") == (0, 0):         # 저장소를 만드는 OpenSpec 이 Node 로 돈다
        need.append(GET["node"].format(min=next(need_node(x) for x in projects() if need_node(x))))
    return need


def need_node(p):
    """그 제품이 쓰는 Node 의 가장 낮은 버전 — 쓰지 않으면 빈 글."""
    return next((n["min"] for n in p["needs"] if n["tool"] == "node"), "")


# ---------------------------------------------------------------- 보드의 등록 목록
def repos():
    """repos.json 통째로."""
    try:
        with open(config.REPOS_FILE, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        data = {}
    except ValueError:
        setup.fail("%s 를 읽을 수 없어요" % config.REPOS_FILE, "데이터 저장 형식인 JSON 에 맞게 파일 내용을 고친 뒤 다시 실행해 주세요")
    return data if isinstance(data, dict) else {"repos": data}


def is_row_of(row, p):
    here = os.path.realpath(folder(p))
    return row.get("short") == p["short"] and here in [os.path.realpath(os.path.expanduser(x)) for x in row.get("paths") or []]


def on_board(p):
    return any(is_row_of(r, p) for r in repos().get("repos") or [])


def clashes(todo):
    """이미 쓰이고 있는 이름들 — 하나라도 있으면 아무것도 만들지 않는다."""
    out = ["대시보드에 등록된 저장소의 짧은 이름(약칭) " + p["short"] for p in todo if any(r.get("short") == p["short"] and not is_row_of(r, p) for r in repos().get("repos") or [])]
    return out + ["폴더 company/" + p["dir"] for p in todo if os.path.lexists(folder(p)) and not ours(p)]


# ---------------------------------------------------------------- 켜기
def remove(path):
    """폴더 지우기 — Windows 는 git 이 읽기 전용으로 둔 파일을 그냥 지우지 못한다."""
    def writable(fn, name, _):
        os.chmod(name, stat.S_IWRITE)
        fn(name)
    if os.path.isdir(path):
        shutil.rmtree(path, onerror=writable)


def make(p):
    """원본을 복사해 첫 커밋까지 마친 저장소로. 곁에서 다 만든 뒤 제자리로 옮겨, 도중에 끊겨도 반쯤 만든 저장소가 남지 않는다."""
    path = os.path.join(HOME, ".making", p["dir"])
    remove(path)
    shutil.copytree(os.path.join(TEMPLATES, p["dir"]), path, ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__", ".DS_Store"))
    for c in p.get("copies") or []:
        to = os.path.join(path, *c["to"].split("/"))
        os.makedirs(os.path.dirname(to), exist_ok=True)
        shutil.copyfile(os.path.join(ROOT, *c["from"].split("/")), to)
    setup.openspec_skeleton(path)
    git(path, "init", "-q", "-b", "main")
    git(path, "config", MARK, p["id"])
    if not git(path, "config", "user.email", must=False):              # 이 컴퓨터에 git 이름이 없을 때만, 이 저장소 안에서만
        git(path, "config", "user.name", "practice")
        git(path, "config", "user.email", "practice@example.invalid")
    empty = path + ".ignore"                                           # 빈 파일 — Windows 의 git 은 nul 을 무시 목록으로 읽지 못한다
    open(empty, "w").close()
    plain = ("-c", "core.excludesFile=" + empty)                       # 내 컴퓨터의 무시 목록 때문에 빠지는 파일이 없게
    git(path, *plain, "add", "-A")
    if os.path.isfile(os.path.join(path, "mvnw")):                     # 압축 파일로 받으면 실행 권한이 사라진다
        os.chmod(os.path.join(path, "mvnw"), 0o755)
        git(path, "update-index", "--chmod=+x", "mvnw")
    git(path, "-c", "commit.gpgsign=false", "commit", "-q", "-m", p["title"] + " 시작")
    git(path, *plain, "clean", "-fdXq")                                # 원본에서 시험하며 생긴 것은 가져오지 않는다
    os.rename(path, folder(p))


def prepare(p):
    """그 저장소가 쓰는 패키지를 받는다(처음 한 번). → 쓸 수 있나"""
    if not p.get("prepare") or os.path.isdir(os.path.join(folder(p), "node_modules")):
        return True
    print("  %s 실행에 필요한 패키지를 받고 있어요. 1분쯤 걸려요" % p["title"], flush=True)
    if not run([exe(p["prepare"][0])] + p["prepare"][1:], cwd=folder(p), timeout=900, show=True)[0]:
        return True
    remove(os.path.join(folder(p), "node_modules"))                    # 받다 만 것을 다 받은 것으로 보지 않게
    print("  ! 패키지를 받지 못했어요. 인터넷 연결 확인 후 다시 실행: %s open" % ME)
    return False


def on():
    need = {p["id"]: lacking(p) for p in projects()}
    todo = [p for p in projects() if ours(p) or not need[p["id"]]]
    used = clashes(todo)
    if used:
        print("이름이 겹쳐 학습용 저장소를 만들지 않았어요: %s\n  이름을 사용할 수 있도록 정리한 뒤 다시 실행: %s on" % (", ".join(used), ME))
        return 1
    for p in todo:
        if not ours(p):
            print("  저장소를 만들고 있어요: company/%s · %s" % (p["dir"], p["title"]), flush=True)
            make(p)
    remove(os.path.join(HOME, ".making"))
    for p in todo:                                                     # 모두 다 만든 뒤에만 보드에 올린다
        setup.write_repos({"short": p["short"], "repo": None, "paths": [os.path.realpath(folder(p))]})
    for p in todo:
        prepare(p)
    for p in projects():
        if p not in todo:
            print("  ! %s 저장소를 만들지 않았어요. 필요한 프로그램: %s\n    설치 후 다시 실행: %s on (빠진 저장소만 추가해요)" % (p["title"], ", ".join(need[p["id"]]), ME))
    if not todo:
        return 1
    print("\n학습용 회사의 저장소 %d개를 준비했어요. 1분 안에 대시보드에 보여요. 원격 저장소가 없어 코드는 이 컴퓨터에만 있어요.\n  제품 실행: %s open" % (len(todo), ME))
    return 0


# ---------------------------------------------------------------- 열기 · 멈추기
def born(pid):
    """그 번호의 프로그램이 켜진 때 — 없으면 빈 글. 번호는 다시 쓰이므로 번호만 보고 남의 프로그램을 멈추지 않게 견준다."""
    if WINDOWS:
        cmd = ["powershell", "-NoProfile", "-Command", "(Get-Process -Id %d -ErrorAction SilentlyContinue).StartTime.Ticks" % pid]
    else:
        cmd = ["ps", "-o", "lstart=", "-p", str(pid)]
    try:
        return subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=30, env=dict(os.environ, LC_ALL="C", TZ="UTC")).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def alive(me):
    """그때 켠 그 프로그램이 아직 있나."""
    if not WINDOWS:
        with contextlib.suppress(OSError):
            os.waitpid(me["pid"], os.WNOHANG)                          # 이 명령이 켠 것은 거두어야 목록에서 사라진다
    return bool(me["born"]) and born(me["pid"]) == me["born"]


def launched():
    """켤 때 적어 둔 것 — {"programs": {이름: {pid, port, born}}, "heads": {이름: 그때의 커밋}}"""
    return load_json(os.path.join(STATE, "run.json"), None) or {"programs": {}, "heads": {}}


def running():
    """우리가 켰고 지금도 켜져 있는 것."""
    return {k: v for k, v in launched()["programs"].items() if alive(v)}


def url(port):
    return "http://%s:%d" % (HOST, port)


def pick(first, taken):
    """first 부터 처음 빈 번호."""
    for port in range(first, first + TRIES):
        with socket.socket() as s:
            if not WINDOWS:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind((HOST, port))
            except OSError:
                continue
        if port not in taken:
            return port
    raise SystemExit("프로그램 접속에 쓸 포트 번호가 없어요(%d부터 %d개를 확인했어요)" % (first, TRIES))


def answers(port, path="/"):
    try:
        urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url(port) + path, timeout=3).close()
        return True
    except urllib.error.HTTPError:
        return True
    except (OSError, ValueError):
        return False


def tool(name, cwd):
    """mvnw 처럼 저장소에 든 명령이면 그것을, 아니면 이 컴퓨터의 것을."""
    mine = os.path.join(cwd, name + (".cmd" if WINDOWS else ""))
    return mine if os.path.isfile(mine) else exe(name)


def log_of(name):
    return os.path.join(STATE, name + ".log")


def start(name, cmd, cwd, port, env):
    """켜기만 한다. 답할 때까지 기다리는 것은 ready()."""
    how = {"creationflags": 0x08000000 | 0x00000200} if WINDOWS else {"start_new_session": True}     # 창 없이 · 이 터미널을 닫아도 켜져 있게
    with os.fdopen(os.open(log_of(name), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as out:
        proc = subprocess.Popen([tool(cmd[0], cwd)] + cmd[1:], cwd=cwd, env=dict(os.environ, **env), stdin=subprocess.DEVNULL, stdout=out, stderr=out, **how)
    return {"pid": proc.pid, "port": port, "born": born(proc.pid)}


def title(name):
    return next((p["title"] for p in projects() if p["id"] == name), "방문 기록 수집")


def ready(programs, wait, quiet=3):
    """켠 것 가운데 답하는 것부터 (이름, 켜졌나)를 차례로 낸다. 꺼졌거나 wait 초가 지나면 로그 끝을 보이고 False.

    하나라도 준비됐는데 나머지가 quiet 초 넘게 조용하면 무엇을 기다리는지 한 번 알린다(Java 제품은 처음에 몇 분 걸린다)."""
    left, end, last, told = dict(programs), time.time() + wait, time.time(), set(programs)
    while left:
        for name, me in list(left.items()):
            up = answers(me["port"])
            if not up and alive(me) and time.time() < end:
                continue
            if not up:
                broken(name)
            del left[name]
            last = time.time()
            yield name, up
        if left and set(left) != told and time.time() - last > quiet:
            told = set(left)
            print("  실행 준비를 기다리고 있어요: %s. 준비되면 접속 주소를 알려 줘요" % ", ".join(title(k) for k in left), flush=True)
        time.sleep(0.3)


def broken(name):
    """켜지 못한 이유 — 로그의 끝."""
    with open(log_of(name), encoding="utf-8", errors="replace") as f:
        said = [x.rstrip()[:200] for x in f if x.strip() and not re.match(r"\s+(at |\.\.\. )|\[ERROR\] *($|To see|Re-run|For more|\[Help)", x)]     # 호출 목록과 Maven 의 꼬리말은 빼고
    print("  ! %s 실행에 실패했어요. 실행 기록 파일: %s\n      %s" % (title(name), log_of(name), "\n      ".join(said[-12:])), flush=True)


def kill(programs, wait=5):
    """우리가 켠 것과 그것이 띄운 것까지 멈춘다 → 멈추지 않은 이름들"""
    left = dict(programs)
    for how in ((None,) if WINDOWS else (signal.SIGTERM, signal.SIGKILL)):       # 먼저 부탁하고, 기다려도 남으면 끊는다
        for v in left.values():
            if WINDOWS:
                run(["taskkill", "/PID", str(v["pid"]), "/T", "/F"])
            else:
                with contextlib.suppress(OSError):
                    os.killpg(v["pid"], how)
        end = time.time() + wait
        while left and time.time() < end:
            left = {k: v for k, v in left.items() if alive(v)}
            time.sleep(0.1)
    return list(left)


def heads(have):
    return {p["id"]: git(folder(p), "rev-parse", "HEAD", must=False) for p in have}


def openable():
    """(열 수 있는 제품, 그 가운데 반응을 모으는 제품)"""
    have = [p for p in projects() if p.get("port") and ours(p) and not lacking(p)]
    return have, [p for p in have if p["id"] in loop.company()["loop"]["measured"]]


def wanted(have, measured):
    return {p["id"] for p in have} | ({"growth"} if measured else set())


def open_all():
    """켠다. 이미 모두 켜져 있고 병합된 것도 없으면 그대로 둔다."""
    have, measured = openable()
    if not have:
        print("실행할 수 있는 학습용 제품이 없어요. 저장소 준비: %s on" % ME)
        return 1
    now = running()
    if set(now) >= wanted(have, measured) and launched()["heads"] == heads(have):
        print("학습용 제품과 방문 기록 수집이 이미 실행 중이에요.")
        return 0
    if now:
        print("  학습용 제품의 코드나 실행 상태가 달라져 다시 실행해요")
        stop(quiet=True)
    launch(have, measured)
    return 0


def arrive(browser=True):
    """켠 것이 답하는 대로 주소를 알린다. 기다리는 동안에도 다른 터미널에서 stop 을 부를 수 있다."""
    have, measured = openable()
    programs, up = launched()["programs"], set()
    for name, ok in ready(programs, WAIT):
        if not ok:
            continue
        up.add(name)
        at = url(programs[name]["port"])
        if name == "growth":
            print("  %s   방문 기록 수집(동의한 방문자만)" % at, flush=True)
            continue
        print("  %s/  %s" % (at, title(name)), flush=True)
        code = os.path.join(folder(project(name)), "data", "setup-code.txt")  # 물당번 기업용이 첫 관리자를 정하기 전에만 둔다
        if os.path.isfile(code):
            print("      첫 관리자 비밀번호를 직접 정해 주세요(기본 비밀번호 없음). 화면에 입력할 설정 번호 파일: %s" % code)
        if browser:
            webbrowser.open(at + "/")
    print("학습용 제품은 이 컴퓨터에서만 접속할 수 있어요. 실행 중지: %s stop" % ME)
    return 0 if up >= wanted(have, measured) else 1


def launch(have, measured):
    """포트를 정하고 모두 켠다. 켜는 대로 적어 두어, 기다리다 끊겨도 stop 이 멈출 수 있다."""
    ports, now = {}, {}
    for name, first in [(p["id"], p["port"]) for p in have] + [("growth", GROWTH_PORT)]:
        ports[name] = pick(first, ports.values())

    def started(name, *how):
        now[name] = start(name, *how)
        save_json(os.path.join(STATE, "run.json"), {"programs": now, "heads": heads(have)})

    if measured:
        plans = [x for p in measured for x in ("--plan", "%s=%s" % (p["id"], os.path.join(folder(p), "growth.plan.json")), "--origin", "%s=%s" % (p["id"], url(ports[p["id"]])))]
        started("growth", ["node", GROWTH, "serve", "--port", str(ports["growth"])] + plans, ROOT, ports["growth"], {})
        if not all(ok for _, ok in ready({"growth": now["growth"]}, 20)):
            kill({"growth": now.pop("growth")})
            print("    제품은 그대로 쓸 수 있어요. 방문 기록 수집이 꺼져 있어 기록을 수집하지 않고 수집 동의도 묻지 않아요.")
    env = {"SERVICE_URL": url(ports["service"]) if "service" in ports else "", "SITE_URL": url(ports["site"]) + "/" if "site" in ports else ""}
    for p in have:
        if prepare(p):
            slow = ". Java 제품은 처음 실행할 때 몇 분 걸려요" if "java" in [n["tool"] for n in p["needs"]] else ""
            print("  실행 준비 중: %s%s" % (p["title"], slow), flush=True)
            to = url(ports["growth"]) if p in measured and "growth" in now else ""
            started(p["id"], p["start"], folder(p), ports[p["id"]], dict(env, PORT=str(ports[p["id"]]), GROWTH_TO=to))


def stop(quiet=False):
    now = running()
    left = kill(now)
    if left:
        print("실행을 멈추지 못한 프로그램: " + ", ".join("%s(실행 중인 프로그램 번호 %d)" % (k, now[k]["pid"]) for k in left))
        return 1
    if os.path.exists(os.path.join(STATE, "run.json")):
        os.unlink(os.path.join(STATE, "run.json"))
    if not quiet:
        print("학습용 제품과 방문 기록 수집을 멈췄어요." if now else "실행 중인 학습용 제품과 방문 기록 수집이 없어요.")
    return 0


# ---------------------------------------------------------------- 끄기
def made_by_you(p):
    """배우는 사람이 그 저장소에 남긴 것 → 글들."""
    path = folder(p)
    edits = len(git(path, "status", "--porcelain").splitlines())
    commits = int(git(path, "rev-list", "--count", "--all", must=False) or 1) - 1
    trees = git(path, "worktree", "list", "--porcelain").count("worktree ") - 1
    used = git(path, "status", "--porcelain", "--ignored", "--", "data").startswith("!!")             # git 에 넣지 않는 자료(모둠 · 화분 · 계정)
    return [t for n, t in ((edits, "커밋하지 않은 파일 %d개" % edits), (commits, "추가한 커밋 %d개" % commits), (trees, "작업 중인 폴더 %d개" % trees),
                           (used, "제품에 저장한 자료 data/")) if n]


def visits():
    """방문 기록 수집이 남긴 기록 → [(제품, real 또는 practice, 날수)]. 자리는 change-board/growth/store.mjs 가 정한다."""
    out = []
    for app in loop.company()["loop"]["measured"]:
        for source in ("real", "practice"):
            with contextlib.suppress(OSError):
                out.append((app, source, sum(x.endswith(".jsonl") for x in os.listdir(os.path.join(ROOT, ".change-board", "growth", app, source)))))
    return [x for x in out if x[2]]


def off():
    if stop(quiet=True):
        return 1
    data = repos()
    gone_rows = [r for r in data.get("repos") or [] if any(is_row_of(r, p) for p in projects())]
    if gone_rows:
        save_json(config.REPOS_FILE, dict(data, repos=[r for r in data["repos"] if r not in gone_rows]), mode=0o644)
    print("학습용 저장소의 대시보드 등록을 해제했어요: " + ", ".join(r["short"] for r in gone_rows) if gone_rows else "대시보드에 등록된 학습용 저장소가 없어요.")
    kept = [(p, made_by_you(p)) for p in projects() if ours(p)]
    for p, left in kept:
        print("  company/%s · %s" % (p["dir"], "남아 있는 작업과 자료: " + ", ".join(left) if left else "처음 만든 상태 그대로예요"))
    if kept:
        print("폴더는 지우지 않았어요. 다시 쓰려면 %s on 을 실행해 주세요. 필요 없으면 위 폴더를 직접 지워 주세요." % ME)
    left = visits()
    if left:
        print("이 컴퓨터에 남은 방문 기록은 방문 기록 수집이 꺼진 동안 보관 기간이 지나도 지워지지 않아요. 방문 기록 삭제:")
        for app, source, days in left:
            print("  node change-board/growth/growth.mjs wipe --app %s --source %s   # %s %d일치" % (app, source, loop.SOURCE_KO[source], days))
    return 0


# ---------------------------------------------------------------- 글 자동 작성 · 원격 잇기
def auto(value):
    if value == "on" and not loop.registered():
        print("먼저 %s on 을 실행해 학습용 회사의 저장소를 준비해 주세요." % ME)
        return 1
    if value:
        os.makedirs(loop.HOME, mode=0o700, exist_ok=True)
        loop.auto_write(value == "on")
    if loop.auto_write():
        print("홍보 글 자동 작성: 켜짐\n  두 제품의 기능이 병합될 때마다 Claude 가 소개 글 · 블로그 글 · 변경 소식의 초안을 써요. 작성할 때마다 AI 모델 사용료가 들어요."
              "\n  사람이 검토하고 Accept 를 눌러야 초안을 홈페이지에 게시해요. Claude 창이 닫혀 있으면 초안을 작성하지 않아요.")
    else:
        print("홍보 글 자동 작성: 꺼짐\n  기능이 병합되면 홍보할 기능이 있다고 안내해요. 홍보 글은 요청할 때만 써요.")
    return 0


def leaks(path):
    """올리면 이력까지 모두 공개된다. 파일과 커밋마다 메일 · 집 폴더 경로 · 열쇠 꼴을 찾는다 → [(곳, 무엇)]. 커밋한 사람의 메일은 따로 알린다."""
    import leakcheck
    leakcheck.ROOT = path
    names = leakcheck.load_names(leakcheck.NAMES) if os.path.isfile(leakcheck.NAMES) else []
    allow = load_json(leakcheck.ALLOW, [])
    found = []
    for where, text in list(leakcheck.tree()) + list(leakcheck.commits("HEAD")):
        if where.startswith("커밋 "):
            text = "\n".join(text.split("\n")[2:])                     # 앞 두 줄은 커밋한 사람
        found += ["%s:%d  %s" % (f, n, rule) for f, n, rule, _ in leakcheck.scan(where, text, names, allow)]
    return list(dict.fromkeys(found))


def link(pid):
    p = project(pid)
    path = folder(p)
    if not ours(p) or not on_board(p):
        print("먼저 %s on 을 실행해 학습용 회사의 저장소를 준비해 주세요." % ME)
        return 1
    emails = sorted(set(git(path, "log", "--format=%ae%n%ce").splitlines()))
    print("%s를 인터넷에 올리면 게시할 글과 함께 다음 자료도 공개돼요.\n  - 보낸 요청의 원문과 검토 기록(openspec 폴더)\n  - 지금까지의 모든 커밋. 지운 글도 이력에 남아요\n  - 변경 이력을 저장한 사람의 메일 주소: %s" % (p["title"], ", ".join(emails)))
    found = leaks(path)
    if found:
        print("\n공개하면 안 될 것으로 보이는 내용이 있어 검사를 중단했어요(%d곳).\n  %s\n파일을 고쳐도 이전 내용은 변경 이력에 남아요. 내용을 고친 뒤 새 저장소로 시작하는 편이 안전해요." % (len(found), "\n  ".join(found[:20])))
        return 1
    print("\n공개 전 검사를 통과했어요. 이 검사는 정해진 글자 패턴만 찾아요. 등록되지 않은 이름은 찾지 못하므로 공개할 내용을 직접 읽어 확인해 주세요.")
    where = git(path, "remote", "get-url", "origin", must=False)
    if not where:
        print("\nGitHub 에 올리는 작업은 다음 순서로 직접 진행해 주세요.\n  1. gh repo create <저장소 이름> --public --source \"%s\" --push\n  2. 그 저장소의 Settings > Pages 에서 Source 를 「GitHub Actions」로 선택해요\n  3. 다시 실행해요: %s link site" % (path, ME))
        return 0
    name = setup.github_name(where)
    if not name:
        print("\n연결된 원격 저장소가 GitHub 에 있지 않아요. 대시보드는 이 컴퓨터의 기본 코드인 main 에 변경 내용을 병합해요. 인터넷에 올리는 작업은 직접 진행해 주세요.")
        return 1
    data = repos()
    save_json(config.REPOS_FILE, dict(data, repos=[dict(r, repo=name) if is_row_of(r, p) else r for r in data["repos"]]), mode=0o644)
    print("\n대시보드에 GitHub 저장소를 연결했어요: %s. 이제 이 저장소의 change 는 코드 병합을 요청하는 PR 로 올라가요. Accept 를 누르면 병합 후 웹사이트 게시 기능인 Pages 를 통해 공개돼요." % name)
    return 0


# ---------------------------------------------------------------- 상태
def status(as_json=False):
    now = running()
    rows = [{"id": p["id"], "short": p["short"], "title": p["title"], "path": folder(p), "made": ours(p), "onBoard": on_board(p), "needs": lacking(p),
             "url": url(now[p["id"]]["port"]) + "/" if p["id"] in now else None} for p in projects()]
    if as_json:
        print(json.dumps({"on": any(r["onBoard"] for r in rows), "projects": rows, "collector": url(now["growth"]["port"]) if "growth" in now else None,
                          "autoWrite": loop.auto_write()}, ensure_ascii=False))
        return 0
    print("학습용 회사: 지어낸 회사의 제품 셋으로 그로스 해킹을 실습해요. 그로스 해킹은 제품을 만들고 홍보한 뒤 사용자 반응을 숫자로 확인해 제품을 고치고 가입과 이용을 늘리는 방법이에요.\n")
    for r in rows:
        where = "대시보드에 등록됨" if r["onBoard"] else "폴더만 있음" if r["made"] else "아직 만들지 않음"
        print("  %s (%s) · %s%s%s" % (r["title"], r["short"], where, " · 접속 주소 " + r["url"] if r["url"] else "", "\n      설치가 필요한 프로그램: " + ", ".join(r["needs"]) if r["needs"] else ""))
    print("\n  방문 기록 수집: %s\n  홍보 글 자동 작성: %s" % ("켜짐 " + url(now["growth"]["port"]) if "growth" in now else "꺼짐", "켜짐" if loop.auto_write() else "꺼짐"))
    print("\n다음에 사용할 명령: %s %s" % (ME, "open" if any(r["onBoard"] for r in rows) and not now else "on" if not any(r["onBoard"] for r in rows) else "stop · off"))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="company", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", nargs="?", default="status", choices=("status", "on", "open", "stop", "auto", "link", "off"))
    ap.add_argument("what", nargs="?", help="auto 뒤에는 on 또는 off 를, link 뒤에는 site 를 입력해요")
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    allowed = {"auto": (None, "on", "off"), "link": ("site",)}.get(a.cmd, (None,))
    if a.what not in allowed:
        ap.error("%s 뒤에 입력할 수 있는 값: %s" % (a.cmd, " · ".join(x for x in allowed if x) or "없어요. 추가로 입력한 값을 빼 주세요"))
    if a.cmd == "status":
        return status(a.json)
    os.makedirs(STATE, mode=0o700, exist_ok=True)
    with filelock.held(os.path.join(STATE, ".lock")):                  # 두 번 겹쳐 불러도 차례로
        code = {"on": on, "open": open_all, "stop": stop, "auto": lambda: auto(a.what), "link": lambda: link(a.what), "off": off}[a.cmd]()
    return arrive(not a.no_browser) if a.cmd == "open" and not code else code


if __name__ == "__main__":
    sys.exit(main())
