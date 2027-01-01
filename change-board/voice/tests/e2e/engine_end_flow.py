"""엔진 연결이 끝난 까닭을 한 번만 알림(12-30 키 만료: 오류가 화면에 수천 줄 쏟아짐) — 화면 시험. 이 맥의 가짜 OpenAI 서버(tests/engine_stub.py) · 유료 호출 없음.

  .venv/bin/python tests/e2e/engine_end_flow.py [<출력 폴더>]     VOICE_AVATAR_DIR 이 있으면 얼굴이 쉬는 모습으로 돌아가는지도 본다
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from persona_flow import ARGS, OUT  # noqa: E402
from dash_server import VOICE, launch  # noqa: E402

FACE_DIR = os.environ.get("VOICE_AVATAR_DIR", "")
LEAK = ("ABCD", "WXYZ", "sk-proj", "sk-test")
CASES = [  # how · 코드 · 종류 · HTTP 상태 · 화면에 보일 말
    ("first", "expired_secret_key", "invalid_request_error", "401", "만료"),
    ("refuse", "invalid_api_key", "invalid_request_error", "401", "맞지 않"),
    ("later", "insufficient_quota", "insufficient_quota", "429", "한도"),
    ("first", "model_not_found", "invalid_request_error", "403", "권한"),
    ("drop", "", "", "0", "끊겼"),
]


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    out.mkdir(parents=True, exist_ok=True)
    checks = []
    ok = lambda s: (checks.append(s), print("ok ·", s, flush=True))  # noqa: E731
    with sync_playwright() as p:
        br = p.chromium.launch(channel="chrome", args=ARGS)

        def enter(url, w, h, look):
            pg = br.new_context(viewport={"width": w, "height": h}, permissions=["microphone"], locale="ko-KR", color_scheme=look, service_workers="block").new_page()
            pg.errors = []
            pg.on("pageerror", lambda e: pg.errors.append(str(e)))
            if FACE_DIR:
                pg.add_init_script("localStorage.setItem('voice-persona-face', '1')")
            pg.goto(url)
            pg.wait_for_function("() => document.getElementById('modeInfo').textContent", timeout=20000)
            if FACE_DIR:
                pg.wait_for_selector("#ajFace[data-state=ready]", timeout=60000)
            return pg

        for i, (how, code, etype, status, word) in enumerate(CASES):
            stub = subprocess.Popen([sys.executable, str(VOICE / "tests" / "engine_stub.py"), how, code, etype, status], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            try:
                url = stub.stdout.readline().strip()
                env = {"VOICE_ENGINE": "openai-realtime", "VOICE_OPENAI_REALTIME_URL": url, "OPENAI_API_KEY": "sk-test-not-real", "VOICE_OPENAI_RETRANSCRIBE_MODEL": "",
                       **({"VOICE_AVATAR_DIR": FACE_DIR} if FACE_DIR else {})}
                with launch({}, remote=False, extra_env=env) as s:
                    pg = enter(s["url"], *((390, 844) if i in (1, 3) else (1280, 800)), "dark" if i in (2, 3) else "light")
                    pg.click("#talk")
                    if how in ("later", "drop"):
                        pg.wait_for_selector(".app.connected", timeout=20000)
                        pg.wait_for_timeout(1500)  # 마이크 소리가 흐르는 중에
                        stub.stdin.write("\n")
                        stub.stdin.flush()
                    note = pg.locator(".line.engine-end")
                    expect(note).to_have_count(1, timeout=20000)
                    expect(note).to_contain_text(word)
                    pg.wait_for_function("() => !document.querySelector('.app.connected')", timeout=8000)
                    pg.wait_for_timeout(2500)  # 뒤늦게 더 쏟아지지 않는지
                    assert note.count() == 1 and pg.locator(".line.engine-error").count() == 0, pg.locator("#lines").inner_text()
                    lines = pg.locator("#lines").inner_text()
                    assert "알 수 없" not in lines and "오류" not in lines, lines
                    assert pg.locator("#state").get_attribute("data-state") == "idle" and not pg.evaluate("() => [...document.querySelectorAll('.wait-cue')].some((n) => n.checkVisibility())")
                    if FACE_DIR:
                        assert pg.evaluate("() => window.__persona.face.stats().state") == "idle", pg.evaluate("() => window.__persona.face.stats().state")
                    seen = lines + "".join(f.read_text(errors="replace") for f in [s["tmp"] / "server.log", *(s["tmp"] / "voice").rglob("*.jsonl")])
                    assert not [x for x in LEAK if x in seen], "키 일부가 보임"
                    log = (s["tmp"] / "server.log").read_text(errors="replace")
                    bad = [x for x in log.splitlines() if "| ERROR" in x or "| WARNING" in x]
                    assert len(bad) <= 3, bad[:6]
                    pg.screenshot(path=str(out / f"p{15 + i}-engine-end-{how}.png"))
                    # 「음성 입력으로 바꾸기」 → 이어서 씀(엔진 없이)
                    pg.click(".engine-end-switch")
                    pg.wait_for_function("() => document.querySelector('.app').dataset.mode === 'dictation'", timeout=5000)
                    expect(pg.locator(".engine-end-switch")).to_have_count(0)
                    if i < 2:
                        n = pg.locator("#lines .line.me").count()
                        pg.fill("#typeInput", "지금 뭐 돌고 있어?")
                        pg.click("#typeSend")
                        pg.wait_for_selector(".app.connected", timeout=20000)
                        expect(pg.locator("#lines .line.me")).to_have_count(n + 1, timeout=8000)
                        subprocess.run([str(VOICE / "bin" / "say"), "네 건이 돌고 있어요.", "--port", str(s["say_port"])], check=True, capture_output=True)
                        expect(pg.locator(".line.notice").last).to_contain_text("네 건이", timeout=10000)
                        assert note.count() == 1
                    assert not pg.errors, pg.errors
                    pg.context.close()
                ok(f"{how} · {code or '까닭 없이 끊김'} — 안내 한 번, 기록 {len(bad)}줄, 쉬는 모습, 음성 입력으로 바뀜" + (" · 글을 보내고 답을 받음" if i < 2 else ""))
            finally:
                stub.kill()
        br.close()
    print(json.dumps({"checks": len(checks)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    t = time.time()
    code = main()
    print(f"끝 {code} · {time.time() - t:.0f}초")
    sys.exit(code)
