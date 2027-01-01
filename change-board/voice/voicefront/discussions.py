"""논의 기록 — 아키텍처를 두고 나눈 말을 그 change 의 record.md 에 넣을 글로 만들어 오케스트레이터에게 넘긴다(voice-front-grounded-and-verbatim 7장).

2026-12-27 오전: 설계 그림을 보며 주고받은 의견이 대화 기록에만 남아 사람이 다시 옮겨 적어야 했다.
- 논의인지 · 끝났는지는 엔진이 판단한다(낱말로 가르지 않음). 앞단은 재료(사람의 말 · 그때의 답과 출처)를 기록에서 꺼내고 겹침을 막는다.
- 두 단계: discussion_notes(말 목록 + 표) → discussion_record(정리). 정리한 항목은 근거가 된 말의 번호가 있어야 「고려할 것」 · 「답이 없는 것」에 들고,
  번호가 없으면 「AI CTO 가 덧붙인 생각(사람이 한 말이 아님)」으로 간다 — 앞선 답이 사람의 요구처럼 섞이지 않게(오늘 되읽기에서 있었던 일).
- 앞단은 record.md 를 고치지 않는다. 마크다운 파일(<voice_dir>/discussions/, 0600)과 voice-inbox 의 kind=discussion 줄을 남기고 오케스트레이터가 넣는다.
- 묻지 않고 넘기되 화면 카드에 내용을 보이고 지울 수 있다. 지우면 파일을 지우고 kind=discussion-removed 줄로 알린다. 이 맥 화면에서만.
- 같은 말을 두 번 넘기지 않는다 — change 마다 마지막으로 넘긴 말의 시각을 기억하고(대화 기록에도 남아 다시 이어도 유지) 그 뒤의 말만 준다.
"""
from __future__ import annotations

import asyncio
import os
import re
import secrets
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from fastapi import Request
from fastapi.responses import JSONResponse

from .board import mask
from .said import Said, clip

if TYPE_CHECKING:
    from .front import VoiceRuntime

KIND, KIND_REMOVED = "discussion", "discussion-removed"
MAX_CHARS = 20_000  # 기록 하나에 넣는 사람 말
KEEP_DAYS = 30
_NAME = re.compile(r"^\d{8}-\d{6}-[0-9a-f]{6}\.md$")  # 이 모듈이 만드는 파일 이름만 연다


@dataclass
class Draft:
    key: str
    title: str
    rows: list[Said]


def _items(raw: Any, rows: list[Said]) -> tuple[list[tuple[str, str]], list[str]]:
    """정리한 항목 → (근거가 있는 것 [(글, 근거 시각들)], 근거가 없는 것)."""
    good, bare = [], []
    for it in (raw if isinstance(raw, list) else [])[:30]:
        if not isinstance(it, dict):
            continue
        text = " ".join(str(it.get("text") or "").split())[:600]
        ns = [n for n in (it.get("said") or []) if isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= len(rows)] if isinstance(it.get("said"), list) else []
        if text and ns:
            good.append((text, " · ".join(dict.fromkeys(rows[n - 1].clock[:5] for n in ns))))
        elif text:
            bare.append(text)
    return good, bare


def _uniq(xs) -> list[str]:
    return list(dict.fromkeys(x for x in xs if x))


def render(d: Draft, title: str, consider: Any, open_: Any, answers: list[dict], ref: str = "") -> str:
    rows = d.rows
    first, last = datetime.fromtimestamp(rows[0].epoch), datetime.fromtimestamp(rows[-1].epoch)
    good, bare = _items(consider, rows)
    unanswered, bare2 = _items(open_, rows)
    seen = _uniq((r.screen or {}).get("label") for r in rows if (r.screen or {}).get("change") == d.key)
    said, cut = clip(rows, MAX_CHARS)
    out = [f"### {first:%Y-%m-%d %H:%M}~{last:%H:%M} · {title} (음성{' · ' + ref if ref else ''})", "",
           f"보던 것: {' / '.join(seen) if seen else d.key}", ""]
    if cut:
        out += [f"> (길어서 앞의 {cut['turns']}마디 · {cut['chars']}자를 뺐다)", ">"]
    for s in said:
        out += [f"> {s['at'][:5]} 「{s['text']}」" + (" …(이하 줄임)" if s.get("cut") else ""), ">"]
    out[-1] = ""
    if answers:
        out += ["**그때 확인한 답** (AI CTO 의 말 · 화면에 보인 출처)", "",
                *(f"- {a['clock'][:5]} {a['text']} — 출처: {' · '.join(a['sources'])}" for a in answers), ""]
    if good:
        out += ["**고려할 것** (AI CTO 가 정리 · 괄호는 근거가 된 말의 시각)", "", *(f"{i}. {t} ({w})" for i, (t, w) in enumerate(good, 1)), ""]
    if unanswered:
        out += ["**아직 답이 없는 것**", "", *(f"- {t} ({w})" for t, w in unanswered), ""]
    if bare + bare2:
        out += ["**AI CTO 가 덧붙인 생각** (사람이 한 말이 아님)", "", *(f"- {t}" for t in bare + bare2), ""]
    return mask("\n".join(out).rstrip() + "\n")


