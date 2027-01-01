"""「찾는 중」 표시 · 효과음 화면 시험(12-20 voice-front-tool-wait-cue) — fake 엔진이 도구를 2초 늦춘다(VOICE_FAKE_TOOL_DELAY=2).

  .claude/tools/reclock.sh run voice-waitcue -- voice/.venv/bin/python tests/e2e/wait_cue_flow.py <출력 폴더>

확인
1. 실시간 대화(PC 1280): 글을 보낸 뒤 0.5초 안에 입력 줄 위에 「장부 찾는 중」이 보이고, 답이 오면 사라진다. 효과음(WebAudio 시험용 스파이) 한 번.
2. 도구 두 개를 이어 부르면 표시가 끊기지 않고 이름표만 바뀐다 — 효과음은 한 번만.
3. 그림 무대가 열려 있으면 무대 머리에도 같은 표시.
4. 영상 팝업이 열려 있으면 효과음 없음(표시는 있음) · 정보 메뉴 끄기 → 효과음 없음 · localStorage 에 기억 · 새로 고쳐도 유지.
5. 휴대폰 390 · 밤 테마 · prefers-reduced-motion(움직임 없음).
6. 음성 입력 모드(다른 앞단): 엔진을 거치지 않으므로 알약 · 효과음 모두 없음.
7. 효과음 모양: 0.2~0.4초 · 봉우리 -20 dBFS 아래(마이크 되먹임 방지).
임시 장부 폴더만 쓴다. 사진 · result.json 은 출력 폴더에.
"""
import json
import math
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fixtures.fixture_repos import write_repos  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from voicefront.fake import DEFAULT_SCRIPT  # noqa: E402

VOICE = Path(__file__).resolve().parents[2]
FIXTURE = VOICE / "tests" / "fixtures" / "state"
KEY = "e2e-key-" + os.urandom(4).hex()
ASK = "지금 뭐 돌고 있어?"
CHAIN = "승인 요청이랑 지금 상태 둘 다 봐 줘"
DIAGRAM = "voice-front 구조 그림으로 설명해 줘"
DELAY = 2.0
SPY = """
(() => {
  window.__earcons = [];
  const AC = window.AudioContext || window.webkitAudioContext;
  if (AC) {
    const co = AC.prototype.createOscillator;
    AC.prototype.createOscillator = function () {
      const o = co.apply(this, arguments);
      const st = o.start.bind(o);
      o.start = function () { window.__earcons.push({ t: performance.now(), f: o.frequency.value }); return st.apply(o, arguments); };
      return o;
    };
  }
  window.__mic = [];
  const gum = navigator.mediaDevices && navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
  if (gum) navigator.mediaDevices.getUserMedia = async (c) => {
    const st = await gum(c);
    st.getAudioTracks().forEach((t) => window.__mic.push({ constraints: JSON.stringify(c.audio), ec: t.getSettings().echoCancellation }));
    return st;
  };
  window.__cueLog = [];
  new MutationObserver((ms) => { for (const m of ms) { const e = m.target; if (e.classList && e.classList.contains('wait-cue'))
      window.__cueLog.push({ t: performance.now(), on: !e.hidden, which: e.dataset.test, text: e.textContent }); } })
    .observe(document, { subtree: true, attributes: true, attributeFilter: ['hidden'] });
  document.addEventListener('click', (e) => { if (e.target.closest && e.target.closest('#typeSend')) window.__sent = performance.now(); }, true);
})();
"""


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def serve(tmp: Path, name: str, mode: str | None):
    state = tmp / f"state-{name}"
    shutil.copytree(FIXTURE, state)
    repos = write_repos(tmp / f"repos-{name}.json")
    script = tmp / f"script-{name}.json"
    script.write_text(json.dumps({**DEFAULT_SCRIPT, CHAIN: {"call": "asks", "then": {"call": "status"}}, "고마워": {"say": "네."}}, ensure_ascii=False))
    port, say_port = free_port(), free_port()
    env = {**os.environ, "CHANGEBOARD_STATE_DIR": str(state), "VOICE_ACCESS_KEY": KEY, "VOICE_LOCAL_ONLY": "0", "VOICE_ENGINE": "fake",
           "VOICE_PORT": str(port), "VOICE_SAY_PORT": str(say_port), "CHANGEBOARD_REPOS": str(repos),
           "VOICE_FAKE_SCRIPT": str(script), "VOICE_FAKE_TOOL_DELAY": str(DELAY), "VOICE_CAPTION_CPS": "9"}
    for k in ("VOICE_ALLOWED_LOGINS", "VOICE_LOG_DIR", "VOICE_DEFAULT_MODE"):
        env.pop(k, None)
    if mode:
        env["VOICE_DEFAULT_MODE"] = mode
    srv = subprocess.Popen([str(VOICE / "bin" / "voice-front")], env=env, stdout=open(tmp / f"server-{name}.log", "w"),
                           stderr=subprocess.STDOUT)
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            break
        except OSError:
            time.sleep(0.2)
    return srv, port


