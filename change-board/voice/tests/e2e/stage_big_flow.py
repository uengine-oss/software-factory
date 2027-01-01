"""그림 무대 「전체 화면」 화면 시험(V-1219-11) — fake 엔진 앞단을 띄우고 Playwright(Chromium, 가짜 마이크)로 붙는다.

  voice/.venv/bin/python tests/e2e/stage_big_flow.py <출력 폴더>
  (무거운 시험이라 .claude/tools/reclock.sh run voice-stage-big -- … 로 감싸 돌린다)

흐름
 1) PC 1280 낮 · 단추: 「voice-front 구조 그림으로 설명해 줘」 → 설명 1단계 중 무대 머리의 「전체 화면」 → 브라우저 전체 화면 +
    그림만 화면 가득(머리 · 대화 · 입력 줄 없음 · 아래 작은 자막 · 오른쪽 아래 작은 단추 묶음). 보기 영역 · 맞춤 배율 · 맞춤 때 그림이
    차지하는 몫을 원래와 견줌 → 확대 · 끌기 → 강조가 다음 단계로 이어짐 → Esc 로 원래대로(전체 화면도 끝) → 같은 설명이 원래 무대에서 끝까지.
 2) PC 1280 낮 · 말: 다시 설명 → 2단계 중 「크게 보여 줘」(글 — fake 엔진의 대본이 stage_view(full) 을 부름 = 정해 둔 모델의 판단)
    → 창 가득(전체 화면 아님 — 사람의 누름이 아님) · 같은 계획 번호로 끊긴 단계부터 다시 강조 → 「원래대로 보여 줘」(전체 화면 보기에선 입력 칸이
    없어 숨은 입력 칸에 넣어 보냄 — 사람의 말 대신) → 원래대로 · 이어서 끝까지. 설명 말풍선은 하나(이어도 새로 생기지 않음).
 3) PC 1280 밤: 끝난 설명의 점을 눌러 다시 본 채 전체 화면 보기(단추) 사진.
 4) 휴대폰 390 낮(단추) · 휴대폰 390 밤(말 — 「크게 보여 줘」 · 「원래대로 보여 줘」) · 휴대폰 가로 844×390(말로 켜고 Esc 로 끔) — 사진 · 수치 · 옆 넘침.
fake 엔진은 소리가 없어 단계 길이를 글자 수로 짐작한다(VOICE_FAKE_CPS). 임시 장부 폴더만 쓰고 끝나면 지운다(진짜 <상태 폴더> 는
건드리지 않음). 결과는 <출력 폴더>/result.json 과 사진(big-*.png)만 남긴다.
"""
import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import re

from playwright.sync_api import expect, sync_playwright

VOICE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(VOICE / "tests"))
sys.path.insert(0, str(VOICE))
from fixtures.fixture_repos import write_repos  # noqa: E402

