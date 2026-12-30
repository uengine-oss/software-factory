"""(v1.21) 처리 현황 — 일별 · 주별(한국 시각, 주는 월요일 시작) 숫자: 구현 끝 · 재검수 · 검수 · 버림 · 홍보 게시 · 홍보 안 함과
검수(병합 · archive)된 change 의 유형별 나눔. docs/CONTRACT.md 「처리 현황」, openspec/changes/stats-daily-weekly/design.md.

새 장부를 만들지 않는다 — 이미 있는 장부에서 사건의 때를 읽는다(사람 말의 뜻은 읽지 않음):
- people.json(사람 · 유형 · 재작업 통계 ledger — 보드에서 빠진 change 도 365일): 처음 결과(= 구현 끝) · Accept · 끝난 때 · 유형 · 저장소
- stages.json(단계 기록 — 회차마다 단계 · 검수 요청 줄 시각): 다시 한 검수 요청(재검수) · 이름 없이 끝난 병합의 때
- qa.json(질문 큐의 분류 「마케팅」 항목 — 작업 트리가 지워져도 남음): 홍보 게시(답함 · 확인함 = 홈페이지 반영됨) · 홍보 안 함
- events.json(받은 사건 처리 기록): 보드가 사건을 받기 시작한 때 — 그 전 기간은 「일부」(지금 장부로 되살린 것만) · 「비었음」

셈(change 하나가 같은 칸에 두 번 들어가지 않는다 — 재검수만 회차마다):
  구현 끝     처음 결과가 나온 때(people firstResultAt — 처음 검수 요청 · 검수 대기 단계 · 병합 가운데 이른 것)
  재검수      그 뒤에 다시 한 검수 요청(단계 기록에서 검수 요청 줄 시각이 새로 바뀜 · 구현 중에서 검수 대기로 다시 들어감 — 처음 것 · Accept 뒤는 뺌)
  검수        Accept 로 병합 · archive 까지 된 때(이름 있는 Accept > 단계 기록의 끝남 > 끝난 때 > 이름 없는 Accept)
  버림        단계가 버림인 change 의 끝난 때
  홍보 게시   마케팅 항목이 답함 · 확인함(홈페이지 반영됨)이 된 때 · 홍보 안 함 — 「홍보 안 함」을 고른 때
  유형별      검수 칸의 change 를 유형으로 나눔(유형 없음 포함)
"""
import datetime as dt
import unicodedata

from . import people, queues
from .core import KST, iso, to_epoch

