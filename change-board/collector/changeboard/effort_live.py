"""(v1.44) 구현 중에 지금까지 일한 시간 — 카드의 「약 32분 남음」과 링이 쓰는 값.

끝난 일을 재는 effort_time(대화 기록)과 같은 잣대를, 회차마다 이미 읽는 작업 진행 기록(훅)의 시각으로 잰다: 움직임 사이가 GAP_MAX 안이면 일한 것,
넘으면 멈춘 것. 여기에 하나를 더한다 — 사람의 답을 기다리는 승인 요청 · 보류 · 앞 작업 기다림이 걸려 있는 동안은 에이전트가 다른 일을 이어 해도 세지 않는다(PO).

1분마다 달라지는 값을 싣지 않는다. 가는 중이면 「멈춘 적 없이 달렸다면 시작했을 때」(from) 하나만 내준다: 지금 − from = 일한 시간이고, 멈추거나 이을 때만 바뀐다.
"""
from . import queues
from .core import iso, to_epoch
from .effort_time import GAP_MAX, merge

HOLD, ASK, AHEAD, QUIET = "보류", "답", "앞 작업", "조용"      # 멈춘 까닭 — 겹치면 앞의 것을 말한다
ORDER = (HOLD, ASK, AHEAD)


def closed(a, b):
    """시작 · 끝 시각 → [[초, 초]] 또는 []. 끝이 시작보다 앞서거나 읽지 못하면 없는 것으로."""
    a, b = to_epoch(a), to_epoch(b)
    return [[int(a), int(b)]] if a and b and b > a else []


def stops_of(key, asks, holds, waited, run, now):
    """→ (끝난 멈춤 구간들, 지금 걸려 있는 것 {까닭: 시작 초}). 보류는 푼 때만 남으므로 걸린 때를 run["hold"] 에 적어 둔다."""
    done, now_ = [list(x) for x in run.get("stops") or []], {}

    def add(why, start, end, is_open):
        if is_open:
            t = min(int(to_epoch(start) or now), int(now))
            now_[why] = min(t, now_.get(why, t))
        else:
            done.extend(closed(start, end))
    for x in asks:
        if x.get("change") == key:
            add(ASK, x.get("at"), x.get("answeredAt") or x.get("handledAt"), x.get("answer") == queues.WAIT)
    for w in waited:
        if w["change"] == key and w["mode"] == "wait":
            add(AHEAD, w.get("at"), w.get("closedAt"), not w.get("closedAt"))
    held, was = (holds.get("holds") or {}).get(key), run.pop("hold", None)
    if was and not (held and held.get("at") == was):
        out = (holds.get("released") or {}).get(key)
        done.extend(closed(was, out if (to_epoch(out) or 0) > (to_epoch(was) or 0) else iso(now)))
    if held:
        run["hold"] = held.get("at") or was or iso(now)
        add(HOLD, run["hold"], None, True)
    return merge(done, 0), now_


def overlap(stops, a, b):
    return sum(max(0, min(b, y) - max(a, x)) for x, y in stops)


def measure(spans, stops, opened, now):
    """움직인 구간 · 끝난 멈춤 · 걸려 있는 멈춤 → {"from": iso} 또는 {"work": 초, "why": 까닭, "since": iso}. 움직인 적이 없으면 None."""
    now = int(now)
    spans = [[a, min(b, now)] for a, b in spans if a <= now]
    if not spans:
        return None
    allstops = merge([[a, min(b, now)] for a, b in stops if a < now] + [[t, now] for t in opened.values()], 0)
    at = allstops[-1][0] if opened else now              # 걸려 있으면 (이어진 앞 멈춤까지) 멈추기 시작한 때에서 선다

    def net(a, b):                                        # 두 때 사이에서 멈춤을 뺀 초
        return max(0, b - a - overlap(allstops, a, b))
    ends = [b for _, b in spans]
    lost = sum(g for g in (net(e, s[0]) for e, s in zip(ends, spans[1:])) if g > GAP_MAX)
    tail = net(ends[-1], at)
    work = max(0, net(spans[0][0], at) - lost - (tail if tail > GAP_MAX else 0))
    if opened:
        return {"work": work, "why": next(w for w in ORDER if w in opened), "since": iso(at)}
    if tail > GAP_MAX:
        return {"work": work, "why": QUIET, "since": iso(ends[-1])}
    return {"from": iso(now - work)}


def step(run, key, stamps, asks, holds, waited, now):
    """한 회차 — run(장부의 칸 {"spans", "stops", "hold", "show"})을 새 움직임 · 멈춤으로 잇는다. 진행 파일은 길어지면 앞이 잘리므로 구간을 장부에 남긴다."""
    spans = merge((run.get("spans") or []) + [[int(t), int(t)] for t in stamps if t <= now + 60], GAP_MAX)
    stops, opened = stops_of(key, asks, holds, waited, run, now)
    run.update(spans=spans, stops=stops, show=measure(spans, stops, opened, now))
    return run


def cell(e):
    """「일한 시간」 칸 — `가는 중 · <from>` · `멈춤 · <초> · <까닭> · <멈춘 때>` · `끝`(첫 구현이 끝남 — 다시 구현 중이 되어도 새로 세지 않음). 시작을 모르면 빈칸."""
    if e.get("resultAt") or e.get("actual"):
        return "끝"
    s = (e.get("run") or {}).get("show")
    if not s:
        return ""
    return "가는 중 · %s" % s["from"] if s.get("from") else "멈춤 · %d · %s · %s" % (s["work"], s["why"], s["since"])
