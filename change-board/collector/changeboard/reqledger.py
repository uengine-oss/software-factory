"""(v1.20) 요청 장부 · 시트 「요청」 탭 — 대시보드 · 채팅 · 음성으로 받은 요청과 그 요청으로 만든 change 를 한곳에.

사용자(2026-12-19 음성 V-1219-04, 받아쓴 말): 「요청한 사항들이 지금 실제 요청에 반영되고 있지 않은 것 같은데, 구글 시트에 보니까
요청 내용에 지금 들어오지 않네, 내가 쭉 이야기했던 사항들」. 그때까지 시트에서 요청을 볼 곳은 「받은 사건」의 propose 줄(대시보드 새 요청)뿐이었고,
채팅 · 음성 요청은 change 로 바로 만들어져 「변경」 탭에만 보였다.

장부는 새로 만들지 않는다 — 이 맥의 requests.json(약속 v1.3 link-request 장부) 하나에 열쇠가 두 갈래다:
  · 지문(40자 16진): 대시보드 새 요청(「받은 사건」 propose 줄 · 조사 채택)을 만든 change 에 이은 것(link-request — 예전 그대로)
  · 번호(C-MMDD-NN 채팅 · V-MMDD-NN 음성 · D-MMDD-NN 지문 없는 대시보드 · E-MMDD-NN 그 밖): new-change.sh 가 --event-fp 없이
    change 를 만든 뒤 `collect.py add-request --proposal <proposal.md> --key <key>` 로 넣은 것(되살리기는 tools/backfill-requests.py)
      {"id", "via", "source", "sentAt", "by", "po", "text", "textHash", "key", "keys", "at", "from": "new-change" | "backfill"}
옛 수집기(v1.19 까지)는 번호 열쇠를 읽지 않는다: 처리 결과 · 사람 통계 · 조사 채택은 모두 지문으로 찾기 때문이다(그래서 배포 차례는 상관없다).

시트 「요청」 탭(수집기만 씀 · 보호)은 둘을 합쳐 비춘다. 대시보드 줄의 글 · 첨부 · 보낸 이름은 inbox propose 줄에서, 처리 결과는 events.json 에서 읽는다.
음성 「질문」(voice-inbox kind question)은 change 를 만들지 않으므로 이 장부에 들어오지 않는다(답만 하는 질문은 음성 답 · 「질문」 탭).
오케스트레이터가 질문을 change 로 만들기로 했으면 그때는 new-change.sh 를 거치므로 요청으로 남는다.
이 모듈은 글의 뜻을 읽지 않는다 — proposal 「## 요청」의 기계 꼴 줄(받은 때 · 받은 곳 · PO 요청 줄)과 인용 블록만 쓴다.
"""
import datetime as dt
import hashlib
import re
import time

from . import config, textutil
from .core import iso, to_epoch

TAB = "요청"
HEADER = ["번호", "받은 때", "받은 곳", "요청자", "요청", "change", "결과"]
KEEP_DAYS = 365                    # 받은 때부터 이만큼 「요청」 탭에 남김(사람 통계와 같은 창)
TEXT_MAX = config.REQUEST_MAX      # 2000 — 「변경」 「요청」 칸과 같은 길이
ID_RE = re.compile(r"^[CDEV]-\d{4}-\d{2,3}$")
FP_RE = re.compile(r"^(?:[0-9a-f]{40}|local:[0-9a-f]{12})$")   # 시트 줄(40자 16진) · 이 컴퓨터의 대시보드에서 보낸 줄(local:<id>)
# 번호 머리 — 음성은 음성 앞단이 매긴 접수 번호(V-MMDD-NN)를 그대로 쓰므로 여기서 V- 를 스스로 매기지 않는다(번호 공간이 부딪치지 않게).
# 접수 번호 없는 음성 · 조사 · 그 밖은 E-
PREFIX = {textutil.VIA_CHAT: "C", textutil.VIA_DASHBOARD: "D", textutil.VIA_VOICE: "E", textutil.VIA_SCOUT: "E", textutil.VIA_OTHER: "E"}
PO_NAME = "PO"                     # 채팅 · 음성(PO 요청 줄)으로 받은 요청의 요청자 — 이 맥의 PO 가 직접 맡긴 것(약속 v1.17 · v1.18 과 같은 뜻)
ORIGINS = ("new-change", "backfill")
LINKABLE = ("propose", "scout-adopt")
KST = dt.timezone(dt.timedelta(hours=9))


