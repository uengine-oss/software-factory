"""AI CTO 안의 그림 크게 보기(image-carousel) — 대시보드의 pics.js 를 /dash/ 로 그대로 쓴다. fake 엔진 · 예시 자료 · 가짜 드라이브(진짜 장부 · 앞단 · 드라이브는 건드리지 않음).

  voice/.venv/bin/python tests/e2e/pics_flow.py <출력 폴더>

1) 무대의 자세히에서 그림을 누르면 무대 안에서 크게 · 넘기기 · Esc 는 보기만 닫음(자세히 · 무대는 남음) · 방문 기록을 건드리지 않음 · 화면 배율에서도 무대를 채움.
2) 구글 로그인이 없어 드라이브가 그림을 주지 않을 때: 까닭 · 다시 불러오기 · 원본 열기.
"""
import json
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dash_server import VOICE, launch  # noqa: E402

TOOLS = VOICE.parent / "dashboard" / "tools"
KEY = "notes/offline-sync"
SHOW = "([v, f]) => window.__board.openBoard('board:' + JSON.stringify({ filter: f || {}, view: v }), '')"
EFFORT = """import { effortExample } from %s
const l = JSON.stringify(effortExample(Date.now()).snapshot.effort)
process.stdout.write(l.replace(/mockpicture02 [^"\\\\]*/, (m) => m + '\\\\nmockpicture03 03 알림 390.png'))"""
PICS = """import { picture } from %s
process.stdout.write(JSON.stringify(Object.fromEntries(['mockpicture01','mockpicture02','mockpicture03'].map((k) => [k, picture(k, 2000)]))))"""


def node(code: str, name: str) -> str:
    return subprocess.run(["node", "--input-type=module", "-e", code % json.dumps((TOOLS / name).as_uri())], check=True, capture_output=True, text=True).stdout


def main(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    pics = json.loads(node(PICS, "pics.test.mjs"))
    with launch(remote=False) as s, sync_playwright() as p:
        f = s["state"] / "snapshot.json"
        snap = json.loads(f.read_text(encoding="utf-8"))
        snap["effort"], snap["contract"] = json.loads(node(EFFORT, "effort.test.mjs")), "1.44"
        f.write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
        br = p.chromium.launch()
        for signed in (True, False):
            ctx = br.new_context(viewport={"width": 1280, "height": 800}, service_workers="block")

            def drive(route):
                k = next((k for k in pics if k in route.request.url), None)
                route.fulfill(status=200, content_type="image/svg+xml", body=pics[k]) if signed and k else route.fulfill(status=403, body="")

            ctx.route("https://drive.google.com/**", drive)
            pg = ctx.new_page()
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto(s["url"])
            pg.wait_for_function("() => { const f = window.frames.panel; return f && f.__cb && f.__cb.state.readOk }", timeout=20000)
            pg.evaluate(SHOW, ["detail", {"key": KEY}])
            pg.wait_for_function("() => { const f = window.frames.stage; return f && f.__cb && f.__cb.state.open }", timeout=20000)
            fr = pg.frame(name="stage")
            row = fr.locator("#drawer .pic-c")
            row.first.wait_for()
            n = pg.evaluate("history.length")
            row.nth(0).click()
            want = "full" if signed else "bad"
            fr.wait_for_function("(w) => (window.__cb.pics.state() || {}).show === w", arg=want)
            assert fr.locator(".pv-count").text_content().endswith("/ 3")
            if signed:
                pg.keyboard.press("ArrowRight")
                assert fr.evaluate("window.__cb.pics.state().i") == 1
                for z in (1, 0.8, 1.25):
                    fr.evaluate("(z) => window.__cbEmbed.zoom(z)", z)
                    b = fr.evaluate("(() => { const r = document.querySelector('#picView').getBoundingClientRect(), i = document.querySelector('.pv-img').getBoundingClientRect(); return [r.left, r.top, innerWidth - r.right, innerHeight - r.bottom, i.width] })()")
                    assert all(abs(x) < 1.5 for x in b[:4]) and b[4] > 100, (z, b)
                fr.evaluate("window.__cbEmbed.zoom(1)")
            else:
                assert "AI CTO에 회사 구글 계정" in fr.locator(".pv-note").text_content()
                assert fr.locator("[data-pv=again]").is_visible() and fr.locator("[data-pv=source]").is_visible()
            pg.wait_for_timeout(300)
            pg.screenshot(path=str(out / ("aicto-pics.png" if signed else "aicto-pics-no-google.png")))
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(300)
            assert fr.evaluate("[document.querySelector('#picView').open, window.__cb.state.open]") == [False, KEY], "보기만 닫힘"
            assert pg.evaluate("history.length") == n, "바깥 화면의 방문 기록은 그대로"
            assert not errors, errors
            print("ok ·", "그림이 보일 때" if signed else "구글 로그인이 없을 때", flush=True)
            ctx.close()
        br.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
