#!/usr/bin/env python3
"""(change 보드 v1.14) 조사 에이전트 한 회차 — 시장 · UI/UX · 재작업 많은 기능의 타사 해법 · 기술 동향을 찾아 「조사」 큐에 쌓는다.

  run.py tick                       launchd(<수집기 라벨>.scout)가 매시 정각에 부름 — 한국 시각 05시대 첫 회차면 하루 조사,
                                    그리고 「추가 조사 중」 항목(대시보드 추가 조사 · 조사 요청)의 블로그식 보고.
                                    (2026-12-20) 밀린 조사(「조사」 칸의 열린 것 — 아키텍처 빼고)가 설정 daily.backlogMax(기본 15) 이상이면
                                    하루 조사는 주 1회(daily.weeklyDay — 기본 월요일)로 줄고, 건너뛴 날은 로그에 한 줄. 기준 아래로 줄면 다시 매일
  run.py daily [--focus rework|uiux|market|tech] [--max 5] [--no-gemini] [--no-queue] [--out <파일>]
                                    하루 조사 한 번(--no-queue 면 큐 · 장부에 넣지 않고 후보 JSON 만 — 시험용)
  run.py deepen [--id R-MMDD-NN] [--limit 2] [--no-gemini]
                                    「추가 조사 중」 항목의 보고
  run.py --now --input <파일 | URL> [--note "<사람 말>"] [--no-gemini]
                                    곧장 조사 — 음성 · 영상은 받아쓰고(transcribe.py), 문서 · 웹 페이지는 읽어 항목 하나(갈래 「요청」)를
                                    만들고 같은 회차에 블로그식 보고까지(「보고 있음」)
  run.py arch [--repo notes] [--weekly] [--since-days N] [--dry] [--out <파일>]
                                    (v1.16) 아키텍처 점검 한 번 — 하루(지난 점검 커밋 뒤 기본 가지의 diff) 또는 주간(저장소 전체 · 보고서).
                                    --dry 는 큐 · 장부 · 로그에 쓰지 않고 결과 표만(가져오기도 하지 않음). tick 은 05시대 회차에서 저장소마다
                                    하루 점검(그날 한 번)과 주간 점검(정한 요일 — 기본 월요일 — 또는 그 뒤 첫 회차, 주에 한 번)을 돈다
  run.py status                     항목 수 · 하루 조사 빈도(매일 · 주 1회 — 밀린 조사 수 · 다음 회차) · 마지막 회차 · 오늘 Gemini 사용
  run.py plist                      launchd plist 를 화면에(설치는 install.sh)

헤드리스 Claude: `claude -p --model sonnet --restricted --tools WebSearch,WebFetch,Read,Write` — 파일 도구는 이 회차 폴더
(~/.cache/change-board/scout-runs/<시각>-<종류>/ — ~/.claude 아래는 Claude Code 가 보호해 Write 가 거절됨) 안만, MCP · 훅 · 사용자 설정 없이(--strict-mcp-config · --restricted), 셸 · git · 다른
저장소 쓰기 없음. 환경 변수는 PATH · HOME 같은 몇 개만 넘긴다(비밀값이 든 변수 · 파일을 넘기지 않음).
Gemini Deep Research(하루 1건): (v1.15) 「해결되지 않은 난제」(같은 이슈 묶음 — 수집기 issues.py)가 있으면 그날은 난제가 먼저다
(같은 묶음은 새 재작업이 오지 않으면 다시 하지 않음 — scout.json `issues` 장부). 없으면 하루 조사의 갈래가 「재작업 해법」인 날 ·
추가 조사 항목이 재작업 해법일 때만. gemini_research.py(9400 Chrome 에 내 탭 하나 — 업로드 잠금을 잡고, 로그인 화면이면 아무것도
누르지 않고 실패로 남김). 난제 조사는 항목 하나(갈래 재작업 해법 · `issue` = 묶음의 뿌리 key)로 남는다.
「같은 것인지」는 모델이 장부를 보고 판단한다 — 여기서는 주소 · 저장소 · 요약 지문이 글자 그대로 같은지만 본다.
한국어 보고는 codex astra 로 다듬는다(실패하면 원문 그대로).

(v1.16) 아키텍처 점검: 규칙 파일 `scout/arch-rules/<약칭>.md`(사람이 고침)이 있는 등록 저장소마다. 기본 가지의 코드 파일만 회차 폴더
`repo/` 에 꺼내(git cat-file — 그 저장소의 작업 트리 · 가지 · 인덱스는 건드리지 않음) 헤드리스 Claude(기본 opus · `--tools Read,Grep,Glob` ·
쓰기 없음)가 규칙 대비로 읽고, 결과는 마지막 답의 JSON. 위반은 「조사」 큐 갈래 arch · 지문 장부 scout.json `arch`(collector/changeboard/archcheck.py).
새 「높음」은 inbox 에 `arch-warn` 한 줄(오케스트레이터 watch 에 보임). 주간 보고서는 설정 reportsDir(기본 <상태 폴더>/arch-weekly/).

시험용 환경 변수(진짜 대신 끼움): SCOUT_CLAUDE_CMD · SCOUT_GEMINI_CMD · SCOUT_CODEX_CMD · SCOUT_TRANSCRIBE_CMD(명령 — 셸 낱말로 나눔) ·
SCOUT_SPECS(capability 폴더) · SCOUT_PRODUCTS(제품 소개 글) · SCOUT_NOW(지금 시각 — 초) · SCOUT_DAILY_HOUR · SCOUT_POLISH=0 · CHANGEBOARD_STATE_DIR ·
CHANGEBOARD_NO_KICK=1 · (v1.16) SCOUT_DAILY=0(tick 에서 하루 조사를 끔) · SCOUT_ARCH=0(tick 에서 아키텍처 점검을 끔) · SCOUT_ARCH_RULES(규칙 폴더) · SCOUT_ARCH_REPORTS ·
SCOUT_ARCH_WEEKDAY · SCOUT_ARCH_FETCH=0 · SCOUT_ARCH_MODEL · SCOUT_ARCH_REPOS · CHANGEBOARD_REPOS. 종료 코드: 0 됨(건너뜀 포함) · 1 실패 · 2 인자 · 3 앞 회차가 도는 중.
"""
import argparse
import datetime as dt
import json
import mimetypes
import os
import plistlib
import re
import shlex
import shutil
import subprocess
import sys
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(BOARD, "collector"))
from changeboard import archcheck, config, filelock, gitlocal, issues, queues, scout, textutil  # noqa: E402
from changeboard.core import iso, to_epoch  # noqa: E402
from changeboard.sheet import load_json  # noqa: E402

KST = dt.timezone(dt.timedelta(hours=9))
MODEL = os.environ.get("SCOUT_MODEL") or "sonnet"
DAILY_HOUR = int(os.environ.get("SCOUT_DAILY_HOUR") or 5)
MAX_ITEMS = 5
GEMINI_PER_DAY = 1
CLAUDE_TIMEOUT = 1800
GEMINI_TIMEOUT = 1800
GEMINI_LOCK_WAIT = 1200
CODEX_TIMEOUT = 900
DEEPEN_LIMIT = 2
INPUT_MAX = 40000
HARD_Q_MAX = 6000            # (v1.15) 난제 질문 글 상한
LEDGER_IN_PROMPT = 250
FOCI = (("rework", "재작업 해법"), ("uiux", "UI/UX"), ("market", "신제품 · 뉴스"), ("tech", "기술 · 오픈소스"))
FOCUS_KO = dict(FOCI)
FOCUS_BRANCHES = {"rework": ("rework",), "uiux": ("uiux",), "market": ("product", "news"), "tech": ("tech",)}
TRANSCRIBE = os.path.join(config.TOOLS_DIR, "transcribe.py")
GEMINI_SCRIPT = os.path.join(HERE, "gemini_research.py")
POLISH_MODEL = "gpt-6-astra"
AUDIO_EXT = (".m4a", ".mp3", ".wav", ".aac", ".ogg", ".oga", ".opus", ".webm", ".flac", ".mp4", ".mov", ".m4v", ".mkv", ".avi")
TEXT_EXT = (".txt", ".md", ".markdown", ".csv", ".json", ".html", ".htm", ".xml", ".log", ".yaml", ".yml")
# 우리 제품(조사 에이전트가 「어디와 닿는지」를 볼 때의 맥락) — 사람이 <설정 폴더>/products.md 에 적는다(제품마다 한 줄이면 된다).
PRODUCTS_FILE = os.environ.get("SCOUT_PRODUCTS") or os.path.join(config.CONFIG_DIR, "products.md")


def lineup():
    """products.md 의 글, 없으면 등록한 저장소 이름만."""
    try:
        with open(PRODUCTS_FILE, encoding="utf-8") as f:
            t = f.read().strip()
        if t:
            return t[:4000]
    except OSError:
        pass
    return "\n".join("- %s" % (r["repo"] or r["short"]) for r in config.load_repos()) or "- (등록한 저장소 없음)"


def spec_dirs():
    """기능 목록을 읽을 openspec/specs 폴더들 — SCOUT_SPECS(폴더 하나) 또는 등록 저장소마다. 고객 전용으로 표시한 저장소는 뺀다."""
    v = os.environ.get("SCOUT_SPECS")
    if v:
        return [os.path.expanduser(v)]
    return [os.path.join(r["paths"][0], "openspec", "specs") for r in config.load_repos() if r["paths"] and not r.get("customer_private")]


REPORT_SECTIONS = ["한 줄 요약", "무엇인가", "어떻게 동작하나", "다른 제품은 어떻게 하나", "우리 제품 라인업과의 관계",
                   "추가 개발 없이 데모로 보일 수 있는가", "개발이 필요하면 무엇을", "위험", "출처"]


# ---- 작은 도구 ---------------------------------------------------------------------------------------

def now_ts():
    v = os.environ.get("SCOUT_NOW")
    return float(v) if v else time.time()


def kst(t):
    return dt.datetime.fromtimestamp(t, KST)


def today(t):
    return kst(t).strftime("%Y-%m-%d")


