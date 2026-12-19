// change 보드 — 데이터 출처: Google 로그인 + 시트(docs/CONTRACT.md 「새 구글 시트」 · 「대시보드」). 배포판에만 붙는다(tools/build.mjs).
//   · 로그인: Google Identity Services(토큰), 회사 도메인(CB_CONFIG.domain)만 — 다른 곳 계정은 돌려보낸다(userinfo 의 email · hd 확인)
//   · 범위: 들어올 때는 spreadsheets.readonly + openid email profile 만. 검수 · 피드백을 처음 보낼 때(그 단추를 누른 때)만
//     spreadsheets(쓰기)를 더 묻는다 — 보기만 하는 사람에게 「모든 스프레드시트 편집」 동의를 받지 않는다(include_granted_scopes)
//   · 시트: 보는 사람의 권한으로 Sheets API values 를 읽는다 — 시트를 공유받지 않은 사람은 아무것도 못 본다
//     read(): 「변경」 · 「정보」 · 「받은 사건」(1분마다) · docs(c): 「문서」에서 그 key 의 행만(자세히 보기를 열 때)
//     (v1.8) 「승인 요청」 · 「질문」 탭이 있으면 read() 에 함께, readQueues() 는 그 두 탭만(화면이 20초마다 — 종 · 알림)
//     access(): 「받은 사건」 탭 보호의 requestingUserCanEdit 로 이 사람이 덧붙일 수 있는지(모르면 null — 그때는 403 으로 안다)
//     send(ev): 「받은 사건」에 A~E(시각 · 누가 · key · 종류 · 글) 한 줄만 values.append(RAW — 글이 수식으로 읽히지 않게)
//   · (약속 v1.3) 「새 요청」의 첨부: grant({ drive: true }) 가 쓰기 권한과 drive.file(이 앱이 만든 파일만)을 한 번의 동의로 함께 묻고
//     (보내기를 누른 그 자리에서), upload(file) 이 보내는 사람의 내 드라이브 「change 보드 첨부」 폴더(없으면 만듦)에 이어 올리기로
//     올린 뒤 회사 도메인 읽기 권한(allowFileDiscovery 거짓 — 주소를 아는 회사 계정만)을 준다. 드라이브가 막히면 까닭을 담은 오류(code)
//   · (약속 v1.4) 서랍에서 녹음한 음성(MediaRecorder — webm/opus, 사파리는 mp4)도 File 로 만들어 같은 upload 로 올린다
//   · 토큰은 이 탭에만(sessionStorage), 한 시간. 아이폰 · 아이패드 홈 화면 앱(navigator.standalone)은 팝업이 토큰을 못 돌려주므로
//     Google 로 갔다 오는 방식(OAuth redirect, 주소 #fragment, 한 번 쓰는 state 확인) — 이 페이지 주소가 승인된 리디렉션 URI 여야 한다.
// 옛 작업 흐름 대시보드(web/web.js)의 로그인 문 · 말투 · 드라이브 올리기(이어 올리기 · 오류 말)를 이어받은 새 파일이다(Code.gs 흉내 · 첨부 폴더 풀은 없다).
(function () {
  'use strict'
  var CFG = window.CB_CONFIG || {}
  var SCOPES = 'https://www.googleapis.com/auth/spreadsheets.readonly openid email profile'
  var WRITE_SCOPE = 'https://www.googleapis.com/auth/spreadsheets'
  var DRIVE_SCOPE = 'https://www.googleapis.com/auth/drive.file'
  var EVENTS = '받은 사건'
  var ROLES = '역할' // (v1.3) 역할 데이터베이스 — 시트 주인이 고치는 탭(이메일 · 이름 · po · uiux · architect 체크박스)
  var ASKS = '승인 요청', QA = '질문' // (v1.8) 수집기가 비추는 두 탭 — 없으면(옛 수집기) 읽지 않는다(없는 범위는 batchGet 전체를 실패시킨다)
  var API = 'https://sheets.googleapis.com/v4/spreadsheets/'
  var KEY = 'cb-auth'
  var auth = null // {access_token, exp, scope, me: {email, name}}
  var waiters = []
  var upgrade = null // 쓰기 권한을 더 받는 중: {resolve, reject, me}
  function hasScope(granted, s) { return (' ' + String(granted || '') + ' ').indexOf(' ' + s + ' ') >= 0 }
  try {
    var kept = JSON.parse(sessionStorage.getItem(KEY) || 'null')
    if (kept && kept.exp > Date.now() + 60000 && kept.me) auth = kept
  } catch (e) { auth = null }

  // ---------- 로그인 ----------
  function ready() { return auth && auth.exp > Date.now() + 60000 ? Promise.resolve(auth) : new Promise(function (r) { waiters.push(r); gate() }) }
  function signedIn(a) {
    auth = a
    try { sessionStorage.setItem(KEY, JSON.stringify(a)) } catch (e) {}
    hideGate()
    var w = waiters.splice(0)
    w.forEach(function (r) { r(a) })
    whoBar()
  }
  function signOut() {
    try { if (auth && window.google && google.accounts) google.accounts.oauth2.revoke(auth.access_token, function () {}) } catch (e) {}
    auth = null
    try { sessionStorage.removeItem(KEY) } catch (e) {}
    location.reload()
  }
  var client = null
  function tokenClient() {
    if (client) return client
    if (!(window.google && google.accounts && google.accounts.oauth2)) return null
    client = google.accounts.oauth2.initTokenClient({
      client_id: CFG.clientId, scope: SCOPES, hd: CFG.domain || undefined, include_granted_scopes: true,
      callback: onToken,
      error_callback: function (e) {
        var why = (e && (e.message || e.type)) || '창이 닫혔어요'
        if (upgrade) { var u = upgrade; upgrade = null; u.reject(new Error('쓰기 권한을 받지 못해 보내지 않았어요 — ' + why + '.')); return }
        gateMsg('로그인하지 못했어요 — ' + why + '. 다시 눌러 주세요.', true)
      },
    })
    return client
  }
  function onToken(r) {
    if (upgrade) { var u = upgrade; upgrade = null; onUpgrade(r, u); return }
    if (!r || r.error || !r.access_token) { gateMsg('로그인하지 못했어요 — ' + ((r && (r.error_description || r.error)) || '알 수 없는 오류'), true); return }
    var t = { access_token: r.access_token, exp: Date.now() + (Number(r.expires_in) || 3600) * 1000, scope: String(r.scope || '') }
    fetch('https://www.googleapis.com/oauth2/v3/userinfo', { headers: { Authorization: 'Bearer ' + t.access_token } })
      .then(function (x) { if (!x.ok) throw new Error('사용자 정보를 읽지 못했어요(' + x.status + ')'); return x.json() })
      .then(function (u) {
        var email = String(u.email || '')
        var dom = email.split('@')[1] || ''
        // (회사 계정만 — hd 는 Google 이 보증하는 Workspace 도메인, 메일 도메인도 같아야 한다)
        if (CFG.domain && (dom !== CFG.domain || u.hd !== CFG.domain)) {
          try { google.accounts.oauth2.revoke(t.access_token, function () {}) } catch (e) {}
          gateMsg(CFG.domain + ' 계정으로만 들어올 수 있어요 — 회사 계정으로 다시 로그인해 주세요.', true)
          return
        }
        t.me = { email: email, name: String(u.name || '').trim() }
        signedIn(t)
      })
      .catch(function (e) { gateMsg(String((e && e.message) || e), true) })
  }
  // 쓰기 권한을 더 받은 토큰: 같은 사람인지(다른 계정을 고르면 돌려준다) · 쓰기 범위가 정말 들었는지(세부 동의에서 뺄 수 있다)
  function onUpgrade(r, u) {
    if (!r || r.error || !r.access_token) { u.reject(new Error('쓰기 권한을 받지 못해 보내지 않았어요 — ' + ((r && (r.error_description || r.error)) || '알 수 없는 오류') + '.')); return }
    if (!hasScope(r.scope, WRITE_SCOPE)) { u.reject(new Error('시트 편집 권한을 허락하지 않아 보내지 않았어요 — 보내려면 다시 눌러 「스프레드시트 보기 · 수정」을 허락해 주세요.')); return }
    fetch('https://www.googleapis.com/oauth2/v3/userinfo', { headers: { Authorization: 'Bearer ' + r.access_token } })
      .then(function (x) { if (!x.ok) throw new Error('사용자 정보를 읽지 못했어요(' + x.status + ')'); return x.json() })
      .then(function (p) {
        if (String(p.email || '') !== u.me.email) {
          try { google.accounts.oauth2.revoke(r.access_token, function () {}) } catch (e) {}
          throw new Error('다른 계정(' + String(p.email || '?') + ')으로 허락했어요 — ' + u.me.email + ' 로 다시 눌러 주세요.')
        }
        var t = { access_token: r.access_token, exp: Date.now() + (Number(r.expires_in) || 3600) * 1000, scope: String(r.scope || ''), me: u.me }
        auth = t
        try { sessionStorage.setItem(KEY, JSON.stringify(t)) } catch (e) {}
        u.resolve(t)
      })
      .catch(function (e) { u.reject(e instanceof Error ? e : new Error(String(e))) })
  }
  // 쓰기 토큰 — 단추를 누른 그 자리에서 부른다(팝업은 사람이 누른 직후에만 열린다). opt.drive: 드라이브(drive.file)도 같은 동의로 —
  // 세부 동의에서 드라이브만 빼면 쓰기 토큰은 그대로 쓰고, 올리기가 「허락하지 않음」으로 멈춘다(글은 보낼 수 있다)
  function writeAuth(opt) {
    var want = [WRITE_SCOPE].concat(opt && opt.drive ? [DRIVE_SCOPE] : [])
    if (!(auth && auth.exp > Date.now() + 60000)) {
      return ready().then(function () { throw new Error('다시 로그인했어요 — 한 번 더 눌러 주세요.') })
    }
    if (want.every(function (x) { return hasScope(auth.scope, x) })) return Promise.resolve(auth)
    if (IOS_STANDALONE || CFG.signIn === 'redirect') {
      redirectSignIn(SCOPES + ' ' + want.join(' '), auth.me.email)
      return new Promise(function () {}) // (Google 로 다녀온다 — 돌아오면 다시 누른다)
    }
    var c = tokenClient()
    if (!c) return Promise.reject(new Error('Google 로그인을 불러오는 중이에요 — 잠시 뒤 다시 눌러 주세요.'))
    var me = auth.me
    return new Promise(function (resolve, reject) {
      upgrade = { resolve: resolve, reject: reject, me: me }
      c.requestAccessToken({ scope: SCOPES + ' ' + want.join(' '), prompt: '', login_hint: me.email })
    })
  }
  // ---------- 아이폰 홈 화면 앱: Google 로 갔다 오기 ----------
  var IOS_STANDALONE = (function () { try { return window.navigator.standalone === true } catch (e) { return false } })()
  var STATE_KEY = 'cb-oauth-state'
  function redirectSignIn(scope, hint) {
    var st = ''
    try { var a = new Uint8Array(16); crypto.getRandomValues(a); st = Array.prototype.map.call(a, function (b) { return ('0' + b.toString(16)).slice(-2) }).join('') } catch (e) { st = String(Math.random()).slice(2) + String(Date.now()) }
    try { sessionStorage.setItem(STATE_KEY, st) } catch (e) {}
    var q = { client_id: CFG.clientId, redirect_uri: location.origin + location.pathname, response_type: 'token', scope: scope || SCOPES,
      include_granted_scopes: 'true', state: st, prompt: 'select_account' }
    if (hint) { q.login_hint = hint; delete q.prompt }
    if (CFG.domain) q.hd = CFG.domain
    location.assign('https://accounts.google.com/o/oauth2/v2/auth?' + Object.keys(q).map(function (k) { return encodeURIComponent(k) + '=' + encodeURIComponent(q[k]) }).join('&'))
  }
  function takeRedirect() {
    var h = location.hash || ''
    if (!/(?:^#|&)(?:access_token|error)=/.test(h)) return false
    var p = {}
    h.slice(1).split('&').forEach(function (kv) { var i = kv.indexOf('='); if (i > 0) p[decodeURIComponent(kv.slice(0, i))] = decodeURIComponent(kv.slice(i + 1).replace(/\+/g, ' ')) })
    var want = null
    try { want = sessionStorage.getItem(STATE_KEY); sessionStorage.removeItem(STATE_KEY) } catch (e) { want = null }
    try { history.replaceState(null, '', location.pathname + location.search) } catch (e) {}
    if (!want || p.state !== want) { gateMsg('로그인 응답을 확인하지 못했어요 — 다시 로그인해 주세요.', true); return true }
    onToken(p.error ? { error: p.error, error_description: p.error_description } : { access_token: p.access_token, expires_in: p.expires_in, scope: p.scope })
    return true
  }
  function signIn() {
    if (IOS_STANDALONE || CFG.signIn === 'redirect') { redirectSignIn(); return }
    var c = tokenClient()
    if (!c) { gateMsg('Google 로그인을 불러오는 중이에요 — 잠시 뒤 다시 눌러 주세요.', true); return }
    c.requestAccessToken({ prompt: '' })
  }

  // ---------- 로그인 문(처음, 그리고 한 시간이 지났을 때) ----------
  var gateEl = null
  function gate() {
    if (gateEl) { gateEl.hidden = false; return }
    var d = document.createElement('div')
    d.className = 'cb-gate'
    d.setAttribute('role', 'dialog')
    d.setAttribute('aria-modal', 'true')
    d.setAttribute('aria-labelledby', 'cbGateTitle')
    d.innerHTML = '<div class="cb-card"><h2 id="cbGateTitle">소프트웨어 공장</h2>'
      + '<p class="cb-sub">' + (CFG.domain ? esc(CFG.domain) + ' Google 계정으로 로그인하세요. ' : '') + 'change 보드 시트를 볼 수 있는 사람만 들어올 수 있어요.</p>'
      + (CFG.clientId ? '<button type="button" class="btn primary cb-in">Google 계정으로 로그인</button>' : '<p class="cb-msg bad">Google 로그인 설정(클라이언트 ID)이 아직 없어요 — 관리자가 설정하면 열려요.</p>')
      + '<p class="cb-msg" role="status" aria-live="polite"></p>'
      + '<p class="cb-foot">들어올 때는 시트 읽기 권한만 물어요. 검수 · 피드백을 보낼 때만 시트 편집 권한을 따로 묻습니다.</p></div>'
    document.body.appendChild(d)
    gateEl = d
    var b = d.querySelector('.cb-in')
    if (b) { b.addEventListener('click', signIn); setTimeout(function () { b.focus() }, 50) }
    if (auth) gateMsg('로그인한 지 한 시간이 지났어요 — 다시 로그인해 주세요.')
  }
  function hideGate() { if (gateEl) gateEl.hidden = true }
  function gateMsg(t, bad) { gate(); var m = gateEl.querySelector('.cb-msg[role=status]'); m.textContent = t; m.className = 'cb-msg' + (bad ? ' bad' : '') }
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c] }) }
  function whoBar() {
    var host = document.querySelector('.top-actions')
    if (!host || !auth) return
    var w = document.querySelector('.cb-who')
    if (!w) {
      w = document.createElement('span'); w.className = 'cb-who'
      var nm = document.createElement('span'); nm.className = 'cb-name'
      var out = document.createElement('button'); out.type = 'button'; out.className = 'btn cb-out'; out.textContent = '로그아웃'; out.addEventListener('click', signOut)
      w.appendChild(nm); w.appendChild(out); host.insertBefore(w, host.firstChild)
    }
    w.querySelector('.cb-name').textContent = auth.me.name || auth.me.email.split('@')[0]
    w.title = auth.me.email
  }

  // ---------- Sheets API(values) ----------
  function api(path) {
    return ready().then(function (a) {
      return fetch(API + encodeURIComponent(CFG.sheetId) + path, { headers: { Authorization: 'Bearer ' + a.access_token } })
    }).then(function (r) {
      if (r.status === 401) { auth = null; try { sessionStorage.removeItem(KEY) } catch (e) {} return api(path) }
      if (r.status === 403 || r.status === 404) throw new Error('이 시트를 볼 권한이 없어요 — 시트 주인에게 공유를 부탁해 주세요.')
      if (!r.ok) return r.text().then(function (t) { throw new Error('시트 API ' + r.status + ': ' + t.slice(0, 160)) })
      return r.json()
    })
  }
  var q = function (t) { return encodeURIComponent("'" + t + "'") }
  function batch(ranges) {
    return api('/values:batchGet?majorDimension=ROWS&valueRenderOption=FORMATTED_VALUE&dateTimeRenderOption=FORMATTED_STRING'
      + ranges.map(function (r) { return '&ranges=' + r }).join('')).then(function (j) { return (j.valueRanges || []).map(function (v) { return v.values || [] }) })
  }
  // 시트 이름 · 「받은 사건」 탭 보호(이 사람이 고칠 수 있는지) — 한 번만 읽는다(실패하면 다음 읽기 때 다시)
  var metaP = null, metaAt = 0
  function meta() {
    // (v1.8) 「승인 요청」 · 「질문」 탭이 아직 없으면(수집기를 막 올린 때) 10분마다 한 번 다시 본다
    if (metaP && metaAt && Date.now() - metaAt > 600000) metaP.then(function (m) { if ((!m.hasAsks || !m.hasQa) && Date.now() - metaAt > 600000) metaP = null }, function () {})
    if (!metaP) {
      metaAt = Date.now()
      metaP = api('?fields=' + encodeURIComponent('properties.title,sheets(properties.title,protectedRanges(requestingUserCanEdit,unprotectedRanges))')).then(function (j) {
        var sh = (j.sheets || []).filter(function (x) { return x.properties && x.properties.title === EVENTS })[0]
        var write = null
        if (!sh) write = false
        else {
          var pr = sh.protectedRanges || []
          // 보호가 없으면 파일 권한에 달렸다(모름). 보호가 있으면 requestingUserCanEdit(거짓이면 JSON 에서 빠진다)
          if (pr.length) write = pr.some(function (x) { return x.requestingUserCanEdit === true }) ? true
            : pr.some(function (x) { return x.unprotectedRanges && x.unprotectedRanges.length }) ? null : false
        }
        var has = function (t) { return (j.sheets || []).some(function (x) { return x.properties && x.properties.title === t }) }
        return { title: (j.properties && j.properties.title) || '', write: write, hasEvents: !!sh, hasRoles: has(ROLES), hasAsks: has(ASKS), hasQa: has(QA) }
      })
      metaP.catch(function () { metaP = null })
    }
    return metaP
  }
  function read() {
    var m = meta().catch(function () { return { title: '', write: null, hasEvents: true } })
    return m.then(function (mt) {
      var ranges = [q('변경'), q('정보')]
      if (mt.hasEvents) ranges.push(q(EVENTS) + '!A1:G')
      var qi = ranges.length
      if (mt.hasAsks) ranges.push(q(ASKS))
      if (mt.hasQa) ranges.push(q(QA))
      // (v1.3) 「역할」은 값 그대로(체크박스 = 참 · 거짓) 따로 읽는다 — 못 읽으면 null(화면은 「쓸 수 있는 사람 = 모든 역할」로)
      var roles = mt.hasRoles ? api('/values/' + q(ROLES) + '!A2:E?majorDimension=ROWS&valueRenderOption=UNFORMATTED_VALUE')
        .then(function (j) { return j.values || [] }, function () { return null }) : Promise.resolve(null)
      return Promise.all([batch(ranges), roles]).then(function (x) {
        var r = x[0]
        return { kind: 'sheet', change: r[0], info: r[1], events: mt.hasEvents ? r[2] : null, roles: x[1], title: mt.title,
          asks: mt.hasAsks ? r[qi] : null, qa: mt.hasQa ? r[qi + (mt.hasAsks ? 1 : 0)] : null }
      })
    })
  }
  // (v1.8) 「승인 요청」 · 「질문」만 — 탭이 없으면 null
  function readQueues() {
    return meta().then(function (mt) {
      if (!mt.hasAsks && !mt.hasQa) return { asks: null, qa: null }
      var ranges = [].concat(mt.hasAsks ? [q(ASKS)] : [], mt.hasQa ? [q(QA)] : [])
      return batch(ranges).then(function (r) { return { asks: mt.hasAsks ? r[0] : null, qa: mt.hasQa ? r[mt.hasAsks ? 1 : 0] : null } })
    })
  }
  function access() { return meta().then(function (m) { return { write: m.write } }, function () { return { write: null } }) }
  // 한국 시각 ISO(+09:00) — 약속의 시각 꼴
  function isoNow() {
    var d = new Date(Date.now() + 9 * 3600 * 1000), p = function (n) { return (n < 10 ? '0' : '') + n }
    return d.getUTCFullYear() + '-' + p(d.getUTCMonth() + 1) + '-' + p(d.getUTCDate()) + 'T' + p(d.getUTCHours()) + ':' + p(d.getUTCMinutes()) + ':' + p(d.getUTCSeconds()) + '+09:00'
  }
  var KINDS = { accept: 1, feedback: 1, hold: 1, unhold: 1, drop: 1, propose: 1, approve: 1, reject: 1, // (v1.3 propose · approve · v1.5 reject)
    answer: 1, 'qa-ack': 1, 'qa-followup': 1, 'qa-reclass': 1, research: 1, // (v1.8 승인 요청 · 질문 · 추가 연구)
    marketing: 1, 'marketing-skip': 1 } // (v1.9 마케팅 · 홍보)
  function send(ev) {
    if (!ev || !KINDS[ev.kind] || !ev.key) return Promise.reject(new Error('보낼 수 없는 사건이에요.'))
    return writeAuth().then(function (a) {
      var row = [isoNow(), a.me.email, String(ev.key), ev.kind, String(ev.text == null ? '' : ev.text)]
      return fetch(API + encodeURIComponent(CFG.sheetId) + '/values/' + q(EVENTS) + '!A:E:append?valueInputOption=RAW&insertDataOption=INSERT_ROWS', {
        method: 'POST', headers: { Authorization: 'Bearer ' + a.access_token, 'Content-Type': 'application/json' },
        body: JSON.stringify({ majorDimension: 'ROWS', values: [row] }),
      }).then(function (r) {
        if (r.ok) return r.json().then(function (j) { return { row: row, range: (j.updates && j.updates.updatedRange) || '' } }, function () { return { row: row, range: '' } })
        return r.text().then(function (t) {
          var msg = ''
          try { msg = (JSON.parse(t).error || {}).message || '' } catch (e) { msg = t.slice(0, 160) }
          if (r.status === 401) {
            auth = null
            try { sessionStorage.removeItem(KEY) } catch (e) {}
            throw new Error('로그인이 끝났어요 — 다시 로그인한 뒤 눌러 주세요.')
          }
          if (r.status === 403 || (r.status === 400 && /protect/i.test(msg))) {
            var e = new Error('이 시트에 쓸 권한이 없어요 — 「받은 사건」은 시트에 쓸 수 있는 사람(지금은 소유자 — 역할이 있는 사람에게 쓰기를 여는 것은 시트 주인이 정해요)만 덧붙일 수 있어요.')
            e.code = 'forbidden'
            throw e
          }
          throw new Error('시트 API ' + r.status + (msg ? ': ' + msg : ''))
        })
      })
    })
  }
  // 「문서」: 먼저 key · 문서 두 칸만 읽어 그 key 의 행을 찾고, 그 행들만 본문까지 읽는다(수집기가 그 사이 탭을 다시 쓰면 행이 어긋난다 —
  // key · 문서가 같은지 확인하고, 다르면 한 번 더)
  function docs(c, again) {
    return batch([q('문서') + '!A2:B']).then(function (r) {
      var rows = r[0], at = []
      rows.forEach(function (x, i) { if (String(x[0] || '').trim() === c.key) at.push({ row: i + 2, doc: String(x[1] || '').trim() }) })
      if (!at.length) return []
      return batch(at.map(function (a) { return q('문서') + '!A' + a.row + ':C' + a.row })).then(function (got) {
        var ok = got.every(function (v, i) { var x = v[0] || []; return String(x[0] || '').trim() === c.key && String(x[1] || '').trim() === at[i].doc })
        if (!ok) { if (again) throw new Error('문서가 막 바뀌었어요 — 잠시 뒤 다시 열어 주세요.'); return docs(c, true) }
        return got.map(function (v, i) { return { doc: at[i].doc, body: String((v[0] || [])[2] || '') } })
      })
    })
  }

  // ---------- (v1.3) 「새 요청」 첨부: 구글 드라이브(drive.file) ----------
  var DRIVE_API = 'https://www.googleapis.com/drive/v3/files'
  var UPLOAD_URL = 'https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable&fields=id,name,mimeType,size'
  var FOLDER_NAME = 'change 보드 첨부'
  var FOLDER_MIME = 'application/vnd.google-apps.folder'
  var MAX_FILES = 20, MAX_BYTES = 5 * 1024 * 1024 * 1024
  // (화면이 그 뒤에 할 수 있는 일 — 「파일 빼고 보내기」 · 다시 보내기 — 을 붙인다. 음성 녹음도 같은 길로 올린다 — v1.4)
  var DMSG = {
    'drive-off': '드라이브 올리기가 아직 켜지지 않았어요(이 앱의 Google 프로젝트에서 Drive API 가 꺼져 있음) — 관리자에게 알려 주세요.',
    consent: '드라이브에 파일을 올리도록 허락하지 않았어요 — 다시 보내면 다시 물어요.',
    auth: '로그인한 지 오래돼 드라이브가 받지 않았어요 — 다시 보내 주세요.',
    quota: '드라이브 저장 공간이 모자라요.',
  }
  function uerr(code, msg) { var e = new Error(msg); e.code = code; return e }
  // 쓰기와 드라이브를 한 번의 동의로(보내기를 누른 그 자리에서). 드라이브를 빼고 허락하면 drive: false
  function grant(opt) { return writeAuth(opt).then(function (a) { return { write: true, drive: hasScope(a.scope, DRIVE_SCOPE) } }) }
  function driveFail(status, j) {
    var err = (j && j.error) || {}
    var reasons = [].concat((err.errors || []).map(function (x) { return x && x.reason }), (err.details || []).map(function (x) { return x && x.reason }), [err.status])
    var has = function (r) { return reasons.indexOf(r) >= 0 }
    var msg = String(err.message || '')
    if (status === 403 && (has('accessNotConfigured') || has('SERVICE_DISABLED') || /has not been used in project|is disabled/i.test(msg))) return uerr('drive-off', DMSG['drive-off'])
    if (status === 403 && (has('insufficientPermissions') || has('ACCESS_TOKEN_SCOPE_INSUFFICIENT') || /insufficient.*scope/i.test(msg))) return uerr('consent', DMSG.consent)
    if (status === 401) return uerr('auth', DMSG.auth)
    if (status === 403 && has('storageQuotaExceeded')) return uerr('quota', DMSG.quota)
    if (status === 429 || status >= 500 || status === 0) { var e = uerr('retry', '드라이브가 잠시 바빠요(' + (status || '연결 끊김') + ')'); e.retry = true; return e }
    return uerr('fail', '드라이브가 받지 않았어요(' + status + (msg ? ' · ' + msg.slice(0, 120) : '') + ')')
  }
  function readJson(r) { return r.text().then(function (t) { try { return JSON.parse(t) } catch (e) { return null } }) }
  function driveToken() {
    if (!(auth && auth.exp > Date.now() + 60000)) return Promise.reject(uerr('auth', DMSG.auth))
    if (!hasScope(auth.scope, DRIVE_SCOPE)) return Promise.reject(uerr('consent', DMSG.consent))
    return Promise.resolve(auth.access_token)
  }
  function dfetch(url, o) {
    return driveToken().then(function (tok) {
      o = o || {}
      var h = { Authorization: 'Bearer ' + tok }
      Object.keys(o.headers || {}).forEach(function (k) { h[k] = o.headers[k] })
      return fetch(url, { method: o.method || 'GET', headers: h, body: o.body })
    }).then(function (r) {
      if (r.ok) return r
      return readJson(r).then(function (j) { throw driveFail(r.status, j) })
    }, function (e) { if (e && e.code) throw e; throw driveFail(0, null) })
  }
  // 내 드라이브의 「change 보드 첨부」 폴더(drive.file 은 이 앱이 만든 것만 보이므로 찾기 = 전에 이 앱이 만든 것) — 없으면 만든다
  var folderP = null
  function folder() {
    if (folderP) return folderP
    var q = "name = '" + FOLDER_NAME + "' and mimeType = '" + FOLDER_MIME + "' and trashed = false"
    folderP = dfetch(DRIVE_API + '?spaces=drive&pageSize=1&fields=' + encodeURIComponent('files(id)') + '&q=' + encodeURIComponent(q))
      .then(function (r) { return r.json() })
      .then(function (j) {
        var f = j && j.files && j.files[0]
        if (f && f.id) return f.id
        return dfetch(DRIVE_API + '?fields=id', { method: 'POST', headers: { 'Content-Type': 'application/json; charset=UTF-8' },
          body: JSON.stringify({ name: FOLDER_NAME, mimeType: FOLDER_MIME }) }).then(function (r) { return r.json() }).then(function (d) { return d.id })
      })
    folderP.catch(function () { folderP = null })
    return folderP
  }
  function chunkSize() { var c = Number(window.CB_UPLOAD_CHUNK); var q = 256 * 1024; return c >= q && c % q === 0 ? c : 32 * q } // (8 MiB · 256 KiB 의 배수)
  function wait(ms) { return new Promise(function (r) { setTimeout(r, ms) }) }
  function putChunk(session, file, from, to, onSent) {
    return new Promise(function (resolve) {
      var x = new XMLHttpRequest()
      x.open('PUT', session)
      var size = file.size
      x.setRequestHeader('Content-Range', from == null ? 'bytes */' + size : size ? 'bytes ' + from + '-' + (to - 1) + '/' + size : 'bytes */0')
      if (from != null && onSent) x.upload.onprogress = function (e) { onSent(e.loaded) }
      x.onload = function () {
        var body = null
        try { body = JSON.parse(x.responseText || 'null') } catch (e) { body = null }
        resolve({ status: x.status, range: x.getResponseHeader('Range'), body: body })
      }
      x.onerror = x.ontimeout = function () { resolve({ status: 0 }) }
      x.send(from == null || !size ? null : file.slice(from, to))
    })
  }
  // 파일 하나 → { id, name, url, shared(회사 읽기 권한을 줬는지), shareError }. onProgress(보낸 바이트)
  function upload(file, onProgress) {
    var size = file.size, offset = 0, tries = 0, session = null
    var tell = function (n) { if (onProgress) onProgress(Math.min(size, n)) }
    var start = function (folderId) {
      return dfetch(UPLOAD_URL, { method: 'POST', headers: { 'Content-Type': 'application/json; charset=UTF-8', 'X-Upload-Content-Type': file.type || 'application/octet-stream', 'X-Upload-Content-Length': String(size) },
        body: JSON.stringify({ name: file.name, parents: [folderId] }) }).then(function (r) {
        session = r.headers.get('Location')
        if (!session) throw uerr('fail', '드라이브가 올릴 주소를 주지 않았어요')
      })
    }
    var step = function () {
      if (offset >= size && size > 0) return putChunk(session, file, null).then(handle)
      var to = Math.min(size, offset + chunkSize())
      var from = offset
      return putChunk(session, file, size ? from : 0, to, function (n) { tell(from + n) }).then(handle)
    }
    var handle = function (res) {
      if (res.status === 200 || res.status === 201) { tell(size); return res.body }
      if (res.status === 308) { var m = /bytes=\d+-(\d+)/.exec(res.range || ''); offset = m ? Number(m[1]) + 1 : 0; tries = 0; tell(offset); return step() }
      var e = driveFail(res.status, res.body)
      if (!e.retry || ++tries > 4) throw e
      return wait(Math.min(8000, 500 * Math.pow(2, tries))).then(function () { return putChunk(session, file, null) }).then(function (q) {
        if (q.status === 200 || q.status === 201) return handle(q)
        if (q.status === 308) return handle(q)
        throw driveFail(q.status, q.body)
      })
    }
    if (size > MAX_BYTES) return Promise.reject(uerr('fail', '5GB 가 넘는 파일은 올릴 수 없어요'))
    tell(0)
    return folder().then(start).then(step).then(function (body) {
      if (!body || !body.id) throw uerr('fail', '드라이브의 답을 읽지 못했어요')
      var out = { id: body.id, name: body.name || file.name, url: 'https://drive.google.com/file/d/' + body.id + '/view', shared: false, shareError: '' }
      if (!CFG.domain) return out
      // 회사 도메인 읽기 — 주소를 아는 회사 계정만 연다(찾기에는 안 나옴). 못 주면 그대로 두고 알린다(나만 여는 파일)
      return dfetch(DRIVE_API + '/' + encodeURIComponent(body.id) + '/permissions?fields=id', { method: 'POST', headers: { 'Content-Type': 'application/json; charset=UTF-8' },
        body: JSON.stringify({ type: 'domain', role: 'reader', domain: CFG.domain, allowFileDiscovery: false }) })
        .then(function () { out.shared = true; return out }, function (e) { out.shareError = (e && e.message) || String(e); return out })
    })
  }

  window.CB_SOURCE = { read: read, readQueues: readQueues, docs: docs, access: access, send: send, me: function () { return auth && auth.me },
    grant: grant, upload: upload, UPLOAD: { MAX_FILES: MAX_FILES, MAX_BYTES: MAX_BYTES, FOLDER: FOLDER_NAME } }

  // ---------- 설치한 앱: 서비스 워커(앱 껍데기만 — sw.js) ----------
  function registerSW() {
    try {
      var secure = location.protocol === 'https:' || location.hostname === 'localhost' || location.hostname === '127.0.0.1'
      if (secure && 'serviceWorker' in navigator) navigator.serviceWorker.register('sw.js', { scope: './' }).catch(function () {})
    } catch (e) {}
  }
  window.addEventListener('load', function () {
    registerSW()
    takeRedirect()
    if (auth) whoBar()
  })
  window.__cbAuth = { signOut: signOut, state: function () { return { signedIn: !!auth, me: auth && auth.me, standalone: IOS_STANDALONE } } }
})()
