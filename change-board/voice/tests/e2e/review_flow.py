"""영상 검토 화면 시험(video-review · 12-19) — fake 엔진 앞단을 띄우고 Playwright(Chromium)로 붙는다.

  voice/.venv/bin/python tests/e2e/review_flow.py <출력 폴더> [--engine fake|openai-realtime --yes]
  (무거운 시험이라 .claude/tools/reclock.sh run voice-review -- … 로 감싸 돌린다)

흐름(PC 1280 낮): 「로그인 수정 데모 영상 보여 줘」 → 팝업(재생 시점이 흐름) → 판서(영상 멈춤 · 장면 M1 카드) → 동그라미 · 화살표 · 글자 ·
펜 · 되돌리기 → 합성 그림 썸네일 → 「크게」에서도 같은 자리 → 「이 단추를 오른쪽으로 옮기고 글자를 크게 해 줘」 → 되읽기
「notes/login-fix 데모 0:0N — …」 → 「응」 → 접수 · voice-inbox 줄의 review 첨부 → 이어 보기(클립) → 보면서 말하기 장면 · 글 장면 → 밤.
휴대폰 390(손가락 · 펜 · 손바닥 무시 · 가로로 돌림 · 밤 · 넘침 없음).

대역: 유튜브 퍼가기(iframe)는 같은 postMessage 규약을 말하는 시험 재생기 페이지로, 앞단의 영상 받기(yt-dlp)는 같은 시험 영상 파일
(VOICE_REVIEW_VIDEO_FILE)로 바꾼다 — 화면이 멈춘 장면과 앞단이 뽑은 장면 사진이 같은지 그림 차이로 잰다. 실제 유튜브 · yt-dlp 실측은
bench/review_capture.py. 사람 말은 글(「글로 말하기」)과 말 감지 사건(review.userSpeaking — RTVI 콜백이 부르는 함수)으로 넣는다.
임시 장부 폴더만 쓴다(진짜 <상태 폴더> 는 건드리지 않음).
"""
import argparse
import io
import json
import os
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

from PIL import Image, ImageChops, ImageStat
from playwright.sync_api import expect, sync_playwright

VOICE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(VOICE / "tests"))
from fixtures.fixture_repos import write_repos  # noqa: E402

FIXTURE = VOICE / "tests" / "fixtures" / "state"
KEY = "e2e-key-" + os.urandom(4).hex()
FONT = "/System/Library/Fonts/AppleSDGothicNeo.ttc"
COMMENT = "이 단추를 오른쪽으로 옮기고 글자를 크게 해 줘"

# 시험 재생기 — 유튜브 퍼가기와 같은 postMessage 규약(listening → initialDelivery · onReady · infoDelivery, command pause · play · seek)
PLAYER = """<!doctype html><html><head><meta charset="utf-8"></head>
<body style="margin:0;background:#000;overflow:hidden;height:100vh">
<video id="v" src="/__fake/video.webm" muted autoplay playsinline style="width:100%;height:100%;object-fit:contain;display:block"></video>
<script>
const v = document.getElementById('v'); let origin = null, ready = false;
const send = (d) => { if (origin) parent.postMessage(JSON.stringify(Object.assign({id: 1, channel: 'widget'}, d)), origin); };
const state = () => v.ended ? 0 : v.paused ? 2 : 1;
const info = () => send({event: 'infoDelivery', info: {currentTime: v.currentTime, playerState: state(), duration: v.duration || 0, playbackRate: v.playbackRate}});
addEventListener('message', (e) => {
  let d; try { d = JSON.parse(e.data); } catch { return; }
  if (d.event === 'listening') { origin = e.origin; if (!ready) { ready = true; send({event: 'initialDelivery', info: {currentTime: v.currentTime, playerState: state()}}); send({event: 'onReady', info: null}); } }
  if (d.event === 'command') { if (d.func === 'pauseVideo') v.pause(); if (d.func === 'playVideo') v.play(); if (d.func === 'seekTo') v.currentTime = d.args[0]; }
});
v.addEventListener('pause', () => setTimeout(info, 20)); v.addEventListener('play', info);
setInterval(() => { if (!v.paused) info(); }, 250);
</script></body></html>"""


