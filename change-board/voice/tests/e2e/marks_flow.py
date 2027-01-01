"""왼편에 띄운 것 위의 판서 — 화면 시험(change aicto-sees-open-picture). fake 엔진 · 지어낸 주문 앱 시안과 영상 · 임시 장부.

  voice/.venv/bin/python tests/e2e/marks_flow.py <출력 폴더>

1) 대상 다섯(구조 그림 · 보드의 카드 · 카드 안의 그림 · 문서 · 영상 장면)마다 판서 → 「무엇 위에」가 엔진에 → 고칠 점을 넘기기(접수 줄의 review)
2) 여러 곳에 이어서 그리면 한 묶음 · 되읽기 → 「응」 → 화면의 판서가 걷힘 · 녹화(그린 차례 + 말소리)
3) 판서 중에 보드가 새로 고쳐지거나 창 크기가 바뀌어도 자리가 그대로 · 그리지 않고 끝내면 아무것도 남지 않음
6) 판서하는 사이에 앞단이 다시 뜨거나 연결이 끊기면 판서를 걷고 다시 표시하라고 알림
4) 비공개 저장소의 카드는 엔진에 가는 그림에서 덮임 · 밖에서 접속하면 그림을 보내지 않음 · 음성 입력은 원문과 함께 넘어감
5) 휴대폰 390(손가락) 밝음 · 어두움: 도구 줄이 넘치지 않음 · 판서 칸 크기가 그대로
"""
import json
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dash_server import launch  # noqa: E402
from picture_talk_flow import KEY, MOCKS, prepare, write_pictures  # noqa: E402
from review_flow import PLAYER, make_video  # noqa: E402

VID = "demoVideo01"
FIX = "여기를 이렇게 고쳐 줘"
SCRIPT = {
    "여기 어때?": {"look": True},
    FIX: {"call": "review_notes", "then": {"call": "readback", "args": {"text": "$review_head — 표시한 곳 고치기", "heard": "$heard", "review": "$review_ids"}}},
    "데모 영상 보여 줘": {"call": "show_video", "args": {"key": KEY, "kind": "demo"}},
}
MERMAID = "flowchart LR\n  subgraph 앞단\n    A[주문 화면] --> B[주문 서비스]\n  end\n  B -->|저장| C[(주문 테이블)]\n  B --> D[알림 보내기]"


