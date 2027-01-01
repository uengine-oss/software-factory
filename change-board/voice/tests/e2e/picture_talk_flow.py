"""띄운 그림을 함께 보기 — 화면 시험(change aicto-sees-open-picture). fake 엔진 · 지어낸 주문 앱 시안 · 임시 장부(진짜 장부 · 드라이브 · 엔진은 건드리지 않음).

  voice/.venv/bin/python tests/e2e/picture_talk_flow.py <출력 폴더>

1) PC 1280: 옆 보드의 자세히에서 시안을 띄우고 「내가 띄운 거 보여?」 → 본다고 답함 · 넘기면 그 그림 · 빠르게 넘기면 머문 것만 · 대화 전에는 본다고 하지 않음
2) 말로: 「시안 보여 줘」 → 그림 보기 · 「다음 장」 · 「닫아 줘」 · 시안이 없는 change 는 없다고 말함(구조 그림을 띄우지 않음)
3) 고칠 점: 되읽기 카드의 「함께 넘기는 그림」 · 접수 줄의 pictures
4) 비공개 저장소의 그림 · 구글 로그인이 없는 브라우저(앞단이 원본을 찾아 줌) · 음성 입력 · 밖에서 접속
5) 휴대폰 390 낮 · 밤, PC 1280 밤: 말로 띄우기 · 상태 줄이 넘치지 않음
"""
import json
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dash_server import VOICE, launch  # noqa: E402
from fixtures.pictures_fixture import MOCKS, write_pictures  # noqa: E402

TOOLS = VOICE.parent / "dashboard" / "tools"
KEY, BARE = "notes/offline-sync", "notes/add-trash-bin"
EFFORT = """import { effortExample } from %s
process.stdout.write(JSON.stringify(effortExample(Date.now()).snapshot.effort))"""
USAGE = {"input_tokens": 2100, "output_tokens": 90, "input_token_details": {"text_tokens": 600, "audio_tokens": 0, "image_tokens": 1500}, "output_token_details": {"text_tokens": 30, "audio_tokens": 60}}
SCRIPT = {
    "내가 띄운 거 보여?": {"look": True},
    "시안 보여 줘": {"call": "show_picture", "args": {}},
    "그 작업 시안 띄워 줘": {"call": "show_picture", "args": {"key": KEY}},
    "다음 장": {"call": "show_picture", "args": {"move": "next"}},
    "그림 닫고, 그 작업 시안 띄워 줘": {"call": "show_picture", "args": {"move": "close"}, "then": {"call": "show_picture", "args": {"key": KEY}}},
    "그림 닫아 줘": {"call": "show_picture", "args": {"move": "close"}},
    "출고 승인 단추를 더 크게 하고 왼쪽으로 옮겨 줘": {"call": "readback", "args": {"text": f"{KEY} 「02 주문 자세히」 시안 — 출고 승인 단추를 더 크게, 왼쪽으로 옮기기", "heard": "$heard"}},
}


def prepare(s, small=()):
    """시안 석 장을 대시보드 자료(스냅숏)와 장부(effort.json)에 함께 적는다."""
    f = s["state"] / "snapshot.json"
    snap = json.loads(f.read_text(encoding="utf-8"))
    code = EFFORT % json.dumps((TOOLS / "effort.test.mjs").as_uri())
    eff = json.loads(subprocess.run(["node", "--input-type=module", "-e", code], check=True, capture_output=True, text=True).stdout)
    row = next(r for r in eff if r["key"] == KEY)
    row["시안"] = row["시안"].split("mockpicture01")[0] + "\n".join(f"{i} {n}" for i, n in MOCKS)
    snap["effort"], snap["contract"] = eff, "1.44"
    f.write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
    return write_pictures(s["state"], s["tmp"] / "pics", key=KEY, small=small)