KINDS = ["구현 끝", "재검수", "검수", "버림", "홍보 게시", "홍보 안 함"]
NO_TYPE = "유형 없음"
_TYPE_ORDER = ["기능 추가", "개선", "결함 수정"]   # 요청 원문 순서(기능 · 기능 개선 · 오류 수정 …) — 나머지는 people.TYPES 차례
TYPE_COLS = _TYPE_ORDER + [t for t in people.TYPES if t not in _TYPE_ORDER] + [NO_TYPE]   # 낱말은 people.TYPES 한 곳
DAY_UNIT, WEEK_UNIT = "일", "주"
DAYS, WEEKS = 14, 8
WEEKDAYS = "월화수목금토일"
REVIEW = ("검수 대기", "병합 실패")
DONE = ("스펙 반영 대기", "종료")
AFTER = DONE + ("버림",)
SAME_REQUEST_SEC = 600       # 처음 결과에서 10분 안의 검수 요청은 같은 요청(검수 요청 줄과 PR 초안 해제가 몇 분 차이로 잡힘)
SEP = " · "
# 「기록」 칸 — 앞 낱말이 약속 값(대시보드는 「 · 」 앞을 읽는다)
COVER_EMPTY, COVER_PART, COVER_NO_RR, COVER_PART_RR = "비었음", "일부", "재검수 모름", "재검수 일부"
HEADER = ["구분", "기간", "시작", "끝", "기록"] + KINDS + TYPE_COLS + ["사건"]
HELP = [
    "읽는 법(한국 시각 · 주는 월요일부터 · 일별 최근 14일 · 주별 최근 8주 · 위가 최근)",
    "· 구현 끝: 처음 검수를 요청한 날입니다(처음 결과가 나온 때 — 검수 요청 줄 · 검수 대기 · 병합 가운데 이른 것). change 하나는 한 번만 셉니다.",
    "· 재검수: 피드백 · 재작업 뒤 다시 한 검수 요청입니다(검수 요청 줄 시각이 새로 바뀌거나, 구현 중에서 검수 대기로 다시 들어감). 회차마다 셉니다.",
    "· 검수: Accept 해서 병합 · archive 까지 된 날입니다. 그 오른쪽 유형 칸(기능 추가 · 개선 · 결함 수정 · 운영 · 문서 · 영상 · 조사 · 유형 없음)은 이 검수 칸을 유형으로 나눈 것입니다.",
    "· 버림: 버린 change(대시보드 버림 · proposal 거절 · 병합 없이 닫힌 PR)입니다. 홍보 게시: 홍보가 홈페이지에 반영된 날 · 홍보 안 함: 「홍보 안 함」을 고른 날입니다.",
    "· 기록: 빈칸 = 다 셈. 「일부」 = 보드가 사건을 받기 전 기간이라 지금 장부로 되살린 것만 셈. 「비었음」 = 그 기간 기록이 없음.",
    "  「재검수 모름」 · 「재검수 일부」 = 단계 기록(재검수를 아는 곳)이 시작되기 전이라 재검수 칸을 비우거나 일부만 셈.",
    "· 사건: 그 기간에 센 것 한 줄씩 `<칸> · <key> · <시각> · <유형>` — 대시보드가 저장소 · 유형으로 거를 때 이 줄로 다시 셉니다.",
]


# ---- 날짜(한국 시각) -------------------------------------------------------------------------------------

def kday(t):
    return dt.datetime.fromtimestamp(t, KST).date()


def monday(d):
    return d - dt.timedelta(days=d.weekday())


def day_label(d):
    return "%02d-%02d(%s)" % (d.month, d.day, WEEKDAYS[d.weekday()])


def week_label(d):
    e = d + dt.timedelta(days=6)
    return "%02d-%02d ~ %02d-%02d" % (d.month, d.day, e.month, e.day)


# ---- 사건 ------------------------------------------------------------------------------------------------

def review_requests(rows):
    """단계 기록 줄 [(때, 단계, 검수 요청 줄 시각 | None)…] → 검수 요청 시각들(오름차순 · 같은 것은 하나).
    요청 하나 = 검수 요청 줄 시각이 새 값으로 바뀜(그 줄의 시각) · 또는 구현 중 등에서 검수 대기로 들어감(그 회차 시각).
    PR 있는 change 는 줄을 쓴 몇 분 뒤 PR 초안이 풀려 검수 대기로 들어간다 — 줄로 이미 센 요청이 아직 검수 단계에 들어가지
    않았으면(armed) 그 들어감은 같은 요청이다. 병합 실패 ↔ 검수 대기 · 끝난 단계에서 돌아옴은 새 요청이 아니다."""
    out = []
    cur = None
    armed = False
    prev = None
    for t, st, rr in rows or []:
        rev = st in REVIEW
        if rr is not None and rr != cur:
            out.append(rr)
            cur = rr
            armed = not rev
        elif rev and prev is None:
            out.append(t)                     # 기록 첫 줄이 이미 검수 중(줄 없는 PR change) — 처음 결과와 같은 때로 보임
        elif rev and prev not in REVIEW + AFTER:
            if armed:
                armed = False
            else:
                out.append(t)
        if rev:
            armed = False
        prev = st
    return sorted(set(out))


