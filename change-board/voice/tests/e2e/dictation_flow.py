"""음성 입력 모드 화면 시험(direct-to-orchestrator · 12-20) — 리얼타임 엔진 없이 원문 그대로 작업 채팅(오케스트레이터)으로.

fake 엔진 앞단(엔진이 불리면 실패하게 켠 VOICE_FAKE_FAIL_IN_DICTATION=1) + **실제 로컬 받아쓰기 모델**(이 맥 MLX) + Chromium 가짜 마이크.
  .claude/tools/reclock.sh run voice-dictation -- voice/.venv/bin/python tests/e2e/dictation_flow.py <출력 폴더>

흐름(PC 1280 → 휴대폰 390 → 밤)
1. 처음 들어오면 기본 방식은 「음성 입력」 — 방식 단추 · 마이크 단추 · 안내(「리얼타임 해석 없음 — 작업 채팅으로 바로 넘겨요(비용 0)」)가 보인다.
2. 글로 쓰고 보내기: voice-inbox 에 「음성 질문」 꼴 raw 줄이 원문 그대로 쓰이고(엔진 호출 없음) 「작업 채팅에 넘겼어요 — 답이 오면 여기 보여요」.
3. 오케스트레이터 답(`bin/say --md --steps`): 알림 카드 · 본문 · 그림 · 단계 자막이 글로 보이고(소리 없음) 안내가 처음으로 돌아온다.
4. 말하기(실제 로컬 Whisper, 한 번 누름 · 누르고 있기 → 고쳐서 보냄 · Electron 글쇠): 확정한 글이 같은 줄로(heard 는 받아쓴 원문).
5. 비용 칩: 엔진(리얼타임) 쓰지 않음 · 0차례 · $0, 받아쓰기 N회 0원. 실시간 대화로 바꾸면 엔진 세션(fake)으로 답 · 다시 음성 입력.
6. 휴대폰 390 · 밤 테마.
임시 장부 폴더 · 임시 소리 파일만 쓰고 끝나면 지운다(사진 · result.json 은 출력 폴더에만).
"""
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import wave
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fixtures.fixture_repos import write_repos  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

VOICE = Path(__file__).resolve().parents[2]
FIXTURE = VOICE / "tests" / "fixtures" / "state"
NOTE_IDLE = "리얼타임 해석 없음 — 작업 채팅으로 바로 넘겨요(비용 0)"
NOTE_SENT = "작업 채팅에 넘겼어요 — 답이 오면 여기 보여요 · 리얼타임보다 오래 걸려요(수십 초~몇 분)"
KEY = "e2e-key-" + os.urandom(4).hex()
SAY_STATUS = "지금 뭐 돌고 있어?"
SAY_DIAGRAM = "voice-front 구조 그림으로 설명해 줘"


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def mic_file(text: str, path: Path, lead=0.6, tail=4.0) -> Path:
    """가짜 마이크가 흘릴 WAV — 앞 무음 · 말(say -v Yuna 48kHz) · 뒤 무음(말 끝 감지가 볼 조용함)."""
    aiff = path.with_suffix(".aiff")
    raw = path.with_suffix(".raw.wav")
    subprocess.run(["say", "-v", "Yuna", "-o", str(aiff), text], check=True)
    subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@48000", "-c", "1", str(aiff), str(raw)], check=True)
    with wave.open(str(raw)) as w:
        speech = w.readframes(w.getnframes())
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(48000)
        w.writeframes(b"\x00\x00" * int(48000 * lead) + speech + b"\x00\x00" * int(48000 * tail))
    aiff.unlink(missing_ok=True)
    raw.unlink(missing_ok=True)
    return path


