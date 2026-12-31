"""그림 무대 · 실시간 포커스 화면 시험(stage-ui · 12-19) — fake 엔진 앞단을 띄우고 Playwright(Chromium, 가짜 마이크)로 붙는다.

  voice/.venv/bin/python tests/e2e/stage_flow.py <출력 폴더> [--engine fake|openai-realtime --yes]
  (무거운 시험이라 .claude/tools/reclock.sh run voice-stage -- … 로 감싸 돌린다)

흐름(PC 1280 낮): 글로 「voice-front 구조 그림으로 설명해 줘」 → 설계 「구조」 카드 + 그림 무대가 저절로 열림 → 설명 계획(4단계)
→ 단계마다 강조가 바뀜(수치: 강조 요소 수 · 찾지 못한 id · 받은 뒤 입히기까지 ms · 카메라 배율) → 설명 끝 → 점을 눌러 다시 보기
→ 노드를 누르면 「이 부분 설명해 줘」 → 확대 · 끌기 · 맞춤 → 닫기(이 대화 동안 저절로 열지 않음) · 다시 열기
→ 오케스트레이터 say --md --steps(그림 바꿈 · 단계 설명). 휴대폰 390(낮 · 밤) · PC 1280 밤 사진.
fake 엔진은 소리가 없어 단계 길이를 글자 수로 짐작한다(VOICE_FAKE_CPS). 말 맞춤(소리 갈래)의 실측은 --engine openai-realtime(키 필요 · 유료).
임시 장부 폴더만 쓴다(진짜 <상태 폴더> 는 건드리지 않음).
"""
import argparse
import json
import re
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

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
SAY_MD = """### 말 맞춤 — 단계마다 말 끝에 넘김

```mermaid
sequenceDiagram
  participant F as 앞단(Explainer)
  participant E as 엔진(marin)
  participant P as 들리는 자리(PlayTap)
  participant S as 화면(무대)
  F->>E: [설명 단계 1/3] «…»
  E-->>P: 첫 소리
  P->>S: focus 1단계
  P-->>F: 말 끝 → 다음 단계
```
"""
SAY_STEPS = [
    {"say": "앞단이 단계 하나를 엔진에 넣으면 엔진이 그 글을 읽어요.", "focus": ["F", "E", "msg:1"]},
    {"say": "첫 소리가 들리는 자리에 닿는 순간 화면이 그 단계를 짚어요.", "focus": ["P", "S", "msg:2", "msg:3"]},
    {"say": "그 단계 말이 끝나면 다음 단계로 넘어가요.", "focus": ["P", "F", "msg:4"]},
]


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def stats(page):
    return page.evaluate("() => window.__stage.stats()")


