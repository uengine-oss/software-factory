"""대화 이어 붙이기 화면 시험(V-1219-08 재작업).

  voice/.venv/bin/python tests/e2e/resume_flow.py <출력 폴더>
  (무거운 시험이라 .claude/tools/reclock.sh run voice-stage -- … 로 감싸 돌린다)

흐름(PC 1280 · fake 엔진 · 합성 장부):
 1) 연결 → 「지금 뭐 돌고 있어?」 · 「voice-front 아키텍처 어떻게 됐어?」(그림 카드)
 2) 끊기 → 다시 연결: 말풍선 · 카드는 그대로, 「아까 뭐 물어봤지?」 → 엔진(fake)이 새 연결 지시문의 앞 대화 요약에서 답 → 「검수 기다리는 거 있어?」
 3) 새로 고침: 연결 전에 앞 대화(말풍선 · 카드 · 그림 설명 · 「앞 대화 · HH:MM까지」)가 다시 그려지고, 무대는 닫힌 채 「그림 다시 열기」
 4) 다시 연결 → 「아까 뭐 물어봤지?」 → 새로 고침 앞의 마지막 질문을 앎
 5) 「i」 → 「이 대화 지우기」 두 번 → 화면이 비고, 엔진도 잊음(「앞 대화가 없어요.」) → 새로 고침해도 비어 있음
fake 엔진은 대본으로 답한다 — 「아까 뭐 물어봤지?」는 지시문에 붙은 앞 대화 요약에서 사람이 마지막으로 한 말을 읽는다(recall).
임시 장부 폴더만 쓴다.
"""
import json
import os
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

VOICE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(VOICE / "tests"))
from fixtures.fixture_repos import write_repos  # noqa: E402