def main(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    checks = []
    ok = lambda s: (checks.append(s), print("ok ·", s, flush=True))  # noqa: E731
    pics = out / "source"
    with launch(SCRIPT, cps="60", extra_env={"VOICE_PICTURE_SOURCE": str(pics), "VOICE_FAKE_USAGE": json.dumps(USAGE)}) as s, sync_playwright() as p:
        prepare(s)
        write_pictures(s["state"], pics, key=KEY)
        box = s["state"] / "voice-inbox.jsonl"
        rows = lambda: [json.loads(x) for x in box.read_text().splitlines()] if box.exists() else []  # noqa: E731
        br = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
        errors = []

        def enter(url, w=1280, h=800, scheme="light", signed=True, connect=True):
            ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=2 if w < 500 else 1.5, color_scheme=scheme, permissions=["microphone"], service_workers="block", has_touch=w < 500)

            def drive(route):
                f = next((pics / f"{i}.png" for i, _ in MOCKS if i in route.request.url), None)
                route.fulfill(status=200, content_type="image/png", body=f.read_bytes()) if signed and f else route.fulfill(status=403, body="")

            ctx.route("https://drive.google.com/**", drive)
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto(url)
            pg.wait_for_function("() => { const f = window.frames.panel; return f && f.__cb && f.__cb.state.readOk }", timeout=30000)
            if connect:
                pg.click("#talk")
                expect(pg.locator(".line.sys", has_text="연결됨").last).to_be_visible(timeout=20000)
            return pg

        def say(pg, text, bot=True):
            n = pg.locator(".line.bot").count()
            pg.fill("#typeInput", text)
            pg.click("#typeSend")
            if bot:
                expect(pg.locator(".line.bot")).to_have_count(n + 1, timeout=20000)
                return pg.locator(".line.bot").last.inner_text()

        def shot(pg, name):
            pg.wait_for_timeout(500)
            pg.screenshot(path=str(out / name))
            over = pg.evaluate("() => document.documentElement.scrollWidth - innerWidth")
            assert over <= 1, f"{name}: 옆으로 {over}px 넘침"

        def see(fr, state, text=None):
            loc = fr.locator("#picView .pv-see")
            expect(loc).to_have_attribute("data-see", state, timeout=12000)
            if text:
                expect(loc).to_contain_text(text)
            assert fr.evaluate("() => { const n = document.querySelector('#picView .pv-see'); return n.scrollWidth <= n.clientWidth + 1 }"), "상태 줄이 넘침"

        # 1) 옆 보드에서 띄우기
        pg = enter(s["url"], connect=False)
        fr = pg.frame(name="panel")
        fr.evaluate("(k) => window.__cb.open(k)", KEY)
        row = fr.locator("#drawer .pic-c[data-pic=mockpicture01]").first
        row.wait_for()
        row.click()
        see(fr, "no", "대화를 시작하면")
        pg.click("#talk")
        expect(pg.locator(".line.sys", has_text="연결됨").last).to_be_visible(timeout=20000)
        see(fr, "seen", "보고 있어요")
        ok("대화 전에는 못 본다고 하고, 연결하면 떠 있던 그림을 본다")
        assert "보고 있어요. 1440×900" in say(pg, "내가 띄운 거 보여?")
        shot(pg, "01-pc-seen.png")
        ok("「내가 띄운 거 보여?」에 본다고 답함")
        fr.locator("#picView .pv-next").click()
        see(fr, "seen")
        fr.evaluate("() => { document.querySelector('#picView .pv-next').click(); document.querySelector('#picView .pv-next').click(); document.querySelector('#picView .pv-next').click() }")
        see(fr, "seen")
        assert fr.evaluate("() => window.__cb.pics.state().i") == 1
        ok("넘기면 그 그림을 보고, 이미 본 그림으로 돌아와도 곧바로 본다")
        pg.click("#costChip")
        expect(pg.locator("#costRows")).to_contain_text("그림 입력")
        pg.wait_for_timeout(300)
        pg.screenshot(path=str(out / "02-pc-cost.png"))
        pg.keyboard.press("Escape")
        pg.click("#costChip")
        ok("비용 창에 그림 입력 토큰과 비용")

        # 3) 고칠 점
        say(pg, "출고 승인 단추를 더 크게 하고 왼쪽으로 옮겨 줘")
        card = pg.locator(".line.readback").last
        expect(card.locator(".rb-pics")).to_contain_text("02 주문 자세히")
        shot(pg, "03-pc-readback.png")
        say(pg, "응")
        row = rows()[-1]
        assert [(x["name"], x["change"], x["at"]) for x in row["pictures"]] == [("01 주문 목록", KEY, 1), ("02 주문 자세히", KEY, 2)], row  # 넘기지 않은 말들을 할 때 본 차례로
        assert row["said"][-1]["pic"] == "02 주문 자세히", row
        ok("되읽기 카드와 접수 줄에 어느 그림인지 남음")

        # 2) 말로 넘기고 닫고 다시 띄우기
        assert "이 그림이 마지막" not in say(pg, "다음 장")
        assert fr.evaluate("() => window.__cb.pics.state().i") == 2
        see(fr, "seen")
        assert "마지막" in say(pg, "다음 장")
        say(pg, "그림 닫아 줘")
        fr.wait_for_function("() => !window.__cb.pics.state()")
        t = say(pg, "내가 띄운 거 보여?")
        assert "없어요" in t, t
        assert "화면 시안" in say(pg, "시안 보여 줘")
        fr.wait_for_function("() => window.__cb.pics.state() && window.__cb.pics.state().i === 0")
        see(fr, "seen")
        shot(pg, "04-pc-by-voice.png")
        ok("말로 넘기기 · 닫기 · 띄우기(고른 change 의 시안)")
        say(pg, "다음 장")
        fr.wait_for_function("() => window.__cb.pics.state().i === 1")
        assert "화면 시안" in say(pg, "그림 닫고, 그 작업 시안 띄워 줘")  # 닫은 결과를 받은 뒤 이어서 띄움
        fr.wait_for_function("() => window.__cb.pics.state() && window.__cb.pics.state().i === 0")
        see(fr, "seen")
        ok("「그림 닫고, 그 작업 시안 띄워 줘」를 끝까지 함")
        # 무대에서 — 시안이 없는 change
        fr.evaluate("() => window.__cb.pics.close()")
        plans = pg.locator(".line.doc").count()
        pg.evaluate("(k) => fetch('api/context', { method: 'POST', headers: { 'X-Voice-Key': localStorage.getItem('voice-key') || '', 'Content-Type': 'application/json' }, body: JSON.stringify({ key: k }) }).then((r) => r.status)", BARE)
        fr.evaluate("(k) => window.__cb.open(k)", BARE)
        pg.wait_for_timeout(600)
        t = say(pg, "시안 보여 줘")
        assert "화면 시안이 없어요" in t, t
        assert fr.evaluate("() => window.__cb.pics.state()") is None and pg.locator(".line.doc").count() == plans
        ok("시안이 없으면 없다고 말하고 다른 그림을 띄우지 않음")
        # 무대를 열어 둔 채 말로 띄우면 무대 안에
        pg.evaluate("([v, f]) => window.__board.openBoard('board:' + JSON.stringify({ filter: f, view: v }), '')", ["kanban", {}])
        pg.wait_for_function("() => { const f = window.frames.stage; return f && f.__cb && f.__cb.state.readOk }", timeout=30000)
        st = pg.frame(name="stage")
        say(pg, "그 작업 시안 띄워 줘")
        see(st, "seen")
        shot(pg, "05-pc-stage.png")
        pg.evaluate("() => window.__board.close(true)")
        pg.wait_for_timeout(700)
        assert st.evaluate("() => window.__cb.pics.state()") is None
        t = say(pg, "내가 띄운 거 보여?")
        assert "없어요" in t, t
        ok("무대가 열려 있으면 무대 안에 띄우고, 무대를 닫으면 그림도 닫힌 것으로 안다")
        # 장부에 없는 그림
        fr.evaluate("(k) => window.__cb.open(k)", KEY)
        fr.evaluate("() => window.__cb.pics.openList([{ id: 'strangerpic01', name: '모르는 그림' }], 0)")
        see(fr, "no", "어느 작업의 그림인지 몰라")
        assert "못 봤어요" in say(pg, "내가 띄운 거 보여?")
        shot(pg, "06-pc-not-seen.png")
        ok("장부에 없는 그림은 보내지 않고 까닭을 화면과 말로 알림")
        pg.context.close()

        # 구글 로그인이 없는 브라우저 — 앞단이 원본을 찾아 준다
        pg = enter(s["url"], signed=False)
        say(pg, "그 작업 시안 띄워 줘")
        fr = pg.frame(name="panel")
        fr.wait_for_function("() => { const x = window.__cb.pics.state(); return x && x.show === 'full' }", timeout=20000)
        assert fr.evaluate("() => document.querySelector('#picView .pv-img').src.startsWith('blob:')")
        see(fr, "seen")
        fr.wait_for_function("() => { const n = [...document.querySelectorAll('#picView .pv-t img')]; return n.length === 3 && n.every((x) => x.complete && x.naturalWidth) }", timeout=20000)  # 아래 작은 그림 줄도 깨지지 않음
        shot(pg, "07-pc-no-login.png")
        ok("구글 로그인이 없어도 큰 그림이 보임")
        pg.context.close()

        # 음성 입력 — 이름만
        pg = enter(s["url"], connect=False)
        pg.evaluate("() => fetch('api/mode', { method: 'POST', headers: { 'X-Voice-Key': localStorage.getItem('voice-key') || '', 'Content-Type': 'application/json' }, body: JSON.stringify({ mode: 'dictation' }) })")
        pg.reload()
        pg.wait_for_function("() => { const f = window.frames.panel; return f && f.__cb && f.__cb.state.readOk }", timeout=30000)
        fr = pg.frame(name="panel")
        fr.evaluate("(k) => window.__cb.open(k)", KEY)
        fr.locator("#drawer .pic-c[data-pic=mockpicture01]").first.click()
        pg.fill("#typeInput", "이 제목을 왼쪽으로")
        pg.click("#typeSend")
        see(fr, "no", "음성 입력에서는")
        shot(pg, "08-pc-dictation.png")
        pg.fill("#typeInput", "글자도 크게")
        pg.click("#typeSend")
        pg.wait_for_timeout(1200)
        row = rows()[-1]
        assert row.get("raw") and row["pictures"][0]["name"] == "01 주문 목록", row
        ok("음성 입력: 그림은 보내지 않고 어느 그림인지만 줄에 남음")
        pg.context.close()

        # 밖에서 접속
        pg = enter(s["remote"])
        fr = pg.frame(name="panel")
        fr.evaluate("(k) => window.__cb.open(k)", KEY)
        fr.locator("#drawer .pic-c[data-pic=mockpicture01]").first.click()
        see(fr, "no", "밖에서 접속한 화면")
        ok("밖에서 접속한 화면의 그림은 보내지 않음")
        pg.context.close()

        # 5) 휴대폰
        for scheme, w, h in (("dark", 390, 844), ("light", 390, 844), ("dark", 1280, 800)):
            pg = enter(s["url"], w, h, scheme, connect=False)  # 앞에서 음성 입력으로 바꿔 두었다
            pg.evaluate("() => fetch('api/mode', { method: 'POST', headers: { 'X-Voice-Key': localStorage.getItem('voice-key') || '', 'Content-Type': 'application/json' }, body: JSON.stringify({ mode: 'realtime' }) })")
            pg.reload()
            pg.wait_for_function("() => { const f = window.frames.panel; return f && f.__cb }", timeout=30000)
            pg.click("#talk")
            expect(pg.locator(".line.sys", has_text="연결됨").last).to_be_visible(timeout=20000)
            say(pg, "그 작업 시안 띄워 줘")
            pg.wait_for_function("() => window.__pictures.now", timeout=20000)
            name = pg.evaluate("() => window.__pictures.where()")
            see(pg.frame(name=name), "seen")
            shot(pg, f"09-{'phone' if w < 500 else 'pc'}-{scheme}.png")
            pg.context.close()
        ok("휴대폰 390 밝음 · 어두움, PC 1280 어두움: 말로 띄우기 · 상태 줄")
        br.close()
        assert not errors, errors
    (out / "result.json").write_text(json.dumps({"checks": checks}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(checks)}개 확인")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