def log(msg):
    """수집기 로그(collector.log)와 화면에 한 줄 — 「조사: …」."""
    line = "%s 조사: %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(line, flush=True)
    try:
        os.makedirs(os.path.dirname(config.LOG_FILE), exist_ok=True)
        with open(config.LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def clean_env():
    """헤드리스 Claude · codex · 받아쓰기에 넘기는 환경 — 몇 개만(토큰 · 키가 든 변수는 넘기지 않는다)."""
    env = {k: os.environ[k] for k in ("HOME", "USER", "LOGNAME", "LANG", "LC_ALL", "LC_CTYPE", "TMPDIR", "SHELL") if os.environ.get(k)}
    if not env.get("USER"):                    # claude 로그인(키체인)은 USER 가 있어야 읽힌다 — launchd 에 없으면 채움
        import pwd
        env["USER"] = env["LOGNAME"] = pwd.getpwuid(os.getuid()).pw_name
    env.setdefault("HOME", os.path.expanduser("~"))
    extra = ["/opt/homebrew/bin", "/usr/local/bin", os.path.expanduser("~/.local/bin"), "/usr/bin", "/bin", "/usr/sbin", "/sbin"]
    env["PATH"] = ":".join(dict.fromkeys([p for p in (os.environ.get("PATH") or "").split(":") if p] + extra))
    env.setdefault("LANG", "en_US.UTF-8")
    env["TERM"] = "dumb"
    return env


def cmd_of(var, default):
    v = os.environ.get(var)
    return shlex.split(v) if v else list(default)


def short(t, n=200):
    return scout.one_line(t, n)


def runs_root():
    """회차 폴더 자리. ~/.claude 아래는 Claude Code 가 설정 폴더로 보호해 헤드리스(dontAsk)의 Write 가 거절된다
    (12-09 R-1209-01 — 두 번 다 「권한 거부」로 report.md 를 못 씀). 그래서 상태 폴더가 ~/.claude 아래면 ~/.cache 아래에 둔다.
    SCOUT_RUNS_DIR 로 바꿀 수 있다."""
    env = os.environ.get("SCOUT_RUNS_DIR")
    if env:
        return env
    claude_dir = os.path.realpath(os.path.join(config.HOME, ".claude"))
    st = os.path.realpath(config.STATE_DIR)
    if st == claude_dir or st.startswith(claude_dir + os.sep):
        return os.path.join(config.HOME, ".cache", "change-board", "scout-runs")
    return os.path.join(config.STATE_DIR, "scout-runs")


def run_dir(mode, t):
    d = os.path.join(runs_root(), "%s-%s" % (kst(t).strftime("%Y%m%d-%H%M%S"), mode))
    os.makedirs(d, mode=0o700, exist_ok=True)
    return d


class RunLock:
    """회차 잠금(scout-run.lock) — 한 번에 한 회차. wait 초만큼 기다린다(0 이면 바로 포기)."""

    def __init__(self, wait=0):
        self.wait = wait

    def __enter__(self):
        config.ensure_dirs()
        self.f = filelock.open_lock(os.path.join(config.STATE_DIR, "scout-run.lock"))
        end = time.time() + self.wait
        while True:
            try:
                filelock.lock(self.f, blocking=False)
                return self
            except OSError:
                if time.time() >= end:
                    self.f.close()
                    raise Busy()
                time.sleep(5)

    def __exit__(self, *a):
        filelock.unlock(self.f)
        self.f.close()


class Busy(Exception):
    pass


# ---- 입력 묶음 ---------------------------------------------------------------------------------------

def capabilities():
    """우리 저장소의 openspec/specs/<이름>/spec.md 의 첫 `# ` 제목 → [(이름, 제목)]."""
    out, names = [], []
    for d in spec_dirs():
        try:
            names += [(n, os.path.join(d, n, "spec.md")) for n in sorted(os.listdir(d))]
        except OSError:
            continue
    for n, p in names:
        title = ""
        try:
            with open(p, encoding="utf-8") as f:
                for ln in f:
                    if ln.startswith("# "):
                        title = ln[2:].strip()
                        break
        except OSError:
            continue
        out.append((n, short(title, 90)))
    return out


def rework_top(n=5):
    """재작업이 많은 이슈(뿌리) 상위 n 개.
    (v1.13 뒤) 스냅숏 `stats`(수집기 people — 보드에서 빠진 것도 365일)의 재작업 회차(`rounds` — 검수 중 · Accept 뒤 · 후속 change)와 유형을 쓴다.
    (v1.15) 같은 이슈로 뒤에 온 change 는 따로 세지 않고 뿌리에 모은다 — 뿌리의 회차(후속 change 포함) + 묶음 안 change 의 회차.
    `stats` 가 없는 옛 스냅숏이면 스냅숏 + 이 맥의 받은 사건 기록(피드백 · 거절 · 다시 검수(Accept 두 번 이상) · 연구 · 병합 실패)으로 대신한다."""
    snap = load_json(config.SNAPSHOT_FILE, {}) or {}
    stats = snap.get("stats")
    if isinstance(stats, list):
        by = {e.get("key"): e for e in stats if isinstance(e, dict)}
        rows = []
        for e in stats:
            if not isinstance(e, dict) or issues.is_member(e):
                continue
            members = (e.get("issue") or {}).get("members") or []
            rounds = issues.counted(e.get("rounds"))
            for m in members:
                rounds = rounds + issues.counted((by.get(m) or {}).get("rounds"))
            if not rounds:
                continue
            kinds = {}
            for r in rounds:
                kinds[r.get("kind") or "?"] = kinds.get(r.get("kind") or "?", 0) + 1
            last = max(str(r.get("at") or "") for r in rounds)
            rows.append({"key": e.get("key") or "", "title": short(e.get("title") or e.get("key"), 100), "stage": e.get("stage") or "",
                         "type": e.get("type") or "",
                         "signals": "재작업 %d(%s)%s" % (len(rounds), " · ".join("%s %d" % kv for kv in kinds.items()),
                                                      (" · 같은 이슈로 다시 옴 %d" % len(members)) if members else ""),
                         "score": len(rounds), "last": last})
        rows.sort(key=lambda r: (r["score"], r["last"]), reverse=True)
        return rows[:n]
    ev = (load_json(config.events_file(), {}) or {}).get("processed") or {}
    cnt = {}
    for rec in ev.values():
        k, kind = rec.get("key") or "", rec.get("kind") or ""
        if "/" not in k or kind not in ("feedback", "reject", "accept", "research"):
            continue
        cnt.setdefault(k, {}).setdefault(kind, 0)
        cnt[k][kind] += 1
    rows = []
    for c in snap.get("changes") or []:
        k = c.get("key") or ""
        m = cnt.get(k, {})
        sig = {"피드백": m.get("feedback", 0), "거절": m.get("reject", 0) + len(c.get("rejections") or {}),
               "다시 검수": max(0, m.get("accept", 0) - 1), "연구": m.get("research", 0),
               "병합 실패": 1 if c.get("stage") == "병합 실패" else 0}
        if isinstance(c.get("rework"), (int, float)) and not isinstance(c.get("rework"), bool):
            sig["재작업"] = int(c["rework"])
        score = sum(sig.values())
        if score <= 0:
            continue
        rows.append({"key": k, "title": short(c.get("title") or k, 100), "stage": c.get("stage") or "", "type": c.get("type") or "",
                     "signals": " · ".join("%s %d" % (a, b) for a, b in sig.items() if b), "score": score})
    rows.sort(key=lambda r: -r["score"])
    return rows[:n]


# ---- (v1.15) 해결되지 않은 난제 --------------------------------------------------------------------------

def hard_list():
    """스냅숏 `stats` 의 난제 묶음(뿌리 항목 — 수집기 issues.issue_summary 의 hard), 묶음 재작업 많은 것부터. → (난제들, stats)."""
    snap = load_json(config.SNAPSHOT_FILE, {}) or {}
    stats = [e for e in (snap.get("stats") or []) if isinstance(e, dict)]
    return issues.hard_issues(stats), stats


def pick_hard(hard, data, t):
    """오늘 Deep Research 할 난제 — 장부(scout.json `issues`: 뿌리 → 마지막 조사 때 · 그때 묶음 재작업 · Gemini 결과)에 없거나,
    그 뒤 재작업이 늘었거나, 지난번 Gemini 가 끝나지 못했고(로그인 · 한도 · 실패) 오늘 아직 해 보지 않은 것 가운데 첫째."""
    led = data.get("issues") or {}
    for e in hard:
        L = led.get(e.get("key"))
        rw = (e.get("issue") or {}).get("rework") or 0
        if not L or rw > (L.get("rework") or 0) or (L.get("gemini") != "done" and L.get("day") != today(t)):
            return e
    return None


def hard_material(e, stats):
    """난제 묶음의 재료(틀 채우기 — 뜻을 읽지 않음): 묶음 안 change 마다 제목 · 단계 · kind · 까닭 · 요청 앞부분 · 바꾼 것 · 피드백 · 재작업 까닭."""
    by = {x.get("key"): x for x in stats}
    i = e.get("issue") or {}
    try:
        docs, _ = issues.load_docs()
    except Exception:           # 문서를 못 읽어도 제목 · 까닭만으로 묻는다
        docs = issues.Docs()
    inbox = queues_inbox()
    out = []
    for k in [e.get("key")] + list(i.get("members") or []):
        x = by.get(k) or {}
        whys = [r.get("why") for r in issues.counted(x.get("rounds")) if r.get("why")]
        out.append({"key": k, "title": short(x.get("title") or k, 120), "stage": x.get("stage") or "", "type": x.get("type") or "",
                    "kind": issues.KIND_KO.get(x.get("followsKind")) or ("뿌리" if k == e.get("key") else "후속 change"),
                    "why": x.get("followsWhy") or "", "request": docs.request(k, 300), "changes": docs.section(k, "What Changes", 300),
                    "feedback": [f for _, f in docs.feedback(k, inbox, limit=4)], "roundWhys": whys[:4],
                    "rounds": len(issues.counted(x.get("rounds")))})
    return out


def queues_inbox():
    try:
        with open(config.inbox_file(), encoding="utf-8") as f:
            return [json.loads(x) for x in f if x.strip().startswith("{")]
    except (OSError, ValueError):
        return []


def hard_question(e, mat):
    """Gemini Deep Research 질문 — 「이 문제(묶음 요약 · 되풀이된 증상 · 우리가 해 본 해법과 왜 안 됐는지)를 다른 제품 · 오픈소스 · 연구는
    어떻게 푸는가」 틀을 묶음 재료로 채운다."""
    i = e.get("issue") or {}
    root = mat[0] if mat else {"title": e.get("title"), "key": e.get("key"), "stage": e.get("stage"), "type": e.get("type")}
    lines = ["우리 제품에서 같은 이슈가 여러 번 다시 들어온 「해결되지 않은 난제」가 있습니다.",
             "", "## 묶음 요약",
             "- 처음 요청: 「%s」(%s · %s · 지금 %s)" % (root["title"], root["key"], root.get("type") or "유형 없음", root.get("stage") or "?"),
             "- 같은 이슈로 다시 온 change %d개 · 묶음 재작업 %d회 · 난제인 까닭: %s" % (len(i.get("members") or []), i.get("rework") or 0,
                                                                         " / ".join(i.get("hard") or [])),
             "", "## 되풀이된 증상(요청 글에서)"]
    for m in mat:
        lines.append("- 「%s」(%s%s): %s" % (m["title"], m["kind"], (" — " + m["why"]) if m["why"] else "", m["request"] or "(글 없음)"))
    lines += ["", "## 우리가 해 본 해법과 왜 안 됐는지"]
    for m in mat:
        lines.append("- 「%s」(지금 %s · 재작업 %d회): 바꾼 것 — %s" % (m["title"], m["stage"] or "?", m["rounds"], m["changes"] or "(기록 없음)"))
        if m["feedback"]:
            lines.append("  · 받은 피드백: " + " / ".join(m["feedback"]))
        if m["roundWhys"]:
            lines.append("  · 다시 온 까닭: " + " / ".join(m["roundWhys"]))
    lines += ["", "## 물음",
              "이 문제를 다른 제품 · 오픈소스 · 연구는 어떻게 푸는가? 제품 · 프로젝트 · 논문마다 방식 · UI 흐름 · 기술 선택 · 장단점 · 출처를 표로 정리하고, "
              "우리가 해 본 해법이 왜 되풀이됐는지 짚은 뒤, 우리에게 맞는 해법 3가지를 근거와 함께 제안해 주세요."]
    q = textutil.mask("\n".join(lines))
    return q if len(q) <= HARD_Q_MAX else q[:HARD_Q_MAX - 40] + "\n…(줄임)\n\n" + lines[-1]


def hard_prompt(e, mat, gem):
    """하루 조사 프롬프트에 덧붙이는 난제 절 — 모델은 후보와 따로 `hard` 하나를 낸다."""
    i = e.get("issue") or {}
    ms = "\n".join("- %s 「%s」(%s · 지금 %s)%s" % (m["key"], m["title"], m["kind"], m["stage"] or "?", (" — " + m["why"]) if m["why"] else "") for m in mat)
    return """

## 오늘의 난제(같은 이슈가 되풀이된 묶음 — %(key)s)
묶음 재작업 %(rw)d회 · 난제인 까닭: %(why)s
%(ms)s
- 이 묶음의 문제를 다른 제품 · 오픈소스 · 연구가 어떻게 푸는지 찾아(위 Gemini 보고가 있으면 근거로) 결과 JSON 의 `hard` 에 하나로 적는다:
  {"title": "한 줄 제목", "summary": "3~5줄 — 되풀이된 까닭 · 다른 곳의 해법 · 우리에게 맞는 것", "value": "fix|improve|feature",
   "why": "한 줄", "capabilities": ["관련 노트 앱 capability 이름"], "sources": [{"title": "…", "url": "https://…"}]}
- `hard` 는 candidates 와 따로 센다(하루 5개에 들지 않음).""" % {"key": e.get("key"), "rw": i.get("rework") or 0,
                                                            "why": " / ".join(i.get("hard") or []), "ms": ms}


def add_hard_item(data, e, hard_out, gres, t, caps, rd):
    """난제 조사 항목 하나(갈래 재작업 해법 · issue = 뿌리 key). 모델의 `hard` 가 있으면 그것으로, 없으면 묶음 틀로.
    Gemini 보고가 있으면 그 보고를 붙여 「보고 있음」. 둘 다 없으면 만들지 않는다 → (항목 또는 None, 새로 만들었는지).
    지난번에 만든 그 묶음의 항목이 아직 열려 있고 보고가 없으면(Gemini 가 못 끝나 다시 한 날) 새로 만들지 않고 그 항목에 보고 · 출처를 붙인다."""
    gtxt = gemini_text(gres or {})
    f_, _ = clean_fields(dict(hard_out, kind="rework"), caps, need_sources=False) if isinstance(hard_out, dict) else (None, None)
    if not f_ and not gtxt:
        return None, False
    i = e.get("issue") or {}
    old = data["items"].get(((data.get("issues") or {}).get(e.get("key")) or {}).get("item") or "")
    if old and old.get("status") in scout.OPEN and old.get("issue") == e.get("key") and not old.get("report"):
        urls = {scout.norm_url(s.get("url")) for s in old.get("sources") or []}
        old["sources"] = ((old.get("sources") or []) + [s for s in clean_sources((gres or {}).get("sources")) + ((f_ or {}).get("sources") or [])
                                                        if scout.norm_url(s["url"]) not in urls])[:scout.SOURCES_MAX]
        if gtxt and not old.get("report"):
            old.update(report=textutil.truncate_cell(textutil.mask(gtxt), scout.CELL_MAX), reportAt=iso(t))
            if old.get("status") == scout.ST_NEW:
                old["status"] = scout.ST_REPORT
            old["log"].append("보고 · %s · Gemini Deep Research(난제)" % scout.stamp(t))
        return old, False
    if not f_:
        f_ = {"kind": "rework", "title": short("난제 해법 — %s" % (e.get("title") or e.get("key")), scout.TITLE_MAX),
              "summary": "같은 이슈가 %d번 다시 온 묶음(%s · 묶음 재작업 %d회)의 해법을 Gemini Deep Research 로 찾았어요.\n난제인 까닭: %s" % (
                  len(i.get("members") or []), e.get("key"), i.get("rework") or 0, " / ".join(i.get("hard") or [])),
              "value": "fix", "why": "같은 이슈가 되풀이됨", "capabilities": [], "sources": [], "product": "", "repo": ""}
    gsrc = clean_sources((gres or {}).get("sources"))
    urls = {scout.norm_url(s["url"]) for s in f_["sources"]}
    f_["sources"] = (f_["sources"] + [s for s in gsrc if scout.norm_url(s["url"]) not in urls])[:scout.SOURCES_MAX]
    f_.update(run=os.path.basename(rd), focus="hard", issue=e.get("key"))
    item = scout.add_item(data, f_, t, state=scout.ST_REPORT if gtxt else scout.ST_NEW,
                          log_line="찾음 · %s · 조사 에이전트(난제 · 같은 이슈 %s)" % (scout.stamp(t), e.get("key")))
    if gtxt:
        item["report"] = textutil.truncate_cell(textutil.mask(gtxt), scout.CELL_MAX)
        item["reportAt"] = iso(t)
        item["log"].append("보고 · %s · Gemini Deep Research(난제)" % scout.stamp(t))
    return item, True


def ledger_lines(data, limit=LEDGER_IN_PROMPT, exclude=None):
    """장부 줄. exclude = 지금 조사하는 항목 번호 — 자기 자신을 「이미 본 것」으로 보여 주면 모델이 그것과 같다며 보고를
    쓰지 않는다(12-09 첫 곧장 조사 R-1209-01 이 report.md 없이 끝남)."""
    out = []
    for e in [x for x in (data.get("seen") or []) if not exclude or x.get("id") != exclude][-limit:]:
        parts = [e.get("id") or "-", scout.BRANCH_KO.get(e.get("kind"), e.get("kind") or ""), e.get("title") or ""]
        if e.get("product"):
            parts.append("제품 " + e["product"])
        if e.get("repos"):
            parts.append("저장소 " + ", ".join(e["repos"][:2]))
        if e.get("urls"):
            parts.append(e["urls"][0])
        st = {"item": "큐에 있음", "dropped": "버림", "dup": "같은 것으로 봄", "skipped": "같은 주소"}.get(e.get("state"), e.get("state") or "")
        parts.append(st + ((" — " + e["reason"]) if e.get("reason") else ""))
        out.append("- " + " · ".join(p for p in parts if p))
    return "\n".join(out) or "(아직 없음)"


def focus_of(t, forced=None):
    if forced:
        return forced
    return FOCI[kst(t).date().toordinal() % len(FOCI)][0]


# ---- 바깥 명령 ---------------------------------------------------------------------------------------

def claude(prompt, cwd, tools, timeout=CLAUDE_TIMEOUT, model=None):
    """헤드리스 Claude 한 번 → (ok, 답 글, 메타). 프롬프트는 표준 입력으로."""
    base = cmd_of("SCOUT_CLAUDE_CMD", [shutil.which("claude") or "claude"])
    # 파일 도구는 이름만 허락한다 — --restricted 가 작업 폴더(이 회차 폴더) 밖 읽기 · 쓰기를 막는다(12-09 확인: 밖에 쓰기는 거절됨).
    # 「Write(./**)」 꼴 규칙은 dontAsk 에서 쓰기를 막았다(12-09 시험 회차).
    allowed = list(tools)
    args = base + ["-p", "--model", model or MODEL, "--restricted", "--tools", ",".join(tools), "--permission-mode", "dontAsk",
                   "--strict-mcp-config", "--no-session-persistence", "--output-format", "json", "--allowedTools"] + allowed
    t0 = time.time()
    try:
        r = subprocess.run(args, input=prompt, cwd=cwd, env=clean_env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, "", {"error": "시간 초과(%d분)" % (timeout // 60)}
    except OSError as e:
        return False, "", {"error": "실행하지 못함(%s)" % type(e).__name__}
    meta = {"took": round(time.time() - t0, 1), "code": r.returncode}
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
        meta["error"] = short(text or r.stderr or "종료 코드 %s" % r.returncode, 300)
    return ok, text, meta


def json_from(text):
    """답 글에서 JSON 하나(```json 덩이 또는 처음 { ~ 마지막 })."""
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text or "", re.S)
    blob = m.group(1) if m else None
    if blob is None and text and "{" in text:
        blob = text[text.index("{"):text.rindex("}") + 1]
    try:
        return json.loads(blob) if blob else None
    except ValueError:
        return None


def read_json_file(p):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def gemini_quota_left(t):
    with scout.locked():
        g = scout.load().get("gemini") or {}
    return GEMINI_PER_DAY - (g.get("used", 0) if g.get("day") == today(t) else 0)


def gemini(question, rundir, t, why):
    """Gemini Deep Research 한 건 → {"status", "report", "sources", "account", "note"}. 하루 한도 · 잠금 · 로그인 화면은 스크립트와 여기서."""
    if gemini_quota_left(t) <= 0:
        return {"status": "skip", "note": "오늘 한도(%d건)를 씀" % GEMINI_PER_DAY}
    out = os.path.join(rundir, "gemini.json")
    args = cmd_of("SCOUT_GEMINI_CMD", [sys.executable, GEMINI_SCRIPT]) + ["--question", question, "--timeout", str(GEMINI_TIMEOUT),
                                                                          "--lock-wait", str(GEMINI_LOCK_WAIT), "--out", out]
    try:
        r = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=clean_env(),
                           timeout=GEMINI_TIMEOUT + GEMINI_LOCK_WAIT + 300)
        res = json_from((r.stdout or "").strip().splitlines()[-1] if (r.stdout or "").strip() else "") or read_json_file(out) or {}
    except subprocess.TimeoutExpired:
        res = {"status": "timeout", "note": "스크립트 시간 초과"}
    except OSError as e:
        res = {"status": "error", "note": "실행하지 못함(%s)" % type(e).__name__}
    res.setdefault("status", "error")
    st = res["status"]
    with scout.locked():
        data = scout.load()
        g = data["gemini"] if data["gemini"].get("day") == today(t) else {"day": today(t), "used": 0}
        if st in ("done", "timeout", "started"):
            g["used"] = g.get("used", 0) + 1
        elif st == "quota":
            g["used"] = GEMINI_PER_DAY                   # 한도 글이 나오면 그날은 건너뜀
        g["last"] = {"at": iso(t), "status": st, "why": why, "account": res.get("account") or "", "note": short(res.get("note"), 200)}
        data["gemini"] = g
        scout.save(data)
    return res


def gemini_text(res):
    if res.get("status") != "done" or not res.get("report"):
        return ""
    src = "\n".join("- %s %s" % (short(s.get("title"), 100), s.get("url")) for s in res.get("sources") or [] if s.get("url"))
    return textutil.truncate_cell(str(res["report"]), 20000) + (("\n\n출처:\n" + src) if src else "")


def gemini_note(res):
    st = (res or {}).get("status")
    return {"done": "Gemini Deep Research 씀", "skip": "Gemini 안 씀(%s)" % (res or {}).get("note", ""), "login": "Gemini 로그인 화면 — 건너뜀",
            "quota": "Gemini 한도 글 — 그날 건너뜀", "timeout": "Gemini 시간 초과", None: "Gemini 안 씀"}.get(
        st, "Gemini 실패(%s)" % short((res or {}).get("note") or st, 80))


def polish(text, rundir):
    """codex astra 로 한국어를 다듬는다 → (글, 메모). 링크 하나라도 빠지거나 너무 짧아지면 원문."""
    if os.environ.get("SCOUT_POLISH") == "0" or not text.strip():
        return text, ""
    out = os.path.join(rundir, "report.polished.md")
    instr = ("아래 한국어 블로그 글을 다듬어 주세요. 뜻 · 사실 · 숫자 · 링크 · 마크다운 구조(제목 · 표 · 목록)는 그대로 두고, "
             "문장만 자연스럽고 쉽게 고칩니다. 다듬은 글 전체만 답하세요(설명 없이).\n\n-----\n" + text)
    args = cmd_of("SCOUT_CODEX_CMD", [shutil.which("codex") or "codex"]) + [
        "exec", "-m", POLISH_MODEL, "-s", "read-only", "--skip-git-repo-check", "--ephemeral", "-C", rundir, "-o", out, instr]
    try:
        subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=clean_env(),
                       timeout=CODEX_TIMEOUT)
        with open(out, encoding="utf-8") as f:
            new = f.read().strip()
    except (OSError, subprocess.TimeoutExpired):
        return text, "다듬기 못 함"
    urls = set(re.findall(r"https?://[^\s)\]>]+", text))
    if len(new) < 0.6 * len(text) or any(u not in new for u in urls):
        return text, "다듬기 버림(링크 · 길이)"
    return new, "codex 로 다듬음"


def transcribe(src, rundir):
    """음성 · 영상(로컬 파일 또는 드라이브 주소) → (글, 메모). transcribe.py 를 그대로 쓴다."""
    out = os.path.join(rundir, "transcribe")
    args = cmd_of("SCOUT_TRANSCRIBE_CMD", [sys.executable, TRANSCRIBE]) + [src, "--out", out, "--json"]
    try:
        r = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=clean_env(),
                           timeout=3600)
    except (OSError, subprocess.TimeoutExpired) as e:
        return "", "받아쓰지 못함(%s)" % type(e).__name__
    if r.returncode != 0:
        why = {3: "드라이브에서 못 읽음(권한)", 5: "ffmpeg 실패", 6: "받아쓴 글이 비었음"}.get(r.returncode, "종료 코드 %d" % r.returncode)
        return "", "받아쓰지 못함(%s)" % why
    j = json_from((r.stdout or "").strip().splitlines()[-1] if (r.stdout or "").strip() else "") or {}
    text = str(j.get("text") or "").strip()
    return text, ("받아씀 %s초" % j.get("seconds")) if j.get("seconds") else "받아씀"


