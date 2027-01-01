// change 보드 — 데이터 출처: AI CTO 화면(음성 앞단 voice/)이 대시보드 화면을 그대로 끼워 쓸 때(v1.33 voice-front-dashboard-parity).
// 배포판 · 미리 보기에는 없다 — voice/voicefront/dash.py 가 /dash/ 로 내줄 때만 index.html 의 출처 자리에 붙는다.
// - 읽기 · 보내기는 바깥 화면(앞단)이 준 손잡이(parent.__cbHost)로만 한다: 접속 키가 이 페이지의 주소 · 코드에 들어오지 않고, 두 화면(무대 · 옆 보드)이 한 번 읽은 것을 나눠 쓴다.
// - 바깥 스크립트를 들이지 않는다: 그림 도구(Mermaid)는 앞단에 넣어 둔 판을 쓰고, 이 페이지의 CSP 가 다른 출처의 스크립트 · 접속을 막는다.
// - 보낼 수 있는 종류는 서버가 알려 준 것(로컬 사건 길 · 접속한 사람마다 다름)뿐 — kindWhy 가 단추마다 까닭을 보인다. 서버도 같은 규칙으로 거절한다.
// - window.__cbEmbed: 앞단이 보기를 바꾸고 요소를 짚는 손잡이(show · mark · clear · pick · theme · zoom). 요소 이름은 voice/voicefront/boardspec.py 머리말.
(function () {
  'use strict'
  var host = null
  try { host = window.parent !== window && window.parent.__cbHost ? window.parent.__cbHost : null } catch (e) { host = null }
  var info = { kinds: [], why: {}, me: null }, byCode = 0, want = null, marked = [], markIds = null, tvZoom = ''
  var root = document.documentElement
  root.classList.add('cb-embed')
  window.CB_CONFIG = Object.assign({}, window.CB_CONFIG, { mermaid: { load: function () { return import('../vendor/mermaid.js').then(function (m) { return m.mermaid }) } } })
  function need() { return host ? null : Promise.reject(new Error('이 화면은 AI CTO 안에서만 열려요.')) }
  window.CB_SOURCE = {
    local: true,
    read: function () {
      return need() || host.read().then(function (d) {
        info = { kinds: d.kinds || [], why: d.why || {}, me: d.me || null }
        return { kind: 'snapshot', snapshot: structuredClone(d.snapshot), // 두 화면이 한 벌을 나눠 쓴다 — 베껴서 준다
          events: d.events || [], roles: d.roles || null }
      })
    },
    // 방금 사람이 누른 것이 아니면(1분 읽기가 열린 자세히를 다시 그림) 저절로 읽기로 알린다 — 열어 둔 외부 탭이 접속을 붙잡지 않게
    docs: function (c) { return need() || host.docs(c.key, !!navigator.userActivation && !navigator.userActivation.isActive) },
    atlasDoc: function (repo, name) { return need() || host.atlas(repo, name) },
    send: function (ev) { return need() || host.send(ev) },
    me: function () { return info.me },
    access: function () { return Promise.resolve({ write: info.kinds.length > 0 }) },
    kindWhy: function (kind) { return info.kinds.indexOf(kind) >= 0 ? '' : info.why[kind] || info.why['*'] || '이 일은 대시보드에서 해 주세요.' },
    hardWhy: function () { return info.why.hard || '' },
    // (aicto-sees-open-picture) 드라이브가 그림을 주지 않을 때(이 브라우저에 구글 로그인이 없음) 앞단이 이 맥에서 찾아 준다. original = 창을 열어 크게 보는 때
    pic: function (id, original) { return host && host.pic ? host.pic(id, !!original, openKey()) : Promise.resolve({ why: 'none' }) },
    // 크게 띄운 그림이 바뀜(null = 닫음) — 앞단이 엔진에 그 그림을 보인다
    onPicture: function (st) { if (host && host.picture) host.picture(window.name, st && Object.assign({ key: openKey() }, st)) },
    idle: function () { return !!(host && host.idle && host.idle(window.name)) },
    // 저널 TV 모드 — 이 틀을 창 가득 넓히기와 묻기는 앞단이 맡는다(voice/web/tvtalk.js). 큐카드 · 차례 · 목소리(cue · order · voice)는 주간 보고가 들어오면 같은 이름으로 준다
    tv: host && host.tv ? Object.assign({}, host.tv, { frame: function (on) { if (on) tvZoom = document.body.style.zoom; document.body.style.zoom = on ? '' : tvZoom; host.tv.frame(window.name, on) } }) : null,
    onOpen: function (key) { if (!byCode && host) host.opened(window.name, key) },
    onClose: function (key) { if (!byCode && host) host.closed(window.name, key) },
    onData: function (S) {
      if (!host) return
      var n = {}
      S.changes.forEach(function (c) { var k = colOf(c); n[k] = (n[k] || 0) + 1 })
      host.data(window.name, n)
      if (want) { var w = want; want = null; show(w.view, w.filter) }
      if (markIds) setTimeout(function () { mark(markIds) }, 60) // 1분마다 다시 그려도 짚은 곳은 그대로
    },
  }

  /* ── 앞단의 손잡이 ── */
  var $ = function (id) { return document.getElementById(id) }
  var cb = function () { return window.__cb }
  var colOf = function (c) { return cb() && cb().ui.colOf ? cb().ui.colOf(c) : c.stage } // (v1.41) 화면의 열 — 판단 보류는 검수 대기와 따로 센다
  var q = function (s) { return window.CSS.escape(s) }
  function openKey() { return (cb() && cb().state && cb().state.open) || '' }
  function quiet(fn) { byCode++; try { return fn() } finally { byCode-- } }
  // 보기 하나로 — 거르기는 말로 고른 것만 남긴다(앞 보기에서 고른 것을 섞지 않음). 읽기 전이면 읽은 뒤에.
  var top = '', tp = {} // tp = 처리 현황에서 말한 기간(unit · scope) — 짚는 숫자를 그 기간으로
  function toTop() { if (top) $(top).scrollIntoView({ block: 'start' }); else window.scrollTo(0, 0) }
  var b_kinds = function () { return cb().ui.tpKinds }
  function lastWeek() { var w = (((cb().state.throughput || {}).periods) || []).filter(function (p) { return p.unit === '주' }); return w[1] ? w[1].from : '' }
  function show(view, f) {
    f = f || {}
    var b = cb(), S = b && b.state
    if (!S || !S.readOk) { want = { view: view, filter: f }; return false }
    clear()
    return quiet(function () {
      if (S.open && !(view === 'detail' && S.open === f.key)) b.close()
      S.only = null; S.repo = f.repo || ''; S.type = f.type || ''; S.q = f.q || ''; S.requester = ''; S.level = ''; S.lvStage = ''; S.period = 'all'; S.kbAll = {}; S.vaSel = ''
      $('repoSel').value = S.repo; $('query').value = S.q; $('typeSel').value = S.type
      var space = view === 'requests' ? 'requests' : view === 'asks' ? 'asks' : view === 'atlas' ? (f.doc === 'specs' && b.specs ? 'specs' : 'atlas') : 'changes' // (v1.42) 스펙 문서는 「스펙」 칸
      if (view === 'kanban' || view === 'detail') S.view = 'board'
      if (view === 'list') { S.view = 'list'; if ((f.stage || []).length === 1) S.lvStage = f.stage[0]; else if (f.stage) S.only = f.stage }
      if (view === 'kanban' && f.stage) S.only = f.stage
      if (view === 'throughput' || view === 'values') S.view = 'stats'
      if (view === 'requests') { S.reqVia = f.via || '' }
      b.space(space)
      b.ui.applyView(); b.ui.render()
      if (view === 'requests') b.ui.reqs()
      if (view === 'throughput') {
        tp = { unit: f.unit || 'day', scope: f.scope || 'recent' }
        b.ui.tp(tp.scope === 'last_week' ? lastWeek() : '') // 지난주 = 그 주를 고른 채(목록까지)
      }
      if (space === 'specs') { if (f.repo) Object.assign(b.specs.state, { repo: f.repo, at: null, back: [], q: '' }); b.specs.render() }
      else if (view === 'atlas') { if (f.repo) Object.assign(b.atlas.state, { repo: f.repo, at: null, back: [], q: '' }); if (f.doc) b.atlas.state.doc = f.doc; b.atlas.render() }
      if (view === 'detail' && S.open !== f.key) b.open(f.key, null)
      top = view === 'throughput' ? (tp.scope === 'last_week' || tp.unit === 'week' ? 'tpWeekTitle' : 'tpCard') : view === 'values' ? 'vaCard' : ''
      toTop()
      return true
    })
  }
  // 요소 이름 → 화면의 칸. 지금 보이는 것 가운데서만 찾는다.
  var FIELD = { '단계': '.d-stage', '막힌 것': '.d-stage, .d-hangs', '기다림': ['.wt-box[data-wt-part="stop"]:not([hidden])', 'sec:다른 작업과의 관계'], 'PR': 'sec:정보', '진행': 'sec:작업 진행', '진행 계획': 'sec:작업 진행', '영상': '.res-box', '결과물': '.res-box',
    '문서': '.d-tabs', '승인': 'sec:문서 승인', '승인 요청': ['.ask-box.wait:not([hidden])', 'sec:승인 요청'], '요청': ['sec:요청', '.d-panel[data-panel="proposal"]'], '기록': 'sec:출처', '가치': 'sec:비즈니스 가치' }
  function seen(n) { return !!(n && n.getClientRects().length) }
  function find(id) {
    var i = id.indexOf(':'), kind = id.slice(0, i), v = id.slice(i + 1), b = cb(), S = b.state, list = [], d = S.open ? $('drawerBody') : null
    var all = function (s, r) { return [].slice.call((r || document).querySelectorAll(s)) }
    if (kind === 'card') list = d && S.open === v ? [$('drawerTitle')] : all('.kc[data-key="' + q(v) + '"], .lv-card[data-key="' + q(v) + '"], [data-rq-key="' + q(v) + '"]')
    else if (kind === 'col') list = all('.kb-col[data-stage="' + q(v) + '"], #lvChips button[data-stage="' + q(v) + '"]')
    else if (kind === 'bar') list = all('[data-tp-band$="|' + q(v) + '"]').concat(all('[data-tp-row$="|' + q(v) + '"]'))
    else if (kind === 'kind') { // 말한 합계가 적힌 자리 — 이번 주는 위 합계 줄, 지난주는 그 주의 칸, 최근은 표의 합계 줄
      var nth = b_kinds().indexOf(v)
      if (tp.scope === 'this_week') list = all('[data-tp-kpi="주"] .tp-kpi-i').slice(nth, nth + 1)
      else if (tp.scope === 'last_week') list = all('[data-tp-row="주|' + q(lastWeek()) + '"] td').slice(nth, nth + 1)
      else list = all((tp.unit === 'week' ? '#tpWeekTable' : '#tpDayTable') + ' tfoot td').slice(nth, nth + 1)
      if (nth < 0) list = []
    }
    else if (kind === 'req') list = v[0] === '#' ? all('#reqView .rqx').slice(+v.slice(1) - 1, +v.slice(1)) : all('[data-rq-id="' + q(v) + '"]').map(function (n) { return n.closest('.rqx') })
    else if (kind === 'ask') list = all('.q-card[data-ask="' + q(v) + '"]')
    else if (kind === 'value') list = all('[data-va-tile="' + q(v) + '"], [data-va-band="' + q(v) + '"]' + (v === 'week' ? ', #vaKpi .is-hero' : v === 'last' ? ', #vaKpi .va-tile:nth-child(2)' : ''))
    else if (kind === 'field' && d && FIELD[v]) {
      // 다른 탭이나 접힌 칸에 있으면 그 탭을 열고 펴서 짚는다(이 사람이 기억해 둔 접힘은 그대로). 여럿이면 보이는 첫 것
      ;[].concat(FIELD[v]).some(function (s) {
        if (!s.indexOf('sec:')) {
          var heads = all('.sec-title', d).filter(function (n) { return n.getAttribute('data-sec') === s.slice(4) })
          heads.forEach(function (n) { if (n.tagName !== 'SUMMARY' || !n.parentNode.hidden) b.ui.reveal(n) })
          list = heads.map(function (n) { return [n, n.nextElementSibling] }).reduce(function (a, b) { return a.concat(b) }, [])
        } else { list = all(s, d); if (list[0] && !list.some(seen)) b.ui.reveal(list[0]) }
        return list.some(seen)
      })
    }
    return list.filter(seen)
  }
  // 짚기 — 고른 요소만 또렷하게. 줄인 칸(「N개 더 보기」) 안의 카드면 그 칸을 펼친다. → { found, missing }
  function mark(ids) {
    var b = cb(), S = b && b.state, found = [], missing = []
    if (!S || !S.readOk) return { found: found, missing: ids.slice() }
    unmark()
    markIds = ids.slice()
    var hid = ids.filter(function (id) { return id.indexOf('card:') === 0 && !find(id).length && S.changes.some(function (c) { return c.key === id.slice(5) }) })
    if (hid.length && S.view === 'board' && !S.open) {
      S.changes.forEach(function (c) { if (hid.indexOf('card:' + c.key) >= 0) S.kbAll[colOf(c)] = 1 })
      quiet(function () { b.ui.render() })
    }
    ids.forEach(function (id) { var n = find(id); if (n.length) { found.push(id); marked = marked.concat(n) } else missing.push(id) })
    if (marked[0] && !seen(marked[0])) b.ui.reveal(marked[0]) // 짚을 것이 여러 탭에 나뉘어 있으면 먼저 말한 것의 탭을 보인다
    marked = marked.filter(seen)
    marked.forEach(function (n) { n.classList.add('cb-mark') })
    root.classList.toggle('cb-marking', marked.length > 0)
    if (marked[0]) marked[0].scrollIntoView({ block: 'center', inline: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })
    return { found: found, missing: missing }
  }
  function unmark() { [].slice.call(document.querySelectorAll('.cb-mark')).forEach(function (n) { n.classList.remove('cb-mark') }); marked = []; root.classList.remove('cb-marking') }
  function clear() { markIds = null; unmark() }
  // 대화 맥락으로 고른 카드 — 다시 그려도 남게 규칙 하나로
  var pickCss = document.head.appendChild(document.createElement('style'))
  function pick(key) { pickCss.textContent = key ? '.kc[data-key="' + q(key) + '"], .lv-card[data-key="' + q(key) + '"] { box-shadow: 0 0 0 2px var(--blue) !important; }' : '' }
  // 사람이 거르기 · 카드 자세히로 보기를 바꾸면 앞 설명의 짚기를 지우고 무대에 알린다(무대는 설명 점 · 자막을 지움). 누르기 앞뒤의 상태를 견줘서 — 단추를 하나씩 적지 않는다.
  function viewSig() { var S = cb().state; return JSON.stringify([S.space, S.view, S.repo, S.type, S.requester, S.period, S.lvStage, S.only, S.open, S.reqVia, S.vaSel, S.space === 'atlas' || S.space === 'specs' ? where().atlas : 0]) }
  // 지금 보고 있는 자리 — 앞단이 「지금 화면」을 알게(voice/web/screenreport.js). 글은 넘기지 않고 이름만
  function where() {
    var b = cb(), S = b && b.state
    if (!S || !S.readOk) return null
    var sp = S.space === 'specs' && b.specs, A = ((sp ? b.specs : b.atlas) || {}).state || {} // (v1.42) 스펙 칸은 앞단이 아는 「아키텍처의 스펙 문서」 자리로 알린다
    return { space: sp ? 'atlas' : S.space || '', view: S.view || '', open: S.open || '', atlas: sp || S.space === 'atlas' ? { repo: A.repo || '', doc: sp ? 'specs' : A.doc || '', at: (A.at && A.at.id) || '' } : null }
  }
  /* ── (aicto-sees-open-picture) 판서 — 지금 자리와 그 안에 보이는 것들. 앞단이 획과 겹친 것을 찾는다(voicefront/marks.py) ── */
  var LIST = [ // [종류, 고를 것] — 가려야 할 수 있는 것(카드 · 질문 · 그림)이 먼저
    ['card', '.kc, .lv-card, .rw-item, .q-card, .rqx, [data-journal]'], ['pic', '[data-pic], [data-pic-url], #picView .pv-pic img'], ['col', '.kb-col[data-stage]'],
    ['node', 'svg g.node, svg g.cluster, svg .edgeLabel, svg text.messageText, svg text.actor'], ['head', 'h1, h2, h3, h4, .sec-title, th'],
    ['button', 'button, a[href], select, input'], ['text', 'p, li, td, dd, dt, pre, summary, .kc-title, .pill']]
  var SPACE = { requests: '요청', asks: '승인 요청', qa: '질문 · 단순 작업', scout: '조사', cs: '고객 문의' }
  var OPEN = ['changes', 'requests', 'asks', 'qa', 'scout', 'atlas', 'specs']
  var MOST = 400, SPOTS = [[.5, .5], [.1, .2], [.9, .8], [.04, .04], [.96, .04], [.04, .96], [.96, .96], [.5, .04], [.5, .96], [.04, .5], [.96, .5]] // 조금만 보이는 카드도 놓치지 않게 여러 곳을 본다
  function text(n, k) { if (k === 'col' || k === 'card') n = n.querySelector('h2, h3, h4, .t, .q-t, .q-title, .jr-go') || n; return String((k === 'pic' ? n.getAttribute('data-pic-name') || n.alt : n.innerText || n.textContent || n.value) || '').replace(/\s+/g, ' ').trim().slice(0, 80) }
  function things() {
    var b = cb(), S = b && b.state
    if (!S || !S.readOk) return null
    var on = S.open && S.changes.some(function (x) { return x.key === S.open }) ? S.open : '' // 요청 · 단순 작업의 자세히는 change 가 아니다
    var W = window.innerWidth, H = window.innerHeight, items = [], got = new Set(), cut = false, pic = b.pics && b.pics.state(), dlg = document.querySelector('dialog[open]')
    LIST.forEach(function (row) {
      var kind = row[0]
      ;[].forEach.call((dlg || document).querySelectorAll(row[1]), function (n) {
        if (got.has(n) || !seen(n) || (kind === 'text' && n.querySelector(LIST[0][1]))) return // 카드를 감싸기만 한 줄은 카드로 센다
        var r = n.getBoundingClientRect(), x = Math.max(0, r.left), y = Math.max(0, r.top), w = Math.min(W, r.right) - x, h = Math.min(H, r.bottom) - y
        if (w < 3 || h < 3) return
        var top = SPOTS.some(function (p) { var t = document.elementFromPoint(x + w * p[0], y + h * p[1]); return t && (n.contains(t) || t.contains(n)) }) // 위에 덮인 것은 뺀다
        if (!top) return
        got.add(n)
        if (items.length >= MOST) { cut = cut || kind === 'card' || kind === 'pic'; return }
        var box = n.closest('[data-key], [data-ask]'), post = (n.closest('[data-journal]') || { getAttribute: function () { return '' } }).getAttribute('data-journal'), news = /^[prsn]:([^:]+):/.exec(post) // 저널 글의 번호에 change 나 물음 · 질문의 번호가 들어 있다(journal.js posts)
        var asked = kind === 'card' && /^a:(.+)$/.exec(post), qa = /^q:([^:]+):/.exec(post), answer = qa && (S.qa || []).find(function (x) { return x.id === qa[1] })
        var key = n.getAttribute('data-key') || (box && box.getAttribute('data-key')) || (kind === 'card' && n.querySelector('[data-rq-key]') ? n.querySelector('[data-rq-key]').getAttribute('data-rq-key') : '') || (news && news[1]) || (answer && answer.change) || ''
        var c = kind === 'card' && key && S.changes.find(function (x) { return x.key === key })
        items.push({ k: kind, n: c ? c.title || key : text(n, kind), c: key || (on && $('drawer') && $('drawer').contains(n) ? on : ''), id: kind === 'pic' ? n.getAttribute('data-pic') || (n.id === 'picView' || n.closest('#picView') ? (pic || {}).key : '') || '' : n.getAttribute('data-ask') || (asked && asked[1]) || '', x: x, y: y, w: w, h: h })
      })
    })
    // 카드로 나뉘지 않은 자리(고객 문의 · 그 밖의 창)는 비공개 글이 있는지 가릴 수 없다 — 엔진에 보내지 않는다
    var over = [].some.call(document.querySelectorAll('[aria-modal="true"]'), function (n) { return seen(n) && !n.closest('#drawer, #journal, #picView') }) // 답 보내기 확인 창 · 새 요청처럼 dialog 가 아닌 창
    if (over || OPEN.indexOf(S.space) < 0 || (dlg && !pic) || (!on && $('drawer') && !$('drawer').hidden)) cut = true
    var at = where(), t = { kind: 'board', change: on, view: ($('viewSeg') && $('viewSeg').querySelector('[aria-checked="true"]') || { textContent: '' }).textContent.trim() }
    if (S.open) {
      var c = S.changes.find(function (x) { return x.key === S.open }), tab = document.querySelector('#drawerBody .d-tabs [aria-selected="true"]'), heads = [].filter.call($('drawerBody').querySelectorAll('.d-panel:not([hidden]) .md :is(h1, h2, h3, h4)'), function (n) { return seen(n) && n.getBoundingClientRect().top < H / 2 })
      t = { kind: heads.length ? 'doc' : 'card', change: on, title: (c && c.title) || '', doc: tab ? tab.textContent.trim() : '', section: heads.length ? text(heads[heads.length - 1]) : '' }
    } else if (at.atlas) t = { kind: 'doc', change: '', repo: at.atlas.repo, doc: at.atlas.doc, section: at.atlas.at, title: '' }
    else if (at.space && at.space !== 'changes') t = { kind: 'board', change: '', view: SPACE[at.space] || at.space }
    if (pic) t = { kind: 'picture', change: on, pic: pic.key, title: (dlg && dlg.querySelector('.pv-name') || { textContent: '' }).textContent, i: pic.i, n: pic.n }
    return { target: t, items: items, cut: cut }
  }
  var before = null
  function changed() {
    if (before !== null || !cb() || !cb().state.readOk) return
    before = viewSig()
    setTimeout(function () { var was = before; before = null; if (viewSig() !== was) { clear(); host.moved(window.name, '') } }, 0)
  }
  ;['input', 'change', 'keydown'].forEach(function (k) { document.addEventListener(k, function (e) {
    if (!host) return
    if (k === 'input' && e.target.id === 'query') { clear(); host.moved(window.name, '') } // 찾기는 조금 뒤에 걸러져서 앞뒤를 견줄 수 없다
    else changed()
  }, true) })
  // 영상은 앞단의 팝업(영상 검토 · 판서)으로, 사람이 바꾼 보기는 무대 제목으로, Esc 는 바깥 화면으로
  document.addEventListener('click', function (e) {
    if (!host || !e.target.closest) return
    var t = e.target.closest('#viewSeg button, #spaces button[data-space]')
    if (t) { clear(); top = ''; host.moved(window.name, (t.firstChild && t.firstChild.nodeType === 3 ? t.firstChild : t).textContent.trim()); return }
    changed()
    var a = e.target.closest('a[href]'), u = null
    if (!a || e.metaKey || e.ctrlKey || e.shiftKey) return
    try { u = new URL(a.href) } catch (x) { return }
    var id = u.hostname === 'youtu.be' ? u.pathname.slice(1) : /(^|\.)youtube\.com$/.test(u.hostname) ? u.searchParams.get('v') : ''
    if (!id) return
    var box = a.closest('[data-key]') || (a.closest('.kb-li') && a.closest('.kb-li').querySelector('.kc[data-key]')), key = box ? box.getAttribute('data-key') : ''
    var c = key && cb().state.changes.find(function (x) { return x.key === key }), v = c && c.videos.find(function (x) { return x.id === id })
    if (host.video({ id: id, label: (v && v.label) || '', key: key, title: (c && c.title) || key })) { e.preventDefault(); e.stopPropagation() }
  }, true)
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && host && !cb().state.open && !document.querySelector('.cf-wrap, dialog[open]')) host.escape(window.name) })
  // 무대가 열리며 폭이 정해지기 전에 그린 그래프 — 폭이 바뀌면 다시 그린다(무대 크게 보기 · 접기도)
  var width = window.innerWidth, later = 0
  window.addEventListener('resize', function () {
    if (window.innerWidth === width || !window.innerWidth) return
    width = window.innerWidth
    clearTimeout(later)
    later = setTimeout(function () { if (cb() && cb().state.readOk && cb().state.view === 'stats') quiet(function () { cb().ui.render(); toTop() }) }, 120)
  })
  window.__cbEmbed = {
    show: show, mark: mark, clear: clear, pick: pick,
    ready: function () { return !!(cb() && cb().state.readOk) },
    refresh: function () { if (cb()) cb().refresh() },
    close: function () { quiet(function () { if (cb()) cb().close() }) },
    theme: function (t) { if (cb() && cb().ui) cb().ui.applyTheme(t) },
    where: where, things: things,
    picture: function () { return (cb() && cb().pics) || null }, // 그림 보기의 손잡이 — openList · go · close · see · state(pics.js)
    zoom: function (k) { document.body.style.zoom = k === 1 ? '' : String(k) },
  }
})()
