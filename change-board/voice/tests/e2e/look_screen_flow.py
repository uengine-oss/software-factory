"""화면을 띄우고 「이 내용 보이세요?」(aicto-sees-open-picture) — 실시간 대화 엔진 길을 이 맥의 가짜 서버로. 지어낸 자료 · 유료 호출 없음.

  voice/.venv/bin/python tests/e2e/look_screen_flow.py <출력 폴더>

2026-12-30 23:14 PO: change 자세히를 띄우고 「이 내용 보이세요?」라고 물으니 「화면에 실제로 어떤 걸 띄웠는지 확인할 수 없다」고 답했다.
1) 시안이 든 change 자세히 — 물으면 그때의 화면을 찍어 읽는 모델에 보내고(시안까지 보임), 본 것을 말한다. 묻기 전에는 아무것도 보내지 않는다
2) 옆 보드만 보이는 때 — 비공개 저장소의 카드는 덮인다 · 비공개 작업의 자세히는 보내지 않고 까닭을 돌려준다
3) 휴대폰의 대화 탭에서 보드가 가려져 있으면 보던 작업을 장부로 읽게 한다
4) 밖에서 접속하면 화면을 찍지도 않는다
가짜 엔진은 정해 둔 대로 도구를 부른다 — 모델이 정말 부르는지는 bench/picture_bench.py 가 실제 엔진으로 잰다.
"""
import base64
import json
import sys
import threading
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dash_server import free_port, launch  # noqa: E402
from picture_talk_flow import KEY, MOCKS, prepare, write_pictures  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine_stub import EngineStub  # noqa: E402

ASK = "이 내용 보이세요?"
SAW = "가운데에 작업의 제목과 진행 단계가 있고 그 아래 시안 사진이 있다."


class Engine:
    """대화(웹소켓)와 그림 읽기(Responses)를 한 주소에서 받는 가짜 서버."""

    def __init__(self):
        import uvicorn
        from fastapi import FastAPI, Request, WebSocket

        self.asked, self.stub, app = [], EngineStub("ok"), FastAPI()
        self.stub.reply = self.reply

        @app.websocket("/{path:path}")
        async def talk(ws: WebSocket, path: str):
            await ws.accept()

            class Conn:
                class request:  # noqa: N801
                    path = "/?" + ws.url.query
                send = staticmethod(ws.send_text)

                async def __aiter__(self):
                    async for row in ws.iter_text():
                        yield row
            await self.stub._talk(Conn())

        @app.post("/v1/responses")
        async def read(request: Request):
            self.asked.append(await request.json())
            return {"id": "resp1", "object": "response", "created_at": 0, "model": self.asked[-1]["model"], "status": "completed", "parallel_tool_calls": True, "tool_choice": "auto", "tools": [],
                    "output": [{"type": "message", "id": "m1", "role": "assistant", "status": "completed", "content": [{"type": "output_text", "text": SAW, "annotations": []}]}],
                    "usage": {"input_tokens": 2600, "input_tokens_details": {"cached_tokens": 0}, "output_tokens": 40, "output_tokens_details": {"reasoning_tokens": 0}, "total_tokens": 2640}}

        port = free_port()
        self.url, self.server = f"ws://127.0.0.1:{port}", uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
        threading.Thread(target=self.server.run, daemon=True).start()
        while not self.server.started:
            time.sleep(0.05)

    @staticmethod
    def reply(_model, rows):
        made = [r["item"] for r in rows if r["type"] == "conversation.item.create"]
        turn = next((i for i in range(len(made) - 1, -1, -1) if made[i].get("role") == "user"), -1)
        got = [r for r in made[turn + 1:] if r["type"] == "function_call_output"]  # 결과 뒤에 화면 알림이 끼어들 수 있다
        if got:
            d = json.loads(got[-1]["output"])
            return f"네, 보여요. {d['saw']}" if d.get("ok") else d["say"]
        said = [c.get("text") or "" for it in made if it.get("role") == "user" for c in it.get("content") or []]
        return {"call": "look_picture", "args": {"question": "이 화면에 무엇이 보이는지", "exact": False}} if said and ASK in said[-1] else "네."

    def results(self):
        return [json.loads(r["item"]["output"]) for r in self.stub.rows if r["type"] == "conversation.item.create" and r["item"]["type"] == "function_call_output"]

    def picture(self, out: Path, name: str):
        image = self.asked[-1]["input"][0]["content"][0]["image_url"]
        (out / name).write_bytes(base64.b64decode(image.split(",", 1)[1]))