def is_media(name, mime=None):
    m = (mime or mimetypes.guess_type(name or "")[0] or "")
    return m.startswith(("audio/", "video/")) or str(name or "").lower().endswith(AUDIO_EXT)


def read_local(p):
    """로컬 문서 → (글, 메모). 글 · html · json 은 그대로, pdf 는 pdftotext, docx 는 본문 글만."""
    low = p.lower()
    try:
        if low.endswith(TEXT_EXT):
            with open(p, encoding="utf-8", errors="replace") as f:
                return f.read(INPUT_MAX), "읽음"
        if low.endswith(".pdf") and shutil.which("pdftotext"):
            r = subprocess.run(["pdftotext", "-layout", p, "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=120)
            return (r.stdout or "")[:INPUT_MAX], "pdf 글 읽음"
        if low.endswith(".docx"):
            with zipfile.ZipFile(p) as z:
                xml = z.read("word/document.xml").decode("utf-8", "replace")
            text = re.sub(r"<w:p[ >].*?</w:p>", lambda m: re.sub(r"<[^>]+>", "", m.group(0)) + "\n", xml, flags=re.S)
            return re.sub(r"<[^>]+>", "", text)[:INPUT_MAX], "docx 글 읽음"
    except (OSError, zipfile.BadZipFile, KeyError, subprocess.TimeoutExpired) as e:
        return "", "읽지 못함(%s)" % type(e).__name__
    return "", "읽지 못하는 형식"


# ---- 후보 검증 --------------------------------------------------------------------------------------

def clean_sources(lst):
    out = []
    for s in lst or []:
        if not isinstance(s, dict):
            continue
        url = str(s.get("url") or "").strip()
        if not re.match(r"^https?://\S+$", url):
            continue
        out.append({"title": short(textutil.mask(str(s.get("title") or url)), 120), "url": url})
    return out[:scout.SOURCES_MAX]


def clean_fields(c, caps, kinds=scout.AGENT_BRANCHES, need_sources=True):
    """모델이 낸 후보 하나 → (필드, None) 또는 (None, 까닭). 모양만 본다."""
    if not isinstance(c, dict):
        return None, "꼴이 틀림"
    kind = str(c.get("kind") or "").strip()
    if kind not in kinds:
        return None, "모르는 갈래(%s)" % short(kind, 20)
    title = short(textutil.mask(str(c.get("title") or "")), scout.TITLE_MAX)
    summary = textutil.mask(str(c.get("summary") or "")).strip()[:scout.SUMMARY_MAX]
    if not title or not summary:
        return None, "제목 · 요약이 비었음"
    sources = clean_sources(c.get("sources"))
    if not sources and need_sources:
        return None, "출처 링크가 없음"
    value = str(c.get("value") or "").strip()
    names = {n for n, _ in caps}
    capl = [str(x).strip() for x in (c.get("capabilities") or []) if str(x).strip() in names] if isinstance(c.get("capabilities"), list) else []
    return {"kind": kind, "title": title, "summary": summary, "value": value if value in scout.VALUE_KO else "",
            "why": short(textutil.mask(str(c.get("why") or "")), 300), "capabilities": capl[:8], "sources": sources,
            "product": short(textutil.mask(str(c.get("product") or "")), 80), "repo": short(str(c.get("repo") or ""), 120)}, None


# ---- 하루 조사 --------------------------------------------------------------------------------------

DAILY_SCHEMA = """{
  "candidates": [
    {"kind": "rework|uiux|product|news|tech", "title": "한 줄 제목", "summary": "3~5줄 요약(무엇 · 왜 새로운가 · 우리에게 어떤 뜻)",
     "value": "fix|improve|feature", "why": "왜 우리에게 쓸모 있나(한 줄)", "capabilities": ["관련 노트 앱 capability 이름"],
     "sources": [{"title": "출처 제목", "url": "https://…"}], "product": "제품 · 서비스 이름(있으면)", "repo": "owner/name(깃허브면)"}
  ],
  "seenAgain": [{"ledger": "장부 번호 또는 제목", "note": "같은 것으로 본 까닭(한 줄)"}],
  "notes": "오늘 조사 한 줄 메모"
}"""


def daily_prompt(focus, caps, rework, ledger, max_items, gem, only=False, hard=""):
    focus_b = " · ".join(scout.BRANCH_KO[b] for b in FOCUS_BRANCHES[focus])
    cap_txt = "\n".join("- %s — %s" % (n, t) for n, t in caps) or "(목록을 읽지 못함)"
    rw = "\n".join("- %s(%s%s) — %s" % (r["title"], r["key"], (" · " + r["type"]) if r["type"] else "", r["signals"]) for r in rework) or "(없음)"
    gem_txt = ("\n\n## 오늘의 Gemini Deep Research 보고(%s — 근거로 쓰고 출처를 그대로 인용)\n" % ("난제" if hard else "재작업 해법") + gem) if gem else ""
    return """당신은 이 회사 제품 팀의 조사 에이전트입니다. 매일 한 번 웹 · SNS 를 훑어 우리 제품을 낫게 할 새 소식만 골라 냅니다.

## 우리 제품 라인업
%(lineup)s

## 우리 제품의 capability(기능) 목록 — 이름 · 제목
%(caps)s

## 재작업이 많았던 우리 기능(피드백 · 거절 · 다시 검수 신호)
%(rw)s

## 이미 본 것(장부 — 최근 %(nled)d줄: 번호 · 갈래 · 제목 · 제품 · 저장소 · 주소 · 상태)
%(ledger)s%(gem)s%(hard)s

## 오늘 할 일
- 갈래 다섯: rework(재작업 많은 기능을 다른 제품은 어떻게 푸나) · uiux(우리 기능의 UI/UX 를 낫게 할 사례) · product(에이전틱 AI 신제품 · 뜨는 제품) · news(우리 영역의 뉴스 · 발표) · tech(MCP · 에이전트 SDK · 브라우저 자동화 같은 기술 · 오픈소스 동향).
%(plan)s
- **새로 나온 것만**: 최근 30일 안에 나왔거나 크게 바뀐 것. 장부에 있는 것(같은 제품 · 같은 발표 · 같은 저장소 · 같은 글을 다른 곳에서 옮긴 것 포함)과 같다고 판단되면 후보에 넣지 말고 seenAgain 에 한 줄로. 장부에서 「버림」인 것은 그 까닭을 보고 다시 제안하지 않는다.
- 웹 검색(WebSearch)으로 Hacker News · Product Hunt · X · LinkedIn · Reddit · GitHub · 공식 블로그를 훑는다. 로그인해야 보이는 페이지는 건너뛴다. 웹 가져오기(WebFetch)는 꼭 확인할 페이지만(사용 한도를 아낀다).
- 출처는 가능하면 1차 출처(공식 발표 · 블로그 · 저장소 · 제품 페이지)를 열어 확인한다 — 뉴스 모음 글만 있으면 그 사실을 notes 에 적는다.
- 후보마다 출처 링크(1개 이상, 실제로 연 주소)와 관련 capability 이름(위 목록의 이름 그대로 — 없으면 빈 목록)을 단다. value: fix 결함 해결 · improve 개선 · feature 새 기능.
- 개인 연락처 · 비밀값은 쓰지 않는다. 다른 파일 · 다른 도구는 쓰지 않는다.

## 결과
아래 꼴의 JSON 을 이 폴더의 `candidates.json` 에 쓰고(Write), 마지막 답도 같은 JSON 만(설명 없이):
%(schema)s
""" % {"lineup": lineup(), "caps": cap_txt, "rw": rw, "nled": LEDGER_IN_PROMPT, "ledger": ledger, "gem": gem_txt,
       "schema": DAILY_SCHEMA if not hard else DAILY_SCHEMA.replace('"notes": "오늘 조사 한 줄 메모"', '"notes": "오늘 조사 한 줄 메모",\n  "hard": {"title": "…", "summary": "…", "value": "fix", "why": "…", "capabilities": [], "sources": [{"title": "…", "url": "https://…"}]}'),
       "hard": hard,
       "plan": ("- 오늘은 **%s**(%s) 갈래만 본다 — 다른 갈래는 찾지 않는다. 최대 %d개." % (FOCUS_KO[focus], focus_b, max_items)) if only else
               ("- 오늘 깊게 볼 갈래: **%s**(%s) — 검색을 여러 번 해서 2~3개. 나머지 갈래는 가볍게(검색 한두 번) 0~1개씩. 모두 합쳐 최대 %d개."
                % (FOCUS_KO[focus], focus_b, max_items))}


def gemini_question(rework):
    """재작업 해법 — 상위 재작업 기능으로 질문을 채운다(틀 채우기 — 뜻을 읽지 않음)."""
    if not rework:
        return ("에이전틱 AI 업무 도구(채팅 · 공유 폴더 · 메일 · 브라우저 작업 자동화)에서 사용자가 같은 일을 다시 시키거나 결과를 다시 고치게 되는 "
                "흔한 원인과, 주요 제품들(예: ChatGPT · Claude · Gemini · Notion AI · Microsoft Copilot · Manus 등)이 그것을 줄이려고 쓰는 "
                "설계 · UI 해법을 비교해 주세요. 제품별 방식 · 장단점 · 출처를 표로.")
    r = rework[0]
    others = ", ".join(x["title"] for x in rework[1:3])
    return ("우리 제품에서 「%s」 기능은 재작업이 잦았습니다(신호: %s)%s. "
            "같은 종류의 기능을 다른 제품들은 어떻게 설계 · 구현해 이런 재작업(다시 시키기 · 다시 고치기 · 검수 반려)을 줄이는지 조사해 주세요. "
            "제품별 방식 · UI 흐름 · 기술 선택 · 장단점 · 출처를 표로 정리하고, 우리에게 맞는 해법 3가지를 제안해 주세요."
            % (r["title"], r["signals"], (" — 비슷한 기능: " + others) if others else ""))


def run_daily(t, focus=None, max_items=MAX_ITEMS, use_gemini=True, queue=True, out_file=None, only=False):
    focus = focus_of(t, focus)
    rd = run_dir("daily", t)
    caps = capabilities()
    rework = rework_top()
    with scout.locked():
        data = scout.load()
    ledger = ledger_lines(data)
    gres = None
    # (v1.15) 해결되지 않은 난제가 있으면 그날 Deep Research 는 난제가 먼저(갈래가 재작업 해법인 날을 기다리지 않음)
    hard, stats = hard_list()
    hard_e = pick_hard(hard, data, t) if queue else None
    hard_mat = hard_material(hard_e, stats) if hard_e else []
    if hard_e:
        with open(os.path.join(rd, "hard.json"), "w", encoding="utf-8") as f:
            json.dump({"issue": hard_e.get("key"), "material": hard_mat}, f, ensure_ascii=False, indent=1)
    if use_gemini and hard_e:
        gres = gemini(hard_question(hard_e, hard_mat), rd, t, "하루 조사 · 난제 %s" % hard_e.get("key"))
    elif use_gemini and focus == "rework":
        gres = gemini(gemini_question(rework), rd, t, "하루 조사 · 재작업 해법")
    prompt = daily_prompt(focus, caps, rework, ledger, max_items, gemini_text(gres or {}), only=only,
                          hard=hard_prompt(hard_e, hard_mat, gres) if hard_e else "")
    with open(os.path.join(rd, "prompt.md"), "w", encoding="utf-8") as f:
        f.write(prompt)
    ok, text, meta = claude(prompt, rd, ("WebSearch", "WebFetch", "Write"))
    res = read_json_file(os.path.join(rd, "candidates.json")) or json_from(text)
    if not isinstance(res, dict) or not isinstance(res.get("candidates"), list):
        why = meta.get("error") or "후보 JSON 이 없음"
        record_run(t, "daily", focus, "실패", [], note=why, gem=gres, meta=meta, queue=queue)
        return 1, {"status": "실패", "note": why}
    cands, dropped = [], []
    kinds = FOCUS_BRANCHES[focus] if only else scout.AGENT_BRANCHES
    for c in res["candidates"]:
        f_, err = clean_fields(c, caps, kinds=kinds)
        if err:
            dropped.append({"title": short((c or {}).get("title") if isinstance(c, dict) else "", 80), "why": err})
        else:
            cands.append(f_)
    out = {"focus": focus, "candidates": cands, "dropped": dropped, "seenAgain": res.get("seenAgain") or [],
           "notes": short(res.get("notes"), 300), "gemini": gemini_note(gres), "meta": meta, "runDir": rd}
    if not queue:
        if out_file:
            with open(out_file, "w", encoding="utf-8") as f:
                json.dump(out, f, ensure_ascii=False, indent=1)
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0, out
    added, same = [], []
    hard_item, fresh = None, False
    with scout.locked():
        data = scout.load()
        if hard_e:                                       # (v1.15) 난제 조사 항목(하루 5개와 따로) · 장부(새 재작업이 오기 전엔 다시 안 함)
            hard_item, fresh = add_hard_item(data, hard_e, res.get("hard"), gres, t, caps, rd)
            prev = (data.get("issues") or {}).get(hard_e["key"]) or {}
            if hard_item or gres:
                data.setdefault("issues", {})[hard_e["key"]] = {
                    "at": iso(t), "day": today(t), "rework": (hard_e.get("issue") or {}).get("rework") or 0,
                    "gemini": (gres or {}).get("status") or "none", "item": hard_item["id"] if hard_item else prev.get("item"),
                    "items": (prev.get("items") or []) + ([hard_item["id"]] if fresh else [])}
            if fresh:
                added.append(hard_item["id"])
        for f_ in cands:
            hit = scout.identity_hit(data, f_)
            if hit:
                same.append(f_["title"])
                data["seen"].append(scout.ledger_entry(f_, state="skipped", of=hit.get("id") or hit.get("title")))
                continue
            if len(added) - (1 if fresh else 0) >= max_items:
                dropped.append({"title": f_["title"], "why": "하루 %d개 넘음" % max_items})
                continue
            f_.update(run=os.path.basename(rd), focus=focus)
            item = scout.add_item(data, f_, t, log_line="찾음 · %s · 조사 에이전트(%s)" % (scout.stamp(t), FOCUS_KO[focus]))
            added.append(item["id"])
        for s in res.get("seenAgain") or []:
            if isinstance(s, dict):
                data["seen"].append({"id": "", "at": iso(t), "kind": "", "title": short(s.get("ledger"), 160), "urls": [], "repos": [],
                                     "digest": "", "state": "dup", "reason": short(s.get("note"), 160)})
        scout.save(data)
    note = "새 %d · 다시 봄 %d · 같은 주소 %d · 뺌 %d · 갈래 %s · %s%s" % (
        len(added), len(res.get("seenAgain") or []), len(same), len(dropped), FOCUS_KO[focus], gemini_note(gres),
        (" · 난제 %s%s" % (hard_e["key"], (" → " + hard_item["id"]) if hard_item else "(항목 못 만듦)")) if hard_e else "")
    record_run(t, "daily", focus, "끝", added, note=note, gem=gres, meta=meta)
    out.update(added=added, same=same, hard=hard_e["key"] if hard_e else None, hardItem=hard_item["id"] if hard_item else None)
    return 0, out


def record_run(t, mode, focus, status, items, note="", gem=None, meta=None, queue=True, key=None):
    """회차 기록(scout.json runs) · 수집기 로그 · inbox `scout` 줄 · 수집기 깨우기."""
    line = "%s %s — %s" % ({"daily": "하루 조사", "deepen": "추가 조사", "now": "곧장 조사", "arch": "아키텍처 점검(하루)",
                             "arch-weekly": "아키텍처 점검(주간)"}.get(mode, mode), status, note)
    log(line)
    if not queue:
        return
    with scout.locked():
        data = scout.load()
        data["runs"].append({"at": iso(t), "mode": mode, "focus": focus or "", "status": status, "items": items, "note": note,
                             "gemini": (gem or {}).get("status"), "took": (meta or {}).get("took"), "cost": (meta or {}).get("total_cost_usd")})
        scout.save(data)
    queues.append_inbox([{"at": iso(t), "kind": "scout", "key": key or mode, "status": status, "result": line, "items": items,
                          "gemini": (gem or {}).get("status") or None}])
    queues.kickstart()


# ---- 추가 조사 · 곧장 조사 — 블로그식 보고 ----------------------------------------------------------------

META_SCHEMA = """{"title": "한 줄 제목", "summary": "3~5줄 요약", "value": "fix|improve|feature", "why": "왜 우리에게 쓸모 있나(한 줄)",
 "capabilities": ["관련 노트 앱 capability 이름"], "sources": [{"title": "…", "url": "https://…"}], "product": "", "repo": "",
 "dupOf": "장부에서 같은 것의 번호(R-…) 또는 null", "dupNote": "같다고 본 까닭(한 줄) 또는 빈칸"}"""


def deepen_prompt(item, caps, ledger, materials, gem):
    cap_txt = "\n".join("- %s — %s" % (n, t) for n, t in caps) or "(목록을 읽지 못함)"
    req = item.get("kind") == "request"
    src = scout.sources_text(item) or "(없음)"
    dn = (item.get("deepen") or {}).get("note") or ""
    secs = "\n".join("%d. %s" % (i + 1, s) for i, s in enumerate(REPORT_SECTIONS))
    return """당신은 이 회사 제품 팀의 조사 에이전트입니다. 아래 항목을 더 조사해 **블로그 형식 보고**를 씁니다(사람이 읽고 채택 · 버림을 고릅니다).

## 우리 제품 라인업
%(lineup)s

## 우리 제품의 capability(기능) 목록
%(caps)s

## 항목 %(id)s — %(kind)s
- 제목: %(title)s
- 요약: %(summary)s
- 쓸모: %(value)s
- 관련 기능: %(capl)s
- 출처:
%(src)s
%(dn)s%(mat)s%(gem)s

## 이미 본 것(장부 — 같은 것인지 판단용)
%(ledger)s

## 보고 쓰기
- 웹 검색 · 웹 가져오기로 사실을 확인한다(꼭 필요한 페이지만). 로그인해야 보이는 페이지는 건너뛴다.
- 한국어 블로그 글(마크다운). 첫 줄 `# <제목>`, 그다음 아래 절을 이 순서 · 이 이름(`## <절>`)으로:
%(secs)s
- 「우리 제품 라인업과의 관계」: 어느 제품의 어느 기능(capability 이름)과 닿는지.
- 「추가 개발 없이 데모로 보일 수 있는가」: 지금 있는 기능만으로 따라 할 수 있는 예제 · 데모 시나리오(단계별), 안 되면 왜 안 되는지.
- 「개발이 필요하면 무엇을」: 결함 해결 · 개선 · 새 기능 가운데 무엇인지, 어느 capability, 대략의 크기(S · M · L)와 첫걸음.
- 「출처」: 실제로 연 주소만 목록으로. 개인 연락처 · 비밀값은 쓰지 않는다.
- 다 쓰면 이 폴더에 `report.md`(보고 전체)와 `meta.json`(아래 꼴)을 쓰고(Write), 마지막 답은 meta 와 같은 JSON 만:
%(schema)s
""" % {"lineup": lineup(), "caps": cap_txt, "id": item["id"], "kind": scout.BRANCH_KO.get(item.get("kind"), item.get("kind")),
       "title": item.get("title"), "summary": (item.get("summary") or "").replace("\n", " "), "value": scout.value_text(item) or "(모름)",
       "capl": " · ".join(item.get("capabilities") or []) or "(없음)", "src": src,
       "dn": ("\n- 사람이 더 알고 싶은 것: %s\n" % dn) if dn else "",
       "mat": ("\n## 사람이 준 입력(%s)\n%s\n" % ("곧장 조사 — 이 내용이 조사 대상" if req else "덧붙임", materials)) if materials else "",
       "gem": ("\n## Gemini Deep Research 보고(근거로 쓰고 출처를 그대로 인용)\n" + gem + "\n") if gem else "",
       "ledger": ledger, "secs": secs, "schema": META_SCHEMA}


def gather_inputs(item, rd):
    """곧장 조사 · 조사 요청의 입력 → (글, 메모들). 음성 · 영상은 받아쓰고 문서는 읽는다. 웹 주소는 모델이 가져온다."""
    parts, notes = [], []
    req = item.get("request") or {}
    if req.get("text"):
        parts.append("### 사람 말\n" + req["text"])
    inp = item.get("input") or {}
    if inp.get("path"):
        name = inp.get("name") or os.path.basename(inp["path"])
        if is_media(name):
            text, note = transcribe(inp["path"], rd)
        else:
            text, note = read_local(inp["path"])
        notes.append("%s: %s" % (name, note))
        if text:
            parts.append("### %s(%s)\n%s" % (name, note, text[:INPUT_MAX]))
    for s in item.get("sources") or []:
        url = str(s.get("url") or "")
        if not url.startswith(("http://", "https://")) or s.get("kind") == "link" and not is_media(s.get("title"), s.get("mime")):
            continue
        if s.get("kind") == "audio" or is_media(s.get("title"), s.get("mime")):
            text, note = transcribe(url, rd)
            notes.append("%s: %s" % (s.get("title") or url, note))
            if text:
                parts.append("### %s(받아씀)\n%s" % (s.get("title") or url, text[:INPUT_MAX]))
        else:
            notes.append("%s: 드라이브 파일 — 읽을 수 있으면 웹 가져오기로" % (s.get("title") or url))
    body = textutil.mask("\n\n".join(parts))[:INPUT_MAX]
    if body:
        with open(os.path.join(rd, "input.md"), "w", encoding="utf-8") as f:
            f.write(body)
    return body, notes


def deepen_one(item_id, t, use_gemini=True, mode="deepen"):
    """항목 하나의 보고 → (0|1, 결과). 잠금은 읽을 때 · 쓸 때만 잡는다(모델이 도는 동안 사람이 고를 수 있게)."""
    with scout.locked():
        data = scout.load()
        item = json.loads(json.dumps(data["items"].get(item_id) or {}))
    if not item:
        return 1, {"status": "실패", "note": "모르는 번호 %s" % item_id}
    rd = run_dir("%s-%s" % (mode, item_id), t)
    caps = capabilities()
    materials, notes = gather_inputs(item, rd)
    gres = None
    hard_e = None
    if item.get("issue"):                                 # (v1.15) 난제 조사 항목 — 묶음 재료로 묻는다
        hard, stats = hard_list()
        hard_e = next((e for e in stats if e.get("key") == item["issue"] and e.get("issue")), None)
    if use_gemini and hard_e:
        gres = gemini(hard_question(hard_e, hard_material(hard_e, stats)), rd, t, "추가 조사 · %s · 난제 %s" % (item_id, item["issue"]))
    elif use_gemini and item.get("kind") == "rework":
        gres = gemini("「%s」 — %s\n다른 제품들은 이 문제를 어떻게 푸는지, 방식 · 장단점 · 출처를 표로 정리해 주세요." % (
            item.get("title"), (item.get("summary") or "").replace("\n", " ")[:600]), rd, t, "추가 조사 · %s" % item_id)
    prompt = deepen_prompt(item, caps, ledger_lines(data, exclude=item_id), materials, gemini_text(gres or {}))
    with open(os.path.join(rd, "prompt.md"), "w", encoding="utf-8") as f:
        f.write(prompt)
    ok, text, meta = claude(prompt, rd, ("WebSearch", "WebFetch", "Write"))
    try:                                            # 모델의 마지막 답 · 메타 — 보고가 없을 때 까닭을 보려고
        with open(os.path.join(rd, "claude-answer.json"), "w", encoding="utf-8") as f:
            json.dump({"ok": ok, "meta": meta, "answer": (text or "")[:20000]}, f, ensure_ascii=False, indent=1)
    except OSError:
        pass
    report = ""
    try:
        with open(os.path.join(rd, "report.md"), encoding="utf-8") as f:
            report = f.read().strip()
    except OSError:
        pass
    mj = read_json_file(os.path.join(rd, "meta.json")) or json_from(text) or {}
    if not report:
        why = meta.get("error") or "보고(report.md)가 없음"
        with scout.locked():
            data = scout.load()
            it = data["items"].get(item_id)
            if it is not None:
                it["log"].append("보고 못 씀 · %s · %s" % (scout.stamp(t), short(why, 160)))
                scout.save(data)
        record_run(t, mode, "", "실패", [item_id], note="%s — %s" % (item_id, why), gem=gres, meta=meta, key=item_id)
        return 1, {"status": "실패", "note": why}
    report, pnote = polish(textutil.mask(report), rd)
    extra = [x for x in (gemini_note(gres) if gres else "", pnote) if x]
    with scout.locked():
        data = scout.load()
        it = data["items"].get(item_id)
        if it is None:
            return 1, {"status": "실패", "note": "그 사이 항목이 사라짐"}
        it["report"] = textutil.truncate_cell(report, scout.CELL_MAX)
        it["reportAt"] = iso(t)
        if it.get("kind") == "request":                 # 곧장 조사 — 제목 · 요약 · 쓸모 · 관련 기능 · 출처를 모델이 채운다
            f_, _ = (clean_fields(dict(mj, kind="request"), caps, kinds=("request",), need_sources=False)
                     if isinstance(mj, dict) else (None, None))
            if f_:
                keep = list(it.get("sources") or [])       # 사람이 준 입력 · 첨부는 그대로 두고 모델이 연 출처를 보탠다
                it.update(title=f_["title"], summary=f_["summary"], value=f_["value"], why=f_["why"], capabilities=f_["capabilities"],
                          product=f_["product"], repo=f_["repo"])
                urls = {scout.norm_url(s.get("url")) for s in keep}
                it["sources"] = (keep + [s for s in f_["sources"] if scout.norm_url(s["url"]) not in urls])[:scout.SOURCES_MAX]
                hit = scout.identity_hit({"seen": [e for e in data["seen"] if e.get("id") != item_id]}, it)
                dup = str(mj.get("dupOf") or "").strip() if isinstance(mj, dict) else ""
                if dup or hit:
                    it["dup"] = {"of": dup or hit.get("id") or hit.get("title"), "note": short(mj.get("dupNote") if dup else "같은 주소 · 저장소", 160)}
                    it["log"].append("장부에 같은 것 · %s — %s" % (it["dup"]["of"], it["dup"]["note"]))
                for e in data["seen"]:
                    if e.get("id") == item_id:
                        e.update(scout.ledger_entry(it, state=e.get("state") or "item"))
        elif isinstance(mj, dict):                      # 출처만 보탬
            urls = {scout.norm_url(s.get("url")) for s in it.get("sources") or []}
            it["sources"] = (it.get("sources") or []) + [s for s in clean_sources(mj.get("sources")) if scout.norm_url(s["url"]) not in urls]
            it["sources"] = it["sources"][:scout.SOURCES_MAX]
        if it.get("status") == scout.ST_DEEPEN:
            it["status"] = scout.ST_REPORT
        it["log"].append("보고 · %s · 조사 에이전트%s" % (scout.stamp(t), (" · " + " · ".join(extra)) if extra else ""))
        title = it.get("title")
        scout.save(data)
    note = "%s 보고 씀 — %s%s%s" % (item_id, short(title, 80), (" · " + " · ".join(extra)) if extra else "",
                                 (" · 입력 " + "; ".join(notes)) if notes else "")
    record_run(t, mode, "", "보고 있음", [item_id], note=note, gem=gres, meta=meta, key=item_id)
    return 0, {"status": "보고 있음", "id": item_id, "runDir": rd, "note": note}


def pending(data):
    items = [it for it in data["items"].values() if it.get("status") == scout.ST_DEEPEN]
    items.sort(key=lambda it: ((it.get("deepen") or {}).get("at") or (it.get("request") or {}).get("at") or it.get("at") or ""))
    return [it["id"] for it in items]


def run_deepen(t, item_id=None, limit=DEEPEN_LIMIT, use_gemini=True):
    with scout.locked():
        ids = [item_id] if item_id else pending(scout.load())[:limit]
    code = 0
    for i in ids:
        c, _ = deepen_one(i, t, use_gemini=use_gemini)
        code = code or c
    return code, ids


def run_now(t, src, note="", use_gemini=True):
    """곧장 조사: 입력(파일 · URL) → 항목(갈래 요청 · 추가 조사 중) → 같은 회차에 보고."""
    src = src.strip()
    is_url = bool(re.match(r"^https?://", src))
    if not is_url:
        p = os.path.abspath(os.path.expanduser(src))
        if not os.path.isfile(p):
            print("입력 파일이 없음: %s" % src, file=sys.stderr)
            return 2, None
        name = os.path.basename(p)
        home = os.path.expanduser("~")
        shown = "~" + p[len(home):] if p.startswith(home + "/") else p
        inp = {"path": p, "name": name, "shown": shown}
        sources = [{"title": "입력 파일 · %s(%s)" % (name, shown), "url": "", "kind": "input"}]
    else:
        name = src.rsplit("/", 1)[-1][:80] or src
        inp = {"url": src, "name": name}
        sources = [{"title": "입력 링크", "url": src, "kind": "audio" if is_media(src) else "link"}]
    note = textutil.mask((note or "").strip())
    title = short(next((ln for ln in note.split("\n") if ln.strip()), "") or name, 120)
    with scout.locked():
        data = scout.load()
        item = scout.add_item(data, {"kind": "request", "title": title, "summary": note or "(입력: %s)" % name, "sources": sources,
                                     "input": inp, "request": {"text": note, "by": "채팅", "at": iso(t), "via": "채팅"}},
                              t, state=scout.ST_DEEPEN, log_line="조사 요청 · %s · 채팅 · 입력 %s" % (scout.stamp(t), name))
        scout.save(data)
    log("곧장 조사 %s 시작 — 입력 %s" % (item["id"], name))
    code, res = deepen_one(item["id"], t, use_gemini=use_gemini, mode="now")
    print(json.dumps(dict(res or {}, id=item["id"]), ensure_ascii=False))
    return code, res


def cadence_text(p):
    """하루 조사 빈도 한 줄 — `주 1회(월요일) — 밀린 조사 17개, 기준 15개 이상 · 다음 2026-12-21(월) 05:00`."""
    if not p["max"]:
        how = "매일(줄이기 꺼짐 — backlogMax 0) — 밀린 조사 %d개" % p["backlog"]
    elif p["cadence"] == scout.CADENCE_WEEKLY:
        how = "주 1회(%s요일) — 밀린 조사 %d개, 기준 %d개 이상" % (archcheck.WEEKDAY_KO[p["weeklyDay"]], p["backlog"], p["max"])
    else:
        how = "매일 — 밀린 조사 %d개, 기준 %d개 아래" % (p["backlog"], p["max"])
    nx = kst(p["next"]) if p["next"] else None
    return how + (" · 다음 %s(%s) %s" % (nx.strftime("%Y-%m-%d"), archcheck.WEEKDAY_KO[nx.weekday()], nx.strftime("%H:%M")) if nx else "")


def daily_turn(t):
    """05시대 회차가 하루 조사를 돌 차례인지 — 오늘 아직 안 돌았고 빈도(매일 · 주 1회 — scout.daily_plan)의 차례일 때.
    밀린 조사 때문에 건너뛰면 그날 처음 한 번만 로그 한 줄(scout.json `dailySkip` 에 그날을 적어 둠 — inbox 에는 남기지 않음)."""
    with scout.locked():
        data = scout.load()
        p = scout.daily_plan(data, t, hour=DAILY_HOUR)
        if p["done"] or p["due"]:
            return not p["done"]
        prev = data.get("dailySkip") if isinstance(data.get("dailySkip"), dict) else {}
        first = prev.get("day") != today(t)
        if first:
            data["dailySkip"] = {"day": today(t), "backlog": p["backlog"], "max": p["max"], "next": iso(p["next"])}
            scout.save(data)
    if first:
        log("하루 조사 건너뜀 — %s" % cadence_text(p))
    return False


def run_tick(t, use_gemini=True):
    code = 0
    if kst(t).hour == DAILY_HOUR and os.environ.get("SCOUT_DAILY") != "0" and daily_turn(t):
        c, _ = run_daily(t, use_gemini=use_gemini)
        code = code or c
    if kst(t).hour == DAILY_HOUR:                       # (v1.16) 아키텍처 점검 — 저장소마다 하루(그날 한 번) · 주간(주에 한 번)
        code = code or arch_tick(t)
    c, ids = run_deepen(t, use_gemini=use_gemini)
    if not ids and code == 0:
        print("할 일 없음(%s)" % kst(t).strftime("%m-%d %H:%M"))
    return code or c


# ---- (v1.16) 아키텍처 점검 ------------------------------------------------------------------------------

ARCH_TIMEOUT = {"daily": 1800, "weekly": 3600}
ARCH_DIFF_IN_PROMPT = 120_000
ARCH_DIFF_FILE_MAX = 3_000_000
ARCH_COMMITS_IN_PROMPT = 120
ARCH_SCHEMA = """{
  "findings": [
    {"rule": "규칙 번호(규칙 파일의 ### 머리 — 예 L1)", "kind": "violation|suspect", "severity": "high|medium|low",
     "file": "저장소 기준 경로(repo/ 를 뗌)", "line": 123, "anchor": "그 줄을 품은 함수 · 메서드 · 컴포넌트 · SQL 함수 이름(식별자 그대로, 없으면 빈칸)",
     "title": "한 줄 제목", "why": "무엇이 어느 규칙을 왜 어기나(2~3줄)", "fix": "고칠 방향(한 줄 — 어디로 옮기나)",
     "security": false, "known": "이미 아는 위반과 같으면 그 번호(V-…), 아니면 null"}
  ],%(extra)s
  "notes": "한 줄 메모"
}"""
IDENT = re.compile(r"^[A-Za-z_$][\w$]*(?:[.:#][A-Za-z_$][\w$]*)*$")      # 앵커가 식별자 꼴인지(주간 점검의 「사라짐」 확인)


class GitFail(Exception):
    pass


def git(args, cwd, timeout=120, binary=False, ok=(0,)):
    try:
        r = subprocess.run(["git"] + list(args), cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout, env=clean_env())
    except (OSError, subprocess.TimeoutExpired) as e:
        raise GitFail("git %s — %s" % (args[0], type(e).__name__))
    if r.returncode not in ok:
        raise GitFail("git %s — %s" % (args[0], short(r.stderr.decode("utf-8", "replace"), 200)))
    return r.stdout if binary else r.stdout.decode("utf-8", "replace")


def arch_repo(short_):
    for r in config.load_repos():
        if r["short"] == short_:
            return r
    return None


def code_files(path, head):
    """기본 가지 head 의 코드 파일(꼴로 고름) → {경로: (blob, 크기)}."""
    out = {}
    raw = git(["ls-tree", "-r", "-l", "-z", head], path, binary=True)
    for rec in raw.split(b"\0"):
        if not rec:
            continue
        meta, _, name = rec.partition(b"\t")
        parts = meta.split()
        if len(parts) < 4 or parts[1] != b"blob":
            continue
        p = name.decode("utf-8", "replace")
        try:
            size = int(parts[3])
        except ValueError:
            continue
        if archcheck.is_code(p, size):
            out[p] = (parts[2].decode(), size)
    return out


def snapshot(path, files, dest):
    """코드 파일을 dest 아래에 꺼낸다(git cat-file --batch — 그 저장소의 작업 트리 · 인덱스 · 가지는 건드리지 않음) → {경로: 줄 수}."""
    lines = {}
    root = os.path.realpath(dest)
    p = subprocess.Popen(["git", "cat-file", "--batch"], cwd=path, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                         env=clean_env())
    try:
        for name, (blob, _) in sorted(files.items()):
            p.stdin.write((blob + "\n").encode())
            p.stdin.flush()
            head = p.stdout.readline().split()
            if len(head) < 3 or head[1] != b"blob":
                continue
            data = p.stdout.read(int(head[2]))
            p.stdout.read(1)
            target = os.path.realpath(os.path.join(root, name))
            if not target.startswith(root + os.sep):
                continue
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "wb") as f:
                f.write(data)
            lines[name] = data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)
    finally:
        try:
            p.stdin.close()
        except OSError:
            pass
        p.wait(timeout=60)
    return lines


