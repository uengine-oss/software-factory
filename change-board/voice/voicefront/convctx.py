"""대화 맥락(12-19 · board-embed 범위 넓힘) — 화면 칸반에서 카드(change) 하나를 고르면 대화를 그 change 로 한정한다.

사용자 원문(요지): 「칸반 보드에서 어떤 이슈 하나를 선택하면 그것에 관련된 대화를 하게 되는 거지. 컨텍스트가 이제 설정되는 거야. …
물론 전체에서 할 수도 있지만 … 컨텍스트를 한정시켜서 대화할 수도 있는 거야.」

- 고르기 · 풀기: 화면이 `POST /api/context {key}`(접속 키) — key 가 비면 맥락 해제(화면 단추 「해제」 — 공장 전체 관점). 장부에서 그 change 를 하나로 찾을 때만 받는다.
- 남김: 대화 기록에 {"type": "context", key, title, stage}(풀면 key 없음) — 새로 고침 · 다시 연결해도 화면 칩과 엔진 맥락이 이어진다.
- 엔진: (1) 맥락을 바꾸면 「[오케스트레이터 알림 · 화면 맥락] …」 줄을 엔진 대화에 넣되 응답은 만들지 않는다(OpenAI Realtime 은 system 항목
  하나 — response.create 없음, 그 밖은 문맥에만 · 파이프라인 앞쪽(InTap)을 거치지 않아 사람 말로 세지 않음), (2) 새 연결 · 세션 잇기의 지시문 요약 끝에 맥락 한 줄. 지시문(prompts)은 「맥락이 있으면 key 를 묻지 말고 그 key 로」.
- 도구(구조로 한정): 맥락이 있으면 key 를 받는 도구(change_detail · change_doc · show_video · open_link · show_board detail)에 key 가 비었을 때
  맥락 key 를 넣는다 — 엔진이 알림을 놓쳐도 「이거 설계 보여 줘」가 그 change 로 간다. 다른 change 를 말하면 그 key 그대로(막지 않음).
- 작업 채팅: 맥락이 있으면 ask_orchestrator · delegate 의 voice-inbox 줄 글 앞에 「[맥락 <key>] 」를 붙인다(감시 줄에 보임 — 줄 꼴은 그대로).
뜻을 판단하지 않는다 — 「이거」가 무엇인지는 엔진이 맥락 알림으로 판단하고, 앞단은 빈 key 만 채운다.
"""
from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from fastapi import Request
from fastapi.responses import JSONResponse

from .board import Board, _cut, mask
from .prompts import NOTICE_MARK
from .said import subject
from .screenctx import summary_line as screen_line

if TYPE_CHECKING:
    from .front import VoiceRuntime

KEY_TOOLS = ("change_detail", "change_doc", "show_video")  # key 가 비면 맥락 key
CTX_MARK = NOTICE_MARK + " · 화면 맥락]"


def note_text(ctx: dict | None) -> str:
    """엔진에 넣는 맥락 알림(사람 말 아님 · 답하지 않음)."""
    if ctx and ctx.get("key"):
        return (f"{CTX_MARK} 사람이 화면 칸반에서 대화 맥락을 「{ctx['key']} — {ctx.get('title') or ''}」(지금 「{ctx.get('stage') or ''}」 단계)로 골랐다. "
                "이제부터 「이거」 · 「이 change」 · 「여기」는 이 change 다 — key 를 되묻지 말고 이 key 로 도구를 부른다(다른 change 를 말하면 그것). "
                "이 알림에는 답하지 않는다.")
    return f"{CTX_MARK} 사람이 화면의 「해제」 단추로 대화 맥락을 풀었다. 이제 특정 change 로 한정하지 않고 공장 전체 관점이다. 이 알림에는 답하지 않는다."


def summary_line(ctx: dict | None) -> str:
    if ctx and ctx.get("key"):
        return f"지금 대화 맥락(화면에서 고른 change): {ctx['key']} — {ctx.get('title') or ''}. 「이거」는 이 change 이고, key 가 없으면 이 key 로 도구를 부른다."
    return ""


def find_change(board: Board, key: str) -> tuple[dict | None, str | None]:
    """맥락으로 쓸 change — 장부에서 하나로 찾을 때만. (맥락, 거절 까닭)."""
    c, err = board._find(key)
    if err:
        return None, err.get("summary") or "그 change 를 찾지 못했어요."
    # 가림(수집기 mask)을 거친 것만 — 엔진 system 항목 · 지시문 맥락 줄 · /api/context 응답 · 기록에 그대로 간다
    return mask({"key": c.get("key"), "title": _cut(c.get("title") or c.get("name"), 80), "stage": c.get("stage")}), None


