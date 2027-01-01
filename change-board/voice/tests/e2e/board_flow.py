"""말로 부르는 보드 — 화면 시험(V-1219-12 · 약속 v1.33). fake 엔진 앞단 + Playwright(Chromium · 가짜 마이크) · 임시 장부.

  voice/.venv/bin/python tests/e2e/board_flow.py [<출력 폴더>]
  (무거운 시험이라 .claude/tools/reclock.sh run voice-board -- … 로 감싸 돌린다)

보드의 그림이 대시보드와 같은지 · 물음 답 · 외부 접속은 dash_flow.py 가 본다. 여기서는 말 → 무대 · 짚기 · 맥락 · 접기 · 이어 받기:
PC 1280: 카드 고름 = 맥락(「이거 설계 보여 줘」) → 「해제」 → 「칸반 보여 줘」 → 「검수 대기만」 → 짚으며 설명(칸 · 카드) → 처리 현황 짚기 → 요청 목록
→ say --board --steps(없는 요소는 say 가 알림) → 보류 → 결과 → 보류 풀기 → 접기 · 접힌 채 무대 · 펼치기 → 새로 고침(보드 카드 · 맥락 · 「그림 다시 열기」). 휴대폰 390(낮 · 밤).
엔진은 대본(= 시험이 정한 모델의 판단)으로 도구를 부르는 대역이다. 떠 있는 7860 · 7861 과 다른 빈 포트 · 진짜 장부는 건드리지 않음.
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from datetime import date, datetime
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

VOICE = Path(__file__).resolve().parents[2]
REPO = VOICE.parent
sys.path[:0] = [str(VOICE), str(VOICE / "tests"), str(VOICE / "tests" / "e2e")]
from dash_server import free_port  # noqa: E402
from fixtures.board_fixture import augment, write_repos_with_docs  # noqa: E402
from voicefront.fake import DEFAULT_SCRIPT  # noqa: E402

FIXTURE = VOICE / "tests" / "fixtures" / "state"
OUT = REPO / "openspec" / "changes" / "voice-front-dashboard-parity" / "e2e" / "board"
KEY = "e2e-key-" + os.urandom(4).hex()
TODAY = date.today().isoformat()
CARD = "shop/form-autosave"


def script(today: str) -> dict:
    """대본 — 사람 말(글) → 엔진이 고를 도구(시험이 정한 모델의 판단). 뜻을 읽는 규칙이 아니다."""
    return {
        **DEFAULT_SCRIPT,
        "칸반 보여 줘": {"call": "show_board", "args": {"view": "kanban"}},
        "검수 대기만 보여 줘": {"call": "show_board", "args": {"view": "kanban", "filter": {"stage": ["검수 대기"]}}},
        "검수 대기 짚으면서 설명해 줘": {"call": "explain_diagram", "args": {"diagram": 0, "title": "검수 대기 짚어 보기", "steps": [
            {"say": "검수 대기 칸에 세 장이 Accept 를 기다려요.", "focus": ["col:검수 대기"]},
            {"say": "입력 자동 저장 고침은 시험을 다 통과했고 데모 영상도 있어요.", "focus": ["card:shop/form-autosave"]},
            {"say": "통계 주별 막대는 피드백을 받아 한 번 다시 고쳤어요.", "focus": ["card:board/stats-weekly-chart"]},
        ]}},
        "이번 주 처리 현황 보여 줘": {"call": "show_board", "args": {"view": "throughput", "filter": {"scope": "this_week"}}},
        "처리 현황 짚어 줘": {"call": "explain_diagram", "args": {"diagram": 0, "title": "이번 주 처리 현황", "steps": [
            {"say": "파란 막대가 구현을 끝낸 수, 주황 막대가 검수까지 끝낸 수예요.", "focus": ["kind:구현 끝", "kind:검수"]},
            {"say": "오늘은 이만큼 처리했어요.", "focus": [f"bar:{today}"]},
        ]}},
        "요청 목록 보여 줘": {"call": "show_board", "args": {"view": "requests"}},
        # 대화 맥락 — 칸반에서 고른 change 로 key 없는 도구가 한정됨(앞단이 빈 key 를 채움)
        "이거 설계 보여 줘": {"call": "change_doc", "args": {"doc": "design"}},
    }


SAY_STEPS = [
    {"say": "병합 실패 칸에 두 장이 걸려 있어요.", "focus": ["col:병합 실패"]},
    {"say": "칸반 끌기 고침은 main 과 충돌이 났어요.", "focus": ["card:web/kanban-drag-fix"]},
    {"say": "일정 동기화는 CI 가 실패했어요.", "focus": ["card:notes/calendar-sync"]},
]


def panel_ready(pg):
    """옆 보드(끼운 대시보드 화면)가 자료를 읽을 때까지 → 그 화면."""
    pg.wait_for_function("() => { const f = window.frames.panel; return f && f.__cb && f.__cb.state.readOk }", timeout=20000)
    return pg.frame(name="panel")


def stage_board(pg, title="", timeout=15000):
    """무대에 보드가 다 뜰 때까지 → 끼운 화면. title = 무대 제목에 든 말."""
    if title:
        expect(pg.locator("#stageTitle")).to_contain_text(title, timeout=timeout)
    pg.wait_for_function("() => { const s = window.__stage; return s && s.stats().board && window.frames.stage.__cb.state.readOk }", timeout=timeout)
    pg.wait_for_timeout(300)
    return pg.frame(name="stage")


def main(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="voice-board-"))
    state = tmp / "state"
    shutil.copytree(FIXTURE, state)
    augment(state, today=TODAY)
    repos = write_repos_with_docs(tmp / "repos.json", tmp / "repo")
    sc = tmp / "script.json"
    sc.write_text(json.dumps(script(TODAY), ensure_ascii=False), encoding="utf-8")
    port, say_port = free_port(), free_port()
    env = {**os.environ, "CHANGEBOARD_STATE_DIR": str(state), "VOICE_ACCESS_KEY": KEY, "VOICE_LOCAL_ONLY": "0", "VOICE_ENGINE": "fake", "VOICE_PORT": str(port),
           "VOICE_SAY_PORT": str(say_port), "CHANGEBOARD_REPOS": str(repos), "VOICE_FAKE_CPS": os.environ.get("VOICE_FAKE_CPS", "9"),
           "VOICE_FAKE_SCRIPT": str(sc), "VOICE_DEFAULT_MODE": "realtime", "VOICE_LOG_DIR": str(tmp / "voice")}
    env.pop("VOICE_ALLOWED_LOGINS", None)
    log = open(tmp / "server.log", "w")
    srv = subprocess.Popen([str(VOICE / "bin" / "voice-front")], env=env, stdout=log, stderr=subprocess.STDOUT)
    res = {"shots": [], "checks": []}
    ok = lambda s: (res["checks"].append(s), print("ok ·", s, flush=True))  # noqa: E731

    def shot(pg, name):
        pg.wait_for_timeout(350)
        pg.screenshot(path=str(out / name))
        res["shots"].append(name)

    def say(pg, text):
        pg.fill("#typeInput", text)
        pg.click("#typeSend")

    def connect(pg):
        pg.goto(f"http://127.0.0.1:{port}/#k={KEY}")
        expect(pg.locator("#who")).to_have_text("접속 키로 들어옴", timeout=10000)
        pg.click("#talk")
        expect(pg.locator(".line.sys", has_text="연결됨")).to_be_visible(timeout=15000)

    def follow(pg, n, shot_name=""):
        """설명 계획이 끝날 때까지 — 단계마다 짚은 요소가 있고, 찾지 못한 요소 · 어긋남이 없음."""
        expect(pg.locator(".stage-dot")).to_have_count(n, timeout=20000)
        seen, end = [], time.time() + 90
        while time.time() < end:
            st = pg.evaluate("() => window.__stage.stats()")
            i = st["step"]
            if i >= 0 and i not in seen:
                pg.wait_for_timeout(150)
                st = pg.evaluate("() => window.__stage.stats()")
                marked = pg.frame(name="stage").locator(".cb-mark").count()
                assert marked > 0 and not st["steps"][i]["missing"], (i, marked, st["steps"][i])
                seen.append(i)
                if shot_name and i == 1:
                    shot(pg, shot_name)
            if st["plan"] and st["plan"]["ended"]:
                assert seen == list(range(n)) and st["mismatches"] == 0 and st["plan"]["ended"] == "done", (seen, st)
                return
            pg.wait_for_timeout(60)
        raise AssertionError(f"설명이 끝나지 않음 {seen}")

    page = None
    try:
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                break
            except OSError:
                time.sleep(0.2)
        with sync_playwright() as p:
            br = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
            ctx = br.new_context(viewport={"width": 1280, "height": 800}, color_scheme="light", permissions=["microphone"])
            page = ctx.new_page()
            connect(page)
            pf = panel_ready(page)
            # 맥락
            pb, lb = page.locator("#boardPanel").bounding_box(), page.locator(".log").bounding_box()
            assert pb["x"] + pb["width"] <= lb["x"] + 4 and pb["width"] > 700, (pb, lb)
            pf.locator(f'.kc[data-key="{CARD}"]').click()
            expect(page.locator("#ctxChip")).to_contain_text(CARD, timeout=8000)
            say(page, "이거 설계 보여 줘")
            expect(page.locator(".line.doc").last).to_contain_text(CARD + " · design", timeout=10000)
            expect(page.locator("#stage")).to_be_visible(timeout=10000)
            expect(page.locator("#boardPanel")).to_be_hidden()
            page.click("#stageClose")
            page.locator("#ctxChip .ctx-all").click()
            expect(page.locator("#ctxChip")).to_be_hidden(timeout=8000)
            expect(pf.locator("#drawer")).to_be_hidden()
            ok("카드를 누르면 맥락 → 「이거 설계 보여 줘」(key 없음)가 그 change 의 설계 → 「해제」면 맥락과 자세히가 함께 닫힘")
            # 말 → 보드
            say(page, "칸반 보여 줘")
            f = stage_board(page, "칸반")
            assert f.locator(".kc:visible").count() >= 12
            say(page, "검수 대기만 보여 줘")
            f = stage_board(page, "칸반 — 검수 대기")
            page.wait_for_timeout(500)
            cols = f.evaluate("() => [...document.querySelectorAll('.kb-col')].filter((c) => c.getClientRects().length).map((c) => c.dataset.stage)")
            assert cols == ["검수 대기"], cols
            shot(page, "b01-review-only.png")
            say(page, "검수 대기 짚으면서 설명해 줘")
            follow(page, 3, "b02-explain-card.png")
            ok("「검수 대기만 보여 줘」 → 칸 하나 · 「짚으면서 설명해 줘」 → 칸 · 카드를 단계마다 짚음(찾지 못한 요소 0)")
            say(page, "이번 주 처리 현황 보여 줘")
            f = stage_board(page, "이번 주")
            expect(f.locator("#tpCard")).to_be_visible()
            kpi = " ".join(f.locator("#tpKpi").inner_text().split())
            spoken = page.locator(".line.board-line").last.inner_text()
            for kind in ("구현 끝", "검수"):  # 말로 읽는 수 = 화면의 이번 주 수
                n = kpi.split("이번 주")[1].split(kind + " ")[1].split()[0]
                assert int(n) > 0 and f"{kind} {n} ·" in spoken, (kind, n, kpi, spoken)
            say(page, "처리 현황 짚어 줘")
            follow(page, 2, "b03-throughput.png")
            say(page, "요청 목록 보여 줘")
            f = stage_board(page, "요청 목록")
            expect(f.locator("#reqView .rqx").first).to_be_visible()
            ok("처리 현황의 칸 · 막대를 짚고, 요청 목록을 띄움")
            # 오케스트레이터 say
            bad = [dict(x) for x in SAY_STEPS]
            bad[2]["focus"] = bad[2]["focus"] + ["card:없는/카드"]
            (tmp / "steps.json").write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
            r = subprocess.run([str(VOICE / "bin" / "say"), "병합 실패를 짚어 볼게요", "--board", "kanban", "--filter", '{"stage":["병합 실패"]}',
                                "--steps", str(tmp / "steps.json"), "--ref", "V-1219-12"], env=env, capture_output=True, text=True)
            assert r.returncode == 0 and "card:없는/카드" in r.stderr, (r.stdout, r.stderr)
            stage_board(page, "병합 실패")
            follow(page, 3, "b04-say-board.png")
            ok("say --board --steps → 무대에 보드 · 단계마다 짚음 · 장부에 없는 요소는 say 가 알림")
            page.click("#stageClose")
            # 보류 → 결과 → 보류 풀기
            pf.locator('.kc[data-key="notes/folder-share-badge"]').click()
            hold = pf.locator('#drawer [data-act="hold"]')
            hold.click()
            if pf.locator('[data-confirm="ok"]').count():
                pf.locator('[data-confirm="ok"]').click()
            page.wait_for_timeout(1200)
            (line,) = [json.loads(x) for x in (state / "local-events.jsonl").read_text().splitlines()]
            assert (line["kind"], line["key"], line["who"]) == ("hold", "notes/folder-share-badge", "owner@this-computer.local"), line
            at = datetime.now().astimezone().isoformat(timespec="seconds")  # 시늉 수집기 — 결과 줄과 스냅숏의 보류만
            (state / "events.json").write_text(json.dumps({"version": 1, "processed": {"local:" + line["id"]: {"kind": "hold", "key": line["key"], "at": at, "result": "보류함", "local": True}}}))
            snap = json.loads((state / "snapshot.json").read_text())
            next(c for c in snap["changes"] if c["key"] == line["key"])["hold"] = {"at": at}
            (state / "snapshot.json").write_text(json.dumps(snap, ensure_ascii=False))
            page.wait_for_timeout(5200)  # 두 화면이 5초 안의 읽기를 나눠 쓴다
            page.evaluate("() => window.__panel.frame.refresh()")
            expect(pf.locator('#drawer [data-act="unhold"]')).to_be_visible(timeout=9000)
            ok("보류 → 로컬 사건 한 줄 → 수집기 결과가 오면 「보류 풀기」로 바뀜")
            page.locator("#ctxChip .ctx-all").click()
            # 접기
            before = page.locator(".log").bounding_box()["width"]
            page.locator("#boardPanel [data-bp='fold']").click()
            expect(page.locator(".bp-strip")).to_be_visible()
            page.wait_for_timeout(600)
            assert "검수 대기" in page.locator(".bp-strip").get_attribute("title") and page.locator(".log").bounding_box()["width"] > before + 300
            tiles = page.evaluate("() => [...document.querySelectorAll('.bp-strip .bp-tile')].map((t) => t.dataset.stage)")
            assert tiles[0] == "검수 대기", tiles
            shot(page, "b05-folded.png")
            say(page, "칸반 보여 줘")
            stage_board(page, "칸반")
            expect(page.locator(".bp-strip")).to_be_hidden()
            page.click("#stageClose")
            page.locator(".bp-strip [data-bp='unfold']").click()
            expect(page.locator("#boardPanel")).to_be_visible()
            ok("칸반 접기 → 띠(단계 · 수) · 대화가 넓어짐 · 접힌 채 무대를 열어도 배치 그대로 · 펼치기")
            # 새로 고침
            pf.locator('.kc[data-key="notes/calendar-sync"]').click()
            expect(page.locator("#ctxChip")).to_contain_text("notes/calendar-sync", timeout=8000)
            page.click("#talk")
            page.reload()
            expect(page.locator("#ctxChip")).to_contain_text("notes/calendar-sync", timeout=10000)
            expect(page.locator(".line.board-line.replay").first).to_be_visible(timeout=10000)
            page.click("#stageReopen")
            stage_board(page)
            ok("새로 고침 → 맥락 · 보드 카드가 이어지고 「그림 다시 열기」로 마지막 보드가 새 자료로 뜸")
            ctx.close()
            for scheme in ("light", "dark"):
                ctx = br.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, color_scheme=scheme, permissions=["microphone"])
                page = ctx.new_page()
                connect(page)
                if scheme == "dark":
                    page.evaluate("() => document.documentElement.setAttribute('data-theme', 'dark')")
                if page.locator("#ctxChip").is_visible():
                    page.locator("#ctxChip .ctx-all").click()
                page.locator(".bp-tab[data-tab='board']").click()
                pf = panel_ready(page)
                assert page.locator(".typebar").is_visible()
                expect(page.locator("#boardPanel [data-bp='fold']")).to_be_hidden()
                pf.locator('.kc[data-key="web/kanban-drag-fix"]').click()
                expect(page.locator(".bp-tab[data-tab='chat']")).to_have_class("bp-tab has-ctx", timeout=8000)
                shot(page, f"m01-390-{scheme}-detail.png")
                page.locator("#boardPanel .bp-talk").click()
                expect(page.locator("#ctxChip")).to_contain_text("web/kanban-drag-fix")
                say(page, "이번 주 처리 현황 보여 줘")
                stage_board(page, "이번 주")
                w = page.evaluate("() => [document.documentElement.scrollWidth, window.innerWidth]")
                assert w[0] <= w[1] + 1, w
                shot(page, f"m02-390-{scheme}-throughput.png")
                ctx.close()
            ok("휴대폰 390(낮 · 밤): 보드 탭 → 카드 → 「이 change 로 대화」 → 맥락 · 말로 부른 처리 현황 · 옆으로 안 넘침")
            br.close()
        (out / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"통과 {len(res['checks'])} · 사진 {len(res['shots'])}")
        return 0
    except Exception:
        try:
            page.screenshot(path="/tmp/board_flow-failure.png")
        except Exception:
            pass
        raise
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except subprocess.TimeoutExpired:
            srv.kill()
        log.close()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else OUT))