FIXTURE = VOICE / "tests" / "fixtures" / "state"
KEY = "e2e-key-" + os.urandom(4).hex()
# 흐린(투명도 < 1) 요소 수 — 짚지 않는 요소를 흐리게 하지 않으므로 늘 0 이어야 한다(V-1220-no-dim)
DIMJS = "() => [...document.querySelectorAll('#stage svg g.node, #stage svg g.cluster, #stage svg g.edgeLabel, #stage svg .edgePath, #stage svg g.message, #stage svg text.messageText')].filter(e => parseFloat(getComputedStyle(e).opacity) < 1).length"
ASK = "voice-front 구조 그림으로 설명해 줘"
BIG = re.compile(r"(^|\s)stage-big(\s|$)")  # .app 의 다른 클래스(has-board · connected …)와 상관없이


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def main(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="voice-stage-big-"))
    state = tmp / "state"
    shutil.copytree(FIXTURE, state)
    repos = write_repos(tmp / "repos.json")
    port, say_port = free_port(), free_port()
    env = {**os.environ, "CHANGEBOARD_STATE_DIR": str(state), "VOICE_ACCESS_KEY": KEY, "VOICE_LOCAL_ONLY": "0", "VOICE_ENGINE": "fake",
           "VOICE_PORT": str(port), "VOICE_SAY_PORT": str(say_port), "CHANGEBOARD_REPOS": str(repos),
           "VOICE_FAKE_CPS": os.environ.get("VOICE_FAKE_CPS", "4")}  # 한 단계 몇 초 — 그 사이에 누르고 말함
    for k in ("VOICE_ALLOWED_LOGINS", "VOICE_LOG_DIR", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"):
        env.pop(k, None)
    env["VOICE_DEFAULT_MODE"] = "realtime"  # 실시간 대화 화면 시험(local-dictation 뒤 처음 기본은 음성 입력) — 음성 입력은 끝에서 따로 봄
    from voicefront.fake import DEFAULT_SCRIPT

    script = dict(DEFAULT_SCRIPT, **{"칸반 보여 줘": {"call": "show_board", "args": {"view": "kanban"}}})  # 보드 무대(BoardStage)도 전체 화면
    (tmp / "script.json").write_text(json.dumps(script, ensure_ascii=False), encoding="utf-8")
    env["VOICE_FAKE_SCRIPT"] = str(tmp / "script.json")
    log = open(tmp / "server.log", "w")
    srv = subprocess.Popen([str(VOICE / "bin" / "voice-front")], env=env, stdout=log, stderr=subprocess.STDOUT)
    results = {"engine": "fake", "shots": [], "checks": [], "metrics": {}, "steps": {}}
    page = None

    def shot(pg, name):
        pg.screenshot(path=str(out / name))
        results["shots"].append(name)

    def stats(pg):
        return pg.evaluate("() => window.__stage.stats()")

    def metrics(pg):
        """보기 영역 · 맞춤 배율(지금 보기 영역으로 다시 잼) · 화면 크기 · 보이는 것."""
        m = pg.evaluate("""() => { const s = window.__stage; const k = s.fitScale(); const st = s.stats();
            const vis = (sel) => { const e = document.querySelector(sel); return !!e && e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden'; };
            const r = (sel) => { const e = document.querySelector(sel); if (!e) return null; const b = e.getBoundingClientRect(); return {x: b.x, y: b.y, w: b.width, h: b.height}; };
            return { big: st.big, fullscreen: st.fullscreen, turnHint: st.turnHint, view: st.view, svg: st.svg, fitK: k, cam: st.cam, step: st.step,
              viewport: {w: innerWidth, h: innerHeight}, scrollW: document.documentElement.scrollWidth,
              shown: {top: vis('.brand') || vis('#infoBtn'), log: vis('.log'), input: vis('#typeInput'), send: vis('#typeSend'), talk: vis('#talk'), mute: vis('#mute'),
                      state: vis('#state .dot'), caption: vis('#stageCaption'), bar: vis('.stage-bar'), close: vis('#stageClose'), dots: vis('#stageSteps')},
              dock: r('.dock .typebar'), caption: r('#stageCaption'), viewRect: r('#stageView') }; }""")
        m["area"] = round(m["view"]["w"] * m["view"]["h"] / (m["viewport"]["w"] * m["viewport"]["h"]), 3)
        return m

    def svg_fill(pg):
        """맞춤 뒤 그림(SVG)이 보기 영역을 차지하는 몫 — 실제 화면 좌표."""
        return pg.evaluate("""() => { const v = document.querySelector('#stageView').getBoundingClientRect();
            const g = document.querySelector('#stageCanvas svg').getBoundingClientRect();
            return { w: g.width / v.width, h: g.height / v.height, svgW: g.width, svgH: g.height }; }""")

    def connect(pg):
        pg.goto(f"http://127.0.0.1:{port}/#k={KEY}")
        expect(pg.locator("#who")).to_have_text("접속 키로 들어옴", timeout=10000)
        pg.click("#talk")
        expect(pg.locator(".line.sys", has_text="연결됨")).to_be_visible(timeout=15000)

    def type_text(pg, text):
        pg.fill("#typeInput", text)
        pg.click("#typeSend")

    def say_hidden(pg, text):
        # 전체 화면 보기에선 입력 줄이 없다 — 사람의 말 대신 숨은 입력 칸에 넣어 보낸다(같은 엔진 길: send-text)
        pg.evaluate("(t) => { const i = document.getElementById('typeInput'); i.value = t; document.getElementById('typeForm').requestSubmit(); }", text)

    def wait_step(pg, cond, timeout=40):
        deadline = time.time() + timeout
        while time.time() < deadline:
            st = stats(pg)
            if cond(st):
                return st
            pg.wait_for_timeout(60)
        raise AssertionError(f"기다린 단계가 오지 않음: {stats(pg)['step']} {stats(pg)['plan']}")

    def on_now(pg):
        st = stats(pg)
        return {"step": st["step"], "on": st["on"], "dim": pg.evaluate(DIMJS), "k": round(st["cam"]["k"], 3),
                "caption": pg.locator("#stageCaption").inner_text(), "big": st["big"]}

    def badge_check(pg, label):
        """「외부 열림」 보안 표시 — 외부 접속이 열려 있으면(remote.js 가 hidden 을 끔) 전체 화면 보기에서도 보여야 한다.
        이 시험은 ngrok 없이 표시만 켜서(remote.js 와 같은 속성) 자리만 본다 — 실제 열기 · 닫기는 tunnel_flow.py."""
        r = pg.evaluate("""() => { const b = document.getElementById('tunnelBadge'); b.hidden = false;
            const rect = (e) => { const x = e.getBoundingClientRect(); return {x: x.x, y: x.y, w: x.width, h: x.height}; };
            const out = { badge: rect(b), dock: rect(document.querySelector('.dock .typebar')), view: rect(document.getElementById('stageView')),
                          cap: getComputedStyle(document.getElementById('stageCaption')).paddingRight, vw: innerWidth, vh: innerHeight,
                          shown: b.getClientRects().length > 0 && getComputedStyle(b).visibility !== 'hidden' };
            b.hidden = true; return out; }""")
        b, d, v = r["badge"], r["dock"], r["view"]
        assert r["shown"] and b["w"] > 20 and b["x"] >= 0 and b["y"] + b["h"] <= r["vh"] + 1, (label, r)
        assert b["x"] + b["w"] <= d["x"] + 1, (label, "표시가 작은 단추 묶음과 겹침", r)
        assert b["y"] >= v["y"] + v["h"] - 6, (label, "표시가 그림을 가림", r)
        assert r["vw"] - float(r["cap"].rstrip("px")) <= b["x"] + 1, (label, "자막이 표시 자리까지 옴", r)
        return r

    def assert_big_layout(pg, m, label):
        s = m["shown"]
        assert not s["top"] and not s["log"] and not s["input"] and not s["send"], (label, s)  # 머리 · 대화 · 입력 줄 걷음
        assert s["talk"] and s["mute"] and s["state"] and s["caption"] and s["bar"] and s["dots"] and not s["close"], (label, s)
        assert m["scrollW"] <= m["viewport"]["w"] + 1, (label, "옆으로 넘침", m["scrollW"])
        d, vw, vh = m["dock"], m["viewport"]["w"], m["viewport"]["h"]
        assert d["x"] >= 0 and d["x"] + d["w"] <= vw + 1 and d["y"] + d["h"] <= vh + 1, (label, "작은 단추 묶음이 화면 밖", d)
        c = m["caption"]
        assert c["y"] + 4 >= m["viewRect"]["y"] + m["viewRect"]["h"], (label, "자막이 그림 아래가 아님", c, m["viewRect"])
        assert d["y"] >= m["viewRect"]["y"] + m["viewRect"]["h"] - 6, (label, "작은 단추 묶음이 그림을 가림", d, m["viewRect"])

    try:
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                break
            except OSError:
                time.sleep(0.2)
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])

            # ---- 1) PC 1280 낮 · 단추 ------------------------------------------------------------------
            ctx = browser.new_context(viewport={"width": 1280, "height": 800}, color_scheme="light", permissions=["microphone"])
            page = ctx.new_page()
            connect(page)
            expect(page.locator("#stageBig")).to_be_hidden()  # 무대가 닫혀 있으면 단추도 없음(무대 머리에 있음)
            type_text(page, ASK)
            expect(page.locator("#stage")).to_be_visible(timeout=15000)
            expect(page.locator("#stageBig")).to_be_visible()
            expect(page.locator("#stageBig")).to_have_attribute("aria-label", "전체 화면")
            expect(page.locator("#stageBig .lbl")).to_have_text("전체 화면")  # 무대 머리 단추 이름
            expect(page.locator(".line.doc .wide-btn").first).to_have_text("크게 보기")  # 말풍선 그림의 「크게 보기」(무대로 열기)는 그대로
            st0 = wait_step(page, lambda s: s["step"] == 0 and s["steps"][0]["applied"])
            pid = st0["plan"]["id"]
            normal = metrics(page)
            page.click("#stageBig")
            expect(page.locator(".app")).to_have_class(BIG, timeout=3000)
            page.wait_for_timeout(900)
            big = metrics(page)
            assert big["big"] in ("fullscreen", "window"), big["big"]
            results["metrics"]["pc1280_button"] = {"normal": {k: normal[k] for k in ("view", "fitK", "area")},
                                                   "big": {k: big[k] for k in ("view", "fitK", "area", "big", "fullscreen")}}
            assert_big_layout(page, big, "pc1280 단추")
            bd = badge_check(page, "pc1280")
            results["checks"].append(f"전체 화면 보기에서도 「외부 열림」 보안 표시가 오른쪽 아래(작은 단추 묶음 왼쪽 {int(bd['badge']['x'])},{int(bd['badge']['y'])})에 보임 · 자막은 그 자리를 비움(표시만 켜서 본 자리 — 실제 열기는 tunnel_flow)")
            assert big["area"] >= 0.8 and big["fitK"] >= normal["fitK"] * 1.25, (normal, big)
            assert not big["turnHint"]  # PC · 가로 — 「가로로 돌리면」 안내 없음
            expect(page.locator("#stageBig")).to_have_attribute("aria-pressed", "true")
            expect(page.locator("#stageBig")).to_have_attribute("aria-label", "원래대로")
            results["checks"].append(
                f"PC 1280 단추 → {'브라우저 전체 화면' if big['fullscreen'] else '창 가득(전체 화면 거절)'} · 머리 · 대화 · 입력 줄 없음 · 작은 자막 · "
                f"작은 단추(상태 점 · 마이크 끄기 · 끊기) · 보기 영역 {normal['view']['w']}×{normal['view']['h']}(화면의 {normal['area']:.0%}) → "
                f"{big['view']['w']}×{big['view']['h']}({big['area']:.0%}) · 맞춤 배율 {normal['fitK']:.3f} → {big['fitK']:.3f}({big['fitK'] / normal['fitK']:.2f}배)")
            # 맞춤 — 그림이 화면을 채움(실제 화면 좌표)
            page.click("#stageFit")
            page.wait_for_timeout(850)
            fill = svg_fill(page)
            results["metrics"]["pc1280_button"]["fit_fill"] = fill
            assert max(fill["w"], fill["h"]) >= 0.9, fill
            results["checks"].append(f"전체 화면 보기에서 맞춤 — 그림 {int(fill['svgW'])}×{int(fill['svgH'])}px · 보기 영역의 폭 {fill['w']:.0%} · 높이 {fill['h']:.0%}")
            # 확대 · 끌기는 그대로
            k0 = stats(page)["cam"]["k"]
            page.click("#stageZoomIn")
            v = page.locator("#stageView").bounding_box()
            x0 = stats(page)["cam"]["x"]
            page.mouse.move(v["x"] + v["width"] / 2, v["y"] + v["height"] / 2)
            page.mouse.down()
            page.mouse.move(v["x"] + v["width"] / 2 + 140, v["y"] + v["height"] / 2 + 30, steps=8)
            page.mouse.up()
            k1, x1 = stats(page)["cam"]["k"], stats(page)["cam"]["x"]
            assert k1 > k0 * 1.2 and abs(x1 - x0) > 100, (k0, k1, x0, x1)
            results["checks"].append(f"전체 화면 보기에서 확대 {k0:.2f}→{k1:.2f}배 · 끌기 {int(x1 - x0)}px")
            # 강조가 다음 단계로 이어짐(전체 화면 보기 안에서)
            st1 = wait_step(page, lambda s: s["step"] >= 1 and s["steps"][s["step"]]["applied"])
            page.wait_for_timeout(800)
            row = on_now(page)
            assert row["big"] and row["on"] > 0 and row["dim"] == 0 and row["k"] >= big["fitK"] * 0.99, row
            assert page.locator("#stageCaption").get_attribute("data-step") == f"{st1['step'] + 1} / 4"
            results["steps"]["pc1280_button_big"] = row
            shot(page, "big-01-pc-1280-button-step.png")
            results["checks"].append(f"전체 화면 보기 중 강조 계속 — {row['step'] + 1}단계 강조 요소 {row['on']} · 흐림 {row['dim']}(0 이어야 함) · 배율 {row['k']} · 자막 「{row['caption'][:24]}…」")
            # Esc 로 원래대로
            page.keyboard.press("Escape")
            page.wait_for_timeout(700)
            esc_ok = not stats(page)["big"]
            if not esc_ok:  # (headless 에서 브라우저 전체 화면의 Esc 가 페이지까지 오지 않는 경우) — 단추로
                results["checks"].append("주의: Esc 가 이 헤드리스 브라우저의 전체 화면에 닿지 않아 단추로 돌아옴")
                page.click("#stageBig")
            expect(page.locator(".app")).not_to_have_class(BIG)
            back = metrics(page)
            assert back["shown"]["top"] and back["shown"]["log"] and back["shown"]["input"] and not back["fullscreen"], back["shown"]
            assert abs(back["fitK"] - normal["fitK"]) < 0.02, (back["fitK"], normal["fitK"])
            results["checks"].append(f"{'Esc' if esc_ok else '단추'} → 원래대로(전체 화면 끝 · 머리 · 대화 · 입력 줄 다시) · 맞춤 배율 {back['fitK']:.3f}")
            stx = wait_step(page, lambda s: (s["plan"] and s["plan"]["ended"]) or (s["step"] > st1["step"] and s["steps"][s["step"]]["applied"]))
            st_end = wait_step(page, lambda s: s["plan"]["ended"] is not None)
            assert st_end["plan"]["id"] == pid and st_end["plan"]["ended"] == "done" and st_end["mismatches"] == 0, st_end["plan"]
            results["checks"].append(f"원래 무대에서 같은 설명이 끝까지({stx['step'] + 1}단계 →) · done · 어긋남 0 — 단추로 켜고 끈 동안 설명은 끊기지 않음")

            # ---- 2) PC 1280 낮 · 말 -----------------------------------------------------------------
            type_text(page, ASK)
            stp = wait_step(page, lambda s: s["plan"] and s["plan"]["id"] != pid and s["step"] == 1 and s["steps"][1]["applied"])
            pid2 = stp["plan"]["id"]
            normal2 = metrics(page)
            type_text(page, "크게 보여 줘")
            expect(page.locator(".app")).to_have_class(BIG, timeout=8000)
            wait_step(page, lambda s: s["plan"]["id"] == pid2 and not s["plan"]["ended"] and s["step"] >= 1 and s["steps"][s["step"]]["applied"], 20)
            page.wait_for_timeout(800)
            bigv = metrics(page)
            assert bigv["big"] == "window" and not bigv["fullscreen"], bigv["big"]  # 말로 켜면 창 가득(사람의 누름이 아님)
            assert_big_layout(page, bigv, "pc1280 말")
            row = on_now(page)
            assert row["on"] > 0 and row["dim"] == 0 and row["step"] == 1, row
            assert page.locator(".stage-dot.done").count() == 1  # 1단계는 이미 말함
            assert page.locator(".line.explain").count() == 2  # 이어도 설명 말풍선은 새로 생기지 않음
            assert page.locator(".line.bot", has_text="띄웠어요").count() == 0  # 이을 때 엔진은 답하지 않음 — 화면이 바뀐 것이 대답
            results["metrics"]["pc1280_voice"] = {"normal": {k: normal2[k] for k in ("view", "fitK", "area")},
                                                  "big": {k: bigv[k] for k in ("view", "fitK", "area", "big", "fullscreen")}}
            results["steps"]["pc1280_voice_big"] = row
            shot(page, "big-02-pc-1280-voice-resumed.png")
            results["checks"].append(f"2단계 중 「크게 보여 줘」(말 — 엔진 stage_view) → 창 가득(전체 화면 아님) · 같은 계획 {pid2} 를 2단계부터 이어 강조"
                                     f"(강조 요소 {row['on']}) · 엔진은 따로 답하지 않고 2단계 말부터 다시 · 설명 말풍선 그대로 하나")
            wait_step(page, lambda s: s["step"] >= 2 and s["steps"][s["step"]]["applied"] and not s["plan"]["ended"], 20)
            say_hidden(page, "원래대로 보여 줘")
            expect(page.locator(".app")).not_to_have_class(BIG, timeout=8000)
            back2 = metrics(page)
            assert back2["shown"]["top"] and back2["shown"]["log"] and back2["shown"]["input"], back2["shown"]
            # 크게 보는 동안 숨은 대화에 쌓인 「원래대로 보여 줘」가 돌아오면 보임(대화를 맨 아래로)
            expect(page.locator(".line.me", has_text="원래대로 보여 줘")).to_be_in_viewport(timeout=3000)
            st_e2 = wait_step(page, lambda s: s["plan"]["id"] == pid2 and s["plan"]["ended"] == "done", 40)
            assert st_e2["mismatches"] == 0 and st_e2["steps"][-1]["applied"], st_e2
            assert page.locator(".line.explain").count() == 2
            assert page.locator(".line.bot", has_text="돌렸어요").count() == 0
            results["checks"].append("3단계 중 「원래대로 보여 줘」(말 — 숨은 입력 칸으로) → 원래대로 · 끊긴 단계부터 끝까지 done · 어긋남 0")
            page.wait_for_timeout(1000)  # 설명 끝 — 그림 전체 맞춤으로 미끄러지는 움직임(0.75초)이 끝난 뒤
            shot(page, "big-03-pc-1280-normal-after.png")

            # ---- 3) PC 1280 밤 · 끝난 설명의 점으로 다시 보기 -----------------------------------------------
            page.click("#theme")
            expect(page.locator("html")).to_have_attribute("data-theme", "dark")
            page.wait_for_timeout(500)
            page.click("#stageBig")
            expect(page.locator(".app")).to_have_class(BIG, timeout=3000)
            page.locator(".stage-dot").nth(2).click()
            page.wait_for_timeout(1000)
            dk = metrics(page)
            assert_big_layout(page, dk, "pc1280 밤")
            assert stats(page)["on"] > 0
            shot(page, "big-04-pc-1280-dark-dot.png")
            page.click("#stageBig")
            expect(page.locator(".app")).not_to_have_class(BIG)
            results["checks"].append("PC 1280 밤 — 전체 화면 보기에서 끝난 설명의 점(3단계)을 눌러 다시 보기 · 단추로 원래대로")

            # ---- 3-2) 칸반 무대(BoardStage — 늘 보이는 칸반 옆) 전체 화면 ------------------------------------
            expect(page.locator(".app")).to_have_class(re.compile(r"(^|\s)has-board(\s|$)"), timeout=8000)  # 늘 보이는 칸반이 있는 화면
            type_text(page, "칸반 보여 줘")
            page.wait_for_function("() => window.__stage.stats().board && window.frames.stage.__cb.state.readOk", timeout=15000)
            page.wait_for_timeout(900)
            bn = metrics(page)
            lw0 = page.evaluate("() => window.frames.stage.innerWidth")
            expect(page.locator("#stageBig")).to_be_visible()
            page.click("#stageBig")
            expect(page.locator(".app")).to_have_class(BIG, timeout=3000)
            page.wait_for_timeout(1000)
            bb = metrics(page)
            assert_big_layout(page, bb, "pc1280 칸반")
            lw1 = page.evaluate("() => window.frames.stage.innerWidth")
            assert page.locator("#boardPanel").is_hidden() and page.frame(name="stage").locator("#viewSeg").is_visible(), "칸반 패널 숨김 · 보기 고르기 줄 보임"
            assert bb["area"] >= 0.8 and abs(lw1 - (bb["view"]["w"] - 2)) <= 30 and lw1 > lw0 + 200, (bn, bb, lw0, lw1)  # 넓어진 폭으로 다시 배치
            shot(page, "big-08-pc-1280-board-big.png")
            page.keyboard.press("Escape")
            page.wait_for_timeout(600)
            if stats(page)["big"]:
                page.click("#stageBig")
            expect(page.locator(".app")).not_to_have_class(BIG, timeout=3000)
            sb, lb = page.locator("#stage").bounding_box(), page.locator(".log").bounding_box()
            assert sb["x"] + sb["width"] <= lb["x"] + 4, (sb, lb)  # 돌아오면 무대(칸반 자리) 왼쪽 · 대화 오른쪽
            results["checks"].append(f"칸반 무대(늘 보이는 칸반 화면) — 「전체 화면」 → 칸반 패널 · 대화 숨김 · 보기 영역 {bn['view']['w']}×{bn['view']['h']} → {bb['view']['w']}×{bb['view']['h']}"
                                     f"({bb['area']:.0%}) · 칸반을 넓어진 폭 {lw0}→{lw1}px 로 다시 배치 · 보기 고르기 줄 그대로 → Esc 로 원래대로(무대 왼쪽 · 대화 오른쪽)")

            # ---- 3-3) 음성 입력 방식(기본)의 작은 단추 — 「말하기」 하나 --------------------------------------
            page.locator("#modeSwitch [data-mode='dictation']").click()
            expect(page.locator(".app")).to_have_attribute("data-mode", "dictation", timeout=8000)
            page.click("#stageBig")
            expect(page.locator(".app")).to_have_class(BIG, timeout=3000)
            page.wait_for_timeout(800)
            dm2 = metrics(page)
            d = page.locator("#dictBtn").bounding_box()
            assert page.locator("#dictBtn").is_visible() and page.locator("#talk").is_hidden() and page.locator("#modeSwitch").is_hidden(), "음성 입력: 「말하기」만 · 방식 단추 숨김"
            assert d["width"] <= 40 and d["x"] + d["width"] <= dm2["viewport"]["w"] + 1 and d["y"] >= dm2["viewRect"]["y"] + dm2["viewRect"]["h"] - 6, d
            shot(page, "big-09-pc-1280-dictation-mini.png")
            page.click("#stageBig")
            expect(page.locator(".app")).not_to_have_class(BIG, timeout=3000)
            results["checks"].append("음성 입력 방식 — 전체 화면 보기의 작은 단추 묶음은 상태 점 · 「말하기」(36px) · 방식 단추는 머리와 함께 숨김")
            page.locator("#modeSwitch [data-mode='realtime']").click()  # 방식은 서버가 사람마다 기억 — 다음 화면(휴대폰)은 실시간 대화로
            expect(page.locator(".app")).to_have_attribute("data-mode", "realtime", timeout=8000)
            ctx.close()

            # ---- 4) 휴대폰 390 낮 · 단추 ------------------------------------------------------------------
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, color_scheme="light",
                                      permissions=["microphone"], has_touch=True)
            page = ctx.new_page()
            connect(page)
            page.click("#infoBtn")  # 앞 대화(PC)가 이어져 그려짐 — 지우고 시작
            page.click("#clearHistory")
            page.click("#clearHistory")
            page.click("h1")
            type_text(page, ASK)
            expect(page.locator("#stage")).to_be_visible(timeout=15000)
            wait_step(page, lambda s: s["step"] == 0 and s["steps"][0]["applied"])
            nm = metrics(page)
            page.click("#stageBig")
            expect(page.locator(".app")).to_have_class(BIG, timeout=3000)
            wait_step(page, lambda s: s["step"] >= 1 and s["steps"][s["step"]]["applied"])
            page.wait_for_timeout(800)
            bm = metrics(page)
            assert_big_layout(page, bm, "390 단추")
            badge_check(page, "390")
            assert bm["area"] >= 0.75 and bm["fitK"] >= nm["fitK"] * 0.99, (nm, bm)
            assert bm["turnHint"], "세로 휴대폰 · 넓은 그림 — 「가로로 돌리면 그림이 더 크게 보여요」 안내"
            hint = page.evaluate("() => getComputedStyle(document.querySelector('#stageView'), '::after').content")
            assert "가로로 돌리면" in hint, hint
            row = on_now(page)
            assert row["on"] > 0 and row["dim"] == 0, row
            results["metrics"]["mobile390_button"] = {"normal": {k: nm[k] for k in ("view", "fitK", "area")},
                                                      "big": {k: bm[k] for k in ("view", "fitK", "area", "big", "fullscreen")}}
            shot(page, "big-05-mobile-390-button-step.png")
            results["checks"].append(f"휴대폰 390 단추 → 보기 영역 {nm['view']['w']}×{nm['view']['h']}({nm['area']:.0%}) → {bm['view']['w']}×{bm['view']['h']}({bm['area']:.0%}) · "
                                     f"맞춤 배율 {nm['fitK']:.3f} → {bm['fitK']:.3f}(넓은 흐름도라 폭에 맞춤 — 세로만 늘어남 → 그림 위 「가로로 돌리면 그림이 더 크게 보여요」) · 강조 계속 · 옆 넘침 없음")
            page.click("#stageBig")
            expect(page.locator(".app")).not_to_have_class(BIG)
            wait_step(page, lambda s: s["plan"]["ended"] is not None)

            # ---- 휴대폰 390 밤 · 말 ----------------------------------------------------------------------
            page.click("#theme")
            expect(page.locator("html")).to_have_attribute("data-theme", "dark")
            type_text(page, ASK)
            wait_step(page, lambda s: s["plan"]["ended"] is None and s["step"] == 1 and s["steps"][1]["applied"])
            type_text(page, "크게 보여 줘")
            expect(page.locator(".app")).to_have_class(BIG, timeout=8000)
            wait_step(page, lambda s: not s["plan"]["ended"] and s["step"] >= 1 and s["steps"][s["step"]]["applied"], 20)
            page.wait_for_timeout(900)
            dm = metrics(page)
            assert dm["big"] == "window" and not dm["fullscreen"]
            assert_big_layout(page, dm, "390 밤 말")
            shot(page, "big-06-mobile-390-dark-voice.png")
            say_hidden(page, "원래대로 보여 줘")
            expect(page.locator(".app")).not_to_have_class(BIG, timeout=8000)
            wait_step(page, lambda s: s["plan"]["ended"] == "done", 40)
            results["checks"].append("휴대폰 390 밤 — 2단계 중 「크게 보여 줘」 → 창 가득 · 이어 강조, 「원래대로 보여 줘」 → 원래대로 · 끝까지")
            page.click("#talk")
            ctx.close()

            # ---- 휴대폰 가로 844×390 · 말로 켜고 Esc 로 끔 ---------------------------------------------------
            ctx = browser.new_context(viewport={"width": 844, "height": 390}, device_scale_factor=2, color_scheme="light",
                                      permissions=["microphone"], has_touch=True)
            page = ctx.new_page()
            connect(page)
            page.click("#infoBtn")
            page.click("#clearHistory")
            page.click("#clearHistory")
            page.click("h1")
            type_text(page, ASK)
            wait_step(page, lambda s: s["step"] == 0 and s["steps"][0]["applied"])
            lm0 = metrics(page)
            type_text(page, "크게 보여 줘")
            expect(page.locator(".app")).to_have_class(BIG, timeout=8000)
            wait_step(page, lambda s: not s["plan"]["ended"] and s["step"] >= 0 and s["steps"][s["step"]]["applied"], 20)
            page.wait_for_timeout(900)
            lm = metrics(page)
            assert_big_layout(page, lm, "844×390")
            assert lm["area"] >= 0.6 and lm["fitK"] >= lm0["fitK"] * 1.3, (lm0, lm)
            assert not lm["turnHint"]
            results["metrics"]["landscape844"] = {"normal": {k: lm0[k] for k in ("view", "fitK", "area")},
                                                  "big": {k: lm[k] for k in ("view", "fitK", "area", "big", "fullscreen")}}
            shot(page, "big-07-landscape-844x390-voice.png")
            page.keyboard.press("Escape")
            expect(page.locator(".app")).not_to_have_class(BIG, timeout=3000)
            expect(page.locator("#stage")).to_be_visible()  # Esc 는 전체 화면 보기만 끔(무대는 그대로)
            results["checks"].append(f"휴대폰 가로 844×390 — 말로 켬: 보기 영역 {lm0['view']['w']}×{lm0['view']['h']} → {lm['view']['w']}×{lm['view']['h']}({lm['area']:.0%}) · "
                                     f"맞춤 배율 {lm0['fitK']:.3f} → {lm['fitK']:.3f}({lm['fitK'] / lm0['fitK']:.2f}배) · Esc 로 원래대로(무대는 열린 채)")
            page.click("#talk")
            ctx.close()
            browser.close()
        results["ok"] = True
        return 0
    except Exception as e:
        results["ok"] = False
        results["error"] = f"{type(e).__name__}: {e}"
        try:
            if page is not None:
                page.screenshot(path=str(out / "big-zz-failure.png"))
        except Exception:
            pass
        return 1
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except subprocess.TimeoutExpired:
            srv.kill()
        log.close()
        logs = [json.loads(x) for f in (state / "voice" / "log").glob("*.jsonl") for x in f.read_text().splitlines()]
        results["server"] = [{k: r.get(k) for k in ("kind", "plan", "reason", "steps", "resume_from", "spoken", "mismatch", "stray", "no_speech")}
                             for r in logs if r.get("kind") == "explain-end"]
        results["server_stage_view"] = [{k: r.get(k) for k in ("mode", "ok", "resumed")} for r in logs if r.get("kind") == "stage-view"]
        if not results.get("ok"):
            results["server_log_tail"] = (tmp / "server.log").read_text(errors="replace").splitlines()[-40:]
        shutil.rmtree(tmp, ignore_errors=True)  # 임시 장부 · 기록 · 서버 로그(시험 산출물을 출력 폴더 밖에 남기지 않음)
        (out / "result.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))
        print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out", help="사진 · result.json 을 남길 폴더(예: change 폴더의 e2e/)")
    a = ap.parse_args()
    sys.exit(main(Path(a.out)))
