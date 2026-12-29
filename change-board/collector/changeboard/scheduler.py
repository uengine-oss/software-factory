"""수집기를 1분마다 돌리는 주기 실행 — 운영체제마다 알맞은 방법으로 설치 · 해제 · 상태 · 깨우기.

    macOS            launchd 사용자 작업(~/Library/LaunchAgents/<라벨>.plist) — 예전 launchd.py 와 같은 plist
    Linux · WSL2     systemd 사용자 타이머(~/.config/systemd/user/<라벨>.timer · .service), 사용자 systemd 가 없으면 crontab 한 줄
    Windows          작업 스케줄러(schtasks — 작업 이름 = 라벨). pythonw 로 `schedule.py run` 을 불러 창이 뜨지 않는다

명령(collector/schedule.py — 옛 이름 collector/launchd.py 도 같다):
    install [--via launchd|systemd|cron|schtasks] [--print]    올림(--print 는 쓸 내용만 보이고 아무것도 바꾸지 않음)
    uninstall [--via …]                                         내림
    status                                                      올라 있는지 · 마지막 결과 · 스냅숏 나이 · 로그 끝
    run [--env <파일>]                                          한 회차(작업 스케줄러가 부름 — 출력은 상태 폴더 launchd.out)
    loop                                                        이 창이 열려 있는 동안 1분마다(systemd · cron 이 없는 곳)

라벨은 config.LAUNCHD_LABEL. install 은 지금 보이는 CHANGEBOARD_* 설정(비밀값 낱말이 든 이름은 빼고)을 작업 환경에 옮겨, 주기 실행이
돌리는 수집기도 같은 상태 · 설정 폴더를 쓰게 한다. 설정을 바꾸면 install 을 다시 한다.

이 파일은 change 보드 원본과 software-factory 의 change-board/ 사본이 글자까지 같다(사본을 맞추는 법: 사본의 docs/maintainers/sync-from-source.md).
"""
import csv
import io
import json
import os
import plistlib
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from xml.sax.saxutils import escape as _xml

from . import config

INTERVAL = 60
COLLECTOR_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COLLECT = os.path.join(COLLECTOR_DIR, "collect.py")
SCHEDULE = os.path.join(COLLECTOR_DIR, "schedule.py")
METHODS = ("launchd", "systemd", "cron", "schtasks")
WINDOWS = os.name == "nt"
_SECRET = re.compile(r"KEY|TOKEN|SECRET|PASS", re.I)
_CRON_TAG = "# changeboard:"


def label():
    return config.LAUNCHD_LABEL


def py_cmd():
    """사람에게 보이는 파이썬 명령 이름(안내 글) — Windows 는 python, 그 밖은 python3."""
    return "python" if WINDOWS else "python3"


def _run(cmd, input=None, timeout=60):
    """→ (종료 코드, 표준 출력, 표준 오류). 명령이 없으면 127."""
    try:
        r = subprocess.run(cmd, input=input, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout,
                           **({"encoding": "oem", "errors": "replace"} if WINDOWS else {"encoding": "utf-8", "errors": "replace"}))
        return r.returncode, r.stdout or "", r.stderr or ""
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, "", e.__class__.__name__


def _decode(b):
    """명령 출력 바이트 → 글. UTF-16(schtasks /XML 이 그렇게 줄 때가 있다) · UTF-8 · 그 밖은 콘솔 코드 페이지."""
    if b[:2] in (b"\xff\xfe", b"\xfe\xff") or (b and b.count(b"\x00") * 4 > len(b)):
        return b.decode("utf-16", "replace").lstrip("\ufeff")
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("oem" if WINDOWS else "latin-1", "replace")


def _run_text(cmd, timeout=60):
    """→ (종료 코드, 표준 출력 글) — 출력의 인코딩을 보고 푼다."""
    try:
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout)
        return r.returncode, _decode(r.stdout or b"")
    except (OSError, subprocess.TimeoutExpired):
        return 127, ""


# ---- 고르기 · 환경 ---------------------------------------------------------------------------------------

def systemd_user_ok():
    """사용자 systemd 가 도는지(WSL2 에서 systemd 를 켜지 않았거나 컨테이너면 아님)."""
    return bool(shutil.which("systemctl")) and _run(["systemctl", "--user", "show-environment"], timeout=15)[0] == 0


