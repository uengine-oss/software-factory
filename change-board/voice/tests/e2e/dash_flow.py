"""AI CTO 의 보드 = 대시보드 — 화면 시험(약속 v1.33). fake 엔진 · 대시보드 예시 자료 · 임시 장부(진짜 장부 · 진짜 앞단은 건드리지 않음).

  voice/.venv/bin/python tests/e2e/dash_flow.py [<출력 폴더>]
  출력 폴더 기본: openspec/changes/voice-front-dashboard-parity/e2e (사진 · result.json)

1) 견줌: 같은 스냅숏을 대시보드 미리 보기판(dashboard/tools/build.mjs --preview)과 AI CTO 의 무대에 넣고, 칸반 · 목록 · 통계 · 승인 요청 · 요청의 글이 같은지.
2) PC 1280: 말로 물은 답(가치 · 답할 것 · 기다림 · 지금 하는 일) · 숫자가 화면과 같음 · 안을 골라 「고른 대로 보내기」 → 로컬 사건 한 줄 → 진짜 답 처리기 → 화면에 답함
   · 되돌리기 어려운 물음은 확인 창을 거침(취소 = 안 씀) · 짚기 · 카드 → 대화 맥락 · Accept 확인 · 밝기.
3) 외부 접속: 답 · Accept · 버림 단추가 잠기고 까닭이 보임 · 서버도 403 · 작업 트리 경로가 자료에 없음.
4) 휴대폰 390(낮 · 밤): 보드 탭 · 물음 답 · 옆으로 안 넘침.
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dash_server import VOICE, launch  # noqa: E402
from fixtures.dash_fixture import collect  # noqa: E402

REPO = VOICE.parent
OUT = REPO / "openspec" / "changes" / "voice-front-dashboard-parity" / "e2e"
SECTIONS = {"kanban": "#boardView", "list": "#listView", "values": "#statsView", "asks": "#asksView", "requests": "#reqView"}
SYNC, LINK = "notes/offline-sync", "notes/share-link-expiry"
SHOW = "([v, f]) => window.__board.openBoard('board:' + JSON.stringify({ filter: f || {}, view: v }), '')"


def texts(frame, sel):
    """화면에 보이는 글을 줄로. 단추 글은 뺀다(보내기 쪽은 출처마다 다름 — 단추는 따로 시험)."""
    return frame.evaluate("""(s) => { const c = document.querySelector(s).cloneNode(true)
      c.querySelectorAll('[data-pick$=":0"]').forEach((n) => (n.closest('label') || n).remove()) // 「글로 답할게요」 — 보낼 수 있는 출처에만
      c.querySelectorAll('button.btn, .kc-rv, .act-note, [data-why], script').forEach((n) => n.remove())
      return c.textContent.replace(/\\s+/g, ' ').trim() }""", sel)


def main(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    res = {"shots": [], "checks": []}
    ok = lambda s: (res["checks"].append(s), print("ok ·", s, flush=True))  # noqa: E731

    def shot(pg, name):
        pg.wait_for_timeout(350)
        pg.screenshot(path=str(out / name))
        res["shots"].append(name)

    with launch() as s, sync_playwright() as p:
        state = s["state"]
        lines = lambda: [json.loads(x) for x in (state / "local-events.jsonl").read_text().splitlines()] if (state / "local-events.jsonl").exists() else []  # noqa: E731
        br = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])

        def enter(ctx, url):
            pg = ctx.new_page()
            pg.errors = []
            pg.on("pageerror", lambda e: pg.errors.append(str(e)))
            pg.goto(url)
            pg.wait_for_function("() => { const f = window.frames.panel; return f && f.__cb && f.__cb.state.readOk }", timeout=20000)
            return pg

        def show(pg, view, filt=None):
            pg.evaluate(SHOW, [view, filt])
            pg.wait_for_function("() => { const f = window.frames.stage; return f && f.__cb && f.__cb.state.readOk }", timeout=20000)
            pg.wait_for_timeout(300)
            return pg.frame(name="stage")

        # 1) 견줌 — 같은 스냅숏 · 같은 시각
        now = s["snapshot"]["generatedAt"]
        pv = Path(tempfile.mkdtemp(prefix="dash-pv-")) / "preview"
        subprocess.run(["node", str(REPO / "dashboard/tools/build.mjs"), str(pv), "--preview", str(state / "snapshot.json")], check=True, capture_output=True)
        ctx = br.new_context(viewport={"width": 1280, "height": 860}, permissions=["microphone"])
        ctx.clock.set_fixed_time(now)
        dash = ctx.new_page()
        dash.goto((pv / "index.html").as_uri())
        dash.locator(".kc").first.wait_for()
        ours = enter(ctx, s["url"])
        for view, sel in SECTIONS.items():
            fr = show(ours, view)
            dash.evaluate("""([v]) => { const S = window.__cb.state; const sp = v === 'asks' ? 'asks' : v === 'requests' ? 'requests' : 'changes'
              const t = document.querySelector('#spaces [data-space="' + sp + '"]'); if (t) t.click()
              const b = { kanban: 'board', list: 'list', values: 'stats' }[v]; if (b) document.querySelector('#viewSeg [data-view="' + b + '"]').click() }""", [view])
            dash.wait_for_timeout(300)
            a, b = texts(dash, sel), texts(fr, sel)
            if a != b:
                i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
                raise AssertionError(f"{view} 이 대시보드와 다름: 대시보드 …{a[max(0, i - 60):i + 80]}… / AI CTO …{b[max(0, i - 60):i + 80]}…")
            assert len(a) > 200, (view, len(a))
            res.setdefault("compared_chars", {})[view] = len(a)
        n = [f.evaluate("() => [document.querySelectorAll('.kc').length, document.querySelectorAll('.va-pill').length, document.querySelectorAll('#boardView img').length]")
             for f in (dash, ours.frame(name="stage"))]
        assert n[0] == n[1] and all(n[0]), n
        ok(f"같은 스냅숏이면 칸반 · 목록 · 통계(가치 창출 포함) · 승인 요청 · 요청의 글이 대시보드와 똑같음(카드 {n[0][0]} · 가치 점수 {n[0][1]} · 카드 그림 {n[0][2]})")
        assert not ours.errors, ours.errors
        ctx.close()

        # 2) PC 1280
        ctx = br.new_context(viewport={"width": 1280, "height": 800}, color_scheme="light", permissions=["microphone"])
        pg = enter(ctx, s["url"])
        shot(pg, "p01-pc-1280-panel.png")
        pg.click("#talk")
        expect(pg.locator(".line.sys", has_text="연결됨")).to_be_visible(timeout=15000)

        def say(text):
            n0 = pg.locator("#lines .line").count()
            pg.fill("#typeInput", text)
            pg.click("#typeSend")
            pg.wait_for_function("(n) => document.querySelectorAll('#lines .line').length > n + 1", arg=n0, timeout=15000)
            pg.wait_for_timeout(2500)
            return " ".join(pg.locator("#lines .line").all_inner_texts()[n0:])

        fr = show(pg, "values")
        week = fr.locator("#vaKpi .is-hero b, #vaKpi .is-hero .num").first.inner_text().strip()
        got = say("이번 주 가치 얼마나 만들었어?")
        assert f"이번 주에 만든 가치는 {week}점" in got, (week, got)
        got += say("내가 답할 것 있어?")
        assert "답을 기다리는 것 5건" in got and "추천안으로 진행하는 것이 1건" in got, got
        got = say("지금 무엇이 무엇을 기다려?")
        assert "멈춘 일은 2건" in got and "오프라인에서 쓰고 다시 연결되면 맞추기" in got, got
        got = say("오프라인 맞추기 작업 지금 어떻게 하고 있어?")
        assert "지금 하는 일:" in got and "8개 가운데 5개" in got, got
        ok(f"말로 물은 가치({week}점) · 답할 것 · 기다림 · 지금 하는 일의 답이 화면과 같은 자료에서 나옴")
        shot(pg, "p02-pc-1280-values-spoken.png")

        say("답할 물음 화면으로 띄워 줘")
        fr = pg.frame(name="stage")
        card = fr.locator('#asksList .q-card[data-ask="A-1205-11"]')
        expect(card).to_be_visible(timeout=8000)
        card.locator('[data-pick="2:2"]').check()
        expect(card.locator("[data-pick-send]")).to_have_text("고른 대로 보내기 · 추천과 다른 것 1")
        shot(pg, "p03-pc-1280-asks-pick.png")
        card.locator("[data-pick-send]").click()
        expect(card.locator("[data-ask-pending]")).to_be_visible(timeout=8000)
        got = lines()
        assert [(x["key"], x["kind"], x["text"], x["who"]) for x in got] == [("A-1205-11", "answer", "decision=choose\npicks=1,2,1", "owner@this-computer.local")], got
        hard = fr.locator('#asksList .q-card[data-ask="A-1205-12"]')
        hard.locator('[data-ask-act="recommend"]').click()
        expect(fr.locator(".cf-box [data-warn]")).to_contain_text("공유 링크 저장이 멈춰요")
        shot(pg, "p04-pc-1280-asks-hard-confirm.png")
        pg.keyboard.press("Escape")
        expect(fr.locator(".cf-box")).to_have_count(0)
        assert pg.evaluate("() => window.__board.isOpen !== false && !document.querySelector('#stage').hidden"), "Esc 가 확인 창만 닫음"
        assert len(lines()) == 1
        code = pg.evaluate("""async (k) => { const r = await fetch('api/board/action', { method: 'POST', headers: { 'X-Voice-Key': k, 'Content-Type': 'application/json' },
            body: JSON.stringify({ key: 'A-1205-12', kind: 'answer', text: 'decision=choose\\npicks=1' }) }); return [r.status, (await r.json()).code] }""", s["key"])
        assert code == [409, "confirm"] and len(lines()) == 1, code
        hard.locator('[data-ask-act="recommend"]').click()
        fr.locator('[data-confirm="ok"]').click()
        expect(hard.locator("[data-ask-pending]")).to_be_visible(timeout=8000)
        assert len(lines()) == 2
        ok("고른 대로 보내기 = 로컬 사건 한 줄 · 되돌리기 어려운 물음은 확인 창(Esc · 취소 = 안 씀)을 거쳐야 하고, 확인 없이 바로 보내면 서버가 409")
        done = collect(state)
        assert all(x and not x.startswith("거절") for x in done), done
        fr.locator("#refreshBtn").click()
        expect(fr.locator('#asksList .q-card[data-ask="A-1205-11"]')).to_have_count(0, timeout=9000)
        asks = json.loads((state / "asks.json").read_text())["items"]
        assert (asks["A-1205-11"]["answer"], asks["A-1205-11"]["picks"], asks["A-1205-11"]["answeredBy"]) == ("고름", [1, 2, 1], "PO · 이 컴퓨터"), asks["A-1205-11"]
        shot(pg, "p05-pc-1280-asks-answered.png")
        ok("수집기의 답 처리기가 받아 장부에 「고름」으로 남고, 화면에서 답 기다림이 빠짐")

        # 짚기 · 자세히 · 크게 보기 · 밝기
        fr = show(pg, "detail", {"key": SYNC})
        expect(fr.locator("#drawerTitle")).to_contain_text("오프라인에서 쓰고")
        r = pg.evaluate("() => window.__board.frame.mark(['field:진행 계획', 'field:가치', 'field:영상'])")
        assert "field:진행 계획" in r["found"] and fr.locator(".cb-mark").count() >= 1, r
        assert fr.locator('#drawer .d-tabs .tab[aria-selected="true"]').get_attribute("data-tab") == "mid", "먼저 말한 칸의 탭이 보인다"
        # 다른 탭이나 눌러 펴는 자리에 있는 칸을 말하면 그 탭을 열고 펴서 짚는다 · 이 사람이 기억해 둔 접힘은 바꾸지 않는다(card-detail-outputs-first)
        assert "field:가치" in r["found"] and fr.locator('.d-pop[data-part="value"]').is_visible(), r
        assert fr.evaluate("() => localStorage.getItem('change-board-folds')") is None
        shot(pg, "p06-pc-1280-detail-marked.png")
        # 사람이 보기를 바꾸면(거르기 · 찾기 · 카드 자세히 · 탭) 앞 설명의 점 · 자막 · 강조가 모두 사라지고, 읽기만 다시 하면 그대로다
        def explained():
            fr = show(pg, "kanban")
            pg.evaluate("""() => { const b = window.__board; b.setPlan({ id: 'p' + Math.random(), src: b.diagram.src, title: '칸반', steps: [{ say: '구현 중 칸이에요.', focus: ['col:구현 중'] }] }); return b.drawing }""")
            pg.evaluate("() => { const b = window.__board; b._applyStep(0, false, true) }")
            expect(fr.locator(".cb-mark")).to_have_count(1)
            assert pg.locator("#stage .stage-dot").count() == 1
            return fr
        left = lambda: (fr.locator(".cb-mark").count(), pg.locator("#stage .stage-dot").count(), pg.evaluate("() => !!window.__board.plan"))  # noqa: E731
        fr = explained()
        assert fr.evaluate("() => getComputedStyle(document.querySelector('.cb-mark')).animationName") == "cbPulse"
        fr.evaluate("() => window.__cb.refresh()")
        pg.wait_for_timeout(700)
        assert left() == (1, 1, True), left()
        for name, act in (("유형 거르기", lambda: fr.locator("#typeSel").select_option(index=1)), ("찾기", lambda: fr.locator("#query").fill("노트")),
                          ("카드 자세히", lambda: fr.locator(".kc[data-key]").first.click()), ("탭", lambda: fr.locator('#spaces button[data-space="asks"]').click())):
            fr = explained()
            act()
            pg.wait_for_timeout(150)
            assert left() == (0, 0, False), (name, left())
        ok("설명한 뒤 사람이 거르기 · 찾기 · 카드 자세히 · 탭으로 보기를 바꾸면 점 · 자막 · 강조가 사라짐(다시 읽기만 하면 그대로)")
        # 처리 현황: 말한 합계(요약)와 짚은 숫자가 같은 기간인지 — 이번 주 · 지난주 · 최근
        for filt in ({"scope": "this_week"}, {"scope": "last_week"}, {}, {"unit": "week"}):
            fr = show(pg, "throughput", filt)
            said = pg.evaluate("async ([k, u]) => (await (await fetch('api/board?view=throughput&' + u, { headers: { 'X-Voice-Key': k } })).json()).summary", [s["key"], "&".join(f"{k}={v}" for k, v in filt.items())])
            for kind in ("구현 끝", "검수"):
                r = pg.evaluate("(k) => window.__board.frame.mark(['kind:' + k])", kind)
                got = fr.locator(".cb-mark").all_inner_texts()
                assert r["found"] and len(got) == 1 and re.search(rf"{kind} (\d+)", said).group(1) == re.search(r"(\d+)\D*$", got[0]).group(1), (filt, kind, said, got)
        ok("처리 현황 — 말한 합계와 짚은 숫자가 이번 주 · 지난주 · 최근 14일 · 최근 8주에서 모두 같음")
        fr = show(pg, "kanban")
        r = pg.evaluate("() => window.__board.frame.mark(['card:%s', 'col:구현 중'])" % LINK)
        assert len(r["found"]) == 2 and not r["missing"], r
        pg.click("#theme")
        pg.wait_for_timeout(500)
        assert fr.evaluate("() => document.documentElement.dataset.theme") == "dark"
        shot(pg, "p07-pc-1280-kanban-dark-marked.png")
        pg.click("#stageBig")
        pg.wait_for_timeout(600)
        shot(pg, "p08-pc-1280-kanban-big.png")
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(400)
        pg.click("#theme")
        pg.click("#stageClose")
        ok("말하는 카드 · 칸 · 자세히의 칸을 짚음 · 밝기가 함께 바뀜 · 전체 화면")

        # 옆 보드: 카드 → 대화 맥락 → Accept 확인 → 로컬 사건
        pf = pg.frame(name="panel")
        kc = pf.locator('.kc[data-key="notes/add-trash-bin"]')
        kc.click()
        expect(pg.locator("#ctxChip")).to_contain_text("notes/add-trash-bin", timeout=8000)
        n0 = len(lines())
        pf.locator('#drawer [data-act="accept"]').click()
        expect(pf.locator(".cf-box")).to_be_visible()
        shot(pg, "p09-pc-1280-accept-confirm.png")
        pf.locator('[data-confirm="ok"]').click()
        pg.wait_for_timeout(1200)
        got = lines()[n0:]
        assert [(x["key"], x["kind"]) for x in got] == [("notes/add-trash-bin", "accept")] and got[0]["text"].startswith("head="), got
        for kind in ("video", "research"):
            b = pf.locator(f'#drawer [data-act="{kind}"]')
            if b.count() and b.first.is_visible():
                assert b.first.is_disabled() == (kind not in pf.evaluate("() => window.CB_SOURCE.kindWhy('%s') ? [] : ['%s']" % (kind, kind))), kind
        ok("옆 보드의 카드를 누르면 그 change 가 대화 맥락이 되고, Accept 는 확인 창 뒤에 로컬 사건으로(검수한 머리 포함)")
        assert not pg.errors, pg.errors
        ctx.close()

        # 3) 외부 접속
        ctx = br.new_context(viewport={"width": 1280, "height": 800})
        rp = enter(ctx, s["remote"])
        pf = rp.frame(name="panel")
        docs = []  # 자세히 문서 읽기 — 사람이 열면 「일」, 저절로 다시 읽으면 X-Voice-Auto(외부 접속이 저절로 닫히는 것을 미루지 않음)
        rp.on("request", lambda r: docs.append(r.headers.get("x-voice-auto")) if "api/dash/docs" in r.url else None)
        pf.locator('.kc[data-key="notes/add-trash-bin"], .kc[data-key="book/onboarding-guide"]').last.click()
        rp.wait_for_timeout(500)
        opened = list(docs)
        pf.evaluate("() => { setTimeout(() => window.CB_SOURCE.docs({ key: 'notes/add-trash-bin' }), 6000) }")
        rp.wait_for_timeout(6800)
        assert opened and set(opened) == {None} and docs[len(opened):] == ["1"], (opened, docs)
        btns = pf.evaluate("() => Object.fromEntries([...document.querySelectorAll('#drawer [data-act]')].map((b) => [b.dataset.act, [b.disabled, b.title]]))")
        for k in ("accept", "drop"):
            assert btns[k][0] and "외부 접속" in btns[k][1], btns
        assert not btns["feedback"][0] if "feedback" in btns else True, btns
        fr = show(rp, "asks")
        c13 = fr.locator('#asksList .q-card[data-ask="A-1205-13"]')
        assert c13.locator('[data-ask-act="comment"]').count() == 0 or c13.locator('[data-ask-act="comment"]').is_disabled()
        shot(rp, "p10-pc-1280-remote-asks.png")
        n0 = len(lines())
        post = """async ([k, b]) => { const r = await fetch('api/board/action', { method: 'POST', headers: { 'X-Voice-Key': k, 'Content-Type': 'application/json' }, body: JSON.stringify(b) }); return r.status }"""
        for b in ({"key": "A-1205-13", "kind": "answer", "text": "decision=comment\n맨 위에"}, {"key": "A-1205-03", "kind": "answer", "text": "decision=approve", "confirmed": True},
                  {"key": "notes/add-trash-bin", "kind": "accept"}, {"key": "notes/add-trash-bin", "kind": "drop", "text": "x"}):
            assert rp.evaluate(post, [s["key"], b]) == 403, b
        assert len(lines()) == n0
        raw = rp.evaluate("async (k) => (await fetch('api/dash/read', { headers: { 'X-Voice-Key': k } })).text()", s["key"])
        assert '"worktree":' not in raw and '"host"' not in raw
        assert rp.evaluate("async (k) => (await fetch('api/dash/atlas?repo=x&name=map', { headers: { 'X-Voice-Key': k } })).status", s["key"]) == 403
        ok("외부 접속: 답 · Accept · 버림 단추가 까닭과 함께 잠기고 서버도 403 · 작업 트리 경로와 컴퓨터 이름은 자료에 없음 · 아키텍처 자료 403 · 저절로 다시 읽는 문서는 일로 세지 않음")
        ctx.close()

        # 4) 휴대폰 390
        for scheme in ("light", "dark"):
            ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, color_scheme=scheme, permissions=["microphone"], has_touch=True, is_mobile=True)
            mp = enter(ctx, s["url"])
            if scheme == "dark":
                mp.evaluate("() => document.documentElement.setAttribute('data-theme', 'dark')")
            mp.locator(".bp-tab[data-tab='board']").click()
            pf = mp.frame(name="panel")
            expect(pf.locator(".kc").first).to_be_visible(timeout=10000)
            shot(mp, f"m1-390-{scheme}-board.png")
            pf.locator("#spTab-asks").click()
            c13 = pf.locator('#asksList .q-card[data-ask="A-1205-13"]')
            expect(c13).to_be_visible()
            c13.scroll_into_view_if_needed()
            shot(mp, f"m2-390-{scheme}-asks.png")
            for f in (mp, pf):
                w = f.evaluate("() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]")
                assert w[0] <= w[1] + 1, w
            fr = show(mp, "detail", {"key": SYNC})  # 카드 자세히 — 대시보드와 같은 탭이고 「결과」가 첫 화면에 보이며 넘치지 않음
            tabs = fr.evaluate("() => [...document.querySelectorAll('#drawer .d-tabs .tab')].map((n) => [n.dataset.tab, n.getAttribute('aria-selected')])")
            assert tabs[0] == ["result", "true"] and "mid" in [t[0] for t in tabs], tabs
            top = fr.evaluate("() => { const b = document.querySelector('#drawerBody').getBoundingClientRect(); return document.querySelector('#drawer .res-box').getBoundingClientRect().top - b.top }")
            assert 0 < top < 400, top
            w = fr.evaluate("() => { const b = document.querySelector('#drawerBody'); return [b.scrollWidth, b.clientWidth] }")
            assert w[0] <= w[1] + 1, w
            shot(mp, f"m4-390-{scheme}-detail.png")
            fr = show(mp, "values")
            expect(fr.locator("#vaCard")).to_be_visible()
            shot(mp, f"m3-390-{scheme}-values.png")
            assert not mp.errors, mp.errors
            ctx.close()
        ok("휴대폰 390(낮 · 밤): 보드 탭 · 승인 요청 · 가치 통계가 화면 안에 들어옴")
        br.close()
    (out / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"통과 {len(res['checks'])} · 사진 {len(res['shots'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else OUT))
