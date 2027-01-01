"""사실에만 근거 · 원래 말 그대로 — 화면 시험(change voice-front-grounded-and-verbatim). fake 엔진 · 지어낸 노트 앱 자료 · 임시 장부.

  voice/.venv/bin/python tests/e2e/grounded_flow.py <출력 폴더>

1) PC 1280: 설계를 띄우면 화면이 그 자리를 앞단에 알림 · 답 아래 출처 · 아키텍처 자료(사람이 쓴 설명과 AI 가 쓴 설명) · 논의 기록 카드 · 지우기
2) 되읽기: 말로 읽지 않음 · 카드와 입력 줄 위 띠 · 고쳐 되읽으면 앞 카드가 접힘 · 「응」 → 접수 · 줄에 원래 말 전부와 화면
3) 옆 보드에서 다른 카드를 열면 「지금 화면」이 바뀜
4) 휴대폰 390(낮 · 밤) · PC 밤: 카드와 띠가 넘치지 않음
5) 외부 접속: 아키텍처 자료 · 논의 기록 거절
"""
import json
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dash_server import launch  # noqa: E402
from fixtures.atlas_fixture import write_atlas  # noqa: E402

KEY = "notes/offline-sync"
SAID = ["쌓인 글이 많으면 어떻게 되는지도 봐야 해", "그리고 되돌리기 단추가 있으면 좋겠어"]
ASK = ["합치기 화면을 고치고 싶어", "두 글을 나란히 보여 주고"]
SCRIPT = {
    "오프라인 맞추기 설계 보여 줘": {"call": "change_doc", "args": {"key": KEY, "doc": "design"}},
    "끊긴 동안 쓴 글은 어느 테이블에 쌓여?": {"call": "architecture", "args": {"repo": "notes", "what": "tables", "name": "sync_queue"}},
    "노트 앱 테이블 보여 줘": {"call": "architecture", "args": {"repo": "notes", "what": "tables"}},
    **{t: {"say": "네, 이어서 말씀해 주세요."} for t in (*SAID, *ASK)},
    "이 논의 기록해 줘": {"call": "discussion_notes", "args": {}, "then": {"call": "discussion_record", "args": {
        "token": "$last_dn", "title": "쌓인 글이 많을 때와 되돌리기", "asked": True,
        "consider": [{"text": "합친 뒤 되돌리는 단추를 설계에 더하기", "said": [2]}, {"text": "보내는 순서도 정해야 한다", "said": []}],
        "open": [{"text": "쌓인 글이 많을 때 합치기에 걸리는 시간", "said": [1]}]}}},
    "바뀐 곳은 색으로": {"call": "readback", "args": {"text": "합치기 화면에 두 글을 나란히 보이고 바뀐 곳을 색으로 나타내기", "heard": "$heard"}},
    "됐어, 하지 마": {"call": "readback", "args": {"text": "합치기 화면", "heard": "$heard", "cancel": True}},
    "아니 색 말고 밑줄로": {"call": "readback", "args": {"text": "합치기 화면에 두 글을 나란히 보이고 바뀐 곳에 밑줄 긋기", "heard": "$heard",
                                                 "added": "휴대폰에서는 위아래로 보이기"}},
}


