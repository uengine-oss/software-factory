"""저널 — 화면 곁의 「새 소식」 패널이 읽을, change 마다의 때가 있는 소식 (2026-12-30 dashboard-journal-panel).

새 탭도 새 기록 흐름도 만들지 않는다. 이미 있는 장부에서 때와 함께 골라 「변경」의 한 칸(COL)과 스냅숏 `news` 에 싣는다:
  사진    progress/uploads.json 의 올린 때(진행 화면) · 결과물 가운데 사진
  결과물  record.md 의 데모 · 문서(results.card). 적힌 때가 없으므로 수집기가 처음 본 때를 journal.json 에 남긴다
  단계    stages.json 의 단계 기록 가운데 볼만한 것만(접수 · 구현 중 · 보류는 싣지 않고, 병합 실패 ↔ 검수 대기 왕복은 한 번)
답 · 승인 요청 · 방향 바꿈은 이미 다른 탭과 칸에 때가 있으므로 화면이 그대로 읽는다.

칸의 꼴(글의 뜻은 읽지 않는다 — 정해진 자리와 낱말뿐):
  <key> · 소식 N | <key> · 비공개
  <때> · 사진 · <드라이브 id>[:<묶음의 첫 사진 id>] · <이름>
  <때> · 결과물 · <영상|문서|폴더|파일>:<yt|drive|folder|…>:<id> · <이름>
  <때> · 단계 · <단계 이름>
첫 줄의 key 는 이 열을 모르는 옛 수집기가 줄을 옮겼을 때 남의 소식을 읽지 않게 견주는 것이다. 칸이 비었으면 모르는 것이라 화면이 싣지 않는다.
고객 비공개 저장소는 「비공개」만 적는다 — 화면은 그 change 에 걸린 승인 요청 · 질문까지 저널에서 뺀다.
"""
import os

from . import config, people, results, textutil, throughput
from .core import iso, to_epoch

COL = "소식"
DAYS = 14                                        # 화면이 보이는 기간과 같다(journal.js KEEP_DAYS)
MAX_PICS, MAX_RESULTS, MAX_STAGES = 12, 8, 8     # change 마다 — 칸이 끝없이 길어지지 않게
NAME_MAX = 60
NEAR = 3600                                      # 앞 사진과 한 시간 안이면 같은 글
FORGET_DAYS = 120                                # 이만큼 안 보인 change 는 장부에서 지운다
PIC, RESULT, STAGE = "사진", "결과물", "단계"
REVIEW, FAIL, DROP, DONE = "검수 대기", "병합 실패", "버림", "반영됨"
DOC_REVIEWS = ("proposal 검토", "spec 검토", "design 검토")
MERGED = ("스펙 반영 대기", "종료")


def file():
    return os.path.join(config.STATE_DIR, "journal.json")


def _name(s):
    s = textutil.mask(" ".join(str(s or "").split()))      # 가린 뒤에 자른다
    return s if len(s) <= NAME_MAX else s[:NAME_MAX - 1] + "…"


def stages(rows):
    """단계 기록 [(때, 단계, 검수 요청 줄 시각)…] → [(때, 이름)] 볼만한 것만.
    기록의 첫 줄은 그때 바뀐 것이 아니라 그때 처음 본 것이라 쓰지 않는다(검수 요청 줄에 적힌 시각은 예외).
    반영됨 · 병합 실패는 검수 요청 한 번에 하나 — 다시 요청하기 전의 왕복은 같은 소식이다."""
    reqs = [t for t in throughput.review_requests(rows) if not rows or t != rows[0][0]]
    out = [(t, REVIEW) for t in reqs]
    last, prev = {}, None
    for t, st, _ in rows:
        name = DONE if st in MERGED else st if st in (FAIL, DROP) + DOC_REVIEWS else None
        if prev is not None and st != prev and name and not (name == DONE and prev in MERGED):
            turn = sum(1 for r in reqs if r <= t)
            if last.get(name) != turn:
                last[name] = turn
                out.append((t, name))
        prev = st
    return sorted(out)


def _results(ent, r, now):
    """결과물 → [(때, item)]. 처음 보는 change 의 것은 언제 나왔는지 모르므로 때 없이 적어 두고 싣지 않는다. → (목록, 장부가 바뀌었는지)."""
    known, dirty = ent.get("results"), False
    base = known is None
    known = ent.setdefault("results", {})
    if base:
        dirty = True
    out = []
    for i in r["items"]:
        k = "%s:%s" % (i["src"], i["id"])
        if k not in known:
            known[k] = None if base or i.get("old") else int(now)
            dirty = True
        if known[k]:
            out.append((known[k], i))
    return out, dirty


