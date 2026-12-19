#!/usr/bin/env python3
"""Gemini 딥리서치에 질문 하나를 넣고 보고서를 마크다운 파일로 받는다(tech-spike 스킬의 「Gemini 딥리서치」 갈래).

  gemini_deep_research.py (--question "<질문>" | --question-file <md>) --out <보고서.md>
                          [--mode auto|api|web] [--timeout-min 30] [--authuser <번호>] [--port <포트>]
                          [--resume-url <gemini 대화 주소>] [--debug-dir <폴더>] [--env-file <.env>] [--no-suffix]

길 두 가지(--mode auto 면 API 키가 있을 때 API, 없으면 웹):
  API 길 — 환경 변수나 작업 공간 .env(이 스크립트에서 scripts → tech-spike → skills → .claude 를 거슬러 올라간 작업 공간
    루트의 .env, --env-file 로 바꿀 수 있음)에 GEMINI_API_KEY 가 있을 때.
    Gemini API 의 Deep Research 에이전트를 Interactions API 로 부른다(아래 API_* 상수 — 확인한 날짜 · 주소를 적어 둠).
  웹 길 — 공용 Chrome(원격 디버깅 포트 = --port > CHROME_DEBUG_PORT)의 gemini.google.com, 사람이 로그인해 둔 계정
    (/u/<번호>/ — --authuser > GEMINI_AUTHUSER > 0). 포트가 정해지지 않았으면 웹 길을 쓰지 않는다(종료 코드 3).
    /json/new 로 **내 탭 하나만** 열고 끝나면(실패해도) /json/close/<그 탭 id> 로 그 탭만 닫는다. 다른 탭은 보지도 건드리지도 않고
    Chrome 을 다시 띄우지 않는다. TECH_SPIKE_FORBIDDEN_PORTS(쉼표로 나눈 포트, 기본 없음)에 든 포트는 거절한다.
    환경 변수가 없으면 작업 공간 .env 의 같은 이름 줄을 읽는다(빈 값 · 아직 <자리표시자> 인 값은 없는 것으로 본다).
    탭별 웹소켓(websocket-client)으로 Runtime.evaluate 한다
    (Playwright connect_over_cdp 를 쓰지 않는 까닭: 공용 Chrome 의 다른 탭 · 맥락에 붙지 않기 위해).
    로그인은 하지 않는다 — 로그인이 풀려 있으면 멈추고 종료 코드 4.

종료 코드: 0 보고서 씀 · 2 잘못된 인자(거절한 포트 포함) · 3 쓸 길이 없음(키 없음 + CHROME_DEBUG_PORT 없음 · 그 Chrome 에 닿지 않음,
          또는 websocket-client 없음)
          4 로그인 필요(웹) · 5 화면이 예상과 다름(Deep Research 도구 · 입력창 · 보내기 단추를 못 찾음 — --debug-dir 에 화면 요약)
          6 시간 초과(받은 데까지 <out> 에 쓰고 대화 주소를 알림 — --resume-url 로 이어 받기) · 7 API 오류
스킬은 0 이 아니면 그 갈래를 「못 함(까닭)」으로 적고 나머지 갈래로 간다.

비밀값: API 키 · .env 값은 출력하지 않는다(로그에는 「키 있음」만).
"""
import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

# ---- Gemini API(Interactions API · Deep Research 에이전트) ------------------------------------------------
# 확인: 2026-12-07, https://aistudio.google.com/docs/deep-research (옛 주소 ai.google.dev/gemini-api/docs/deep-research 에서 옮겨 감)
#       · https://aistudio.google.com/api-reference/interactions-api
#   POST {base}/v1beta/interactions  헤더 x-goog-api-key · Api-Revision: 2026-05-20
#   본문 {"agent": "deep-research-preview-04-2026", "input": "<질문>", "background": true}  (에이전트는 background 필수)
#   GET  {base}/v1beta/interactions/<id> 를 status 가 in_progress 에서 completed | failed | cancelled | incomplete 로 바뀔 때까지
#   보고서: output_text(SDK 편의 필드) 또는 steps[] 의 type == "model_output" → content[] 의 type == "text" → text
#   출처: text 의 annotations[] 가운데 type == "url_citation"(url · title)
#   최대 연구 시간 60분(대개 20분 안) · 값(미리 보기) 한 번에 약 $1~3(Max 는 $3~7)
API_BASE = os.environ.get("GEMINI_API_BASE", "https://generativelanguage.googleapis.com")
API_REVISION = "2026-05-20"
API_AGENT = "deep-research-preview-04-2026"          # 더 깊게: deep-research-max-preview-04-2026
API_DONE = ("completed", "failed", "cancelled", "incomplete")

# 작업 공간 루트 = scripts/ → tech-spike → skills → .claude 의 위. 그 루트의 .env 를 읽는다(--env-file 로 바꿀 수 있음).
WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
WORKSPACE_ENV = os.path.join(WORKSPACE_ROOT, ".env")
PORT_ENV = "CHROME_DEBUG_PORT"                 # 사람이 로그인해 둔 공용 Chrome 의 원격 디버깅 포트
AUTHUSER_ENV = "GEMINI_AUTHUSER"               # gemini.google.com/u/<번호>/ — 그 Chrome 에 로그인해 둔 계정 번호(기본 0)
FORBIDDEN_ENV = "TECH_SPIKE_FORBIDDEN_PORTS"   # 쓰지 않을 포트(쉼표로 나눔, 기본 없음) — 다른 일이 쓰는 Chrome 등
FILL_MARK = "‹채움"          # new_spike.sh 견본의 채울 자리 표시 — 남은 채로 밖에 보내지 않는다