FIXTURE = VOICE / "tests" / "fixtures" / "state"
KEY = "e2e-key-" + os.urandom(4).hex()


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def main(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="voice-resume-"))
    state = tmp / "state"
    shutil.copytree(FIXTURE, state)
    repos = write_repos(tmp / "repos.json")
    port, say_port = free_port(), free_port()
    env = {**os.environ, "CHANGEBOARD_STATE_DIR": str(state), "VOICE_ACCESS_KEY": KEY, "VOICE_LOCAL_ONLY": "0", "VOICE_ENGINE": "fake",
           "VOICE_PORT": str(port), "VOICE_SAY_PORT": str(say_port), "CHANGEBOARD_REPOS": str(repos)}
    env["VOICE_DEFAULT_MODE"] = "realtime"  # 실시간 대화 화면 시험(local-dictation 뒤 처음 기본은 음성 입력)
    env.pop("VOICE_ALLOWED_LOGINS", None)
    env.pop("VOICE_HISTORY_HOURS", None)
    log = open(tmp / "server.log", "w")
    srv = subprocess.Popen([str(VOICE / "bin" / "voice-front")], env=env, stdout=log, stderr=subprocess.STDOUT)
    results = {"checks": [], "shots": []}

    def check(name, ok, detail=""):
        results["checks"].append({"name": name, "ok": bool(ok), "detail": detail})
        print(("통과 " if ok else "실패 ") + name + (f" — {detail}" if detail else ""), flush=True)

    def shot(page, name):
        page.screenshot(path=str(out / name))
        results["shots"].append(name)

    def type_text(page, text):
        page.fill("#typeInput", text)
        page.click("#typeSend")

    def connect(page):
        page.click("#talk")
        expect(page.locator(".line.sys", has_text="연결됨").last).to_be_visible(timeout=15000)
        expect(page.locator("#typeInput")).to_be_enabled(timeout=10000)

    def last_bot(page, has_text, timeout=10000):
        try:
            expect(page.locator(".line.bot", has_text=has_text).last).to_be_visible(timeout=timeout)
            return True
        except AssertionError:
            return False

    try:
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                break
            except OSError:
                time.sleep(0.2)
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
            ctx = browser.new_context(viewport={"width": 1280, "height": 800}, color_scheme="light", permissions=["microphone"])
            page = ctx.new_page()
            page.goto(f"http://127.0.0.1:{port}/#k={KEY}")
            expect(page.locator("#who")).to_have_text("접속 키로 들어옴", timeout=10000)
            check("처음 — 앞 대화 없음", page.locator(".line.replay").count() == 0)

            # 1) 대화 두 차례
            connect(page)
            type_text(page, "지금 뭐 돌고 있어?")
            expect(page.locator(".line.me", has_text="지금 뭐 돌고 있어?")).to_be_visible(timeout=10000)
            expect(page.locator(".line.bot").first).to_be_visible(timeout=10000)
            page.wait_for_timeout(800)
            type_text(page, "voice-front 아키텍처 어떻게 됐어?")
            expect(page.locator(".line.doc").first).to_be_visible(timeout=10000)
            page.wait_for_timeout(1200)
            n_before = page.locator(".line:not(.sys)").count()

            # 2) 끊기 → 다시 연결 — 화면 그대로 · 엔진은 앞 대화를 앎
            page.click("#talk")
            expect(page.locator("#talk")).to_have_attribute("aria-pressed", "false", timeout=5000)
            page.wait_for_timeout(800)
            connect(page)
            check("끊었다 다시 연결 — 말풍선 · 카드 그대로", page.locator(".line:not(.sys)").count() >= n_before,
                  f"{n_before} → {page.locator('.line:not(.sys)').count()}")
            type_text(page, "아까 뭐 물어봤지?")
            check("다시 연결 — 엔진이 앞 연결의 마지막 질문을 앎(지시문의 앞 대화 요약)",
                  last_bot(page, "앞 대화에서 「voice-front 아키텍처 어떻게 됐어?」라고 하셨어요"))
            type_text(page, "검수 기다리는 거 있어?")
            page.wait_for_timeout(1500)

            # 3) 새로 고침 — 연결 전에 앞 대화를 다시 그림
            page.reload()
            expect(page.locator("#who")).to_have_text("접속 키로 들어옴", timeout=10000)
            try:
                expect(page.locator(".line.sys.history-mark")).to_be_visible(timeout=8000)
                mark = True
            except AssertionError:
                mark = False
            me = page.locator(".line.me.replay").all_inner_texts()
            check("새로 고침 — 앞 대화(사람 말 · 엔진 말 · 그림 카드)를 다시 그림",
                  mark and any("지금 뭐 돌고 있어?" in t for t in me) and page.locator(".line.doc.replay").count() >= 1
                  and page.locator(".line.bot.replay").count() >= 2, f"사람 말 {len(me)} · 카드 {page.locator('.line.doc.replay').count()}")
            check("새로 고침 — 무대는 닫힌 채 「그림 다시 열기」", page.locator("#stage").is_hidden() and page.locator("#stageReopen").is_visible())
            page.wait_for_timeout(900)  # 표시 줄(「앞 대화 · HH:MM까지」)이 떠오른 뒤
            shot(page, "rs-01-pc-1280-reload-history.png")
            page.click("#stageReopen")
            expect(page.locator("#stage svg")).to_be_visible(timeout=8000)
            check("「그림 다시 열기」 — 앞 대화의 그림을 무대에", page.locator("#stage").is_visible())
            page.click("#stageClose")

            # 4) 다시 연결 — 새로 고침 앞의 마지막 질문을 앎
            connect(page)
            type_text(page, "아까 뭐 물어봤지?")
            check("새로 고침 뒤 연결 — 엔진이 앞 대화를 앎", last_bot(page, "앞 대화에서 「검수 기다리는 거 있어?」라고 하셨어요"))
            shot(page, "rs-02-pc-1280-recall.png")

            # 5) 지우기 — 두 번 눌러야
            page.click("#infoBtn")
            expect(page.locator("#clearHistory")).to_be_visible()
            page.click("#clearHistory")
            expect(page.locator("#clearHistory")).to_have_text("한 번 더 누르면 지워요")
            check("지우기 한 번 — 아직 안 지움", page.locator(".line:not(.sys)").count() > 0)
            shot(page, "rs-03-pc-1280-clear-armed.png")
            page.click("#clearHistory")
            expect(page.locator(".line.sys", has_text="대화를 지웠어요")).to_be_visible(timeout=5000)
            check("지우기 두 번 — 화면이 빔", page.locator(".line:not(.sys)").count() == 0 and page.locator("#stageReopen").is_hidden())
            page.click("h1")
            type_text(page, "아까 뭐 물어봤지?")
            check("지운 뒤 — 엔진도 앞 대화를 잊음", last_bot(page, "앞 대화가 없어요"))
            page.click("#talk")
            page.wait_for_timeout(600)
            page.reload()
            expect(page.locator("#who")).to_have_text("접속 키로 들어옴", timeout=10000)
            page.wait_for_timeout(1500)
            # 지운 뒤 나눈 한 차례(「아까 뭐 물어봤지?」 · 「앞 대화가 없어요.」)만 남음 — 지우기 앞의 것은 없음
            me = page.locator(".line.me.replay").all_inner_texts()
            check("지운 뒤 새로 고침 — 지우기 앞의 대화는 없음", not any("지금 뭐 돌고 있어?" in t or "검수" in t for t in me), str(me))
            files = list((state / "voice" / "conversations").glob("*.jsonl"))
            ok_perm = all(stat.S_IMODE(os.stat(f).st_mode) == 0o600 for f in files)
            no_key = all(KEY not in f.read_text() for f in files)
            check("기록 파일 — 0600 · 접속 키 없음", files and ok_perm and no_key, f"{[f.name for f in files]}")
            ctx.close()
            browser.close()
    except Exception as e:
        check("시험 진행", False, f"{type(e).__name__}: {e}")
        try:
            page.screenshot(path=str(out / "zz-resume-failure.png"), full_page=True)
        except Exception:
            pass
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except subprocess.TimeoutExpired:
            srv.kill()
        log.close()
        shutil.copy(tmp / "server.log", out / "rs-server.log")
        logs = [json.loads(x) for f in (state / "voice" / "log").glob("*.jsonl") for x in f.read_text().splitlines()]
        results["server"] = [{k: r.get(k) for k in ("kind", "turns", "summary_chars")} for r in logs
                             if r.get("kind") in ("session-start", "session-resume", "session-end", "conversation-cleared")]
        results["ok"] = all(c["ok"] for c in results["checks"])
        (out / "rs-result.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))
        print(json.dumps({"ok": results["ok"], "failed": [c["name"] for c in results["checks"] if not c["ok"]]}, ensure_ascii=False, indent=2))
    return 0 if results["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/voice-resume")))
