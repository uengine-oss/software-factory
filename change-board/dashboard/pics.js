// change 보드 — 그림 크게 보기(image-carousel). 화면 어디에 있는 그림이든 이 보기 하나로 연다.
// 부르는 쪽은 표시만 한다: 그림 링크(<a> · 이 기기의 파일은 <button>)에 data-pic="<드라이브 파일 ID>"(또는 data-pic-url="<그림 주소>")와 data-pic-name, 함께 넘겨 볼 묶음에 data-pics="<이름>".
// 이 파일이 없는 곳(음성 앞단의 옛 판)에서는 같은 링크가 예전처럼 새 탭으로 열린다. Cmd · Ctrl · Shift 를 누르고 누르면 그대로 새 탭.
//
// 빠르기: 드라이브는 작은 그림이든 큰 그림이든 한 장에 1초쯤 걸리고(잰 값은 design.md) 답을 캐시하지 말라고 한다. 그래서
//  ① 이미 화면에 있는 작은 그림을 누른 즉시 크게 보이고 ② 큰 그림은 줄이 보일 때 · 손이 갈 때 미리 받고 ③ 받은 그림은 요소째로 들고 있어 다시 받지 않는다.
//
// 드라이브가 그림을 주지 않으면(이 브라우저의 구글 로그인이 실려 가지 않음) 대시보드 로그인으로 받은 작은 미리보기로 바꾼다. 화면의 어느 <img> 든
// 주소가 드라이브의 작은 그림이면 된다 — 부르는 쪽이 할 일은 없고, 그것도 없을 때만 그 <img> 의 onerror 가 불린다.
//
// (aicto-sees-open-picture) AI CTO 안에서는 무엇을 띄우고 · 넘기고 · 닫았는지 h.shown 으로 알리고, 받은 답(AI CTO 가 이 그림을 보는지)을 머리 아래 한 줄(see)로 보인다.
// 앞단은 화면에 표시된 그림이 없어도 목록으로 열고(openList) 넘길(go) 수 있다.
window.CB_PICS = function (h) {
  'use strict'
  const { el, clear, svgIcon } = h
  const FULL = 2000, KEEP = 30, MANY = 6 // 큰 그림의 폭 · 들고 있을 장수 · 미리 받기를 한꺼번에 몇 장까지
  const PIC = '[data-pic], [data-pic-url]'

  /* ── 드라이브에서 못 받은 그림: 파일 ID → 미리보기 주소 · 까닭 ── */
  const saved = new Map(), asking = new Map(), whys = new Map(), missed = new Map(), AGAIN = 120000 // 미리보기도 없던 그림은 2분 동안 다시 묻지 않는다
  const driveId = (src) => (/^https:\/\/drive\.google\.com\/thumbnail\?id=([\w-]+)/.exec(src || '') || [])[1] || ''
  function rescue(id) { // → 미리보기 주소 | ''
    if (saved.has(id) || Date.now() - missed.get(id) < AGAIN) return Promise.resolve(saved.get(id) || '')
    if (!asking.has(id)) asking.set(id, h.pic(id).then((r) => { if (r.blob) { saved.set(id, URL.createObjectURL(r.blob)); whys.delete(id) } else { whys.set(id, r.why); if (r.why !== 'login') missed.set(id, Date.now()) } return saved.get(id) || '' }).finally(() => asking.delete(id)))
    return asking.get(id)
  }
  if (h.pic) document.addEventListener('error', (e) => {
    const img = e.target, id = img && img.tagName === 'IMG' && driveId(img.src)
    if (!id || img.dataset.asked === id || !navigator.onLine) return
    e.stopImmediatePropagation() // 바꿔 볼 동안 「못 불러왔어요」로 바뀌지 않게
    img.dataset.asked = id
    rescue(id).then((u) => { if (driveId(img.src) !== id) return; if (u) img.src = u; else img.dispatchEvent(new Event('error')) })
  }, true)

  /* ── 받아 둔 큰 그림: 주소 → { img, state: wait|ok|bad, subs } ── */
  const held = new Map()
  let queue = [], busy = 0
  function get(url) {
    let x = held.get(url)
    if (x && x.state !== 'bad') { held.delete(url); held.set(url, x); return x } // 최근에 본 것을 뒤로
    x = { url, img: null, state: 'idle', subs: new Set() }
    held.set(url, x)
    if (held.size > KEEP) for (const [k, v] of held) { if (held.size <= KEEP) break; if (v.state === 'ok' && !v.img.isConnected && !(at && at.items.some((i) => i.big === k))) { held.delete(k); if (v.blob) URL.revokeObjectURL(v.blob) } }
    return x
  }
  function load(url) {
    const x = get(url)
    if (x.state !== 'idle') return x
    x.state = 'wait'; busy++
    const img = x.img = new Image()
    const done = (state) => { if (x.state !== 'wait') return; x.state = state; busy--; x.subs.forEach((f) => f(x)); x.subs.clear(); pump() }
    img.referrerPolicy = 'no-referrer'; img.alt = ''; img.draggable = false; img.className = 'pv-img'
    img.onload = () => (img.decode ? img.decode().catch(() => {}) : Promise.resolve()).then(() => done('ok')) // 다 푼 뒤에 바꿔 깜빡이지 않게
    img.onerror = () => {
      const id = !x.blob && h.pic && navigator.onLine && driveId(url)
      if (!id || (h.local && !at)) { done('bad'); return } // AI CTO 는 창을 연 뒤에만 원본을 찾는다 — 화면에 보이기만 한 그림마다 받아 오지 않게
      h.pic(id, true).then((r) => { if (r.blob) img.src = x.blob = URL.createObjectURL(r.blob); else { whys.set(id, r.why); done('bad') } }) // 이미 허락한 드라이브 권한이 있으면 원본
    }
    img.src = url
    return x
  }
  // 드라이브가 그림을 주지 않는 브라우저에서는 미리 받지 않는다(모두 실패할 요청)
  function pump() { while (busy < MANY && queue.length) load(queue.shift()) }
  const warm = (urls) => { if (saved.size) return; queue = urls.filter((u) => { const x = held.get(u); return !x || x.state === 'idle' }).concat(queue.filter((u) => !urls.includes(u))).slice(0, KEEP); pump() }

  /* ── 화면의 표시 → 보기의 항목 ── */
  function itemOf(a) {
    const id = a.getAttribute('data-pic'), url = a.getAttribute('data-pic-url'), im = a.querySelector('img')
    return { a, key: id || url, name: a.getAttribute('data-pic-name') || (im && im.alt) || '그림', big: id ? h.picSrc(id, FULL) : url,
      small: im && im.complete && im.naturalWidth ? im.currentSrc || im.src : '', view: id ? 'https://drive.google.com/file/d/' + encodeURIComponent(id) + '/view' : /^https?:/.test(url) ? url : '', drive: !!id, folder: a.getAttribute('data-pic-folder') || '' }
  }
  const boxOf = (a) => a.closest('[data-pics]') || a.closest('.md')
  function groupOf(a) {
    const box = boxOf(a), seen = new Set()
    return (box ? [...box.querySelectorAll(PIC)] : [a]).map(itemOf).filter((i) => !seen.has(i.key) && seen.add(i.key))
  }
  const near = (items, k) => items.map((_, i) => i).sort((a, b) => Math.abs(a - k) - Math.abs(b - k) || b - a).map((i) => items[i].big) // 지금 것 · 다음 · 이전 · …

  /* ── 창 ── */
  let dlg = null, at = null // at = { items, i, opener, box }
  const N = {}
  function ensure() {
    if (dlg) return
    const nav = (d, label, path) => el('button', { type: 'button', class: 'pv-nav pv-' + d, 'data-pv': d, 'aria-label': label, title: label, onclick: () => step(d === 'next' ? 1 : -1) }, [svgIcon(path)])
    N.see = el('p', { class: 'pv-see', role: 'status', hidden: true })
    N.count = el('b', { class: 'pv-count num' }); N.name = el('span', { class: 'pv-name' })
    N.live = el('p', { class: 'pv-live', role: 'status' })
    N.src = el('a', { class: 'pv-btn', target: '_blank', rel: 'noopener noreferrer', 'data-pv': 'source' })
    N.folder = el('a', { class: 'pv-btn', target: '_blank', rel: 'noopener noreferrer', 'data-pv': 'folder', text: '첨부 폴더 열기' })
    N.close = el('button', { type: 'button', class: 'pv-btn pv-x', 'data-pv': 'close', 'aria-label': '크게 보기 닫기', title: '닫기 (Esc)', onclick: () => close() }, [svgIcon('M6 6l12 12M18 6L6 18')])
    N.prev = nav('prev', '이전 그림', 'M15 5l-7 7 7 7'); N.next = nav('next', '다음 그림', 'M9 5l7 7-7 7')
    N.pic = el('div', { class: 'pv-pic' }); N.note = el('p', { class: 'pv-note' })
    N.stage = el('div', { class: 'pv-stage' }, [N.pic, N.prev, N.next, N.note])
    N.strip = el('div', { class: 'pv-strip', role: 'group', 'aria-label': '그림 고르기' })
    dlg = el('dialog', { id: 'picView', class: 'pv', 'aria-label': '그림 크게 보기' }, [
      el('div', { class: 'pv-head' }, [el('p', { class: 'pv-title' }, [N.count, N.name]), el('div', { class: 'pv-acts' }, [N.folder, N.src]), N.close, N.see]), N.stage, N.strip, N.live])
    dlg.addEventListener('cancel', (e) => { e.preventDefault(); close() })
    dlg.addEventListener('close', () => { if (!dlg.open) closed(false) }) // 브라우저가 스스로 닫은 때 — 이 알림은 늦게 오므로, 그새 다시 연 보기는 건드리지 않는다
    dlg.addEventListener('wheel', (e) => { if (!e.ctrlKey && !N.strip.contains(e.target)) e.preventDefault() }, { passive: false }) // 뒤 화면이 굴러가지 않게
    swipe(N.stage)
    document.body.appendChild(dlg)
  }
  // 글쇠는 창 밖에서 먼저 받는다 — 그림을 눌러 초점이 풀려도 넘어가고, Esc 가 아래의 자세히까지 닫지 않게
  function keys(e) {
    const go = { ArrowRight: () => step(1), ArrowLeft: () => step(-1), Home: () => show(0), End: () => show(at.items.length - 1), Escape: () => close() }[e.key]
    if (go && !e.metaKey && !e.ctrlKey && !e.altKey) { e.preventDefault(); e.stopPropagation(); go(); return }
    if (e.key === 'Tab') { // 초점은 보기 안에서만 돈다
      const f = [...dlg.querySelectorAll('a[href], button')].filter((n) => n.getClientRects().length), i = f.indexOf(document.activeElement)
      if (i < 0 || (e.shiftKey ? i === 0 : i === f.length - 1)) { e.preventDefault(); f[e.shiftKey ? f.length - 1 : 0].focus() }
    }
    e.stopPropagation()
  }
  function open(a) {
    const items = groupOf(a), key = itemOf(a).key, box = a.closest('[data-pics]')
    begin(items, Math.max(0, items.findIndex((i) => i.key === key)), a, key, box ? box.getAttribute('data-pics') : null)
  }
  // 말로 띄운 그림 — 화면에 그 그림 줄이 없어도 연다. rows = [{ id, name }] (드라이브 파일)
  function openList(rows, i, req) {
    const items = rows.map((r) => ({ key: r.id, name: r.name || '그림', big: h.picSrc(r.id, FULL), small: saved.get(r.id) || '', view: 'https://drive.google.com/file/d/' + encodeURIComponent(r.id) + '/view', drive: true, folder: '' }))
    if (items[i]) begin(items, i, document.activeElement || document.body, items[i].key, null, req)
  }
  function begin(items, first, a, key, box, req) {
    ensure()
    at = { items, i: 0, opener: a, key, box }
    const one = items.length < 2
    dlg.classList.toggle('is-one', one)
    clear(N.strip)
    items.forEach((it, i) => {
      it.tab = el('button', { type: 'button', class: 'pv-t', 'data-pv-i': i, title: it.name, 'aria-label': (i + 1) + '번째 그림 — ' + it.name, onclick: () => show(i) }, [el('span', { text: String(i + 1) })])
      if (it.small) face(it, it.small)
      N.strip.appendChild(it.tab)
    })
    if (!dlg.open) { h.pushLayer('pics', () => close(true)); dlg.showModal(); document.addEventListener('keydown', keys, true) }
    show(first, req)
    ;(one ? N.close : N.next).focus({ preventScroll: true })
  }
  function close(fromBack) { if (dlg && dlg.open) { dlg.close(); closed(fromBack === true) } }
  function closed(back) {
    if (!at) return
    const { opener, key, box } = at
    at = null
    if (h.shown) h.shown(null)
    document.removeEventListener('keydown', keys, true)
    clear(N.pic); clear(N.strip)
    if (!back) h.popLayer('pics')
    // 보는 동안 뒤 화면이 1분 읽기로 다시 그려졌으면 같은 묶음의 같은 그림으로
    const again = opener.isConnected && opener !== document.body ? opener : [...document.querySelectorAll(PIC)].find((n) => n.getClientRects().length && itemOf(n).key === key && (box === null || (n.closest('[data-pics]') || { getAttribute() {} }).getAttribute('data-pics') === box))
    if (again) again.focus({ preventScroll: true })
  }
  const step = (d) => { const n = at.items.length; if (n > 1) show((at.i + d + n) % n) } // 끝에서 다음은 처음으로 — 위 칸(탭)을 ← → 로 옮길 때와 같게
  function face(it, src) { if (!it.tab.querySelector('img')) it.tab.appendChild(el('img', { src, alt: '', draggable: 'false', referrerpolicy: 'no-referrer' })) }

  function show(i, req) {
    const { items } = at, it = items[i]
    at.i = i
    see(null)
    N.count.textContent = items.length > 1 ? (i + 1) + ' / ' + items.length : ''
    N.name.textContent = N.name.title = it.name
    N.live.textContent = (items.length > 1 ? items.length + '장 중 ' + (i + 1) + '번째, ' : '') + it.name
    N.src.hidden = !it.view // 이 기기의 파일(blob:)은 새 탭으로 열지 않는다 — 스크립트가 든 SVG 가 이 화면의 권한으로 돌 수 있다
    const me = it.drive && h.me && h.me()
    if (it.view) N.src.href = it.view + (me && me.email ? '?authuser=' + encodeURIComponent(me.email) : '') // 여러 계정으로 로그인한 브라우저에서도 대시보드의 계정으로
    N.src.textContent = it.drive ? '드라이브에서 원본 열기' : '새 탭에서 열기'
    N.folder.hidden = !it.folder
    if (it.folder) N.folder.href = it.folder
    items.forEach((x, k) => { if (k === i) x.tab.setAttribute('aria-current', 'true'); else x.tab.removeAttribute('aria-current') })
    const t = it.tab, s = N.strip
    s.scrollLeft = t.offsetLeft - (s.clientWidth - t.offsetWidth) / 2
    draw(it, load(it.big))
    if (h.shown) h.shown({ id: it.drive ? it.key : '', name: it.name, i, n: items.length, req: req || '' })
    warm(near(items, i))
    items.forEach((x) => { const g = held.get(x.big); if (!x.tab.querySelector('img')) { if (g && g.state === 'ok') face(x, g.blob || x.big); else if (g) g.subs.add((y) => { if (y.state === 'ok') face(x, y.blob || x.big) }) } })
  }
  // AI CTO 가 이 그림을 보는지 — 앞단이 알려 준 말만 그대로 보인다(st = { state, text })
  function see(st) {
    if (!N.see) return
    N.see.hidden = !(st && st.text)
    N.see.textContent = (st && st.text) || ''
    N.see.setAttribute('data-see', (st && st.state) || 'none')
  }
  function draw(it, x) {
    const put = (state, img) => {
      N.pic.style.transform = ''
      dlg.setAttribute('data-state', state)
      if (N.pic.firstChild !== img) { clear(N.pic); if (img) N.pic.appendChild(img) }
      if (img) { img.alt = it.name; fit(img) }
    }
    clear(N.note)
    if (x.state === 'ok') { put('full', x.img); return }
    const mine = () => at && at.items[at.i] === it
    if (it.small) {
      const s = el('img', { class: 'pv-img', src: it.small, alt: it.name, draggable: 'false', referrerpolicy: 'no-referrer' })
      if (!s.complete) s.addEventListener('load', () => fit(s), { once: true })
      put('small', s)
    } else { put('wait', null); N.note.textContent = '그림을 불러오는 중…' }
    x.subs.add((y) => {
      if (!mine()) return
      if (y.state === 'ok') { clear(N.note); put('full', y.img); return }
      const fail = () => { if (mine()) { dlg.setAttribute('data-state', 'bad'); clear(N.note); N.note.append(...bad(it)) } }
      if (it.small || !it.drive || !h.pic || !navigator.onLine) { fail(); return }
      rescue(it.key).then((u) => {
        if (u && mine()) { it.small = u; face(it, u); put('small', el('img', { class: 'pv-img', src: u, alt: it.name, draggable: 'false', onload: (e) => fit(e.currentTarget) })) }
        fail()
      })
    })
  }
  // 까닭마다 처음 한 번만 할 일까지 알리고, 그 뒤에는 짧게(구글 로그인이 없는 AI CTO 는 늘 그대로)
  const told = new Set()
  const WHY = {
    offline: ['인터넷 연결이 끊겨 그림을 불러오지 못했어요. 연결을 확인하고 다시 불러와 보세요.', '인터넷 연결이 끊겼어요.'],
    login: ['로그인이 풀려 그림을 불러오지 못했어요. 대시보드에 다시 로그인해 주세요.', '로그인이 풀렸어요.'],
    denied: ['이 그림을 볼 권한이 없거나 파일이 지워졌어요. 그림을 올린 사람에게 확인해 주세요.', '볼 권한이 없거나 지워진 그림이에요.'],
    preview: ['드라이브에서 선명한 그림을 불러오지 못해 작은 그림을 늘려 보여 드려요. 흐리면 드라이브에서 원본을 열어 보세요.', '작은 그림을 늘려 보여 드려요.'],
    none: ['그림을 못 불러왔어요. 회사 구글 계정으로 원본을 열어 보세요. 열리면 이 브라우저에서만 안 보이고, 안 열리면 권한이 없거나 지워진 그림이에요.', '그림을 불러오지 못했어요.'],
  }
  function reason(it) {
    if (!navigator.onLine) return 'offline'
    const w = whys.get(it.key)
    return w === 'login' || w === 'denied' ? w : it.small && it.small === saved.get(it.key) ? 'preview' : 'none'
  }
  function bad(it) {
    const soft = it.small ? '작은 그림을 늘려 보여 드려 흐릴 수 있어요. ' : ''
    let why = '그림을 불러오지 못했어요.' + (it.view ? ' 새 탭에서 열어 보세요.' : '')
    if (h.local && it.drive && navigator.onLine) why = soft + 'AI CTO에 회사 구글 계정으로 로그인되어 있지 않아 그림을 불러오지 못했을 수 있어요. 드라이브에서 원본을 열어 보세요.'
    else if (it.drive || !navigator.onLine) {
      const r = reason(it), again = told.has(r)
      told.add(r)
      why = (again || r === 'preview' ? '' : soft) + WHY[r][again ? 1 : 0]
    }
    return [el('span', { text: why }),
      el('button', { type: 'button', class: 'pv-btn', 'data-pv': 'again', onclick: () => { missed.delete(it.key); show(at.i); (at.items.length > 1 ? N.next : N.close).focus() } }, '다시 불러오기')]
  }
  // 아주 작은 그림은 두 배까지만 키운다. 드라이브의 작은 그림이 청한 폭을 다 채웠으면 원본은 더 크므로 화면에 꽉 맞춘다
  function fit(img) {
    const w = img.naturalWidth, asked = +((/[?&]sz=w(\d+)/.exec(img.src) || [])[1] || 0)
    const cap = w && !(asked && w >= asked)
    img.style.maxWidth = cap ? w * 2 + 'px' : ''; img.style.maxHeight = cap ? img.naturalHeight * 2 + 'px' : ''
  }

  /* ── 밀기(손가락 · 펜) — 두 손가락으로 키운 동안에는 넘기지 않는다 ── */
  function swipe(box) {
    let id = null, x0 = 0, y0 = 0, t0 = 0, dx = 0
    const zoomed = () => !!(window.visualViewport && window.visualViewport.scale > 1.05)
    const stop = () => { id = null; dx = 0; N.pic.style.transform = '' }
    box.addEventListener('pointerdown', (e) => {
      if (e.pointerType === 'mouse' || N.note.contains(e.target)) return
      if (id !== null || zoomed() || at.items.length < 2) { stop(); return }
      id = e.pointerId; x0 = e.clientX; y0 = e.clientY; t0 = e.timeStamp; dx = 0
    })
    box.addEventListener('pointermove', (e) => {
      if (e.pointerId !== id) return
      dx = Math.abs(e.clientX - x0) > Math.abs(e.clientY - y0) ? e.clientX - x0 : 0
      N.pic.style.transform = dx ? 'translateX(' + dx + 'px)' : ''
    })
    window.addEventListener('pointerup', (e) => {
      if (e.pointerId !== id) return
      const d = dx, fast = Math.abs(d) / Math.max(1, e.timeStamp - t0) > 0.4
      stop()
      if (at && (Math.abs(d) > 60 || (fast && Math.abs(d) > 24))) step(d < 0 ? 1 : -1)
    })
    window.addEventListener('pointercancel', (e) => { if (e.pointerId === id) stop() })
  }

  /* ── 화면 전체에서 한 번만 듣는다 ── */
  const picOf = (e) => (e.target && e.target.closest ? e.target.closest(PIC) : null)
  document.addEventListener('click', (e) => {
    const a = picOf(e)
    if (!a || e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
    e.preventDefault()
    open(a)
  })
  const saving = () => !!(navigator.connection && navigator.connection.saveData)
  const ready = (a) => { if (a && !saving()) { const g = groupOf(a); warm(near(g, Math.max(0, g.findIndex((i) => i.key === itemOf(a).key)))) } }
  for (const ev of ['pointerover', 'pointerdown', 'focusin']) document.addEventListener(ev, (e) => { if (!at) ready(picOf(e)) }, { passive: true })
  // 그림 줄(data-warm)이 화면에 나와 작은 그림이 다 오면 큰 그림을 이어 받는다 — 누를 때는 이미 와 있게
  document.addEventListener('load', (e) => { const a = e.target.tagName === 'IMG' && e.target.closest('[data-warm]') && picOf(e); if (a && !saving()) { const u = itemOf(a).big; warm(queue.concat(u)) } }, true)
  return { open, openList, see, close: () => close(), go: (i, req) => { if (at && at.items[i]) show(i, req) }, kept: (id) => saved.get(id) || '', state: () => (at ? { i: at.i, n: at.items.length, key: at.items[at.i].key, show: dlg.getAttribute('data-state') } : null) }
}
