"""(v1.30) 헤드리스 Claude 에게 판정을 묻는 공통 자리 — 같은 이슈 판정(tools/same-issue.py) · 영향 판정(tools/impact.py) · 구현 전 확인(tools/preflight.py)이 함께 쓴다.

도구 없이(`--tools ""`) 묻고(구현 전 확인만 저장소를 읽는 도구를 준다) JSON 하나를 받는다. 비밀값이 든 환경 변수는 넘기지 않고, 물은 글과 답은 회차 폴더에 남긴다.
Asker(앞말, 폴더): 환경 변수 `<앞말>_CLAUDE`(시험용 가짜 명령 — 셸 낱말로 나눔) · `<앞말>_MODEL`(기본 opus) · `<앞말>_TIMEOUT`(초) ·
`<앞말>_NOW`(초) · `<앞말>_RUNS_DIR`(회차 폴더 자리 — 기본 ~/.cache/change-board/<폴더>, 상태 폴더가 ~/.claude 밖이면 그 안).
"""
import datetime as dt
import json
import os
import re
import shlex
import shutil
import subprocess
import time

from . import config, issues
from .core import KST


def clean_env():
    """헤드리스 Claude 에 넘기는 환경 — 몇 개만(토큰 · 키가 든 변수는 넘기지 않는다)."""
    keep = ("HOME", "USER", "LOGNAME", "LANG", "LC_ALL", "LC_CTYPE", "TMPDIR", "SHELL",
            # Windows 에서 헤드리스 Claude 가 돌려면 있어야 하는 자리(맥 · 리눅스에는 없음)
            "SYSTEMROOT", "WINDIR", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "COMSPEC", "PATHEXT", "USERNAME", "PYTHONUTF8")
    env = {k: os.environ[k] for k in keep if os.environ.get(k)}
    if not env.get("USER") and os.name != "nt":
        import getpass
        env["USER"] = env["LOGNAME"] = getpass.getuser()
    env.setdefault("HOME", os.path.expanduser("~"))
    extra = [] if os.name == "nt" else ["/opt/homebrew/bin", "/usr/local/bin", os.path.expanduser("~/.local/bin"), "/usr/bin", "/bin", "/usr/sbin", "/sbin"]
    env["PATH"] = os.pathsep.join(dict.fromkeys([p for p in (os.environ.get("PATH") or "").split(os.pathsep) if p] + extra))
    env.setdefault("LANG", "en_US.UTF-8")
    env["TERM"] = "dumb"
    return env


def split_cmd(v):
    """명령 글 → 낱말들. Windows 는 역슬래시가 경로라 그대로 두고 둘러싼 따옴표만 벗긴다."""
    if os.name != "nt":
        return shlex.split(v)
    return [x[1:-1] if len(x) > 1 and x[0] == x[-1] and x[0] in "'\"" else x for x in shlex.split(v, posix=False)]


class Asker:
    def __init__(self, prefix, folder, model="opus", extra=()):
        self.prefix, self.folder, self.extra = prefix, folder, list(extra)
        self.model = self.env("MODEL") or model

    def env(self, name):
        return os.environ.get("%s_%s" % (self.prefix, name))

    def now(self):
        v = self.env("NOW")
        return float(v) if v else time.time()

    def runs_root(self):
        """회차 폴더 자리 — 상태 폴더가 ~/.claude 아래면 ~/.cache 아래(조사 에이전트와 같은 까닭: ~/.claude 는 보호됨)."""
        if self.env("RUNS_DIR"):
            return self.env("RUNS_DIR")
        claude_dir = os.path.realpath(os.path.join(config.HOME, ".claude"))
        st = os.path.realpath(config.STATE_DIR)
        if st == claude_dir or st.startswith(claude_dir + os.sep):
            return os.path.join(config.HOME, ".cache", "change-board", self.folder)
        return os.path.join(config.STATE_DIR, self.folder)

    def run_dir(self, mode, t):
        d = os.path.join(self.runs_root(), "%s-%s" % (dt.datetime.fromtimestamp(t, KST).strftime("%Y%m%d-%H%M%S"), mode))
        os.makedirs(d, mode=0o700, exist_ok=True)
        return d

    def ask(self, prompt, cwd, timeout, tools=()):
        """한 번 묻기 → (ok, 답 글, 메타 — took · code · model · total_cost_usd … · 실패면 error). tools = 쓸 수 있는 도구(기본 없음 — 읽기 도구만 준다)."""
        timeout = int(self.env("TIMEOUT") or timeout)
        v = self.env("CLAUDE")
        base = split_cmd(v) if v else [shutil.which("claude") or "claude"]
        args = base + ["-p", "--model", self.model, "--restricted", "--tools", ",".join(tools), "--permission-mode", "dontAsk", "--strict-mcp-config",
                       "--no-session-persistence", "--output-format", "json"] + self.extra + (["--allowedTools"] + list(tools) if tools else [])
        t0 = time.time()
        try:
            r = subprocess.run(args, input=prompt, cwd=cwd, env=clean_env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8",
                               errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            return False, "", {"error": "시간 초과(%d초)" % timeout, "took": timeout, "late": True}   # late: 돈은 들었는데 얼마인지 모름
        except OSError as e:
            return False, "", {"error": "실행하지 못함(%s)" % type(e).__name__}
        meta = {"took": round(time.time() - t0, 1), "code": r.returncode, "model": self.model}
        out = (r.stdout or "").strip()
        try:
            j = json.loads(out.splitlines()[-1]) if out else {}
        except ValueError:
            j = {}
        if isinstance(j, dict) and j:
            meta.update({k: j.get(k) for k in ("total_cost_usd", "num_turns", "is_error", "subtype") if k in j})
            text = str(j.get("result") or "")
            ok = r.returncode == 0 and not j.get("is_error")
        else:
            text, ok = out, r.returncode == 0
        if not ok:
            meta["error"] = issues.one_line(text or r.stderr or "종료 코드 %s" % r.returncode, 300)
        return ok, text, meta


def json_from(text):
    """답 글에서 JSON 하나(```json 덩이 또는 처음 { ~ 마지막 })."""
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text or "", re.S)
    blob = m.group(1) if m else None
    if blob is None and text and "{" in text:
        blob = text[text.index("{"):text.rindex("}") + 1]
    try:
        v = json.loads(blob) if blob else None
    except ValueError:
        return None
    return v if isinstance(v, dict) else None


def save(rd, name, obj):
    with open(os.path.join(rd, name), "w", encoding="utf-8") as f:
        if isinstance(obj, str):
            f.write(obj)
        else:
            json.dump(obj, f, ensure_ascii=False, indent=1)


def prune(root, now, mode, keep_sec=30 * 86400):
    """오래된(기본 30일) 회차 폴더(물은 글 · 답)를 지운다 — run_dir 이 이 mode 로 만든 이름만."""
    pat = re.compile(r"\d{8}-\d{6}-%s" % mode)
    for n in os.listdir(root):
        d = os.path.join(root, n)
        if pat.fullmatch(n) and not os.path.islink(d) and now - os.path.getmtime(d) > keep_sec:
            shutil.rmtree(d, ignore_errors=True)
