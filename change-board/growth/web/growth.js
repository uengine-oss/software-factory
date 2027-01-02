// 반응 모으기 — 브라우저에 넣는 작은 스크립트. 온라인 서비스와 웹사이트가 같은 파일을 쓴다.
//
//   <meta name="growth" data-app="service" data-to="http://127.0.0.1:4350" data-page="signup" data-experiments="signup-steps">
//   <link rel="stylesheet" href="growth.css"> <script src="growth.js" defer></script>
//
// 화면이 아는 것은 넷뿐이다(contracts/README.md 「화면이 부르는 것」).
//   growth.init() · growth.variant('signup-steps') → 'A' | 'B' · growth.goal('signup-done') · growth.forget()
//   누른 것의 이름은 HTML 의 data-growth="이름" 으로 적는다.
//
// - data-to 가 비어 있거나 브라우저가 추적 거부 신호(GPC)를 보내면 묻지도 모으지도 않는다. 인터넷에 게시한 사이트의 기본값이다.
// - 「모아도 좋아요」를 누르기 전과 거절한 뒤에는 번호도 만들지 않고 아무 요청도 보내지 않는다.
// - 보내는 것은 정해진 이름과 숫자뿐이다. 입력란의 값, 단추의 글자, 주소, 키보드는 읽지 않는다.
// - 쪽을 새로 열지 않고 화면만 바꾸는 사이트는 <meta> 의 data-page 를 고친 뒤 growth.init() 을 다시 부른다.
(() => {
  const CELL = 40 // 지도의 한 칸(픽셀)
  const EVERY = 5000 // 모은 것을 보내는 사이(밀리초)
  const NAME = /^[a-z][a-z0-9-]{0,39}$/
  const FROM = /^[a-z][a-z0-9-]{0,39}(\.\d{1,6})?$/

  // 이 브라우저에 남기는 것. 답하기 전에는 하나도 없고, 거절하면 CONSENT 하나뿐이다.
  const CONSENT = 'growth-consent' // 'yes' | 'no'
  const VISITOR = 'growth-visitor' // 동의한 뒤에 만든 무작위 번호
  const SKIP = 'growth-skip' // 동의하기 전에 이미 A 를 본 시험 — 이 사람은 그 시험에서 세지 않는다
  const FORGET = 'growth-forget' // 지워 달라고 했지만 수집기가 아직 답하지 않은 번호
  // 저장을 막은 브라우저에서는 답을 기억할 수 없다. 거절한 것으로 본다.
  const get = (key) => { try { return localStorage.getItem(key) } catch { return key === CONSENT ? 'no' : null } }
  const set = (key, value) => { try { value ? localStorage.setItem(key, value) : localStorage.removeItem(key) } catch { /* 기억하지 못할 뿐 */ } }
  const list = (text) => (text ?? '').split(' ').filter(Boolean)

  const meta = document.querySelector('meta[name="growth"]')
  let me = null // 방문자 번호. 모으는 동안에만 있다
  let page = null // 지금 화면 — { id, path, depth 본 깊이, sent 보낸 깊이, opened, shown 보여 준 시험 }
  let queue = [], cells = {}, on = {}
  let timer, listening
  const early = new Set() // 동의하지 않은 채 이 화면에서 보여 준 시험

  function state() {
    if (!meta?.dataset.to || navigator.globalPrivacyControl === true || !globalThis.crypto?.randomUUID) return 'off'
    const answer = get(CONSENT)
    return answer === 'yes' || answer === 'no' ? answer : 'ask'
  }

  // ── 보내기 ────────────────────────────────────────────
  // 글자(text/plain)로 보내면 다른 포트로도 사전 확인 요청 없이 간다. 쿠키와 지금 주소는 싣지 않는다.
  async function post(rows) {
    try {
      const answer = await fetch(new URL('/collect', meta.dataset.to), {
        method: 'POST', body: JSON.stringify(rows), keepalive: true, credentials: 'omit', referrerPolicy: 'no-referrer',
      })
      return answer.status === 204
    } catch { return false } // 수집기가 꺼져 있다. 화면은 그대로 쓸 수 있다
  }
  // at 은 수집기가 자기 시계로 다시 적는다
  const row = (type, visitor, more) => ({ v: 1, type, visitor, app: meta.dataset.app, at: 0, ...more })
  // 재지 않는 화면(data-page 가 비었거나 other)에서는 보낼 것이 없다
  function add(type, more) {
    if (me && page.id !== 'other' && NAME.test(page.id)) queue.push(row(type, me, { page: page.id, width: innerWidth < 768 ? 'phone' : 'desktop', ...more }))
  }

  function flush(leaving) {
    if (!me) return
    if (get(VISITOR) !== me) return stop() // 다른 탭에서 그만두었다
    open()
    if (Object.keys(cells).length) { add('move', { cells, on }); cells = {}; on = {} }
    if (leaving && page.depth > page.sent) { add('scroll', { depth: page.depth }); page.sent = page.depth }
    if (queue.length) post(queue.splice(0))
  }

  // ── 지금 화면에서 모으는 것 ──────────────────────────────
  const root = document.documentElement
  const between = (v, low, high) => Math.min(high, Math.max(low, v))
  const column = (x) => between(Math.floor((x - root.clientWidth / 2) / CELL), -200, 200) // 가로는 화면 가운데가 0
  const line = (y) => between(Math.floor(y / CELL), 0, 499)
  const nameOf = (node) => { const name = node.closest?.('[data-growth]')?.dataset.growth; return NAME.test(name ?? '') ? name : null }
  const look = () => { page.depth = Math.max(page.depth, between(Math.round((scrollY + innerHeight) / root.scrollHeight * 100), 0, 100)) }

  // 열고 한 번 — 어디까지 보이는지, 화면의 길이, 이름 붙은 것의 자리, 온 곳
  function open() {
    if (page.opened) return
    page.opened = true
    look()
    const boxes = {}
    for (const node of document.querySelectorAll('[data-growth]')) {
      const box = node.getBoundingClientRect(), name = nameOf(node)
      if (!name || boxes[name] || !box.width) continue
      boxes[name] = [column(box.left + scrollX), line(box.top + scrollY), between(Math.round(box.width / CELL), 1, 400), between(Math.round(box.height / CELL), 1, 499)]
    }
    const from = new URLSearchParams(location.search).get('from') ?? ''
    add('scroll', { depth: page.depth, rows: between(Math.ceil(root.scrollHeight / CELL), 1, 500), boxes, ...(FROM.test(from) ? { from } : {}) })
    page.sent = page.depth
  }

  let last = 0
  function move(e) {
    if (e.pointerType !== 'mouse' || e.timeStamp - last < 50) return
    last = e.timeStamp
    const cell = `${column(e.pageX)},${line(e.pageY)}`, name = nameOf(e.target)
    cells[cell] = (cells[cell] ?? 0) + 1
    if (name) on[name] = (on[name] ?? 0) + 1
  }
  function click(e) {
    if (!e.isTrusted || e.target.closest?.('.growth-consent, [data-growth-settings]')) return
    let x = e.pageX, y = e.pageY
    const box = e.target.getBoundingClientRect(), left = box.left + scrollX, top = box.top + scrollY
    // 누른 것의 바깥이 찍혔으면 키보드로 누른 것이다(브라우저마다 0,0 처럼 아무 값이나 준다). 그것의 가운데로 적는다
    if (!e.detail || x < left - 1 || y < top - 1 || x > left + box.width + 1 || y > top + box.height + 1) { x = left + box.width / 2; y = top + box.height / 2 }
    add('click', { cell: `${column(x)},${line(y)}`, target: nameOf(e.target) ?? 'other' })
  }

  function start() {
    if (!me) {
      me = get(VISITOR) || crypto.randomUUID()
      set(VISITOR, me)
      listening = new AbortController()
      const quiet = { passive: true, signal: listening.signal }
      addEventListener('pointermove', move, quiet)
      addEventListener('click', click, { ...quiet, capture: true })
      addEventListener('scroll', look, quiet)
      addEventListener('pagehide', () => flush(true), quiet)
      document.addEventListener('visibilitychange', () => document.visibilityState === 'hidden' && flush(true), quiet)
      timer = setInterval(flush, EVERY)
    }
    if (page?.id === meta.dataset.page && page.path === location.pathname) return
    if (page) flush(true)
    if (!me) return
    page = { id: meta.dataset.page ?? '', path: location.pathname, depth: 0, sent: 0, opened: false, shown: new Set() }
    // 그림과 시험의 안이 자리를 잡은 뒤에 잰다. 그 전에 떠나면 떠날 때 잰다
    const soon = () => setTimeout(flush, 300)
    document.readyState === 'complete' ? soon() : addEventListener('load', soon, { once: true })
  }
  function stop() {
    clearInterval(timer); listening?.abort()
    for (const id of page?.shown ?? []) early.add(id)
    me = page = null; queue = []; cells = {}; on = {}
  }

  // ── 시험 ─────────────────────────────────────────────
  const hash = (text) => { let h = 0x811c9dc5; for (const c of text) h = Math.imul(h ^ c.charCodeAt(0), 0x01000193) >>> 0; return h }
  // 번호와 시험 이름으로 정하므로 다시 와도 같다. 두 번 섞어야 시험끼리 나뉨이 얽히지 않는다
  const pick = (id) => (hash(String(hash(`${id}:${me}`))) % 10000 < 5000 ? 'A' : 'B')

  function variant(id) {
    if (!list(meta?.dataset.experiments).includes(id)) return 'A'
    if (!me) { early.add(id); return 'A' }
    if (list(get(SKIP)).includes(id)) return 'A'
    const chosen = pick(id)
    if (!page.shown.has(id)) { page.shown.add(id); add('exposure', { experiment: id, variant: chosen }) }
    return chosen
  }
  const goal = (id) => { if (NAME.test(id)) add('goal', { goal: id }) }

  // ── 동의와 그만두기 ─────────────────────────────────────
  function agree() {
    if (me) return
    set(SKIP, [...new Set([...list(get(SKIP)), ...early])].join(' '))
    set(CONSENT, 'yes')
    start()
  }
  function forget() {
    if (state() === 'off') return
    const id = me ?? get(VISITOR)
    stop()
    set(CONSENT, 'no'); set(VISITOR, null); set(SKIP, null)
    document.querySelector('.growth-consent')?.remove()
    if (id) { set(FORGET, [...list(get(FORGET)), id].join(' ')); erase() }
  }
  // 수집기가 꺼져 있었으면 다음에 열 때 다시 부탁한다. 지워졌다는 답을 받아야 번호를 잊는다
  async function erase() {
    const asked = get(FORGET)
    if (asked && await post(list(asked).map((id) => row('forget', id))) && get(FORGET) === asked) set(FORGET, null)
  }

  const make = (tag, attrs = {}, kids = []) => {
    const node = document.createElement(tag)
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v)
    node.append(...kids)
    return node
  }
  function ask() {
    document.querySelector('.growth-consent')?.remove()
    const now = { yes: '지금은 기록을 모으고 있어요. 「모으지 마세요」를 누르면 기록 모으기를 멈추고, 지금까지 모은 내 기록도 지워요.', no: '지금은 모으지 않아요.' }[state()]
    const no = make('button', { type: 'button' }, ['모으지 마세요'])
    const yes = make('button', { type: 'button' }, ['모아도 좋아요'])
    const box = make('section', { class: 'growth-consent', 'aria-labelledby': 'growth-title' }, [
      make('h2', { id: 'growth-title' }, ['이 사이트에서 무엇을 보고 눌렀는지 기록을 모아도 될까요?']),
      make('p', {}, ['마우스가 움직인 자리와 누른 단추를 모아 화면을 고치는 데 써요. 입력한 글은 모으지 않고, 30일이 지나면 지워요. 거절해도 모든 기능을 그대로 쓸 수 있어요.']),
      ...(now ? [make('p', {}, [now])] : []),
      make('details', {}, [make('summary', {}, ['무엇을 모으나요?']), make('ul', {}, [
        make('li', {}, ['모으는 것: 본 화면, 누른 단추의 이름과 자리, 마우스가 움직인 자리, 어디까지 내려 보았는지, 어느 글을 보고 왔는지, 두 가지 화면 중 어느 것을 봤는지, 가입을 마쳤는지']),
        make('li', {}, ['모으지 않는 것: 입력한 글, 이름, 메일 주소, 접속한 컴퓨터의 주소(IP), 브라우저 정보']),
        make('li', {}, ['언제든 화면 맨 아래 「내 기록 설정」에서 기록 모으기를 멈추고 이미 모은 내 기록을 지울 수 있어요.']),
      ])]),
      make('div', { class: 'growth-choices' }, [no, yes]),
    ])
    no.addEventListener('click', forget)
    yes.addEventListener('click', () => { box.remove(); agree() })
    document.body.append(box)
    return no
  }

  function init() {
    const now = state()
    if (now === 'off') { stop(); return now }
    for (const button of document.querySelectorAll('[data-growth-settings]')) button.hidden = false
    erase()
    if (now === 'yes') start()
    if (now === 'ask' && !document.querySelector('.growth-consent')) ask()
    return now
  }

  document.addEventListener('click', (e) => { if (state() !== 'off' && e.target.closest?.('[data-growth-settings]')) ask().focus() })
  window.growth = { init, variant, goal, forget }
  init()
})()
