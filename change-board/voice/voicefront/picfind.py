"""그림 찾기 — 「그림 보기」에 뜬 그림이 어느 change 의 것인지, 엔진에 보내도 되는지, 원본은 어디 있는지(aicto-sees-open-picture).

- 어느 그림인지: 장부에 적힌 것만 안다 — 화면 시안(effort.json) · 결과 사진(snapshot results) · 진행 사진(progress/uploads.json) · 요청과 물음에 적힌 드라이브 그림.
  장부에 없으면 열어 둔 change 의 문서에서 그 파일 번호를 찾아본다. 그래도 없으면 공개 여부를 모르는 것이라 보내지 않는다.
- 보내지 않는 것: 고객 비공개 저장소 · 「아키텍처」 자료를 만들지 않는 저장소 · 비공개 물음의 그림(시트 미리보기와 같은 기준 — previews.closed).
- 원본: 올린 때의 파일이 이 맥에 그대로면 그것 → 이미 있는 드라이브 읽기 연결(collector/picture_fetch.py 를 따로 띄움) → 시트의 작은 사본.
- 받은 그림은 메모리에만 잠깐 둔다. 디스크 · 기록에 남기지 않는다.
"""
from __future__ import annotations

import asyncio
import bisect
import io
import json
import os
import re
import sys
import tempfile
import time
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import collector_path  # noqa: F401
from changeboard import briefing as briefs, config as cb_config, previews, progress, queues  # noqa: E402

from .prompts import NO_PREAMBLE_NOTE  # noqa: E402

KINDS = {"mock": "화면 시안", "result": "결과 사진", "progress": "진행 사진", "request": "요청에 붙은 그림", "ask": "물음에 붙은 그림", "doc": "문서의 그림"}
FETCH = Path(__file__).resolve().parents[2] / "collector" / "picture_fetch.py"
FETCH_SECS = 25.0
SRC_BYTES = 20 * 1024 * 1024
MAX_AREA, MAX_LONG = 1_920_000, 2048  # 엔진에 보낼 크기 — 1440×900 화면은 줄이지 않는다(글자가 읽히게)
MAX_JPEG = 1_500_000
HARD_SHRINK = 0.45  # 이보다 많이 줄였으면 작은 글자를 못 읽을 수 있다(두 배 해상도로 찍은 화면의 절반까지는 괜찮음)
MAX_PIXELS = 80_000_000
KEEP, KEEP_BYTES, KEEP_SECS = 16, 80 * 1024 * 1024, 1800.0
IMAGE_EXT = re.compile(r"\.(png|jpe?g|webp|gif)$", re.I)
MIME = {"PNG": "image/png", "JPEG": "image/jpeg", "WEBP": "image/webp", "GIF": "image/gif"}


MOVES = ("next", "prev", "first", "last", "close")
SPECS: dict[str, dict[str, Any]] = {
    "show_picture": {
        "description": "change 의 그림(화면 시안 · 결과 사진 · 진행 사진 · 요청에 붙은 그림)을 화면의 그림 보기로 크게 띄우거나, 이미 띄운 그림을 넘기고 닫는다. "
                       "「시안 보여 줘」 「그 화면 어떻게 생겼어?」 「결과 사진 띄워 줘」 「다음 장」 「세 번째 거」 「그림 닫아 줘」. 시안은 만들 화면을 미리 그린 사진이다. "
                       "다른 그림을 띄우면 지금 그림은 저절로 바뀌니 먼저 닫지 않는다. "
                       "설계 문서의 구조 그림(Mermaid)은 change_doc, 보드 화면은 show_board, 영상은 show_video 다. "
                       "결과의 seen 이 true 일 때만 그 그림을 볼 수 있는 것이다. false 면 why 를 말하고, 그림의 내용을 짐작해 말하지 않는다.",
        "properties": {
            "key": {"type": "string", "description": "change 키나 이름(선택). 이름만 쓰고 「시안」 · 「사진」 · 「작업」 같은 말은 넣지 않는다. 비우면 띄워 둔 그림의 change, 없으면 고른 change"},
            "kind": {"type": "string", "enum": ["mock", "result", "progress", "request"], "description": "mock = 화면 시안. 시안을 보자고 했거나 종류를 말하지 않았으면 늘 mock · result = 만든 뒤 찍은 결과 사진 · progress = 진행 사진 · request = 사람이 요청을 올릴 때 붙인 그림(「요청에 붙은 그림」이라고 했을 때만)"},
            "index": {"type": "integer", "description": "몇 번째 그림(1부터, 기본 1)"},
            "move": {"type": "string", "enum": list(MOVES), "description": "이미 띄운 그림에서 — 다음 · 이전 · 처음 · 마지막 · 닫기(닫아 달라고만 했을 때). 새로 띄울 때는 비운다"},
        },
        "required": [],
    },
}
SPECS["show_picture"]["description"] += NO_PREAMBLE_NOTE


