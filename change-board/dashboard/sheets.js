// change 보드 — 데이터 출처: Google 로그인 + 시트(docs/CONTRACT.md 「새 구글 시트」 · 「대시보드」). 배포판에만 붙는다(tools/build.mjs).
//   · 로그인: Google Identity Services(토큰), 회사 도메인(CB_CONFIG.domain)만 — 다른 곳 계정은 돌려보낸다(userinfo 의 email · hd 확인)
//   · 범위: 들어올 때는 spreadsheets.readonly + openid email profile 만. 검수 · 피드백을 처음 보낼 때(그 단추를 누른 때)만
//     spreadsheets(쓰기)를 더 묻는다 — 보기만 하는 사람에게 「모든 스프레드시트 편집」 동의를 받지 않는다(include_granted_scopes)
//   · 시트: 보는 사람의 권한으로 Sheets API values 를 읽는다 — 시트를 공유받지 않은 사람은 아무것도 못 본다
//     read(): 「변경」 · 「정보」 · 「받은 사건」(1분마다) · docs(c): 「문서」에서 그 key 의 행만(자세히 보기를 열 때)
//     (v1.8) 「승인 요청」 · 「질문」 탭이 있으면 read() 에 함께, readQueues() 는 그 두 탭만(화면이 20초마다 — 종 · 알림)
//     (v1.20) 「요청」 탭(요청 장부)이 있으면 read() 에 함께(1분마다)
//     access(): 「받은 사건」 탭 보호의 requestingUserCanEdit 로 이 사람이 덧붙일 수 있는지(모르면 null — 그때는 403 으로 안다)
//     send(ev): 「받은 사건」에 A~E(시각 · 누가 · key · 종류 · 글) 한 줄만 values.append(RAW — 글이 수식으로 읽히지 않게)
//   · (약속 v1.3) 「새 요청」의 첨부: grant({ drive: true }) 가 쓰기 권한과 drive.file(이 앱이 만든 파일만)을 한 번의 동의로 함께 묻고
//     (보내기를 누른 그 자리에서), upload(file) 이 보내는 사람의 내 드라이브 「change 보드 첨부」 폴더(없으면 만듦)에 이어 올리기로
//     올린 뒤 회사 도메인 읽기 권한(allowFileDiscovery 거짓 — 주소를 아는 회사 계정만)을 준다. 드라이브가 막히면 까닭을 담은 오류(code)
//   · (약속 v1.4) 서랍에서 녹음한 음성(MediaRecorder — webm/opus, 사파리는 mp4)도 File 로 만들어 같은 upload 로 올린다
//   · (2026-12-19 dashboard-resumable-upload) 이어 올리기를 화면 이동 · 끊김 · 새로 고침에도 — 세션과 드라이브가 받은 바이트를 기억(IndexedDB),
//     다시 보이면 · 다시 연결되면 받은 양을 물어 그 다음부터, 진행률은 드라이브가 받은 바이트. pendingUploads() · forgetUpload() 로 서랍이 되살리고 지운다
//   · (2026-12-12 Q-1212-02) 로그인 이어 가기: 토큰(한 시간짜리 access token · 끝나는 때 · 범위 · 누구)은 localStorage(cb-auth)에 두어 새 탭 ·
//     다시 열기 · 새로 고침에도 그대로 쓰고, 마지막 회사 계정 메일만 cb-hint 에 남긴다(refresh token · 비밀값은 브라우저에 두지 않는다 — 없다).
//     토큰이 끝났으면 cb-hint 로 조용히 다시 받는다(requestAccessToken prompt 'none' + login_hint — 창 없이 닫히는 Google 팝업). 브라우저가 누르지
//     않은 팝업을 막거나(popup_failed_to_open) Google 이 다시 물어야 하면(interaction_required 등) 그때만 「계속하기」 단추(누르면 계정 고르기 없이).
//     열어 둔 탭은 끝나기 10분 전부터 사람이 화면을 누를 때 같은 방법으로 새로 받는다(팝업은 누른 직후에만 열리므로). 로그아웃은 둘 다 지운다.
//   · 아이폰 · 아이패드 홈 화면 앱(navigator.standalone)은 팝업이 토큰을 못 돌려주므로
//     Google 로 갔다 오는 방식(OAuth redirect, 주소 #fragment, 한 번 쓰는 state 확인) — 이 페이지 주소가 승인된 리디렉션 URI 여야 한다.
//     (이 방식은 조용히 이어 가기를 하지 않는다 — 단추를 누르면 cb-hint 로 계정 고르기만 건너뛴다)
// 옛 작업 흐름 대시보드(web/web.js)의 로그인 문 · 말투 · 드라이브 올리기(이어 올리기 · 오류 말)를 이어받은 새 파일이다(Code.gs 흉내 · 첨부 폴더 풀은 없다).
(function () {
  'use strict'
  var CFG = window.CB_CONFIG || {}
  var SCOPES = 'https://www.googleapis.com/auth/spreadsheets.readonly openid email profile'
  var WRITE_SCOPE = 'https://www.googleapis.com/auth/spreadsheets'
  var DRIVE_SCOPE = 'https://www.googleapis.com/auth/drive.file'
  var DRIVE_READ_SCOPE = 'https://www.googleapis.com/auth/drive.readonly' // (CS) 「현장 · CS」 위키 글 읽기 — 그 메뉴를 처음 열 때 따로 묻는다(cs · sales 역할자만)
  var EVENTS = '받은 사건'
  var ROLES = '역할' // (v1.3) 역할 데이터베이스 — 시트 주인이 고치는 탭(이메일 · 이름 · po · uiux · architect 체크박스)
  var ASKS = '승인 요청', QA = '질문' // (v1.8) 수집기가 비추는 두 탭 — 없으면(옛 수집기) 읽지 않는다(없는 범위는 batchGet 전체를 실패시킨다)
  var STATS = '통계', REVIEWERS = '검수자 평가' // (v1.13) 사람 · 유형 · 재작업 · 영상 통계 · 역할별 검수자 평가 — 없으면(옛 수집기) 읽지 않는다
  var THROUGHPUT = '처리 현황' // (v1.21) 일별 · 주별 처리 현황 — 없으면(옛 수집기) 읽지 않는다
  var ATLAS = '아키텍처' // (v1.29) 아키텍처 현황 — 자료는 볼 때 「아키텍처 <약칭>」에서(atlasDoc)
  var RULES = '컨스티튜션' // (v1.35) 저장소마다의 원칙(없으면 읽지 않음)
  var VALUES = '가치' // (v1.32) 비즈니스 가치 — change 마다 점수 · 근거 · 참여자(없으면 읽지 않음)
  var SCOUT = '조사' // (v1.14) 조사 에이전트가 찾은 것 — 수집기가 비춘다(없으면 읽지 않음)
  var REQUESTS = '요청' // (v1.20) 요청 장부 — 대시보드 · 채팅 · 음성 요청과 만든 change(수집기가 비춘다 · 없으면 읽지 않음)
  var TALK = '저널 의견', SEATS = '저널 의견 쓰기' // (v1.47) 저널의 반응 · 의견 — 앞은 수집기가 비추는 탭, 뒤는 사람마다 자기 칸에만 쓰는 자리(없으면 읽지도 쓰지도 않음)
  var API = 'https://sheets.googleapis.com/v4/spreadsheets/'
  var KEY = 'cb-auth'
  var HINT_KEY = 'cb-hint' // 마지막으로 들어온 회사 계정 메일 — 조용히 이어 가기(login_hint)에만 쓴다
  var RENEW_BEFORE = 10 * 60000 // 열어 둔 탭: 끝나기 10분 전부터 사람이 누를 때 새 토큰을 받는다
  var auth = null // {access_token, exp, scope, me: {email, name}}
  var waiters = []
  var upgrade = null // 쓰기 권한을 더 받는 중: {resolve, reject, me}
  var silent = null // 끝난 토큰을 조용히 다시 받기: null(아직) · 'trying' · 'failed'(단추를 보임)
  var renewingAt = 0 // 열어 둔 탭에서 끝나기 전에 새로 받기 시작한 때(1분이 지나도 답이 없으면 없던 일로)
  var renewNotBefore = 0 // 새로 받기에 실패하면 5분 동안은 누를 때마다 다시 하지 않는다
  function hasScope(granted, s) { return (' ' + String(granted || '') + ' ').indexOf(' ' + s + ' ') >= 0 }
  function valid(a) { return !!(a && a.access_token && a.me && a.me.email && a.exp > Date.now() + 60000) }
  var store = (function () { try { var s = window.localStorage; s.getItem(KEY); return s } catch (e) { return null } })()
  function sget(k) { try { return store ? store.getItem(k) : null } catch (e) { return null } }
  function sset(k, v) { try { if (store) store.setItem(k, v) } catch (e) {} }
  function sdel(k) { try { if (store) store.removeItem(k) } catch (e) {} }
  function parse(s) { try { return JSON.parse(s || 'null') } catch (e) { return null } }
  ;(function () {
    var kept = parse(sget(KEY))
    if (!kept) { // 옛 판은 이 탭에만(sessionStorage) 두었다 — 남은 토큰은 옮겨 온다
      try { kept = parse(sessionStorage.getItem(KEY)); sessionStorage.removeItem(KEY) } catch (e) { kept = null }
      if (valid(kept)) sset(KEY, JSON.stringify(kept))
    }
    if (valid(kept)) auth = kept
    else if (kept) sdel(KEY) // 끝난 토큰은 지운다(계정 메일은 cb-hint 에 남는다)
    if (auth && !sget(HINT_KEY)) sset(HINT_KEY, auth.me.email)
  })()
  var hint = sget(HINT_KEY) || ''

  // ---------- 로그인 ----------
  function ready() { return valid(auth) ? Promise.resolve(auth) : new Promise(function (r) { waiters.push(r); gate() }) }
  function signedIn(a) {
    auth = a
    sset(KEY, JSON.stringify(a))
    hint = a.me.email
    sset(HINT_KEY, hint)
    silent = null
    renewingAt = 0
    renewNotBefore = 0
    hideGate()
    var w = waiters.splice(0)
    w.forEach(function (r) { r(a) })
    whoBar()
  }
  function dropToken() { auth = null; sdel(KEY) }
  function signOut() {
    try { if (auth && window.google && google.accounts) google.accounts.oauth2.revoke(auth.access_token, function () {}) } catch (e) {}
    dropToken()
    sdel(HINT_KEY) // 로그아웃하면 조용히 이어 가지 않는다
    // (2026-12-19 dashboard-resumable-upload) 이 기기에 둔 올리기 기록 · 파일도 멈추고 지운다 — 세션 주소는 토큰 없이 그 사람 드라이브에
    // 쓰는 열쇠라 공용 기기에 남기지 않는다(계정을 바꾸는 길도 모두 여기를 지난다)
    var gone = false, go = function () { if (!gone) { gone = true; location.reload() } }
    clearUploads().then(go, go)
    setTimeout(go, 3000)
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
        if (quiet()) { quietFail(e && e.type); return }
        gateMsg('로그인하지 못했어요 — ' + why + '. 다시 눌러 주세요.', true)
      },
    })
    return client
  }
  function renewing() { return !!renewingAt && Date.now() - renewingAt < 60000 }
  function quiet() { return silent === 'trying' || renewing() }
  // 조용히 받지 못함: 열어 둔 탭에서 토큰이 아직 남았으면 그대로(다음 누름에 다시), 끝났으면 「계속하기」 단추
  function quietFail(why) {
    if (renewing()) renewNotBefore = Date.now() + 5 * 60000
    renewingAt = 0
    if (valid(auth)) { if (silent === 'trying') silent = null; return }
    silent = 'failed'
    gate()
    gateMsg(why === 'popup_failed_to_open'
      ? '눌러서 계속하세요 — 이 브라우저에서 www.example.com의 팝업을 허용하면 다음부터는 누르지 않아도 자동으로 연결돼요.'
      : '눌러서 계속하세요.')
  }
  function onToken(r) {
    if (upgrade) { var u = upgrade; upgrade = null; onUpgrade(r, u); return }
    var q = quiet()
    if (!r || r.error || !r.access_token) {
      if (q) { quietFail(r && r.error); return }
      gateMsg('로그인하지 못했어요 — ' + ((r && (r.error_description || r.error)) || '알 수 없는 오류'), true); return
    }
    var t = { access_token: r.access_token, exp: Date.now() + (Number(r.expires_in) || 3600) * 1000, scope: String(r.scope || '') }
    var want = q ? ((renewing() && auth && auth.me.email) || hint) : ''
    fetch('https://www.googleapis.com/oauth2/v3/userinfo', { headers: { Authorization: 'Bearer ' + t.access_token } })
      .then(function (x) { if (!x.ok) throw new Error('사용자 정보를 읽지 못했어요(' + x.status + ')'); return x.json() })
      .then(function (u) {
        var email = String(u.email || '')
        var dom = email.split('@')[1] || ''
        // 조용히 받은 토큰은 그 계정(cb-hint · 지금 계정)의 것만 — 다르면 돌려주고 단추로
        if (want && email !== want) {
          try { google.accounts.oauth2.revoke(t.access_token, function () {}) } catch (e) {}
          quietFail('account')
          return
        }
        // (회사 계정만 — hd 는 Google 이 보증하는 Workspace 도메인, 메일 도메인도 같아야 한다)
        if (CFG.domain && (dom !== CFG.domain || u.hd !== CFG.domain)) {
          try { google.accounts.oauth2.revoke(t.access_token, function () {}) } catch (e) {}
          if (q) { renewingAt = 0; dropToken(); sdel(HINT_KEY); hint = ''; silent = 'failed' }
          gateMsg(CFG.domain + ' 계정으로만 들어올 수 있어요 — 회사 계정으로 다시 로그인해 주세요.', true)
          return
        }
        t.me = { email: email, name: String(u.name || '').trim() }
        signedIn(t)
      })
      .catch(function (e) { if (q) { quietFail(''); return } gateMsg(String((e && e.message) || e), true) })
  }
  // GIS 스크립트(async)가 올 때까지 — 오지 않으면 null
  function whenGis(cb) {
    var n = 0
    ;(function tick() {
      var c = tokenClient()
      if (c || ++n > 100) { cb(c); return }
      setTimeout(tick, 100)
    })()
  }
  // 끝난 토큰을 조용히: 마지막 계정으로 prompt 'none'(화면 없이). 갔다 오기 방식(아이폰 홈 화면 앱)은 하지 않는다 — 단추에서 계정 고르기만 건너뜀
  function trySilent() {
    gateMsg(hint + ' 계정으로 연결 중이에요…')
    whenGis(function (c) {
      if (silent !== 'trying') return
      if (!c) { quietFail('gis'); return }
      var go = function () {
        if (silent !== 'trying') return
        c.requestAccessToken({ prompt: 'none', login_hint: hint })
        setTimeout(function () { if (silent === 'trying') quietFail('') }, 20000) // 답이 없으면 단추로
      }
      // 뒤에 숨은 탭이면 볼 때까지 미룬다(사이트 팝업을 허용한 사람에게 다른 일 하는 중에 창이 뜨지 않게)
      if (!document.hidden) { go(); return }
      document.addEventListener('visibilitychange', function on() {
        if (document.hidden) return
        document.removeEventListener('visibilitychange', on)
        go()
      })
    })
  }
  // 열어 둔 탭: 끝나기 10분 전부터 사람이 화면을 누르면 그 누름으로 새 토큰을 조용히(팝업은 누른 직후에만 열린다).
  // 화면이 같은 누름으로 쓰기 권한을 묻는 중이면(upgrade) 그쪽이 먼저 — 그래서 화면의 click 처리 뒤(setTimeout 0)에 본다
  function needRenew() {
    return !!(auth && auth.me && !upgrade && !renewing() && silent !== 'trying' && auth.exp - Date.now() < RENEW_BEFORE && Date.now() >= renewNotBefore
      && !(gateEl && !gateEl.hidden) && !(IOS_STANDALONE || CFG.signIn === 'redirect'))
  }
  document.addEventListener('click', function () {
    if (!needRenew()) return
    setTimeout(function () {
      if (!needRenew()) return
      var c = tokenClient()
      if (!c) return
      renewingAt = Date.now()
      c.requestAccessToken({ prompt: 'none', login_hint: auth.me.email })
    }, 0)
  }, true)
  // 다른 탭이 새 토큰을 받으면 이 탭도 그대로 쓴다
  window.addEventListener('storage', function (e) {
    if (e.key !== KEY) return
    var k = parse(e.newValue)
    if (valid(k) && (!auth || k.exp > auth.exp)) signedIn(k)
  })
  // 쓰기 권한을 더 받은 토큰: 같은 사람인지(다른 계정을 고르면 돌려준다) · 쓰기 범위가 정말 들었는지(세부 동의에서 뺄 수 있다)
  function onUpgrade(r, u) {
    if (!r || r.error || !r.access_token) { u.reject(new Error('쓰기 권한을 받지 못해 보내지 않았어요 — ' + ((r && (r.error_description || r.error)) || '알 수 없는 오류') + '.')); return }
    if (u.need === DRIVE_READ_SCOPE) { if (!hasScope(r.scope, DRIVE_READ_SCOPE)) { u.reject(new Error('구글 드라이브 읽기 권한을 허락하지 않았어요 — 위키를 보려면 다시 눌러 「Google 드라이브 파일 보기」를 허락해 주세요.')); return } }
    else if (u.need === DRIVE_SCOPE) { if (!hasScope(r.scope, DRIVE_SCOPE)) { u.reject(new Error('드라이브 파일 권한을 허락하지 않아 보내지 않았어요 — 다시 눌러 허락해 주세요.')); return } }
    else if (!hasScope(r.scope, WRITE_SCOPE)) { u.reject(new Error('시트 편집 권한을 허락하지 않아 보내지 않았어요 — 보내려면 다시 눌러 「스프레드시트 보기 · 수정」을 허락해 주세요.')); return }
    fetch('https://www.googleapis.com/oauth2/v3/userinfo', { headers: { Authorization: 'Bearer ' + r.access_token } })
      .then(function (x) { if (!x.ok) throw new Error('사용자 정보를 읽지 못했어요(' + x.status + ')'); return x.json() })
      .then(function (p) {
        if (String(p.email || '') !== u.me.email) {
          try { google.accounts.oauth2.revoke(r.access_token, function () {}) } catch (e) {}
          throw new Error('다른 계정(' + String(p.email || '?') + ')으로 허락했어요 — ' + u.me.email + ' 로 다시 눌러 주세요.')
        }
        var t = { access_token: r.access_token, exp: Date.now() + (Number(r.expires_in) || 3600) * 1000, scope: String(r.scope || ''), me: u.me }
        auth = t
        sset(KEY, JSON.stringify(t))
        u.resolve(t)
      })
      .catch(function (e) { u.reject(e instanceof Error ? e : new Error(String(e))) })
  }
  // 쓰기 토큰 — 단추를 누른 그 자리에서 부른다(팝업은 사람이 누른 직후에만 열린다). opt.drive: 드라이브(drive.file)도 같은 동의로 —
  // 세부 동의에서 드라이브만 빼면 쓰기 토큰은 그대로 쓰고, 올리기가 「허락하지 않음」으로 멈춘다(글은 보낼 수 있다)
  function writeAuth(opt) {
    var want = opt && opt.only ? opt.only : [WRITE_SCOPE].concat(opt && opt.drive ? [DRIVE_SCOPE] : [])
    if (!valid(auth)) {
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
      upgrade = { resolve: resolve, reject: reject, me: me, need: want[0] }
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
  // 단추: 마지막 계정이 있으면 login_hint 로 계정 고르기를 건너뛴다(이미 허락했으면 창이 저절로 닫힌다)
  function signIn() {
    if (IOS_STANDALONE || CFG.signIn === 'redirect') { redirectSignIn(SCOPES, hint); return }
    var c = tokenClient()
    if (!c) { gateMsg('Google 로그인을 불러오는 중이에요 — 잠시 뒤 다시 눌러 주세요.', true); return }
    c.requestAccessToken(hint ? { prompt: '', login_hint: hint } : { prompt: '' })
  }

  // ---------- 로그인 문(처음, 그리고 토큰이 끝났는데 조용히 다시 받지 못했을 때) ----------
  var gateEl = null
  function gate() {
    if (!gateEl) {
      var d = document.createElement('div')
      d.className = 'cb-gate'
      d.setAttribute('role', 'dialog')
      d.setAttribute('aria-modal', 'true')
      d.setAttribute('aria-labelledby', 'cbGateTitle')
      d.innerHTML = '<div class="cb-card"><h2 id="cbGateTitle">소프트웨어 공장</h2>'
        + '<p class="cb-sub"></p>'
        + (CFG.clientId ? '<button type="button" class="btn primary cb-in" hidden></button>' : '<p class="cb-msg bad">Google 로그인 설정(클라이언트 ID)이 아직 없어요 — 관리자가 설정하면 열려요.</p>')
        + '<p class="cb-msg" role="status" aria-live="polite"></p>'
        + '<p class="cb-foot">들어올 때는 시트 읽기 권한만 물어요. 검수 · 피드백을 보낼 때만 시트 편집 권한을 따로 묻습니다.</p></div>'
      document.body.appendChild(d)
      gateEl = d
      var b = d.querySelector('.cb-in')
      if (b) b.addEventListener('click', signIn)
    }
    gateEl.hidden = false
    renewingAt = 0 // (열어 둔 탭의 새로 받기가 늦게 답하면 보통 로그인처럼 받는다)
    // 마지막 계정이 있으면 먼저 조용히(단추 없이 「연결 중」) — 못 하면 quietFail 이 단추를 보인다
    if (silent === null && hint && CFG.clientId && !(IOS_STANDALONE || CFG.signIn === 'redirect')) {
      silent = 'trying'
      paintGate()
      trySilent()
      return
    }
    paintGate()
  }
  function paintGate() {
    var sub = gateEl.querySelector('.cb-sub'), b = gateEl.querySelector('.cb-in')
    sub.textContent = (hint ? hint + ' 계정으로 계속해요. ' : CFG.domain ? CFG.domain + ' Google 계정으로 로그인하세요. ' : '')
      + 'change 보드 시트를 볼 수 있는 사람만 들어올 수 있어요.'
    if (!b) return
    b.textContent = hint ? '계속하기' : 'Google 계정으로 로그인'
    var show = silent !== 'trying'
    if (show && b.hidden) setTimeout(function () { b.focus() }, 50)
    b.hidden = !show
  }
  function hideGate() { if (gateEl) gateEl.hidden = true }
  // 로그인이 끝나 사람이 눌러야 이어지는가(조용히 받는 중이면 아직 아님) — 틀어 둔 TV 모드가 소식을 가리고 알린다
  function signedOut() { return !!(gateEl && !gateEl.hidden && silent !== 'trying') }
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
  function api(path, quiet) { // quiet — 로그인이 끝났어도 로그인 창을 띄우지 않고 code 'login' 으로 끝낸다(그림 읽기)
    var over = function () { var e = new Error('로그인이 끝났어요'); e.code = 'login'; return Promise.reject(e) }
    return (quiet && !valid(auth) ? over() : ready()).then(function (a) {
      return fetch(API + encodeURIComponent(CFG.sheetId) + path, { headers: { Authorization: 'Bearer ' + a.access_token } })
    }).then(function (r) {
      if (r.status === 401) { if (quiet) return over(); dropToken(); return api(path) }
      // (2026-12-19 V-1219-03) 권한 없음 — 화면이 빈 보드 대신 안내 · 「권한 요청」(Google 시트의 공식 「액세스 요청」 화면)을 보이도록
      // 까닭 낱말(code)과 HTTP 상태를 붙인다. Sheets API 는 공유받지 않은 사람에게 403, 없는 시트(지워짐 · 주소가 바뀜)에 404 를 준다
      if (r.status === 403 || r.status === 404) {
        var e = new Error(r.status === 404 ? '이 시트를 찾지 못했어요 — 볼 권한이 없거나 시트 주소가 바뀌었어요.' : '이 시트를 볼 권한이 없어요 — 시트 주인에게 공유를 부탁해 주세요.')
        e.code = 'no-access'
        e.status = r.status
        throw e
      }
      if (!r.ok) return r.text().then(function (t) { var e = new Error('시트 API ' + r.status + ': ' + t.slice(0, 160)); e.status = r.status; throw e })
      return r.json()
    })
  }
  var q = function (t) { return encodeURIComponent("'" + t + "'") }
  function batch(ranges, quiet) {
    return api('/values:batchGet?majorDimension=ROWS&valueRenderOption=FORMATTED_VALUE&dateTimeRenderOption=FORMATTED_STRING'
      + ranges.map(function (r) { return '&ranges=' + r }).join(''), quiet).then(function (j) { return (j.valueRanges || []).map(function (v) { return v.values || [] }) })
  }
  // 시트 이름 · 「받은 사건」 탭 보호(이 사람이 고칠 수 있는지) — 한 번만 읽는다(실패하면 다음 읽기 때 다시)
  var metaP = null, metaAt = 0
  function meta() {
    // (v1.8) 「승인 요청」 · 「질문」 · (v1.13) 「통계」 · 「검수자 평가」 · (v1.14) 「조사」 · (v1.20) 「요청」 · (v1.21) 「처리 현황」 탭이 아직 없으면(수집기를 막 올린 때) 10분마다 한 번 다시 본다
    if (metaP && metaAt && Date.now() - metaAt > 600000) metaP.then(function (m) { if ((!m.hasAsks || !m.hasQa || !m.hasStats || !m.hasReviewers || !m.hasScout || !m.hasRequests || !m.hasThroughput || !m.hasAtlas || !m.hasValues || !m.hasRules || !m.hasEffort || !m.hasPreviews || !m.hasTalk) && Date.now() - metaAt > 600000) metaP = null }, function () {})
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
        return { title: (j.properties && j.properties.title) || '', write: write, hasEvents: !!sh, hasRoles: has(ROLES), hasAsks: has(ASKS), hasQa: has(QA),
          hasStats: has(STATS), hasReviewers: has(REVIEWERS), hasScout: has(SCOUT), hasRequests: has(REQUESTS), hasThroughput: has(THROUGHPUT), hasAtlas: has(ATLAS), hasValues: has(VALUES), hasRules: has(RULES), hasEffort: has('예상 시간') && has('예상 식'), hasPreviews: has(PREVIEWS), hasTalk: has(TALK) && has(SEATS) }
      })
      metaP.catch(function () { metaP = null })
    }
    return metaP
  }
  function read(again) {
    var m = meta().catch(function () { return { title: '', write: null, hasEvents: true } })
    return m.then(function (mt) {
      var ranges = [q('변경'), q('정보')]
      if (mt.hasEvents) ranges.push(q(EVENTS) + '!A1:G')
      var qi = ranges.length
      if (mt.hasAsks) ranges.push(q(ASKS))
      if (mt.hasQa) ranges.push(q(QA))
      var si = ranges.length // (v1.13)
      if (mt.hasStats) ranges.push(q(STATS))
      if (mt.hasReviewers) ranges.push(q(REVIEWERS))
      var ci = ranges.length // (v1.14) 「조사」
      if (mt.hasScout) ranges.push(q(SCOUT))
      var ri = ranges.length // (v1.20) 「요청」
      if (mt.hasRequests) ranges.push(q(REQUESTS))
      var ti = ranges.length // (v1.21) 「처리 현황」
      if (mt.hasThroughput) ranges.push(q(THROUGHPUT))
      var ai = ranges.length // (v1.29) 「아키텍처」
      if (mt.hasAtlas) ranges.push(q(ATLAS))
      var vi = ranges.length // (v1.32) 「가치」
      if (mt.hasValues) ranges.push(q(VALUES))
      var ui = ranges.length // (v1.35) 「컨스티튜션」
      if (mt.hasRules) ranges.push(q(RULES))
      var fi = ranges.length // (v1.43) 「예상 시간」 · 「예상 식」
      if (mt.hasEffort) ranges.push(q('예상 시간'), q('예상 식'))
      var li = ranges.length // (v1.47) 「저널 의견」
      if (mt.hasTalk) ranges.push(q(TALK))
      // (v1.3) 「역할」은 값 그대로(체크박스 = 참 · 거짓) 따로 읽는다 — 못 읽으면 null(화면은 「쓸 수 있는 사람 = 모든 역할」로)
      var roles = mt.hasRoles ? api('/values/' + q(ROLES) + '!A2:G?majorDimension=ROWS&valueRenderOption=UNFORMATTED_VALUE')
        .then(function (j) { return j.values || [] }, function () { return null }) : Promise.resolve(null)
      return Promise.all([batch(ranges), roles]).then(function (x) {
        var r = x[0]
        return { kind: 'sheet', change: r[0], info: r[1], events: mt.hasEvents ? r[2] : null, roles: x[1], title: mt.title,
          asks: mt.hasAsks ? r[qi] : null, qa: mt.hasQa ? r[qi + (mt.hasAsks ? 1 : 0)] : null,
          stats: mt.hasStats ? r[si] : null, reviewers: mt.hasReviewers ? r[si + (mt.hasStats ? 1 : 0)] : null, scout: mt.hasScout ? r[ci] : null,
          requests: mt.hasRequests ? r[ri] : null,
          atlas: mt.hasAtlas ? r[ai] : null, // (v1.29)
          values: mt.hasValues ? r[vi] : null, // (v1.32)
          constitutions: mt.hasRules ? r[ui] : null, // (v1.35)
          effort: mt.hasEffort ? r[fi] : null, effortFit: mt.hasEffort ? r[fi + 1] : null, // (v1.43)
          talk: mt.hasTalk ? r[li] : null, // (v1.47)
          throughput: mt.hasThroughput ? r[ti] : null } // (v1.21)
      }).catch(function (e) { // (v1.47) 열어 둔 사이에 탭이 없어졌으면(저널 의견을 끔) 탭 목록부터 한 번 다시 읽는다
        if (again === true || !e || e.status !== 400 || !mt.hasTalk) throw e
        metaP = null
        return read(true)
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
    marketing: 1, 'marketing-skip': 1, // (v1.9 마케팅 · 홍보)
    video: 1, // (v1.10 영상 만들기)
    'qa-ask': 1, // (v1.25 change 카드 질문하기)
    'impact-report': 1, // (v1.38 상세 영향도 보고서 만들기)
    unwait: 1, // (v1.30 기다림 풀기)
    'request-drop': 1, // (v1.40 새 요청 버리기)
    value: 1, // (v1.32 비즈니스 가치 점수)
    'opinion-send': 1, 'opinion-lane': 1, // (v1.47 의견을 공식 피드백으로 · 갈래 넘기기 — 권한자만)
    effort: 1, // (v1.43 모델 · 생각 깊이 · 화면 시안 바꾸기)
    'scout-deepen': 1, 'scout-adopt': 1, 'scout-drop': 1, 'scout-request': 1, 'atlas-refresh': 1 } // (v1.29 아키텍처 갱신 요청) (v1.14 조사 — 추가 조사 · 채택 · 버림 · 조사 요청)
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
            dropToken()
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
  // (v1.29) 아키텍처 자료 한 조각(core · symbols · erd · specs · spec-… · notes) → 값. 자료 탭은 이름 · 판 · 차례(i/n) · 내용(gzip → base64).
  // 앞의 세 칸만 읽어 자리를 찾고 그 줄만 읽는다. 그 사이 다시 써졌으면(이름 · 판 · 차례가 다름) 자리부터 다시 — 판이 섞인 것은 잇지 않는다
  var atlasDir = {}
  function atlasDoc(repo, name, again) {
    var tab = q(ATLAS + ' ' + repo), d = atlasDir[repo]
    if (!d || Date.now() - d.at > 60000 || again) d = atlasDir[repo] = { at: Date.now(), rows: batch([tab + '!A2:C']).then(function (r) { return r[0] }) }
    d.rows.catch(function () { delete atlasDir[repo] })
    return d.rows.then(function (rows) {
      var at = [], ver = null
      rows.forEach(function (x, i) { if (x[0] === name && (ver === null || x[1] === ver)) { ver = x[1]; at.push({ row: i + 2, part: String(x[2] || '') }) } })
      var n = at.length ? +at[0].part.split('/')[1] : 0
      var retry = function () {
        if ((again || 0) >= 3) throw Object.assign(new Error(at.length ? '자료를 다시 싣는 중이에요 — 잠시 뒤 다시 읽어 주세요.' : '이 자료가 아직 시트에 없어요.'), at.length ? {} : { code: 'absent' }) // 아직 만들지 않은 것과 읽지 못한 것을 가른다
        return new Promise(function (ok) { setTimeout(ok, 1500) }).then(function () { return atlasDoc(repo, name, (again || 0) + 1) })
      }
      if (!at.length && /^(notes|rel|scopes)$/.test(name)) return null // (설명 · (v1.45) 스펙끼리의 이음 · 고른 시험은 없을 수 있다 — 기다리지 않는다)
      if (at.length !== n || !n) return retry()
      return batch([tab + '!A' + at[0].row + ':D' + at[n - 1].row]).then(function (r) {
        var got = r[0], ok = got.length === n && got.every(function (x, i) { return x[0] === name && x[1] === ver && x[2] === (i + 1) + '/' + n })
        if (!ok) return retry()
        var bin = atob(got.map(function (x) { return x[3] }).join('')), u = new Uint8Array(bin.length)
        for (var i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i)
        return new Response(new Blob([u]).stream().pipeThrough(new DecompressionStream('gzip'))).json()
      })
    })
  }
  // 그림 — 드라이브가 이 브라우저에 그림을 주지 않을 때(구글 로그인이 실려 가지 않음 · 다른 계정) 이 로그인으로 보인다. 새 권한은 묻지 않는다.
  //  작은 그림: 숨긴 탭 「미리보기」의 그 한 칸(수집기 previews.py). 화면에 함께 나온 것을 모아 자리(A 열)와 그 줄들만, 두 번에 읽는다. 1분 읽기에는 넣지 않는다.
  //  원본: 이미 허락한 드라이브 권한이 있는 사람만 — 「현장 · CS」의 읽기 권한이면 모든 그림, 첨부 권한(drive.file)이면 이 앱으로 올린 자기 그림.
  // → { blob } 또는 { why: login(로그인이 끝남) · denied(볼 권한이 없거나 지워짐) · none(모름) }
  var PREVIEWS = '미리보기', pvDir = null, pvWait = null
  function pvIndex(again) {
    if (!pvDir || again || Date.now() - pvDir.at > 60000) {
      var d = pvDir = { at: Date.now(), rows: batch([q(PREVIEWS) + '!A2:A'], true).then(function (r) { var at = {}; r[0].forEach(function (x, i) { if (x[0]) at[x[0]] = i + 2 }); return at }) }
      d.rows.catch(function () { if (pvDir === d) pvDir = null })
    }
    return pvDir.rows
  }
  function pvRead(ids, again) {
    return pvIndex(again).then(function (at) {
      var hit = ids.filter(function (i) { return at[i] })
      if (!hit.length) return {}
      return batch(hit.map(function (i) { return q(PREVIEWS) + '!A' + at[i] + ':C' + at[i] }), true).then(function (r) {
        var out = {}, moved = []
        hit.forEach(function (i, k) { var x = (r[k] || [])[0] || []; if (x[0] === i && x[2]) out[i] = x[2]; else moved.push(i) }) // 그 사이 줄이 바뀜 — 자리부터 한 번 더
        return moved.length && !again ? pvRead(moved, true).then(function (m) { return Object.assign(out, m) }) : out
      })
    })
  }
  function preview(id) {
    if (!pvWait) {
      var w = pvWait = { ids: [] }
      w.done = new Promise(function (ok) { setTimeout(ok, 80) }).then(function () { pvWait = null; return metaP || {} }).then(function (m) { return m.hasPreviews ? pvRead(w.ids) : {} })
    }
    if (pvWait.ids.indexOf(id) < 0) pvWait.ids.push(id)
    return pvWait.done.then(function (got) {
      if (!got[id]) return null
      var bin = atob(got[id]), u = new Uint8Array(bin.length)
      for (var i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i)
      return new Blob([u], { type: 'image/jpeg' })
    })
  }
  function original(id) {
    var all = hasScope(auth.scope, DRIVE_READ_SCOPE)
    if (!all && !hasScope(auth.scope, DRIVE_SCOPE)) return Promise.resolve({ why: 'none' })
    return fetch(DRIVE_API + '/' + encodeURIComponent(id) + '?alt=media&supportsAllDrives=true', { headers: { Authorization: 'Bearer ' + auth.access_token } }).then(function (r) {
      if (r.ok) return r.blob().then(function (b) { return /^image\//.test(b.type) ? { blob: b } : { why: 'none' } })
      return { why: r.status === 401 ? 'login' : all && (r.status === 403 || r.status === 404) ? 'denied' : 'none' }
    })
  }
  function pic(id, big) {
    if (!valid(auth)) return Promise.resolve({ why: 'login' }) // 그림 때문에 로그인 창을 띄우지 않는다
    return (big ? Promise.resolve(null) : preview(id).catch(function (e) { if (e && e.code === 'login') throw e; return null })).then(function (b) { return b ? { blob: b } : !valid(auth) ? { why: 'login' } : original(id) }).catch(function (e) { return { why: e && e.code === 'login' ? 'login' : 'none' } })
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
    if (status === 408 || status === 429 || status >= 500 || status === 0) { var e = uerr('retry', '드라이브가 잠시 바빠요(' + (status || '연결 끊김') + ')'); e.retry = true; return e }
    return uerr('fail', '드라이브가 받지 않았어요(' + status + (msg ? ' · ' + msg.slice(0, 120) : '') + ')')
  }
  function readJson(r) { return r.text().then(function (t) { try { return JSON.parse(t) } catch (e) { return null } }) }
  // (2026-12-19 dashboard-resumable-upload) 토큰이 끝났으면(한 시간) 실패로 끝내지 않고 로그인 문이 새 토큰을 받을 때까지 기다린다(조용히 · 막히면 「계속하기」).
  // 이어 올리기 주소(세션)에 보내는 조각은 토큰을 싣지 않으므로 여기를 지나지 않는다 — 토큰이 끝나도 조각은 계속 올라간다
  function driveToken() {
    return (valid(auth) ? Promise.resolve(auth) : ready()).then(function (a) {
      if (!hasScope(a.scope, DRIVE_SCOPE)) throw uerr('consent', DMSG.consent)
      return a.access_token
    })
  }
  function dfetch(url, o, again) {
    return driveToken().then(function (tok) {
      o = o || {}
      var h = { Authorization: 'Bearer ' + tok }
      Object.keys(o.headers || {}).forEach(function (k) { h[k] = o.headers[k] })
      return fetch(url, { method: o.method || 'GET', headers: h, body: o.body })
    }).then(function (r) {
      if (r.ok) return r
      if (r.status === 401 && !again) { dropToken(); return dfetch(url, o, true) } // 끝난 토큰 — 새로 받아 한 번 더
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
  // ---------- (2026-12-19 dashboard-resumable-upload) 이어 올리기 — 화면을 옮겼다 와도 · 새로 고침 뒤에도 받은 데부터 ----------
  // 휴대폰에서 녹화를 올리다 다른 앱 · 탭에 다녀오면 처음부터 다시 올라가던 결함(녹화 54MB, 57% → 85% 중)을 고친다. 예전 판의 까닭:
  //   ① upload() 를 부를 때마다 새 세션 — 실패한 뒤 다시 보내면 0 바이트부터  ② 끊긴 뒤 「어디까지 받았나」를 한 번만 묻고, 그 물음도 끊기면(화면에
  //   돌아온 직후 흔함) 곧바로 실패  ③ 숨은 화면 · 끊긴 동안에도 재시도 횟수(4번)를 써 버림  ④ 멈춘(얼은) 연결을 알아채지 못함  ⑤ 진행률이 브라우저가
  //   내보낸 바이트(드라이브가 받은 것이 아님)  ⑥ 새로 고침(안드로이드가 뒤에 둔 탭을 다시 읽음)이면 모두 잃음.
  // 이제는: 파일마다 작업(task) 하나 — 세션 주소 · 드라이브가 받았다고 답한 바이트(offset)를 메모리와 IndexedDB 에 두고, 조각(8 MiB)마다 올린다.
  //   끊기면(연결 끊김 · 408 · 429 · 5xx · 멈춤) 기다렸다 「bytes */총」으로 받은 양을 물어 그 다음부터. 화면이 다시 보이거나(visibilitychange ·
  //   pageshow) 다시 연결되면(online) 기다리던 작업을 곧바로 깨우고, 조각이 걸려 있으면 잠시 보고 움직이지 않으면 끊고 물어 이어 간다.
  //   숨은 화면에서도 브라우저가 허락하는 만큼은 계속 올린다(멈추지 않음). 진행률은 드라이브가 받았다고 답한 바이트(Range)로만 센다.
  //   파일은 IndexedDB 에 잠시 둬(512 MiB 까지) 새로 고침 뒤 서랍이 되살려 이어 올리고, 다 올리면 파일은 지우고 결과만 — 요청을 보내면 결과도 지운다.
  //   세션이 없어졌으면(404 · 410 — 일주일이 지남) 그때만 처음부터. 서비스 워커로 올리지 않는 까닭은 design.md 「결정 3」.
  var UP_KIB = 256 * 1024
  var knob = function (k, d) { var v = Number(window[k]); return v > 0 ? v : d } // (시험 손잡이 — 운영에서는 기본값)
  function chunkSize() { var c = Number(window.CB_UPLOAD_CHUNK); return c >= UP_KIB && c % UP_KIB === 0 ? c : 32 * UP_KIB } // (8 MiB · 256 KiB 의 배수)
  var MAX_FAILS = 8 // 화면이 보이고 연결된 채로 연달아 이만큼 끊기면 멈추고 알린다(세션 · 받은 양은 남김 — 다시 보내면 이어서)
  var SESSION_TTL = 6 * 24 * 3600000 // 드라이브 이어 올리기 세션은 일주일 — 하루 여유를 두고 그 뒤 기록은 지운다
  var tasks = {} // key → 작업
  function owner() { return (auth && auth.me && auth.me.email) || hint || '' }
  // 같은 파일 = 같은 계정 · 이름 · 크기 · 고친 때 · 형식(다른 계정의 세션은 쓰지 않는다 — 그 사람 드라이브로 올라가므로)
  function upKey(file, who) { return [who || owner(), file.name, file.size, file.lastModified || 0, file.type || ''].join('\n') }

  // IndexedDB: meta(작은 기록 — 자주 고침) · blob(파일 — 한 번만 씀). 못 쓰면(사생활 보호 창 · 공간 없음) 메모리로만 — 이 탭에서는 그대로 이어 올린다
  var udbP = null
  function udb() {
    if (udbP) return udbP
    udbP = new Promise(function (resolve, reject) {
      var rq = window.indexedDB.open('change-board-uploads', 1)
      rq.onupgradeneeded = function () {
        var db = rq.result
        if (!db.objectStoreNames.contains('meta')) db.createObjectStore('meta', { keyPath: 'key' })
        if (!db.objectStoreNames.contains('blob')) db.createObjectStore('blob')
      }
      rq.onsuccess = function () {
        var db = rq.result
        // 다른 탭이 로그아웃하며 지우려 하면: 비켜 주고, 이 탭의 올리기도 멈춘다(계속 올리면 세션 주소를 담은 기록을 다시 쓰게 된다)
        db.onversionchange = function () { db.close(); udbP = null; haltUploads('signedout') }
        resolve(db)
      }
      rq.onerror = rq.onblocked = function () { reject(rq.error || new Error('indexedDB')) }
    })
    udbP.catch(function () { udbP = null })
    return udbP
  }
  // 이 탭의 올리기를 모두 멈춘다(기록은 쓰지 않음). why 'signedout' = 다른 탭의 로그아웃 — 화면에 그 까닭을 보인다
  function haltUploads(why) {
    Object.keys(tasks).forEach(function (k) {
      var t = tasks[k]
      t.gone = true
      t.halted = why || ''
      delete tasks[k]
      if (t.xhr) { try { t.xhr.abort() } catch (e) {} }
      if (t.wake) t.wake()
    })
  }
  // 다른 탭이 로그아웃하면(cb-hint 를 지움) 이 탭의 올리기도 멈춘다 — 데이터베이스 연결이 없던 탭도 알도록 storage 로도
  window.addEventListener('storage', function (e) { if (e.key === HINT_KEY && e.newValue == null && e.oldValue) haltUploads('signedout') })
  // 로그아웃: 이 탭의 올리기를 모두 멈추고 이 기기의 기록 · 파일(데이터베이스 통째)을 지운다
  function clearUploads() {
    haltUploads('')
    var p = udbP
    udbP = null
    return Promise.resolve(p).then(function (db) { if (db) db.close() }, function () {}).then(function () {
      return new Promise(function (resolve) {
        try {
          var rq = window.indexedDB.deleteDatabase('change-board-uploads')
          rq.onsuccess = rq.onerror = rq.onblocked = function () { resolve() }
        } catch (e) { resolve() }
      })
    })
  }
  function ureq(store, mode, fn) {
    return Promise.resolve().then(udb).then(function (db) {
      return new Promise(function (resolve, reject) {
        var tx = db.transaction(store, mode), out
        var r = fn(tx.objectStore(store))
        if (r) r.onsuccess = function () { out = r.result }
        tx.oncomplete = function () { resolve(out) }
        tx.onerror = tx.onabort = function () { reject(tx.error || new Error('indexedDB')) }
      })
    })
  }
  function usave(t) {
    if (t.gone) return Promise.resolve()
    var m = { key: t.key, owner: t.owner, name: t.name, type: t.type, size: t.size, lastModified: t.lastModified, kind: t.kind, seconds: t.seconds,
      session: t.session, sessionAt: t.sessionAt, offset: t.offset, result: t.result, createdAt: t.createdAt, touchedAt: Date.now() }
    return ureq('meta', 'readwrite', function (s) { return s.put(m) }).catch(function () {})
  }
  function ukeep(t) {
    if (t.kept || !t.file || t.size > knob('CB_UPLOAD_KEEP_MAX', 512 * 1048576)) return
    t.kept = true
    ureq('blob', 'readwrite', function (s) { return s.put(t.file, t.key) }).catch(function () { t.kept = false })
  }
  function udrop(key, metaToo) {
    var p = [ureq('blob', 'readwrite', function (s) { return s.delete(key) })]
    if (metaToo) p.push(ureq('meta', 'readwrite', function (s) { return s.delete(key) }))
    return Promise.all(p).catch(function () {})
  }

  function task(file, opt) {
    var key = upKey(file), t = tasks[key]
    if (t) { if (!t.file) t.file = file; return t }
    opt = opt || {}
    t = tasks[key] = { key: key, owner: owner(), file: file, name: file.name, type: file.type || '', size: file.size, lastModified: file.lastModified || 0,
      kind: opt.kind || 'file', seconds: opt.seconds == null ? null : opt.seconds, session: null, sessionAt: 0, offset: 0, result: null, createdAt: Date.now(),
      state: 'idle', promise: null, sub: null, xhr: null, inflight: 0, lastAct: 0, tries: 0, fails: 0, stuck: 0, wake: null, waitT: null, ask: false }
    return t
  }
  // 진행률 = 드라이브가 받았다고 답한 바이트. sending = 지금 조각에서 브라우저가 내보낸 바이트(아직 받았는지 모름 — 화면은 옅게)
  function tell(t) {
    if (!t.sub || !t.known) return // (기록을 이어받기 전에는 알리지 않는다 — 되살린 줄의 퍼센트가 0 으로 튀지 않게)
    try { t.sub(Math.min(t.size, t.offset), { sending: t.inflight, waiting: t.state === 'wait', restarted: !!t.restarted }) } catch (e) {}
  }
  // 이 탭이 처음 맡는 작업이면 IndexedDB 의 기록(새로 고침 전 · 다른 탭이 남긴 것)을 이어받는다 — 받은 양은 드라이브에 다시 묻는다
  function adopt(t) {
    if (t.session || t.result) { t.known = true; return Promise.resolve() }
    return ureq('meta', 'readonly', function (s) { return s.get(t.key) }).then(function (m) {
      if (!m || t.session || t.result) return
      if (m.result) { t.result = m.result; t.offset = t.size; return }
      if (m.session && Date.now() - (m.sessionAt || 0) < SESSION_TTL) { t.session = m.session; t.sessionAt = m.sessionAt; t.offset = m.offset || 0; t.ask = true }
    }, function () {}).then(function () { t.known = true })
  }
  function startSession(t) {
    return folder().then(function (folderId) {
      return dfetch(UPLOAD_URL, { method: 'POST', headers: { 'Content-Type': 'application/json; charset=UTF-8', 'X-Upload-Content-Type': t.type || 'application/octet-stream', 'X-Upload-Content-Length': String(t.size) },
        body: JSON.stringify({ name: t.name, parents: [folderId] }) })
    }).then(function (r) {
      var s = r.headers.get('Location')
      if (!s) throw uerr('fail', '드라이브가 올릴 주소를 주지 않았어요')
      if (t.gone) return
      t.session = s; t.sessionAt = Date.now(); t.offset = 0; t.ask = false
      usave(t); ukeep(t)
    })
  }
  // 조각 하나(from 이 null 이면 「어디까지 받았나」만 묻는다). 세션 주소에는 토큰을 싣지 않는다(주소가 곧 열쇠 — 토큰이 끝나도 계속 올라감)
  function sendPart(t, from, to) {
    return new Promise(function (resolve) {
      var x = new XMLHttpRequest(), size = t.size, watch = null, done = false
      var end = function (r) {
        if (done) return
        done = true
        clearInterval(watch)
        if (t.xhr === x) { t.xhr = null; t.inflight = 0 }
        resolve(r)
      }
      t.xhr = x; t.inflight = 0; t.lastAct = Date.now()
      x.open('PUT', t.session)
      x.setRequestHeader('Content-Range', from == null ? 'bytes */' + size : size ? 'bytes ' + from + '-' + (to - 1) + '/' + size : 'bytes */0')
      if (from != null) x.upload.onprogress = function (e) { t.lastAct = Date.now(); t.inflight = e.loaded; tell(t) }
      x.onload = function () {
        var body = null
        try { body = JSON.parse(x.responseText || 'null') } catch (e) { body = null }
        end({ status: x.status, range: x.getResponseHeader('Range'), body: body })
      }
      x.onerror = x.ontimeout = x.onabort = function () { end({ status: 0 }) }
      // 멈춤: 조각이 오래(1분) 움직이지 않으면 끊고 받은 양을 묻는다(얼었던 연결은 몇 분씩 답이 없다)
      var stall = knob('CB_UPLOAD_STALL_MS', 60000)
      watch = setInterval(function () { if (Date.now() - t.lastAct > stall) { t.stalled = true; x.abort() } }, Math.min(5000, Math.max(250, stall / 2)))
      x.send(from == null || !size ? null : t.file.slice(from, to))
    })
  }
  // 끊긴 뒤 기다림 — 다시 보이거나(visibilitychange · pageshow) 다시 연결되면(online) 곧바로 깨운다. 연결이 없으면 연결될 때까지(횟수를 쓰지 않음).
  // 화면이 숨어 있어도 기다렸다 다시 해 본다(브라우저가 허락하는 만큼) — 그동안은 포기 횟수(fails)를 세지 않는다
  function pause(t) {
    var counted = !document.hidden && navigator.onLine !== false
    if (counted) t.fails++
    if (t.fails > MAX_FAILS) {
      var pct = t.size ? Math.floor((t.offset / t.size) * 100) : 0
      return Promise.reject(uerr('stalled', '연결이 자꾸 끊겨 멈췄어요 — 다시 보내면 ' + pct + '%부터 이어 올려요.'))
    }
    if (t.stalled) { t.stalled = false; return Promise.resolve() } // (멈춘 조각을 끊었으면 곧바로 묻는다)
    t.tries++
    var ms = navigator.onLine === false ? 0 : Math.min(30000, knob('CB_UPLOAD_RETRY_MS', 1000) * Math.pow(2, Math.min(5, t.tries - 1)))
    t.state = 'wait'
    tell(t)
    return new Promise(function (resolve) {
      t.wake = function () { clearTimeout(t.waitT); t.wake = null; t.waitT = null; if (t.state === 'wait') t.state = 'run'; resolve() }
      if (ms) t.waitT = setTimeout(t.wake, ms)
    })
  }
  function run(t) {
    t.state = 'run'
    t.fails = 0; t.tries = 0; t.stuck = 0
    var step = function () {
      if (t.gone) throw uerr('cancel', '뺐어요')
      if (t.result) return t.result
      if (!t.session) return startSession(t).then(step)
      if (t.ask || (t.offset >= t.size && t.size > 0)) return sendPart(t, null).then(onRes)
      var from = t.offset, to = Math.min(t.size, from + chunkSize())
      return sendPart(t, t.size ? from : 0, to).then(function (r) { r.sent = to > from; return onRes(r) })
    }
    var onRes = function (r) {
      if (t.gone) throw uerr('cancel', '뺐어요')
      if (r.status === 200 || r.status === 201) {
        if (!r.body || !r.body.id) throw uerr('fail', '드라이브의 답을 읽지 못했어요')
        t.offset = t.size; t.ask = false; t.fails = 0; t.tries = 0
        tell(t)
        return finish(t, r.body)
      }
      if (r.status === 308) {
        var m = /bytes=\d+-(\d+)/.exec(r.range || ''), before = t.offset
        t.offset = m ? Number(m[1]) + 1 : 0
        t.ask = false
        // 받은 양이 늘었을 때만 포기 횟수 · 기다림을 처음으로(물음만 되고 같은 조각이 거듭 끊기면 횟수가 쌓여 멈춘다)
        if (t.offset > before) { t.fails = 0; t.tries = 0 }
        // (지킴: 조각을 보냈는데 받은 양이 늘지 않기를 거듭하면 — Range 를 못 읽는 등 — 끝없이 돌지 않게 멈춘다)
        t.stuck = r.sent && t.offset <= before ? t.stuck + 1 : 0
        if (t.stuck > 5) throw uerr('fail', '드라이브가 받은 양을 알려 주지 않아 멈췄어요')
        usave(t)
        tell(t)
        return step()
      }
      if (r.status === 404 || r.status === 410) { // 세션이 없어짐(일주일 · 취소) — 이때만 처음부터
        t.session = null; t.offset = 0; t.ask = false; t.restarted = true
        usave(t)
        tell(t)
        return step()
      }
      var e = driveFail(r.status, r.body)
      if (!e.retry) throw e
      t.ask = true
      return pause(t).then(step)
    }
    return Promise.resolve().then(step)
  }
  function finish(t, body) {
    var out = { id: body.id, name: body.name || t.name, url: 'https://drive.google.com/file/d/' + body.id + '/view', shared: false, shareError: '' }
    var keep = function () { t.result = out; t.file = null; usave(t); udrop(t.key, false); return out } // 다 올렸으면 파일은 지우고 결과만(요청을 보낼 때까지)
    if (!CFG.domain) return keep()
    // 회사 도메인 읽기 — 주소를 아는 회사 계정만 연다(찾기에는 안 나옴). 못 주면 그대로 두고 알린다(나만 여는 파일). 토큰이 끝났으면 새로 받을 때까지 기다린다
    return dfetch(DRIVE_API + '/' + encodeURIComponent(body.id) + '/permissions?fields=id', { method: 'POST', headers: { 'Content-Type': 'application/json; charset=UTF-8' },
      body: JSON.stringify({ type: 'domain', role: 'reader', domain: CFG.domain, allowFileDiscovery: false }) })
      .then(function () { out.shared = true; return keep() }, function (e) { out.shareError = (e && e.message) || String(e); return keep() })
  }
  // 같은 파일을 두 탭이 함께 올리지 않게(Web Locks — 없으면 그냥)
  function locked(t, fn) {
    try { if (navigator.locks && navigator.locks.request) return navigator.locks.request('cb-upload\n' + t.key, fn) } catch (e) {}
    return fn()
  }
  // 파일 하나 → { id, name, url, shared(회사 읽기 권한을 줬는지), shareError }. onProgress(드라이브가 받은 바이트, { sending, waiting, restarted }).
  // 같은 파일을 다시 부르면(다시 보내기 · 새로 고침 뒤) 그 세션에서 이어 올린다. opt: { kind: 'file' | 'audio', seconds } — 새로 고침 뒤 되살릴 때 쓴다
  function upload(file, onProgress, opt) {
    if (file.size > MAX_BYTES) return Promise.reject(uerr('fail', '5GB 가 넘는 파일은 올릴 수 없어요'))
    var t = task(file, opt)
    if (onProgress) t.sub = onProgress
    tell(t)
    if (t.result) return Promise.resolve(t.result)
    if (!t.promise) {
      t.promise = Promise.resolve(locked(t, function () { return adopt(t).then(function () { tell(t); return run(t) }) })).then(function (out) {
        t.promise = null; t.state = 'done'; return out
      }, function (e) {
        t.promise = null; t.state = 'bad'; t.wake = null
        if (t.gone) e = t.halted === 'signedout' ? uerr('signedout', '다른 탭에서 로그아웃해 올리기를 멈췄어요 — 다시 로그인한 뒤 보내면 처음부터 올려요.') : uerr('cancel', '뺐어요')
        throw e
      })
    }
    return t.promise
  }
  // 화면이 다시 보이거나 다시 연결되면: 기다리던 작업은 곧바로, 조각이 걸려 있으면 잠시(3초) 보고 그동안 움직이지 않으면 끊고 받은 양을 물어 이어 간다
  function kick() {
    var at = Date.now(), wakeMs = knob('CB_UPLOAD_WAKE_MS', 3000)
    Object.keys(tasks).forEach(function (k) {
      var t = tasks[k]
      if (t.wake) { t.fails = 0; t.wake(); return }
      if (t.xhr) {
        var x = t.xhr
        setTimeout(function () { if (t.xhr === x && t.lastAct < at) { t.stalled = true; x.abort() } }, wakeMs)
      }
    })
  }
  document.addEventListener('visibilitychange', function () { if (!document.hidden) kick() })
  window.addEventListener('pageshow', function (e) { if (e.persisted) kick() })
  window.addEventListener('online', kick)
  // 빼기 · 보냄 — 작업을 멈추고 기록 · 파일을 지운다(file 또는 key)
  function forget(f) {
    if (!f) return Promise.resolve()
    var key = typeof f === 'string' ? f : upKey(f)
    var t = tasks[key]
    if (t) {
      t.gone = true
      delete tasks[key]
      if (t.xhr) { try { t.xhr.abort() } catch (e) {} }
      if (t.wake) t.wake()
    }
    return udrop(key, true)
  }
  // 이 계정이 이 기기에 남긴 올리기(새로 고침 · 다시 열기 뒤 서랍이 되살린다): 파일을 둔 것과 다 올린 것만. 오래된 기록(6일)은 지운다
  function pendingUploads() {
    var me = owner()
    if (!me || !window.indexedDB) return Promise.resolve([])
    return ureq('meta', 'readonly', function (s) { return s.getAll() }).then(function (rows) {
      var now = Date.now()
      rows = rows || []
      rows.filter(function (m) { return now - (m.touchedAt || m.createdAt || 0) > SESSION_TTL }).forEach(function (m) { udrop(m.key, true) })
      var mine = rows.filter(function (m) { return m.owner === me && now - (m.touchedAt || m.createdAt || 0) <= SESSION_TTL && !tasks[m.key] })
      return Promise.all(mine.map(function (m) {
        if (m.result) return { m: m, b: null }
        return ureq('blob', 'readonly', function (s) { return s.get(m.key) }).then(function (b) { return { m: m, b: b } }, function () { return { m: m, b: null } })
      }))
    }).then(function (list) {
      return list.filter(function (x) { return x.m.result || x.b }).map(function (x) {
        var m = x.m, file = null
        if (x.b) { try { file = new File([x.b], m.name, { type: m.type, lastModified: m.lastModified }) } catch (e) { file = x.b } }
        return { key: m.key, name: m.name, type: m.type, size: m.size, kind: m.kind || 'file', seconds: m.seconds, offset: m.result ? m.size : (m.offset || 0),
          result: m.result || null, touchedAt: m.touchedAt || 0, file: file }
      }).sort(function (a, b) { return a.touchedAt - b.touchedAt })
    }, function () { return [] })
  }

  // (2026-12-19 V-1219-03) 「권한 요청」 — Google 시트 주소를 그 계정으로(authuser) 연다. 볼 권한이 없는 계정에게는 Google 이 「액세스 권한 필요 ·
  // 액세스 요청」 화면을 보이고, 거기서 보낸 요청은 Google 이 시트 주인에게 메일로 알린다(권한은 주인이 준다 — 대시보드는 아무것도 바꾸지 않음)
  function accessUrl() {
    var u = 'https://docs.google.com/spreadsheets/d/' + encodeURIComponent(CFG.sheetId || '') + '/edit'
    return auth && auth.me && auth.me.email ? u + '?authuser=' + encodeURIComponent(auth.me.email) : u
  }
  // ---------- (CS) 「현장 · CS」 — CS 시트 · 위키 폴더를 사용자 본인 토큰으로 직접 읽고 접수함 · 질문 · `_inbox/` 새 줄 · 새 파일만 쓴다 ----------
  //   · 권한은 구글 공유 권한이 정한다(서버 · 프록시 없음). 시트는 읽기 범위로 읽고, 쓰는 단추를 처음 누를 때만 쓰기(spreadsheets · drive.file)를 묻는다.
  //   · 위키 읽기는 drive.readonly 를 메뉴를 처음 열 때 따로 묻는다(거절하면 위키 · 사이트 보기만 닫힌다).
  var CS_SHEET = CFG.csSheetId || '', CS_WIKI = CFG.csWikiFolderId || ''
  // (cs-customer-wiki-model) 「고객거울」 = 영업 고객 탭을 CS 시트로 비춘 것(고객ID · 고객명 …) — 위키 범위 칩 · 거르기에 고객 이름을 보이려고 읽는다
  var CS_TABS = ['사이트', '지원이력', '접수함', '질문', '설정', '고객거울']
  function csApi(path, opt) {
    return ready().then(function (a) {
      return fetch(API + encodeURIComponent(CS_SHEET) + path, { headers: { Authorization: 'Bearer ' + a.access_token } })
    }).then(function (r) {
      if (r.status === 401) { dropToken(); return csApi(path) }
      if (r.status === 403 || r.status === 404) { var e = new Error('CS 시트를 볼 권한이 없어요 — CS 시트를 공유받아야 해요.'); e.code = 'no-access'; e.status = r.status; throw e }
      if (!r.ok) return r.text().then(function (t) { var e2 = new Error('시트 API ' + r.status + ': ' + t.slice(0, 160)); e2.status = r.status; throw e2 })
      return r.json()
    })
  }
  // 「고객거울」 탭이 없으면 batchGet 전체가 400(범위를 못 읽음)이라 — 그 탭만 빼고 다시 읽고, 10분 동안은 빼고 읽는다(탭이 없으면 고객 이름 없이 ID 만 보인다)
  var csNoMirrorAt = 0
  function csRead() {
    var skip = csNoMirrorAt && Date.now() - csNoMirrorAt < 600000
    var tabs = skip ? CS_TABS.slice(0, 5) : CS_TABS
    return csApi('/values:batchGet?majorDimension=ROWS&valueRenderOption=FORMATTED_VALUE&dateTimeRenderOption=FORMATTED_STRING'
      + tabs.map(function (t) { return '&ranges=' + q(t) }).join('')).then(function (j) {
      var v = (j.valueRanges || []).map(function (x) { return x.values || [] })
      return { sites: v[0] || [], support: v[1] || [], intake: v[2] || [], questions: v[3] || [], settings: v[4] || [], customers: v[5] || [] }
    }, function (e) {
      if (!skip && e && e.status === 400) { csNoMirrorAt = Date.now(); return csRead() }
      throw e
    })
  }
  // 접수함 · 질문 새 줄만(RAW — 글이 수식으로 읽히지 않게). 편집 권한이 없으면 403 → 「이 시트에 쓸 권한이 없어요」
  function csAppend(tab, row) {
    if (tab !== '접수함' && tab !== '질문') return Promise.reject(new Error('쓸 수 없는 탭이에요.'))
    return writeAuth().then(function (a) {
      return fetch(API + encodeURIComponent(CS_SHEET) + '/values/' + q(tab) + '!A:' + (tab === '접수함' ? (row.length === 11 ? 'K' : 'N') : 'H') + ':append?valueInputOption=RAW&insertDataOption=INSERT_ROWS', {
        method: 'POST', headers: { Authorization: 'Bearer ' + a.access_token, 'Content-Type': 'application/json' },
        body: JSON.stringify({ majorDimension: 'ROWS', values: [row] }),
      }).then(function (r) {
        if (r.ok) return r.json().then(function (j) { return { range: (j.updates && j.updates.updatedRange) || '' } }, function () { return { range: '' } })
        return r.text().then(function (t) {
          if (r.status === 401) { dropToken(); throw new Error('로그인이 끝났어요 — 다시 로그인한 뒤 눌러 주세요.') }
          if (r.status === 403 || r.status === 400) { var e = new Error('이 시트의 「' + tab + '」 탭에 쓸 권한이 없어요 — 편집 공유(현장 · 접수)를 받은 계정만 덧붙일 수 있어요.'); e.code = 'forbidden'; throw e }
          throw new Error('시트 API ' + r.status + ': ' + t.slice(0, 160))
        })
      })
    })
  }
  function hasDriveRead() { return !!(auth && hasScope(auth.scope, DRIVE_READ_SCOPE)) }
  function wikiGrant() { return writeAuth({ only: [DRIVE_READ_SCOPE] }) }
  var DRIVE_API = 'https://www.googleapis.com/drive/v3/files'
  function driveGet(url) {
    return ready().then(function (a) { return fetch(url, { headers: { Authorization: 'Bearer ' + a.access_token } }) }).then(function (r) {
      if (r.status === 401) { dropToken(); return driveGet(url) }
      if (r.status === 403 || r.status === 404) { var e = new Error('위키 폴더를 읽을 권한이 없어요.'); e.code = hasDriveRead() ? 'no-access' : 'need-drive'; throw e }
      if (!r.ok) return r.text().then(function (t) { throw new Error('드라이브 ' + r.status + ': ' + t.slice(0, 120)) })
      return r
    })
  }
  // 위키 폴더 아래 `.md` 목록 → [{ path, id }]. drive.readonly 가 없으면 need-drive
  //   (1) 위키 루트를 깊이 4까지 걷는다(`customers/CU-0102/sites/ST-0003.md` 는 깊이 3 폴더 안).
  //   (2) extraRoots = [{ prefix: 'customers/CU-0101/', id: <폴더 ID> }, …](CS 시트 「설정」 탭의 `위키 폴더 <접두>` 줄) — 고객사 전용 폴더는
  //       루트 공유 없이 그 폴더만 공유받을 수 있어 루트에서 못 내려간다. 그 폴더를 그 접두로 따로 걷고, 이미 본 폴더 · 파일 ID 는 뺀다.
  //   (3) 따로 걷는 폴더(와 그 아래)가 403 · 404 면 조용히 건너뛴다(권한 없음 = 안 보임). 루트가 403 이어도 따로 걷기로 얻은 글이 있으면 그것만 보인다.
  var WIKI_DEPTH = 4
  function wikiList(extraRoots) {
    if (!CS_WIKI) return Promise.reject(Object.assign(new Error('위키 폴더가 설정되지 않았어요.'), { code: 'no-wiki' }))
    if (!hasDriveRead()) return Promise.reject(Object.assign(new Error('구글 드라이브 읽기 권한이 필요해요.'), { code: 'need-drive' }))
    var out = [], seenFile = {}, seenPath = {}, walked = {}
    function walk(id, prefix, depth, quiet) {
      if (walked[id]) return Promise.resolve()
      walked[id] = true
      var u = DRIVE_API + '?q=' + encodeURIComponent("'" + id + "' in parents and trashed = false") + '&fields=' + encodeURIComponent('files(id,name,mimeType)') + '&supportsAllDrives=true&includeItemsFromAllDrives=true&pageSize=1000'
      return driveGet(u).then(function (r) { return r.json() }).then(function (j) {
        var subs = []
        ;(j.files || []).forEach(function (f) {
          if (!f || !f.id || !f.name || f.name.indexOf('/') >= 0) return
          if (f.mimeType === 'application/vnd.google-apps.folder') { if (depth < WIKI_DEPTH && !(prefix === '_inbox/' && f.name === 'maintenance')) subs.push(f) }
          else if (/\.md$/.test(f.name) && !seenFile[f.id] && !seenPath[prefix + f.name]) { seenFile[f.id] = seenPath[prefix + f.name] = true; out.push({ path: prefix + f.name, id: f.id }) }
        })
        return Promise.all(subs.map(function (f) { return walk(f.id, prefix + f.name + '/', depth + 1, true) }))
      }, function (e) { if (quiet && e && e.code === 'no-access') return; throw e })
    }
    var extra = (Array.isArray(extraRoots) ? extraRoots : []).filter(function (x) { return x && wikiRootOk(x.prefix, x.id) })
    var rootErr = null
    return walk(CS_WIKI, '', 0, false).catch(function (e) { if (e && e.code === 'no-access' && extra.length) rootErr = e; else throw e }).then(function () {
      return Promise.all(extra.map(function (x) { return walk(x.id, x.prefix, x.prefix.split('/').length - 1, true) }))
    }).then(function () {
      if (rootErr && !out.length) throw rootErr
      return out.sort(function (a, b) { return a.path < b.path ? -1 : 1 })
    })
  }
  // 접두는 위키 안 상대 경로 꼴(`general/` · `customers/CU-0101/` — 끝 `/`, 빈 칸 · `.` · `..` 없음), 폴더 ID 는 드라이브 ID 꼴(드라이브 질의에 그대로 넣으므로)
  function wikiRootOk(prefix, id) {
    if (typeof prefix !== 'string' || typeof id !== 'string' || !/^[A-Za-z0-9_-]{8,}$/.test(id)) return false
    if (prefix.charAt(prefix.length - 1) !== '/' || prefix.charAt(0) === '/') return false
    var segs = prefix.slice(0, -1).split('/')
    return segs.length <= WIKI_DEPTH && segs.every(function (s) { return s && s !== '.' && s !== '..' })
  }
  function wikiRead(id) {
    if (!hasDriveRead()) return Promise.reject(Object.assign(new Error('구글 드라이브 읽기 권한이 필요해요.'), { code: 'need-drive' }))
    return driveGet(DRIVE_API + '/' + encodeURIComponent(id) + '?alt=media&supportsAllDrives=true').then(function (r) { return r.text() })
  }
  // `_inbox/` 새 파일 하나(초안) — 쓰기 단추를 처음 누를 때 drive.file 을 묻는다. 기존 문서는 고치지 않는다
  function wikiPut(name, text) {
    if (!CS_WIKI) return Promise.reject(new Error('위키 폴더가 설정되지 않았어요.'))
    return writeAuth({ only: [DRIVE_SCOPE] }).then(function (a) {
      return fetch(DRIVE_API + '?q=' + encodeURIComponent("'" + CS_WIKI + "' in parents and name = '_inbox' and trashed = false") + '&fields=files(id)&supportsAllDrives=true&includeItemsFromAllDrives=true',
        { headers: { Authorization: 'Bearer ' + a.access_token } }).then(function (r) { return r.ok ? r.json() : { files: [] } }).then(function (j) {
        var inbox = j.files && j.files[0] && j.files[0].id
        if (!inbox) throw new Error('위키의 「_inbox」 폴더를 찾지 못했어요 — CS 담당에게 알려 주세요.')
        var boundary = 'cb' + Date.now()
        var body = '--' + boundary + '\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n' + JSON.stringify({ name: name, parents: [inbox], mimeType: 'text/markdown' })
          + '\r\n--' + boundary + '\r\nContent-Type: text/markdown; charset=UTF-8\r\n\r\n' + text + '\r\n--' + boundary + '--'
        return fetch('https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&supportsAllDrives=true&fields=id,name', {
          method: 'POST', headers: { Authorization: 'Bearer ' + a.access_token, 'Content-Type': 'multipart/related; boundary=' + boundary }, body: body,
        }).then(function (r) {
          if (r.ok) return r.json()
          if (r.status === 403 || r.status === 404) { var e = new Error('「_inbox」 폴더에 파일을 쓸 권한이 없어요 — 현장(편집) 공유를 받은 계정만 보낼 수 있어요.'); e.code = 'forbidden'; throw e }
          return r.text().then(function (t) { throw new Error('드라이브 ' + r.status + ': ' + t.slice(0, 120)) })
        })
      })
    })
  }
  // CS 첨부는 일반 요청의 공유·이어올리기 저장소와 분리한다. 폴더 권한을 상속하고 공유 권한은 만들지 않는다.
  async function maintenanceUpload(caseId, files, progress) {
    if (!/^[\w-]+$/.test(CS_WIKI) || !/^MC-[a-f0-9]{16}$/.test(caseId)) throw new Error('CS 위키와 접수 번호를 확인해 주세요.')
    var a = await writeAuth({ only: [WRITE_SCOPE, DRIVE_READ_SCOPE, DRIVE_SCOPE] })
    if (![WRITE_SCOPE, DRIVE_READ_SCOPE, DRIVE_SCOPE].every(function (s) { return hasScope(a.scope, s) })) throw new Error('CS 시트와 드라이브 접근을 허용해 주세요.')
    var authHeader = { Authorization: 'Bearer ' + a.access_token }
    async function request(url, method, body, extra) {
      if (!valid(a) || auth !== a) throw new Error('로그인을 다시 확인해 주세요.')
      var r = await fetch(url, { method: method, headers: Object.assign({}, authHeader, extra), body: body })
      if (!r.ok && !(method === 'PUT' && r.status === 308)) throw driveFail(r.status, null)
      return r
    }
    var folder = 'application/vnd.google-apps.folder'
    async function child(parent, name, create) {
      var query = "'" + parent + "' in parents and name = '" + name + "' and mimeType = '" + folder + "' and trashed = false"
      var url = DRIVE_API + '?supportsAllDrives=true&includeItemsFromAllDrives=true&fields=incompleteSearch,nextPageToken,files(id)&q=' + encodeURIComponent(query)
      var list = await (await request(url, 'GET')).json()
      if (list.nextPageToken || list.incompleteSearch || (list.files || []).length > 1) throw new Error('같은 이름의 CS 폴더를 확인해 주세요.')
      var item = (list.files || [])[0]
      if (!item && create) {
        item = await (await request(DRIVE_API + '?supportsAllDrives=true&fields=id', 'POST',
          JSON.stringify({ name: name, mimeType: folder, parents: [parent] }), { 'Content-Type': 'application/json' })).json()
      }
      if (!item || !/^[\w-]+$/.test(item.id || '')) throw new Error('CS 위키의 _inbox 폴더를 확인해 주세요.')
      return item.id
    }
    var inbox = await child(CS_WIKI, '_inbox', false)
    var dest = await child(await child(inbox, 'maintenance', true), caseId, true)
    var result = []
    for (var i = 0; i < files.length; i++) {
      var f = files[i], mime = f.type || { mp4: 'video/mp4', mov: 'video/quicktime', webm: 'video/webm',
        m4a: 'audio/mp4', mp3: 'audio/mpeg', wav: 'audio/wav', ogg: 'audio/ogg' }[f.name.split('.').pop().toLowerCase()]
      var start = await request(UPLOAD_URL + '&supportsAllDrives=true', 'POST', JSON.stringify({ name: f.name, mimeType: mime, parents: [dest] }),
        { 'Content-Type': 'application/json', 'X-Upload-Content-Type': mime, 'X-Upload-Content-Length': String(f.size) })
      var url = start.headers.get('Location')
      if (!url || new URL(url).origin !== 'https://www.googleapis.com') throw new Error('첨부 업로드 주소를 확인해 주세요.')
      for (var offset = 0; offset < f.size;) {
        var end = Math.min(offset + chunkSize(), f.size)
        var r = await request(url, 'PUT', f.slice(offset, end), { 'Content-Type': mime, 'Content-Range': 'bytes ' + offset + '-' + (end - 1) + '/' + f.size })
        if (r.status === 308) {
          var match = /^bytes=0-(\d+)$/.exec(r.headers.get('Range') || '')
          var next = match ? Number(match[1]) + 1 : 0
          if (next <= offset || next > end || next >= f.size) throw new Error('첨부 전송을 확인하지 못했어요.')
          offset = next
        } else {
          var item = await r.json()
          if (!/^[\w-]+$/.test(item.id || '') || end !== f.size) throw new Error('첨부 파일 저장을 확인하지 못했어요.')
          result.push({ id: item.id, name: f.name, mime: mime })
          offset = end
        }
        if (progress) progress(i + 1, Math.floor(100 * offset / f.size))
      }
    }
    return result
  }
  function csAccessUrl() {
    var u = 'https://docs.google.com/spreadsheets/d/' + encodeURIComponent(CS_SHEET) + '/edit'
    return auth && auth.me && auth.me.email ? u + '?authuser=' + encodeURIComponent(auth.me.email) : u
  }
  var CS_API = { enabled: !!CS_SHEET, wikiEnabled: !!CS_WIKI, read: csRead, append: csAppend, hasDriveRead: hasDriveRead, wikiGrant: wikiGrant, wikiList: wikiList, wikiRead: wikiRead,
    maintenanceUpload: maintenanceUpload, wikiPut: wikiPut, accessUrl: csAccessUrl }

  /* ── (v1.47) 저널의 반응 · 의견 — 「저널 의견 쓰기」의 내 칸에만 쓴다 ──
     첫 줄은 사람마다 한 칸(수집기가 만들고 그 사람과 시트 주인만 고칠 수 있게 잠근다), A 칸은 자리 신청. 칸 하나에 JSON 하나, 수집기가 받은 뒤 비운다.
     quietly = 사람이 누른 것이 아님 — 쓰기 권한이 없으면 창을 띄우지 않고 code 'quiet' 로 끝낸다. 답: 'ok' | 'wait'(자리를 여는 중) */
  var SEAT_ROWS = 50, CLAIM_ROWS = 199
  function colName(n) { var s = ''; for (n++; n > 0; n = Math.floor((n - 1) / 26)) s = String.fromCharCode(65 + (n - 1) % 26) + s; return s }
  function seatFail(r) {
    return r.text().then(function (t) {
      if (r.status === 401) { dropToken(); throw new Error('로그인이 끝났어요. 다시 로그인한 뒤 눌러 주세요.') }
      var e = new Error(r.status === 403 || /protect/i.test(t) ? '이 시트에 쓸 권한이 없어요. 시트 주인에게 회사 계정의 편집 권한을 열어 달라고 해 주세요.' : '시트에 적지 못했어요(' + r.status + '). 잠시 뒤 다시 해 주세요.')
      if (r.status === 403) e.code = 'forbidden'
      throw e
    })
  }
  function seatPut(items, byHand) {
    if (!byHand && !(valid(auth) && hasScope(auth.scope, WRITE_SCOPE))) return Promise.reject(uerr('quiet', ''))
    return writeAuth().then(function (a) {
      var mail = a.me.email.trim().toLowerCase()
      var write = function (data) {
        return fetch(API + encodeURIComponent(CFG.sheetId) + '/values:batchUpdate', { method: 'POST', headers: { Authorization: 'Bearer ' + a.access_token, 'Content-Type': 'application/json' },
          body: JSON.stringify({ valueInputOption: 'RAW', data: data }) }).then(function (r) { if (!r.ok) return seatFail(r) })
      }
      return batch([q(SEATS) + '!1:1', q(SEATS) + '!A2:A' + (CLAIM_ROWS + 1)]).then(function (r) {
        var same = function (x) { return String(x || '').trim().toLowerCase() === mail }
        var at = (r[0][0] || []).findIndex(function (x, i) { return i > 0 && same(x) })
        if (at < 0) { // 처음 — 자리를 신청하고 기다린다
          var claims = r[1].map(function (x) { return x[0] })
          if (claims.some(same)) return 'wait'
          var free = 0
          while (String(claims[free] || '').trim()) free++
          if (free >= CLAIM_ROWS) throw new Error('자리 신청이 밀려 있어요. 잠시 뒤 다시 해 주세요.')
          return write([{ range: "'" + SEATS + "'!A" + (free + 2), values: [[mail]] }]).then(function () { return 'wait' })
        }
        var c = colName(at)
        return batch([q(SEATS) + '!' + c + '2:' + c + (SEAT_ROWS + 1)]).then(function (v) {
          var used = v[0].map(function (x) { return String(x[0] || '') }), data = []
          items = items.filter(function (it) { return !used.some(function (u) { return u.indexOf('"' + it.id + '"') >= 0 }) }) // 아직 받아 가지 않은 같은 것
          for (var i = 0; i < SEAT_ROWS && data.length < items.length; i++) if (!used[i]) data.push({ range: "'" + SEATS + "'!" + c + (i + 2), values: [[JSON.stringify(items[data.length])]] })
          if (data.length < items.length) throw new Error('앞서 남긴 것을 아직 받는 중이에요. 1분 뒤 다시 해 주세요.')
          return data.length ? write(data).then(function () { return 'ok' }) : 'ok'
        })
      })
    })
  }

  window.CB_SOURCE = { talk: { put: seatPut }, cs: CS_API, read: read, readQueues: readQueues, docs: docs, atlasDoc: atlasDoc, pic: pic, access: access, send: send, me: function () { return auth && auth.me },
    grant: grant, upload: upload, UPLOAD: { MAX_FILES: MAX_FILES, MAX_BYTES: MAX_BYTES, FOLDER: FOLDER_NAME },
    pendingUploads: pendingUploads, forgetUpload: forget, uploadKey: function (f) { return upKey(f) }, // (2026-12-19 이어 올리기)
    accessUrl: accessUrl, signOut: signOut, signIn: signIn, signedOut: signedOut }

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
