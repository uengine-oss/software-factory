"""고른 맥락 · 화면 깜빡임 화면 시험(12-20 · voice-front-context-flicker-fix) — fake 엔진 앞단을 띄우고 Playwright(Chromium)로 붙는다.

  voice/.venv/bin/python tests/e2e/context_flicker_flow.py [<출력 폴더>] [--voice-dir <앞단 코드 폴더>] [--only context|flicker]
  출력 폴더 기본: openspec/changes/voice-front-context-flicker-fix/e2e (사진 · result.json — change 안에만)
  --voice-dir: 다른 판(고치기 전 main 을 꺼낸 폴더)의 앞단 코드로 같은 흐름을 돌려 깜빡임 수치를 견줄 때.

1) 맥락(PC 1280): 칸반 카드 고름(맥락 칩) → 「지금 맥락이 뭐야?」 → 답에 key → 앞단 다시 띄움(프로세스 재시작) → 새로 고침 · 연결 → 같은 물음 → key
   → 음성 입력으로 바꿈 → 같은 물음 → key → 실시간 대화로 되돌림 → key → 「전체」로 풂 → 「맥락 없음」.
2) 깜빡임(PC 1280 · 휴대폰 390): 보드 패널을 연 채 25초 동안 대화(글 · 그림 설명 · 보드 무대 · 보드 다시 읽기)를 이어 가며
   (가) 5 fps 로 화면을 받아 내용 자리(왼쪽 패널 · 무대 · 대화)에 내용이 있는지(가로로 같은 색 = 하늘만 남음)를 센다 → 빈 프레임 수
   (나) 매 프레임(requestAnimationFrame) backdrop-filter 층의 수 · 면적을 센다(노트 앱 doc-panel-scroll-flicker 와 같은 잣대 — macOS 크롬은 큰 흐림 층을 한 프레임씩 빠뜨림).
fake 엔진 대본 = 시험이 정한 모델의 판단. 임시 장부 폴더만 쓴다(진짜 <상태 폴더> · 떠 있는 7860 · 7861 과 다른 빈 포트).
"""
import argparse
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

HERE = Path(__file__).resolve().parents[2]
REPO = HERE.parent
sys.path.insert(0, str(HERE / "tests"))
sys.path.insert(0, str(HERE / "tests" / "e2e"))
sys.path.insert(0, str(HERE))
from fixtures.board_fixture import augment, write_repos_with_docs  # noqa: E402
from board_flow import panel_ready, script as board_script  # noqa: E402

FIXTURE = HERE / "tests" / "fixtures" / "state"
OUT = Path(tempfile.gettempdir()) / "voice-context-flicker"
KEY = "e2e-key-" + os.urandom(4).hex()
TODAY = date.today().isoformat()
CARD = "shop/form-autosave"


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class Front:
    def __init__(self, voice_dir: Path, tmp: Path, port: int):
        self.voice_dir, self.tmp, self.port = voice_dir, tmp, port
        self.say_port = free_port()
        self.proc = None
        self.n = 0

    def start(self):
        env = {**os.environ, "CHANGEBOARD_STATE_DIR": str(self.tmp / "state"), "VOICE_ACCESS_KEY": KEY, "VOICE_LOCAL_ONLY": "0", "VOICE_ENGINE": "fake",
               "VOICE_PORT": str(self.port), "VOICE_SAY_PORT": str(self.say_port), "CHANGEBOARD_REPOS": str(self.tmp / "repos.json"),
               "VOICE_FAKE_CPS": "9", "VOICE_FAKE_SCRIPT": str(self.tmp / "script.json"), "VOICE_DEFAULT_MODE": "realtime"}
        env.pop("VOICE_ALLOWED_LOGINS", None)
        env.pop("VOICE_LOG_DIR", None)
        self.n += 1
        self.proc = subprocess.Popen([str(self.voice_dir / "bin" / "voice-front")], env=env,
                                     stdout=open(self.tmp / f"server{self.n}.log", "w"), stderr=subprocess.STDOUT)
        for _ in range(150):
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.2).close()
                return
            except OSError:
                time.sleep(0.2)
        raise RuntimeError("앞단이 뜨지 않음")

    def stop(self):
        if self.proc is not None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            self.proc = None


def content_blank(png: bytes) -> bool:
    """내용 자리에 내용이 없나 — 하늘 그라데이션은 가로로 같은 색이라, 줄마다 가로 표준편차가 거의 0 이면 하늘만 남은 것."""
    import numpy as np
    from PIL import Image

    a = np.asarray(Image.open(io.BytesIO(png)).convert("L"), dtype="float32")
    return float(a.std(axis=1).mean()) < 1.5


