#!/usr/bin/env python3
"""붐비는 자리(잠금)와 기다리는 일을 BV 와 함께 보인다 — 오케스트레이터가 무엇을 건너뛰고 무엇을 먼저 할지 정하는 자료(2026-12-30 PO).

    congestion.py            지금의 표(「구현 중」의 밀린 일 · 누가 잡고, 누가 얼마나 기다리는지, 그 일의 BV)
    congestion.py --watch    감시용: 「구현 중」이 밀렸거나 자리가 붐빌 때만 한 줄. 같은 사정은 30분에 한 번만
    congestion.py --bv <key> 그 change 의 BV 숫자만(잠금의 RECLOCK_BV 에 넣는 값)

읽기만 한다. 건너뛸지는 여기서 정하지 않는다 — 꼭 필요한 일인지는 오케스트레이터가 판단한다(스킬 「붐비면 BV 순서로」).
"""
import argparse
import importlib.util
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "collector"))
from changeboard import config, values  # noqa: E402
from changeboard.core import to_epoch  # noqa: E402

MANY, LONG = 3, 1800          # 기다리는 일이 셋 이상이거나 30분 넘게 기다리면 붐빈다
QUIET = 1800                  # 감시 줄을 되풀이하지 않는 시간(초)
PILED, IDLE, LIMIT = 3, 1800, 3 * 3600   # 밀린 일이 셋 이상이면 알림 · 30분 움직임 없음 · 예상이 없는 일은 3시간
NAMES = {"rec": "화면 시험 · 녹화", "test": "화면 없는 시험", "render": "렌더 · 목소리", "upload": "올리기"}


RW = os.path.join(HERE, "resource-watch.py")


class NoLocks:
    """잠금을 보는 도구(resource-watch.py)가 없는 판 — 잠금은 빈 것으로 두고 「구현 중」의 밀림만 본다."""
    procs = staticmethod(lambda: [])
    locks = staticmethod(lambda ps: {"held": {}})
    cwds = staticmethod(lambda pids: {})
    waiting_at = staticmethod(lambda: {})


def _rw():
    if not os.path.isfile(RW):
        return NoLocks
    spec = importlib.util.spec_from_file_location("resource_watch", RW)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def seconds(et):
    """ps 의 etime([[일-]시:]분:초) → 초."""
    day, _, rest = et.rpartition("-")
    n = 0
    for p in rest.split(":"):
        n = n * 60 + int(p)
    return n + int(day or 0) * 86400


def lock_of(cmd, env):
    """기다리는 셸이 어느 잠금을 바라는지. 환경 변수라 명령줄에 없으면 부모 셸의 명령에서 본다."""
    m = re.search(r"RECLOCK_LOCK=(\w+)", env + " " + cmd)
    return m.group(1) if m else "rec"


def key_of(text, keys):
    """잠금 이름 · 명령 · 작업 폴더에 적힌 change 이름 → key. 가장 긴 이름이 먼저. 없으면 None(모름)."""
    hit = [k for k in keys if k.split("/", 1)[1] in text]
    if hit:
        return max(hit, key=len)
    head = "-".join(text.split(" ", 1)[0].split("-")[:2])      # 줄여 쓴 잠금 이름(human-review-ui) — 앞 두 마디로 시작하는 change 가 하나뿐일 때만
    near = [k for k in keys if "-" in head and k.split("/", 1)[1].startswith(head)]
    return near[0] if len(near) == 1 else None


def bv_of(key, vals):
    s = values.current(vals.get(key) or {})[0] if key else None
    return values.bv(s) if s else None


def gather(ps, held, cwds, vals, keys, now, at=None):
    """→ {잠금: {"held": 행 또는 None, "wait": [행…], "also": [함께 잡은 행…](자리가 여럿인 잠금만)}}. at = {기다리는 pid: 잠금}(이름표).
    행 = {name, key, bv, sec}. 기다리는 일은 BV 높은 순, 같으면 오래 기다린 순."""
    by = {p["pid"]: p for p in ps}
    out = {n.split(".")[0]: {"held": None, "wait": []} for n in held}      # test.1 · test.2 … 는 test 하나로 모은다

    def row(name, pid, sec):
        p = by.get(pid) or {"cmd": "", "ppid": 0}
        up = by.get(p["ppid"]) or {"cmd": ""}
        k = key_of(" ".join([name, p["cmd"], up["cmd"], cwds.get(pid) or ""]), keys)
        return {"name": name, "key": k, "bv": bv_of(k, vals), "sec": sec}

    holders = set()
    for n, h in sorted(held.items()):
        if h:
            holders.add(h["pid"])
            r, o = row(h["name"], h["pid"], max(0, int(now - h["since"]))), out[n.split(".")[0]]
            if o["held"]:
                o.setdefault("also", []).append(r)
            else:
                o["held"] = r
    for p in ps:
        m = re.search(r"reclock\.sh run (\S+)", p["cmd"])
        if not m or p["pid"] in holders or not p["cmd"].split()[0].endswith("bash") or " -c " in p["cmd"].split("reclock.sh")[0]:
            continue
        n = (at or {}).get(p["pid"]) or lock_of(p["cmd"], (by.get(p["ppid"]) or {"cmd": ""})["cmd"])
        out.setdefault(n, {"held": None, "wait": []})["wait"].append(row(m.group(1), p["pid"], seconds(p["et"])))
    for v in out.values():
        v["wait"].sort(key=lambda r: (-(r["bv"] if r["bv"] is not None else -1), -r["sec"]))
    return out