def main(out: Path) -> int:
    from PIL import Image

    out.mkdir(parents=True, exist_ok=True)
    checks = []
    ok = lambda s: (checks.append(s), print("ok ·", s, flush=True))  # noqa: E731
    pics, engine = out / "source", Engine()
    env = {"VOICE_PICTURE_SOURCE": str(pics), "VOICE_ENGINE": "openai-realtime", "VOICE_OPENAI_REALTIME_URL": engine.url, "OPENAI_API_KEY": "sk-test-not-real", "VOICE_OPENAI_RETRANSCRIBE_MODEL": ""}
    with launch({}, extra_env=env) as s, sync_playwright() as p:
        prepare(s)
        write_pictures(s["state"], pics, key=KEY)
        repos = Path(s["env"]["CHANGEBOARD_REPOS"])
        r = json.loads(repos.read_text(encoding="utf-8"))
        for x in r["repos"]:
            if x["short"] == "book":  # 고객 비공개 저장소
                x["atlas"] = False
        repos.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
        shut = next(c["key"] for c in s["snapshot"]["changes"] if c["key"].startswith("book/"))
        br, errors = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"]), []

        def enter(url, w=1280, h=800, scheme="light"):
            ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1.5, color_scheme=scheme, permissions=["microphone"], service_workers="block", has_touch=w < 500)
            ctx.route("https://drive.google.com/**", lambda route: route.fulfill(status=200, content_type="image/png", body=(pics / f"{next((i for i, _ in MOCKS if i in route.request.url), MOCKS[0][0])}.png").read_bytes()))
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto(url)
            pg.wait_for_function("() => { const f = window.frames.panel; return innerWidth < 500 ? window.__marks : f && f.__cb && f.__cb.state.readOk }", timeout=30000)
            pg.click("#talk")
            expect(pg.locator(".line.sys", has_text="연결됨").last).to_be_visible(timeout=20000)
            return pg

        def detail(pg, key):
            pg.evaluate("([v, f]) => window.__board.openBoard('board:' + JSON.stringify({ filter: f, view: v }), '')", ["detail", {"key": key}])
            pg.wait_for_function("(k) => { const f = window.frames.stage; return f && f.__cb && f.__cb.state.readOk && f.__cb.state.open === k }", arg=key, timeout=30000)
            pg.wait_for_timeout(900)

        def ask(pg):
            n, k = pg.locator(".line.bot").count(), len(engine.results())
            pg.fill("#typeInput", ASK)
            pg.click("#typeSend")
            expect(pg.locator(".line.bot")).to_have_count(n + 1, timeout=25000)
            assert len(engine.results()) == k + 1, pg.locator(".line").all_inner_texts()[-6:]
            return pg.locator(".line.bot").last.inner_text(), engine.results()[-1]

        pg = enter(s["url"])
        detail(pg, KEY)
        assert not engine.asked, "묻기 전에 화면이 나갔다"
        text, got = ask(pg)
        assert "보여요" in text and SAW in text and got["ok"], (text, got)
        assert KEY in got["picture"] and "change_detail" in got["note"], got
        engine.picture(out, "sent-detail.jpg")
        im = Image.open(out / "sent-detail.jpg")
        assert im.width > 600, im.size
        pg.screenshot(path=str(out / "01-detail.png"))
        assert not (s["tmp"] / "voice" / "review").exists() or not list((s["tmp"] / "voice" / "review").rglob("frame.jpg")), "묻기만 했는데 화면이 남았다"
        ok("change 자세히: 물으면 지금 화면을 보고 말함 · 묻기 전에는 보내지 않고, 이 맥에도 남기지 않음")

        n = len(engine.asked)
        detail(pg, shut)
        text, got = ask(pg)
        assert not got["ok"] and len(engine.asked) == n and shut not in json.dumps(got, ensure_ascii=False), got
        ok("비공개 작업의 자세히: 보내지 않고 까닭을 말함")

        pg.evaluate("() => window.__board.close ? window.__board.close() : document.querySelector('.stage-close, #stageClose').click()")
        pg.wait_for_function("() => !window.__marks.stage.isOpen")
        pg.wait_for_timeout(500)
        text, got = ask(pg)
        assert got["ok"] and "회색" in got["note"], got
        engine.picture(out, "sent-board.jpg")
        ok("옆 보드: 비공개 저장소의 카드를 덮고 봄")
        pg.context.close()

        pg = enter(s["url"], 390, 844, "dark")
        detail(pg, KEY)
        text, got = ask(pg)
        assert got["ok"], got
        engine.picture(out, "sent-phone.jpg")
        ok("휴대폰 390: 띄운 자세히를 봄")
        pg.evaluate("() => window.__board.close ? window.__board.close() : document.querySelector('.stage-close, #stageClose').click()")
        pg.wait_for_function("() => !window.__marks.stage.isOpen")
        n = len(engine.asked)
        pg.locator(".bp-tab[data-tab='board']").click()
        pg.wait_for_function("() => { const f = window.frames.panel; return f && f.__cb && f.__cb.state.readOk }", timeout=30000)
        pg.frame("panel").locator(f'.kc[data-key="{KEY}"]').first.click()
        pg.frame("panel").wait_for_function("(k) => window.__cb.state.open === k", arg=KEY, timeout=15000)
        pg.wait_for_timeout(1200)
        pg.locator(".bp-tab[data-tab='chat']").click()
        text, got = ask(pg)
        assert not got["ok"] and "가려져" in got["say"] and "change_detail" in got["note"] and len(engine.asked) == n, got
        ok("휴대폰 390 대화 탭: 가려진 보드는 없다고 하지 않고, 보던 작업을 장부로 읽어 답하게 함")
        pg.context.close()

        n = len(engine.asked)
        pg = enter(s["remote"])
        detail(pg, KEY)
        text, got = ask(pg)
        assert not got["ok"] and "change_detail" in got["note"] and len(engine.asked) == n and not pg.evaluate("() => window.__marks.log.includes('peek')"), got
        ok("밖에서 접속: 화면을 찍지 않고, 장부로 읽어 답하게 함")
        br.close()
        assert not errors, errors
    print(f"{len(checks)}개 확인")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