def choose(via=None):
    """쓸 방법 — via 를 주면 그것, 아니면 macOS launchd · Windows schtasks · 그 밖은 systemd → cron. 없으면 None."""
    if via:
        if via not in METHODS:
            raise ValueError("모르는 방법: %s (%s)" % (via, " · ".join(METHODS)))
        return via
    if sys.platform == "darwin":
        return "launchd"
    if WINDOWS:
        return "schtasks"
    if systemd_user_ok():
        return "systemd"
    if shutil.which("crontab"):
        return "cron"
    return None


def python_exe(via):
    """작업이 부를 파이썬. 맥은 시스템 파이썬(예전 plist 그대로), Windows 는 창이 없는 pythonw."""
    if via == "launchd":
        return "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else (shutil.which("python3") or sys.executable)
    if via == "schtasks":
        w = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        return w if os.path.exists(w) else sys.executable
    return sys.executable or shutil.which("python3") or "python3"


def _base_path(via):
    if via == "launchd":
        return ["/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"]
    return [os.path.join(os.path.expanduser("~"), ".local", "bin"),
            "/usr/local/bin", "/usr/bin", "/bin", "/usr/local/sbin", "/usr/sbin", "/sbin"]


def job_path(via):
    """작업의 PATH — 기본 자리 + 지금 쓰는 gh · git · openspec · node · claude 가 있는 폴더(nvm 등 다른 자리여도 찾게)."""
    dirs = _base_path(via)
    for exe in ("openspec", "gh", "git", "node", "claude"):
        w = shutil.which(exe)
        if w:
            d = os.path.dirname(os.path.realpath(w)) if exe == "node" else os.path.dirname(w)
            if d not in dirs:
                dirs.insert(0, d)
    return os.pathsep.join(dirs)


def board_env():
    """작업 환경으로 옮길 CHANGEBOARD_* — 이름에 비밀값 낱말이 든 것 · 시험용 깨우기 끔은 옮기지 않는다."""
    out = {}
    for k, v in os.environ.items():
        if (k.startswith("CHANGEBOARD_") and v and not _SECRET.search(k[len("CHANGEBOARD_"):])
                and k != "CHANGEBOARD_NO_KICK"):
            out[k] = v
    out["CHANGEBOARD_LABEL"] = label()
    return out


def job_env(via):
    env = board_env()
    if via == "schtasks":                    # PATH · HOME 은 Windows 사용자 환경 그대로
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        return env
    env.update({
        "PATH": job_path(via),
        "HOME": config.HOME,
        "LANG": "ko_KR.UTF-8" if via == "launchd" else "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
    })
    if via != "launchd":
        env["PYTHONUTF8"] = "1"
    return env


# ---- macOS launchd ----------------------------------------------------------------------------------------

def plist_path(lab=None):
    return os.path.expanduser("~/Library/LaunchAgents/%s.plist" % (lab or label()))


def plist_dict():
    return {
        "Label": label(),
        "ProgramArguments": [python_exe("launchd"), "-W", "ignore", COLLECT],
        "StartInterval": INTERVAL,
        "RunAtLoad": True,
        # Background · LowPriorityIO 로 두면 GitHub 을 읽는 회차가 4초 → 18초로 늘어 Standard + nice 5 로 둔다
        "ProcessType": "Standard",
        "Nice": 5,
        "WorkingDirectory": COLLECTOR_DIR,
        "StandardOutPath": config.LAUNCHD_OUT,
        "StandardErrorPath": config.LAUNCHD_OUT,
        "EnvironmentVariables": job_env("launchd"),
    }


def _domain():
    return "gui/%d" % os.getuid()


def _launchd_install(dry):
    data = plistlib.dumps(plist_dict())
    if dry:
        print("# %s" % plist_path())
        print(data.decode("utf-8"))
        return 0
    p = plist_path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if os.path.exists(p):
        _run(["launchctl", "bootout", "%s/%s" % (_domain(), label())])
    with open(p, "wb") as f:
        f.write(data)
    rc, _, err = _run(["launchctl", "bootstrap", _domain(), p])
    if rc != 0:
        print("올리기 실패: %s" % err.strip())
        return 1
    print("올림: %s → %s (1분마다 · launchd · 상태 %s)" % (label(), COLLECT, config.STATE_DIR))
    return 0


