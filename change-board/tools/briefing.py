#!/usr/bin/env python3
"""주간 보고 — 한가할 때 큐카드를 미리 써 둔다. 보는 곳은 AI CTO 화면의 「주간 보고」(voice/web/briefing.js).

  briefing.py status                지금 한가한지 · 일마다 준비됐는지 · 지난 하루에 쓴 모델 비용
  briefing.py tick                  한가하면 한 가지만 하고 끝난다: 차례 짜기, 큐카드 하나 쓰기, 읽은 소리 몇 개 받아 두기(launchd 가 5분마다 부른다)
  briefing.py plan                  차례를 지금 다시 짠다
  briefing.py make [key…] [--jobs N]   한가한지 보지 않고 지금 쓴다(N 개씩 나란히)
  briefing.py text [key…]           써 둔 글을 발표할 순서로 보인다
  briefing.py install [--dry-run]   launchd 에 올린다(5분마다 tick)        끄기: briefing.py uninstall

한가함: 보고를 보는 사람이 없고, tools/congestion.py 가 보는 밀림과 붐비는 잠금이 없고, 컴퓨터 부하가 코어 수 아래일 때(Windows 는 부하를 볼 수 없어 뺀다). 렌더 자리는 쓰지 않는다.
하루 모델 비용 한도: 환경 변수 BRIEFING_DAILY_USD(기본 5달러). 한도에 닿으면 저절로 쓰는 것은 다음 날까지 쉰다.
종료 코드: 0 됨 · 1 쓰지 못한 것이 있음 · 3 다른 briefing.py 가 쓰는 중.
"""
import argparse
import importlib.util
import os
import plistlib
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "collector"))
from changeboard import briefing as b, briefmake as mk, briefvoice as bv, config, filelock, scheduler, values  # noqa: E402

LABEL = "local.changeboard.briefing"
EVERY = 300
VOICE_EACH = 12                 # 한 번에 받아 두는 문장 수(문장 하나에 몇 초)


def say(s):
    print(s, flush=True)


# ---- 한가한가 -------------------------------------------------------------------------------------------

def _congestion():
    spec = importlib.util.spec_from_file_location("congestion", os.path.join(HERE, "congestion.py"))
    cg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cg)
    return cg


def rendering():
    """누가 영상을 굽는 중인가(render 잠금) — 그동안에는 목소리 서버에 미리 읽히지 않는다(같은 GPU 를 나눠 써 둘 다 느려진다)."""
    rw = _congestion()._rw()
    return bool(rw.locks(rw.procs())["held"].get("render"))


def crowd():
    """지금 밀린 것(이름들) — congestion.py 의 눈으로."""
    cg = _congestion()
    vals, rw, now = values.load()["values"], cg._rw(), time.time()
    ps = rw.procs()
    keys = [k for k, e in vals.items() if "/" in k and e.get("stage") not in (values.DONE, values.DROPPED)]
    state = cg.gather(ps, rw.locks(ps)["held"], rw.cwds([p["pid"] for p in ps if "reclock.sh run" in p["cmd"]]), vals, keys, now)
    changes = (b.read_json(config.SNAPSHOT_FILE, {}) or {}).get("changes") or []
    return cg.signs(state, cg.lagging(changes, cg.estimates(), vals, now))


def load():
    """컴퓨터 부하(1분 평균). Windows 에는 이 값이 없어 None — 그때는 부하를 빼고 보는 사람 · 밀린 일만 본다."""
    f = getattr(os, "getloadavg", None)
    return f()[0] if f else None


def overloaded():
    return (load() or 0) > (os.cpu_count() or 8)


def busy(now=None):
    """지금 쓰지 않을 까닭(한가하면 빈 글)."""
    now = now or time.time()
    if b.watching(now):
        return "보고를 보는 사람이 있음"
    if overloaded():
        return "컴퓨터가 바쁨(부하 %.0f)" % load()
    late = crowd()
    return "작업 밀림: " + " · ".join(late) if late else ""


# ---- 명령 ----------------------------------------------------------------------------------------------

def replan(book, force=False):
    why = "부탁받음" if force else mk.plan_due(book.open_items(), b.load_plan(), book.now)
    if not why:
        return False
    wait = "" if force else mk.plan_wait(book.now)
    if wait:
        say(wait)
        return False
    say("차례를 짭니다 — %s" % why)
    mk.make_plan(book.open_items(), book.now, say)
    book.save()
    return True