def pr_of(path, sha, head):
    """커밋 → 그 커밋을 기본 가지에 들인 PR 번호(제목의 `(#N)`, 또는 그 커밋을 처음으로 들인 `Merge pull request #N` 병합 — 병합의 첫 부모에
    이미 있던 커밋이면 그 PR 이 아님) — git 메시지 꼴과 조상 관계만 본다."""
    try:
        subj = git(["log", "-1", "--format=%s", sha], path).strip()
        m = re.search(r"\(#(\d+)\)\s*$", subj) or re.match(r"^Merge pull request #(\d+)", subj)
        if m:
            return int(m.group(1)), subj
        for ln in git(["log", "--merges", "--ancestry-path", "--reverse", "--format=%H %s", "%s..%s" % (sha, head)], path, timeout=60).splitlines():
            mh, _, ms = ln.partition(" ")
            m = re.match(r"^Merge pull request #(\d+)", ms)
            if not m:
                continue
            try:                                       # 그 병합의 첫 부모(병합 전 기본 가지)에 이미 있던 커밋이면 그 PR 이 들인 것이 아님
                git(["merge-base", "--is-ancestor", sha, mh + "^1"], path, timeout=60)
                continue
            except GitFail:
                return int(m.group(1)), subj
        return None, subj
    except GitFail:
        return None, ""