def _accept_time(e, rows):
    """검수(병합 · archive)된 때 — 이름 있는 Accept(대시보드 · 채팅 승인 커밋) > 단계 기록에서 끝난 단계로 들어간 회차(기록 첫 줄이 아닌 것) >
    끝난 때(종료 — 병합 시각 · archive 날짜) > 기록 첫 줄이 이미 끝난 단계 > 이름 없는 Accept. 끝나지 않았으면 None."""
    named, unknown = [], []
    for a in e.get("acts") or []:
        if a.get("act") != "Accept":
            continue
        t = to_epoch(a.get("at"))
        if t is None:
            continue
        (unknown if a.get("name") in (people.UNKNOWN, None, "") else named).append(t)
    if named:
        return min(named)
    if e.get("stage") not in DONE:
        return None
    first_done = None
    for i, (t, st, _rr) in enumerate(rows or []):
        if st in DONE:
            if i > 0:
                return t
            first_done = t
            break
    if e.get("stage") == "종료" and to_epoch(e.get("endedAt")):
        return to_epoch(e.get("endedAt"))
    u = min(unknown) if unknown else None
    # 이름 없는 Accept 의 때(병합 시각 · 없으면 바뀐 때)가 기록 첫 줄보다 늦으면 믿지 않는다 — 이미 끝난 채로 처음 보였으니
    # 병합은 그 전이고, 「바뀐 때」는 작업 트리가 바뀔 때마다 움직인다(그날 검수로 다시 세지 않게).
    if u is not None and (first_done is None or u <= first_done):
        return u
    return first_done if first_done is not None else u


def change_events(e, rows):
    """ledger 항목 하나 + 그 change 의 단계 기록 → [(때, 칸)…]. 홍보는 질문 큐에서 따로(marketing_events)."""
    out = []
    first = to_epoch(e.get("firstResultAt"))
    reqs = review_requests(rows)
    acc = _accept_time(e, rows)
    if first is None and reqs:
        first = reqs[0]
    if first is not None:
        out.append((first, "구현 끝"))
        base = min([first] + reqs[:1])
        for t in reqs:
            if t > base + SAME_REQUEST_SEC and (acc is None or t < acc):
                out.append((t, "재검수"))
    if acc is not None:
        out.append((acc, "검수"))
    if e.get("stage") == "버림":
        drops = [to_epoch(a.get("at")) for a in e.get("acts") or [] if a.get("act") == "버림" and to_epoch(a.get("at"))]
        t = to_epoch(e.get("endedAt")) or (min(drops) if drops else None)
        if t is not None:
            out.append((t, "버림"))
    return out


def marketing_events(qa):
    """질문 큐 마케팅 항목 → [(때, 칸, key)…] — 답함 · 확인함 = 홍보 게시(답한 때), 안 함 = 홍보 안 함(답한 때, 없으면 받은 때).
    change 마다 마지막 항목만(못 함 뒤 다시 요청한 것)."""
    last = {}
    for q in ((qa or {}).get("items") or {}).values():
        if q.get("class") != queues.MK_CLASS or not q.get("change"):
            continue
        t = to_epoch(q.get("at")) or 0
        if q["change"] not in last or t >= (to_epoch(last[q["change"]].get("at")) or 0):
            last[q["change"]] = q
    out = []
    for key, q in last.items():
        st = q.get("status")
        if st in (queues.QS_ANSWERED, queues.QS_ACKED):
            t = to_epoch(q.get("answeredAt"))
            if t:
                out.append((t, "홍보 게시", key))
        elif st == queues.QS_SKIPPED:
            t = to_epoch(q.get("answeredAt")) or to_epoch(q.get("at"))
            if t:
                out.append((t, "홍보 안 함", key))
    return out


def board_start(evs, hist):
    """→ (보드가 사건을 받기 시작한 때, 단계 기록이 시작된 때) — 둘 다 epoch 또는 None."""
    ts = [to_epoch(r.get("sentAt")) or to_epoch(r.get("at")) for r in evs or [] if isinstance(r, dict)]
    ts = [t for t in ts if t]
    hs = []
    for ent in ((hist or {}).get("changes") or {}).values():
        for r in (ent or {}).get("log") or []:
            t = to_epoch(r[0]) if r else None
            if t:
                hs.append(t)
    h0 = min(hs) if hs else None
    b0 = min(ts) if ts else h0
    return b0, h0