# ---- 웹(gemini.google.com) 화면 요소 ------------------------------------------------------------------------
# 2026-12-07 공용 Chrome(한국어 화면)에서 확인한 이름. 영어 화면 이름을 함께 둔다. 화면이 바뀌면 여기만 고친다.
LABELS = {
    "tools": ["업로드 및 도구", "Upload and tools", "도구", "Tools"],
    "more_tools": ["도구 더보기", "More tools", "더보기"],
    "deep_research": ["Deep Research"],
    "send": ["메시지 보내기", "Send message"],
    "start": ["연구 시작", "Start research", "조사 시작"],
    "stop": ["대답 생성 중지", "응답 생성 중지", "Stop response", "생성 중지", "Stop generating"],
    "export": ["Docs로 내보내기", "Export to Docs", "공유 및 내보내기", "Share & Export", "Share and export"],
    "unused_sources": ["찾았지만 사용되지 않은 소스", "Sources read but not used", "Sources found but not used"],
    "hidden_suffix": ["새 창에서 열기", "Opens in a new window"],
}
SUFFIX_KO = "\n\n(보고서는 한국어로 써 주세요. 수치마다 출처를 달고, 직접 잰 값과 남이 발표한 값을 나눠 주세요.)"

JSLIB = r"""
({
  _vis(e){ if(!e) return false; const r=e.getBoundingClientRect(); return r.width>0 && r.height>0; },
  _lbl(e){ return ((e.getAttribute('aria-label')||'')+' '+(e.innerText||'')).trim(); },
  _btns(){ return [...document.querySelectorAll('button, [role=button]')].filter(b=>this._vis(b)); },
  state(a){
    const acct=[...document.querySelectorAll('a[aria-label], button[aria-label]')].some(e=>(e.getAttribute('aria-label')||'').includes('@'));
    const ed=document.querySelector('div.ql-editor[contenteditable=true], rich-textarea [contenteditable=true]');
    const signIn=!!document.querySelector('a[href*="accounts.google.com/ServiceLogin"], a[href*="accounts.google.com/signin"]');
    return {href: location.href, host: location.host, loggedIn: acct, editor: !!ed, signIn, ready: document.readyState};
  },
  clickLabel(a){
    const b=this._btns().find(x=>a.labels.some(l=>(x.getAttribute('aria-label')||'')===l));
    if(b){ b.click(); return true; } return false;
  },
  menuItems(a){
    return [...document.querySelectorAll('.cdk-overlay-container [role^=menuitem]')].filter(e=>this._vis(e))
      .map(e=>({role:e.getAttribute('role'), text:(e.innerText||'').trim().split('\n')[0], checked:e.getAttribute('aria-checked')}));
  },
  clickMenu(a){
    const it=[...document.querySelectorAll('.cdk-overlay-container [role^=menuitem]')].filter(e=>this._vis(e))
      .find(e=>a.labels.includes((e.innerText||'').trim().split('\n')[0].trim()));
    if(!it) return false;
    if(a.ensureChecked && it.getAttribute('aria-checked')==='true') return true;
    it.click(); return true;
  },
  closeMenus(a){ document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true})); return true; },
  toolSelected(a){
    // 고른 도구는 입력창 아래 알약(「Deep Research 선택 해제」 단추)으로 보인다
    return this._btns().some(b=>{const l=b.getAttribute('aria-label')||''; return a.labels.some(x=>l.includes(x)) && (l.includes('해제')||/deselect|remove/i.test(l));});
  },
  focusEditor(a){
    const ed=document.querySelector('div.ql-editor[contenteditable=true], rich-textarea [contenteditable=true]');
    if(!ed) return false; ed.focus(); return document.activeElement===ed || ed.contains(document.activeElement);
  },
  editorText(a){ const ed=document.querySelector('div.ql-editor[contenteditable=true], rich-textarea [contenteditable=true]'); return ed? ed.innerText : null; },
  clickSend(a){
    const b=[...document.querySelectorAll('button')].filter(x=>this._vis(x)).find(x=>a.labels.includes(x.getAttribute('aria-label')||'') || x.classList.contains('send-button'));
    if(!b || b.disabled || b.getAttribute('aria-disabled')==='true') return false; b.click(); return true;
  },
  clickStart(a){
    const b=this._btns().find(x=>{const t=(x.innerText||'').trim(); const l=(x.getAttribute('aria-label')||'').trim(); return a.labels.includes(t)||a.labels.includes(l);});
    if(!b || b.disabled) return null; b.click(); return (b.innerText||b.getAttribute('aria-label')||'').trim();
  },
  _reportRoot(){
    const cands=[...document.querySelectorAll('deep-research-immersive-panel, immersive-panel, [class*=immersive-panel], extended-response-panel')];
    let best=null, bl=0;
    const pool = cands.length ? cands.flatMap(c=>[...c.querySelectorAll('.markdown, message-content, [class*=markdown]')]) : [];
    const all = pool.length ? pool : [...document.querySelectorAll('model-response .markdown, message-content .markdown, .markdown')];
    for(const e of all){ const n=(e.innerText||'').length; if(n>bl){ best=e; bl=n; } }
    return {el: best, len: bl, panel: cands.length>0};
  },
  progress(a){
    const stop=this._btns().some(b=>a.stop.some(l=>(b.getAttribute('aria-label')||'').includes(l)));
    const exp=this._btns().some(b=>a.export.some(l=>this._lbl(b).includes(l)));
    const r=this._reportRoot();
    const resp=[...document.querySelectorAll('model-response')].pop();
    const st=resp? (resp.innerText||'').replace(/\s+/g,' ').trim().slice(-140) : '';
    const tail=r.el? (r.el.innerText||'').slice(-200) : '';
    return {stop, export: exp, panel: r.panel, mdLen: r.len, key: r.len+':'+tail, status: st, href: location.href};
  },
  extract(a){
    const r=this._reportRoot(); if(!r.el) return null;
    const SKIP=new Set(['script','style','button','mat-icon','svg','gem-icon','img','sources-carousel-inline']);
    const esc=s=>s.replace(/\|/g,'\\|');
    function inline(n){
      if(n.nodeType===3) return n.textContent.replace(/\s+/g,' ');
      if(n.nodeType!==1) return '';
      const t=n.tagName.toLowerCase(); if(SKIP.has(t)) return '';
      const kids=()=>[...n.childNodes].map(inline).join('');
      if(t==='br') return '  \n';
      if(t==='strong'||t==='b'){ const k=kids().trim(); return k?'**'+k+'**':''; }
      if(t==='em'||t==='i'){ const k=kids().trim(); return k?'*'+k+'*':''; }
      if(t==='code') return '`'+n.textContent+'`';
      if(t==='source-footnote'){ const sp=n.querySelector('[data-turn-source-index]'); const i=sp? sp.getAttribute('data-turn-source-index') : ''; return i? '['+i+']' : ''; }
      if(t==='sup'){ const i=n.getAttribute('data-turn-source-index'); if(i) return '['+i+']'; const k=kids().trim(); return k?'^'+k:''; }
      if(t==='a'){ const h=n.getAttribute('href')||''; const k=kids().trim(); return /^https?:/.test(h)? '['+(k||h)+']('+h+')' : k; }
      return kids();
    }
    const BLOCK=new Set(['p','h1','h2','h3','h4','h5','h6','ul','ol','pre','table','blockquote','hr','div','section','article','li','figure','header','footer']);
    function isBlock(n){ if(n.nodeType!==1) return false; const t=n.tagName.toLowerCase(); return BLOCK.has(t) || [...n.querySelectorAll('p,ul,ol,table,h1,h2,h3,h4,pre')].length>0; }
    function list(n, depth, ordered){
      const out=[]; let i=1;
      for(const li of n.children){ if(li.tagName.toLowerCase()!=='li') continue;
        const head=[...li.childNodes].filter(c=>!(c.nodeType===1 && ['ul','ol'].includes(c.tagName.toLowerCase()))).map(c=>isBlock(c)? block(c,depth+1).join(' ') : inline(c)).join('').replace(/\s+/g,' ').trim();
        out.push('  '.repeat(depth)+(ordered? (i++)+'. ' : '- ')+head);
        for(const c of li.children){ const t=c.tagName.toLowerCase(); if(t==='ul'||t==='ol') out.push(...list(c, depth+1, t==='ol')); }
      }
      return out;
    }
    function table(n){
      const rows=[...n.querySelectorAll('tr')].map(tr=>[...tr.children].map(td=>esc(inline(td).replace(/\s+/g,' ').trim())));
      if(!rows.length) return [];
      const w=Math.max(...rows.map(r=>r.length)); const pad=r=>{while(r.length<w) r.push(''); return r;};
      const out=['| '+pad(rows[0]).join(' | ')+' |', '|'+' --- |'.repeat(w)];
      for(const r of rows.slice(1)) out.push('| '+pad(r).join(' | ')+' |');
      return out;
    }
    function block(n, depth){
      const out=[]; let buf='';
      const flush=()=>{ const s=buf.replace(/[ \t]+/g,' ').trim(); if(s) out.push(s); buf=''; };
      for(const c of n.childNodes){
        if(!isBlock(c)){ buf+=inline(c); continue; }
        flush();
        const t=c.tagName.toLowerCase();
        if(/^h[1-6]$/.test(t)){ out.push('#'.repeat(+t[1])+' '+inline(c).replace(/\s+/g,' ').trim()); }
        else if(t==='p'){ const s=inline(c).replace(/[ \t]+/g,' ').trim(); if(s) out.push(s); }
        else if(t==='ul'||t==='ol'){ out.push(list(c, 0, t==='ol').join('\n')); }
        else if(t==='pre'){ out.push('```\n'+c.innerText.replace(/\n$/,'')+'\n```'); }
        else if(t==='table'){ out.push(table(c).join('\n')); }
        else if(t==='blockquote'){ out.push(block(c,depth).join('\n\n').split('\n').map(x=>'> '+x).join('\n')); }
        else if(t==='hr'){ out.push('---'); }
        else if(SKIP.has(t)){ }
        else { out.push(...block(c, depth)); }
      }
      flush();
      return out;
    }
    const md=block(r.el,0).filter(Boolean).join('\n\n');
    // 출처: 패널의 「보고서에서 사용된 소스」 · 「찾았지만 사용되지 않은 소스」 목록(browse-web-item). 본문 [n] 은 앞 목록의 n 번째.
    // keepGoogle: 소스 목록의 항목은 구글 문서여도 진짜 출처다(번호가 밀리지 않게). 그 밖의 링크 훑기에서만 구글 화면 링크를 뺀다.
    const clean=(h, keepGoogle)=>{ try{ const u=new URL(h); if(!/^https?:$/.test(u.protocol)) return null;
                         if(u.hostname.endsWith('google.com') && u.pathname==='/url' && u.searchParams.get('q')) return u.searchParams.get('q');
                         if(!keepGoogle && /(^|\.)(google\.com|gstatic\.com|googleusercontent\.com)$/.test(u.hostname)) return null; return h; }catch(e){ return null; } };
    const hdr=labels=>[...document.querySelectorAll('button')].find(b=>labels.some(l=>(b.innerText||'').trim().startsWith(l)));
    const unusedHdr=hdr(a.unused||[]);
    const seen={used:new Set(), unused:new Set()}, sources=[], unused=[];
    for(const it of document.querySelectorAll('browse-web-item')){
      const an=it.querySelector('a[href]'); const h=an? clean(an.getAttribute('href')||'', true) : null;
      if(!h){ const sec0=(unusedHdr && (unusedHdr.compareDocumentPosition(it) & Node.DOCUMENT_POSITION_FOLLOWING))? 'unused' : 'used';
              if(sec0==='used') sources.push({url:'', title:((it.innerText||'').replace(/\s+/g,' ').trim()||'링크 없는 소스(예: Gemini 가 샌드박스에서 돌린 코드)').slice(0,160)}); continue; }
      const sec=(unusedHdr && (unusedHdr.compareDocumentPosition(it) & Node.DOCUMENT_POSITION_FOLLOWING))? 'unused' : 'used';
      if(sec==='unused' && seen[sec].has(h)) continue; seen[sec].add(h);   // 쓴 소스는 번호가 밀리지 않게 겹쳐도 둔다
      const sub=(it.querySelector('[data-test-id=sub-title]')||{}).innerText||''; const dom=(it.querySelector('[data-test-id=domain-name]')||{}).innerText||'';
      (sec==='used'? sources : unused).push({url:h, title:(sub.trim()+(dom.trim()? ' — '+dom.trim() : '')).trim()});
    }
    if(!sources.length && !unused.length){
      const all=new Set();
      const scope=[r.el, ...document.querySelectorAll('deep-research-immersive-panel, immersive-panel, [class*=source]')];
      for(const root of scope){ for(const an of root.querySelectorAll('a[href]')){
        const h=clean(an.getAttribute('href')||''); if(!h || all.has(h)) continue; all.add(h);
        sources.push({url:h, title:((an.getAttribute('aria-label')||an.innerText||'').replace(/\s+/g,' ').trim()).slice(0,160)});
      }}
    }
    const fn=[...r.el.querySelectorAll('[data-turn-source-index]')].map(e=>+e.getAttribute('data-turn-source-index')||0);
    const title=(document.querySelector('deep-research-immersive-panel h1, immersive-panel h1')||{}).innerText||'';
    return {markdown: md, sources, unused, title: title.trim(), href: location.href, footnotes: fn.length, maxFootnote: fn.length? Math.max(...fn) : 0};
  },
  snapshot(a){
    const tags={}; for(const e of document.querySelectorAll('*')){ const t=e.tagName.toLowerCase(); if(t.includes('-')) tags[t]=(tags[t]||0)+1; }
    const btns=this._btns().map(b=>this._lbl(b).replace(/\s+/g,' ').slice(0,60)).filter(Boolean).slice(0,120);
    return {href: location.href, title: document.title, tags, buttons: btns, menu: this.menuItems(a)};
  }
})
"""