def blame_commit(path, head, file, line):
    """그 줄을 마지막으로 바꾼 커밋(줄이 없으면 그 파일을 마지막으로 바꾼 커밋)."""
    try:
        if line:
            out = git(["blame", "--porcelain", "-L", "%d,%d" % (line, line), head, "--", file], path, timeout=60)
            sha = (out.split() or [""])[0]
        else:
            sha = git(["log", "-1", "--format=%H", head, "--", file], path).strip()
        return sha if re.match(r"^[0-9a-f]{40}$", sha) and set(sha) != {"0"} else None
    except GitFail:
        return None


def arch_range(path, last, head, t, since_days):
    """하루 점검 범위의 시작 커밋 → (base, 메모). 장부의 마지막 점검 커밋이 head 의 조상이면 그것, 아니면(처음 · 기록이 갈라짐) since_days 전."""
    if last and not since_days:
        try:
            git(["merge-base", "--is-ancestor", last, head], path)
            return last, ""
        except GitFail:
            note = "장부 커밋 %s 이 기본 가지에 없음 — 하루 전부터" % last[:7]
    else:
        note = "" if since_days else "처음 점검 — 하루 전부터"
    days = since_days or 1
    before = dt.datetime.fromtimestamp(t - days * 86400, KST).isoformat()
    base = git(["rev-list", "-1", "--before=%s" % before, head], path).strip()
    if not base:
        base = git(["rev-list", "--max-parents=0", head], path).split()[0]
    return base, note or ("최근 %d일" % days)


