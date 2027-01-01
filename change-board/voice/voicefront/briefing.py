"""주간 보고 보기(weekly-briefing-by-persona) — 미리 써 둔 큐카드(collector/changeboard/briefing.py)를 화면에 내주고, 그 자리에서 읽고, 보면서 하는 말을 알아듣는다.

- GET  /api/briefing[?minutes=&edition=]  보고 한 벌(문장 · 기존 영상의 자리 · 근거). 이 맥 화면이면 고객 비공개 일까지, 밖에서 접속하면 그 폴더를 읽지 않고 건수만.
  현장 키(CS · 영업)는 볼 수 없다.
- GET  /api/briefing/voice/{pub|prv|line}/{일}/{지문}/{문장}  그 문장을 가상 직원 목소리로 읽은 WAV — 부를 때 목소리 서버가 읽는다(briefvoice.py). prv 는 이 맥 화면에서만.
  큐카드에 있는 문장만 읽는다(아무 글이나 읽히는 길이 아님).
- POST /api/briefing/read   실시간 대화가 켜져 있으면 그 목소리로 한 장면의 문장을 start 번째부터 차례로 읽힌다 · cut 이면 하던 답도 그치고 · {stop: true} 면 그친다
- POST /api/briefing/seen   어디까지 봤는지(이어 보기) + 보는 중(그동안 큐카드를 쓰지 않음)
- POST /api/briefing/say    보고를 보며 한 말 → 화면을 움직이는 말인지(어느 단추인지) · 발표에 대해 묻는 말인지(ask — 실시간 대화로 답함).
  아니면 other — 화면이 하던 대로 원문을 작업 채팅에 넘긴다.

말을 가르는 일은 낱말 목록이 아니라 작은 모델이 한다. 단추 이름 · 장면 제목 · 그 말만 보내고, 고를 것에 「그 밖」이 늘 있다. 같은 문장을 같은 뜻으로 알아들은 적이 있으면
그 답을 다시 쓴다(HEARD) — 「다음 거 보자」를 두 번째부터는 기다리지 않게.
"""
from __future__ import annotations

import asyncio
import json
import os
import tempfile
import time
from collections import deque
from pathlib import Path
from typing import Any

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

from . import collector_path  # noqa: F401
from .board import mask
from .boardactions import is_local
from .tunnel import person_of
from changeboard import briefing as store  # noqa: E402
from changeboard import briefvoice, filelock, judge, values  # noqa: E402

ACTS = (("next", "다음 장면으로 넘긴다"), ("prev", "바로 앞 장면을 다시 본다"), ("first", "맨 처음 장면으로 간다"), ("detail", "지금 장면의 일을 더 자세히 본다 · 데모 영상을 본다"),
        ("how", "지금 장면의 일을 어떻게 만들었는지 본다 · 구현 설명 · 구조"), ("up", "자세히 보던 것을 접고 요약 장면으로 올라간다"),
        ("goto", "이름이나 번호를 대며 다른 특정한 장면으로 간다(n 에 그 장면 번호)"), ("pause", "말이나 영상을 멈춘다"), ("play", "멈춘 것을 이어서 튼다"),
        ("replay", "지금 장면을 처음부터 다시 들려준다"), ("minutes", "보고 전체 시간을 바꾼다(n 에 분)"), ("end", "보고를 닫는다"),
        ("ask", "지금 발표하는 내용이나 그 일에 대해 묻는다 — 까닭 · 뜻 · 되는지 안 되는지 · 언제 · 얼마나 · 보여 준 화면이 무엇인지"),
        ("other", "위의 것이 아니다 — 일을 시킨다 · 고쳐 달라고 한다 · 의견을 말한다 · 이 보고와 상관없는 것을 묻는다"))
