/* (v1.38 change-data-impact-light) 영향 수준 — app.js 가 도우미를 넘겨 부른다(window.CB_IMPACT(h)).
   1. 신호: 카드 맨 윗줄 왼쪽 · 목록 · 자세히 — 색 + 모양 + 이름, 제목 아래에 까닭 한 줄(시트 「영향 수준」 칸). 거르기 · 정렬.
      수준은 그 change 를 만든 에이전트가 적은 것이다. 적은 것이 없으면 「판정 없음」(어느 수준의 색도 아니다).
   2. 자세히의 요약 상자: 다섯 칸 신호등 · 까닭 · 예상 → 실제 · 사람이 고친 것 · 코드와 다른 것 · 보고서 요청.
   3. 보고서: 사람이 「상세 영향도 보고서 만들기」를 눌렀을 때만 만든다. 문서 `impact-level` 을 열 때 읽어 dialog 하나에 그린다.
   칸이 비었거나(옛 시트) 없으면 아무것도 보이지 않는다. 여기서는 막지 않는다 — 보이기만 한다. */
window.CB_IMPACT = function (h) {
  'use strict'
  const { S, $, el, clear, svgIcon } = h
  const str = (v) => String(v == null ? '' : v).trim()
  const list = (v) => (Array.isArray(v) ? v : [])
  const texts = (v) => list(v).map(str).filter(Boolean)
  const num = (v) => (typeof v === 'number' && isFinite(v) ? v : null)
  const n0 = (n) => n.toLocaleString('ko-KR', { maximumFractionDigits: 1 })
  const DOC = 'impact-level', SORT = ['impact', '영향 큰 순'], NONE = 'none'
  // 큰 것부터. pic = 24 칸 그림(색을 못 가려도 모양으로 안다)
  const LEVELS = [
    { id: 'data', name: '자료 바꿈', desc: '이미 쌓인 자료의 꼴이 바뀌어 옮기는 일이 필요함', pic: 'M12 3.5 22 20.5H2zM12 10v4.5M12 17.4v.1' },
    { id: 'api', name: 'API 바꿈', desc: '부르는 쪽도 함께 고쳐야 할 수 있음', pic: 'M3 8h15M14 4l4 4-4 4M21 16H6M10 12l-4 4 4 4' },
    { id: 'add', name: '더하기', desc: '칸 · 주소를 더하기만 해 있던 것은 그대로임', pic: 'M12 4v16M4 12h16' },
    { id: 'code', name: '코드 안', desc: '저장하는 꼴과 약속은 그대로이고 서버 코드만 바뀜', pic: 'M8 6l-6 6 6 6M16 6l6 6-6 6' },
    { id: 'ui', name: '화면', desc: '보이는 것만 바뀜', pic: 'M3 4h18v13H3zM8 21h8M12 17v4' },
  ]
  const WAIT = { id: NONE, name: '판정 없음', desc: '아직 영향 수준을 적지 않음', pic: 'M8.5 8.5a3.5 3.5 0 1 1 5 3.2c-1 .6-1.5 1.2-1.5 2.6M12 18.4v.1' }
  const BY = Object.fromEntries(LEVELS.map((x) => [x.id, x]))
  const at = (id) => BY[id] || WAIT
  const lv = (v) => (BY[str(v)] ? str(v) : '')

  /* ── 읽기 ── */
  // 스냅숏은 사전 그대로, 시트 칸은 첫 줄 = 사람이 읽는 한 줄 · 다음 줄 = JSON
  function parse(v) {
    let o = v
    if (!v || typeof v !== 'object') { try { o = JSON.parse(String(v || '').split('\n').slice(1).join('\n')) } catch (e) { return null } }
    if (!o || typeof o !== 'object' || Array.isArray(o)) return null
    const m = o.human && typeof o.human === 'object' ? o.human : null
    return { level: lv(o.level), also: list(o.also).map(lv).filter(Boolean), phase: str(o.phase), expected: lv(o.expected), actual: lv(o.actual), diff: o.diff === true, at: str(o.at), summary: str(o.summary), stale: o.stale === true, facts: texts(o.facts), reportAt: str(o.reportAt), reportLevel: lv(o.reportLevel),
      request: o.request && str(o.request.state) ? { state: str(o.request.state), at: str(o.request.at), note: str(o.request.note) } : null,
      human: m ? { level: lv(m.level), was: lv(m.was), why: str(m.why), at: str(m.at) } : null, state: str(o.state), why: str(o.why), report: o.report === true, gaps: texts(o.gaps), measured: str(o.measured), closed: o.closed === true }
  }
  // 문서: 앞은 사람이 읽는 글, 뒤에 ```json 한 덩이. 줄 머리의 ```json 은 JSON 글 안에 나올 수 없다(줄바꿈이 \n 으로 적힘)
  function parseDoc(body) {
    const t = '\n' + String(body || '').replace(/\r\n?/g, '\n'), i = t.lastIndexOf('\n```json\n')
    if (i < 0) return null
    const rest = t.slice(i + 9), j = rest.lastIndexOf('\n```')
    let o
    try { o = JSON.parse(j < 0 ? rest : rest.slice(0, j)) } catch (e) { return null }
    if (!o || typeof o !== 'object') return null
    const r = o.report || {}, c = o.callers
    return { at: str(o.reportAt), measured: str(o.measured), level: lv(o.reportLevel), also: list(o.reportAlso).map(lv).filter(Boolean), summary: str(o.reportSummary),
      items: list(o.items).map((x) => ({ level: lv(x.level), kind: str(x.kind), name: str(x.name), what: str(x.what), before: str(x.before), after: str(x.after), moves: x.moves === true,
        evidence: list(x.evidence).map((e) => ({ file: str(e.file), quote: String(e.quote == null ? '' : e.quote) })).filter((e) => e.file || e.quote.trim()) })).filter((x) => x.name || x.what),
      tables: list(o.tables).map((x) => ({ name: str(x.name), file: str(x.file), op: str(x.op), rows: list(x.rows).map((y) => ({ op: str(y.op), what: str(y.what), before: str(y.before), after: str(y.after) })) })).filter((x) => x.name),
      report: Object.fromEntries(['migration', 'time', 'lock', 'rollback', 'irreversible', 'order', 'coexist', 'fix'].map((k) => [k, str(r[k])])),
      callers: c && typeof c === 'object' ? { rows: list(c.rows).map((x) => ({ repo: str(x.repo), where: str(x.where), name: str(x.name), needs: typeof x.needs === 'boolean' ? x.needs : null, why: str(x.why) })), searched: str(c.searched), notSearched: texts(c.notSearched) } : null,
      touch: texts(o.touch),
      measures: list(o.measures).map((x) => ({ target: str(x.target), rows: num(x.rows), affected: num(x.affected), bytes: num(x.bytes), perDay: num(x.perDay), callsPerDay: num(x.callsPerDay), at: str(x.at), how: str(x.how), note: str(x.note) })).filter((x) => x.target),
      estimate: o.estimate && str(o.estimate.text) ? { text: str(o.estimate.text), at: str(o.estimate.at) } : null, unknown: texts(o.unknown), edited: texts(o.edited) }
  }

  /* ── 신호 ── */
  const nameOf = (k) => at(k.level).name + (k.level === 'data' && k.also.includes('api') ? ' +API' : '')
  // 카드에 붙는 짧은 말 — 알아야 할 것 하나씩만
  const notes = (k) => (k.level ? [k.phase === 'expected' ? '예상' : '', k.diff ? '예상과 다름' : '', k.facts.length ? '코드와 다름' : ''].filter(Boolean) : [])
  const saysOf = (k) => (k.level ? k.summary || at(k.level).desc : k.why || at('').desc)
  function tip(k) {
    return ['영향 수준: ' + nameOf(k) + ' — ' + saysOf(k), k.level && k.phase === 'expected' ? '만들기 전의 예상이에요' : '',
      k.diff ? '예상은 ' + at(k.expected).name + ', 실제는 ' + at(k.actual).name : '', k.human ? '사람이 고침' : '', k.facts.length ? '코드에 있는 것: ' + k.facts.join(' / ') : ''].filter(Boolean).join('\n')
  }
  const chip = (id, label, attrs) => el('span', { class: 'il-sig il-' + (id || NONE), ...attrs }, [svgIcon(at(id).pic), el('span', { text: label || at(id).name })])
  function signal(c) {
    const k = c.level
    if (!k) return null
    const n = notes(k)
    return el('span', { class: 'il-top', title: tip(k), 'data-il': k.level || NONE }, [chip(k.level, nameOf(k)), n.length ? el('span', { class: 'il-note', text: n.join(' · ') }) : null])
  }
  // 자세히의 머리 — 작은 표시 하나. 알아야 할 것(예상과 다름 · 코드와 다름)이 있으면 느낌표만 붙이고, 까닭은 눌러서
  function mark(c) {
    const k = c.level
    if (!k) return null
    const n = notes(k).filter((x) => x !== '예상')
    return el('span', { class: 'il-mark', title: tip(k) + '\n(눌러서 영향받는 대상 보기)', 'data-il-mark': k.level || NONE }, [chip(k.level, nameOf(k)), n.length ? el('b', { class: 'il-bang', 'aria-label': n.join(' · '), text: '!' }) : null])
  }
  // 카드의 까닭 한 줄(자세한 것은 자세히에). 적은 것이 없으면 신호의 「판정 없음」만
  const reason = (c) => (c.level && c.level.level && c.level.summary ? el('span', { class: 'il-why', 'data-il-why': '1', title: c.level.summary, text: c.level.summary }) : null)

  /* ── 거르기 · 정렬 ── */
  const on = () => S.changes.some((c) => c.level)
  const has = (c, id) => !!c.level && (id === NONE ? !c.level.level : c.level.level === id || c.level.also.includes(id))
  const ok = (c) => !S.level || has(c, S.level)
  function rank(c) {
    const k = c.level
    if (!k) return 99
    if (!k.level) return 50
    return LEVELS.findIndex((x) => x.id === k.level) * 2 + (k.also.length ? 0 : 1)
  }
  function fill() {
    const wrap = $('levelSelWrap'), sel = $('levelSel'), sort = $('lvSort')
    if (!wrap) return
    const yes = on(), opt = sort.querySelector('option[value="impact"]')
    wrap.hidden = !yes
    if (!yes) { if (S.readOk) { S.level = ''; if (S.lvSort === SORT[0]) { S.lvSort = 'changed'; sort.value = S.lvSort } if (opt) opt.remove() } return }
    if (!opt) sort.appendChild(el('option', { value: SORT[0] }, SORT[1]))
    sort.value = S.lvSort
    clear(sel).appendChild(el('option', { value: '' }, '모두'))
    LEVELS.concat([WAIT]).forEach((x) => { const n = S.changes.filter((c) => has(c, x.id)).length; if (n || S.level === x.id) sel.appendChild(el('option', { value: x.id }, x.name + ' (' + n + ')')) })
    sel.value = S.level
  }

  /* ── 요약 상자(자세히) ── */
  function lamps(k) {
    return el('ol', { class: 'il-lamps', 'aria-label': '영향 수준 — 왼쪽이 가장 큼' }, LEVELS.map((x) => {
      const now = k.level === x.id, also = !now && k.also.includes(x.id)
      return el('li', { class: 'il-lamp' + (now ? ' on il-' + x.id : also ? ' also il-' + x.id : ''), 'data-il-lamp': x.id, 'aria-current': now ? 'true' : null, title: x.desc }, [svgIcon(x.pic), el('span', { text: x.name }), also ? el('small', { text: '함께' }) : null])
    }))
  }
  function path(k) {
    if (!k.expected && !k.actual) return null
    const one = (label, id) => el('span', { class: 'il-step' }, [label + ' ', id ? chip(id) : el('b', { text: '아직' })])
    return el('p', { class: 'il-path', 'data-il-path': '1' }, [one('예상', k.expected), el('span', { 'aria-hidden': 'true', text: '→' }), one('실제', k.actual), k.diff ? el('b', { text: '예상과 다름' }) : null])
  }
  const human = (k) => (k.human ? el('p', { class: 'il-line', 'data-il-human': '1' }, [el('b', { text: '사람이 고침 ' }), (k.human.was ? at(k.human.was).name + ' → ' : '') + at(k.human.level).name, el('span', { class: 'il-faint', text: ' ' + k.human.at })]) : null)
  function facts(k) {
    if (!k.facts.length) return null
    return el('div', { class: 'il-line', 'data-il-facts': k.facts.length }, [el('b', { text: k.level ? '코드와 다름 ' : '코드에 있는 것 ' }), k.level ? '적은 수준보다 큰 변경일 수 있는 것이 코드에 있어요. 맞는지 확인하세요.' : '수준은 적지 않았지만 코드에서 이런 것을 찾았어요.',
      el('ul', { class: 'il-ul' }, k.facts.map((t) => el('li', { text: t })))])
  }
  function box(c) {
    const k = c.level
    if (!k) return null
    const why = h.fbWhy(c), req = el('div', { class: 'il-req', 'data-il-req': c.key })
    fillRequest(req, c)
    return el('section', { class: 'il-box', 'data-il-box': k.level || NONE, 'aria-label': '영향 수준' }, [
      el('div', { class: 'il-meta' }, [k.at ? el('span', { class: 'sec-note', text: (k.human ? '사람이 고침 ' : k.phase === 'expected' ? '예상 ' : '구현한 에이전트가 적음 ') + k.at }) : null,
        why || !k.level ? null : el('button', { type: 'button', class: 'wt-link il-say', 'data-il-say': '1', onclick: () => h.feedback(c, '영향 수준 「' + nameOf(k) + '」 — 그게 아니라 ') }, '수준이 틀려요')]),
      lamps(k),
      el('p', { class: 'il-sum' }, k.level ? saysOf(k) : '판정 없음 — ' + (k.why || '만든 에이전트가 아직 적지 않았어요. 검수를 요청하기 전에 적어요') + '.'),
      path(k), human(k), facts(k), req])
  }
  /* ── 상세 보고서: 요청 → 만드는 중 → 보고서. 사람이 누를 때만 만든다 ── */
  const KIND_EV = 'impact-report'
  function fillRequest(n, c) {
    clear(n)
    const k = c.level, q = k.request, evs = h.eventsOf(c.key).filter((e) => e.kind === KIND_EV), last = evs[evs.length - 1]
    const say = (state, t, bad) => n.appendChild(el('p', { class: 'il-line' + (bad ? ' bad' : ''), role: 'status', 'data-il-state': state }, t))
    const foot = el('div', { class: 'il-foot' })
    const pend = last && h.evStatus(last) === 'pending' || h.S.sending[c.key] === KIND_EV
    const run = q && (q.state === '요청됨' || q.state === '만드는 중')
    if (k.report) {
      say('report', [el('b', { text: '상세 보고서 ' }), k.reportAt + '에 만듦', k.stale ? el('b', { 'data-il-stale': '1', text: ' · 그 뒤 코드가 바뀜' }) : '', k.gaps.length ? ' · 빈 항목: ' + k.gaps.join(' · ') : ''])
      foot.appendChild(el('button', { type: 'button', class: 'btn sm', 'data-il-open': c.key, 'aria-haspopup': 'dialog', onclick: () => open(c.key) }, '보고서 보기'))
    } else if (k.reportAt) say('noreport', '상세 보고서 ' + k.reportAt + '에 만듦 — ' + (k.why || '여기에는 싣지 않음') + '.')
    if (pend) say('sent', '요청을 보냈어요. 1분 안에 만들기 시작해요.')
    else if (run) say('running', [el('b', { text: q.state === '만드는 중' ? '보고서 만드는 중 ' : '보고서 요청됨 ' }), q.at + ' · 보통 1~3분 걸려요. 닫아 두어도 돼요.'])
    else {
      if (q) say('failed', [el('b', { text: '보고서를 만들지 못함 ' }), q.at + (q.note ? ' · ' + q.note : '')], true)
      else if (last && h.evStatus(last) === 'bad') say('refused', '요청을 받지 않았어요 — ' + last.result, true)
      const m = h.S.actMsg[c.key]
      if (m && m.kind === KIND_EV && m.bad) say('unsent', m.text, true)
      const make = !k.reportAt || k.stale || q
      if (k.closed) { if (!k.reportAt) say('closed', '이 저장소의 보고서 글은 시트에 싣지 않아 여기서 만들지 않아요.') } else
      if (make && !h.ended(c) && h.contractAtLeast('1.38')) {
        const why = h.sendWhy(h.ROLES, KIND_EV)
        if (!k.reportAt && !q) say('none', '옮기는 방법 · 되돌리는 법 · 부르는 곳 · 운영에서 닿는 양은 요청할 때만 조사해 보고서로 만들어요.')
        if (why) say('cannot', why)
        else foot.appendChild(el('button', { type: 'button', class: 'btn sm', 'data-il-make': c.key, onclick: () => ask(c) }, k.reportAt || q ? '보고서 다시 만들기' : '상세 영향도 보고서 만들기'))
      }
    }
    if (foot.childNodes.length) n.appendChild(foot)
  }
  function ask(c) {
    if (h.S.sending[c.key] || h.sendWhy(h.ROLES, KIND_EV)) return
    h.confirmBox({ title: '상세 영향도 보고서', ok: '만들기', body: ['AI 가 ', el('b', { text: c.title || c.name }), ' 의 바뀐 코드를 읽어 보고서를 만들어요. 보통 1~3분, 한 번에 0.2~1달러쯤 들어요.', c.level.report ? ' 지금 보고서는 새것이 나올 때까지 그대로 보여요.' : ''] })
      .then((x) => { if (x) h.send(c, KIND_EV, '') })
  }
  // 승인 · Accept 확인 창의 한 줄(막지 않는다)
  function confirmLine(c) {
    const k = c.level
    if (!k) return null
    return el('span', { class: 'il-confirm', 'data-il-confirm': k.level || NONE }, [svgIcon(at(k.level).pic), el('span', null, ['영향 수준: ', el('b', { text: nameOf(k) + (notes(k).length ? '(' + notes(k).join(' · ') + ')' : '') }), k.level ? (k.summary ? ' — ' + k.summary : '') : ''])])
  }

  /* ── 보고서 ── */
  const KIND = { db: 'DB', file: '파일', object: '파일 저장소', sheet: '시트', json: 'JSON', cache: '캐시', api: 'API', event: '사건', config: '설정', package: '패키지', code: '코드', ui: '화면' }
  const OP = { add: '더함', change: '바꿈', drop: '없앰' }
  let dlg = null, shown = '', viaBack = false, seq = 0
  function ensure() {
    if (dlg) return dlg
    dlg = el('dialog', { id: 'impactDialog', class: 'il-dialog', 'aria-labelledby': 'ilTitle' }, [
      el('div', { class: 'il-head' }, [el('h2', { id: 'ilTitle', text: '영향 보고서' }), el('button', { type: 'button', class: 'close', id: 'ilClose', 'aria-label': '영향 보고서 닫기', onclick: () => close() }, [svgIcon('M6 6l12 12M18 6L6 18')])]),
      el('div', { class: 'il-body', id: 'ilBody', tabindex: '0' })])
    dlg.addEventListener('keydown', (e) => { if (e.key === 'Escape') e.stopPropagation() }) // ESC 는 보고서만 닫는다(서랍은 남음)
    dlg.addEventListener('click', (e) => { if (e.target === dlg) close() })
    dlg.addEventListener('close', () => { const back = viaBack; viaBack = false; shown = ''; seq++; if (!back) h.popLayer('impact') })
    document.body.appendChild(dlg)
    return dlg
  }
  function close(fromBack) { if (dlg && dlg.open) { viaBack = fromBack === true; dlg.close() } }
  // 닫고 다른 곳으로 — 방문 기록을 걷는 일(history.back)이 끝난 뒤에 간다
  function leave(next) {
    let done = false
    const run = () => { if (!done) { done = true; next() } }
    window.addEventListener('popstate', run, { once: true })
    setTimeout(run, 250)
    close()
  }
  function open(key) {
    const c = h.findChange(key)
    if (!c || !c.level) return
    ensure(); shown = key
    const my = ++seq, body = clear($('ilBody'))
    clear($('ilTitle')).appendChild(document.createTextNode('영향 보고서'))
    $('ilTitle').appendChild(el('span', { class: 'sub', text: c.title || c.name }))
    body.appendChild(el('p', { class: 'doc-msg', text: '보고서를 읽는 중…' }))
    if (!dlg.open) { h.pushLayer('impact', () => close(true)); dlg.showModal() }
    body.scrollTop = 0
    $('ilClose').focus()
    read(c).then((r) => { if (my === seq) draw(c, r) }, (err) => {
      if (my !== seq) return
      clear(body).appendChild(el('p', { class: 'doc-msg bad' }, ['보고서를 읽지 못했어요 — ' + ((err && err.message) || err) + ' ', el('button', { type: 'button', class: 'btn sm', onclick: () => open(key) }, '다시 읽기')]))
    })
  }
  // 문서는 change 의 바뀐 때로 캐시된다. 양만 다시 재면 그때가 그대로라, 칸과 문서의 때가 다르면 한 번 더 읽는다
  function read(c) {
    const get = () => h.loadDocs(c).then((docs) => { const d = docs.find((x) => x.id === DOC); return d ? { body: d.body, data: parseDoc(d.body) } : null })
    const same = (r) => !!(r && r.data && r.data.at === c.level.reportAt && r.data.measured === c.level.measured)
    return get().then((r) => { if (same(r)) return r; delete S.docCache[c.key]; return get() })
  }
  const sec = (id, title, kids, extra) => el('section', { class: 'il-sec', 'data-il-sec': id }, [el('h3', null, [title, extra || null]), kids])
  const p = (t, cls) => el('p', { class: cls || null, text: t })
  const guess = () => el('span', { class: 'il-tag guess', text: '예상' })
  const blank = () => el('p', { class: 'il-none', text: '적지 않음' })
  function draw(c, r) {
    const k = c.level, body = clear($('ilBody'))
    const d = r && r.data
    body.appendChild(el('div', { class: 'il-intro' }, [lamps(d && d.level ? { level: d.level, also: d.also } : k), el('p', { class: 'il-sum', text: (d && d.summary) || saysOf(k) }),
      d && d.level && k.level && d.level !== k.level ? el('p', { class: 'il-line', 'data-il-differs': '1' }, [el('b', { text: '적은 수준과 다름 ' }), '카드에 적힌 것은 「' + nameOf(k) + '」, 보고서가 본 것은 「' + at(d.level).name + '」이에요. 어느 쪽이 맞는지 확인하세요.']) : null]))
    if (!r) { body.appendChild(p('보고서를 찾지 못했어요. 잠시 뒤 새로 고쳐 보세요.', 'doc-msg')); return }
    if (!d) { // 잘렸거나 꼴이 달라 나눠 읽지 못함 — 사람이 읽는 앞부분만
      body.appendChild(p('보고서를 나눠 읽지 못해 글만 보여요. 전체는 저장소에서 보세요.', 'il-line'))
      const i = r.body.lastIndexOf('\n```json')
      body.appendChild(h.mdBox(i < 0 ? r.body : r.body.slice(0, i), 'md'))
      return
    }
    const big = d.level === 'data' || d.level === 'api', withApi = d.level === 'api' || d.also.includes('api') || !!d.callers
    // 빈 항목: 큰 수준이면 「적지 않음」, 낮은 수준이면 그 항목을 뺀다
    const byHand = () => el('span', { class: 'il-tag', 'data-il-edited': '1', text: '사람이 적음' })
    const put = (id, title, content, extra) => { if (d.edited.includes(id)) extra = byHand(); if (content || big) body.appendChild(sec(id, title, content || blank(), extra)) }
    const md = (t) => (t ? h.mdBox(t, 'md il-md') : null)
    if (k.stale) body.appendChild(el('p', { class: 'il-line' }, [el('b', { text: '그 뒤 바뀜 ' }), '보고서를 만든 뒤에 코드가 바뀌었어요. 지금 코드와 다를 수 있어요.']))
    put('items', '바뀌는 것', d.items.length ? items(d.items) : null)
    if (d.tables.length || d.level === 'data') put('tables', '테이블 전후', d.tables.length ? d.tables.map((t) => table(c, t)) : null)
    if (d.level === 'data' || d.report.migration) put('migration', '자료를 옮기는 방법', md(d.report.migration))
    amounts(c, d, big, withApi, put)
    put('time', '걸리는 시간', md(d.report.time), guess())
    put('lock', '잠금과 멈춤', md(d.report.lock), guess())
    put('rollback', '되돌리는 법', md(d.report.rollback))
    put('irreversible', '되돌릴 수 없는 것', md(d.report.irreversible))
    put('order', '배포 순서', md(d.report.order))
    put('coexist', '옛 판과 새 판이 함께 도는 동안', md(d.report.coexist))
    if (withApi) { put('callers', 'API 를 부르는 곳', d.callers ? callers(d.callers) : null); put('fix', '고쳐야 할 쪽', md(d.report.fix)) } else if (d.report.fix) put('fix', '고쳐야 할 쪽', md(d.report.fix))
    put('others', '진행 중인 change', others(c) || (big ? p('기다림이나 겹치는 일로 적힌 change 가 없어요.', 'il-none') : null))
    put('unknown', '확인하지 못한 것', d.unknown.length ? el('ul', { class: 'il-ul' }, d.unknown.map((t) => el('li', { text: t }))) : null)
  }
  const flow = (before, after, op) => el('div', { class: 'il-flow' }, [
    el('div', null, [el('small', { text: '전' }), before ? el('code', { text: before }) : el('span', { class: 'il-none', text: op === 'add' ? '없었음' : '적지 않음' })]),
    el('div', null, [el('small', { text: '후' }), after ? el('code', { text: after }) : el('span', { class: 'il-none', text: op === 'drop' ? '없어짐' : '적지 않음' })])])
  function items(xs) {
    return LEVELS.concat([WAIT]).map((l) => [l, xs.filter((x) => (x.level || NONE) === l.id)]).filter((g) => g[1].length).map(([l, g]) => el('div', { class: 'il-group', 'data-il-group': l.id }, [
      el('div', { class: 'il-ghead' }, [chip(l.id, l.id === NONE ? '수준 모름' : ''), el('span', { class: 'il-faint', text: g.length + '곳' })]),
      el('ul', { class: 'il-items' }, g.map((x) => el('li', null, [
        el('div', { class: 'il-iname' }, [el('b', { class: 'mono', text: x.name || x.what }), KIND[x.kind] ? el('span', { class: 'il-tag', text: KIND[x.kind] }) : null, x.moves ? el('span', { class: 'il-tag move', text: '쌓인 자료를 옮김' }) : null]),
        x.name && x.what ? p(x.what) : null,
        x.before || x.after ? flow(x.before, x.after, x.level === 'add' ? 'add' : '') : null,
        x.evidence.length ? el('details', { class: 'il-ev' }, [el('summary', { text: '근거 ' + x.evidence.length + '곳' }), x.evidence.map((e) => el('div', null, [el('span', { class: 'mono il-faint', text: e.file }), e.quote.trim() ? el('pre', { text: e.quote }) : null]))]) : null])))]))
  }
  function table(c, t) {
    const link = h.hasErd(c.repoShort)
    const name = link ? el('button', { type: 'button', class: 'wt-link mono', 'data-il-table': t.name, title: '아키텍처 ERD 에서 보기', onclick: () => leave(() => h.openTable(c.repoShort, t.name)) }, t.name) : el('b', { class: 'mono', text: t.name })
    return el('div', { class: 'il-table' }, [
      el('div', { class: 'il-iname' }, [name, OP[t.op] ? el('span', { class: 'il-tag', text: '테이블 ' + OP[t.op] }) : null, t.file ? el('span', { class: 'il-faint mono', text: t.file }) : null]),
      t.rows.length ? el('table', null, [el('thead', null, el('tr', null, ['바뀌는 곳', '전', '후'].map((x) => el('th', { scope: 'col', text: x })))),
        el('tbody', null, t.rows.map((x) => el('tr', { 'data-op': x.op }, [
          el('th', { scope: 'row' }, [OP[x.op] ? el('span', { class: 'il-op', text: OP[x.op] }) : null, x.what]),
          el('td', { 'data-h': '전' }, x.before ? el('code', { text: x.before }) : el('span', { class: 'il-none', text: x.op === 'add' ? '없었음' : '적지 않음' })),
          el('td', { 'data-h': '후' }, x.after ? el('code', { text: x.after }) : el('span', { class: 'il-none', text: x.op === 'drop' ? '없어짐' : '적지 않음' }))])))]) : null])
  }
  // 운영에서 닿는 양 — 잰 값 · 모름 · 예상을 서로 다르게 보인다
  function size(b) { const u = ['B', 'KB', 'MB', 'GB', 'TB']; let i = 0; while (b >= 1024 && i < 4) { b /= 1024; i++ } return n0(b) + ' ' + u[i] }
  function amounts(c, d, big, withApi, put) {
    const apiNames = new Set(d.items.filter((x) => x.kind === 'api' || x.kind === 'event').map((x) => x.name))
    const names = [...new Set(d.touch.concat(d.measures.map((x) => x.target), withApi ? d.items.filter((x) => apiNames.has(x.name) && x.level === 'api').map((x) => x.name) : []))].filter(Boolean)
    const cell = (label, v) => el('div', { class: 'il-num' + (v == null ? ' unknown' : ''), 'data-il-num': label }, [el('span', { text: label }), el('b', { text: v == null ? '모름' : v })])
    const kids = names.map((name) => {
      const m = d.measures.filter((x) => x.target === name).sort((a, b) => b.at.localeCompare(a.at))[0] || null, g = m || {}
      const isApi = apiNames.has(name) || (!!m && m.callsPerDay != null && m.rows == null && m.bytes == null)
      const share = g.affected != null && g.rows ? ' (' + n0(g.affected / g.rows * 100) + '%)' : ''
      return el('div', { class: 'il-amount', 'data-il-amount': name }, [
        el('div', { class: 'il-iname' }, [el('b', { class: 'mono', text: name }), el('span', { class: 'il-tag ' + (m ? 'real' : 'unknown'), text: m ? '잰 값' : '모름' })]),
        el('div', { class: 'il-nums' }, isApi ? [cell('하루 호출', g.callsPerDay == null ? null : n0(g.callsPerDay) + '번')]
          : [cell('모두', g.rows == null ? null : n0(g.rows) + '건'), cell('바뀌는 것', g.affected == null ? null : n0(g.affected) + '건' + share), cell('크기', g.bytes == null ? null : size(g.bytes)), cell('하루에 늘어남', g.perDay == null ? null : n0(g.perDay) + '건'), g.callsPerDay != null ? cell('하루 호출', n0(g.callsPerDay) + '번') : null]),
        m ? p([(m.at || '때를 적지 않음') + '에 잼', m.how || '방법을 적지 않음', m.note].filter(Boolean).join(' · '), 'il-faint') : p('운영에서 아직 재지 않았어요.', 'il-faint')])
    })
    if (!names.length && big) kids.push(p('모름 — 운영에서 닿는 대상과 양이 적혀 있지 않아요.', 'il-none'))
    if (d.estimate) kids.push(el('div', { class: 'il-est', 'data-il-estimate': '1' }, [guess(), el('span', null, [d.estimate.text, d.estimate.at ? el('span', { class: 'il-faint', text: ' ' + d.estimate.at }) : null])]))
    put('amounts', '운영에서 닿는 양', kids.length ? kids : null)
  }
  function callers(x) {
    const NEED = (v) => (v === true ? ['고쳐야 함', 'need'] : v === false ? ['그대로 됨', ''] : ['모름', 'unknown'])
    return [x.rows.length ? el('ul', { class: 'il-items' }, x.rows.map((r) => { const n = NEED(r.needs); return el('li', { 'data-il-caller': r.where }, [el('div', { class: 'il-iname' }, [el('b', { class: 'mono', text: r.where || r.name }), r.repo ? el('span', { class: 'il-tag', text: r.repo }) : null, el('span', { class: 'il-tag ' + n[1], text: n[0] })]), r.where && r.name ? el('p', { class: 'mono il-faint', text: r.name }) : null, r.why ? p(r.why) : null]) })) : p('찾은 곳이 없어요.', 'il-none'),
      el('dl', { class: 'il-kv' }, [el('dt', { text: '찾은 방법' }), el('dd', { text: x.searched || '적지 않음' }), el('dt', { text: '못 찾은 범위' }), el('dd', { 'data-il-notsearched': x.notSearched.length }, x.notSearched.length ? el('ul', { class: 'il-ul' }, x.notSearched.map((t) => el('li', { text: t }))) : '적지 않음')])]
  }
  // 진행 중인 change — 이미 보드에 있는 것(기다림 · 시작 전에 찾은 겹치는 일)에서
  function others(c) {
    const go = (key) => (h.findChange(key) ? el('button', { type: 'button', class: 'wt-link', 'data-il-go': key, title: key, onclick: () => leave(() => h.openDetail(key)) }, h.titleOf(key)) : el('b', { text: key }))
    const rows = h.waitsOf(c).map((w) => [go(w.on), '이 작업이 기다림 · ' + w.why])
      .concat(h.waitersOf(c.key).map((x) => { const w = h.waitsOf(x).find((y) => y.on === c.key); return [go(x.key), '이 작업을 기다림 · ' + (w ? w.why : '')] }))
      .concat(((c.check && c.check.findings) || []).filter((f) => f.kind === 'overlap').map((f) => [go(f.about), '겹치는 일 · ' + f.why]))
    return rows.length ? el('ul', { class: 'il-items' }, rows.map((r) => el('li', null, [r[0], p(r[1])]))) : null
  }
  return { DOC, SORT, LEVELS, parse, parseDoc, signal, mark, reason, on, ok, rank, fill, box, fillRequest, confirmLine, open, close, isOpen: () => shown }
}
