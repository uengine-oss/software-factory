"""PWA 음성 페이지 화면 시험 — fake 엔진 앞단을 띄우고 Playwright(Chromium, 가짜 마이크)로 붙는다.

  voice/.venv/bin/python tests/e2e/pwa_flow.py <출력 폴더>
  (무거운 시험이라 .claude/tools/reclock.sh run voice-pwa -- … 로 감싸 돌린다)

흐름: 쌓인 say(글 · 마크다운 본문) 가 첫마디 → 글로 「지금 뭐 돌고 있어?」 → 상태 답 → 「밀스톤 영상 다시 찍어」 → 되읽기 → 「응」
→ 접수 칩 → bin/say 로 결과 알림 카드. 휴대폰 390 · PC 1280 · 밤 테마 사진을 찍는다.
(12-19) 제목 「AI CTO 와 대화하기」 · 받아쓰기 조각 여러 개 → 말풍선 하나 · 빈 받아쓰기 → 말풍선 없음 ·
「voice-front 아키텍처 어떻게 됐어?」 → 화면 본문(표 · Mermaid 그림 · 넓게 보기) · 최근 끝난 것 표 ·
오케스트레이터에게 묻기 → 질문 줄 → say --ref --md 답 카드 · 긴 본문 접기.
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
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fixtures.fixture_repos import write_repos  # noqa: E402  합성 예시 change 문서(설계 · 기록)

VOICE = Path(__file__).resolve().parents[2]
FIXTURE = VOICE / "tests" / "fixtures" / "state"
TITLE = "AI CTO 와 대화하기"
QUEUED_MD = """### 어젯밤 정리

| change | 결과 |
|---|---|
| `notes/login-fix` | 검수 요청 |

