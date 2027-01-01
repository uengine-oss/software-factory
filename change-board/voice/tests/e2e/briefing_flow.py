"""주간 보고 화면 시험(weekly-briefing-by-persona) — fake 엔진 · 지어낸 큐카드 · 가짜 목소리 서버 · 지어낸 영상 · 임시 장부. 진짜 장부 · 목소리 서버 · 모델은 부르지 않는다.

  .claude/tools/reclock.sh run weekly-briefing-by-persona-e2e -- voice/.venv/bin/python voice/tests/e2e/briefing_flow.py [<출력 폴더>] [묶음 …]
  묶음: dictation(음성 입력 — 목소리 서버가 읽음) · realtime(실시간 대화가 읽음) · slow(실시간 대화가 늦게 열림) · end(실시간 대화가 받아 주지 않음) · remote(밖에서 접속) · phone(휴대폰 390 · 밤 · 넓은 화면의 밤) — 안 적으면 모두

지키는 것
- 발표: 자막 · 강조 · 기존 영상의 그 대목(소리 없이)이 문장과 함께 넘어가고, 장면 끝에서 멈춰 「다음」을 기다린다. 넘기기 단추는 작업 채팅에 한 줄도 남기지 않는다.
- 보다가 묻기: 발표가 멈추고 실시간 대화가 답한 뒤, 끊긴 문장부터 다시 읽는다. 음성 입력 방식이면 물음 동안만 빌리고 고른 방식은 그대로다.
- 목소리 서버가 늦거나 없으면 자막으로, 실시간 대화가 안 되면 원문을 작업 채팅으로.
- 비공개 일은 이 맥에서만. 글이 실시간 대화에 실리지 않는다.
"""
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dash_server import VOICE, launch  # noqa: E402
from fixtures.persona_stub import PersonaStub  # noqa: E402
from fixtures.briefing_fixture import CARDS, SECRET, route_videos, write_briefing  # noqa: E402

OUT = VOICE.parent / "openspec" / "changes" / "weekly-briefing-by-persona" / "e2e"
SHARE = [b[0] for b in CARDS["notes/share-links"]["sum"]["beats"]]
VEILED = "고객 비공개 물음의 답을 보는 동안에는 실시간 대화를 닫아 둬요"
ASK, ANSWER, GO_ON = "링크는 언제까지 열려 있어?", "끄기 전까지는 계속 열려 있어요.", "이어서 해 줘"
SCRIPT = {ASK: {"say": ANSWER}, GO_ON: {"call": "briefing", "args": {"action": "play"}}, "보고 시작해 줘": {"call": "briefing", "args": {"action": "start"}},
          "다음 장면 보여 줘": {"call": "briefing", "args": {"action": "next"}}}
OTHER = "찾기 창을 조금 더 넓게 해 줘"
MORE, BOTH, LAST = "받은 사람도 고칠 수 있어?", "끄기 전까지 열려 있고, 받은 사람은 읽기만 할 수 있어요.", "누가 열었는지도 알 수 있어?"  # 여는 동안 하나 더 · 답을 못 들은 채 끊김
END = ("first", "expired_secret_key", "invalid_request_error", "401")  # 가짜 OpenAI 서버가 연결하자마자 거절(tests/engine_stub.py)
FACE = """() => { window.__faceLog = []; const say = (n) => (...a) => { window.__faceLog.push(n + (typeof a[0] === 'boolean' ? ':' + a[0] : '')); };
  window.__persona.face = { attach: async (s) => window.__faceLog.push('attach ' + s.getAudioTracks().length), speech: say('speech'), cut: say('cut'), detach: say('detach'), state: say('state'), dispose: say('dispose') }; }"""


