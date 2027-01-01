"""주간 보고 — 지난 7일의 일을 고르고, 미리 써 둔 큐카드와 지금 사실을 한 벌로 엮는다(쓰기는 briefmake.py · tools/briefing.py, 보기는 voice/voicefront/briefing.py).

큐카드 = 한 일을 발표할 글과 가리킬 자리: 문장(자막 · 읽을 글), 함께 보일 기존 영상의 시작과 끝, 사진, 설계 그림에서 짚을 요소, 근거, 만든 때.
영상이나 소리를 새로 만들어 두지 않는다 — 영상은 이미 있는 것을 그 자리에서 틀고, 글은 발표할 때 목소리 서버(TTS)나 실시간 대화가 읽는다.

자리: `<STATE_DIR>/briefing/` — 이 맥에만. 지난 보고와 큐카드는 저절로 지우지 않는다.
- plan.json                     차례(큰 일 · 그 밖에 한 일) — 모델이 짠 것. 없으면 비즈니스 가치 차례
- cards/<일>/<지문>.json,  cards/<일>/now.json = 지금 쓰는 지문
- editions/<날짜>.json          그날까지의 보고 한 벌(지난 보고 다시 보기)
- voice/<글 지문>.wav           그 자리에서 읽은 소리를 잠깐 남겨 둔 것(briefvoice.py) — 다시 볼 때 · 뒤로 갈 때 또 만들지 않게
- private/…                     고객 비공개 일은 위와 똑같은 꼴로 **따로**. 밖에서 접속하면 이 폴더를 아예 읽지 않는다
- seen.json                     사람마다 어디까지 봤는지,  watching.json = 지금 보는 사람이 있음(보는 동안에는 쓰지 않는다)
- usage.jsonl                   모델 비용(원고 쓰기 · 말 알아듣기)
- hushed.json                   공개 저장소의 일이지만 특정 고객의 내용이라 가려 둔 것(쌓임)

차례는 values.json 의 점수(PO 가 정한 것 먼저)에서 출발한다. 단계 · 점수 · 건수는 큐카드에 넣지 않고 볼 때마다 지금 장부에서 읽는다 — 써 둔 말이 틀린 말이 되지 않게.
"""
import contextlib
import datetime as dt
import json
import os
import re
import tempfile
import threading

from . import config, filelock, issues, textutil, values
from .core import KST, iso, to_epoch

DAYS, MINUTES = 7, 10
MINUTES_MIN, MINUTES_MAX = 2, 30
BIG_MAX = 8                     # 한 장면씩 보이는 큰 일(모델이 5~8개로 고른다)
BIG_DEFAULT = 7                 # 모델이 아직 차례를 짜지 않았을 때
KEEP_SCENES = 3                 # 시간이 모자라도 남기는 큰 일
DONE, REVIEW = ("종료", "스펙 반영 대기", "병합 실패"), "검수 대기"
WAITING = (REVIEW, "병합 실패")      # 아직 반영 전 — 검수를 요청한 때로 세고, 볼 결과가 있어야 담는다
WATCH_SEC = 150                 # 화면이 이 안에 알렸으면 보는 중
CPS = 6.8                       # 1초에 읽는 글자 — 보고 시간을 어림하고, 소리가 없을 때 자막을 넘기는 빠르기
BEAT_MIN = 2.6
LEVELS = ("sum", "detail", "how")
OPEN, REST, CLOSE = "_open", "_rest", "_close"
SLUG_RE = re.compile(r"(_open|_rest|_close|[a-z0-9][a-z0-9-]{0,30}--[A-Za-z0-9][A-Za-z0-9._-]{0,120})")
FP_RE = re.compile(r"[0-9a-f]{12}")
LINES = {"wait": ("이 일은 아직 발표 준비를 못 했습니다. 지금 있는 기록으로 보여 드립니다.",) * 2,     # 큐카드가 없을 때 읽는 말 — (자막, 읽을 글)
         "open": ("지난 7일 동안 한 일을 가치가 큰 것부터 보여 드립니다.", "지난 칠 일 동안 한 일을 가치가 큰 것부터 보여 드립니다."),
         "rest": ("그 밖에 한 일입니다.",) * 2, "close": ("여기까지입니다. 더 보고 싶은 일이 있으면 말씀해 주세요.",) * 2}
