"""「왜 이렇게 만들었나」 — 화면 시험(change design-recall). fake 엔진 · 지어낸 저장소와 까닭 기록 · 임시 장부.

  voice/.venv/bin/python tests/e2e/recall_flow.py <출력 폴더>

1) PC 1280: 까닭을 물으면 답과 함께 찾은 기록 카드(적힌 까닭 · 원문 · 근거 자리 · 짐작 표시)와 출처가 뜬다
2) 몇 번 만에 됐는지: 시도의 차례와 결과가 카드에 있다
3) 값만 있고 까닭이 없으면 없다고 말하고 작업 채팅에 묻는다 — 접수함 줄에 want=why
4) 작업 채팅의 답: 근거 자리가 있으면 출처에 보이고, 없으면 엔진이 받는 글에 그것을 밝히라는 말이 붙는다
5) 휴대폰 390(낮 · 밤): 넘치지 않음
6) 외부 접속: 거절
"""
import json
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dash_server import VOICE, launch  # noqa: E402
from fixtures.recall_fixture import FIVE, FIVE_LEAD, KEY, REMOTE_Q, SCRIPT, TRIES, TRIES_SAY, WHY, WHY_SAY, write_recall  # noqa: E402
from voicefront.recall import LOCAL_ONLY_SAY  # noqa: E402

NO_BASIS = "기록의 근거 자리가 없다"


def main(out: Path) -> int:
    import os
    import tempfile
    out.mkdir(parents=True, exist_ok=True)
    res = {"shots": [], "checks": []}
    ok = lambda s: (res["checks"].append(s), print("ok ·", s, flush=True))  # noqa: E731
    os.environ["RECALL_HOME"] = tempfile.mkdtemp(prefix="recall-ix-")

    with launch(SCRIPT, cps="60") as s, sync_playwright() as p:
        write_recall(s["tmp"])
        box = s["state"] / "voice-inbox.jsonl"
        br = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])

        def enter(url, w, h, scheme="light"):
            ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=2 if w < 500 else 1.5, color_scheme=scheme, permissions=["microphone"])
            pg = ctx.new_page()
            pg.errors = []
            pg.on("pageerror", lambda e: pg.errors.append(str(e)))
            pg.goto(url)
            pg.click("#talk")
            expect(pg.locator(".line.sys", has_text="연결됨").last).to_be_visible(timeout=20000)
            return pg

        def say(pg, text, answer):
            pg.fill("#typeInput", text)
            pg.click("#typeSend")
            expect(pg.locator(".line.bot").last).to_contain_text(answer, timeout=20000)

        def shot(pg, name):
            pg.wait_for_timeout(500)
            pg.screenshot(path=str(out / name))
            res["shots"].append(name)
            over = pg.evaluate("() => document.documentElement.scrollWidth - innerWidth")
            assert over <= 1, f"{name}: 옆으로 {over}px 넘침"

        pg = enter(s["url"], 1280, 800)
        say(pg, WHY, WHY_SAY[:20])
        card = pg.locator(".line.doc").last
        for t in ("찾은 기록", "적힌 까닭: 서버는 다시 보낸 글과", "원문: 내용 말고 번호로", "design.md:3-5", "drawn.jsonl:4", "짐작(기록에 없음)"):
            expect(card).to_contain_text(t)
        expect(pg.locator(".line.bot .sources").last).to_contain_text(f"까닭 기록 · {KEY}")
        shot(pg, "01-pc-why.png")
        ok("까닭: 답 · 찾은 기록 카드(까닭 · 원문 · 근거 자리 · 짐작 표시) · 출처")

        say(pg, TRIES, TRIES_SAY[:14])
        card = pg.locator(".line.doc").last
        for t in ("1번째 시도 → 안 됨", "2번째 시도 → 안 됨", "3번째 시도 → 됨"):
            expect(card).to_contain_text(t)
        shot(pg, "02-pc-tries.png")
        ok("시도의 차례와 결과")

        say(pg, FIVE, FIVE_LEAD)
        expect(pg.locator(".line.bot").last).to_contain_text("작업 채팅에 물어봤어요")
        row = json.loads(box.read_text().splitlines()[-1])
        assert row["want"] == "why" and row["heard"].endswith(FIVE), row  # heard 는 앞 물음 뒤로 한 말을 이은 글
        shot(pg, "03-pc-ask.png")
        ok("기록에 없는 까닭: 없다고 말하고 작업 채팅에 물음(want=why)")

        def reply(text, *basis):
            r = subprocess.run([str(VOICE / "bin/say"), text, "--ref", row["id"], *[x for b in basis for x in ("--basis", b)]], env=s["env"], capture_output=True, text=True)
            assert r.returncode == 0 and "음성 세션에 보냄" in r.stdout, r.stdout + r.stderr
            expect(pg.locator(".line.bot").last).to_contain_text(text[:12], timeout=15000)
        reply("다섯 번 재 보니 신호가 돌아오는 데 보통 4초가 걸려서 5초로 했어요.", "notes 커밋 1a2b3c4", "작업 대화 3f1c0a52/main:101")
        assert NO_BASIS not in pg.locator(".line.bot").last.inner_text()
        expect(pg.locator(".line.bot .sources").last).to_contain_text("작업 채팅이 댄 자리 · 작업 대화 3f1c0a52/main:101")
        shot(pg, "04-pc-reply.png")
        ok("근거 자리가 있는 답: 출처에 자리가 보임")
        reply("아마 처음부터 5초였던 것 같아요.")
        expect(pg.locator(".line.bot").last).to_contain_text(NO_BASIS)  # fake 는 받은 글을 그대로 말한다 — 실제 엔진에게는 밝히라는 지시다
        ok("근거 자리가 없는 답: 엔진에게 그것을 밝히게 함")
        assert pg.errors == [], pg.errors
        pg.context.close()

        for name, w, h, scheme in (("05-mobile-light.png", 390, 844, "light"), ("06-mobile-dark.png", 390, 844, "dark"), ("07-pc-dark.png", 1280, 800, "dark")):
            pg = enter(s["url"], w, h, scheme)
            for _ in range(2):
                pg.evaluate("() => document.getElementById('clearHistory').click()")
                pg.wait_for_timeout(200)
            say(pg, WHY, WHY_SAY[:20])
            shot(pg, name)
            assert pg.errors == [], pg.errors
            pg.context.close()
        ok("390 · 1280, 낮 · 밤: 넘침 없음")

        pg = enter(s["remote"], 1280, 800)
        n = pg.locator(".line.doc").count()
        say(pg, REMOTE_Q, LOCAL_ONLY_SAY)
        assert pg.locator(".line.doc").count() == n
        ok("외부 접속: 거절하고 이 맥에서만 볼 수 있다고 말함")
        br.close()
    (out / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