FLICKER_JS = """() => {
  window.__fl = {frames: 0, maxLayers: 0, maxArea: 0, sumLayers: 0, areaSamples: [], panelGone: 0};
  const vw = innerWidth * innerHeight;
  function tick() {
    let n = 0, area = 0;
    for (const e of document.querySelectorAll('.glass, .line, .bp, .stage, .typebar, .top *')) {
      const cs = getComputedStyle(e);
      const bf = cs.backdropFilter || cs.webkitBackdropFilter;
      if (bf && bf !== 'none' && cs.display !== 'none' && cs.visibility !== 'hidden') {
        const r = e.getBoundingClientRect();
        if (r.width * r.height > 0) { n++; area += r.width * r.height; }
      }
    }
    const f = window.__fl; f.frames++; f.sumLayers += n; f.maxLayers = Math.max(f.maxLayers, n); f.maxArea = Math.max(f.maxArea, area / vw);
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
}"""


def main(out: Path, voice_dir: Path, only: str, secs: float, desktop: bool = False) -> int:
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="voice-ctxfl-"))
    shutil.copytree(FIXTURE, tmp / "state")
    augment(tmp / "state", today=TODAY)
    write_repos_with_docs(tmp / "repos.json", tmp / "repo")
    sc = {**board_script(TODAY), "지금 맥락이 뭐야?": {"context": True},
          "여러 줄 답": {"say": "네, 이어서 정리할게요. " * 6}}
    for k in range(30):
        sc[f"지금 맥락이 뭐야? #{k}"] = {"context": True}
    for i in range(40):
        sc[f"잡담 {i}"] = {"say": f"확인했어요 {i} — 보드와 대화를 계속 이어서 볼게요."}
    (tmp / "script.json").write_text(json.dumps(sc, ensure_ascii=False), encoding="utf-8")
    port = free_port()
    front = Front(voice_dir, tmp, port)
    results = {"voice_dir": str(voice_dir), "shots": [], "checks": [], "flicker": {}}
    try:
        front.start()
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])

            def new_page(w, h, scheme="light", mobile=False, dsf=1.5):
                kw = dict(viewport={"width": w, "height": h}, color_scheme=scheme, permissions=["microphone"], device_scale_factor=dsf)
                if mobile:
                    kw.update(has_touch=True, is_mobile=True)
                ctx = browser.new_context(**kw)
                pg = ctx.new_page()
                pg.route("**/www.youtube-nocookie.com/**", lambda r: r.fulfill(status=200, content_type="text/html", body="<html><body></body></html>"))
                return ctx, pg

            def connect(pg):
                pg.goto(f"http://127.0.0.1:{port}/#k={KEY}")
                expect(pg.locator("#who")).to_have_text("접속 키로 들어옴", timeout=10000)
                pg.click("#talk")
                expect(pg.locator(".line.sys", has_text="연결됨")).to_be_visible(timeout=15000)

            def say(pg, text):
                pg.fill("#typeInput", text)
                pg.click("#typeSend")

            def ask_context(pg, want, label):
                q = f"지금 맥락이 뭐야? #{len(results['checks'])}"
                say(pg, q)
                txt = ""
                for _ in range(150):  # 내 질문 줄 뒤에 처음 나온 엔진 말
                    txt = pg.evaluate("""(q) => { const ls = [...document.querySelectorAll('.line')]; const i = ls.findLastIndex(e => e.classList.contains('me') && e.textContent.includes(q));
                        if (i < 0) return ''; const b = ls.slice(i + 1).find(e => e.classList.contains('bot')); return b ? b.textContent : ''; }""", q)
                    if txt:
                        break
                    pg.wait_for_timeout(100)
                assert txt, f"{label}: 엔진이 답하지 않음"
                if want:
                    assert want in txt, f"{label}: 답에 맥락 key 가 없음 — {txt}"
                else:
                    assert CARD not in txt and "board/" not in txt, f"{label}: 풀었는데 맥락을 말함 — {txt}"
                results["checks"].append(f"{label}: 「지금 맥락이 뭐야?」→ {txt}")
                return txt

            if only in ("all", "context"):
                ctx, page = new_page(1280, 800)
                connect(page)
                panel_ready(page).locator(f'.kc[data-key="{CARD}"]').click()
                expect(page.locator("#ctxChip")).to_contain_text(CARD, timeout=8000)
                ask_context(page, CARD, "고른 직후")
                page.screenshot(path=str(out / "01-pc-1280-context-answer.png"))
                results["shots"].append("01-pc-1280-context-answer.png")
                # 앞단 다시 띄움 — 프로세스를 죽이고 다시(기록 파일은 그대로)
                front.stop()
                front.start()
                page.reload()
                expect(page.locator("#who")).to_have_text("접속 키로 들어옴", timeout=15000)
                expect(page.locator("#ctxChip")).to_contain_text(CARD, timeout=10000)  # 화면 맥락 줄은 기록에서
                page.click("#talk")
                expect(page.locator(".app")).to_have_class(re.compile(r"connected"), timeout=15000)
                ask_context(page, CARD, "앞단 다시 띄움 뒤 다시 연결")
                # 연결을 끊었다 다시(다시 연결)
                page.reload()
                expect(page.locator("#who")).to_have_text("접속 키로 들어옴", timeout=15000)
                page.click("#talk")
                expect(page.locator(".app")).to_have_class(re.compile(r"connected"), timeout=15000)
                ask_context(page, CARD, "새로 고침 뒤 다시 연결")
                # 방식 바꿈(실시간 대화 → 음성 입력 → 실시간 대화)
                page.click('#modeSwitch [data-mode="dictation"]')
                expect(page.locator("#dictBtn")).to_be_visible(timeout=8000)
                expect(page.locator("#typeInput")).to_be_enabled(timeout=8000)
                ask_context(page, CARD, "음성 입력으로 바꾼 뒤")
                page.click('#modeSwitch [data-mode="realtime"]')
                expect(page.locator("#talk")).to_be_visible(timeout=8000)
                page.click("#talk")
                expect(page.locator(".app")).to_have_class(re.compile(r"connected"), timeout=15000)
                ask_context(page, CARD, "실시간 대화로 되돌린 뒤")
                # 풀기
                page.locator("#ctxChip .ctx-all").click()
                expect(page.locator("#ctxChip")).to_be_hidden(timeout=8000)
                ask_context(page, None, "맥락을 푼 뒤")
                ctx.close()
                for name, (w, h, scheme, mobile) in {"02-phone-390-context": (390, 844, "light", True),
                                                      "03-phone-390-dark-context": (390, 844, "dark", True)}.items():
                    ctx, pg = new_page(w, h, scheme, mobile, dsf=2)
                    connect(pg)
                    if pg.locator("#ctxChip").is_hidden():
                        pg.evaluate("""async (k) => { await fetch('api/context', {method: 'POST', headers: {'X-Voice-Key': k, 'content-type': 'application/json'}, body: JSON.stringify({key: %s})}); }""" % json.dumps(CARD), KEY)
                    ask_context(pg, None if False else CARD, name)
                    pg.wait_for_timeout(500)
                    pg.screenshot(path=str(out / f"{name}.png"))
                    results["shots"].append(f"{name}.png")
                    ctx.close()

            if only in ("all", "flicker"):
                def measure(pg, label, mobile):
                    pg.evaluate(FLICKER_JS)
                    # 내용을 받을 자리: PC 는 왼쪽 패널(무대가 열리면 무대) · 휴대폰은 화면 가운데
                    clip = {"x": 24, "y": 150, "width": 560, "height": 480} if not mobile else {"x": 16, "y": 220, "width": 358, "height": 420}
                    frames, blanks, t0, blank_at = 0, 0, time.time(), []
                    i = 0
                    nxt = 0.0
                    while time.time() - t0 < secs:
                        el = time.time() - t0
                        if el >= nxt:  # 1.5초마다 대화 · 장면 전환
                            nxt += 1.5
                            i += 1
                            if i == 1 and not mobile:
                                panel_ready(pg).locator(f'.kc[data-key="{CARD}"]').click()
                            if i % 5 == 3 and not mobile:
                                say(pg, "칸반 보여 줘")
                            elif i % 5 == 0 and not mobile:
                                say(pg, "검수 대기 짚으면서 설명해 줘")
                            else:
                                say(pg, f"잡담 {i % 40}")
                            if i % 4 == 0:  # 보드 다시 읽기를 서두른다(실제는 1분마다)
                                pg.evaluate("() => window.__panel && window.__panel.refresh({auto: true})")
                        png = pg.screenshot(clip=clip, type="png")
                        frames += 1
                        if content_blank(png):
                            blanks += 1
                            blank_at.append(round(time.time() - t0, 1))
                            (out / f"blank-{label}-{blanks}.png").write_bytes(png)
                        pg.wait_for_timeout(120)
                    fl = pg.evaluate("() => window.__fl")
                    pg.screenshot(path=str(out / f"04-{label}-active.png"))
                    results["shots"].append(f"04-{label}-active.png")
                    results["flicker"][label] = {"seconds": secs, "captured_frames": frames, "blank_frames": blanks, "blank_at_secs": blank_at,
                                                 "raf_frames": fl["frames"], "backdrop_layers_max": fl["maxLayers"],
                                                 "backdrop_layers_mean": round(fl["sumLayers"] / max(1, fl["frames"]), 2),
                                                 "backdrop_area_max_of_viewport": round(fl["maxArea"], 3)}

                if desktop:  # 실제 Electron 앱(voice/desktop) — 패키지하지 않은 채 DevTools 포트로
                    dbg = free_port()
                    env = {**os.environ, "AICTO_FRONT_URL": f"http://127.0.0.1:{port}", "AICTO_DESKTOP_DEBUG_PORT": str(dbg),
                           "AICTO_DESKTOP_USER_DATA": str(tmp / "userdata"), "AICTO_DESKTOP_FAKE_MEDIA": "1", "AICTO_DESKTOP_MUTE": "1"}
                    env.pop("ELECTRON_RUN_AS_NODE", None)
                    app = subprocess.Popen([str(voice_dir / "desktop" / "node_modules" / ".bin" / "electron"), str(voice_dir / "desktop")],
                                           env=env, stdout=open(tmp / "electron.log", "w"), stderr=subprocess.STDOUT)
                    try:
                        cb = None
                        for _ in range(60):
                            try:
                                cb = p.chromium.connect_over_cdp(f"http://127.0.0.1:{dbg}")
                                break
                            except Exception:
                                time.sleep(0.5)
                        assert cb is not None
                        pg = None
                        for _ in range(60):
                            pg = next((x for c in cb.contexts for x in c.pages if x.url.startswith(f"http://127.0.0.1:{port}")), None)
                            if pg:
                                break
                            time.sleep(0.5)
                        assert pg is not None, f"앱이 앞단을 띄우지 않음 {[x.url for c in cb.contexts for x in c.pages]} {(tmp / 'electron.log').read_text()[-400:]}"
                        pg.goto(f"http://127.0.0.1:{port}/#k={KEY}")
                        pg.reload()
                        connect(pg)
                        measure(pg, "desktop-electron", False)
                    finally:
                        app.terminate()
                        try:
                            app.wait(timeout=10)
                        except subprocess.TimeoutExpired:
                            app.kill()
                else:
                    for label, (w, h, scheme, mobile) in {"pc-1280": (1280, 800, "light", False), "phone-390": (390, 844, "light", True)}.items():
                        ctx, pg = new_page(w, h, scheme, mobile, dsf=1 if not mobile else 1.5)
                        connect(pg)
                        expect(pg.locator("#boardPanel")).to_be_attached()
                        measure(pg, label, mobile)
                        ctx.close()
                if voice_dir == HERE:  # 고친 판 — 빈 프레임 0 · 흐림 층 적게(고치기 전: PC 43개 · 화면의 1.49배 · 휴대폰 78개)
                    for label, f in results["flicker"].items():
                        assert f["blank_frames"] == 0, (label, f)
                        assert f["backdrop_layers_max"] <= 12 and f["backdrop_area_max_of_viewport"] <= 0.3, (label, f)
            browser.close()
    finally:
        front.stop()
        (out / ("result-desktop.json" if desktop else "result.json" if voice_dir == HERE else "result-before.json")).write_text(json.dumps(results, ensure_ascii=False, indent=2))
        shutil.rmtree(tmp, ignore_errors=True)
    print(json.dumps(results["flicker"], ensure_ascii=False))
    for c in results["checks"]:
        print(" -", c)
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default=str(OUT))
    ap.add_argument("--voice-dir", default=str(HERE))
    ap.add_argument("--only", default="all", choices=["all", "context", "flicker"])
    ap.add_argument("--secs", type=float, default=25.0)
    ap.add_argument("--desktop", action="store_true", help="실제 Electron 앱으로 깜빡임만(voice/desktop/node_modules 가 있어야 함)")
    a = ap.parse_args()
    sys.exit(main(Path(a.out), Path(a.voice_dir), a.only, a.secs, a.desktop))