def make_video(dst: Path) -> Path:
    """지어낸 앱 화면(가나정밀 주문 화면 · 「저장」 단추 — 그림은 Pillow) + 움직이는 막대 둘(ffmpeg) — 장면마다 그림이 달라 시점 대조가 된다."""
    from PIL import ImageDraw, ImageFont

    def font(n):
        try:
            return ImageFont.truetype(FONT, n)
        except OSError:
            return ImageFont.load_default()

    bg = Image.new("RGB", (1280, 720), (223, 231, 245))
    d = ImageDraw.Draw(bg)
    d.rectangle([0, 0, 1280, 96], fill=(29, 29, 31))
    d.text((48, 26), "가나정밀 · 주문 화면", font=font(38), fill="white")
    d.rounded_rectangle([96, 150, 1184, 520], radius=24, fill="white")
    d.text((140, 190), "주문 번호  GN-2412-018", font=font(34), fill=(29, 29, 31))
    d.text((140, 250), "납기  12월 24일 · 수량 120", font=font(30), fill=(86, 98, 126))
    d.rounded_rectangle([140, 370, 350, 456], radius=18, fill=(0, 90, 215))
    d.text((205, 388), "저장", font=font(40), fill="white")
    d.text((420, 392), "취소", font=font(34), fill=(86, 98, 126))
    png = dst.with_suffix(".png")
    bg.save(png)
    # 움직이는 막대(주황 120px/초 · 초록 40px/초) — overlay 는 틀마다 자리를 다시 셈(drawbox 의 t 는 처음 한 번만 셈)
    graph = ("[0:v][1:v]overlay=x='mod(t*120,1100)':y=600:shortest=1[a];"
             "[a][2:v]overlay=x=1150:y='560+mod(t*40,120)':shortest=1[v]")
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-loop", "1", "-framerate", "15", "-t", "60", "-i", str(png),
                    "-f", "lavfi", "-i", "color=c=0xff4d00:s=180x40:r=15", "-f", "lavfi", "-i", "color=c=0x0f9d58:s=60x30:r=15",
                    "-filter_complex", graph, "-map", "[v]", "-c:v", "libvpx-vp9", "-deadline", "realtime", "-cpu-used", "8",
                    "-b:v", "400k", "-pix_fmt", "yuv420p", str(dst)], check=True)
    return dst


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def bar_x(img: Image.Image) -> float | None:
    """시험 영상의 주황 막대(움직임 120px/초) 가운데 x — 1280 폭으로 맞춘 뒤 y=620 줄에서 찾는다."""
    im = img.convert("RGB").resize((1280, 720))
    xs = [x for x in range(1280) if (lambda c: c[0] > 200 and 40 < c[1] < 140 and c[2] < 80)(im.getpixel((x, 620)))]
    return round(sum(xs) / len(xs), 1) if xs else None


def diff(a: Image.Image, b: Image.Image) -> float:
    """두 그림의 평균 밝기 차(0~255) — 같은 크기 · 흑백으로."""
    a = a.convert("L").resize((320, 180))
    b = b.convert("L").resize((320, 180))
    return round(ImageStat.Stat(ImageChops.difference(a, b)).mean[0], 2)


