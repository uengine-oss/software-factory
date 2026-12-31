// (v1.42 spec-first-trace-to-code) 「스펙」 칸 — 저장소 → 업무 묶음 → 스펙 → 요구(시나리오) → 구현한 코드 · 시험. app.js 가 도우미를 넘겨 부른다(window.CB_SPECS(h)).
// 자료는 아키텍처와 같은 탭에서 읽는다(atlas.js 의 doc): specs · spec-<h>(본문) · trace(요구와 코드의 이음 — 적힌 사실) · groups(묶음 · 관련 원칙 · 추정 — 모델이 정한 것).
// 이음마다 어떻게 알았는지를 갈라 보인다: 번호 · 이름이 적힘 → AI 추정 → 같은 change 만 앎(함께 고친 여럿 가운데 어느 것인지는 모름). 코드를 찾지 못한 요구도 그대로 보인다.
(function () {
  'use strict'
  window.CB_SPECS = function (h) {
    const { S, $, el, add, clear, svgIcon, mdBox, rel, fmtFull, parseTime } = h
    const PIC = 'M6 3h9l4 4v14H6zM15 3v4h4M9 12h7M9 16h5'
    const A = { repo: '', at: null, back: [], q: '', only: '', more: {}, seq: 0, sig: '', ix: {}, graph: '' }   // graph: 관계 그림에서 펼쳐 둔 것(주소의 so)
    const n0 = (n) => Number(n || 0).toLocaleString('ko-KR')
    const base = (p) => p.slice(p.lastIndexOf('/') + 1), dir = (p) => (p.includes('/') ? p.slice(0, p.lastIndexOf('/')) : '')
    const LV = { fact: ['적힌 근거', '코드나 시험에 요구 번호나 함수 이름이 그대로 적혀 있어요'], ai: ['AI 추정', '적힌 근거가 없어 AI가 코드를 읽고 골랐어요. 틀릴 수 있으니 코드를 열어 확인해 주세요.'], change: ['change만 같음', '이 요구를 바꾼 change가 함께 고친 코드예요. 어느 것이 이 요구를 구현한 코드인지는 몰라요.'], none: ['못 찾음', '이어진 코드를 찾지 못했어요. 구현하지 않았다는 뜻은 아니에요.'] }
    const LVS = Object.keys(LV)
    const atlas = () => h.atlas()
    const row = (repo = A.repo) => atlas().row('specs', repo)
    const has = (repo) => { const r = row(repo); return !!(r && r.commit) }
    const repos = () => atlas().repos().filter(has)
    const on = () => atlas().on() && repos().length > 0

    /* ── 켜고 끄기 · 주소 ── */
    function apply() {
      const y = on()
      if (y) ensureDom()
      if ($('spTab-specs')) $('spTab-specs').hidden = !y
      if (!y) return
      if (!repos().includes(A.repo)) { const u = fromUrl(); A.repo = repos().includes(u.repo) ? u.repo : repos()[0]; A.at = u.repo === A.repo ? u.at : null; A.graph = A.at && A.at.t === 'm' ? graphUrl() : '' }
      const sig = JSON.stringify(repos().map((r) => { const x = row(r); return [r, x.atText, x.state, x.sum, x.ready] }))
      if (sig !== A.sig) { A.sig = sig; A.ix = {}; if (S.space === 'specs') render() }
    }
    const unpack = (t) => { const m = /^([gebqnm]):([\s\S]*)$/.exec(t || ''); return m ? { t: m[1], id: m[2] } : null }
    function fromUrl() {
      try {
        const q = new URLSearchParams(location.search)
        if (q.get('sr')) return { repo: q.get('sr'), at: unpack(q.get('sn')) }
        if (q.get('ad') === 'specs' || /^e:/.test(q.get('an') || '')) return { repo: q.get('ar') || atlas().repos()[0], at: unpack(q.get('an')) }   // 옛 주소 — 아키텍처 안에 있던 때
      } catch (e) { /* 없음 */ }
      return { repo: '', at: null }
    }
    const graphUrl = () => { try { return new URLSearchParams(location.search).get('so') || '' } catch (e) { return '' } }
    const isOld = () => { try { const q = new URLSearchParams(location.search); return q.get('space') === 'atlas' && (q.get('ad') === 'specs' || /^e:/.test(q.get('an') || '')) } catch (e) { return false } }
    function toUrl() {
      try {
        const u = new URL(location.href), here = S.space === 'specs', put = (k, v) => (v ? u.searchParams.set(k, v) : u.searchParams.delete(k))
        put('sr', here && A.repo); put('sn', here && A.at && A.at.t + ':' + A.at.id); put('so', here && A.at && A.at.t === 'm' && A.graph)
        history.replaceState(null, '', u.pathname + u.search + u.hash)
      } catch (e) { /* 없음 */ }
    }

    /* ── 자료 ── */
    const doc = (name, repo) => atlas().doc(name, repo)
    async function load(repo = A.repo) {
      const r = row(repo), key = repo + '\n' + r.atText + r.sum
      if (!A.ix[key]) {
        let bad = null           // 아직 없는 자료는 없는 대로, 있는데 읽지 못한 것은 까닭을 들고 간다(관계 그림이 「찾지 못함」과 가른다)
        const soft = (e) => { if (!e || e.code !== 'absent') bad = bad || e; return null }
        A.ix[key] = Promise.all([doc('specs', repo), doc('trace', repo).catch(soft), doc('groups', repo).catch(soft)]).then(([s, t, g]) => Object.assign(index(repo, s.specs, t, g), { bad, again: () => { delete A.ix[key]; render({}) } }))
        A.ix[key].catch(() => { delete A.ix[key] })
      }
      return A.ix[key]
    }
    function index(repo, specs, t, g) {
      const x = { repo, specs: specs.slice(), by: {}, code: (t && t.code) || [], changes: (t && t.changes) || [], rules: (t && t.rules) || [], commit: t && t.commit, traced: !!t, late: !!(t && t.commit && row(repo) && row(repo).commit && t.commit !== row(repo).commit), order: t ? t.specs.map((s) => s.p) : [], groups: [], of: {}, g: g || { groups: [], specs: {}, rules: {}, code: {}, tests: {}, asked: {} } }
      const T = {}
      ;(t ? t.specs : []).forEach((s, i) => { T[s.p] = i })
      const links = {}
      ;(t ? t.links : []).forEach((l) => { const k = l[0] + ',' + l[1]; (links[k] = links[k] || []).push(l) })
      x.specs.forEach((s) => {
        const si = T[s.p], ts = si == null ? null : t.specs[si], ai = x.g.code[s.p] || {}, ait = x.g.tests[s.p] || {}, asked = new Set(x.g.asked[s.p] || [])
        s.ch = ts ? ts.ch : []
        s.reqs = (ts ? ts.reqs : []).map((r, ri) => {
          const q = { s, key: r[0], name: r[1], line: r[2], end: r[3], scns: r[4], ch: r[5], links: links[si + ',' + ri] || [], ai: ai[r[0]] || [], ait: ait[r[0]] || [], asked: asked.has(r[0]) }, made = (test) => q.ch.some((c) => x.changes[c][4].some((y) => !!x.code[y[0]][4] === test))
          const code = q.links.some((l) => !x.code[l[3]][4])
          q.tests = new Set(q.links.filter((l) => x.code[l[3]][4]).map((l) => l[3])).size
          q.lv = code ? 'fact' : q.ai.length ? 'ai' : made(false) ? 'change' : 'none'
          q.tlv = q.tests ? 'fact' : q.ait.length ? 'ai' : made(true) ? 'change' : 'none'
          return q
        })
        s.n = tally(s.reqs)
        x.by[s.p] = s
        s.g = (x.g.specs[s.p] || [])[0] || ''
      })
      const recent = (a, b) => (b.at || '').localeCompare(a.at || '')
      x.groups = x.g.groups.map(([id, name, about, by, others]) => ({ id, name, about, by, others: others || [], specs: x.specs.filter((s) => s.g === id).sort(recent) })).filter((y) => y.specs.length)
      x.groups.sort((a, b) => b.specs.length - a.specs.length || (a.name < b.name ? -1 : 1))
      const known = new Set(x.groups.map((y) => y.id)), loose = x.specs.filter((s) => !known.has(s.g)).sort(recent)
      if (loose.length) x.groups.push({ id: '-', name: x.groups.length ? '묶지 않음' : '스펙 문서', about: x.groups.length ? '아직 업무를 정하지 못한 스펙이에요.' : '아직 업무별로 묶지 않았어요. 다음 자동 갱신 뒤에 다시 보세요.', others: [], specs: loose })
      x.groups.forEach((y) => { y.n = tally(y.specs.flatMap((s) => s.reqs)) })
      return x
    }
    function tally(reqs) { const n = { all: reqs.length, t: {} }; LVS.forEach((k) => { n[k] = 0; n.t[k] = 0 }); reqs.forEach((q) => { n[q.lv]++; n.t[q.tlv]++ }); return n }
    const groupOf = (x, s) => x.groups.find((g) => g.specs.includes(s))
    const reqId = (q) => q.s.p + '#' + q.key

    /* 거꾸로 — 파일이나 함수가 지키는 요구(아키텍처가 부른다) → { reqs: [{q, lv, why}], changes: [번호] } */
    async function reqsOf(repo, path, name) {
      if (!has(repo)) return null
      const x = await load(repo), hit = (c) => c[0] === path && (name == null || c[1] === name), out = new Map(), chg = []
      const put = (q, lv, why) => { const o = out.get(q); if (!o || LVS.indexOf(lv) < LVS.indexOf(o.lv)) out.set(q, { q, lv, why }) }
      const few = new Set()
      x.changes.forEach((c, i) => { if (c[4].some((y) => hit(x.code[y[0]]))) { chg.push(i); if (c[3] && c[3] <= 3) few.add(i) } })
      x.specs.forEach((s) => s.reqs.forEach((q) => {
        const l = q.links.find((y) => hit(x.code[y[3]]))
        if (l) put(q, 'fact', evText(l))
        const c = q.ch.find((y) => few.has(y))
        if (c != null) put(q, 'change', x.changes[c][0])
        const a = q.ai.concat(q.ait).find(hit)
        if (a) put(q, 'ai', a[3])
      }))
      return { x, reqs: [...out.values()].sort((a, b) => LVS.indexOf(a.lv) - LVS.indexOf(b.lv)), changes: chg.filter((c) => !few.has(c)) }
    }

    /* ── 움직이기 ── */
    const here = () => ({ repo: A.repo, at: A.at, only: A.only, graph: A.graph, y: window.scrollY })
    function go(at, repo) {
      A.back.push(here())
      if (A.back.length > 60) A.back.shift()
      Object.assign(A, { at, repo: repo || A.repo, q: '', more: {}, only: '', graph: '' })
      render({ focus: true })
    }
    function back() { const b = A.back.pop(); if (!b) return; if (b.ret) { b.ret(); return } Object.assign(A, { more: {}, q: '' }, b); render({ y: b.y }) }
    function ret() { const b = here(), stack = A.back.slice(); return () => { Object.assign(A, b, { back: stack }); h.show('specs'); render({ y: b.y }) } }   // 다른 칸에서 「뒤로」로 돌아올 자리
    function open(repo, at, from) { Object.assign(A, { repo: repos().includes(repo) ? repo : A.repo, at, q: '', only: '', more: {}, graph: '', back: from ? [{ ret: from }] : [] }); h.show('specs'); render({ focus: true }) }

    /* ── 틀 ── */
    function ensureDom() {
      if ($('specsView')) return
      h.putTab(el('button', { type: 'button', class: 'sp', role: 'tab', id: 'spTab-specs', 'data-space': 'specs', 'aria-selected': 'false', 'aria-controls': 'specsView', tabindex: '-1' }, [svgIcon(PIC), '스펙']))
      $('qaView').after(el('section', { class: 'qv at sx', id: 'specsView', 'aria-labelledby': 'specsTitle', role: 'tabpanel', hidden: true }, [
        el('div', { class: 'qv-head' }, [el('h2', { id: 'specsTitle', text: '스펙' }), el('span', { class: 'faint small', text: '업무별로 스펙을 보고, 요구마다 구현한 코드와 확인하는 시험을 따라가요' })]),
        el('div', { class: 'lv-chips', id: 'sxRepos', role: 'group', 'aria-label': '저장소' }),
        el('div', { id: 'sxStatus' }),
        el('form', { class: 'at-find', role: 'search', onsubmit: (e) => e.preventDefault() }, [el('label', { class: 'at-sr', for: 'sxQ', text: '이 저장소의 스펙에서 찾기' }),
          el('input', { type: 'search', id: 'sxQ', autocomplete: 'off', placeholder: '스펙 · 요구 · 시나리오 번호 · 함수로 찾기' })]),
        el('div', { id: 'sxBody' }),
      ]))
      let t = 0
      $('sxQ').addEventListener('input', () => { clearTimeout(t); t = setTimeout(() => { A.q = $('sxQ').value.trim(); body() }, 180) })
    }
    function status() { if ($('sxStatus') && A.repo) add(clear($('sxStatus')), atlas().statusBox(A.repo, 'specs')) }
    function render(opt) {
      if (!$('specsView') || !on()) return
      const rs = clear($('sxRepos'))
      repos().forEach((r) => rs.appendChild(el('button', { type: 'button', class: 'lv-chip', 'aria-pressed': String(r === A.repo), 'data-sx-repo': r,
        onclick: () => { if (r === A.repo && !A.at) return; Object.assign(A, { repo: r, at: null, back: [], q: '', only: '', more: {} }); render() } }, r)))
      status()
      $('sxQ').value = A.q
      toUrl()
      body(opt)
    }
    async function body(opt = {}) {
      const box = $('sxBody'), my = ++A.seq, r = row()
      if (!r) return
      if (!r.ready) { clear(box).appendChild(note('자료를 시트에 싣는 중이에요 — 잠시 뒤 다시 보세요.')); return }
      const slow = setTimeout(() => { if (my === A.seq) clear(box).appendChild(el('p', { class: 'at-wait', role: 'status', text: '스펙을 읽는 중…' })) }, 150)
      let kids
      try { const x = await load(); kids = A.q ? search(x) : await view(x) } catch (e) {
        kids = [note('자료를 읽지 못했어요 — ' + ((e && e.message) || e), true), el('button', { type: 'button', class: 'btn sm', onclick: () => { A.ix = {}; atlas().forget(); body() } }, '다시 읽기')]
      }
      clearTimeout(slow)
      if (my !== A.seq) return
      add(clear(box), kids)
      if (opt.focus) { const t = box.querySelector('[data-sx-head]'); if (t) { t.focus({ preventScroll: true }); const top = $('sxStatus').getBoundingClientRect().top + window.scrollY - 70; if (window.scrollY > top) window.scrollTo(0, top) } }
      if (opt.y != null) window.scrollTo(0, opt.y)
    }
    const note = (t, bad) => el('p', { class: 'at-empty' + (bad ? ' bad' : ''), text: t })
    const more = (key, list, n, fn) => {
      const lim = A.more[key] || n, out = list.slice(0, lim).map(fn)
      if (list.length > lim) out.push(el('li', { class: 'at-more' }, el('button', { type: 'button', class: 'btn sm', 'data-sx-more': key, onclick: () => { A.more[key] = lim + n * 3; body({ y: window.scrollY }) } }, '더 보기 · 남은 ' + n0(list.length - lim) + '개')))
      return out
    }
    const crumbs = (list) => el('nav', { class: 'at-crumbs', 'aria-label': '지금 자리' }, [A.back.length ? el('button', { type: 'button', class: 'btn sm', 'data-sx-back': '1', onclick: back }, '← 뒤로') : null,
      el('ol', null, list.map((c, i) => el('li', null, c.on && i < list.length - 1 ? el('button', { type: 'button', class: 'at-link', onclick: c.on }, c.text) : el('span', { 'aria-current': i === list.length - 1 ? 'page' : null, text: c.text }))))])
    const trail = (x, g, s, q) => crumbs([{ text: x.repo + ' 스펙', on: () => go(null) }].concat(g ? { text: g.name, on: () => go({ t: 'g', id: g.id }) } : [], s ? { text: s.id, on: () => go({ t: 'e', id: s.p }) } : [], q ? { text: q.key === q.name ? '요구' : q.key } : []))
    const h3 = (t, x) => el('h3', { tabindex: '-1', 'data-sx-head': '1', text: t, ...x })
    const gh = (x, p, l, at) => { const r = row(x.repo); return r && r.gh && (x.commit || r.commit) ? 'https://github.com/' + r.gh + '/blob/' + (at || x.commit || r.commit) + '/' + p.split('/').map(encodeURIComponent).join('/') + (l ? '#L' + l : '') : '' }
    const ghBtn = (x, p, l, text) => (gh(x, p, l) ? el('a', { class: 'btn sm', href: gh(x, p, l), target: '_blank', rel: 'noopener', 'data-sx-gh': p + ':' + (l || 1) }, text || 'GitHub 에서 보기') : null)

    /* 요구마다 무엇으로 이어졌나 — 띠와 글(색만으로 가르지 않는다) */
    const bar = (n) => (n.all ? el('span', { class: 'sx-bar', 'aria-hidden': 'true' }, LVS.map((k) => (n[k] ? el('i', { class: k, style: 'flex-grow:' + n[k] }) : null))) : null)
    const nums = (n) => LVS.map((k) => (n[k] ? el('span', { class: 'sx-c ' + k, title: LV[k][1] }, [el('i', { class: 'sx-dot ' + k, 'aria-hidden': 'true' }), LV[k][0] + ' ' + n0(n[k])]) : null))
    const line = (n) => LVS.map((k) => n[k]).join('/')
    // full 이면 코드와 시험을 두 줄로, 아니면 시험은 찾은 수만. 「없음」이라고 하지 않는다 — 찾지 못한 것뿐이다
    let TRACED = true   // 이음을 아직 만들지 않은 자료면 셀 것이 없다
    const counts = (n, full) => (!TRACED ? null : !n.all ? el('span', { class: 'sx-counts' }, '요구로 나뉘지 않은 문서') : el('span', { class: 'sx-cs' }, [
      el('span', { class: 'sx-counts', 'data-sx-counts': line(n) }, [el('span', { text: (full ? '요구 ' + n0(n.all) + '개의 코드' : '요구 ' + n0(n.all)) })].concat(nums(n), full ? [] : el('span', { title: '요구 번호가 적힌 시험이나 AI가 고른 시험이 이어진 요구의 수예요.', text: '시험이 이어진 요구 ' + n0(n.t.fact + n.t.ai) + '개' }))),
      full ? el('span', { class: 'sx-counts', 'data-sx-tests': line(n.t) }, [el('span', { text: '확인하는 시험' })].concat(nums(n.t))) : null]))
    const lvPill = (k) => el('span', { class: 'pill sx-lv ' + k, 'data-sx-lv': k, title: LV[k][1] }, LV[k][0])

    /* ── 화면 ── */
    async function view(x) {
      TRACED = x.traced
      const at = A.at
      if (!x.specs.length) return note('이 저장소에는 아직 스펙 문서가 없어요.')
      if (!at) return home(x)
      if (at.t === 'g') { const g = x.groups.find((y) => y.id === at.id); if (g) return groupView(x, g) }
      if (at.t === 'n') return missing(x)
      if (at.t === 'm') { const s = x.by[at.id]; if (s) return graphView(x, s) }
      if (at.t === 'e' || at.t === 'b') { const s = x.by[at.id]; if (s) return specView(x, s, at.t === 'b') }
      if (at.t === 'q') { const i = at.id.indexOf('#'), s = x.by[at.id.slice(0, i)], q = s && s.reqs.find((y) => y.key === at.id.slice(i + 1)); if (q) return reqView(x, q); if (s) return specView(x, s) }
      return [note('이 링크의 스펙이나 요구가 지금은 없어요. 이름이 바뀌었거나 삭제되었을 수 있어요. 스펙 목록에서 다시 찾아보세요.'), el('button', { type: 'button', class: 'btn sm', onclick: () => { A.at = null; A.back = []; render() } }, '업무 묶음으로')]
    }
    function home(x) {
      const n = tally(x.specs.flatMap((s) => s.reqs)), real = x.groups.filter((g) => g.id !== '-').length
      return [el('div', { class: 'sx-top' }, [h3(real ? '업무 ' + real + '개 · 스펙 ' + n0(x.specs.length) + '개' : '스펙 ' + n0(x.specs.length) + '개'), bar(n), counts(n, true),
        el('p', { class: 'faint small', text: x.traced ? '업무 이름과 묶음은 AI가 스펙을 읽고 정했어요. 한 번 정한 묶음은 그대로 두고 새 스펙과 바뀐 스펙만 다시 봐요.' : '요구와 이어진 코드 정보가 아직 없어요. 다음 자동 갱신 뒤에 다시 보세요.' }),
        x.late ? el('p', { class: 'faint small', 'data-sx-late': '1', text: '스펙 문서는 새로 읽었지만, 이어진 코드와 시험은 앞선 커밋 ' + x.commit.slice(0, 8) + '의 것이에요. 다음 갱신 때 다시 맞춰요.' }) : null,
        n.none ? el('button', { type: 'button', class: 'btn sm', 'data-sx-none': n.none, onclick: () => go({ t: 'n', id: '' }) }, '코드를 찾지 못한 요구 ' + n0(n.none) + '개 보기') : null]),
      el('ul', { class: 'sx-groups', 'data-sx-groups': x.groups.length }, x.groups.map((g) => el('li', null, el('button', { type: 'button', class: 'sx-group' + (g.id === '-' ? ' loose' : ''), 'data-sx-g': g.id, onclick: () => go({ t: 'g', id: g.id }) }, [
        el('span', { class: 'sx-g-top' }, [el('b', { text: g.name }), el('span', { class: 'num', text: '스펙 ' + g.specs.length })]),
        g.about ? el('span', { class: 'sx-g-about', text: g.about }) : null,
        el('span', { class: 'sx-g-specs', text: g.specs.slice(0, 3).map((s) => title(s)).join(' · ') + (g.specs.length > 3 ? ' 외 ' + (g.specs.length - 3) + '개' : '') }),
        bar(g.n), counts(g.n)]))))]
    }
    const title = (s) => { const t = (s.t || '').replace(/ Specification$/, ''); return t && t !== s.id ? t : s.id }
    const specItem = (s, tag) => el('li', null, el('button', { type: 'button', class: 'at-item sx-spec', 'data-sx-go': 'e:' + s.p, onclick: () => go({ t: 'e', id: s.p }) }, [
      el('span', { class: 'at-i-top' }, [el('span', { class: 'at-i-n', text: title(s) }), el('span', { class: 'at-i-tag', text: tag || (s.at ? rel(parseTime(s.at)) : '') })]),
      title(s) !== s.id ? el('span', { class: 'at-i-s mono', text: s.id }) : null, s.d ? el('span', { class: 'at-i-d', text: s.d }) : null, bar(s.n), counts(s.n)]))
    function groupView(x, g) {
      return [trail(x, g), el('div', { class: 'sx-top' }, [h3(g.name), g.about ? el('p', { text: g.about }) : null, bar(g.n), counts(g.n, true),
        g.by === 'person' ? el('p', { class: 'faint small', text: '사람이 정한 묶음이라 AI가 바꾸지 않아요.' }) : null,
        g.others.length ? el('p', { class: 'sx-others' }, ['다른 저장소의 같은 이름 업무 보기 · ', g.others.filter((r) => repos().includes(r)).map((r) => el('button', { type: 'button', class: 'lv-chip', 'data-sx-other': r, onclick: () => sameWork(r, g.name) }, r))]) : null]),
      el('ul', { class: 'at-ul', 'data-sx-specs': g.specs.length }, more('g' + g.id, g.specs, 40, (s) => specItem(s)))]
    }
    async function sameWork(repo, name) { const y = await load(repo).catch(() => null), g = y && y.groups.find((z) => z.name === name); go(g ? { t: 'g', id: g.id } : null, repo) }
    const reqItem = (q, withSpec) => el('li', null, el('button', { type: 'button', class: 'at-item sx-req', 'data-sx-go': 'q:' + reqId(q), onclick: () => go({ t: 'q', id: reqId(q) }) }, [
      el('span', { class: 'sx-r-top' }, [el('span', { class: 'at-i-n' }, [q.key !== q.name ? el('b', { class: 'sx-id mono', text: q.key }) : null, q.name]), lvPill(q.lv)]),
      withSpec ? el('span', { class: 'at-i-s mono', text: q.s.id }) : null,
      el('span', { class: 'at-i-s', text: [q.scns.length ? '시나리오 ' + q.scns.length : '', codeSum(q), q.tests ? '시험 ' + q.tests + '개' : q.ait.length ? 'AI 추정 시험 ' + q.ait.length + '개' : ''].filter(Boolean).join(' · ') })]))
    const codeSum = (q) => { const n = new Set(q.links.filter((l) => !isTest(q, l)).map((l) => l[3])).size; return n ? '코드 ' + n + '곳' : q.ai.length ? 'AI 추정 ' + q.ai.length + '곳' : '' }
    let CODE = null   // 지금 그리는 저장소의 코드 목록
    const isTest = (q, l) => !!(CODE && CODE[l[3]] && CODE[l[3]][4])
    function missing(x) {
      CODE = x.code
      const list = x.groups.map((g) => [g, g.specs.flatMap((s) => s.reqs.filter((q) => q.lv === 'none'))]).filter((y) => y[1].length)
      return [crumbs([{ text: x.repo + ' 스펙', on: () => go(null) }, { text: '코드를 찾지 못한 요구' }]),
        el('div', { class: 'sx-top' }, [h3('코드를 찾지 못한 요구 ' + n0(list.reduce((n, y) => n + y[1].length, 0)) + '개'), el('p', { class: 'faint small', text: '구현하지 않았다는 뜻은 아니에요. 요구 번호나 함수 이름이 적힌 근거도, AI가 고른 코드도, 같은 change에서 고친 코드 기록도 찾지 못한 요구예요.' })]),
        list.map(([g, qs]) => el('section', { class: 'sx-sec', 'data-sx-sec': g.id }, [el('h4', null, [g.name + ' ', el('b', { class: 'num', text: n0(qs.length) })]), el('ul', { class: 'at-ul' }, more('n' + g.id, qs, 8, (q) => reqItem(q, true)))]))]
    }

    /* 스펙 하나 — 요구 목록 · 원문, 곁에 관련 원칙 · 바꾼 change · 테이블 */
    async function specView(x, s, whole) {
      CODE = x.code
      const [b, core] = await Promise.all([whole || !s.reqs.length ? doc(s.f, x.repo) : null, doc('core', x.repo).catch(() => null)]), g = groupOf(x, s)
      const si = core ? core.specs.indexOf(s.p) : -1, tables = si < 0 ? [] : core.tableSpec.filter((t) => t[0] === si).map((t) => t[1])
      const files = core && si >= 0 && !s.reqs.length ? core.links.filter((l) => l[0] === si).slice(0, 12) : []
      const list = s.reqs.filter((q) => !A.only || q.lv === A.only)
      let main
      if (b) { const box = mdBox(b.body, 'md'); h.specLook(box, b.body, x.repo); main = el('article', { class: 'at-now sx-doc' }, box) } else {
        main = el('div', null, [el('div', { class: 'lv-chips sx-only', role: 'group', 'aria-label': '이어진 근거로 거르기' }, [['', '모두', s.n.all]].concat(LVS.map((k) => [k, LV[k][0], s.n[k]])).filter((y) => y[2]).map(([k, t, n]) => el('button', { type: 'button', class: 'lv-chip', 'aria-pressed': String(A.only === k), 'data-sx-only': k || 'all', onclick: () => { A.only = k; body({ y: window.scrollY }) } }, [t + ' ', el('b', { text: n0(n) })]))),
          el('ul', { class: 'at-ul', 'data-sx-reqs': list.length }, more('r' + s.p, list, 40, (q) => reqItem(q)))])
      }
      return [trail(x, g, s), el('div', { class: 'sx-top' }, [el('div', { class: 'at-head' }, [h3(title(s)), ghBtn(x, s.p)]), title(s) !== s.id ? el('p', { class: 'faint small mono', text: s.id }) : null, s.d ? el('p', { text: s.d }) : null, bar(s.n), counts(s.n, true),
        el('p', { class: 'faint small', text: s.k + (s.at ? ' · 마지막으로 바뀜 ' + fmtFull(parseTime(s.at)) : '') })]),
      specTabs(s, whole || !s.reqs.length ? 'b' : 'e'),
      el('div', { class: 'at-spec sx-two' }, [main, el('aside', null, [rulesOf(x, s), changesOf(x, s), tables.length ? side('tables', '스펙에 나온 테이블', tables.map((t) => el('li', null, el('button', { type: 'button', class: 'at-link', 'data-sx-table': t, onclick: () => h.toAtlas(x.repo, 'erd', { t: 't', id: t }, ret()) }, t.replace(/^public\./, ''))))) : null,
        files.length ? side('files', '요구와 이어진 코드 파일', files.map((l) => el('li', null, el('button', { type: 'button', class: 'at-link mono', onclick: () => h.toAtlas(x.repo, 'map', { t: 'f', id: core.files[l[1]][0] }, ret()) }, core.files[l[1]][0])))) : null])])]
    }
    const specTabs = (s, on) => el('div', { class: 'lv-chips', role: 'group', 'aria-label': '보기' }, [['e', '요구', s.reqs.length], ['b', '원문'], ['m', '관계 그림']].filter((y) => y[0] !== 'e' || s.reqs.length).map(([id, text, n]) => el('button', { type: 'button', class: 'lv-chip', 'aria-pressed': String(on === id), 'data-sx-tab': id,
      onclick: () => { A.at = { t: id, id: s.p }; A.graph = ''; render({ y: window.scrollY }) } }, [text, n ? el('b', { text: ' ' + n }) : null])))
    /* (v1.45) 관계 그림 — 그림을 그리는 파일은 처음 열 때만 받는다. 받지 못해도 요구와 원문은 그대로 볼 수 있다 */
    let graphP = null
    function graphLib() {
      if (window.CB_SPECGRAPH) return Promise.resolve(window.CB_SPECGRAPH)
      if (graphP) return graphP
      const v = (window.CB_CONFIG || {}).build, q = v ? '?v=' + v : ''
      graphP = new Promise((ok, no) => {
        const s = document.createElement('script'), c = document.createElement('link')
        c.rel = 'stylesheet'; c.href = 'specgraph.css' + q; c.onload = () => { s.src = 'specgraph.js' + q; document.head.appendChild(s) }
        s.onload = () => (window.CB_SPECGRAPH ? ok(window.CB_SPECGRAPH) : no(new Error('그림을 그리는 파일이 비어 있어요')))
        c.onerror = s.onerror = () => { graphP = null; c.remove(); s.remove(); no(new Error('그림을 그리는 파일을 받지 못했어요')) }
        document.head.appendChild(c)
      })
      return graphP
    }
    function graphView(x, s) {
      const box = el('div', { 'data-sx-graph': s.id }, el('p', { class: 'at-wait', role: 'status', text: '그림을 준비하는 중…' })), g = groupOf(x, s)
      const draw = () => graphLib().then((lib) => {
        if (!box.isConnected) return null
        return lib({ el, clear, add }).mount(box, { x, spec: s.p, state: A.graph, title, doc: (n) => doc(n, x.repo), go, toAtlas: (d, at) => h.toAtlas(x.repo, d, at, ret()), gh: (p, l) => gh(x, p, l), onState: (t) => { A.graph = t; toUrl() } }).ready
      }).catch((e) => { add(clear(box), [note('관계 그림을 열지 못했어요. ' + e.message + '. 「다시 열기」를 눌러 주세요. 요구와 원문은 볼 수 있어요.', true), el('button', { type: 'button', class: 'btn sm', 'data-sx-graph-retry': '1', onclick: draw }, '다시 열기')]) })
      setTimeout(draw)
      return [trail(x, g, s), el('div', { class: 'sx-top' }, [el('div', { class: 'at-head' }, [h3(title(s)), ghBtn(x, s.p)]), el('p', { class: 'faint small', text: '상자를 누르면 이어진 스펙·요구·코드·테이블·시험이 옆에 펼쳐져요. 선 모양과 상자의 글을 보면 어떤 근거로 이어졌는지 알 수 있어요.' })]), specTabs(s, 'm'), box]
    }
    const side = (key, t, lis, foot) => el('section', { class: 'sx-side', 'data-sx-side': key }, [el('h4', { text: t }), lis.length ? el('ul', null, lis) : el('p', { class: 'at-none', text: foot })])
    const fold = (lis, n) => (lis.length <= n ? lis : lis.slice(0, n).concat(el('li', null, el('details', null, [el('summary', { text: '나머지 ' + (lis.length - n) + '개' }), el('ul', null, lis.slice(n))]))))
    const chgBtn = (x, c) => { const n = x.changes[c][0], r = row(x.repo), key = x.repo + '/' + n; return h.findChange(key) ? el('button', { type: 'button', class: 'wt-link', 'data-sx-change': n, title: n + ' — 눌러서 이 change 보기', onclick: () => h.openDetail(key) }, h.titleOf(key))
      : r && r.gh ? el('a', { class: 'at-link', 'data-sx-change': n, href: 'https://github.com/' + r.gh + '/tree/' + (x.commit || r.commit) + '/' + x.changes[c][7], target: '_blank', rel: 'noopener', text: n }) : el('span', { class: 'mono sx-word', 'data-sx-change': n, text: n }) }
    function changesOf(x, s) {
      if (!x.traced) return null
      return side('changes', '이 스펙을 바꾼 change', fold(s.ch.map((c) => el('li', null, [chgBtn(x, c), el('span', { class: 'faint small', text: (x.changes[c][1] || '진행 중') + ' · 요구 ' + s.reqs.filter((q) => q.ch.includes(c)).length })])), 6), '이 스펙을 바꾼 change 기록을 찾지 못했어요.')
    }
    /* 원칙: 검증 기록(그 change 가 바꾼 스펙에 이음)이 먼저, AI 가 고른 것은 「추정」 */
    function rulesOf(x, s) {
      const rec = {}, name = (id) => { const p = h.ruleOf(x.repo, id); return p ? p.name : '' }
      x.rules.forEach(([c, id, v]) => { if (!x.changes[c][6] || !s.ch.includes(c)) return; const o = rec[id] = rec[id] || { ok: 0, off: 0 }; o[v === '어긋남' ? 'off' : 'ok']++ })
      const ai = x.g.rules[s.p] || [], ids = Object.keys(rec).filter((id) => name(id)).sort((a, b) => rec[b].off - rec[a].off || rec[b].ok - rec[a].ok)
      const li = (id, tags, why) => el('li', { 'data-sx-rule': id }, [el('button', { type: 'button', class: 'at-link', onclick: () => h.toRule(x.repo, id, ret()) }, [el('b', { class: 'mono', text: id }), ' ' + name(id)]), el('span', { class: 'sx-tags' }, tags), why ? el('span', { class: 'faint small', text: why }) : null])
      const lis = ids.map((id) => li(id, [rec[id].off ? el('span', { class: 'pill bad', text: '어긋난 기록 ' + rec[id].off }) : null, rec[id].ok ? el('span', { class: 'pill good', text: '지킨 기록 ' + rec[id].ok }) : null]))
        .concat(ai.filter(([id]) => !rec[id] && name(id)).map(([id, why]) => li(id, [el('span', { class: 'pill draft', text: 'AI 추정' })], why)))
      return side('rules', '지켜야 할 원칙과 확인 기록', fold(lis, 5), '이어진 원칙이 없어요')
    }

    /* 요구 하나 — 글 · 시나리오(와 그 시험), 곁에 구현한 코드 */
    const evText = (l) => (l[4] === 0 ? '요구 번호 적힘' : l[4] === 1 ? '이 요구 번호가 적힌 시험이 부름' : '요구에 함수 이름이 적힘') + (l[5] ? ' · ' + l[5].replace(/^\S*\//, '') : '')
    function codeItem(x, c, says, ai) {
      const [p, n, l, k, test] = c, name = n || base(p), inMap = k !== 't'
      return el('li', { class: 'sx-code', 'data-sx-code': p + '#' + (n || '') }, [
        el('div', { class: 'sx-code-t' }, [el('button', { type: 'button', class: 'sx-name' + (test && k === 't' ? '' : ' mono'), title: '아키텍처에서 보기', onclick: () => h.toAtlas(x.repo, 'map', inMap && n && !test ? { t: 's', id: p + '#' + n + '#' + l } : { t: 'f', id: p }, ret()) }, name),
          gh(x, p, l) ? el('a', { class: 'sx-line', href: gh(x, p, l, ai && x.g.commit), target: '_blank', rel: 'noopener', 'data-sx-gh': p + ':' + l, title: 'GitHub 에서 이 줄 보기', text: l + '줄 ↗' }) : el('span', { class: 'sx-line', text: l + '줄' })]),
        n ? el('span', { class: 'at-i-s mono', text: p }) : dir(p) ? el('span', { class: 'at-i-s mono', text: dir(p) }) : null,
        says ? el('span', { class: 'sx-why' }, [ai ? el('i', { class: 'at-ai', text: 'AI' }) : null, says]) : null])
    }
    async function reqView(x, q) {
      CODE = x.code
      const s = q.s, lines = (await doc(s.f, x.repo)).body.split('\n'), g = groupOf(x, s)
      const story = /^US\d/.test(q.key), local = q.key !== q.name && !story, firstScn = !story && q.scns.length ? q.scns[0][1] - 1 : q.end
      const md = (a, b) => { if (x.late) return null; const t = lines.slice(a, b).join('\n'), box = mdBox(t, 'md'); h.specLook(box, t, x.repo); return box }
      const perScn = (i) => { const seen = new Set(); return q.links.filter((l) => l[2] === i && isTest(q, l) && !seen.has(l[3]) && seen.add(l[3])) }
      const facts = [], seen = new Set()
      q.links.slice().sort((a, b) => a[4] - b[4]).forEach((l) => { if (!isTest(q, l) && !seen.has(l[3])) { seen.add(l[3]); facts.push(l) } })
      const made = (test) => q.ch.map((c) => [c, x.changes[c][4].filter((y) => !!x.code[y[0]][4] === test && !seen.has(y[0]))]).filter((y) => y[1].length)
      const loose = perScn(-1)
      const sec = (k, t, says, kids) => el('section', { class: 'sx-how', 'data-sx-how': k }, [el('h4', null, [el('i', { class: 'sx-dot ' + k, 'aria-hidden': 'true' }), t]), says ? el('p', { class: 'faint small', text: says }) : null, kids])
      const chSec = (test) => ([c, ys]) => sec('change', '같은 change에서 고친 ' + (test ? '시험' : '코드'), x.changes[c][3] > 1 ? '이 change는 요구 ' + x.changes[c][3] + '개를 함께 바꿨어요. 목록에서 어느 것이 이 요구의 ' + (test ? '시험' : '코드') + '인지는 적혀 있지 않아요.' : '', [el('p', { class: 'sx-by' }, chgBtn(x, c)), el('ul', null, more((test ? 'ct' : 'c') + c, ys, q[test ? 'tlv' : 'lv'] === 'change' ? 5 : 3, (y) => codeItem(x, x.code[y[0]], y[1] ? '그 change 가 쓴 줄 ' + y[1] : 'change 이름이 적힘 · ' + y[2] + '줄')))])
      const aiSec = (list, test) => (list.length ? sec('ai', 'AI가 고른 ' + (test ? '시험' : '코드'), '적힌 근거가 없어 AI가 코드의 앞부분을 읽고 골랐어요. 틀릴 수 있으니 옆의 단추로 코드를 열어 확인해 주세요.', el('ul', null, list.map((a) => codeItem(x, [a[0], a[1], a[2], !test || /^test_/.test(a[1]) ? 'f' : 't', test ? 1 : 0], a[3], true)))) : null)
      const part = (t, key, kids) => el('div', { class: 'sx-part', 'data-sx-part': key }, [el('h3', { class: 'sx-h', text: t }), kids])
      const i = s.reqs.indexOf(q), step = (d, t) => (s.reqs[i + d] ? el('button', { type: 'button', class: 'btn sm', 'data-sx-step': d, onclick: () => { A.at = { t: 'q', id: reqId(s.reqs[i + d]) }; A.more = {}; render({ focus: true }) } }, t) : null)
      return [trail(x, g, s, q), el('div', { class: 'at-spec sx-two' }, [
        el('div', null, [el('article', { class: 'at-now sx-doc' }, [
          el('div', { class: 'at-head' }, [h3(q.name), ghBtn(x, s.p, q.line)]), el('p', { class: 'sx-tags' }, [q.key !== q.name ? el('b', { class: 'sx-id mono', text: q.key }) : null, lvPill(q.lv), null]),
          x.late ? el('p', { class: 'at-none', 'data-sx-late': '1', text: '이음이 앞선 커밋의 것이라 이 요구의 글을 여기서 보여 줄 수 없어요. 「GitHub에서 보기」로 그때의 글을 보세요.' }) : null,
          md(local ? q.line - 1 : q.line, firstScn)]),
        q.scns.length && !story ? el('section', { class: 'sx-sec' }, [el('h4', null, ['시나리오 ', el('b', { class: 'num', text: n0(q.scns.length) })]), el('ol', { class: 'sx-scns' }, q.scns.map(([t, l], j) => { const ts = perScn(j); return el('li', { class: 'sx-scn', 'data-sx-scn': j }, [el('b', { text: t }), md(l, j + 1 < q.scns.length ? q.scns[j + 1][1] - 1 : q.end),
          ts.length ? el('div', { class: 'sx-tests' }, [el('span', { class: 'faint small', text: '확인하는 시험 ' + ts.length }), el('ul', null, more('t' + j, ts, 3, (y) => codeItem(x, x.code[y[3]], '')))]) : q.tests ? el('p', { class: 'at-none', text: '이 시나리오의 번호가 적힌 시험을 찾지 못했어요' }) : null]) }))]) : null,
        el('div', { class: 'sx-steps' }, [step(-1, '← 앞 요구'), step(1, '다음 요구 →')])]),
        el('aside', { 'data-sx-trace': q.lv }, [
          part('구현한 코드', 'code', [facts.length ? sec('fact', '번호 · 이름이 적힌 코드', '', el('ul', null, more('fact', facts, 8, (l) => codeItem(x, x.code[l[3]], evText(l))))) : null,
            aiSec(q.ai), made(false).map(chSec(false)),
            q.lv === 'none' ? el('div', { class: 'sx-none', 'data-sx-nocode': '1' }, [el('b', { text: '이어진 코드를 찾지 못했어요' }), el('p', { class: 'faint small', text: !x.traced ? '요구와 이어진 코드 정보가 아직 없어요. 다음 자동 갱신 뒤에 다시 보세요.' : q.asked ? 'AI가 관련 있어 보이는 코드도 읽었지만 이 요구의 코드를 고르지 못했어요. 구현하지 않았다는 뜻은 아니에요.' : '요구 번호나 함수 이름이 적힌 근거도, 같은 change에서 고친 코드 기록도 없어요. AI는 아직 확인하지 않았어요. 다음 자동 갱신 뒤에 다시 보세요.' })]) : null]),
          part('확인하는 시험', 'tests', [loose.length ? sec('fact', '번호 · 이름이 적힌 시험', '', el('ul', null, more('loose', loose, 6, (l) => codeItem(x, x.code[l[3]], evText(l))))) : q.tests ? el('p', { class: 'at-none', text: '이어진 시험 ' + q.tests + '개는 화면 위쪽의 각 시나리오 아래에서 확인해 주세요.' }) : null,
            aiSec(q.ait, true), made(true).map(chSec(true)),
            q.tlv === 'none' ? el('div', { class: 'sx-none', 'data-sx-notest': '1' }, [el('b', { text: '이어진 시험을 찾지 못했어요' }), el('p', { class: 'faint small', text: '시험에 이 요구의 번호가 적혀 있지 않으면 놓칠 수 있어요. 시험이 없다는 뜻은 아니에요.' })]) : null]),
          rulesOf(x, s)])])]
    }

    /* ── 찾기 ── */
    function search(x) {
      CODE = x.code
      TRACED = x.traced
      const q = A.q.toLowerCase(), hit = (...t) => t.some((v) => String(v || '').toLowerCase().includes(q))
      const gs = x.groups.filter((g) => hit(g.name, g.about)), ss = x.specs.filter((s) => hit(s.id, s.t, s.d)), code = new Set(x.code.map((c, i) => (hit(c[1], base(c[0])) ? i : -1)).filter((i) => i >= 0))
      const rs = x.specs.flatMap((s) => s.reqs).filter((r) => hit(r.key, r.name) || r.scns.some((c) => hit(c[0]))), via = x.specs.flatMap((s) => s.reqs).filter((r) => !rs.includes(r) && (r.links.some((l) => code.has(l[3])) || r.ai.concat(r.ait).some((a) => hit(a[1], base(a[0])))))
      const tot = gs.length + ss.length + rs.length + via.length, sec = (t, list, fn) => (list.length ? el('section', { class: 'sx-sec' }, [el('h4', null, [t + ' ', el('b', { class: 'num', text: n0(list.length) })]), el('ul', { class: 'at-ul' }, more('q' + t, list, 8, fn))]) : null)
      return [el('p', { class: 'at-hint', role: 'status', 'data-sx-found': tot, text: '「' + A.q + '」 ' + (tot ? n0(tot) + '개' : '검색 결과가 없어요. 검색어의 일부만 넣어 보세요.') }),
        sec('업무', gs, (g) => el('li', null, el('button', { type: 'button', class: 'at-item', 'data-sx-go': 'g:' + g.id, onclick: () => go({ t: 'g', id: g.id }) }, [el('span', { class: 'at-i-n', text: g.name }), el('span', { class: 'at-i-d', text: g.about })]))),
        sec('스펙', ss, (s) => specItem(s)), sec('요구 · 시나리오', rs, (r) => reqItem(r, true)), sec('이 이름의 코드가 이어진 요구', via, (r) => reqItem(r, true))]
    }

    /* ── 다른 칸에 놓는 것 ── */
    // 컨스티튜션의 원칙 아래: 어긋난 기록 → 따르는 스펙(기록) → AI 추정
    function ruleBox(repo, id) {
      if (!has(repo) || !row(repo).ready) return null
      const box = el('div', { class: 'sx-rule', 'data-sx-rulebox': id })
      load(repo).then((x) => {
        const mine = x.rules.filter((r) => r[1] === id), off = mine.filter((r) => r[2] === '어긋남'), by = new Map()
        mine.filter((r) => r[2] !== '어긋남').forEach((r) => x.changes[r[0]][6].forEach((si) => { const s = specAt(x, r[0], si); if (s) by.set(s, (by.get(s) || 0) + 1) }))
        const ai = Object.entries(x.g.rules).map(([p, l]) => [x.by[p], l.find((y) => y[0] === id)]).filter((y) => y[0] && y[1] && !by.has(y[0]))
        const btn = (s) => el('button', { type: 'button', class: 'at-link', 'data-sx-spec': s.id, onclick: () => h.toSpec(repo, { t: 'e', id: s.p }, () => h.toRule(repo, id)) }, title(s))
        if (!off.length && !by.size && !ai.length) return
        const d = (key, t, lis) => (lis.length ? el('details', { 'data-sx-fold': key, open: key === 'off' ? '' : null }, [el('summary', null, t), el('ul', null, lis)]) : null)
        add(box, [d('off', [el('span', { class: 'pill bad', text: '어긋난 change ' + off.length + '개' })], off.map((r) => el('li', null, [chgBtn(x, r[0]), el('span', { class: 'small', text: r[3] }), r[4] && !/^(없음|—|-)$/.test(r[4]) ? el('span', { class: 'faint small', text: '어긴 까닭: ' + r[4] }) : null]))),
          d('ok', [el('b', { text: '원칙을 지킨 change가 바꾼 스펙 ' + by.size + '개' }), el('span', { class: 'faint small', text: ' 검증에서 이 원칙을 지켰다고 기록된 change가 바꾼 스펙이에요.' })], [...by].sort((a, b) => b[1] - a[1]).map(([s, n]) => el('li', null, [btn(s), el('span', { class: 'faint small', text: '기록 ' + n })]))),
          d('ai', [el('b', { text: '관련 있어 보이는 스펙 ' + ai.length + '개' }), ' ', el('span', { class: 'pill draft', text: 'AI 추정' })], ai.map(([s, y]) => el('li', null, [btn(s), el('span', { class: 'faint small', text: y[1] })])))])
      }, () => { /* 자료가 없으면 원칙만 보인다 */ })
      return box
    }
    const specAt = (x, c, si) => x.specs.find((s) => s.p === x.order[si])
    // 아키텍처의 파일 · 함수 아래: 이것이 지키는 요구
    async function codeBox(repo, path, name) {
      const r = await reqsOf(repo, path, name).catch(() => null)
      if (!r || !r.x.traced) return null
      const x = r.x, li = (o) => el('li', null, el('button', { type: 'button', class: 'at-item', 'data-sx-go': 'q:' + reqId(o.q), onclick: () => h.toSpec(repo, { t: 'q', id: reqId(o.q) }) }, [
        el('span', { class: 'sx-r-top' }, [el('span', { class: 'at-i-n', text: o.q.name }), lvPill(o.lv)]), el('span', { class: 'at-i-s mono', text: o.q.s.id }), el('span', { class: 'at-i-d', text: o.why })]))
      const rest = r.reqs.length > 6 ? el('details', { class: 'sx-rest' }, [el('summary', { text: '나머지 ' + (r.reqs.length - 6) + '개' }), el('ul', { class: 'at-ul' }, r.reqs.slice(6).map(li))]) : null
      return el('section', { class: 'at-col', 'data-at-col': 'reqs' }, [el('h4', null, [(name == null ? '이 파일과 이어진 요구 ' : '이 함수와 이어진 요구 '), el('b', { class: 'num', text: n0(r.reqs.length) + '개' })]),
        r.reqs.length ? el('ul', { class: 'at-ul' }, r.reqs.slice(0, 6).map(li)) : el('p', { class: 'at-none', text: '이어진 요구를 찾지 못했어요' }), rest,
        r.changes.length ? el('p', { class: 'sx-by small' }, ['어느 요구의 코드인지는 모르고, 고친 change만 알아요: ', r.changes.slice(0, 4).map((c, i) => [i ? ' · ' : '', chgBtn(x, c)])]) : null])
    }
    return { on, apply, render, status, has, open, ruleBox, codeBox, isOld, leave: toUrl, state: A }
  }
})()
