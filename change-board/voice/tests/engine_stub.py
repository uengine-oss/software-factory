"""가짜 OpenAI Realtime 서버(이 맥 안) — 오류를 내고 닫는 때를 까닭마다 흉내낸다. 유료 호출 없음.

how: refuse(HTTP 로 거절) · first(연결하자마자 오류 → 닫음) · later(대화 중 오류 → 닫음) · drop(까닭 없이 끊김) ·
     refuse-one(refuses 종류의 요청만 거절, 연결은 이어짐) · answer(답마다 실패, 연결은 이어짐) · ok(아무 일 없음) ·
     talk(세션이 slow 초 늦게 열리고, 답을 청하면 그때까지 받은 마지막 사람 말의 답을 says 에서 찾아 말함. 값이 None 이면 답하지 않음)"""
from __future__ import annotations

import asyncio
import base64
import json

from websockets.asyncio.server import serve
from websockets.datastructures import Headers
from websockets.http11 import Response

LEAK = "sk-proj-ABCD************WXYZ"  # OpenAI 오류 글처럼 키의 앞뒤가 남은 꼴 — 화면 · 기록에 나오면 안 된다


class EngineStub:
    def __init__(self, how="first", code="expired_secret_key", etype="invalid_request_error", status=401, close=3000):
        self.how, self.code, self.etype, self.status, self.close_code = how, code, etype, status, close
        self.got: list[str] = []  # 받은 사건 종류
        self.rows: list[dict] = []  # 받은 사건 그대로(소리 조각은 뺌)
        self.adds = True  # 대화 항목을 받았다고 답함(conversation.item.added)
        self.refuses = ""  # refuse-one: 이 종류의 요청을 거절
        self.opened = 0
        self.by_model: dict[str, list[dict]] = {}  # 모델 → 그 연결들이 받은 사건
        self.reply = None  # (모델, 받은 사건들) → 답 글 · {"call": 도구, "args": {…}} · None(답하지 않음)
        self.sockets: dict[str, object] = {}  # 모델 → 마지막 연결
        self.slow, self.says = 0.0, {}
        self.items: list[tuple[str, str]] = []  # talk: 받은 대화 항목 (역할, 글)과 답을 청한 자리 ("답", 그때 한 말)
        self.go = asyncio.Event()  # later · drop: 이때 끊는다
        self.server = None

    async def __aenter__(self):
        self.server = await serve(self._talk, "127.0.0.1", 0, process_request=self._door)
        self.url = f"ws://127.0.0.1:{self.server.sockets[0].getsockname()[1]}"
        return self

    async def __aexit__(self, *_):
        self.server.close()
        await self.server.wait_closed()

    def error(self) -> dict:
        return {"type": self.etype, "code": self.code, "message": f"Your key {LEAK} was refused. See the dashboard.", "param": None}

    def _door(self, _conn, _request):
        if self.how != "refuse":
            return None
        body = json.dumps({"error": self.error()}).encode()
        return Response(self.status, "Refused", Headers({"Content-Type": "application/json", "Content-Length": str(len(body))}), body)

    async def _talk(self, ws):
        self.opened += 1
        model = ws.request.path.partition("model=")[2]
        rows = self.by_model.setdefault(model, [])
        self.sockets[model] = ws
        n = 0

        async def send(**row):
            nonlocal n
            n += 1
            await ws.send(json.dumps({"event_id": f"e{n}", **row}))

        async def end():
            if self.how != "drop":
                await send(type="error", error={**self.error(), "event_id": None})
                await ws.close(self.close_code, f"{self.etype}.{self.code}")
            else:
                ws.transport.abort()

        await asyncio.sleep(self.slow)
        await send(type="session.created", session={"type": "realtime"})
        if self.how == "first":
            await end()
            return
        cut = asyncio.create_task(self.go.wait())
        cut.add_done_callback(lambda t: None if t.cancelled() else asyncio.ensure_future(end()))
        try:
            async for raw in ws:
                row = json.loads(raw)
                kind = row.get("type")
                self.got.append(kind)
                if kind != "input_audio_buffer.append":
                    self.rows.append(row)
                    rows.append(row)
                if kind == "conversation.item.create" and self.how == "talk":
                    it = row["item"]
                    self.items.append((it.get("role") or it["type"], "".join(c.get("text") or "" for c in it.get("content") or [])))
                if self.how == "refuse-one" and kind == self.refuses:
                    await send(type="error", error={**self.error(), "event_id": row.get("event_id")})
                elif kind == "conversation.item.create" and self.adds:
                    await send(type="conversation.item.added", item=row.get("item"))
                elif kind == "session.update":
                    await asyncio.sleep(self.slow)
                    await send(type="session.updated", session={"type": "realtime"})
                elif kind == "response.create" and self.reply is not None:
                    say = self.reply(model, rows)
                    if say is None:
                        continue
                    rid, it = f"r{n}", f"i{n}"
                    await send(type="response.created", response={"id": rid, "object": "realtime.response", "status": "in_progress", "output": []})
                    at = {"response_id": rid, "item_id": it, "output_index": 0}
                    if isinstance(say, dict):
                        out = {"id": it, "type": "function_call", "name": say["call"], "call_id": f"c{n}", "arguments": json.dumps(say["args"], ensure_ascii=False)}
                        await send(type="conversation.item.added", item={**out, "arguments": ""})
                        await send(type="response.function_call_arguments.done", **at, call_id=out["call_id"], arguments=out["arguments"])
                    else:
                        out = {"id": it, "type": "message", "role": "assistant", "content": [{"type": "output_text", "text": say}]}
                        await send(type="response.output_text.delta", **at, content_index=0, delta=say)
                    usage = {"input_tokens": 1323, "output_tokens": 20, "input_token_details": {"text_tokens": 1000, "image_tokens": 323}, "output_token_details": {"text_tokens": 20}}
                    await send(type="response.done", response={"id": rid, "object": "realtime.response", "status": "completed", "output": [out], "usage": {"total_tokens": 1343, **usage}})
                elif kind == "response.create" and self.how == "talk":
                    asked = next((t for r, t in reversed(self.items) if r == "user"), "")
                    say = next((a for q, a in self.says.items() if q in asked), "네, 듣고 있어요.")
                    self.items.append(("답", say or ""))
                    if say is None:  # 듣기만 하고 답하지 않음
                        continue
                    r = {"id": f"r{n}", "object": "realtime.response", "status": "in_progress", "output": []}
                    at = {"response_id": r["id"], "item_id": f"i{n}", "output_index": 0, "content_index": 0}
                    await send(type="response.created", response=r)
                    await send(type="response.output_audio_transcript.delta", delta=say, **at)
                    await send(type="response.output_audio.delta", delta=base64.b64encode(bytes(24000)).decode(), **at)
                    await send(type="response.output_audio.done", **at)
                    await send(type="response.output_audio_transcript.done", transcript=say, **at)
                    await send(type="response.done", response={**r, "status": "completed"})
                elif kind == "response.create" and self.how == "answer":
                    r = {"id": f"r{n}", "object": "realtime.response", "status": "in_progress", "output": []}
                    await send(type="response.created", response=r)
                    await send(type="response.done", response={**r, "status": "failed", "status_details": {"type": "failed", "error": self.error()}})
        except Exception:
            pass
        finally:
            cut.cancel()


if __name__ == "__main__":  # 화면 시험이 따로 띄운다 — engine_stub.py <how> <code> <type> <status> · engine_stub.py talk <slow> <says JSON>. 한 줄 넣으면 끊는다(talk 는 「cut」일 때만 — 그 밖의 줄에는 받은 항목을 한 줄로 낸다)
    import sys

    async def main():
        a = sys.argv[1:]
        stub = EngineStub("talk") if a[0] == "talk" else EngineStub(a[0], a[1], a[2], int(a[3]))
        if a[0] == "talk":
            stub.slow, stub.says = float(a[1]), json.loads(a[2])
        async with stub as s:
            print(s.url, flush=True)
            loop = asyncio.get_running_loop()

            def told():
                line = sys.stdin.readline()
                if not line:  # 부른 쪽이 끝남
                    loop.remove_reader(sys.stdin)
                elif line.strip() != "cut" and s.how == "talk":
                    print(json.dumps(s.items, ensure_ascii=False), flush=True)
                else:
                    s.go.set()
                    if s.how == "talk":  # 지금 연결만 끊는다 — 다음 연결은 다시 받는다
                        s.go.clear()

            loop.add_reader(sys.stdin, told)
            await asyncio.sleep(600)

    asyncio.run(main())