def main(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    checks = []
    ok = lambda s: (checks.append(s), print("ok ·", s, flush=True))  # noqa: E731
    pics, video = out / "source", make_video(out / "fake.webm")
    env = {"VOICE_PICTURE_SOURCE": str(pics), "VOICE_REVIEW_VIDEO_FILE": str(video)}
    with launch(SCRIPT, cps="60", extra_env=env) as s, sync_playwright() as p:
        prepare(s)
        write_pictures(s["state"], pics, key=KEY)
        f = s["state"] / "snapshot.json"
        snap = json.loads(f.read_text(encoding="utf-8"))
        next(c for c in snap["changes"] if c["key"] == KEY)["videos"] = [{"id": VID, "label": "데모 영상", "kind": "demo", "url": f"https://youtu.be/{VID}"}]
        f.write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
        repos = Path(s["env"]["CHANGEBOARD_REPOS"])
        r = json.loads(repos.read_text(encoding="utf-8"))
        for x in r["repos"]:
            if x["short"] == "book":  # 고객 비공개 저장소
                x["atlas"] = False
        repos.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
        box = s["state"] / "voice-inbox.jsonl"
        rows = lambda: [json.loads(x) for x in box.read_text().splitlines()] if box.exists() else []  # noqa: E731
        br = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
        errors = []
        head = "{ 'X-Voice-Key': localStorage.getItem('voice-key') || '', 'Content-Type': 'application/json' }"

        def enter(url, w=1280, h=800, scheme="light", mode="realtime", connect=True):
            ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=2 if w < 500 else 1.5, color_scheme=scheme, permissions=["microphone"], service_workers="block", has_touch=w < 500)

            def drive(route):
                f = next((pics / f"{i}.png" for i, _ in MOCKS if i in route.request.url), None)
                route.fulfill(status=200, content_type="image/png", body=f.read_bytes()) if f else route.fulfill(status=403, body="")

            ctx.route("https://drive.google.com/**", drive)
            ctx.route("**/www.youtube-nocookie.com/embed/**", lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=PLAYER))
            ctx.route("**/www.youtube-nocookie.com/__fake/**", lambda r: r.fulfill(status=200, content_type="video/webm", path=str(video)))
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto(url)
            pg.wait_for_function("() => window.__marks")
            pg.evaluate("(m) => fetch('api/mode', { method: 'POST', headers: %s, body: JSON.stringify({ mode: m }) })" % head, mode)
            pg.reload()
            pg.wait_for_function("() => { const f = window.frames.panel; return innerWidth < 500 ? window.__marks : f && f.__cb && f.__cb.state.readOk }", timeout=30000)
            if connect:
                pg.click("#talk")
                expect(pg.locator(".line.sys", has_text="연결됨").last).to_be_visible(timeout=20000)
            return pg

        def say(pg, text):
            n = pg.locator(".line.bot").count()
            pg.fill("#typeInput", text)
            pg.click("#typeSend")
            expect(pg.locator(".line.bot")).to_have_count(n + 1, timeout=20000)
            return pg.locator(".line.bot").last.inner_text()

        def fix(pg):
            """고칠 점 → 되읽기 카드 → 「응」 → 접수 줄."""
            n, k = pg.locator(".line.readback").count(), len(rows())
            pg.fill("#typeInput", FIX)
            pg.click("#typeSend")
            expect(pg.locator(".line.readback")).to_have_count(n + 1, timeout=20000)
            text = pg.locator(".line.readback").last.inner_text()
            say(pg, "응")
            assert len(rows()) == k + 1, rows()[-1]
            return text, rows()[-1]

        def shot(pg, name):
            pg.wait_for_timeout(400)
            pg.screenshot(path=str(out / name))
            over = pg.evaluate("() => document.documentElement.scrollWidth - innerWidth")
            assert over <= 1, f"{name}: 옆으로 {over}px 넘침"

        cur = lambda pg: pg.evaluate("() => { const c = window.__marks.cur; return c && { mid: c.mid, rid: c.rid, sent: c.sent || 0, held: !!c.img, strokes: window.__marks.ink.strokes } }")  # noqa: E731

        def start(pg, name):
            size = pg.evaluate("(n) => { const b = window.__marks.places[n].box.getBoundingClientRect(); return [b.x, b.y, b.width, b.height] }", name)
            pg.click(f"#{name}Mark")
            pg.wait_for_function("() => window.__marks.cur && window.__marks.cur.sent", timeout=15000)
            now = pg.evaluate("(n) => { const b = window.__marks.places[n].box.getBoundingClientRect(); return [b.x, b.y, b.width, b.height] }", name)
            assert max(abs(a - b) for a, b in zip(size, now)) < 1, f"판서를 켜니 칸이 달라짐 {size} → {now}"
            over = pg.evaluate("(n) => { const b = window.__marks.places[n].bar, r = b.getBoundingClientRect(); return [...b.querySelectorAll('.mk-btn')].filter((x) => x.getClientRects().length).every((x) => x.getBoundingClientRect().right <= r.right + 1) }", name)
            assert over, "판서 끝 단추가 줄 밖으로 나감"
            return now

        def where(pg, name, sel):
            """끼운 화면 안 요소의 자리 → 바깥 화면 좌표."""
            fr = pg.frame(name=name)
            fr.locator(sel).first.scroll_into_view_if_needed()
            b = fr.locator(sel).first.bounding_box()  # 바깥 화면 기준으로 준다
            return b["x"], b["y"], b["width"], b["height"]

        def draw(pg, tool, a, b, touch=False):
            pg.click(f"#mkTool-{tool}") if not touch else pg.tap(f"#mkTool-{tool}")
            n = len(cur(pg)["strokes"])
            if touch:
                pg.evaluate("""([a, b]) => { const c = window.__marks.ink.c; const ev = (t, p) => c.dispatchEvent(new PointerEvent(t, { bubbles: true, cancelable: true, pointerId: 7, pointerType: 'touch', isPrimary: true, clientX: p[0], clientY: p[1], buttons: 1 }));
                    ev('pointerdown', a); for (let i = 1; i <= 8; i++) ev('pointermove', [a[0] + (b[0] - a[0]) * i / 8, a[1] + (b[1] - a[1]) * i / 8]); ev('pointerup', b) }""", [a, b])
            else:
                pg.mouse.move(*a)
                pg.mouse.down()
                pg.mouse.move(*b, steps=12)
                pg.mouse.up()
            if len(cur(pg)["strokes"]) != n + 1:
                pg.screenshot(path=str(out / "fail.png"))
                raise AssertionError(f"획이 그려지지 않음 {tool} {a} {b}")

        def ring(pg, r, pad=6, **kw):
            x, y, w, h = r
            draw(pg, "circle", (x - pad, y - pad), (x + w + pad, y + h + pad), **kw)

        def one(row, n=-1):
            return row["review"]["moments"][n]

        def files_ok(m):
            assert Path(m["composite"]).exists(), m
            for _ in range(60):
                if Path(m["clip"]).exists():
                    return
                pg.wait_for_timeout(250)
            raise AssertionError("녹화가 만들어지지 않음 " + m["clip"])

        def bare(m, most=0.002):
            """가림(회색 칸)이 덮은 넓이 — 비공개 글이 창 뒤에 있을 뿐이면 창 위를 덮지 않는다."""
            from PIL import Image
            im = Image.open(m["composite"]).convert("RGB")
            part = sum(n for n, c in im.getcolors(1 << 24) if c == (142, 142, 147)) / (im.size[0] * im.size[1])
            assert part < most, f"보이는 것을 가림 {part:.3f} {m['composite']}"

        def behind(pg):
            """창 뒤에 흐려진 화면의 글 줄은 앞단에 알리지 않는다."""
            got = pg.evaluate("() => { const s = window.__marks.cur.still; return [s.lines.map((x) => x.n).join(' '), s.send !== s.jpg] }")
            assert "용어집" not in got[0] and got[1], got

        # 1) 구조 그림
        pg = enter(s["url"])
        pg.evaluate("(m) => window.__stage.offer(m, '주문이 흐르는 길', { force: true })", MERMAID)
        pg.wait_for_function("() => document.querySelector('#stageView g.node')")
        pg.wait_for_timeout(600)
        start(pg, "stage")
        n = pg.locator("#stageView g.node", has_text="주문 테이블").bounding_box()
        ring(pg, (n["x"], n["y"], n["width"], n["height"]))
        t = say(pg, "여기 어때?")
        assert "보고 있어요" in t and "주문 테이블" in t, t
        shot(pg, "01-diagram.png")
        text, row = fix(pg)
        m = one(row)
        assert m["kind"] == "stage" and m["target"]["kind"] == "diagram" and any("주문 테이블" in x for x in m["on"]), m
        expect(pg.locator("#mkTools")).to_be_hidden()
        assert cur(pg) is None
        files_ok(m)
        ok("구조 그림: 동그라미 친 상자를 알고, 넘기면 화면의 판서가 걷히고 그림 · 녹화가 붙음")
        pg.evaluate("() => window.__stage.close()")

        # 2) 보드의 카드 + 카드 안의 그림 + 문서 → 한 묶음
        pg.evaluate("([v, f]) => window.__board.openBoard('board:' + JSON.stringify({ filter: f, view: v }), '')", ["kanban", {}])
        pg.wait_for_function("() => { const f = window.frames.stage; return f && f.__cb && f.__cb.state.readOk }", timeout=30000)
        pg.wait_for_timeout(500)
        st = pg.frame(name="stage")
        st.locator(f'.kc[data-key="{KEY}"]').first.scroll_into_view_if_needed()
        start(pg, "stage")
        ring(pg, where(pg, "stage", f'.kc[data-key="{KEY}"]'))
        t = say(pg, "여기 어때?")
        assert "카드 「오프라인" in t, t
        shot(pg, "02-card.png")
        before = cur(pg)["strokes"]
        # 새로 고침 · 스크롤 · 창 크기 — 찍어 둔 모습이 깔리고 획은 그대로
        st.evaluate("() => { document.querySelector('.kb-col').prepend(document.createElement('hr')) }")
        pg.wait_for_function("() => window.__marks.cur.img")
        pg.set_viewport_size({"width": 1180, "height": 760})
        pg.wait_for_timeout(400)
        assert cur(pg)["strokes"] == before and cur(pg)["held"]
        assert pg.evaluate("() => window.__marks.places.stage.frame.idle()") is True  # 다시 읽지 않고 쉼
        shot(pg, "03-held.png")
        pg.set_viewport_size({"width": 1280, "height": 800})
        ok("보드의 카드: 화면이 새로 고쳐지고 창 크기가 바뀌어도 표시한 자리가 그대로")
        pg.click("#stageMark")
        expect(pg.locator("#mkTools")).to_be_hidden()
        pg.evaluate("() => window.__board.close(true)")
        fr = pg.frame(name="panel")
        fr.evaluate("(k) => window.__cb.open(k)", KEY)
        fr.locator("#drawer .pic-c[data-pic=mockpicture01]").first.evaluate("(n) => n.scrollIntoView({ block: 'center' })")
        pg.wait_for_timeout(500)
        fr.evaluate("() => { const t = document.getElementById('toast'); t.textContent = '새 승인 요청 — 알림 줄의 제목'; t.hidden = false }")
        start(pg, "panel")
        behind(pg)
        assert not pg.evaluate("() => window.__marks.cur.still.lines.some((x) => x.n.includes('알림 줄의 제목'))")  # 잠깐 뜨는 알림 줄은 그림에 넣지 않는다
        ring(pg, where(pg, "panel", "#drawer .pic-c[data-pic=mockpicture02]"), pad=3)
        x, y, w, h = where(pg, "panel", "#drawer .pic-c[data-pic=mockpicture01]")
        draw(pg, "arrow", (x + w * .9, y + h * 1.6), (x + w / 2, y + h / 2))
        t = say(pg, "여기 어때?")
        assert "02 주문 자세히" in t and "01 주문 목록" in t, t
        shot(pg, "04-picture-in-card.png")
        pg.click("#panelMark")
        fr.locator(".d-tabs [role=tab]", has_text="proposal").click()
        pg.wait_for_timeout(400)
        start(pg, "panel")
        ring(pg, where(pg, "panel", "#drawerBody h2:has-text('Why')"), pad=2)
        shot(pg, "05-doc.png")
        text, row = fix(pg)
        ms = row["review"]["moments"]
        assert [m["target"]["kind"] for m in ms] == ["board", "card", "doc"], [m["target"] for m in ms]
        assert all(m["change"] == KEY for m in ms) and row["review"]["change"] == KEY and ms[2]["target"]["section"] == "Why", ms
        for m in ms:
            files_ok(m)
        for m in ms[1:]:
            bare(m)
        ok("카드 · 카드 안의 그림 · 문서에 이어서 그린 것이 한 묶음으로 넘어감")

        # 크게 띄운 그림
        fr.evaluate("(k) => window.__cb.pics.openList([{ id: 'mockpicture01', name: '01 주문 목록' }], 0, k)", KEY)
        fr.wait_for_function("() => window.__cb.pics.state() && window.__cb.pics.state().show === 'full'", timeout=15000)
        pg.wait_for_timeout(400)
        start(pg, "panel")
        x, y, w, h = where(pg, "panel", "#picView .pv-img")
        draw(pg, "circle", (x + w * .84, y + h * .005), (x + w * .99, y + h * .07))
        t = say(pg, "여기 어때?")
        assert "그림" in t and "01 주문 목록" in t, t
        shot(pg, "06-picture.png")
        text, row = fix(pg)
        assert one(row)["target"] == {"kind": "picture", "change": KEY, "title": "01 주문 목록", "pic": "mockpicture01", "i": 0, "n": 1} and len(row["review"]["moments"]) == 1, row["review"]
        bare(one(row))
        fr.evaluate("() => window.__cb.pics.close()")
        ok("크게 띄운 그림: 넘긴 장면은 다음 묶음에 다시 들어가지 않음")

        # 그리지 않고 끝내면
        k = len(list((s["tmp"] / "voice" / "review").rglob("frame.jpg")))
        lines = pg.locator(".line.review").count()
        start(pg, "panel")
        pg.keyboard.press("Escape")
        expect(pg.locator("#mkTools")).to_be_hidden()
        pg.wait_for_timeout(500)
        assert len(list((s["tmp"] / "voice" / "review").rglob("frame.jpg"))) == k and pg.locator(".line.review").count() == lines
        ok("그리지 않고 끝내면 아무것도 남지 않음")

        # 저널의 물음 글은 번호가 있는 카드로, 확인 창이 떠 있으면 가릴 곳을 알 수 없는 화면으로 알린다
        got = fr.evaluate("""() => {
          const li = document.createElement('li'), box = document.createElement('div'), things = () => window.__cbEmbed.things()
          li.setAttribute('data-journal', 'a:A-9001-04'); li.innerHTML = '<button class="jr-go">어디에도 안 걸린 물음</button><p>답을 기다려요.</p>'
          li.style.cssText = 'position:fixed;left:20px;top:20px;width:200px;height:80px;z-index:999;background:#fff'
          box.setAttribute('aria-modal', 'true'); box.textContent = '확인'; box.style.cssText = 'position:fixed;left:300px;top:300px;z-index:999'
          document.body.append(li)
          const card = things().items.find((x) => x.k === 'card' && x.id === 'A-9001-04')
          document.body.append(box)
          const cut = things().cut
          li.remove(); box.remove()
          return [card && card.n, cut]
        }""")
        assert got == ["어디에도 안 걸린 물음", True], got

        # 비공개 저장소의 카드
        fr.evaluate("() => window.__cb.close && window.__cb.close()")
        fr.evaluate("() => { const x = document.querySelector('#drawerClose, #drawer [data-close]'); x && x.click() }")
        pg.wait_for_timeout(500)
        where(pg, "panel", '.kc[data-key="book/glossary"]')
        pg.wait_for_timeout(300)
        start(pg, "panel")
        ring(pg, where(pg, "panel", '.kc[data-key="book/glossary"]'))
        t = say(pg, "여기 어때?")
        assert "비공개 카드" in t and "용어집" not in t, t
        shot(pg, "07-private.png")
        expect(pg.locator(".line.review").last).to_contain_text("비공개 카드는 가림")
        text, row = fix(pg)
        assert "용어집" not in text and one(row)["change"] == "book/glossary", (text, one(row))
        ok("비공개 저장소의 카드는 엔진에 이름도 그림도 가지 않고, 넘긴 줄에는 어느 change 인지 남음")

        # 영상 장면
        say(pg, "데모 영상 보여 줘")
        pg.wait_for_function("() => window.__review.yt.ready && window.__review.yt.time() > 1", timeout=20000)
        pg.click("#rvPen")
        pg.click("#rvTool-circle")
        b = pg.locator("#videoFrame").bounding_box()
        pg.mouse.move(b["x"] + b["width"] * .1, b["y"] + b["height"] * .5)
        pg.mouse.down()
        pg.mouse.move(b["x"] + b["width"] * .3, b["y"] + b["height"] * .65, steps=8)
        pg.mouse.up()
        pg.wait_for_timeout(900)
        t = say(pg, "여기 어때?")
        assert "보고 있어요" in t, t
        shot(pg, "08-video.png")
        text, row = fix(pg)
        m = one(row)
        assert m["kind"] == "video" and m["link"].startswith("https://youtu.be/") and m["composite"], m
        ok("영상 장면: 같은 길로 보고 넘김")
        pg.context.close()

        # 음성 입력
        pg = enter(s["url"], mode="dictation", connect=False)
        where(pg, "panel", '.kc[data-key="notes/tag-colors"]')
        pg.wait_for_timeout(300)
        start(pg, "panel")
        ring(pg, where(pg, "panel", '.kc[data-key="notes/tag-colors"]'))
        pg.fill("#typeInput", "이 카드 제목을 더 짧게")
        pg.click("#typeSend")
        expect(pg.locator("#mkTools")).to_be_hidden(timeout=10000)
        row = rows()[-1]
        assert row["raw"] and row["context"] == "notes/tag-colors" and one(row)["heard"] == "이 카드 제목을 더 짧게" and row["text"].startswith("[맥락 notes/tag-colors]"), row
        ok("음성 입력: 판서와 녹화가 원문과 함께 넘어가고 화면의 판서가 걷힘")

        # 음성 엔진 없이 보드 카드에서 바로 연 영상
        th = pg.frame(name="panel").locator("a[data-kc-video]").first
        vid, key = th.get_attribute("data-kc-video"), th.evaluate("(e) => (e.closest('[data-key]') || e.closest('.kb-li').querySelector('.kc[data-key]')).dataset.key")
        th.scroll_into_view_if_needed()
        th.click()
        pg.wait_for_function("() => window.__review.yt.ready && window.__review.yt.time() > 1", timeout=20000)
        expect(pg.locator("#rvPen")).to_be_visible()
        pg.click("#rvPen")
        pg.click("#rvTool-circle")
        b = pg.locator("#videoFrame").bounding_box()
        pg.mouse.move(b["x"] + b["width"] * .1, b["y"] + b["height"] * .5)
        pg.mouse.down()
        pg.mouse.move(b["x"] + b["width"] * .3, b["y"] + b["height"] * .65, steps=8)
        pg.mouse.up()
        pg.wait_for_timeout(900)
        shot(pg, "08b-card-video.png")
        pg.fill("#typeInput", "이 글자를 더 크게")
        pg.click("#typeSend")
        pg.wait_for_timeout(1500)
        row = rows()[-1]
        m = row["review"]["moments"][-1]
        assert row["raw"] and m["kind"] == "video" and m["change"] == key and m["link"].startswith(f"https://youtu.be/{vid}?t=") and m["ink"] and m["composite"], row
        ok("카드에서 연 영상: 엔진을 거치지 않아도 판서해 글과 함께 넘어감")
        pg.context.close()

        # 영상에 표시한 뒤 앞단이 다시 뜸 — 멈춘 장면과 획이 화면에 남아 있어 새 묶음에 다시 올려 함께 넘긴다. 못 하면 글을 보내지 않는다
        pg = enter(s["url"], mode="dictation", connect=False)

        def card_video(before=lambda: None):
            th = pg.frame(name="panel").locator("a[data-kc-video]").first
            th.scroll_into_view_if_needed()
            th.click()
            pg.wait_for_function("() => window.__review.yt.ready && window.__review.rid && window.__review.yt.time() > 1", timeout=20000)
            before()
            draw_video()

        def draw_video():
            if not pg.evaluate("() => window.__review.drawing"):
                pg.click("#rvPen")
            pg.click("#rvTool-circle")
            b = pg.locator("#videoFrame").bounding_box()
            pg.mouse.move(b["x"] + b["width"] * .1, b["y"] + b["height"] * .5)
            pg.mouse.down()
            pg.mouse.move(b["x"] + b["width"] * .3, b["y"] + b["height"] * .65, steps=8)
            pg.mouse.up()
            pg.wait_for_timeout(900)

        card_video()
        s["restart"]()
        k = len(rows())
        pg.fill("#typeInput", "이 칸을 넓혀 줘")
        pg.click("#typeSend")
        pg.wait_for_function("() => !document.querySelector('#typeInput').value", timeout=10000)
        pg.wait_for_timeout(500)
        m = rows()[-1]["review"]["moments"][-1]
        pg.wait_for_timeout(1500)
        assert len(rows()) == k + 1 and m["kind"] == "video" and m["ink"] and Path(m["composite"]).exists(), rows()[-1]
        pg.click("#videoClose")
        card_video()
        s["restart"]()
        pg.route("**/api/review/video", lambda r: r.fulfill(status=404, content_type="application/json", body="{}"))
        pg.fill("#typeInput", "이 칸을 좁혀 줘")
        pg.click("#typeSend")
        expect(pg.locator(".line.sys", has_text="표시가 AI CTO에 전해지지 않았어요")).to_have_count(1, timeout=10000)
        assert len(rows()) == k + 1 and pg.input_value("#typeInput") == "이 칸을 좁혀 줘", rows()[-1]
        pg.unroute("**/api/review/video")
        pg.click("#videoClose")
        # 영상을 연 뒤 판서를 켜기 전에 다시 뜸 — 장면을 새 묶음에 열어 이어 간다
        pg.fill("#typeInput", "")
        card_video(s["restart"])
        pg.fill("#typeInput", "여기를 비워 줘")
        pg.click("#typeSend")
        pg.wait_for_function("() => !document.querySelector('#typeInput').value", timeout=10000)
        pg.wait_for_timeout(1500)
        k += 1
        m = rows()[-1]["review"]["moments"][-1]
        assert len(rows()) == k + 1 and m["kind"] == "video" and m["ink"] and Path(m["composite"]).exists(), rows()[-1]
        pg.click("#videoClose")
        # 넘긴 장면에 더 그리고 또 보냄 — 새 장면으로 실린다
        card_video()
        for text in ("이 단추를 키워 줘", "이 단추 색도 바꿔 줘"):
            pg.fill("#typeInput", text)
            pg.click("#typeSend")
            pg.wait_for_function("() => !document.querySelector('#typeInput').value", timeout=10000)
            pg.wait_for_timeout(800)
            k += 1
            ms = rows()[-1]["review"]["moments"]
            assert len(rows()) == k + 1 and ms[-1]["kind"] == "video" and ms[-1]["ink"], rows()[-1]
            draw_video()
        assert ms[-1]["ink"] == 2, ms
        # 보낸 뒤 모두 지워도 넘긴 그림은 그대로
        pg.fill("#typeInput", "여기까지예요")
        pg.click("#typeSend")
        pg.wait_for_function("() => !document.querySelector('#typeInput').value", timeout=10000)
        pg.wait_for_timeout(1500)
        k += 1
        comp = Path(rows()[-1]["review"]["moments"][-1]["composite"])
        was, n = comp.read_bytes(), pg.evaluate("() => window.__review.stats.moments")
        pg.click("#rvClear")
        pg.wait_for_timeout(1500)
        assert comp.read_bytes() == was and pg.evaluate("() => window.__review.stats.moments") == n
        pg.click("#rvPen")
        expect(pg.locator("#rvPen")).to_have_text("판서")
        pg.click("#videoClose")
        # 장면을 열지 못한 채 「판서 끝」 — 한 번은 획을 남기고 알린다
        pg.route("**/api/review/moment", lambda r: r.abort())
        card_video()
        pg.click("#rvPen")
        expect(pg.locator(".line.sys", has_text="그대로 두었어요. 잠시 뒤 다시 끝내")).to_have_count(1, timeout=10000)
        expect(pg.locator("#rvPen")).to_have_text("판서 끝")
        pg.unroute("**/api/review/moment")
        pg.fill("#typeInput", "여기도 고쳐 줘")
        pg.click("#typeSend")
        pg.wait_for_function("() => !document.querySelector('#typeInput').value", timeout=10000)
        pg.wait_for_timeout(800)
        k += 1
        assert len(rows()) == k + 1 and rows()[-1]["review"]["moments"][-1]["ink"], rows()[-1]
        pg.click("#videoClose")
        # 이어 그린 획만 올리지 못함 — 앞 획만 넘기지 않고 알린다
        warn = pg.locator(".line.sys", has_text="쓴 글은 보내지 않고")
        card_video()
        pg.route("**/api/review/ink", lambda r: r.abort())
        draw_video()
        pg.fill("#typeInput", "두 곳 다 고쳐 줘")
        n = warn.count()
        pg.click("#typeSend")
        expect(warn).to_have_count(n + 1, timeout=10000)
        assert len(rows()) == k + 1 and pg.input_value("#typeInput") == "두 곳 다 고쳐 줘", rows()[-1]
        pg.unroute("**/api/review/ink")
        pg.click("#typeSend")
        pg.wait_for_function("() => !document.querySelector('#typeInput').value", timeout=10000)
        pg.wait_for_timeout(800)
        k += 1
        assert len(rows()) == k + 1 and rows()[-1]["review"]["moments"][-1]["ink"] == 2, rows()[-1]
        pg.click("#videoClose")
        # 장면 열기만 실패함(잠깐 끊김) — 보내기 전에 다시 연다. 그래도 안 되면 보내지 않는다
        def cut():
            pg.route("**/api/review/moment", lambda r: r.abort())
        card_video(cut)
        n = warn.count()
        pg.fill("#typeInput", "이 칸을 좁혀 줘")
        pg.click("#typeSend")
        expect(warn).to_have_count(n + 1, timeout=10000)
        assert len(rows()) == k + 1 and pg.input_value("#typeInput") == "이 칸을 좁혀 줘", rows()[-1]
        pg.unroute("**/api/review/moment")
        pg.click("#typeSend")
        pg.wait_for_function("() => !document.querySelector('#typeInput').value", timeout=10000)
        pg.wait_for_timeout(1500)
        k += 1
        m = rows()[-1]["review"]["moments"][-1]
        assert len(rows()) == k + 1 and m["kind"] == "video" and m["ink"], rows()[-1]
        pg.click("#videoClose")
        pg.fill("#typeInput", "이 칸을 좁혀 줘")
        card_video()
        pg.click("#rvPen")  # 판서 끝
        pg.wait_for_timeout(500)
        pg.click("#videoClose")
        s["restart"]()
        pg.click("#typeSend")
        expect(pg.locator(".line.sys", has_text="AI CTO가 다시 켜지면서 판서가 사라졌어요")).to_have_count(1, timeout=10000)
        assert len(rows()) == k + 1 and pg.input_value("#typeInput") == "이 칸을 좁혀 줘", rows()[-1]
        ok("영상에 표시한 뒤 앞단이 다시 떠도 표시를 다시 올려 함께 넘기고, 못 하면 알리고 글을 보내지 않음")
        pg.context.close()

        # 이어 그린 획만 올리지 못함 — 앞 획만 넘기지 않고, 「판서 끝」도 한 번은 지우지 않고 알린다
        pg = enter(s["url"], mode="dictation", connect=False)
        card = where(pg, "panel", '.kc[data-key="notes/tag-colors"]')
        pg.wait_for_timeout(300)
        start(pg, "panel")
        ring(pg, card)
        pg.wait_for_timeout(900)
        pg.route("**/api/review/ink", lambda r: r.abort())
        ring(pg, card, pad=2)
        pg.fill("#typeInput", "두 곳 다 봐 줘")
        n = len(rows())
        pg.click("#typeSend")
        expect(pg.locator(".line.sys", has_text="쓴 글은 보내지 않고")).to_have_count(1, timeout=10000)
        assert len(rows()) == n and pg.input_value("#typeInput") == "두 곳 다 봐 줘"
        pg.click("#panelMark")
        expect(pg.locator(".line.sys", has_text="그대로 두었어요. 잠시 뒤 다시 끝내")).to_have_count(1, timeout=10000)
        assert len(cur(pg)["strokes"]) == 2
        pg.unroute("**/api/review/ink")
        pg.click("#typeSend")
        expect(pg.locator("#mkTools")).to_be_hidden(timeout=10000)
        assert len(rows()) == n + 1 and one(rows()[-1])["ink"] == 2, rows()[-1]
        # 모두 지우고 곧바로 보냄 — 지운 표시가 넘어가지 않는다
        start(pg, "panel")
        ring(pg, card)
        pg.wait_for_timeout(900)
        pg.fill("#typeInput", "표시는 지웠어")
        pg.evaluate("() => { document.querySelector('#mkClear').click(); document.querySelector('#typeSend').click(); }")
        pg.wait_for_function("() => !document.querySelector('#typeInput').value", timeout=10000)
        pg.wait_for_timeout(500)
        assert len(rows()) == n + 2 and not any(m["ink"] for m in (rows()[-1].get("review") or {}).get("moments", [])), rows()[-1]
        ok("이어 그린 획만 올리지 못해도 앞 획만 넘기지 않고, 알린 뒤 다시 보내면 모두 넘어감")
        pg.context.close()

        # 판서하는 사이에 앞단이 다시 뜸 — 말없이 버리지 않고 알린다
        pg = enter(s["url"], mode="dictation", connect=False)
        where(pg, "panel", '.kc[data-key="notes/tag-colors"]')
        pg.wait_for_timeout(300)
        start(pg, "panel")
        s["restart"]()
        ring(pg, where(pg, "panel", '.kc[data-key="notes/tag-colors"]'))
        expect(pg.locator(".line.sys", has_text="판서가 중간에 끊기고")).to_have_count(1, timeout=10000)
        expect(pg.locator("#mkTools")).to_be_hidden()
        start(pg, "panel")
        ring(pg, where(pg, "panel", '.kc[data-key="notes/tag-colors"]'))
        pg.fill("#typeInput", "다시 표시한 곳이야")
        pg.click("#typeSend")
        expect(pg.locator("#mkTools")).to_be_hidden(timeout=10000)
        assert one(rows()[-1])["heard"] == "다시 표시한 곳이야", rows()[-1]
        # 다시 뜬 뒤 더 그리지 않고 보내면 — 표시가 빠진 채 글만 가지 않는다
        start(pg, "panel")
        ring(pg, where(pg, "panel", '.kc[data-key="notes/tag-colors"]'))
        pg.wait_for_timeout(800)
        s["restart"]()
        k = len(rows())
        pg.fill("#typeInput", "여기 글자를 키워 줘")
        pg.click("#typeSend")
        expect(pg.locator(".line.sys", has_text="입력란에 그대로 두었어요")).to_have_count(1, timeout=10000)
        expect(pg.locator("#mkTools")).to_be_hidden()
        assert len(rows()) == k and pg.input_value("#typeInput") == "여기 글자를 키워 줘", rows()[-1]
        start(pg, "panel")
        ring(pg, where(pg, "panel", '.kc[data-key="notes/tag-colors"]'))
        pg.click("#typeSend")
        expect(pg.locator("#mkTools")).to_be_hidden(timeout=10000)
        assert len(rows()) == k + 1 and one(rows()[-1])["heard"] == "여기 글자를 키워 줘", rows()[-1]
        ok("앞단이 다시 뜨면 표시가 지워졌다고 알리고, 글은 남겨 두었다가 다시 표시하면 함께 넘어감")
        # 「판서 끝」을 누르고 넘기기 전에 앞단이 다시 뜸(EC-031) — 처음에는 알리고 멈추고, 한 번 더 보내면 글만 간다
        start(pg, "panel")
        ring(pg, where(pg, "panel", '.kc[data-key="notes/tag-colors"]'))
        pg.wait_for_timeout(800)
        pg.click("#panelMark")
        expect(pg.locator("#mkTools")).to_be_hidden()
        pg.wait_for_timeout(500)
        s["restart"]()
        k = len(rows())
        pg.fill("#typeInput", "이 줄을 지워 줘")
        pg.click("#typeSend")
        expect(pg.locator(".line.sys", has_text="AI CTO가 다시 켜지면서 판서가 사라졌어요")).to_have_count(1, timeout=10000)
        assert len(rows()) == k and pg.input_value("#typeInput") == "이 줄을 지워 줘", rows()[-1]
        pg.click("#typeSend")
        pg.wait_for_function("() => !document.querySelector('#typeInput').value", timeout=10000)
        pg.wait_for_timeout(500)
        assert len(rows()) == k + 1 and "review" not in rows()[-1], rows()[-1]
        ok("판서를 끝낸 뒤 앞단이 다시 떠도 표시가 빠진 것을 알리고, 한 번 더 보내면 글만 감")
        pg.context.close()

        # 판서하는 사이에 대화 연결만 끊김 — 그린 것이 있던 장면(409)도 알린다
        pg = enter(s["url"])
        where(pg, "panel", '.kc[data-key="notes/tag-colors"]')
        pg.wait_for_timeout(300)
        start(pg, "panel")
        ring(pg, where(pg, "panel", '.kc[data-key="notes/tag-colors"]'))
        pg.wait_for_function("() => window.__marks.log.some((x) => x.startsWith('ink '))", timeout=10000)
        pg.click("#talk")
        expect(pg.locator(".line.sys", has_text="판서가 중간에 끊기고")).to_have_count(0)
        pg.wait_for_timeout(1500)
        ring(pg, where(pg, "panel", '.kc[data-key="notes/tag-colors"]'))
        expect(pg.locator(".line.sys", has_text="판서가 중간에 끊기고")).to_have_count(1, timeout=10000)
        expect(pg.locator("#mkTools")).to_be_hidden()
        ok("대화 연결만 끊겨도 판서를 걷고 알림")
        pg.context.close()

        # 밖에서 접속
        pg = enter(s["remote"])
        where(pg, "panel", '.kc[data-key="notes/tag-colors"]')
        pg.wait_for_timeout(300)
        start(pg, "panel")
        ring(pg, where(pg, "panel", '.kc[data-key="notes/tag-colors"]'))
        t = say(pg, "여기 어때?")
        assert "못 봤어요" in t, t
        expect(pg.locator(".line.review").last).to_contain_text("밖에서 접속")
        ok("밖에서 접속하면 그림을 보내지 않고 무엇을 표시했는지만 알림")
        pg.context.close()

        # 휴대폰
        for scheme in ("light", "dark"):
            pg = enter(s["url"], 390, 844, scheme)
            pg.evaluate("([v, f]) => window.__board.openBoard('board:' + JSON.stringify({ filter: f, view: v }), '')", ["detail", {"key": KEY}])
            pg.wait_for_function("() => { const f = window.frames.stage; return f && f.__cb && f.__cb.state.readOk && f.__cb.state.open }", timeout=30000)
            pg.wait_for_timeout(900)
            x, y, w, h = start(pg, "stage")
            draw(pg, "circle", (x + 20, y + 70), (x + w - 60, y + 130), touch=True)
            t = say(pg, "여기 어때?")
            assert "보고 있어요" in t, t
            shot(pg, f"09-phone-{scheme}.png")
            text, row = fix(pg)
            assert one(row)["change"] == KEY and one(row)["on"], row["review"]
            pg.context.close()
        ok("휴대폰 390 밝음 · 어두움: 손가락으로 그리고 넘김")
        # 첨부와 함께 보냄(이 맥 전용 모드에서만) — 앞단이 다시 떴으면 글과 첨부를 남겨 두고, 다시 표시하면 함께 넘어감
        with launch(SCRIPT, remote=False, extra_env={"VOICE_LOCAL_ONLY": "1", "VOICE_HOST": "127.0.0.1", "VOICE_DEFAULT_MODE": "dictation"}) as s2:
            box2 = s2["state"] / "voice-inbox.jsonl"
            rows2 = lambda: [json.loads(x) for x in box2.read_text().splitlines()] if box2.exists() else []  # noqa: E731
            card = '.kc[data-key="notes/tag-colors"]'
            pg = enter(s2["url"], mode="dictation", connect=False)
            where(pg, "panel", card)
            pg.wait_for_timeout(300)
            start(pg, "panel")
            ring(pg, where(pg, "panel", card))
            pg.wait_for_timeout(800)
            s2["restart"]()
            pg.locator("#mediaFiles").set_input_files(str(next(pics.glob("*.png"))))
            pg.fill("#typeInput", "이 색으로 바꿔 줘")
            pg.click("#typeSend")
            expect(pg.locator(".line.sys", has_text="입력란에 그대로 두었어요")).to_have_count(1, timeout=10000)
            assert not rows2() and pg.input_value("#typeInput") == "이 색으로 바꿔 줘" and pg.locator("#mediaList img").count() == 1, rows2()
            start(pg, "panel")
            ring(pg, where(pg, "panel", card))
            pg.click("#typeSend")
            expect(pg.locator("#mkTools")).to_be_hidden(timeout=10000)
            row = rows2()[-1]
            assert len(rows2()) == 1 and len(row["attachments"]) == 1 and one(row)["on"], row
            ok("첨부와 함께 보내도 판서가 같이 넘어가고, 표시가 사라졌으면 글과 첨부를 남겨 둠")
            pg.context.close()
        br.close()
        assert not errors, errors
        clips = sorted((s["tmp"] / "voice" / "review").rglob("clip.mp4"))
        for i, c in enumerate(clips[:3]):
            subprocess.run(["cp", str(c), str(out / f"clip-{i + 1}.mp4")], check=True)
        for i, c in enumerate(sorted((s["tmp"] / "voice" / "review").rglob("composite.png"))):
            subprocess.run(["cp", str(c), str(out / f"composite-{i + 1}.png")], check=True)
    (out / "result.json").write_text(json.dumps({"checks": checks}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(checks)}개 확인")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
