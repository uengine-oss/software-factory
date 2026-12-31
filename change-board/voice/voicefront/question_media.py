"""Local-only question attachments. Never serve inbox files as web assets."""
import asyncio
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

import av
from fastapi import HTTPException
from PIL import Image
from starlette.datastructures import UploadFile

COUNT = 5
LIMIT = 300 * 1024 * 1024
IMAGE = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp", "GIF": "gif"}
VIDEO = {"mp4": "mov", "mov": "mov", "m4v": "mov", "webm": "matroska"}


def inspect_media(f, name):
    ext = Path(name).suffix.lower().lstrip(".")
    try:
        f.seek(0)
        if ext in VIDEO:
            with av.open(f, format=VIDEO[ext], options={"protocol_whitelist": "file", "enable_drefs": "0"}) as movie:
                stream = movie.streams.video[0]
                if not 0 < stream.codec_context.width * stream.codec_context.height <= 40_000_000:
                    raise ValueError
                next(movie.decode(stream))
            return "video", ext
        with Image.open(f, formats=list(IMAGE)) as image:
            if image.width * image.height > 40_000_000:
                raise ValueError
            image.verify()
            ext = IMAGE[image.format]
        f.seek(0)
        with Image.open(f, formats=list(IMAGE)) as image:
            image.load()
        return "image", ext
    except (ValueError, OSError, IndexError, StopIteration, SyntaxError, Image.DecompressionBombError) as e:
        raise HTTPException(400, "읽을 수 없는 이미지 또는 영상입니다. 형식과 해상도를 확인하세요.") from e


def save_files(root, files):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    items = []
    with tempfile.TemporaryDirectory(dir=root) as temp:
        for i, upload in enumerate(files):
            name = re.sub(r'[\x00-\x1f\x7f/\\]', '_', upload.filename or 'image')[-128:]
            f = upload.file
            digest = hashlib.sha256()
            f.seek(0)
            with (Path(temp)/str(i)).open("xb") as out:
                os.fchmod(out.fileno(), 0o600)
                while chunk := f.read(1024*1024):
                    digest.update(chunk)
                    out.write(chunk)
            with (Path(temp)/str(i)).open("rb") as source:
                kind, ext = inspect_media(source, name)
            dest = root / (digest.hexdigest() + "." + ext)
            items.append(dict(name=name, kind=kind, path=str(dest), size=upload.size))
        for i, item in enumerate(items):
            os.replace(Path(temp)/str(i), item["path"])
    return items


async def receive(request, front, who, handoff, max_chars):
    if not front.cfg.local_only or not request.scope.get("voice_local_verified"):
        raise HTTPException(403, "이 맥 전용 모드에서만 첨부할 수 있어요.")
    length = request.headers.get("content-length", "")
    if not length.isdecimal() or int(length) > LIMIT + 128*1024:
        raise HTTPException(413, "첨부는 합계 300MB까지 가능합니다.")
    async with request.form(max_files=COUNT, max_fields=6, max_part_size=32*1024) as form:
        files = form.getlist("media")
        if not files or any(not isinstance(f, UploadFile) or not f.size for f in files):
            raise HTTPException(400, "첨부할 이미지나 영상을 확인하세요.")
        if sum(f.size for f in files) > LIMIT:
            raise HTTPException(413, "첨부는 합계 300MB까지 가능합니다.")
        text = " ".join(str(form.get("text", "")).split()) or "첨부 자료를 살펴보고 설명해 주세요."
        heard = str(form.get("heard", ""))[:max_chars]
        sid = str(form.get("sid", ""))[:64]
        if len(text) > max_chars:
            raise HTTPException(413, f"글은 {max_chars}자까지 가능합니다.")
        try:
            brief = json.loads(str(form.get("brief") or "null"))  # 띄워 둔 주간 보고의 장면
        except ValueError:
            brief = {"veil": True}  # 어느 장면인지 읽지 못하면 비공개로 친다
        try:
            marked = json.loads(str(form.get("marked") or "[]"))  # 화면에서 판서한 그림의 차례(attachmark.js)
        except ValueError:
            marked = []
        items = await asyncio.to_thread(save_files, front.cfg.voice_dir / "question-media", files)
        for i in marked if isinstance(marked, list) else []:
            if type(i) is int and 0 <= i < len(items) and items[i]["kind"] == "image":
                items[i]["marked"] = True
        return await handoff(front, who, text, heard, "voice" if form.get("via") == "voice" else "text",
                             sid, attachments=items, brief=brief)