def main(out: Path, engine: str) -> int:
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="voice-review-"))
    state = tmp / "state"
    shutil.copytree(FIXTURE, state)
    repos = write_repos(tmp / "repos.json")
    video = make_video(tmp / "fake.webm")
    port, say_port = free_port(), free_port()
    env = {**os.environ, "CHANGEBOARD_STATE_DIR": str(state), "VOICE_ACCESS_KEY": KEY, "VOICE_LOCAL_ONLY": "0", "VOICE_ENGINE": engine,
           "VOICE_PORT": str(port), "VOICE_SAY_PORT": str(say_port), "CHANGEBOARD_REPOS": str(repos),
           "VOICE_REVIEW_VIDEO_FILE": str(video)}
    env["VOICE_DEFAULT_MODE"] = "realtime"  # 실시간 대화 화면 시험(local-dictation 뒤 처음 기본은 음성 입력)
    env.pop("VOICE_ALLOWED_LOGINS", None)
    log = open(tmp / "server.log", "w")
    srv = subprocess.Popen([str(VOICE / "bin" / "voice-front")], env=env, stdout=log, stderr=subprocess.STDOUT)
    results = {"engine": engine, "shots": [], "checks": [], "numbers": {}}
    strict = engine == "fake"
    voice_dir = state / "voice"

    def check(msg):
        results["checks"].append(msg)
        print("✓", msg, flush=True)

    def shot(page, name, full=False):
        page.screenshot(path=str(out / name), full_page=full)
        results["shots"].append(name)

    def route(ctx):
        ctx.route("**/www.youtube-nocookie.com/embed/**", lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=PLAYER))
        ctx.route("**/www.youtube-nocookie.com/__fake/**", lambda r: r.fulfill(status=200, content_type="video/webm", path=str(video)))

    def connect(page):
        page.goto(f"http://127.0.0.1:{port}/#k={KEY}")
        expect(page.locator("#who")).to_have_text("접속 키로 들어옴", timeout=10000)
        page.click("#talk")
        expect(page.locator(".line.sys", has_text="연결됨")).to_be_visible(timeout=15000)

    def type_text(page, text):
        page.fill("#typeInput", text)
        page.click("#typeSend")

    def rv(page, expr):
        return page.evaluate(f"() => {{ const r = window.__review; return {expr}; }}")

    def open_video(page):
        type_text(page, "로그인 수정 데모 영상 보여 줘")
        expect(page.locator("#videoDlg")).to_be_visible(timeout=10000)
        src = page.locator("#videoFrame").get_attribute("src")
        assert "enablejsapi=1" in src and "origin=http%3A%2F%2F127.0.0.1" in src, src
        page.wait_for_function("() => window.__review.yt.ready && window.__review.yt.state === 1 && window.__review.yt.time() > 1.5", timeout=15000)
        expect(page.locator("#rvPen")).to_be_visible()
        return src

    def drag(page, tool, a, b, steps=10):
        """영상 영역 비율 좌표 a → b 로 끌기(마우스)."""
        page.click(f"#rvTool-{tool}")
        box = page.locator("#videoFrame").bounding_box()
        v = page.evaluate("() => window.__review.ink.rect()")
        P = lambda p: (box["x"] + v["x"] + p[0] * v["w"], box["y"] + v["y"] + p[1] * v["h"])  # noqa: E731
        page.mouse.move(*P(a))
        page.mouse.down()
        for i in range(1, steps + 1):
            t = i / steps
            page.mouse.move(*P((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t + (0.02 if tool == "pen" and i % 2 else 0))))
        page.mouse.up()

    def ink_at(page, p):
        """캔버스의 그 비율 자리(영상 영역 기준)에 판서가 그려져 있는지(알파)."""
        return page.evaluate("""(p) => { const ink = window.__review.ink; const v = ink.rect(); if (!ink.box.clientWidth) return -1; const dpr = ink.c.width / ink.box.clientWidth;
            const x = Math.round((v.x + p[0] * v.w) * dpr), y = Math.round((v.y + p[1] * v.h) * dpr);
            const d = ink.c.getContext('2d').getImageData(x - 3, y - 3, 7, 7).data; let a = 0; for (let i = 3; i < d.length; i += 4) a = Math.max(a, d[i]); return a; }""", p)

    def wait_card(page, mid, pred, timeout=20000):
        page.wait_for_function("([mid, pred]) => { const li = document.querySelector(`.line.review[data-mid='${mid}']`); return li && new Function('li', 'return ' + pred)(li); }",
                               arg=[mid, pred], timeout=timeout)

    def bundle(rid):
        return json.loads((voice_dir / "review" / rid / "bundle.json").read_text())

    page = None
    try:
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                break
            except OSError:
                time.sleep(0.2)
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
                                              "--autoplay-policy=no-user-gesture-required"])
            # ---- 1) PC 1280 낮 ------------------------------------------------------------
            ctx = browser.new_context(viewport={"width": 1280, "height": 800}, color_scheme="light", permissions=["microphone"])
            route(ctx)
            page = ctx.new_page()
            page.on("pageerror", lambda e: results.setdefault("page_errors", []).append(str(e)))
            connect(page)
            open_video(page)
            t_play = rv(page, "r.yt.time()")
            page.wait_for_timeout(600)
            check(f"팝업 재생기(enablejsapi · origin) — 재생 시점이 흐름 {t_play:.2f}s → {rv(page, 'r.yt.time()'):.2f}s · 머리에 「▶ {page.locator('.rv-time').inner_text()[2:]}」")
            shot(page, "rv01-pc-video-playing.png")
            # 판서 → 멈춤 · 장면 M1
            page.click("#rvPen")
            page.wait_for_function("() => window.__review.yt.state === 2 && window.__review.mid", timeout=5000)
            t_pause = rv(page, "r.yt.t")
            card = page.locator(".line.review").first
            expect(card).to_be_visible(timeout=5000)
            mid = card.get_attribute("data-mid")
            rid = card.get_attribute("data-rid")
            d0 = bundle(rid)["moments"][0]
            assert mid == "M1" and abs(d0["t"] - t_pause) < 0.05, (mid, d0, t_pause)
            expect(page.locator("#rvTools")).to_be_visible()
            check(f"판서 → 영상 멈춤(재생기 상태 2) · 장면 {mid} 시점 {d0['at']}({d0['t']}s = 멈춘 시각 {t_pause:.2f}s) · 링크 {d0['link']}")
            # 화면이 멈춘 장면 ↔ 앞단 장면 사진(같은 시험 영상 파일에서 ffmpeg 한 장)
            seen = Image.open(io.BytesIO(page.locator("#videoFrame").screenshot()))
            wait_card(page, mid, "li.querySelector('.rv-thumb') && !li.querySelector('.rv-thumb').hidden")
            frame = Image.open(voice_dir / "review" / rid / mid / "frame.jpg")
            other = tmp / "other.jpg"
            subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-ss", f"{t_pause + 1.5:.2f}", "-i", str(video), "-frames:v", "1", str(other)], check=True)
            xs, xf, xo = bar_x(seen), bar_x(frame), bar_x(Image.open(other))
            results["numbers"]["scene_vs_frame"] = {"bar_x_screen": xs, "bar_x_frame": xf, "bar_x_t_plus_1_5s": xo,
                                                    "mean_diff": diff(seen, frame)}
            assert xs is not None and xf is not None and abs(xs - xf) <= 24, (xs, xf, xo)  # 120px/초 → 0.2초 안
            check(f"앞단 장면 사진 = 화면이 멈춘 장면 — 움직이는 막대 x 화면 {xs} · 장면 사진 {xf}(차 {abs(xs - xf):.0f}px ≈ {abs(xs - xf) / 120:.2f}초) · 1.5초 뒤면 {xo}")
            # 판서: 동그라미(저장 단추) · 화살표(오른쪽) · 글자 · 펜 · 색 · 되돌리기
            drag(page, "circle", (0.09, 0.50), (0.29, 0.67))
            drag(page, "arrow", (0.30, 0.585), (0.55, 0.585))
            page.click("#rvColor-ffcc00")
            page.click("#rvTool-text")
            vbox = page.locator("#videoFrame").bounding_box()
            vr = page.evaluate("() => window.__review.ink.rect()")
            page.mouse.click(vbox["x"] + vr["x"] + 0.57 * vr["w"], vbox["y"] + vr["y"] + 0.5 * vr["h"])
            page.locator(".rv-text").fill("크게")
            page.locator(".rv-text").press("Enter")
            page.click("#rvColor-ff3b30")
            drag(page, "pen", (0.6, 0.2), (0.8, 0.25))
            assert rv(page, "r.ink.strokes.length") == 4
            page.click("#rvUndo")
            assert rv(page, "r.ink.strokes.map(s => s.tool).join(',')") == "circle,arrow,text"
            page.wait_for_function("() => window.__review.stats.lastUpload && window.__review.stats.lastUpload.n === 3", timeout=5000)
            wait_card(page, mid, "Number(li.querySelector('.rv-thumb').dataset.rev) >= 2")
            ink = json.loads((voice_dir / "review" / rid / mid / "ink.json").read_text())
            assert [s["tool"] for s in ink["strokes"]] == ["circle", "arrow", "text"] and ink["strokes"][2]["text"] == "크게"
            check("동그라미 · 화살표 · 글자(노랑) · 펜 → 되돌리기 = 3개 · 앞단에 비율 좌표(ink.json) + 투명 판서 그림 → 합성 그림 썸네일")
            page.wait_for_timeout(500)
            shot(page, "rv02-pc-drawing.png")
            # 크기가 바뀌어도 같은 자리(「크게」 — 틀이 16:9 가 아니어서 영상이 가운데에 들어감)
            right = (0.29, 0.585)  # 동그라미 오른쪽 끝
            a_before = ink_at(page, right)
            page.click("#videoBig")
            page.wait_for_timeout(500)
            a_big = ink_at(page, right)
            v_big = page.evaluate("() => window.__review.ink.rect()")
            assert a_before > 100 and a_big > 100, (a_before, a_big)
            shot(page, "rv03-pc-big.png")
            page.click("#videoBig")
            page.wait_for_timeout(300)
            check(f"「크게」(영상 영역 {int(v_big['w'])}×{int(v_big['h'])} · 위 여백 {int(v_big['y'])}px)에서도 판서가 같은 비율 자리에 다시 그려짐")
            # 말 → 장면 보기 → 되읽기 → 응 → 맡기기 줄에 review 첨부
            type_text(page, COMMENT)
            rb = page.locator(".line.readback .rb-text").last
            expect(rb).to_be_visible(timeout=15000)
            rb_text = rb.inner_text()
            if strict:
                assert f"notes/login-fix 데모 {d0['at']} — 동그라미 친 단추를 오른쪽으로 · 글자를 크게" in rb_text, rb_text
            check(f"「{COMMENT}」 → review_notes → 되읽기 「{rb_text.split(chr(10))[-1]}」")
            rb.scroll_into_view_if_needed()
            page.wait_for_timeout(900)  # 대화가 끝까지 부드럽게 밀린 뒤
            shot(page, "rv04-pc-readback.png")
            type_text(page, "응")
            expect(page.locator(".receipt", has_text="접수 V-")).to_be_visible(timeout=10000)
            lines = [json.loads(x) for x in (state / "voice-inbox.jsonl").read_text().splitlines()]
            line = lines[-1]
            rvw = line["review"]
            m0 = rvw["moments"][0]
            assert rvw["change"] == "notes/login-fix" and m0["id"] == mid and m0["link"] == d0["link"], rvw
            assert Path(m0["composite"]).exists() and COMMENT in m0["heard"], m0
            results["numbers"]["inbox_line"] = {k: line[k] for k in ("id", "text", "heard")} | {"review": rvw}
            wait_card(page, mid, f"li.dataset.receipts === '{line['id']}'")
            check(f"「응」 → 접수 {line['id']} · voice-inbox 줄 review 첨부(change · 영상 · {m0['id']} {m0['at']} · 링크 · 받아쓴 말 · 합성 그림 {Path(m0['composite']).name})")
            # 맡긴 뒤 더 그리면 새 장면 — 넘긴 그림은 그대로
            was = Path(m0["composite"]).read_bytes()
            drag(page, "circle", (0.6, 0.2), (0.8, 0.35))
            page.wait_for_function("(m) => window.__review.mid && window.__review.mid !== m && window.__review.stats.lastUpload.mid === window.__review.mid", arg=mid, timeout=8000)
            more = rv(page, "r.mid")
            page.wait_for_timeout(800)
            assert Path(m0["composite"]).read_bytes() == was
            check(f"맡긴 뒤 같은 자리에 더 그림 → 새 장면 {more} · 넘긴 합성 그림은 그대로")
            # 합성 그림: 판서가 장면 사진 위에(동그라미 자리의 빨강)
            comp = Image.open(m0["composite"]).convert("RGB")
            px = comp.getpixel((int(0.29 * comp.size[0]), int(0.585 * comp.size[1])))
            assert px[0] > 180 and px[2] < 120, px
            shutil.copy(m0["composite"], out / "rv-composite.png")
            results["shots"].append("rv-composite.png")
            # 이어 보기 → 장면 닫힘 · 클립
            page.click("#rvResume")
            page.wait_for_function("() => window.__review.yt.state === 1 && !window.__review.drawing", timeout=5000)
            wait_card(page, mid, "li.dataset.clip === 'ok'", timeout=60000)
            clip = voice_dir / "review" / rid / mid / "clip.mp4"
            dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(clip)],
                                       capture_output=True, text=True).stdout)
            results["numbers"]["clip_secs"] = round(dur, 2)
            check(f"▶ 이어 보기 → 영상 다시 재생 · 장면 닫힘 · 판서 지움 · 검토 클립 {dur:.1f}초(앞 3초 영상 + 판서 장면 + 사람 목소리)")
            # 보면서 말하기(말 감지 사건) → 장면(멈추지 않음)
            page.wait_for_timeout(1200)
            rv(page, "r.userSpeaking(true)")
            page.wait_for_function("() => window.__review.mid && window.__review.reason === 'speech'", timeout=5000)
            mid2 = rv(page, "r.mid")
            assert rv(page, "r.yt.state") == 1  # 영상은 그대로 흐름
            page.wait_for_timeout(1500)
            rv(page, "r.userSpeaking(false)")
            wait_card(page, mid2, "li.dataset.closed === '1'", timeout=6000)
            wait_card(page, mid2, "li.dataset.clip === 'ok'", timeout=60000)
            check(f"보면서 말하기(말 감지 시작) → 장면 {mid2}(영상은 계속 재생) · 말 끝 1.2초 뒤 닫힘 · 클립")
            # 글로 말하기(재생 중) → 장면에 붙음
            type_text(page, "(시험) 검토 장면 보기")
            page.wait_for_function("() => window.__review.stats.moments >= 4", timeout=5000)
            mid3 = rv(page, "r.cards.size && [...r.cards.keys()].pop()")
            wait_card(page, mid3, "li.querySelector('.rv-info').textContent.includes('말 1')", timeout=8000)
            check(f"재생 중 글로 말하기 → 장면 {mid3}(그 시점) · 그 글이 장면의 말로 붙음")
            # 묶음 파일 · 권한
            b = bundle(rid)
            assert [m["id"] for m in b["moments"]] == [mid, more, mid2, mid3]
            bdir = voice_dir / "review" / rid
            modes = {str(f.relative_to(bdir)): oct(stat.S_IMODE(f.stat().st_mode)) for f in bdir.rglob("*") if f.is_file()}
            assert set(modes.values()) == {"0o600"}, modes
            assert stat.S_IMODE(bdir.stat().st_mode) == 0o700
            results["numbers"]["bundle_files"] = sorted(modes)
            check(f"묶음 {rid}: bundle.json + 장면 {len(b['moments'])}개(ink · frame · composite · voice · clip) — 파일 0600 · 폴더 0700")
            page.wait_for_timeout(400)
            shot(page, "rv05-pc-cards.png")
            # 밤 — 다시 판서
            page.click("#theme")
            expect(page.locator("html")).to_have_attribute("data-theme", "dark")
            page.click("#rvPen")
            page.wait_for_function("() => window.__review.yt.state === 2 && window.__review.mid", timeout=5000)
            drag(page, "circle", (0.09, 0.50), (0.29, 0.67))
            page.click("#rvColor-ffcc00")
            drag(page, "hl", (0.1, 0.32), (0.5, 0.32))
            page.wait_for_timeout(900)
            shot(page, "rv06-pc-dark-drawing.png")
            page.keyboard.press("Escape")  # 판서 중 Esc = 판서 끝(팝업은 그대로)
            page.wait_for_timeout(300)
            assert not rv(page, "r.drawing") and page.locator("#videoDlg").is_visible()
            page.click("#videoClose")
            check("밤 테마 판서 · 형광 · Esc 는 판서만 끝냄(팝업은 그대로) · 닫기")
            ctx.close()

            # ---- 2) 휴대폰 390 — 손가락 · 펜 · 손바닥 무시 · 가로로 돌림 ----------------------
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True,
                                      color_scheme="light", permissions=["microphone"])
            route(ctx)
            page = ctx.new_page()
            cdp = ctx.new_cdp_session(page)
            connect(page)
            open_video(page)
            page.locator("#rvPen").tap()
            page.wait_for_function("() => window.__review.yt.state === 2 && window.__review.mid", timeout=5000)
            mmid = rv(page, "r.mid")

            def P(page, p):
                box = page.locator("#videoFrame").bounding_box()
                v = page.evaluate("() => window.__review.ink.rect()")
                return box["x"] + v["x"] + p[0] * v["w"], box["y"] + v["y"] + p[1] * v["h"]

            def touch_drag(a, b, steps=8):
                x, y = P(page, a)
                cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
                for i in range(1, steps + 1):
                    t = i / steps
                    x, y = P(page, (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
                    cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y}]})
                cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})

            def pen_drag(a, b, steps=8):
                x, y = P(page, a)
                cdp.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y, "button": "left", "clickCount": 1, "pointerType": "pen"})
                for i in range(1, steps + 1):
                    t = i / steps
                    x, y = P(page, (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
                    cdp.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y, "button": "left", "pointerType": "pen"})
                cdp.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": y, "button": "left", "clickCount": 1, "pointerType": "pen"})

            page.locator("#rvTool-circle").tap()
            touch_drag((0.09, 0.50), (0.29, 0.67))
            page.locator("#rvTool-arrow").tap()
            pen_drag((0.30, 0.585), (0.55, 0.585))
            n_pen = rv(page, "r.ink.strokes.length")
            touch_drag((0.6, 0.2), (0.9, 0.3))  # 펜을 쓴 뒤 손가락(손바닥) — 받지 않음
            assert n_pen == 2 and rv(page, "r.ink.strokes.length") == 2 and rv(page, "r.ink.penSeen"), (n_pen,)
            page.wait_for_function("() => window.__review.stats.lastUpload && window.__review.stats.lastUpload.n === 2", timeout=5000)
            wait_card(page, mmid, "li.querySelector('.rv-thumb') && !li.querySelector('.rv-thumb').hidden")
            sw = page.evaluate("() => [document.documentElement.scrollWidth, innerWidth]")
            assert sw[0] <= sw[1] + 1, f"390 에서 옆으로 넘침 {sw}"
            row = page.evaluate("() => { const r = document.getElementById('rvTools'); return [r.scrollWidth, r.clientWidth]; }")
            page.wait_for_timeout(400)
            shot(page, "rv07-mobile-390-drawing.png")
            check(f"휴대폰 390: 손가락으로 동그라미 · 펜으로 화살표 · 펜을 쓴 뒤 손가락 닿음은 무시(2개) · 도구 줄은 가로로 밀어 봄({row[0]}/{row[1]}px) · 넘침 없음")
            # 가로로 돌림 — 같은 비율 자리
            right = (0.29, 0.585)
            a1 = ink_at(page, right)
            page.set_viewport_size({"width": 844, "height": 390})
            page.wait_for_timeout(600)
            a2 = ink_at(page, right)
            assert a1 > 100 and a2 > 100, (a1, a2)
            shot(page, "rv08-mobile-landscape.png")
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(400)
            check("가로로 돌려도(844×390) 판서가 같은 비율 자리에")
            page.locator("#theme").tap()
            page.wait_for_timeout(700)
            shot(page, "rv09-mobile-390-dark.png")
            page.locator("#rvResume").tap()
            page.wait_for_timeout(300)
            page.locator("#videoClose").tap()
            page.wait_for_timeout(600)
            shot(page, "rv10-mobile-390-dark-cards.png")
            check("휴대폰 밤 — 판서 · 이어 보기 · 장면 카드")
            ctx.close()

            # ---- 3) 태블릿 펜 — 펜을 대면 곧바로 판서 · 필압 · 지우개 · 손가락은 그리지 않음 ----
            ctx = browser.new_context(viewport={"width": 820, "height": 1180}, device_scale_factor=2, has_touch=True,
                                      color_scheme="light", permissions=["microphone"])
            route(ctx)
            page = ctx.new_page()
            cdp = ctx.new_cdp_session(page)

            def pen(kind, x, y, force=0.5, buttons=1):
                cdp.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left" if kind != "mouseMoved" else "left",
                                                      "buttons": buttons, "clickCount": 1, "pointerType": "pen", "force": force})

            def pen_stroke(a, b, forces, steps=24, wave=0.03):
                x, y = P(page, a)
                pen("mousePressed", x, y, forces[0])
                for i in range(1, steps + 1):
                    t = i / steps
                    f = forces[0] + (forces[1] - forces[0]) * t
                    x, y = P(page, (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t + (wave if (i // 3) % 2 else -wave)))
                    pen("mouseMoved", x, y, f)
                pen("mouseReleased", x, y, 0, buttons=0)

            page.goto(f"http://127.0.0.1:{port}/#k={KEY}")
            expect(page.locator("#who")).to_have_text("접속 키로 들어옴", timeout=10000)
            tb = page.locator("#talk").bounding_box()
            pen("mousePressed", tb["x"] + tb["width"] / 2, tb["y"] + tb["height"] / 2)  # 펜으로 「눌러서 말하기」 — 이 기기는 펜 기기
            pen("mouseReleased", tb["x"] + tb["width"] / 2, tb["y"] + tb["height"] / 2, 0, buttons=0)
            expect(page.locator(".line.sys", has_text="연결됨")).to_be_visible(timeout=15000)
            assert page.evaluate("() => localStorage.getItem('voice-pen')") == "1"
            open_video(page)
            assert page.evaluate("() => document.querySelector('.video-frame .rv-ink').classList.contains('pen-ready')") and not rv(page, "r.drawing")
            # 「판서」를 누르지 않고 펜을 영상에 댄다 — 압력 0.15 → 0.95 로 그어 감
            pen_stroke((0.12, 0.30), (0.55, 0.36), (0.15, 0.95))
            page.wait_for_function("() => window.__review.drawing && window.__review.yt.state === 2 && window.__review.mid", timeout=6000)
            pmid = rv(page, "r.mid")
            ps = page.evaluate("() => window.__review.ink.strokes.map(s => ({tool: s.tool, n: s.pts ? s.pts.length : 0, pr: s.pts ? s.pts.map(q => q[2]) : []}))")
            assert len(ps) == 1 and ps[0]["tool"] == "pen" and ps[0]["n"] > 8, ps
            prs = [x for x in ps[0]["pr"] if x is not None]
            assert len(prs) == ps[0]["n"] and min(prs) < 0.3 and max(prs) > 0.8, prs
            page.wait_for_function(f"() => window.__review.stats.lastUpload && window.__review.stats.lastUpload.mid === '{pmid}'", timeout=6000)
            prid = page.locator(f".line.review[data-mid='{pmid}']").get_attribute("data-rid")
            ink = json.loads((voice_dir / "review" / prid / pmid / "ink.json").read_text())
            assert len(ink["strokes"][0]["pts"][0]) == 3, ink["strokes"][0]["pts"][:2]
            results["numbers"]["pen_pressure"] = {"points": ps[0]["n"], "min": min(prs), "max": max(prs)}
            check(f"태블릿 펜: 「판서」 없이 펜을 영상에 대면 곧바로 멈춤 · 장면 {pmid} · 자유 곡선 {ps[0]['n']}점 · 압력 {min(prs):.2f}~{max(prs):.2f} 가 좌표와 함께 앞단에([x, y, p])")
            # 필압 획: 압력이 낮은 앞쪽보다 높은 뒤쪽이 굵다(캔버스에서 획 둘레의 칠해진 칸 수)
            thick = page.evaluate("""() => { const ink = window.__review.ink; const v = ink.rect(); const dpr = ink.c.width / ink.box.clientWidth;
                const ctx = ink.c.getContext('2d'); const s = ink.strokes[0].pts;
                const col = (q) => { const x = Math.round((v.x + q[0] * v.w) * dpr), y0 = Math.round((v.y + (q[1] - 0.08) * v.h) * dpr);
                  const d = ctx.getImageData(x, y0, 1, Math.round(0.16 * v.h * dpr)).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 100) n++; return n; };
                return [col(s[Math.floor(s.length * 0.15)]), col(s[Math.floor(s.length * 0.85)])]; }""")
            assert thick[1] > thick[0] * 1.6, thick
            results["numbers"]["pen_thickness_px"] = thick
            check(f"필압 — 약하게 그은 앞쪽 {thick[0]}px · 세게 그은 뒤쪽 {thick[1]}px 굵기(채운 외곽선)")
            # 펜 기기에서는 판서 중에도 손가락이 그리지 않는다(스크롤 · 확대만)
            ta = page.evaluate("() => getComputedStyle(document.querySelector('.video-frame .rv-ink')).touchAction")
            touch_n0 = rv(page, "r.ink.strokes.length")
            x0, y0 = P(page, (0.2, 0.6))
            cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x0, "y": y0}]})
            for i in range(1, 8):
                x, y = P(page, (0.2 + 0.04 * i, 0.6))
                cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y}]})
            cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
            assert rv(page, "r.ink.strokes.length") == touch_n0 and (ta == "manipulation" or "pan" in ta), (ta,)  # pan-x pan-y pinch-zoom = manipulation
            check(f"판서 중 손가락은 그리지 않음 · 판서 층 touch-action 「{ta}」(손가락 스크롤 · 확대)")
            pen_stroke((0.15, 0.62), (0.45, 0.62), (0.5, 0.5), steps=12, wave=0.0)
            page.wait_for_timeout(300)
            page.wait_for_timeout(400)
            shot(page, "rv11-tablet-pen.png")
            # 지우개 — 펜의 지우개 쪽(button 5 · buttons 32)으로 둘째 획을 문지르면 통째로 지움, 도구 「지우개」로 첫 획도
            assert rv(page, "r.ink.strokes.length") == 2
            page.evaluate("""() => { const ink = window.__review.ink; const r = ink.c.getBoundingClientRect(); const v = ink.rect();
                const at = (x, y) => ({clientX: r.left + v.x + x * v.w, clientY: r.top + v.y + y * v.h});
                const ev = (type, x, y) => new PointerEvent(type, {pointerType: 'pen', pointerId: 77, isPrimary: true, bubbles: true, cancelable: true,
                  button: type === 'pointermove' ? -1 : 5, buttons: type === 'pointerup' ? 0 : 32, pressure: 0.5, ...at(x, y)});
                ink.c.dispatchEvent(ev('pointerdown', 0.25, 0.55)); ink.c.dispatchEvent(ev('pointermove', 0.3, 0.62)); ink.c.dispatchEvent(ev('pointerup', 0.3, 0.62)); }""")
            assert rv(page, "r.ink.strokes.length") == 1, rv(page, "r.ink.strokes.length")
            page.locator("#rvTool-eraser").tap()
            pen_stroke((0.3, 0.2), (0.3, 0.5), (0.5, 0.5), steps=10, wave=0.0)
            assert rv(page, "r.ink.strokes.length") == 0
            page.wait_for_function("() => window.__review.stats.lastUpload && window.__review.stats.lastUpload.n === 0", timeout=5000)
            check("지우개 — 펜 지우개 쪽(button 5 · buttons 32)으로 문지른 획 · 도구 「지우개」로 문지른 획을 통째로 지움 · 앞단에도 반영")
            # 이어 보기 → 다시 펜을 기다림, 덮인 영상을 마우스로 누르면 재생 · 멈춤(유튜브처럼)
            page.locator("#rvTool-pen").tap()
            page.locator("#rvResume").tap()
            page.wait_for_function("() => window.__review.yt.state === 1 && !window.__review.drawing", timeout=5000)
            assert page.evaluate("() => document.querySelector('.video-frame .rv-ink').classList.contains('pen-ready')")
            vx, vy = P(page, (0.5, 0.4))
            page.mouse.click(vx, vy)
            page.wait_for_function("() => window.__review.yt.state === 2", timeout=4000)
            assert not rv(page, "r.drawing")
            page.mouse.click(vx, vy)
            page.wait_for_function("() => window.__review.yt.state === 1", timeout=4000)
            check("이어 보기 뒤 다시 펜을 기다림 · 판서 층이 덮은 영상은 마우스로 누르면 재생 · 멈춤(아래 유튜브 단추 줄은 덮지 않음)")
            ctx.close()
            browser.close()
        results["ok"] = True
        return 0
    except Exception as e:
        results["ok"] = False
        results["error"] = f"{type(e).__name__}: {e} (줄 {traceback.extract_tb(e.__traceback__)[0].lineno})"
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
        shutil.copy(tmp / "server.log", out / "review-server.log")
        (out / "review-result.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))
        print(json.dumps({k: results[k] for k in ("ok", "error") if k in results}, ensure_ascii=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default="/tmp/voice-review-shots")
    ap.add_argument("--engine", default="fake", choices=["fake", "openai-realtime"])
    ap.add_argument("--yes", action="store_true", help="유료 엔진(openai-realtime)으로 돌림")
    a = ap.parse_args()
    if a.engine != "fake" and not a.yes:
        sys.exit("유료 엔진은 --yes 가 있어야 돕니다")
    sys.exit(main(Path(a.out), a.engine))