# ---- proposal 「## 요청」 읽기 -----------------------------------------------------------------------------------

def quote_text(body):
    """「## 요청」 절 본문 → 인용 블록(`> …`)의 글(인용 표시를 뗀 것 — new-change.sh 가 요청 글 · 받아쓴 글을 인용으로 넣는다).
    겹친 인용(`> > …` — 요청 글 파일이 이미 인용이었던 것)도 표시를 모두 뗀다. 기계 줄(`- 받은 때:` 등)은 넣지 않는다."""
    out = []
    for line in (body or "").splitlines():
        t = line.strip()
        if not t.startswith(">"):
            continue
        while t.startswith(">"):
            t = t[1:]
            if t.startswith(" "):
                t = t[1:]
        out.append(t.rstrip())
    while out and not out[0].strip():
        out.pop(0)
    while out and not out[-1].strip():
        out.pop()
    return "\n".join(out)


def parse(proposal):
    """proposal.md → {"text", "sentAt", "source", "via", "detail", "po"} 또는 None(「## 요청」 절 · 받은 때 줄이 없음)."""
    body = textutil.section(proposal, "요청")
    if body is None:
        return None
    sent = textutil.parse_received_at(body)
    if not sent:
        return None
    source = textutil.parse_source(proposal) or ""
    via, detail = textutil.source_via(source)
    text = textutil.mask(quote_text(body))
    if len(text) > TEXT_MAX:
        text = text[:TEXT_MAX - 1] + "…"
    return {"text": text, "sentAt": sent, "source": textutil.mask(source)[:200], "via": via, "detail": detail,
            "po": textutil.po_requested(proposal)}


def text_hash(text):
    return hashlib.sha1(" ".join(str(text or "").split()).encode("utf-8")).hexdigest()[:16]


def _keys_of(item):
    ks = item.get("keys") or ([item["key"]] if item.get("key") else [])
    return [str(k) for k in ks if k]


def _mmdd(sent):
    """받은 때(ISO · 날짜) → MMDD(한국 시각)."""
    e = to_epoch(sent)
    if e is None:
        return time.strftime("%m%d")
    if len(str(sent)) == 10:
        return str(sent)[5:7] + str(sent)[8:10]
    return dt.datetime.fromtimestamp(e, KST).strftime("%m%d")


def _next_id(reqs, prefix, mmdd):
    head = "%s-%s-" % (prefix, mmdd)
    n = 0
    for k in reqs:
        if k.startswith(head) and ID_RE.match(k):
            try:
                n = max(n, int(k[len(head):]))
            except ValueError:
                pass
    return "%s%02d" % (head, n + 1)


def _requester(p, requester):
    """요청자 — 준 이름 > 채팅이면 PO · PO 요청 줄이 있으면 PO > 대시보드면 받은 곳의 이름 > 빈칸. 이름 안의 「 · 」는 빈칸으로."""
    name = " ".join(str(requester or "").replace(" · ", " ").split())[:40]
    if name:
        return textutil.mask(name)
    if p["via"] == textutil.VIA_CHAT or p["po"]:
        return PO_NAME
    if p["via"] == textutil.VIA_DASHBOARD and p["detail"]:
        return textutil.mask(" ".join(p["detail"].replace(" · ", " ").split())[:40])
    return ""


# ---- 장부에 넣기(add-request · 되살리기) -------------------------------------------------------------------------