NAMES = {a for a, _ in ACTS}
READ_MAX, STEP_MAX = 16, 300      # 실시간 대화에 한 번에 맡기는 문장 수 · 길이
STEADY = {"next", "prev", "first", "detail", "how", "up", "pause", "play", "replay", "end", "start"}   # 장면 목록과 상관없이 뜻이 같은 것만 기억한다
SAY_MAX = 80            # 이보다 긴 말은 화면을 움직이는 말로 보지 않는다(원문 그대로 작업 채팅)
SAY_TIMEOUT = 12
SAY_HOUR = 200          # 한 시간에 모델을 부르는 횟수 — 넘으면 하던 대로 작업 채팅으로
HEARD_MAX = 400
PROMPT = """사람이 발표 화면(지난 7일 보고)을 보면서 한마디 했다. 화면을 움직이라는 말인지, 그 밖의 말인지 고른다. 말은 받아쓴 글이라 틀린 글자가 있을 수 있다.

장면:
%s
지금 장면: %d번

고를 것(act):
%s

짧은 말은 발표를 넘기는 말일 때가 많다(「패스」는 next, 「앞에 거」는 prev). 물음이면 먼저 ask 를 생각한다 — 되는지 · 끝났는지 · 전과 무엇이 다른지를 묻는 말도 ask 다.
만든 방법을 보여 달라는 말만 how 다. 화면을 움직이는 말과 시키는 말이 섞였거나, 묻는 말도 움직이는 말도 아니면 other 다.

<말>%s</말>

JSON 하나로만 답한다: {"act": "…", "n": 숫자 또는 null}"""
PROMPT_START = """소프트웨어 공장의 대화 화면에서 사람이 한마디 했다. 이 화면에는 「주간 보고」가 있다 — 지난 7일 동안 끝낸 일을 가상 직원이 발표하듯 보여 주는 것이다.
지금 그 보고를 화면에 띄워 달라는 말이면 start, 그 밖의 말이면 모두 other 다. 말은 받아쓴 글이라 틀린 글자가 있을 수 있다.
- start: 지난 7일이나 지금까지 한 일을 보고 · 발표로 보자, 보던 보고를 이어 보자.
- other: 일을 시킨다, 보고서나 문서를 만들어 달라고 한다, 보고 화면을 고쳐 달라고 한다, 어떤 일 하나의 상태를 묻는다, 숫자 하나를 묻는다.

<말>%s</말>

JSON 하나로만 답한다: {"act": "start" 또는 "other"}"""


def norm(text: str) -> str:
    """기억할 때의 글 — 빈칸을 고르고 끝의 문장부호만 뺀다(뜻은 보지 않음)."""
    return " ".join((text or "").split()).rstrip(".?!~… ")


class Heard:
    """모델이 알아들은 문장 → 답. `<voice_dir>/briefing-heard.json`(0600). 화면을 움직이는 말로 알아들은 것만 남긴다."""

    def __init__(self, voice_dir: Path):
        self.path = Path(voice_dir) / "briefing-heard.json"

    def _read(self) -> dict:
        d = store.read_json(str(self.path), {})
        return d if isinstance(d, dict) else {}

    def get(self, scope: str, text: str) -> str | None:
        return self._read().get(f"{scope}|{norm(text)}")

    def put(self, scope: str, text: str, act: str) -> None:
        with self._lock():
            d = self._read()
            d[f"{scope}|{norm(text)}"] = act
            while len(d) > HEARD_MAX:
                d.pop(next(iter(d)))
            self._write(d)

    def forget(self, text: str) -> None:
        """사람이 「작업 채팅으로 보내기」로 되돌렸다 — 잘못 알아들은 것이니 다음에는 다시 묻는다."""
        with self._lock():
            d = self._read()
            for scope in ("in", "out"):
                d.pop(f"{scope}|{norm(text)}", None)
            self._write(d)

    def _lock(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        return filelock.held(str(self.path) + ".lock")

    def _write(self, d: dict) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".heard-")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False)
            os.replace(tmp, self.path)
        except OSError:
            pass


class Listener:
    def __init__(self, voice_dir: Path):
        self.ask = judge.Asker("BRIEFING_SAY", "briefing-say", model="haiku")
        self.heard = Heard(voice_dir)
        self.calls: deque[float] = deque(maxlen=SAY_HOUR)

    def _model(self, prompt: str) -> tuple[dict, dict]:
        ok, text, meta = self.ask.ask(prompt, tempfile.gettempdir(), SAY_TIMEOUT)
        return (judge.json_from(text) or {}) if ok else {}, meta

    def judge(self, text: str, titles: list[str] | None, now: int = 1) -> dict:
        """→ {act, n, how: memo|model|skip|error, took, usd}. titles 가 None 이면 보고 밖(start · other)."""
        said = " ".join((text or "").split())      # 모델에는 물음표까지 그대로 보여 준다 — 묻는 말인지 알아듣는 데 쓰인다
        text = norm(text)
        inside = titles is not None
        if not text or len(text) > SAY_MAX:
            return {"act": "other", "n": None, "how": "skip"}
        scope = "in" if inside else "out"
        hit = self.heard.get(scope, text)
        if hit:
            return {"act": hit, "n": None, "how": "memo"}
        quoted = mask(said).replace("<", "〈").replace(">", "〉")   # 적다가 붙여 넣은 메일 · 비밀값은 모델에 보내지 않는다
        if inside:
            prompt = PROMPT % ("\n".join(f"{i}. {t}" for i, t in enumerate(titles, 1)), now, "\n".join(f"- {a}: {t}" for a, t in ACTS), quoted)
        else:
            prompt = PROMPT_START % quoted
        at = time.time()
        if len(self.calls) == SAY_HOUR and at - self.calls[0] < 3600:
            return {"act": "other", "n": None, "how": "limit"}
        self.calls.append(at)
        out, meta = self._model(prompt)
        store.note_use("say", "", meta, at)
        act, n = str(out.get("act") or ""), out.get("n")
        n = int(n) if isinstance(n, (int, float)) and not isinstance(n, bool) else None
        res = {"act": act, "n": n, "how": "model", "took": meta.get("took"), "usd": meta.get("total_cost_usd")}
        if act not in (NAMES if inside else {"start", "other"}):
            return {**res, "act": "other", "n": None, "how": "error"}
        if (act == "goto" and not (n and 1 <= n <= len(titles or []))) or (act == "minutes" and not (n and store.MINUTES_MIN <= n <= store.MINUTES_MAX)):
            return {**res, "act": "other", "n": None}
        if act in STEADY and mask(text) == text:   # 가릴 것이 섞인 말은 파일에 남기지 않는다
            self.heard.put(scope, text, act)
        return res