def _groups(ent, pics, since):
    """사진 → 그 글의 첫 사진 id(화면이 쓰는 글 번호). → ({id: 첫 id}, 장부가 바뀌었는지).
    한 번 정한 묶음은 장부에 남긴다 — 사진이 더 붙거나 앞 사진이 칸 · 장부에서 빠져도 글 번호가 그대로다."""
    old, out, last = ent.get("groups") or {}, {}, None
    for fid, (at, _) in sorted(pics.items(), key=lambda x: (x[1][0], x[0])):
        if at >= since:
            out[fid] = old.get(fid) or (out[last[0]] if last and at - last[1] <= NEAR else fid)
            last = (fid, at)
    if out == old:
        return out, False
    ent["groups"] = out
    return out, True


def items_of(c, ups, rows, seen, now, ent):
    """→ ([{at, kind, ref|stage, group?, name}] 새것부터, 장부가 바뀌었는지)."""
    since = now - DAYS * 86400
    pics = {f["id"]: (f["at"], os.path.basename(rel)) for rel, f in ((ups or {}).get("files") or {}).items() if f.get("id") and f.get("at")}
    other = []
    for at, i in seen:
        if i["kind"] == results.IMAGE and i["src"] == "drive":
            pics.setdefault(i["id"], (at, i.get("name") or "사진"))
        else:
            other.append((at, i))
    late = lambda xs, n: sorted((x for x in xs if since <= x[0] <= now + 300), key=lambda x: (-x[0], str(x[1])))[:n]
    group, dirty = _groups(ent, pics, since)
    out = [dict({"at": iso(at), "kind": PIC, "ref": fid, "name": _name(name)}, **({"group": group[fid]} if group[fid] != fid else {})) for at, fid, name in late([(at, fid, n) for fid, (at, n) in pics.items()], MAX_PICS)]
    out += [{"at": iso(at), "kind": RESULT, "ref": "%s:%s:%s" % (results.KIND_KO[i["kind"]], i["src"], i["id"]), "name": _name(i.get("name") or results.KIND_KO[i["kind"]])}
            for at, _, i in late([(at, i["id"], i) for at, i in other], MAX_RESULTS)]
    out += [{"at": iso(at), "kind": STAGE, "stage": st} for at, st in late(stages(rows), MAX_STAGES)]
    return sorted(out, key=lambda x: x["at"], reverse=True), dirty


def cycle(changes, repos, now, log=None):
    """회차마다 — change 마다 news 를 붙인다. 한 change 를 못 읽으면 그 change 만 비운다(화면이 싣지 않음)."""
    closed = {r["short"] for r in repos if r.get("customer_private")}
    known = {r["short"] for r in repos}
    from .sheet import load_json, save_json      # sheet 가 이 모듈의 칸을 부른다
    path = os.path.join(config.progress_dir(), "uploads.json")
    ups = load_json(path, None)
    blind = ups is None and os.path.exists(path)       # 있는데 못 읽음 — 이번 회차에 사진이 없을 뿐, 정해 둔 묶음은 지우지 않는다
    ups = ups or {}
    hist = people.load_history()
    led = load_json(file(), None)
    lost = led is None and os.path.exists(file())      # 있는데 못 읽음 — 빈 것으로 알고 덮어쓰지 않는다. 결과물만 이번 회차에 빠진다
    if lost and log:
        log("저널 장부를 읽지 못함: %s — 이번 회차에는 결과물을 싣지 않음" % file())
    led = led or {}
    if not isinstance(led.get("changes"), dict):
        led = {"version": 1, "changes": {}}
    book, today, dirty = led["changes"], iso(now)[:10], False
    for c in changes:
        c["news"] = None
        short = c["key"].split("/")[0]
        if short in closed or short not in known:
            c["news"] = {"private": True, "items": []}
            continue
        try:
            ent = book.setdefault(c["key"], {})
            if ent.get("seen") != today:
                ent["seen"], dirty = today, True
            seen, new = _results(ent, c["results"], now) if c.get("results") else ([], False)
            part = blind or c.get("results") is None      # 사진을 다 보지 못한 회차 — 묶음을 고쳐 쓰지 않는다
            items, grouped = items_of(c, ups.get(c["key"]), people._hist_rows(hist, c["key"]), seen, now, dict(ent) if part else ent)
            dirty = dirty or new or (grouped and not part)
            c["news"] = {"items": items}
        except Exception as e:  # noqa: BLE001
            if log:
                log("저널 소식 실패: %s: %r" % (c["key"], e))
    cut = now - FORGET_DAYS * 86400
    for key in [k for k, v in book.items() if (to_epoch(v.get("seen")) or 0) < cut]:
        del book[key]
        dirty = True
    if dirty and not lost:
        save_json(file(), led)


def cell(c):
    """시트 「소식」 칸."""
    n = c.get("news")
    if not n:
        return ""
    if n.get("private"):
        return "%s · 비공개" % c["key"]
    return "\n".join(["%s · 소식 %d" % (c["key"], len(n["items"]))] +
                     [" · ".join([x["at"], x["kind"], x.get("stage") or x["ref"] + (":" + x["group"] if x.get("group") else "")] + ([x["name"]] if x.get("name") else [])) for x in n["items"]])
