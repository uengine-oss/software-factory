"""그림 미리보기 — 드라이브 그림의 작은 사본을 시트의 숨긴 탭 「미리보기」에 둔다 (2026-12-30 drive-preview-without-reauth).

드라이브 그림은 브라우저에 남은 구글 로그인으로만 받아진다. 브라우저가 그것을 실어 보내지 않으면 대시보드에 로그인한 사람도 못 본다. 대시보드는
이미 보는 사람의 권한으로 시트를 읽으므로, 드라이브에서 못 받은 그림만 이 탭의 한 칸으로 보인다(sheets.js picPreview). 새 권한도, 넓힌 공유도 없다.

- 담는 것: 열린 change 의 대표 진행 사진 · 화면 시안 · 검수 결과 사진(카드 자료 results — board/review-results-visible 이 싣는다) · 요청에 적힌 그림 · 저널에 보이는 새 진행 사진(want). 고객 비공개 저장소와 「아키텍처」 자료를 만들지 않는
  저장소("atlas": false), 비공개 물음의 시안은 담지 않는다. change 가 끝나거나 그림이 바뀌면 그 줄을 비운다.
- 원본: 올린 때의 파일이 그대로 있으면 그것, 없으면 첨부를 올린 연결(이 작업 공간의 구글 토큰)로 드라이브에서. 둘 다 안 되면 담지 않는다.
- 회차는 기다리지 않는다: 담을 목록이 바뀐 때만 일감을 쓰고 일꾼(collector/preview_upload.py)을 띄운다. 만들기 · 시트 쓰기는 일꾼이 한다.
- 탭의 줄: 드라이브 파일 ID · change · 그림(JPEG → base64, 한 칸). 다른 탭과 함께 읽히지 않는다.
"""
import base64
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

from . import config, filelock, localdash, progress
from .sheet import _q, load_json, save_json

TAB = "미리보기"
HEADER = ["파일", "key", "그림"]
CELL = 49000                  # 시트 한 칸은 50,000자까지
AREA, LONG = 480_000, 1600    # 그림 넓이(가로 화면이면 약 876×547) · 긴 변의 상한. 세로로 긴 휴대폰 화면도 글자가 남게 넓이로 줄인다
SCALES, QUALITY = (1, .8, .6), (80, 70, 60, 50, 40)
MAX = 100                     # 탭에 두는 그림 수
NEWS = 4                      # 저널 — change 마다 새 진행 사진 몇 장까지(한 글에 보이는 수)
PER_RUN = 12                  # 일꾼이 한 번에 만드는 그림 수(나머지는 다음 회차)
SRC_BYTES = 20 * 1024 * 1024
RETRY_SEC, FULL_SEC = 600, 6 * 3600   # 못 끝낸 일감을 다시 띄우기까지 · 바뀐 것이 없어도 시트를 다시 맞추기까지
JOB, STATE, LOCK, LOG = "previews-job.json", "previews.json", "previews.lock", "previews.log"
_LINK = re.compile(r"https://drive\.google\.com/(?:file/d/|(?:open|uc)\?(?:[^#\s]*&)?id=)([A-Za-z0-9_-]{10,})")
_PIC = re.compile(r"\.(?:png|jpe?g|gif|webp|bmp)\b|\bmime=image/", re.I)


def off():
    return (os.environ.get("CHANGEBOARD_PREVIEWS") or "").strip().lower() in ("off", "0")


# ---- 담을 그림 ------------------------------------------------------------------------------------------

def request_pics(text):
    """요청 글에서 그림이라고 적힌 드라이브 파일 — 링크 바로 앞 글에 그림 확장자나 형식이 있을 때만."""
    out = []
    for line in str(text or "").splitlines():
        at = 0
        for m in _LINK.finditer(line):
            if _PIC.search(line[at:m.start()]):
                out.append(m.group(1))
            at = m.end()
    return out


