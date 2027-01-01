"""say 큐 — 오케스트레이터가 먼저 말할 것.

- 앞단이 켜져 있으면 bin/say 가 127.0.0.1:<VOICE_SAY_PORT>/say 로 보낸다(세션이 있으면 대화에, 없으면 이 파일 큐에).
- 앞단이 꺼져 있으면 bin/say 가 직접 파일 큐(<voice_dir>/say-queue.jsonl)에 덧붙인다.
- 다음 음성 세션이 열릴 때 앞단이 파일 큐를 비워(drain) 첫마디로 말한다. 비운 줄은 say-sent.jsonl 에 남긴다.

bin/say 는 앞단 가상 환경 없이(시스템 python3) 돌아야 하므로 이 모듈은 표준 라이브러리만 쓴다.
"""
from __future__ import annotations

import fcntl
import json
import os
import secrets
from datetime import datetime
from pathlib import Path

from . import boardspec
from .diagram import mermaid_blocks, outline, validate_steps

MAX_TEXT = 600
MAX_MD = 100_000  # 화면 본문(마크다운) 한도
SENT_KEEP = 2000


def make_item(text: str, ref: str = "", urgent: bool = False, now=None, md: str | None = None,
              steps=None, notes: list | None = None, board=None, basis: list | None = None) -> dict:
    """말할 글(짧게 · 소리) + 화면 본문(마크다운 · 서식 그대로) + (선택) 그림 설명 단계. 글 · 본문 · 단계 · 보드 중 하나는 있어야 한다.
    말할 글이 없고 본문(또는 보드)만 있으면 앞단이 「화면에 정리해 뒀어요」라고 말한다.
    steps = [{say, focus:[그림 요소 id]}] — 본문의 첫 Mermaid 그림(없으면 화면 무대에 떠 있는 그림)을 단계마다 말하며 강조한다.
    그림에 없는 id 는 빼고 notes(넘겨준 목록)에 적는다.
    board = {view, filter}(보드 보기 — boardspec) — 무대에 그 보드를 그리고, steps 는 그 보드의 요소(col: · card: · bar: …)를 짚는다.
    보드 요소 id 는 장부를 읽는 앞단이 확인한다(say 서버가 받을 때 · 세션에 보낼 때)."""
    text = " ".join((text or "").split())
    md = (md or "").strip("\n")
    spec = None
    if board is not None:
        if not isinstance(board, dict):
            raise ValueError("--board 는 {view, filter} 꼴이어야 합니다")
        spec, why = boardspec.check(board.get("view"), board.get("filter"))
        if notes is not None:
            notes.extend(f"보드 — {n}" for n in why)
    clean_steps: list = []
    if steps is not None:
        blocks = mermaid_blocks(md)
        ol = None if spec else (outline(blocks[0]) if blocks else None)  # 보드면 여기서는 꼴만(id 는 앞단이 장부로 확인)
        clean_steps, why = validate_steps(steps, ol)
        if notes is not None:
            notes.extend(why)
        if not clean_steps:
            raise ValueError("설명 단계가 비었거나 꼴이 맞지 않습니다: " + "; ".join(why))
    if not text and not md.strip() and not clean_steps and not spec:
        raise ValueError("말할 글과 화면 본문이 모두 비었습니다")
    if len(md) > MAX_MD:
        md = md[: MAX_MD - 40] + "\n\n…(본문이 길어 줄였어요)"
    if len(text) > MAX_TEXT:
        text = text[: MAX_TEXT - 1] + "…"
    ref = (ref or "").strip()
    if ref and (" " in ref or len(ref) > 40):
        raise ValueError("--ref 는 공백 없는 접수 번호(예: V-1217-03)여야 합니다")
    at = (now or datetime.now().astimezone()).isoformat(timespec="seconds")
    item = {"at": at, "id": "S-" + secrets.token_hex(3), "text": text, "ref": ref, "urgent": bool(urgent)}
    if md.strip():
        item["md"] = md
    basis = [" ".join(str(b).split())[:200] for b in basis or [] if str(b).strip()][:5]
    if basis:  # (12-30 design-recall) 답의 근거 자리 — 화면의 출처에 보인다
        item["basis"] = basis
    if clean_steps:
        item["steps"] = clean_steps
    if spec:
        item["board"] = spec
    return item


class FileSayQueue:
    def __init__(self, path: Path):
        self.path = Path(path)

    @property
    def sent_path(self) -> Path:
        return self.path.with_name("say-sent.jsonl")

    def push(self, item: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with _open_private(self.path) as f:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            try:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
                f.flush()
            finally:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)

    def peek(self) -> list[dict]:
        try:
            raw = self.path.read_text(encoding="utf-8")
        except OSError:
            return []
        return _parse(raw)

    def drain(self, how: str = "session") -> list[dict]:
        """쌓인 줄을 모두 꺼낸다(파일은 비우고 say-sent.jsonl 에 옮겨 적는다)."""
        if not self.path.exists():
            return []
        with self.path.open("r+", encoding="utf-8") as f:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            try:
                items = _parse(f.read())
                f.seek(0)
                f.truncate()
                f.flush()
            finally:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        if items:
            self.log_sent(items, how)
        return items

    def log_sent(self, items: list[dict], how: str) -> None:
        stamp = datetime.now().astimezone().isoformat(timespec="seconds")
        self.sent_path.parent.mkdir(parents=True, exist_ok=True)
        with _open_private(self.sent_path) as f:
            for it in items:
                f.write(json.dumps({**it, "sentAt": stamp, "how": how}, ensure_ascii=False) + "\n")
        self._trim_sent()

    def _trim_sent(self, max_lines: int = SENT_KEEP) -> None:
        """말한 기록은 마지막 SENT_KEEP 줄만 남긴다(끝없이 늘지 않게)."""
        try:
            lines = self.sent_path.read_text(encoding="utf-8").splitlines(keepends=True)
        except OSError:
            return
        if len(lines) > max_lines:
            self.sent_path.write_text("".join(lines[-max_lines:]), encoding="utf-8")


def _open_private(path: Path):
    """덧붙이기로 열되 새 파일은 0600(오케스트레이터가 말할 글 · 접수 번호가 든 파일)."""
    return os.fdopen(os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600), "a", encoding="utf-8")


def _parse(raw: str) -> list[dict]:
    out = []
    for line in raw.splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if isinstance(d, dict) and (d.get("text") or d.get("md") or d.get("steps") or d.get("board")):
            out.append(d)
    return out