STAGE_NOTE = {REVIEW: "아직 반영 전", "스펙 반영 대기": "반영 끝 · 스펙 정리 중", "병합 실패": "병합하다 멈춤"}


# ---- 자리 · 파일 ----------------------------------------------------------------------------------------

def root(private=False):
    d = os.path.join(config.STATE_DIR, "briefing")
    return os.path.join(d, "private") if private else d


def slug(key):
    return key if key.startswith("_") else key.replace("/", "--", 1)


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def read_guard(path, default):
    """무엇이 비공개인지 적힌 파일 — 없으면 default, 있는데 읽지 못하면 멈춘다(빈 목록으로 보면 비공개 일이 공개로 나간다)."""
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    if not isinstance(d, type(default)):
        raise ValueError("비공개 목록의 꼴이 맞지 않음: " + os.path.basename(path))
    return d


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".tmp-")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


# ---- 모델 비용 ------------------------------------------------------------------------------------------

_use = threading.Lock()


GUESS = {"plan": 0.5, "write": 0.6, "fix": 0.2, "check": 0.1, "say": 0.002}     # 답을 받기 전에 시간이 다 된 부름의 비용(달러) — 지금까지 든 가장 큰 값쯤으로 센다


def note_use(what, key, meta, now):
    """모델을 부를 때마다 한 줄 — what: plan · write · fix · check(원고) · say(말 알아듣기). 시간 초과로 비용을 모르면 어림값으로 세어 하루 한도를 지킨다."""
    usd = meta.get("total_cost_usd")
    guess = usd is None and meta.get("late")
    row = {"at": iso(now), "what": what, "key": key, "model": meta.get("model"), "usd": GUESS.get(what, 0.5) if guess else usd, "took": meta.get("took"),
           **({"guess": True} if guess else {}), **({"error": meta["error"]} if meta.get("error") else {})}
    p = os.path.join(root(), "usage.jsonl")
    with _use:
        os.makedirs(os.path.dirname(p), mode=0o700, exist_ok=True)
        with open(p, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def used(now, days=1, talk=False):
    """지난 24시간(days 일)의 모델 비용(달러). 저절로 쓰는 원고의 비용이고, talk 이면 사람이 말해서 부른 말 알아듣기의 비용."""
    n = 0.0
    try:
        with open(os.path.join(root(), "usage.jsonl"), encoding="utf-8") as f:
            for ln in f:
                try:                       # 쓰다 끊긴 줄 하나 때문에 그 뒤의 비용을 빠뜨리지 않는다
                    r = json.loads(ln)
                    if to_epoch(r.get("at")) > now - days * 86400 and (r.get("what") == "say") == talk:
                        n += float(r.get("usd") or 0)
                except (ValueError, TypeError, AttributeError):
                    continue
    except OSError:
        pass
    return round(n, 3)


def now_of(key, private=False):
    return read_json(os.path.join(root(private), "cards", slug(key), "now.json"), {}) or {}


def load_card(key, fp, private=False):
    """써 둔 큐카드. 공개 쪽인데 함께 보고 쓴 일(folds — 여는 말이면 그때 목록)이 지금은 비공개면 없는 것으로 친다 — 그 일의 내용이 남아 있을 수 있어, 새로 쓸 때까지 장부의 글로 보인다."""
    if not fp or not FP_RE.fullmatch(fp):
        return None
    p = read_json(os.path.join(root(private), "cards", slug(key), fp + ".json"))
    if not (isinstance(p, dict) and p.get("levels")) or not private and ("folds" not in p or any_private(p["folds"])):   # 무엇을 보고 썼는지 적혀 있지 않은 글도 쓰지 않는다
        return None
    return p


def save_card(card, private, now):
    """큐카드를 남기고 지금 쓰는 것으로 바꾼다."""
    d = os.path.join(root(private), "cards", slug(card["key"]))
    write_json(os.path.join(d, card["fp"] + ".json"), {"folds": [], **card})
    write_json(os.path.join(d, "now.json"), {"fp": card["fp"], "at": iso(now)})


def drop_now(key):
    """지금 쓰는 큐카드가 없는 것으로 — 정해 둔 한마디로 돌아간다(써 둔 글은 지난 보고를 위해 남음)."""
    with contextlib.suppress(FileNotFoundError):
        os.unlink(os.path.join(root(), "cards", slug(key), "now.json"))


def say_of(side, sl, fp, beat):
    """화면이 가리킨 문장의 읽을 글 → (글, 비공개인지). 없으면 (None, False). side 가 line 이면 큐카드가 없을 때의 말이다."""
    if side == "line":
        return (LINES[beat][1], False) if beat in LINES else (None, False)
    if side not in ("pub", "prv") or not SLUG_RE.fullmatch(sl or ""):
        return None, False
    key = sl if sl.startswith("_") else sl.replace("--", "/", 1)
    c = load_card(key, fp, side == "prv")
    return next((x["say"] for lv in (c or {}).get("levels", {}).values() for x in lv["beats"] if x["id"] == beat), None), side == "prv" or is_private(key)


# ---- 고르기 --------------------------------------------------------------------------------------------

def private_shorts():
    """고객 비공개 저장소의 약칭(repos.json customer_private)."""
    d = read_guard(config.REPOS_FILE, {})
    return {r.get("short") for r in d.get("repos") or [] if r.get("customer_private")}


HUSH = "비공개 일"          # 비공개 일을 밖의 모델 · 엔진에 알릴 때의 이름


def hushed_keys():
    """공개 저장소의 일이지만 특정 고객의 내용이라 가려 둔 것 — 한 번 가리면 차례를 다시 짜도, 7일을 벗어나도 남는다(지난 보고에서도 가리려고)."""
    return set(read_guard(os.path.join(root(), "hushed.json"), [])) | set(load_plan(False).get("customer") or [])


def hush(keys):
    """가려 둘 일을 더하고, 이미 공개 쪽에 써 둔 그 일의 큐카드를 비공개 쪽으로 옮긴다(그 일을 함께 보고 쓴 다른 큐카드는 load_card 가 거른다)."""
    p = os.path.join(root(), "hushed.json")
    with filelock.held(p + ".lock"):
        write_json(p, sorted(set(read_guard(p, [])) | set(keys)))
    for k in keys:
        src, dst = (os.path.join(root(x), "cards", slug(k)) for x in (False, True))
        if os.path.isdir(src):
            os.makedirs(dst, mode=0o700, exist_ok=True)
            for n in os.listdir(src):
                os.replace(os.path.join(src, n), os.path.join(dst, n))
            os.rmdir(src)


def any_private(keys):
    if not keys:
        return False
    shorts, gone = private_shorts(), hushed_keys()
    return any(k.split("/")[0] in shorts or k in gone for k in keys)


def still_public(spots, keys):
    """띄워 둔 화면이 지금 보이는 것 — 문장 자리(voice 주소)와 일의 key 가 지금도 모두 공개인가. 하나라도 가려졌거나 거둔 큐카드면 False."""
    said = [say_of(*x) if len(x) == 4 else (None, False) for x in (str(v).split("/") for v in spots)]
    return bool(said) and all(text and not private for text, private in said) and not any_private([str(k) for k in keys if k])


def is_private(key, shorts=None):
    """고객 비공개 일인가 — 비공개 저장소이거나, 특정 고객의 일로 가려 둔 것."""
    return key.split("/")[0] in (private_shorts() if shorts is None else shorts) or key in hushed_keys()


def when(c, e):
    """결과가 나온 때(epoch) — 검수 대기와 병합하다 멈춘 일은 검수를 요청한 때, 끝난 일은 병합한 때(없으면 끝난 때 · 보관한 날). 기록을 늦게 닫은 옛일이 이번 주로 들어오지 않게 병합한 때가 먼저다."""
    if c.get("stage") in WAITING:
        return to_epoch(c.get("reviewRequest")) or None
    return to_epoch((c.get("pr") or {}).get("mergedAt")) or to_epoch(e.get("endedAt")) or to_epoch(c.get("archivedAt")) or None


def videos_of(c):
    """볼 수 있는 영상 — 유튜브(팝업으로 틂) · 드라이브(새 탭)."""
    out = [{"id": v["id"], "label": v.get("label") or "영상", "src": "yt"} for v in c.get("videos") or [] if v.get("id")]
    have = {v["id"] for v in out}
    for r in (c.get("results") or {}).get("items") or []:
        if r.get("kind") == "video" and r.get("id") and r["id"] not in have:
            out.append({"id": r["id"], "label": r.get("name") or "영상", "src": r.get("src") or "drive"})
    return out


def pool(changes, vals, now, days=DAYS, private=()):
    """지난 days 일에 결과가 나온 일 → [{key, title, repo, stage, bv, at, type, private, videos, chain, gist, why}] (BV 큰 순, 같으면 최근 순)."""
    out, hush_ = [], hushed_keys()
    for c in changes:
        st = c.get("stage")
        if st not in DONE and st != REVIEW:
            continue
        e = vals.get(c["key"]) or {}
        t = when(c, e)
        if not t or t < now - days * 86400 or t > now + 3600:
            continue
        if st in WAITING and not (c.get("videos") or (c.get("results") or {}).get("items")):
            continue                                        # 아직 반영 전인데 볼 결과도 없다
        s = values.current(e)[0]
        ai = e.get("ai") or {}
        out.append({"key": c["key"], "title": issues.one_line(c.get("title") or c["key"], 160), "repo": c.get("repoShort") or c["key"].split("/")[0], "stage": st,
                    "bv": values.bv(s) if s else None, "at": iso(t), "type": c.get("type") or "", "private": c["key"].split("/")[0] in private or c["key"] in hush_,
                    "videos": videos_of(c), "chain": e.get("chain") or [], "gist": issues.one_line(e.get("gist") or "", 200), "why": (ai.get("why") or {}).get("user") or ""})
    return sorted(out, key=lambda x: (-(x["bv"] or 0), -to_epoch(x["at"])))


def folded(items):
    """이어 고친 일은 앞일에 묶는다 → {묶일 key: 대표 key}. 같은 이음에서 이번 주에 든 것 가운데 점수가 가장 큰 일이 대표다."""
    by, up = {x["key"]: x for x in items}, {}

    def top(k):
        while up.get(k, k) != k:
            k = up[k]
        return k

    for x in items:
        for k in x["chain"]:
            if k in by and by[k]["private"] == x["private"]:
                a, b = top(x["key"]), top(k)
                if a != b:
                    hi, lo = sorted((by[a], by[b]), key=lambda y: (-(y["bv"] or 0), to_epoch(y["at"])))
                    up[lo["key"]] = hi["key"]
    return {k: top(k) for k in up if top(k) != k}


def load_plan(private=False):
    p = read_json(os.path.join(root(private), "plan.json"))
    return p if isinstance(p, dict) and p.get("v") == 1 else {}


def arrange(items, plan):
    """차례 — 모델이 짠 plan 에 지금 장부를 맞춘다 → (큰 일 [card], 그 밖 [{name, items}]). 창을 벗어난 일은 빠지고, plan 뒤에 끝난 일은 점수로 자리를 찾는다."""
    by = {x["key"]: x for x in items}
    fold = {k: v for k, v in (plan.get("fold") or {}).items() if k in by and v in by and k != v} if plan else {}
    known = set(plan.get("known") or []) if plan else set()
    for k, v in folded([x for x in items if x["key"] not in known]).items():
        fold.setdefault(k, v)
    for k, v in folded(items).items():                       # 새로 끝난 이어 고친 일 → 이미 plan 에 있는 앞일로
        if k not in known:
            fold.setdefault(k, v)
    # 대표가 다시 다른 일에 묶였으면 끝까지 따라간다(서로 물린 것은 푼다)
    for k in list(fold):
        seen, t = {k}, fold[k]
        while t in fold and t not in seen:
            seen.add(t)
            t = fold[t]
        if t in seen:
            fold.pop(k)
        else:
            fold[k] = t

    def card(x, lift=""):
        kids = [by[k] for k, v in fold.items() if v == x["key"]]
        return {**x, "lift": lift, "folds": [{"key": y["key"], "title": y["title"]} for y in kids]}

    if plan:
        big = [card(by[b["key"]], b.get("lift") or "") for b in plan.get("big") or [] if b["key"] in by and b["key"] not in fold]
        floor = min([b["bv"] or 0 for b in big if not b["lift"]] or [99])
        fresh = [x for x in items if x["key"] not in known and x["key"] not in fold]
        for x in fresh:
            if big and (x["bv"] or 0) > floor or not big:
                i = next((n for n, b in enumerate(big) if not b["lift"] and (b["bv"] or 0) < (x["bv"] or 0)), len(big))
                big.insert(i, card(x))
        spill, big = big[BIG_MAX:], big[:BIG_MAX]
    else:
        top = [x for x in items if x["key"] not in fold]
        big, spill = [card(x) for x in top[:BIG_DEFAULT]], []
    used = {b["key"] for b in big} | set(fold)
    rest, placed = [], set()
    for n, g in enumerate((plan.get("rest") or []) if plan else []):
        rows = [{"key": r["key"], "line": r.get("line") or by[r["key"]]["title"]} for r in g.get("items") or [] if r["key"] in by and r["key"] not in used and r["key"] not in placed]
        placed |= {r["key"] for r in rows}
        if rows:
            rest.append({"name": g.get("name") or "그 밖", "items": rows, "n": n})      # n: 묶음 말이 짚는 번호 — 앞에 묶음이 끼거나 빠져도 말과 강조가 어긋나지 않게
    left = [x for x in items if x["key"] not in used and x["key"] not in placed]
    lines = plan.get("lines") or {} if plan else {}
    if left:
        rest.append({"name": "이어서 끝난 일" if plan else "그 밖에 한 일", "items": [{"key": x["key"], "line": lines.get(x["key"]) or x["title"]} for x in left]})
    for x in spill:
        rest and rest[-1]["items"].append({"key": x["key"], "line": x["title"]}) if x["key"] not in {r["key"] for g in rest for r in g["items"]} else None
    return big, rest


# ---- 한 벌 --------------------------------------------------------------------------------------------

def parts(changes, vals, now, private=False, shorts=None, plan=None):
    """보고 한 벌의 재료(공개 또는 비공개 하나) — 이대로 editions 에 남긴다."""
    shorts = private_shorts() if shorts is None else shorts
    plan = load_plan(private) if plan is None else plan
    items = pool(changes, vals, now, private=shorts)
    mine = [x for x in items if x["private"] == private]
    big, rest = arrange(mine, plan)
    for b in big:
        b["fp"] = now_of(b["key"], private).get("fp")
    out = {"v": 1, "at": iso(now), "from": iso(now - DAYS * 86400), "to": iso(now), "total": len(mine), "big": big, "rest": rest,
           "restItems": {x["key"]: {k: x[k] for k in ("title", "repo", "stage", "bv", "at", "videos")} for g in rest for r in g["items"] for x in mine if x["key"] == r["key"]}}
    for name in (OPEN, REST, CLOSE):
        out[name] = now_of(name, private).get("fp")
    return out


def demote(pub, prv):
    """비공개 큰 일 가운데 공개 큰 일의 가장 낮은 점수보다 낮은 것은 비공개 「그 밖에 한 일」로 보낸다 — 두 차례를 따로 짜서 작은 일이 큰 일 자리에 오르는 것을 막는다."""
    floor = min([x["bv"] or 0 for x in pub["big"] if not x.get("lift")] or [0])
    low = [x for x in prv["big"] if (x["bv"] or 0) < floor]
    if not low:
        return prv
    return {**prv, "big": [x for x in prv["big"] if x not in low], "rest": [{"name": "비공개 저장소의 일", "items": [{"key": x["key"], "line": x["title"]} for x in low]}] + prv["rest"],
            "restItems": {**prv["restItems"], **{x["key"]: {k: x[k] for k in ("title", "repo", "stage", "bv", "at", "videos")} for x in low}}}


def hushed(pub, prv, shorts=None):
    """지난 보고를 다시 볼 때 — 남긴 뒤에 가려진 고객의 일을 공개 재료에서 비공개 재료로 옮긴다. 그 이름을 부를 수 있는 여는 말 · 묶음 말은 정해 둔 한마디로 → (공개, 비공개)."""
    keys, shorts = hushed_keys(), private_shorts() if shorts is None else shorts
    late = lambda k: k.split("/")[0] in shorts or k in keys  # noqa: E731
    big = [{**x, "private": True} for x in pub["big"] if late(x["key"])]
    rows = [r for g in pub["rest"] for r in g["items"] if late(r["key"])]
    folds = any(late(f["key"]) for x in pub["big"] for f in x.get("folds") or [])
    if not (big or rows or folds):
        return pub, prv
    gone, info, old = {x["key"] for x in big + rows}, pub.get("restItems", {}), prv or {"big": [], "rest": [], "restItems": {}, "total": 0}
    rest = [{**g, "items": [r for r in g["items"] if r["key"] not in gone]} for g in pub["rest"]]
    keep = [{**x, "folds": [f for f in x.get("folds") or [] if not late(f["key"])]} for x in pub["big"] if x["key"] not in gone]
    return ({**pub, "big": keep, "rest": [g for g in rest if g["items"]], "total": pub["total"] - len(gone), OPEN: None, REST: None, CLOSE: None, "restItems": {k: v for k, v in info.items() if k not in gone}},
            {**old, "big": old["big"] + big, "rest": old["rest"] + ([{"name": "비공개로 옮긴 일", "items": rows}] if rows else []), "total": old["total"] + len(gone),
             "restItems": {**old["restItems"], **{k: v for k, v in info.items() if k in gone}}})


def hidden_count(changes, vals, now, shorts=None):
    """밖에서 접속한 화면에 알릴 비공개 일의 건수(이름 없이)."""
    shorts = private_shorts() if shorts is None else shorts
    return sum(1 for x in pool(changes, vals, now, private=shorts) if x["private"])


def cap_secs(text):
    return round(max(BEAT_MIN, len(re.sub(r"\s", "", text or "")) / CPS), 1)


def _level(card, name, private):
    lv = (card.get("levels") or {}).get(name)
    if not lv or not lv.get("beats"):
        return None
    at = "%s/%s/%s/" % ("prv" if private else "pub", slug(card["key"]), card["fp"])
    beats = [{"id": x["id"], "cap": x["cap"], "say": x["say"], "secs": cap_secs(x["say"]), "voice": at + x["id"], "show": x.get("show"), "focus": x.get("focus") or [], "core": bool(x.get("core", True))} for x in lv["beats"]]
    return {"beats": beats, "secs": round(sum(x["secs"] for x in beats), 1), "shows": lv.get("shows") or [], "points": lv.get("points") or [], "diagram": lv.get("diagram")}


def _line(name, show=None):
    cap, said = LINES[name]
    return {"id": name, "cap": cap, "say": said, "secs": cap_secs(said), "voice": "line/-/-/" + name, "show": show, "focus": [], "core": True}


def fallback(card):
    """아직 큐카드가 없는 일 — 장부에 있는 사실과 영상으로 대신한다."""
    yt = next((v for v in card["videos"] if v["src"] == "yt"), None)
    beat = _line("wait", 0 if yt else None)
    return {"beats": [beat], "secs": beat["secs"], "shows": [{"kind": "yt", "video": yt["id"], "from": 0, "to": 0, "alt": yt["label"]}] if yt else [], "points": [], "diagram": None}


def pick_video(videos, kind):
    """장부가 붙인 이름표가 그 종류(「데모」 · 「설명」)인 첫 영상 — 가르는 법은 수집기의 것 하나를 쓴다."""
    return next((v for v in videos if textutil._last_kind(v["label"]) == kind), None)


def scene_of(card, private, stage_now):
    key, cue = card["key"], load_card(card["key"], card.get("fp"), private)
    demo = pick_video(card["videos"], "데모") or next((v for v in card["videos"] if textutil._last_kind(v["label"]) != "설명"), None)
    how = pick_video(card["videos"], "설명")
    st = stage_now or card["stage"]
    out = {"id": key, "kind": "work", "key": key, "title": (cue or {}).get("title") or card["title"], "fullTitle": card["title"], "line": (cue or {}).get("line") or "", "repo": card["repo"],
           "stage": st, "stageNote": STAGE_NOTE.get(st, ""), "when": card["at"], "bv": card["bv"], "lift": card.get("lift") or "", "private": private, "folds": card.get("folds") or [],
           "ready": bool(cue), "about": "" if cue else card.get("why") or card.get("gist") or "", "madeAt": (cue or {}).get("madeAt") or "", "sources": (cue or {}).get("sources") or [], "levels": {}}
    lv = out["levels"]
    lv["sum"] = _level(cue, "sum", private) if cue else fallback(card)
    for name, vid in (("detail", demo), ("how", how)):
        got = _level(cue, name, private) if cue else None
        if got or vid:
            lv[name] = {**(got or {"beats": [], "secs": 0, "shows": [], "points": [], "diagram": None}), "video": vid}
    return out


def fit(scenes, fixed, minutes):
    """전체 시간에 맞춘다 — 큰 일부터 시간을 준다. 모자라면 뒤의 큰 일을 「그 밖에 한 일」로 보내고(적어도 KEEP_SCENES 개는 남김), 남으면 앞에서부터 덧붙인 문장까지 보인다."""
    target = minutes * 60 - fixed

    def core(s):
        b = [x for x in s["levels"]["sum"]["beats"] if x["core"]]
        return sum(x["secs"] for x in b or s["levels"]["sum"]["beats"])

    keep, cut = list(scenes), []
    while len(keep) > KEEP_SCENES and sum(core(s) for s in keep) > target:
        cut.insert(0, keep.pop())
    total = sum(core(s) for s in keep)
    for s in keep:
        lv = s["levels"]["sum"]
        full = lv["secs"]
        if total + full - core(s) <= target:
            total += full - core(s)
        else:
            lv["beats"] = [x for x in lv["beats"] if x["core"]] or lv["beats"]
            lv["secs"] = round(sum(x["secs"] for x in lv["beats"]), 1)
    return keep, cut


def _plain(key, fp, name):
    """여는 말 · 그 밖 · 맺는 말 — 큐카드가 없으면 정해 둔 한마디."""
    c = load_card(key, fp)
    one = _line(name)
    return (_level(c, "sum", False) if c else None) or {"beats": [one], "secs": one["secs"], "shows": [], "points": [], "diagram": None}


def deck(pub, prv=None, hidden=0, minutes=MINUTES, stages=None, edition=None):
    """화면이 받는 보고 한 벌. prv = 비공개 재료(이 맥 화면에서만 — 밖이면 None 이고 건수 hidden 만)."""
    stages = stages or {}
    minutes = max(MINUTES_MIN, min(MINUTES_MAX, int(minutes or MINUTES)))
    prv = demote(pub, prv) if prv else None
    big = [scene_of(b, False, stages.get(b["key"])) for b in pub["big"]]
    for b in (prv or {}).get("big") or []:                      # 비공개 일은 점수로 자리만 찾는다(글은 섞지 않음)
        i = next((n for n, s in enumerate(big) if not s["lift"] and (s["bv"] or 0) < (b["bv"] or 0)), len(big))
        big.insert(i, scene_of(b, True, stages.get(b["key"])))
    rest = [{**g, "private": False} for g in pub["rest"]] + [{**g, "private": True} for g in (prv or {}).get("rest") or []]
    info = {**pub.get("restItems", {}), **((prv or {}).get("restItems") or {})}
    opening = {"id": "open", "kind": "open", "title": "지난 7일 보고", "private": False, "levels": {"sum": _plain(OPEN, pub.get(OPEN), "open")}}
    closing = {"id": "close", "kind": "close", "title": "마칩니다", "private": False, "levels": {"sum": _plain(CLOSE, pub.get(CLOSE), "close")}}
    other = {"id": "rest", "kind": "rest", "title": "그 밖에 한 일", "private": False, "levels": {"sum": _plain(REST, pub.get(REST), "rest")}}
    fixed = sum(s["levels"]["sum"]["secs"] for s in (opening, closing, other))
    keep, cut = fit(big[:BIG_MAX + 2], fixed, minutes)
    if cut or big[BIG_MAX + 2:]:
        late = cut + big[BIG_MAX + 2:]
        info.update({s["key"]: {"title": s["fullTitle"], "repo": s["repo"], "stage": s["stage"], "bv": s["bv"], "at": s["when"], "videos": [v for lv in s["levels"].values() for v in [lv.get("video")] if v]} for s in late})
        for p in (True, False):                                 # 비공개 일은 줄인 묶음에서도 따로 — 표시가 남게
            rows = [{"key": s["key"], "line": s["line"] or s["title"]} for s in late if s["private"] is p]
            if rows:
                rest.insert(0, {"name": "시간에 맞춰 줄인 일", "items": rows, "private": p})
    other["groups"] = [{"name": g["name"], "private": g["private"], "n": None if g["private"] else g.get("n"), "items": [{**r, **{k: v for k, v in info.get(r["key"], {}).items()}, "stage": stages.get(r["key"]) or info.get(r["key"], {}).get("stage"),
                                                                             "stageNote": STAGE_NOTE.get(stages.get(r["key"]) or info.get(r["key"], {}).get("stage"), "")} for r in g["items"]]} for g in rest]
    other["count"] = sum(len(g["items"]) for g in rest)
    other["hidden"] = hidden
    opening["list"] = [{"id": s["id"], "title": s["title"], "line": s["line"], "bv": s["bv"], "private": s["private"], "ready": s["ready"]} for s in keep]
    opening["total"], opening["hidden"] = pub["total"] + ((prv or {}).get("total") or 0), hidden
    scenes = [opening] + keep + ([other] if other["count"] or hidden else []) + [closing]
    made = [s["madeAt"] for s in keep if s.get("madeAt")]
    return {"ok": True, "id": edition or pub["to"][:10], "from": pub["from"], "to": pub["to"], "minutes": minutes, "secs": round(sum(s["levels"]["sum"]["secs"] for s in scenes)),
            "prepared": {"ready": sum(1 for s in keep if s["ready"]), "total": len(keep), "at": max(made) if made else ""}, "scenes": scenes}


# ---- 지난 보고 · 본 자리 -----------------------------------------------------------------------------------

def save_edition(pub, prv, now):
    """그날의 보고 한 벌을 남긴다(하루 한 벌 — 마지막 것). 공개와 비공개를 따로."""
    day = dt.datetime.fromtimestamp(now, KST).strftime("%Y-%m-%d")
    write_json(os.path.join(root(), "editions", day + ".json"), pub)
    if prv and (prv["big"] or prv["rest"]):
        write_json(os.path.join(root(True), "editions", day + ".json"), prv)
    return day


def editions():
    try:
        names = sorted((n[:-5] for n in os.listdir(os.path.join(root(), "editions")) if re.fullmatch(r"\d{4}-\d\d-\d\d\.json", n)), reverse=True)
    except OSError:
        return []
    return names


def load_edition(day, private=False):
    return read_json(os.path.join(root(private), "editions", day + ".json")) if re.fullmatch(r"\d{4}-\d\d-\d\d", day or "") else None


def seen(who):
    return (read_json(os.path.join(root(), "seen.json"), {}) or {}).get(who) or None


def note_seen(who, spot, now):
    """어디까지 봤는지 — 이어 보기(spot 에 있는 것만 바꾼다. 비었으면 남기지 않음). 보는 중이라는 것도 함께(보는 동안에는 큐카드를 쓰지 않는다)."""
    p = os.path.join(root(), "seen.json")
    if spot:
        with filelock.held(p + ".lock"):                    # 두 사람이 함께 봐도 서로의 자리를 덮지 않게
            d = read_json(p, {}) or {}
            d[who] = {**(d.get(who) or {}), **spot, "at": iso(now)}
            write_json(p, d)
    write_json(os.path.join(root(), "watching.json"), {"at": now})


def watching(now):
    d = read_json(os.path.join(root(), "watching.json"), {}) or {}
    return bool(d.get("at")) and now - float(d["at"]) < WATCH_SEC
