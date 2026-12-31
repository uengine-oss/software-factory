/* 저널 — 보드 옆에 늘 떠 있는 패널. 새 화면 · 볼만한 진행 · 물어본 것의 답이 위에서부터 쌓인다. 읽는 곳이라 답하기 · Accept 는 없고, 누르면 그 카드 · 답 · 승인 요청으로 간다.
   글은 새 장부가 아니라 이미 읽은 것에서 만든다: 시트 「변경」의 「소식」 칸(수집기 journal.cell — 사진 · 결과물 · 단계가 바뀐 때) · 계획 보고 · 승인 요청 · 질문의 답.
   갈래는 그 자료의 칸으로만 정한다(글의 낱말로 짐작하지 않음). 때를 모르는 것은 싣지 않는다.
   고객 비공개 저장소의 일과 비공개 물음은 싣지 않는다. 걸린 change 를 보드에서 찾을 수 없으면 알 수 없는 것이므로 역시 싣지 않는다. */
window.CB_JOURNAL = function (h) {
  'use strict'
  const { S, $, el, add, clear, svgIcon, str, cut, firstLine, parseTime, rel, fmtFull } = h
  const KEY = 'change-board-journal', DAY = 86400000
  const KEEP_DAYS = 14, KEEP = 200, PAGE = 40, SHOTS = 4
  const SEP = ' · '
  const wide = window.matchMedia('(min-width: 1100px)') // 이보다 좁으면 보드를 줄이지 않고 옆에서 나온다

  // 갈래 → [이름, 색, 그림]
  const KINDS = {
    shots: ['새로운 화면', 'blue', 'M4 5h16v14H4zM4 15l4-4 4 4 3-3 5 5M15.5 9h.01'],
    result: ['결과물', 'plan', 'M8 5v14l11-7z'],
    review: ['검수 대기', 'orange', 'M9 11l3 3 8-8M20 12v7H4V5h11'],
    doc: ['문서 승인 대기', 'plan', 'M7 3h7l5 5v13H7zM14 3v5h5M10 13h6M10 17h6'],
    done: ['반영됨', 'green', 'M5 12.5l4.5 4.5L19 7'],
    fail: ['병합 실패', 'crit', 'M12 8v5M12 16.5h.01M12 3l9.5 17h-19z'],
    drop: ['버림', 'gray', 'M6 6l12 12M18 6L6 18'],
    turn: ['방향 바꿈', 'plan', 'M4 12h11a4 4 0 0 0 0-8h-3M4 12l4-4M4 12l4 4'],
    blocked: ['막힘', 'crit', 'M12 3a9 9 0 1 0 0 18a9 9 0 0 0 0-18M6 6l12 12'],
    ask: ['승인 요청', 'orange', 'M9 9a3 3 0 1 1 4.5 2.6c-1 .6-1.5 1.2-1.5 2.4M12 17.5h.01M12 3a9 9 0 1 0 0 18a9 9 0 0 0 0-18'],
    picked: ['정한 것', 'green', 'M5 12.5l4.5 4.5L19 7'],
    answer: ['답 옴', 'blue', 'M4 5h16v11H10l-5 4v-4H4z'],
  }
  // 단계 이름(시트 「단계」와 같은 이름) → [갈래, 한 문장]
  const STAGE_SAY = {
    '검수 대기': ['review', '다 만들어 검수를 기다려요.'],
    '반영됨': ['done', '검수를 통과해 main에 반영했어요.'],
    '병합 실패': ['fail', '합치지 못해 작업자가 고치고 있으니 기다려 주세요.'],
    '버림': ['drop', '이 일은 하지 않기로 했어요.'],
    'proposal 검토': ['doc', '제안서를 다 써 승인을 기다려요.'], 'spec 검토': ['doc', '스펙을 다 써 승인을 기다려요.'], 'design 검토': ['doc', '설계 문서를 다 써 승인을 기다려요.'],
  }

  /* ── 「소식」 칸 → { hidden, items: [{ at, kind: shot · result · stage, … }] } ── */
  const RESULT = /^(영상|문서|폴더|파일|사진):([a-z]+):(\S+)$/, KIND_OF = { 영상: 'video', 문서: 'doc', 폴더: 'folder', 파일: 'file', 사진: 'image' }
  function item(at, kind, a, b) {
    const t = parseTime(at)
    if (!isFinite(t)) return null
    if (kind === '단계') return STAGE_SAY[a] ? { at: t, kind: 'stage', stage: a } : null
    if (kind === '사진') { const [id, group] = str(a).split(':'); return h.fileId(id) ? { at: t, kind: 'shot', id, group: group || id, name: b || '화면' } : null }
    const m = RESULT.exec(a)
    return kind === '결과물' && m ? { at: t, kind: 'result', what: KIND_OF[m[1]], src: m[2], id: m[3], name: b || m[1] } : null
  }
  // 칸이 비었거나 첫 줄의 key 가 다르면(옛 수집기로 되돌려 줄이 밀린 시트) 모르는 것 — null 이면 그 change 의 일은 싣지 않는다
  function parse(v, key) {
    if (v == null || v === '') return null
    if (typeof v === 'object') return { hidden: !!v.private, items: (Array.isArray(v.items) ? v.items : []).map((x) => item(x.at, x.kind, x.stage || str(x.ref) + (x.group ? ':' + x.group : ''), x.name)).filter(Boolean) }
    const lines = str(v).split('\n').map(str).filter(Boolean)
    const head = (lines.shift() || '').split(SEP)
    return head[0] !== key ? null : { hidden: head[1] === '비공개', items: lines.map((l) => { const p = l.split(SEP); return item(p[0], p[1], p[2], p.slice(3).join(SEP)) }).filter(Boolean) }
  }

  /* ── 읽은 것 → 글 ── */
  // 싣지 않는 것 — 비공개이거나 어느 일인지 확인할 수 없는 것. 걸린 일이 아예 없는 물음 · 답은 싣는다(답의 절반쯤이 그렇고, 비공개면 올릴 때 비공개로 올린다)
  function gate() {
    const byKey = new Map(S.changes.map((c) => [c.key, c])), closed = (k) => { const c = byKey.get(k); return !c || !c.news || c.news.hidden }
    const secret = new Set(S.asks.filter((a) => a.secret || h.askKeys(a).some(closed)).map((a) => a.id))
    const known = new Set(S.asks.map((a) => a.id))
    return { closed, ask: (id) => secret.has(id), qa: (q) => (!!q.change && closed(q.change)) || (!!q.ask && (secret.has(q.ask) || !known.has(q.ask))) }
  }
  // 글마다 바뀌지 않는 번호 id 와, 새 소식인지 가리는 표시 mark 를 둔다. 사진이 더 붙거나 물음에 답하면 id 는 그대로이고 mark 만 바뀌어 다시 새 소식이 된다.
  // id 의 규칙은 design.md 「글의 자료 꼴」 — 다른 기록이 이 번호를 가리키므로 바꾸지 않는다
  const hash = (t) => { let n = 5381; for (const x of t.replace(/\s+/g, ' ').trim()) n = (n * 33 ^ x.codePointAt(0)) >>> 0; return n.toString(36) }
  function posts() {
    const out = [], since = Date.now() - KEEP_DAYS * DAY, shut = gate()
    const push = (p) => { if (isFinite(p.at) && p.at >= since) out.push({ mark: p.id, ...p }) }
    for (const c of S.changes) {
      if (!c.news || c.news.hidden) continue
      const base = { key: c.key, title: c.title || c.name }
      const shots = c.news.items.filter((x) => x.kind === 'shot').sort((a, b) => b.at - a.at)
      const groups = new Map() // 묶음은 수집기가 정한다(journal._groups)
      for (const x of shots) groups.set(x.group, (groups.get(x.group) || []).concat([x]))
      for (const [first, g] of groups) {
        const id = 'p:' + c.key + ':' + first
        push({ ...base, id, mark: id + ':' + g[0].id, kind: 'shots', at: g[0].at, text: g.length > 1 ? '화면 사진 ' + g.length + '장을 새로 올렸어요.' : g[0].name.replace(/\.\w+$/, ''), pics: g })
      }
      for (const x of c.news.items) {
        if (x.kind === 'result') push({ ...base, id: 'r:' + c.key + ':' + x.src + ':' + x.id, kind: 'result', at: x.at, text: x.what === 'video' ? x.name : '', result: x })
        else if (x.kind === 'stage') push({ ...base, id: 's:' + c.key + ':' + x.stage + ':' + x.at, kind: STAGE_SAY[x.stage][0], at: x.at, text: STAGE_SAY[x.stage][1] })
      }
      const same = new Set() // 때는 시트에 분까지만 있다. 같은 분에 알린 것이 둘일 수 있어 글의 지문을 붙이고, 글까지 같으면 하나로 본다
      for (const x of (c.progress && c.progress.plan && c.progress.plan.history) || []) {
        if (x.kind !== 'change' && x.kind !== 'blocked') continue
        const id = 'n:' + c.key + ':' + x.kind + ':' + Math.floor(x.at / 60000) * 60000 + ':' + hash(x.text)
        if (same.has(id)) continue
        same.add(id)
        push({ ...base, id, kind: x.kind === 'change' ? 'turn' : 'blocked', at: x.at, text: x.text + (x.why ? ' — ' + x.why : '') })
      }
    }
    for (const a of S.asks) {
      if (shut.ask(a.id)) continue
      const keys = h.askKeys(a), wait = a.answer === h.ASK_WAIT
      if (a.answer === '취소' || (wait && !h.askOpen(a))) continue
      push({ id: 'a:' + a.id, mark: (wait ? 'a:' : 'd:') + a.id, ask: a.id, key: a.change || keys[0] || '', kind: wait ? 'ask' : 'picked', at: wait ? a.at : a.answeredAt, title: a.title, text: wait ? '답을 기다려요.' : h.answerSum(a), pics: h.mockPics(a) })
    }
    for (const q of S.qa) {
      if (!q.answer || (q.status !== '답함' && q.status !== '확인함') || shut.qa(q)) continue
      push({ id: 'q:' + q.id + ':' + q.answeredText, qa: q.id, key: q.change, kind: 'answer', at: q.answeredAt, title: firstLine(q.text) || q.interpret || q.id, text: firstLine(q.answer).replace(/^#+\s*|[*`]/g, '') })
    }
    return out.sort((a, b) => b.at - a.at || (a.id < b.id ? 1 : -1))
  }
  function filtered(all) {
    const vis = h.filterOn() ? new Set(h.visible().map((c) => c.key)) : null
    // 걸린 일이 없는 물음 · 답은 저장소 · 요청자 · 유형을 알 수 없다 — 찾기만 걸었을 때 글로 견준다
    const words = S.q.toLowerCase().split(/\s+/).filter(Boolean), only = words.length && !(S.repo || S.only || S.requester || S.type || S.level)
    // 거른 뒤에 자른다 — 자른 뒤에 거르면 걸러 본 저장소의 소식이 있어도 없다고 한다
    return (vis ? all.filter((p) => (vis.has(p.key) || (!p.key && only && words.every((w) => (p.title + '\n' + p.text).toLowerCase().includes(w))))) : all).slice(0, KEEP)
  }

  /* ── 기억: 접었는지 · 본 글 ── (AI CTO 에 끼운 화면은 접힌 채 시작하고, 접은 것을 남기지 않는다) */
  let mem = {}
  try { mem = JSON.parse(localStorage.getItem(KEY) || '{}') || {} } catch (e) { mem = {} }
  const seen = new Set(Array.isArray(mem.seen) ? mem.seen : [])
  let alive = new Set()
  let first = !Array.isArray(mem.seen)
  let fold = h.local ? true : !!mem.fold, slid = false // slid = 좁은 화면에서 옆으로 나와 있음
  // 지금 있는 글의 번호는 모두 남기고, 빠진 글의 번호는 최근 1000개까지(잠깐 못 읽은 것이 다시 새것이 되지 않게)
  const kept = () => { const l = [...seen]; return l.filter((x) => !alive.has(x)).slice(-1000).concat(l.filter((x) => alive.has(x))) }
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify({ fold: h.local ? !!mem.fold : fold, seen: kept() })) } catch (e) { /* 저장할 수 없으면 이 창에서만 */ } }

  /* ── 그리기 ── */
  let all = [], shown = [], fresh = new Set(), waiting = [], limit = PAGE, N = null, sigF = ''
  const on = () => S.changes.some((c) => c.news)
  const open = () => (wide.matches ? !fold : slid)
  const atTop = () => N.list.scrollTop < 4

  function build() {
    const count = () => el('span', { class: 'jr-n num', hidden: true })
    N = { list: null }
    N.rail = el('button', { type: 'button', class: 'jr-rail', id: 'journalOpen', 'aria-controls': 'journal', 'aria-expanded': 'false', onclick: () => { if (!N.drag) toggle(true) } }, [svgIcon('M4 5h16v14H4zM8 9h8M8 13h8M8 17h4'), el('span', { class: 'jr-rail-t', text: '저널' }), N.count = count()])
    N.more = el('button', { type: 'button', class: 'btn sm jr-more', hidden: true, onclick: () => { limit += PAGE; draw() } }, '지난 소식 더 보기')
    N.empty = el('div', { class: 'jr-empty', hidden: true })
    N.ol = el('ol', { class: 'jr-ol' })
    N.list = el('div', { class: 'jr-list', tabindex: '0', role: 'region', 'aria-label': '저널 글' }, [N.ol, N.empty, N.more])
    N.pill = el('button', { type: 'button', class: 'jr-new', hidden: true, onclick: () => { N.list.scrollTop = 0; apply(); N.list.focus({ preventScroll: true }) } })
    N.x = el('button', { type: 'button', class: 'btn icon jr-x', id: 'journalClose', 'aria-label': '저널 접기', title: '저널 접기', onclick: () => toggle(false) }, svgIcon('M14 6l-6 6 6 6M20 5v14'))
    N.scrim = el('div', { class: 'jr-scrim', onclick: () => toggle(false) })
    N.panel = el('aside', { class: 'jr', id: 'journal', 'aria-labelledby': 'journalTitle' }, [
      el('header', { class: 'jr-head' }, [el('h2', { id: 'journalTitle', text: '저널' }), N.live = el('span', { class: 'vh', role: 'status' }), N.tv = h.tv ? el('button', { type: 'button', class: 'btn sm jr-tv', id: 'journalTvOpen', title: '저널 소식을 화면 가득 하나씩 자동으로 넘겨 보기', onclick: () => h.tv() }, 'TV 모드') : null, N.x]),
      el('div', { class: 'jr-body' }, [N.pill, N.list])])
    document.body.append(N.scrim, N.panel, N.rail)
    N.list.addEventListener('scroll', () => { if (waiting.length && atTop()) apply() }, { passive: true })
    N.list.addEventListener('click', (e) => { const a = e.target.closest('[data-pic]'); if (a) a.focus({ preventScroll: true }) }, true)
    swipe()
    wide.addEventListener('change', () => { if (slid) slide(false); place(); if (open()) apply() })
    document.addEventListener('visibilitychange', () => { if (!document.hidden && S.readOk) refresh() })
    // 카드 · 그림이 위에 열려 있으면 그것부터 닫힌다
    window.addEventListener('keydown', (e) => { if (e.key === 'Escape' && slid && !h.busy() && !document.querySelector('dialog[open]')) { e.stopPropagation(); toggle(false) } }, true)
  }
  // 손잡이를 끌어 열고, 패널을 왼쪽으로 밀어 닫는다
  function swipe() {
    let x = 0, y = 0, id = null
    N.rail.addEventListener('pointerdown', (e) => { if (wide.matches) return; x = e.clientX; N.drag = false; id = e.pointerId; try { N.rail.setPointerCapture(id) } catch (x) { /* 없음 */ } })
    N.rail.addEventListener('pointermove', (e) => { if (e.pointerId === id && e.clientX - x > 24) { id = null; N.drag = true; toggle(true); setTimeout(() => { N.drag = false }, 300) } })
    N.rail.addEventListener('pointerup', () => { id = null })
    let tx = 0, moving = false
    N.panel.addEventListener('touchstart', (e) => { tx = 0; moving = false; x = e.touches[0].clientX; y = e.touches[0].clientY }, { passive: true })
    N.panel.addEventListener('touchmove', (e) => {
      if (!slid) return
      const dx = e.touches[0].clientX - x, dy = e.touches[0].clientY - y
      if (!moving && !(dx < -12 && Math.abs(dx) > Math.abs(dy) * 1.5)) return
      moving = true; tx = Math.min(0, dx); N.panel.style.transition = 'none'; N.panel.style.transform = 'translateX(' + tx + 'px)'
    }, { passive: true })
    const end = () => { N.panel.style.transition = ''; N.panel.style.transform = ''; if (moving && tx < -70) toggle(false); moving = false }
    N.panel.addEventListener('touchend', end); N.panel.addEventListener('touchcancel', end)
  }
  function place() {
    const show = on(), b = document.body.classList
    b.toggle('jr-on', show); b.toggle('jr-dock', show && wide.matches); b.toggle('jr-open', show && open())
    if (!N) return
    N.panel.hidden = !show; N.rail.hidden = !show || (wide.matches && open()); N.scrim.hidden = !slid
    N.panel.inert = !open()
    if (slid) { N.panel.setAttribute('role', 'dialog'); N.panel.setAttribute('aria-modal', 'true') } else { N.panel.removeAttribute('role'); N.panel.removeAttribute('aria-modal') }
    document.querySelector('.app').inert = slid
    document.documentElement.classList.toggle('jr-lock', slid)
    N.rail.setAttribute('aria-expanded', String(open()))
  }
  function slide(v, fromBack) {
    if (slid === v) return
    slid = v
    if (v) h.pushLayer('journal', () => { slide(false, true); place(); badge(); N.rail.focus({ preventScroll: true }) })
    else if (!fromBack) h.popLayer('journal')
  }
  function toggle(v) {
    if (wide.matches) { fold = !v; save() } else slide(v)
    place()
    if (v) { N.list.scrollTop = 0; apply(); N.x.focus({ preventScroll: true }) } else { badge(); N.rail.focus({ preventScroll: true }) }
  }
  // 접어 두었을 때의 수 — 거르기에 맞는 것 가운데 아직 못 본 것
  function badge() {
    const n = all.filter((p) => !seen.has(p.mark)).length, t = n > 99 ? '99+' : String(n)
    N.count.hidden = !n; N.count.textContent = t
    N.rail.setAttribute('aria-label', '저널 열기' + (n ? ', 안 읽은 소식 ' + n + '개' : ''))
    N.rail.title = n ? '저널 — 안 읽은 소식 ' + n + '개' : '저널'
    N.pill.hidden = !waiting.length || !open()
    N.pill.textContent = '새 소식 ' + waiting.length + '개 보기'
  }
  // 새 글을 목록에 올린다 — 맨 위를 보고 있거나 「새 소식」을 눌렀을 때만
  function apply() {
    const add = all.filter((p) => !seen.has(p.mark))
    if (add.length) { fresh = new Set(add.map((p) => p.id)); add.forEach((p) => seen.add(p.mark)); save(); if (N.live && !first) N.live.textContent = '새 소식 ' + add.length + '개' }
    shown = all; waiting = []
    draw(); badge()
  }
  function refresh() {
    if (!on()) { if (slid) slide(false); shown = []; place(); return }
    if (!N) build()
    const every = posts()
    alive = new Set(every.map((p) => p.mark))
    all = filtered(every)
    if (first) { every.forEach((p) => seen.add(p.mark)); first = false; save() } // 처음 여는 브라우저 — 지난 것을 모두 새 글로 세지 않는다
    place()
    const f = JSON.stringify([S.repo, S.q, S.only, S.requester, S.type, S.level]), moved = f !== sigF
    sigF = f
    if (moved) { limit = PAGE; N.list.scrollTop = 0 }
    if (!open() || document.hidden) { waiting = []; badge(); if (!open()) return; draw(); return }
    if (moved || !shown.length || atTop()) { apply(); return }
    // 읽는 중 — 목록은 그대로 두고 몇 개가 왔는지만. 비공개로 바뀐 것만 곧바로 뺀다
    const old = new Set(shown.map((p) => p.mark)), shut = gate(), qa = new Map(S.qa.map((q) => [q.id, q]))
    waiting = all.filter((p) => !old.has(p.mark))
    const gone = shown.filter((p) => p.ask ? shut.ask(p.ask) : p.qa ? qa.has(p.qa) && shut.qa(qa.get(p.qa)) : shut.closed(p.key))
    if (gone.length) { shown = shown.filter((p) => !gone.includes(p)); draw() }
    badge()
  }
  function draw() {
    const list = shown.slice(0, limit), old = new Map([...N.ol.children].map((n) => [n._id, n]))
    const nodes = list.map((p) => {
      const sig = JSON.stringify([p, fresh.has(p.id), !!h.foot && h.footOn()]), o = old.get(p.id)
      if (o && o._sig === sig) return o
      const n = card(p); n._id = p.id; n._sig = sig
      return n
    })
    const keep = new Set(nodes);
    [...N.ol.children].forEach((n) => { if (!keep.has(n)) n.remove() })
    nodes.forEach((n, i) => { if (N.ol.children[i] !== n) N.ol.insertBefore(n, N.ol.children[i] || null) })
    N.more.hidden = shown.length <= limit
    N.empty.hidden = !!shown.length
    if (!shown.length) N.empty.textContent = h.filterOn() ? '선택한 필터에 맞는 소식이 없어요. 필터를 풀어 보세요.' : '최근 14일 동안 소식이 없어요. 새 소식이 올라오면 여기서 확인하세요.'
  }
  // 글 아래에 단추 줄을 더하는 자리는 li 의 맨 끝이다. 제목(.jr-go)이 글 전체를 덮어 누르게 하므로, 그 위에서 눌릴 것은 .jr-pic 처럼 position: relative · z-index: 1 을 준다
  function card(p) {
    const k = KINDS[p.kind], where = p.ask ? '승인 요청 보기' : p.qa ? '답 보기' : '눌러서 자세히 보기'
    return el('li', { class: 'jr-post jr-' + k[1] + (fresh.has(p.id) ? ' is-new' : ''), 'data-journal': p.id, 'data-kind': p.kind }, [
      el('div', { class: 'jr-top' }, [svgIcon(k[2], 'jr-i'), el('b', { text: k[0] }), el('span', { class: 'jr-when', title: fmtFull(p.at), 'data-t': p.at }, rel(p.at)), fresh.has(p.id) ? el('span', { class: 'jr-dot', title: '새 소식' }, el('span', { class: 'vh', text: '새 소식' })) : null]),
      el('button', { type: 'button', class: 'jr-go', title: where, onclick: (e) => go(p, e.currentTarget) }, p.title),
      p.text ? el('p', { class: 'jr-text', text: cut(p.text, 160) }) : null,
      p.result ? resultLink(p) : null,
      p.pics && p.pics.length ? pics(p) : null,
      h.foot ? h.foot(p) : null, // 반응 · 의견(talk.js)
    ])
  }
  // 못 받은 그림은 자리를 줄이고 까닭 대신 짧게 — 누르면 크게 보기가 다시 받아 본다
  const lost = (cls) => (e) => { const n = e.currentTarget; n.parentNode.classList.add('is-lost'); if (cls) n.closest(cls).classList.toggle('all-lost', !n.closest(cls).querySelector('a:not(.is-lost)')) }
  function pics(p) {
    const list = p.pics, n = Math.min(list.length, SHOTS), left = list.length - SHOTS
    // 넘겨 보기는 글의 사진 모두 — 화면에는 네 장까지만 보인다
    return el('div', { class: 'jr-pics jr-p' + n, 'data-pics': 'journal:' + p.id }, list.map((x, i) => el('a', { class: 'jr-pic', hidden: i >= SHOTS, href: h.pgView(x.id), target: '_blank', rel: 'noopener noreferrer', title: x.name, 'aria-label': x.name + ' 크게 보기',
      'data-pic': x.id, 'data-pic-name': x.name, 'aria-haspopup': 'dialog' }, [
      el('img', { src: h.picSrc(x.id, 640), alt: '', loading: 'lazy', decoding: 'async', referrerpolicy: 'no-referrer', draggable: 'false', onerror: lost('.jr-pics') }),
      i === SHOTS - 1 && left > 0 ? el('span', { class: 'jr-plus num', text: '+' + left }) : null])))
  }
  // 결과물을 여는 길은 카드와 같다(resOpener) — 영상은 그림으로, 문서 · 폴더는 이름만
  function resultLink(p) {
    const c = h.findChange(p.key), x = { kind: p.result.what, src: p.result.src, id: p.result.id, name: p.result.name }
    const tip = x.name + (x.src === 'report' ? ' 보기' : ' 새 탭에서 열기')
    if (x.kind !== 'video') return h.resOpener(c, x, { class: 'jr-doc', title: tip, 'aria-label': tip }, [svgIcon('M7 3h7l5 5v13H7zM14 3v5h5'), el('span', { text: x.name })])
    return h.resOpener(c, x, { class: 'jr-video', title: tip, 'aria-label': tip }, [
      el('img', { src: x.src === 'yt' ? h.ytThumb(x.id) : h.picSrc(x.id, 640), alt: '', loading: 'lazy', decoding: 'async', referrerpolicy: 'no-referrer', draggable: 'false', onerror: lost() }),
      el('span', { class: 'jr-play', 'aria-hidden': 'true' }, svgIcon('M8 5v14l11-7z'))])
  }
  // 카드는 저널 위에 열려 닫으면 읽던 자리로 돌아온다. 답 · 승인 요청은 다른 칸이라 좁은 화면에서는 저널을 치운다
  function go(p, from) {
    if (!p.ask && !p.qa) { h.openDetail(p.key, from); return }
    if (slid) { slide(false); place(); badge() }
    if (p.ask) h.showAsk(p.ask); else h.showQa(p.qa)
  }
  return { parse, refresh, redraw: () => { if (N && N.ol) draw() }, on, posts, kinds: KINDS, state: () => ({ open: open(), ids: shown.map((p) => p.id), waiting: waiting.length, unseen: all.filter((p) => !seen.has(p.mark)).length }) }
}