def earcon_peak_dbfs(page) -> dict:
    """효과음 한 음을 OfflineAudioContext 로 그려 길이 · 봉우리를 잰다(스피커 → 마이크 되먹임이 사람 말로 들리지 않을 크기인지)."""
    d = page.evaluate("""async () => {
      const { EARCON } = await import('./waitcue.js');
      const sr = 16000, n = Math.ceil(sr * (EARCON.secs + 0.1));
      const ctx = new OfflineAudioContext(1, n, sr);
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.frequency.value = EARCON.freq; g.gain.setValueAtTime(0.0001, 0);
      g.gain.linearRampToValueAtTime(EARCON.peak, EARCON.attack); g.gain.exponentialRampToValueAtTime(0.0001, EARCON.secs);
      o.connect(g).connect(ctx.destination); o.start(0); o.stop(EARCON.secs + 0.02);
      const buf = await ctx.startRendering(); const x = buf.getChannelData(0);
      let peak = 0, last = 0; x.forEach((v, i) => { peak = Math.max(peak, Math.abs(v)); if (Math.abs(v) > 0.002) last = i; });
      return { secs: EARCON.secs, audible_secs: last / sr, peak, freq: EARCON.freq };
    }""")
    d["dbfs"] = round(20 * math.log10(d["peak"]), 1)
    return d