def main(out: Path, parts: list[str]) -> int:
    out.mkdir(parents=True, exist_ok=True)
    res = {"shots": [], "checks": []}
    ok = lambda s: (res["checks"].append(s), print("ok ·", s, flush=True))  # noqa: E731
    tts = PersonaStub()
    def shot(pg, name):
        pg.wait_for_timeout(350)
        pg.screenshot(path=str(out / name))
        res["shots"].append(name)

    with sync_playwright() as p:
        br = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", "--autoplay-policy=no-user-gesture-required"])

        def page(url, films=None, **kw):
            ctx = br.new_context(viewport={"width": 1280, "height": 800}, permissions=["microphone"], **kw) if "viewport" not in kw else br.new_context(permissions=["microphone"], **kw)
            route_videos(ctx, films)
            pg = ctx.new_page()
            pg.errors = []
            pg.on("pageerror", lambda e: pg.errors.append(str(e)))
            pg.goto(url)
            pg.wait_for_function("() => window.__brief && window.__dictation.info", timeout=20000)
            return pg

        log = lambda pg: [x["what"] for x in pg.evaluate("() => __brief.log")]  # noqa: E731
        st = lambda pg: pg.evaluate("() => ({ scene: __brief.scene?.id, level: __brief.level, beat: __brief.beat, playing: __brief.playing, done: __brief.done, talking: __brief.talking, lent: __brief.lent, mode: __dictation.mode, reader: __brief.reader, away: __brief.suspended })")  # noqa: E731

        def until(pg, js, ms=15000):
            try:
                pg.wait_for_function("() => { const b = __brief; return " + js + " }", timeout=ms)
            except Exception as e:
                pg.screenshot(path=str(out / "fail.png"))
                raise AssertionError(f"기다린 것: {js} · 지금: {st(pg)} · 기록: {log(pg)[-8:]} · {pg.errors}") from e

        act = lambda pg, a: pg.locator(f'.brief-bar [data-act="{a}"]').click()  # noqa: E731

        def type_(pg, text):
            pg.fill("#typeInput", text)
            pg.click("#typeSend")

        def closed(pg):
            """유료 엔진이 켜진 채 남지 않았다 — 다시 이어진 것은 답이 오는 길(음성 입력)뿐. 엔진이 있으면 화면의 글이 닿아 true 다."""
            try:
                pg.wait_for_function("() => !__dictation.lent && !__dictation._conn && document.querySelector('.app').classList.contains('connected')", timeout=25000)
            except Exception as e:
                pg.screenshot(path=str(out / "fail.png"))
                d = pg.evaluate("() => [__dictation.lent, !!__dictation._conn, __dictation.linked, __dictation.wants, document.querySelector('.app').className, document.getElementById('lines').innerText.slice(-300)]")
                raise AssertionError(f"돌려준 뒤 답이 오는 길이 이어지지 않음 · {d} · {st(pg)} · {log(pg)[-8:]}") from e
            assert pg.evaluate("() => __screen.tell()") is False, st(pg)

        env = {"VOICE_PERSONA_TTS_URL": tts.url, "BRIEFING_SAY_CLAUDE": f"{sys.executable} {VOICE}/tests/fixtures/brief_judge_stub.py"}

        if "dictation" in parts:
            with launch(SCRIPT, remote=False, setup=write_briefing, extra_env={**env, "VOICE_DEFAULT_MODE": "dictation"}) as s:
                inbox = lambda: (s["state"] / "voice-inbox.jsonl").read_text(encoding="utf-8").splitlines() if (s["state"] / "voice-inbox.jsonl").exists() else []  # noqa: E731
                raw = lambda: [json.loads(x) for x in inbox()]  # noqa: E731
                modes = s["tmp"] / "voice" / "modes.json"
                films: list = []
                pg = page(s["url"], films)
                shot(pg, "b01-entry.png")
                pg.evaluate(FACE)
                pg.click("#briefOpen")
                until(pg, "b.scene?.id === 'open' && b.beat === 1")
                expect(pg.locator(".bs-toc li")).to_have_count(5)
                shot(pg, "b02-open.png")
                res["next_ms"] = pg.evaluate("""() => new Promise((ok) => { const t = performance.now(); document.querySelector('.brief-bar [data-act="next"]').click();
                    const see = () => document.querySelector('.bs-points li') && __brief.scene.id === 'notes/share-links' ? ok(Math.round(performance.now() - t)) : requestAnimationFrame(see); see(); })""")
                assert res["next_ms"] < 1000, res["next_ms"]   # 단추로 넘기면 1초 안에 다음 장면
                until(pg, "b.scene?.id === 'notes/share-links' && b.beat === 1")
                expect(pg.locator(".stage-caption")).to_contain_text("이제 노트에서 링크 하나를")
                expect(pg.locator(".bs-points li.on")).to_have_text("노트마다 읽기 전용 링크를 만듭니다")
                pg.wait_for_function("() => document.querySelector('.bs-media').classList.contains('live')", timeout=8000)
                assert "mute=1" in films[0] and "start=6" in films[0] and "shareDemo01" in films[0], films
                shot(pg, "b03-scene.png")
                until(pg, "b.beat === 2")
                pg.wait_for_function("() => { const c = __brief.clip; return c.yt.time() >= 24 && c.yt.time() < 33 }", timeout=6000)  # 다음 볼거리는 같은 영상의 다른 대목
                until(pg, "b.done", 30000)
                pg.wait_for_timeout(1500)
                assert st(pg)["scene"] == "notes/share-links" and not raw(), (st(pg), raw())
                expect(pg.locator('.brief-bar [data-act="next"]')).to_have_class("bb bb-next ready")
                assert [t for t in tts.said if t in SHARE] == SHARE, tts.said
                face = pg.evaluate("() => __faceLog")
                assert [x for x in face if x != "cut"][0] == "attach 1" and "speech:true" in face and "speech:false" in face and pg.evaluate("() => __brief.voice.toFace"), face
                ok("한 장면: 문장마다 자막 · 강조 · 기존 영상의 그 대목이 함께 넘어가고 끝에서 멈춤. 소리는 얼굴이 켜져 있으면 얼굴로")

                act(pg, "detail")
                expect(pg.locator("#videoDlg")).to_be_visible()
                assert "shareDemo01" in pg.locator("#videoFrame").get_attribute("src")
                pg.click("#videoClose")
                until(pg, "b.level === 'detail' && !b.playing")
                shot(pg, "b04-detail.png")
                act(pg, "play") if pg.locator('.brief-bar [data-act="play"]').count() else pg.locator('.brief-bar [data-act="toggle"]').click()
                until(pg, "b.playing && b.level === 'detail'")
                act(pg, "how")
                until(pg, "b.level === 'how' && b.beat === 1")
                pg.wait_for_function("() => document.querySelectorAll('#stageCanvas svg .vf-on, #stageCanvas svg .focus-on, .stage .on').length > 0 || __brief.stage.steps[1].found > 0", timeout=8000)
                shot(pg, "b05-how.png")
                act(pg, "how")  # 다시 누르면 기존 설명 영상
                expect(pg.locator("#videoDlg")).to_be_visible()
                assert "shareHow002" in pg.locator("#videoFrame").get_attribute("src")
                pg.click("#videoClose")
                bar = pg.evaluate("() => { const r = document.querySelector('.brief-bar').getBoundingClientRect(); return [...document.querySelectorAll('.brief-bar button')].filter((b) => b.offsetParent && b.getBoundingClientRect().right > r.right - 4).map((b) => b.textContent) }")
                assert not bar, bar
                act(pg, "up")
                until(pg, "b.level === 'sum' && !b.playing")
                ok("자세히(기존 데모 영상 팝업 → 닫으면 자세히 쪽) · 어떻게 만들었나(설계 그림 위에서) · 위로")

                pg.locator('.brief-bar [data-act="toggle"]').click()
                until(pg, "b.playing && b.beat === 1")
                type_(pg, "다음 거 보자")
                until(pg, "b.scene.id === 'notes/quick-search' && b.playing")
                assert not raw(), raw()
                pg.locator(".brief-undo").last.click()
                pg.wait_for_function("() => ![...document.querySelectorAll('.brief-undo')].some((b) => !b.disabled)", timeout=8000)
                time.sleep(0.5)
                assert [r["heard"] for r in raw()] == ["다음 거 보자"] and raw()[0]["screen"]["change"], raw()
                type_(pg, "찾기 창을 조금 더 넓게 해 줘")
                pg.wait_for_function("() => !document.getElementById('typeInput').value", timeout=10000)
                assert [r["heard"] for r in raw()][-1] == "찾기 창을 조금 더 넓게 해 줘" and st(pg)["scene"] == "notes/quick-search"
                ok("말로 넘기기: 넘기는 말은 작업 채팅에 가지 않고, 되돌리면 원문 그대로 감. 시키는 말은 하던 대로 원문이 작업 채팅으로")

                # ★ 보다가 묻기
                act(pg, "prev")
                until(pg, "b.scene.id === 'notes/share-links' && b.beat === 1")
                n0, read0 = len(raw()), len(tts.said)
                type_(pg, ASK)
                until(pg, "b.talking === 'on'")
                k = pg.evaluate("() => __brief.held.k")
                expect(pg.locator(".line.bot", has_text=ANSWER)).to_be_visible(timeout=10000)
                expect(pg.locator(".stage-caption")).to_have_text(ANSWER)
                x = st(pg)
                assert x["mode"] == "realtime" and x["lent"] and not x["playing"] and x["scene"] == "notes/share-links", x
                expect(pg.locator('.brief-bar [data-act="toggle"]')).to_have_text("이어 듣기")
                assert not modes.exists() or "realtime" not in modes.read_text(), "고른 방식이 바뀜"
                assert pg.evaluate("() => !__persona.guest && document.getElementById('botAudio').muted && __faceLog.filter((x) => x === 'attach 1').length >= 2"), "답하는 동안 얼굴이 실시간 대화의 소리로 돌아가지 않음"
                ctx_note = pg.evaluate("() => __screen.sent.at(-1).stage.brief")
                assert "이제 노트에서 링크 하나를" in ctx_note["cue"] and ctx_note["change"] == "notes/share-links", ctx_note
                shot(pg, "b06-ask-realtime.png")
                pg.locator('.brief-bar [data-act="toggle"]').click()
                until(pg, f"b.playing && b.beat === {k}")
                x = st(pg)
                assert x["mode"] == "dictation" and not x["lent"] and x["reader"] == "voice" and not pg.evaluate("() => document.querySelector('.app').classList.contains('connected')"), x
                assert len(raw()) == n0, raw()
                until(pg, "b.voice.toFace")
                pg.evaluate("() => __persona.setFace(false)")  # 읽는 도중에 얼굴을 끔 — 소리는 스피커로 이어진다
                assert pg.evaluate("() => __brief.voice.toFace === false && !!__persona.guest"), log(pg)[-4:]
                until(pg, "b.done", 30000)
                ok(f"발표 중에 물으면 {k + 1}번째 문장에서 멈추고 실시간 대화가 답한 뒤, 「이어 듣기」를 누르면 그 문장부터 다시 읽음(고른 방식은 음성 입력 그대로 · 연결은 닫힘)")

                pg.locator('.brief-bar [data-act="toggle"]').click()
                until(pg, "b.playing && b.beat === 2")
                pg.click('.brief-bar [data-act="ask"]')
                until(pg, "b.talking === 'on'")
                expect(pg.locator('.brief-bar [data-act="ask"]')).to_have_text("듣는 중")
                k = pg.evaluate("() => __brief.held.k")
                type_(pg, GO_ON)
                until(pg, f"b.playing && b.beat === {k}")
                assert st(pg)["mode"] == "dictation" and st(pg)["reader"] == "voice", st(pg)
                pg.wait_for_timeout(800)
                assert GO_ON not in ((s["state"] / "voice-inbox.jsonl").read_text(encoding="utf-8") if (s["state"] / "voice-inbox.jsonl").exists() else "")   # 화면을 움직인 말은 넘기지 않는다
                ok("「질문하기」로 물을 수도 있고, 말로 「이어서」라고 하면 끊긴 문장부터 이어 감")

                # 물은 뒤 단추가 아닌 길로 넘겨도 빌린 실시간 대화는 돌려준다 — 유료 엔진이 발표까지 읽지 않게
                pg.click('.brief-bar [data-act="ask"]')
                until(pg, "b.talking === 'on' && b.lent")
                pg.click(".brief-bar .bb-list")
                pg.locator(".bb-toc-row").nth(2).click()
                until(pg, "b.i === 2 && b.playing && b.reader === 'voice'")
                assert st(pg)["mode"] == "dictation" and not st(pg)["lent"] and not st(pg)["talking"], st(pg)
                pg.click('.brief-bar [data-act="ask"]')
                until(pg, "b.talking === 'on' && b.lent")
                pg.evaluate("() => __brief.stage.onDot(0)")                                   # 단계 점
                until(pg, "b.i === 2 && b.playing && b.reader === 'voice'")
                assert st(pg)["mode"] == "dictation" and not st(pg)["lent"], st(pg)
                ok("물은 뒤 장면 목록이나 단계 점으로 넘겨도 실시간 대화를 먼저 닫고 이 맥의 목소리로 읽음")

                # 비공개 일 — 이 맥에는 보이지만 실시간 대화에는 싣지 않는다
                type_(pg, "휴지통 만든 거 보여 줘")
                until(pg, "b.i === 3")
                ids = pg.evaluate("() => __brief.deck.scenes.map((s) => s.id)")
                pg.evaluate("(i) => __brief.enter(i)", ids.index("vault/unlock"))
                until(pg, "b.scene.id === 'vault/unlock' && b.playing")
                expect(pg.locator('.brief-bar [data-act="ask"]')).to_be_hidden()
                assert "금고" not in json.dumps(pg.evaluate("() => __brief.where()"), ensure_ascii=False)
                n0 = len(raw())
                pg.evaluate("() => __dictation.h.hangUp()")   # 답이 오는 길이 끊긴 채 물어도 어느 일인지는 남는다
                pg.wait_for_function("() => !document.querySelector('.app').classList.contains('connected')", timeout=10000)
                assert st(pg)["scene"] == "vault/unlock", st(pg)
                type_(pg, "이 금고 앱은 누가 써?")
                pg.wait_for_function("() => !document.getElementById('typeInput').value", timeout=10000)
                assert raw()[-1]["heard"] == "이 금고 앱은 누가 써?" and raw()[-1]["screen"]["change"] == "vault/unlock" and len(raw()) == n0 + 1 and st(pg)["mode"] == "dictation"
                # 그 답의 그림이 떠서 보고가 비켜 선 뒤에 이어서 물어도 비공개로 남는다 — 나중에 여는 실시간 대화에 넘기지 않게
                pg.wait_for_function("() => document.querySelector('.app').classList.contains('connected')", timeout=15000)
                subprocess.run([str(VOICE / "bin" / "say"), "그림으로 정리했어요.", "--ref", raw()[-1]["id"], "--md", "-", "--port", str(s["say_port"])], input="```mermaid\nflowchart LR\n  a[열쇠] --> b[지점]\n```\n",
                               text=True, check=True, capture_output=True)
                until(pg, "b.suspended")
                type_(pg, "지점은 몇 곳이야?")
                pg.wait_for_function("() => !document.getElementById('typeInput').value", timeout=10000)
                assert raw()[-1]["heard"] == "지점은 몇 곳이야?" and [x.get("hush") for x in raw()[-2:]] == [True, True] and len(raw()) == n0 + 2, raw()[-2:]
                pg.evaluate("() => __brief.back()")
                until(pg, "!b.suspended && b.scene.id === 'vault/unlock'")
                pg.evaluate("() => __brief.enter(1)")                                         # 묻고 공개 장면으로 넘긴 뒤에 답의 그림이 떠도 같다
                until(pg, "b.scene.id === 'notes/share-links' && b.playing")
                subprocess.run([str(VOICE / "bin" / "say"), "하나 더 정리했어요.", "--ref", raw()[-1]["id"], "--md", "-", "--port", str(s["say_port"])], input="```mermaid\nflowchart LR\n  c[금고] --> d[감사]\n```\n",
                               text=True, check=True, capture_output=True)
                until(pg, "b.suspended && b.veiled()")
                n1 = len(raw())
                type_(pg, ASK)                                                                # 묻는 말이어도 실시간 대화를 열지 않는다
                pg.wait_for_function("() => !document.getElementById('typeInput').value", timeout=10000)
                pg.evaluate("() => __brief.stage.onAsk({ label: '감사' })")
                pg.wait_for_timeout(1200)
                assert [x.get("hush") for x in raw()[n1:]] == [True, True] and "감사" in raw()[-1]["heard"] and not st(pg)["lent"], raw()[n1:]
                pg.evaluate("() => { __brief.back(); }")
                until(pg, "!b.suspended && !b.veiled() && b.playing")
                n1, told = len(raw()), pg.locator(".line.bot", has_text=ANSWER).count()
                type_(pg, ASK)                                                                # 다른 것을 묻느라 빌린 대화가 열려 있을 때 그 답이 오면 — 엔진에 읽히지 않고, 대화를 닫는다
                until(pg, "b.talking === 'on' && b.lent", 25000)
                expect(pg.locator(".line.bot", has_text=ANSWER)).to_have_count(told + 1, timeout=15000)
                bots = pg.locator(".line.bot").count()
                subprocess.run([str(VOICE / "bin" / "say"), "또 정리했어요.", "--ref", raw()[-1]["id"], "--md", "-", "--port", str(s["say_port"])], input="```mermaid\nflowchart LR\n  e[금고지기] --> f[교대]\n```\n",
                               text=True, check=True, capture_output=True)
                expect(pg.locator(".line.sys", has_text=VEILED)).to_have_count(1, timeout=25000)
                until(pg, "b.veiled() && !b.lent")
                type_(pg, "교대는 언제 해?")
                pg.wait_for_function("() => !document.getElementById('typeInput').value", timeout=10000)
                assert [(x["heard"], x.get("hush")) for x in raw()[n1:]] == [("교대는 언제 해?", True)] and st(pg)["mode"] == "dictation", raw()[n1:]
                assert pg.locator(".line.bot").count() == bots, "비공개 답을 엔진이 읽음"
                closed(pg)
                pg.evaluate("() => { __brief.back(); }")
                until(pg, "!b.suspended && !b.veiled() && b.playing")
                type_(pg, ASK)                                                                # 앞서 받은 그 그림을 빌린 대화가 열린 채 「크게 보기」로 다시 띄워도 닫는다
                until(pg, "b.talking === 'on' && b.lent", 25000)
                expect(pg.locator(".line.bot", has_text=ANSWER)).to_have_count(told + 2, timeout=15000)
                pg.locator("figure.mermaid-fig", has_text="금고지기").last.locator("+ .wide-btn").click()
                until(pg, "b.veiled() && b.suspended && !b.lent")
                expect(pg.locator(".line.sys", has_text=VEILED)).to_have_count(2, timeout=10000)
                closed(pg)
                pg.evaluate("() => { __brief.back(); }")
                until(pg, "!b.suspended && !b.veiled() && b.playing")
                ok("비공개 일은 이 맥에서만 보이고, 그 장면에서 물으면 실시간 대화 대신 작업 채팅으로 감. 답의 그림에 비켜 선 동안 이어서 물어도 비공개로 남고, 빌린 대화가 열려 있을 때 그런 그림이 오거나 다시 띄우면 대화를 닫음")

                # 발표 중에 작업 채팅의 답을 읽어 주면(음성 입력의 읽어 주기) 겹치지 않게 비켰다가 그 문장부터
                pg.evaluate("async () => { const h = __dictation.h.headers(); h.set('Content-Type', 'application/json'); await fetch('api/persona', { method: 'POST', headers: h, body: JSON.stringify({ read: true }) }) }")
                pg.evaluate("async () => { await __dictation.h.hangUp(); await __dictation.ensure() }")
                pg.wait_for_function("() => document.querySelector('.app').classList.contains('connected')", timeout=15000)
                pg.evaluate("() => __brief.enter(1)")
                until(pg, "b.playing && b.beat === 1")
                subprocess.run([str(VOICE / "bin" / "say"), "찾기 창 고치는 일은 방금 끝났어요. 카드에서 결과를 볼 수 있어요.", "--port", str(s["say_port"])], check=True, capture_output=True)
                until(pg, "!b.playing && b.yielded")
                k = pg.evaluate("() => __brief.held.k")
                until(pg, f"b.playing && b.beat === {k}", 20000)
                ok("발표 중에 작업 채팅의 답을 소리로 읽어 주면 발표가 비켰다가, 그 말이 끝난 뒤 하던 문장부터 이어짐")

                # 카드 보기로 비켜 섰다가 돌아오기
                pg.evaluate("(i) => __brief.enter(i)", ids.index("notes/add-trash-bin"))
                until(pg, "b.scene.id === 'notes/add-trash-bin' && b.beat === 1")
                pg.locator(".bs-foot button", has_text="카드 보기").click()
                until(pg, "b.suspended")
                shot(pg, "b07-card.png")
                pg.click(".bb-back")
                until(pg, "!b.suspended && b.scene.id === 'notes/add-trash-bin' && b.playing && b.beat >= 1")
                ok("카드를 열면 보고가 비켜 서고, 돌아오면 보던 문장부터")

                # 목소리가 늦거나 없을 때
                pg.evaluate("() => { __brief.voice.cache.clear(); __brief.voice.ready.clear() }")
                tts.delay = 12
                for f in (s["state"] / "briefing" / "voice").glob("*.wav"):
                    f.unlink()
                pg.evaluate("() => __brief.first()")
                until(pg, "b.scene.id === 'open' && b.beat === 1", 14000)
                assert "late" in log(pg), log(pg)[-6:]
                expect(pg.locator(".stage")).to_have_class(__import__("re").compile("brief-late"))
                tts.delay, tts.up = 0, False
                pg.evaluate("() => { __brief.deck.voice = false; return __brief.first() }")
                until(pg, "b.reader === 'caption' && b.done", 25000)
                tts.up = True
                ok("목소리가 늦으면 기다리지 않고 자막으로 넘어가며 알리고, 서버가 없으면 처음부터 자막으로 끝까지")

                # 끝까지
                for i in range(1, len(ids)):
                    pg.evaluate("(i) => __brief.enter(i, 'sum', 0, { play: false })", i)
                    pg.wait_for_timeout(120)
                    shot(pg, f"b08-{i}-{ids[i].replace('/', '--')}.png")
                assert ids[-2:] == ["rest", "close"], ids
                assert pg.locator('.brief-bar [data-act="next"]').is_disabled()
                pg.reload()
                pg.wait_for_function("() => window.__brief && window.__dictation.info")
                pg.click("#briefOpen")
                until(pg, "b.scene?.id === 'open'")
                pg.evaluate("() => __brief.enter(2, 'sum', 1, { play: false })")
                pg.wait_for_timeout(500)
                pg.reload()
                pg.wait_for_function("() => window.__brief && window.__dictation.info")
                type_(pg, "지금까지 진행된 보고 좀 보자")
                until(pg, "b.active && b.scene?.id === 'open'")
                expect(pg.locator(".bs-foot button", has_text="보던 장면부터 이어 보기")).to_be_visible()
                pg.select_option(".bs-past", index=1)                                         # 지난 보고를 다녀와도 보던 자리는 남는다
                until(pg, "b.deck.edition && b.scene.id === 'open'")
                expect(pg.locator(".bs-foot button", has_text="보던 장면부터 이어 보기")).to_have_count(0)
                act(pg, "next")
                until(pg, "b.i === 1")
                pg.wait_for_timeout(300)
                act(pg, "first")
                until(pg, "b.i === 0")
                pg.select_option(".bs-past", index=0)
                until(pg, "!b.deck.edition && b.scene.id === 'open'")
                pg.locator(".bs-foot button", has_text="보던 장면부터 이어 보기").click()
                until(pg, f"b.scene.id === '{ids[2]}' && b.beat >= 1")
                assert not pg.errors, pg.errors
                ok("처음부터 끝까지 넘겨 보고, 새로 고친 뒤 「지금까지 진행된 보고 좀 보자」라고 하면 다시 떠서 보던 데서 이어 볼 수 있음. 지난 보고를 다녀와도 같음")
                pg.context.close()

        if "realtime" in parts:
            with launch(SCRIPT, remote=False, setup=write_briefing, extra_env=env, cps="14") as s:
                pg = page(s["url"])
                pg.click("#talk")
                expect(pg.locator(".line.sys", has_text="연결됨")).to_be_visible(timeout=15000)
                said0 = len(tts.said)
                type_(pg, "보고 시작해 줘")
                until(pg, "b.active && b.playing && b.reader === 'live' && b.beat === 1")
                type_(pg, "다음 장면 보여 줘")
                until(pg, "b.scene.id === 'notes/share-links' && b.playing && b.beat === 1")
                k = st(pg)["beat"]
                type_(pg, ASK)
                until(pg, "!b.playing && b.talking === 'on'")
                expect(pg.locator(".line.bot", has_text=ANSWER)).to_be_visible(timeout=10000)
                k = pg.evaluate("() => __brief.held.k")
                shot(pg, "r01-ask.png")
                type_(pg, GO_ON)
                until(pg, f"b.playing && b.beat === {k} && b.reader === 'live'")
                until(pg, "b.done", 30000)
                steps = [x for x in log(pg) if x.startswith("read")]
                assert steps[-1] == f"read live {k}", steps
                body = " ".join(pg.locator("#lines .line").all_inner_texts())
                assert SHARE[1] not in body and SHARE[2] not in body, body[-400:]
                assert len(tts.said) == said0, "실시간 대화가 읽는데 목소리 서버도 읽음"
                ok("실시간 대화가 켜져 있으면 그 목소리가 문장을 차례로 읽고, 끼어들면 답한 뒤 끊긴 문장부터 이어 감(읽은 문장은 말풍선으로 남지 않음)")
                act(pg, "next")
                until(pg, "b.scene.id === 'notes/quick-search' && b.playing && b.beat === 1")
                act(pg, "next")  # 읽는 도중에 넘김
                until(pg, "b.i === 3 && b.playing && b.beat === 1", 20000)
                pg.locator('.brief-bar [data-act="toggle"]').click()
                until(pg, "!b.playing")
                pg.wait_for_timeout(1200)
                assert not st(pg)["playing"], st(pg)
                ids = pg.evaluate("() => __brief.deck.scenes.map((s) => s.id)")
                pg.evaluate("(i) => __brief.enter(i)", ids.index("vault/unlock"))
                until(pg, "b.scene.id === 'vault/unlock' && b.playing && b.reader === 'voice'")
                sent = json.dumps(pg.evaluate("() => __screen.sent"), ensure_ascii=False)
                assert SECRET["title"] not in sent and SECRET["line"] not in sent and SECRET["sum"]["beats"][0][0] not in sent, "비공개 글이 실시간 대화에 실림"
                assert not pg.errors, pg.errors
                act(pg, "how")
                until(pg, "b.level === 'how' && b.playing")
                node = pg.locator("#stageCanvas g.node", has_text="고객 지문 판독기")
                expect(node).to_be_visible()
                box = node.bounding_box()
                pg.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)      # 그림의 요소를 누름 — 밖의 엔진으로 가지 않는다
                expect(pg.locator(".line.sys", has_text="실시간 대화로 보내지 않아요").last).to_be_visible()
                pg.wait_for_timeout(700)
                sent = json.dumps(pg.evaluate("() => __screen.sent"), ensure_ascii=False)
                assert "비공개 일" in sent and not [x for x in ("금고", "지문", SECRET["title"]) if x in sent], "비공개 그림이 화면 보고에 실림"
                assert "지문 판독기" not in " ".join(pg.locator("#lines .line.me").all_inner_texts()), "비공개 그림의 요소를 엔진에 물음"
                ok("읽는 도중에 넘기면 곧 다음 장면을 읽고, 비공개 장면은 이 맥의 목소리가 읽으며 글도, 그림에서 누른 요소도 실시간 대화에 싣지 않음")
                hist = "".join(f.read_text(encoding="utf-8") for f in (s["tmp"] / "voice").rglob("*.json*") if "history" in f.name or "conversation" in str(f))
                assert SHARE[2] not in hist, "읽은 문장이 대화 기록에 남음: " + hist[max(0, hist.index(SHARE[2]) - 700):][:900]
                same = "() => { const x = __screen.sent.at(-1).stage.brief; return !!x && JSON.stringify(x.scenes.map((s) => s.id)) === JSON.stringify(__brief.deck.scenes.map((s) => s.id)) }"
                for edition in (pg.evaluate("() => __brief.deck.past[0]"), ""):                   # 지난 보고 · 이번 보고 — 실시간 대화가 아는 장면 번호는 늘 화면의 것
                    pg.evaluate("(e) => __brief.start({ edition: e })", edition)
                    until(pg, f"b.deck.edition === '{edition}' && b.scene.id === 'open'")
                    pg.wait_for_function(same, timeout=5000)
                assert pg.evaluate("() => __brief.act('goto', 99)") == "그 번호의 장면은 없어요"
                ok("실시간 대화가 아는 장면 번호는 화면의 목록과 같고, 지난 보고를 골라도 같음")
                pg.click("#talk")  # 끊기 — 이제 목소리 서버가 읽는다
                pg.evaluate("() => __brief.enter(1)")
                until(pg, "b.playing && b.reader === 'voice'")
                ok("도중에 실시간 대화를 끊으면 이 맥의 목소리로 이어짐")
                # 실시간 대화의 목소리로 가상 직원을 고른 사람 — 앞단이 문장을 가상 직원 목소리로 읽는다
                pg.evaluate("async () => { const h = __dictation.h.headers(); h.set('Content-Type', 'application/json'); await fetch('api/persona', { method: 'POST', headers: h, body: JSON.stringify({ voice: 'persona' }) }); __brief.pause() }")
                pg.click("#talk")
                pg.wait_for_function("() => document.querySelector('.app').classList.contains('connected')", timeout=15000)
                pg.wait_for_timeout(500)
                said0 = len(tts.said)
                pg.evaluate("() => __brief.enter(1)")
                until(pg, "b.playing && b.reader === 'live' && b.beat === 1", 20000)
                type_(pg, ASK)
                until(pg, "!b.playing && b.talking === 'on'")
                k = pg.evaluate("() => __brief.held.k")
                expect(pg.locator(".line.bot", has_text=ANSWER).last).to_be_visible(timeout=10000)
                type_(pg, GO_ON)
                until(pg, f"b.playing && b.beat === {k} && b.reader === 'live'", 20000)
                until(pg, "b.done", 40000)
                assert [t for t in tts.said[said0:] if t in SHARE][-1] == SHARE[-1] and any(ANSWER in t for t in tts.said[said0:]), tts.said[said0:]
                assert not pg.errors, pg.errors
                ok("실시간 대화의 목소리로 가상 직원을 고르면 발표와 답을 모두 가상 직원 목소리로 읽고, 끼어들기와 이어 듣기도 같음")
                pg.context.close()

        if "end" in parts:  # 실시간 대화가 받아 주지 않음(키 · 한도 …) — 물음은 버려지지 않고 작업 채팅으로
            stub = subprocess.Popen([sys.executable, str(VOICE / "tests" / "engine_stub.py"), *END], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            try:
                url = stub.stdout.readline().strip()
                with launch(SCRIPT, remote=False, setup=write_briefing, extra_env={**env, "VOICE_DEFAULT_MODE": "dictation", "VOICE_ENGINE": "openai-realtime", "VOICE_OPENAI_REALTIME_URL": url,
                                                                                    "OPENAI_API_KEY": "sk-test-not-real", "VOICE_OPENAI_RETRANSCRIBE_MODEL": ""}) as s:
                    pg = page(s["url"])
                    pg.click("#briefOpen")
                    until(pg, "b.scene?.id === 'open'")
                    act(pg, "next")
                    until(pg, "b.scene.id === 'notes/share-links' && b.beat === 1")
                    type_(pg, ASK)
                    expect(pg.locator(".line.sys", has_text=re.compile("작업 채팅(에 넘겼어요|으로 넘길게요). 답은 나중에 글로 와요"))).to_be_visible(timeout=25000)
                    expect(pg.locator(".receipt")).to_be_visible(timeout=10000)   # 넘긴 뒤에 뜨는 접수 번호
                    rows = [json.loads(x)["heard"] for x in (s["state"] / "voice-inbox.jsonl").read_text(encoding="utf-8").splitlines()]
                    x = st(pg)
                    assert rows == [ASK] and x["mode"] == "dictation" and not x["lent"] and not x["playing"], (rows, x)
                    assert pg.locator("#lines .line.me", has_text=ASK).count() == 1, pg.locator("#lines").inner_text()
                    shot(pg, "e01-no-realtime.png")
                    pg.locator('.brief-bar [data-act="toggle"]').click()
                    until(pg, "b.playing && b.reader === 'voice' && b.beat >= 1")
                    pg.evaluate("""() => { const f = window.fetch; window.fetch = async (u, o) => { if (String(u).includes('api/mode') && String(o?.body).includes('"once":true')) await new Promise((ok) => setTimeout(ok, 1500)); return f(u, o); }; }""")  # 방식이 바뀌기 전에 둘째를 묻게
                    type_(pg, ASK)
                    until(pg, "b.talking === 'opening' && __dictation.mode === 'dictation'")
                    type_(pg, MORE)                                                               # 여는 동안 하나 더 — 둘 다 넘어간다
                    for _ in range(100):
                        rows = [json.loads(x)["heard"] for x in (s["state"] / "voice-inbox.jsonl").read_text(encoding="utf-8").splitlines()]
                        if len(rows) >= 3:
                            break
                        pg.wait_for_timeout(200)
                    assert rows == [ASK, ASK, MORE], rows
                    assert not pg.errors, pg.errors
                    ok("실시간 대화가 받아 주지 않으면 까닭을 알리고, 물음은 한 번만 작업 채팅으로 넘어가며 발표는 이어짐. 여는 동안 둘을 물었으면 둘 다 넘어감")
                    pg.context.close()
            finally:
                stub.kill()

        if "slow" in parts:  # 실시간 대화가 늦게 열림 — 여는 동안의 물음이 사라지지 않고, 인사 없이 그 물음에 바로 답한다
            stub = subprocess.Popen([sys.executable, str(VOICE / "tests" / "engine_stub.py"), "talk", "1.2", json.dumps({f"{ASK}\n{MORE}": BOTH, ASK: ANSWER, LAST: None})], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            try:
                url = stub.stdout.readline().strip()
                with launch(SCRIPT, remote=False, setup=write_briefing, extra_env={**env, "VOICE_DEFAULT_MODE": "dictation", "VOICE_ENGINE": "openai-realtime", "VOICE_OPENAI_REALTIME_URL": url,
                                                                                    "OPENAI_API_KEY": "sk-test-not-real", "VOICE_OPENAI_RETRANSCRIBE_MODEL": ""}) as s:
                    pg = page(s["url"])
                    pg.click("#briefOpen")
                    until(pg, "b.scene?.id === 'open'")
                    act(pg, "next")
                    until(pg, "b.scene.id === 'notes/share-links' && b.beat === 1")
                    type_(pg, ASK)
                    expect(pg.locator(".line.bot", has_text=ANSWER)).to_be_visible(timeout=25000)
                    pg.wait_for_timeout(1500)
                    assert pg.locator(".line.bot .text").all_inner_texts() == [ANSWER], pg.locator("#lines").inner_text()
                    stub.stdin.write("\n")
                    stub.stdin.flush()
                    items = json.loads(stub.stdout.readline())
                    who = [x[0] for x in items]
                    assert who == ["system", "user", "답"] and SHARE[3] in items[0][1] and items[1][1] == ASK, items   # 큐카드 → 물음 → 답 하나
                    inbox = s["state"] / "voice-inbox.jsonl"
                    assert not inbox.exists() or not inbox.read_text(encoding="utf-8").strip()
                    shot(pg, "s01-answer-first.png")
                    ok("실시간 대화가 늦게 열려도 물음이 사라지지 않고, 인사 없이 그 장면의 큐카드 뒤에 물음이 닿아 답 하나만 옴")
                    pg.locator('.brief-bar [data-act="toggle"]').click()
                    until(pg, "b.playing && !b.talking && b.reader === 'voice'")
                    type_(pg, ASK)
                    until(pg, "b.talking === 'opening'")
                    pg.locator('.brief-bar [data-act="toggle"]').click()                          # 여는 도중에 이어 듣는다
                    until(pg, "b.playing && !b.talking")
                    expect(pg.locator(".line.sys", has_text="답을 듣기 전에 실시간 대화를 닫았어요 — 작업 채팅에 넘겼어요")).to_be_visible(timeout=25000)
                    expect(pg.locator(".receipt")).to_be_visible(timeout=10000)
                    assert [json.loads(x)["heard"] for x in inbox.read_text(encoding="utf-8").splitlines()] == [ASK]
                    x = st(pg)
                    assert x["mode"] == "dictation" and not x["lent"], x
                    closed(pg)
                    assert not pg.errors, pg.errors
                    ok("여는 도중에 발표를 이어 들으면 그 물음은 버려지지 않고 작업 채팅으로 넘어감. 열던 실시간 대화는 남지 않음")
                    type_(pg, ASK)
                    until(pg, "b.talking === 'opening'")
                    type_(pg, MORE)                                                               # 여는 동안 하나 더 물음
                    expect(pg.locator(".line.bot", has_text=BOTH)).to_be_visible(timeout=25000)
                    stub.stdin.write("\n")
                    stub.stdin.flush()
                    assert [x[0] for x in json.loads(stub.stdout.readline())][-3:] == ["system", "user", "답"]   # 둘을 모아 큐카드 뒤에 한 번에
                    type_(pg, LAST)                                                               # 빌린 동안 이어서 묻고, 답을 듣기 전에 끊김
                    until(pg, f"b.asked.length === 1 && b.asked[0].text === {json.dumps(LAST)}")
                    pg.wait_for_timeout(600)
                    stub.stdin.write("cut\n")
                    stub.stdin.flush()
                    expect(pg.locator(".line.sys", has_text="답을 듣기 전에 실시간 대화가 끊겼어요 — 작업 채팅에 넘겼어요")).to_be_visible(timeout=25000)
                    assert [json.loads(x)["heard"] for x in inbox.read_text(encoding="utf-8").splitlines()] == [ASK, LAST]
                    assert pg.locator("#lines .line.me", has_text=LAST).count() == 1, pg.locator("#lines").inner_text()
                    assert st(pg)["mode"] == "dictation" and not st(pg)["lent"], st(pg)
                    ok("여는 동안 한 물음 둘은 모아서 답을 듣고, 이어서 한 물음도 답을 듣기 전에 끊기면 작업 채팅으로 한 번 넘어감")
                    said = lambda: [json.loads(x) for x in inbox.read_text(encoding="utf-8").splitlines()]  # noqa: E731
                    told = pg.locator(".line.sys", has_text="답을 듣기 전에 실시간 대화를 닫았어요 — 작업 채팅에 넘겼어요")
                    for n, a in enumerate(("toggle", "next", "end"), 1):                          # 다 열린 뒤, 답을 듣기 전에 사람이 이어 듣거나 넘기거나 닫음
                        here = pg.evaluate("() => __brief.scene.title")
                        type_(pg, LAST)
                        until(pg, "b.talking === 'on' && b.asked.length === 1")
                        act(pg, a)
                        expect(told).to_have_count(n + 1, timeout=25000)                     # 여는 도중에 닫은 것까지
                        pg.wait_for_timeout(600)
                        rows = said()
                        assert [x["heard"] for x in rows] == [ASK, LAST] + [LAST] * n and here in json.dumps(rows[-1], ensure_ascii=False), (a, here, rows)   # 한 번만, 물은 장면과 함께
                        assert st(pg)["mode"] == "dictation" and not st(pg)["lent"], st(pg)
                        closed(pg)
                        if a != "end":
                            until(pg, "b.playing && b.reader === 'voice'")
                    ok("다 열린 뒤 답을 듣기 전에 이어 듣거나 넘기거나 보고를 닫아도 그 물음은 물은 장면과 함께 작업 채팅으로 한 번 넘어감")
                    pg.click("#briefOpen")
                    until(pg, "b.active && b.scene")
                    title = pg.evaluate("() => { __brief.enter(1); return __brief.deck.scenes[1].title }")
                    until(pg, "b.playing && b.scene.id === 'notes/share-links' && b.beat === 1")
                    n0 = len(said())
                    type_(pg, ASK)
                    until(pg, "b.talking === 'opening'")
                    type_(pg, MORE)
                    until(pg, "b.asked.length === 2")
                    act(pg, "next")                                                               # 여는 동안 둘을 묻고 넘김 — 둘 다, 물은 장면과 함께
                    expect(told).to_have_count(5, timeout=25000)
                    pg.wait_for_timeout(600)
                    rows = said()[n0:]
                    assert [x["heard"] for x in rows] == [ASK, MORE] and all(title in json.dumps(x, ensure_ascii=False) for x in rows), rows
                    ok("여는 동안 한 물음 둘은 답을 듣기 전에 넘겨도 하나도 빠지지 않고 차례대로 작업 채팅으로 넘어감")
                    # 마이크로 한 말 — 녹음을 시작한 때의 장면이 붙는다. 받아쓴 글은 그 뒤에 온 것처럼(묻는 말 · 그 밖의 말)
                    for text, opens in ((ASK, True), (OTHER, False)):
                        pg.evaluate("() => { __brief.enter(1) }")
                        until(pg, "b.playing && b.scene.id === 'notes/share-links' && b.beat === 1")
                        n0 = len(said())
                        pg.evaluate("(t) => { const d = __dictation; d.begin('tap'); d.state = 'idle'; d.render(); setTimeout(() => d.propose(t, { ms: 100 }), 300); }", text)
                        until(pg, "b.talking === 'opening'" if opens else "__dictation.pending")
                        act(pg, "next")
                        until(pg, "b.scene.id !== 'notes/share-links'")
                        for _ in range(100):
                            if len(said()) > n0:
                                break
                            pg.wait_for_timeout(200)
                        pg.wait_for_timeout(600)
                        rows = said()[n0:]
                        assert [x["heard"] for x in rows] == [text] and title in json.dumps(rows[0], ensure_ascii=False), rows
                    ok("마이크로 한 말도 보내기 전에 장면을 넘기면, 말한 때의 장면과 함께 작업 채팅으로 한 번 넘어감")
                    # 말로 물은 것 — 마이크 대신 화면이 받는 사건으로
                    got = pg.evaluate("""() => { const b = __brief, was = [b.lent, b.talking, b.asked]; Object.assign(b, { lent: true, talking: 'on', asked: [], speaking: true });
                      b.stir('user', true); b.listen({ text: '이건 ', final: false }); b.listen({ text: '누가 써?', final: false }); const part = b.asked[0].text;
                      b.answer('끊긴 앞 답'); const kept = b.asked.length; b.listen({ text: '이건 누가 써?', final: true }); const full = b.asked[0].text;
                      b.stir('bot', true); const done = b.asked.length; clearTimeout(b.idle); [b.lent, b.talking, b.asked] = was; b.speaking = false; return [part, kept, full, done]; }""")
                    assert got == ["이건 누가 써?", 1, "이건 누가 써?", 0], got
                    ok("말로 물은 것도 받아쓴 글로 챙기고, 그 물음으로 끊긴 앞 답이 아니라 새 답이 시작될 때 놓는다")
                    pg.context.close()
            finally:
                stub.kill()

        if "remote" in parts:
            with launch(SCRIPT, remote=True, setup=write_briefing, extra_env={**env, "VOICE_DEFAULT_MODE": "dictation"}) as s:
                pg = page(s["remote"])
                pg.click("#briefOpen")
                until(pg, "b.scene?.id === 'open'")
                deck = json.dumps(pg.evaluate("() => __brief.deck"), ensure_ascii=False)
                assert "금고" not in deck and "vault" not in deck, "비공개 일이 밖으로 나감"
                expect(pg.locator(".bs-foot .bs-note")).to_contain_text("비공개 일 1건")
                assert pg.evaluate("() => __brief.reader") == "caption"
                shot(pg, "x01-remote.png")
                act(pg, "next")
                until(pg, "b.scene.id === 'notes/share-links' && b.beat >= 2", 30000)       # 소리가 없어도 자막이 저절로 이어진다
                shot(pg, "x02-remote-caption.png")
                pg.evaluate("() => { window.__seen = []; const f = window.fetch; window.fetch = (u, o) => { if (String(u).includes('briefing/seen')) window.__seen.push(new Headers(o?.headers).get('X-Voice-Auto')); return f(u, o); }; }")
                pg.wait_for_function("() => window.__seen.length", timeout=25000)            # 저절로 알리는 본 자리에는 머리글 — 외부 접속을 붙잡지 않는다
                assert pg.evaluate("() => window.__seen") == ["1"]
                pg.evaluate("() => { __brief.pause(); __brief.touched = 1; window.__seen = []; }")   # 멈춘 채 오래 손대지 않은 것처럼
                pg.wait_for_timeout(22000)
                assert pg.evaluate("() => window.__seen") == [], "띄워 두기만 한 화면이 보는 중이라고 알림"
                act(pg, "next")
                pg.wait_for_function("() => window.__seen.length", timeout=5000)
                assert pg.evaluate("() => window.__seen[0]") is None                          # 사람이 넘긴 것은 일로 센다
                ok("띄워 두기만 한 보고는 외부 접속을 붙잡지 않고, 5분 넘게 손대지 않으면 보는 중으로 세지 않음")
                local = json.loads(get(s, "port", "/api/briefing")[1])
                v = next(x for x in local["scenes"] if x["id"] == "vault/unlock")["levels"]["sum"]["beats"][0]["voice"]
                w = next(x for x in local["scenes"] if x["id"] == "notes/share-links")["levels"]["sum"]["beats"][0]["voice"]
                assert get(s, "port", "/api/briefing/voice/" + v)[0] == 200 and [get(s, "rport", "/api/briefing/voice/" + x)[0] for x in (v, w)] == [403, 403]
                assert SECRET["title"] in json.dumps(local, ensure_ascii=False)
                ok("밖에서 접속하면 비공개 일은 건수만 보이고, 가상 직원 목소리 대신 자막으로 이어 감. 소리 주소를 알아도 서버가 막음")
                assert not pg.errors, pg.errors
                pg.context.close()

        if "phone" in parts:
            with launch(SCRIPT, remote=False, setup=write_briefing, extra_env={**env, "VOICE_DEFAULT_MODE": "dictation"}) as s:
                pg = page(s["url"], color_scheme="dark")
                pg.click("#briefOpen")
                until(pg, "b.scene?.id === 'open'")
                act(pg, "next")
                until(pg, "b.scene.id === 'notes/share-links' && b.beat === 1")
                shot(pg, "d01-scene-dark.png")
                act(pg, "how")
                until(pg, "b.level === 'how' && b.beat === 1")
                shot(pg, "d02-how-dark.png")
                assert not pg.errors, pg.errors
                pg.context.close()
                for i, scheme in enumerate(("light", "dark")):
                    pg = page(s["url"], viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True, color_scheme=scheme)
                    pg.locator('[data-tab="brief"]').click()
                    until(pg, "b.scene?.id === 'open' && b.beat === 1")
                    shot(pg, f"m{i}1-open.png")
                    act(pg, "next")
                    until(pg, "b.scene.id === 'notes/share-links' && b.beat === 1")
                    shot(pg, f"m{i}2-scene.png")
                    act(pg, "how")
                    until(pg, "b.level === 'how' && b.beat === 1")
                    shot(pg, f"m{i}3-how.png")
                    act(pg, "up")
                    type_(pg, ASK)
                    until(pg, "b.talking === 'on'")
                    shot(pg, f"m{i}4-ask.png")
                    pg.locator('.brief-bar [data-act="toggle"]').click()
                    until(pg, "b.playing && !b.talking")
                    over = pg.evaluate("() => [document.documentElement.scrollWidth, innerWidth, ...[...document.querySelectorAll('.brief-bar button')].filter((b) => b.offsetParent && b.getBoundingClientRect().right > innerWidth + 1).map((b) => b.textContent)]")
                    assert over[0] <= over[1] and len(over) == 2, over
                    pg.locator('[data-tab="chat"]').click()
                    expect(pg.locator(".line.bot", has_text=ANSWER).last).to_be_visible()
                    pg.locator('[data-tab="brief"]').click()
                    assert not pg.errors, pg.errors
                    pg.context.close()
                ok("넓은 화면의 밤 · 휴대폰 390(낮 · 밤): 탭으로 열고 넘기고 묻고 이어 봄. 옆으로 넘치지 않음")
        br.close()
    tts.close()
    (out / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(res['checks'])}가지 확인 · 사진 {len(res['shots'])}장 → {out}")
    return 0


def get(s, port, path):
    r = urllib.request.Request(f"http://127.0.0.1:{s[port]}{path}", headers={"X-Voice-Key": s["key"]})
    try:
        with urllib.request.urlopen(r, timeout=30) as x:
            return x.status, x.read()
    except urllib.error.HTTPError as e:
        return e.code, b""


if __name__ == "__main__":
    av = sys.argv[1:]
    ALL = ["dictation", "realtime", "slow", "end", "remote", "phone"]
    where = Path(av[0]) if av and av[0] not in ALL else OUT
    raise SystemExit(main(where, [a for a in av if a in ALL] or ALL))
