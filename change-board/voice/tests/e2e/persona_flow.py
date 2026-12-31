"""가상 직원 얼굴 · 목소리(change persona-avatar-ai-cto) — 화면 시험. fake 엔진 + 시험용 목소리 서버(녹음 한 줄 · 모델 없음), 실제 브라우저 · 실제 소리 길.

  VOICE_AVATAR_DIR=<얼굴 자료 폴더> .venv/bin/python tests/e2e/persona_flow.py [<출력 폴더>] [--real <목소리 서버 주소>]
  얼굴 자료가 없으면 얼굴 시험은 건너뛴다(자료는 저장소에 없음). --real 이면 그 목소리 서버로 지연 · 끊김 · 입과 소리의 차이만 잰다.
  출력 폴더 기본: openspec/changes/persona-avatar-ai-cto/e2e (사진 · result.json)
"""
import argparse
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dash_server import VOICE, launch  # noqa: E402
from voice_stub import WAV, VoiceStub  # noqa: E402

OUT = VOICE.parent / "openspec" / "changes" / "persona-avatar-ai-cto" / "e2e"
FACE_DIR = os.environ.get("VOICE_AVATAR_DIR", "")
LONG = "지금 열려 있는 일은 여섯 건이에요. 그 가운데 검수를 기다리는 일이 한 건 있어요. 나머지 다섯 건은 구현하고 있어요. 급한 일은 없어요."
MIXED = "성공률은 97%, 응답은 1,250ms 예요.\n\n| 이름 | 값 |\n|---|---|\n| 가 | 1 |\n\nPR 387 을 먼저 보세요."
SCRIPT = {"지금 뭐 돌고 있어?": {"say": LONG}, "숫자로 알려 줘": {"say": MIXED}, "그만": {"say": "네, 멈췄어요."},
          "밀스톤 영상 다시 찍어": {"call": "readback", "args": {"text": "밀스톤 change 영상 다시 찍기", "heard": "$heard"}}, "짧게": {"say": "네, 한 건이에요."}}
ARGS = ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", "--autoplay-policy=no-user-gesture-required",
        "--enable-gpu", "--use-angle=metal", "--ignore-gpu-blocklist"]
