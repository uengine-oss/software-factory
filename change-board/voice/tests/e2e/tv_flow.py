"""AI CTO 안의 저널 TV 모드 — 끼운 화면을 창 가득 틀고, 보던 소식을 AI CTO 에게 묻고 돌아온다. fake 엔진 · 지어낸 자료(진짜 장부 · 앞단 · 유튜브 · 드라이브는 건드리지 않음).

  voice/.venv/bin/python tests/e2e/tv_flow.py <출력 폴더> [tv] [report]   (안 적으면 둘 다)

보는 것: 창 가득 · 묻기 전에는 연결이 없음 · 고른 물음과 글로 물음 · 말로 물음(받아쓴 글) · 답과 자료 · 하나 더 묻기 · 돌아오면 보던 소식부터 · 연결을 끊음 · 마이크를 연결에 싣지 않음 ·
작업 채팅의 알림을 방송 화면에서 읽지 않음 · 연결하지 못하면 작업 채팅에 남김 · 묻는 사이 비공개가 되면 닫힘 · 끝내면 원래 자리.
주간 보고와 함께(report): 보고를 보다가 물은 채 TV 모드를 켜면 읽던 소리와 빌린 실시간 대화가 멈추고 물음은 작업 채팅에 한 번 감 · 보고와 고객 비공개 물음이 방송 화면의 대화에 섞이지 않음 · 끝내면 보던 장면과 답이 오는 길.
"""
import json
import math
import struct
import subprocess
import sys
import urllib.request
import wave
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dash_server import VOICE, launch  # noqa: E402
from fixtures.persona_stub import PersonaStub  # noqa: E402
from fixtures.briefing_fixture import FILMS, play_page, write_briefing  # noqa: E402

DATA = """import { tvExample, SCREENS, TV } from %s
const ex = tvExample(Date.now())
process.stdout.write(JSON.stringify({ changes: ex.snapshot.changes, values: ex.values.rows.map((r) => Object.fromEntries(ex.values.header.map((h, i) => [h, r[i]]))), screens: SCREENS, TV }))"""
WHAT = "회의가 끝난 뒤 정리하는 시간이 줄어듭니다. 할 일마다 맡은 사람과 날짜가 붙어서, 따로 회의록을 쓰지 않아도 바로 나눠 가질 수 있습니다."
HOW = "녹음을 글로 옮긴 다음, 그 글에서 약속한 일만 골라 목록으로 만듭니다. 사람이 고친 할 일은 다시 정리해도 그대로 둡니다."
WHEN = "오늘 오전에 반영되어 지금부터 쓸 수 있습니다. 노트를 열고 녹음 파일을 끌어다 놓으면 됩니다."
SCRIPT = {"무엇이 좋아지나요?": {"call": "change_doc", "args": {"doc": "proposal"}, "then": {"say": WHAT}}, "어떻게 만들었나요?": {"call": "change_doc", "args": {"doc": "design"}, "then": {"say": HOW}},
          "언제부터 쓸 수 있나요?": {"say": WHEN}, "다른 일은 어떻게 돼 가나요?": {"call": "status"}}
PROPOSAL = "## Why\n\n회의가 끝나면 누가 무엇을 하기로 했는지 다시 정리하는 데 시간이 듭니다.\n\n## What Changes\n\n- 회의 녹음을 올리면 할 일 목록을 만듭니다. 할 일마다 맡은 사람과 날짜가 붙습니다.\n"
DESIGN = "## Decisions\n\n### 약속한 일만 고른다\n\n녹음을 글로 옮긴 뒤 그 글에서 맡은 사람과 날짜가 있는 말만 할 일로 만듭니다. 사람이 고친 할 일은 다시 만들지 않습니다.\n"


def prepare(s) -> dict:
    """앞단의 임시 장부에 방송 예시를 더한다."""
    d = json.loads(subprocess.run(["node", "--input-type=module", "-e", DATA % json.dumps((VOICE.parent / "dashboard" / "tools" / "tv-example.mjs").as_uri())], check=True, capture_output=True, text=True).stdout)
    f = s["state"] / "snapshot.json"
    snap = json.loads(f.read_text(encoding="utf-8"))
    mine = {c["key"]: c for c in d["changes"]}
    snap["changes"] = [{**c, "news": mine[c["key"]]["news"], "title": mine[c["key"]]["title"]} if c["key"] in mine else {**c, "news": {"items": []}} for c in snap["changes"]]
    have = {c["key"] for c in snap["changes"]}
    snap["changes"] += [c for k, c in mine.items() if k not in have]
    rows = {v["key"]: v for v in d["values"]}  # 화면은 BV 열이 아니라 세 점수로 셈한다
    snap["values"] = [v for v in snap["values"] if v["key"] not in rows] + list(rows.values())
    f.write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
    short, name = d["TV"]["TODO"].split("/")
    base = s["tmp"] / "repo" / short / "openspec" / "changes" / name
    base.mkdir(parents=True, exist_ok=True)
    (base / "proposal.md").write_text(PROPOSAL, encoding="utf-8")
    (base / "design.md").write_text(DESIGN, encoding="utf-8")
    return d


