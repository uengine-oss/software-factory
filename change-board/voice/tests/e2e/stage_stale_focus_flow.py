"""무대 — 다른 그림의 설명 자막 · 흐림이 남음 · 오케스트레이터가 띄운 그림을 짚지 못함(2026-12-20 06:02 녹화 재현).

녹화(12초): 무대에 오케스트레이터 `say --md` 로 온 V-1220-01 답 그림(습관 저장 흐름도)이 떴다. 그런데 아래 자막 · 단계 점은
그 전 대화의 터널 클래스도 설명(「2/3 Tunnel은 … TunnelSettings … RemoteGate …」)에 머물렀고, 노드가 모두 흐렸다.
사람이 무대의 노드를 눌러 「그림의 「승인 카드 다음부터 묻지 않기」 부분 설명해 줘」를 보냈다. AI CTO 는
「그 부분이 들어 있는 그림부터 찾아볼게요」만 하고 짚지 못했다.

  voice/.venv/bin/python tests/e2e/stage_stale_focus_flow.py <출력 폴더>
  (무거운 시험이라 .claude/tools/reclock.sh run voice-stage -- … 로 감싸 돌린다)

흐름(fake 엔진 · 합성 장부 · 실시간 대화 — 사진은 PC 1280 · 휴대폰 390 · 390 밤):
 1) 그림 A(설계 「구조」 흐름도) 설명이 끝난 뒤 사람이 단계 점 2 를 눌러 그 단계를 다시 본다(녹화 앞의 상태).
 2) 오케스트레이터 `say "<말>" --md <그림 B 본문> --ref V-1220-01`(단계 없음) → 무대가 B 로 바뀐다.
    확인: A 의 점 · 자막 · 계획이 없고, 흐린 요소가 0 이다.
 3) 무대의 B 노드 「승인 카드 다음부터 묻지 않기」(A1)를 누른다 → 「그림의 「…」 부분 설명해 줘」
    → (대본 = 모델의 판단) explain_diagram(diagram 0, A1 …).
    확인: 계획의 그림이 B 이고, 1단계에 A1 이 강조되며, 자막이 B 의 1단계 · 「1 / 2」이다. 찾지 못한 id 는 0,
    끝나면 흐린 요소가 0 이다.
 4) (1280) `say --steps` 로 본문 없이 무대의 B 를 설명하는데, 한 단계의 요소(Tunnel · RemoteGate)가 B 에 없다.
    → 그 단계는 아무것도 흐리게 하지 않는다. 서버 기록 explain-notes 에 「그림에 없는 요소 Tunnel, RemoteGate」가 남는다.
 5) (1280) 그림 A 설명 2단계 중에 급한 본문(다른 그림 C)이 온다 → 앞 설명은 notice 로 멈추고, 무대는 C 이며 점 · 흐림이 없다.
 6) (1280) 그림 A 설명 → 점 3 으로 다시 봄 → 「칸반 보여 줘」(보드 보기 — BoardStage) → 보드에 A 의 점 · 자막 · 흐림이 없다
    (전체 화면 change 의 화면 시험이 찾은 같은 뿌리 — 다시 본 단계가 보드 카드에 입혀져 카드가 흐렸음).
 7) (1280) 보드 설명(1단계는 보드에 없는 id) → 1단계는 흐림 없음 · 2단계는 그 칸 강조 → 점으로 다시 봄 → 오케스트레이터가 그림 B →
    무대는 B 이고 보드 계획의 점 · 자막 · 흐림이 없다.
 서버 기록: V-1220-01 알림이 엔진에 그림 목록(diagrams 1)과 함께 들어감(say 줄의 diagrams).
fake 엔진은 대본대로 explain_diagram 을 부르므로 「엔진이 그림을 고르는가」는 이 시험이 아니라 측정 틀
(bench/stage_focus_case.py — 실제 엔진)과 pytest(알림에 그림 목록이 실리는지)가 본다.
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
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

VOICE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(VOICE / "tests"))
sys.path.insert(0, str(VOICE))
from fixtures.fixture_repos import write_repos  # noqa: E402
from voicefront.fake import DEFAULT_SCRIPT  # noqa: E402

FIXTURE = VOICE / "tests" / "fixtures" / "state"
KEY = "e2e-key-" + os.urandom(4).hex()
ASK_A = "voice-front 구조 그림으로 설명해 줘"  # 그림 A — 합성 설계 「구조」 흐름도(4단계, 기본 대본)
B_SAY = "습관은 네 곳에 나뉘어 있고, 「왜」를 담는 칸은 없어요. 화면에 표와 그림으로 정리해 뒀어요."
B_MD = """## 습관 저장 구조(합성 — 녹화의 V-1220-01 답과 같은 꼴)