def estimates():
    """{key: 예상의 긴 쪽(초)}. 장부가 없거나 예상을 못 낸 일은 빠진다."""
    try:
        with open(os.path.join(config.STATE_DIR, "effort.json")) as h:
            d = json.load(h).get("changes") or {}
    except (OSError, ValueError):
        return {}
    return {k: e["estimate"]["hi"] * 60 for k, e in d.items() if (e.get("estimate") or {}).get("hi")}


def lagging(changes, est, vals, now):
    """「구현 중」인데 예상(긴 쪽)을 넘겼거나 30분 넘게 움직임이 없는 일. 보류 · 앞 작업을 기다리는 일은 뺀다. BV 높은 순."""
    out = []
    for c in changes:
        if c.get("stage") != "구현 중" or c.get("hold") or any(w.get("mode") == "wait" for w in c.get("waits") or []):
            continue
        began = to_epoch(c.get("createdAt"))
        if not began:
            continue
        last = to_epoch((c.get("progress") or {}).get("lastAt")) or began
        age, idle = now - began, now - last
        if age > (est.get(c["key"]) or LIMIT) or idle > IDLE:
            out.append({"key": c["key"], "name": c["key"], "bv": bv_of(c["key"], vals), "sec": int(age), "idle": int(idle)})
    out.sort(key=lambda r: (-(r["bv"] if r["bv"] is not None else -1), -r["sec"]))
    return out


def crowded(v):
    return len(v["wait"]) >= MANY or any(r["sec"] >= LONG for r in v["wait"])


def say(r):
    return "%s(BV %s · %d분)" % (r["key"] or r["name"], "모름" if r["bv"] is None else r["bv"], r["sec"] // 60)


def holding(v):
    return " · ".join(say(r) for r in [v["held"]] + v.get("also", [])) if v["held"] else "없음"


def line(state, late=()):
    """밀린 일과 붐비는 잠금만 한 줄로. 없으면 빈 글."""
    parts = []
    if len(late) >= PILED:
        parts.append("「구현 중」 밀림 %d건 — %s" % (len(late), ", ".join(say(r) for r in late[:10])))
    for n, v in sorted(state.items(), key=lambda x: -len(x[1]["wait"])):
        if crowded(v):
            parts.append("%s: 잡음 %s, 기다림 %d건 — %s" % (NAMES.get(n, n), holding(v), len(v["wait"]),
                                                       ", ".join(say(r) for r in v["wait"][:8]) + (" …" if len(v["wait"]) > 8 else "")))
    return "작업 밀림: " + " / ".join(parts) if parts else ""


def signs(state, late=()):
    return sorted([n for n, v in state.items() if crowded(v)] + (["밀림"] if len(late) >= PILED else []))


def fresh(state, memo, now, late=()):
    """감시 줄을 낼지: 붐비는 잠금 · 밀림이 새로 생겼거나 지난 알림 뒤 QUIET 가 지났을 때."""
    names = signs(state, late)
    if not names:
        return False
    return bool(set(names) - set(memo.get("names") or [])) or now - (memo.get("at") or 0) >= QUIET


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--watch", action="store_true")
    a.add_argument("--bv")
    o = a.parse_args()
    vals = values.load()["values"]
    if o.bv:
        b = bv_of(o.bv, vals)
        if b is None:
            sys.exit("BV 를 모름: %s" % o.bv)
        print(b)
        return
    rw = _rw()
    ps = rw.procs()
    held = rw.locks(ps)["held"]
    pids = [p["pid"] for p in ps if "reclock.sh run" in p["cmd"]]
    keys = [k for k, e in vals.items() if "/" in k and e.get("stage") not in (values.DONE, values.DROPPED)]
    state = gather(ps, held, rw.cwds(pids), vals, keys, time.time(), rw.waiting_at())
    try:
        with open(os.path.join(config.STATE_DIR, "snapshot.json")) as h:
            changes = json.load(h).get("changes") or []
    except (OSError, ValueError):
        changes = []
    late = lagging(changes, estimates(), vals, time.time())
    if o.watch:
        f = os.path.join(config.STATE_DIR, "congestion.json")
        try:
            with open(f) as h:
                memo = json.load(h)
        except (OSError, ValueError):
            memo = {}
        if fresh(state, memo, time.time(), late):
            print(line(state, late), flush=True)
            with open(f + ".tmp", "w") as h:
                json.dump({"at": time.time(), "names": signs(state, late)}, h)
            os.replace(f + ".tmp", f)
        return
    print("「구현 중」인데 늦은 일 %d건%s" % (len(late), " (밀림)" if len(late) >= PILED else ""))
    for r in late:
        print("  %s · 마지막 움직임 %d분 전" % (say(r), r["idle"] // 60))
    for n, v in sorted(state.items()):
        print("%s%s — 잡음: %s" % (NAMES.get(n, n), " (붐빔)" if crowded(v) else "", holding(v)))
        for r in v["wait"]:
            print("  기다림 %s · 잠금 이름 %s" % (say(r), r["name"]))


if __name__ == "__main__":
    main()