def closed(repo):
    """그 저장소의 그림을 밖(시트 · 음성 엔진)으로 내보내지 않나 — 고객 비공개, 「아키텍처」 자료를 만들지 않는 저장소."""
    return bool(repo.get("customer_private") or not repo.get("atlas", True))


def want(changes, repos, ups, mocks=None, hidden=()):
    """담을 그림 → [{"id", "key"[, "path", "sig"]}] — 카드에 바로 보이는 것부터 MAX 장. hidden = 비공개 물음의 번호."""
    shut = {r["short"] for r in repos or [] if closed(r)}
    ranks = ([], [], [], [], [])
    for c in changes:
        if c.get("stage") in progress.SKIP_STAGES or c["key"].split("/")[0] in shut:
            continue
        u = (ups or {}).get(c["key"]) or {}
        f = (u.get("files") or {}).get(u.get("thumb")) or {}
        if f.get("id"):
            wt = (c.get("where") or {}).get("worktree")
            ranks[0].append(dict({"id": f["id"], "key": c["key"]}, **({"path": os.path.join(wt, u["thumb"]), "sig": f.get("sig")} if wt else {})))
        for x in (c.get("results") or {}).get("items") or []:
            if x.get("kind") == "image" and x.get("src") == "drive" and not x.get("old"):
                ranks[1].append({"id": x.get("id"), "key": c["key"]})
        m = ((mocks or {}).get(c["key"]) or {}).get("mock") or {}
        if m.get("ask") not in hidden:
            ranks[2].extend({"id": x.get("id"), "key": c["key"]} for x in m.get("pics") or [])
        ranks[3].extend({"id": i, "key": c["key"]} for i in request_pics(c.get("request")))
        shots = [x for x in (c.get("news") or {}).get("items") or [] if x.get("kind") == "사진"]     # 저널 — 새것부터 든 차례(journal.cycle)
        ranks[4].extend({"id": x.get("ref"), "key": c["key"], "_at": x["at"]} for x in shots[:NEWS])
    ranks[4].sort(key=lambda x: x.pop("_at"), reverse=True)       # 자리가 모자라면 새 소식부터
    out, seen = [], set()
    for x in (x for r in ranks for x in r):
        if progress._file_id("id=%s" % (x["id"] or "")) and x["id"] not in seen:
            seen.add(x["id"])
            out.append(x)
    return out[:MAX]


# ---- 작은 그림 만들기 --------------------------------------------------------------------------------------

def _size(w, h, k):
    r = min(1, (AREA / float(w * h)) ** .5, LONG / float(max(w, h))) * k
    return max(1, int(w * r)), max(1, int(h * r))


def _fits(draw, w, h):
    for k in SCALES:
        for q in QUALITY:
            t = base64.b64encode(draw(_size(w, h, k), q)).decode("ascii")
            if t and len(t) <= CELL:
                return t
    return None


def shrink(path):
    """그림 파일 → 한 칸에 드는 JPEG 의 base64, 만들 수 없으면 None. Pillow 가 없으면 macOS 의 sips 로."""
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return _sips(path)
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode != "RGB":           # 투명한 곳은 흰색으로
            im = im.convert("RGBA")
            flat = Image.new("RGB", im.size, "white")
            flat.paste(im, mask=im.getchannel("A"))
            im = flat
        kept = {}

        def draw(size, q):
            if size not in kept:
                kept[size] = im.resize(size, Image.LANCZOS)
            b = io.BytesIO()
            kept[size].save(b, "JPEG", quality=q, optimize=True)
            return b.getvalue()
        return _fits(draw, *im.size)


def _sips(path):
    exe = "/usr/bin/sips"
    if not os.path.exists(exe):
        return None
    run = lambda *a: subprocess.run([exe] + list(a), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, timeout=30).stdout.decode("utf-8", "replace")
    got = dict(re.findall(r"pixel(Width|Height): (\d+)", run("-g", "pixelWidth", "-g", "pixelHeight", path)))
    if len(got) != 2:
        return None
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "p.jpg")

        def draw(size, q):
            run("-z", str(size[1]), str(size[0]), "-s", "format", "jpeg", "-s", "formatOptions", str(q), path, "--out", out)
            with open(out, "rb") as f:
                return f.read()
        return _fits(draw, int(got["Width"]), int(got["Height"]))