def arch_commits(path, base, head):
    raw = git(["log", "--no-color", "--format=%x1e%H%x1f%h%x1f%s", "--name-only", "%s..%s" % (base, head)], path, timeout=120)
    out = []
    for rec in raw.split("\x1e"):
        if not rec.strip():
            continue
        headl, _, rest = rec.partition("\n")
        parts = headl.split("\x1f")
        if len(parts) < 3:
            continue
        out.append({"sha": parts[0], "short": parts[1], "subject": parts[2], "files": [x for x in rest.split("\n") if x.strip()]})
    return out


def arch_prompt(mode, rules, short_, gh, ref, head, known, max_items, scope=""):
    weekly = mode == "weekly"
    if weekly:
        todo = """- `repo/` 전체를 규칙 대비로 훑는다. 먼저 구조(Glob)를 보고, 규칙마다 위반이 나오기 쉬운 곳(프런트의 권한 · 상태 판정 · 여러 번 쓰기,
  서버 메모리에만 둔 상태, SQL 함수 · 트리거, 서비스 워커 · 데스크톱 · 안드로이드 코드, 같은 판정이 여러 곳에 있는 것)을 Grep 으로 찾아 읽는다.
- 위 「이미 아는 위반」(기준선 = 현황 보고서의 V-01~ 포함)을 하나씩 다시 확인한다 — 남아 있으면 findings 에 넣고 known 에 그 번호(V-…)를,
  고쳐졌으면 resolved 에 번호를 넣는다. 아는 위반과 같은 문제의 다른 자리는 따로 세지 않고 그 번호로 묶는다.
- overview 에 전체 소견(3~6줄 — 어느 규칙이 어디에 몰렸나, 가장 먼저 고칠 것)을 쓴다.
- 최대 %d개, 높음부터.""" % max_items
        extra = '''
  "resolved": ["고쳐진 아는 위반의 번호(V-…)"],
  "overview": "전체 소견 3~6줄",'''
    else:
        todo = """- 이번 diff 가 **새로 넣거나 바꾼 코드**에서 규칙을 어긴 곳을 찾는다. 바뀌지 않은 옛 코드의 위반은 적지 않는다(주간 점검이 본다) —
  다만 이번 변경이 옛 위반을 넓혔으면(같은 판정을 한 곳 더 · 서버를 거치지 않는 쓰기를 하나 더) 적는다.
- 판정에 필요하면 `repo/` 의 다른 파일을 Grep · Read 로 확인한다(예: 프런트의 판정을 서버가 다시 확인하는지, 같은 규칙이 다른 곳에도 있는지).
- 위 「이미 아는 위반」(기준선 = 현황 보고서의 V-01~ 포함)과 같은 문제면 새로 세지 말고 그 번호(V-…)를 known 에 적는다 —
  같은 문제가 다른 자리에 하나 더 생긴 것도 그 번호로 묶는다. **새로 생긴 위반만** 새로 센다.
- 최대 %d개, 높음부터.""" % max_items
        extra = ""
    return """당신은 이 회사 제품 팀의 아키텍처 점검 에이전트입니다. 저장소 %(gh)s(약칭 %(short)s)의 기본 가지 `%(ref)s`(커밋 %(head)s)를
아래 「규칙」 대비로 보고 %(what)s 찾습니다. 파일을 고치지 않고 읽기만 합니다(Read · Grep · Glob). 사람이 읽고 채택하면 리팩토링 change 가 됩니다.

## 작업 폴더
- `repo/` — 그 커밋의 코드 파일(문서 · 그림 · 시험 코드 · 빌드 결과는 뺌). 결과의 경로는 `repo/` 를 뗀 저장소 기준으로 적는다.
- `input/rules.md` — 규칙 파일 원문(아래와 같음).%(diffnote)s

## 규칙(%(rpath)s — 규칙 번호는 `### <번호>` 머리 · 「기본 심각도」 줄)
%(rules)s

## 이미 아는 위반(장부 — 번호 · 규칙 · 위치 · 앵커 · 심각도 · 상태 · 제목)
%(known)s
%(scope)s
## 할 일
%(todo)s
- 확실하면 kind "violation", 맥락이 모자라 단정하기 어려우면 "suspect".
- 심각도: 규칙의 기본 심각도를 따르되 영향에 맞게 올리거나 내린다 — high(보안 · 권한 · 데이터 무결성 · 여러 대에서 틀린 결과) ·
  medium(같은 규칙이 여러 곳 · 유지보수 · 확장 걸림돌) · low(작은 것).
- 위치는 위반이 가장 잘 보이는 한 줄(`repo/` 의 그 파일 기준 줄 번호). anchor 는 그 줄을 품은 함수 · 메서드 · 컴포넌트 · SQL 함수의 이름(식별자 그대로).
- 시험 코드 · 문서는 보지 않는다. 규칙에 없는 취향(이름 짓기 · 꾸밈)은 적지 않는다. 없으면 빈 목록 — 억지로 만들지 않는다.
- 보안 성격(권한 우회 · 비밀 노출 · 접근 규칙의 빈틈)이면 security true — title 은 위치와 성격만, why · fix 에 우회 · 재현 방법을 쓰지 않는다.
  「이미 아는 위반」에서 「보안」 표시가 붙은 것도 같다.
- 개인 연락처 · 비밀값은 적지 않는다. 파일을 쓰지 않는다.

## 결과
마지막 답은 아래 꼴의 JSON 하나만(설명 없이):
%(schema)s
""" % {"gh": gh or short_, "short": short_, "ref": ref, "head": head[:7],
       "what": "저장소 전체에서 지금 남아 있는 위반 · 위반 의심을" if weekly else "지난 점검 뒤 들어온 변경에서 새로 생긴 위반 · 위반 의심을",
       "diffnote": "" if weekly else "\n- `input/diff.patch` — 이번 범위 전체 diff(아래에 앞부분이 있다 — 잘렸으면 이 파일을 Read 로 이어 읽는다).",
       "rpath": archcheck.shown_path(rules["path"]), "rules": rules["text"].strip(), "known": archcheck.known_lines(known),
       "scope": scope, "todo": todo, "schema": ARCH_SCHEMA % {"extra": extra}}


def arch_table(rows):
    """결과 표(마크다운) — 회차 보고 · --dry 화면."""
    if not rows:
        return "(위반 없음)"
    out = ["| 번호 | 심각도 | 규칙 | 갈래 | 위치 | 제목 | 고칠 방향 | 커밋 · PR | 판정 |", "|---|---|---|---|---|---|---|---|---|"]
    for f in rows:
        out.append("| %s | %s | %s | %s%s | `%s%s`%s | %s | %s | %s%s | %s |" % (
            f.get("vid") or "—", archcheck.SEV_KO[f["severity"]], f["rule"], archcheck.FINDING_KO[f["kind"]], " · 보안" if f.get("sensitive") else "",
            f["file"], (":%s" % f["line"]) if f.get("line") else "",
            (" · " + f["anchor"]) if f.get("anchor") else "", f["title"].replace("|", "\\|"), (f.get("fix") or "—").replace("|", "\\|"),
            (f.get("commit") or "")[:7] or "—", (" · PR #%s" % f["pr"]) if f.get("pr") else "", f.get("state") or ""))
    return "\n".join(out)


def run_arch(t, short_, weekly=False, dry=False, since_days=None, out_file=None):
    """아키텍처 점검 한 번 → (0|1, 결과). dry 면 큐 · 장부 · 로그 · inbox 에 쓰지 않고(가져오기도 안 함) 결과 표만."""
    mode = "weekly" if weekly else "daily"
    rmode = "arch-weekly" if weekly else "arch"
    say = (lambda m: print("아키텍처 점검: " + m, flush=True)) if dry else log

    def fail(why, rd=None):
        say("%s %s 실패 — %s" % (short_, "주간" if weekly else "하루", why))
        if not dry:
            record_run(t, rmode, short_, "실패", [], note="%s — %s" % (short_, why), key="%s-%s" % (rmode, short_))
        return 1, {"status": "실패", "note": why, "runDir": rd}

    repo = arch_repo(short_)
    rules = archcheck.load_rules(short_)
    st = archcheck.settings()
    if not repo or not repo["paths"] or not os.path.isdir(repo["paths"][0]):
        return fail("등록 저장소가 아니거나 로컬 클론이 없음")
    if not rules:
        return fail("규칙 파일이 없거나 규칙(### <번호>)이 없음 — %s" % archcheck.shown_path(archcheck.rules_path(short_)))
    path, gh = repo["paths"][0], repo.get("repo")
    notes = []
    if gh and st["fetch"] and not dry:
        try:
            git(["fetch", "--quiet", "origin"], path, timeout=180)
        except GitFail as e:
            notes.append("가져오기 못 함(%s) — 있는 것으로" % short(str(e), 80))
    try:
        ref, head = gitlocal.base_ref(path, bool(gh))
    except Exception as e:      # gitlocal.GitError 등
        return fail("기본 가지를 못 찾음(%s)" % type(e).__name__)
    if not head:
        return fail("기본 가지를 못 찾음")
    data, seeded = arch_seed(short_, t, rules, dry)
    if seeded:
        notes.append("기준선 %d건을 장부에 넣음(%s)" % (seeded, archcheck.shown_path(archcheck.baseline_path(short_))))
    led = archcheck.repo_ledger(json.loads(json.dumps(data)), short_)
    day = today(t)
    rd = run_dir("%s-%s" % (rmode, short_), t)
    scope, base, commits, changed = "", None, [], []
    try:
        files = code_files(path, head)
        if not weekly:
            base, rnote = arch_range(path, led.get("commit"), head, t, since_days)
            if rnote:
                notes.append(rnote)
            if base == head:
                return arch_nothing(t, short_, ref, head, day, dry, "새 커밋 없음", notes)
            commits = arch_commits(path, base, head)
            raw = git(["diff", "--name-status", "-z", "--no-renames", base, head], path, binary=True).decode("utf-8", "replace").split("\0")
            for i in range(0, len(raw) - 1, 2):
                stt, name = raw[i], raw[i + 1]
                if name and archcheck.is_code(name, (files.get(name) or (None, None))[1] if stt != "D" else None) and (stt == "D" or name in files):
                    changed.append((stt[:1], name))
            if not changed:
                return arch_nothing(t, short_, ref, head, day, dry, "코드 변경 없음(%d커밋)" % len(commits), notes, commits=commits)
    except GitFail as e:
        return fail(str(e), rd)
    os.makedirs(os.path.join(rd, "input"), exist_ok=True)
    with open(os.path.join(rd, "input", "rules.md"), "w", encoding="utf-8") as f:
        f.write(rules["text"])
    try:
        lines = snapshot(path, files, os.path.join(rd, "repo"))
        if not weekly:
            diff = git(["diff", "--no-color", "--no-ext-diff", "-U3", base, head, "--"] + [n for _, n in changed], path, timeout=180)
            diff = diff[:ARCH_DIFF_FILE_MAX]
            with open(os.path.join(rd, "input", "diff.patch"), "w", encoding="utf-8") as f:
                f.write(diff)
            cut = len(diff) > ARCH_DIFF_IN_PROMPT
            code_commits = [c for c in commits if any(archcheck.is_code(x) for x in c["files"])]     # 코드를 건드린 커밋만(병합 · 문서 커밋은 뺌)
            cl = "\n".join("- %s %s — %s" % (c["short"], short(textutil.mask(c["subject"]), 120),
                                             short(", ".join(x for x in c["files"] if archcheck.is_code(x)), 300))
                           for c in code_commits[:ARCH_COMMITS_IN_PROMPT])
            if len(commits) > len(code_commits[:ARCH_COMMITS_IN_PROMPT]):
                cl += "\n- (그 밖의 커밋 %d개 — 병합 · 문서 · 그림만 바꿈%s)" % (
                    len(commits) - len(code_commits[:ARCH_COMMITS_IN_PROMPT]), " · 코드 커밋 일부도 줄임" if len(code_commits) > ARCH_COMMITS_IN_PROMPT else "")
            scope = """
## 이번 범위 — %s..%s(%d커밋 · 코드 파일 %d개 바뀜)
### 코드를 바꾼 커밋(새것부터)
%s
### 바뀐 코드 파일(A 새로 · M 고침 · D 지움)
%s

## diff(앞 %d자%s)
```diff
%s
```
""" % (base[:7], head[:7], len(commits), len(changed), cl or "(없음)", "\n".join("- %s %s" % x for x in changed[:400]),
       min(len(diff), ARCH_DIFF_IN_PROMPT), " — 잘림, 나머지는 input/diff.patch" if cut else "", textutil.mask(diff[:ARCH_DIFF_IN_PROMPT]))
    except (GitFail, OSError) as e:
        arch_cleanup(rd)
        return fail("코드를 꺼내지 못함(%s)" % short(str(e), 120), rd)
    known = archcheck.known_for(data, short_, limit=150)          # 아는 위반 모두(기준선 포함) — 하루 점검은 바뀐 파일의 것을 먼저
    if not weekly:
        cf = {n for _, n in changed}
        known.sort(key=lambda e: 0 if e.get("file") in cf else 1)
    max_items = st["weeklyMax"] if weekly else st["dailyMax"]
    prompt = arch_prompt(mode, rules, short_, gh, ref, head, known, max_items, scope=scope)
    with open(os.path.join(rd, "prompt.md"), "w", encoding="utf-8") as f:
        f.write(prompt)
    ok, text, meta = claude(prompt, rd, ("Read", "Grep", "Glob"), timeout=ARCH_TIMEOUT[mode], model=st["model"])
    try:
        with open(os.path.join(rd, "claude-answer.json"), "w", encoding="utf-8") as f:
            json.dump({"ok": ok, "meta": meta, "answer": (text or "")[:40000]}, f, ensure_ascii=False, indent=1)
    except OSError:
        pass
    res = json_from(text)
    if not isinstance(res, dict) or not isinstance(res.get("findings"), list):
        arch_cleanup(rd)
        return fail(meta.get("error") or "결과 JSON 이 없음", rd)
    known_fps = {e["fp"] for e in archcheck.known_for(data, short_, limit=100000)}
    fps_now = archcheck.ledger(data)["fps"]
    finds, dropped = [], []
    for raw_f in res["findings"]:
        f_, err = archcheck.clean_finding(raw_f, rules, lines, known=known_fps, short=short_)
        if err:
            dropped.append({"title": short((raw_f or {}).get("title") if isinstance(raw_f, dict) else "", 80), "why": err})
            continue
        f_["repo"] = short_
        f_["identity"] = archcheck.fingerprint(short_, f_["rule"], f_["file"], f_["anchor"])
        # 같은 위반: 모델이 단 V 번호 > 글자 그대로 같은 위반(저장소 · 규칙 · 파일 · 앵커). 새 위반의 번호는 장부에 쓸 때 매긴다
        f_["fp"] = f_["known"] or archcheck.find_identity(data, short_, f_["identity"]) or ""
        if any((x["fp"] or x["identity"]) == (f_["fp"] or f_["identity"]) for x in finds):
            continue
        e = fps_now.get(f_["fp"]) if f_["fp"] else None
        if e:
            f_["vid"] = e.get("vid")
            if e.get("sensitive"):                       # 보안 위반 — 장부의 성격 그대로(모델의 까닭 · 고칠 방향은 버림)
                f_.update(title=e.get("title") or f_["title"], why="", fix="", sensitive=True)
        sha = blame_commit(path, head, f_["file"], f_["line"])
        if sha:
            f_["commit"] = sha
            f_["pr"], f_["commitSubject"] = pr_of(path, sha, head)
        finds.append(f_)
    finds.sort(key=lambda x: archcheck.SEV_RANK[x["severity"]])
    resolved_in = [archcheck.norm_known(x, short_) for x in (res.get("resolved") or []) if isinstance(x, (str, int))] if weekly else []
    overview = textutil.mask(str(res.get("overview") or "")).strip()[:3000] if weekly else ""
    if overview and not dry:
        overview, _ = polish(overview, rd)
    head_date = ""
    try:
        head_date = git(["log", "-1", "--format=%cd", "--date=format:%Y-%m-%d %H:%M", head], path).strip()
    except GitFail:
        pass
    ctx = {"short": short_, "gh": gh, "ref": ref, "head": head, "headDate": head_date, "rules": rules, "lines": lines, "rd": rd,
           "day": day, "base": base, "commits": len(commits), "changed": len(changed), "notes": notes, "dropped": dropped,
           "overview": overview, "resolved": resolved_in, "notes_model": short(textutil.mask(str(res.get("notes") or "")), 300),
           "max": max_items, "meta": meta, "st": st, "view": data}
    if weekly:
        out = arch_apply_weekly(t, finds, ctx, dry)
    else:
        out = arch_apply_daily(t, finds, ctx, dry)
    arch_cleanup(rd)
    out.update(runDir=rd, dropped=dropped, table=arch_table(finds))
    if dry:
        print("\n" + arch_table(finds) + "\n")
        if dropped:
            print("뺀 것: " + " / ".join("%s(%s)" % (d["title"], d["why"]) for d in dropped))
        print(json.dumps({k: v for k, v in out.items() if k != "table"}, ensure_ascii=False, indent=1))
    if out_file:
        with open(out_file, "w", encoding="utf-8") as f:
            json.dump(dict(out, findings=finds), f, ensure_ascii=False, indent=1)
    return 0, out