class Briefings:
    """장부와 조각에서 보고 한 벌을 엮는다(읽기만)."""

    def __init__(self, state_dir: Path):
        self.state_dir = Path(state_dir)

    def _ledger(self) -> tuple[list[dict], dict]:
        snap = store.read_json(str(self.state_dir / "snapshot.json"), {}) or {}
        try:
            vals = values.load()["values"]
        except values.Broken:
            vals = {}
        return snap.get("changes") or [], vals

    def build(self, *, local: bool, minutes: int, edition: str = "", now: float | None = None) -> dict | None:
        changes, vals = self._ledger()
        now = now or time.time()
        stages = {c["key"]: c.get("stage") for c in changes}
        if edition:
            pub = store.load_edition(edition)
            if not pub:
                return None
            pub, old = store.hushed(pub, store.load_edition(edition, True))
            prv, hidden = (old, 0) if local else (None, (old or {}).get("total") or 0)
        else:
            shorts = store.private_shorts()
            pub = store.parts(changes, vals, now, shorts=shorts)
            prv = store.parts(changes, vals, now, private=True, shorts=shorts) if local else None
            hidden = 0 if local else store.hidden_count(changes, vals, now, shorts=shorts)
        d = store.deck(pub, prv, hidden, minutes, stages, edition or None)
        d["past"] = [e for e in store.editions() if e != d["id"]][:12]
        d["edition"] = edition
        return mask(d)


def scene_titles(scenes: Any) -> list[str]:
    """화면이 보고 있는 장면들 [{id, title}] → 모델에 보일 이름(말 판정 · 실시간 대화). 비공개 일인지는 화면의 말이 아니라 장부로 본다."""
    shorts = store.private_shorts()
    return [store.HUSH if store.is_private(str(s.get("id") or ""), shorts) else " ".join(str(s.get("title") or "").split())[:80] for s in scenes[:16] if isinstance(s, dict)]


def minutes_of(raw: Any, seen: dict | None) -> int:
    try:
        n = int(raw)
    except (TypeError, ValueError):
        n = int((seen or {}).get("minutes") or store.MINUTES)
    return max(store.MINUTES_MIN, min(store.MINUTES_MAX, n))