# ---- 기간 · 셈 -------------------------------------------------------------------------------------------

def _cover(start, end, b0, h0, has_events):
    """→ (약속 값, 칸 글). start · end = 날짜(그 기간 첫날 · 끝날)."""
    bd = kday(b0) if b0 else None
    hd = kday(h0) if h0 else None
    if bd is None or end < bd:
        return (COVER_PART, "일부 · 보드 전 — 지금 장부로 되살린 것만") if has_events else (COVER_EMPTY, "비었음 · 보드 전 — 기록 없음")
    if start < bd or (start == bd and b0 > to_epoch(start.isoformat())):
        return COVER_PART, "일부 · %s 부터 보드 기록 — 그 전은 되살린 것만" % iso(b0)[5:16].replace("T", " ")
    if hd is None or end < hd:
        return COVER_NO_RR, "재검수 모름 · 단계 기록 전"
    if start < hd or (start == hd and h0 > to_epoch(start.isoformat())):
        return COVER_PART_RR, "재검수 일부 · 단계 기록이 %s 부터" % iso(h0)[5:16].replace("T", " ")
    return "", ""


def build(entries, hist, qa, evs, now, days=DAYS, weeks=WEEKS):
    """ledger 항목(people.all_entries) · 단계 기록 · 질문 큐 · 받은 사건 처리 기록 → 스냅숏 `throughput`.
    events = 창(최근 weeks 주) 안의 사건 — 대시보드가 저장소 · 유형 · 요청자로 거를 때 다시 센다."""
    today = kday(now)
    w0 = monday(today) - dt.timedelta(days=7 * (weeks - 1))
    d0 = today - dt.timedelta(days=days - 1)
    lo = min(w0, d0)
    by_key = {}
    evts = []
    for e in entries or []:
        by_key[e["key"]] = e
        rows = people._hist_rows(hist, e["key"])
        for t, kind in change_events(e, rows):
            evts.append((t, kind, e["key"]))
    for t, kind, key in marketing_events(qa):
        evts.append((t, kind, key))
    out_events = []
    for t, kind, key in sorted(evts, key=lambda x: (x[0], KINDS.index(x[1]), x[2])):
        d = kday(t)
        if d < lo or d > today:
            continue
        e = by_key.get(key) or {}
        out_events.append({"at": iso(t), "day": d.isoformat(), "week": monday(d).isoformat(), "kind": kind, "key": key,
                           "repoShort": e.get("repoShort") or key.split("/")[0], "type": e.get("type") or None})
    b0, h0 = board_start(evs, hist)
    periods = []
    for i in range(days):
        d = today - dt.timedelta(days=i)
        periods.append(_period(DAY_UNIT, day_label(d), d, d, [x for x in out_events if x["day"] == d.isoformat()], b0, h0))
    for i in range(weeks):
        s = monday(today) - dt.timedelta(days=7 * i)
        periods.append(_period(WEEK_UNIT, week_label(s), s, s + dt.timedelta(days=6), [x for x in out_events if x["week"] == s.isoformat()],
                               b0, h0))
    return {"tz": "+09:00", "weekStart": "월", "days": days, "weeks": weeks, "today": today.isoformat(),
            "since": {"board": iso(b0) if b0 else None, "history": iso(h0) if h0 else None},
            "periods": periods, "events": out_events}


def _period(unit, label, start, end, evs, b0, h0):
    code, text = _cover(start, end, b0, h0, bool(evs))
    counts = {k: 0 for k in KINDS}
    types = {t: 0 for t in TYPE_COLS}
    for x in evs:
        counts[x["kind"]] += 1
        if x["kind"] == "검수":
            types[x["type"] if x["type"] in types else NO_TYPE] += 1
    if code in (COVER_EMPTY, COVER_PART, COVER_NO_RR):
        counts["재검수"] = None            # 단계 기록 전 — 모름(0 이 아님)
    return {"unit": unit, "label": label, "from": start.isoformat(), "to": end.isoformat(), "cover": code, "coverText": text,
            "counts": counts, "types": types, "n": len(evs)}