def transcribe_via_front(port: int, wav: Path) -> dict:
    with wave.open(str(wav)) as w:  # 앞단에는 16kHz 로(화면도 16kHz 로 올림)
        frames = w.readframes(w.getnframes())
    tmp = wav.with_suffix(".16k.wav")
    subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1", str(wav), str(tmp)], check=True)
    data = tmp.read_bytes()
    tmp.unlink(missing_ok=True)
    req = urllib.request.Request(f"http://127.0.0.1:{port}/api/dictation", data=data, method="POST",
                                 headers={"X-Voice-Key": KEY, "Content-Type": "audio/wav"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())


def inbox_rows(state: Path) -> list[dict]:
    p = state / "voice-inbox.jsonl"
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []


def wait_row(state: Path, pred, timeout=20.0) -> dict:
    t0 = time.time()
    while time.time() - t0 < timeout:
        for r in inbox_rows(state):
            if pred(r):
                return r
        time.sleep(0.2)
    raise AssertionError("voice-inbox 에 기대한 줄이 없어요: " + json.dumps(inbox_rows(state)[-3:], ensure_ascii=False))


def orchestrator_say(say_port: int, text: str, ref: str, md: str, steps: list | None, tmp: Path) -> None:
    """오케스트레이터가 하는 대로 — bin/say 로 말(짧게) + 본문(--md) + 그림 설명 단계(--steps)."""
    mdf = tmp / f"{ref}.md"
    mdf.write_text(md, encoding="utf-8")
    cmd = [str(VOICE / "bin" / "say"), text, "--ref", ref, "--md", str(mdf), "--port", str(say_port)]
    if steps:
        cmd += ["--steps", json.dumps(steps, ensure_ascii=False)]
    subprocess.run(cmd, check=True, capture_output=True, timeout=20)


ANSWER_MD = """## 지금 돌고 있는 일

| change | 단계 |
|---|---|
| voice-front-dictation-direct-to-orchestrator | 구현 중 |
| voice-front-stage-stale-focus | 검수 대기 |

```mermaid
flowchart LR
  PWA[화면] --> GW[음성 앞단]
  GW --> INBOX[voice-inbox]
  INBOX --> ORC[작업 채팅]
  ORC -->|say| GW
```
"""
ANSWER_STEPS = [
    {"say": "화면에서 쓴 글은 해석 없이 원문 그대로 음성 앞단을 지나가요.", "focus": ["PWA", "GW"]},
    {"say": "voice-inbox 한 줄이 되어 작업 채팅이 받아요.", "focus": ["INBOX", "ORC"]},
    {"say": "작업 채팅의 답은 say 로 다시 화면에 글과 그림으로 와요.", "focus": ["ORC-->GW"]},
]


def main(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="voice-dict-e2e-"))
    state = tmp / "state"
    shutil.copytree(FIXTURE, state)
    repos = write_repos(tmp / "repos.json")
    script = tmp / "script.json"
    script.write_text("{}")
    port, say_port = free_port(), free_port()
    env = {**os.environ, "CHANGEBOARD_STATE_DIR": str(state), "VOICE_ACCESS_KEY": KEY, "VOICE_LOCAL_ONLY": "0", "VOICE_ENGINE": "fake",
           "VOICE_PORT": str(port), "VOICE_SAY_PORT": str(say_port), "CHANGEBOARD_REPOS": str(repos),
           "VOICE_FAKE_SCRIPT": str(script), "VOICE_FAKE_USAGE": "1", "VOICE_CAPTION_CPS": "9", "HF_HUB_OFFLINE": "1",
           "VOICE_FAKE_FAIL_IN_DICTATION": "1"}  # 음성 입력에서 엔진이 불리면 실패 — 엔진을 쓰지 않음을 지킴
    for k in ("VOICE_ALLOWED_LOGINS", "VOICE_LOG_DIR", "VOICE_DEFAULT_MODE"):
        env.pop(k, None)
    log = open(tmp / "server.log", "w")
    srv = subprocess.Popen([str(VOICE / "bin" / "voice-front")], env=env, stdout=log, stderr=subprocess.STDOUT)
    results = {"shots": [], "checks": [], "stt": []}
    page = None
    try:
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                break
            except OSError:
                time.sleep(0.2)
        mics = {k: mic_file(t, tmp / f"{k}.wav") for k, t in (("status", SAY_STATUS), ("diagram", SAY_DIAGRAM))}
        got: dict = {}  # 클립 → 화면 길로 받아쓴 글(마지막)
        current = {"clip": None}

        def learn(route):
            resp = route.fetch()
            try:
                d = resp.json()
            except Exception:
                d = {}
            if current["clip"] and d.get("text"):
                got[current["clip"]] = d["text"]
            route.fulfill(response=resp)

        with sync_playwright() as p:
            def launch(wav):
                return p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
                                               f"--use-file-for-fake-audio-capture={wav}"])

            # ---- PC 1280 ----------------------------------------------------------------------------------
            browser = launch(mics["status"])
            ctx = browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1.5, color_scheme="light",
                                      permissions=["microphone"])
            ctx.route("**/api/dictation", learn)
            current["clip"] = "status"
            page = ctx.new_page()
            page.goto(f"http://127.0.0.1:{port}/#k={KEY}")
            expect(page.locator("#who")).to_have_text("접속 키로 들어옴", timeout=10000)
            expect(page.locator("#modeSwitch")).to_be_visible(timeout=10000)
            expect(page.locator('#modeSwitch [data-mode="dictation"]')).to_have_attribute("aria-checked", "true")
            expect(page.locator("#dictBtn")).to_be_enabled(timeout=10000)
            expect(page.locator("#talk")).to_be_hidden()
            expect(page.locator("#typeInput")).to_be_enabled()
            expect(page.locator("#relayNote")).to_be_visible()
            expect(page.locator("#relayNoteText")).to_have_text(NOTE_IDLE)
            expect(page.locator("#modeNote")).to_be_visible()
            results["checks"].append("처음 기본 방식 = 음성 입력 — 방식 단추 · 마이크 · 「리얼타임 해석 없음 — 작업 채팅으로 바로 넘겨요(비용 0)」 안내(머리 · 입력 줄)")
            page.wait_for_timeout(700)  # 말풍선 · 안내가 자리 잡은 뒤(움직이는 도중을 찍지 않음)
            page.screenshot(path=str(out / "01-pc-1280-dictation-idle.png"))
            results["shots"].append("01-pc-1280-dictation-idle.png")

            # 2) 글로 쓰고 보내기 — 원문 그대로 voice-inbox 로(엔진 호출 없음)
            typed = "voice-front 지금 어디까지 됐는지 알려 줘"
            page.fill("#typeInput", typed)
            page.wait_for_timeout(700)  # 말풍선 · 안내가 자리 잡은 뒤(움직이는 도중을 찍지 않음)
            page.screenshot(path=str(out / "02-pc-1280-typed.png"))
            results["shots"].append("02-pc-1280-typed.png")
            page.press("#typeInput", "Enter")
            expect(page.locator(".line.me", has_text=typed)).to_be_visible(timeout=10000)
            expect(page.locator("#relayNote")).to_have_attribute("data-state", "sent", timeout=10000)
            expect(page.locator("#relayNoteText")).to_have_text(NOTE_SENT)
            expect(page.locator(".line.sys", has_text="작업 채팅에 넘겼어요")).to_be_visible()
            row = wait_row(state, lambda r: r.get("raw") and typed in r.get("text", ""))
            assert row["kind"] == "question" and row["via"] == "text" and row["heard"] == typed and row["text"] == f"[글 그대로] {typed}", row
            assert set(row) == {"at", "who", "text", "heard", "id", "fp", "kind", "raw", "via"}, row
            expect(page.locator(".line .receipt", has_text=row["id"])).to_be_visible()
            results["checks"].append(f"글 쓰고 보냄 → voice-inbox {row['id']}(kind=question · raw=true · via=text · 원문 그대로) · 「작업 채팅에 넘겼어요」 · 엔진 호출 없음")
            page.wait_for_timeout(700)  # 말풍선 · 안내가 자리 잡은 뒤(움직이는 도중을 찍지 않음)
            page.screenshot(path=str(out / "03-pc-1280-sent-waiting.png"))
            results["shots"].append("03-pc-1280-sent-waiting.png")

            # 3) 오케스트레이터의 답 — say --md --steps 가 글 · 본문 · 그림 · 자막으로(소리 없음)
            orchestrator_say(say_port, "지금 돌고 있는 일을 정리했어요", row["id"], ANSWER_MD, ANSWER_STEPS, tmp)
            expect(page.locator(".line.notice", has_text="지금 돌고 있는 일을 정리했어요")).to_be_visible(timeout=15000)
            expect(page.locator(".line.notice .md-body table")).to_be_visible(timeout=15000)
            expect(page.locator("#relayNote")).to_have_attribute("data-state", "idle", timeout=5000)
            expect(page.locator("#stage")).to_be_visible(timeout=15000)
            expect(page.locator("#stageCaption")).to_have_attribute("data-step", re.compile(r"[12] / 3"), timeout=15000)
            page.wait_for_timeout(700)  # 말풍선 · 안내가 자리 잡은 뒤(움직이는 도중을 찍지 않음)
            page.screenshot(path=str(out / "04-pc-1280-answer-md-captions.png"))
            results["shots"].append("04-pc-1280-answer-md-captions.png")
            cap = page.locator("#stageCaption").inner_text()
            assert "해석 없이" in cap or "voice-inbox" in cap or "say" in cap, cap
            expect(page.locator("#stageCaption")).to_contain_text("설명 끝", timeout=30000)
            page.click("#stageClose")
            results["checks"].append("오케스트레이터 say --md --steps → 알림 카드 · 표 본문 · 그림 무대 · 단계 자막(글) · 「넘겼어요」 안내가 처음으로")

            # 4) 말하기 — 실제 로컬 Whisper(한 번 누름) → 곧 보냄
            page.click("#dictBtn")
            expect(page.locator("#dictBtn")).to_have_attribute("data-state", "rec", timeout=3000)
            page.wait_for_timeout(1300)
            page.wait_for_timeout(700)  # 말풍선 · 안내가 자리 잡은 뒤(움직이는 도중을 찍지 않음)
            page.screenshot(path=str(out / "05-pc-1280-listening.png"))
            results["shots"].append("05-pc-1280-listening.png")
            expect(page.locator("#dictHint")).to_be_visible(timeout=20000)
            expect(page.locator("#typeInput")).to_have_value(got["status"])
            page.wait_for_timeout(700)  # 말풍선 · 안내가 자리 잡은 뒤(움직이는 도중을 찍지 않음)
            page.screenshot(path=str(out / "06-pc-1280-transcribed.png"))
            results["shots"].append("06-pc-1280-transcribed.png")
            expect(page.locator(".line.me", has_text=got["status"])).to_be_visible(timeout=10000)
            row2 = wait_row(state, lambda r: r.get("via") == "voice" and r.get("heard") == got["status"])
            assert row2["raw"] is True and row2["kind"] == "question" and row2["text"] == f"[글 그대로] {got['status']}", row2
            st = page.evaluate("window.__dictation.stats.at(-1)")
            assert st["how"] == "tap" and st["why"] == "silence", st
            results["stt"].append({"said": SAY_STATUS, "heard": got["status"], "ms": st["ms"], "audio_s": round(st["secs"], 2)})
            results["checks"].append(f"한 번 누름 → 실제 로컬 Whisper 「{got['status']}」({st['ms']}ms) → 잠깐 보인 뒤 voice-inbox {row2['id']}(via=voice · heard=받아쓴 원문)")

            # 비용 칩 — 엔진 0 · 받아쓰기 N회 0원
            expect(page.locator("#costChip")).to_be_visible(timeout=10000)
            page.click("#costChip")
            page.wait_for_timeout(500)
            expect(page.locator("#costRows tr", has_text="엔진(리얼타임)")).to_contain_text("쓰지 않음 · 0차례 · $0")
            expect(page.locator("#costRows tr", has_text="음성 입력 · 오늘")).to_contain_text("받아쓰기 1회 0원")
            expect(page.locator("#costRows tr", has_text="받아쓰기").last).to_contain_text("이 맥 1회 · 0원")
            expect(page.locator("#costShort")).to_have_text("$0")
            expect(page.locator("#costNote")).to_contain_text("엔진 비용 0")
            results["checks"].append("비용 칩: 엔진(리얼타임) 쓰지 않음 · 0차례 · $0 · 받아쓰기 1회 0원")
            page.wait_for_timeout(700)  # 말풍선 · 안내가 자리 잡은 뒤(움직이는 도중을 찍지 않음)
            page.screenshot(path=str(out / "07-pc-1280-cost-zero.png"))
            results["shots"].append("07-pc-1280-cost-zero.png")
            page.click("h1")

            # 5) 누르고 있기 — 떼면 받아씀 → 고친 뒤 보냄(heard 는 받아쓴 원문)
            box = page.locator("#dictBtn").bounding_box()
            page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            page.mouse.down()
            page.wait_for_timeout(2700)
            expect(page.locator("#dictBtn")).to_have_attribute("data-state", "rec")
            page.mouse.up()
            expect(page.locator("#dictHint")).to_be_visible(timeout=20000)
            page.locator("#typeInput").click()
            expect(page.locator("#dictHintText")).to_have_text("고친 뒤 Enter 나 보내기를 누르세요")
            page.wait_for_timeout(1800)  # 보내기 시간이 지나도 보내지 않음
            mine = page.locator(".line.me .text").all_inner_texts()
            assert len(inbox_rows(state)) == 2 and len(mine) == 2, ("고치는 중에 보내 버림", mine, inbox_rows(state)[-2:])
            original = page.input_value("#typeInput")
            edited = original.rstrip("?？. ") + " 두 개만"
            page.fill("#typeInput", edited)
            page.press("#typeInput", "Enter")
            expect(page.locator(".line.me", has_text=edited)).to_be_visible(timeout=10000)
            row3 = wait_row(state, lambda r: r.get("heard") and edited in r.get("text", ""))
            assert row3["heard"] == original and row3["via"] == "voice", row3
            results["checks"].append("누르고 있기 → 떼면 받아씀 → 고치는 동안 보내기 멈춤 → Enter: 고친 글이 text, 받아쓴 원문이 heard")

            # 6) Electron 앱 받아쓰기 글쇠
            n_stats = page.evaluate("window.__dictation.stats.length")
            n_rows = len(inbox_rows(state))
            page.evaluate("window.dispatchEvent(new Event('aicto-dictate-down'))")
            page.wait_for_timeout(2700)
            page.evaluate("window.dispatchEvent(new Event('aicto-dictate-up'))")
            page.wait_for_function(f"window.__dictation.stats.length > {n_stats}", timeout=20000)
            t0 = time.time()
            while len(inbox_rows(state)) <= n_rows and time.time() - t0 < 20:
                time.sleep(0.2)
            assert len(inbox_rows(state)) == n_rows + 1
            results["checks"].append("Electron 받아쓰기 글쇠(aicto-dictate-down · up) → 같은 받아쓰기 · 같은 줄")

            # 7) 실시간 대화로 바꿈 → 엔진 세션(fake) 으로 말함 · 안내 사라짐 → 다시 음성 입력
            page.click('#modeSwitch [data-mode="realtime"]')
            expect(page.locator(".line.sys", has_text="실시간 대화로 바꿨어요")).to_be_visible(timeout=5000)
            expect(page.locator("#talk")).to_be_visible()
            expect(page.locator("#dictBtn")).to_be_hidden()
            expect(page.locator("#relayNote")).to_be_hidden()
            expect(page.locator(".app")).not_to_have_class("connected")
            page.wait_for_timeout(700)  # 말풍선 · 안내가 자리 잡은 뒤(움직이는 도중을 찍지 않음)
            page.screenshot(path=str(out / "08-pc-1280-realtime-mode.png"))
            results["shots"].append("08-pc-1280-realtime-mode.png")
            n_rows = len(inbox_rows(state))
            page.click("#talk")
            expect(page.locator(".app")).to_have_class(re.compile("connected"), timeout=15000)  # 실시간 대화는 엔진 세션을 연다
            results["checks"].append("실시간 대화로 바꿈 → 안내 사라짐 · 「눌러서 말하기」 · 실시간 방식은 그대로 연결(엔진 세션)")
            page.click('#modeSwitch [data-mode="dictation"]')
            expect(page.locator("#dictBtn")).to_be_visible(timeout=5000)
            expect(page.locator(".app")).not_to_have_class(re.compile("connected"))  # 바꾸면 끊고, 음성 입력은 보낼 때 답 길만 연다
            expect(page.locator("#relayNote")).to_be_visible()
            assert len(inbox_rows(state)) == n_rows
            results["checks"].append("다시 음성 입력 → 연결을 끊고(방식마다 세션) 안내 다시 보임")
            ctx.close()
            browser.close()

            # ---- 휴대폰 390 — 말하기 · 답은 글 · 그림 자막 ------------------------------------------------------
            browser = launch(mics["diagram"])
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, color_scheme="light",
                                      permissions=["microphone"], has_touch=True, is_mobile=True)
            ctx.route("**/api/dictation", learn)
            current["clip"] = "diagram"
            page = ctx.new_page()
            page.goto(f"http://127.0.0.1:{port}/#k={KEY}")
            expect(page.locator('#modeSwitch [data-mode="dictation"]')).to_have_attribute("aria-checked", "true", timeout=10000)
            expect(page.locator("#modeSwitch .ms-short").first).to_be_visible()
            expect(page.locator("#relayNote")).to_be_visible()
            HDR = """() => { const t = document.querySelector('.top').getBoundingClientRect();
                const r = [...document.querySelectorAll('.top-right > *')].filter(e => e.offsetParent).map(e => e.getBoundingClientRect());
                const h = document.querySelector('h1').getBoundingClientRect();
                return { over: r.some(b => b.right > t.right + 1), clash: r.some(b => b.left < h.right - 1), w: document.documentElement.scrollWidth }; }"""
            hdr = page.evaluate(HDR)
            assert not hdr["over"] and not hdr["clash"] and hdr["w"] <= 390, hdr
            expect(page.locator('#modeSwitch [data-mode="realtime"]')).to_be_hidden()
            results["checks"].append("휴대폰 390 머리: 방식 알약 「입력 ⇄」 하나 — 넘치지 않고 겹치지 않음 · 입력 줄 위 안내 보임")
            page.wait_for_timeout(700)  # 말풍선 · 안내가 자리 잡은 뒤(움직이는 도중을 찍지 않음)
            page.screenshot(path=str(out / "09-mobile-390-dictation-idle.png"))
            results["shots"].append("09-mobile-390-dictation-idle.png")
            page.locator("#dictBtn").tap()
            expect(page.locator("#dictBtn")).to_have_attribute("data-state", "rec", timeout=3000)
            page.wait_for_function("() => window.__dictation.stats.length > 0", timeout=25000)
            expect(page.locator(".line.me", has_text=got.get("diagram", "\u0000"))).to_be_visible(timeout=10000)
            expect(page.locator("#relayNote")).to_have_attribute("data-state", "sent", timeout=10000)
            row4 = wait_row(state, lambda r: r.get("via") == "voice" and r.get("heard") == got["diagram"])
            results["checks"].append(f"휴대폰 한 번 누름 → 「{got['diagram']}」 → voice-inbox {row4['id']}")
            page.wait_for_timeout(700)  # 말풍선 · 안내가 자리 잡은 뒤(움직이는 도중을 찍지 않음)
            page.screenshot(path=str(out / "10-mobile-390-sent.png"))
            results["shots"].append("10-mobile-390-sent.png")
            orchestrator_say(say_port, "구조를 그림으로 설명할게요", row4["id"], ANSWER_MD, ANSWER_STEPS, tmp)
            expect(page.locator("#stage")).to_be_visible(timeout=20000)
            expect(page.locator("#stageCaption")).to_have_attribute("data-step", re.compile(r"[23] / 3"), timeout=20000)
            page.wait_for_timeout(700)  # 말풍선 · 안내가 자리 잡은 뒤(움직이는 도중을 찍지 않음)
            page.screenshot(path=str(out / "11-mobile-390-captions.png"))
            results["shots"].append("11-mobile-390-captions.png")
            expect(page.locator(".line.explain .steps li.now")).to_have_count(1)
            hdr = page.evaluate(HDR)
            assert not hdr["over"] and not hdr["clash"], hdr
            results["checks"].append("휴대폰: 오케스트레이터 답이 무대 자막(글)으로 · 설명 말풍선 단계 줄 · 머리 겹침 없음")
            expect(page.locator("#stageCaption")).to_contain_text("설명 끝", timeout=30000)
            page.click("#stageClose")
            page.click("#theme")
            page.wait_for_timeout(600)
            page.wait_for_timeout(700)  # 말풍선 · 안내가 자리 잡은 뒤(움직이는 도중을 찍지 않음)
            page.screenshot(path=str(out / "12-mobile-390-dark.png"))
            results["shots"].append("12-mobile-390-dark.png")
            ctx.close()
            ctx = browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1.5, color_scheme="dark",
                                      permissions=["microphone"])
            page = ctx.new_page()
            page.goto(f"http://127.0.0.1:{port}/#k={KEY}")
            expect(page.locator("#dictBtn")).to_be_enabled(timeout=10000)
            page.evaluate("localStorage.setItem('voice-theme', 'dark')")
            page.reload()
            expect(page.locator(".line.me").first).to_be_visible(timeout=10000)  # 앞 대화 이어 그림(넘긴 줄 포함)
            expect(page.locator(".line .receipt").first).to_be_visible()
            page.wait_for_timeout(700)  # 말풍선 · 안내가 자리 잡은 뒤(움직이는 도중을 찍지 않음)
            page.screenshot(path=str(out / "13-pc-1280-dark.png"))
            results["shots"].append("13-pc-1280-dark.png")
            results["checks"].append("밤 테마 — 휴대폰 390 · PC 1280(새로 고침 뒤 앞 대화 · 접수 줄 이어 그림)")
            browser.close()
        # 장부: 음성 입력 동안 엔진 차례(response)가 한 번도 없고 받아쓰기는 0원
        usage = [json.loads(x) for f in (state / "voice").glob("usage-*.jsonl") for x in f.read_text().splitlines()]
        dict_rows = [u for u in usage if u["mode"] == "dictation"]
        assert dict_rows and all(u["kind"] == "local-stt" and u["usd"] == 0 for u in dict_rows), dict_rows
        assert all(u.get("in_audio", 0) == 0 and u.get("out_audio", 0) == 0 for u in dict_rows)
        modes = json.loads((state / "voice" / "modes.json").read_text())
        assert modes["access-key"]["mode"] == "dictation" and KEY not in json.dumps(modes)
        slog = (tmp / "server.log").read_text()
        assert "엔진이 불렸어요" not in slog, "음성 입력에서 엔진이 불림"
        raw_rows = [r for r in inbox_rows(state) if r.get("raw")]
        assert len(raw_rows) == 5 and all(r["kind"] == "question" for r in raw_rows), raw_rows
        results["checks"].append(f"장부: 음성 입력 줄은 로컬 받아쓰기 {len(dict_rows)}줄 0원뿐(엔진 차례 0) · voice-inbox raw 줄 {len(raw_rows)}개 · 서버 기록에 엔진 호출 없음 · modes.json 에 키 없음")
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
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except subprocess.TimeoutExpired:
            srv.kill()
        log.close()
        shutil.copy(tmp / "server.log", out / "server.log")
        shutil.rmtree(tmp, ignore_errors=True)
        (out / "result.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))
        print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="voice-dict-shots-"))))
