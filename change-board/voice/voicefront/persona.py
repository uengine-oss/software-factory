"""가상 직원 — 얼굴(이 맥 화면)과 목소리(이 맥에서 만드는 소리)를 고르는 자리(change persona-avatar-ai-cto).

- 얼굴과 목소리는 따로 고른다. 얼굴을 켤지는 그 브라우저가 기억하고(web/persona.js), 목소리 · 읽기는 사람마다 `<voice_dir>/persona.json` 에 남긴다
  (연결을 여는 쪽이 서버라 서버가 알아야 함 — dictation.ModePrefs 와 같은 꼴).
- **이 맥 화면에서만.** 외부 접속(ngrok 전용 서버 · 프록시를 거친 요청)에는 고르는 자리도 자료도 내보내지 않고, 앞서 가상 직원 목소리를 골라
  두었어도 외부 연결은 기존 목소리로 연다. 가리는 기준은 `Tunnel.from_this_mac`(외부 전용 포트의 표시 — 머리글로 지어낼 수 없음).
- 이 판에는 얼굴 화면(web/face)과 자료가 없다. 자리(cfg.avatar_dir)는 늘 비어 있고, 얼굴 줄은 화면에 나오지 않는다. 목소리만 쓴다.
- 목소리 서버는 따로 도는 프로세스다(`bin/persona-voice` — persona_tts.py). 앞단은 `VOICE_PERSONA_TTS_URL` 로 부르기만 한다(localvoice.py).
"""
from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse
from loguru import logger

from .dictation import DICTATION, modes_for

BUILTIN, PERSONA = "builtin", "persona"
VOICES = (BUILTIN, PERSONA)
# 화면의 얼굴(web/face/)이 읽는 자료 — 이것이 다 있어야 얼굴을 켤 수 있다
FACE_FILES = {
    "scene.json": "application/json", "pose.json": "application/json", "head.json": "application/json", "head.bin": "application/octet-stream",
    "jaw.bin": "application/octet-stream", "jaw_patch.bin": "application/octet-stream", "patch.json": "application/json",
    "patch.bin": "application/octet-stream", "patch_tex.bin": "application/octet-stream", "patch_detail.png": "image/png",
    "skin_ext.bin": "application/octet-stream", "eyelid.json": "application/json", "eyelid.png": "image/png",
    "hair_p.bin": "application/octet-stream", "hair_a.bin": "application/octet-stream", "hair_c.bin": "application/octet-stream",
    "torso.bin": "application/octet-stream", "shirt.webp": "image/webp", "shell.bin": "application/octet-stream", "shell.webp": "image/webp",
    "mouths.json": "application/json", "audio_live.json": "application/json",
}


class PersonaPrefs:
    """사람마다 고른 목소리 · 읽기 — 읽을 때마다 파일에서, 쓸 때는 잠금 안에서 그 사람 줄만 바꾼다(여러 앞단이 같은 폴더를 써도 됨)."""

    def __init__(self, voice_dir: Path):
        self.path = Path(voice_dir) / "persona.json"

    def _read(self, strict: bool = False) -> dict:
        """strict: 쓰기 앞의 읽기 — 있는 파일을 읽지 못하면 비었다고 보지 않고 멈춘다(다른 사람의 줄을 지우지 않게)."""
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            return d if isinstance(d, dict) else {}
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            if strict and self.path.exists():
                raise OSError("고른 것을 담은 파일을 읽지 못함") from None
            return {}

    def get(self, who: str) -> dict:
        row = self._read().get(who)
        row = row if isinstance(row, dict) else {}
        return {"voice": row.get("voice") if row.get("voice") in VOICES else BUILTIN, "read": row.get("read") is True}

    def set(self, who: str, **change) -> dict:
        import fcntl

        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path.with_name("persona.json.lock"), "a") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            data = self._read(strict=True)
            row = {**self.get(who), **change}
            data[who] = {**row, "at": int(time.time())}
            fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".persona-")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            os.chmod(tmp, 0o600)
            os.replace(tmp, self.path)
        return row


