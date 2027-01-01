"""주간 보고의 장면 위의 판서 — 화면 시험(change aicto-sees-open-picture). fake 엔진 · 지어낸 큐카드와 영상 · 임시 장부.

  voice/.venv/bin/python tests/e2e/marks_brief_flow.py <출력 폴더>

1) 공개 일의 장면: 판서를 켜면 발표가 멈추고, 장면의 어느 글에 표시했는지와 그림이 엔진에 간다 · 고칠 점은 그 일의 줄로 넘어간다
2) 여러 일이 함께 뜬 첫 장면: 비공개 일의 줄은 카드로 보고 덮는다
3) 비공개 일의 장면: 이름도 그림도 엔진에 가지 않는다
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

VOICE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(VOICE / "tests")]
from dash_server import launch  # noqa: E402
from fixtures.persona_stub import PersonaStub  # noqa: E402
from fixtures.briefing_fixture import route_videos, write_briefing  # noqa: E402
from marks_flow import FIX, SCRIPT  # noqa: E402


def main(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    ok = lambda s: print("ok ·", s, flush=True)  # noqa: E731
    tts = PersonaStub()
    with launch(SCRIPT, remote=False, setup=write_briefing, extra_env={"VOICE_PERSONA_TTS_URL": tts.url, "VOICE_DEFAULT_MODE": "realtime"}) as s, sync_playwright() as p:
        br = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", "--autoplay-policy=no-user-gesture-required"])
        ctx = br.new_context(viewport={"width": 1280, "height": 800}, permissions=["microphone"])
        route_videos(ctx, [])
        pg, errors = ctx.new_page(), []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(s["url"])
        pg.wait_for_function("() => window.__brief && window.__marks && window.__dictation.info", timeout=20000)
        pg.click("#talk")
        expect(pg.locator(".line.sys", has_text="연결됨").last).to_be_visible(timeout=20000)
        pg.click("#briefOpen")
        pg.wait_for_function("() => __brief.scene?.id === 'open'", timeout=15000)
        ids = pg.evaluate("() => __brief.deck.scenes.map((s) => s.id)")
        box = s["state"] / "voice-inbox.jsonl"

        def scene(i):
            pg.evaluate("(i) => __brief.enter(i)", ids.index(i))
            pg.wait_for_function("(i) => __brief.scene.id === i", arg=i, timeout=15000)
            pg.wait_for_timeout(500)

        def ring(sel, name):
            pg.click("#stageMark")
            pg.wait_for_function("() => window.__marks.cur && window.__marks.cur.sent", timeout=15000)
            assert not pg.evaluate("() => __brief.playing"), "판서를 켰는데 발표가 멈추지 않음"
            b = pg.locator(sel).first.bounding_box()
            pg.click("#mkTool-circle")
            pg.mouse.move(b["x"] - 4, b["y"] - 4)
            pg.mouse.down()
            pg.mouse.move(b["x"] + b["width"] + 4, b["y"] + b["height"] + 4, steps=10)
            pg.mouse.up()
            pg.wait_for_timeout(700)
            n = pg.locator(".line.bot").count()
            pg.fill("#typeInput", "여기 어때?")
            pg.click("#typeSend")
            expect(pg.locator(".line.bot")).to_have_count(n + 1, timeout=20000)
            pg.wait_for_timeout(300)
            pg.screenshot(path=str(out / name))
            return pg.locator(".line.bot").last.inner_text()

        scene("notes/share-links")
        point = pg.locator(".bs-points li").first.inner_text()
        t = ring(".bs-points li", "b1-work.png")
        assert "보고 있어요" in t and point[:20] in t, t
        k = pg.locator(".line.readback").count()
        pg.fill("#typeInput", FIX)
        pg.click("#typeSend")
        expect(pg.locator(".line.readback")).to_have_count(k + 1, timeout=20000)
        pg.fill("#typeInput", "응")
        pg.click("#typeSend")
        expect(pg.locator("#mkTools")).to_be_hidden(timeout=20000)
        row = json.loads(box.read_text().splitlines()[-1])
        m = row["review"]["moments"][-1]
        assert m["change"] == "notes/share-links" and m["target"]["kind"] == "brief" and Path(m["composite"]).exists(), m
        ok("주간 보고의 장면: 발표가 멈추고, 표시한 글을 알고, 그 일의 고칠 점으로 넘어감")

        scene("open")
        t = ring('.bs-toc [data-key="vault/unlock"]', "b2-open.png")
        assert "비공개 카드" in t and "금고" not in t and "vault" not in t, t
        ok("여러 일이 함께 뜬 장면: 비공개 일의 줄은 덮음")
        pg.click("#stageMark")
        expect(pg.locator("#mkTools")).to_be_hidden()

        scene("vault/unlock")
        t = ring(".bs-head h2", "b3-private.png")
        assert "금고" not in t and "vault" not in t and "보고 있어요" not in t, t
        ok("비공개 일의 장면: 이름도 그림도 보내지 않음")
        assert not errors, errors
        br.close()
    tts.close()
    print("통과")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
