"""검수 대기에서 받은 피드백 → 「구현 중」 (2026-12-30 feedback-returns-to-implementing).

「검수 대기」 change 가 피드백을 받으면, 그 피드백이 어느 검수 요청을 무효로 만들었는지를 events.json 맨 위 `returned` 에 적는다:

  {"<key>": [{"at": 보낸 때, "got": 처리한 때, "request": 그때의 검수 요청 줄 값(없으면 빈 글), "by", "fp"[, "undone": {"at", "by"}]}]}

- 걸려 있는 것이 하나라도 있으면 그 change 는 「구현 중」이다. PR 이 있든 없든 같다.
- 적어 둔 것보다 **늦은** 검수 요청 줄이 생겨야 풀린다. 줄이 없어지거나(--clear) 문서를 못 읽었거나 옛 사본을 읽은 것으로는 풀리지 않는다.
- 이 기록이 없는 옛 피드백은 아무것도 바꾸지 않는다.
- 질문이었으면 undo 로 그 피드백만 취소한다. 검수 요청 줄은 처음부터 지우지 않으므로 원래 시각 그대로 「검수 대기」로 돌아온다.

record.md 에는 아무것도 더 쓰지 않는다. 고치는 쪽은 events.ActionsLock 을 잡는다. 글의 뜻은 읽지 않는다.
"""
import os

from . import textutil
from .core import iso, to_epoch
from .feedback import END_STAGES

FIELD = "returned"
IMPL, REVIEW, FAILED = "구현 중", "검수 대기", "병합 실패"
CELL = "피드백 받아 고치는 중"      # 「사건 진행」 칸 `feedback: <CELL> · <시각>` — 대시보드는 앞말 `feedback` 과 마지막 마디의 시각만 읽는다


def book_of(events):
    """events.json 사전 → 고칠 수 있는 {key: [기록…]}. 꼴이 깨진 기록은 버린다 — 그 때문에 회차가 멈추면 모든 카드가 멈춘다."""
    book = events.get(FIELD)
    events[FIELD] = {}
    for key, entries in (book.items() if isinstance(book, dict) else ()):
        good = [e for e in entries if isinstance(e, dict) and isinstance(e.get("at"), str) and to_epoch(e["at"]) and isinstance(e.get("request", ""), str)] if isinstance(entries, list) else []
        if good:
            events[FIELD][key] = good
    return events[FIELD]


def load():
    from . import config
    from .sheet import load_json
    return book_of(load_json(config.events_file(), {}) or {})


def _superseded(e, request):
    """적어 둔 검수 요청보다 늦은 검수 요청이 왔는지. 그때 줄이 없었거나 못 읽는 꼴이면 처리한 때(분까지만 — 줄이 분까지만 적힌다)와 견준다."""
    now = textutil.request_epoch(request)
    if now is None:
        return False
    was = textutil.request_epoch(e.get("request"))
    if was is not None:
        return now > was
    got = to_epoch(e.get("got")) or to_epoch(e.get("at")) or 0
    return now >= got - got % 60


def live(entries, request):
    """걸려 있는 기록만."""
    return [e for e in entries or [] if not e.get("undone") and not _superseded(e, request)]


def apply(c, book):
    """change 하나에 `returned`({"at": 걸린 피드백 가운데 가장 늦은 것을 보낸 때, "from": 되돌리기 전 단계} 또는 None)를 달고, 걸려 있으면 단계를 「구현 중」으로 한다.
    「병합 실패」도 되돌린다 — 다시 만드는 동안 CI 가 깨졌다고 Accept 가 열리지 않게. 끝난 단계 · 검토 단계는 그대로.
    한 회차에 두 번 불린다(모은 뒤 · 처리기 시작). 그 사이 취소됐으면 `from` 으로 제 단계를 찾는다."""
    was = c.get("stage")
    if was == IMPL:
        was = (c.get(FIELD) or {}).get("from") or was
    on = live(book.get(c["key"]), c.get("reviewRequest")) if was in (REVIEW, FAILED, IMPL) else []
    c["stage"] = IMPL if on else was
    c[FIELD] = {"at": max((e["at"] for e in on), key=lambda x: to_epoch(x) or 0), "from": was} if on else None