def _launchd_uninstall():
    rc, _, _ = _run(["launchctl", "bootout", "%s/%s" % (_domain(), label())])
    if os.path.exists(plist_path()):
        os.remove(plist_path())
    print("내림: %s%s" % (label(), "" if rc == 0 else " (올라 있지 않았음)"))
    return 0


def _launchd_describe():
    p = plist_path()
    d = {"via": "launchd", "where": p, "installed": os.path.exists(p), "active": False, "target": "", "lines": []}
    if d["installed"]:
        try:
            with open(p, "rb") as f:
                d["target"] = " ".join(plistlib.load(f).get("ProgramArguments") or [])
        except Exception:  # noqa: BLE001
            pass
    rc, out, _ = _run(["launchctl", "print", "%s/%s" % (_domain(), label())])
    if rc == 0:
        d["active"] = True
        keep = ("state =", "runs =", "last exit code", "run interval", "program =")
        d["lines"] = [s.strip() for s in out.splitlines() if any(s.strip().startswith(k) for k in keep)]
    return d


# ---- Linux systemd 사용자 타이머 ------------------------------------------------------------------------------

def unit_dir():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "systemd", "user")


def unit_path(lab=None, kind="service"):
    return os.path.join(unit_dir(), "%s.%s" % (lab or label(), kind))


def _sd_quote(s, exec_line=False):
    """systemd 유닛 값 — 큰따옴표로 싸고, 지정자(%)와 ExecStart 의 $ 를 그대로 두게."""
    s = str(s).replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%")
    if exec_line:
        s = s.replace("$", "$$")
    return '"%s"' % s


def systemd_units():
    """→ (service 글, timer 글)."""
    env = job_env("systemd")
    lines = ["[Unit]",
             "Description=소프트웨어 공장 수집기 %s (1분마다)" % label(),
             "",
             "[Service]",
             "Type=oneshot",
             "KillMode=process",          # 회차가 띄워 둔 가치 채점기가 회차와 함께 죽지 않게
             "WorkingDirectory=%s" % COLLECTOR_DIR.replace("%", "%%"),
             "ExecStart=%s" % " ".join(_sd_quote(a, True) for a in (python_exe("systemd"), "-W", "ignore", COLLECT)),
             "Nice=5"]
    lines += ["Environment=%s" % _sd_quote("%s=%s" % kv) for kv in sorted(env.items())]
    lines += ["StandardOutput=append:%s" % config.LAUNCHD_OUT.replace("%", "%%"),
              "StandardError=append:%s" % config.LAUNCHD_OUT.replace("%", "%%"), ""]
    timer = ["[Unit]",
             "Description=소프트웨어 공장 수집기 %s 타이머" % label(),
             "",
             "[Timer]",
             "OnActiveSec=5s",
             "OnUnitActiveSec=%ds" % INTERVAL,
             "AccuracySec=1s",
             "Unit=%s.service" % label(),
             "",
             "[Install]",
             "WantedBy=timers.target", ""]
    return "\n".join(lines), "\n".join(timer)


def _systemctl(*args):
    return _run(["systemctl", "--user"] + list(args))