```mermaid
flowchart LR
  A["요청"] --> B["구현"] --> C["검수"]
```
"""
KEY = "e2e-key-" + os.urandom(4).hex()


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def main(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="voice-e2e-"))
    state = tmp / "state"
    shutil.copytree(FIXTURE, state)
    repos = write_repos(tmp / "repos.json")
    port, say_port = free_port(), free_port()
    env = {**os.environ, "CHANGEBOARD_STATE_DIR": str(state), "VOICE_ACCESS_KEY": KEY, "VOICE_LOCAL_ONLY": "0", "VOICE_ENGINE": "fake",
           "VOICE_PORT": str(port), "VOICE_SAY_PORT": str(say_port), "CHANGEBOARD_REPOS": str(repos)}
    env["VOICE_DEFAULT_MODE"] = "realtime"  # 실시간 대화 화면 시험(local-dictation 뒤 처음 기본은 음성 입력)
    env.pop("VOICE_ALLOWED_LOGINS", None)
    say = [str(VOICE / "bin" / "say")]
    # 앞단이 꺼진 동안 쌓인 알림 → 다음 접속 첫마디
    subprocess.run(say + ["어제 맡긴 로그인 수정은 검수 요청까지 올렸어요", "--ref", "V-1216-02"], env=env, check=True)
    # (12-19) 말할 글 없이 화면 본문(마크다운 · Mermaid)만 — 앞단이 꺼진 동안 쌓였다가 다음 접속 때 카드로
    subprocess.run(say + ["--md", "-", "--ref", "V-1216-03"], env=env, check=True, input=QUEUED_MD.encode())
    log = open(tmp / "server.log", "w")
    srv = subprocess.Popen([str(VOICE / "bin" / "voice-front")], env=env, stdout=log, stderr=subprocess.STDOUT)
    results = {"shots": [], "checks": []}
    try:
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                break
            except OSError:
                time.sleep(0.2)
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
            # 1) 휴대폰 390 — 낮 테마, 전체 흐름
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                      color_scheme="light", permissions=["microphone"])
            page = ctx.new_page()
            page.goto(f"http://127.0.0.1:{port}/#k={KEY}")
            expect(page.locator("#who")).to_have_text("접속 키로 들어옴", timeout=10000)
            assert "#k=" not in page.url, "접속 키가 주소에 남음"
            results["checks"].append("키는 주소에서 지워짐")
            assert page.title() == TITLE, page.title()
            expect(page.locator("h1")).to_have_text(TITLE)
            results["checks"].append(f"제목 「{TITLE}」(탭 · 머리글)")
            page.screenshot(path=str(out / "01-mobile-390-idle.png"))
            results["shots"].append("01-mobile-390-idle.png")
            page.click("#talk")
            expect(page.locator(".line.sys", has_text="연결됨")).to_be_visible(timeout=15000)
            expect(page.locator(".line.notice", has_text="로그인 수정")).to_be_visible(timeout=10000)
            expect(page.locator(".line.bot", has_text="(접수 V-1216-02) 어제 맡긴 로그인 수정")).to_be_visible(timeout=10000)
            results["checks"].append("쌓인 say → 첫마디 + 알림 카드")
            card = page.locator(".line.notice", has_text="접수 V-1216-03")
            expect(card.locator(".md-body table")).to_be_visible(timeout=10000)
            expect(card.locator("figure.mermaid-fig svg")).to_be_visible(timeout=15000)
            expect(card.locator(".text")).to_have_text("화면에 정리해 뒀어요.")
            expect(page.locator(".line.bot", has_text="(접수 V-1216-03) 화면에 정리해 뒀어요.")).to_be_visible(timeout=10000)
            results["checks"].append("쌓인 say --md → 다음 접속 때 표 · Mermaid 카드 + 「화면에 정리해 뒀어요」")
            expect(page.locator(".line.bot .meta").first).to_have_text("AI CTO")
            results["checks"].append("엔진 말풍선 이름 「AI CTO」")

            def type_and_wait(text, bot_has):
                page.fill("#typeInput", text)
                page.click("#typeSend")
                expect(page.locator(".line.me", has_text=text)).to_be_visible(timeout=10000)
                expect(page.locator(".line.bot", has_text=bot_has).last).to_be_visible(timeout=10000)

            type_and_wait("지금 뭐 돌고 있어?", "열린 change")
            results["checks"].append("상태 질문 → 읽기 답")
            type_and_wait("밀스톤 영상 다시 찍어", "밀스톤 change 영상 다시 찍기")
            expect(page.locator(".line.readback.waiting")).to_be_visible()
            results["checks"].append("지시 → 화면 카드로 되읽기(소리 없음)")
            type_and_wait("응", "맡겼어요. 접수 V-")
            expect(page.locator(".receipt", has_text="접수 V-")).to_be_visible(timeout=10000)
            results["checks"].append("응 → delegate → 접수 칩")
            subprocess.run(say + ["밀스톤 영상 두 편 올렸어요", "--ref", "V-1217-01"], env=env, check=True)
            expect(page.locator(".line.notice", has_text="밀스톤 영상 두 편")).to_be_visible(timeout=10000)
            expect(page.locator(".line.bot", has_text="밀스톤 영상 두 편")).to_be_visible(timeout=10000)
            results["checks"].append("세션 중 say → 알림 카드 + 말함")
            # (12-19) 받아쓰기 조각 여러 개 → 말풍선 하나(끝 받아쓰기 글로), 빈 받아쓰기 → 말풍선 없음
            final = "최근에 완료한 건들이 어떤 것들이 있어?"
            me_before = page.locator(".line.me").count()
            page.fill("#typeInput", "(시험) 받아쓰기 조각")
            page.click("#typeSend")
            expect(page.locator(".line.me .text", has_text=final)).to_have_count(1, timeout=10000)
            page.wait_for_timeout(600)
            texts = page.locator(".line.me .text").all_inner_texts()[me_before:]
            assert texts == ["(시험) 받아쓰기 조각", final], texts
            results["checks"].append("받아쓰기 조각 8개 → 「나」 말풍선 하나(끝 받아쓰기 글)")
            me_before = page.locator(".line.me").count()
            page.fill("#typeInput", "(시험) 빈 받아쓰기")
            page.click("#typeSend")
            expect(page.locator(".line.me").nth(me_before)).to_contain_text("(시험) 빈 받아쓰기", timeout=10000)
            page.wait_for_timeout(800)
            texts = page.locator(".line.me .text").all_inner_texts()[me_before:]
            assert texts == ["(시험) 빈 받아쓰기"], texts
            results["checks"].append("빈 받아쓰기 → 말풍선 없음")
            page.locator(".line").last.scroll_into_view_if_needed()
            page.screenshot(path=str(out / "02-mobile-390-flow.png"))
            page.screenshot(path=str(out / "02b-mobile-390-flow-full.png"), full_page=True)
            results["shots"].append("02b-mobile-390-flow-full.png")
            results["shots"].append("02-mobile-390-flow.png")
            # (12-19) 설계 질문 → 화면 본문(표 · Mermaid), 말은 짧게
            type_and_wait("voice-front 아키텍처 어떻게 됐어?", "화면에 띄웠어요")
            doc = page.locator(".line.doc", has_text="board/voice-front-phase1 · design · 1. 구조").first
            expect(doc.locator(".doc-title")).to_contain_text("board/voice-front-phase1 · design · 1. 구조")
            expect(doc.locator(".md-body h2")).to_have_text("1. 구조")
            expect(doc.locator(".md-body table")).to_be_visible(timeout=10000)
            expect(doc.locator("figure.mermaid-fig svg")).to_be_visible(timeout=15000)
            assert "flowchart" not in doc.locator(".md-body").inner_text(), "그림 코드가 글로 보임"
            box = page.evaluate("() => [document.documentElement.scrollWidth, window.innerWidth]")
            assert box[0] <= box[1] + 1, f"390 에서 옆으로 넘침: {box}"
            results["checks"].append("「voice-front 아키텍처 어떻게 됐어?」 → 설계 「1. 구조」 절 표 · Mermaid 그림(390 넘침 없음)")
            doc.scroll_into_view_if_needed()
            page.screenshot(path=str(out / "07-mobile-390-doc-mermaid.png"))
            results["shots"].append("07-mobile-390-doc-mermaid.png")
            # (stage-ui) 「크게 보기」 → 그림 무대(넓게 보기 덮개 대신) · 두 번 눌러 확대 · 닫기 · 다시 열기
            doc.locator(".wide-btn").click()
            expect(page.locator("#stage")).to_be_visible(timeout=5000)
            expect(page.locator("#stage .stage-canvas svg")).to_be_visible(timeout=10000)
            expect(page.locator("#stageTitle")).to_contain_text("1. 구조")
            page.wait_for_timeout(500)
            page.screenshot(path=str(out / "08-mobile-390-stage.png"))
            results["shots"].append("08-mobile-390-stage.png")
            k0 = page.evaluate("() => window.__stage.stats().cam.k")
            page.locator("#stageView").dblclick()
            page.wait_for_timeout(900)
            k1 = page.evaluate("() => window.__stage.stats().cam.k")
            assert k1 > k0 * 1.4, (k0, k1)
            results["checks"].append(f"그림 무대: 두 번 눌러 확대 {k0:.2f} → {k1:.2f}배")
            page.locator("#stageClose").click()
            expect(page.locator("#stage")).to_be_hidden()
            expect(page.locator("#stageReopen")).to_be_visible()
            page.locator("#stageReopen").click()
            expect(page.locator("#stage")).to_be_visible()
            page.locator("#stageClose").click()
            results["checks"].append("그림 무대 닫기 · 「그림 다시 열기」")
            type_and_wait("최근에 끝난 거 뭐 있어?", "끝난 change")
            expect(page.locator(".line.doc").last.locator("table td", has_text="notes/old-thing")).to_be_visible(timeout=10000)
            results["checks"].append("최근 끝난 것 → 표")
            # 오케스트레이터에게 묻기 → 질문 줄 → say --ref --md 로 답 카드
            type_and_wait("지금 에이전트들이 뭐 하는지 오케스트레이터한테 물어봐 줘", "작업 채팅에 물어볼게요")
            q = [json.loads(x) for x in (state / "voice-inbox.jsonl").read_text().splitlines() if '"question"' in x]
            assert len(q) == 1 and q[0]["kind"] == "question", q
            # (12-20) 질문은 「접수」가 아니다 — 말에 「접수」 · 번호가 없고, 화면에는 번호만 작은 칩
            assert "접수" not in page.locator(".line.bot").last.inner_text()
            chip = page.locator(".receipt.ask", has_text=q[0]["id"])
            expect(chip).to_be_visible(timeout=10000)
            assert "접수" not in chip.inner_text()
            expect(page.locator(".line.sys", has_text="작업 채팅에 물어봤어요")).to_be_visible()
            answer = "| 에이전트 | 하는 일 |\n|---|---|\n| 구현 | notes/milestone-trip-reminders 시험 |\n"
            subprocess.run(say + ["구현 에이전트 하나가 시험 중이에요", "--ref", q[0]["id"], "--md", "-"], env=env, check=True,
                           input=answer.encode())
            ans = page.locator(".line.notice", has_text=f"작업 채팅에서 확인 · {q[0]['id']}")
            expect(ans.locator(".md-body table td", has_text="notes/milestone-trip-reminders")).to_be_visible(timeout=10000)
            assert "접수" not in ans.locator(".meta").first.inner_text()
            expect(page.locator(".line.bot", has_text="구현 에이전트 하나가 시험 중이에요")).to_be_visible(timeout=10000)
            chip.scroll_into_view_if_needed()
            page.screenshot(path=str(out / "09-mobile-390-ask-no-receipt.png"))  # 질문 칩(번호만) · 답 카드(이름표에 「접수」 없음)
            results["checks"].append(f"오케스트레이터에게 묻기 → 질문 줄 {q[0]['id']}(말 · 칩에 「접수」 없음) → say --ref --md 답 카드(이름표에 「접수」 없음)")
            # 긴 본문은 접혀 있다가 「펼치기」
            page.evaluate("""() => window.__voiceUI.addRich('doc', 'AI CTO · 화면에 띄움', '긴 본문',
                Array.from({length: 60}, (_, i) => `- 줄 ${i + 1}`).join('\\n'))""")
            long = page.locator(".line.doc").last
            expect(long.locator(".fold-btn")).to_have_text("펼치기", timeout=5000)
            h1 = long.locator(".md-body").bounding_box()["height"]
            long.locator(".fold-btn").click()
            expect(long.locator(".fold-btn")).to_have_text("접기")
            h2 = long.locator(".md-body").bounding_box()["height"]
            assert h2 > h1 + 200, (h1, h2)
            results["checks"].append(f"긴 본문 접기 · 펼치기({int(h1)}px → {int(h2)}px)")
            doc.scroll_into_view_if_needed()
            # 3) 밤 테마(같은 화면)
            page.click("#theme")
            expect(page.locator("html")).to_have_attribute("data-theme", "dark")
            expect(doc.locator("figure.mermaid-fig svg")).to_be_visible(timeout=10000)
            page.wait_for_timeout(700)  # 글색 바뀜(0.25초) · 그림 다시 그리기가 끝난 뒤
            page.screenshot(path=str(out / "03-mobile-390-dark.png"))
            results["shots"].append("03-mobile-390-dark.png")
            page.click("#talk")
            expect(page.locator("#stateText")).to_have_text("연결 안 됨", timeout=10000)
            ctx.close()

            # 4) PC 1280 — 새 세션(앞 세션은 끊김), 시스템 밤 테마
            ctx = browser.new_context(viewport={"width": 1280, "height": 800}, color_scheme="dark", permissions=["microphone"])
            page = ctx.new_page()
            page.goto(f"http://127.0.0.1:{port}/#k={KEY}")
            expect(page.locator("#who")).to_have_text("접속 키로 들어옴", timeout=10000)
            expect(page.locator("html")).to_have_attribute("data-theme", "dark")
            page.click("#talk")
            expect(page.locator(".line.sys", has_text="연결됨")).to_be_visible(timeout=15000)
            page.fill("#typeInput", "물을 것 있어?")
            page.click("#typeSend")
            expect(page.locator(".line.bot", has_text="승인 요청 2건").last).to_be_visible(timeout=10000)
            page.fill("#typeInput", "그 change 버려")
            page.click("#typeSend")
            expect(page.locator(".line.me", has_text="그 change 버려")).to_be_visible(timeout=10000)
            expect(page.locator(".line.bot", has_text="그건 화면에서 해 주세요")).to_be_visible(timeout=10000)
            results["checks"].append("등급 2 → 화면에서 하라고 안내")
            page.fill("#typeInput", "voice-front 아키텍처 어떻게 됐어?")
            page.click("#typeSend")
            expect(page.locator(".line.doc figure.mermaid-fig svg").last).to_be_visible(timeout=15000)
            page.locator(".line.doc").last.scroll_into_view_if_needed()
            page.screenshot(path=str(out / "04-pc-1280-dark.png"))
            results["shots"].append("04-pc-1280-dark.png")
            page.click("#theme")
            expect(page.locator(".line.doc figure.mermaid-fig svg").last).to_be_visible(timeout=10000)
            page.wait_for_timeout(300)
            page.screenshot(path=str(out / "05-pc-1280-light.png"))
            results["shots"].append("05-pc-1280-light.png")
            results["checks"].append("PC 1280 밤 · 낮 — 설계 본문 그림")
            ctx.close()

            # 6) 키가 틀리면 키 입력 화면
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2)
            page = ctx.new_page()
            page.goto(f"http://127.0.0.1:{port}/#k=wrong")
            expect(page.locator("#keyErr")).to_have_text("접속 키가 맞지 않아요.", timeout=10000)
            expect(page.locator("#talk")).to_be_disabled()
            results["checks"].append("틀린 키 → 키 입력 화면 · 말하기 막힘")
            page.screenshot(path=str(out / "06-mobile-390-wrong-key.png"))
            results["shots"].append("06-mobile-390-wrong-key.png")
            ctx.close()
            browser.close()
        lines = [json.loads(x) for x in (state / "voice-inbox.jsonl").read_text().splitlines()]
        deleg = [x for x in lines if x.get("kind") != "question"]
        quest = [x for x in lines if x.get("kind") == "question"]
        old, new = {"at", "who", "text", "heard", "id", "fp"}, {"said", "screen", "prev", "confirm"}  # 새 칸은 있을 때만(12-27)
        assert len(deleg) == 1 and old <= set(deleg[0]) <= old | new and deleg[0]["said"][-1]["text"] == "밀스톤 영상 다시 찍어", lines
        assert len(quest) == 1 and old | {"kind"} <= set(quest[0]) <= old | new | {"kind"} and quest[0]["prev"] == deleg[0]["id"], lines
        results["checks"].append(f"voice-inbox: 맡김 {deleg[0]['id']} — {deleg[0]['text']} · 물음 {quest[0]['id']} — {quest[0]['text']}")
        results["ok"] = True
        return 0
    except Exception as e:
        results["ok"] = False
        results["error"] = f"{type(e).__name__}: {e}"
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
        shutil.copy(tmp / "server.log", out / "server.log")
        (out / "result.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))
        print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/voice-pwa-shots")))