class _ContextInbox:
    """voice-inbox 손잡이를 감싸 맥락이 있으면 줄 글 앞에 「[맥락 <key>] 」(ask_orchestrator · delegate 모두)."""

    def __init__(self, inner, ctx: "ContextRuntime"):
        self._inner = inner
        self._ctx = ctx
        self._by_nonce: dict[str, str] = {}  # (표 · 종류 · 글) → 처음 붙인 맥락 — 같은 표 · 같은 분의 같은 질문은 다시 불러도 같은 글 → 같은 fp → 줄 하나

    def append(self, **kw):
        if str(kw.get("kind") or "").startswith("discussion"):  # 논의 기록은 change 를 제 칸에 싣는다
            return self._inner.append(**kw)
        nonce = f"{kw.get('nonce') or ''}|{kw.get('kind') or ''}|{' '.join(str(kw.get('text') or '').split())}"  # 같은 줄이 될 것(fp 와 같은 재료)
        key = self._by_nonce.get(nonce)
        if key is None:
            key = subject(kw.get("extra") or {}, (self._ctx.current or {}).get("key") or "")
            self._by_nonce[nonce] = key
        if key and not str(kw.get("text") or "").startswith("[맥락 "):
            kw["text"] = f"[맥락 {key}] {kw.get('text') or ''}"
        return self._inner.append(**kw)

    def __getattr__(self, name):
        return getattr(self._inner, name)


class ContextRuntime:
    """세션 하나의 대화 맥락. 세션이 열릴 때 대화 기록의 마지막 맥락을 이어받는다."""

    def __init__(self, rt: "VoiceRuntime"):
        self.rt = rt
        self.current: dict | None = None
        self.changes: list[dict] = []  # 이 세션에서 바뀐 차례(시험)
        tools = rt.tools
        tools.inbox = _ContextInbox(tools.inbox, self)
        inner_call = tools.call

        async def call(name: str, args: dict | None = None) -> dict:
            return await inner_call(name, self.fill(name, dict(args or {})))

        tools.call = call  # 엔진(register_tools)은 부를 때마다 tools.call 을 찾으므로 감싼 것이 불린다
        inner_summary = rt.renewal_summary

        def renewal_summary(turns: int = 10) -> str:
            line = summary_line(self.current)
            return inner_summary(turns) + (("\n" + line) if line else "")

        rt.renewal_summary = renewal_summary
        inner_reset = rt.reset_conversation

        async def reset_conversation() -> None:  # 「이 대화 지우기」 — 맥락도 지운다(기록과 함께)
            self.current = None
            await inner_reset()

        rt.reset_conversation = reset_conversation
        self._resume()

    def fill(self, name: str, args: dict) -> dict:
        # 고른 카드가 먼저, 없으면 화면에 떠 있는 change(screenctx — 12-27 「지금 화면」을 되묻지 않게)
        # 크게 띄운 그림은 화면을 덮는다 — 떠 있는 동안 「이거」는 그 그림의 change 다
        key = (self.rt.screenctx.pic or {}).get("change") or (self.current or {}).get("key") or (self.rt.screenctx.current() or {}).get("change")
        if not key:
            return args
        if name in KEY_TOOLS and not str(args.get("key") or "").strip():
            args["key"] = key
        elif name == "open_link" and not args.get("url") and not args.get("key"):
            args["key"] = key
        elif name == "show_board" and str(args.get("view") or "") == "detail":
            f = dict(args.get("filter") or {}) if isinstance(args.get("filter"), dict) else {}
            if not f.get("key"):
                f["key"] = key
                args["filter"] = f
        return args

    def _resume(self) -> None:
        store = getattr(self.rt.history, "store", None)
        if store is None:
            return
        items = [it for it in store.load(self.rt.who) if it.get("type") == "context"]
        shown = screen_line(self.rt.screenctx.current())  # 앞 연결에서 화면에 떠 있던 것
        if not items or not items[-1].get("key"):
            if shown and hasattr(self.rt.engine.llm, "carry_over"):
                self.rt.engine.llm.carry_over(((self.rt.resume_text or "") + "\n" + shown).strip())
            return
        self.current = {k: items[-1].get(k) for k in ("key", "title", "stage")}
        line = "\n".join(x for x in (summary_line(self.current), shown) if x)
        llm = self.rt.engine.llm
        if hasattr(llm, "carry_over"):  # 새 엔진 세션 지시문 끝에(앞 대화 요약 뒤)
            llm.carry_over(((self.rt.resume_text or "") + "\n" + line).strip())
        # 지시문 말고 대화 항목으로도 한 번 더(12-20: 지시문만으로는 엔진이 놓쳤음) — 새 엔진 세션의 첫 문맥에 맥락 알림.
        # 음성 입력(dictation)은 문맥이 비어 있어야 첫 인사 없이 사람 글을 기다리므로(kickoff) 지시문 길로만.
        from .dictation import DICTATION

        if self.rt.mode != DICTATION:
            self.rt.context.add_message({"role": "system", "content": note_text(self.current)})

    async def set(self, ctx: dict | None) -> dict:
        """맥락을 바꾼다(None = 해제 — 공장 전체) — 화면 알림 · 기록 · 엔진 알림(답 없음)."""
        self.current = ctx if ctx and ctx.get("key") else None
        if self.current is None:  # 공장 전체로 — 앞단이 띄웠던 change 문서도 「이 건」으로 붙잡지 않는다(화면에 열린 무대는 남김)
            self.rt.screenctx.forget()
        msg = {"type": "context", "key": (self.current or {}).get("key"), "title": (self.current or {}).get("title"),
               "stage": (self.current or {}).get("stage")}
        self.changes.append(msg)
        self.rt.log.write("context", key=msg["key"])
        await self.rt.emit(msg)  # 화면 칩(다른 창도) · 대화 기록
        if self.rt.alive:
            try:
                await self._tell_engine(note_text(self.current))
            except Exception:  # 엔진이 끊겼으면 다음 연결의 지시문(기록에서 이어받음)으로
                pass
        return msg

    async def _tell_engine(self, note: str) -> None:
        """엔진에 맥락을 알린다 — 응답을 만들지 않고, 사람 말로 세지 않는다(파이프라인 앞쪽 InTap · 집계를 거치지 않음).
        OpenAI Realtime: system 대화 항목 하나(conversation.item.create — response.create 없음). 그 밖(fake 등): 문맥에 system 줄로만(다음 차례에 봄)."""
        rt = self.rt
        if rt.engine.name == "openai-realtime" and hasattr(rt.engine.llm, "send_client_event"):
            from pipecat.services.openai.realtime import events as ev

            if not await rt.engine.llm.wait_open():
                raise ConnectionError("엔진이 열리지 않음")

            await rt.engine.llm.send_client_event(ev.ConversationItemCreateEvent(item=ev.ConversationItem(
                type="message", role="system", content=[ev.ItemContent(type="input_text", text=note)])))
        else:  # system 역할 — 모델 쪽에서도 사람 말이 아님(spec-check B2-3)
            rt.context.add_message({"role": "system", "content": note})


