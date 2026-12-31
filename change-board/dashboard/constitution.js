/* (v1.35 spec-kit-constitution) 세 가지를 그린다. app.js 가 도우미를 넘겨 부른다(window.CB_CONSTITUTION(h)).
   1. 「컨스티튜션」 칸 — 저장소마다 모든 변경이 지키는 원칙 · 고친 이력(시트 「컨스티튜션」). 원칙마다 의견은 「새 요청」 창을 채워 연다(지금의 요청 길).
   2. 카드와 자세히의 「시작하기 전에 확인한 것」 — 가정 · 모르는 것 · 찾은 것(시트 「구현 전 확인」 칸). 가정마다 의견은 지금의 피드백 글 칸을 채워 연다.
   (v1.36) 그 아래 「앞선 설계와 이어진 작업」 — 앞선 change 의 그때 설계와 이번 판단(시트 「기존 설계」 칸) · 영향받는 스펙 · 같은 이슈 · 이 설계를 이어 간 change.
   3. Spec Kit 꼴 스펙 문서를 읽기 좋게 — 절 이름의 한국어 풀이 · 우선순위 · Given/When/Then · 먼저 볼 것(가정).
   원천은 저장소의 파일이고 여기서는 고치지 않는다. */
window.CB_CONSTITUTION = function (h) {
  'use strict'
  const { S, $, el, clear, svgIcon } = h
  const str = (v) => String(v == null ? '' : v).trim()
  const COLS = ['저장소', '상태', '버전', '확정한 날', '고친 날', '바탕', '둔 곳', '소개', '원칙', '고친 이력', '꼴 문제']
  const PIC = 'M5 4h11l3 3v13H5zM9 10h7M9 14h7M9 18h4'
  const A = { rows: null, sig: '', repo: '' }
  const json = (v, d) => { try { const x = JSON.parse(v || ''); return x == null ? d : x } catch (e) { return d } }
  const list = (v) => (Array.isArray(v) ? v : [])

  /* ── 1. 컨스티튜션 칸 ── */
  function norm(g) {
    if (!str(g['저장소'])) return null
    return { repo: str(g['저장소']), state: str(g['상태']) || '없음', version: str(g['버전']), confirmed: str(g['확정한 날']), edited: str(g['고친 날']), base: str(g['바탕']), where: str(g['둔 곳']),
      intro: str(g['소개']), rules: list(json(g['원칙'], [])), log: list(json(g['고친 이력'], [])), bad: str(g['꼴 문제']) }
  }
  const on = () => !!(A.rows && A.rows.some((r) => r.rules.length))
  const row = (repo) => (A.rows || []).find((r) => r.repo === repo)
  function apply(rows) {
    A.rows = rows
    if (on()) ensureDom()
    if ($('spTab-rules')) $('spTab-rules').hidden = !on()
    if (!on()) return
    if (!row(A.repo)) { let q = ''; try { q = new URLSearchParams(location.search).get('cr') || '' } catch (e) { /* 없음 */ } A.repo = row(q) ? q : (A.rows.find((r) => r.rules.length) || A.rows[0]).repo }
    const sig = JSON.stringify(rows)
    if (sig !== A.sig) { A.sig = sig; if (S.space === 'rules') render() }
  }
  function toUrl() {
    try { const u = new URL(location.href); if (S.space === 'rules' && A.repo) u.searchParams.set('cr', A.repo); else u.searchParams.delete('cr'); history.replaceState(null, '', u.pathname + u.search + u.hash) } catch (e) { /* 없음 */ }
  }
  function ensureDom() {
    if ($('rulesView')) return
    const tab = el('button', { type: 'button', class: 'sp', role: 'tab', id: 'spTab-rules', 'data-space': 'rules', 'aria-selected': 'false', 'aria-controls': 'rulesView', tabindex: '-1' }, [svgIcon(PIC), '컨스티튜션'])
    h.putTab(tab)
    $('qaView').after(el('section', { class: 'qv ru', id: 'rulesView', 'aria-labelledby': 'ruTitle', role: 'tabpanel', hidden: true }, [
      el('div', { class: 'qv-head' }, [el('h2', { id: 'ruTitle', text: '컨스티튜션' }), el('span', { class: 'faint small', text: '저장소마다 모든 변경이 지키는 원칙이에요. 만들기 전과 검수 전에 하나씩 견줘 봐요.' })]),
      el('div', { class: 'lv-chips', id: 'ruRepos', role: 'group', 'aria-label': '저장소' }),
      el('div', { id: 'ruBody' })]))
  }
  const pick = (repo) => { A.repo = repo; render() }
  // (v1.42) 스펙에서 원칙으로 — from 은 「뒤로」가 돌아갈 자리
  const rulesFor = (repo) => { const r = row(repo), b = r && r.base && row(r.base); return r ? (b ? b.rules : []).concat(r.rules) : [] }
  function go(repo, id, from) {
    A.repo = repo; h.show('rules'); A.ret = from; render()
    const n = document.querySelector('#ruBody [data-ru-rule="' + CSS.escape(id) + '"]')
    if (!n) return
    const d = n.closest('details'); if (d) d.open = true
    n.classList.add('flash'); n.tabIndex = -1; n.focus({ preventScroll: true }); n.scrollIntoView({ block: 'center' })
  }
  const stateTag = (r) => el('span', { class: 'pill ru-st' + (r.state === '확정' ? ' good' : r.state === '초안' ? ' ru-draft' : ''), 'data-ru-state': r.state, text: r.state + (r.version ? ' ' + r.version : '') })
  function opinion(r, p) {
    const text = '컨스티튜션(' + r.repo + ') ' + (p ? p.id + ' 「' + p.name + '」에 대한 의견: ' : '에 더할 원칙: ')
    const why = h.newWhy()
    return el('button', { type: 'button', class: 'btn sm', 'data-ru-say': p ? p.id : 'new', disabled: !!why, title: why || null, onclick: (e) => h.openNew(e.currentTarget, { repo: r.repo, text }) }, p ? '의견 보내기' : '원칙 제안하기')
  }
  function rule(r, p, mine) {
    return el('li', { class: 'ru-rule', 'data-ru-rule': p.id }, [
      el('div', { class: 'ru-head' }, [el('span', { class: 'ru-id mono', text: p.id }), el('h3', { text: p.name }), mine ? opinion(r, p) : null]),
      h.mdBox(p.rule, 'md ru-text'),
      el('p', { class: 'ru-why' }, [el('b', { text: '까닭 ' }), p.why]),
      h.ruleBox(A.repo, p.id),
      el('details', { class: 'ru-more' }, [el('summary', { text: '확인하는 방법 · 출처' }), h.mdBox('**확인** ' + p.check + '\n\n**출처** ' + p.source, 'md')])])
  }
  function render() {
    if (!$('rulesView') || !on()) return
    const rs = clear($('ruRepos'))
    A.rows.forEach((r) => rs.appendChild(el('button', { type: 'button', class: 'lv-chip', 'aria-pressed': String(r.repo === A.repo), 'data-ru-repo': r.repo, onclick: () => pick(r.repo) },
      [r.repo, el('span', { class: 'ru-n' + (r.rules.length ? '' : ' none'), text: r.rules.length ? String(r.rules.length) : '없음' })])))
    toUrl()
    const box = clear($('ruBody')), r = row(A.repo)
    if (!r) return
    if (A.ret) box.appendChild(el('p', { class: 'ru-back' }, el('button', { type: 'button', class: 'btn sm', 'data-ru-back': '1', onclick: () => { const f = A.ret; A.ret = null; f() } }, '← 보던 스펙으로')))
    if (!r.rules.length) { box.appendChild(el('div', { class: 'ru-empty', 'data-ru-none': r.repo }, [el('p', { text: r.bad ? '컨스티튜션을 읽지 못했어요 — ' + r.bad : '이 저장소에는 아직 컨스티튜션이 없어요. 그동안은 원칙을 견주지 않고 지나가요.' }), opinion(r)])); return }
    const base = r.base && row(r.base)
    box.appendChild(el('div', { class: 'ru-top' }, [
      el('div', { class: 'ru-line' }, [stateTag(r), el('span', { class: 'faint small', text: ['고친 날 ' + (r.edited || '모름'), r.confirmed ? '확정한 날 ' + r.confirmed : '', r.where].filter(Boolean).join(' · ') })]),
      r.intro ? h.mdBox(r.intro, 'md ru-intro') : null,
      r.state !== '확정' ? el('p', { class: 'ru-note', 'data-ru-note': '1', text: '아직 초안이에요. 어긋나도 알리기만 하고 검수 요청을 막지 않아요. PO 가 확정하면 그때부터 지켜야 해요.' }) : null,
      r.bad ? el('p', { class: 'ru-note bad', text: '꼴을 고쳐야 해요 — ' + r.bad }) : null]))
    if (base && base.rules.length) {
      box.appendChild(el('details', { class: 'ru-base', 'data-ru-base': base.repo }, [
        el('summary', null, [el('b', { text: base.repo + ' 의 원칙 ' + base.rules.length + '개를 이어받아요' }), ' ', stateTag(base)]),
        el('ol', { class: 'ru-list' }, base.rules.map((p) => rule(base, p, false))),
        el('button', { type: 'button', class: 'btn sm', onclick: () => pick(base.repo) }, base.repo + ' 에서 의견 보내기')]))
    }
    box.appendChild(el('ol', { class: 'ru-list' }, r.rules.map((p) => rule(r, p, true))))
    box.appendChild(el('div', { class: 'ru-foot' }, [opinion(r), el('span', { class: 'faint small', text: '의견은 새 요청으로 가고, 원칙은 그 저장소의 변경 하나로 고쳐요.' })]))
    if (r.log.length) {
      box.appendChild(el('h3', { class: 'ru-h', text: '고친 이력' }))
      box.appendChild(el('ol', { class: 'ru-log', 'data-ru-log': r.repo }, r.log.map((x) => el('li', null, [
        el('b', { class: 'mono', text: x.version }), el('span', { class: 'faint small', text: x.date }), el('span', null, [x.what, el('span', { class: 'ru-logwhy', text: x.why })])]))))
    }
  }

  /* ── 2. 시작하기 전에 확인한 것 ── */
  const FOUND = { conflict: ['충돌', 'bad'], principle: ['원칙에 어긋남', 'bad'], changes: ['바꾸는 약속', 'wait'], overlap: ['겹치는 일', 'wait'], exists: ['이미 있음', 'good'] }
  // 스냅숏은 사전 그대로, 시트 칸은 첫 줄 = 사람이 읽는 한 줄 · 다음 줄 = JSON
  function parseCheck(v) {
    const o = v && typeof v === 'object' ? v : json(String(v || '').split('\n').slice(1).join('\n'), null)
    if (!o || typeof o !== 'object') return null
    return { state: str(o.state), at: str(o.at), summary: str(o.summary), from: o.from === 'spec' ? 'spec' : 'check', asked: list(o.asked),
      assumptions: list(o.assumptions).map((x) => ({ id: str(x.id), text: str(x.text), hard: x.hard === true, spec: str(x.spec) })).filter((x) => x.text),
      clarify: list(o.clarify).map((x) => ({ q: str(x.q), start: str(x.start), spec: str(x.spec) })).filter((x) => x.q),
      findings: list(o.findings).map((x) => ({ kind: str(x.kind), about: str(x.about), why: str(x.why) })).filter((x) => FOUND[x.kind]) }
  }
  function pill(c) {
    const k = c.check
    if (!k || h.ended(c)) return null
    const ask = k.state.startsWith('물을 것'), fail = k.state === '확인하지 못함', n = k.assumptions.length, m = k.clarify.length
    if (!ask && !fail && !n && !m) return null
    return el('span', { class: 'pill ck-pill' + (ask ? ' bad' : fail ? ' dirty' : ''), 'data-ck': k.state || 'spec', title: k.summary || '시작하기 전에 확인한 것' },
      ask ? '확인: ' + k.state : fail ? '확인하지 못함' : ['가정 ' + n, m ? '모르는 것 ' + m : ''].filter((x) => x && !/ 0$/.test(x)).join(' · '))
  }
  function sayBtn(c, prefix, id) {
    const why = h.fbWhy(c)
    return why ? null : el('button', { type: 'button', class: 'btn sm ck-say', 'data-ck-say': id, onclick: () => h.feedback(c, prefix) }, '아니에요')
  }

  /* ── (v1.36) 앞선 설계와 이어진 작업 ── */
  const VERDICT = { replace: ['바꿈', 'bad'], extend: ['넓힘', 'wait'], keep: ['이어 씀', 'good'], missed: ['조사하지 않음', 'dirty'], unrelated: ['관련 없음', ''], '': ['앞선 change', ''] }
  const PARTS = [['then', '그때 정한 것'], ['dropped', '버린 안'], ['now', '이번에는'], ['reason', '그때 까닭은 지금도 맞나']]
  function parsePrior(v) {
    const o = v && typeof v === 'object' ? v : json(String(v || '').split('\n').slice(1).join('\n'), null)
    if (!o || typeof o !== 'object') return null
    const origins = {}
    Object.entries(o.origins && typeof o.origins === 'object' ? o.origins : {}).forEach(([cap, m]) => { origins[cap] = {}; Object.entries(m || {}).forEach(([k, n]) => { origins[cap][k] = list(n).map(str).filter(Boolean) }) })
    return { state: str(o.state), hold: !!o.hold, at: str(o.at), summary: str(o.summary), again: str(o.again), from: str(o.from), more: +o.more || 0, origins,
      specs: list(o.specs).map((x) => ({ spec: str(x.spec), item: str(x.item), why: str(x.why) })).filter((x) => x.spec),
      prior: list(o.prior).map((x) => ({ verdict: VERDICT[x.verdict] ? x.verdict : '', repo: str(x.repo), path: str(x.path), name: str(x.name), key: str(x.key), date: str(x.date), section: str(x.section),
        then: str(x.then), dropped: str(x.dropped), now: str(x.now), reason: str(x.reason) })).filter((x) => x.name) }
  }
  const related = (p) => p.prior.filter((x) => x.verdict !== 'unrelated')
  // 거꾸로: 이 change 의 설계를 이어 간 change — 다른 카드의 「기존 설계」에서 센다(따로 적어 두지 않는다)
  const nextOf = (key) => S.changes.filter((x) => x.key !== key && x.prior).map((x) => [x, related(x.prior).find((p) => p.key === key)]).filter((x) => x[1])
  function priorPill(c) {
    const p = c.prior
    if (!p || h.ended(c)) return null
    const n = related(p).length + p.more, bad = p.state === '조사하지 못함'
    if (!n && !bad) return null
    return el('span', { class: 'pill pr-pill' + (bad ? ' dirty' : ''), 'data-pr-pill': p.state || 'specs', title: p.again ? '왜 다시 나타났나 — ' + p.again : p.summary || '영향받는 요구사항을 만들고 고친 change — 눌러서 그때 설계 읽기' },
      bad ? '기존 설계 조사 못 함' : p.from === 'specs' ? '앞선 change ' + n : '앞선 설계 ' + n)
  }
  const goBtn = (key, label, attr) => (h.findChange(key) ? el('button', { type: 'button', class: 'wt-link', [attr || 'data-pr-open']: key, title: key + ' — 눌러서 이 change 보기', onclick: () => h.openDetail(key) }, label || h.titleOf(key))
    : el('span', { class: 'pr-name', title: key + ' — 끝난 지 30일이 지나 보드에 없는 change', text: label || key.split('/').slice(1).join('/') }))
  const specBtn = (c, cap) => (h.canSpec(c.repoShort) ? el('button', { type: 'button', class: 'wt-link', 'data-pr-spec': cap, title: '지금 스펙 읽기', onclick: () => h.openSpec(c.repoShort, cap) }, cap) : el('b', { class: 'mono', text: cap }))
  // 그때 설계 — 보드에 있는 change 면 그 문서, 아니면 이 change 와 함께 실어 온 사본(prior:<이름>), 그것도 없으면 저장소의 자리
  async function readThen(c, x) {
    const own = h.findChange(x.key)
    if (own) { const d = await h.loadDocs(own), hit = ['design', 'record', 'proposal'].map((k) => d.find((y) => y.id === k && y.body.trim())).find(Boolean); if (hit) return hit.body }
    const mine = (await h.loadDocs(c)).find((y) => y.id === 'prior:' + x.name)
    return mine ? mine.body : ''
  }
  function thenBox(c, x) {
    const d = el('details', { class: 'pr-doc', 'data-pr-doc': x.key }, [el('summary', null, ['그때 설계 읽기', x.section ? el('span', { class: 'faint', text: ' — ' + x.section }) : null])])
    d.addEventListener('toggle', () => {
      if (!d.open || d.children.length > 1) return
      const body = el('div', { class: 'pr-body', tabindex: '0', role: 'region', 'aria-label': x.name + ' 의 그때 설계' }, el('p', { class: 'doc-msg', text: '문서를 읽는 중…' }))
      d.appendChild(body)
      const where = () => { const gh = !x.repo && /^[\w.-]+\/[\w.-]+$/.test(c.repo); return el('p', { class: 'pr-path mono' }, gh ? el('a', { class: 'lnk', href: 'https://github.com/' + c.repo + '/blob/HEAD/' + x.path.split('/').map(encodeURIComponent).join('/'), target: '_blank', rel: 'noopener noreferrer', text: x.path }) : x.path) }
      readThen(c, x).then((text) => {
        clear(body)
        if (!text) { body.append(el('p', { class: 'doc-msg', text: '보드에 실어 오지 않은 문서예요. 저장소의 이 자리에 있어요.' }), where()); return }
        body.append(where(), h.mdBox(text.replace(/…\(잘림\)\s*$/, ''), 'md'))
        const same = (t) => t.replace(/[`*\s]/g, ''), at = x.section && [...body.querySelectorAll('h1, h2, h3, h4')].find((n) => same(n.textContent) === same(x.section))
        if (at) { at.classList.add('pr-hit'); body.scrollTop = at.offsetTop - body.offsetTop - 8 }
      }, (e) => { clear(body).append(el('p', { class: 'doc-msg bad', text: '문서를 읽지 못했어요 — ' + ((e && e.message) || e) }), where()) })
    })
    return d
  }
  function priorRow(c, x) {
    const parts = PARTS.filter((p) => x[p[0]])
    return el('li', { 'data-pr-row': x.key, 'data-pr-verdict': x.verdict }, [
      el('div', { class: 'pr-head' }, [el('span', { class: 'pill ' + VERDICT[x.verdict][1], text: VERDICT[x.verdict][0] }), goBtn(x.key), x.date ? el('span', { class: 'faint small num', text: x.date }) : null]),
      parts.length ? el('dl', { class: 'pr-parts' }, parts.flatMap(([k, ko]) => [el('dt', { text: ko }), el('dd', { text: x[k] })])) : null,
      thenBox(c, x)])
  }
  function priorBox(c) {
    const p = c.prior, next = nextOf(c.key), same = h.sameOf(c)
    if (!p && !next.length && !same) return null
    const rows = p ? p.prior.filter((x) => x.verdict !== 'unrelated') : [], off = p ? p.prior.filter((x) => x.verdict === 'unrelated') : []
    const fold = (label, items, attr) => (items.length ? el('details', { class: 'pr-fold', [attr]: String(items.length) }, [el('summary', { text: label }), el('ul', { class: 'pr-list' }, items)]) : null)
    const from = p && { design: '설계 문서의 「기존 설계와의 관계」', record: '설계 전 조사' + (p.at ? ' · ' + p.at : ''), specs: '고치는 요구사항에서 센 것' }[p.from]
    return el('div', { class: 'pr-box', 'data-pr-box': c.key }, [
      el('div', { class: 'sec-title', 'data-sec': '앞선 설계' }, ['앞선 설계와 이어진 작업', from ? el('span', { class: 'sec-note', text: from }) : null]),
      p && p.again ? el('div', { class: 'pr-again', 'data-pr-again': '1' }, [el('b', { text: '왜 다시 나타났나' }), el('p', { text: p.again })]) : null,
      same ? el('p', { class: 'pr-same', 'data-pr-same': '1' }, same) : null,
      p && (p.summary || p.state === '아직') ? el('p', { class: 'ck-sum' }, [p.state && !/^앞선 설계 \d/.test(p.state) ? el('b', { text: p.state + ' ' }) : null, p.summary || '스펙과 설계를 쓰기 전에 앞선 설계를 조사해요.']) : null,
      rows.length ? el('ul', { class: 'pr-list', 'data-pr-list': '1' }, rows.slice(0, 3).map((x) => priorRow(c, x))) : null,
      fold('앞선 설계 ' + (rows.length - 3) + '개 더 보기', rows.slice(3).map((x) => priorRow(c, x)), 'data-pr-rest'),
      p && p.more ? el('p', { class: 'faint small', text: '그 밖의 ' + p.more + '개는 ' + (p.from === 'design' ? 'design' : 'record') + ' 문서에 있어요.' }) : null,
      p ? fold('영향받는 요구사항 ' + p.specs.length + '개', p.specs.map((x) => el('li', { 'data-pr-item': x.spec }, [el('div', { class: 'pr-head' }, [specBtn(c, x.spec), el('span', { class: 'pr-req', text: x.item })]), x.why ? el('p', { class: 'pr-why', text: x.why }) : null])), 'data-pr-specs') : null,
      fold('읽었지만 관련 없는 것 ' + off.length + '개', off.map((x) => priorRow(c, x)), 'data-pr-off'),
      next.length ? el('div', { class: 'pr-next', 'data-pr-next': String(next.length) }, [el('h4', { class: 'ck-h', text: '이 설계를 이어 간 작업 ' + next.length + '개' }), el('ul', { class: 'pr-list' }, next.map(([x, y]) => el('li', null, el('div', { class: 'pr-head' }, [
        el('span', { class: 'pill ' + VERDICT[y.verdict][1], text: VERDICT[y.verdict][0] === '앞선 change' ? '고침' : VERDICT[y.verdict][0] }), goBtn(x.key), el('span', { class: 'faint small', text: x.stage })]))))]) : null,
    ])
  }
  // 스펙 문서의 항목 끝에 「온 곳」 — 본 스펙은 합치는 도구가 남긴 주석, 이 change 의 델타는 수집기가 센 것. 나머지 기계 주석은 감춘다
  const NOTE = /<!-- (?:온 곳: ([\w., -]+)|base:[0-9a-f]{8}|뺀 번호\(다시 쓰지 않음\): [^>]*?) -->/
  function fromTag(names, repo) { return el('span', { class: 'sk-from', 'data-sk-from': names.join(' ') }, ['온 곳 '].concat(names.flatMap((n, i) => [i ? ' · ' : '', goBtn(repo + '/' + n, n, 'data-sk-open')]))) }
  function notes(panel, c, cap) {
    const repo = (c && c.repoShort) || '', walk = document.createTreeWalker(panel, NodeFilter.SHOW_TEXT), hits = []
    while (walk.nextNode()) if (NOTE.test(walk.currentNode.nodeValue) && !walk.currentNode.parentNode.closest('code, pre')) hits.push(walk.currentNode)
    hits.forEach((n) => { let t = n, m; while ((m = NOTE.exec(t.nodeValue))) { const rest = t.splitText(m.index), tail = rest.splitText(m[0].length); rest.replaceWith(...(m[1] ? [fromTag(m[1].split(', '), repo)] : [])); t = tail } })
    const by = c && c.prior && c.prior.origins[cap]
    if (!by) return
    panel.querySelectorAll('h3, li > strong:first-child').forEach((n) => {
      const t = n.textContent.trim(), m = /^User Story (\d+)/.exec(t), key = m ? 'US' + m[1] : t.startsWith('Requirement: ') ? t.slice(13).trim() : (/^(?:FR|SC|EC|AS)-\d+/.exec(t) || [])[0]
      if (key && by[key]) (n.tagName === 'H3' ? n : n.parentNode).appendChild(fromTag(by[key], repo))
    })
  }
  // 접힌 「앞선 설계와 이어진 작업」 줄의 짧은 값
  function priorBrief(c) {
    const p = c.prior, n = p ? related(p).length + p.more : 0, next = nextOf(c.key).length, same = h.sameOf(c)
    if (!p && !next && !same) return null
    const words = [n ? '앞선 설계 ' + n : '', next ? '이은 작업 ' + next : ''].filter(Boolean).join(' · ')
    const flag = p && p.again ? '다시 생긴 문제' : same ? '같은 이슈' : ''
    return [flag ? el('span', { class: 'pill dirty', text: flag }) : null, words || (flag ? null : '조사 결과 있음')]
  }
  // spec 탭의 맨 앞 — 가정 → 모르는 것 → 찾은 것
  function box(c) {
    const k = c.check
    if (!k) return null
    const many = new Set(k.assumptions.concat(k.clarify).map((x) => x.spec).filter(Boolean)).size > 1
    const from = (x) => (many && x.spec ? el('span', { class: 'ck-spec mono', text: x.spec }) : null)
    const more = (rows, max) => (rows.length <= max ? rows : rows.slice(0, max).concat(el('li', { class: 'ck-more' }, el('details', null, [el('summary', { text: '가정 ' + (rows.length - max) + '개 더 보기' }), el('ul', { class: 'ck-list' }, rows.slice(max))]))))
    // (v1.36) 아래 「앞선 설계와 이어진 작업」과 「기다림」이 이미 말한 것은 되풀이하지 않는다
    const told = new Set((c.prior ? c.prior.specs.map((x) => x.spec) : []).concat(c.waits.map((w) => w.on)))
    const found = k.findings.filter((x) => !((x.kind === 'changes' || x.kind === 'overlap') && [...told].some((t) => x.about.split(/[\s,·]+/).includes(t))))
    return el('div', { class: 'ck-box', 'data-ck-box': c.key }, [
      el('div', { class: 'sec-title', 'data-sec': '확인' }, ['시작하기 전에 확인한 것', el('span', { class: 'sec-note', text: k.from === 'spec' ? '스펙의 Assumptions' : k.at ? k.at + ' · 구현 전 확인' : '구현 전 확인' })]),
      k.summary ? el('p', { class: 'ck-sum' }, [k.state ? el('b', { text: k.state + ' ' }) : null, k.summary]) : k.state === '아직' ? el('p', { class: 'ck-sum faint', text: '아직 확인하지 않았어요.' }) : null,
      k.assumptions.length ? [el('h4', { class: 'ck-h', text: '이렇게 여기고 만들어요' }), el('ul', { class: 'ck-list', 'data-ck-list': 'a' }, more(k.assumptions.map((x) => el('li', null, [
        el('span', { class: 'ck-id mono', text: x.id }), el('span', { class: 'ck-t' }, [h.mdBox(x.text, 'md ck-md'), x.hard ? el('span', { class: 'pill bad', text: '되돌리기 어려움' }) : null, from(x)]),
        h.ended(c) ? null : sayBtn(c, '가정 ' + x.id + (x.spec ? '(' + x.spec + ')' : '') + ' 「' + x.text + '」 — 그게 아니라 ', x.id)])), 6))] : null,
      k.clarify.length ? [el('h4', { class: 'ck-h', text: '아직 모르는 것' }), el('ul', { class: 'ck-list', 'data-ck-list': 'q' }, k.clarify.map((x) => el('li', null, [
        el('span', { class: 'ck-id', text: '?' }), el('span', { class: 'ck-t' }, [x.q, x.start ? el('span', { class: 'ck-start', text: '답이 올 때까지 — ' + x.start }) : null, from(x)]),
        h.ended(c) || h.fbWhy(c) ? null : el('button', { type: 'button', class: 'btn sm ck-say', onclick: () => h.feedback(c, '물음 「' + x.q + '」 — ') }, '답하기')])))] : null,
      found.length ? el('details', { class: 'ck-found', open: k.state.startsWith('물을 것') ? '' : null }, [el('summary', { text: '있는 것과 견준 결과 ' + found.length + '개' }), el('ul', { class: 'ck-list', 'data-ck-list': 'f' }, found.map((x) => el('li', null, [
        el('span', { class: 'pill ' + FOUND[x.kind][1], text: FOUND[x.kind][0] }), el('span', { class: 'ck-t' }, [el('b', { text: x.about }), ' ' + x.why])])))]) : null,
    ])
  }

  /* ── 3. Spec Kit 꼴 스펙 ── */
  const KO = { 'user scenarios & testing': '사용자 이야기와 확인', 'edge cases': '예외 상황', requirements: '요구사항', 'functional requirements': '기능 요구', 'key entities': '다루는 자료', 'success criteria': '성공 기준', 'measurable outcomes': '재는 결과', assumptions: '가정',
    'why this priority': '왜 먼저인가', 'independent test': '이것만 확인하는 방법', 'acceptance scenarios': '받아들이는 조건' }
  const gloss = (t) => KO[t.replace(/\*\(.*?\)\*|\(mandatory\)/g, '').replace(/[:：]\s*$/, '').trim().toLowerCase()]
  const isStory = (body) => /^##\s+User Scenarios & Testing/m.test(body)
  function spec(panel, body, c, cap) {
    if (isStory(body)) story(panel)
    notes(panel, c, cap)
  }
  function story(panel) {
    panel.classList.add('sk')
    const heads = [...panel.querySelectorAll('h1, h2, h3, h4')]
    heads.forEach((n) => {
      const t = n.textContent.trim(), ko = gloss(t), st = /^User Story (\d+)\s*[-–—]\s*(.*?)\s*(?:\(Priority:\s*(P\d)\))?\s*(\[(?:ADDED|MODIFIED|REMOVED)\])?$/.exec(t)
      if (st) {
        clear(n); n.classList.add('sk-story')
        ;[el('span', { class: 'sk-n', text: '이야기 ' + st[1] }), ' ' + st[2] + ' ', st[3] ? el('span', { class: 'pill sk-p ' + st[3].toLowerCase(), title: '우선순위 ' + st[3], text: st[3] }) : null, st[4] ? el('span', { class: 'pill wait', text: st[4].slice(1, -1) }) : null].forEach((x) => x && n.append(x))
      } else if (ko) n.appendChild(el('span', { class: 'sk-ko', text: ko }))
      else if (n.tagName === 'H1') n.textContent = t.replace(/^Feature Specification:\s*/, '')
    })
    panel.querySelectorAll('strong').forEach((n) => {
      const t = n.textContent.trim(), ko = gloss(t)
      if (ko) n.appendChild(el('span', { class: 'sk-ko', text: ko }))
      else if (/^(Given|When|Then|And)$/.test(t)) n.classList.add('sk-gwt', 'sk-' + t.toLowerCase())
      else if (/^(FR|SC|AS|EC)-\d+/.test(t)) n.classList.add('sk-id')
    })
    const mark = heads.find((n) => gloss(n.firstChild ? n.firstChild.textContent : '') === '가정'), open = panel.textContent.split('[NEEDS CLARIFICATION').length - 1
    if (mark) {
      const n = mark.nextElementSibling && /^[UO]L$/.test(mark.nextElementSibling.tagName) ? mark.nextElementSibling.children.length : 0
      panel.prepend(el('button', { type: 'button', class: 'btn sm sk-first', 'data-sk-first': '1', onclick: () => mark.scrollIntoView({ block: 'start', behavior: 'smooth' }) }, '먼저 볼 것: 가정 ' + n + '개' + (open ? ' · 모르는 것 ' + open + '개' : '')))
    }
  }
  return { COLS, norm, on, apply, render, go, ruleOf: (repo, id) => rulesFor(repo).find((p) => p.id === id), leave: () => { A.ret = null; toUrl() }, parseCheck, pill, priorBrief, box, parsePrior, priorPill, priorBox, spec, state: A }
}