def _systemd_install(dry):
    svc, tmr = systemd_units()
    if dry:
        print("# %s\n%s\n# %s\n%s" % (unit_path(kind="service"), svc, unit_path(kind="timer"), tmr))
        return 0
    if not systemd_user_ok():
        print("올리기 실패: 사용자 systemd 가 돌지 않음(systemctl --user) — --via cron 이나 `schedule.py loop` 를 쓴다")
        return 1
    os.makedirs(unit_dir(), exist_ok=True)
    for kind, text in (("service", svc), ("timer", tmr)):
        with open(unit_path(kind=kind), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    _systemctl("daemon-reload")
    rc, _, err = _systemctl("enable", "--now", label() + ".timer")
    if rc != 0:
        print("올리기 실패: %s" % err.strip())
        return 1
    _systemctl("restart", label() + ".timer")     # 다시 install 하면 바뀐 유닛으로
    print("올림: %s → %s (1분마다 · systemd 사용자 타이머 · 상태 %s)" % (label(), COLLECT, config.STATE_DIR))
    print("  로그아웃한 뒤에도 돌게 하려면(선택): loginctl enable-linger %s" % (os.environ.get("USER") or "$USER"))
    return 0


def _systemd_uninstall():
    rc = 1
    if shutil.which("systemctl"):
        rc, _, _ = _systemctl("disable", "--now", label() + ".timer")
        _systemctl("stop", label() + ".service")
    had = False
    for kind in ("timer", "service"):
        if os.path.exists(unit_path(kind=kind)):
            os.remove(unit_path(kind=kind))
            had = True
    if had and shutil.which("systemctl"):
        _systemctl("daemon-reload")
    print("내림: %s%s" % (label(), "" if rc == 0 or had else " (올라 있지 않았음)"))
    return 0


def _systemd_describe():
    p = unit_path(kind="service")
    d = {"via": "systemd", "where": unit_path(kind="timer"), "installed": os.path.exists(p), "active": False, "target": "",
         "lines": []}
    if d["installed"]:
        try:
            with open(p, encoding="utf-8") as f:
                d["target"] = f.read()
        except OSError:
            pass
    if shutil.which("systemctl"):
        rc, out, _ = _systemctl("is-active", label() + ".timer")
        d["active"] = rc == 0 and out.strip() == "active"
        rc, out, _ = _systemctl("show", label() + ".service", "-p", "Result", "-p", "ExecMainStatus",
                                "-p", "ExecMainExitTimestamp")
        if rc == 0:
            d["lines"] = [s.strip() for s in out.splitlines() if s.strip() and not s.strip().endswith("=")]
    return d


# ---- Linux crontab(사용자 systemd 가 없을 때) ----------------------------------------------------------------

def cron_line():
    env = job_env("cron")
    assigns = " ".join("%s=%s" % (k, shlex.quote(v)) for k, v in sorted(env.items()))
    cmd = "cd %s && %s nice -n 5 %s -W ignore %s >> %s 2>&1" % (
        shlex.quote(COLLECTOR_DIR), assigns, shlex.quote(python_exe("cron")), shlex.quote(COLLECT),
        shlex.quote(config.LAUNCHD_OUT))
    return "* * * * * %s %s%s" % (cmd.replace("%", "\\%"), _CRON_TAG, label())


def _crontab_lines():
    rc, out, _ = _run(["crontab", "-l"])
    if rc != 0:                          # 1 = 아직 crontab 이 없음 · 그 밖(127 등)은 읽지 못함 — 오류 글은 보지 않는다
        return [] if rc == 1 else None
    return out.splitlines()


def _mine(line):
    return line.rstrip().endswith(_CRON_TAG + label())


def _crontab_write(lines):
    text = "\n".join(lines).strip("\n")
    return _run(["crontab", "-"], input=(text + "\n") if text else "")


def _cron_daemon():
    """cron 데몬이 도는지(/proc 의 프로세스 이름) — 알 수 없으면 None."""
    if not os.path.isdir("/proc"):
        return None
    for pid in os.listdir("/proc"):
        if pid.isdigit():
            try:
                with open("/proc/%s/comm" % pid) as f:
                    if f.read().strip() in ("cron", "crond", "busybox-crond"):
                        return True
            except OSError:
                continue
    return False


def _cron_install(dry):
    line = cron_line()
    if dry:
        print("# crontab -e 에 넣을 줄\n%s" % line)
        return 0
    if not shutil.which("crontab"):
        print("올리기 실패: crontab 이 없음 — cron 을 설치하거나(apt install cron) `schedule.py loop` 를 쓴다")
        return 1
    lines = _crontab_lines()
    if lines is None:
        print("올리기 실패: crontab -l 을 읽지 못함")
        return 1
    rc, _, err = _crontab_write([x for x in lines if not _mine(x)] + [line])
    if rc != 0:
        print("올리기 실패: %s" % err.strip())
        return 1
    print("올림: %s → %s (1분마다 · crontab · 상태 %s)" % (label(), COLLECT, config.STATE_DIR))
    if _cron_daemon() is False:
        print("  ! cron 데몬이 돌지 않음 — sudo service cron start (WSL 은 창을 열 때마다, 또는 /etc/wsl.conf 에 systemd=true)")
    return 0


def _cron_uninstall():
    lines = _crontab_lines() if shutil.which("crontab") else []
    had = any(_mine(x) for x in (lines or []))
    if had:
        _crontab_write([x for x in lines if not _mine(x)])
    print("내림: %s%s" % (label(), "" if had else " (올라 있지 않았음)"))
    return 0


def _cron_describe():
    mine = [x for x in (_crontab_lines() or []) if _mine(x)] if shutil.which("crontab") else []
    daemon = _cron_daemon()
    d = {"via": "cron", "where": _CRON_TAG + label(), "installed": bool(mine), "active": bool(mine) and daemon is not False,
         "target": mine[0] if mine else "", "lines": []}
    if mine and daemon is False:
        d["lines"].append("cron 데몬이 돌지 않음 — sudo service cron start")
    return d


# ---- Windows 작업 스케줄러 ------------------------------------------------------------------------------------

def task_name(lab=None):
    return re.sub(r'[\\/:*?"<>|]+', "-", lab or label())


def env_file():
    return os.path.join(config.STATE_DIR, "schedule-env.json")


def task_args():
    return '-X utf8 -W ignore "%s" run --env "%s"' % (SCHEDULE, env_file())


def task_xml():
    return """<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>%(desc)s</Description>
  </RegistrationInfo>
  <Triggers>
    <TimeTrigger>
      <Repetition>
        <Interval>PT1M</Interval>
        <StopAtDurationEnd>false</StopAtDurationEnd>
      </Repetition>
      <StartBoundary>2020-01-01T00:00:00</StartBoundary>
      <Enabled>true</Enabled>
    </TimeTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <IdleSettings>
      <StopOnIdleEnd>false</StopOnIdleEnd>
      <RestartOnIdle>false</RestartOnIdle>
    </IdleSettings>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>false</Hidden>
    <RunOnlyIfIdle>false</RunOnlyIfIdle>
    <WakeToRun>false</WakeToRun>
    <ExecutionTimeLimit>PT1H</ExecutionTimeLimit>
    <Priority>7</Priority>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>%(cmd)s</Command>
      <Arguments>%(args)s</Arguments>
      <WorkingDirectory>%(cwd)s</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
""" % {"desc": _xml("소프트웨어 공장 수집기 %s — 1분마다 %s" % (label(), COLLECT)), "cmd": _xml(python_exe("schtasks")),
       "args": _xml(task_args()), "cwd": _xml(COLLECTOR_DIR)}


def _schtasks_install(dry):
    xml = task_xml()
    if dry:
        print("# schtasks /Create /TN %s /XML <파일> /F\n%s" % (task_name(), xml))
        return 0
    config.ensure_dirs()
    with open(env_file(), "w", encoding="utf-8") as f:
        json.dump(job_env("schtasks"), f, ensure_ascii=False, indent=1)
    fd, tmp = tempfile.mkstemp(prefix="changeboard-task-", suffix=".xml", dir=config.STATE_DIR)
    os.close(fd)
    try:
        with open(tmp, "w", encoding="utf-16") as f:
            f.write(xml)
        rc, out, err = _run(["schtasks", "/Create", "/TN", task_name(), "/XML", tmp, "/F"])
    finally:
        os.remove(tmp)
    if rc != 0:
        print("올리기 실패: %s" % (err or out).strip())
        return 1
    print("올림: %s → %s (1분마다 · 작업 스케줄러 · 상태 %s)" % (task_name(), COLLECT, config.STATE_DIR))
    return 0


def _schtasks_uninstall():
    rc, _, _ = _run(["schtasks", "/Delete", "/TN", task_name(), "/F"])
    try:
        os.remove(env_file())
    except OSError:
        pass
    print("내림: %s%s" % (task_name(), "" if rc == 0 else " (올라 있지 않았음)"))
    return 0


def _schtasks_describe():
    d = {"via": "schtasks", "where": task_name(), "installed": False, "active": False, "target": "", "lines": []}
    rc, out = _run_text(["schtasks", "/Query", "/TN", task_name(), "/XML"])
    if rc != 0:
        return d
    d["installed"] = True
    d["target"] = out
    d["active"] = "<Enabled>false</Enabled>" not in out.split("<Settings>")[-1].split("</Settings>")[0]
    rc, out, _ = _run(["schtasks", "/Query", "/TN", task_name(), "/V", "/FO", "CSV", "/NH"])
    rows = [r for r in csv.reader(io.StringIO(out)) if len(r) > 8] if rc == 0 else []
    if rows:      # 칸 차례는 언어와 상관없이 같다: 다음 실행 · 상태 · 로그온 · 마지막 실행 · 마지막 결과
        r = rows[0]
        d["lines"] = ["다음 실행 %s" % r[2], "상태 %s" % r[3], "마지막 실행 %s" % r[5], "마지막 결과 %s" % r[6]]
    return d


# ---- 공통 ----------------------------------------------------------------------------------------------------

def installed_via(lab=None):
    """이 라벨이 어떤 방법으로 올라 있을 법한지(깨우기용 — 명령을 부르지 않고 파일만 본다)."""
    if sys.platform == "darwin":
        return "launchd"
    if WINDOWS:
        return "schtasks"
    if os.path.exists(unit_path(lab, "service")):
        return "systemd"
    return None


def kick_cmd(lab=None, via=None):
    """지금 한 번 돌게 깨우는 명령(도는 회차가 있으면 그대로 둠) — 깨울 수 없는 방법(cron · 없음)이면 None."""
    lab = lab or label()
    via = via or installed_via(lab)
    if via == "launchd":
        return ["launchctl", "kickstart", "gui/%d/%s" % (os.getuid(), lab)]
    if via == "systemd":
        return ["systemctl", "--user", "start", "--no-block", lab + ".service"]
    if via == "schtasks":
        return ["schtasks", "/Run", "/TN", task_name(lab)]
    return None


def describe(via=None):
    """→ {"via", "where", "installed", "active", "target"(작업이 부르는 명령 글 — 다른 작업 공간을 부르는지 견줌), "lines"}.
    via 가 없으면 이 컴퓨터의 기본 방법(choose), 그것도 없으면 via None · installed False."""
    try:
        via = choose(via)
    except ValueError:
        via = None
    if via is None:
        return {"via": None, "where": "", "installed": False, "active": False, "target": "", "lines": []}
    if via == "systemd" and not os.path.exists(unit_path(kind="service")) and shutil.which("crontab"):
        cd = _cron_describe()                 # 사용자 systemd 가 있어도 cron 으로 올렸을 수 있다
        if cd["installed"]:
            return cd
    return {"launchd": _launchd_describe, "systemd": _systemd_describe, "cron": _cron_describe,
            "schtasks": _schtasks_describe}[via]()


def install(via=None, dry=False):
    via = choose(via)
    if via is None:
        print("이 컴퓨터에서 쓸 주기 실행이 없음(launchd · 사용자 systemd · crontab · 작업 스케줄러 모두 없음).\n"
              "  · 이 창이 열려 있는 동안만: %s %s loop\n  · 또는 cron 설치(예: sudo apt install cron) 뒤 다시 install" % (
                  py_cmd(), SCHEDULE))
        return 1
    if not dry:
        config.ensure_dirs()
    return {"launchd": _launchd_install, "systemd": _systemd_install, "cron": _cron_install,
            "schtasks": _schtasks_install}[via](dry)


def uninstall(via=None):
    via = choose(via)
    if via is None:
        print("내림: %s (주기 실행이 없는 컴퓨터)" % label())
        return 0
    if via == "systemd" and not os.path.exists(unit_path(kind="service")) and shutil.which("crontab"):
        _cron_uninstall()                     # cron 으로 올렸던 것도 함께 내린다
    return {"launchd": _launchd_uninstall, "systemd": _systemd_uninstall, "cron": _cron_uninstall,
            "schtasks": _schtasks_uninstall}[via]()


def status(via=None):
    from .privacy import redact
    d = describe(via)
    name = task_name() if d["via"] == "schtasks" else label()
    kind = {"launchd": "plist", "systemd": "systemd 타이머", "cron": "crontab", "schtasks": "작업 스케줄러"}.get(d["via"], "주기 실행")
    if not d["installed"]:
        print("%s: 올라 있지 않음 (%s %s)" % (name, kind, ("없음" if d["via"] else "— 이 컴퓨터에 주기 실행 방법이 없음")))
    else:
        for s in d["lines"]:
            print("  " + s)
        if d["via"] == "launchd" and not d["active"]:
            print("%s: 올라 있지 않음 (plist 있음)" % name)
        else:
            print("%s: %s · %s %s" % (name, "올라 있음" if d["active"] else "등록됐지만 돌지 않음", kind, d["where"]))
    try:
        with open(config.SNAPSHOT_FILE, encoding="utf-8") as f:
            snap = json.load(f)
        age = time.time() - os.path.getmtime(config.SNAPSHOT_FILE)
        print("스냅숏: %d건 · %s · %d초 전" % (len(snap.get("changes", [])), snap.get("generatedAt"), age))
    except (OSError, ValueError):
        print("스냅숏: 없음")
    try:
        with open(config.SHEET_FILE, encoding="utf-8") as f:
            print("시트: 연결됨(주소 숨김)" if json.load(f).get("url") else "시트: 아직 없음")
    except (OSError, ValueError):
        print("시트: 아직 없음")
    try:
        with open(config.LOG_FILE, encoding="utf-8", errors="replace") as f:
            tail = f.readlines()[-3:]
        print("로그 끝:\n" + redact("".join("  " + x for x in tail).rstrip()))
    except OSError:
        pass
    return 0


def _no_console_windows():
    """Windows: 창 없는 pythonw 아래에서 git · gh 같은 콘솔 프로그램이 1분마다 검은 창을 띄우지 않게."""
    flag = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    orig = subprocess.Popen.__init__

    def init(self, *a, **kw):
        kw["creationflags"] = kw.get("creationflags", 0) | flag
        orig(self, *a, **kw)
    subprocess.Popen.__init__ = init


def run_job():
    """한 회차 — 작업 스케줄러(pythonw)가 부른다. 출력은 상태 폴더 launchd.out 에 덧붙인다. → 종료 코드."""
    import runpy
    config.ensure_dirs()
    out = open(config.LAUNCHD_OUT, "a", encoding="utf-8", errors="replace", buffering=1)
    saved = sys.stdout, sys.stderr, sys.argv, os.getcwd()
    sys.stdout = sys.stderr = out
    if WINDOWS:
        _no_console_windows()
    os.chdir(COLLECTOR_DIR)
    sys.argv = [COLLECT]
    try:
        runpy.run_path(COLLECT, run_name="__main__")
        return 0
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    finally:
        out.flush()
        sys.stdout, sys.stderr, sys.argv = saved[0], saved[1], saved[2]
        os.chdir(saved[3])
        out.close()


def loop():
    """이 창이 열려 있는 동안 1분마다 한 회차(주기 실행이 없는 곳 · 컨테이너). Ctrl+C 로 멈춘다."""
    env = dict(os.environ, **{k: v for k, v in job_env("loop").items() if k not in ("PATH", "HOME")})
    print("1분마다 수집기를 돌린다(%s) — Ctrl+C 로 멈춤" % COLLECT, flush=True)
    try:
        while True:
            t0 = time.time()
            rc = subprocess.call([sys.executable, "-W", "ignore", COLLECT], cwd=COLLECTOR_DIR, env=env)
            print("%s 회차 끝(종료 코드 %d · %.1f초)" % (time.strftime("%H:%M:%S"), rc, time.time() - t0), flush=True)
            time.sleep(max(1.0, INTERVAL - (time.time() - t0)))
    except KeyboardInterrupt:
        return 0


USAGE = __doc__


def main(argv):
    args = list(argv[1:])
    cmd = args.pop(0) if args else "status"
    via, dry = None, False
    while args:
        a = args.pop(0)
        if a == "--via" and args:
            via = args.pop(0)
        elif a == "--print":
            dry = True
        elif a == "--env" and args:
            args.pop(0)                       # 진입 파일(schedule.py)이 config 보다 먼저 읽었다
        else:
            print(USAGE)
            return 2
    try:
        if cmd == "install":
            return install(via, dry)
        if cmd == "uninstall":
            return uninstall(via)
        if cmd == "status":
            return status(via)
        if cmd == "run":
            return run_job()
        if cmd == "loop":
            return loop()
    except ValueError as e:
        print(e)
        return 2
    print(USAGE)
    return 2