def take(book, c, request, at, by, fp, now, busy=False):
    """피드백 하나를 받았다 → 이 change 가 (이미 그랬거나 이제) 피드백으로 돌아가 있는지.
    검수 대기였거나 이 회차에 돌아가 있을 때만 적는다(모은 뒤에 새 검수 요청 줄이 생겼어도 — 이 피드백을 모르고 한 요청이다). busy = Accept 가 진행 중(병합 쪽이 이김). 같은 fp 는 한 번만."""
    entries = book.get(c["key"]) or []
    if not busy and not any(e.get("fp") == fp for e in entries):
        if c.get("stage") == REVIEW or (c.get("stage") == IMPL and c.get(FIELD)):
            book.setdefault(c["key"], []).append({"at": at if to_epoch(at) else iso(now), "got": iso(now), "request": request or "", "by": by, "fp": fp})
    c["reviewRequest"] = request
    apply(c, book)
    return bool(c[FIELD])


def take_direct(c, path, apart, at, by, fp, now):
    """사건 처리기를 거치지 않고 글을 바로 덧붙이는 길(음성 검토 · 채팅의 `ask.py change`)에서 → 돌아가 있는지. c 의 단계도 바꾼다.
    events.ActionsLock 안에서, 글을 덧붙이기 **전에** 부른다 — 사이에 꺼지면 같은 fp 로 다시 불러 글만 이어 쓴다."""
    from . import config, gitlocal
    from .actions import TERMINAL
    from .sheet import load_json, save_json
    ev = load_json(config.events_file(), None if os.path.exists(config.events_file()) else {})
    if not isinstance(ev, dict):         # 못 읽는 장부를 빈 것으로 덮으면 처리한 사건이 모두 다시 처리된다
        raise RuntimeError("events.json 을 읽지 못함 — 고친 뒤 다시")
    act = ((load_json(config.actions_file(), {}) or {}).get("actions") or {}).get(c["key"])
    request = c.get("reviewRequest") if apart else textutil.review_requested(gitlocal.read_text(path))
    on = take(book_of(ev), c, request, at, by, fp, now, busy=bool(act and act.get("step") not in TERMINAL))
    if on:
        save_json(config.events_file(), ev)
    return on


def prune(book, changes, now, keep_sec):
    """새 검수 요청으로 풀린 것 · 끝난 change 의 것을 지운다(남겨 두면 나중에 줄을 거둘 때 되살아난다). 보드에 안 보이는 change 는 keep_sec 뒤에."""
    seen = {c["key"]: c for c in changes}
    for key in list(book):
        c = seen.get(key)
        if c is None:
            left = [e for e in book[key] if (to_epoch(e.get("got")) or 0) >= now - keep_sec]
        else:
            left = [] if c.get("stage") in END_STAGES else [e for e in book[key] if not _superseded(e, c.get("reviewRequest"))]
        if left:
            book[key] = left
        else:
            del book[key]


def undo(entries, request, by, now, pick=None):
    """걸린 피드백 하나를 「질문이었음」으로 취소한다 → 취소한 기록. 여럿이면 pick(1부터 · 온 차례)이 있어야 한다."""
    on = live(entries, request)
    if not on:
        raise ValueError("피드백으로 돌아간 change 가 아님")
    if pick is None and len(on) > 1:
        raise ValueError("걸린 피드백이 %d개 — --pick 1~%d 로 고름" % (len(on), len(on)))
    if pick is not None and not 1 <= pick <= len(on):
        raise ValueError("--pick 은 1~%d" % len(on))
    e = on[(pick or 1) - 1]
    e["undone"] = {"at": iso(now), "by": by}
    return e


def cell(c):
    """「사건 진행」 칸 글 — 돌아가 있을 때만, 아니면 빈 글."""
    r = c.get(FIELD)
    return "feedback: %s · %s" % (CELL, r["at"]) if r else ""