def fakes(ctx, screens) -> None:
    """드라이브 · 유튜브 대신 지어낸 그림. 재생기는 돌기 시작했다고 알린다."""
    one = lambda url: next((v for k, v in screens.items() if k in url), screens["shotTrash001"])  # noqa: E731
    pic = lambda r: r.fulfill(status=200, content_type="image/svg+xml", body=one(r.request.url))  # noqa: E731
    ctx.route("https://drive.google.com/**", pic)
    ctx.route("https://i.ytimg.com/**", pic)
    ctx.route("https://www.youtube-nocookie.com/**", lambda r: r.fulfill(content_type="text/html; charset=utf-8", body="<style>html,body{margin:0;height:100%}svg{width:100%;height:100%}</style>" + one(r.request.url).replace("<svg ", '<svg preserveAspectRatio="xMidYMid slice" ', 1)
              + "<script>addEventListener('message',(e)=>{if(JSON.parse(e.data).event==='listening')parent.postMessage(JSON.stringify({event:'infoDelivery',info:{playerState:1}}),'*')})</script>"))


def speech_wav(path: Path) -> Path:
    """말소리 흉내 1.2초 뒤 조용함 — 말 끝 감지용."""
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(16000)
        w.writeframes(b"".join(struct.pack("<h", int(14000 * math.sin(i * .17)) if 4000 < i < 23200 else 0) for i in range(16000 * 8)))
    return path