| 종류 | 저장 |
|---|---|
| 후행 습관 | 습관 행 |
| 지우기 승인 기억 | browser_allows irreversible |

```mermaid
flowchart LR
  T1["채팅 턴 끝"] --> F1["후행 습관 배우기"]
  F1 --> S1[("습관 행")]
  S1 --> C1["결과물 뒤 카드"]
  W1["브라우저 작업 완료"] --> J1["습관 판정"]
  J1 -->|"자기 프로젝트"| S2[("프로젝트 원칙")]
  J1 -->|"그 밖의 방"| S3[("browser_allows habit")]
  A1["승인 카드 다음부터 묻지 않기"] --> S4[("browser_allows irreversible")]
  S2 --> R1["다음 브라우저 작업"]
  S3 --> R1
  S4 --> R2["지우기 의도 판정 by_approval"]
```
"""
B_STEPS = [
    {"say": "승인 카드에서 「다음부터 묻지 않기」를 고르면 그 사이트의 지우기 승인이 기억돼요.", "focus": ["A1", "S4", "A1-->S4"]},
    {"say": "그 기억은 다음 지우기 의도 판정에서 승인으로 쓰여요.", "focus": ["S4", "R2", "S4-->R2"]},
]
BAD_STEPS = [  # 녹화의 자막(터널 클래스도)처럼 B 에 없는 요소만 짚는 단계 + B 의 단계
    {"say": "터널은 설정과 외부 전용 서버를 감싸요.", "focus": ["Tunnel", "TunnelSettings", "RemoteGate"]},
    {"say": "지우기 승인 기억은 이 칸에 남아요.", "focus": ["S4"]},
]
KANBAN_STEPS = [
    {"say": "이 단계가 짚는 카드는 지금 보드에 없어요.", "focus": ["card:없는/카드"]},
    {"say": "검수 대기 칸의 카드가 Accept 를 기다려요.", "focus": ["col:검수 대기"]},
]
C_MD = """### 길 안내(합성)

