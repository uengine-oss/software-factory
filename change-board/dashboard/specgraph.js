// (v1.45 spec-relation-mindmap) 「관계 그림」 — 스펙 하나를 가운데 두고 관련 스펙 · 요구 · 코드 · 테이블 · 시험을 누를 때마다 펼친다.
// specs.js 가 그림을 처음 열 때만 이 파일을 받는다. 외부 그림 라이브러리는 쓰지 않는다(까닭: change spec-relation-mindmap 의 design.md D1).
// 읽는 것도 그때그때: 스펙끼리 · 테이블 이음은 rel, 파일 · 테이블을 펼치면 core, 함수를 펼치면 symbols, 테이블끼리는 erd.
// 자리: 놓은 것은 옮기지 않는다. 새로 펼친 것은 그 깊이의 세로줄에서 부모와 가장 가까운 빈 곳에 놓는다.
(function () {
  'use strict'
  /* 종류: 이름, 폭 넓은 때 한 갈래에 보이는 차례 */
  const KIND = { e: '스펙', q: '요구', c: '함수', f: '파일', t: '테이블', v: '시험', r: '바뀐 범위', n: '못 찾음' }
  const SHOW = [['e', '스펙'], ['q', '요구'], ['c', '코드'], ['t', '테이블'], ['v', '시험']]
  const LV = { fact: '적힌 근거', change: 'change만 같음', ai: 'AI 추정' }
  const RANK = { own: 0, fact: 1, ai: 2, change: 3, none: 4, etc: 5 }
  /* 뒤에 새 종류의 것이나 이음이 자료에 들어와도 그림은 그대로 돈다: 모르는 까닭은 근거의 세기를 정하지 않고 모르는 종류라고 적는다 */
  const NEW = '새로운 종류의 근거라 어떤 뜻인지, 얼마나 확실한지 알 수 없어요.', kindName = (k) => KIND[k] || '알 수 없음'
  const base = (p) => p.slice(p.lastIndexOf('/') + 1), dir = (p) => (p.includes('/') ? p.slice(0, p.lastIndexOf('/')) : '')
  const n0 = (n) => Number(n || 0).toLocaleString('ko-KR')
  const cut = (id) => { const i = id.indexOf('#'); return i < 0 ? [id.slice(2), ''] : [id.slice(2, i), id.slice(i + 1)] }

  /* ───────── 이웃 — 무엇이 무엇과 왜 이어지나 ─────────
     near(id) → [{ g, t, items: [{ id, lv, why: [글] }] }]. 필요한 자료만 그때 읽는다 */
  function model(x, doc) {
    const M = { x, scope: null }, memo = {}
    const once = (name, fn) => () => { if (!memo[name]) { memo[name] = doc(name).then(fn); memo[name].catch(() => { delete memo[name] }) } return memo[name] }
    const put = (o, k, v) => { (o[k] = o[k] || []).push(v) }
    const rel = once('rel', (r) => {
      if (!r) return null          // 아직 만들지 않은 저장소 — 읽지 못한 것(오류)과 가른다
      const R = { late: !!(x.commit && r.commit !== x.commit), pairs: {}, tables: {}, byTable: {}, uses: {}, tableUses: {}, commit: r.commit }
      r.pairs.forEach(([a, b, w, why]) => { put(R.pairs, r.specs[a], [r.specs[b], w, why, 0]); put(R.pairs, r.specs[b], [r.specs[a], w, why, 1]) })
      r.tables.forEach(([s, t, how, p, l]) => { put(R.tables, r.specs[s], [t, how, p, l]); put(R.byTable, t, [r.specs[s], how, p, l]) })
      r.uses.forEach(([p, n, t, l]) => { put(R.uses, p + '#' + n, [t, l]); put(R.tableUses, t, [p, n, l]) })
      return R
    })
    const core = once('core', (c) => {
      const C = { files: c.files, at: {}, out: {}, in: {}, tables: {}, tableFiles: {}, links: {}, specs: c.specs }
      c.files.forEach((f, i) => { C.at[f[0]] = i })
      for (let i = 0; i < c.uses.length; i += 3) { put(C.out, c.uses[i], [c.uses[i + 1], c.uses[i + 2]]); put(C.in, c.uses[i + 1], [c.uses[i], c.uses[i + 2]]) }
      c.tableUse.forEach(([t, f, l]) => { put(C.tables, f, [t, l]); put(C.tableFiles, t, [f, l]) })
      c.links.forEach((l) => put(C.links, c.specs[l[0]], l))
      return C
    })
    const syms = once('symbols', (s) => {
      const Y = { syms: s.syms, at: {}, out: {}, in: {} }
      s.syms.forEach((y, i) => { put(Y.at, y[0], i) })
      for (let i = 0; i < s.calls.length; i += 2) { put(Y.out, s.calls[i], s.calls[i + 1]); put(Y.in, s.calls[i + 1], s.calls[i]) }
      return Y
    })
    const erd = once('erd', (d) => { const E = {}; ((d.sets[0] || {}).tables || []).forEach((t) => { E[t.id] = E[t.id] || { to: [], by: [], desc: t.desc || '', file: t.file, line: t.line } ; t.fks.forEach((k) => E[t.id].to.push([k.to, k.cols.join(', ')])) }); Object.keys(E).forEach((k) => E[k].to.forEach(([to, c]) => { if (E[to] && to !== k) E[to].by.push([k, c]) })); return E })
    /* 첫 그림만은 읽은 만큼이라도 보인다(까닭은 M.bad 에). 그 뒤 펼치기는 하나라도 읽지 못하면 멈추고 다시 읽게 한다 — 없는 이음처럼 보이지 않게 */
    let lax = false
    const soft = (p) => (lax ? p().catch((e) => { M.bad = M.bad || e; return null }) : p())
    Object.assign(M, { rel, core, erd })

    const nid = (c) => (c[4] ? 'v:' + c[0] + '#' + c[1] : c[1] ? 'c:' + c[0] + '#' + c[1] : 'f:' + c[0])
    const reqId = (q) => 'q:' + q.s.p + '#' + q.key
    const reqOf = (id) => { const [p, k] = cut(id), s = x.by[p]; return s && s.reqs.find((q) => q.key === k) }
    const says = (l) => (l[4] === 0 ? '요구 번호가 그대로 적혀 있어요' : l[4] === 1 ? '요구 번호가 적힌 시험이 이 함수를 불러요' : l[4] === 2 ? '요구 글에 이름이 적혀 있어요' : NEW)
    const sure = (l) => (l[4] >= 0 && l[4] <= 2 ? 'fact' : 'etc')
    /* 같은 것이 여러 까닭으로 이어지면 하나로 모으고 가장 센 근거를 앞에 */
    const bag = () => {
      const m = new Map()
      return { add(id, lv, why, w) { const o = m.get(id); if (!o) m.set(id, { id, lv, why: why ? [why] : [], w: w || 0 }); else { if (RANK[lv] < RANK[o.lv]) o.lv = lv; if (why && !o.why.includes(why)) o.why.push(why); o.w += w || 0 } },
        list: () => [...m.values()].sort((a, b) => RANK[a.lv] - RANK[b.lv] || b.w - a.w || (a.id < b.id ? -1 : 1)), size: () => m.size }
    }
    const grp = (g, t, items) => (items.length ? [{ g, t, items }] : [])
    const reqItem = (q, lv, why) => ({ id: reqId(q), lv: lv || 'own', why: why ? [why] : [] })
    /* 요구 하나의 코드(test=0) · 시험(test=1) */
    function codeOf(q, test, b, wide) {
      q.links.forEach((l) => { const c = x.code[l[3]]; if (!!c[4] === !!test) b.add(nid(c), sure(l), says(l) + (l[2] >= 0 && q.scns[l[2]] ? ' · ' + q.scns[l[2]][0].slice(0, 40) : ''), 1) })
      ;(test ? q.ait : q.ai).forEach((a) => b.add((test ? 'v:' : 'c:') + a[0] + '#' + a[1], 'ai', a[3], 1))
      if (wide) q.ch.forEach((c) => x.changes[c][4].forEach((y) => { const k = x.code[y[0]]; if (!!k[4] === !!test) b.add(nid(k), 'change', '「' + x.changes[c][0] + '」에서 요구와 함께 바뀌었어요', 1 / (x.changes[c][3] || 1)) }))
      return b
    }
    const WHY = {
      n: (w, turned) => (w[1] === (turned ? 1 : 0) ? '펼친 스펙의 ' + w[2] + '번째 줄에 고른 스펙 이름이 적혀 있어요.' : '고른 스펙의 ' + w[2] + '번째 줄에 펼친 스펙 이름이 적혀 있어요.'),
      i: (w, turned) => (w[1] === (turned ? 1 : 0) ? '펼친 스펙의 ' + w[2] + '번째 줄에 고른 스펙의' : '고른 스펙의 ' + w[2] + '번째 줄에 펼친 스펙의') + ' 시나리오 번호(' + w[3] + ')가 적혀 있어요.',
      c: (w) => '두 스펙이 같은 코드 ' + w[1] + '곳과 이어져 있어요 — ' + w[2].join(' · '),
      t: (w) => '두 스펙이 같은 테이블 ' + w[1] + '개와 이어져 있어요 — ' + w[2].map((t) => t.replace(/^public\./, '')).join(' · '),
      g: (w) => '두 스펙이 같은 change에서 함께 바뀐 적이 ' + w[1] + '번 있어요 — ' + w[2].join(' · ') + '. 함께 바뀌었다는 것만으로는 관계를 확신하기 어려워요.',
    }
    const SHORT = { n: '이름이 적힘', i: '시나리오 번호 적힘', c: (w) => '같은 코드 ' + w[1] + '곳', t: (w) => '같은 테이블 ' + w[1] + '개', g: (w) => '함께 바뀜 ' + w[1] + '번' }

    async function near(id) {
      const k = id[0]
      if (k === 'e') {
        const s = x.by[id.slice(2)], R = await soft(rel)
        if (!s) return []
        const code = bag(), tests = bag(), out = []
        s.reqs.forEach((q) => { codeOf(q, 0, code); codeOf(q, 1, tests) })
        if (!code.size()) { const C = await soft(core); if (C) (C.links[s.p] || []).forEach((l) => code.add('f:' + C.files[l[1]][0], l[2] ? 'change' : 'fact', l[2] ? '같은 change가 함께 고침' : '스펙 글에 파일 이름이 적혀 있어요', 1)) }
        const lost = s.reqs.filter((q) => !q.tests && !q.ait.length), tl = tests.list()
        if (lost.length) tl.unshift({ id: 'n:' + s.p + '#v', lv: 'none', why: ['요구 번호가 적힌 시험도 AI가 고른 시험도 찾지 못했어요. 시험이 없다는 뜻은 아니에요.'], short: '이어진 시험 못 찾음' })
        out.push(...grp('e', '스펙', ((R && R.pairs[s.p]) || []).map(([p, w, why, turned]) => ({ id: 'e:' + p, w, lv: why.some((y) => WHY[y[0]] && y[0] !== 'g') ? 'fact' : why.some((y) => y[0] === 'g') ? 'change' : 'etc', why: why.map((y) => (WHY[y[0]] ? WHY[y[0]](y, turned) : NEW)), short: [...new Set(why.map((y) => (typeof SHORT[y[0]] === 'function' ? SHORT[y[0]](y) : SHORT[y[0]] || '모르는 근거')))].join(' · ') })).sort((a, b) => RANK[a.lv] - RANK[b.lv] || b.w - a.w)))
        out.push(...grp('q', '요구', s.reqs.map((q) => reqItem(q))))
        out.push(...grp('t', '테이블', tablesOf(R, s)))
        out.push(...grp('c', '코드', code.list()), ...grp('v', '시험', tl))
        return out
      }
      if (k === 'n') { const s = x.by[cut(id)[0]]; return s ? grp('q', '요구', s.reqs.filter((q) => !q.tests && !q.ait.length).map((q) => reqItem(q, 'none', '이어진 시험 못 찾음'))) : [] }
      if (k === 'q') {
        const q = reqOf(id)
        if (!q) return []
        const none = (g, t) => [{ g, t, items: [{ id: 'n:' + q.s.p + '#' + g + '#' + q.key, lv: 'none', why: [g === 'v' ? '이어진 시험을 찾지 못했어요. 요구 번호가 시험에 적혀 있지 않으면 놓칠 수 있어요. 시험이 없다는 뜻은 아니에요.' : '이어진 코드를 찾지 못했어요. 구현하지 않았다는 뜻은 아니에요.'], short: '이어진 것 못 찾음', end: true }] }]
        const code = codeOf(q, 0, bag(), true).list(), tests = codeOf(q, 1, bag(), true).list()
        return [...(tests.length ? grp('v', '시험', tests) : none('v', '시험')), ...(code.length ? grp('c', '코드', code) : none('c', '코드')), ...grp('e', '스펙', [{ id: 'e:' + q.s.p, lv: 'own', why: ['이 요구가 적힌 스펙'] }])]
      }
      if (k === 't') {
        const t = id.slice(2), [R, C, E] = await Promise.all([soft(rel), core(), soft(erd)]), files = bag()
        ;((R && R.tableUses[t]) || []).forEach(([p, n, l]) => files.add('c:' + p + '#' + n, 'fact', '코드의 ' + l + '번째 줄에 테이블 이름이 적혀 있어요', 1))
        ;(C.tableFiles[t] || []).forEach(([f, l]) => files.add('f:' + C.files[f][0], 'fact', l ? '코드의 ' + l + '번째 줄에 테이블 이름이 적혀 있어요' : '코드에 테이블 이름이 적혀 있어요', 0))
        const e = E && E[t], fk = bag()
        if (e) { e.to.forEach(([to, c]) => fk.add('t:' + to, 'fact', '펼친 테이블의 ' + c + ' 열이 고른 테이블을 가리켜요', 1)); e.by.forEach(([by, c]) => fk.add('t:' + by, 'fact', '고른 테이블의 ' + c + ' 열이 펼친 테이블을 가리켜요', 1)) }
        return [...grp('e', '스펙', ((R && R.byTable[t]) || []).map(([p, how, f, l]) => ({ id: 'e:' + p, lv: 'fact', why: [tableWhy(how, f, l)], short: tableShort(how, f) }))), ...grp('c', '코드', files.list()), ...grp('t', '테이블', fk.list())]
      }
      const [p, name] = cut(id)
      if (k === 'c' || k === 'f' || k === 'v') {
        const reqs = bag(), hit = (a, b) => a === p && (!name || b === name)
        x.specs.forEach((s) => s.reqs.forEach((q) => {
          q.links.forEach((l) => { const c = x.code[l[3]]; if (hit(c[0], c[1])) reqs.add(reqId(q), sure(l), says(l), 1) })
          ;(k === 'v' ? q.ait : k === 'c' ? q.ai : q.ai.concat(q.ait)).forEach((a) => { if (hit(a[0], a[1])) reqs.add(reqId(q), 'ai', a[3], 1) })
        }))
        const C = await core(), f = C.at[p], uses = bag(), used = bag(), tests = bag(), tables = bag()
        const file = (list, b, why) => (list || []).forEach(([y, w]) => (C.files[y][4] ? (b === used ? tests : b) : b).add((C.files[y][4] ? 'v:' + C.files[y][0] + '#' : 'f:' + C.files[y][0]), 'fact', why + ' ' + w + '번', w))
        if (k === 'c') {
          const [Y, R] = await Promise.all([soft(syms), soft(rel)]), me = Y && (Y.at[f] || []).find((i) => Y.syms[i][1] === name)
          const fn = (i) => 'c:' + C.files[Y.syms[i][0]][0] + '#' + Y.syms[i][1]
          if (me != null) { (Y.out[me] || []).forEach((i) => uses.add(fn(i), 'fact', '이 함수가 부름', 1)); (Y.in[me] || []).forEach((i) => used.add(fn(i), 'fact', '이 함수를 부름', 1)) }
          ;((R && R.uses[p + '#' + name]) || []).forEach(([t, l]) => tables.add('t:' + t, 'fact', '코드의 ' + l + '번째 줄에 테이블 이름이 적혀 있어요', 1))
          uses.add('f:' + p, 'own', '이 함수가 있는 파일', 0)
          ;(C.in[f] || []).forEach(([y, w]) => { if (C.files[y][4]) tests.add('v:' + C.files[y][0] + '#', 'fact', '이 함수가 있는 파일을 씀 ' + w + '번', w) })
        } else {
          file(C.out[f], uses, k === 'v' ? '이 시험이 씀' : '이 파일이 씀'); file(C.in[f], used, '이 파일을 씀')
          ;(C.tables[f] || []).forEach(([t, l]) => tables.add('t:' + t, 'fact', l ? '코드의 ' + l + '번째 줄에 테이블 이름이 적혀 있어요' : '코드에 테이블 이름이 적혀 있어요', 1))
        }
        return [...grp('q', '요구', reqs.list()), ...grp('t', '테이블', tables.list()), ...grp('c', '쓰는 코드', uses.list()), ...grp('b', '쓰이는 곳', used.list()), ...(k === 'v' ? [] : grp('v', '시험', tests.list()))]
      }
      if (k === 'r' && M.scope) {
        const s = M.scope
        return [...grp('c', '바뀐 파일', s.changed.map((f) => ({ id: s.tests.has(f) && isTest(f) ? 'v:' + f + '#' : 'f:' + f, lv: 'fact', why: ['바뀐 파일'] }))), ...grp('e', '스펙', s.specs), ...grp('t', '테이블', s.tables),
          s.report ? { g: 'v', t: '돌릴 시험', items: s.tests.size ? [...s.tests].map(([f, t]) => ({ id: 'v:' + f + '#', lv: 'fact', why: [t.why].concat(t.also || []), short: t.why, w: 0 })) : [{ id: 'n:#run', lv: 'none', why: ['시험을 고른 결과, 이 바뀐 파일에 돌릴 시험이 하나도 없어요.'], short: '고른 시험 없음', end: true }] }
            : { g: 'v', t: '돌릴 시험', items: [{ id: 'n:#wait', lv: 'none', why: ['이 change에서 돌릴 시험을 고른 결과가 아직 없어 시험을 보여주지 않아요.'], short: '고른 결과가 아직 없음', end: true }] }]
      }
      return []
    }
    const isTest = (f) => /(^|\/)(tests?|__tests__|e2e)\//.test(f) || /\.(test|spec)\.\w+$/.test(f)
    const tableWhy = (how, f, l) => (how ? '스펙 글에는 없지만, 이 스펙의 요구와 이어진 코드에 테이블 이름이 적혀 있어요 · ' + base(f) + ' ' + l + '번째 줄' : /\/e2e\/README\.md$/.test(f) ? '이 스펙의 시험 안내(e2e/README.md) ' + l + '번째 줄에 테이블 이름이 적혀 있어요.' : '스펙의 ' + l + '번째 줄에 테이블 이름이 적혀 있어요.')
    const tableShort = (how, f) => (how ? '이어진 코드에 이름' : /\/e2e\/README\.md$/.test(f) ? '시험 안내에 적힘' : '스펙에 적힘')
    const tablesOf = (R, s) => ((R && R.tables[s.p]) || []).map(([t, how, f, l]) => ({ id: 't:' + t, lv: 'fact', w: how ? 0 : 1, why: [tableWhy(how, f, l)], short: tableShort(how, f) }))

    /* 바뀐 범위 — 시작점은 change 나 파일 목록, 돌릴 시험은 고르는 도구(affected-tests)의 결과만 쓴다. 여기서 범위를 셈하지 않는다 */
    M.scopeOf = async function (name, report) {
      let fail = null
      const c = x.changes.findIndex((y) => y[0] === name), [C, R] = await Promise.all([core(), rel().catch((e) => { fail = e; return null })])
      const changed = report ? report.changed.slice() : c < 0 ? [] : [...new Set(x.changes[c][4].map((y) => x.code[y[0]][0]))]
      const S = { name, report: report && report.tests ? report : null, changed, files: new Set(changed), tests: new Map(), reqs: new Set() }, specs = bag(), tables = bag()
      if (c >= 0) x.changes[c][6].forEach((si) => { const p = x.order[si]; if (x.by[p]) specs.add('e:' + p, 'fact', '이 change가 고친 스펙 글이에요', 99) })
      x.specs.forEach((s) => s.reqs.forEach((q) => {
        if (q.links.some((l) => S.files.has(x.code[l[3]][0]))) { S.reqs.add(reqId(q)); specs.add('e:' + s.p, 'fact', '바뀐 파일의 코드나 시험이 이 스펙의 요구와 이어져 있어요', 1) } else if (q.ai.concat(q.ait).some((a) => S.files.has(a[0]))) { S.reqs.add(reqId(q)); specs.add('e:' + s.p, 'ai', 'AI가 바뀐 파일의 코드나 시험이 이 스펙의 요구와 이어져 있다고 추정했어요. 틀릴 수 있으니 코드를 열어 확인해 주세요.', 0.1) }
      }))
      changed.forEach((f) => (C.tables[C.at[f]] || []).forEach(([t, l]) => tables.add('t:' + t, 'fact', '코드의 ' + l + '번째 줄에 테이블 이름이 적혀 있어요 · ' + base(f), 1)))
      if (S.report) report.tests.forEach((t) => S.tests.set(testFile(t, S.files), t))
      Object.assign(S, { specs: specs.list(), tables: tables.list(), late: R && R.late, bad: fail })
      return S
    }
    M.near = near
    M.first = async (id) => { M.bad = null; lax = true; try { return await near(id) } finally { lax = false } }
    M.reqOf = reqOf
    return M
  }
  /* 고른 시험의 파일 자리 — 적혀 있으면 그대로. 없으면 자바 클래스 이름과 모듈로 찾고, 이름이 경로면 그것 */
  function testFile(t, changed) {
    if (t.file) return t.file
    const p = (t.path || [])[0]
    if (p && (t.why === '바뀐 시험' || !changed.has(p))) return p
    return t.test.includes('/') ? t.test : (t.module ? t.module + '/' : '') + 'src/test/java/' + t.test.replace(/\./g, '/') + '.java'
  }
  /* 붙여 넣은 것 → { changed, tests? … }. 도구의 결과(JSON)거나 한 줄에 하나씩 적은 파일 목록 */
  function readScope(text) {
    const t = String(text || '').trim()
    if (!t) throw new Error('입력한 내용이 없어요. 바뀐 파일 경로를 한 줄에 하나씩 적거나, 돌릴 시험을 고른 결과(JSON)를 붙여 넣어 주세요.')
    if (t[0] !== '{') return { changed: [...new Set(t.split('\n').map((l) => l.trim().replace(/^\.\//, '')).filter(Boolean))] }
    let j
    try { j = JSON.parse(t) } catch (e) { throw new Error('붙여 넣은 결과를 읽지 못했어요. 돌릴 시험을 고른 결과를 처음부터 끝까지 다시 붙여 넣어 주세요.') }
    if (j.ok === false) throw new Error('붙여 넣은 결과에 돌릴 시험을 고르지 못했다고 나와 있어요.' + (j.error ? ' ' + j.error : ''))
    if (j.format && j.format !== 'affected-tests/1') throw new Error('붙여 넣은 결과는 이 화면에서 읽을 수 없는 형식이에요. 바뀐 파일 경로를 한 줄에 하나씩 적으면 이어진 스펙을 볼 수 있어요.')
    const str = (v) => typeof v === 'string', r = Array.isArray(j.changed) && Array.isArray(j.tests) && j.tests.every((y) => y && str(y.test) && str(y.why)) ? tidy(j) : null
    if (!r || !r.changed.every(str)) throw new Error('돌릴 시험을 고른 결과가 아니에요. 바뀐 파일 목록과 고른 시험 목록이 모두 들어 있는 결과를 붙여 넣어 주세요.')
    return r
  }
  /* 도구의 답에서 그림이 쓰는 것만. 바뀐 파일은 { file } 이거나 경로, 다른 까닭은 { why } 이거나 글이다 */
  const tidy = (j) => {
    const l = (v) => (Array.isArray(v) ? v.filter((y) => y && typeof y === 'object') : []), at = (k) => (y) => (y && typeof y === 'object' ? y[k] : y)
    return { changed: j.changed.map(at('file')), tests: j.tests.map((t) => ({ ...t, also: (Array.isArray(t.also) ? t.also : []).map(at('why')).filter(Boolean) })), all: +j.all || 0, selected: +j.selected || j.tests.length, widened: l(j.widened), unmatched: l(j.unmatched) }
  }

  /* ───────── 그림 ───────── */
  window.CB_SPECGRAPH = function (h) {
    const { el, clear, add } = h
    const SVG = 'http://www.w3.org/2000/svg'
    const svg = (t, a) => { const n = document.createElementNS(SVG, t); Object.entries(a).forEach(([k, v]) => n.setAttribute(k, v)); return n }

    /* o: { x, doc, spec: 처음 스펙 경로, state: 주소의 상태, title(s), go(at), toAtlas(kind, at), gh(p, l), onState(글) } */
    function mount(box, o) {
      const x = o.x, M = model(x, o.doc)
      const narrow = () => box.clientWidth < 620
      let G, seq = 0, thin = narrow(), hide = new Set(), hist = [], zoom = 1, off = [0, 0], busy = false
      const dims = () => (thin ? { page: 4, first: 4, next: 4, W: 206, gw: 102, root: 300, pad: 6 } : { page: 6, first: 9, next: 8, W: 196, gw: 108, root: 190, pad: 20 })
      const H = 64, GH = 32, MH = 30, GAP = 8, RH = 78

      /* 이름 */
      function label(id) {
        const k = id[0], [p, n] = cut(id)
        if (k === 'e') { const s = x.by[p]; return { t: s ? o.title(s) : p, s: s ? s.id : p } }
        if (k === 'q') { const q = M.reqOf(id); return q ? { t: q.name, key: q.key !== q.name ? q.key : '', s: q.s.id } : { t: n, s: p } }
        if (k === 'n') return n.includes('#') || !p ? { t: p ? '찾지 못함' : '결과 없음', s: '' } : { t: '시험을 찾지 못한 요구 ' + n0(x.by[p].reqs.filter((q) => !q.tests && !q.ait.length).length) + '개', s: '' }
        if (k === 'r') return { t: M.scope ? M.scope.name : p, s: '' }
        if (k === 't') return { t: p.replace(/^public\./, ''), s: '' }
        return { t: n || base(p), s: n ? p : dir(p), mono: k !== 'v' || !n }
      }
      const kindOf = (N) => (N.g ? (N.g === 'b' ? 'c' : N.g) : N.k === 'f' ? 'c' : N.k === 'n' ? 'v' : N.k)
      const hidden = (N) => { for (let y = N; y && y.id !== G.root; y = G.n[y.up]) if (hide.has(kindOf(y)) || hide.has(y.lv)) return true; return false }

      /* 자리 — 세로줄(쪽 · 깊이)마다 비어 있는 곳 */
      const colX = (side, d) => {
        const D = dims()
        if (thin) { let X = 18; for (let i = 1; i < d; i++) X += (i % 2 ? D.gw : D.W) + 18; return X }
        let X = D.root / 2 + 30
        for (let i = 1; i < d; i++) X += (i % 2 ? D.gw : D.W) + 26
        return side > 0 ? X : -X - (d % 2 ? D.gw : D.W)
      }
      const inCol = (side, d) => Object.values(G.n).filter((N) => N.d === d && N.side === side)
      function free(side, d, need, want) {
        const min = thin ? RH + 14 : -1e9, list = inCol(side, d), ok = (y) => y >= min && list.every((N) => y + need + GAP <= N.y || y >= N.y + N.h + GAP)
        const c = [Math.max(want, min), min].concat(list.flatMap((N) => [N.y + N.h + GAP, N.y - GAP - need])).filter((y) => y > -1e8 && ok(y))
        return c.sort((a, b) => Math.abs(a - want) - Math.abs(b - want))[0]
      }
      const mk = (id, up, side, d, y, extra) => { const D = dims(), g = !!extra.g; return (G.n[id] = Object.assign({ id, up, side, d, x: colX(side, d), y, w: g ? D.gw : D.W, h: g ? GH : H, open: false }, extra)) }
      const itemsOf = (N) => G.groups[N.id]                                         // 갈래에 딸린 것 모두(자료에서 다시 찾을 수 있는 값)
      const heightOf = (n, more) => n * (H + GAP) - GAP + (more ? GAP + MH : 0)

      /* 갈래 하나를 연다: 앞에서 page 개를 놓고, 이미 그림에 있는 것은 선만 잇는다 */
      function openGroup(N, count, at, want) {
        const all = itemsOf(N), from = N.shown || 0, to = Math.min(all.length, from + count), fresh = [], D = N.d + 1
        for (const it of all.slice(from, to)) { if (G.n[it.id]) G.cross.push({ from: N.id, to: it.id, lv: it.lv, why: it.why, short: it.short || it.why[0] || '' }); else fresh.push(it) }
        N.shown = to; N.open = true
        const rest = all.length - to, need = fresh.length || rest ? heightOf(fresh.length, rest) - (fresh.length ? 0 : GAP) : 0
        let y = at != null ? at : need ? free(N.side, D, need, want != null ? want : N.y + N.h / 2 - need / 2) : 0
        const put = []
        fresh.forEach((it) => { put.push(mk(it.id, N.id, N.side, D, y, { k: it.id[0], lv: it.lv, why: it.why, short: it.short || it.why[0] || '', end: !!it.end })); y += H + GAP })
        if (rest) put.push(Object.assign(mk(N.id + '|+', N.id, N.side, D, y, { k: '+', rest }), { h: MH }))
        return put
      }
      const own = (id) => Object.values(G.n).filter((N) => N.up === id)
      function drop(id) {      // 아래에 딸린 것을 모두 거둔다
        const gone = [], was = new Map([[id, G.n[id]]])
        const walk = (y) => own(y).forEach((N) => { walk(N.id); gone.push(N.id); was.set(N.id, N); delete G.n[N.id]; delete G.groups[N.id] })
        walk(id)
        const orphan = G.cross.filter((c) => !was.has(c.from) && gone.includes(c.to))
        G.cross = G.cross.filter((c) => !was.has(c.from) && !gone.includes(c.to))
        orphan.forEach((c) => {  // 다른 갈래도 가리키던 것은 그 자리에 두고 그 갈래에 딸리게 한다 — 접었다고 이음까지 사라지거나 자리가 튀지 않게
          const N = G.n[c.from]
          if (!N) return
          if (G.n[c.to]) { G.cross.push(c); return }
          const o = was.get(c.to)
          Object.assign(mk(c.to, N.id, o.side, o.d, o.y, { k: c.to[0], lv: c.lv, why: c.why, short: c.short }), { x: o.x })
        })
      }
      async function branches(id, how) { return (await M[how || 'near'](id)).map((g) => ({ ...g, items: g.items.filter((it) => it.id !== id) })).filter((g) => g.items.length) }
      /* 노드 하나를 편다: 갈래를 놓고, 모두 합쳐 얼마 안 되면 갈래까지 연다 */
      async function openNode(N) {
        const back = upOf(N), gs = (await branches(N.id)).map((g) => ({ ...g, items: g.items.filter((it) => it.id !== back) })).filter((g) => g.items.length)   // 펼쳐 온 곳으로 되돌아가는 이음은 이미 그려져 있다
        if (!G.n[N.id] || N.open) return []
        const need = gs.length * (GH + GAP) - GAP, put = []
        N.open = true; N.kids = gs.length
        if (!gs.length) return []
        let y = free(N.side || 1, N.d + 1, need, N.y + N.h / 2 - need / 2)
        const made = gs.map((g) => { const id = N.id + '|' + g.g; G.groups[id] = g.items; const y0 = y; y += GH + GAP; return mk(id, N.id, N.side || 1, N.d + 1, y0, { g: g.g, t: g.t, n: g.items.length }) })
        put.push(...made)
        let left = dims().next
        for (const g of made) { const c = Math.min(g.n, dims().page); if (c > left) break; left -= c; put.push(...openGroup(g, c)) }
        return put
      }
      const upOf = (N) => { const g = G.n[N.up]; return g ? g.up : '' }

      /* 처음 — 가운데 하나와 갈래. 넓으면 양쪽으로, 좁으면 아래로 */
      async function start(root) {
        const D = dims(), gs = await branches(root, 'first')      // 읽지 못하면 지금 그림을 그대로 둔다
        G = { root, n: {}, groups: {}, cross: [], ops: [], sel: root, bad: M.bad ? String(M.bad.message || M.bad) : '' }   // bad: 이 그림을 그릴 때 읽지 못한 자료의 까닭
        G.n[root] = { id: root, k: root[0], up: '', side: 0, d: 0, x: thin ? 8 : -D.root / 2, y: thin ? 0 : -RH / 2, w: D.root, h: RH, open: true, lv: 'own', why: [] }
        const sides = thin ? [gs.map((g) => [g, 1])] : [gs.filter((g) => 'qvb'.includes(g.g)).map((g) => [g, 1]), gs.filter((g) => !'qvb'.includes(g.g)).map((g) => [g, -1])]
        if (!thin && (!sides[0].length || !sides[1].length)) { const all = gs, half = Math.ceil(all.length / 2); sides[0] = all.slice(0, half).map((g) => [g, 1]); sides[1] = all.slice(half).map((g) => [g, -1]) }
        for (const list of sides) {
          let left = D.first
          const plan = list.map(([g, side]) => { const c = Math.min(g.items.length, D.page), on = c <= left; if (on) left -= c; const items = on ? g.items.slice(0, c) : []; return { g, side, c: on ? c : 0, h: Math.max(GH, on ? heightOf(items.length, g.items.length > c) : 0) } })
          let y = thin ? RH + 16 : -(plan.reduce((n, p) => n + p.h + 16, -16)) / 2
          plan.forEach((p) => {
            const id = root + '|' + p.g.g
            G.groups[id] = p.g.items
            const N = mk(id, root, p.side, 1, thin && p.c ? y : y + p.h / 2 - GH / 2, { g: p.g.g, t: p.g.t, n: p.g.items.length })
            if (p.c) openGroup(N, p.c, y)
            y += p.h + 16
          })
        }
      }

      /* ── 움직임 ── */
      const note = (t) => { $say.textContent = t }
      async function run(what, fn) {
        if (busy) return
        busy = true
        const t0 = performance.now(), outer = !('sgRun' in $view.dataset); $view.dataset.sgRun = '1'; const slow = setTimeout(() => $view.setAttribute('aria-busy', 'true'), 120)
        try { await fn(); $view.dataset.sgMs = Math.round(performance.now() - t0) } catch (e) {
          note(''); clear($err)
          if (e && e.plain) add($err, el('p', { class: 'at-note', 'data-sg-nostart': '1', text: e.message }))
          else add($err, [el('p', { class: 'at-empty bad', text: '이어진 자료를 읽지 못했어요. ' + ((e && e.message) || e) + ' 「다시 읽기」를 눌러 주세요.' }), el('button', { type: 'button', class: 'btn sm', 'data-sg-retry': '1', onclick: () => { clear($err); $err.hidden = true; run(what, fn) } }, '다시 읽기')]); $err.hidden = false
        }
        clearTimeout(slow); $view.removeAttribute('aria-busy'); busy = false; if (outer) delete $view.dataset.sgRun
      }
      const act = (id, quiet) => {
        const N = G.n[id]
        if (!N) return Promise.resolve()
        return run('펼치기', async () => {
          if (!lost()) { clear($err); $err.hidden = true }      // 일부를 못 읽은 그림이면 그 알림은 펼친 뒤에도 남긴다
          const before = snap()
          let put = []
          if (N.k === '+') {
            const g = G.n[N.up]
            delete G.n[N.id]
            put = openGroup(g, dims().page * 2, null, N.y)       // 「더 보기」가 있던 자리부터 아래로 이어진다
            if (put[0]) G.sel = put[0].id
            G.ops.push('+' + g.id)
          } else if (N.open && N.d) {
            const n = own(id).length
            drop(id); N.open = false; N.shown = 0
            if (G.ops[G.ops.length - 1] === '>' + id) G.ops.pop(); else G.ops.push('<' + id)
            note(n ? name(N) + ' 갈래를 접었어요' : ''); G.sel = id
          } else if (!N.end) {
            put = N.g ? openGroup(N, dims().page) : await openNode(N)
            G.ops.push('>' + id); G.sel = id
            note(put.length ? name(N) + '에서 ' + n0(put.filter((y) => !y.g && y.k !== '+').length || put.length) + '개를 펼쳤어요' : name(N) + '에서 새로 펼칠 것이 없어요. 이어진 것은 이미 모두 그림에 있어요.')
          }
          hist.push(before); if (hist.length > 40) hist.shift()
          if (quiet) return
          paint(put.map((y) => y.id)); if (put.length) reveal(put, G.n[id])
        })
      }
      const lost = () => (x.bad ? String(x.bad.message || x.bad) : (G && G.bad) || '')
      /* 되돌릴 때 쓸 것. 붙여 넣은 범위는 이름이 같아도 저마다 다른 것이라 차례로 가린다 */
      const scopes = []
      const snap = () => JSON.stringify([G, M.scope ? scopes.indexOf(M.scope) : -1])
      function undo() {
        const s = hist.pop()
        if (!s) return
        const [g, sc] = JSON.parse(s)
        G = g; M.scope = scopes[sc] || null
        paint(); saveState(); focusSel(); told()
      }
      let redo = null            // 주소로 열다가 바뀐 범위를 읽지 못했을 때 — 「다시 읽기」는 그 범위부터 다시
      async function center(id, afresh) {
        await run('가운데로', async () => {
          const b = G ? snap() : ''
          await start(id)
          if (afresh) { M.scope = null; hide.clear() }
          if (b) hist.push(b)
          redo = null; paint(); middle(); note(name(G.n[id]) + ' — 가운데로 옮겼어요'); done(); await told()
        })
      }
      async function scopeOn(nameOf, report, look) {
        await run('범위', async () => {
          if (look) report = ((await o.doc('scopes')) || {})[nameOf]          // 고른 결과를 못 읽었던 자리에서 골랐으면 다시 읽고, 그래도 못 읽으면 멈춘다
          const s = await M.scopeOf(nameOf, report && report.tests ? tidy(report) : report), b = G ? snap() : '', old = M.scope
          if (!s.changed.length) throw Object.assign(new Error('이 change가 고친 코드가 이후에 삭제되거나 바뀌어 그림을 시작할 곳이 없어요. 다른 change를 고르거나 바뀐 파일 목록을 입력해 주세요.'), { plain: true })   // 읽기 실패가 아니라 다시 읽어도 같다
          M.scope = s
          try { await start('r:' + s.name) } catch (e) { M.scope = old; throw e }
          if (s.bad) G.bad = G.bad || String(s.bad.message || s.bad)
          scopes.push(s); redo = null
          if (b) hist.push(b)
          paint(); middle(); note('바뀐 파일 ' + n0(s.changed.length) + '개와 이어진 것을 보여요'); done(); await told()
        })
      }

      /* ── 틀 ── */
      clear(box)
      const btn = (key, t, fn, x2) => el('button', { type: 'button', class: 'btn sm', 'data-sg-do': key, onclick: fn, ...x2 }, t)
      const $say = el('p', { class: 'at-sr', role: 'status', 'aria-live': 'polite', 'data-sg-say': '1' })
      const $err = el('div', { class: 'sg-err', hidden: true, 'data-sg-err': '1' })
      const picking = (y) => { $pick.hidden = !y; $scope.setAttribute('aria-expanded', String(y)); if (y) picker(); else $scope.focus() }
      const $scope = btn('scope', '바뀐 범위 보기', () => picking($pick.hidden), { 'aria-expanded': 'false' })
      const $undo = btn('undo', '한 단계 되돌리기', undo), $pct = el('span', { class: 'num sg-pct' })
      const $lines = svg('svg', { class: 'sg-lines', 'aria-hidden': 'true' })
      const $world = el('div', { class: 'sg-world', role: 'tree', 'aria-label': '이어진 것을 펼치는 그림' })
      const $size = el('div', { class: 'sg-size' }, [$world])
      const $view = el('div', { class: 'sg-view', 'data-sg-view': '1' }, [$size])
      const $side = el('aside', { class: 'sg-side', 'data-sg-side': '1' })
      const $filter = el('div', { class: 'sg-filter' })
      const $pick = el('div', { class: 'sg-pick', hidden: true })
      $world.appendChild($lines)
      add(box, el('div', { class: 'sg', 'data-sg': '1' }, [
        el('div', { class: 'sg-bar' }, [$undo, btn('first', '처음 그림으로', () => center('e:' + o.spec, true)), $scope,
          el('span', { class: 'sg-zoom' }, [btn('out', '−', () => zoomTo(zoom / 1.25), { 'aria-label': '작게' }), $pct, btn('in', '+', () => zoomTo(zoom * 1.25), { 'aria-label': '크게' }), btn('fit', '전체 맞추기', fit)])]),
        $pick, $filter, $err, el('div', { class: 'sg-two' }, [$view, $side]), $say]))

      /* 바뀐 범위의 시작점 고르기 */
      async function picker() {
        let ready, miss = null
        try { ready = (await o.doc('scopes')) || {} } catch (e) { ready = {}; miss = e }       // 없으면 null, 읽지 못하면 오류 — 가른다
        clear($pick)
        const names = Object.keys(ready).filter((n) => ready[n] && Array.isArray(ready[n].changed)), rest = x.changes.filter((c) => c[4].length && !names.includes(c[0]))
        const sel = el('select', { id: 'sgChange' }, [el('option', { value: '', text: 'change 고르기' }), names.length ? el('optgroup', { label: '돌릴 시험을 고른 change' }, names.map((n) => el('option', { value: n, text: n }))) : null,
          rest.length ? el('optgroup', { label: miss ? '돌릴 시험을 고른 결과를 읽지 못한 change' : '시험을 고른 결과 없는 change' }, rest.slice(0, 200).map((c) => el('option', { value: c[0], text: c[0] + (c[1] ? ' · ' + c[1] : '') }))) : null])
        const ta = el('textarea', { id: 'sgPaste', rows: '3', spellcheck: 'false', placeholder: 'server/lib/store.js' }), bad = el('p', { class: 'at-note bad', role: 'alert' })
        const close = () => picking(false)
        sel.addEventListener('change', () => { if (sel.value) { close(); scopeOn(sel.value, ready[sel.value], !!miss) } })
        add($pick, [el('div', null, [el('label', { for: 'sgChange', text: '병합된 change 고르기' }), sel,
          miss ? el('p', { class: 'at-note bad', role: 'alert', 'data-sg-noscope': '1', text: '돌릴 시험을 고른 결과를 읽지 못했어요. ' + (miss.message || miss) + ' 「다시 읽기」를 눌러 주세요.' }) : null, miss ? btn('rescope', '다시 읽기', picker) : null]),
          el('div', null, [el('label', { for: 'sgPaste', text: '바뀐 파일 경로 또는 돌릴 시험을 고른 결과(JSON)' }), ta, bad, btn('paste', '그림에 보기', () => { bad.textContent = ''; try { const r = readScope(ta.value); close(); scopeOn('붙여 넣은 범위', r) } catch (e) { bad.textContent = e.message } })])])
        sel.focus()
      }

      /* ── 그리기 ── */
      const els = new Map()
      const name = (N) => (N.g ? N.t : N.k === '+' ? '나머지' : label(N.id).t)
      function markOf(N) {
        const s = M.scope
        if (!s || N.g || N.k === '+' || N.k === 'n' || N.k === 'r') return null
        const [p] = cut(N.id)
        if (N.k === 'v' && s.tests.has(p)) return ['run', '돌릴 시험']
        if ('cfv'.includes(N.k) && s.files.has(p)) return ['chg', '바뀐 곳']
        if (N.k === 'q' ? s.reqs.has(N.id) : N.k === 'e' ? s.specs.some((y) => y.id === N.id) : N.k === 't' && s.tables.some((y) => y.id === N.id)) return ['hit', '영향 가능']
        return ['far', '']
      }
      const testMark = (N) => { const q = N.k === 'q' && M.reqOf(N.id); return !q ? '' : q.tlv === 'fact' ? '시험 ' + q.tests : q.tlv === 'ai' ? '시험은 AI 추정뿐' : q.tlv === 'change' ? '시험은 change만 같음' : '이어진 시험 못 찾음' }
      function face(N) {
        if (N.g) return [el('b', { text: N.t }), el('span', { class: 'num', text: n0(N.n) }), el('i', { class: 'sg-fold', 'aria-hidden': 'true', text: N.open ? '−' : '+' })]
        if (N.k === '+') return [el('span', { text: '더 보기 · 나머지 ' + n0(N.rest) + '개' })]
        const L = label(N.id), m = markOf(N), under = N.d ? N.short || '' : L.s, tm = testMark(N)
        return [el('span', { class: 'sg-n-k' }, [el('span', { class: 'sg-k', text: kindName(N.k) }), N.lv in LV && N.lv !== 'fact' ? el('span', { class: 'sg-lv ' + N.lv, text: LV[N.lv] }) : null, m && m[1] ? el('span', { class: 'sg-m', text: m[1] }) : null, tm ? el('span', { class: 'sg-tm' + (/못 찾음/.test(tm) ? ' none' : ''), text: tm }) : null]),
          el('span', { class: 'sg-n-t' + (L.mono ? ' mono' : '') }, [L.key ? el('b', { class: 'mono', text: L.key + ' ' }) : null, L.t]), under ? el('span', { class: 'sg-n-w', text: under }) : null, N.end || !N.d ? null : el('i', { class: 'sg-fold', 'aria-hidden': 'true', text: N.open ? '−' : '+' })]
      }
      function said(N) {      // 읽어 주는 글 — 선의 모양을 볼 수 없는 사람도 까닭과 확실한 정도를 안다
        if (N.g) return N.t + ' ' + n0(N.n) + '개'
        if (N.k === '+') return '더 보기, 나머지 ' + n0(N.rest) + '개'
        const L = label(N.id), m = markOf(N)
        return [kindName(N.k) + ' ' + (L.key ? L.key + ' ' : '') + L.t, N.d ? N.short : '가운데', N.lv in LV ? LV[N.lv] : N.lv === 'none' ? '찾지 못함' : '', m && m[1], testMark(N)].filter(Boolean).join(', ')
      }
      const order = () => { const out = [], walk = (id) => own(id).sort((a, b) => a.y - b.y).forEach((N) => { if (!hidden(N)) { out.push(N); walk(N.id) } }); out.push(G.n[G.root]); const top = own(G.root).sort((a, b) => b.side - a.side || a.y - b.y); top.forEach((N) => { if (!hidden(N)) { out.push(N); walk(N.id) } }); return out }
      function paint(fresh = []) {
        const all = Object.values(G.n).filter((N) => !hidden(N)), seen = new Set(), list = order(), pad = dims().pad
        const x0 = Math.min(...all.map((N) => N.x)) - pad, y0 = Math.min(...all.map((N) => N.y)) - pad, x1 = Math.max(...all.map((N) => N.x + N.w)) + pad, y1 = Math.max(...all.map((N) => N.y + N.h)) + pad
        const sx = $view.scrollLeft, sy = $view.scrollTop, dx = off[0] - x0, dy = off[1] - y0       // 왼쪽 · 위로 자라면 그만큼 밀어 보던 자리를 지킨다
        off = [x0, y0]; G.box = [x1 - x0, y1 - y0]
        list.forEach((N, i) => {
          seen.add(N.id)
          let n = els.get(N.id)
          if (!n) {
            n = el('div', { role: 'treeitem', 'data-sg-n': N.id })
            n.addEventListener('click', (e) => { const M2 = G.n[N.id]; if (!M2) return; const fold = e.target.closest('.sg-fold'), was = G.sel === N.id; if (M2.k === '+' || fold || !M2.open || was) { select(N.id); act(N.id).then(done) } else select(N.id) })
            els.set(N.id, n); $world.appendChild(n)
          }
          const m = markOf(N), can = !N.end && N.k !== '+' && N.d > 0
          n.className = 'sg-n k-' + (N.g ? 'g' : N.k === '+' ? 'more' : N.k) + ' ' + (N.lv || 'own') + (N.d ? '' : ' root') + (m ? ' m-' + m[0] : '') + (G.sel === N.id ? ' on' : '') + (fresh.includes(N.id) ? ' new' : '')
          n.style.cssText = `left:${N.x - x0}px;top:${N.y - y0}px;width:${N.w}px;height:${N.h}px`
          n.tabIndex = G.sel === N.id ? 0 : -1
          n.setAttribute('aria-level', N.d + 1); n.setAttribute('aria-selected', String(G.sel === N.id)); n.setAttribute('aria-label', said(N))
          n.setAttribute('aria-posinset', i + 1); n.setAttribute('aria-setsize', list.length)
          if (can) n.setAttribute('aria-expanded', String(!!N.open)); else n.removeAttribute('aria-expanded')
          n.title = N.g || N.k === '+' ? '' : label(N.id).t + (N.why && N.why.length ? '\n' + N.why.join('\n') : '')
          add(clear(n), face(N))
        })
        els.forEach((n, id) => { if (!seen.has(id)) { n.remove(); els.delete(id) } })
        lines(all, x0, y0)
        $world.style.width = G.box[0] + 'px'; $world.style.height = G.box[1] + 'px'
        scale()
        $view.scrollLeft = sx + dx * zoom; $view.scrollTop = sy + dy * zoom
        $undo.disabled = !hist.length
        $view.dataset.sgCount = all.length
        filters(); side()
      }
      /* 이미 그림에 있는 것으로 가는 선 — 세로줄 사이의 틈과 상자 사이의 빈 줄로만 지나, 상자 뒤로 숨지 않는다 */
      function around(all, A, B, x0, y0) {
        const ac = A.x + A.w / 2, bc = B.x + B.w / 2, r = bc >= ac ? 1 : -1, ax = r > 0 ? A.x + A.w : A.x, bx = r > 0 ? B.x : B.x + B.w, ay = A.y + A.h / 2, by = B.y + B.h / 2
        const step = thin ? 9 : 13, ga = ax + r * step, gb = bx - r * step, lo = Math.min(ga, gb), hi = Math.max(ga, gb), mid = all.filter((N) => N !== A && N !== B && N.x < hi && N.x + N.w > lo)
        const clean = (y) => mid.every((N) => y < N.y - 2 || y > N.y + N.h + 2), way = [by, ay].concat(mid.flatMap((N) => [N.y - 4, N.y + N.h + 4])).filter(clean).sort((a, b) => Math.abs(a - ay) + Math.abs(a - by) - Math.abs(b - ay) - Math.abs(b - by))[0]
        const pts = [[ax, ay], [ga, ay], [ga, way], [gb, way], [gb, by], [bx, by]].map(([a, b]) => [a - x0, b - y0]).filter((p, i, l) => !i || p[0] !== l[i - 1][0] || p[1] !== l[i - 1][1])
        return pts.map((p, i) => {
          if (!i || i === pts.length - 1) return (i ? 'L' : 'M') + p[0] + ' ' + p[1]
          const q = (o) => { const d = Math.hypot(o[0] - p[0], o[1] - p[1]), k = Math.min(7, d / 2) / d; return (p[0] + (o[0] - p[0]) * k) + ' ' + (p[1] + (o[1] - p[1]) * k) }
          return 'L' + q(pts[i - 1]) + 'Q' + p[0] + ' ' + p[1] + ' ' + q(pts[i + 1])
        }).join('')
      }
      function lines(all, x0, y0) {
        clear($lines)
        const has = new Set(all.map((N) => N.id)), P = (a, b, r) => { const m = Math.max(24, Math.abs(b[0] - a[0]) / 2) * r; return `M${a[0]} ${a[1]}C${a[0] + m} ${a[1]} ${b[0] - m} ${b[1]} ${b[0]} ${b[1]}` }
        const draw = (d, cls, data) => $lines.appendChild(svg('path', { d, class: 'sg-l ' + cls, ...data }))
        all.forEach((N) => {
          const U = G.n[N.up]
          if (!U || !has.has(U.id)) return
          const r = N.side || 1, b = [(r > 0 ? N.x : N.x + N.w) - x0, N.y + N.h / 2 - y0]
          if (thin && !U.d) { const X = 8 - x0; draw(`M${X} ${U.y + U.h - y0}V${b[1]}H${b[0]}`, 'own', { 'data-sg-l': N.id }); return }
          if (N.d !== U.d + 1 || N.side !== (U.side || N.side)) { draw(around(all, U, N, x0, y0), N.lv, { 'data-sg-l': N.id }); return }
          draw(P([(r > 0 ? U.x + U.w : U.x) - x0, U.y + U.h / 2 - y0], b, r), N.g || N.k === '+' ? 'own' : N.lv, { 'data-sg-l': N.id })
        })
        G.cross.forEach((c) => {
          const A = G.n[c.from], B = G.n[c.to]
          if (!A || !B || !has.has(A.id) || !has.has(B.id) || hide.has(c.lv)) return
          draw(around(all, A, B, x0, y0), c.lv + ' cross' + (G.sel === B.id || G.sel === A.id || G.sel === A.up ? ' on' : ''), { 'data-sg-cross': c.from + ' ' + c.to })
        })
      }
      /* 감추기 — 종류와 근거. 자리는 그대로 두어 다시 보이면 제자리에 나온다 */
      function filters() {
        const chip = (k, t, cls) => el('button', { type: 'button', class: 'lv-chip sg-c ' + (cls || ''), 'aria-pressed': String(!hide.has(k)), 'data-sg-show': k, onclick: () => { if (hide.has(k)) hide.delete(k); else hide.add(k); if (hidden(G.n[G.sel] || {})) G.sel = G.root; paint(); saveState(); const y = $filter.querySelector(`[data-sg-show="${k}"]`); if (y) y.focus() } }, [cls ? el('i', { class: 'sg-key ' + cls, 'aria-hidden': 'true' }) : null, t])
        add(clear($filter), [el('div', { class: 'lv-chips', role: 'group', 'aria-label': '보일 종류' }, SHOW.map(([k, t]) => chip(k, t))), el('div', { class: 'lv-chips', role: 'group', 'aria-label': '선의 뜻과 보일 근거' }, Object.keys(LV).map((k) => chip(k, LV[k], k)))])
      }
      /* 고른 것 — 왜 이어졌는지 · 갈 곳 */
      function side() {
        const N = G.n[G.sel] || G.n[G.root], kids = [], s = M.scope
        if (N.g || N.k === '+') {
          const U = G.n[N.g ? N.up : G.n[N.up].up]
          kids.push(el('p', { class: 'sg-s-k', text: name(U) }), el('h4', { text: N.g ? N.t + ' ' + n0(N.n) + '개' : '나머지 ' + n0(N.rest) + '개' }), el('p', { class: 'faint small', text: '누르면 이어진 것이 펼쳐지고, 펼친 것을 다시 누르면 접혀요.' }))
        } else {
          const L = label(N.id), [p, n] = cut(N.id), owner = G.n[upOf(N)], why = []
          if (owner && N.k !== 'n') why.push([name(owner), N.lv, N.why])
          G.cross.filter((c) => c.to === N.id).forEach((c) => { const g = G.n[c.from]; if (g) why.push([name(G.n[g.up]), c.lv, c.why]) })
          kids.push(el('p', { class: 'sg-s-k', text: kindName(N.k) + (L.key ? ' · ' + L.key : '') }), el('h4', { class: L.mono ? 'mono' : '', text: L.t }), L.s ? el('p', { class: 'faint small mono', text: L.s }) : null)
          if (N.k === 'q') { const q = M.reqOf(N.id); kids.push(el('p', { class: 'small', 'data-sg-cover': q.tlv, text: q.tlv === 'none' ? '이어진 시험을 찾지 못했어요. 시험이 없다는 뜻은 아니에요.' : '확인하는 시험: ' + testMark(N).replace(/^시험은? ?/, '').replace(/^(\d+)$/, '$1개') })) }
          if (N.k === 'n') kids.push(el('p', { class: 'small', text: N.why.join(' ') }))
          if (!N.d && !own(N.id).length) kids.push(el('p', { class: 'small', 'data-sg-alone': '1', text: '이어진 것을 찾지 못했어요. 관계가 없다는 뜻은 아니에요. 스펙 글에 다른 스펙이나 테이블 이름을 적거나, 시험에 요구 번호를 적어 주세요. 다음 자동 갱신 때 이어져요.' }))
          if (N.k === 'r') kids.push(scopeSays(s))
          if (why.length) kids.push(el('div', { class: 'sg-why', 'data-sg-why': '1' }, [el('h5', { text: '왜 이어졌나요?' }), el('ul', null, why.map(([who, lv, list]) => el('li', null, [el('span', { class: 'sg-who' }, [el('i', { class: 'sg-key ' + lv, 'aria-hidden': 'true' }), who + (lv in LV ? ' · ' + LV[lv] : '')]), ...list.map((t) => el('span', { class: 'small', text: t }))])))]))
          const to = []
          const line = 'cv'.includes(N.k) && n ? (x.code.find((c) => c[0] === p && c[1] === n) || [])[2] : 0, url = N.k === 'e' || 'cfv'.includes(N.k) ? o.gh(p, line) : ''
          if (N.d && !N.end && N.k !== 'n') to.push(btn('center', '가운데로 옮기기', () => center(N.id)))
          if (N.d && !N.end) to.push(btn('fold', N.open ? '접기' : '펼치기', () => act(N.id).then(done)))
          if (N.k === 'e') to.push(btn('text', '요구 목록 보기', () => o.go({ t: 'e', id: p })))
          if (N.k === 'q') to.push(btn('text', '요구 보기', () => o.go({ t: 'q', id: p + '#' + n })))
          if ('cf'.includes(N.k)) to.push(btn('place', '아키텍처에서 보기', () => o.toAtlas('map', N.k === 'c' && line ? { t: 's', id: p + '#' + n + '#' + line } : { t: 'f', id: p })))
          if (N.k === 't') to.push(btn('place', 'ERD에서 보기', () => o.toAtlas('erd', { t: 't', id: p })))
          if (url) to.push(el('a', { class: 'btn sm', href: url, target: '_blank', rel: 'noopener', 'data-sg-do': 'gh' }, 'GitHub 에서 보기'))
          if (to.length) kids.push(el('div', { class: 'sg-to' }, to))
        }
        add(clear($side), kids)
      }
      function scopeSays(s) {
        const r = s.report
        return el('div', { class: 'small', 'data-sg-scope': s.name }, [el('p', { text: '바뀐 파일 ' + n0(s.changed.length) + '개 · 이어진 스펙 ' + n0(s.specs.length) + '개 · 이어진 테이블 ' + n0(s.tables.length) + '개' }),
          r ? el('p', null, el('b', { text: '돌릴 시험 ' + n0(r.selected) + '개' + (r.all ? ' / 전체 ' + n0(r.all) + '개' : '') })) : el('p', { text: '돌릴 시험을 고른 결과가 아직 없어요. 스펙과 이어진 시험은 스펙을 펼쳐 확인해 주세요.' }),
          r && r.widened.length ? el('div', null, [el('h5', { text: '시험을 더 고른 까닭' }), el('ul', null, r.widened.slice(0, 6).map((w) => el('li', null, [el('span', { class: 'mono', text: base(String(w.file || '')) }), ' ' + (w.why || '') + ' · 시험 ' + n0(w.tests)])))]) : null,
          r && r.unmatched.length ? el('div', null, [el('h5', { text: '이어진 시험을 못 찾은 파일' }), el('ul', null, r.unmatched.slice(0, 6).map((w) => el('li', null, [el('span', { class: 'mono', text: base(String(w.file || '')) }), ' ' + (w.why || '')])))]) : null])
      }

      /* ── 보는 자리 ── */
      function scale() { $world.style.transform = 'scale(' + zoom + ')'; $size.style.width = G.box[0] * zoom + 'px'; $size.style.height = G.box[1] * zoom + 'px'; $pct.textContent = Math.round(zoom * 100) + '%' }
      function zoomTo(z) { const cx = ($view.scrollLeft + $view.clientWidth / 2) / zoom, cy = ($view.scrollTop + $view.clientHeight / 2) / zoom; zoom = Math.min(1.6, Math.max(0.35, z)); scale(); $view.scrollLeft = cx * zoom - $view.clientWidth / 2; $view.scrollTop = cy * zoom - $view.clientHeight / 2 }
      function fit() { zoomTo(Math.min(1, $view.clientWidth / G.box[0], $view.clientHeight / G.box[1])) }
      function middle() { const R = G.n[G.root]; if (thin) { $view.scrollLeft = 0; $view.scrollTop = 0; return } if (G.box[0] > $view.clientWidth && zoom === 1) { zoom = Math.max(0.8, $view.clientWidth / G.box[0]); scale() } $view.scrollLeft = (R.x + R.w / 2 - off[0]) * zoom - $view.clientWidth / 2; $view.scrollTop = (R.y + R.h / 2 - off[1]) * zoom - $view.clientHeight / 2 }
      /* 새로 펼친 것이 보이게 — 이미 다 보이면 움직이지 않는다 */
      function reveal(put, from) {
        const wide = (l) => Math.max(...l.map((N) => N.x + N.w)) - Math.min(...l.map((N) => N.x)), both = from ? [from, ...put] : put
        const list = wide(both) * zoom > $view.clientWidth ? put : both       // 좁아서 다 안 들어가면 새로 나온 것부터
        const l = Math.min(...list.map((N) => N.x)) - off[0], r = Math.max(...list.map((N) => N.x + N.w)) - off[0], t = Math.min(...list.map((N) => N.y)) - off[1], b = Math.max(...list.map((N) => N.y + N.h)) - off[1]
        const one = (pos, size, a, z) => (z - a > size ? (a < pos || a > pos + size * 0.6 ? a - 12 : pos) : a < pos ? a - 12 : z > pos + size ? z - size + 12 : pos)
        const calm = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches
        $view.scrollTo({ left: one($view.scrollLeft, $view.clientWidth, l * zoom, r * zoom), top: one($view.scrollTop, $view.clientHeight, t * zoom, b * zoom), behavior: calm ? 'auto' : 'smooth' })
      }
      function select(id) { G.sel = id; els.forEach((n, k) => { n.classList.toggle('on', k === id); n.tabIndex = k === id ? 0 : -1; n.setAttribute('aria-selected', String(k === id)) }); side() }
      const focusSel = () => { const n = els.get(G.sel); if (n) n.focus({ preventScroll: true }) }
      const done = () => { focusSel(); saveState() }

      $world.addEventListener('keydown', (e) => {
        const N = G.n[G.sel]
        if (!N || e.altKey || e.ctrlKey || e.metaKey) return
        const list = order(), i = list.indexOf(N), to = (Y) => { if (Y) { select(Y.id); focusSel(); reveal([Y]) } }
        const k = e.key, go = { ArrowDown: () => to(list[i + 1]), ArrowUp: () => to(list[i - 1]), Home: () => to(list[0]), End: () => to(list[list.length - 1]),
          ArrowRight: () => { if (N.k === '+' || (!N.open && !N.end)) act(N.id).then(done); else to(own(N.id).filter((y) => !hidden(y)).sort((a, b) => a.y - b.y)[0]) },
          ArrowLeft: () => { if (N.open && N.d) act(N.id).then(done); else to(G.n[N.up]) },
          Enter: () => act(N.id).then(done), ' ': () => act(N.id).then(done) }[k]
        if (go) { e.preventDefault(); go() }
      })

      /* ── 주소 — 가운데 것과 펼친 차례를 적는다. 길면 앞의 것까지만 ── */
      const short = (t) => t.replace(/openspec\/specs\/([^/]+)\/spec\.md/g, '@$1'), long = (t) => t.replace(/@([^/#|~]+)/g, 'openspec/specs/$1/spec.md')
      function saveState() {
        const root = G.root === 'r:붙여 넣은 범위' ? 'e:' + o.spec : G.root, parts = [root === G.root && root !== 'e:' + o.spec ? root : '', [...hide].join('.')]
        let out = parts.map(short).join('~')
        if (root === G.root) for (const op of G.ops) { const t = out + '~' + short(op.replace(/~/g, '')); if (t.length > 1500) break; out = t }
        o.onState(out === '~' ? '' : out)
      }
      async function restore(text) {
        const [root, hid, ...ops] = String(text || '').split('~').map(long)
        ;(hid || '').split('.').filter((k) => k in LV || SHOW.some((y) => y[0] === k)).forEach((k) => hide.add(k))
        let miss = null
        if (/^r:/.test(root || '')) {
          const n = root.slice(2)
          let got = {}
          try { got = (await o.doc('scopes')) || {} } catch (e) { miss = e }
          if (!miss) await scopeOn(n, got[n])
        } else await start(root && (root[0] === 'e' ? x.by[root.slice(2)] : 'qcftv'.includes(root[0])) ? root : 'e:' + o.spec)
        const fell = miss || !G || (/^r:/.test(root || '') && G.root !== root)               // 범위를 못 읽었으면 펼친 차례도 맞지 않는다 — 다시 읽은 뒤에
        redo = fell ? () => restore(text) : null
        if (fell) { await start('e:' + o.spec); if (miss) G.bad = G.bad || String(miss.message || miss); paint(); return }
        paint()
        for (const op of ops) {
          const id = op.slice(1), at = op[0] === '+' ? id + '|+' : id, N = G.n[at]
          if (N && (op[0] === '<') === !!N.open) await act(at, true)
        }
      }

      /* 첫 그림 위의 알림 — 자료가 아직 없음 · 앞선 판 · 읽지 못함을 가른다 */
      async function told(keep) {
        let bad = lost(), R = null
        if (!bad) try { R = await M.rel() } catch (e) { bad = String((e && e.message) || e) }
        if (keep && !bad && !$err.hidden) return          // 주소의 범위를 열지 못한 까닭을 지우지 않는다
        clear($err); $err.hidden = true
        if (bad) {
          add($err, [el('p', { class: 'at-empty bad', text: '이어진 자료를 읽지 못했어요. ' + bad + ' 「다시 읽기」를 눌러 주세요.' }), el('button', { type: 'button', class: 'btn sm', 'data-sg-retry': '1', onclick: () => (x.bad ? x.again() : run('다시', again)) }, '다시 읽기')])
          $err.hidden = false; return
        }
        if (!R) add(clear($err), el('p', { class: 'at-note', 'data-sg-norel': '1', text: '스펙끼리 또는 스펙과 테이블이 어떻게 이어졌는지는 아직 준비되지 않았어요. 요구와 코드, 시험이 이어진 모습은 볼 수 있어요. 나중에 다시 확인해 주세요.' }))
        else if (R.late) add(clear($err), el('p', { class: 'at-note', text: '스펙끼리 또는 스펙과 테이블이 이어진 모습만 현재 글보다 이전 버전(' + String(R.commit).slice(0, 8) + ')을 기준으로 보여요.' }))
        if (!R || R.late) $err.hidden = false
      }
      async function again() {
        clear($err); $err.hidden = true
        if (redo) { busy = false; await redo(); busy = true } else await start(G.root)
        paint(); middle(); await told(true)
      }
      const ready = run('처음', async () => {
        busy = false
        await restore(o.state)
        busy = true
        hist = []; G.sel = G.root; paint(); middle()
        await told(true)
      })
      return { ready, state: () => G, positions: () => Object.fromEntries(Object.values(G.n).map((N) => [N.id, [N.x, N.y]])) }
    }
    return { mount }
  }
  window.CB_SPECGRAPH.model = model
  window.CB_SPECGRAPH.readScope = readScope
  window.CB_SPECGRAPH.testFile = testFile
})()