def face_state(folder: Path | None) -> dict:
    """얼굴을 켤 수 있나. 자리를 정하지 않았으면 고르는 자리를 감추고(set=False), 정했는데 자료가 모자라면 까닭을 보인다."""
    if folder is None:
        return {"set": False, "ok": False, "why": ""}
    missing = [n for n in FACE_FILES if not (folder / n).is_file()]
    if missing:
        logger.warning(f"얼굴 자료가 모자람: {folder} — {', '.join(missing[:5])}{' …' if len(missing) > 5 else ''}")
        return {"set": True, "ok": False, "why": "missing", "missing": len(missing)}
    return {"set": True, "ok": True, "why": "", "bytes": sum((folder / n).stat().st_size for n in FACE_FILES)}


def wants_voice(prefs: dict, mode: str) -> bool:
    """이 연결에서 가상 직원 목소리를 쓰려 하나 — 실시간 대화는 목소리 고르기, 음성 입력은 「읽어 주기」."""
    return prefs["read"] if mode == DICTATION else prefs["voice"] == PERSONA


def install(app, front) -> None:
    def here(request: Request) -> str:
        who = front.identify(request)
        if not front.tunnel.from_this_mac(request):
            raise HTTPException(403, "이 맥에서 연 화면에서만 쓸 수 있어요. 이 맥에서 화면을 열어 주세요")
        return who

    async def view(who: str) -> dict:
        from .localvoice import probe

        cfg = front.cfg
        url = cfg.persona_tts_url
        why = await probe(url) if url else ""
        return {"face": face_state(cfg.avatar_dir), "pref": front.persona.get(who),
                "voice": {"set": bool(url), "ok": bool(url) and not why, "why": why, "model": cfg.persona_model,
                          "realtime": cfg.engine in ("openai-realtime", "fake") and not cfg.codex_only,
                          "read": DICTATION in modes_for(cfg.engine)}}

    @app.get("/api/persona")
    async def get_persona(request: Request):
        return await view(here(request))

    @app.post("/api/persona")
    async def set_persona(request: Request):
        who = here(request)
        try:
            body = await request.json()
        except ValueError:
            body = None
        body = body if isinstance(body, dict) else {}
        change = {}
        if "voice" in body:
            if body["voice"] not in VOICES:
                raise HTTPException(400, "모르는 목소리예요")
            change["voice"] = body["voice"]
        if "read" in body:
            if not isinstance(body["read"], bool):
                raise HTTPException(400, "읽어 주기는 켜거나 끄기만 할 수 있어요")
            change["read"] = body["read"]
        if not change:
            raise HTTPException(400, "바꿀 것이 없어요")
        before = front.persona.get(who)
        try:
            after = front.persona.set(who, **change)
        except OSError as e:
            raise HTTPException(500, "고른 것을 남기지 못했어요") from e
        rt = front.runtime
        live = rt is not None and rt.alive and rt.who == who and wants_voice(before, rt.mode) != wants_voice(after, rt.mode)
        return {**await view(who), "reconnect": bool(live)}  # 목소리는 연결을 열 때 정해진다 — 화면이 다시 잇는다

    @app.post("/api/persona/hush")
    async def hush(request: Request):
        """읽어 주던 말을 멈춘다(음성 입력 — 말을 녹음하거나 글을 보낼 때, 「그만 읽기」)."""
        who = here(request)
        rt = front.runtime
        if rt is None or not rt.alive or rt.who != who:
            return {"ok": True, "stopped": False}
        return {"ok": True, "stopped": await rt.hush()}

    @app.get("/api/persona/face/{name}")
    async def face_file(name: str, request: Request):
        here(request)
        folder = front.cfg.avatar_dir
        if folder is None or name not in FACE_FILES:
            raise HTTPException(404, "없는 자료예요")
        path = folder / name
        if not path.is_file():
            raise HTTPException(404, "얼굴 자료가 없어요")
        return FileResponse(path, media_type=FACE_FILES[name], headers={"Cache-Control": "private, max-age=3600"})
