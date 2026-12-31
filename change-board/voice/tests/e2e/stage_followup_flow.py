"""이어지는 그림 설명 화면 시험(V-1219-08) — 한 번 설명한 뒤 이어서 다른 그림(순서도)을 설명할 때.

되살린 상황: 클래스도 설명 → 사람이 끼어들어 「시퀀스 다이어그램으로」
→ 엔진이 순서도의 요소 id 를 몰라 말로만 풂 → 사람이 무대를 닫음 → 순서도 절을 띄움(무대는 닫힌 채 「그림 다시 열기」만)
→ 「하이라이팅하면서 설명」 → 설명 계획은 돌았지만 무대가 닫혀 있어 강조가 보이지 않음 → 「자 그래 됐어」.

  voice/.venv/bin/python tests/e2e/stage_followup_flow.py <출력 폴더> [--engine fake|openai-realtime --yes]
  (무거운 시험이라 .claude/tools/reclock.sh run voice-stage -- … 로 감싸 돌린다)

흐름(PC 1280 · fake 엔진 · 합성 장부 — 설계 「4. 그림」 절에 흐름도 + 순서도):
 1) 「그림 절 설명해 줘」 → 첫 그림(흐름도) 설명 중에 글로 끼어듦 「그 순서도로 설명해 줘」 → 같은 화면의 둘째 그림(순서도)으로 바뀌어 강조
 2) 사람이 무대를 닫음 → 순서도만 든 절을 띄움(그림이 든 답 — 닫은 대화라 저절로 열지 않음)
 3) 「순서도 짚으면서 설명해 줘」 → 설명은 무대에서 — 닫혀 있어도 열고 그 그림으로 강조
 4) 순서도 설명 중에 오케스트레이터 say --md(흐름도) --steps → 앞 설명은 멈추고 무대 그림 · 강조가 새 것으로 바뀜
 5) 무대를 닫고 「길 안내 흐름을 순서도로 새로 그려 줘」 → 작업 채팅에 그림 요청(want=diagram) → 오케스트레이터 대역이
    say --md(새 순서도) --steps --ref 로 답 → 닫아 둔 무대가 새 그림으로 열리고 단계마다 강조(12-19 두 번째 녹화 요구)
 서버 기록: 끝난 설명마다 끼어든 응답(stray) 0 · 다 한 설명은 어긋남 0. 단계 말이 따로 말풍선으로 겹쳐 뜨지 않음.
확인은 모아서 적고(앞 확인이 틀려도 뒤를 계속 봄) 끝에 하나라도 틀리면 실패 — 고치기 전 · 뒤를 같은 시험으로 비교한다.
"""
import argparse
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

VOICE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(VOICE / "tests"))
sys.path.insert(0, str(VOICE))
from fixtures.fixture_repos import write_repos  # noqa: E402