def main(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    with launch(SCRIPT, remote=False) as s, sync_playwright() as p:
        d = prepare(s)
        TODO, LINK = d["TV"]["TODO"], d["TV"]["LINK"]
        br = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", f"--use-file-for-fake-audio-capture={speech_wav(s['tmp'] / 'say.wav')}"])
        ctx = br.new_context(viewport={"width": 1600, "height": 900}, service_workers="block", locale="ko-KR")
        fakes(ctx, d["screens"])
        ctx.add_init_script("if (navigator.mediaDevices) { const g = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices); window.__mic = 0; navigator.mediaDevices.getUserMedia = (o) => { window.__mic++; return g(o) } }")
        pg = ctx.new_page()
        errors, offers = [], []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("request", lambda r: offers.append(r.method) if "/api/offer" in r.url and r.method == "POST" else None)

        def mode(r):  # 이 맥에 받아쓰기 모델이 없어도 말로 묻기를 본다
            got = r.fetch()
            j = got.json()
            if j.get("dictation"):
                j["dictation"]["stt"] = {**(j["dictation"].get("stt") or {}), "available": True}
            r.fulfill(response=got, json=j)
        pg.route("**/api/mode", mode)
        pg.route("**/api/dictation", lambda r: r.fulfill(json={"text": "언제부터 쓸 수 있나요?", "ms": 1}))
        pg.goto(s["url"])
        pg.wait_for_function("() => { const f = window.frames.panel; return f && f.__cb && f.__cb.state.readOk }", timeout=20000)
        fr = pg.frame(name="panel")
        st = lambda: fr.evaluate("window.__cb.tv.state()")  # noqa: E731
        go = lambda key: (fr.evaluate("(k) => window.__cb.tv.go(k)", key), pg.wait_for_timeout(500))  # noqa: E731
        snap = lambda n: (pg.wait_for_timeout(250), pg.screenshot(path=str(out / f"aicto-tv-{n}.png")))  # noqa: E731
        live = lambda: pg.evaluate("document.querySelector('.app').classList.contains('connected')")  # noqa: E731

        def ask(text):
            fr.locator(".tv-q", has_text=text).click()
            fr.locator('[data-tv="back2"]').wait_for(timeout=20000)
            return fr.locator(".tv-ans").text_content()
        # 대화를 연 채 TV 모드를 켜면 그 대화는 끊는다
        pg.locator("#talk").click()
        pg.wait_for_function("document.querySelector('.app').classList.contains('connected')", timeout=20000)
        mic = pg.evaluate("window.__mic")
        offers.clear()
        place = pg.locator("iframe[name=panel]").bounding_box()
        fr.locator("#journalOpen").click()
        fr.locator("#journalTvOpen").click()
        fr.locator("#journalTv").wait_for()
        pg.wait_for_timeout(700)
        box = pg.locator("iframe[name=panel]").bounding_box()
        size = pg.evaluate("[innerWidth, innerHeight]")
        assert [box["x"], box["y"], box["width"], box["height"]] == [0, 0, *size], (box, size)
        assert fr.evaluate("innerWidth") == size[0] and not live()
        if pg.evaluate("!!document.fullscreenElement"):  # 전체 화면을 거절하는 곳에서도 창 가득
            assert pg.evaluate("document.fullscreenElement.name") == "panel"
        go(TODO)
        fr.locator(".tv-film.on").wait_for(timeout=10000)
        snap("play")
        # 묻기 — 고른 물음
        fr.locator('[data-tv="ask"]').wait_for(state="attached")
        fr.locator("#journalTv").focus()
        pg.keyboard.press("Enter")
        for _ in range(3):
            pg.keyboard.press("ArrowRight")
        pg.keyboard.press("Enter")
        fr.locator(".tv-q").first.wait_for()
        snap("ask")
        assert not offers, "묻기 전에는 연결하지 않음"
        assert ask("무엇이 좋아지나요?") == WHAT
        assert fr.locator(".tv-src").text_content() == "참고한 자료: 요청 문서"
        snap("answer")
        assert live() and len(offers) == 1 and pg.evaluate("window.__mic") == mic, "마이크는 이 연결에 싣지 않음"
        assert WHAT[:12] not in pg.locator("#lines").text_content(), "뒤의 대화 화면에는 그리지 않음"
        # 하나 더 묻기 — 같은 연결로, 글로
        fr.locator('[data-tv="again"]').click()
        fr.locator(".tv-in").fill("어떻게 만들었나요?")
        fr.locator('[data-tv="send"]').click()
        fr.locator('[data-tv="back2"]').wait_for(timeout=20000)
        assert fr.locator(".tv-ans").text_content() == HOW and "설계 문서" in fr.locator(".tv-src").text_content() and len(offers) == 1
        # 다른 일을 묻는 도구는 거절된다
        fr.locator('[data-tv="again"]').click()
        fr.locator(".tv-in").fill("다른 일은 어떻게 돼 가나요?")
        fr.locator('[data-tv="send"]').click()
        fr.locator('[data-tv="back2"]').wait_for(timeout=20000)
        assert "열린 change" not in fr.locator(".tv-ans").text_content()
        # 작업 채팅의 알림 — 방송 화면에 나오지 않고 다음 연결까지 기다린다
        req = urllib.request.Request(f"http://127.0.0.1:{s['say_port']}/say", json.dumps({"text": "비공개 일의 답이 왔어요"}).encode(), {"Content-Type": "application/json"})
        assert json.loads(urllib.request.urlopen(req, timeout=5).read())["delivered"] == "queued"
        fr.locator('[data-tv="back2"]').click()
        x = st()
        assert x["layer"] == "" and x["id"] == TODO and not x["held"] and x["left"] > 4000, x
        pg.wait_for_function("!document.querySelector('.app').classList.contains('connected')", timeout=5000)
        # 말로 묻기 — 다 말하면 저절로 그 글로 묻는다. 다른 소식이면 새 연결
        go(LINK)
        assert st()["id"] == LINK, st()
        fr.evaluate("document.querySelector('[data-tv=ask]').click()")
        fr.locator('[data-tv="mic"]').click()
        fr.locator('[data-tv="back2"]').wait_for(timeout=20000)
        assert fr.locator(".tv-me").text_content() == "언제부터 쓸 수 있나요?" and fr.locator(".tv-ans").text_content() == WHEN and len(offers) == 2
        fr.locator('[data-tv="back2"]').click()
        # 연결하지 못하면 작업 채팅에
        pg.route("**/api/offer*", lambda r: r.abort())
        fr.evaluate("document.querySelector('[data-tv=ask]').click()")
        assert "작업 채팅에 질문을 남겼어요" in ask("어떻게 만들었나요?")
        snap("handed")
        rows = [json.loads(z) for z in (s["tmp"] / "voice" / "voice-inbox.jsonl").read_text(encoding="utf-8").splitlines()] if (s["tmp"] / "voice" / "voice-inbox.jsonl").exists() else \
            [json.loads(z) for z in (s["state"] / "voice-inbox.jsonl").read_text(encoding="utf-8").splitlines()]
        assert rows[-1]["context"] == LINK and rows[-1]["heard"] == "어떻게 만들었나요?" and rows[-1]["tv"] is True
        pg.unroute("**/api/offer*")
        # 묻는 사이 그 일이 비공개가 되면 층을 닫고 연결도 끊는다
        fr.locator('[data-tv="again"]').click()
        assert ask("언제부터 쓸 수 있나요?") == WHEN
        f = s["state"] / "snapshot.json"
        w = json.loads(f.read_text(encoding="utf-8"))
        next(c for c in w["changes"] if c["key"] == LINK)["news"] = {"private": True, "items": []}
        f.write_text(json.dumps(w, ensure_ascii=False), encoding="utf-8")
        pg.wait_for_timeout(5200)  # 두 화면이 읽은 것을 나눠 쓰는 동안(dashframe SHARE_MS)
        fr.evaluate("window.__cb.refresh()")
        fr.wait_for_function("(k) => { const x = window.__cb.tv.state(); return x.layer === '' && !x.ids.includes(k) }", arg=LINK, timeout=8000)
        pg.wait_for_function("!document.querySelector('.app').classList.contains('connected')", timeout=5000)
        # 끝내면 원래 자리 · 다시 연결하면 기다리던 알림
        pg.keyboard.press("Escape")
        fr.wait_for_function("!window.__cb.tv.state().on")
        pg.wait_for_timeout(600)
        assert pg.locator("iframe[name=panel]").bounding_box() == place, (pg.locator("iframe[name=panel]").bounding_box(), place)
        assert "비공개 일의 답" not in pg.locator("#lines").text_content()
        pg.locator("#talk").click()
        pg.locator("#lines", has_text="비공개 일의 답이 왔어요").wait_for(timeout=15000)
        snap("back")
        assert not errors, errors
        print("ok · AI CTO 안의 저널 TV 모드", flush=True)
        br.close()
    return 0


COVERED = """() => [[.02, .02], [.5, .5], [.98, .98], [.02, .98], [.98, .02], [.5, .9]].every(([x, y]) => document.elementFromPoint(innerWidth * x, innerHeight * y)?.name === 'panel')"""
READS = "() => __brief.log.filter((x) => x.what.startsWith('read')).length"  # 보고가 소리 내어 읽은 문장
MORE, LAST, VAULT = "링크는 언제까지 열려 있어?", "누가 열었는지도 알 수 있어?", "금고 앱은 누가 써?"


def report(out: Path) -> int:
    """주간 보고를 보다가 TV 모드로 — 실시간 대화가 늦게 열리는 가짜 엔진(유료 호출 없음), 음성 입력을 고른 사람."""
    stub = subprocess.Popen([sys.executable, str(VOICE / "tests" / "engine_stub.py"), "talk", "2", json.dumps({"무엇이 좋아지나요?": WHAT, "언제부터 쓸 수 있나요?": WHEN, MORE: None, LAST: None, VAULT: None})],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    tts = PersonaStub()
    try:
        env = {"VOICE_PERSONA_TTS_URL": tts.url, "BRIEFING_SAY_CLAUDE": f"{sys.executable} {VOICE}/tests/fixtures/brief_judge_stub.py", "VOICE_DEFAULT_MODE": "dictation", "VOICE_ENGINE": "openai-realtime",
               "VOICE_OPENAI_REALTIME_URL": stub.stdout.readline().strip(), "OPENAI_API_KEY": "sk-test-not-real", "VOICE_OPENAI_RETRANSCRIBE_MODEL": ""}
        with launch({}, remote=False, setup=write_briefing, extra_env=env) as s, sync_playwright() as p:
            d = prepare(s)
            br = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", "--autoplay-policy=no-user-gesture-required"])

            def page(w, h):
                ctx = br.new_context(viewport={"width": w, "height": h}, service_workers="block", locale="ko-KR", permissions=["microphone"])
                fakes(ctx, d["screens"])
                for vid in FILMS:
                    ctx.route(f"**/embed/{vid}**", lambda r, v=vid: r.fulfill(content_type="text/html; charset=utf-8", body=play_page(v)))
                pg = ctx.new_page()
                pg.errors = []
                pg.on("pageerror", lambda e: pg.errors.append(str(e)))
                pg.goto(s["url"])
                pg.wait_for_function("() => window.__brief && window.__dictation.info", timeout=20000)
                return pg

            def board():
                pg.wait_for_function("() => { const f = window.frames.panel; return f && f.__cb && f.__cb.state.readOk }", timeout=20000)
                return pg.frame(name="panel")

            def until(js, ms=20000):
                try:
                    pg.wait_for_function("() => { const b = __brief, d = __dictation, on = document.querySelector('.app').classList.contains('connected'); return " + js + " }", timeout=ms)
                except Exception as e:
                    pg.screenshot(path=str(out / "fail.png"))
                    now = pg.evaluate("() => ({ scene: __brief.scene?.id, playing: __brief.playing, talking: __brief.talking, lent: __brief.lent, asked: __brief.asked, mode: __dictation.mode, app: document.querySelector('.app').className, log: __brief.log.slice(-8) })")
                    raise AssertionError(f"기다린 것: {js} · 지금: {now} · {pg.errors}") from e

            def tv_on(was, away='.bp-tab[data-tab="board"]'):
                """보고에서 보드로 가 TV 모드를 켠다. was = 켜는 순간 물음의 자리(opening · on)."""
                pg.locator(away).click()
                if not fr.locator("#journalTvOpen").is_visible():
                    fr.locator("#journalOpen").click()
                pg.evaluate("() => { const b = __brief, c = Object.getPrototypeOf(b).cover; b.cover = () => { window.__was = b.talking; return c.call(b); }; }")
                fr.locator("#journalTvOpen").click()
                fr.locator("#journalTv").wait_for()
                until("!b.playing && !b.talking && !b.lent && !d.lent && !d._conn && d.mode === 'dictation' && !on")
                assert pg.evaluate("() => window.__was") == was, (pg.evaluate("() => window.__was"), was)
                pg.wait_for_timeout(700)
                assert pg.evaluate(COVERED), "보고가 방송 화면 위로 나오지 않음"
                return pg.evaluate(READS)

            def tv_off(reads):
                assert pg.evaluate(READS) == reads, "방송하는 동안 뒤에서 읽지 않음"
                pg.keyboard.press("Escape")
                fr.wait_for_function("!window.__cb.tv.state().on")
                until("on && d.mode === 'dictation' && !d.lent")  # 답이 오는 길(음성 입력)

            def type_(text):
                pg.fill("#typeInput", text)
                pg.click("#typeSend")

            def ask(text):
                fr.wait_for_function("() => window.__cb.tv.state().id")  # 어느 소식이든 — 이미 방송한 것은 다시 켜면 빠져 있다
                fr.evaluate("document.querySelector('[data-tv=ask]').click()")
                fr.locator(".tv-q", has_text=text).click()
                fr.locator('[data-tv="back2"]').wait_for(timeout=25000)
                got = fr.locator(".tv-ans").text_content()
                fr.locator('[data-tv="back2"]').click()
                return got

            def heard():  # 가짜 엔진이 받은 것(여태 모두)
                stub.stdin.write("\n")
                stub.stdin.flush()
                return json.loads(stub.stdout.readline())
            box = s["state"] / "voice-inbox.jsonl"
            rows = lambda: [json.loads(x) for x in box.read_text(encoding="utf-8").splitlines()] if box.exists() else []  # noqa: E731
            pg = page(820, 1000)  # 대화 · 보드 · 주간 보고가 탭인 폭 — 보고를 띄운 채 보드로 갈 수 있다
            pg.locator('.bp-tab[data-tab="board"]').click()
            fr = board()
            pg.locator('.bp-tab[data-tab="brief"]').click()
            until("b.scene?.id === 'open' && b.playing")
            pg.evaluate("() => __brief.enter(1)")
            until("b.scene.id === 'notes/share-links' && b.playing && b.beat === 1")
            title = pg.evaluate("() => __brief.scene.title")
            # 여는 중에 켬 → 물음은 작업 채팅에 한 번, 유료 연결은 남지 않고, 방송 화면에서 묻는 대화에는 보고가 섞이지 않는다
            type_(MORE)
            until("b.talking === 'opening'")
            reads = tv_on("opening")
            pg.screenshot(path=str(out / "report-1-tv.png"))
            assert ask("무엇이 좋아지나요?") == WHAT
            assert [x["heard"] for x in rows()] == [MORE] and title in json.dumps(rows()[0], ensure_ascii=False), rows()
            said = json.dumps(heard(), ensure_ascii=False)
            assert MORE not in said and title not in said and "무엇이 좋아지나요?" in said, said
            until("!on")
            tv_off(reads)
            pg.locator('.bp-tab[data-tab="brief"]').click()
            until("b.active && b.scene.id === 'notes/share-links' && !b.playing")
            lines = pg.locator("#lines").text_content()
            assert lines.count("답을 듣기 전에 실시간 대화를 닫았어요") == lines.count(MORE) == 1 and WHAT[:12] not in lines, lines
            pg.wait_for_timeout(1000)
            pg.screenshot(path=str(out / "report-2-back.png"))
            pg.locator('.brief-bar [data-act="toggle"]').click()
            until("b.playing && b.reader === 'voice'")
            print("ok · 보고를 보다가 물은 채(여는 중) TV 모드를 켜도 물음은 작업 채팅에 한 번 가고, 끝내면 보던 장면에서 이어 들음", flush=True)
            # 다 열린 뒤 답을 기다리다가 켬
            type_(LAST)
            until("b.talking === 'on' && b.asked.length === 1")
            pg.set_viewport_size({"width": 1600, "height": 900})  # 넓은 화면 — 무대를 닫아야 보드가 나온다. 빌린 대화는 이어지고 있다
            reads = tv_on("on", "#stageClose")
            pg.wait_for_timeout(600)
            assert [x["heard"] for x in rows()] == [MORE, LAST], rows()
            tv_off(reads)
            pg.locator("#stageReopen").click()
            until("b.active && b.scene.id === 'notes/share-links' && !b.playing")
            print("ok · 답을 기다리다가 TV 모드를 켜면 빌린 대화를 돌려주고 물음은 작업 채팅에 한 번 감", flush=True)
            # 고객 비공개 장면에서 물은 뒤 — 물음도 답도 방송 화면의 대화에 실리지 않는다
            pg.evaluate("() => __brief.enter(__brief.deck.scenes.findIndex((x) => x.id === 'vault/unlock'))")
            until("b.scene.id === 'vault/unlock' && b.playing")
            type_(VAULT)
            pg.locator(".receipt").last.wait_for(timeout=10000)
            for _ in range(50):
                if len(rows()) == 3:
                    break
                pg.wait_for_timeout(100)
            assert rows()[-1]["heard"] == VAULT and rows()[-1]["hush"] is True, rows()
            n = len(heard())
            reads = tv_on("", "#stageClose")
            req = urllib.request.Request(f"http://127.0.0.1:{s['say_port']}/say", json.dumps({"text": "금고는 지점장이 써요", "ref": rows()[-1]["id"]}).encode(), {"Content-Type": "application/json"})
            assert json.loads(urllib.request.urlopen(req, timeout=5).read())["delivered"] == "queued"
            assert ask("언제부터 쓸 수 있나요?") == WHEN
            got = json.dumps(heard()[n:], ensure_ascii=False)
            assert "금고" not in got and "vault" not in got and "언제부터 쓸 수 있나요?" in got, got
            assert "금고" not in fr.locator("#journalTv").text_content()
            tv_off(reads)
            pg.locator("#lines", has_text="금고는 지점장이 써요").wait_for(timeout=15000)  # 이 맥의 대화 화면에는 온다
            assert not pg.errors, pg.errors
            print("ok · 고객 비공개 장면에서 물은 말과 그 답은 방송 화면에도, 거기서 묻는 대화에도 나오지 않고 끝낸 뒤 이 맥의 화면에 옴", flush=True)
            pg.context.close()
            # 휴대폰 — 보고를 띄운 채 보드 탭에서 켜도 창을 다 덮고, 끝내면 보고로 돌아간다
            pg = page(390, 844)
            pg.locator('.bp-tab[data-tab="brief"]').click()
            until("b.scene?.id === 'open' && b.playing")
            pg.locator('.bp-tab[data-tab="board"]').click()
            fr = board()
            tv_on("")
            pg.screenshot(path=str(out / "report-3-phone.png"))
            pg.keyboard.press("Escape")
            fr.wait_for_function("!window.__cb.tv.state().on")
            assert not pg.errors, pg.errors
            print("ok · 휴대폰에서도 보고 위를 다 덮음", flush=True)
            br.close()
    finally:
        stub.kill()
        tts.close()
    return 0


if __name__ == "__main__":
    out_dir = Path(sys.argv[1])
    parts = sys.argv[2:] or ["tv", "report"]
    sys.exit(("tv" in parts and main(out_dir)) or ("report" in parts and report(out_dir)) or 0)