class Fail(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


class Log:
    def __init__(self, path=None):
        self.t0 = time.time()
        self.fh = open(path, "a", encoding="utf-8") if path else None

    def __call__(self, msg):
        el = int(time.time() - self.t0)
        line = "[%s +%02d:%02d] %s" % (dt.datetime.now().strftime("%H:%M:%S"), el // 60, el % 60, msg)
        print(line, file=sys.stderr, flush=True)
        if self.fh:
            self.fh.write(line + "\n")
            self.fh.flush()


# ---- 설정 · 키 찾기(값은 절대 출력하지 않는다) ------------------------------------------------------------
def _unset(v):
    return not v or ("<" in v and ">" in v)       # 빈 값 · 아직 <자리표시자> 인 값


def env_value(name, env_file):
    """환경 변수 > 작업 공간 .env 의 같은 이름 줄. 없으면 None."""
    v = os.environ.get(name, "").strip()
    if not _unset(v):
        return v
    if env_file and os.path.isfile(env_file):
        with open(env_file, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                s = line.strip()
                if s.startswith("export "):
                    s = s[7:].strip()
                if s.startswith(name + "="):
                    v = s.split("=", 1)[1].strip().strip('"').strip("'")
                    if not _unset(v):
                        return v
    return None


def find_api_key(env_file):
    return env_value("GEMINI_API_KEY", env_file)


def forbidden_ports(env_file):
    """TECH_SPIKE_FORBIDDEN_PORTS(쉼표로 나눈 포트) → 정수 튜플. 숫자가 아닌 칸이 있으면 ValueError."""
    raw = env_value(FORBIDDEN_ENV, env_file) or ""
    return tuple(int(x) for x in (p.strip() for p in raw.split(",")) if x)


# ---- API 길 -------------------------------------------------------------------------------------------------
def _api(method, path, key, body=None, timeout=60):
    req = urllib.request.Request(API_BASE.rstrip("/") + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"x-goog-api-key": key, "Api-Revision": API_REVISION,
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:500]
        raise Fail(7, "API %s %s → HTTP %s: %s" % (method, path, e.code, detail))
    except urllib.error.URLError as e:
        raise Fail(7, "API 연결 실패: %s" % e.reason)


def api_report(itr):
    """Interaction JSON → (마크다운 본문, [(제목, 주소)])."""
    texts, sources, seen = [], [], set()
    for step in itr.get("steps") or []:
        if step.get("type") != "model_output":
            continue
        for c in step.get("content") or []:
            if c.get("type") != "text":
                continue
            texts.append(c.get("text") or "")
            for an in c.get("annotations") or []:
                if an.get("type") == "url_citation" and an.get("url") and an["url"] not in seen:
                    seen.add(an["url"])
                    sources.append((an.get("title") or an["url"], an["url"]))
    body = "\n\n".join(t for t in texts if t.strip()) or (itr.get("output_text") or "")
    return body.strip(), sources


def run_api(question, key, args, log):
    log("API 길: 에이전트 %s · 키 있음(값은 출력하지 않음)" % args.agent)
    itr = _api("POST", "/v1beta/interactions", key, {"agent": args.agent, "input": question, "background": True})
    iid = itr.get("id")
    if not iid:
        raise Fail(7, "API 응답에 interaction id 가 없음")
    log("시작: interaction %s · 상태 %s" % (iid, itr.get("status")))
    deadline = time.time() + args.timeout_min * 60
    while itr.get("status") not in API_DONE:
        if time.time() > deadline:
            raise Fail(6, "시간 초과(%d분) — interaction %s 은 계속 돌 수 있음" % (args.timeout_min, iid))
        time.sleep(args.poll_sec)
        itr = _api("GET", "/v1beta/interactions/" + urllib.parse.quote(iid), key)
        log("진행: %s" % itr.get("status"))
    if itr.get("status") != "completed":
        raise Fail(7, "API 연구 실패: 상태 %s · %s" % (itr.get("status"), json.dumps(itr.get("errors") or "")[:300]))
    body, sources = api_report(itr)
    if not body:
        raise Fail(7, "API 가 끝났지만 보고서 글이 비었음")
    return {"method": "api", "agent": args.agent, "ref": "interaction " + iid, "body": body,
            "sources": sources, "title": ""}


# ---- 웹 길(공용 Chrome · 내 탭 하나) ----------------------------------------------------------------------
class Chrome:
    """공용 Chrome 의 HTTP 엔드포인트 — 내가 만든 탭 id 만 기억하고 그것만 닫는다."""

    def __init__(self, port, forbidden=()):
        if port in forbidden:
            raise Fail(2, "포트 %d 은 쓰지 않는다(%s)" % (port, FORBIDDEN_ENV))
        self.base = "http://127.0.0.1:%d" % port
        self.mine = None

    def alive(self):
        try:
            with urllib.request.urlopen(self.base + "/json/version", timeout=5) as r:
                return json.load(r).get("Browser") or "?"
        except Exception:
            return None

    def new_tab(self):
        url = self.base + "/json/new?about:blank"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, method="PUT"), timeout=15) as r:
                t = json.load(r)
        except urllib.error.HTTPError as e:          # 옛 Chrome 은 GET 만 받는다
            if e.code != 405:
                raise
            with urllib.request.urlopen(url, timeout=15) as r:
                t = json.load(r)
        self.mine = t["id"]
        return t

    def close_mine(self):
        if not self.mine:
            return None
        tid, self.mine = self.mine, None
        try:
            with urllib.request.urlopen(self.base + "/json/close/" + urllib.parse.quote(tid), timeout=10) as r:
                return r.read().decode("utf-8", "replace").strip()
        except Exception as e:                        # 이미 닫혔으면 그만
            return "닫기 실패: %s" % e


class Page:
    """탭 하나의 웹소켓 — Runtime.evaluate 로 JSLIB 의 함수를 이름으로 부른다."""

    def __init__(self, ws_url):
        try:
            import websocket  # websocket-client
        except ImportError:
            raise Fail(3, "websocket-client 가 없음(pip3 install websocket-client)")
        self.ws = websocket.create_connection(ws_url, timeout=90, suppress_origin=True)
        self.i = 0

    def call(self, method, **params):
        self.i += 1
        mid = self.i
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("id") == mid:
                if "error" in m:
                    raise RuntimeError("%s: %s" % (method, m["error"]))
                return m.get("result", {})

    def js(self, name, **a):
        expr = "(%s).%s(%s)" % (JSLIB, name, json.dumps(a, ensure_ascii=False))
        r = self.call("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in r:
            raise RuntimeError("JS %s: %s" % (name, json.dumps(r["exceptionDetails"])[:300]))
        return r.get("result", {}).get("value")

    def try_js(self, name, **a):
        """페이지가 바뀌는 중(맥락 사라짐 · 잠깐 응답 없음)이면 None — 기다리는 고리에서 쓴다."""
        try:
            return self.js(name, **a)
        except Exception:
            return None

    def navigate(self, url):
        self.call("Page.navigate", url=url)

    def insert_text(self, text):
        self.call("Input.insertText", text=text)

    def close(self):
        try:
            self.ws.close()
        except Exception:
            pass


def _sleep(args, sec):
    time.sleep(sec * args.speed)


def _debug(page, args, tag, log):
    if not args.debug_dir:
        return
    try:
        os.makedirs(args.debug_dir, exist_ok=True)
        snap = page.js("snapshot")
        p = os.path.join(args.debug_dir, "%s-%s.json" % (dt.datetime.now().strftime("%H%M%S"), tag))
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(snap, fh, ensure_ascii=False, indent=1)
        log("화면 요약: %s" % p)
    except Exception as e:
        log("화면 요약 실패: %s" % e)


def _wait(page, args, pred, sec, step=1.0):
    end = time.time() + sec * args.speed
    while True:
        v = pred()
        if v or time.time() > end:
            return v
        _sleep(args, step)


def select_deep_research(page, args, log):
    if page.js("toolSelected", labels=LABELS["deep_research"]):
        return True
    for attempt in range(2):
        if not page.js("clickLabel", labels=LABELS["tools"]):
            return False
        _sleep(args, 1.2)
        if page.js("clickMenu", labels=LABELS["deep_research"], ensureChecked=True):
            _sleep(args, 1.0)
        elif page.js("clickMenu", labels=LABELS["more_tools"]):
            _sleep(args, 1.2)
            page.js("clickMenu", labels=LABELS["deep_research"], ensureChecked=True)
            _sleep(args, 1.0)
        if page.js("toolSelected", labels=LABELS["deep_research"]):
            page.js("closeMenus")
            return True
        page.js("closeMenus")
        _sleep(args, 1.0)
    return False


def run_web(question, args, log):
    if args.port is None:
        raise Fail(3, "%s 가 없음 — 작업 공간 .env 에 사람이 로그인해 둔 공용 Chrome 의 원격 디버깅 포트를 적거나 --port 로 준다"
                      "(Chrome 을 띄우지 않는다)" % PORT_ENV)
    chrome = Chrome(args.port, args.forbidden)
    ver = chrome.alive()
    if not ver:
        raise Fail(3, "공용 Chrome(포트 %d)에 닿지 않음(%s) — Chrome 을 띄우지 않는다" % (args.port, chrome.base))
    log("웹 길: %s · 내 탭 하나만 연다" % ver)
    tab = chrome.new_tab()
    log("내 탭: %s" % tab["id"])
    page = None
    try:
        page = Page(tab["webSocketDebuggerUrl"])
        page.call("Page.enable")
        url = args.resume_url or "https://gemini.google.com/u/%s/app" % args.authuser
        page.navigate(url)
        st = _wait(page, args, lambda: (lambda s: s if s and (s.get("editor") or s.get("signIn")
                                                               or "accounts.google.com" in (s.get("host") or "")) else None)(page.try_js("state")), 40)
        st = st or page.try_js("state") or {}
        if "accounts.google.com" in (st.get("host") or "") or st.get("signIn") or not st.get("loggedIn"):
            _debug(page, args, "login", log)
            raise Fail(4, "gemini.google.com 로그인이 풀려 있음(u/%s) — 로그인하지 않고 멈춤" % args.authuser)
        if not st.get("editor"):
            _debug(page, args, "no-editor", log)
            raise Fail(5, "입력창을 찾지 못함 — 화면이 바뀌었을 수 있음")
        log("로그인 확인 · %s" % st.get("href"))

        if not args.resume_url:
            if not select_deep_research(page, args, log):
                _debug(page, args, "no-deep-research", log)
                raise Fail(5, "Deep Research 도구를 고르지 못함(도구 메뉴가 바뀌었을 수 있음)")
            log("Deep Research 도구 고름")
            if not page.js("focusEditor"):
                _debug(page, args, "no-focus", log)
                raise Fail(5, "입력창에 커서를 두지 못함")
            page.insert_text(question)
            _sleep(args, 1.0)
            if not (page.js("editorText") or "").strip():
                _debug(page, args, "no-text", log)
                raise Fail(5, "질문이 입력창에 들어가지 않음")
            if not _wait(page, args, lambda: page.js("clickSend", labels=LABELS["send"]), 10):
                _debug(page, args, "no-send", log)
                raise Fail(5, "보내기 단추를 찾지 못함")
            log("질문 보냄 — 연구 계획을 기다림")
            started = _wait(page, args, lambda: page.js("clickStart", labels=LABELS["start"]), args.plan_wait_sec, step=3)
            if started:
                log("「%s」 누름 — 연구 시작" % started)
            else:
                log("연구 시작 단추가 %d초 안에 안 보임 — 그대로 진행을 지켜본다" % args.plan_wait_sec)
                _debug(page, args, "no-start", log)

        # 기준선: 연구 계획 카드도 마크다운이라, 시작할 때의 가장 긴 글과 다른(더 긴) 글이 나와야 보고서로 본다
        base = (page.js("progress", stop=LABELS["stop"], export=LABELS["export"]) or {}) if not args.resume_url else {}
        need = max(args.min_chars, (base.get("mdLen") or 0) + 200)
        deadline = time.time() + args.timeout_min * 60 * args.speed
        last_key, stable, last_log, href, misses = None, 0, 0.0, None, 0
        while True:
            p = page.try_js("progress", stop=LABELS["stop"], export=LABELS["export"])
            if p is None:                      # 잠깐 응답이 없으면 다음 차례에 다시(연속 10번이면 멈춤)
                misses += 1
                if misses >= 10:
                    raise Fail(5, "진행 상태를 연속 10번 읽지 못함 — 대화 주소로 이어 받기: --resume-url %s" % href)
                _sleep(args, args.poll_sec)
                continue
            misses = 0
            href = p.get("href") or href
            if p.get("key") == last_key and p.get("mdLen", 0) > 0:
                stable += 1
            else:
                stable = 0
            last_key = p.get("key")
            now = time.time()
            if now - last_log >= args.log_every_sec * args.speed:
                log("진행: 보고서 %s자 · 생성 중 %s · 패널 %s · 내보내기 %s · %s" % (
                    p.get("mdLen"), "예" if p.get("stop") else "아니오", "예" if p.get("panel") else "아니오",
                    "예" if p.get("export") else "아니오", (p.get("status") or "")[-90:]))
                last_log = now
            done = ((not p.get("stop")) and p.get("mdLen", 0) >= need and p.get("key") != base.get("key")
                    and (p.get("export") or stable >= 2))
            if done:
                break
            if now > deadline:
                _debug(page, args, "timeout", log)
                part = page.js("extract", unused=LABELS["unused_sources"])
                raise Fail(6, json.dumps({"msg": "시간 초과(%d분) — 대화 주소로 이어 받기: --resume-url %s" % (args.timeout_min, href),
                                          "partial": part}, ensure_ascii=False))
            _sleep(args, args.poll_sec)
        _debug(page, args, "done", log)
        ex = page.js("extract", unused=LABELS["unused_sources"])
        if not ex or not (ex.get("markdown") or "").strip():
            raise Fail(5, "보고서를 찾았다고 봤지만 본문을 뽑지 못함")
        log("뽑음: 본문 %d자 · 각주 %s개(가장 큰 번호 %s) · 쓴 소스 %d · 안 쓴 소스 %d" % (
            len(ex["markdown"]), ex.get("footnotes"), ex.get("maxFootnote"), len(ex.get("sources") or []), len(ex.get("unused") or [])))
        return web_result(ex, args, href)
    finally:
        if page:
            page.close()
        res = chrome.close_mine()
        log("내 탭 닫음: %s" % res)


def _title(t, url):
    t = (t or "").strip()
    for suf in LABELS["hidden_suffix"]:
        if t.endswith(suf):
            t = t[:-len(suf)].strip()
    return t or url


def web_result(ex, args, href=None):
    return {"method": "web", "agent": "gemini.google.com Deep Research(u/%s)" % args.authuser,
            "ref": ex.get("href") or href, "body": ex.get("markdown") or "", "title": ex.get("title") or "",
            "sources": [(_title(s.get("title"), s.get("url")), s.get("url") or "") for s in ex.get("sources") or []],
            "unused": [(_title(s.get("title"), s["url"]), s["url"]) for s in ex.get("unused") or []],
            "footnotes": ex.get("footnotes")}


def demote(md, by=2):
    """보고서 본문의 제목을 by 단계 내린다(파일의 「## 보고서」 아래에 들어가므로). 코드 울타리 안은 그대로."""
    out, fence = [], False
    for line in md.splitlines():
        if line.lstrip().startswith("```"):
            fence = not fence
        elif not fence and line.startswith("#"):
            n = len(line) - len(line.lstrip("#"))
            if line[n:n + 1] == " ":
                line = "#" * min(6, n + by) + line[n:]
        out.append(line)
    return "\n".join(out)


# ---- 결과 파일 ---------------------------------------------------------------------------------------------
def write_report(path, question, res, started, ended, partial=False):
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    mins = (ended - started).total_seconds() / 60
    lines = ["# Gemini 딥리서치%s — %s" % (" (중간까지만)" if partial else "", res.get("title") or question.strip().splitlines()[0][:80]),
             "",
             "- 갈래: Gemini 딥리서치(독립 보고서 — 다른 갈래 결론을 주지 않음)",
             "- 길: %s · %s" % (res["method"], res["agent"]),
             "- 참조: %s" % (res.get("ref") or "-"),
             "- 시작: %s · 끝: %s · 걸린 시간: %.1f분" % (started.strftime("%Y-%m-%d %H:%M:%S"), ended.strftime("%H:%M:%S"), mins),
             "- 도구: tech-spike/scripts/gemini_deep_research.py",
             "",
             "## 질문",
             ""] + ["> " + l for l in question.strip().splitlines()] + ["", "## 보고서", "", demote(res["body"].strip()), ""]
    link = lambda t, u: "[%s](%s)" % (t.replace("[", "(").replace("]", ")"), u) if u else "%s (링크 없음)" % t
    if res.get("sources"):
        head = "## 출처 — 보고서에서 사용된 소스" + (" (본문 [n] = n번)" if res.get("footnotes") else "")
        lines += [head, ""] + ["%d. %s" % (i, link(t, u)) for i, (t, u) in enumerate(res["sources"], 1)] + [""]
    if res.get("unused"):
        lines += ["## 찾았지만 보고서에 쓰지 않은 소스", ""] + ["- %s" % link(t, u) for t, u in res["unused"]] + [""]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    q = ap.add_mutually_exclusive_group()
    q.add_argument("--question")
    q.add_argument("--question-file")
    ap.add_argument("--out", required=True)
    ap.add_argument("--mode", choices=("auto", "api", "web"), default="auto")
    ap.add_argument("--timeout-min", type=float, default=30)
    ap.add_argument("--authuser", help="gemini.google.com/u/<번호>/ (기본 %s, 없으면 0)" % AUTHUSER_ENV)
    ap.add_argument("--port", type=int, help="공용 Chrome 원격 디버깅 포트(기본 %s)" % PORT_ENV)
    ap.add_argument("--resume-url")
    ap.add_argument("--debug-dir")
    ap.add_argument("--env-file", default=WORKSPACE_ENV)
    ap.add_argument("--agent", default=API_AGENT)
    ap.add_argument("--no-suffix", action="store_true", help="질문 끝에 「한국어 · 출처」 부탁을 붙이지 않음")
    ap.add_argument("--poll-sec", type=float, default=15)
    ap.add_argument("--log-every-sec", type=float, default=60)
    ap.add_argument("--plan-wait-sec", type=float, default=180)
    ap.add_argument("--min-chars", type=int, default=1200)
    ap.add_argument("--speed", type=float, default=1.0, help=argparse.SUPPRESS)   # 시험용: 모든 기다림에 곱함
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    if args.question_file:
        if not os.path.isfile(args.question_file):
            print("질문 파일 없음: %s" % args.question_file, file=sys.stderr)
            return 2
        question = open(args.question_file, encoding="utf-8").read()
    else:
        question = args.question or ""
    if not question.strip() and not args.resume_url:
        print("--question 이나 --question-file 이 필요(이어 받기면 --resume-url)", file=sys.stderr)
        return 2
    try:
        args.forbidden = forbidden_ports(args.env_file)
    except ValueError:
        print("%s 는 쉼표로 나눈 포트 번호여야 함" % FORBIDDEN_ENV, file=sys.stderr)
        return 2
    if args.port is None:
        raw = env_value(PORT_ENV, args.env_file)
        if raw is not None:
            try:
                args.port = int(raw)
            except ValueError:
                print("%s 는 포트 번호여야 함" % PORT_ENV, file=sys.stderr)
                return 2
    if args.port is not None and args.port in args.forbidden:
        print("포트 %d 은 쓰지 않는다(%s)" % (args.port, FORBIDDEN_ENV), file=sys.stderr)
        return 2
    if not args.authuser:
        args.authuser = env_value(AUTHUSER_ENV, args.env_file) or "0"
    if FILL_MARK in question:
        print("질문에 채우지 않은 자리(%s…›)가 남아 있음 — brief.md 를 먼저 채운다" % FILL_MARK, file=sys.stderr)
        return 2
    sent = question if (args.no_suffix or not question.strip()) else question.rstrip() + SUFFIX_KO

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    log = Log(args.out + ".log")
    started = dt.datetime.now()
    key = find_api_key(args.env_file) if args.mode in ("auto", "api") else None
    try:
        if args.mode == "api" and not key:
            raise Fail(3, "GEMINI_API_KEY 없음(환경 · %s)" % args.env_file)
        if key and args.mode in ("auto", "api") and not args.resume_url:
            res = run_api(sent, key, args, log)
        else:
            if args.mode == "auto":
                log("GEMINI_API_KEY 없음 — 웹 길(공용 Chrome)")
            res = run_web(sent, args, log)
    except Fail as e:
        msg = str(e)
        if e.code == 6:
            try:
                d = json.loads(msg)
                msg = d["msg"]
                part = d.get("partial") or {}
                if (part.get("markdown") or "").strip():
                    write_report(args.out, question or "(이어 받기)", web_result(part, args), started, dt.datetime.now(), partial=True)
                    msg += " · 받은 데까지 씀: " + args.out
            except (ValueError, KeyError):
                pass
        log("실패(%d): %s" % (e.code, msg))
        return e.code
    except Exception as e:  # 예상 못 한 오류도 종료 코드로 알린다
        log("실패(5): %s: %s" % (type(e).__name__, e))
        return 5
    ended = dt.datetime.now()
    write_report(args.out, question or "(이어 받기)", res, started, ended)
    log("보고서: %s · %d자 · 출처 %d개 · %.1f분" % (args.out, len(res["body"]), len(res["sources"]),
                                                  (ended - started).total_seconds() / 60))
    print(args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