def main(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="voice-waitcue-e2e-"))
    results = {"shots": [], "checks": []}
    procs = []
    page = None
    try:
        rt_srv, rt_port = serve(tmp, "rt", "realtime")
        dict_srv, dict_port = serve(tmp, "dict", None)
        procs = [rt_srv, dict_srv]
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
                                              "--autoplay-policy=no-user-gesture-required"])

            def new_page(port, w, h, scheme="light", scale=1.5, mobile=False, reduced=False):
                ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=scale, color_scheme=scheme,
                                          permissions=["microphone"], has_touch=mobile, is_mobile=mobile,
                                          reduced_motion="reduce" if reduced else "no-preference")
                ctx.add_init_script(SPY)
                pg = ctx.new_page()
                pg.goto(f"http://127.0.0.1:{port}/#k={KEY}")
                expect(pg.locator("#who")).to_have_text("접속 키로 들어옴", timeout=10000)
                return pg

            def connect(pg):
                pg.click("#talk")
                expect(pg.locator(".line.sys", has_text="연결됨")).to_be_visible(timeout=15000)
                expect(pg.locator("#typeInput")).to_be_enabled(timeout=5000)

            def ask(pg, text):
                pg.fill("#typeInput", text)
                pg.evaluate("document.getElementById('typeSend').click()")  # 영상 팝업이 덮고 있어도 보내기

            def shot(pg, name):
                pg.screenshot(path=str(out / name))
                results["shots"].append(name)

            def earcons(pg):
                return pg.evaluate("window.__earcons.length")

            # ---- 1. 실시간 대화 PC 1280 ----------------------------------------------------------------------
            page = new_page(rt_port, 1280, 800)
            connect(page)
            time.sleep(0.5)
            mic = page.evaluate("window.__mic")
            assert mic and all("echoCancellation" not in m["constraints"] and m["ec"] is not False for m in mic), mic
            results["checks"].append(f"마이크 반향 제거: 연결이 쓰는 마이크 제약 {mic[0]['constraints']} — echoCancellation 을 끄지 않음(설정값 {mic[0]['ec']})")
            base = earcons(page)
            ask(page, ASK)
            expect(page.locator('[data-test="wait-cue-dock"]')).to_be_visible(timeout=3000)
            first = page.evaluate("window.__cueLog.find(e => e.on && e.which === 'wait-cue-dock')")
            lat = round(first["t"] - page.evaluate("window.__sent"))
            assert lat <= 500, f"찾는 중 표시까지 {lat}ms"
            results["checks"].append(f"보내기 → 입력 줄 위 「찾는 중」 {lat}ms(기준 500ms 안)")
            assert "생각 중" in first["text"], first  # 글을 보낸 순간의 첫 글은 「생각 중」
            expect(page.locator('[data-test="wait-cue-dock"] .wc-text')).to_have_text("장부 찾는 중")  # 도구를 부르면 그 도구의 글로
            page.wait_for_timeout(500)
            shot(page, "01-pc-1280-waiting.png")
            assert earcons(page) == base + 1, "효과음 한 번이 아님"
            expect(page.locator(".line.bot", has_text="열린 change").last).to_be_visible(timeout=10000)
            expect(page.locator('[data-test="wait-cue-dock"]')).to_be_hidden(timeout=3000)
            assert earcons(page) == base + 1
            results["checks"].append("답 글이 오면 표시가 사라지고, 효과음은 도구 한 번에 한 번(WebAudio 스파이)")

            # 빠른 답(도구 없음) — 「생각 중」이 잠깐 뜨고 효과음은 없음
            base = earcons(page)
            ask(page, "고마워")
            expect(page.locator(".line.bot", has_text="네.").last).to_be_visible(timeout=5000)
            page.wait_for_timeout(1300)  # 효과음 기다리는 시간(0.9초)이 지나도
            assert earcons(page) == base, "빠른 답에도 효과음"
            expect(page.locator('[data-test="wait-cue-dock"]')).to_be_hidden()
            results["checks"].append("도구 없이 곧바로 답하면 「생각 중」만 잠깐 보이고 효과음은 없음")

            # ---- 2. 도구 연달아 — 표시는 이어지고 이름표만 바뀜, 효과음 한 번 ------------------------------------
            base = earcons(page)
            n_log = page.evaluate("window.__cueLog.length")
            ask(page, CHAIN)
            expect(page.locator('[data-test="wait-cue-dock"]')).to_be_visible(timeout=3000)
            page.wait_for_timeout(500)
            shot(page, "02-pc-1280-chain-first-tool.png")
            expect(page.locator('[data-test="wait-cue-dock"]')).to_be_hidden(timeout=15000)
            log = page.evaluate(f"window.__cueLog.slice({n_log}).filter(e => e.which === 'wait-cue-dock')")
            ons = [e for e in log if e["on"]]
            offs = [e for e in log if not e["on"]]
            assert len(ons) == 1 and len(offs) == 1, log  # 켜짐 · 꺼짐이 한 번씩 — 두 번째 도구에서 깜빡이지 않음
            assert earcons(page) == base + 1, "이어 부른 도구마다 울림"
            results["checks"].append("도구 두 개 연달아 → 표시는 한 번 켜져 끝까지 이어짐(깜빡임 없음) · 효과음 한 번")

            # ---- 3. 그림 무대 머리 -----------------------------------------------------------------------------
            ask(page, DIAGRAM)
            expect(page.locator("#stage")).to_be_visible(timeout=15000)
            page.wait_for_timeout(500)
            ask(page, ASK)
            expect(page.locator('[data-test="wait-cue-stage"]')).to_be_visible(timeout=3000)
            expect(page.locator('[data-test="wait-cue-dock"]')).to_be_visible()
            page.wait_for_timeout(400)
            shot(page, "03-pc-1280-stage-waiting.png")
            hb = page.evaluate("""() => { const b = document.querySelector('.stage-bar').getBoundingClientRect();
                const k = document.querySelector('[data-test="wait-cue-stage"]').getBoundingClientRect();
                return k.right <= b.right + 1 && k.left >= b.left - 1; }""")
            assert hb, "무대 머리 밖으로 넘침"
            results["checks"].append("그림 무대가 열려 있으면 무대 머리와 입력 줄 위에 같은 표시(무대 머리 안에 들어감)")
            expect(page.locator('[data-test="wait-cue-stage"]')).to_be_hidden(timeout=10000)
            page.click("#stageClose")

            # ---- 4. 영상 팝업 중 · 끄기 ------------------------------------------------------------------------
            base = earcons(page)
            page.evaluate("document.getElementById('videoDlg').hidden = false")  # 영상 팝업이 열린 상태(재생 중 흉내)
            ask(page, ASK)
            expect(page.locator('[data-test="wait-cue-dock"]')).to_be_visible(timeout=3000)
            assert earcons(page) == base, "영상 팝업 중인데 효과음"
            assert "media" in page.evaluate("window.__waitcue.stats.silenced")
            expect(page.locator('[data-test="wait-cue-dock"]')).to_be_hidden(timeout=15000)
            page.evaluate("document.getElementById('videoDlg').hidden = true")
            results["checks"].append("영상 팝업(영상 검토 포함)이 열려 있으면 표시만 · 효과음 없음")
            page.click("#infoBtn")
            expect(page.locator("#waitSound")).to_be_checked()
            page.wait_for_timeout(700)  # 정보 메뉴가 다 뜬 뒤
            shot(page, "04-pc-1280-info-toggle.png")
            page.uncheck("#waitSound")
            assert page.evaluate("localStorage.getItem('voice.waitcue.sound')") == "0"
            page.click("h1")
            ask(page, ASK)
            expect(page.locator('[data-test="wait-cue-dock"]')).to_be_visible(timeout=3000)
            assert earcons(page) == base, "끄기 설정인데 효과음"
            expect(page.locator('[data-test="wait-cue-dock"]')).to_be_hidden(timeout=15000)
            page.reload()
            expect(page.locator("#who")).to_have_text("접속 키로 들어옴", timeout=10000)
            page.click("#infoBtn")
            expect(page.locator("#waitSound")).not_to_be_checked()
            page.check("#waitSound")
            assert page.evaluate("localStorage.getItem('voice.waitcue.sound')") == "1"
            results["checks"].append("정보 메뉴 끄기 → 효과음 없음(표시는 있음) · localStorage 에 기억 · 새로 고쳐도 유지 · 다시 켬")
            sound = earcon_peak_dbfs(page)
            assert 0.2 <= sound["secs"] <= 0.4 and sound["dbfs"] <= -20, sound
            results["checks"].append(f"효과음: {sound['freq']}Hz 사인 한 음 {sound['secs']}초 · 봉우리 {sound['dbfs']} dBFS(마이크 되먹임 방지로 아주 작게)")
            page.context.close()

            # ---- 5. 휴대폰 390 · 밤 · 움직임 줄이기 --------------------------------------------------------------
            page = new_page(rt_port, 390, 844, scale=2, mobile=True)
            connect(page)
            ask(page, ASK)
            expect(page.locator('[data-test="wait-cue-dock"]')).to_be_visible(timeout=3000)
            page.wait_for_timeout(400)
            shot(page, "05-mobile-390-waiting.png")
            ov = page.evaluate("""() => { const k = document.querySelector('[data-test="wait-cue-dock"]').getBoundingClientRect();
                return { left: k.left, right: k.right, w: document.documentElement.scrollWidth }; }""")
            assert ov["left"] >= 0 and ov["right"] <= 390 and ov["w"] <= 390, ov
            expect(page.locator('[data-test="wait-cue-dock"]')).to_be_hidden(timeout=15000)
            page.click("#theme")
            page.wait_for_timeout(300)
            ask(page, ASK)
            expect(page.locator('[data-test="wait-cue-dock"]')).to_be_visible(timeout=3000)
            page.wait_for_timeout(400)
            shot(page, "06-mobile-390-dark-waiting.png")
            expect(page.locator('[data-test="wait-cue-dock"]')).to_be_hidden(timeout=15000)
            # 휴대폰 무대
            ask(page, DIAGRAM)
            expect(page.locator("#stage")).to_be_visible(timeout=15000)
            page.wait_for_timeout(800)
            ask(page, ASK)
            expect(page.locator('[data-test="wait-cue-stage"]')).to_be_visible(timeout=3000)
            page.wait_for_timeout(300)
            shot(page, "07-mobile-390-dark-stage-waiting.png")
            hb = page.evaluate("""() => { const b = document.querySelector('.stage-bar').getBoundingClientRect();
                const k = document.querySelector('[data-test="wait-cue-stage"]').getBoundingClientRect();
                return { inside: k.right <= b.right + 1 && k.left >= b.left - 1, w: document.documentElement.scrollWidth }; }""")
            assert hb["inside"] and hb["w"] <= 390, hb
            results["checks"].append("휴대폰 390(낮 · 밤 · 무대 열림): 표시가 화면 안에 들어가고 가로로 넘치지 않음")
            page.context.close()

            page = new_page(rt_port, 1280, 800, scheme="dark", reduced=True)
            connect(page)
            ask(page, ASK)
            expect(page.locator('[data-test="wait-cue-dock"]')).to_be_visible(timeout=3000)
            anim = page.evaluate("""() => ['.wc-dot', '.wc-text'].map(s => getComputedStyle(document.querySelector('[data-test="wait-cue-dock"] ' + s)).animationName)""")
            assert anim == ["none", "none"], anim
            page.wait_for_timeout(300)
            shot(page, "08-pc-1280-dark-reduced-motion.png")
            results["checks"].append("움직임 줄이기(prefers-reduced-motion) → 점 · 글 애니메이션 없음(표시만)")
            page.context.close()

            # ---- 6. 음성 입력 모드 — 표시만, 효과음 0 -------------------------------------------------------------
            page = new_page(dict_port, 1280, 800)
            expect(page.locator('#modeSwitch [data-mode="dictation"]')).to_have_attribute("aria-checked", "true", timeout=10000)
            expect(page.locator("#typeInput")).to_be_enabled(timeout=10000)
            ask(page, ASK)
            page.wait_for_timeout(2500)  # 도구가 2초 걸리는 동안
            expect(page.locator('[data-test="wait-cue-dock"]')).to_be_hidden()
            assert earcons(page) == 0, "음성 입력 모드에서 효과음"
            assert page.evaluate("window.__cueLog.length") == 0, "음성 입력 모드에서 알약이 뜸"
            shot(page, "09-pc-1280-dictation-no-cue.png")
            results["checks"].append("음성 입력 모드: 글이 엔진을 거치지 않고 작업 채팅으로 가므로 알약도 효과음도 없음(기존 안내줄이 기다림을 알림)")
            page.context.close()
            browser.close()
        results["ok"] = True
        return 0
    except Exception as e:
        results["ok"] = False
        results["error"] = f"{type(e).__name__}: {e}"
        try:
            if page is not None:
                page.screenshot(path=str(out / "zz-failure.png"), full_page=True)
        except Exception:
            pass
        return 1
    finally:
        for pr in procs:
            pr.terminate()
        (out / "result.json").write_text(json.dumps(results, ensure_ascii=False, indent=1))
        print(json.dumps(results, ensure_ascii=False, indent=1))
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "wait-cue-shots")))