def install(app, front) -> None:
    src = Briefings(front.cfg.state_dir)
    listener = Listener(front.cfg.voice_dir)
    front.briefings = src

    def viewer(request: Request) -> tuple[str, bool]:
        who = front.identify(request)
        if person_of(who):
            raise HTTPException(403, "이 접속으로는 보고를 볼 수 없어요")
        return who, is_local(request)

    @app.get("/api/briefing")
    async def read(request: Request):
        """보고 한 벌. 여러 사람이 보는 화면은 ?public=1 — 이 맥에서도 비공개 폴더를 읽지 않고 건수만 준다. 읽는 것만으로는 「보고를 보는 중」이 아니다(본 자리는 /seen 만 남긴다)."""
        who, local = viewer(request)
        await asyncio.to_thread(briefvoice.prune, time.time())
        seen = await asyncio.to_thread(store.seen, who)
        q = request.query_params
        d = await asyncio.to_thread(src.build, local=local and q.get("public") != "1", minutes=minutes_of(q.get("minutes"), seen), edition=q.get("edition") or "")
        if d is None:
            return JSONResponse({"ok": False, "summary": "그날의 보고가 없어요"}, status_code=404)
        d["voice"] = local and await asyncio.to_thread(briefvoice.alive)   # 가상 직원 목소리로 읽을 수 있는지(아니면 자막만). 밖에서 접속하면 가상 직원 목소리를 주지 않는다(persona-avatar EC-005)
        at = (seen or {}).get("scene")
        # 이어 보기는 지금 보고만 — 지난 보고와 날짜가 바뀐 보고는 처음부터(EC-017)
        d["resume"] = {k: seen.get(k) for k in ("scene", "level", "beat", "at")} if seen and not d["edition"] and seen.get("edition") == d["id"] and any(s["id"] == at for s in d["scenes"]) else None
        return JSONResponse(d, headers={"Cache-Control": "no-store"})

    @app.get("/api/briefing/voice/{side}/{slug}/{fp}/{beat}")
    async def voice(request: Request, side: str, slug: str, fp: str, beat: str):
        _who, local = viewer(request)
        if not local:
            raise HTTPException(403, "가상 직원 목소리는 이 맥 화면에서만 들을 수 있어요")
        text, private = await asyncio.to_thread(store.say_of, side, slug, fp, beat)
        if not text:
            raise HTTPException(404, "없는 문장이에요")
        quit_ = briefvoice.Quit()  # 듣는 쪽이 떠나면(장면을 넘김 · 물음) 만들던 문장을 그만둔다 — 답하는 목소리가 기다리지 않게

        async def left():
            while not await request.is_disconnected():
                await asyncio.sleep(0.2)
            quit_()

        watch = asyncio.create_task(left())
        try:
            p = await asyncio.to_thread(briefvoice.speak, text, private, quit_)
        except briefvoice.NoVoice as e:
            raise HTTPException(503, "목소리 서버가 답하지 않아요") from e
        finally:
            watch.cancel()
        return FileResponse(p, media_type="audio/wav", headers={"Cache-Control": "no-store" if private else "private, max-age=86400"})

    @app.post("/api/briefing/read")
    async def read_aloud(request: Request):
        """실시간 대화의 목소리로 읽힌다 — 이 사람의 살아 있는 실시간 연결에만. 화면은 글이 아니라 큐카드의 문장 자리를 보내고, 비공개 일의 문장은 여기서 거절한다(밖의 엔진으로 나가는 글이라)."""
        who, _local = viewer(request)
        b = await _body(request)
        rt = front.runtime
        if rt is None or not rt.alive or rt.who != who or rt.relay or rt.tv:  # 저널 TV 모드에서 연 대화는 물은 소식만 말한다
            return JSONResponse({"ok": False, "summary": "실시간 대화가 켜져 있지 않아요."}, status_code=409)
        if b.get("stop"):
            await rt.stop_briefing()
            return {"ok": True}
        spots = [str(x).split("/") for x in b["beats"][:READ_MAX]] if isinstance(b.get("beats"), list) else []
        said = await asyncio.to_thread(lambda: [store.say_of(*x) if len(x) == 4 else (None, False) for x in spots])
        if any(private for _text, private in said):
            raise HTTPException(403, "고객 비공개 내용은 외부 서비스인 실시간 대화로 보내지 않아요")
        if not said or not all(text for text, _private in said):
            raise HTTPException(400, "읽을 문장이 없어요")
        steps = [{"say": " ".join(text.split())[:STEP_MAX], "focus": []} for text, _private in said]
        start = b.get("start") if isinstance(b.get("start"), int) else 0
        await rt.stop_briefing(cut=bool(b.get("cut")))
        return {"ok": True, "plan": rt.read_briefing(steps, max(0, min(start, len(steps) - 1)))}

    @app.post("/api/briefing/seen")
    async def seen(request: Request):
        who, _local = viewer(request)
        b = await _body(request)
        spot = {"edition": str(b.get("edition") or "")[:10], "scene": str(b.get("scene") or "")[:160], "level": b.get("level") if b.get("level") in store.LEVELS else "sum",
                "beat": max(0, min(50, int(b.get("beat") or 0))) if isinstance(b.get("beat"), (int, float)) else 0, "minutes": minutes_of(b.get("minutes"), None)}
        if b.get("past") or b.get("open"):   # 지난 보고와 여는 장면은 보던 자리를 덮지 않는다 — 여는 장면에서 고른 보고 시간만 남긴다
            spot = {} if b.get("past") else {"minutes": spot["minutes"]}
        await asyncio.to_thread(store.note_seen, who, spot, time.time())
        return {"ok": True}

    @app.post("/api/briefing/say")
    async def say(request: Request):
        """화면을 움직이는 말인지. 이 말은 남기지 않는다 — 화면을 움직인 문장과 그 답만 기억한다."""
        viewer(request)
        b = await _body(request)
        text = str(b.get("text") or "")
        if b.get("undo"):
            await asyncio.to_thread(listener.heard.forget, text)
            return {"ok": True}
        titles = await asyncio.to_thread(scene_titles, b["scenes"]) if isinstance(b.get("scenes"), list) else None
        now = b.get("now") if isinstance(b.get("now"), int) else 1
        return {"ok": True, **await asyncio.to_thread(listener.judge, text, titles, now)}


async def _body(request: Request) -> dict:
    raw = await request.body()
    if len(raw) > 20_000:
        raise HTTPException(413, "너무 커요")
    try:
        b = json.loads(raw or b"{}")
    except ValueError:
        b = {}
    return b if isinstance(b, dict) else {}