class Discussions:
    def __init__(self, rt: "VoiceRuntime"):
        self.rt = rt
        self.dir = Path(rt.cfg.voice_dir) / "discussions"
        self.upto: dict[str, float] = {}  # change → 마지막으로 넘긴 말의 벽시계 시각
        self.drafts: dict[str, Draft] = {}
        self.done: dict[str, dict] = {}  # 표 → 결과(두 번 불러도 하나)
        self._lock = asyncio.Lock()
        rt.tools.on_discussion = self.call

    def carry(self, items: list[dict]) -> None:
        for it in items:
            if it.get("type") == KIND and it.get("change"):
                self.upto[it["change"]] = max(self.upto.get(it["change"], 0), float(it.get("upto") or 0))

    async def call(self, name: str, args: dict) -> dict:
        if name == "discussion_notes":
            return await self.notes(str(args.get("key") or "").strip())
        async with self._lock:
            return await self.record(args)

    # ---- 1) 재료 ----------------------------------------------------------------
    async def notes(self, key: str) -> dict:
        rt = self.rt
        named = bool(key)
        key = key or str((rt.screenctx.current() or {}).get("change") or "") or str((rt.convctx.current or {}).get("key") or "")
        if not key:
            return {"ok": False, "code": "no-change", "note": "어느 change 의 논의인지 모른다. key 를 넣어 다시 부른다. 이 일은 사람에게 말하지 않는다."}
        c, err = await asyncio.to_thread(rt.tools.board._find, key)
        if err:
            return {**err, "note": "key 를 정확히 넣어 다시 부른다."}
        key = c["key"]
        after = self.upto.get(key, 0)
        loose = max(self.upto.values(), default=0)  # 어느 change 도 보지 않고 한 말은 한 기록에만 — 어느 논의든 넘긴 뒤의 것만 준다
        rows = [r for r in rt.session.said.rows if r.epoch > after and (r.change == key or (named and not r.change and r.epoch > loose))]
        if not rows:
            return {"ok": False, "code": "nothing-new", "note": "이 change 를 보며 새로 나눈 말이 없다(이미 넘겼을 수 있음). 이 일은 사람에게 말하지 않는다."}
        token = "dn-" + secrets.token_hex(4)
        self.drafts[token] = Draft(key, str(c.get("title") or key), rows)
        return mask({"ok": True, "token": token, "change": key,
                     "said": [{"n": i, "at": r.clock[:5], "text": r.text[:1500], "screen": (r.screen or {}).get("label")} for i, r in enumerate(rows, 1)],
                     "note": "말하지 않고 곧바로 discussion_record(token) 을 부른다. 항목마다 근거가 된 말의 번호 n 을 said 에 넣는다. "
                             "논의가 아니었으면(일만 시켰거나 상태만 물음) 부르지 않는다."})

    # ---- 2) 기록 ----------------------------------------------------------------
    async def record(self, args: dict) -> dict:
        rt = self.rt
        token = str(args.get("token") or "")
        if token in self.done:
            return {**self.done[token], "duplicate": True}
        d = self.drafts.get(token)
        if d is None:
            return {"ok": False, "code": "no-notes", "note": "discussion_notes 를 먼저 부른다. 이 일은 사람에게 말하지 않는다."}
        if d.rows[-1].epoch <= self.upto.get(d.key, 0):
            return {"ok": False, "code": "nothing-new", "note": "이미 넘긴 논의다. 이 일은 사람에게 말하지 않는다."}
        title = " ".join(str(args.get("title") or "").split())[:120] or "아키텍처 논의"
        lo, hi = d.rows[0].epoch, time.time()
        answers = [a for a in rt.answers if lo <= a["epoch"] <= hi and a.get("change") in (d.key, "")]
        md = render(d, title, args.get("consider"), args.get("open"), answers)
        path = self.dir / f"{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(3)}.md"
        meta = {"change": d.key, "title": title, "file": str(path), "turns": len(d.rows),
                "from": d.rows[0].clock[:5], "to": d.rows[-1].clock[:5],
                "docs": _uniq((r.screen or {}).get("doc") for r in d.rows), "diagrams": _uniq((r.screen or {}).get("diagram") for r in d.rows)}
        try:
            await asyncio.to_thread(self._write, path, md)
            row, _new = await asyncio.to_thread(lambda: rt.tools.inbox.append(
                who=rt.who, text=f"[논의 기록] {d.key} — {title}", heard="", nonce=token, kind=KIND, extra={"discussion": mask(meta) | {"file": str(path)}}))
        except (OSError, ValueError) as e:
            rt.log.write("discussion-failed", error=type(e).__name__)
            path.unlink(missing_ok=True)
            return {"ok": False, "code": "write-failed", "say": "논의 기록을 넘기지 못했어요. 화면에서 확인해 주세요."}
        try:  # 줄이 나간 뒤의 일은 번호를 적는 것뿐 — 실패해도 번호 없는 첫 파일이 그대로 남아 줄이 가리키는 글이 있다
            numbered = render(d, title, args.get("consider"), args.get("open"), answers, row["id"])
            await asyncio.to_thread(self._write, path, numbered)
            md = numbered
        except OSError as e:
            rt.log.write("discussion-number-failed", id=row["id"], error=type(e).__name__)
        self.upto[d.key] = d.rows[-1].epoch
        self.drafts.pop(token, None)
        rt.log.write(KIND, id=row["id"], change=d.key, turns=len(d.rows))
        await rt.emit({"type": KIND, "id": row["id"], "change": d.key, "title": title, "md": md, "file": path.name, "upto": d.rows[-1].epoch})
        out = {"ok": True, "ref": row["id"], "change": d.key, "screen_shown": "논의를 기록으로 넘겼어요",
               "note": "화면 카드로 알렸다. 기록을 넘겼다는 말을 하지 않고, 사람이 방금 한 말에 답할 것이 있으면 그것만 답한다."}
        if args.get("asked") in (True, "true"):
            out["say"] = "논의한 내용을 기록으로 넘겼어요."
            out["note"] = "say 한마디만 한다. 「맡겼어요」 · 「접수」 · 번호를 말하지 않는다."
        self.done[token] = out
        return out

    def _write(self, path: Path, md: str) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        os.chmod(self.dir, 0o700)
        sweep(self.dir.parent)
        tmp = path.with_suffix(".tmp")
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            f.write(md)
        os.replace(tmp, path)