def attach(rt: "VoiceRuntime") -> ContextRuntime:
    return ContextRuntime(rt)


def install(app, front) -> None:
    """GET · POST /api/context — 대화 맥락 보기 · 바꾸기(접속 키). 장부를 읽기만 한다."""

    @app.get("/api/context")
    async def get_context(request: Request):
        who = front.identify(request)
        rt = front.runtime
        if rt is not None and rt.alive and rt.who == who and not rt.tv and hasattr(rt, "convctx"):
            cur = rt.convctx.current
        else:
            items = [it for it in front.history.load(who) if it.get("type") == "context"]
            cur = items[-1] if items and items[-1].get("key") else None
        return {"key": (cur or {}).get("key"), "title": (cur or {}).get("title"), "stage": (cur or {}).get("stage")}

    @app.post("/api/context")
    async def set_context(request: Request):
        who = front.identify(request)
        body = await request.json()
        key = str((body or {}).get("key") or "").strip()[:160]
        ctx = None
        if key:
            board = Board(front.cfg.state_dir, repos_file=front.cfg.repos_file)
            ctx, why = await asyncio.to_thread(find_change, board, key)
            if ctx is None:
                return JSONResponse({"ok": False, "summary": why}, status_code=404)
        rt = front.runtime
        if rt is not None and rt.alive and rt.who == who and not rt.tv and hasattr(rt, "convctx"):
            msg = await rt.convctx.set(ctx)
        else:  # 연결 전 — 기록에만(다음 연결이 이어받음)
            msg = {"type": "context", "key": (ctx or {}).get("key"), "title": (ctx or {}).get("title"), "stage": (ctx or {}).get("stage")}
            front.history.append(who, msg)
        return {"ok": True, **{k: msg.get(k) for k in ("key", "title", "stage")}}

