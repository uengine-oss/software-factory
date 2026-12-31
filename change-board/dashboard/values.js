/* (v1.32 · 2026-12-26 business-value-score · v1.34 재작업은 약 절반, AI 황색 · PO 녹색) 비즈니스 가치 — 카드의 BV · 자세히의 점수와 고치기 · 통계 맨 앞의 가치 창출.
   자료는 시트 「가치」(스냅숏 values) 한 곳 — 수집기 values.py 가 만든다. 몫(누가 몇) 규칙도 수집기가 정해 「참여자」 칸에 싣고, 여기서는 나누기만 한다.
   셈(sums)은 화면 밖(시험 · 보고)에서도 같은 함수로 쓴다.
   점수를 고치는 길은 받은 사건 value 한 줄(`user=8 time=3 risk=5`)뿐 — 역할 · 점수 값은 수집기가 다시 확인한다. */
window.CB_VALUES = function (h) {
  'use strict'
  const { S, $, el, add, clear, parseTime, fmtFull, fmtMD, kst, weekStart, svgEl, colPath, niceMax } = h
  const str = (v) => String(v == null ? '' : v).trim()
  const FIB = [1, 2, 3, 5, 8, 13, 21]
  const ITEMS = [['user', '사용자 · 비즈니스 가치', '사용자', '얼마나 원하는가 · 매출과 사용에 얼마나 보태는가'],
    ['time', '시간 중요도', '시간', '지금 하지 않으면 놓치는가 · 정해진 날이 있는가'],
    ['risk', '리스크 감소 · 기회 창출', '리스크', '불확실함과 사고를 줄이는가 · 다음 일의 바탕이 되는가']]
  const KEYS = ITEMS.map((x) => x[0])
  const COLS = ['key', '저장소', '제목', '단계', '유형', '만든 때', '끝난 때', '사용자 · 비즈니스 가치', '시간 중요도', '리스크 감소 · 기회 창출',
    'BV', '정한 쪽', '정한 사람', '정한 때', 'AI 점수', '근거', '참고한 change', '참여자', '이력', '상태', '재작업']
  const AI = 'AI 채점', PO = 'PO 확정', NOBODY = '참여자 모름', WEEK = 7 * 86400000
  const DONE = '종료', DROP = '버림'
  const AI_KO = 'AI 확인 전', sideKo = (side) => (side === PO ? PO : AI_KO) // (v1.34) 황색 = AI 가 매겨 확인 전 · 녹색 = PO 확정 — 색과 글자 둘 다

  /* ── 읽기 ── */
  const ok = (s) => !!s && KEYS.every((k) => FIB.includes(s[k]))
  function triple(v) { const p = str(v).split(',').map(Number); const s = { user: p[0], time: p[1], risk: p[2] }; return p.length === 3 && ok(s) ? s : null }
  const bvOf = (s) => (s ? s.user + s.time + s.risk : 0)
  const lines = (v) => str(v).split('\n').map((x) => x.trim()).filter(Boolean)
  function norm(g) {
    const key = str(g.key)
    if (!key) return null
    const s = { user: Number(g[COLS[7]]), time: Number(g[COLS[8]]), risk: Number(g[COLS[9]]) }
    const v = { key, repo: str(g['저장소']) || key.split('/')[0], title: str(g['제목']) || key, stage: str(g['단계']), type: str(g['유형']), createdAt: parseTime(g['만든 때']), endedAt: parseTime(g['끝난 때']),
      s: ok(s) ? s : null, side: str(g['정한 쪽']), who: str(g['정한 사람']), at: parseTime(g['정한 때']), ai: triple(g['AI 점수']), why: {}, refs: [], people: {}, log: [], state: str(g['상태']) }
    v.bv = bvOf(v.s)
    lines(g['근거']).forEach((x) => { const i = x.indexOf(' · '); if (i > 0 && KEYS.includes(x.slice(0, i))) v.why[x.slice(0, i)] = x.slice(i + 3) })
    lines(g['참고한 change']).forEach((x) => { const p = x.split(' · '), t = triple(p[1]); if (p.length >= 3 && t) v.refs.push({ key: p[0], s: t, side: p[2] === 'PO' ? PO : AI, why: p.slice(3).join(' · ') }) })
    lines(g['참여자']).forEach((x) => { const i = x.lastIndexOf(' · '), w = Number(x.slice(i + 3)); if (i > 0 && w > 0) v.people[x.slice(0, i)] = w })
    lines(g['이력']).forEach((x) => { const p = x.split(' · '), m = /^(\S+) → (\S+)$/.exec(p[p.length - 1]); if (p.length >= 4 && m) v.log.push({ at: parseTime(p[0]), side: p[1], who: p.slice(2, -1).join(' · '), from: triple(m[1]), to: triple(m[2]) }) })
    v.rework = rework(lines(g['재작업']))
    return v
  }
  // (v1.34) 「재작업」 칸 → { key(원래 change · 없으면 ''), base(원래 값), spent(앞선 고침들이 쓴 만큼), full(낮추기 전), added(새 몫), addedWhy, urgent, why } — 재작업이 아니면 null
  function rework(ls) {
    const o = { key: '', base: 0, spent: 0, full: null, added: null, addedWhy: '', urgent: '', why: '' }
    let hit = false
    ls.forEach((x) => {
      const p = x.split(' · '), rest = p.slice(1).join(' · ')
      if (p[0] === '고침') { hit = true; if (p.length === 4) { o.key = p[1]; o.base = Number(p[2]) || 0; o.spent = Number(p[3]) || 0 } }
      else if (p[0] === '낮추기 전') o.full = triple(p[1])
      else if (p[0] === '새 몫') { o.added = triple(p[1]); o.addedWhy = p.slice(2).join(' · ') }
      else if (p[0] === '예외') o.urgent = rest
      else if (p[0] === '까닭') o.why = rest
    })
    return hit && o.full ? o : null
  }
  const lowered = (v) => !!(v.rework && v.ai && bvOf(v.ai) < bvOf(v.rework.full))
  function apply(list) {
    S.values = list || null
    S.valueOf = {}
    ;(S.values || []).forEach((v) => { S.valueOf[v.key] = v })
  }
  const on = () => !!S.values
  const get = (key) => (S.valueOf || {})[key] || null

  /* ── 세기(화면과 따로 — 시험이 직접 부른다) ── */
  // 한 change 의 BV 를 참여자의 몫대로 나눈다. 반올림은 보일 때만 — 사람마다의 합 + 「참여자 모름」 = 창출한 가치
  function share(v) {
    const names = Object.keys(v.people), all = names.reduce((a, n) => a + v.people[n], 0), out = {}
    if (!all) out[NOBODY] = v.bv
    names.forEach((n) => { out[n] = v.bv * v.people[n] / all })
    return out
  }
  function sums(list, now) {
    const scored = list.filter((v) => v.s), done = scored.filter((v) => v.stage === DONE), plan = scored.filter((v) => v.stage !== DONE && v.stage !== DROP)
    const add1 = (o, k, bv, n) => { const x = o[k] = o[k] || { name: k, bv: 0, n: 0 }; x.bv += bv; x.n += n == null ? 1 : n }
    const o = { done, plan, total: 0, planned: plan.reduce((a, v) => a + v.bv, 0), undated: 0, repos: {}, people: {}, sides: {}, items: { user: 0, time: 0, risk: 0 }, weeks: [], months: [], now }
    const wk = {}, mo = {}
    done.forEach((v) => {
      o.total += v.bv
      KEYS.forEach((k) => { o.items[k] += v.s[k] })
      add1(o.repos, v.repo, v.bv)
      add1(o.sides, v.side === PO ? PO : AI, v.bv)
      const sh = share(v)
      Object.keys(sh).forEach((n) => add1(o.people, n, sh[n]))
      if (!isFinite(v.endedAt)) { o.undated += v.bv; return }
      const k = kst(v.endedAt)
      add1(wk, weekStart(v.endedAt), v.bv)
      add1(mo, k.getUTCFullYear() * 12 + k.getUTCMonth(), v.bv)
    })
    const w0 = weekStart(now), firstW = Object.keys(wk).reduce((a, x) => Math.min(a, +x), w0)
    for (let w = firstW; w <= w0; w += WEEK) o.weeks.push({ from: w, to: w + WEEK, bv: wk[w] ? wk[w].bv : 0, n: wk[w] ? wk[w].n : 0 })
    let sum = o.undated
    o.weeks.forEach((w) => { sum += w.bv; w.sum = sum })
    const kn = kst(now), m0 = kn.getUTCFullYear() * 12 + kn.getUTCMonth()
    for (let m = Object.keys(mo).reduce((a, x) => Math.min(a, +x), m0); m <= m0; m++) o.months.push({ m, bv: mo[m] ? mo[m].bv : 0, n: mo[m] ? mo[m].n : 0 })
    o.week = o.weeks[o.weeks.length - 1]
    const inLast = done.filter((v) => v.endedAt >= w0 - WEEK && v.endedAt < w0)
    o.lastWeek = inLast.reduce((a, v) => a + v.bv, 0)
    o.lastSame = inLast.filter((v) => v.endedAt <= now - WEEK).reduce((a, v) => a + v.bv, 0) // 지난주의 같은 요일 · 같은 시각까지
    return o
  }
  const fmt1 = (n) => { const r = Math.round(n * 10) / 10; return r.toLocaleString('ko-KR') }

  /* ── 카드 · 목록의 BV ── */
  const parts = (s) => ITEMS.map((x) => x[2] + ' ' + s[x[0]]).join(' + ')
  function pill(c) {
    const v = get(c.key)
    if (!v || !v.s) return null
    return el('span', { class: 'pill va-pill' + (v.side === PO ? ' is-po' : ''), 'data-va-pill': String(v.bv), title: '비즈니스 가치(BV) ' + v.bv + ' = ' + parts(v.s) + ' · ' + (v.side === PO ? PO : 'AI 채점, PO 확인 전' + (lowered(v) ? ' · 고치는 일이라 ' + bvOf(v.rework.full) + '에서 낮춤' : '')) },
      ['BV ', el('b', { class: 'num', text: String(v.bv) }), el('span', { class: 'va-side', text: sideKo(v.side) })])
  }

  /* ── 자세히: 점수 · 근거 · 비슷한 지난 작업 · 고치기 ── */
  const short = (c) => { const v = get(c.key), on = v && v.s; return el('span', { class: 'va-short', title: on ? pill(c).title + '\n(눌러서 근거 보기)' : '비즈니스 가치 — 아직 점수가 없어요' }, ['BV ', el('b', { class: 'num', 'data-va-short': on ? String(v.bv) : '-', text: on ? String(v.bv) : '–' })]) } // 자세히의 머리 — 숫자만
  function box(key) { const n = el('div', { class: 'va-box', 'data-va-box': key }); fill(n, key); return n }
  const sideTag = (side) => el('span', { class: 'pill va-tag' + (side === PO ? ' is-po' : ''), text: sideKo(side) })
  const nameOf = (key) => { const o = get(key), c = h.findChange(key), t = (c && c.title) || (o && o.title) || key; return c ? el('button', { type: 'button', class: 'wt-link', 'data-va-ref': key, title: key, onclick: () => h.openDetail(key, S.opener) }, t) : el('span', { 'data-va-ref': key, title: key, text: t }) }
  function refTable(v) {
    const row = (cls, first, s, side) => el('tr', { class: cls }, [el('td', { class: 'va-c0' }, [first, ' ', side ? sideTag(side) : null]), ...KEYS.map((k) => el('td', { class: 'num', text: String(s[k]) })), el('td', { class: 'num va-sum', text: String(bvOf(s)) })])
    const body = [row('va-me', el('b', { text: lowered(v) ? '이 change(낮추기 전)' : '이 change(AI 의견)' }), lowered(v) ? v.rework.full : v.ai)]
    v.refs.forEach((r) => {
      const o = get(r.key), was = r.side !== PO && o && lowered(o) && bvOf(r.s) === bvOf(o.rework.full) // 모델은 낮추기 전 점수를 보고 견주었다
      const t = row('va-ref', was ? el('span', null, [nameOf(r.key), '(낮추기 전)']) : nameOf(r.key), r.s, r.side)
      t.setAttribute('data-va-refrow', r.key)
      body.push(t)
      if (r.why) body.push(el('tr', { class: 'va-refwhy' }, el('td', { colspan: '5', text: r.why })))
    })
    return el('table', { class: 'va-refs', 'aria-label': '비슷한 지난 작업의 항목별 점수' }, [
      el('thead', null, el('tr', null, [el('th', { scope: 'col', text: '작업' }), ...ITEMS.map((x) => el('th', { scope: 'col', title: x[1], text: x[2] })), el('th', { scope: 'col', text: 'BV' })])), el('tbody', null, body)])
  }
  function similar(v) {
    if (!v.ai) return null
    const d = el('details', { class: 'va-sim' }, [el('summary', { text: '비슷한 지난 작업' + (v.refs.length ? ' ' + v.refs.length + '개와 비교' : '과 비교') }),
      v.refs.length ? refTable(v) : el('p', { class: 'va-note', 'data-va-noref': '1', text: '점수가 있는 비슷한 지난 작업이 없어, 고정 기준 예시(가장 단순한 문구 고침 = 1)만으로 매겼어요.' })])
    d.open = !!S.vaSim[v.key] // 보고 싶은 사람만 — 다시 그려도 편 채로
    d.addEventListener('toggle', () => { S.vaSim[v.key] = d.open })
    return d
  }
  // (v1.34) 재작업 · 오류 수정이라 낮춘 까닭
  function reworkBox(v) {
    const r = v.rework
    if (!r || !v.ai) return null
    const a = bvOf(r.full), b = bvOf(v.ai), left = Math.max(0, r.base - r.spent), short = !!r.key && left < r.base / 2
    const o = r.key && get(r.key), base = '원래 값 ' + r.base + (o && o.side !== PO && lowered(o) ? '(앞 작업도 고치는 일이라 낮추기 전 값)' : '')
    const how = r.urgent ? '고치는 일이지만 급한 사고를 멈춘 일이라 낮추지 않았어요 — ' + r.urgent
      : !lowered(v) ? '고치는 일이지만 원래 값의 절반보다 크지 않아 그대로 두었어요.'
        : !r.key ? '이미 있는 기능을 고치거나 다시 하는 일이라, 새로 만들 때 점수의 약 절반으로 매겼어요.'
          : short ? '앞 작업을 고치거나 다시 하는 일이에요. 먼저 한 고침들이 ' + base + '을 나눠 써서 ' + (left ? '남은 ' + left + '까지만 셌어요.' : '가장 낮은 점수로 셌어요.')
            : '앞 작업을 고치거나 다시 하는 일이라 ' + (r.added ? '고치는 몫은 ' : '') + base + '의 약 절반으로 매겼어요.'
    return el('div', { class: 'va-rework', 'data-va-rework': r.key || '-' }, [
      el('h4', null, ['재작업 · 오류 수정', lowered(v) ? el('span', { class: 'num va-cut', 'data-va-cut': '1', text: 'BV ' + a + ' → ' + b }) : null]),
      el('p', { class: 'va-note' }, (v.side === PO ? 'AI 의견: ' : '') + how),
      r.key ? el('p', { class: 'va-note' }, ['앞 작업: ', nameOf(r.key)]) : null,
      r.added && !r.urgent ? el('p', { class: 'va-note', 'data-va-added': '1', text: '새로 더한 기능의 몫 ' + bvOf(r.added) + '은 낮추지 않고 더했어요' + (r.addedWhy ? ' — ' + r.addedWhy : '') }) : null,
      r.why ? el('p', { class: 'va-note', text: '이렇게 본 까닭 — ' + r.why }) : null])
  }
  function editor(key, v) {
    const ed = S.vaEdit[key], cur = v && v.s
    const sum = el('b', { class: 'num', 'data-va-sum': '1' }), saveB = el('button', { type: 'button', class: 'btn sm primary', 'data-va-save': '1' }, 'PO 점수로 확정')
    const note = el('p', { class: 'va-note' })
    const sync = () => {
      const full = ok(ed.s), same = full && v && v.side === PO && cur && KEYS.every((k) => cur[k] === ed.s[k])
      sum.textContent = full ? String(bvOf(ed.s)) : '—'
      saveB.disabled = !full || same || !!S.sending[key]
      note.textContent = !full ? '세 항목을 모두 골라 주세요.' : same ? '지금 점수와 같아요.' : '확정한 점수는 AI 가 다시 바꾸지 않아요. 누가 언제 바꿨는지 이력에 남아요.'
    }
    const form = el('div', { class: 'va-edit', 'data-va-edit': key }, ITEMS.map(([k, name, , hint]) => {
      const btns = FIB.map((n) => el('button', { type: 'button', role: 'radio', class: 'num', 'data-va-pick': k + '=' + n, 'aria-label': name + ' ' + n }, String(n)))
      const paint = () => { const at = FIB.indexOf(ed.s[k]); btns.forEach((b, i) => { b.setAttribute('aria-checked', String(i === at)); b.tabIndex = i === Math.max(0, at) ? 0 : -1 }) }
      const pick = (i, focus) => { ed.s[k] = FIB[i]; paint(); sync(); if (focus) btns[i].focus() }
      btns.forEach((b, i) => {
        b.addEventListener('click', () => pick(i))
        b.addEventListener('keydown', (e) => { const d = e.key === 'ArrowRight' || e.key === 'ArrowUp' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowDown' ? -1 : 0; if (d) { e.preventDefault(); pick(Math.max(0, Math.min(FIB.length - 1, i + d)), true) } })
      })
      paint()
      return el('div', { class: 'va-er' }, [el('div', { class: 'va-el' }, [el('b', { text: name }), el('span', { text: hint })]), el('div', { class: 'va-fib', role: 'radiogroup', 'aria-label': name }, btns)])
    }))
    saveB.addEventListener('click', () => {
      if (!ok(ed.s)) return
      const text = KEYS.map((k) => k + '=' + ed.s[k]).join(' ')
      delete S.vaEdit[key]
      h.send({ key }, 'value', text)
    })
    add(form, [el('div', { class: 'va-ef' }, [el('span', null, ['BV ', sum]), el('button', { type: 'button', class: 'btn sm', 'data-va-cancel': '1', onclick: () => { delete S.vaEdit[key]; refresh(key) } }, '취소'), saveB]), note])
    sync()
    return form
  }
  function fill(n, key) {
    clear(n)
    const v = get(key), pend = h.eventsOf(key).filter((e) => e.kind === 'value' && h.evStatus(e) === 'pending').pop(), busy = !!pend || S.sending[key] === 'value'
    const why = !h.contractAtLeast('1.32') ? '수집기가 약속 1.32 가 되면 고칠 수 있어요.' : h.sendWhy(['po'])
    if (v && v.s) {
      const poSet = v.side === PO
      add(n, [el('div', { class: 'va-top' }, [el('span', { class: 'va-big num', 'data-va-bv': '1', text: String(v.bv) }), el('span', { class: 'va-eq' }, [el('b', { text: '비즈니스 가치(BV)' }), el('span', { text: parts(v.s) })]), sideTag(v.side)]),
        el('p', { class: 'va-by', text: (poSet ? h.whoName(v.who) + ' 님이 확정' : 'AI 가 매긴 점수예요. PO 가 확인하고 확정해 주세요') + (isFinite(v.at) ? ' · ' + fmtFull(v.at) : '') }),
        el('dl', { class: 'va-items' }, ITEMS.map(([k, name]) => [el('dt', null, [el('i', { class: 'va-dot is-' + k }), name]), el('dd', null, [el('b', { class: 'num', 'data-va-score': k, text: String(v.s[k]) }),
          el('span', { class: 'va-why' }, [poSet && v.ai && v.ai[k] !== v.s[k] ? el('span', { class: 'va-aiop', text: 'AI 의견 ' + v.ai[k] + ' · ' }) : null, v.why[k] || (v.ai ? '' : 'PO 가 정함')])])]))])
      add(n, [reworkBox(v), similar(v)])
    } else {
      n.appendChild(el('p', { class: 'va-note', 'data-va-empty': '1', text: v && v.state.startsWith('채점 못 함') ? 'AI 가 점수를 매기지 못했어요 — ' + v.state.replace(/^채점 못 함( · )?/, '') + '. PO 가 직접 매길 수 있어요.'
        : v ? 'AI 가 점수를 매기는 중이에요 — 몇 분 안에 나와요. PO 가 먼저 매겨도 돼요.' : '아직 점수가 없어요 — proposal 이 생기면 AI 가 처음 점수를 매기고, PO 가 고칠 수 있어요.' }))
    }
    if (busy) n.appendChild(el('p', { class: 'va-note', 'data-va-busy': '1' }, [el('span', { class: 'pill wait', text: '처리 중' }), ' 보낸 점수를 수집기가 1분 안에 반영해요' + (pend ? '(' + say(pend.text) + ')' : '') + '.']))
    else if (why) n.appendChild(el('p', { class: 'va-note', 'data-va-why': '1', text: '점수를 고칠 수 없어요 — ' + why }))
    else if (S.vaEdit[key]) n.appendChild(editor(key, v))
    else n.appendChild(el('button', { type: 'button', class: 'btn sm', 'data-va-open': key, onclick: () => { S.vaEdit[key] = { s: Object.assign({}, (v && v.s) || {}) }; refresh(key) } }, v && v.s ? (v.side === PO ? '점수 고치기' : '점수 고치기 · 확정') : '점수 매기기'))
    const m = S.actMsg[key]
    if (m && m.kind === 'value' && (m.bad || busy)) n.appendChild(el('p', { class: 'act-msg' + (m.bad ? ' bad' : ''), role: 'status', text: m.text }))
    const last = h.eventsOf(key).filter((e) => e.kind === 'value').pop()
    if (last && !busy && ['bad', 'rej'].includes(h.evStatus(last))) n.appendChild(el('p', { class: 'act-msg bad', role: 'status', text: '마지막으로 보낸 점수 — ' + last.result }))
    if (v && v.log.length) {
      const d = el('details', { class: 'va-log' }, [el('summary', { text: '점수 이력 ' + v.log.length }), el('ul', null, v.log.slice().reverse().map((x) => el('li', { 'data-va-log': x.side }, [el('span', { class: 'faint num', text: fmtFull(x.at) }), ' ',
        el('b', { text: x.side === PO ? h.whoName(x.who) : 'AI' }), ' ', (x.from ? KEYS.map((k) => x.from[k]).join(' · ') + ' (BV ' + bvOf(x.from) + ')' : '점수 없음') + ' → ' + (x.to ? KEYS.map((k) => x.to[k]).join(' · ') + ' (BV ' + bvOf(x.to) + ')' : '?')])))])
      d.open = !!S.vaLog[key]
      d.addEventListener('toggle', () => { S.vaLog[key] = d.open })
      n.appendChild(d)
    }
  }
  function refresh(key) {
    document.querySelectorAll('.va-box[data-va-box]').forEach((n) => {
      const k = n.getAttribute('data-va-box')
      if (key && k !== key) return
      const a = n.contains(document.activeElement) ? document.activeElement : null, sel = a && ['data-va-pick', 'data-va-save', 'data-va-open'].map((x) => a.hasAttribute(x) && '[' + x + '="' + a.getAttribute(x) + '"]').find(Boolean)
      fill(n, k)
      const to = a && (sel && n.querySelector(sel) || n.querySelector('.va-fib [tabindex="0"]') || n.querySelector('[data-va-open]')) // 다시 그려도 자판으로 있던 자리
      if (to && !to.disabled) to.focus({ preventScroll: true })
    })
  }

  /* ── 통계 맨 앞: 가치 창출 ── */
  const found = (x) => S.q.toLowerCase().split(/\s+/).filter(Boolean).every((w) => [x.key, x.title, x.type, x.stage].join('\n').toLowerCase().includes(w))
  function visible() {
    const req = {}
    if (S.requester) (S.stats || []).forEach((e) => { req[e.key] = e.requester })
    return (S.values || []).filter((v) => (!S.repo || v.repo === S.repo) && h.typeOk(v.type) && (!S.requester || req[v.key] === S.requester) && found(v))
  }
  function tipper(box) {
    const tip = el('div', { class: 'tp-tip', role: 'status', hidden: true })
    return { tip, show: (cx, W, kids) => { add(clear(tip), kids); tip.hidden = false; const w = box.clientWidth || W, tw = tip.offsetWidth || 150; tip.style.left = Math.max(0, Math.min(w - tw, cx * w / W - tw / 2)) + 'px' }, hide: () => { tip.hidden = true } }
  }
  function frame(box, label, top, Ht) {
    const W = Math.max(240, box.clientWidth || 480), L = 40, R = 6, T = 20, B = 24, ph = Ht - T - B, y0 = T + ph
    const s = svgEl('svg', { viewBox: '0 0 ' + W + ' ' + Ht, width: W, height: Ht, role: 'group', 'aria-label': label })
    ;[0, top / 2, top].forEach((v) => {
      const y = y0 - v / top * ph
      s.appendChild(svgEl('line', { class: v ? 'grid' : 'base', x1: L, x2: W - R, y1: y, y2: y }))
      const t = svgEl('text', { class: 'tick num', x: L - 6, y: y + 4, 'text-anchor': 'end' }); t.textContent = v.toLocaleString('ko-KR'); s.appendChild(t)
    })
    return { s, W, L, R, T, ph, y0, pw: W - L - R }
  }
  // rows: [{ id, name(풍선), x(축 글), bv, n }]
  function columns(box, rows, label) {
    clear(box)
    const top = niceMax(Math.max(0, ...rows.map((r) => r.bv))), f = frame(box, label, top, 190), band = f.pw / rows.length, bw = Math.min(24, band * 0.62), t = tipper(box)
    const step = Math.ceil(rows.length * 34 / f.pw)
    rows.forEach((r, i) => {
      const x0 = f.L + band * i, cx = x0 + band / 2, last = i === rows.length - 1, ht = r.bv ? Math.max(2, r.bv / top * f.ph) : 0
      const g = svgEl('g', { class: 'tp-band' + (last ? ' is-now' : '') + (S.vaSel === r.id ? ' is-on' : ''), tabindex: '0', role: 'button', 'data-va-band': r.id, 'aria-label': r.name + ': 창출한 가치 ' + r.bv + ', change ' + r.n + '건 — 눌러서 목록' })
      g.appendChild(svgEl('rect', { class: 'tp-hit', x: x0, y: f.T - 12, width: band, height: f.ph + 36 }))
      if (ht) g.appendChild(svgEl('path', { class: 'tp-impl', d: colPath(cx - bw / 2, f.y0, bw, ht) }))
      if (last) { const c = svgEl('text', { class: 'cap num', x: cx, y: f.y0 - ht - 5, 'text-anchor': 'middle' }); c.textContent = String(r.bv); g.appendChild(c) }
      if ((rows.length - 1 - i) % step === 0) { const xl = svgEl('text', { class: 'xl num', x: cx, y: f.y0 + 16, 'text-anchor': 'middle' }); xl.textContent = r.x; g.appendChild(xl) }
      const show = () => t.show(cx, f.W, [el('div', { class: 'tp-tip-h', text: r.name }), el('div', { class: 'tp-tip-r' }, [el('b', { class: 'num', text: String(r.bv) }), ' 창출한 가치']), el('div', { class: 'tp-tip-x', text: '끝난 change ' + r.n + '건' })])
      ;[['pointerenter', show], ['pointerleave', t.hide], ['focus', show], ['blur', t.hide], ['click', () => select(r.id)]].forEach((x) => g.addEventListener(x[0], x[1]))
      g.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); select(r.id) } })
      f.s.appendChild(g)
    })
    add(box, [f.s, t.tip])
  }
  function curve(box, weeks, total) {
    clear(box)
    const top = niceMax(total), f = frame(box, '누적 창출 가치 곡선 — 지금 ' + total, top, 190), t = tipper(box), n = weeks.length
    const X = (i) => (n === 1 ? f.L + f.pw : f.L + f.pw * i / (n - 1)), Y = (v) => f.y0 - v / top * f.ph
    const pts = weeks.map((w, i) => X(i) + ',' + Y(w.sum))
    f.s.appendChild(svgEl('path', { class: 'va-area', d: 'M' + X(0) + ',' + f.y0 + 'L' + pts.join('L') + 'L' + X(n - 1) + ',' + f.y0 + 'Z' }))
    f.s.appendChild(svgEl('path', { class: 'va-line', d: 'M' + pts.join('L') }))
    const step = Math.max(1, Math.ceil(n * 40 / f.pw))
    weeks.forEach((w, i) => { if ((n - 1 - i) % step) return; const x = svgEl('text', { class: 'xl num', x: X(i), y: f.y0 + 16, 'text-anchor': i === n - 1 ? 'end' : i ? 'middle' : 'start' }); x.textContent = fmtMD(w.from); f.s.appendChild(x) })
    const cross = svgEl('line', { class: 'va-cross', y1: f.T, y2: f.y0, visibility: 'hidden' }), dot = svgEl('circle', { class: 'va-dotp', r: 4.5, cx: X(n - 1), cy: Y(total) })
    const cap = svgEl('text', { class: 'cap num', x: X(n - 1), y: Y(total) - 9, 'text-anchor': 'end' }); cap.textContent = total.toLocaleString('ko-KR')
    const hit = svgEl('rect', { class: 'tp-hit', x: f.L, y: 0, width: f.pw, height: 190, tabindex: '0', role: 'img', 'aria-label': '왼쪽 · 오른쪽 화살표로 주마다 보기' })
    let at = n - 1
    const show = (i) => {
      at = Math.max(0, Math.min(n - 1, i)); const w = weeks[at]
      cross.setAttribute('x1', X(at)); cross.setAttribute('x2', X(at)); cross.setAttribute('visibility', 'visible'); dot.setAttribute('cx', X(at)); dot.setAttribute('cy', Y(w.sum))
      t.show(X(at), f.W, [el('div', { class: 'tp-tip-h', text: weekName(w) + '까지' }), el('div', { class: 'tp-tip-r' }, [el('b', { class: 'num', text: w.sum.toLocaleString('ko-KR') }), ' 누적 가치']), el('div', { class: 'tp-tip-x', text: '그 주에 +' + w.bv })])
    }
    const hide = () => { t.hide(); cross.setAttribute('visibility', 'hidden'); dot.setAttribute('cx', X(n - 1)); dot.setAttribute('cy', Y(total)) }
    hit.addEventListener('pointermove', (e) => { const r = f.s.getBoundingClientRect(); show(Math.round(((e.clientX - r.left) * f.W / r.width - f.L) / f.pw * (n - 1))) })
    hit.addEventListener('pointerleave', hide); hit.addEventListener('focus', () => show(at)); hit.addEventListener('blur', hide)
    hit.addEventListener('keydown', (e) => { const d = e.key === 'ArrowLeft' ? -1 : e.key === 'ArrowRight' ? 1 : 0; if (d) { e.preventDefault(); show(at + d) } })
    add(f.s, [cross, dot, cap, hit])
    add(box, [f.s, t.tip])
  }
  const weekName = (w) => fmtMD(w.from) + ' ~ ' + fmtMD(w.to - 1)
  const ymOf = (m) => [Math.floor(m / 12), m % 12 + 1]
  function bars(box, rows, total, empty) {
    clear(box)
    if (!rows.length) { box.appendChild(el('div', { class: 'empty', text: empty })); return }
    const max = Math.max(...rows.map((r) => r.bv))
    rows.forEach((r) => box.appendChild(el('div', { class: 'hbar' + (r.dim ? ' va-dim' : ''), 'data-name': r.name, title: r.name + ' — 가치 ' + fmt1(r.bv) + ' · change ' + r.n + '건' }, [el('span', { class: 'hbar-name', text: r.name }),
      el('span', { class: 'hbar-track', 'aria-hidden': 'true' }, el('i', { class: r.cls || 'c-blue', style: 'width:' + (max ? r.bv / max * 100 : 0) + '%' })),
      el('span', { class: 'hbar-val' }, [el('b', { class: 'num', text: fmt1(r.bv) }), el('span', { class: 'x', text: ' · ' + (total ? Math.round(r.bv / total * 100) : 0) + '%' + (r.x == null ? ' · ' + r.n + '건' : r.x) })])])))
  }
  function render() {
    const card = $('vaCard')
    card.hidden = !on()
    if (card.hidden) return
    const o = S.vaSum = sums(visible(), Date.now()), f = [S.repo ? '저장소 ' + S.repo : '', S.type ? '유형 ' + S.type : '', S.requester ? '요청자 ' + S.requester : '', S.q.trim() ? '찾기 「' + S.q.trim() + '」' : ''].filter(Boolean)
    $('vaSub').textContent = '끝난(종료) change 의 BV 를 끝난 때에 더함 — 버림은 뺌 · 한국 시각 · 주는 월요일부터 · ' + (f.length ? f.join(' · ') + ' 만' : '모든 저장소')
    const diff = o.week.bv - o.lastSame
    const tile = (id, label, value, sub, cls) => el('button', { type: 'button', class: 'va-tile' + (cls || '') + (S.vaSel === id ? ' is-on' : ''), 'data-va-tile': id, 'aria-pressed': String(S.vaSel === id), title: '눌러서 change 목록', onclick: () => select(id) },
      [el('span', { class: 'va-tl', text: label }), el('b', { class: 'va-tv num', text: value }), el('span', { class: 'va-ts', text: sub })])
    const w0 = 'w' + o.week.from
    add(clear($('vaKpi')), [tile(w0, '이번 주 창출 가치', o.week.bv.toLocaleString('ko-KR'), '끝난 change ' + o.week.n + '건 · ' + fmtMD(o.week.from) + '부터', ' is-hero'),
      tile('w' + (o.week.from - WEEK), '지난주 대비', (diff > 0 ? '+' : diff < 0 ? '−' : '±') + Math.abs(diff).toLocaleString('ko-KR'), '지난주 같은 때까지 ' + o.lastSame + ' · 지난주 전체 ' + o.lastWeek),
      tile('done', '누적 창출 가치', o.total.toLocaleString('ko-KR'), '끝난 change ' + o.done.length + '건'),
      tile('plan', '예정 가치', o.planned.toLocaleString('ko-KR'), '진행 중 ' + o.plan.length + '건 — 끝나면 창출한 가치로')])
    const scored = {}
    ;(S.values || []).forEach((v) => { if (v.s) scored[v.key] = 1 })
    const none = h.statsAll().filter((e) => e.stage === DONE && !scored[e.key] && found(e)).length
    const nn = $('vaNone')
    nn.hidden = !none
    nn.textContent = none ? '아직 점수가 없는 끝난 change ' + none + '건은 이 숫자에 들어 있지 않아요.' : ''
    const wk = o.weeks.slice(-12)
    while (wk.length < 6) { const w = wk[0].from - WEEK; wk.unshift({ from: w, to: w + WEEK, bv: 0, n: 0 }) }
    columns($('vaWeek'), wk.map((w) => ({ id: 'w' + w.from, name: weekName(w), x: fmtMD(w.from), bv: w.bv, n: w.n })), '주별 창출 가치')
    const mo = o.months.slice(-12)
    while (mo.length < 4) mo.unshift({ m: mo[0].m - 1, bv: 0, n: 0 })
    columns($('vaMonth'), mo.map((m) => ({ id: 'm' + m.m, name: ymOf(m.m)[0] + '년 ' + ymOf(m.m)[1] + '월', x: ymOf(m.m)[1] + '월', bv: m.bv, n: m.n })), '월별 창출 가치')
    if (o.total) curve($('vaCurve'), o.weeks.length > 1 ? o.weeks : [{ from: o.week.from - WEEK, to: o.week.from, bv: 0, sum: o.undated }].concat(o.weeks), o.total)
    else add(clear($('vaCurve')), el('div', { class: 'empty', text: '점수가 있는 끝난 change 가 없습니다.' }))
    // 세 항목 구성 — 한 줄 쌓은 막대 + 항목마다 숫자
    add(clear($('vaMix')), o.total ? [el('div', { class: 'va-stack', role: 'img', 'aria-label': ITEMS.map((x) => x[1] + ' ' + o.items[x[0]]).join(', ') }, ITEMS.map((x) => el('i', { class: 'is-' + x[0], style: 'flex-grow:' + o.items[x[0]], title: x[1] + ' ' + o.items[x[0]] }))),
      el('ul', { class: 'va-mixl' }, ITEMS.map((x) => el('li', { 'data-va-mix': x[0] }, [el('i', { class: 'va-dot is-' + x[0] }), x[1], el('b', { class: 'num', text: o.items[x[0]].toLocaleString('ko-KR') }), el('span', { class: 'faint', text: Math.round(o.items[x[0]] / o.total * 100) + '%' })])))]
      : el('div', { class: 'empty', text: '점수가 있는 끝난 change 가 없습니다.' }))
    const desc = (m) => Object.values(m).sort((a, b) => (a.name === NOBODY) - (b.name === NOBODY) || b.bv - a.bv || a.name.localeCompare(b.name, 'ko'))
    bars($('vaRepo'), desc(o.repos), o.total, '아직 없습니다.')
    bars($('vaSide'), [PO, AI].filter((k) => o.sides[k]).map((k) => Object.assign(o.sides[k], { name: sideKo(k), cls: k === PO ? 'va-by-po' : 'va-by-ai' })), o.total, '아직 없습니다.')
    bars($('vaPeople'), desc(o.people).map((x) => Object.assign(x, x.name === NOBODY ? { cls: 'va-gray', dim: true } : {})), o.total, '아직 없습니다.')
    $('vaPeopleSum').textContent = o.total ? '모두 더하면 ' + fmt1(Object.values(o.people).reduce((a, x) => a + x.bv, 0)) + ' = 누적 창출 가치' : ''
    table($('vaTable'), o)
    list(o)
  }
  function table(t, o) {
    const ws = o.weeks.slice(-12).reverse()
    add(clear(t), [el('thead', null, el('tr', null, ['주', '창출한 가치', '끝난 change', '누적'].map((x) => el('th', { scope: 'col', text: x })))),
      el('tbody', null, ws.map((w) => el('tr', { 'data-va-row': String(w.from) }, [el('th', { scope: 'row', text: weekName(w) }), el('td', { class: 'num', text: String(w.bv) }), el('td', { class: 'num', text: String(w.n) }), el('td', { class: 'num', text: w.sum.toLocaleString('ko-KR') })])))])
  }
  function select(id) {
    S.vaSel = S.vaSel === id ? '' : id
    render()
    if (S.vaSel) { try { $('vaList').scrollIntoView({ block: 'nearest', behavior: 'smooth' }) } catch (e) { /* 없음 */ } }
  }
  function list(o) {
    const n = clear($('vaList')), id = S.vaSel || ''
    n.hidden = !id
    if (!id) return
    let rows = o.done, name = '누적 창출 가치'
    if (id === 'plan') { rows = o.plan; name = '예정 가치' }
    else if (id[0] === 'w') { const a = +id.slice(1); rows = o.done.filter((v) => v.endedAt >= a && v.endedAt < a + WEEK); name = weekName({ from: a, to: a + WEEK }) }
    else if (id[0] === 'm') { const m = +id.slice(1); rows = o.done.filter((v) => { const k = kst(v.endedAt); return k.getUTCFullYear() * 12 + k.getUTCMonth() === m }); name = ymOf(m)[0] + '년 ' + ymOf(m)[1] + '월' }
    rows = rows.slice().sort((a, b) => b.bv - a.bv || (b.endedAt || 0) - (a.endedAt || 0))
    add(n, el('div', { class: 'va-lh' }, [el('h3', null, name + ' — change ' + rows.length + '건 · BV ' + rows.reduce((a, v) => a + v.bv, 0)), el('button', { type: 'button', class: 'btn sm', 'data-va-close': '1', onclick: () => select(id) }, '목록 닫기')]))
    if (!rows.length) { n.appendChild(el('div', { class: 'empty', text: '이 기간에 끝난 change 가 없습니다.' })); return }
    const lim = S.vaAll === id ? rows.length : 20
    rows.slice(0, lim).forEach((v) => {
      const line = [el('b', { class: 'va-lb num', text: String(v.bv) }), el('span', { class: 'va-lm' }, [el('span', { class: 'va-lt', text: v.title }), el('span', { class: 'va-lk', text: v.key + ' · ' + parts(v.s) + (Object.keys(v.people).length ? ' · ' + Object.keys(v.people).join(', ') : ' · ' + NOBODY) })]), sideTag(v.side)]
      if (h.findChange(v.key)) { n.appendChild(el('button', { type: 'button', class: 'va-li', 'data-va-item': v.key, onclick: (e) => h.openDetail(v.key, e.currentTarget) }, line)); return }
      // 보드에서 빠진 change(끝난 지 30일 지남) — 그 자리에서 펼쳐 보고 고친다
      const d = el('details', { class: 'va-off', 'data-va-item': v.key }, el('summary', { class: 'va-li' }, line))
      const openIt = () => { if (d.open && !d.querySelector('.va-box')) d.appendChild(box(v.key)); if (d.open) S.vaOpen[v.key] = 1; else delete S.vaOpen[v.key] }
      if (S.vaOpen[v.key]) { d.open = true; openIt() }
      d.addEventListener('toggle', openIt)
      n.appendChild(d)
    })
    if (rows.length > lim) n.appendChild(el('button', { type: 'button', class: 'btn sm', 'data-va-more': '1', onclick: () => { S.vaAll = id; render() } }, '나머지 ' + (rows.length - lim) + '건 더 보기'))
  }
  S.vaEdit = {}; S.vaLog = {}; S.vaSim = {}; S.vaOpen = {}; S.vaSel = ''; S.vaAll = ''; S.values = null; S.valueOf = {}
  // 받은 사건의 글(`user=8 time=3 risk=5`) → 사람이 읽는 말
  const say = (t) => { const m = /^user=(\d+) time=(\d+) risk=(\d+)$/.exec(str(t)); return m ? ITEMS.map((x, i) => x[2] + ' ' + m[i + 1]).join(' · ') : str(t) }
  return { say, COLS, FIB, norm, apply, on, get, sums, share, pill, short, box, refresh, render }
}