def warm(book):
    """발표할 문장을 목소리 서버에 미리 읽혀 둔다 — 서버가 떠 있을 때만 몇 개씩. 이 맥이 바쁘면 그 자리에서 읽는 데 몇십 초가 걸려 발표가 끊기기 때문이다."""
    if not bv.alive() or rendering():
        return 0
    n = 0
    for text, prv in mk.lines_ahead(book):
        if n >= VOICE_EACH or b.watching(time.time()) or overloaded():
            break
        if not os.path.isfile(bv.path_of(text, prv)):
            try:
                bv.speak(text, prv)
            except bv.NoVoice as e:
                say(str(e))
                break
            n += 1
    return n


def tidy(now):
    """오래된 소리(21일)와 모델에 묻고 답한 글(30일)을 지운다."""
    bv.prune(now)
    mk.prune_runs(now)


def tick():
    """한가하면 한 가지만 한다: 차례 → 큰 일의 큐카드 하나 → 읽은 소리 몇 개."""
    now = time.time()
    why = busy(now)
    if why:
        say("쉼 — %s" % why)
        return 0
    tidy(now)
    book = mk.Book(now)
    if mk.used(now) >= mk.daily_usd():
        say("글은 쉼 — 지난 하루의 모델 비용이 한도($%.0f)에 닿음" % mk.daily_usd())
    else:
        try:
            if replan(book):
                mk.make(book, limit=0, log=say)
                return 0
        except mk.Fail as e:
            say(str(e))
            return 1
        todo = [c["key"] for _, c, _ in book.todo()[:1]]
        if todo or book.edges():
            return 0 if set(todo) <= set(mk.make(book, limit=1, log=say)) else 1
    n = warm(book)
    book.save()
    say("읽은 소리 %d개 받아 둠" % n if n else "모두 준비됨")
    return 0


def make(keys, jobs):
    book = mk.Book(time.time())
    if not keys:
        try:
            replan(book)
        except mk.Fail as e:
            say("%s — 비즈니스 가치 차례로 씁니다" % e)
    want = [c["key"] for _, c, _ in book.todo(keys, force=True)]
    say("쓸 큐카드 %d개: %s" % (len(want), ", ".join(want) or "없음"))
    made = mk.make(book, jobs=jobs, only=keys, force=True, log=say)
    tidy(time.time())
    say("씀 %d개 · 지난 하루 모델 비용 $%.2f" % (len(made), mk.used(time.time())))
    return 0 if set(want) <= set(made) else 1


def status():
    now = time.time()
    why = busy(now)
    book = mk.Book(now)
    plan = b.load_plan()
    say("지금: %s" % (why and "쉼 — " + why or "한가함"))
    say("차례: %s%s" % ("%s 에 짬" % plan["at"][5:16].replace("T", " ") if plan else "아직 안 짬", " · 다시 짤 까닭 — " + mk.plan_due(book.open_items(), plan, now) if mk.plan_due(book.open_items(), plan, now) else ""))
    for i, c in book.cards():
        m = book.material(c)
        have = b.now_of(c["key"], c["private"]).get("fp")
        st = "준비됨" if have == m["fp"] else "바뀜 — 다시 쓸 차례" if have else "아직"
        bad = mk.failed(c["key"], m["fp"], c["private"], now)
        say("  %d. BV %s %s%s — %s%s" % (i + 1, c["bv"], c["key"], " (비공개)" if c["private"] else "", st, " · " + bad if bad else ""))
    say("목소리 서버: %s" % ("떠 있음" if bv.alive() else "꺼져 있음 — 자막으로만 보임"))
    say("모델 비용: 지난 하루 $%.2f / 한도 $%.0f · 말 알아듣기 $%.3f(한도와 따로)" % (mk.used(now), mk.daily_usd(), mk.used(now, talk=True)))
    say("자동 실행: %s" % ("올라 있음" if os.path.exists(scheduler.plist_path(LABEL)) else "꺼져 있음(briefing.py install 로 켬)"))
    return 0


