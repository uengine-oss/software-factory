"""외부 접속(ngrok) 화면 시험 — fake 엔진 앞단 + 가짜 ngrok(VOICE_NGROK_BIN)으로 열기 · 외부 화면 · 소리 길 넘김 · 닫기.

  voice/.venv/bin/python tests/e2e/tunnel_flow.py <출력 폴더>
  (무거운 시험이라 .claude/tools/reclock.sh run voice-tunnel -- … 로 감싸 돌린다)

가짜 ngrok 은 「공개 주소」로 외부 전용 서버 주소(http://127.0.0.1:<빈 포트>)를 그대로 알린다 — 그 주소로 연 화면이 「외부 화면」이다
(서버가 받은 포트로 외부를 가리므로 브라우저 주소의 이름과 상관없다).
흐름: 이 맥 화면(1280) 정보 메뉴 → 「외부 접속 열기」 → QR · 주소 · 링크 복사 · 남은 시간 · 머리 「외부 열림」
→ 외부 화면(390): 키 없는 주소 → 접속 키 화면 → 같은 탭에서 #k= 링크(hashchange) → 들어옴 · 「외부」 표시 · 열기 단추 없음
→ WebRTC(같은 맥이라 바로 붙음) 대화 → UDP 를 막은 브라우저(휴대폰 데이터망 흉내) → WebRTC 시간 초과 → WebSocket 소리로 넘어가 대화 · 맡기기
→ 외부 화면에서 닫기 → 이 맥 화면 「외부 화면에서 닫았어요」 · 외부 주소 닿지 않음 · 다시 열면 새 키(옛 키 거절) · 밤 테마.
임시 장부 폴더만 쓴다(진짜 <상태 폴더> 는 건드리지 않음).
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fixtures.fixture_repos import write_repos  # noqa: E402

VOICE = Path(__file__).resolve().parents[2]
FIXTURE = VOICE / "tests" / "fixtures" / "state"
FAKE = VOICE / "tests" / "fixtures" / "fake_ngrok.py"
KEY = "e2e-key-" + os.urandom(4).hex()
MEDIA = ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"]
# 휴대폰 데이터망처럼 WebRTC 직접 연결이 안 되는 망 흉내 — 프록시 없는 UDP 를 쓰지 않게 해 ICE 후보가 없다
NO_UDP = ["--force-webrtc-ip-handling-policy=disable_non_proxied_udp"]


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def http_status(url: str, key: str) -> int | str:
    req = urllib.request.Request(url, headers={"X-Voice-Key": key})
    try:
        with urllib.request.urlopen(req, timeout=3) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except (urllib.error.URLError, OSError) as e:
        return type(e).__name__


def main(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="voice-tunnel-e2e-"))
    state = tmp / "state"
    shutil.copytree(FIXTURE, state)
    repos = write_repos(tmp / "repos.json")
    wrapper = tmp / "bin" / "fake-ngrok"
    wrapper.parent.mkdir()
    wrapper.write_text(f"#!/bin/sh\nexec {sys.executable} {FAKE} \"$@\"\n")
    wrapper.chmod(0o755)
    rec = tmp / "ngrok-args.jsonl"
    port, say_port = free_port(), free_port()
    env = {**os.environ, "CHANGEBOARD_STATE_DIR": str(state), "VOICE_ACCESS_KEY": KEY, "VOICE_LOCAL_ONLY": "0", "VOICE_ENGINE": "fake",
           "VOICE_PORT": str(port), "VOICE_SAY_PORT": str(say_port), "CHANGEBOARD_REPOS": str(repos),
           "VOICE_NGROK_BIN": str(wrapper), "FAKE_NGROK_ARGS": str(rec), "FAKE_NGROK_MODE": "ok",
           "VOICE_REMOTE_WEBRTC_WAIT": "4", "VOICE_STUN_URLS": ""}
    env["VOICE_DEFAULT_MODE"] = "realtime"  # 실시간 대화 화면 시험(local-dictation 뒤 처음 기본은 음성 입력)
    env.pop("VOICE_ALLOWED_LOGINS", None)
    log = open(tmp / "server.log", "w")
    srv = subprocess.Popen([str(VOICE / "bin" / "voice-front")], env=env, stdout=log, stderr=subprocess.STDOUT)
    results = {"shots": [], "checks": [], "timings": {}}

    def shot(page, name, **kw):
        page.wait_for_timeout(700)  # 정보 메뉴 · 말풍선 나타나는 움직임(.3초)이 끝난 뒤
        page.screenshot(path=str(out / name), **kw)
        results["shots"].append(name)

    def check(text):
        results["checks"].append(text)
        print("  ✓", text, flush=True)

    try:
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                break
            except OSError:
                time.sleep(0.2)
        with sync_playwright() as p:
            browser = p.chromium.launch(args=MEDIA)
            # 1) 이 맥 화면(PC 1280) — 정보 메뉴 안 「외부 접속 열기」
            mac = browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1.5, color_scheme="light",
                                      permissions=["microphone", "clipboard-read", "clipboard-write"])
            page = mac.new_page()
            page.goto(f"http://127.0.0.1:{port}/#k={KEY}")
            expect(page.locator("#who")).to_have_text("접속 키로 들어옴", timeout=10000)
            expect(page.locator("#tunnelBadge")).to_be_hidden()
            page.click("#infoBtn")
            expect(page.locator("#tunnelBtn")).to_have_text("외부 접속 열기", timeout=5000)
            expect(page.locator("#tunnelState")).to_have_text("닫힘")
            expect(page.locator("#tunnelNote")).to_contain_text("30분 뒤 닫힘")
            # 기본 화면에 엔진 · 접속 글이 다시 나오지 않는다(stage-ui 결정) — 정보 메뉴 안에만
            brand = [x.strip() for x in page.locator(".top .brand").inner_text().splitlines() if x.strip()]
            assert brand[:2] == ["소프트웨어 공장", "AI CTO 와 대화하기"], brand
            check("이 맥 화면: 정보 메뉴 안 「외부 접속 열기」 · 닫힘 · 30분 안내(머리는 「소프트웨어 공장」 · 제목만)")
            shot(page, "01-mac-1280-closed.png")
            t0 = time.time()
            page.click("#tunnelBtn")
            expect(page.locator("#tunnelState")).to_have_text("열림", timeout=30000)
            results["timings"]["open_secs_fake"] = round(time.time() - t0, 2)
            expect(page.locator("#tunnelQr")).to_be_visible()
            expect(page.locator("#tunnelLeft")).to_contain_text("아무 일 없으면 30분 뒤 닫혀요")
            expect(page.locator("#tunnelBadge")).to_be_visible()
            expect(page.locator("#tunnelBtn")).to_have_text("외부 접속 닫기")
            st = page.evaluate("() => window.__tunnel.st")
            link, url = st["link"], st["url"]
            assert "#k=" in link and KEY not in link, "외부 링크에 로컬 키가 들어감"
            ext_key = link.split("#k=", 1)[1]
            qr = page.locator("#tunnelQr").evaluate("img => [img.naturalWidth, img.src.slice(0, 26)]")
            assert qr[0] > 50 and qr[1].startswith("data:image/svg+xml"), qr
            page.click("#tunnelCopy")
            expect(page.locator("#tunnelCopy")).to_have_text("복사했어요")
            assert page.evaluate("() => navigator.clipboard.readText()") == link
            check("열기 → QR · 주소 · 「링크 복사」(클립보드 = #k= 링크) · 남은 시간 · 머리 「외부 열림」")
            args = [json.loads(x) for x in rec.read_text().splitlines()][-1]["args"]
            remote_port = int(args[1].rsplit(":", 1)[1])
            assert remote_port not in (port, say_port) and f":{say_port}" not in " ".join(args)
            check(f"ngrok 이 내보내는 것은 외부 전용 서버 하나(say 큐 {say_port} · 로컬 화면 {port} 아님)")
            shot(page, "02-mac-1280-open.png")

            # 2) 외부 화면(휴대폰 390) — 키 없는 주소 → 접속 키 화면 → 같은 탭에서 #k= (hashchange)
            phone = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, color_scheme="light",
                                        permissions=["microphone"])
            rp = phone.new_page()
            rp.goto(url + "/")
            expect(rp.locator("#keyGate")).to_be_visible(timeout=10000)
            rp.evaluate("k => { location.hash = 'k=' + k; }", ext_key)
            expect(rp.locator("#keyGate")).to_be_hidden(timeout=10000)
            expect(rp.locator("#talk")).to_be_enabled()
            assert "#k=" not in rp.url
            check("외부 화면: 키 없이 연 탭에 #k= 링크를 열어도(hashchange) 키를 읽고 주소에서 지움")
            expect(rp.locator("#tunnelBadge")).to_be_visible(timeout=10000)
            expect(rp.locator("#tunnelBadge")).to_contain_text("외부")
            rp.click("#infoBtn")
            expect(rp.locator("#tunnelState")).to_have_text("열림")
            expect(rp.locator("#who")).to_have_text("외부 접속 키로 들어옴")
            expect(rp.locator("#tunnelBtn")).to_have_text("외부 접속 닫기")
            expect(rp.locator("#tunnelOpen")).to_be_hidden()  # QR · 링크(키)는 이 맥 화면에만
            expect(rp.locator("#tunnelLeft")).to_contain_text("뒤 닫혀요")
            box = rp.evaluate("() => [document.documentElement.scrollWidth, window.innerWidth]")
            assert box[0] <= box[1] + 1, f"390 에서 옆으로 넘침: {box}"
            check("외부 화면: 머리 「외부」 표시 · 닫기 단추 · 남은 시간, 열기 · QR · 키 없음(390 넘침 없음)")
            shot(rp, "03-remote-390-info.png")
            assert http_status(f"http://127.0.0.1:{port}/api/whoami", ext_key) == 401
            assert http_status(f"{url}/api/whoami", KEY) == 401
            check("외부 키는 이 맥 7860 에서, 로컬 키는 외부 주소에서 거절")
            rp.click("#infoBtn")
            t0 = time.time()
            rp.click("#talk")
            expect(rp.locator(".line.sys", has_text="연결됨")).to_be_visible(timeout=20000)
            results["timings"]["remote_webrtc_connect_secs"] = round(time.time() - t0, 2)
            assert rp.locator("#via").inner_text() == "WebRTC(직접)", rp.locator("#via").inner_text()
            rp.fill("#typeInput", "지금 뭐 돌고 있어?")
            rp.click("#typeSend")
            expect(rp.locator(".line.bot", has_text="열린 change").last).to_be_visible(timeout=10000)
            check("외부 화면 WebRTC(같은 맥 — 같은 와이파이 흉내) 연결 · 상태 질문 답")
            rp.click("#talk")
            expect(rp.locator("#state")).to_have_attribute("data-state", "idle", timeout=10000)

            # 3) UDP 를 막은 브라우저(휴대폰 데이터망 흉내) — WebRTC 시간 초과 → WebSocket 소리
            nb = p.chromium.launch(args=MEDIA + NO_UDP)
            cell = nb.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, color_scheme="light",
                                  permissions=["microphone"])
            cp = cell.new_page()
            cp.goto(link)
            expect(cp.locator("#talk")).to_be_enabled(timeout=10000)
            t0 = time.time()
            cp.click("#talk")
            expect(cp.locator(".line.sys", has_text="연결됨")).to_be_visible(timeout=30000)
            results["timings"]["fallback_connect_secs"] = round(time.time() - t0, 2)
            via = cp.locator("#via").inner_text()
            assert via == "WebSocket(터널을 거침)", via
            assert cp.evaluate("() => document.querySelector('.app').dataset.via") == "websocket"
            check(f"UDP 막힌 브라우저: WebRTC {env['VOICE_REMOTE_WEBRTC_WAIT']}초 기다린 뒤 WebSocket 소리로 넘어감(연결까지 {results['timings']['fallback_connect_secs']}초)")

            def type_and_wait(pg, text, bot_has):
                pg.fill("#typeInput", text)
                pg.click("#typeSend")
                expect(pg.locator(".line.me", has_text=text)).to_be_visible(timeout=10000)
                expect(pg.locator(".line.bot", has_text=bot_has).last).to_be_visible(timeout=10000)

            type_and_wait(cp, "지금 뭐 돌고 있어?", "열린 change")
            type_and_wait(cp, "밀스톤 영상 다시 찍어", "밀스톤 change 영상 다시 찍기")
            type_and_wait(cp, "응", "맡겼어요. 접수 V-")
            rows = [json.loads(x) for x in (state / "voice-inbox.jsonl").read_text().splitlines()]
            assert rows[-1]["who"] == "remote-key", rows[-1]
            check("WebSocket 세션: 상태 답 · 되읽기 → 응 → 접수(voice-inbox 「누가」 = remote-key, 기본 허용)")
            cp.click("#infoBtn")
            shot(cp, "04-remote-390-websocket.png")
            cp.click("#infoBtn")
            cp.click("#talk")
            expect(cp.locator("#state")).to_have_attribute("data-state", "idle", timeout=10000)

            # 4) 외부 화면에서 닫기 → 이 맥 화면 · 외부 주소
            rp.click("#infoBtn")
            t0 = time.time()
            rp.click("#tunnelBtn")
            expect(rp.locator("#tunnelState")).to_have_text("닫는 중…", timeout=5000)
            for _ in range(60):
                if http_status(f"{url}/api/health", "") not in (200, 503):
                    break
                time.sleep(0.1)
            assert http_status(f"{url}/api/health", "") not in (200, 503), "닫은 뒤에도 외부 주소가 열림"
            page.evaluate("() => window.__tunnel.refresh()")
            expect(page.locator("#tunnelState")).to_have_text("닫힘", timeout=15000)
            results["timings"]["remote_close_secs"] = round(time.time() - t0, 2)
            expect(page.locator("#tunnelNote")).to_have_text("외부 화면에서 닫았어요")
            expect(page.locator("#tunnelBadge")).to_be_hidden()
            check("외부 화면 「외부 접속 닫기」 → 외부 주소 닿지 않음 · 이 맥 화면 「외부 화면에서 닫았어요」 · 표시 사라짐")
            shot(page, "05-mac-1280-closed-by-remote.png")
            pids = [json.loads(x)["pid"] for x in rec.read_text().splitlines()]
            alive = [pid for pid in pids if subprocess.run(["kill", "-0", str(pid)], capture_output=True).returncode == 0]
            assert not alive, f"가짜 ngrok 이 남음: {alive}"
            check("닫은 뒤 이 앞단이 띄운 ngrok 프로세스 없음")

            # 5) 다시 열기 → 새 키(옛 키 거절) · 밤 테마
            page.click("#theme")  # 밤 테마(정보 메뉴는 바깥을 누르면 닫힌다 — 다시 연다)
            page.click("#infoBtn")
            page.click("#tunnelBtn")
            expect(page.locator("#tunnelState")).to_have_text("열림", timeout=30000)
            st2 = page.evaluate("() => window.__tunnel.st")
            key2 = st2["link"].split("#k=", 1)[1]
            assert key2 != ext_key
            assert http_status(f"{st2['url']}/api/whoami", ext_key) == 401
            assert http_status(f"{st2['url']}/api/whoami", key2) == 200
            check("다시 열면 새 외부 키 — 옛 키는 거절")
            shot(page, "06-mac-1280-open-dark.png")
            pm = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, color_scheme="dark",
                                     permissions=["microphone"])
            mp = pm.new_page()
            mp.goto(f"http://127.0.0.1:{port}/#k={KEY}")
            expect(mp.locator("#who")).to_have_text("접속 키로 들어옴", timeout=10000)
            expect(mp.locator("#tunnelBadge")).to_be_visible(timeout=10000)
            mp.click("#infoBtn")
            expect(mp.locator("#tunnelQr")).to_be_visible()
            box = mp.evaluate("() => [document.documentElement.scrollWidth, window.innerWidth]")
            assert box[0] <= box[1] + 1, f"390 에서 옆으로 넘침: {box}"
            check("이 맥 화면 390 · 밤 테마: QR · 닫기(넘침 없음)")
            shot(mp, "07-mac-390-open-dark.png")
            page.click("#tunnelBtn")
            expect(page.locator("#tunnelState")).to_have_text("닫힘", timeout=15000)
            check("이 맥 화면 「외부 접속 닫기」 → 닫힘")
            nb.close()
            browser.close()
    finally:
        srv.terminate()
        try:
            srv.wait(10)
        except subprocess.TimeoutExpired:
            srv.kill()
        log.close()
        if rec.exists():
            for x in rec.read_text().splitlines():
                pid = json.loads(x)["pid"]
                subprocess.run(["kill", str(pid)], capture_output=True)
    (out / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))
    print(json.dumps({"checks": len(results["checks"]), "shots": len(results["shots"]), "timings": results["timings"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/voice-tunnel-shots")))