def drive_fetch(fid, dest):
    """첨부를 올린 연결(이 작업 공간의 구글 토큰)로 원본을 받는다. 그 연결로 올린 파일만 보인다. 구글을 연결하지 않았으면 받지 않는다."""
    if not localdash.google_linked():
        raise RuntimeError("구글을 연결하지 않음")
    from .sheet import TokenStore
    head = {"Authorization": "Bearer " + TokenStore().access_token()}
    url = "%s/files/%s?" % (os.environ.get("CHANGEBOARD_DRIVE_API") or "https://www.googleapis.com/drive/v3", urllib.parse.quote(fid, safe=""))
    get = lambda q: urllib.request.urlopen(urllib.request.Request(url + urllib.parse.urlencode(q), headers=head), timeout=60)
    with get({"fields": "mimeType,size,trashed"}) as r:
        m = json.loads(r.read().decode("utf-8"))
    if m.get("trashed") or not str(m.get("mimeType")).startswith("image/") or int(m.get("size") or 0) > SRC_BYTES:
        raise RuntimeError("그림이 아니거나 너무 큼")
    with get({"alt": "media"}) as r, open(dest, "wb") as f:
        f.write(r.read(SRC_BYTES + 1))


def make(x, fetch):
    """담을 그림 하나 → base64. 올린 때의 파일이 그대로면 그것으로, 아니면 받아서."""
    p, sig = x.get("path"), x.get("sig")
    if p and sig and progress._sig(p) == sig:
        t = shrink(p)
        if progress._sig(p) == sig:      # 만드는 사이 다시 찍혔으면 드라이브의 것으로
            return t
    with tempfile.TemporaryDirectory() as d:
        dest = os.path.join(d, "src")
        fetch(x["id"], dest)
        return shrink(dest)


# ---- 시트에 맞추기 ---------------------------------------------------------------------------------------

def publish(client, sid, items, fetch, bad, now, log):
    """탭을 담을 목록에 맞춘다: 빠진 그림의 줄을 먼저 비우고, 새 그림만 만들어 빈 줄에 쓴다. → (쓴 수, 비운 수, 남은 수)."""
    from . import atlas
    find = lambda: next((s for s in client.get_meta(sid).get("sheets", []) if s["properties"]["title"] == TAB), None)
    sh = find()
    if sh is None:
        if not items:
            return 0, 0, 0
        client.batch_update(sid, [{"addSheet": {"properties": {"title": TAB, "hidden": True, "gridProperties": {"rowCount": MAX + 1, "columnCount": len(HEADER), "frozenRowCount": 1}}}}])
        sh = find()
    props, reqs = sh["properties"], atlas.guard(client, sid, sh)
    if props["gridProperties"]["rowCount"] < MAX + 1:
        reqs.append({"appendDimension": {"sheetId": props["sheetId"], "dimension": "ROWS", "length": MAX + 1 - props["gridProperties"]["rowCount"]}})
    if reqs:
        client.batch_update(sid, reqs)
    ids, have, gone = {x["id"] for x in items}, {}, []
    col = client.values_get(sid, "%s!A1:A%d" % (_q(TAB), MAX + 1))
    for n, r in enumerate(col[1:], 2):
        fid = str(r[0]).strip() if r else ""
        if fid and (fid not in ids or fid in have):
            gone.append(n)
        elif fid:
            have[fid] = n
    if gone:
        client.values_batch_clear(sid, ["%s!A%d:C%d" % (_q(TAB), n, n) for n in gone])
    todo = [x for x in items if x["id"] not in have and x["id"] not in bad]
    free = [n for n in range(2, MAX + 2) if n not in have.values()]
    data = [] if col and col[0] else [("%s!A1:C1" % _q(TAB), [HEADER])]
    wrote = 0
    for x in todo[:PER_RUN]:
        try:
            t, why = make(x, fetch), "그림을 줄이지 못함"
        except Exception as e:           # 한 장이 안 돼도 다음 장은
            t, why = None, "%s %s" % (type(e).__name__, str(e)[:80])
        if not t:
            bad[x["id"]] = now
            log("미리보기를 만들지 못함: %s: %s" % (x["key"], why))
            continue
        n = free.pop(0)
        data.append(("%s!A%d:C%d" % (_q(TAB), n, n), [[x["id"], x["key"], t]]))
        wrote += 1
    if data:
        client.values_batch_update(sid, data)
    return wrote, len(gone), max(0, len(todo) - PER_RUN)