def main(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    res = {"shots": [], "checks": []}
    ok = lambda s: (res["checks"].append(s), print("ok ·", s, flush=True))  # noqa: E731

    with launch(SCRIPT, cps="60") as s, sync_playwright() as p:
        write_atlas(s["tmp"] / "atlas")
        box = s["state"] / "voice-inbox.jsonl"
        rows = lambda: [json.loads(x) for x in box.read_text().splitlines()] if box.exists() else []  # noqa: E731
        br = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])

        def enter(url, w, h, scheme="light"):
            ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=2 if w < 500 else 1.5, color_scheme=scheme, permissions=["microphone"])
            pg = ctx.new_page()
            pg.errors = []
            pg.on("pageerror", lambda e: pg.errors.append(str(e)))
            pg.goto(url)
            pg.click("#talk")
            expect(pg.locator(".line.sys", has_text="연결됨").last).to_be_visible(timeout=20000)
            return pg

        def say(pg, text, wait=".line.bot"):
            n = pg.locator(wait).count() if wait else 0
            pg.fill("#typeInput", text)
            pg.click("#typeSend")
            expect(pg.locator(".line.me", has_text=text).last).to_be_visible(timeout=10000)
            if wait:
                expect(pg.locator(wait).nth(n)).to_be_attached(timeout=15000)
            pg.wait_for_timeout(250)

        def shot(pg, name):
            pg.wait_for_timeout(450)
            pg.screenshot(path=str(out / name))
            res["shots"].append(name)
            over = pg.evaluate("() => document.documentElement.scrollWidth - innerWidth")
            assert over <= 1, f"{name}: 옆으로 {over}px 넘침"

        def readback(pg):
            for t in ASK:
                say(pg, t)
            bots = pg.locator(".line.bot:not(.readback)").count()
            say(pg, "바뀐 곳은 색으로", ".line.readback")
            card = pg.locator(".line.readback").last
            expect(card.locator(".rb-state")).to_have_text("확인을 기다려요")
            expect(pg.locator("#rbBar")).to_be_visible()
            pg.wait_for_timeout(600)
            assert pg.locator(".line.bot:not(.readback)").count() == bots, "되읽기를 말로 했음"
            say(pg, "아니 색 말고 밑줄로", ".line.readback")
            expect(pg.locator(".line.readback.replaced").last.locator(".rb-state")).to_have_text("고쳐서 다시 되읽었어요")
            return pg.locator(".line.readback.waiting")

        # 1) 설계 → 화면 맥락 · 출처
        pg = enter(s["url"], 1280, 800)
        say(pg, "오프라인 맞추기 설계 보여 줘", ".line.doc")
        expect(pg.locator(".line.bot .sources").last).to_contain_text(f"문서 · {KEY} · design", timeout=10000)
        ok("답 아래에 출처(문서 · change · 문서 이름)")
        say(pg, "끊긴 동안 쓴 글은 어느 테이블에 쌓여?", ".line.doc")
        expect(pg.locator(".line.bot .sources").last).to_contain_text("AI 가 쓴 설명 포함", timeout=10000)
        say(pg, "노트 앱 테이블 보여 줘", ".line.doc")
        expect(pg.locator(".line.doc").last.locator("table")).to_contain_text("sync_queue")
        ok("아키텍처 자료: 테이블 표와 설명의 출처(사람 · AI)")
        shot(pg, "01-pc-sources.png")

        # 논의 기록 — 설계를 다시 보며
        say(pg, "오프라인 맞추기 설계 보여 줘", ".line.doc")
        for t in SAID:
            say(pg, t)
        say(pg, "이 논의 기록해 줘", ".line.discussion")
        card = pg.locator(".line.discussion").last
        expect(card).to_contain_text("논의를 기록으로 넘겼어요")
        expect(card.locator(".md-body")).to_contain_text(SAID[0], timeout=10000)
        expect(card.locator(".md-body")).to_contain_text("AI CTO 가 덧붙인 생각")
        [d] = rows()
        assert d["kind"] == "discussion" and d["discussion"]["change"] == KEY and Path(d["discussion"]["file"]).exists()
        shot(pg, "02-pc-discussion.png")
        ok("논의 기록: 카드에 넘긴 내용 · 접수함에 그 change 의 줄과 파일")
        card.locator(".dc-del").click()
        assert Path(d["discussion"]["file"]).exists(), "한 번 눌러 지워짐"
        card.locator(".dc-del").click()
        expect(card).to_contain_text("넘긴 기록을 지웠어요", timeout=10000)
        assert not Path(d["discussion"]["file"]).exists() and rows()[-1]["kind"] == "discussion-removed"
        ok("두 번 눌러 지움 → 파일 지움 · 지웠다는 줄")

        # 2) 되읽기
        card = readback(pg)
        expect(card.locator(".rb-added")).to_contain_text("휴대폰에서는")
        card.locator("summary").click()
        shot(pg, "03-pc-readback.png")
        pg.evaluate("() => document.querySelector('#lines').firstElementChild.scrollIntoView()")
        pg.wait_for_timeout(300)
        pg.click("#rbBar")
        pg.wait_for_timeout(700)
        assert card.evaluate("(n) => { const r = n.getBoundingClientRect(); return r.top >= 0 && r.top < innerHeight }"), "띠를 눌러도 카드로 가지 않음"
        say(pg, "응")
        expect(pg.locator(".line.readback.done .rb-state")).to_contain_text("맡겼어요 · 접수 V-", timeout=10000)
        expect(pg.locator("#rbBar")).to_be_hidden()
        row = rows()[-1]
        texts = [x["text"] for x in row["said"]]
        assert texts[-4:] == [*ASK, "바뀐 곳은 색으로", "아니 색 말고 밑줄로"] and "응" not in texts, texts
        assert row["screen"]["change"] == KEY and row["added"] == "휴대폰에서는 위아래로 보이기" and "휴대폰" not in row["text"], row
        ok("되읽기: 소리 없음 · 카드와 띠 · 고치면 앞 카드가 접힘 · 「응」 → 접수. 줄에 네 마디와 화면")
        shot(pg, "04-pc-delegated.png")

        # 3) 옆 보드에서 다른 카드를 열면
        pg.wait_for_function("() => { const f = window.frames.panel; return f && f.__cb && f.__cb.state.readOk }", timeout=20000)
        n = pg.evaluate("() => window.__screen.sent.length")
        pg.frame(name="panel").evaluate("(k) => { const c = document.querySelector(`[data-key='${k}']`); (c.querySelector('[data-open],button,a') || c).click() }", "notes/add-trash-bin")
        pg.wait_for_timeout(1200)
        sent = pg.evaluate("() => window.__screen.sent")
        print("보고:", n, len(sent), json.dumps(sent[-1], ensure_ascii=False))
        assert len(sent) > n and "notes/add-trash-bin" in json.dumps(sent[-1]), sent[-1]
        ok("옆 보드에서 연 카드를 앞단에 알림")
        assert pg.errors == [], pg.errors
        pg.context.close()

        # 4) 크기 · 밝기
        for name, w, h, scheme in (("05-mobile-light", 390, 844, "light"), ("06-mobile-dark", 390, 844, "dark"), ("07-pc-dark", 1280, 800, "dark")):
            pg = enter(s["url"], w, h, scheme)
            for _ in range(2):  # 앞 흐름의 기록 지우기(두 번 눌러)
                pg.evaluate("() => document.getElementById('clearHistory').click()")
                pg.wait_for_timeout(200)
            pg.wait_for_timeout(600)
            say(pg, "오프라인 맞추기 설계 보여 줘", ".line.doc")
            for t in SAID:
                say(pg, t)
            say(pg, "이 논의 기록해 줘", ".line.discussion")
            pg.locator(".line.discussion").last.scroll_into_view_if_needed()
            shot(pg, f"{name}-discussion.png")
            readback(pg)
            shot(pg, f"{name}-readback.png")
            say(pg, "됐어, 하지 마", None)
            expect(pg.locator(".line.readback").last.locator(".rb-state")).to_have_text("그만뒀어요 — 맡기지 않았어요", timeout=10000)
            expect(pg.locator("#rbBar")).to_be_hidden()
            assert pg.errors == [], pg.errors
            pg.context.close()
        ok("되읽기를 그만두면 카드가 바뀌고 띠가 사라짐")
        ok("390 · 1280, 낮 · 밤: 넘침 없음")

        # 5) 외부 접속
        pg = enter(s["remote"], 1280, 800)
        n = len(rows())
        say(pg, "노트 앱 테이블 보여 줘")
        expect(pg.locator(".line.bot").last).to_contain_text("이 맥", timeout=10000)
        assert pg.locator(".line.doc").count() == 0
        say(pg, "오프라인 맞추기 설계 보여 줘", ".line.doc")
        say(pg, "이 논의 기록해 줘", None)
        pg.wait_for_timeout(1500)
        assert len(rows()) == n and pg.locator(".line.discussion").count() == 0
        ok("외부 접속: 아키텍처 자료 · 논의 기록 거절")
        br.close()
    (out / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