def arch_seed(short_, t, rules, dry):
    """(기준선) scout/arch-baseline/<약칭>.json 의 이미 아는 위반을 장부에 넣는다(없는 V 번호만) → (장부, 넣은 수).
    dry 면 읽은 사본에만 넣는다(쓰지 않음)."""
    if dry:
        data = scout.load()
        return data, archcheck.seed_baseline(data, short_, t, rules)
    with scout.locked():
        data = scout.load()
        n = archcheck.seed_baseline(data, short_, t, rules)
        if n:
            scout.save(data)
    return data, n


def arch_load(dry):
    """큐 · 장부 읽기 — dry 면 잠금 파일도 만들지 않는다(상태 폴더에 아무것도 쓰지 않음)."""
    if dry:
        return scout.load()
    with scout.locked():
        return scout.load()


def arch_cleanup(rd):
    """회차 폴더의 코드 사본은 지운다(프롬프트 · 답 · diff · 규칙은 남김) — 날마다 수십 MB 가 쌓이지 않게."""
    shutil.rmtree(os.path.join(rd, "repo"), ignore_errors=True)


def arch_nothing(t, short_, ref, head, day, dry, why, notes, commits=()):
    """볼 코드 변경이 없음 — 장부(마지막 점검 커밋 · 날)만 앞으로."""
    note = "%s — %s%s" % (short_, why, (" · " + " · ".join(notes)) if notes else "")
    if dry:
        print("아키텍처 점검: " + note)
        return 0, {"status": "끝", "note": note, "new": [], "known": []}
    with scout.locked():
        data = scout.load()
        archcheck.repo_ledger(data, short_).update(commit=head, ref=ref, at=iso(t), day=day)
        scout.save(data)
    record_run(t, "arch", short_, "끝", [], note=note, key="arch-%s" % short_)
    return 0, {"status": "끝", "note": note, "new": [], "known": []}


def arch_warn(t, short_, mode, items, data, report=None):
    """(v1.16) 새 「높음」 → inbox 에 arch-warn 한 줄(오케스트레이터 watch.sh 가 `change 보드: arch-warn <약칭> — …` 로 보인다)."""
    if not items:
        return
    desc = " / ".join("%s %s" % (i, archcheck.violation_text(data["items"][i].get("arch"))) for i in items[:5])
    result = "아키텍처 경고 — %s 높음 %d건 새로(%s): %s%s — 대시보드 「조사」 칸 아키텍처에서 채택 · 버림" % (
        short_, len(items), "주간 점검" if mode == "weekly" else "하루 점검", desc, " 외" if len(items) > 5 else "")
    line = {"at": iso(t), "kind": "arch-warn", "key": short_, "status": "높음 %d" % len(items), "result": result, "items": items}
    if report:
        line["report"] = report
    queues.append_inbox([line])


def arch_apply_daily(t, finds, ctx, dry):
    short_ = ctx["short"]
    new, known, again, over = [], [], [], []
    if dry:
        fps = archcheck.ledger(ctx["view"])["fps"]
        nxt = archcheck.vid_num(archcheck.next_vid(ctx["view"], short_))
        for f in finds:
            e = fps.get(f["fp"]) if f["fp"] else None
            if not e or e.get("state") == archcheck.FP_GONE:
                if not e:
                    f["vid"] = "V-%02d" % nxt
                    nxt += 1
                f["state"] = "새로(%s)" % f["vid"]
                new.append(f["vid"])
            else:
                f["state"] = "아는 위반 %s(%s)" % (f["vid"], archcheck.FP_STATES_KO.get(e.get("state"), ""))
                known.append(f["vid"])
        note = "%s — 새 %d · 아는 위반 %d · 뺌 %d · %s..%s(%d커밋 · 코드 %d개)%s" % (
            short_, len(new), len(known), len(ctx["dropped"]), (ctx["base"] or "")[:7], ctx["head"][:7], ctx["commits"], ctx["changed"],
            (" · " + " · ".join(ctx["notes"])) if ctx["notes"] else "")
        return {"status": "끝(보기만)", "note": note, "new": new, "known": known}
    with scout.locked():
        data = scout.load()
        fps = archcheck.ledger(data)["fps"]
        for f in finds:
            if f["fp"] and f["fp"] not in fps:           # (읽은 뒤 장부가 바뀐 경우) 글자 그대로 같은 것을 다시 찾음
                f["fp"] = archcheck.find_identity(data, short_, f["identity"]) or ""
            e = fps.get(f["fp"]) if f["fp"] else None
            if e and e.get("state") != archcheck.FP_GONE:
                archcheck.touch_fp(data, f["fp"], f, t, "daily")
                f["state"] = "아는 위반 %s" % e.get("vid")
                known.append(f["fp"])
                continue
            if not e:                                     # 새 위반 — 저장소의 다음 V 번호(기준선 다음부터)
                f["vid"] = archcheck.next_vid(data, short_)
                f["fp"] = archcheck.fp_key(short_, f["vid"])
            if len(new) >= ctx["max"]:
                archcheck.touch_fp(data, f["fp"], f, t, "daily", commit=f.get("commit"), state=archcheck.FP_REPORT)
                f["state"] = "상한 넘음"
                over.append(f["fp"])
                continue
            fields = archcheck.item_fields(f, short_, ctx["gh"], "daily", os.path.basename(ctx["rd"]))
            item = scout.add_item(data, fields, t, log_line="찾음 · %s · 아키텍처 점검(하루 · %s%s)" % (
                scout.stamp(t), short_, " · 다시 나타남" if e else ""))
            le, _ = archcheck.touch_fp(data, f["fp"], f, t, "daily", commit=f.get("commit"), state=archcheck.FP_OPEN)
            le["item"] = item["id"]
            le["items"] = (le.get("items") or []) + [item["id"]]
            f["state"] = item["id"]
            new.append(item["id"])
            if e:
                again.append(item["id"])
        archcheck.repo_ledger(data, short_).update(commit=ctx["head"], ref=ctx["ref"], at=iso(t), day=ctx["day"])
        scout.save(data)
        high = [i for i in new if (data["items"][i].get("arch") or {}).get("severity") == "high"]
        arch_warn(t, short_, "daily", high, data)
    note = "%s — 새 %d(높음 %d%s) · 아는 위반 %d · 뺌 %d%s · %s..%s(%d커밋 · 코드 %d개)%s" % (
        short_, len(new), len(high), (" · 다시 나타남 %d" % len(again)) if again else "", len(known), len(ctx["dropped"]),
        (" · 상한 넘음 %d" % len(over)) if over else "", (ctx["base"] or "")[:7], ctx["head"][:7], ctx["commits"], ctx["changed"],
        (" · " + " · ".join(ctx["notes"])) if ctx["notes"] else "")
    record_run(t, "arch", short_, "끝", new, note=note, meta=ctx["meta"], key="arch-%s" % short_)
    return {"status": "끝", "note": note, "new": new, "known": known, "high": high}


def arch_resolved(ctx, entries, said):
    """이번 주간 점검에서 사라진 아는 위반 — 모델이 resolved 에 단 것, 또는 꼴로 확인되는 것(파일이 없어짐 · 식별자 앵커가 그 파일에 없음).
    → (사라진 것, 다시 확인 못 한 것)."""
    gone, unchecked = [], []
    for e in entries:
        why = ""
        if e["fp"] in said:
            why = "모델이 고쳐졌다고 봄"
        elif archcheck.is_code(e.get("file")) and e.get("file") not in ctx["lines"]:
            why = "파일이 없어짐"
        elif e.get("anchor") and IDENT.match(e["anchor"]):
            try:
                with open(os.path.join(ctx["rd"], "repo", e["file"]), encoding="utf-8", errors="replace") as f:
                    if e["anchor"] not in f.read():
                        why = "함수 이름이 그 파일에 없음"
            except OSError:
                pass
        if why:
            gone.append(dict(e, why=why))
        else:
            unchecked.append(e)
    return gone, unchecked