# 브라우저가 실제로 받는 소리의 크기를 30ms 마다 적는다(#botAudio 에 붙은 원격 소리)
METER = """() => { const w = window.__meter = { rows: [] }; const a = document.getElementById('botAudio')
  const ctx = new AudioContext(); const an = ctx.createAnalyser(); an.fftSize = 1024; const buf = new Float32Array(1024); let src, st
  setInterval(() => { if (a.srcObject && a.srcObject !== st) { st = a.srcObject; src && src.disconnect(); src = ctx.createMediaStreamSource(st); src.connect(an) }
    if (!st) return; an.getFloatTimeDomainData(buf); let s = 0; for (const x of buf) s += x * x; w.rows.push([performance.now(), Math.sqrt(s / 1024)]) }, 30) }"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default=str(OUT))
    ap.add_argument("--real", default="")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    res = {"voice_server": "실제(이 맥의 Qwen3-TTS)" if a.real else "시험용(녹음)", "face": bool(FACE_DIR), "checks": [], "shots": [], "measured": {}}
    ok = lambda s: (res["checks"].append(s), print("ok ·", s, flush=True))  # noqa: E731
    stub = None if a.real else VoiceStub()
    env = {"VOICE_PERSONA_TTS_URL": a.real or stub.url, "VOICE_FAKE_VOICE_WAV": str(WAV), "VOICE_PERSONA_FIRST_WAIT": "5" if a.real else "1.5",
           "VOICE_PERSONA_STALL_WAIT": "4" if a.real else "1.5", **({"VOICE_AVATAR_DIR": FACE_DIR} if FACE_DIR else {})}

    def shot(pg, name):
        pg.wait_for_timeout(250)
        pg.screenshot(path=str(out / name))
        res["shots"].append(name)

    def enter(br, url, w=1280, h=800, **kw):
        ctx = br.new_context(viewport={"width": w, "height": h}, permissions=["microphone"], locale="ko-KR", color_scheme="light",
                             service_workers="block", **kw)
        pg = ctx.new_page()
        pg.errors, pg.asked = [], []
        pg.on("pageerror", lambda e: pg.errors.append(str(e)))
        pg.on("request", lambda r: pg.asked.append(r.url))
        pg.add_init_script("window.__personaLog = true")
        pg.goto(url)
        pg.wait_for_function("() => document.getElementById('modeInfo').textContent", timeout=20000)
        pg.wait_for_timeout(500)
        return pg

    def dark(pg, name):
        """어두운 화면 — 사진을 남기고, 고르기 창의 글이 바탕과 뚜렷이 갈리는지(4.5 이상) 잰다."""
        pg.evaluate("() => { document.documentElement.dataset.theme = 'dark' }")
        pg.wait_for_timeout(300)
        shot(pg, name)
        low = pg.evaluate("""() => {
          const cv = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
          const rgba = (c) => { cv.clearRect(0, 0, 1, 1); cv.fillStyle = c; cv.fillRect(0, 0, 1, 1); const d = cv.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
          const over = (a, b) => [0, 1, 2].map((i) => a[i] * a[3] + b[i] * (1 - a[3]));
          const lum = (c) => { const [r, g, b] = c.map((v) => ((v /= 255) <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
          const ground = (n) => { const up = []; for (; n; n = n.parentElement) up.push(rgba(getComputedStyle(n).backgroundColor)); return up.reverse().reduce((b, a) => over(a, b), [11, 16, 38]); };
          return [...document.querySelectorAll('#ajPop legend, #ajPop span, #ajPop small, #ajPop p')].filter((n) => n.checkVisibility() && n.textContent.trim() && !n.closest('label')?.querySelector(':disabled')).map((n) => {
            const b = ground(n), f = over(rgba(getComputedStyle(n).color), b), [x, y] = [lum(f), lum(b)].sort((p, q) => q - p);
            return [n.textContent.trim().slice(0, 20), Math.round((x + 0.05) / (y + 0.05) * 10) / 10];
          }).filter((r) => r[1] < 4.5);
        }""")
        pg.evaluate("() => { document.documentElement.dataset.theme = 'light' }")
        assert low == [], low

    def heavy(pg):
        return [u for u in pg.asked if "/face/" in u or "three.js" in u]

    def pick(pg, sel):
        pg.click("#ajBtn")
        expect(pg.locator("#ajPop")).to_be_visible()
        pg.click(sel)
        pg.wait_for_timeout(300)
        pg.keyboard.press("Escape")

    def connect(pg):
        if pg.locator(".app.connected").count() == 0:
            pg.click("#talk")
        pg.wait_for_selector(".app.connected", timeout=20000)
        pg.wait_for_timeout(600)
        pg.evaluate(METER)

    def ask(pg, text):
        n = pg.locator("#lines .line.bot").count()
        pg.fill("#typeInput", text)
        t = pg.evaluate("() => performance.now()")
        pg.click("#typeSend")
        expect(pg.locator("#lines .line.bot")).to_have_count(n + 1, timeout=10000)
        return t, pg.evaluate("() => performance.now()")

    def loud(pg):
        return [r for r in pg.evaluate("() => window.__meter.rows") if r[1] > 0.004]

    def speaking(pg, on=True, timeout=15000):
        pg.wait_for_function("(on) => (document.getElementById('state').dataset.state === 'speaking') === on", arg=on, timeout=timeout)

    with launch(SCRIPT, extra_env=env) as s, sync_playwright() as p:
        br = p.chromium.launch(channel="chrome", args=ARGS)
        # 1) 외부 접속 — 고르는 단추도, 얼굴 자료 요청도 없음 · 서버도 막음
        if not a.real:
            pg = enter(br, s["remote"], 390, 844)
            expect(pg.locator("#ajBtn")).to_be_hidden()
            codes = pg.evaluate("""async () => { const h = { 'X-Voice-Key': localStorage.getItem('voice-key') }; const out = []
              for (const [m, u] of [['GET', 'api/persona'], ['POST', 'api/persona'], ['POST', 'api/persona/hush'], ['GET', 'api/persona/face/scene.json']])
                out.push((await fetch(u, { method: m, headers: h, body: m === 'POST' ? '{"voice":"persona"}' : undefined })).status)
              return out }""")
            assert codes == [403] * 4, codes
            assert [u for u in heavy(pg) if "api/persona" not in u] == []
            shot(pg, "p01-remote-390.png")
            pg.context.close()
            ok("외부 접속 화면에는 얼굴 · 목소리 단추가 없고 서버도 네 경로를 403 으로 막음")

        # 2) 아무것도 고르지 않은 화면 — 3D 를 받지 않음 · 기존 목소리 그대로
        pg = enter(br, s["url"])
        expect(pg.locator("#ajBtn")).to_be_visible()
        if not a.real:
            shot(pg, "p02-pc-off.png")
            connect(pg)
            ask(pg, "지금 뭐 돌고 있어?")
            speaking(pg)
            pg.wait_for_timeout(800)
            assert loud(pg) and not stub.said and heavy(pg) == [], (len(loud(pg)), stub.said, heavy(pg))
            assert pg.evaluate("() => document.getElementById('botAudio').muted") is False
            ok("고르지 않으면 기존 목소리로 말하고 3D 파일 · 얼굴 자료를 하나도 받지 않음")
            pg.click("#typeInput")
            ask(pg, "그만")
            speaking(pg, False)

        # 3) 가상 직원 목소리 — 연결된 채 바꾸면 다시 잇고 소리가 남
        pick(pg, "[name=ajVoice][value=persona]")
        if not a.real:
            expect(pg.locator(".line.sys", has_text="다시 연결").last).to_be_visible(timeout=8000)
        connect(pg)
        first, gaps = [], []
        for q in (["지금 뭐 돌고 있어?", "숫자로 알려 줘", "짧게"] * (2 if a.real else 1)):
            pg.wait_for_timeout(900)  # 앞말의 꼬리(브라우저에 쌓인 소리)가 다 나간 뒤부터 잰다
            pg.evaluate("() => { window.__meter.rows.length = 0 }")
            t0, _ = ask(pg, q)
            speaking(pg)
            speaking(pg, False, 40000)
            rows = loud(pg)
            first.append(round(rows[0][0] - t0))
            gaps.append(round(max((b[0] - a_[0] for a_, b in zip(rows, rows[1:])), default=0)))
        res["measured"]["first_sound_ms"] = first
        res["measured"]["longest_quiet_ms"] = gaps
        assert max(first) < 3000, first
        if stub:
            assert any("천이백오십" in x for x in stub.said) and not any("|" in x for x in stub.said)
            expect(pg.locator(".line.bot", has_text="| 가 | 1 |").last).to_be_visible()
        assert [u for u in heavy(pg)] == []
        ok(f"가상 직원 목소리로 말함 — 글을 보낸 뒤 첫 소리 {statistics.median(first)}ms(가운데값, 말 듣기 · 엔진 시간은 빠짐). 얼굴을 끈 채면 3D 를 받지 않음")

        # 4) 얼굴 켜기 — 소리는 얼굴의 길로만, 입은 들리는 소리에
        if FACE_DIR:
            t = time.monotonic()
            pick(pg, "#ajFaceOn")
            pg.wait_for_selector("#ajFace[data-state=ready]", timeout=60000)
            res["measured"]["face_ready_ms"] = round((time.monotonic() - t) * 1000)
            pg.wait_for_function("() => document.getElementById('botAudio').muted", timeout=5000)
            pg.evaluate("() => window.__persona.face.reset()")
            ask(pg, "지금 뭐 돌고 있어?")
            speaking(pg)
            pg.wait_for_timeout(2600)
            shot(pg, "p03-pc-face-talking.png")
            speaking(pg, False, 40000)
            pg.wait_for_timeout(600)
            st = pg.evaluate("() => ({ ...window.__persona.face.stats(), frames: window.__persona.face.frames.filter((f) => f.heard !== null) })")
            fr = [f for f in st["frames"] if f["shown"] is not None and not f["dead"]]
            off = sorted(abs(f["heard"] - f["shown"]) * 1000 for f in fr)
            talk = [f for f in fr if f["lv"] > 0.02]
            res["measured"].update(fps=round(st["fps"], 1), lip_offset_ms_p50=round(off[len(off) // 2], 1), lip_offset_ms_p95=round(off[int(len(off) * .95)], 1),
                                   lip_frames=len(fr), delay_ms=st["delay"] * 1000)
            assert len(fr) > 100 and off[int(len(off) * .95)] < 45, (len(fr), off[int(len(off) * .95)])
            assert max(f["jaw"] for f in talk) > 0.06, "말하는데 입이 움직이지 않음"
            assert pg.evaluate("() => document.getElementById('botAudio').muted") is True
            ok(f"얼굴을 켜면 재생 요소는 소리를 끄고 얼굴의 소리 길 하나로만 남. 초당 {st['fps']:.0f}장, 들리는 소리와 입의 차이 p95 {off[int(len(off) * .95)]:.0f}ms")

        if a.real:
            res["errors"] = pg.errors
            (out / "result-real.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
            print(json.dumps(res["measured"], ensure_ascii=False))
            br.close()
            return 0

        # 5) 끼어들기 — 소리가 멎고, 들려주지 못한 부분은 흐리게
        ask(pg, "지금 뭐 돌고 있어?")
        speaking(pg)
        pg.wait_for_timeout(2500)
        pg.fill("#typeInput", "밀스톤 영상 다시 찍어")  # 답이 소리 없는 되읽기라, 끊긴 뒤의 조용함과 되읽기가 새지 않는 것을 함께 본다
        t = pg.evaluate("() => performance.now()")
        pg.click("#typeSend")
        expect(pg.locator(".line.readback.waiting")).to_be_visible(timeout=5000)
        pg.wait_for_timeout(1500)
        cut = pg.locator(".line.bot .unheard").last
        expect(cut).to_be_attached(timeout=5000)
        assert cut.inner_text().strip().endswith("급한 일은 없어요."), cut.inner_text()
        rows = pg.evaluate("(t) => window.__meter.rows.filter((r) => r[0] > t)", t)
        quiet = max(r[0] for r in rows if r[1] > 0.004) - t
        res["measured"]["barge_quiet_ms"] = round(quiet)
        assert quiet < 600, quiet
        assert not [r for r in rows if r[0] > t + 700 and r[1] > 0.004], "되읽기가 소리로 샘"
        speaking(pg, False)
        shot(pg, "p04-pc-cut.png")
        ok(f"글로 끼어들면 {quiet:.0f}ms 안에 소리가 멎고, 들려주지 못한 글은 흐리게 남음. 이어진 되읽기는 카드로만 보이고 소리가 없음")

        # 6) 다시 열어도 고른 것이 남음 · 앞 대화는 들은 데까지
        pg.reload()
        pg.wait_for_function("() => document.querySelectorAll('#lines .line').length > 2", timeout=15000)
        last = pg.locator(".line.bot.replay .text").all_inner_texts()
        assert last[-1].startswith("지금 열려") and not last[-1].endswith("없어요."), last[-2:]
        if FACE_DIR:
            pg.wait_for_selector("#ajFace[data-state=ready]", timeout=60000)
        pg.click("#ajBtn")
        pg.wait_for_timeout(400)
        assert pg.locator("[name=ajVoice][value=persona]").is_checked() and pg.locator("#ajFaceOn").is_checked() == bool(FACE_DIR)
        shot(pg, "p05-pc-pop.png")
        dark(pg, "p13-pc-dark.png")
        pg.keyboard.press("Escape")
        ok("새로 고쳐도 고른 목소리와 얼굴이 남고, 끊긴 답은 들은 데까지만 다시 그려짐. 어두운 화면에서도 고르기 창의 글이 잘 보임")

        # 7) 그림 전체 화면 — 얼굴은 숨고 말은 이어짐
        connect(pg)
        pg.click("#infoBtn")
        expect(pg.locator("#engine")).to_contain_text("목소리 가상 직원(이 맥)", timeout=5000)
        pg.click("#infoBtn")
        if FACE_DIR:
            pg.evaluate("() => window.__voiceUI.stage.offer('flowchart LR\\n  A[브라우저] --> B[앞단] --> C[엔진]', '구조', { force: true })")
            pg.wait_for_timeout(1200)
            shot(pg, "p06-pc-stage-face.png")
            ask(pg, "지금 뭐 돌고 있어?")
            speaking(pg)
            pg.click("#stageBig")
            pg.wait_for_timeout(700)
            expect(pg.locator("#ajFace")).to_be_hidden()
            n = pg.evaluate("() => window.__persona.face.stats().drawn")
            pg.evaluate("() => { window.__meter.rows.length = 0 }")
            pg.wait_for_timeout(900)
            assert pg.evaluate("() => window.__persona.face.stats().drawn") - n < 5, "보이지 않는 얼굴을 계속 그림"
            assert loud(pg), "전체 화면에서 말이 끊김"
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(700)
            if pg.locator(".app.stage-big").count():
                pg.click("#stageBig")
            expect(pg.locator("#ajFace")).to_be_visible(timeout=5000)
            n = pg.evaluate("() => window.__persona.face.stats().drawn")
            pg.wait_for_timeout(600)
            assert pg.evaluate("() => window.__persona.face.stats().drawn") > n + 5
            speaking(pg, False, 40000)
            pg.click("#stageClose")
            ok("그림 전체 화면에서는 얼굴을 숨기고 그리지 않으며 말은 이어짐. 돌아오면 다시 그림")

        # 8) 목소리 서버가 도중에 멈춤 — 글은 남고 까닭 · 비용을 알린 뒤 다음 답부터 기존 목소리
        stub.mode, stub.after = "cut", len(stub.said) + 1
        ask(pg, "지금 뭐 돌고 있어?")
        expect(pg.locator(".line.voice-fallback").last).to_contain_text("기존 목소리", timeout=10000)
        note = pg.locator(".line.voice-fallback").last.inner_text()
        assert "비용" in note and pg.locator(".line.bot .text").last.inner_text().endswith("급한 일은 없어요.")
        speaking(pg, False)
        assert not pg.evaluate("() => [...document.querySelectorAll('.wait-cue')].some((n) => n.checkVisibility())"), "소리를 기다리는 표시가 남음"
        shot(pg, "p07-pc-fallback.png")
        said = len(stub.said)
        pg.evaluate("() => { window.__meter.rows.length = 0 }")
        ask(pg, "짧게")
        speaking(pg)
        pg.wait_for_timeout(700)
        assert loud(pg) and len(stub.said) == said
        assert pg.locator(".line.voice-fallback").count() == 1
        ok("목소리 서버가 도중에 끊기면 그 답은 글로 온전히 남고, 까닭과 비용을 알린 뒤 다음 답부터 기존 목소리로 말함: " + note.strip())
        pg.click("#talk")
        pg.wait_for_function("() => !document.querySelector('.app.connected')")

        if FACE_DIR:  # 얼굴을 불러오는 중에 ✕ — 칸이 바로 사라지고 다 받은 뒤에도 뜨지 않음
            pg.click("#ajFaceOff")
            pick(pg, "#ajFaceOn")
            pg.click("#ajFaceOff")
            expect(pg.locator("#ajFace")).to_be_hidden(timeout=300)
            pg.wait_for_function("() => !window.__persona.busy", timeout=60000)
            assert pg.locator("#ajFace").is_hidden() and pg.evaluate("() => window.__persona.face === null && localStorage.getItem('voice-persona-face') === '0'")

        # 9) 목소리 서버가 꺼진 채 연결 — 처음부터 기존 목소리
        stub.close()
        pg.click("#talk")
        expect(pg.locator(".line.voice-fallback").last).to_contain_text("켜지 않았어요", timeout=15000)
        pg.click("#ajBtn")
        expect(pg.locator("#ajVoiceNote")).to_be_visible(timeout=5000)
        shot(pg, "p08-pc-pop-down.png")
        pg.keyboard.press("Escape")
        assert not pg.errors, pg.errors
        pg.context.close()
        ok("목소리 서버가 꺼져 있으면 까닭을 보이고 기존 목소리로 연결함")

    stub = VoiceStub()
    env["VOICE_PERSONA_TTS_URL"] = stub.url
    with launch(SCRIPT, remote=False, extra_env=env) as s, sync_playwright() as p:
        br = p.chromium.launch(channel="chrome", args=ARGS)
        # 10) 음성 입력의 읽어 주기 — 짧은 답만 읽고, 멈추기 단추와 글 보내기로 멈춤
        pg = enter(br, s["url"], 390, 844)
        pg.click('#modeSwitch [aria-checked="true"]')  # 휴대폰 폭에서는 지금 방식 알약 하나 — 누르면 바뀐다
        pg.wait_for_function("() => document.querySelector('.app').dataset.mode === 'dictation'")
        md = s["tmp"] / "a.md"
        md.write_text("## 정리\n\n본문은 읽지 않아요.\n\n| 이름 | 값 |\n|---|---|\n| 가 | 1 |\n", encoding="utf-8")

        def orchestrator(text):
            subprocess.run([str(VOICE / "bin" / "say"), text, "--md", str(md), "--port", str(s["say_port"])], check=True, capture_output=True)

        pg.evaluate("() => window.__persona.h.reconnect()")
        pg.wait_for_selector(".app.connected", timeout=20000)
        orchestrator("두 가지로 정리했어요.")
        expect(pg.locator(".line.notice").last).to_contain_text("두 가지로", timeout=10000)
        pg.wait_for_timeout(800)
        assert stub.said == [], stub.said
        ok("음성 입력의 읽어 주기는 기본 꺼짐 — 소리를 만들지 않음")
        pick(pg, "#ajRead")
        pg.wait_for_selector(".app.connected", timeout=20000)
        pg.wait_for_timeout(1200)
        orchestrator("세 가지를 확인했어요. 첫째는 화면이에요. 둘째는 소리예요. 셋째는 기록이에요.")
        expect(pg.locator("#ajHush")).to_be_visible(timeout=10000)
        shot(pg, "p09-m-reading.png")
        assert not any("본문" in x for x in stub.said) and pg.locator(".line.bot:not(.notice)").count() == 0
        pg.click("#ajHush")
        speaking(pg, False, 2000)
        expect(pg.locator("#ajHush")).to_be_hidden()
        n = len(stub.said)
        pg.wait_for_timeout(1200)
        assert len(stub.said) == n
        orchestrator("한 번 더 정리했어요. 이번에는 길게 말해 볼게요. 계속 이어서 말할게요.")
        expect(pg.locator("#ajHush")).to_be_visible(timeout=10000)
        pg.fill("#typeInput", "고마워")
        pg.click("#typeSend")
        speaking(pg, False, 2500)
        ok("읽어 주기를 켜면 짧은 답만 읽고 본문 · 표는 화면에만, 「그만 읽기」나 글 보내기로 바로 멈춤")

        # 11) 휴대폰 폭 — 얼굴 · 고르기 창이 넘치지 않음
        if FACE_DIR:
            pick(pg, "#ajFaceOn")
            pg.wait_for_selector("#ajFace[data-state=ready]", timeout=60000)
            pg.wait_for_timeout(500)
            shot(pg, "p10-m-face.png")
            pg.click("#ajBtn")
            shot(pg, "p11-m-pop.png")
            dark(pg, "p14-m-dark.png")
            pg.keyboard.press("Escape")
            sway = """async (still) => { const { Behavior } = await import(new URL('face/behavior.js', location.href)); const b = new Behavior(7, null, () => still);
                b.set('speaking'); let m = 0; for (let i = 0; i < 600; i++) { const r = b.tick(1 / 60, 0.5); m = Math.max(m, Math.abs(r.yaw), Math.abs(r.pitch), Math.abs(r.roll), Math.abs(r.breath)); } return m; }"""
            assert pg.evaluate(sway, True) == 0 and pg.evaluate(sway, False) > 0.01, "움직임 줄이기 설정에서도 고개가 움직임"
        assert pg.evaluate("() => document.documentElement.scrollWidth") <= 390
        assert not pg.errors, pg.errors
        pg.context.close()
        ok("휴대폰 폭(390)에서 옆으로 넘치지 않음")

        # 12) 얼굴이 안 되는 경우 — 까닭을 보이고 소리는 이어짐
        if FACE_DIR:
            for name, setup, want in (
                ("webgl", lambda q: q.add_init_script("const g = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function (k, ...a) { return /webgl/.test(k) ? null : g.call(this, k, ...a) }"), "보여 줄 수 없어요"),
                ("asset", lambda q: q.route("**/api/persona/face/head.bin", lambda r: r.fulfill(status=404)), "불러오지 못했어요")):
                pg = enter(br, s["url"])
                setup(pg)
                pg.evaluate("() => localStorage.setItem('voice-persona-face', '1')")
                pg.reload()
                expect(pg.locator(".line.face-fail")).to_contain_text(want, timeout=30000)
                expect(pg.locator("#ajFace")).to_be_hidden()
                pg.click('[data-mode="realtime"]')
                pg.wait_for_timeout(500)
                connect(pg)
                ask(pg, "짧게")
                speaking(pg)
                pg.wait_for_timeout(500)
                assert loud(pg) and pg.evaluate("() => document.getElementById('botAudio').muted") is False
                if name == "webgl":
                    shot(pg, "p12-pc-no-webgl.png")
                pg.context.close()
            ok("3D 를 그릴 수 없거나 얼굴 자료가 없으면 까닭을 보이고 소리는 원래 길로 이어짐")
        br.close()
    stub.close()

    # 13) 차려 두지 않은 맥 — 단추 자체가 없음
    with launch(SCRIPT, remote=False) as s, sync_playwright() as p:
        br = p.chromium.launch(channel="chrome", args=ARGS)
        pg = enter(br, s["url"])
        expect(pg.locator("#ajBtn")).to_be_hidden()
        assert [u for u in pg.asked if "persona/" in u or "/face/" in u or "three.js" in u] == []
        br.close()
        ok("얼굴 자료 자리와 목소리 서버를 정하지 않은 맥에서는 지금 화면과 같음")
    (out / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(json.dumps(res["measured"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