def plan(reqs, proposal, keys, requester=None, rid=None, now=None, origin="new-change"):
    """장부(requests.json 의 「requests」) · proposal · key 들 → (종료 코드, 알림 글, 번호, 넣을 항목 | None). 장부는 바꾸지 않는다.
    0 = 넣을 것 있음(항목) 또는 이미 있음(항목 None), 2 = 꼴 틀림."""
    from .events import KEY_RE, KEY_SEP, split_keys
    keys = split_keys(keys)
    if not keys:
        return 2, "--key 가 없음", None, None
    bad = [k for k in keys if not KEY_RE.match(k)]
    if bad:
        return 2, "key 는 <저장소 약칭>/<change 이름>: %s" % bad[0], None, None
    if origin not in ORIGINS:
        return 2, "모르는 origin: %s" % origin, None, None
    p = parse(proposal)
    if p is None:
        return 2, "proposal 에 「## 요청」 절 · 「- 받은 때: … · 받은 곳: …」 줄이 없음", None, None
    rid = (rid or "").strip()
    if rid and not ID_RE.match(rid):
        return 2, "번호는 C-MMDD-NN · D-MMDD-NN · E-MMDD-NN · V-MMDD-NN: %s" % rid, None, None
    th = text_hash(p["text"])
    # 다른 요청(지문 · 번호)에 이미 이어진 key 는 빼고(한 change 는 요청 하나에서 왔다), 모두 있으면 「이미 있음」
    own = {}
    for k, item in reqs.items():
        for key in _keys_of(item if isinstance(item, dict) else {}):
            own.setdefault(key, k)
    if p["via"] == textutil.VIA_VOICE and textutil.VOICE_ID_RE.fullmatch(p["detail"] or ""):
        rid = rid or p["detail"]                       # 음성 앞단 접수 번호 그대로
    if not rid:                                        # 같은 날 · 같은 갈래 · 같은 글이면 같은 요청(요청 하나를 change 여럿으로 나눈 때)
        for k, item in reqs.items():
            if (ID_RE.match(k) and isinstance(item, dict) and item.get("via") == p["via"] and item.get("textHash") == th
                    and str(item.get("sentAt") or "")[:10] == p["sentAt"][:10]):
                rid = k
                break
    rid = rid or _next_id(reqs, PREFIX.get(p["via"], "E"), _mmdd(p["sentAt"]))
    elsewhere = [(key, own[key]) for key in keys if key in own and own[key] != rid]
    fresh = [key for key in keys if key not in own]
    old = reqs.get(rid) if isinstance(reqs.get(rid), dict) else None
    note = ""
    if elsewhere:
        note = " · 이미 다른 요청에 있음: " + ", ".join("%s(%s)" % (key, w if ID_RE.match(w) else w[:8] + "…") for key, w in elsewhere)
    if not fresh:
        return 0, "이미 있음: %s%s" % (rid if old else "-", note), (rid if old else None), None
    item = dict(old or {})
    merged = _keys_of(item) + [k for k in fresh if k not in _keys_of(item)]
    if not old:
        item = {"id": rid, "via": p["via"], "source": p["source"], "sentAt": p["sentAt"], "by": _requester(p, requester),
                "po": bool(p["po"]), "text": p["text"], "textHash": th, "from": origin}
    elif requester and not item.get("by"):
        item["by"] = _requester(p, requester)
    item["key"] = merged[0]
    item["keys"] = merged
    item["at"] = iso(now or time.time())
    return 0, "%s: %s → %s%s" % ("덧붙임" if old else "넣음", rid, KEY_SEP.join(merged), note), rid, item


def add(proposal, keys, requester=None, rid=None, now=None, origin="new-change", dry_run=False):
    """`collect.py add-request` — requests.json 에 채팅 · 음성 요청 한 줄(또는 같은 요청에 key 덧붙임). 시트 · 저장소는 건드리지 않는다
    (다음 회차에 수집기가 「요청」 탭에 비춘다). 잠금은 link-request 와 같은 actions.lock. → (종료 코드, 알림 글, 번호)."""
    from .events import ActionsLock
    from .sheet import load_json, save_json
    with ActionsLock():
        data = load_json(config.requests_file(), {}) or {}
        data.setdefault("version", 1)
        reqs = data.setdefault("requests", {})
        code, msg, rid_, item = plan(reqs, proposal, keys, requester=requester, rid=rid, now=now, origin=origin)
        if code or item is None:
            return code, msg, rid_
        if dry_run:
            return 0, "(dry-run) " + msg, rid_
        reqs[rid_] = item
        save_json(config.requests_file(), data)
    return 0, msg, rid_


# ---- 「요청」 탭 줄 ----------------------------------------------------------------------------------------------

def _attach_text(atts):
    n = {"audio": 0, "file": 0, "link": 0}
    for a in atts or []:
        k = (a or {}).get("kind")
        n[k if k in n else "link"] += 1
    parts = [("음성 %d" % n["audio"]) if n["audio"] else "", ("파일 %d" % n["file"]) if n["file"] else "",
             ("링크 %d" % n["link"]) if n["link"] else ""]
    return " · ".join(x for x in parts if x)


