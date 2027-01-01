/* 저널 TV 모드 — 틀어 두면 저널 소식이 차례로 이어지는 화면(journal-tv-mode). 저널 패널의 「TV 모드」로 켠다.
   글 · 그림 · 점수 · AI CTO 는 여기서 만들지 않고 모두 h 로 받는다(이어 주는 곳은 app.js 의 CB_TV).
   h.posts()          저널 글(journal.js posts — 비공개는 이미 빠져 있음)      h.kinds  갈래 → [이름, 색, 그림](journal.js KINDS)
   h.bv(key)          사업 가치 점수(차례에만 쓰고 화면에는 보이지 않는다)
   h.poster(영상) → 그림 주소들(좋은 것부터)      h.clip(영상) → 소리 없이 도는 요소 | null      h.pic(id, w) → 그림 주소
   h.health() → { state: ok · stale · signin · denied, at }      h.signIn() · h.newBuild() → 스스로 다시 열었으면 true
   h.ask({ key }, 물음, 알림) → 그치기      알림 = { state: opening · looking · answer · done · handed · failed, text, sources }      h.askEnd()  대화를 닫음
   h.listen(알림) → 그치기      알림 = { state: listening · writing · text · failed, text }
   h.frame(on)        끼운 화면이면 바깥 화면이 이 틀을 창 가득 넓힌다
   아직 없는 것(주간 보고가 들어오면 이 이름으로 붙인다. 없으면 그 자리를 비우지 않고 건너뛴다):
   h.cue(key) → 큐카드의 { title, caps: [자막] } | null      h.order() → 큰 일의 차례 [key] | null      h.voice(on) → 소리를 켰으면 true */
