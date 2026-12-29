#!/usr/bin/env python3
"""(change 보드 v1.14) Gemini Deep Research 한 건 — 로그인해 둔 Chrome(공용 · 로그인된 프로필)에 CDP 로 붙어 **내 탭 하나만** 연다.

  gemini_research.py --check [--authuser N] [--expect-account <@ 앞>]       화면 열기 · 계정 확인 · 입력창 찾기까지만(아무것도 누르지 않음)
  gemini_research.py --question "<질문>" [--timeout 1800] [--out <json>]    Deep Research 시작 → 연구 계획의 「연구 시작」 → 끝날 때까지 기다림
                                                                             → 보고 본문 · 출처를 글로 → 탭 닫기

- 잠금: 유튜브 업로드 · 그 Chrome 의 다른 작업과 겹치지 않게 `<상태 폴더>/upload.lock`(폴더 하나가 잠금 ·
  같은 규칙 — 내 표지만 지운다)을 잡는다. --lock-wait 초(기본 1200)를 넘기면 `lock` 으로 끝.
- 로그인 · 계정 선택 화면이면 아무것도 누르지 않고 `login` 으로 끝(로그인 · 동의 클릭 금지). 한도 글이 보이면 `quota`.
- 탭은 `/json/new` 로 열고 끝나면(실패해도) `/json/close/<id>`. 그 Chrome 을 다시 시작하거나 다른 탭을 건드리지 않는다.
- 계정: --authuser(기본: <설정 폴더>/scout.json `gemini.authuser`, 없으면 1) → 번호면 `https://gemini.google.com/u/<N>/app`,
  메일 주소면 `https://gemini.google.com/app?authuser=<주소>`(12-13 — 계정 순서가 바뀌어도 그 계정).
  --expect-account 를 주면(또는 설정 `gemini.account`) 화면의 계정 @ 앞이 같을 때만 진행 — 다르면 `account` 로 끝.
- 화면(stdout) 마지막 줄 = JSON `{"status": "checked|done|started|timeout|login|quota|account|no-input|no-deep-research|lock|no-chrome|error",
  "account": "<@ 앞>", "authuser", "report", "sources": [{"title","url"}], "took", "note"}`. 메일 주소 전체 · 쿠키는 찍지 않는다.
종료 코드: 0 checked · done / 3 login · quota · account · lock · no-chrome(예상한 멈춤) / 1 그 밖.
(Deep Research 를 실제로 끝까지 돌린 확인은 아직 없다 — 2026-12-09 시험은 --check 까지. 단추 · 패널 찾기는 글 · aria-label 로 하고, 못 찾으면
그 단계 이름으로 끝낸다.)
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

HOME = os.path.expanduser("~")
WORKSPACE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
PORT = int(re.sub(r"\D", "", os.environ.get("CHROME_DEBUG_PORT") or "") or 9222)      # .env 의 CHROME_DEBUG_PORT
LOCK_DIR = os.environ.get("SCOUT_RECLOCK_DIR") or os.path.join(WORKSPACE, ".change-board", "state", "upload.lock")
CONFIG = os.path.join(os.environ.get("CHANGEBOARD_CONFIG_DIR") or os.path.join(WORKSPACE, ".change-board", "config"), "scout.json")

TOOLS_RX = r"(도구|[Tt]ools)\s*$"     # 2026-12-09 화면: 「업로드 및 도구」 단추 안에 Deep Research 가 있을 것으로 봄(누르지 않고 확인)
MORE_TOOLS_RX = r"^(도구 더보기|More tools)$"   # 2026-12-14 화면: 그 메뉴 첫 층에 없고 「도구 더보기」 아래에 있음
STATE_JS = r"""(() => {
  const TOOLS_RX = /(도구|[Tt]ools)\s*$/;
  const q = (s) => document.querySelector(s);
  const vis = (e) => !!e && !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length);
  const labels = [...document.querySelectorAll('a[aria-label], button[aria-label]')].map((e) => e.getAttribute('aria-label') || '');
  const acct = labels.find((l) => /Google 계정|Google Account/.test(l)) || '';
  const m = /([A-Za-z0-9._%+-]+)@([A-Za-z0-9.-]+)/.exec(acct);
  const input = q('rich-textarea .ql-editor[contenteditable="true"]') || q('div.ql-editor[contenteditable="true"]') || q('[contenteditable="true"][role="textbox"]');
  const signIn = !!q('a[href*="accounts.google.com/ServiceLogin"], a[href*="accounts.google.com/v3/signin"], a[href*="/signin"]') || /accounts\.google\.com/.test(location.host);
  const btnText = (b) => ((b.getAttribute('aria-label') || '') + ' ' + (b.innerText || '')).replace(/\s+/g, ' ').trim();
  const buttons = [...document.querySelectorAll('button, [role="button"], [role="menuitem"], [role="menuitemcheckbox"]')].filter(vis).map(btnText).filter(Boolean);
  const body = (document.body && document.body.innerText) || '';
  return { href: location.href, title: document.title, account: m ? m[1] : '', domain: m ? m[2] : '', input: vis(input), signIn,
           deepResearch: buttons.some((t) => /Deep Research/i.test(t)), tools: buttons.some((t) => TOOLS_RX.test(t)),
           buttons: buttons.slice(0, 60), tail: body.slice(-1500) };
})()"""

CLICK_JS = r"""((pat) => {
  const rx = new RegExp(pat, 'i');
  const vis = (e) => !!e && !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length);
  const all = [...document.querySelectorAll('button, [role="button"], [role="menuitem"], [role="menuitemcheckbox"]')].filter(vis);
  const t = (b) => ((b.getAttribute('aria-label') || '') + ' ' + (b.innerText || '')).replace(/\s+/g, ' ').trim();
  const b = all.find((x) => rx.test(t(x)) && !x.disabled);
  if (!b) return false;
  b.scrollIntoView({ block: 'center' }); b.click(); return t(b);
})"""

REPORT_JS = r"""(() => {
  const pick = document.querySelector('deep-research-immersive-panel') || document.querySelector('immersive-panel') ||
    document.querySelector('.immersive-editor') || [...document.querySelectorAll('message-content')].pop();
  if (!pick) return null;
  const text = pick.innerText || '';
  const seen = new Set(), sources = [];
  for (const a of document.querySelectorAll('a[href^="http"]')) {
    const u = a.href;
    if (/(^https?:\/\/([a-z0-9-]+\.)*(google|gstatic|googleusercontent)\.com)/i.test(u) || seen.has(u)) continue;
    seen.add(u); sources.push({ title: (a.innerText || a.getAttribute('aria-label') || u).replace(/\s+/g, ' ').trim().slice(0, 120), url: u });
  }
  return { text, sources: sources.slice(0, 60) };
})()"""

QUOTA_RX = re.compile(r"(한도에 도달|한도를 초과|사용량 한도|limit reached|reached your limit|try again (later|tomorrow)|내일 다시)", re.I)
DONE_RX = r"(Docs로 내보내기|Export to Docs|공유 및 내보내기|Share (&|and) export|내보내기)"
START_RX = r"(연구 시작|Start research)"
STOP_RX = r"(연구 중지|Stop research|대답 생성 중지|Stop response)"


class Out(Exception):
    def __init__(self, status, note="", code=None):
        super().__init__(note)
        self.status, self.note = status, note
        self.code = code


def conf():
    try:
        with open(CONFIG, encoding="utf-8") as f:
            return (json.load(f) or {}).get("gemini") or {}
    except (OSError, ValueError):
        return {}


# ---- 잠금(reclock.sh 와 같은 폴더 · 같은 규칙) --------------------------------------------------------

class UploadLock:
    def __init__(self, wait):
        self.wait = wait
        self.token = "scout-gemini %d %d" % (os.getpid(), int(time.time()))
        self.mine = False

    def __enter__(self):
        end = time.time() + self.wait
        os.makedirs(os.path.dirname(LOCK_DIR), exist_ok=True)
        while True:
            try:
                os.mkdir(LOCK_DIR)
                with open(os.path.join(LOCK_DIR, "owner"), "w") as f:
                    f.write(self.token + "\n")
                self.mine = True
                return self
            except FileExistsError:
                if time.time() >= end:
                    raise Out("lock", "업로드 잠금을 %d초 기다렸지만 풀리지 않음" % self.wait)
                time.sleep(5)

    def __exit__(self, *a):
        if not self.mine:
            return
        try:
            with open(os.path.join(LOCK_DIR, "owner")) as f:
                if f.read().strip() != self.token:
                    return
            os.unlink(os.path.join(LOCK_DIR, "owner"))
            os.rmdir(LOCK_DIR)
        except OSError:
            pass


# ---- CDP(탭 하나) ------------------------------------------------------------------------------------

class Tab:
    def __init__(self, port, url):
        self.base = "http://127.0.0.1:%d" % port
        try:
            urllib.request.urlopen(self.base + "/json/version", timeout=5).read()
        except Exception:
            raise Out("no-chrome", "로그인해 둔 Chrome 에 붙지 못함")
        req = urllib.request.Request(self.base + "/json/new?" + urllib.parse.quote(url, safe=":/?=&"), method="PUT")
        info = json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))
        self.id = info["id"]
        import websocket   # websocket-client
        self.ws = websocket.create_connection(info["webSocketDebuggerUrl"], timeout=60, suppress_origin=True)
        self.n = 0

    def call(self, method, **params):
        self.n += 1
        mid = self.n
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("id") == mid:
                if "error" in m:
                    raise Out("error", "%s: %s" % (method, str(m["error"])[:200]))
                return m.get("result") or {}

    def js(self, expr):
        r = self.call("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
        return (r.get("result") or {}).get("value")

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass
        try:
            urllib.request.urlopen(urllib.request.Request(self.base + "/json/close/" + self.id, method="PUT"), timeout=10).read()
        except Exception:
            try:
                urllib.request.urlopen(self.base + "/json/close/" + self.id, timeout=10).read()
            except Exception:
                pass


def wait_state(tab, secs=40):
    """화면이 자리 잡을 때까지(입력창 · 로그인 표지 · 계정 가운데 하나가 보일 때까지)."""
    end = time.time() + secs
    st = {}
    while time.time() < end:
        st = tab.js(STATE_JS) or {}
        if st.get("input") or st.get("signIn") or st.get("account"):
            time.sleep(2)
            return tab.js(STATE_JS) or st
        time.sleep(2)
    return st


def check_state(st, expect):
    if st.get("signIn") or "accounts.google.com" in str(st.get("href") or ""):
        raise Out("login", "로그인 · 계정 선택 화면 — 아무것도 누르지 않음")
    if expect and st.get("account") and st["account"].lower() != expect.lower():
        raise Out("account", "화면의 계정(%s)이 기대한 계정(%s)과 다름" % (st["account"], expect))
    if not st.get("input"):
        raise Out("no-input", "입력창을 찾지 못함(%s)" % str(st.get("title") or "")[:60])


def research(tab, question, timeout, res):
    st = tab.js(STATE_JS) or {}
    if not st.get("deepResearch"):
        if not tab.js(CLICK_JS + "(%s)" % json.dumps(TOOLS_RX)):
            raise Out("no-deep-research", "도구 단추를 찾지 못함")
        time.sleep(1.5)
    if not tab.js(CLICK_JS + "(%s)" % json.dumps("Deep Research")):
        # (2026-12-14 화면) 「업로드 및 도구」 메뉴 첫 층은 Google 검색 · 이미지 · 동영상 · 「도구 더보기」 — Deep Research 는 그 아래 층
        if not tab.js(CLICK_JS + "(%s)" % json.dumps(MORE_TOOLS_RX)):
            raise Out("no-deep-research", "Deep Research 단추를 찾지 못함(도구 더보기도 없음)")
        time.sleep(1.5)
        if not tab.js(CLICK_JS + "(%s)" % json.dumps("Deep Research")):
            raise Out("no-deep-research", "Deep Research 단추를 찾지 못함(도구 더보기 안에도 없음)")
    time.sleep(1.5)
    tab.js("""(() => { const e = document.querySelector('rich-textarea .ql-editor[contenteditable="true"]') ||
      document.querySelector('[contenteditable="true"][role="textbox"]'); if (e) e.focus(); return !!e })()""")
    tab.call("Input.insertText", text=question)
    time.sleep(1)
    if not tab.js(CLICK_JS + "(%s)" % json.dumps(r"(메시지 보내기|보내기|Send message|^Send$)")):
        tab.call("Input.dispatchKeyEvent", type="keyDown", key="Enter", code="Enter", windowsVirtualKeyCode=13)
        tab.call("Input.dispatchKeyEvent", type="keyUp", key="Enter", code="Enter", windowsVirtualKeyCode=13)
    # 연구 계획 → 「연구 시작」(5분까지)
    end = time.time() + 300
    while True:
        tail = str((tab.js(STATE_JS) or {}).get("tail") or "")
        if QUOTA_RX.search(tail):
            raise Out("quota", "한도 글이 보임 — 그날 건너뜀")
        if tab.js(CLICK_JS + "(%s)" % json.dumps(START_RX)):
            break
        if time.time() > end:
            raise Out("error", "연구 계획의 「연구 시작」을 찾지 못함(5분)")
        time.sleep(5)
    res["status"] = "started"
    # 끝날 때까지(timeout 까지)
    end = time.time() + timeout
    while time.time() < end:
        time.sleep(20)
        st = tab.js(STATE_JS) or {}
        if QUOTA_RX.search(str(st.get("tail") or "")):
            raise Out("quota", "한도 글이 보임 — 그날 건너뜀")
        btns = " | ".join(st.get("buttons") or [])
        if re.search(DONE_RX, btns) and not re.search(STOP_RX, btns):
            time.sleep(5)
            rep = tab.js(REPORT_JS) or {}
            if (rep.get("text") or "").strip():
                res.update(status="done", report=rep["text"].strip(), sources=rep.get("sources") or [])
                return
    raise Out("timeout", "%d분 안에 끝나지 않음" % (timeout // 60))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="gemini_research.py", description="(change 보드 v1.14) Gemini Deep Research 한 건 — 로그인해 둔 Chrome 내 탭 하나")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true", help="화면 열기 · 계정 확인 · 입력창 찾기까지만")
    g.add_argument("--question", help="연구할 질문")
    ap.add_argument("--authuser", default=None, help="계정 번호(0 · 1 …) 또는 메일 주소 — 번호는 로그인해 둔 Chrome 계정 순서가 바뀌면 다른 계정이 된다(12-11 · 12-13 겪음), 주소를 권함")
    ap.add_argument("--expect-account", default=None, help="화면 계정의 @ 앞(다르면 멈춤)")
    ap.add_argument("--timeout", type=int, default=1800)
    ap.add_argument("--lock-wait", type=int, default=1200)
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--out", help="결과 JSON 을 이 파일에도")
    ap.add_argument("--buttons", action="store_true", help="(--check) 보이는 단추 이름도 찍기(선택자 확인용)")
    a = ap.parse_args(argv)
    c = conf()
    authuser = a.authuser if a.authuser is not None else c.get("authuser", 1)
    authuser = int(authuser) if str(authuser).isdigit() else str(authuser).strip()
    expect = a.expect_account or c.get("account") or ""
    t0 = time.time()
    res = {"status": "error", "authuser": authuser, "account": "", "report": "", "sources": [], "note": ""}
    tab = None
    try:
        with UploadLock(a.lock_wait):
            # (12-13) 로그인해 둔 Chrome 의 계정 번호는 누가 다시 로그인할 때마다 바뀐다(12-11 po=0 → 12-13 po=1).
            # Gemini 는 ?authuser=<주소> 를 따르지 않으므로, 주소를 주면 그 @ 앞을 기대 계정으로 삼고 0 부터 찾는다.
            # 번호를 주면 그 번호부터 열어 보고, 화면의 계정이 기대와 다르면 0~3 의 다른 번호를 차례로 열어 맞는 것을 쓴다(읽기만).
            if not isinstance(authuser, int):
                expect = expect or authuser.split("@")[0]
                authuser = 0
            order = [authuser] + [n for n in range(4) if n != authuser]
            st = {}
            for n in order:
                if tab is not None:
                    tab.close()
                tab = Tab(a.port, "https://gemini.google.com/u/%d/app?hl=ko" % n)
                tab.call("Page.enable")
                try:
                    st = wait_state(tab)
                except Out as e:
                    if e.status != "login" or not expect:
                        raise
                    st, res["account"] = {}, ""          # 그 번호에 계정이 없거나 로그인 화면 — 다음 번호(아무것도 누르지 않음)
                    continue
                res["account"], res["authuser"] = st.get("account") or "", n
                if not expect or res["account"] == expect:
                    break
            if not st:
                raise Out("login", "기대한 계정(%s)이 열린 번호(0~3)가 없음 — 로그인 · 계정 선택 화면만, 아무것도 누르지 않음" % expect)
            check_state(st, expect)
            if a.check:
                res.update(status="checked", note="입력창 찾음 · Deep Research 단추 %s" % (
                    "보임" if st.get("deepResearch") else ("도구 메뉴 안(누르지 않음)" if st.get("tools") else "안 보임")))
                if a.buttons:
                    res["buttons"] = [b[:60] for b in st.get("buttons") or []]
            else:
                research(tab, a.question, a.timeout, res)
    except Out as e:
        res.update(status=e.status if not (e.status == "timeout" and res["status"] == "started") else "timeout", note=e.note)
    except Exception as e:   # 모르는 고장
        res.update(status="error", note="%s: %s" % (type(e).__name__, str(e)[:200]))
    finally:
        if tab is not None:
            tab.close()
    res["took"] = round(time.time() - t0, 1)
    line = json.dumps(res, ensure_ascii=False)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(line)
    print(line)
    return 0 if res["status"] in ("checked", "done") else 3 if res["status"] in ("login", "quota", "account", "lock", "no-chrome") else 1


if __name__ == "__main__":
    sys.exit(main())