def main(out: Path, engine: str) -> int:
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="voice-stage-"))
    state = tmp / "state"
    shutil.copytree(FIXTURE, state)
    repos = write_repos(tmp / "repos.json")
    port, say_port = free_port(), free_port()
    env = {**os.environ, "CHANGEBOARD_STATE_DIR": str(state), "VOICE_ACCESS_KEY": KEY, "VOICE_LOCAL_ONLY": "0", "VOICE_ENGINE": engine,
           "VOICE_PORT": str(port), "VOICE_SAY_PORT": str(say_port), "CHANGEBOARD_REPOS": str(repos),
           "VOICE_FAKE_CPS": os.environ.get("VOICE_FAKE_CPS", "9")}
    env["VOICE_DEFAULT_MODE"] = "realtime"  # 실시간 대화 화면 시험(local-dictation 뒤 처음 기본은 음성 입력)
    if engine == "fake":
        env["VOICE_FAKE_USAGE"] = "1"  # 대역: fake 엔진이 응답마다 가짜 usage 를 흘림(비용 칩 시험 — 실제 엔진은 response.done usage)
    env.pop("VOICE_ALLOWED_LOGINS", None)
    say = [str(VOICE / "bin" / "say")]
    log = open(tmp / "server.log", "w")
    srv = subprocess.Popen([str(VOICE / "bin" / "voice-front")], env=env, stdout=log, stderr=subprocess.STDOUT)

    def wait_up():
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                return
            except OSError:
                time.sleep(0.2)
    results = {"engine": engine, "shots": [], "checks": [], "steps": {}}

    def shot(page, name):
        page.screenshot(path=str(out / name))
        results["shots"].append(name)

    def connect(page):
        page.goto(f"http://127.0.0.1:{port}/#k={KEY}")
        expect(page.locator("#who")).to_have_text("접속 키로 들어옴", timeout=10000)
        page.click("#talk")
        expect(page.locator(".line.sys", has_text="연결됨")).to_be_visible(timeout=15000)

    def type_text(page, text):
        page.fill("#typeInput", text)
        page.click("#typeSend")

    strict = engine == "fake"  # 실제 엔진은 계획 단계 수를 엔진이 정함 — 수치만 적고 단계 수는 묻지 않음

    def follow_plan(page, label, n_expected, shots_at=()):
        """단계마다 강조가 바뀌는지 — 단계 번호 · 강조 요소 수 · 찾지 못한 id · 카메라 배율을 적는다."""
        if strict or label.startswith("say"):
            expect(page.locator(".stage-dot")).to_have_count(n_expected, timeout=20000)
        else:
            expect(page.locator(".stage-dot").first).to_be_visible(timeout=60000)
            n_expected = page.locator(".stage-dot").count()
        seen, rows = [], []
        deadline = time.time() + 90
        while time.time() < deadline:
            st = stats(page)
            i = st["step"]
            if i >= 0 and (not seen or seen[-1] != i):
                page.wait_for_timeout(120)  # 입히기(rAF) · 카메라 전환이 시작된 뒤
                st = stats(page)
                seen.append(i)
                on_ids = page.evaluate("""() => [...document.querySelectorAll('#stage svg .vf-on')].map(e =>
                    e.getAttribute('data-id') || e.id || e.getAttribute('name') || e.tagName).slice(0, 12)""")
                rows.append({"step": i, "on": st["on"], "dim": page.evaluate(DIMJS), "k": round(st["cam"]["k"], 3),
                             "lagMs": st["steps"][i]["lagMs"], "missing": st["steps"][i]["missing"], "on_ids": on_ids,
                             "caption": page.locator("#stageCaption").inner_text()})
                if i in shots_at:
                    page.wait_for_timeout(700)
                    shot(page, f"{label}-step{i + 1}.png")
            if st["plan"] and st["plan"]["ended"]:
                break
            page.wait_for_timeout(60)
        st = stats(page)
        results["steps"][label] = {"seen": seen, "rows": rows, "mismatches": st["mismatches"], "ended": st["plan"]["ended"] if st["plan"] else None,
                                   "lagMs": [s["lagMs"] for s in st["steps"]], "speechLagMs": [s["speechLagMs"] for s in st["steps"]]}
        if strict:
            assert seen == list(range(n_expected)), f"{label}: 단계 차례 {seen}"
            assert all(r["on"] > 0 and r["dim"] == 0 for r in rows), f"{label}: 강조는 있고 흐림은 없어야 함 {rows}"
            assert st["mismatches"] == 0, f"{label}: 어긋남 {st}"
            assert st["plan"]["ended"] == "done", st["plan"]
        return rows

    try:
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                break
            except OSError:
                time.sleep(0.2)
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
            # 1) PC 1280 낮 — 처음 화면(대화가 화면 가득 · 아래 한 줄)
            ctx = browser.new_context(viewport={"width": 1280, "height": 800}, color_scheme="light", permissions=["microphone"])
            page = ctx.new_page()
            page.goto(f"http://127.0.0.1:{port}/#k={KEY}")
            expect(page.locator("#who")).to_have_text("접속 키로 들어옴", timeout=10000)
            # 화면은 음성 입력(.talk 숨김)으로 시작해 /api/mode 답(약 1초 — 바쁜 맥에서는 더)을 받고 실시간 대화로 바뀐다 — 아래 줄을 재기 전에
            expect(page.locator(".app")).to_have_attribute("data-mode", "realtime", timeout=10000)
            expect(page.locator(".org")).to_have_text("소프트웨어 공장")
            expect(page.locator("h1")).to_have_text("AI CTO 와 대화하기")
            # 기본 화면에 없고 「i」 단추 안에만
            assert not page.locator("#who").is_visible() and not page.locator("#engine").is_visible()
            assert page.locator("#stateText").bounding_box()["width"] <= 1  # 연결 상태는 점으로만(글은 화면 읽기 전용)
            page.click("#infoBtn")
            expect(page.locator("#infoPop")).to_be_visible()
            expect(page.locator("#engine")).to_contain_text("fake" if engine == "fake" else "openai-realtime")
            page.click("h1")
            expect(page.locator("#infoPop")).to_be_hidden()
            results["checks"].append("「접속 키로 들어옴」 · 엔진 · 모델 · 목소리는 기본 화면에 없고 「i」 단추 안에만 · 연결 상태는 점")
            expect(page.locator("#stage")).to_be_hidden()
            dock = page.locator(".typebar").bounding_box()
            assert dock["y"] > 800 - 90 and dock["width"] > 340, dock  # 아래 한 줄(board-embed 뒤로는 칸반 옆 대화 기둥 아래)
            assert page.locator(".talk").bounding_box()["y"] > 700  # 마이크는 아래 줄에(왼쪽 큰 카드 없음)
            results["checks"].append("PC 1280: 대화가 화면 가득 · 입력 · 마이크 · 상태가 아래 한 줄(왼쪽 카드 없음) · 머리 「소프트웨어 공장」 + 「AI CTO 와 대화하기」")
            shot(page, "s01-pc-1280-idle.png")
            page.click("#talk")
            expect(page.locator(".line.sys", has_text="연결됨")).to_be_visible(timeout=15000)
            expect(page.locator("#talk")).to_have_attribute("aria-pressed", "true")
            type_text(page, ASK)
            expect(page.locator("#stage")).to_be_visible(timeout=15000)
            expect(page.locator(".app")).to_have_class(re.compile(r"\bconnected\b.*\bstaged\b"), timeout=5000)  # (board-embed 뒤로 has-board 도 붙음)
            sbox = page.locator("#stage").bounding_box()
            assert sbox["width"] * sbox["height"] > 1280 * 800 * 0.45, sbox  # 무대가 화면 대부분
            rows = follow_plan(page, "pc1280", 4, shots_at=(0, 2))
            results["checks"].append(f"그림이 든 답 → 무대 저절로 열림({int(sbox['width'])}×{int(sbox['height'])}) · 4단계 강조 차례 {[r['step'] for r in rows]} · 어긋남 0")
            ks = [r["k"] for r in rows]
            assert max(ks) > min(ks) or max(ks) > stats(page)["fitK"], ks  # 단계마다 카메라가 움직임
            results["checks"].append(f"단계마다 강조 요소 {[r['on'] for r in rows]} · 카메라 배율 {ks} · 받은 뒤 입히기 {[r['lagMs'] for r in rows]}ms")
            if strict:
                expect(page.locator(".line.explain .steps li")).to_have_count(4)
            shot(page, "s04-pc-1280-explain-done.png")
            # 점을 눌러 다시 보기 · 노드 누르기
            page.locator(".stage-dot").nth(1).click()
            page.wait_for_timeout(400)
            assert stats(page)["on"] > 0
            results["checks"].append("설명 끝 → 점을 눌러 그 단계 다시 보기")
            page.locator("#stage svg g.node", has_text="공장 도구").first.click()
            expect(page.locator(".line.me", has_text="부분 설명해 줘")).to_be_visible(timeout=8000)
            results["checks"].append("무대의 노드를 누르면 「그림의 「공장 도구」 부분 설명해 줘」로 물음")
            # 확대 · 끌기 · 맞춤
            k0 = stats(page)["cam"]["k"]
            page.click("#stageZoomIn")
            page.wait_for_timeout(900)
            k1 = stats(page)["cam"]["k"]
            x0 = stats(page)["cam"]["x"]
            v = page.locator("#stageView").bounding_box()
            page.mouse.move(v["x"] + v["width"] / 2, v["y"] + v["height"] / 2)
            page.mouse.down()
            page.mouse.move(v["x"] + v["width"] / 2 + 160, v["y"] + v["height"] / 2 + 40, steps=8)
            page.mouse.up()
            x1 = stats(page)["cam"]["x"]
            page.click("#stageFit")
            page.wait_for_timeout(900)
            assert k1 > k0 * 1.2 and abs(x1 - x0) > 100, (k0, k1, x0, x1)
            results["checks"].append(f"확대 {k0:.2f}→{k1:.2f}배 · 끌기 {int(x1 - x0)}px · 맞춤")
            # 닫기 → 이 대화 동안은 저절로 열지 않음 · 단추로 다시 열기
            page.click("#stageClose")
            expect(page.locator("#stage")).to_be_hidden()
            type_text(page, "voice-front 아키텍처 어떻게 됐어?")
            expect(page.locator(".line.doc").nth(1)).to_be_visible(timeout=10000)
            page.wait_for_timeout(800)
            expect(page.locator("#stage")).to_be_hidden()
            expect(page.locator("#stageReopen")).to_be_visible()
            shot(page, "s05-pc-1280-closed-reopen.png")
            page.click("#stageReopen")
            expect(page.locator("#stage")).to_be_visible()
            results["checks"].append("닫으면 이 대화 동안 그림이 든 답에도 저절로 열지 않고 「그림 다시 열기」 단추로만")
            # 오케스트레이터 say --md --steps — 다른 그림(순서도)으로 단계 설명
            steps_file = tmp / "steps.json"
            steps_file.write_text(json.dumps(SAY_STEPS, ensure_ascii=False), encoding="utf-8")
            r = subprocess.run(say + ["말 맞춤 방식을 그림으로 설명할게요", "--md", "-", "--steps", str(steps_file), "--ref", "V-1219-09"],
                               env=env, input=SAY_MD.encode(), capture_output=True)
            assert r.returncode == 0, r.stderr
            # 무대 제목은 설명할 그림의 머리글(계획이 그림 원문 · 제목을 가져옴 — V-1219-08)
            expect(page.locator("#stageTitle")).to_contain_text("말 맞춤 — 단계마다", timeout=10000)
            assert page.evaluate("() => document.querySelector('#stage svg').getAttribute('aria-roledescription')") == "sequence"
            follow_plan(page, "say-sequence", 3, shots_at=(1,))
            results["checks"].append("say --md --steps → 순서도를 무대에 · 참여자 · 메시지(msg:N) 단계 강조 · 어긋남 0")
            # 밤 테마 — 같은 무대(다시 그림 · 강조 유지)
            page.locator(".stage-dot").nth(2).click()
            page.click("#theme")
            expect(page.locator("html")).to_have_attribute("data-theme", "dark")
            page.wait_for_timeout(900)
            assert stats(page)["on"] > 0 and stats(page)["drawn"] >= 2
            shot(page, "s07-pc-1280-dark-stage.png")
            results["checks"].append("밤 테마로 바꾸면 무대 그림을 다시 그리고 지금 강조를 다시 입힘")
            page.click("#theme")  # 낮으로 되돌려 영상 · 주소 · 비용
            # 영상 팝업 — 장부의 영상 ID 만(유튜브 쪽 요청은 시험 페이지로 바꿔 받음)
            page.route("**/www.youtube-nocookie.com/**", lambda r: r.fulfill(
                status=200, content_type="text/html; charset=utf-8", body="<html><head><meta charset='utf-8'></head><body style='margin:0;background:#111;color:#eee;font:20px sans-serif;display:grid;place-items:center;height:100vh'>(시험) 유튜브 퍼가기 자리</body></html>"))
            ctx.route("**/example.invalid/**", lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body="<html><body>(시험) PR 자리</body></html>"))
            type_text(page, "로그인 수정 데모 영상 보여 줘")
            expect(page.locator("#videoDlg")).to_be_visible(timeout=10000)
            src = page.locator("#videoFrame").get_attribute("src")
            assert src.startswith("https://www.youtube-nocookie.com/embed/x1?autoplay=1"), src
            expect(page.locator("#videoTitle")).to_contain_text("데모")
            page.wait_for_timeout(600)
            shot(page, "s12-pc-1280-video.png")
            page.click("#videoBig")
            expect(page.locator("#videoDlg")).to_have_class("video-dlg big")
            page.click("#videoClose")
            expect(page.locator("#videoDlg")).to_be_hidden()
            assert page.locator("#videoFrame").get_attribute("src") == "about:blank"
            results["checks"].append(f"「로그인 수정 데모 영상 보여 줘」 → 팝업 iframe {src.split('?')[0]} 자동 재생 · 크게 · 닫기(소리 멈춤)")
            if strict:  # 실제 엔진은 되묻는 말이 판마다 다름
                type_text(page, "로그인 수정 영상 보여 줘")
                expect(page.locator(".line.bot", has_text="어느 걸 틀까요").last).to_be_visible(timeout=10000)
                results["checks"].append("영상 두 편(데모 · 설명)이면 되묻기")
            # 관련 주소 — 새 탭(막히면 카드). 장부에 없는 주소는 거절
            popups = []
            ctx.on("page", lambda pg: popups.append(pg))
            type_text(page, "모바일 탭 PR 열어 줘")
            card = page.locator(".line.link").last
            expect(card).to_be_visible(timeout=10000)
            assert card.get_attribute("data-url") == "https://example.invalid/pr/261"
            page.wait_for_timeout(800)
            how = card.get_attribute("data-opened")
            assert how == "tab" and popups and popups[-1].url.startswith("https://example.invalid/pr/261") or how == "card", (how, [p_.url for p_ in popups])
            shot(page, "s13-pc-1280-link.png")
            if strict:  # 지어낸 주소는 대본(fake)이 일부러 부름 — 실제 엔진은 단위 시험(test_media_usage)으로
                n_cards = page.locator(".line.link").count()
                type_text(page, "(시험) 지어낸 주소 열어 줘")
                expect(page.locator(".line.bot", has_text="열지 않았어요").last).to_be_visible(timeout=10000)
                assert page.locator(".line.link").count() == n_cards
            results["checks"].append(f"「모바일 탭 PR 열어 줘」 → {'새 탭' if how == 'tab' else '막혀서 카드'}(장부의 PR 주소) · 지어낸 주소는 거절(카드 · 탭 없음)")
            # 비용 칩 — 응답마다 가짜 usage(대역)가 쌓임
            from voicefront.config import FAKE_USAGE_SAMPLE
            from voicefront.realtime_engine import usage_row
            from voicefront.usage import UsageMeter

            one = UsageMeter(tmp / "probe", "gpt-realtime-2.1").row_cost({"kind": "response", **usage_row(FAKE_USAGE_SAMPLE)})
            expect(page.locator("#costChip")).to_be_visible(timeout=5000)
            last = page.evaluate("() => window.__cost.last")
            if strict:  # 대역: 응답마다 같은 가짜 usage
                assert abs(last["session_usd"] - one * last["responses"]) < 1e-5, (one, last)
            assert last["today_usd"] >= last["session_usd"], last
            chip_text = page.locator("#costChip").inner_text()
            assert "이번 대화" in chip_text and "오늘" in chip_text and "₩" not in chip_text and "원" not in chip_text
            page.click("#costChip")
            expect(page.locator("#costPop")).to_be_visible()
            expect(page.locator("#costNote")).to_contain_text("추정 — 실제 청구와 다를 수 있음")
            expect(page.locator("#costNote")).to_contain_text("단가 확인 2026-12-19")
            page.wait_for_timeout(600)  # 작은 창이 떠오르는 움직임(0.3초)이 끝난 뒤
            shot(page, "s14-pc-1280-cost.png")
            page.click("h1")
            results["checks"].append(f"비용 칩 「{' '.join(chip_text.split())}」 — 응답 {last['responses']}개 × ${one:.4f}(gpt-realtime-2.1 단가) · 자세히: 토큰 종류별 · 분당 · 이번 달 · 추정 · 단가 확인 날짜")
            results["cost_pc"] = {"session_usd": last["session_usd"], "today_usd": last["today_usd"], "responses": last["responses"], "one": one}
            page.click("#talk")
            ctx.close()
            # 앞단을 다시 띄움 — 「오늘」이 이어지는지(달 파일)
            srv.terminate()
            srv.wait(timeout=15)
            srv = subprocess.Popen([str(VOICE / "bin" / "voice-front")], env=env, stdout=log, stderr=subprocess.STDOUT)
            wait_up()

            # 2) 휴대폰 390 낮 — 무대 위 · 대화 아래
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, color_scheme="light",
                                      permissions=["microphone"])
            page = ctx.new_page()
            page.goto(f"http://127.0.0.1:{port}/#k={KEY}")
            expect(page.locator("#who")).to_have_text("접속 키로 들어옴", timeout=10000)
            shot(page, "s08-mobile-390-idle.png")
            page.click("#talk")
            expect(page.locator(".line.sys", has_text="연결됨")).to_be_visible(timeout=15000)
            expect(page.locator("#costChip")).to_be_visible(timeout=10000)
            first = page.evaluate("() => window.__cost.last")
            # 앞 대화가 달 파일에 남긴 금액의 합(칩이 마지막으로 받은 값보다 응답이 하나 더 있을 수 있음 — 끊기 직전의 응답)
            from datetime import datetime as _dt
            day = _dt.now().astimezone().strftime("%Y-%m-%d")
            ufile = state / "voice" / f"usage-{day[:7]}.jsonl"
            filed = sum(json.loads(x)["usd"] for x in ufile.read_text().splitlines() if json.loads(x).get("day") == day)
            results["cost_pc"]["filed_today_usd"] = round(filed, 6)
            assert first["session_usd"] == 0 and abs(first["today_usd"] - filed) < 1e-5 and filed >= results["cost_pc"]["today_usd"] - 1e-9, (first, filed)
            results["checks"].append(f"앞단을 다시 띄운 뒤 새 대화 — 이번 대화 $0 · 오늘 ${first['today_usd']:.4f}(이어짐)")
            type_text(page, ASK)
            expect(page.locator("#stage")).to_be_visible(timeout=15000)
            sbox = page.locator("#stage").bounding_box()
            lbox = page.locator(".log").bounding_box()
            assert sbox["height"] > 844 * 0.4 and lbox["y"] >= sbox["y"] + sbox["height"] - 2, (sbox, lbox)  # 무대 위 · 대화 아래
            follow_plan(page, "mobile390", 4, shots_at=(1,))
            box = page.evaluate("() => [document.documentElement.scrollWidth, window.innerWidth]")
            assert box[0] <= box[1] + 1, f"390 에서 옆으로 넘침: {box}"
            results["checks"].append(f"휴대폰 390: 무대 위({int(sbox['height'])}px) · 대화 아래 · 4단계 · 넘침 없음")
            # 밤
            page.click("#theme")
            page.locator(".stage-dot").nth(0).click()
            page.wait_for_timeout(900)
            shot(page, "s10-mobile-390-dark-stage.png")
            page.click("#stageClose")
            page.wait_for_timeout(300)
            shot(page, "s11-mobile-390-dark-chat.png")
            results["checks"].append("휴대폰 390 밤 — 무대 · 대화")
            ctx.close()
            browser.close()
        results["ok"] = True
        return 0
    except Exception as e:
        results["ok"] = False
        results["error"] = f"{type(e).__name__}: {e}"
        try:
            page.screenshot(path=str(out / "zz-failure.png"), full_page=True)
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
        shutil.copy(tmp / "server.log", out / "server.log")
        logs = [json.loads(x) for f in (state / "voice" / "log").glob("*.jsonl") for x in f.read_text().splitlines()]
        results["server"] = [{k: r.get(k) for k in ("kind", "plan", "source", "reason", "steps", "spoken", "mismatch", "stray", "no_speech",
                                                    "gap_mean", "gap_max", "emit_lag_max")}
                             for r in logs if r.get("kind") == "explain-end"]
        results["server_steps"] = [{k: r.get(k) for k in ("plan", "step", "status", "inject_to_play", "emit_lag", "gap", "match")}
                                   for r in logs if r.get("kind") == "explain-step"]
        (out / "result.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))
        print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default="/tmp/voice-stage-shots")
    ap.add_argument("--engine", default="fake", choices=["fake", "openai-realtime"])
    ap.add_argument("--yes", action="store_true", help="유료 엔진(openai-realtime)으로 돌림")
    a = ap.parse_args()
    if a.engine != "fake" and not a.yes:
        sys.exit("유료 엔진은 --yes 가 있어야 돕니다")
    sys.exit(main(Path(a.out), a.engine))