def text(keys):
    book = mk.Book(time.time())
    rows = [(b.OPEN, False)] + [(c["key"], c["private"]) for _, c in book.cards()] + [(b.REST, False), (b.CLOSE, False)]
    for key, prv in rows:
        p = b.load_card(key, b.now_of(key, prv).get("fp"), prv)
        if (keys and key not in keys) or not p:
            continue
        say("\n# %s — %s\n  %s" % (key, p["title"], p["line"]))
        for name, lv in p["levels"].items():
            say("  [%s] %.0f초 · 항목 %s" % (name, sum(b.cap_secs(x["say"]) for x in lv["beats"]), " / ".join(lv["points"]) or "-"))
            for x in lv["beats"]:
                at = lv["shows"][x["show"]] if x.get("show") is not None and lv["shows"] else None
                say("    %s%s %s%s" % ("*" if x["core"] else " ", x["id"], x["cap"], "   ← %s %d~%d초" % (at["video"], at["from"], at["to"]) if at else ""))
    return 0


def plist():
    return {"Label": LABEL, "ProgramArguments": [scheduler.python_exe("launchd"), "-W", "ignore", os.path.abspath(__file__), "tick"], "StartInterval": EVERY, "RunAtLoad": False, "ProcessType": "Background", "Nice": 15,
            "LowPriorityIO": True, "WorkingDirectory": os.path.dirname(HERE), "StandardOutPath": os.path.join(config.STATE_DIR, "briefing.out"), "StandardErrorPath": os.path.join(config.STATE_DIR, "briefing.out"),
            "EnvironmentVariables": scheduler.job_env("launchd")}


def install(dry):
    data, p = plistlib.dumps(plist()), scheduler.plist_path(LABEL)
    if dry:
        say("# %s\n%s" % (p, data.decode()))
        return 0
    if sys.platform != "darwin":
        say("launchd 는 맥에만 있습니다. 다른 운영체제에서는 cron 등으로 5분마다 「briefing.py tick」을 부르세요.")
        return 1
    os.makedirs(os.path.dirname(p), exist_ok=True)
    dom = "gui/%d" % os.getuid()
    subprocess.run(["launchctl", "bootout", "%s/%s" % (dom, LABEL)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    with open(p, "wb") as f:
        f.write(data)
    r = subprocess.run(["launchctl", "bootstrap", dom, p], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    say("올림: %s (5분마다 한가한지 보고 하나씩) · 끄기: briefing.py uninstall" % LABEL if r.returncode == 0 else "올리기 실패: %s" % r.stderr.strip())
    return 0 if r.returncode == 0 else 1


def uninstall():
    if sys.platform != "darwin":
        say("launchd 는 맥에만 있습니다. cron 등에 넣은 「briefing.py tick」 줄을 지우세요.")
        return 1
    subprocess.run(["launchctl", "bootout", "gui/%d/%s" % (os.getuid(), LABEL)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    p = scheduler.plist_path(LABEL)
    if os.path.exists(p):
        os.unlink(p)
    say("내림: %s (써 둔 보고는 그대로 있음)" % LABEL)
    return 0


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("cmd", choices=("status", "tick", "plan", "make", "text", "install", "uninstall"))
    a.add_argument("keys", nargs="*")
    a.add_argument("--jobs", type=int, default=2)
    a.add_argument("--dry-run", action="store_true")
    o = a.parse_args(argv)
    sys.path.append(mk.VOICE)
    from voicefront import wsenv                # 작업 공간 .env 의 VOICE_* 줄(받아도 되는 채널 · 목소리 서버)
    wsenv.apply()
    os.environ.setdefault("VOICE_PERSONA_TTS_URL", bv.DEFAULT)
    if o.cmd == "status":
        return status()
    if o.cmd == "text":
        return text(o.keys)
    if o.cmd == "install":
        return install(o.dry_run)
    if o.cmd == "uninstall":
        return uninstall()
    os.makedirs(b.root(), mode=0o700, exist_ok=True)
    try:
        with filelock.held(os.path.join(b.root(), "make.lock"), blocking=False):
            if o.cmd == "tick":
                return tick()
            if o.cmd == "make":
                return make(o.keys, o.jobs)
            replan(mk.Book(time.time()), force=True)
            return 0
    except BlockingIOError:
        say("다른 briefing.py 가 쓰는 중입니다")
        return 3
    except mk.Fail as e:
        say(str(e))
        return 1


if __name__ == "__main__":
    sys.exit(main())