# ---- 회차 · 일꾼 ----------------------------------------------------------------------------------------

def _path(name):
    return os.path.join(config.progress_dir(), name)


def cycle(changes, repos, now, log, sid, client=None, fetch=None, hidden=()):
    """수집기 회차: 담을 목록이 앞서 맞춘 것과 다르면 일감을 쓰고 일꾼을 띄운다(기다리지 않음). client 를 주면(시험) 이 자리에서 한다. → 일을 맡겼는지."""
    from . import effort
    if off() or not sid:
        return False
    ups = load_json(_path(progress.UPLOADS), None)
    if ups is None and os.path.exists(_path(progress.UPLOADS)):
        return False                     # 올린 사진의 장부를 못 읽음 — 빈 것으로 알고 탭을 비우지 않게 다음 회차로
    items = want(changes, repos, ups, effort.load()["changes"], hidden)
    ids, st, old = [x["id"] for x in items], load_json(_path(STATE), {}), load_json(_path(JOB), {})
    same = st.get("sid") == sid and st.get("ids") == ids
    if (same and not st.get("left") and now - (st.get("at") or 0) < FULL_SEC) or not (items or st.get("ids") or old.get("ids")):
        return False
    if old.get("ids") == ids and now - (old.get("at") or 0) < RETRY_SEC and not (same and st.get("left") and st.get("at", 0) >= old["at"]):
        return False                     # 방금 맡긴 일감 — 일꾼이 하는 중이거나 실패함
    os.makedirs(config.progress_dir(), exist_ok=True)
    save_json(_path(JOB), {"at": now, "sid": sid, "ids": ids, "items": items})
    if client is not None:
        work(client, fetch, log, now)
    else:
        progress._spawn_worker(config.progress_dir(), "preview_upload.py", LOG)
    return True


def work(client=None, fetch=None, log=None, now=None):
    """일꾼: 일감대로 시트를 맞추고 결과를 적는다. 다른 일꾼이 하는 중이면 그냥 끝. → (쓴 수, 비운 수, 남은 수) | None."""
    from .sheet import make_client
    log = log or (lambda m: print("%s %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), m), flush=True))
    now = now or time.time()
    try:
        with filelock.held(_path(LOCK), blocking=False):
            got, done = None, None
            while True:                  # 하는 사이 목록이 또 바뀌었으면 이어서(그 회차가 띄운 일꾼은 잠금을 못 잡고 끝났다)
                job = load_json(_path(JOB), None)
                if not job or job["at"] == done:
                    return got
                st = load_json(_path(STATE), {})
                bad = {k: t for k, t in (st.get("bad") or {}).items() if now - t < FULL_SEC and k in job["ids"]}
                got = publish(client or make_client(), job["sid"], job["items"], fetch or drive_fetch, bad, now, log)
                done = job["at"]
                save_json(_path(STATE), {"sid": job["sid"], "ids": job["ids"], "at": max(now, done), "bad": bad, "left": got[2]})
                if got[0] or got[1]:
                    log("미리보기: %d장 담음 · %d장 비움%s" % (got[0], got[1], " · %d장 남음" % got[2] if got[2] else ""))
    except BlockingIOError:
        return None