class NoPicture(Exception):
    """보일 그림이 없음 — args[0] = 까닭 이름(pictures.WHY)."""


@dataclass
class Pic:
    id: str
    name: str
    key: str
    kind: str
    path: str = ""  # 올린 때의 파일(이 맥)
    sig: list | None = None
    why: str = ""  # 엔진에 보내지 않는 까닭 이름. 빈 글이면 보내도 됨
    old: bool = False


@dataclass
class Source:
    data: bytes
    mime: str
    small: bool  # 시트의 작은 사본
    at: float = 0.0


def _json(path: Path):
    try:
        with path.open(encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def veiled_name(why: str) -> str:
    """가린 그림을 부르는 이름 — 엔진 · 접수 줄에는 진짜 이름을 싣지 않는다."""
    return "비공개 그림" if why in ("private", "hidden") else "확인되지 않은 그림"


def names_it(text: str, name: str) -> bool:
    """글에 그 그림의 이름이 적혀 있다 — 화면은 확장자를 떼고 줄을 나눠 보인다. 이름 없는 그림의 종류 이름은 흔한 낱말이라 치지 않는다."""
    n = "".join(IMAGE_EXT.sub("", name).split())
    return bool(n) and n not in {"".join(k.split()) for k in ("그림", *KINDS.values())} and n in "".join(text.split())


class PictureIndex:
    """장부의 그림 목록 — 장부 파일이 바뀐 때만 다시 만든다."""

    def __init__(self, state_dir: Path, repos_file: Path | None = None, docs=None):
        self.dir = Path(state_dir)
        self.repos_file = Path(repos_file) if repos_file else None
        self.docs = docs  # change → [{doc, body}] (board.docs.rows)
        self._sig: tuple | None = None
        self.by_id: dict[str, Pic] = {}
        self.by_key: dict[str, list[Pic]] = {}
        self.shorts: dict[str, bool] = {}  # 저장소 약칭 → 보내도 되나
        self.changes: dict[str, dict] = {}
        self.secrets: list[tuple[str, str]] = []  # (빈칸 뺀 제목 · 키, change)
        self.asks: dict[str, bool] = {}  # 물음 → 비공개인가
        self.ask_change: dict[str, str] = {}  # 물음 → 걸린 change
        self.gone: set[str] | None = set()
        self.private_titles: list[tuple[str, str]] = []
        self.unsure = ""  # 물음 · 시안 장부가 있는데 읽지 못함 — 비공개 물음에 붙은 그림인지 모르므로 모두 보내지 않는다

    def _files(self) -> list[Path]:
        return [self.dir / "snapshot.json", self.dir / "effort.json", self.dir / "asks.json", self.dir / "progress" / "uploads.json", self.dir / "qa.json", self.dir / "briefing" / "hushed.json", self.dir / "briefing" / "plan.json",
                *([self.repos_file] if self.repos_file else [])]

    def fresh(self) -> "PictureIndex":
        sig = tuple(tuple(progress._sig(str(p)) or ()) for p in self._files())
        if sig != self._sig:
            self._build()
            self._sig = sig
        return self

    def closed(self, key: str) -> str:
        """그 change 의 그림을 보내지 않는 까닭. 저장소 목록에 없으면 공개 여부를 모르는 것이다."""
        if key and (self.gone is None or key in self.gone):  # 공개 저장소의 일이지만 특정 고객의 내용이라 주간 보고가 가려 둔 것
            return "private"
        ok = self.shorts.get(key.split("/")[0])
        return "" if ok else "private" if ok is False else "unknown"

    def secret(self, text: str) -> str:
        """그 글에 비공개 작업의 제목이나 키, 비공개 물음의 제목이 적혀 있으면 그 change(모르면 「?」). 두 줄로 나뉘거나 뒤가 잘린 제목은 조각과 앞머리로도 찾는다."""
        return next((k for s, k in self.secrets if self._told(text, s)), "")

    def spread(self, texts: list[str]) -> dict[int, str]:
        """화면의 줄들을 차례로 이어 봤을 때 비공개 제목이 걸친 줄 → 그 change. 긴 문단에서 제목이 두 줄로 나뉘어도 찾는다."""
        rows = ["".join(t.split()) for t in texts]
        whole, starts, n = "".join(rows), [], 0
        for r in rows:
            starts.append(n)
            n += len(r)
        out: dict[int, str] = {}
        for s, k in self.secrets:
            at = whole.find(s)
            while at >= 0:
                for i in range(bisect.bisect_right(starts, at) - 1, bisect.bisect_left(starts, at + len(s))):
                    out.setdefault(i, k)
                at = whole.find(s, at + 1)
        return out

    def private_ask(self, text: str) -> str:
        """그 글에 제목이 적힌 비공개 물음의 번호."""
        return next((i for s, i in self.private_titles if self._told(text, s)), "")

    @staticmethod
    def _told(text: str, s: str) -> bool:
        t = "".join(str(text or "").split())
        return s in t or (len(t) >= 6 and t in s) or (len(s) > 10 and s[:10] in t)

    def open_ask(self, i: str) -> bool:
        """비공개로 올린 물음이 아님을 장부에서 확인했다."""
        return self.asks.get(i) is False

    def ask_why(self, i: str) -> str:
        """그 물음을 엔진에 보이지 않는 까닭 — 비공개로 올림(hidden) · 막힌 저장소의 change 에 걸림 · 어느 change 의 것인지 모름(unknown)."""
        return self.closed(self.ask_change.get(i, "")) if self.open_ask(i) else "hidden"

    def _build(self) -> None:
        snap, eff, asks, ups = (_json(p) or {} for p in self._files()[:4])
        asks_known = isinstance(asks.get("items"), dict)
        mocks_known = isinstance(eff.get("changes"), dict)  # 시안 장부를 못 읽으면 비공개 물음의 시안을 가리지 못한다
        unread = any(not ok and f.exists() for ok, f in ((mocks_known, self._files()[1]), (asks_known, self._files()[2])))
        self.unsure = "unknown" if unread else ""
        hidden = {i for i, a in (asks.get("items") or {}).items() if a.get("private")}
        self.asks = {i: bool(a.get("private")) for i, a in (asks.get("items") or {}).items()} if asks_known else {}
        qa = _json(self.dir / "qa.json")
        self.ask_change = {i: queues.ask_change(a, qa if isinstance(qa, dict) else {}) for i, a in (asks.get("items") or {}).items()} if asks_known else {}
        try:
            self.shorts = {r["short"]: not previews.closed(r) for r in cb_config.load_repos(str(self.repos_file) if self.repos_file else None)}
        except (OSError, ValueError, KeyError):
            self.shorts = {}
        try:
            at = self.dir / "briefing"  # briefing.hushed_keys 와 같은 두 곳 — 이 장부의 폴더에서 본다
            self.gone = {str(k) for k in briefs.read_guard(str(at / "hushed.json"), []) + (briefs.read_guard(str(at / "plan.json"), {}).get("customer") or [])}
        except (OSError, ValueError, TypeError):
            self.gone = None  # 무엇을 가렸는지 읽지 못하면 모두 가린다
        self.by_id, self.by_key, self.changes = {}, {}, {}

        def add(fid, name, key, kind, why="", **kw):
            if not fid or progress._file_id("id=%s" % fid) != fid:
                return
            why = self.closed(key) or why or self.unsure
            p = Pic(str(fid), " ".join(IMAGE_EXT.sub("", str(name or KINDS[kind])).split())[:80], key, kind, why=why, **kw)
            row = self.by_key.setdefault(key, [])
            if not any(x.id == p.id and x.kind == kind for x in row):
                row.append(p)
            had = self.by_id.get(p.id)
            if had is None:
                self.by_id[p.id] = p
            elif why and not had.why:  # 같은 그림이 가린 곳에도 있으면 가린 쪽을 따른다
                had.why = why
            if kw.get("path") and had is not None and not had.path:
                had.path, had.sig = p.path, p.sig

        changes = [c for c in snap.get("changes") or [] if isinstance(c, dict) and c.get("key")]
        self.changes = {c["key"]: c for c in changes}
        names = [(x, c["key"]) for c in changes if self.closed(c["key"]) for x in (c.get("title"), c["key"], c["key"].split("/")[-1])]
        # 어디에도 걸리지 않은 물음의 제목은 넣지 않는다 — 그 카드는 덮고, 제목이 뜨는 알림 줄은 화면이 그림에서 뺀다(still.js)
        names += [(a.get("title"), self.ask_change.get(i) or "?") for i, a in (asks.get("items") or {}).items() if i in hidden or (self.ask_change.get(i) and self.ask_why(i))]
        self.secrets = [(s, k) for x, k in names if len(s := "".join(str(x or "").split())) >= 4]
        self.private_titles = [(s, i) for i in hidden if len(s := "".join(str(asks["items"][i].get("title") or "").split())) >= 4]
        mocks = eff["changes"] if mocks_known else {}
        for key, e in mocks.items():
            m = (e or {}).get("mock") or {}
            why = "hidden" if m.get("ask") in hidden else "" if asks_known or not m.get("ask") else "unknown"  # 물음 장부를 못 읽으면 비공개 물음인지 모른다
            for x in m.get("pics") or []:
                add(x.get("id"), x.get("name"), key, "mock", why, path=str(x.get("path") or ""), sig=x.get("sig"))
        for c in changes:
            for x in (c.get("results") or {}).get("items") or []:
                if x.get("kind") == "image" and x.get("src") == "drive":
                    add(x.get("id"), x.get("name"), c["key"], "result", old=bool(x.get("old")))
            for i in previews.request_pics(c.get("request")):
                add(i, "", c["key"], "request")
        for i, a in (asks.get("items") or {}).items():
            for fid in previews.request_pics(a.get("body")):
                add(fid, "", self.ask_change.get(i, ""), "ask", "hidden" if i in hidden else "")
        for key, u in ups.items():
            wt = ((self.changes.get(key) or {}).get("where") or {}).get("worktree")
            for rel, f in ((u or {}).get("files") or {}).items() if isinstance(u, dict) else ():
                if isinstance(f, dict) and f.get("id") and rel.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif")):
                    add(f["id"], Path(rel).stem, key, "progress", path=os.path.join(wt, rel) if wt else "", sig=f.get("sig"))

    def find(self, fid: str, key: str = "") -> Pic | None:
        """그 파일의 그림. 장부에 없으면 열어 둔 change 의 문서에 적힌 것인지 본다."""
        p = self.fresh().by_id.get(fid)
        c = self.changes.get(key) if key and p is None and fid else None
        if c is None or self.docs is None:
            return p
        if any(fid in previews.request_pics(ln) or f"/d/{fid}" in ln or f"id={fid}" in ln
               for d in self.docs(c) for ln in str(d.get("body") or "").splitlines() if fid in ln):
            return Pic(fid, KINDS["doc"], key, "doc", why=self.closed(key) or self.unsure)
        return None

    def of(self, key: str) -> dict[str, list[Pic]]:
        """그 change 의 그림을 종류마다 차례대로(옛 판은 뺌)."""
        out: dict[str, list[Pic]] = {}
        for p in self.fresh().by_key.get(key) or []:
            if not p.old:
                out.setdefault(p.kind, []).append(p)
        return out


# ---- 원본 ------------------------------------------------------------------------------------------------

class PictureStore:
    """그림 원본 — 이 맥의 파일, 없으면 받아서. 같은 그림을 두 곳(사람 화면 · 엔진)이 함께 찾아도 한 번만 받는다."""

    def __init__(self, fetch: str = "", clock=time.monotonic):
        self.mode = fetch  # "" = 드라이브 · 시트에서 받음 · "off" = 받지 않음 · 폴더(시험) = <번호>.png(원본) · <번호>.small.jpg(작은 사본)
        self.clock = clock
        self.kept: OrderedDict[str, Source] = OrderedDict()
        self.jobs: dict[str, asyncio.Task] = {}
        self.slots = asyncio.Semaphore(2)

    def _keep(self, fid: str, s: Source) -> None:
        s.at = self.clock()
        self.kept[fid] = s
        self.kept.move_to_end(fid)
        self._sweep()
        asyncio.get_running_loop().call_later(KEEP_SECS + 1, self._sweep)  # 새 그림을 띄우지 않아도 때가 되면 지운다
        while len(self.kept) > 1 and (len(self.kept) > KEEP or sum(len(v.data) for v in self.kept.values()) > KEEP_BYTES):
            self.kept.popitem(last=False)

    def _sweep(self) -> None:
        now = self.clock()
        for k in [k for k, v in self.kept.items() if now - v.at > KEEP_SECS]:
            del self.kept[k]

    async def get(self, pic: Pic, far: bool = True) -> Source:
        """far=False 면 이 맥에 있는 것만(화면의 작은 그림 — 보일 때마다 드라이브를 부르지 않게)."""
        self._sweep()
        s = self.kept.get(pic.id)
        if s is None and pic.path and pic.sig:
            s = await asyncio.to_thread(local_file, pic)
            if s is not None:
                self._keep(pic.id, s)
        if s is not None:
            return s
        if not far or self.mode == "off":
            raise NoPicture("missing")
        job = self.jobs.get(pic.id)
        if job is None:
            job = self.jobs[pic.id] = asyncio.get_running_loop().create_task(self._far(pic.id))
            job.add_done_callback(lambda t, k=pic.id: (self.jobs.pop(k, None), t.cancelled() or t.exception()))
        return await asyncio.shield(job)

    async def _far(self, fid: str) -> Source:
        async with self.slots:
            if self.mode:
                data, via = await asyncio.to_thread(stand_in, Path(self.mode), fid)
            else:
                with tempfile.TemporaryDirectory(prefix="aicto-pic-") as d:
                    data, via = await fetch_far(fid, d)
        s = Source(data, await asyncio.to_thread(kind_of, data), via == "sheet")
        self._keep(fid, s)
        return s


def local_file(pic: Pic) -> Source | None:
    """올린 때의 파일이 그대로면 그 바이트(읽는 사이 바뀌었으면 쓰지 않음)."""
    if progress._sig(pic.path) != list(pic.sig or []) or os.path.getsize(pic.path) > SRC_BYTES:
        return None
    try:
        data = Path(pic.path).read_bytes()
        return Source(data, kind_of(data), False) if progress._sig(pic.path) == list(pic.sig) else None
    except (OSError, NoPicture):
        return None


def stand_in(folder: Path, fid: str) -> tuple[bytes, str]:
    for name, via in ((fid + ".png", "drive"), (fid + ".small.jpg", "sheet")):
        if (folder / name).is_file():
            return (folder / name).read_bytes(), via
    raise NoPicture("missing")


async def fetch_far(fid: str, out: str) -> tuple[bytes, str]:
    p = await asyncio.create_subprocess_exec(sys.executable, str(FETCH), fid, out, stdin=asyncio.subprocess.DEVNULL,
                                             stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    try:
        got, _ = await asyncio.wait_for(p.communicate(), FETCH_SECS)
    except (asyncio.TimeoutError, asyncio.CancelledError) as e:
        p.kill()
        await p.wait()
        if isinstance(e, asyncio.CancelledError):
            raise
        raise NoPicture("slow") from None
    try:
        row = json.loads(got.decode("utf-8", "replace").strip().splitlines()[-1])
        if p.returncode == 0 and os.path.getsize(row["path"]) <= SRC_BYTES:
            return Path(row["path"]).read_bytes(), row["via"]
    except (ValueError, IndexError, KeyError, OSError):
        pass
    raise NoPicture("missing")


def _open(data: bytes):
    from PIL import Image

    try:
        im = Image.open(io.BytesIO(data))
        if im.format not in MIME or im.size[0] * im.size[1] > MAX_PIXELS:
            raise NoPicture("broken")
        return im
    except NoPicture:
        raise
    except Exception:
        raise NoPicture("broken") from None


def kind_of(data: bytes) -> str:
    return MIME[_open(data).format]


@dataclass
class Shot:
    jpeg: bytes
    w: int
    h: int
    small: bool  # 작은 글자를 못 읽을 수 있음


def for_engine(s: Source) -> Shot:
    """엔진에 보낼 JPEG — 긴 변과 넓이만 줄이고, 투명한 곳은 흰색으로."""
    from PIL import Image, ImageOps

    im = _open(s.data)
    try:
        im = ImageOps.exif_transpose(im)
        if im.mode != "RGB":
            im = im.convert("RGBA")
            flat = Image.new("RGB", im.size, "white")
            flat.paste(im, mask=im.getchannel("A"))
            im = flat
        w, h = im.size
        k = min(1.0, (MAX_AREA / (w * h)) ** 0.5, MAX_LONG / max(w, h))
        if k < 1:
            im = im.resize((max(1, round(w * k)), max(1, round(h * k))), Image.LANCZOS)
        for q in (88, 78, 65, 50):
            b = io.BytesIO()
            im.save(b, "JPEG", quality=q, optimize=True)
            if b.tell() <= MAX_JPEG:
                break
    except Exception:
        raise NoPicture("broken") from None
    return Shot(b.getvalue(), im.size[0], im.size[1], s.small or k < HARD_SHRINK)