FIXTURE = VOICE / "tests" / "fixtures" / "state"
KEY = "e2e-key-" + os.urandom(4).hex()
FLOW_MD = """### 음성 앞단 구조

```mermaid
flowchart LR
  PWA["PWA 음성 페이지"] -->|WebRTC| GW["음성 앞단"]
  GW <-->|WebSocket| ENG["OpenAI Realtime"]
  GW --> TOOLS["공장 도구"]
  TOOLS -->|읽기| BOARD["보드 장부"]
```
"""
NEW_MD = """### 길 안내 — 누르면 무엇이 오가나(새로 그림)

```mermaid
sequenceDiagram
  participant P as 사람
  participant W as 노트 앱 웹
  participant S as 노트 앱 서버
  participant A as 지도 앱
  P->>W: 「길 안내」 누름
  W->>S: POST /api/agenda/:id/route
  S-->>W: 목적지 · 앱 링크
  W->>A: 공식 링크로 열기
```
"""
NEW_STEPS = [
    {"say": "사람이 길 안내를 누르면 웹이 서버에 길을 물어요.", "focus": ["P", "W", "S", "msg:1", "msg:2"]},
    {"say": "서버는 목적지와 앱 링크를 돌려줘요.", "focus": ["S", "W", "msg:3"]},
    {"say": "웹은 지도 앱을 공식 링크로 열어요.", "focus": ["W", "A", "msg:4"]},
]
FLOW_STEPS = [
    {"say": "PWA 가 웹RTC 로 음성 앞단에 붙어요.", "focus": ["PWA", "GW", "PWA-->GW"]},
    {"say": "앞단은 엔진과 웹소켓 하나로 말해요.", "focus": ["GW", "ENG", "GW-->ENG"]},
    {"say": "공장 도구가 보드 장부를 읽어요.", "focus": ["TOOLS", "BOARD", "TOOLS-->BOARD"]},
]


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def main(out: Path, engine: str) -> int:
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="voice-stage-v08-"))
    state = tmp / "state"
    shutil.copytree(FIXTURE, state)
    repos = write_repos(tmp / "repos.json")
    port, say_port = free_port(), free_port()
    env = {**os.environ, "CHANGEBOARD_STATE_DIR": str(state), "VOICE_ACCESS_KEY": KEY, "VOICE_LOCAL_ONLY": "0", "VOICE_ENGINE": engine,
           "VOICE_PORT": str(port), "VOICE_SAY_PORT": str(say_port), "CHANGEBOARD_REPOS": str(repos),
           "VOICE_FAKE_CPS": os.environ.get("VOICE_FAKE_CPS", "10")}
    env["VOICE_DEFAULT_MODE"] = "realtime"  # 실시간 대화 화면 시험(local-dictation 뒤 처음 기본은 음성 입력)
    env.pop("VOICE_ALLOWED_LOGINS", None)
    log = open(tmp / "server.log", "w")
    srv = subprocess.Popen([str(VOICE / "bin" / "voice-front")], env=env, stdout=log, stderr=subprocess.STDOUT)
    strict = engine == "fake"  # 실제 엔진은 단계 수 · 고른 그림을 엔진이 정함 — 수치만 적음
    results = {"engine": engine, "shots": [], "checks": [], "plans": {}}

    def check(name, ok, detail=""):
        results["checks"].append({"name": name, "ok": bool(ok), "detail": detail})
        print(("통과 " if ok else "실패 ") + name + (f" — {detail}" if detail else ""), flush=True)

    def shot(page, name):
        page.screenshot(path=str(out / name))
        results["shots"].append(name)

    def stats(page):
        return page.evaluate("() => window.__stage.stats()")

    def type_text(page, text):
        page.fill("#typeInput", text)
        page.click("#typeSend")

    def svg_kind(page):
        return page.evaluate("() => (document.querySelector('#stage svg') || {getAttribute: () => ''}).getAttribute('aria-roledescription') || ''")

    def wait_plan(page, prev_id, timeout=40):
        """새 설명 계획(앞 계획과 다른 id)이 화면에 올 때까지."""
        end = time.time() + timeout
        while time.time() < end:
            st = stats(page)
            if st["plan"] and st["plan"]["id"] != prev_id:
                return st["plan"]["id"]
            page.wait_for_timeout(80)
        return None

    def follow(page, label, plan_id, until_step=None, shots_at=()):
        """그 계획의 단계마다: 무대가 열렸는지 · 그림 종류 · 강조 요소 수 · 찾지 못한 id. until_step 이면 그 단계에서 멈춤."""
        rows, seen = [], []
        deadline = time.time() + 90
        while time.time() < deadline:
            st = stats(page)
            if not st["plan"] or st["plan"]["id"] != plan_id:
                break
            i = st["step"]
            if i >= 0 and (not seen or seen[-1] != i):
                page.wait_for_timeout(150)
                st = stats(page)
                seen.append(i)
                s = st["steps"][i]
                rows.append({"step": i, "open": st["open"], "kind": svg_kind(page), "on": st["on"],
                             "missing": s["missing"], "found": s["found"], "lagMs": s["lagMs"]})
                if i in shots_at:
                    page.wait_for_timeout(700)
                    shot(page, f"v08-{label}-step{i + 1}.png")
                if until_step is not None and i >= until_step:
                    break
            if st["plan"]["ended"]:
                break
            page.wait_for_timeout(60)
        st = stats(page)
        same = st["plan"] and st["plan"]["id"] == plan_id
        info = {"plan": plan_id, "seen": seen, "rows": rows, "ended": st["plan"]["ended"] if same else "(바뀜)",
                "mismatches": st["mismatches"] if same else None, "n": st["plan"]["n"] if same else None}
        results["plans"][label] = info
        return info

    def settle(page, timeout=25):
        """실제 엔진: 엔진이 하던 말(연결 첫마디 인사 · 앞 답)이 끝나 「듣는 중」이 될 때까지 — 사람처럼 답을 듣고 다음 말을 한다.
        fake 는 말이 곧바로 끝나 기다릴 것이 없다."""
        if strict:
            return
        end = time.time() + timeout
        quiet = 0
        while time.time() < end and quiet < 6:
            busy = page.evaluate("() => document.getElementById('state').dataset.state === 'speaking'")
            quiet = 0 if busy else quiet + 1
            page.wait_for_timeout(250)

    def plan_ok(info, kind, n=None):
        rows = info["rows"]
        good = bool(rows) and all(r["open"] and r["kind"] == kind and r["on"] > 0 and not r["missing"] for r in rows)
        order = info["seen"] == list(range(len(info["seen"]))) and (n is None or len(info["seen"]) == n)
        return good and order and info["ended"] == "done" and info["mismatches"] == 0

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
            page.click("#talk")
            expect(page.locator(".line.sys", has_text="연결됨")).to_be_visible(timeout=15000)
            if not strict:  # 실제 엔진은 연결 첫마디로 인사한다 — 인사를 들은 뒤 묻는다(측정 틀과 같음)
                expect(page.locator(".line.bot").first).to_be_visible(timeout=15000)
                settle(page)

            # 1) 같은 화면의 다른 그림 — 흐름도 설명 중에 「그 순서도로」
            type_text(page, "voice-front 그림 절 설명해 줘")
            p1 = wait_plan(page, None)
            info1 = follow(page, "p1-flow", p1, until_step=1)
            check("첫 설명(흐름도) — 무대가 저절로 열리고 강조", info1["rows"] and all(r["open"] and r["kind"] == "flowchart" and r["on"] > 0 for r in info1["rows"]),
                  json.dumps(info1["rows"], ensure_ascii=False))
            type_text(page, "그 순서도로 설명해 줘")
            p2 = wait_plan(page, p1)
            check("끼어든 뒤 새 설명 계획이 옴", p2 is not None, str(p2))
            info2 = follow(page, "p2-seq-same-screen", p2, shots_at=(1,)) if p2 else {"rows": [], "seen": [], "ended": None, "mismatches": None}
            check("같은 화면의 둘째 그림(순서도)으로 무대가 바뀌고 단계마다 강조(찾지 못한 id 0)",
                  plan_ok(info2, "sequence", 3 if strict else None), json.dumps(info2, ensure_ascii=False)[:600])

            # 2) 사람이 무대를 닫음 → 순서도만 든 절(그림이 든 답) — 닫은 대화라 저절로 열지 않음(그대로)
            settle(page)
            if page.locator("#stage").is_visible():
                page.click("#stageClose")
            expect(page.locator("#stage")).to_be_hidden()
            n_docs = page.locator(".line.doc").count()
            before = stats(page)["plan"]["id"] if stats(page)["plan"] else None
            type_text(page, "voice-front 말 한 차례 그림 띄워 줘")
            # fake 는 문서만 띄운다. 실제 엔진은 문서를 다시 띄우거나, 이미 화면에 있는 그 그림으로 곧바로 설명할 수 있다(12-19 실측)
            got = None
            for _ in range(150):
                if page.locator(".line.doc").count() > n_docs:
                    got = "doc"
                if stats(page)["plan"] and stats(page)["plan"]["id"] != before:
                    got = "plan"
                    break
                if got == "doc" and strict:
                    break
                page.wait_for_timeout(100 if strict else 200)
            page.wait_for_timeout(800)
            if got == "plan":
                check("닫은 뒤 그림을 청함 — 엔진이 곧바로 설명 계획 → 닫혀 있던 무대가 열림", page.locator("#stage").is_visible(), "실제 엔진 갈래")
                follow(page, "p2b-direct-explain", stats(page)["plan"]["id"])
                settle(page)
                page.click("#stageClose")
            else:
                check("닫은 뒤 그림이 든 답 — 무대는 닫힌 채 「그림 다시 열기」만", got == "doc" and page.locator("#stage").is_hidden()
                      and page.locator("#stageReopen").is_visible(), str(got))
                shot(page, "v08-closed-reopen.png")
            settle(page)

            # 3) 「짚으면서 설명」 — 설명은 무대에서(닫혀 있어도 연다)
            expect(page.locator("#stage")).to_be_hidden()
            type_text(page, "순서도 짚으면서 설명해 줘")
            p3 = wait_plan(page, stats(page)["plan"]["id"] if stats(page)["plan"] else None)
            check("닫힌 뒤 새 설명 계획이 옴", p3 is not None, str(p3))
            info3 = follow(page, "p3-seq-after-close", p3, shots_at=(1,)) if p3 else {"rows": [], "seen": [], "ended": None, "mismatches": None}
            check("무대를 닫은 뒤의 설명 — 무대가 다시 열리고 순서도의 참여자 · 메시지를 단계마다 강조",
                  plan_ok(info3, "sequence", 4 if strict else None), json.dumps(info3, ensure_ascii=False)[:600])

            # 4) 설명 중에 오케스트레이터 say --md(흐름도) --steps — 앞 설명은 멈추고 무대 그림 · 강조가 새 것으로
            settle(page)
            if strict:
                type_text(page, "순서도 짚으면서 설명해 줘")
                p4 = wait_plan(page, p3)
                follow(page, "p4-seq-cut", p4, until_step=1)
                steps_file = tmp / "steps.json"
                steps_file.write_text(json.dumps(FLOW_STEPS, ensure_ascii=False), encoding="utf-8")
                r = subprocess.run([str(VOICE / "bin" / "say"), "--md", "-", "--steps", str(steps_file), "--ref", "V-1219-08", "--urgent"],
                                   env=env, input=FLOW_MD.encode(), capture_output=True)
                check("say --md --steps 받음", r.returncode == 0, r.stderr.decode()[-300:])
                p5 = wait_plan(page, p4)
                info5 = follow(page, "p5-say-flow", p5, shots_at=(0,)) if p5 else {"rows": [], "seen": [], "ended": None, "mismatches": None}
                check("설명 중 새 설명 — 무대 그림이 흐름도로 바뀌고 처음 단계부터 강조", plan_ok(info5, "flowchart", 3),
                      json.dumps(info5, ensure_ascii=False)[:600])
                stale = page.evaluate("(id) => [...document.querySelectorAll('.line.explain')].filter(li => li.dataset.plan !== id && li.querySelector('.steps li.now')).length", p5)
                check("앞 설명 말풍선에 「지금 단계」 표시가 남지 않음", stale == 0, f"남은 것 {stale}")

            # 5) 새 그림 그리기 — 사람이 무대를 닫은 뒤 「새로 그려 줘」 → 작업 채팅(오케스트레이터)이 그림 + 단계(say --md --steps)로 답
            settle(page)
            if page.locator("#stage").is_visible():
                page.click("#stageClose")
            prev = stats(page)["plan"]["id"] if stats(page)["plan"] else None
            type_text(page, "길 안내 흐름을 순서도로 새로 그려 줘")
            asked = None
            for _ in range(150):
                rows = [json.loads(x) for x in (state / "voice-inbox.jsonl").read_text().splitlines()] if (state / "voice-inbox.jsonl").exists() else []
                asked = next((r for r in reversed(rows) if r.get("want") == "diagram"), None)
                if asked:
                    break
                page.wait_for_timeout(100)
            check("새 그림 요청 — 작업 채팅으로 넘김(want=diagram · 「[그림 요청]」)", asked is not None and asked["text"].startswith("[그림 요청]"),
                  json.dumps(asked, ensure_ascii=False) if asked else "없음")
            if strict:
                expect(page.locator(".line.bot", has_text="그려 볼게요").last).to_be_visible(timeout=10000)
            if asked:
                steps_file = tmp / "new-steps.json"
                steps_file.write_text(json.dumps(NEW_STEPS, ensure_ascii=False), encoding="utf-8")
                r = subprocess.run([str(VOICE / "bin" / "say"), "작업 중인 채팅에서 그렸어요. 길 안내 흐름을 단계별로 설명할게요", "--md", "-",
                                    "--steps", str(steps_file), "--ref", asked["id"]], env=env, input=NEW_MD.encode(), capture_output=True)
                check("오케스트레이터 답(say --md --steps) 받음", r.returncode == 0, r.stderr.decode()[-300:])
                p6 = wait_plan(page, prev, timeout=60)
                info6 = follow(page, "p6-new-diagram", p6, shots_at=(1,)) if p6 else {"rows": [], "seen": [], "ended": None, "mismatches": None}
                title = page.locator("#stageTitle").inner_text()
                check("새 그림 — 닫아 둔 무대가 새 순서도로 열리고 단계마다 강조", plan_ok(info6, "sequence", 3) and "새로 그림" in title,
                      json.dumps(info6, ensure_ascii=False)[:500] + f" · 제목 {title}")

            # 단계 말이 보통 말풍선으로 겹쳐 뜨지 않음(설명 말풍선에만)
            says = page.evaluate("() => [...document.querySelectorAll('.line.explain .steps li')].map(li => li.textContent.replace(/^\\d+/, '').trim())")
            dup = page.evaluate("(says) => [...document.querySelectorAll('.line.bot:not(.explain) .text')].filter(t => says.includes(t.textContent.trim())).length", says)
            check("단계 말이 따로 말풍선으로 겹쳐 뜨지 않음", dup == 0, f"겹친 말풍선 {dup}")
            ctx.close()
            browser.close()
    except Exception as e:
        check("시험 진행", False, f"{type(e).__name__}: {e}")
        try:
            page.screenshot(path=str(out / "zz-v08-failure.png"), full_page=True)
        except Exception:
            pass
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except subprocess.TimeoutExpired:
            srv.kill()
        log.close()
        shutil.copy(tmp / "server.log", out / "v08-server.log")
        logs = [json.loads(x) for f in (state / "voice" / "log").glob("*.jsonl") for x in f.read_text().splitlines()]
        ends = [{k: r.get(k) for k in ("plan", "source", "reason", "steps", "spoken", "stray", "mismatch", "no_speech", "text_off")}
                for r in logs if r.get("kind") == "explain-end"]
        results["server"] = ends
        if ends:
            check("서버 기록 — 끼어든 응답(stray) 0", all(e["stray"] == 0 for e in ends), json.dumps(ends, ensure_ascii=False))
            check("서버 기록 — 다 한 설명은 어긋남 0", all(e["mismatch"] == 0 for e in ends if e["reason"] == "done"))
            if strict:
                check("서버 기록 — 끝난 까닭 차례(끼어듦 · 다 함 · 다 함 · 알림 · 다 함 · 다 함)",
                      [e["reason"] for e in ends] == ["interrupted", "done", "done", "notice", "done", "done"], str([e["reason"] for e in ends]))
        results["ok"] = all(c["ok"] for c in results["checks"])
        (out / "v08-result.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))
        print(json.dumps({"ok": results["ok"], "failed": [c["name"] for c in results["checks"] if not c["ok"]]}, ensure_ascii=False, indent=2))
    return 0 if results["ok"] else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default="/tmp/voice-stage-v08")
    ap.add_argument("--engine", default="fake", choices=["fake", "openai-realtime"])
    ap.add_argument("--yes", action="store_true", help="유료 엔진(openai-realtime)으로 돌림")
    a = ap.parse_args()
    if a.engine != "fake" and not a.yes:
        sys.exit("유료 엔진은 --yes 가 있어야 돕니다")
    sys.exit(main(Path(a.out), a.engine))