def arch_apply_weekly(t, finds, ctx, dry):
    short_ = ctx["short"]
    view = json.loads(json.dumps(ctx["view"]))
    fps = archcheck.ledger(view)["fps"]
    prev = (archcheck.ledger(view)["repos"].get(short_) or {}).get("weekly")
    nxt = archcheck.vid_num(archcheck.next_vid(view, short_))
    for f in finds:
        e = fps.get(f["fp"]) if f["fp"] else None
        f["new"] = not e or e.get("state") == archcheck.FP_GONE
        f["state"] = "" if f["new"] else (e or {}).get("state")
        if not e:                                         # 새 위반의 번호(보기 — 쓸 때 장부에서 다시 매김)
            f["vid"] = "V-%02d" % nxt
            f["fp"] = archcheck.fp_key(short_, f["vid"])
            nxt += 1
    found = {f["fp"] for f in finds}
    before = [dict(e, fp=fp) for fp, e in fps.items() if e.get("repo") == short_ and e.get("state") != archcheck.FP_GONE and fp not in found]
    gone, unchecked = arch_resolved(ctx, before, set(ctx["resolved"]))
    c = archcheck.counts(finds)
    delta = ""
    if prev and prev.get("counts"):
        delta = " · 지난주 대비 " + " · ".join("%s %+d" % (archcheck.SEV_KO[s], c[s] - (prev["counts"].get(s) or 0)) for s, _ in archcheck.SEVERITIES)
    st = ctx["st"]
    report_path = os.path.join(rd_or(st["reportsDir"], ctx["rd"], dry), "%s-%s.md" % (short_, ctx["day"]))
    new_items = {}
    high_new = [f for f in finds if f["new"] and f["severity"] == "high"]
    if dry:
        for f in finds:
            f["state"] = "새로" if f["new"] else "그대로(%s)" % archcheck.FP_STATES_KO.get(f["state"], f["state"] or "")
        text = archcheck.render_report(short_, ctx["gh"], ctx["ref"], ctx["head"], ctx["headDate"], ctx["rules"], finds, prev, gone, unchecked,
                                       ctx["overview"], t, items={}, notes=ctx["notes_model"])
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(text)
        note = "%s — 위반 %d(높음 %d · 중간 %d · 낮음 %d · 새로 %d · 사라짐 %d)%s · 보고 %s" % (
            short_, len(finds), c["high"], c["medium"], c["low"], sum(1 for f in finds if f["new"]), len(gone), delta, report_path)
        return {"status": "끝(보기만)", "note": note, "report": report_path, "new": [f["fp"] for f in finds if f["new"]], "known": []}
    with scout.locked():
        data = scout.load()
        led = archcheck.ledger(data)
        for f in finds:                                     # 번호 다시 매김(읽은 뒤 다른 회차가 번호를 썼으면 다음 번호로)
            if f["new"] and f["fp"] not in fps and f["fp"] in led["fps"]:
                f["vid"] = archcheck.next_vid(data, short_)
                f["fp"] = archcheck.fp_key(short_, f["vid"])
        found = {f["fp"] for f in finds}
        for f in finds:                                     # 새 「높음」만 항목으로, 나머지는 보고서 · 장부에만
            e = led["fps"].get(f["fp"])
            if f["new"] and f["severity"] == "high" and len(new_items) < st["weeklyMax"]:
                item = scout.add_item(data, archcheck.item_fields(f, short_, ctx["gh"], "weekly", os.path.basename(ctx["rd"]), report=report_path), t,
                                      log_line="찾음 · %s · 아키텍처 점검(주간 · %s%s)" % (scout.stamp(t), short_, " · 다시 나타남" if e else ""))
                le, _ = archcheck.touch_fp(data, f["fp"], f, t, "weekly", commit=f.get("commit"), state=archcheck.FP_OPEN)
                le["item"] = item["id"]
                le["items"] = (le.get("items") or []) + [item["id"]]
                new_items[f["fp"]] = item["id"]
            else:
                archcheck.touch_fp(data, f["fp"], f, t, "weekly", commit=f.get("commit") if f["new"] else None,
                                   state=archcheck.FP_REPORT if f["new"] else None)
        for e in gone:                                      # 사라진 위반 — 장부 상태 · 열린 항목에 처리 줄
            le = led["fps"].get(e["fp"])
            if le is None:
                continue
            le.update(state=archcheck.FP_GONE, goneAt=iso(t), goneWhy=e["why"])
            it = data["items"].get(le.get("item") or "")
            if it and it.get("status") in scout.OPEN:
                it["log"].append("주간 점검에서 사라짐 · %s · %s" % (scout.stamp(t), e["why"]))
        items_map = {fp: (led["fps"].get(fp) or {}).get("item") for fp in found}
        items_map.update(new_items)
        text = archcheck.render_report(short_, ctx["gh"], ctx["ref"], ctx["head"], ctx["headDate"], ctx["rules"], finds, prev, gone, unchecked,
                                       ctx["overview"], t, items={k: v for k, v in items_map.items() if v}, notes=ctx["notes_model"])
        try:
            os.makedirs(os.path.dirname(report_path), exist_ok=True)
            with open(report_path, "w", encoding="utf-8") as f:
                f.write(text)
        except OSError as e:
            ctx["notes"].append("보고서를 못 씀(%s) — 회차 폴더에" % type(e).__name__)
            report_path = os.path.join(ctx["rd"], os.path.basename(report_path))
            with open(report_path, "w", encoding="utf-8") as f:
                f.write(text)
        # 회차 요약 항목(보고 = 보고서 본문 · 출처 = 보고서 경로) — 지난주 요약이 아직 열려 있으면 이것으로 대신함
        rl = archcheck.repo_ledger(data, short_)
        old = data["items"].get(((rl.get("weekly") or {}).get("item")) or "")
        summary = "%s 저장소 전체를 규칙 %d개로 봤어요 — 위반 %d(높음 %d · 중간 %d · 낮음 %d)%s · 새로 %d · 사라짐 %d.%s" % (
            short_, len(ctx["rules"]["rules"]), len(finds), c["high"], c["medium"], c["low"], delta, sum(1 for f in finds if f["new"]), len(gone),
            ("\n" + ctx["overview"].split("\n")[0][:400]) if ctx["overview"] else "")
        sources = [{"title": "주간 점검 보고 · %s" % archcheck.shown_path(report_path), "url": ""}]
        if ctx["gh"]:
            sources.append({"title": "점검한 커밋 %s" % ctx["head"][:7], "url": archcheck.commit_url(ctx["gh"], ctx["head"])})
        wk = scout.add_item(data, {"kind": archcheck.BRANCH, "title": "주간 아키텍처 점검 — %s %s" % (short_, ctx["day"]), "summary": summary,
                                   "value": "improve", "why": "주간 점검 — 높음 %d · 중간 %d · 낮음 %d%s" % (c["high"], c["medium"], c["low"], delta),
                                   "sources": sources, "run": os.path.basename(ctx["rd"]), "focus": "weekly",
                                   "arch": {"weekly": True, "repo": short_, "counts": c, "report": report_path, "commit": ctx["head"]}},
                            t, state=scout.ST_REPORT, log_line="찾음 · %s · 아키텍처 점검(주간 · %s)" % (scout.stamp(t), short_))
        wk["report"] = textutil.truncate_cell(text, scout.CELL_MAX)
        wk["reportAt"] = iso(t)
        wk["log"].append("보고 · %s · 주간 점검 보고서 %s" % (scout.stamp(t), archcheck.shown_path(report_path)))
        if old and old.get("status") in scout.OPEN:
            old.update(status=scout.ST_DROP, closedAt=iso(t), drop={"at": iso(t), "by": "조사 에이전트", "reason": "other", "note": "다음 주 점검 %s 로 대신함" % wk["id"]})
            old["log"].append("버림 · %s · 조사 에이전트 · 까닭: 기타 — 다음 주 점검 %s 로 대신함" % (scout.stamp(t), wk["id"]))
        rl["weekly"] = {"week": archcheck.week_of(t), "day": ctx["day"], "at": iso(t), "commit": ctx["head"], "report": report_path, "item": wk["id"],
                        "counts": c, "fps": sorted(found)}
        scout.save(data)
        high_ids = [new_items[f["fp"]] for f in high_new if f["fp"] in new_items]
        arch_warn(t, short_, "weekly", high_ids, data, report=report_path)
    for f in finds:
        f["state"] = new_items.get(f["fp"]) or ("새로(보고서)" if f["new"] else "그대로")
    note = "%s — 위반 %d(높음 %d · 중간 %d · 낮음 %d)%s · 새로 %d(항목 %d) · 사라짐 %d · 다시 확인 못 함 %d · 보고 %s%s" % (
        short_, len(finds), c["high"], c["medium"], c["low"], delta, sum(1 for f in finds if f["new"]), len(new_items), len(gone), len(unchecked),
        archcheck.shown_path(report_path), (" · " + " · ".join(ctx["notes"])) if ctx["notes"] else "")
    items = [wk["id"]] + list(new_items.values())
    record_run(t, "arch-weekly", short_, "끝", items, note=note, meta=ctx["meta"], key="arch-weekly-%s" % short_)
    return {"status": "끝", "note": note, "report": report_path, "new": list(new_items.values()), "item": wk["id"], "high": high_ids,
            "gone": [e["fp"] for e in gone], "unchecked": [e["fp"] for e in unchecked]}


def rd_or(reports_dir, rd, dry):
    return rd if dry else reports_dir


def arch_tick(t):
    """05시대 회차: 규칙 파일이 있는 저장소마다 하루 점검(그날 한 번) · 주간 점검(정한 요일 또는 그 뒤 첫 회차 — 주에 한 번)."""
    st = archcheck.settings()
    if not st["on"]:
        return 0
    try:
        repos = archcheck.repos_to_check(config.load_repos(), st)
    except (OSError, ValueError) as e:
        log("아키텍처 점검 — 등록 저장소를 못 읽음(%s)" % type(e).__name__)
        return 1
    code = 0
    for r in repos:
        with scout.locked():
            data = scout.load()
        if not archcheck.daily_done(data, r["short"], today(t)):
            c, _ = run_arch(t, r["short"])
            code = code or c
        with scout.locked():
            data = scout.load()
        if archcheck.weekly_due(data, r["short"], t, st["weeklyDay"]):
            c, _ = run_arch(t, r["short"], weekly=True)
            code = code or c
    return code


# ---- 상태 · plist -----------------------------------------------------------------------------------

def status():
    with scout.locked():
        d = scout.load()
    n = {}
    for it in d["items"].values():
        n[it.get("status")] = n.get(it.get("status"), 0) + 1
    print("항목: " + (" · ".join("%s %d" % (s, n[s]) for s in scout.STATES if n.get(s)) or "없음"))
    p = scout.daily_plan(d, now_ts(), hour=DAILY_HOUR)            # (2026-12-20) 하루 조사 빈도 — 밀린 조사가 쌓이면 주 1회
    arch_open = sum(1 for it in d["items"].values() if it.get("status") in scout.OPEN and it.get("kind") == "arch")
    print("하루 조사: %s" % cadence_text(p))
    print("  밀린 조사(열린 것 · 아키텍처 빼고): %s%s" % (" · ".join("%s %d" % (s, p["counts"][s]) for s in scout.OPEN if p["counts"].get(s)) or "없음",
                                               " · 아키텍처 %d개는 세지 않음" % arch_open if arch_open else ""))
    sk = d.get("dailySkip") if isinstance(d.get("dailySkip"), dict) else {}
    if sk.get("day"):
        print("  마지막으로 건너뛴 날: %s(밀린 조사 %s개)" % (sk.get("day"), sk.get("backlog")))
    g = d.get("gemini") or {}
    print("Gemini: %s 에 %s건 · 마지막 %s" % (g.get("day") or "-", g.get("used", 0), json.dumps(g.get("last") or {}, ensure_ascii=False)))
    for r in (d.get("runs") or [])[-5:]:
        print("회차: %s %s %s — %s" % (r.get("at"), r.get("mode"), r.get("status"), r.get("note")))
    print("장부: %d줄" % len(d.get("seen") or []))
    ar = archcheck.ledger(d)
    for k, v in sorted(ar["repos"].items()):            # (v1.16) 아키텍처 점검
        w = v.get("weekly") or {}
        print("아키텍처 %s: 하루 %s(%s) · 주간 %s %s" % (k, v.get("day") or "-", (v.get("commit") or "")[:7], w.get("day") or "-",
                                                  " · ".join("%s %d" % (archcheck.SEV_KO[s], (w.get("counts") or {}).get(s, 0)) for s, _ in archcheck.SEVERITIES)))
    if ar["fps"]:
        n = {}
        for e in ar["fps"].values():
            n[e.get("state")] = n.get(e.get("state"), 0) + 1
        print("아키텍처 지문: " + " · ".join("%s %d" % (archcheck.FP_STATES_KO.get(k, k), v) for k, v in sorted(n.items())))
    return 0


def plist_bytes(board=BOARD):
    """launchd 작업 — 매시 정각(StartCalendarInterval Minute 0) `run.py tick`. 하루 조사는 05시대 첫 회차만, 맥이 꺼져 있으면 그날은 건너뜀.
    (2026-12-20) 주 1회로 줄었는지는 tick 이 회차마다 정한다(plist 는 그대로)."""
    out = os.path.join(config.STATE_DIR, "scout.out")
    return plistlib.dumps({
        "Label": scout.LABEL,
        "ProgramArguments": ["/usr/bin/python3", os.path.join(board, "tools", "scout", "run.py"), "tick"],
        "StartCalendarInterval": {"Minute": 0},
        "RunAtLoad": False,
        "ProcessType": "Background",
        "LowPriorityIO": True,
        "Nice": 5,
        "StandardOutPath": out,
        "StandardErrorPath": out,
        "WorkingDirectory": os.path.join(config.STATE_DIR),
        "EnvironmentVariables": {"PATH": "/opt/homebrew/bin:/usr/local/bin:%s:/usr/bin:/bin:/usr/sbin:/sbin" % os.path.expanduser("~/.local/bin"),
                                 "LANG": "ko_KR.UTF-8"},
    })


# ---- 들머리 -----------------------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(prog="run.py", description="(change 보드 v1.14) 조사 에이전트 한 회차",
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split("\n\n", 1)[0])
    ap.add_argument("mode", nargs="?", default=None, choices=("tick", "daily", "deepen", "arch", "status", "plist"))
    ap.add_argument("--now", action="store_true", help="곧장 조사(--input 필요)")
    ap.add_argument("--input", help="곧장 조사할 파일 경로 또는 URL")
    ap.add_argument("--note", default="", help="사람 말(곧장 조사)")
    ap.add_argument("--focus", choices=[k for k, _ in FOCI], help="하루 조사의 깊게 볼 갈래(기본: 날마다 돌아감)")
    ap.add_argument("--max", type=int, default=MAX_ITEMS, help="하루 새 항목 상한(기본 5)")
    ap.add_argument("--id", help="추가 조사할 번호")
    ap.add_argument("--limit", type=int, default=DEEPEN_LIMIT, help="한 회차 추가 조사 수(기본 2)")
    ap.add_argument("--no-gemini", action="store_true", help="Gemini Deep Research 를 쓰지 않음")
    ap.add_argument("--no-queue", action="store_true", help="(daily) 큐 · 장부에 넣지 않고 후보 JSON 만")
    ap.add_argument("--only", action="store_true", help="(daily) --focus 갈래만(다른 갈래는 보지 않음)")
    ap.add_argument("--out", help="(daily --no-queue · arch) 결과 JSON 을 쓸 파일")
    ap.add_argument("--repo", default="notes", help="(arch) 점검할 저장소 약칭(기본 notes — 규칙 파일 scout/arch-rules/<약칭>.md)")
    ap.add_argument("--weekly", action="store_true", help="(arch) 주간 점검(저장소 전체 · 보고서)")
    ap.add_argument("--since-days", type=int, help="(arch 하루) 장부 대신 최근 N일의 변경을 본다")
    ap.add_argument("--dry", action="store_true", help="(arch) 큐 · 장부 · 로그 · inbox 에 쓰지 않고 결과 표만(가져오기도 안 함)")
    a = ap.parse_args(argv)
    if a.now and a.mode:
        ap.error("--now 는 종류 없이(run.py --now --input …)")
    if a.now and not a.input:
        ap.error("--now 는 --input <파일 | URL> 이 필요")
    mode = "now" if a.now else (a.mode or "tick")
    if mode == "status":
        return status()
    if mode == "plist":
        sys.stdout.buffer.write(plist_bytes())
        return 0
    if a.max < 1 or a.max > MAX_ITEMS:
        ap.error("--max 는 1~%d" % MAX_ITEMS)
    t = now_ts()
    use_g = not a.no_gemini
    if mode == "arch" and a.dry:                       # (v1.16) 보기만 — 회차 잠금도 잡지 않는다(상태 폴더에 아무것도 쓰지 않음)
        code, _ = run_arch(t, a.repo, weekly=a.weekly, dry=True, since_days=a.since_days, out_file=a.out)
        return code
    try:
        with RunLock(wait=7200 if mode == "now" else 0):
            if mode == "now":
                code, _ = run_now(t, a.input, a.note, use_gemini=use_g)
            elif mode == "daily":
                code, _ = run_daily(t, focus=a.focus, max_items=a.max, use_gemini=use_g, queue=not a.no_queue, out_file=a.out, only=a.only)
            elif mode == "deepen":
                code, _ = run_deepen(t, item_id=a.id, limit=a.limit, use_gemini=use_g)
            elif mode == "arch":
                code, _ = run_arch(t, a.repo, weekly=a.weekly, since_days=a.since_days, out_file=a.out)
            else:
                code = run_tick(t, use_gemini=use_g)
    except Busy:
        print("앞 회차가 아직 도는 중 — 건너뜀", file=sys.stderr)
        return 3
    return code


if __name__ == "__main__":
    sys.exit(main())
