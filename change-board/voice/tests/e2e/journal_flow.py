"""AI CTO 안의 저널(dashboard-journal-panel) — 대시보드의 journal.js 를 /dash/ 로 그대로 쓴다. fake 엔진 · 예시 자료(진짜 장부 · 앞단 · 드라이브는 건드리지 않음).

  voice/.venv/bin/python tests/e2e/journal_flow.py <출력 폴더>

1) 옆 보드 · 무대 모두 접힌 채 시작하고 보드가 옆으로 넘치지 않음 · 손잡이(좁은 칸) · 띠(넓은 무대)로 엶 · 글을 누르면 그 자세히 · 바깥 방문 기록을 건드리지 않음.
2) (journal-votes-opinions) 모인 반응 · 의견은 보이지만 남기거나 보낼 수 없고 까닭이 보임.
3) 접고 편 것을 저장하지 않아, 같은 브라우저의 대시보드와 섞이지 않음.
"""
import json
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dash_server import VOICE, launch  # noqa: E402

TOOLS = VOICE.parent / "dashboard" / "tools"
SHOW = "([v, f]) => window.__board.openBoard('board:' + JSON.stringify({ filter: f || {}, view: v }), '')"
NEWS = """import { journalExample } from %s
process.stdout.write(JSON.stringify(Object.fromEntries(journalExample(Date.now()).snapshot.changes.map((c) => [c.key, c.news]))))"""
PICS = """import { picture } from %s
process.stdout.write(JSON.stringify(Object.fromEntries([1,2,3,4,5].map((i) => ['mockpicture0' + i, picture('mockpicture0' + i, 800)]))))"""

TALK = """import { talkExample, TALK_HEAD } from %s
process.stdout.write(JSON.stringify(talkExample(Date.now()).talk.map((r) => Object.fromEntries(TALK_HEAD.map((h, i) => [h, r[i]])))))"""


def node(code: str, name: str):
    return json.loads(subprocess.run(["node", "--input-type=module", "-e", code % json.dumps((TOOLS / name).as_uri())], check=True, capture_output=True, text=True).stdout)


def main(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    news, pics = node(NEWS, "journal.test.mjs"), node(PICS, "pics.test.mjs")
    with launch(remote=False) as s, sync_playwright() as p:
        f = s["state"] / "snapshot.json"
        snap = json.loads(f.read_text(encoding="utf-8"))
        for c in snap["changes"]:
            c["news"] = news.get(c["key"]) or {"items": []}
        snap["talk"] = node(TALK, "talk.test.mjs")
        f.write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
        br = p.chromium.launch()
        ctx = br.new_context(viewport={"width": 1680, "height": 900}, service_workers="block")
        ctx.route("https://drive.google.com/**", lambda r: r.fulfill(status=200, content_type="image/svg+xml", body=next((v for k, v in pics.items() if k in r.request.url), "")))
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(s["url"])
        pg.wait_for_function("() => { const f = window.frames.panel; return f && f.__cb && f.__cb.state.readOk }", timeout=20000)
        fr = pg.frame(name="panel")
        rail = fr.locator("#journalOpen")
        rail.wait_for()
        fits = "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
        assert fr.evaluate("window.__cb.journal.state().open") is False and fr.evaluate(fits)
        pg.screenshot(path=str(out / "aicto-journal-fold.png"))
        n = pg.evaluate("history.length")
        rail.click()
        fr.wait_for_function("window.__cb.journal.state().open")
        pg.wait_for_timeout(400)
        assert fr.locator(".jr-post").count() > 5 and fr.evaluate(fits)
        pg.screenshot(path=str(out / "aicto-journal-open.png"))
        shots = fr.locator(".jr-post[data-kind=shots]", has=fr.locator('[data-vote=up][aria-label="좋아요 3"]')).first
        for vote in ("up", "down"):
            b = shots.locator("[data-vote=%s]" % vote)
            assert b.is_disabled() and "AI CTO 화면에서는" in b.get_attribute("title")
        shots.locator("[data-vote=say]").click()
        assert shots.locator(".tk-op").count() == 3 and "서준" in shots.locator(".tk-op").first.text_content()
        assert shots.locator("textarea").is_disabled() and shots.locator("[data-talk-say]").is_disabled() and "대시보드에서 남겨 주세요" in shots.locator(".tk-write").text_content()
        assert fr.locator("[data-talk-send], [data-talk-hand]").count() == 0, "여기서는 보내지 못한다"
        shots.locator(".tk-write").scroll_into_view_if_needed()
        pg.screenshot(path=str(out / "aicto-journal-talk.png"))
        fr.locator("#journalClose").click()
        fr.wait_for_function("!window.__cb.journal.state().open")
        assert pg.evaluate("history.length") == n, "바깥 화면의 방문 기록은 그대로"
        # 무대 — 넓으면 띠로 접혀 있고, 글을 누르면 그 무대의 자세히
        pg.evaluate(SHOW, ["kanban", {}])
        pg.wait_for_function("() => { const f = window.frames.stage; return f && f.__cb && f.__cb.state.readOk }", timeout=20000)
        st = pg.frame(name="stage")
        st.locator("#journalOpen").wait_for()
        assert st.evaluate("window.__cb.journal.state().open") is False and st.evaluate(fits)
        st.locator("#journalOpen").click()
        st.locator(".jr-post[data-kind=shots]").first.wait_for()
        pg.wait_for_timeout(500)  # 옆에서 나오는 움직임이 끝난 뒤
        post = st.evaluate("() => { const id = document.querySelector('.jr-post[data-kind=shots]').getAttribute('data-journal'); return [id.split(':')[1], window.__cbEmbed.things().items.filter((x) => x.k === 'text' || x.k === 'pic').map((x) => x.c)] }")
        assert post[0] in post[1], post  # 저널 글 위에 판서하면 그 change 를 안다(marks.js)
        st.locator(".jr-post[data-kind=shots] .jr-go").first.click()
        st.wait_for_function("window.__cb.state.open")
        pg.wait_for_timeout(300)
        pg.screenshot(path=str(out / "aicto-journal-stage.png"))
        assert fr.evaluate("JSON.parse(localStorage.getItem('change-board-journal')).fold") is False, "펴고 접은 것을 저장하지 않음"
        assert not errors, errors
        print("ok · AI CTO 옆 보드 · 무대의 저널", flush=True)
        br.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