def sweep(voice_dir: Path) -> None:
    """KEEP_DAYS 지난 논의 파일을 지운다 — 앞단을 띄울 때 · 누가 연결할 때 · 새로 쓸 때."""
    old = time.time() - KEEP_DAYS * 86400
    for p in (Path(voice_dir) / "discussions").glob("*.md"):
        try:
            if p.stat().st_mtime < old:
                p.unlink()
        except OSError:
            continue


def attach(rt: "VoiceRuntime") -> Discussions:
    return Discussions(rt)


def install(app, front) -> None:
    from .boardactions import is_local
    from .inbox import VoiceInbox

    @app.post("/api/discussion/remove")
    async def remove(request: Request):
        """화면 카드의 「지우기」 — 파일을 지우고 오케스트레이터에게 지웠다고 알린다(이미 record.md 에 넣었으면 그쪽에서 뺀다)."""
        who = front.identify(request)
        if not is_local(request):
            return JSONResponse({"ok": False, "summary": "논의 기록은 이 맥 화면에서만 지울 수 있어요."}, status_code=403)
        body = await request.json()
        ref = str((body or {}).get("id") or "")
        box = VoiceInbox(front.cfg.voice_inbox)
        row = await asyncio.to_thread(box.find, ref)
        if not row or row.get("kind") != KIND or row.get("who") != who:
            return JSONResponse({"ok": False, "summary": "그 논의 기록을 찾지 못했어요."}, status_code=404)
        d = row.get("discussion") or {}
        name = Path(str(d.get("file") or "")).name
        try:
            if _NAME.match(name):
                (Path(front.cfg.voice_dir) / "discussions" / name).unlink(missing_ok=True)
            await asyncio.to_thread(lambda: box.append(who=who, text=f"[논의 기록 지움] {ref}", heard="", nonce=f"rm:{ref}", kind=KIND_REMOVED,
                                                       extra={"discussion": {"ref": ref, "change": d.get("change")}}))
        except OSError:
            return JSONResponse({"ok": False, "summary": "지우지 못했어요. 다시 눌러 주세요."}, status_code=500)
        msg = {"type": KIND_REMOVED, "id": ref}
        rt = front.runtime
        if rt is not None and rt.alive and rt.who == who:
            await rt.emit(msg)
        else:
            front.history.append(who, msg)
        return {"ok": True, "id": ref}
