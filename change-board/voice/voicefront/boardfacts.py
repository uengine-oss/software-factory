"""말로 답할 때 쓰는 보드 사실 — 만든 가치 · 답할 물음 · 기다림 · 진행 상황. 읽기만.

숫자와 규칙은 대시보드 · 수집기와 같은 것을 쓴다: 가치는 스냅숏 values(시트 「가치」)를 대시보드 values.js `sums` 와 같은 셈으로 더하고
(tests/test_boardfacts.py 가 같은 자료로 node 의 values.js 와 견준다), 물음의 추천 · 마감 · 되돌리기 어려움은 수집기 questions,
기다림의 말은 수집기 waits 에 있는 함수를 그대로 부른다. 사람 말의 뜻은 판단하지 않는다(어느 도구를 부를지는 모델이 고른다).
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

from . import collector_path  # noqa: F401
from changeboard import questions, roles, values as cb_values, waits as cb_waits  # noqa: E402
from changeboard.core import KST, to_epoch  # noqa: E402
from changeboard.progress import PLAN_LABEL  # noqa: E402

ITEM_KO = dict(cb_values.ITEMS)
NOBODY = "참여자 모름"  # values.js 와 같은 이름
WEEK = 7 * 86400
_JS_INT = re.compile(r"\d{1,2}")


def _score(row: dict) -> dict | None:
    s = {}
    for k, name in cb_values.ITEMS:
        v = str(row.get(name) if row.get(name) is not None else "").strip()
        if not _JS_INT.fullmatch(v) or int(v) not in cb_values.FIB:
            return None
        s[k] = int(v)
    return s


def _people(cell: Any) -> dict[str, float]:
    out: dict[str, float] = {}
    for line in str(cell or "").splitlines():
        name, sep, w = line.strip().rpartition(" · ")
        try:
            n = float(w)
        except ValueError:
            continue
        if sep and name and n > 0:
            out[name] = n
    return out


def value_rows(snap: dict | None) -> list[dict] | None:
    """스냅숏 values → 셀 수 있는 꼴. 칸이 아예 없으면(옛 수집기) None."""
    rows = (snap or {}).get("values")
    if not isinstance(rows, list):
        return None
    out = []
    for r in rows:
        if not isinstance(r, dict) or not str(r.get("key") or "").strip():
            continue
        s = _score(r)
        key = str(r["key"]).strip()
        out.append({"key": key, "repo": str(r.get("저장소") or "").strip() or key.split("/")[0], "title": str(r.get("제목") or "").strip() or key,
                    "stage": str(r.get("단계") or "").strip(), "ended": to_epoch(r.get("끝난 때")), "s": s, "bv": sum(s.values()) if s else 0,
                    "side": str(r.get("정한 쪽") or "").strip(), "people": _people(r.get("참여자"))})
    return out


def week_start(t: float) -> float:
    d = datetime.fromtimestamp(t, KST).replace(hour=0, minute=0, second=0, microsecond=0)
    return (d - timedelta(days=d.weekday())).timestamp()


def value_sums(rows: list[dict], now: float) -> dict:
    """values.js 의 sums 와 같은 셈 — 종료한 change 의 BV 만 만든 가치, 버림은 빼고 나머지는 예정."""
    scored = [v for v in rows if v["s"]]
    done = [v for v in scored if v["stage"] == "종료"]
    plan = [v for v in scored if v["stage"] not in ("종료", "버림")]
    w0 = week_start(now)
    people: dict[str, float] = {}
    repos: dict[str, int] = {}
    for v in done:
        repos[v["repo"]] = repos.get(v["repo"], 0) + v["bv"]
        whole = sum(v["people"].values())
        for n, w in (v["people"].items() if whole else [(NOBODY, 1)]):
            people[n] = people.get(n, 0) + v["bv"] * w / (whole or 1)
    this = [v for v in done if v["ended"] and w0 <= v["ended"] < w0 + WEEK]
    last = [v for v in done if v["ended"] and w0 - WEEK <= v["ended"] < w0]
    return {"total": sum(v["bv"] for v in done), "done": len(done), "planned": sum(v["bv"] for v in plan), "plan": len(plan),
            "week": sum(v["bv"] for v in this), "week_n": len(this), "week_from": w0, "week_items": sorted(this, key=lambda v: -v["bv"]),
            "last_week": sum(v["bv"] for v in last), "last_week_n": len(last),
            "last_same": sum(v["bv"] for v in last if v["ended"] <= now - WEEK),
            "people": people, "repos": repos, "undated": sum(v["bv"] for v in done if not v["ended"]),
            "unscored_done": sum(1 for v in rows if not v["s"] and v["stage"] == "종료")}


def num(x: float) -> int | float:
    r = round(x + 1e-9, 1)
    return int(r) if r == int(r) else r


def values(snap: dict, now: datetime) -> dict:
    rows = value_rows(snap)
    if rows is None:
        return {"ok": False, "summary": "비즈니스 가치 점수가 아직 보드에 없어요."}
    o = value_sums(rows, now.timestamp())
    top = [{"key": v["key"], "title": v["title"], "bv": v["bv"], "ended": datetime.fromtimestamp(v["ended"], KST).strftime("%m-%d %H:%M")}
           for v in o["week_items"][:8]]
    rank = lambda d: [{"name": k, "bv": num(v)} for k, v in sorted(d.items(), key=lambda kv: -kv[1])[:8]]  # noqa: E731
    diff = o["week"] - o["last_same"]
    summary = (f"이번 주에 만든 가치는 {o['week']}점이에요(끝낸 일 {o['week_n']}건). "
               + (f"지난주 같은 때보다 {abs(diff)}점 {'많아요' if diff > 0 else '적어요'}. " if diff else "지난주 같은 때와 같아요. ")
               + f"지금까지 모두 {o['total']}점이고, 아직 끝나지 않은 일이 {o['planned']}점이에요.")
    mon = datetime.fromtimestamp(o["week_from"], KST)
    md = [f"### 비즈니스 가치 — {mon.month}월 {mon.day}일(월)부터 지금까지", "", "| 이번 주 | 지난주 같은 때 | 지난주 전체 | 지금까지 | 아직 끝나지 않은 일 |",
          "|---|---|---|---|---|", f"| {o['week']} | {o['last_same']} | {o['last_week']} | {o['total']} | {o['planned']} |"]
    if top:
        md += ["", "| 이번 주에 끝낸 일 | 점수 |", "|---|---|"] + [f"| {t['title'].replace('|', '/')} | {t['bv']} |" for t in top]
    return {"ok": True, "summary": summary, "this_week": o["week"], "this_week_done": o["week_n"], "last_week_same_time": o["last_same"],
            "last_week": o["last_week"], "last_week_done": o["last_week_n"], "total": o["total"], "total_done": o["done"], "planned": o["planned"],
            "planned_open": o["plan"], "this_week_top": top, "by_person": rank(o["people"]), "by_repo": rank(o["repos"]),
            "unscored_done": o["unscored_done"],
            "note": "점수(BV)는 돈이 아니라 중요도 점수다. 끝낸(종료) 일만 만든 가치로 세고, 사람 · 저장소 몫은 지금까지의 합이다.",
            "screen": {"title": "비즈니스 가치", "md": "\n".join(md)}}


# ---- 물음(승인 요청) ----------------------------------------------------------------------------------
def _hm(t: float | None, now: datetime) -> str | None:
    if not t:
        return None
    d = datetime.fromtimestamp(t, KST)
    return d.strftime("%H:%M") if d.date() == now.astimezone(KST).date() else d.strftime("%m-%d %H:%M")


def ask_facts(a: dict, now: datetime) -> dict:
    """답을 기다리는 물음 하나 — 고를 안 · 추천 · 답이 없을 때 진행하는 때 · 답하면 일어나는 일."""
    picks = questions.recommended(a) or []
    choices = [{"q": c.get("q"), "options": [o.get("name") for o in c.get("options") or []],
                "recommended": c["options"][picks[i] - 1]["name"] if i < len(picks) and picks[i] else
                next((o.get("name") for o in c.get("options") or [] if o.get("recommended")), None)}
               for i, c in enumerate(a.get("choices") or [])]
    out = {"role": roles.ROLE_KO.get(a.get("role") or "po", a.get("role")), "asked_at": _hm(to_epoch(a.get("at")), now),
           "hard_to_undo": questions.is_hard(a)}
    if choices:
        out["choices"] = choices
    if a.get("effect"):
        out["effect"] = a["effect"]
    due = questions.due_at(a)
    if due:
        out["auto_at"] = _hm(due, now)
    return out


# ---- 기다림 · 진행 상황 --------------------------------------------------------------------------------
def waits(changes: list[dict], only: str | None = None) -> dict:
    by = {c.get("key"): c for c in changes}
    items = []
    for c in changes:
        for w in (c.get("waits") or []) if only in (None, c.get("key")) else []:
            if not isinstance(w, dict) or w.get("until") not in cb_waits.UNTIL_KO:
                continue
            on = by.get(w.get("on")) or {}
            items.append({"change": c.get("key"), "title": c.get("title"), "on": w.get("on"), "on_title": on.get("title"), "on_stage": on.get("stage"),
                          "until": cb_waits.UNTIL_KO[w["until"]], "stops": w.get("mode") == "wait", "why": w.get("why"),
                          "stuck": cb_waits.STUCK_KO.get(w.get("stuck"))})
    stops = [i for i in items if i["stops"]]
    if not items:
        return {"ok": True, "summary": "지금 다른 작업을 기다리는 일은 없어요.", "items": []}
    first = (stops or items)[0]
    summary = (f"다른 작업을 기다리며 멈춘 일은 {len(stops)}건이에요." if stops else "멈춰서 기다리는 일은 없어요.")
    if len(items) > len(stops):
        summary += f" 멈추지 않고 소식만 받기로 한 일은 {len(items) - len(stops)}건이에요."
    summary += f" 「{first['title'] or first['change']}」 작업은 「{first['on_title'] or first['on']}」 작업의 {first['until']}을 기다려요."
    if any(i["stuck"] for i in items):
        summary += " 저절로 풀리지 않는 것이 있어 정해 주셔야 해요."
    md = ["### 다른 작업을 기다리는 일", "", "| 작업 | 기다리는 작업 | 언제까지 | 까닭 |", "|---|---|---|---|"]
    cell = lambda s: str(s or "").replace("|", "/").replace("\n", " ")  # noqa: E731
    md += [f"| {cell(i['title'] or i['change'])}{'' if i['stops'] else ' (멈추지 않음)'} | {cell(i['on_title'] or i['on'])} | {i['until']} | "
           f"{cell(i['why'])}{' · ' + i['stuck'] if i['stuck'] else ''} |" for i in items]
    return {"ok": True, "summary": summary, "items": items, "screen": {"title": "기다림", "md": "\n".join(md)}}


def progress(c: dict, now: datetime) -> dict | None:
    """진행 기록(대시보드 카드 · 자세히의 「진행 계획 · 진행 상황」과 같은 칸)."""
    p = c.get("progress") if isinstance(c.get("progress"), dict) else None
    if not p:
        return None
    ago = lambda at: max(0, int((now.timestamp() - to_epoch(at)) // 60)) if to_epoch(at) else None  # noqa: E731
    plan = p.get("plan") if isinstance(p.get("plan"), dict) else {}
    out: dict[str, Any] = {}
    for name, src in (("plan_now", plan.get("now")), ("last_report", plan.get("last")), ("doing", p.get("now"))):
        if isinstance(src, dict) and src.get("text"):
            out[name] = {"text": src["text"], "minutes_ago": ago(src.get("at")), **({"why": src["why"]} if src.get("why") else {}),
                         **({"kind": PLAN_LABEL.get(src.get("kind"), "보고")} if name == "last_report" else {})}  # 마지막 보고의 갈래 — 화면의 이름표와 같은 말
    left = plan.get("left") if isinstance(plan.get("left"), dict) else {}
    tasks = p.get("tasks") if isinstance(p.get("tasks"), dict) else {}
    if tasks.get("total") or left.get("total"):
        out["tasks"] = {"done": tasks.get("done", left.get("done")), "total": tasks.get("total") or left.get("total"), "next": left.get("next")}
    if isinstance(p.get("test"), dict):
        out["last_test"] = {"state": p["test"].get("state"), "minutes_ago": ago(p["test"].get("at"))}
    if isinstance(p.get("commit"), dict):
        out["last_commit"] = {"subject": p["commit"].get("subject"), "minutes_ago": ago(p["commit"].get("at"))}
    out["minutes_since_activity"] = ago(p.get("lastAt"))
    # 기다리는 중이면 「멈춘 듯」이 아니다(대시보드와 같은 규칙)
    out["looks_stopped"] = bool(p.get("stale")) and not any(w.get("mode") == "wait" for w in c.get("waits") or [])
    return out


def value_of(snap: dict, key: str) -> dict | None:
    v = next((x for x in value_rows(snap) or [] if x["key"] == key and x["s"]), None)
    return {"bv": v["bv"], **{ITEM_KO[k]: n for k, n in v["s"].items()}, "by": v["side"]} if v else None