```mermaid
sequenceDiagram
  participant P as 사람
  participant W as 노트 앱 웹
  P->>W: 길 안내 누름
  W-->>P: 지도 앱 열기
```
"""


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def main(out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="voice-stale-focus-"))
    state = tmp / "state"
    shutil.copytree(FIXTURE, state)
    repos = write_repos(tmp / "repos.json")
    script = tmp / "script.json"
    script_data = dict(DEFAULT_SCRIPT)
    script_data.update({  # 보드 보기(board-embed) — 대본은 모델의 판단 대역
        "칸반 보여 줘": {"call": "show_board", "args": {"view": "kanban"}},
        "칸반 짚으면서 설명해 줘": {"call": "explain_diagram", "args": {"diagram": 0, "title": "칸반 짚어 보기", "steps": KANBAN_STEPS}},
    })
    script.write_text(json.dumps(script_data, ensure_ascii=False), encoding="utf-8")
    port, say_port = free_port(), free_port()
    env = {**os.environ, "CHANGEBOARD_STATE_DIR": str(state), "VOICE_ACCESS_KEY": KEY, "VOICE_LOCAL_ONLY": "0", "VOICE_ENGINE": "fake",
           "VOICE_PORT": str(port), "VOICE_SAY_PORT": str(say_port), "CHANGEBOARD_REPOS": str(repos),
           "VOICE_FAKE_SCRIPT": str(script), "VOICE_FAKE_CPS": os.environ.get("VOICE_FAKE_CPS", "10"),
           "VOICE_DEFAULT_MODE": "realtime"}  # 실시간 대화(녹화의 방식) — local-dictation 뒤 처음 기본은 음성 입력
    env.pop("VOICE_ALLOWED_LOGINS", None)
    log = open(tmp / "server.log", "w")
    srv = subprocess.Popen([str(VOICE / "bin" / "voice-front")], env=env, stdout=log, stderr=subprocess.STDOUT)
    results = {"shots": [], "checks": [], "runs": {}}

    def check(name, ok, detail=""):
        results["checks"].append({"name": name, "ok": bool(ok), "detail": detail})
        print(("통과 " if ok else "실패 ") + name + (f" — {detail}" if detail else ""), flush=True)

    def shot(page, name):
        page.screenshot(path=str(out / name))
        results["shots"].append(name)

    def say(*args, md: str | None = None):
        r = subprocess.run([str(VOICE / "bin" / "say"), *args, *(["--md", "-"] if md else [])], env=env,
                           input=(md or "").encode(), capture_output=True)
        return r.returncode, r.stderr.decode()[-300:]

    def clear_history():
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/history", method="DELETE", headers={"X-Voice-Key": KEY})
        urllib.request.urlopen(req, timeout=5).read()

    def stats(page):
        return page.evaluate("() => window.__stage.stats()")

    def look(page):
        """무대에 남은 것 — 계획 · 점 · 자막 · 흐린 요소 · 강조 노드 · 지금 그림."""
        return page.evaluate("""() => {
          const s = window.__stage, svg = document.querySelector('#stage svg');
          return { plan: s.plan ? s.plan.id : null, ended: s.plan ? (s.plan.ended || null) : null,
                   dots: document.querySelectorAll('#stageSteps .stage-dot').length,
                   caption: document.getElementById('stageCaption').textContent,
                   step: document.getElementById('stageCaption').dataset.step || '',
                   dim: [...document.querySelectorAll('#stage svg g.node, #stage svg g.cluster, #stage svg g.edgeLabel, #stage svg .edgePath, #stage svg g.message, #stage svg text.messageText')].filter(e => parseFloat(getComputedStyle(e).opacity) < 1).length,
                   spot: !!(svg && svg.classList.contains('vf-spot')),
                   on: [...document.querySelectorAll('#stage svg g.node.vf-on')].map(g => g.getAttribute('data-id')),
                   hasA1: !!document.querySelector('#stage svg g.node[data-id="A1"]'),
                   kind: svg ? (svg.getAttribute('aria-roledescription') || '') : '',
                   open: !document.getElementById('stage').hidden };
        }""")

    def look_any(page):
        """그림이든 보드든 — 무대의 계획 · 점 · 자막 · 흐림 · 강조."""
        return page.evaluate("""() => { const s = window.__stage;
          return { plan: s.plan ? s.plan.id : null, dots: document.querySelectorAll('#stageSteps .stage-dot').length,
                   caption: document.getElementById('stageCaption').textContent, badge: document.getElementById('stageCaption').dataset.step || '',
                   dim: [...document.querySelectorAll('#stage svg g.node, #stage svg g.cluster, #stage svg g.edgeLabel, #stage svg .edgePath, #stage svg g.message, #stage svg text.messageText')].filter(e => parseFloat(getComputedStyle(e).opacity) < 1).length + [...document.querySelectorAll('#stage .bv .bv-u')].filter(e => parseFloat(getComputedStyle(e).opacity) < 1).length, spot: !!document.querySelector('#stage .vf-spot'),
                   on: document.querySelectorAll('#stage .vf-on').length + (s.stats().board ? window.frames.stage.document.querySelectorAll('.cb-mark').length : 0), board: !!s.stats().board,
                   a1: !!document.querySelector('#stage svg g.node[data-id="A1"]') }; }""")

    def type_text(page, text):
        page.fill("#typeInput", text)
        page.click("#typeSend")

    def wait_plan(page, prev_id, timeout=40):
        end = time.time() + timeout
        while time.time() < end:
            st = stats(page)
            if st["plan"] and st["plan"]["id"] != prev_id:
                return st["plan"]["id"]
            page.wait_for_timeout(80)
        return None

    def wait_step(page, plan_id, i, timeout=30):
        """그 계획의 i 단계가 화면에 입혀질 때까지(입힌 뒤 한 박자)."""
        end = time.time() + timeout
        while time.time() < end:
            st = stats(page)
            if st["plan"] and st["plan"]["id"] == plan_id and st["step"] == i and st["steps"][i]["applied"]:
                page.wait_for_timeout(250)
                return stats(page)
            page.wait_for_timeout(60)
        return None

    def wait_end(page, plan_id, timeout=60):
        end = time.time() + timeout
        while time.time() < end:
            st = stats(page)
            if not st["plan"] or st["plan"]["id"] != plan_id or st["plan"]["ended"]:
                page.wait_for_timeout(300)
                return st["plan"]["ended"] if st["plan"] and st["plan"]["id"] == plan_id else "(바뀜)"
            page.wait_for_timeout(80)
        return None

    def node_ask(page, nid):
        """무대의 노드를 누르면 화면이 보낼 글(stage.js onAsk — 「그림의 「<이름표>」 부분 설명해 줘」)."""
        hit = page.evaluate("(id) => window.__stage.spot.nodeAt(document.querySelector(`#stage svg g.node[data-id=\"${id}\"]`))", nid)
        return f"그림의 「{(hit or {}).get('label') or nid}」 부분 설명해 줘"

    def run(browser, label, viewport, dark=False, full=False):
        info = {}
        results["runs"][label] = info
        clear_history()
        mobile = viewport["width"] < 600
        ctx = browser.new_context(viewport=viewport, device_scale_factor=2 if mobile else 1,
                                  color_scheme="dark" if dark else "light", permissions=["microphone"])
        page = ctx.new_page()
        page.goto(f"http://127.0.0.1:{port}/#k={KEY}")
        expect(page.locator("#who")).to_have_text("접속 키로 들어옴", timeout=10000)
        page.click("#talk")
        expect(page.locator(".line.sys", has_text="연결됨")).to_be_visible(timeout=15000)

        # 1) 그림 A 설명 → 끝난 뒤 점 2 로 그 단계를 다시 봄(녹화 앞의 상태 — 자막 「2 / n …」)
        type_text(page, ASK_A)
        pa = wait_plan(page, None)
        ended = wait_end(page, pa) if pa else None
        check(f"[{label}] 1) 그림 A 설명이 끝남", ended == "done", str(ended))
        page.locator("#stageSteps .stage-dot").nth(1).click()
        page.wait_for_timeout(700)
        a = look(page)
        info["a_review"] = a
        check(f"[{label}] 1) 점 2 로 A 의 2단계를 다시 봄(녹화 앞의 상태)", a["step"].startswith("2 /") and a["on"], json.dumps(a, ensure_ascii=False))
        shot(page, f"{label}-01-a-review-step2.png")

        # 2) 오케스트레이터 say --md(그림 B) — 단계 없음
        rc, err = say(B_SAY, "--ref", "V-1220-01", md=B_MD)
        check(f"[{label}] 2) say --md(그림 B) 받음", rc == 0, err)
        try:
            page.wait_for_selector('#stage svg g.node[data-id="A1"]', timeout=20000)
        except Exception:
            pass
        page.wait_for_timeout(900)
        b = look(page)
        info["b_arrived"] = b
        check(f"[{label}] 2) 무대가 그림 B 로 바뀜", b["open"] and b["hasA1"], json.dumps(b, ensure_ascii=False))
        check(f"[{label}] 2) 앞 그림의 설명 계획 · 점 · 자막이 남지 않음", b["plan"] is None and b["dots"] == 0 and not b["caption"] and not b["step"],
              json.dumps({k: b[k] for k in ("plan", "dots", "caption", "step")}, ensure_ascii=False))
        check(f"[{label}] 2) 흐린 요소 0(녹화: 노드가 모두 흐림)", b["dim"] == 0 and not b["spot"], f"흐린 요소 {b['dim']} · vf-spot {b['spot']}")
        shot(page, f"{label}-02-b-arrived.png")

        # 3) 무대의 노드를 눌러 「그림의 「…」 부분 설명해 줘」 — 대본(모델의 판단)이 B 의 A1 을 짚는 계획을 냄
        ask = node_ask(page, "A1")
        script_data[ask] = {"call": "explain_diagram", "args": {"title": "지우기 승인 기억", "diagram": 0, "steps": B_STEPS}}
        script.write_text(json.dumps(script_data, ensure_ascii=False), encoding="utf-8")
        info["ask"] = ask
        before = stats(page)["plan"]
        page.locator('#stage svg g.node[data-id="A1"]').click()
        pb = wait_plan(page, before["id"] if before else None)
        check(f"[{label}] 3) 노드를 누르자 B 의 설명 계획이 옴", pb is not None, ask)
        st = wait_step(page, pb, 0) if pb else None
        b1 = look(page)
        info["b_step1"] = {**b1, "missing": st["steps"][0]["missing"] if st else None}
        check(f"[{label}] 3) B 의 1단계 — A1 강조 · 자막이 B 의 1단계 · 1 / 2",
              st is not None and "A1" in b1["on"] and b1["caption"] == B_STEPS[0]["say"] and b1["step"] == "1 / 2" and b1["dots"] == 2,
              json.dumps(info["b_step1"], ensure_ascii=False))
        check(f"[{label}] 3) 찾지 못한 id 0", st is not None and not st["steps"][0]["missing"], str(st and st["steps"][0]["missing"]))
        page.wait_for_timeout(500)
        shot(page, f"{label}-03-b-step1-a1.png")
        ended = wait_end(page, pb) if pb else None
        e = look(page)
        check(f"[{label}] 3) B 설명이 끝나면 흐린 요소 0", ended == "done" and e["dim"] == 0 and not e["spot"], f"{ended} · 흐림 {e['dim']}")

        if full:
            # 4) 본문 없는 say --steps — 한 단계의 요소가 B 에 없음 → 그 단계는 흐리게 하지 않음
            prev = stats(page)["plan"]["id"]
            rc, err = say("그림에서 두 곳을 더 짚어 볼게요", "--steps", json.dumps(BAD_STEPS, ensure_ascii=False), "--ref", "V-1220-01")
            check("[pc] 4) say --steps(본문 없음) 받음", rc == 0, err)
            pu = wait_plan(page, prev)
            s0 = wait_step(page, pu, 0) if pu else None
            u = look(page)
            info["unfound_step"] = {**u, "focus": s0["steps"][0]["focus"] if s0 else None}
            check("[pc] 4) 요소를 하나도 못 찾은 단계 — 흐리게 하지 않음 · 자막은 그 단계",
                  s0 is not None and u["dim"] == 0 and not u["spot"] and u["caption"] == BAD_STEPS[0]["say"],
                  json.dumps(info["unfound_step"], ensure_ascii=False))
            shot(page, f"{label}-04-unfound-no-dim.png")
            s1 = wait_step(page, pu, 1) if pu else None
            u1 = look(page)
            check("[pc] 4) 다음 단계(B 의 S4)는 평소처럼 강조", s1 is not None and "S4" in u1["on"], json.dumps(u1["on"]))
            wait_end(page, pu)

            # 5) 그림 A 설명 2단계 중에 급한 본문(다른 그림 C) — 앞 설명은 멈추고 무대는 C · 점 · 흐림 없음
            prev = stats(page)["plan"]["id"]
            type_text(page, ASK_A)
            pa2 = wait_plan(page, prev)
            mid = wait_step(page, pa2, 1) if pa2 else None
            check("[pc] 5) 그림 A 설명 2단계", mid is not None, str(pa2))
            rc, err = say("운영 배포가 끝났어요", "--urgent", "--ref", "V-1220-09", md=C_MD)
            check("[pc] 5) 급한 say --md(그림 C) 받음", rc == 0, err)
            try:
                page.wait_for_selector("#stage svg[aria-roledescription='sequence']", timeout=20000)
            except Exception:
                pass
            page.wait_for_timeout(1200)
            c = look(page)
            info["c_urgent"] = c
            check("[pc] 5) 설명 중 급한 본문 — 무대는 C, A 의 점 · 자막 · 흐림 없음",
                  c["kind"] == "sequence" and c["dots"] == 0 and not c["step"] and c["dim"] == 0 and c["plan"] is None,
                  json.dumps(c, ensure_ascii=False))
            shot(page, f"{label}-05-urgent-other-diagram.png")

            # 6) 그림 설명 → 점으로 다시 봄 → 「칸반 보여 줘」 — 보드에 앞 계획이 남지 않음
            prev = stats(page)["plan"]["id"] if stats(page)["plan"] else None
            type_text(page, ASK_A)
            pa3 = wait_plan(page, prev)
            wait_end(page, pa3) if pa3 else None
            page.locator("#stageSteps .stage-dot").nth(2).click()
            page.wait_for_timeout(600)
            pre = look_any(page)
            check("[pc] 6) 그림 A 의 3단계를 점으로 다시 봄", pre["badge"].startswith("3 /") and pre["on"] and pre["dim"] == 0, json.dumps(pre, ensure_ascii=False))
            type_text(page, "칸반 보여 줘")
            try:
                page.wait_for_function("() => window.__stage.stats().board && window.frames.stage.__cb.state.readOk", timeout=20000)
            except Exception:
                pass
            page.wait_for_timeout(900)
            kb = look_any(page)
            info["kanban_after_a"] = kb
            check("[pc] 6) 「칸반 보여 줘」 — 보드에 앞 계획의 점 · 자막 · 흐림이 없음",
                  kb["board"] and kb["plan"] is None and kb["dots"] == 0 and not kb["caption"] and not kb["badge"] and kb["dim"] == 0 and not kb["spot"],
                  json.dumps(kb, ensure_ascii=False))
            shot(page, f"{label}-06-a-then-kanban.png")

            # 7) 보드 설명(1단계는 보드에 없는 id) → 다시 봄 → 오케스트레이터 그림 B — 그림에 보드 계획이 남지 않음
            type_text(page, "칸반 짚으면서 설명해 줘")
            pk = wait_plan(page, None)
            k0 = wait_step(page, pk, 0) if pk else None
            b0 = look_any(page)
            check("[pc] 7) 보드 1단계(보드에 없는 id) — 흐리게 하지 않음 · 자막은 그 단계",
                  k0 is not None and b0["board"] and b0["dim"] == 0 and not b0["spot"] and b0["caption"] == KANBAN_STEPS[0]["say"],
                  json.dumps(b0, ensure_ascii=False))
            k1 = wait_step(page, pk, 1) if pk else None
            b1 = look_any(page)
            check("[pc] 7) 보드 2단계 — 검수 대기 칸 강조(나머지는 흐리지 않음)", k1 is not None and b1["on"] > 0 and b1["dim"] == 0, json.dumps(b1, ensure_ascii=False))
            shot(page, f"{label}-07-kanban-explain-step2.png")
            wait_end(page, pk) if pk else None
            page.locator("#stageSteps .stage-dot").nth(1).click()
            page.wait_for_timeout(600)
            rc, err = say(B_SAY, "--ref", "V-1220-01", md=B_MD)
            try:
                page.wait_for_selector('#stage svg g.node[data-id="A1"]', timeout=20000)
            except Exception:
                pass
            page.wait_for_timeout(900)
            kd = look_any(page)
            info["diagram_after_kanban"] = kd
            check("[pc] 7) 보드를 다시 보던 중 그림 B — 그림에 보드 계획의 점 · 자막 · 흐림이 없음",
                  kd["a1"] and not kd["board"] and kd["plan"] is None and kd["dots"] == 0 and not kd["badge"] and kd["dim"] == 0,
                  json.dumps(kd, ensure_ascii=False))
            shot(page, f"{label}-08-kanban-then-diagram.png")

        box = page.evaluate("() => [document.documentElement.scrollWidth, window.innerWidth]")
        check(f"[{label}] 옆으로 넘치지 않음", box[0] <= box[1] + 1, str(box))
        ctx.close()

    try:
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                break
            except OSError:
                time.sleep(0.2)
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
            run(browser, "pc1280", {"width": 1280, "height": 800}, full=True)
            run(browser, "m390", {"width": 390, "height": 844})
            run(browser, "m390-dark", {"width": 390, "height": 844}, dark=True)
            browser.close()
    except Exception as e:
        check("시험 진행", False, f"{type(e).__name__}: {e}")
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except subprocess.TimeoutExpired:
            srv.kill()
        log.close()
        logs = [json.loads(x) for f in (state / "voice" / "log").glob("*.jsonl") for x in f.read_text().splitlines()]
        says = [{k: r.get(k) for k in ("ref", "md_chars", "steps", "diagrams")} for r in logs if r.get("kind") == "say"]
        notes = [r.get("notes") for r in logs if r.get("kind") == "explain-notes"]
        ends = [{k: r.get(k) for k in ("plan", "source", "reason", "steps", "spoken", "stray", "mismatch")} for r in logs if r.get("kind") == "explain-end"]
        results["server"] = {"say": says, "explain_notes": notes, "explain_end": ends}
        check("서버 기록 — V-1220-01 알림이 엔진에 그림 목록과 함께 들어감(diagrams 1)",
              any(s["ref"] == "V-1220-01" and s["md_chars"] and s.get("diagrams") == 1 for s in says), json.dumps(says, ensure_ascii=False))
        check("서버 기록 — 그림에 없는 요소를 알림(explain-notes)",
              any(any("Tunnel" in n for n in (ns or [])) for ns in notes), json.dumps(notes, ensure_ascii=False))
        check("서버 기록 — 다 한 설명은 어긋남 0", all(e["mismatch"] == 0 for e in ends if e["reason"] == "done"), json.dumps(ends, ensure_ascii=False))
        results["ok"] = all(c["ok"] for c in results["checks"])
        if not results["ok"]:
            shutil.copy(tmp / "server.log", out / "sf-server.log")
        (out / "result.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))
        shutil.rmtree(tmp, ignore_errors=True)
        print(json.dumps({"ok": results["ok"], "failed": [c["name"] for c in results["checks"] if not c["ok"]]}, ensure_ascii=False, indent=2))
    return 0 if results["ok"] else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out", nargs="?", default="/tmp/voice-stale-focus")
    a = ap.parse_args()
    sys.exit(main(Path(a.out)))
