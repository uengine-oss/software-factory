"""대화 이어 붙이기.

연결이 끊겨도(네트워크 · 끊기 단추 · 새로 고침 · 앞단 다시 띄움) 같은 사람의 대화를 잇는다.
- 화면: 화면에 그린 것(사람 말 · 엔진 말 · 화면 본문 카드 · 알림 카드 · 그림 설명 · 접수 칩 · 연 주소 · 튼 영상)을
  사람(로그인 — 접속 키면 「access-key」)마다 한 파일 `<VOICE_LOG_DIR>/conversations/<sha1(사람)[:16]>.jsonl` 에 한 줄씩 남기고,
  페이지를 열면 `GET /api/history` 로 받아 다시 그린다(무대는 저절로 열지 않고 「그림 다시 열기」만).
- 엔진: 새 연결이면 이 기록의 최근 차례 요약(`resume_summary` — 세션 잇기 요약과 같은 꼴)을 새 엔진 세션 지시문에 붙인다.
- 보관: 마지막 줄 뒤 `VOICE_HISTORY_HOURS`(기본 12시간)가 지나면 새 대화(파일을 지움 — 그 사람이 다시 열 때, 그리고 앞단을 띄울 때 ·
  연결할 때 모든 사람의 파일을 쓸어 냄 `sweep`). 줄은 최근 MAX_ITEMS 까지.
  0 이면 남기지 않고 잇지 않으며, 남아 있던 파일도 쓸어 낸다. 「대화 지우기」(`DELETE /api/history`)로 바로 지운다.
- 비밀: 수집기 가림(mask)을 거친 글만 남긴다 — 접속 키 · API 키는 이 기록에 없다(화면에 보낸 것과 같은 글). 파일은 0600.
- 여러 대: 한 맥 · 한 사람(1단계). 사람을 넓히면 이 파일 자리를 공유 저장소(보드 장부 · DB)로 옮긴다(design 5-4).
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Callable

from .board import mask

MAX_ITEMS = 300  # 다시 그릴 줄 수(오래된 것부터 버림)
MAX_MD = 40_000  # 본문 하나(화면 본문 · 알림 본문)를 이만큼까지만 남김
KEEP_TYPES = ("user", "bot", "doc", "notice", "plan", "plan-end", "receipt", "open", "video",
              "review-moment")  # 영상 검토 장면 카드(video-review — 같은 장면은 다시 그릴 때 마지막 것으로)
KEEP_TYPES += ("field-draft", "field-case", "field-cases")  # 현장 유지보수 사례 카드(field_tools.py — 카드를 직접 남김)
KEEP_TYPES += ("discussion", "discussion-removed")  # 논의 기록 카드(12-27 — upto 로 다시 이어도 같은 말을 두 번 넘기지 않음)
KEEP_TYPES += ("readback-cancelled",)  # 그만둔 되읽기를 이룬 말(words — said_at) — 다시 이어도 「그만둔 일」로 앎(12-27)
KEEP_TYPES += ("handed",)  # CS · 영업 큐로 보낸 질문의 자리(화면에는 그리지 않음 — said.carry 가 읽음)
KEEP_TYPES += ("bot-cut",)  # 끼어들어 다 들려주지 못한 답 — 바로 앞 답을 들은 데까지로 줄임(가상 직원 목소리)
KEEP_TYPES += ("asked",)  # (12-20) 작업 채팅에 넘긴 질문의 번호 칩(「접수」 칩이 아님)


def _who_key(who: str) -> str:
    return hashlib.sha1((who or "access-key").encode("utf-8")).hexdigest()[:16]


KEEP_TYPES = KEEP_TYPES + ("board", "context", "handoff")  # 보드 보기 카드(원문 board:… 만 — 다시 그릴 때 장부를 새로 읽음) · 대화 맥락(voice-front-board-embed)


class ConversationStore:
    """사람마다 대화 기록 한 파일(덧붙이기만 — 다시 그릴 때 접음)."""

    def __init__(self, voice_dir: Path, hours: float = 12.0, now: Callable[[], float] = time.time):
        self.dir = Path(voice_dir) / "conversations"
        self.hours = float(hours)
        self._now = now

    @property
    def on(self) -> bool:
        return self.hours > 0

    def path(self, who: str) -> Path:
        return self.dir / f"{_who_key(who)}.jsonl"

    def append(self, who: str, item: dict) -> None:
        if not self.on or item.get("type") not in KEEP_TYPES:
            return
        row = {k: v for k, v in item.items() if v is not None}
        for k in ("md",):
            if isinstance(row.get(k), str) and len(row[k]) > MAX_MD:
                row[k] = row[k][:MAX_MD] + "\n\n…(길어서 줄임)"
        row = mask(row)
        row["at"] = round(self._now(), 3)
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            with os.fdopen(os.open(self.path(who), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600), "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        except OSError:
            pass

    def _rows(self, who: str) -> list[dict]:
        try:
            lines = self.path(who).read_text(encoding="utf-8").splitlines()
        except OSError:
            return []
        rows = []
        for ln in lines:
            try:
                d = json.loads(ln)
            except ValueError:
                continue
            if isinstance(d, dict):
                rows.append(d)
        return rows

    def load(self, who: str) -> list[dict]:
        """다시 그릴 줄(오래된 것부터). 마지막 줄이 보관 시간보다 오래면 새 대화 — 파일을 지우고 빈 목록."""
        if not self.on:
            return []
        rows = self._rows(who)
        if not rows:
            return []
        if self._now() - float(rows[-1].get("at") or 0) > self.hours * 3600:
            self.clear(who)
            return []
        dropped = {w for r in rows if r.get("type") == "readback-cancelled" for w in r.get("words") or []}
        gone = {r.get("id") for r in rows if r.get("type") == "discussion-removed"}
        ended = {r.get("plan"): r.get("reason") for r in rows if r.get("type") == "plan-end"}
        items = []
        for r in rows:
            if r.get("type") in ("plan-end", "discussion-removed", "readback-cancelled"):
                continue
            if r.get("type") == "bot-cut":
                last = next((n for n in range(len(items) - 1, -1, -1) if items[n].get("type") == "bot"
                             and (r.get("n") is None or items[n].get("n") in (None, r["n"]))), None)  # n = 응답 번호 — 답 둘이 겹쳐도 끊긴 그 답만
                if last is not None and str(items[last].get("text") or "").startswith(r.get("heard") or ""):
                    if r.get("heard"):
                        items[last] = {**items[last], "text": r["heard"], "cut": True}
                    else:
                        items.pop(last)
                continue
            if r.get("type") == "user" and r.get("said_at") in dropped:
                r = {**r, "dropped": True}
            if r.get("type") == "discussion" and r.get("id") in gone:
                r = {**r, "removed": True, "md": ""}
            if r.get("type") == "plan":
                r = {**r, "ended": ended.get(r.get("id")) or "cut"}  # 끝 알림 없이 끊긴 설명은 「끊김」
            items.append(r)
        items = items[-MAX_ITEMS:]
        if len(rows) > MAX_ITEMS * 2:  # 파일이 너무 길면 접은 것만 남긴다
            self._rewrite(who, items)
        return items

    def _rewrite(self, who: str, items: list[dict]) -> None:
        tmp = self.path(who).with_suffix(".tmp")
        try:
            with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
                for it in items:
                    if it.get("type") == "plan":
                        reason = it.pop("ended", None)
                        f.write(json.dumps(it, ensure_ascii=False) + "\n")
                        if reason and reason != "cut":
                            f.write(json.dumps({"type": "plan-end", "plan": it.get("id"), "reason": reason, "at": it.get("at")},
                                               ensure_ascii=False) + "\n")
                        continue
                    f.write(json.dumps(it, ensure_ascii=False) + "\n")
            os.replace(tmp, self.path(who))
        except OSError:
            pass

    def sweep(self) -> int:
        """보관 시간이 지난 기록 파일(마지막으로 쓴 때 기준)을 모두 지운다 — 앞단을 띄울 때 · 연결할 때(그 사람이 다시 열지 않아도).
        0(끔)이면 남은 파일을 모두 지운다. 지운 수."""
        n = 0
        try:
            files = list(self.dir.glob("*.jsonl")) + list(self.dir.glob("*.tmp"))
        except OSError:
            return 0
        cutoff = self._now() - self.hours * 3600
        for f in files:
            try:
                if not self.on or f.stat().st_mtime < cutoff:
                    f.unlink()
                    n += 1
            except OSError:
                continue
        return n

    def clear(self, who: str) -> bool:
        try:
            self.path(who).unlink()
            return True
        except OSError:
            return False


class ConversationLog:
    """세션(VoiceRuntime) 하나가 쥐는 손잡이 — 화면에 보낸 것을 그 사람의 기록에 남긴다."""

    def __init__(self, store: ConversationStore | None, who: str):
        self.store = store
        self.who = who

    def record(self, data: dict) -> None:
        if self.store is None:
            return
        t = data.get("type")
        if t == "bot":
            if data.get("plan"):  # 그림 설명 단계 말 — 설명(plan) 줄에 이미 있음
                return
            self.store.append(self.who, {"type": "bot", "text": data.get("text", ""), "sources": data.get("sources"), "n": data.get("seq")})
        elif t == "bot-cut":
            self.store.append(self.who, {"type": t, "heard": data.get("heard") or "", "n": data.get("seq")})
        elif t == "plan":
            if data.get("resume"):  # 끊긴 설명을 이은 것(같은 계획 번호) — 계획 줄은 이미 있고 끝 까닭만 새로 남긴다
                return
            self.store.append(self.who, {k: data.get(k) for k in ("type", "id", "title", "steps", "src", "diagram_title", "origin", "ref") if k != "ref" or data.get(k)})
        elif t == "focus-end":
            self.store.append(self.who, {"type": "plan-end", "plan": data.get("plan"), "reason": data.get("reason")})
        elif t == "doc":
            self.store.append(self.who, {k: data.get(k) for k in ("type", "title", "md", "ref")})
        elif t == "notice":
            self.store.append(self.who, {k: data.get(k) for k in ("type", "text", "ref", "md", "urgent", "asked") if k != "asked" or data.get(k)})
        elif t == "receipt":
            self.store.append(self.who, {"type": "receipt", "id": data.get("id"), "duplicate": data.get("duplicate")})
        elif t in ("discussion", "discussion-removed"):
            self.store.append(self.who, {k: data.get(k) for k in ("type", "id", "change", "title", "md", "file", "upto")})
        elif t == "readback-cancelled":
            self.store.append(self.who, {"type": t, "words": data.get("words")})
        elif t == "handed":
            self.store.append(self.who, {"type": t, "id": data.get("id")})
        elif t == "asked":
            self.store.append(self.who, {"type": "asked", "id": data.get("id"), "want": data.get("want")})
        elif t == "open":
            self.store.append(self.who, {k: data.get(k) for k in ("type", "url", "label")})
        elif t == "video":
            self.store.append(self.who, {k: data.get(k) for k in ("type", "id", "title", "key", "label")})
        elif t == "board":
            self.store.append(self.who, {k: data.get(k) for k in ("type", "src", "title", "view", "summary", "ref") if k != "ref" or data.get(k)})
        elif t == "context":  # 대화 맥락(화면에서 고른 change — key 가 없으면 맥락 해제)
            self.store.append(self.who, {k: data.get(k) for k in ("type", "key", "title", "stage")})

    def user(self, text: str, via: str, screen: dict | None = None, context: str = "", said_at: float | None = None) -> None:
        if self.store is not None and (text or "").strip():
            self.store.append(self.who, {"type": "user", "text": text, "via": via, "screen": screen, "context": context or None, "said_at": said_at})


ANSWERS = ("notice", "plan", "board")  # 작업 채팅의 답으로 오는 줄 — 번호(ref)가 있으면 물은 것의 답


def for_engine(items: list[dict], hushed) -> tuple[list[dict], list[dict]]:
    """새 엔진 세션에 이어 줄 기록과 뺀 것 — 고객 비공개 장면을 보며 물은 말과 그 답(같은 번호)은 밖의 엔진에 주지 않는다.
    화면이 다시 그리는 기록은 그대로다. hushed(번호) → 그런 물음의 번호인가."""
    keep: list[dict] = []
    gone: list[dict] = []
    known: dict[str, bool] = {}
    for it in items:
        ref = str((it.get("id") if it.get("type") == "handoff" else it.get("ref")) or "") if it.get("type") in ("handoff", *ANSWERS) else ""
        if ref and ref not in known:
            known[ref] = bool(hushed(ref))
        if not known.get(ref):
            keep.append(it)
            continue
        if it["type"] == "handoff" and keep and keep[-1].get("type") == "user":  # 물은 말은 번호 바로 앞 줄이다(raw_handoff)
            gone.append(keep.pop())
        gone.append(it)
    return keep, gone


def resume_summary(items: list[dict], head: str, turns: int = 10) -> str:
    """앞 연결의 기록 → 새 엔진 세션 지시문에 붙일 요약(세션 잇기 요약과 같은 꼴). 기록이 없으면 빈 글."""
    talk = [(("사람" if it["type"] == "user" else "앞단"), it.get("text") or "") for it in items if it.get("type") in ("user", "bot")]
    plans = [it for it in items if it.get("type") == "plan"]
    docs = [it.get("title") for it in items if it.get("type") in ("doc", "board") and it.get("title")]
    notices = [it for it in items if it.get("type") == "notice"]
    if not (talk or plans or docs or notices):
        return ""
    lines = [head, "최근 대화(오래된 것부터):"]
    for who, text in talk[-turns:]:
        text = " ".join(text.split())
        lines.append(f"- {who}: {text[:160] + '…' if len(text) > 160 else text}")
    if docs:
        lines.append("화면에 띄웠던 것(최근 것 마지막): " + " · ".join(docs[-5:]))
    for p in plans[-3:]:
        what = p.get("diagram_title") or p.get("title") or "그림"
        lines.append(f"그림 설명: 「{p.get('title') or what}」(그림 「{what}」, {len(p.get('steps') or [])}단계 · {p.get('ended') or '끊김'})")
    for n in notices[-2:]:
        lines.append(f"작업 채팅에서 온 알림{(' ' + n['ref']) if n.get('ref') else ''}: {' '.join(str(n.get('text') or '').split())[:160]}")
    return mask("\n".join(lines))