def _dash_row(rec, line, link, names):
    """「받은 사건」 propose 줄(events.json 기록) · inbox 줄 · 이은 것 → 줄 모양 사전."""
    src = str((line or {}).get("source") or "")
    via, detail = textutil.source_via(src)
    if via not in (textutil.VIA_DASHBOARD, textutil.VIA_SCOUT):
        via, detail = textutil.VIA_DASHBOARD, ""
    who = ""
    if via == textutil.VIA_SCOUT:          # 「조사 · R-… · <이름>」
        rid_, _, who = detail.partition(" · ")
        place = "%s · %s" % (textutil.VIA_SCOUT, rid_) if rid_ else textutil.VIA_SCOUT
    else:
        who = detail
        place = textutil.VIA_DASHBOARD
    who = who or rec.get("by") or ""
    if names and who:
        who = names(who)
    text = textutil.mask(str((line or {}).get("text") or "")).strip()
    if not text:
        at = _attach_text((line or {}).get("attachments"))
        text = "(글 없음 — 첨부 %s)" % at if at else ""
    if len(text) > TEXT_MAX:
        text = text[:TEXT_MAX - 1] + "…"
    from .events import link_keys, linked_result     # 「받은 사건」 결과 칸과 같은 셈(한 벌)
    return {"id": "", "sentAt": rec.get("sentAt") or (line or {}).get("sentAt") or rec.get("at") or "", "place": place, "via": via,
            "by": " ".join(str(who).replace(" · ", " ").split())[:40], "text": text, "keys": link_keys(link) if link else [],
            "result": str(linked_result(rec, link) or ""), "fp": rec.get("fp")}


def _direct_row(item, names):
    via = item.get("via") if item.get("via") in textutil.VIAS else textutil.VIA_OTHER
    place = via
    if via == textutil.VIA_VOICE:
        place = "%s · %s" % (via, item.get("id")) if str(item.get("id") or "").startswith("V-") else via
    elif via == textutil.VIA_OTHER:
        place = item.get("source") or via
    by = str(item.get("by") or "")
    if names and by and by != PO_NAME:
        by = names(by)
    keys = _keys_of(item)
    from .events import KEY_SEP, RESULT_MADE
    return {"id": item.get("id") or "", "sentAt": item.get("sentAt") or item.get("at") or "", "place": place, "via": via, "by": by,
            "text": str(item.get("text") or ""), "keys": keys, "result": (RESULT_MADE % KEY_SEP.join(keys)) if keys else ""}


def entries(reqs, processed, inbox, now=None, names=None):
    """요청 장부 → 줄 모양 사전 목록(받은 때 늦은 것부터, KEEP_DAYS 안). reqs = requests.json 「requests」, processed = events.json
    「processed」, inbox = inbox.jsonl 줄들, names = 이름 맞추기(people.Names — 없으면 그대로)."""
    now = now or time.time()
    lines = {}
    for d in inbox or []:
        if isinstance(d, dict) and d.get("kind") == "propose" and d.get("fp"):
            lines[d["fp"]] = d
    out = []
    for fp, rec in (processed or {}).items():
        if not isinstance(rec, dict) or rec.get("kind") not in LINKABLE:
            continue
        line = lines.get(fp)
        if rec.get("kind") == "scout-adopt" and not line:
            continue                       # 채택이 새 요청을 내지 않은 줄(거절 · 실패)은 「조사」 탭에만
        out.append(_dash_row(rec, line, (reqs or {}).get(fp), names))
    for k, item in (reqs or {}).items():
        if ID_RE.match(k) and isinstance(item, dict):
            out.append(_direct_row(dict(item, id=k), names))
    keep = now - KEEP_DAYS * 86400
    out = [e for e in out if (to_epoch(e["sentAt"]) or now) >= keep]
    out.sort(key=lambda e: (to_epoch(e["sentAt"]) or 0, e["id"]), reverse=True)
    return out


def row(e):
    return [e["id"], e["sentAt"] or "", e["place"], e["by"], e["text"], "\n".join(e["keys"]), e["result"]]


def rows(reqs, processed, inbox, now=None, names=None):
    return [row(e) for e in entries(reqs, processed, inbox, now=now, names=names)]


def public(sheet_rows):
    """스냅숏 「requests」 — 「요청」 탭과 같은 줄을 칸 이름 → 값으로(대시보드 미리 보기용)."""
    return [dict(zip(HEADER, r)) for r in sheet_rows]


def cycle(now=None, names=None):
    """수집기 회차: 이 맥의 requests.json · events.json · inbox.jsonl → 「요청」 탭 줄. 못 읽은 파일은 빈 것으로."""
    from .sheet import load_json
    from .people import load_inbox
    reqs = (load_json(config.requests_file(), {}) or {}).get("requests") or {}
    processed = (load_json(config.events_file(), {}) or {}).get("processed") or {}
    return rows(reqs, processed, load_inbox(), now=now, names=names)