# ---- 시트 「처리 현황」 탭 · 화면 요약 --------------------------------------------------------------------

def event_line(x):
    return SEP.join([x["kind"], x["key"], x["at"], x.get("type") or NO_TYPE])


def rows(tp):
    """「처리 현황」 탭: 2행부터 일(최근이 위) 14줄 · 주 8줄, 빈 줄 하나 뒤 읽는 법(대시보드는 첫 빈 「구분」에서 멈춤)."""
    out = []
    evs = (tp or {}).get("events") or []
    for p in (tp or {}).get("periods") or []:
        mine = [x for x in evs if (x["day"] if p["unit"] == DAY_UNIT else x["week"]) == p["from"]]
        c = p["counts"]
        out.append([p["unit"], p["label"], p["from"], p["to"], p["coverText"]] +
                   ["" if c[k] is None else c[k] for k in KINDS] + [p["types"][t] for t in TYPE_COLS] +
                   ["\n".join(event_line(x) for x in sorted(mine, key=lambda x: (KINDS.index(x["kind"]), x["at"], x["key"])))])
    w = len(HEADER)
    return out + [[""] * w] + [[line] + [""] * (w - 1) for line in HELP]


def _w(t):
    """터미널 칸 수 — 한글 · 전각은 두 칸(글자 수로 맞추면 한글 줄이 밀린다)."""
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in str(t))


def _rj(t, n):
    t = str(t)
    return " " * max(0, n - _w(t)) + t


def _lj(t, n):
    t = str(t)
    return t + " " * max(0, n - _w(t))


def summary(tp, repo=None):
    """사람이 읽는 표(collect.py throughput) — repo 를 주면 그 저장소 사건만 다시 센다."""
    tp = tp or {}
    evs = [x for x in tp.get("events") or [] if not repo or x["repoShort"] == repo]
    lines = ["처리 현황(한국 시각 · 주는 월요일부터)%s — 보드 기록 %s 부터 · 단계 기록 %s 부터" % (
        " · 저장소 " + repo if repo else "", ((tp.get("since") or {}).get("board") or "—")[:16],
        ((tp.get("since") or {}).get("history") or "—")[:16])]
    kw = [max(5, _w(k.replace(" ", ""))) for k in KINDS]
    tw = [max(4, _w(t.replace(" · ", "").replace(" ", "")[:4])) for t in TYPE_COLS]
    head = _lj("기간", 16) + " " + " ".join(_rj(k.replace(" ", ""), w) for k, w in zip(KINDS, kw)) + " | " + " ".join(
        _rj(t.replace(" · ", "").replace(" ", "")[:4], w) for t, w in zip(TYPE_COLS, tw)) + "  기록"
    for unit, title in ((DAY_UNIT, "일별(최근 %d일)" % tp.get("days", DAYS)), (WEEK_UNIT, "주별(최근 %d주)" % tp.get("weeks", WEEKS))):
        lines.append(title)
        lines.append("  " + head)
        for p in [p for p in tp.get("periods") or [] if p["unit"] == unit]:
            mine = [x for x in evs if (x["day"] if unit == DAY_UNIT else x["week"]) == p["from"]]
            c = {k: sum(1 for x in mine if x["kind"] == k) for k in KINDS}
            if p["counts"].get("재검수") is None:
                c["재검수"] = None
            ty = {t: sum(1 for x in mine if x["kind"] == "검수" and (x.get("type") or NO_TYPE) == t) for t in TYPE_COLS}
            lines.append("  " + _lj(p["label"], 16) + " " + " ".join(_rj("—" if c[k] is None else c[k], w) for k, w in zip(KINDS, kw)) +
                         " | " + " ".join(_rj(ty[t], w) for t, w in zip(TYPE_COLS, tw)) + "  " + (p["cover"] or ""))
    return "\n".join(lines)