window.CB_TV = function (h) {
  'use strict'
  const { el, clear, svgIcon } = h
  const DAY = 86400000, DAYS = 7, BIG = 7, ROWS = 4, REPLAY = 6
  const SHOW = 15000, CLIP = 30000, LIST = 12000, TURN = 6000 // 소식 하나 · 영상 · 묶음 · 한 바퀴 끝
  const IDLE = 5000, LEFT_MIN = 5000, SWIPE = 60
  const REST = 120000 // 자세히 · 묻기를 연 채 이만큼 만지지 않으면 방송으로 돌아간다
  const KEY = 'change-board-tv'
  const AIR = { done: 4, review: 3, result: 2, shots: 1 } // 방송하는 갈래 — 여럿이면 수가 큰 것이 이 소식의 이름
  const ASKS = ['무엇이 좋아지나요?', '언제부터 쓸 수 있나요?', '어떻게 만들었나요?']
  const still = window.matchMedia('(prefers-reduced-motion: reduce)')
  const ICON = {
    prev: 'M15 5l-7 7 7 7', next: 'M9 5l7 7-7 7', pause: 'M9 5v14M15 5v14', play: 'M8 5v14l11-7z', more: 'M5 7h14M5 12h14M5 17h9',
    ask: 'M4 5h16v11H11l-5 4v-4H4z', mute: 'M4 9v6h4l5 4V5L8 9zM17 9l4 6M21 9l-4 6', sound: 'M4 9v6h4l5 4V5L8 9zM16.5 9a4 4 0 0 1 0 6M19 6.5a8 8 0 0 1 0 11', end: 'M6 6l12 12M18 6L6 18', back: 'M10 5l-7 7 7 7M3 12h18',
    mic: 'M12 3a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3M6 11a6 6 0 0 0 12 0M12 17v4', send: 'M5 12h14M13 6l6 6-6 6',
  }
  const N = {}
  let on = false, list = [], i = 0, layer = '', held = false, left = 0, since = 0, timer = 0, idle = 0, rest = 0, waiting = 0, sound = false, stopAsk = null, stopMic = null
  const fast = () => Number(window.CB_TV_SPEED) || 1 // 시험이 시간을 줄일 때만
  let mem = {}
  try { mem = JSON.parse(localStorage.getItem(KEY) || '{}') || {} } catch (e) { mem = {} }
  let aired = new Set(Array.isArray(mem.aired) ? mem.aired : []), alive = new Set()
  const HERE = KEY + '-on:' + window.name // 켜 둔 채 다시 열리면(새 판 · 로그인) 이어서 튼다
  const here = (v) => { try { v ? sessionStorage.setItem(HERE, v) : sessionStorage.removeItem(HERE) } catch (e) { /* 다시 열면 저널부터 */ } }
  // 지금 있는 글의 표시는 모두, 빠진 글의 것은 최근 300개까지 — 며칠을 켜 두어도 늘어나지 않는다
  const keep = () => { const l = [...aired]; aired = new Set(l.filter((m) => !alive.has(m)).slice(-300).concat(l.filter((m) => alive.has(m)))); try { localStorage.setItem(KEY, JSON.stringify({ aired: [...aired] })) } catch (e) { /* 이 창에서만 기억 */ } }

  /* ── 차례 ── 저널 글을 일마다 하나의 소식으로 모으고, 새것과 사업 가치가 큰 것부터 놓는다 */
  function stories() {
    const by = new Map()
    alive = new Set()
    for (const p of h.posts()) {
      if (!p.key || !AIR[p.kind]) continue // 어느 일인지 모르는 글 · 물음 · 답 · 막힘은 여럿이 보는 화면에 혼자 띄우지 않는다
      if (!by.has(p.key)) by.set(p.key, [])
      by.get(p.key).push(p); alive.add(p.mark)
    }
    return [...by].map(([key, posts]) => {
      const top = posts.slice().sort((a, b) => AIR[b.kind] - AIR[a.kind] || b.at - a.at)[0], cue = h.cue ? h.cue(key) : null
      const video = posts.find((p) => p.kind === 'result' && p.result.what === 'video'), shots = posts.find((p) => p.kind === 'shots')
      return { type: 'story', id: key, key, posts, kind: top.kind, at: posts[0].at, title: (cue && cue.title) || top.title, caps: (cue && cue.caps) || [], bv: h.bv(key) || 0,
        marks: posts.map((p) => p.mark), video: video ? video.result : null, pics: shots ? shots.pics : [] }
    })
  }
  function program() {
    const all = stories(), week = all.filter((s) => s.at >= h.now() - DAYS * DAY)
    const old = !week.length // 7일 안에 소식이 없으면 지난 소식을 날짜와 함께 되풀이한다
    const use = old ? all.sort((a, b) => b.at - a.at).slice(0, REPLAY) : week
    use.forEach((s) => { s.fresh = aired.size > 0 && s.marks.some((m) => !aired.has(m)); s.old = old })
    const rank = (a, b) => b.fresh - a.fresh || b.bv - a.bv || b.at - a.at
    const first = use.slice().sort(rank), lead = ((h.order && h.order()) || []).filter((k) => use.some((s) => s.key === k))
    // 한 화면을 차지하는 일곱 — 새 소식은 점수가 낮아도 먼저, 그다음 주간 보고가 고른 큰 일(있으면), 그다음 점수
    const big = new Set([...first.filter((s) => s.fresh).map((s) => s.key), ...lead, ...first.map((s) => s.key)].filter((k, i, l) => l.indexOf(k) === i).slice(0, BIG))
    const out = use.filter((s) => old || big.has(s.key)).sort(old ? (a, b) => b.at - a.at : rank), small = use.filter((s) => !out.includes(s)).sort(rank)
    for (let k = 0; k < small.length; k += ROWS) out.push({ type: 'list', id: 'list:' + k, title: '그 밖에 한 일', rows: small.slice(k, k + ROWS), marks: small.slice(k, k + ROWS).flatMap((s) => s.marks) })
    const asks = h.posts().filter((p) => p.kind === 'ask' && p.key)
    if (asks.length && !old) out.push({ type: 'asks', id: 'asks', title: '답을 기다리는 일 ' + asks.length + '건', rows: asks.slice(0, ROWS), marks: [] })
    if (out.length) out.push({ type: 'turn', id: 'turn', marks: [] })
    return out
  }
  const now = () => list[i]
  const long = (s) => (s.type === 'story' ? (moves(s) ? CLIP : SHOW) : s.type === 'turn' ? TURN : LIST) / fast()

  /* ── 틀 ── */
  const btn = (id, icon, text, fn, cls) => { const b = el('button', { type: 'button', class: 'tv-b' + (cls ? ' ' + cls : ''), 'data-tv': id, onclick: fn }, [svgIcon(ICON[icon]), el('span', { text })]); return b }
  const setBtn = (b, icon, text) => b.replaceChildren(svgIcon(ICON[icon]), el('span', { text }))
  function build() {
    N.stage = el('div', { class: 'tv-stage' })
    N.b = { prev: btn('prev', 'prev', '이전', () => step(-1)), play: btn('play', 'pause', '멈춤', toggle), next: btn('next', 'next', '다음', () => step(1)), more: btn('more', 'more', '자세히', openDetail),
      ...(h.ask ? { ask: btn('ask', 'ask', 'AI CTO에게 묻기', () => openAsk(), 'main') } : {}), ...(h.voice ? { sound: btn('sound', 'mute', '소리 켜기', flipSound) } : {}), end: btn('end', 'end', 'TV 모드 끝내기', () => close()) }
    N.bar = el('div', { class: 'tv-bar', role: 'toolbar', 'aria-label': 'TV 모드 조작' }, Object.values(N.b))
    N.segs = el('div', { class: 'tv-segs', 'aria-hidden': 'true' })
    N.nextT = el('p', { class: 'tv-next' })
    N.root = el('section', { class: 'tv', id: 'journalTv', role: 'dialog', 'aria-modal': 'true', 'aria-label': '저널 TV 모드', tabindex: '-1', hidden: true }, [
      el('header', { class: 'tv-top' }, [N.tag = el('div', { class: 'tv-tag' }), N.warn = el('p', { class: 'tv-warn', role: 'status', hidden: true }), N.clock = el('div', { class: 'tv-clock' })]),
      N.stage, el('footer', { class: 'tv-foot' }, [N.nextT, N.segs, N.bar]), N.layer = el('div', { class: 'tv-layer', hidden: true }), N.full = el('div', { class: 'tv-full', role: 'alert', hidden: true })])
    document.body.append(N.root)
    N.root.addEventListener('pointermove', (e) => { if (e.movementX || e.movementY) wake() })
    N.root.addEventListener('pointerdown', () => wake())
    N.root.addEventListener('click', () => { if (N.wantFull && N.full.hidden) full() }) // 저절로 다시 열려 창 가득인 채면, 다음에 누를 때 전체 화면으로
    let x0 = null
    N.stage.addEventListener('touchstart', (e) => { x0 = e.touches[0].clientX }, { passive: true })
    N.stage.addEventListener('touchend', (e) => { const dx = x0 == null ? 0 : e.changedTouches[0].clientX - x0; x0 = null; if (Math.abs(dx) > SWIPE) step(dx < 0 ? 1 : -1) })
    window.addEventListener('keydown', keys, true)
    window.addEventListener('message', heard)
    document.addEventListener('visibilitychange', () => { if (!on) return; if (document.hidden) stop(); else { lock(); if (!held && !layer) run() } })
    // 전체 화면의 Esc 는 브라우저가 먼저 가져간다 — 자세히 · 묻기를 보던 중이면 그것만 닫고 창 가득으로 남는다
    document.addEventListener('fullscreenchange', () => { if (!on || document.fullscreenElement || !N.wasFull) return; N.wasFull = false; if (!N.full.hidden) N.wantFull = true; else if (layer) back(); else close() }) // 로그인 창이 뜨면 전체 화면이 풀린다 — 끝낸 것이 아니다
    setInterval(() => {
      if (!on) return
      clock(); health()
      if (N.root.classList.contains('running') && !document.hidden && performance.now() - since > left + 5000) tick() // 넘어갈 때가 지났는데 그대로면(절전 · 오류) 다시 민다
    }, 10000 / fast())
  }

  /* ── 장면 ── */
  const pad = (n) => String(n).padStart(2, '0')
  function when(t) {
    const d = new Date(t), n = new Date(h.now()), days = Math.round((new Date(n.getFullYear(), n.getMonth(), n.getDate()) - new Date(d.getFullYear(), d.getMonth(), d.getDate())) / DAY)
    const hm = (d.getHours() < 12 ? '오전 ' : '오후 ') + ((d.getHours() + 11) % 12 + 1) + ':' + pad(d.getMinutes())
    return days === 0 ? '오늘 ' + hm : days === 1 ? '어제 ' + hm : d.getMonth() + 1 + '월 ' + d.getDate() + '일'
  }
  function clock() { const d = new Date(h.now()); N.clock.replaceChildren(el('b', { text: (d.getHours() < 12 ? '오전 ' : '오후 ') + ((d.getHours() + 11) % 12 + 1) + ':' + pad(d.getMinutes()) }), el('span', { text: d.getMonth() + 1 + '월 ' + d.getDate() + '일 ' + '일월화수목금토'[d.getDay()] + '요일' })) }
  // 그림 주소를 좋은 것부터 써 본다. 유튜브는 없는 그림에도 120 폭의 회색 그림을 주므로 폭으로 가린다
  function img(srcs, name, onbad, onok) {
    let k = 0
    const n = el('img', { alt: name.replace(/\.\w+$/, ''), decoding: 'async', referrerpolicy: 'no-referrer', draggable: 'false' })
    const more = () => { k++; if (k < srcs.length) n.src = srcs[k]; else if (onbad) onbad(n) }
    n.addEventListener('error', more)
    n.addEventListener('load', () => { if (n.naturalWidth <= 120 && k < srcs.length - 1) more(); else if (onok) onok(n) })
    n.src = srcs[0]
    return n
  }
  const pic = (p, w, onbad, onok) => img(p.src ? h.poster(p) : [h.pic(p.id, w)], p.name, onbad, onok)
  const moves = (s) => !!(s.video && s.video.src === 'yt' && h.clip && !still.matches)
  // 영상은 대표 그림 위에 얹고, 정말 돌기 시작했을 때만 보인다 — 막혔거나 지워진 영상의 오류 화면이 방송에 나오지 않게
  function film(v, onbad, opt) {
    const box = el('div', { class: 'tv-pic is-video' }, pic(v, 1600, onbad)), f = h.clip && !still.matches ? h.clip(v, opt || {}) : null
    if (f) { f.addEventListener('load', () => tell(f, { event: 'listening', id: 'tv', channel: 'widget' })); box.append(f) }
    return box
  }
  const tell = (f, m) => { try { f.contentWindow.postMessage(JSON.stringify(m), new URL(f.src).origin) } catch (e) { /* 이미 사라진 영상 */ } }
  const films = (fn) => N.root.querySelectorAll('.tv-slide:not(.out) iframe').forEach((f) => tell(f, { event: 'command', func: fn, args: '' }))
  function heard(e) { // 재생기가 알린 상태(1 = 도는 중)
    const f = [...N.root.querySelectorAll('iframe')].find((x) => x.contentWindow === e.source)
    if (!f || e.origin !== new URL(f.src).origin) return
    let d = null
    try { d = typeof e.data === 'string' ? JSON.parse(e.data) : e.data } catch (x) { return }
    if (d && d.info && d.info.playerState === 1) f.classList.add('on')
  }
  const tall = new Map() // 사진 → 세로로 긴가(휴대폰 화면). 받아 본 뒤에 안다
  const see = (p) => (n) => { if (tall.size > 400) tall.clear(); tall.set(p.id, n.naturalHeight > n.naturalWidth * 1.2) }
  // 다음 소식의 그림을 미리 받는다 — 넘어갈 때 빈자리가 보이지 않게(늘 한 소식 것만 든다)
  function ahead() {
    const s = list[(i + 1) % list.length]
    N.ahead = s && s.type === 'story' ? (s.video ? [pic(s.video, 1600)] : s.pics.slice(0, 2).map((p) => pic(p, 1600, null, see(p)))) : []
  }
  function media(s) {
    const lost = (n) => { const f = n.closest('.tv-pic'), m = f && f.parentNode; if (!m) return; f.remove(); if (!m.children.length) m.closest('.tv-slide').classList.add('plain') } // 못 받은 그림은 빼고 글만 크게
    if (s.video) return el('div', { class: 'tv-media' }, film(s.video, lost))
    if (!s.pics.length) return null
    const [a, b] = s.pics, box = el('div', { class: 'tv-media' }), one = (p) => el('div', { class: 'tv-pic' }, pic(p, 1600, lost, (n) => { see(p)(n); pair() }))
    // 휴대폰 화면은 두 장을 나란히. 사진 이름이 아니라 그림의 가로세로로 가린다
    const pair = () => { if (b && !box.dataset.two && tall.get(a.id) && box.children.length) { box.dataset.two = '1'; const n = el('div', { class: 'tv-pic', hidden: true }, pic(b, 1600, lost, (m) => { see(b)(m); if (tall.get(b.id)) { box.classList.add('two'); n.hidden = false } else n.remove() })); box.prepend(n) } }
    box.append(one(a)); pair()
    return box
  }
  function slide(s) {
    const n = el('article', { class: 'tv-slide is-' + s.type })
    if (s.type === 'story') {
      const m = media(s)
      if (!m) n.classList.add('plain')
      n.append(el('div', { class: 'tv-text' }, [el('h1', { class: s.title.length > 26 ? 'long' : '', text: s.title }), s.caps.length ? el('p', { class: 'tv-say' }, s.caps.slice(0, 2).map((c) => el('span', { text: c + ' ' }))) : null]))
      if (m) n.append(m)
    } else if (s.type === 'turn') {
      const k = waiting
      n.append(el('div', { class: 'tv-text' }, [el('h1', { text: k ? '새 소식 ' + k + '개가 들어왔어요' : '지금까지의 소식을 모두 보여 드렸어요' }), el('p', { class: 'tv-say', text: k ? '새 소식부터 이어서 보여 드려요.' : '아직 새 소식이 없어 처음부터 다시 보여 드려요.' })]))
    } else {
      n.append(el('div', { class: 'tv-text' }, el('h1', { text: s.title })), el('ul', { class: 'tv-rows' }, s.rows.map((r) => el('li', {}, [
        el('span', { class: 'tv-k tv-' + h.kinds[r.kind][1] }, [svgIcon(h.kinds[r.kind][2]), h.kinds[r.kind][0]]), el('b', { text: r.title }), el('time', { text: when(r.at) })]))))
    }
    return n
  }
  function tag(s) {
    const k = s.type === 'story' ? h.kinds[s.kind] : null
    N.tag.replaceChildren(...(k ? [el('span', { class: 'tv-k tv-' + k[1] }, [svgIcon(k[2]), k[0]]), el('time', { text: when(s.at) }), s.old ? el('em', { text: '지난 소식' }) : s.fresh ? el('em', { class: 'new', text: '새 소식' }) : ''] : [el('span', { class: 'tv-k', text: '저널' })]))
  }
  function foot() {
    const n = list[(i + 1) % list.length], real = list.filter((s) => s.type !== 'turn')
    N.nextT.replaceChildren(...(now().type === 'turn' ? [el('span', { text: '다음' }), el('b', { text: waiting ? '새 소식부터' : real[0].title })] : n.type === 'turn' ? [el('span', { text: '마지막 소식이에요' })] : [el('span', { text: '다음' }), el('b', { text: n.title })]),
      waiting && now().type !== 'turn' ? el('em', { text: '다 본 뒤 새 소식 ' + waiting + '개부터 나와요' }) : '')
    N.segs.replaceChildren(...real.map((s, k) => el('i', { class: k < i || now().type === 'turn' ? 'done' : k === i ? 'now' : '' }, el('u'))))
  }
  function show(k, dir, cut) {
    i = (k + list.length) % list.length
    const s = now(), old = [...N.stage.children], n = slide(s)
    n.dataset.dir = dir || 'on'
    N.stage.append(n)
    old.forEach((o) => { if (cut || still.matches || o.classList.contains('out')) return o.remove(); o.classList.add('out'); o.inert = true; setTimeout(() => o.remove(), 420) }) // 비공개가 된 소식(cut)은 흐려지지 않고 바로 없앤다
    N.root.dataset.type = s.type
    tag(s); foot(); clock(); health()
    s.marks.forEach((m) => aired.add(m)); keep(); here(s.id); ahead()
    left = long(s); held || layer ? stop() : run()
    look()
  }

  /* ── 흐름 ── */
  function run() {
    clearTimeout(timer)
    since = performance.now()
    N.root.classList.add('running')
    const seg = N.segs.querySelector('.now u'), all = long(now())
    if (seg) { seg.style.animation = 'none'; void seg.offsetWidth; seg.style.animation = still.matches ? '' : 'tv-fill ' + all + 'ms linear forwards'; seg.style.animationDelay = -(all - left) + 'ms' }
    films('playVideo')
    timer = setTimeout(tick, left)
  }
  // 소식 하나를 그리다 잘못되어도 방송은 멈추지 않는다 — 그 소식을 건너뛴다
  function tick() {
    try { step(1, true) } catch (e) { console.error('[tv]', e); since = performance.now(); left = 2000; clearTimeout(timer); timer = setTimeout(tick, left) }
  }
  function stop() {
    if (N.root.classList.contains('running')) left = Math.max(LEFT_MIN / fast(), left - (performance.now() - since))
    clearTimeout(timer)
    N.root.classList.remove('running')
    films('pauseVideo')
  }
  // 한 바퀴가 끝나면 그때 새 소식을 담는다 — 보던 소식이 도중에 바뀌지 않게
  function step(d, auto) {
    if (!list.length) return
    if (d > 0 && i === list.length - 1) {
      if (auto && h.newBuild && h.newBuild()) return // 새 판이 있으면 여기서 스스로 다시 연다
      list = program(); waiting = 0
      if (!list.length) return empty()
      return show(0, 'next')
    }
    if (d < 0 && i === 0) return show(Math.max(0, list.length - 2), 'prev') // 「한 바퀴 끝」 화면은 뒤로 갈 때 지나친다
    show(i + d, d > 0 ? 'next' : 'prev')
  }
  function toggle() { held ? resume() : pause() }
  function pause() { held = true; stop(); look(); wake() }
  function resume() { held = false; layer = ''; run(); look(); wake() }
  function look() {
    N.root.dataset.held = held ? '1' : ''
    setBtn(N.b.play, held ? 'play' : 'pause', held ? '이어 보기' : '멈춤')
    if (N.b.sound) setBtn(N.b.sound, sound ? 'sound' : 'mute', sound ? '소리 끄기' : '소리 켜기')
    const story = !!now() && now().type === 'story'
    N.b.more.disabled = !story
    if (N.b.ask) N.b.ask.disabled = !story
  }
  function flipSound() { sound = !sound && h.voice(true); if (!sound) h.voice(false); look(); wake() }
  // 단추는 손을 대면 나오고, 틀어 둔 채 5초 동안 만지지 않으면 숨는다. 멈춰 있으면 그대로 둔다
  function wake() {
    if (!on) return
    N.root.classList.add('hot')
    clearTimeout(idle); clearTimeout(rest)
    if (layer) rest = setTimeout(leave, REST / fast())
    idle = setTimeout(() => { if (held || layer || !N.full.hidden) return; N.root.classList.remove('hot'); if (N.bar.contains(document.activeElement)) N.root.focus({ preventScroll: true }) }, IDLE)
  }
  // 자세히 · 묻기를 열어 둔 채 자리를 뜨면 방송으로 돌아간다. 답을 받는 중이면 기다린다. 「멈춤」을 누른 것은 사람이 정한 것이라 그대로 둔다
  function leave() { if (!layer) return; if (stopAsk || stopMic) { rest = setTimeout(leave, REST / fast()); return } back.to = ''; back() }
  function empty() {
    list = []; here('empty'); N.stage.replaceChildren(el('article', { class: 'tv-slide plain' }, el('div', { class: 'tv-text' }, [el('h1', { text: '아직 보여 드릴 소식이 없어요' }), el('p', { class: 'tv-say', text: '새 소식이 올라오면 저절로 시작해요.' })])))
    N.tag.replaceChildren(el('span', { class: 'tv-k', text: '저널' })); N.nextT.replaceChildren(); N.segs.replaceChildren(); stop(); clock(); look()
  }

  /* ── 자료를 다시 읽었을 때 ── */
  function refresh() {
    if (!on) return
    health()
    const all = stories(), keys = new Set(all.map((s) => s.key))
    if (!list.length) { list = program(); if (list.length) show(0); return }
    // 비공개가 되었거나 사라진 소식은 다음 차례를 기다리지 않고 곧바로 뺀다
    const at = now() || {}, asks = new Set(h.posts().filter((p) => p.kind === 'ask' && p.key).map((p) => p.id))
    const gone = (s) => (s.type === 'story' ? !keys.has(s.key) : (s.type === 'list' || s.type === 'asks') && !s.rows.length)
    list = list.map((s) => (s.type === 'list' ? { ...s, rows: s.rows.filter((r) => keys.has(r.key)) } : s.type === 'asks' ? { ...s, title: '답을 기다리는 일 ' + asks.size + '건', rows: s.rows.filter((r) => asks.has(r.id)) } : s)).filter((s) => !gone(s))
    const k = list.findIndex((s) => s.id === at.id)
    if (k < 0 && layer) { back(true); N.root.focus({ preventScroll: true }) } // 자세히 · 묻기로 보던 것이 빠지면 그 층부터 닫는다
    if (!list.some((s) => s.type !== 'turn')) return empty()
    const cut = k < 0 || (at.rows && list[k].rows.length < at.rows.length)
    if (cut) show(k < 0 ? Math.min(i, list.length - 1) : k, 'on', true); else i = k
    waiting = all.filter((s) => s.at >= h.now() - DAYS * DAY && s.marks.some((m) => !aired.has(m)) && !list.some((x) => x.marks.some((m) => s.marks.includes(m)))).length
    foot()
    if (!cut && N.root.classList.contains('running')) { left = Math.max(0, left - (performance.now() - since)); run() }
  }
  // 멀리서도 보이는 안내 — 소식을 못 읽으면 띠, 로그인이나 권한이 끊기면 소식을 가리고 화면 가득
  function health() {
    const s = h.health(), full = s.state === 'signin' || s.state === 'denied'
    N.warn.hidden = s.state !== 'stale'
    N.warn.textContent = when(s.at) + '까지 받은 소식이에요. 새 소식을 못 불러와 다시 시도해요.'
    if ((full ? s.state : '') === (N.shut || '')) return
    N.shut = full ? s.state : ''
    N.full.hidden = !full
    N.root.classList.toggle('shut', full)
    if (!full) { if (!held && !layer) run(); return }
    stop(); if (layer) back(true)
    const signin = s.state === 'signin'
    clear(N.full).append(el('h1', { text: signin ? '로그인 시간이 지나 소식을 가렸어요' : '이 계정으로는 소식을 볼 수 없어요' }), el('p', { text: signin ? '아래 단추로 다시 로그인하면 보던 소식부터 이어져요.' : '공장장에게 보기 권한을 요청해 주세요. 권한이 생기면 저절로 이어져요.' }),
      signin ? el('button', { type: 'button', class: 'tv-b main big', 'data-tv': 'signin', onclick: () => h.signIn() }, '다시 로그인') : '')
    const b = N.full.querySelector('button'); (b || N.root).focus()
  }

  /* ── 끼어들기: 자세히 · 묻기 ── 들어갈 때 멈추고, 돌아오면 보던 소식의 남은 만큼부터(그 전에 멈춰 두었으면 멈춘 채로) */
  function enter(name, nodes, focus) {
    stop(); layer = name
    N.layer.className = 'tv-layer is-' + name; N.layer.hidden = false
    clear(N.layer).append(...nodes)
    N.root.classList.add('covered')
    const f = N.layer.querySelector(focus || 'button'); if (f) f.focus({ preventScroll: true })
    wake()
  }
  function back(quiet) {
    hush(layer === 'ask')
    if (layer === 'ask' && back.to === 'detail' && quiet !== true) { back.to = ''; return openDetail() }
    layer = ''; back.to = ''; N.layer.hidden = true; clear(N.layer); N.root.classList.remove('covered')
    if (quiet === true) return
    if (!held) run()
    look(); N.root.focus({ preventScroll: true })
  }
  const head = (text) => el('div', { class: 'tv-lh' }, [btn('back', 'back', text || 'TV 모드로 돌아가기', () => back())])
  function openDetail() {
    const s = now()
    if (!s || s.type !== 'story') return
    const items = [...(s.video ? [{ v: s.video, name: s.video.name }] : []), ...s.posts.filter((p) => p.pics).flatMap((p) => p.pics).map((p) => ({ p, name: p.name }))]
    const docs = s.posts.filter((p) => p.kind === 'result' && p.result.what !== 'video').map((p) => p.result)
    const big = el('figure', { class: 'tv-big' }), pick = (k) => {
      const x = items[k]
      big.replaceChildren(x.v ? film(x.v, null, { controls: true }) : pic(x.p, 1600), el('figcaption', { text: x.name.replace(/\.\w+$/, '') }))
      thumbs.querySelectorAll('button').forEach((b, n) => b.setAttribute('aria-pressed', String(n === k)))
    }
    const thumbs = el('div', { class: 'tv-thumbs' }, items.map((x, k) => el('button', { type: 'button', 'aria-label': x.name.replace(/\.\w+$/, '') + ' 보기', onfocus: () => pick(k), onclick: () => pick(k) }, [pic(x.p || x.v, 400), x.v ? svgIcon(ICON.play) : ''])))
    const log = el('ol', { class: 'tv-log' }, s.posts.map((p) => { const k = h.kinds[p.kind]; return el('li', {}, [el('div', {}, [el('span', { class: 'tv-k tv-' + k[1] }, [svgIcon(k[2]), k[0]]), el('time', { text: when(p.at) })]), p.text ? el('p', { text: p.text }) : null]) }))
    const lh = head(); if (h.ask) lh.append(btn('ask2', 'ask', 'AI CTO에게 묻기', () => openAsk('detail'), 'main'))
    enter('detail', [lh, el('div', { class: 'tv-cols' + (items.length ? '' : ' one') }, [items.length ? el('div', { class: 'tv-show' }, [big, items.length > 1 ? thumbs : null]) : null,
      el('div', { class: 'tv-read' }, [el('h1', { text: s.title }), s.caps.length ? el('p', { class: 'tv-say', text: s.caps.join(' ') }) : null, docs.length ? el('ul', { class: 'tv-docs' }, docs.map((d) => el('li', { text: d.name }))) : null, el('h2', { text: '이 일의 소식' }), log])])])
    if (items.length) pick(0)
  }
  function openAsk(from) {
    const s = now() // 누른 때의 소식에 묶는다 — 그 뒤로 화면이 넘어가지 않는다
    if (!s || s.type !== 'story' || !h.ask) return
    back.to = from === 'detail' ? 'detail' : ''
    const q = { s, talk: el('div', { class: 'tv-talk', 'aria-live': 'polite' }), field: el('input', { type: 'text', class: 'tv-in', placeholder: '궁금한 점을 적어 주세요', 'aria-label': '궁금한 점', maxlength: '300' }) }
    const go = (t) => { t = t.trim(); if (t) say(q, t) }
    q.mic = h.listen ? btn('mic', 'mic', '말로 묻기', () => listen(q, go)) : null
    const send = btn('send', 'send', '질문하기', () => {}, 'main'); send.type = 'submit'
    q.form = el('form', { class: 'tv-form', onsubmit: (e) => { e.preventDefault(); go(q.field.value); q.field.value = '' } }, [q.field, send, q.mic])
    q.note = el('p', { class: 'tv-note', role: 'status', hidden: true })
    q.choices = el('div', { class: 'tv-asks' }, ASKS.map((t) => el('button', { type: 'button', class: 'tv-q', onclick: () => go(t) }, t)))
    enter('ask', [head(from === 'detail' ? '자세히로 돌아가기' : ''), el('div', { class: 'tv-cols' }, [
      el('aside', { class: 'tv-about' }, [el('span', { text: '이 소식도 질문과 함께 보내요' }), s.pics.length || s.video ? pic(s.pics[0] || s.video, 800, (n) => n.remove()) : null, el('b', { text: s.title }), el('p', { text: '소식 보기에는 비용이 없어요. AI CTO와 묻고 답할 때만 비용이 들어요.' })]),
      el('div', { class: 'tv-conv' }, [q.talk, q.choices, q.form, q.note])])], '.tv-q')
  }
  // 말로 묻기 — 이 맥에서 받아쓴 글이 그대로 물음이 된다. 듣는 중에 다시 누르면 거기까지
  function listen(q, go) {
    const quiet = (t) => { stopMic = null; setBtn(q.mic, 'mic', '말로 묻기'); q.note.hidden = !t; q.note.textContent = t || ''; wake() }
    if (stopMic) { stopMic(true); return }
    stopMic = h.listen((d) => {
      if (d.state === 'listening') { setBtn(q.mic, 'pause', '말 마치고 묻기'); q.note.hidden = false; q.note.textContent = '듣고 있어요. 말을 마치면 저절로 질문해요.' }
      else if (d.state === 'writing') { q.note.hidden = false; q.note.textContent = '말한 내용을 글로 옮기고 있어요.' }
      else if (d.state === 'text') { quiet(); go(d.text) }
      else quiet(d.text)
    })
  }
  function say(q, text) {
    if (stopAsk) stopAsk()
    if (stopMic) { stopMic(); stopMic = null }
    const a = el('div', { class: 'tv-a' }), box = el('div', { class: 'tv-turn' }, [el('p', { class: 'tv-me', text }), a])
    q.talk.replaceChildren(box); q.choices.hidden = q.form.hidden = q.note.hidden = true
    const put = (cls, t) => a.replaceChildren(el('p', { class: cls, text: t }))
    put('tv-wait', 'AI CTO에 연결하고 있어요.')
    const end = () => {
      stopAsk = null
      const again = btn('again', 'ask', '하나 더 묻기', () => { q.choices.hidden = q.form.hidden = false; again.parentNode.remove(); q.choices.firstChild.focus() })
      box.append(el('div', { class: 'tv-after' }, [btn('back2', 'back', back.to ? '자세히로 돌아가기' : 'TV 모드로 돌아가기', () => back(), 'main'), again]))
      box.querySelector('[data-tv="back2"]').focus({ preventScroll: true }); wake()
    }
    let over = false
    const cut = h.ask({ key: q.s.key }, text, (d) => {
      if (over) return
      if (d.state === 'looking') { if (!a.querySelector('.tv-ans')) put('tv-wait', '관련 문서와 기록에서 답을 찾고 있어요.') }
      else if (d.state === 'answer') put('tv-ans', d.text)
      else if (d.state === 'done') { over = true; if (d.sources && d.sources.length) a.append(el('p', { class: 'tv-src', text: '참고한 자료: ' + d.sources.join(', ') })); end() }
      else if (d.state === 'handed') { over = true; put('tv-ans', '지금은 바로 답할 수 없어 작업 채팅에 질문을 남겼어요. 답이 오면 AI CTO 화면의 대화에서 확인해 주세요.'); end() }
      else if (d.state === 'failed') { over = true; put('tv-ans', d.text || '질문을 보내지 못했어요. 잠시 뒤 다시 물어봐 주세요.'); end() }
    })
    if (!over) stopAsk = () => { over = true; cut() }
  }

  /* ── 글쇠 · 리모컨 ── 방송 중: ← → 앞뒤 · 빈칸 멈추기 · ↓ 자세히 · 확인 단추 줄. 단추 줄과 자세히 · 묻기 안: 화살표로 옮기고 확인으로 고름 */
  function keys(e) {
    if (!on || e.metaKey || e.ctrlKey || e.altKey || e.isComposing) return
    const k = e.key, a = document.activeElement, typing = a && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName)
    if (k === 'Tab') { trap(e); wake(); return }
    const take = () => { e.preventDefault(); e.stopPropagation(); wake() }
    if (k === 'Escape' || k === 'GoBack' || k === 'BrowserBack') { take(); if (layer) return back(); if (N.bar.contains(a) && !held) { N.root.classList.remove('hot'); return N.root.focus() } return close() }
    if (!N.full.hidden) { if (k === 'Enter' || k === ' ') return; take(); return }
    const dir = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[k]
    if (layer) {
      if (!dir || (typing && (k === 'ArrowLeft' || k === 'ArrowRight'))) { e.stopPropagation(); return }
      take()
      const f = focusables(N.layer), n = f.indexOf(a) + dir
      const log = N.layer.querySelector('.tv-read')
      if (n >= f.length && log && log.scrollHeight > log.clientHeight) { log.scrollBy({ top: 160, behavior: still.matches ? 'auto' : 'smooth' }); return }
      if (f[n]) f[n].focus()
      return
    }
    const inBar = N.bar.contains(a)
    if (k === 'MediaPlayPause' || (k === ' ' && !inBar)) { take(); return toggle() }
    if (k === 'PageDown' || k === 'MediaTrackNext') { take(); return step(1) }
    if (k === 'PageUp' || k === 'MediaTrackPrevious') { take(); return step(-1) }
    if (k === 'ArrowDown') { take(); return openDetail() }
    if (k === 'ArrowUp') { take(); return N.root.focus() }
    if (k === 'ArrowRight' || k === 'ArrowLeft') { take(); if (!inBar) return step(dir); const f = focusables(N.bar), n = f[f.indexOf(a) + dir]; if (n) n.focus(); return }
    if (k === 'Enter' && !inBar) { take(); N.b.play.focus() }
    else wake()
  }
  const focusables = (box) => [...box.querySelectorAll('button:not([disabled]), input, a[href]')].filter((n) => n.getClientRects().length)
  function trap(e) { const box = !N.full.hidden ? N.full : layer ? N.layer : N.bar, f = focusables(box); if (!f.length) return; const k = f.indexOf(document.activeElement); if (k < 0 || (e.shiftKey ? k === 0 : k === f.length - 1)) { e.preventDefault(); f[e.shiftKey ? f.length - 1 : 0].focus() } }

  /* ── 켜고 끄기 ── */
  const full = () => { N.wantFull = false; if (N.root.requestFullscreen) N.root.requestFullscreen({ navigationUI: 'hide' }).then(() => { N.wasFull = true }).catch(() => {}) } // 거절되면 창 가득
  let wakeLock = null
  async function lock() { try { wakeLock = await navigator.wakeLock.request('screen') } catch (e) { wakeLock = null } } // 화면이 저절로 꺼지지 않게. 안 되면 컴퓨터의 설정을 따른다
  function open(opt = {}) {
    if (on) return
    if (!N.root) build()
    on = true; held = false; layer = ''; waiting = 0; sound = false
    N.opener = document.activeElement
    N.root.hidden = false
    document.documentElement.classList.add('tv-lock')
    if (h.frame) h.frame(true)
    N.wantFull = !!opt.again
    if (!opt.windowed && !opt.again) full()
    if (h.layer) h.layer(true, () => close(true))
    lock()
    list = program()
    if (list.length) show(Math.max(0, list.findIndex((s) => s.id === opt.again))); else empty()
    N.root.focus({ preventScroll: true })
    if (!opt.quiet) wake()
  }
  // 묻던 것 · 듣던 것을 그친다. end 면 대화 연결까지 닫는다(비용이 드는 것은 묻는 동안만)
  function hush(end) { if (stopAsk) stopAsk(); if (stopMic) stopMic(); stopAsk = stopMic = null; if (end && h.askEnd) h.askEnd() }
  function close(fromBack) {
    if (!on) return
    on = false; stop(); clearTimeout(idle); clearTimeout(rest); hush(true); here('')
    if (h.voice) h.voice(false)
    if (wakeLock) wakeLock.release().catch(() => {})
    N.wasFull = N.wantFull = false
    const home = () => { if (!on && N.opener && N.opener.isConnected) N.opener.focus({ preventScroll: true }) }
    if (document.fullscreenElement) document.exitFullscreen().then(home).catch(() => {}) // 전체 화면이 풀리기 전에는 바깥 단추가 초점을 받지 못한다
    if (h.frame) h.frame(false)
    if (h.layer && fromBack !== true) h.layer(false)
    N.root.hidden = true; N.root.classList.remove('hot', 'covered', 'shut'); N.full.hidden = true; N.layer.hidden = true; clear(N.stage)
    document.documentElement.classList.remove('tv-lock')
    home()
  }
  return { open, close, refresh, again: () => { let v = ''; try { v = sessionStorage.getItem(HERE) || '' } catch (e) { /* 없음 */ } if (v) open({ again: v, quiet: true }) }, state: () => ({ on, held, layer, i, id: now() && now().id, ids: list.map((s) => s.id), left: N.root && N.root.classList.contains('running') ? left - (performance.now() - since) : left, waiting, sound, hot: !!N.root && N.root.classList.contains('hot') }), go: (id) => { const k = list.findIndex((s) => s.id === id); if (k >= 0) show(k) }, step, pause, resume }
}
