// (v1.29 architecture-explorer) 「아키텍처」 칸 — 저장소마다 구성 요소 지도 · ERD. (v1.42) 스펙 문서는 「스펙」 칸(specs.js)으로 옮겼고, 자료는 여기서 함께 읽는다. app.js 가 도우미를 넘겨 부른다(window.CB_ATLAS(h)).
// 현황(마지막 갱신 · 바탕 커밋 · 상태)은 시트 탭 「아키텍처」, 자료는 탭 「아키텍처 <약칭>」에서 볼 때만 읽는다(SRC.atlasDoc — sheets.js).
// 읽는 순서: 첫 그림(주요 폴더와 연결) → 폴더 → 파일 → 함수. 한 번에 다 그리지 않는다 — 그림은 주요 폴더(열넷까지)와 폴더마다 굵은 연결 둘,
// 나머지는 「쓰는 곳 → 지금 → 쓰이는 곳」 세 칸과 「더 보기」로. 어느 폴더가 주요한지는 수집기 쪽 도구가 폴더 나무의 크기로 정한다.
(function () {
  'use strict'
  window.CB_ATLAS = function (h) {
    const { S, $, el, clear, svgIcon, mdBox, rel, fmtFull, parseTime } = h
    const COLS = ['저장소', '자료', '상태', '마지막 갱신', '바탕 커밋', '걸린 초', '요약', '실패 까닭', '실패한 때', '지금 커밋', '앞선 커밋', '확인한 때', 'GitHub', '자료 탭']
    const KIND = 'atlas-refresh'
    const DOCS = [['map', '구성 요소 지도'], ['erd', 'ERD'], ['specs', '스펙 문서']], MINE = DOCS.slice(0, 2)   // 스펙 문서는 「스펙」 칸이 보인다
    const KO = Object.fromEntries(DOCS), SYM = { f: '함수', m: '메서드', c: '클래스' }
    const QUIET_MS = 3 * 3600e3
    const A = { rows: null, sig: '', repo: '', doc: 'map', at: null, back: [], q: '', set: 0, group: '', more: {}, cache: {}, idx: {}, seq: 0 }
    const PIC = 'M4 4h7v6H4zM13 14h7v6h-7zM7.5 10v4a3 3 0 0 0 3 3H13'
    const str = (v) => (v == null ? '' : String(v).trim())
    const base = (p) => p.slice(p.lastIndexOf('/') + 1), dir = (p) => (p.includes('/') ? p.slice(0, p.lastIndexOf('/')) : '')
    const n0 = (n) => Number(n || 0).toLocaleString('ko-KR')

    /* ── 현황 ── */
    function norm(g) {
      const doc = DOCS.find((d) => d[1] === str(g['자료']))
      if (!str(g['저장소']) || !doc) return null
      return { repo: str(g['저장소']), doc: doc[0], state: str(g['상태']), at: parseTime(g['마지막 갱신']), atText: str(g['마지막 갱신']), commit: str(g['바탕 커밋']), sec: str(g['걸린 초']),
        sum: str(g['요약']), err: str(g['실패 까닭']), errAt: parseTime(g['실패한 때']), head: str(g['지금 커밋']), behind: parseInt(g['앞선 커밋'], 10) || 0,
        seen: parseTime(g['확인한 때']), gh: str(g.GitHub), ready: !!str(g['자료 탭']) || S.preview }
    }
    const on = () => !!(A.rows && A.rows.length)
    const row = (doc = A.doc, repo = A.repo) => (A.rows || []).find((r) => r.repo === repo && r.doc === doc)
    const repos = () => [...new Set((A.rows || []).map((r) => r.repo))]
    function apply(rows) {
      A.rows = rows
      if (on()) ensureDom()
      if ($('spTab-atlas')) $('spTab-atlas').hidden = !on()
      if (!on()) return
      if (!repos().includes(A.repo)) { const u = fromUrl(); Object.assign(A, { repo: repos().includes(u.repo) ? u.repo : repos()[0], doc: u.doc === 'erd' ? 'erd' : 'map', at: u.at && u.at.t !== 'e' ? u.at : null }) }
      const sig = JSON.stringify(rows)
      if (sig !== A.sig) { A.sig = sig; if (S.space === 'atlas') render() }
    }
    function fromUrl() {
      try { const q = new URLSearchParams(location.search); return { repo: q.get('ar') || '', doc: q.get('ad') || '', at: unpackAt(q.get('an')) } } catch (e) { return { repo: '', doc: '', at: null } }
    }
    const unpackAt = (t) => { const m = /^([dxfste]):([\s\S]*)$/.exec(t || ''); return m ? { t: m[1], id: m[2] } : null }
    function toUrl() {
      try {
        const u = new URL(location.href), put = (k, v) => (v ? u.searchParams.set(k, v) : u.searchParams.delete(k)), here = S.space === 'atlas'
        put('ar', here && A.repo); put('ad', here && A.doc !== 'map' && A.doc); put('an', here && A.at && A.at.t + ':' + A.at.id)
        history.replaceState(null, '', u.pathname + u.search + u.hash)
      } catch (e) { /* 없음 */ }
    }

    /* ── 자료 읽기 — 같은 갱신 판은 한 번만 ── */
    const PART = (name) => (name === 'erd' ? 'erd' : /^(spec|trace|groups|rel$|scopes$)/.test(name) ? 'specs' : 'map')
    function doc(name, repo = A.repo) {
      const r = row(PART(name), repo), key = repo + '\n' + name + '\n' + (r ? r.atText + (name === 'notes' || name === 'groups' ? r.sum : '') : '') + (name === 'scopes' ? Math.floor(Date.now() / 60000) : '')   // 설명은 자료보다 나중에 채워진다 — 요약의 셈이 바뀌면 다시 읽음. 고른 시험(scopes)은 따로 실려서 1분마다 새로 본다
      if (!A.cache[key]) {
        A.cache[key] = h.src().atlasDoc(repo, name)
        A.cache[key].catch(() => { delete A.cache[key] })
        const keys = Object.keys(A.cache)
        if (keys.length > 24) delete A.cache[keys[0]]
      }
      return A.cache[key]
    }
    const NONE = { left: 0, p: [], t: {}, d: {}, f: {}, s: {}, r: {}, commit: '' }
    const notes = async () => (await doc('notes').catch(() => null)) || NONE
    async function map(withSyms) {
      const repo = A.repo, r = row('map'), key = repo + '\n' + (r ? r.atText : '')
      let m = A.idx[key]
      if (!m) { m = indexCore(await doc('core')); A.idx = { [key]: m } }
      m.notes = await notes()
      if (withSyms && !m.syms) {
        const s = await doc('symbols')
        if (s.commit !== m.core.commit) { A.cache = {}; A.idx = {}; throw new Error('자료가 막 새로 만들어졌어요 — 「다시 읽기」를 눌러 주세요.') }
        indexSyms(m, s)
      }
      return m
    }
    function indexCore(core) {
      const m = { core, files: core.files, byPath: {}, out: core.files.map(() => []), in: core.files.map(() => []), mod: [], specFiles: {}, fileSpecs: {}, fileTables: {}, tableFiles: {}, tableSpecs: {} }
      core.files.forEach((f, i) => { m.byPath[f[0]] = i })
      for (let i = 0; i < core.uses.length; i += 3) { const [a, b, w] = core.uses.slice(i, i + 3); m.out[a].push([b, w]); m.in[b].push([a, w]) }
      const mods = core.modules.slice().sort((a, b) => b.path.length - a.path.length)
      m.mod = core.files.map((f) => mods.find((x) => inside(f[0], x)) || null)
      const put = (o, k, v) => (o[k] = o[k] || []).push(v)
      core.links.forEach((l) => { put(m.specFiles, l[0], l); put(m.fileSpecs, l[1], l) })
      core.tableUse.forEach((t) => { put(m.tableFiles, t[0], t); put(m.fileTables, t[1], t) })
      core.tableSpec.forEach((t) => put(m.tableSpecs, t[1], t[0]))
      return m
    }
    function indexSyms(m, s) {
      m.syms = s.syms; m.fileSyms = {}; m.callsOut = {}; m.callsIn = {}
      s.syms.forEach((x, i) => (m.fileSyms[x[0]] = m.fileSyms[x[0]] || []).push(i))
      for (let i = 0; i < s.calls.length; i += 2) { const a = s.calls[i], b = s.calls[i + 1]; (m.callsOut[a] = m.callsOut[a] || []).push(b); (m.callsIn[b] = m.callsIn[b] || []).push(a) }
    }
    const inside = (p, x) => (x.direct ? dir(p) === x.path : !x.path || dir(p) === x.path || p.startsWith(x.path + '/'))
    const modId = (x) => (x.direct ? 'x:' : 'd:') + x.path
    const modName = (x) => (x.path || '맨 위 폴더') + (x.direct && x.path ? ' 바로 아래' : '')
    /* 설명 — 글쓴이가 적은 것(명시)이 먼저, 없으면 AI 가 쓴 것. 하나의 모양 { d, from, e: 근거 [경로, 줄]… } */
    const FROM = { comment: 'SQL 설명', note: 'SQL 주석', file: 'SQL 파일 머리 주석', code: '코드 주석', readme: 'README' }
    const ai = (N, n) => (n && n.d ? { d: n.d, from: 'ai', e: (n.e || []).map(([p, l]) => [N.p[p], l]) } : null)
    const said = (d, from, at) => (d ? { d, from, e: at ? [at] : [] } : null)
    const fileSays = (m, i) => said(m.files[i][3], 'code', [m.files[i][0], 1]) || ai(m.notes, m.notes.f[m.files[i][0]])
    const symSays = (m, j) => { const x = m.syms[j], p = m.files[x[0]][0], n = m.notes.s[p + '#' + x[1]]; return said(x[4], 'code', [p, Math.max(1, x[3] - 1)]) || (n && n.l === x[3] ? ai(m.notes, n) : null) }
    const dirSays = (m, x) => (x.direct ? null : said(m.core.about[x.path], 'readme')) || ai(m.notes, m.notes.d[x.path + (x.direct ? '/*' : '')])
    const tableNote = (N, k, t) => N.t[k + ':' + t.id] || {}
    const tableSays = (N, k, t) => (t.from !== 'file' && said(t.desc, t.from, t.at)) || ai(N, tableNote(N, k, t)) || said(t.desc, t.from, t.at)
    const modDesc = (m, x) => dirSays(m, x)
    const mark = (s) => (s && s.from === 'ai' ? el('i', { class: 'at-ai', title: 'AI 가 코드와 스펙을 읽고 쓴 설명', text: 'AI' }) : null)
    const txt = (s) => (s ? s.d : '')
    const evUrl = (p, l, sha) => { const r = row(A.doc === 'erd' ? 'erd' : 'map'); return r && r.gh ? 'https://github.com/' + r.gh + '/blob/' + (sha || r.commit) + '/' + p.split('/').map(encodeURIComponent).join('/') + '#L' + l : '' }
    const evid = (m, list, sha) => (list.length ? el('span', { class: 'at-ev' }, ['근거 ', list.map(([p, l]) => {
      const t = base(p) + ':' + l, u = evUrl(p, l, sha)
      return u ? el('a', { class: 'mono', 'data-at-ev': p + ':' + l, href: u, target: '_blank', rel: 'noopener', title: p + ' ' + l + '줄', text: t })
        : m && m.byPath[p] != null ? el('button', { type: 'button', class: 'at-link mono', 'data-at-ev': p + ':' + l, title: p + ' ' + l + '줄', onclick: () => toFile(p), text: t }) : el('span', { class: 'mono', 'data-at-ev': p + ':' + l, title: p, text: p + ':' + l })
    })]) : null)
    /* 설명 한 덩이: 글 · 어디서 온 말인지 · 근거 */
    const says = (m, s, N, none) => (s ? el('div', { class: 'at-say', 'data-at-from': s.from }, [el('p', { text: s.d }),
      el('p', { class: 'at-src' }, [el('span', { class: 'pill ' + (s.from === 'ai' ? 'draft' : 'good'), title: s.from === 'ai' ? '글쓴이가 적은 설명이 없어 AI 가 근거 줄을 읽고 썼어요' : '저장소에 적혀 있는 글', text: s.from === 'ai' ? 'AI 가 씀' : '명시 · ' + FROM[s.from] }), ' ', evid(m, s.e, s.from === 'ai' ? N.commit : '')])])
      : none ? el('p', { class: 'at-none', 'data-at-from': 'none', text: none }) : null)
    const ghUrl = (p, line) => { const r = row('map'); return r && r.gh && r.commit ? 'https://github.com/' + r.gh + '/blob/' + r.commit + '/' + p.split('/').map(encodeURIComponent).join('/') + (line ? '#L' + line : '') : '' }
    const ghLink = (p, line, text) => (ghUrl(p, line) ? el('a', { class: 'btn sm', href: ghUrl(p, line), target: '_blank', rel: 'noopener', 'data-at-gh': '1' }, text || 'GitHub 에서 보기') : null)

    /* ── 움직이기 ── */
    function go(at, opt = {}) {
      if (!opt.keep) A.back.push({ repo: A.repo, doc: A.doc, at: A.at, group: A.group, set: A.set, y: window.scrollY })
      if (A.back.length > 60) A.back.shift()
      A.at = at; A.q = ''; A.more = {}
      if (opt.doc) A.doc = opt.doc
      render({ focus: true })
    }
    function back() { const b = A.back.pop(); if (!b) return; if (b.ret) { b.ret(); return } Object.assign(A, b, { q: '', more: {} }); render({ y: b.y }) }
    function ret() { const b = { repo: A.repo, doc: A.doc, at: A.at, group: A.group, set: A.set }, y = window.scrollY, stack = A.back.slice(); return () => { Object.assign(A, b, { back: stack, q: '', more: {} }); h.show('atlas'); render({ y }) } }   // 「스펙」 칸에서 「뒤로」로 돌아올 자리
    const toFile = (p) => go({ t: 'f', id: p }, { doc: 'map' }), toTable = (id) => go({ t: 't', id }, { doc: 'erd' }), toSpec = (p) => h.toSpec(A.repo, { t: 'e', id: p }, ret())
    const toSym = (m, i) => go({ t: 's', id: m.files[m.syms[i][0]][0] + '#' + m.syms[i][1] + '#' + m.syms[i][3] }, { doc: 'map' })

    /* ── 틀 ── */
    function ensureDom() {
      if ($('atlasView')) return
      h.putTab(el('button', { type: 'button', class: 'sp', role: 'tab', id: 'spTab-atlas', 'data-space': 'atlas', 'aria-selected': 'false', 'aria-controls': 'atlasView', tabindex: '-1' },
        [svgIcon(PIC), '아키텍처']))
      const view = el('section', { class: 'qv at', id: 'atlasView', 'aria-labelledby': 'atlasTitle', role: 'tabpanel', hidden: true }, [
        el('div', { class: 'qv-head' }, [el('h2', { id: 'atlasTitle', text: '아키텍처' }), el('span', { class: 'faint small', text: '저장소마다 코드가 어떻게 이어지는지 · DB 설계 — 기본 가지의 코드에서 저절로 만들어요' })]),
        el('div', { class: 'lv-chips', id: 'atRepos', role: 'group', 'aria-label': '저장소' }),
        el('div', { class: 'at-docs', id: 'atDocs', role: 'group', 'aria-label': '자료' }),
        el('div', { id: 'atStatus' }),
        el('form', { class: 'at-find', role: 'search', onsubmit: (e) => e.preventDefault() }, [el('label', { class: 'at-sr', for: 'atQ', text: '이 저장소에서 찾기' }),
          el('input', { type: 'search', id: 'atQ', autocomplete: 'off', placeholder: '파일 · 함수 · 테이블 · 스펙 이름으로 찾기' })]),
        el('div', { id: 'atBody', 'aria-live': 'off' }),
      ])
      $('qaView').after(view)
      let t = 0
      $('atQ').addEventListener('input', () => { clearTimeout(t); t = setTimeout(() => { A.q = $('atQ').value.trim(); body() }, 180) })
      let w = 0
      if (window.ResizeObserver) new ResizeObserver(() => { const x = $('atBody').clientWidth; if (x && Math.abs(x - w) > 4) { const first = !w; w = x; if (!first && S.space === 'atlas' && !A.q) body() } }).observe($('atBody'))
    }
    function render(opt) {
      if (!$('atlasView') || !on()) return
      const rs = clear($('atRepos'))
      repos().forEach((r) => rs.appendChild(el('button', { type: 'button', class: 'lv-chip', 'aria-pressed': String(r === A.repo), 'data-at-repo': r,
        onclick: () => { if (r === A.repo && !A.at) return; Object.assign(A, { repo: r, at: null, back: [], q: '', group: '', set: 0, more: {} }); render() } }, r)))
      const ds = clear($('atDocs'))
      MINE.forEach(([id, ko]) => {
        const r = row(id)
        ds.appendChild(el('button', { type: 'button', class: 'at-doc', 'aria-pressed': String(id === A.doc), 'data-at-doc': id, onclick: () => { Object.assign(A, { doc: id, at: null, back: [], q: '', more: {} }); render() } }, [
          el('b', { text: ko }), el('span', { class: 'at-doc-s', text: r && r.sum || '아직 없음' }),
          el('span', { class: 'at-doc-t', title: r && isFinite(r.at) ? '마지막 갱신 ' + fmtFull(r.at) : null }, [r && isFinite(r.at) ? '갱신 ' + rel(r.at) : '', r && ['뒤처짐', '실패'].includes(r.state) ? el('i', { class: 'at-mark ' + (r.state === '실패' ? 'bad' : ''), text: r.state }) : null])]))
      })
      status()
      $('atQ').value = A.q
      toUrl()
      body(opt)
    }
    /* 마지막 갱신 · 바탕 커밋 · 뒤처짐 · 실패 까닭 · 갱신 요청 */
    function status() { h.add(clear($('atStatus')), statusBox(A.repo, A.doc)) }
    function statusBox(repo, part) {
      const r = row(part, repo)
      if (!r) return null
      const evs = h.eventsOf(repo).filter((e) => e.kind === KIND), pend = evs.some((e) => h.evStatus(e) === 'pending'), sending = S.sending[repo] === KIND
      const busy = pend || sending ? '요청됨' : ['요청됨', '만드는 중'].includes(r.state) ? r.state : ''
      const why = h.sendWhy(h.ROLES), msg = S.qMsg[repo], last = evs[evs.length - 1]
      const c = (sha) => (r.gh ? el('a', { class: 'mono', href: 'https://github.com/' + r.gh + '/commit/' + sha, target: '_blank', rel: 'noopener', title: sha, text: sha.slice(0, 8) }) : el('span', { class: 'mono', title: sha, text: sha.slice(0, 8) }))
      return el('div', { class: 'at-status', 'data-at-state': busy || r.state }, [
        el('div', { class: 'at-st-main' }, [
          el('b', { text: KO[part] }), ' ',
          isFinite(r.at) ? el('span', { 'data-at-when': '1', title: fmtFull(r.at) }, ['마지막 갱신 ', el('b', { text: rel(r.at) }), ' (' + fmtFull(r.at) + ')']) : el('span', { text: '아직 만들지 않았어요' }),
          r.commit ? el('span', null, [' · 바탕 커밋 ', c(r.commit)]) : null, r.sec ? el('span', { text: ' · 만드는 데 ' + (parseFloat(r.sec) < 1 ? '1초 미만' : Math.round(parseFloat(r.sec)) + '초') }) : null]),
        busy ? el('span', { class: 'pill wait', 'data-at-pill': busy, text: busy === '만드는 중' ? '만드는 중' : '갱신 요청됨' })
          : r.state === '최신' ? el('span', { class: 'pill good', 'data-at-pill': '최신', text: '최신' })
          : r.state === '뒤처짐' ? el('span', { class: 'pill dirty', 'data-at-pill': '뒤처짐', title: '저장소의 지금 커밋 ' + r.head.slice(0, 8), text: '뒤처짐' + (r.behind ? ' · 새 커밋 ' + r.behind + '개' : '') })
          : r.state === '실패' ? el('span', { class: 'pill bad', 'data-at-pill': '실패', text: '마지막 만들기 실패' }) : null,
        el('button', { type: 'button', class: 'btn sm', 'data-at-refresh': repo, disabled: !!(why || busy), title: why || '이 저장소의 지도 · ERD · 스펙 목록을 지금 커밋으로 다시 만들어요',
          onclick: () => h.sendQ(repo, KIND, '', '갱신 요청') }, sending ? '보내는 중…' : '갱신 요청'),
        r.err ? el('p', { class: 'at-note bad', 'data-at-err': '1' }, [(isFinite(r.errAt) ? fmtFull(r.errAt) + ' ' : '') + '만들지 못했어요 — ' + r.err + (r.commit ? ' · 아래는 지난번에 만든 것이에요.' : '')]) : null,
        isFinite(r.seen) && Date.now() - r.seen > QUIET_MS && !S.preview ? el('p', { class: 'at-note', 'data-at-quiet': '1', text: '만드는 작업이 ' + rel(r.seen) + '부터 저장소를 확인하지 않았어요 — 뒤처짐 표시가 늦을 수 있어요.' }) : null,
        why && !busy && !S.preview ? el('p', { class: 'at-note', 'data-at-why': '1', text: '갱신 요청: ' + why }) : null,
        msg && msg.bad ? el('p', { class: 'at-note bad', role: 'status', text: msg.text }) : pend ? el('p', { class: 'at-note', role: 'status', text: '갱신 요청을 보냈어요 — 1분 안에 받아서 만들기 시작하고, 끝나면 이 화면이 새 자료로 바뀌어요.' })
          : last && /^(bad|rej)$/.test(h.evStatus(last)) ? el('p', { class: 'at-note bad', text: '갱신 요청을 받지 않았어요 — ' + last.result }) : null])
    }

    /* ── 본문 ── */
    async function body(opt = {}) {
      const box = $('atBody'), my = ++A.seq, r = row()
      if (!r) return
      if (!A.q && !(r.commit && r.ready)) { clear(box).appendChild(note(r.commit ? '자료를 시트에 싣는 중이에요 — 잠시 뒤 다시 보세요.' : '아직 만든 자료가 없어요 — 「갱신 요청」을 누르거나 정기 갱신을 기다려 주세요.')); return }
      const slow = setTimeout(() => { if (my === A.seq) clear(box).appendChild(el('p', { class: 'at-wait', role: 'status', text: '자료를 읽는 중…' })) }, 150)
      let kids
      try { kids = A.q ? await search() : A.doc === 'map' ? await mapView() : await erdView() } catch (e) {
        kids = [note('자료를 읽지 못했어요 — ' + ((e && e.message) || e), true), el('button', { type: 'button', class: 'btn sm', onclick: () => { A.cache = {}; A.idx = {}; body() } }, '다시 읽기')]
      }
      clearTimeout(slow)
      if (my !== A.seq) return
      h.add(clear(box), kids)
      box.querySelectorAll('[data-at-draw]').forEach((n) => n.__draw && n.__draw())
      if (opt.focus) { const t = box.querySelector('[data-at-head]'); if (t) { t.focus({ preventScroll: true }); const top = $('atStatus').getBoundingClientRect().top + window.scrollY - 70; if (window.scrollY > top) window.scrollTo(0, top) } }
      if (opt.y != null) window.scrollTo(0, opt.y)
    }
    const note = (t, bad) => el('p', { class: 'at-empty' + (bad ? ' bad' : ''), text: t })
    const more = (key, list, n, fn) => {   // 처음 n개 + 「더 보기」
      const lim = A.more[key] || n, out = list.slice(0, lim).map(fn)
      if (list.length > lim) out.push(el('li', { class: 'at-more' }, el('button', { type: 'button', class: 'btn sm', 'data-at-more': key, onclick: () => { A.more[key] = lim + n * 3; body({ y: window.scrollY }) } }, '더 보기 · 남은 ' + n0(list.length - lim) + '개')))
      return out
    }
    const item = (o) => el('li', null, el('button', { type: 'button', class: 'at-item', 'data-at-go': o.go, onclick: o.on, title: o.title || null }, [
      el('span', { class: 'at-i-top' }, [el('span', { class: 'at-i-n' + (o.mono === false ? '' : ' mono'), text: o.name }), o.tag ? el('span', { class: 'at-i-tag', text: o.tag }) : null]),
      o.sub ? el('span', { class: 'at-i-s mono', text: o.sub }) : null, o.says || o.desc ? el('span', { class: 'at-i-d' }, [mark(o.says), txt(o.says) || o.desc]) : null]))
    const fileItem = (m, i, tag, here) => item({ go: 'f:' + m.files[i][0], name: base(m.files[i][0]), sub: here ? '' : dir(m.files[i][0]), says: fileSays(m, i), tag: tag || (m.files[i][4] ? '시험' : ''), on: () => toFile(m.files[i][0]), title: m.files[i][0] })
    const col = (key, title, list, n, fn, none) => el('section', { class: 'at-col', 'data-at-col': key }, [el('h4', null, [title + ' ', el('b', { class: 'num', text: n0(list.length) })]), list.length ? el('ul', { class: 'at-ul' }, more(key, list, n, fn)) : el('p', { class: 'at-none', text: none || '없음' })])
    const crumbs = (list) => el('nav', { class: 'at-crumbs', 'aria-label': '지금 자리' }, [A.back.length ? el('button', { type: 'button', class: 'btn sm', 'data-at-back': '1', onclick: back }, '← 뒤로') : null,
      el('ol', null, list.map((c, i) => el('li', null, c.on && i < list.length - 1 ? el('button', { type: 'button', class: 'at-link', onclick: c.on }, c.text) : el('span', { 'aria-current': i === list.length - 1 ? 'page' : null, text: c.text }))))])
    const head = (title, kids) => el('div', { class: 'at-head' }, [el('h3', { tabindex: '-1', 'data-at-head': '1', class: 'mono', text: title }), kids])

    /* ── 지도 ── */
    async function mapView() {
      const m = await map(A.at && (A.at.t === 'f' || A.at.t === 's')), rq = (p, n) => h.codeBox(A.repo, p, n)
      if (!m.files.length) return note('이 저장소에는 코드가 없어요(문서 · 설정만).')
      if (!A.at) return overview(m)
      if (A.at.t === 'f' && m.byPath[A.at.id] != null) return fileView(m, m.byPath[A.at.id], m.files[m.byPath[A.at.id]][4] ? null : await rq(A.at.id))
      if (A.at.t === 's') { const [p, n, l] = A.at.id.split('#'); const ids = m.fileSyms[m.byPath[p]] || []; const i = ids.find((x) => m.syms[x][1] === n && String(m.syms[x][3]) === l) ?? ids.find((x) => m.syms[x][1] === n); if (i != null) return symView(m, i, await rq(p, n)) }
      if (A.at.t === 'd' || A.at.t === 'x') { const x = { path: A.at.id, direct: A.at.t === 'x' }; if (m.files.some((f) => inside(f[0], x))) return dirView(m, x) }
      return [note('지금 판에는 없는 자리예요(옮기거나 지운 파일일 수 있어요).'), el('button', { type: 'button', class: 'btn sm', onclick: () => { A.at = null; A.back = []; render() } }, '첫 그림으로')]
    }
    function modEdges(m) {
      const W = {}
      m.out.forEach((list, a) => { if (m.files[a][4]) return; list.forEach(([b, w]) => { const x = m.mod[a], y = m.mod[b]; if (!x || !y || x === y || m.files[b][4]) return; const k = m.core.modules.indexOf(x) + ',' + m.core.modules.indexOf(y); W[k] = (W[k] || 0) + w }) })
      return Object.entries(W).map(([k, w]) => { const [a, b] = k.split(',').map(Number); return { a, b, w } }).sort((x, y) => y.w - x.w)
    }
    function strongest(ids, E) {   // 상자마다 가장 굵은 연결 둘(하나도 없으면 들어오는 것 하나)
      const show = new Set()
      ids.forEach((i) => E.filter((e) => e.a === i).slice(0, 2).forEach((e) => show.add(e)))
      ids.forEach((i) => { if (![...show].some((e) => e.a === i || e.b === i)) { const e = E.find((x) => x.a === i || x.b === i); if (e) show.add(e) } })
      return show
    }
    function overview(m) {
      const mods = m.core.modules, major = mods.map((x, i) => i).filter((i) => !mods[i].minor), minor = mods.filter((x) => x.minor), E = modEdges(m)
      const between = E.filter((e) => major.includes(e.a) && major.includes(e.b))
      const show = strongest(major, between)
      const r = row('map'), readme = said(m.core.about[''], 'readme'), sum = ai(m.notes, m.notes.r[''])
      const pic = el('div', { class: 'at-pic', 'data-at-draw': 'map', 'data-at-nodes': major.length, 'data-at-edges': show.size })
      const seg = (i) => mods[i].path.split('/')[0]
      pic.__draw = () => drawMap(pic, major.map((i) => ({ id: i, name: modName(mods[i]), n: mods[i].n, says: modDesc(m, mods[i]), go: modId(mods[i]), group: seg(i), on: () => go({ t: mods[i].direct ? 'x' : 'd', id: mods[i].path }) })), between, show)
      return [
        el('div', { class: 'at-intro' }, [el('h3', { tabindex: '-1', 'data-at-head': '1', text: A.repo + (r.gh ? ' — ' + r.gh : '') }), el('div', { 'data-at-about': '1' }, [says(m, sum || readme, m.notes), sum && readme ? says(m, readme, m.notes) : null]),
          el('p', { class: 'faint small' }, '상자 = 주요 폴더(누르면 안으로) · 화살표 = 쓰는 쪽 → 쓰이는 쪽, 굵을수록 많이 씀. 폴더마다 가장 굵은 연결 둘만 그려요 — 상자에 마우스나 글쇠로 가면 그 폴더의 연결이 모두 보여요.')]),
        pic,
        el('div', { class: 'at-two' }, [
          minor.length ? el('details', { class: 'at-box' }, [el('summary', { text: '작은 폴더 ' + minor.length + '개' }), el('ul', { class: 'at-ul' }, minor.map((x) => item({ go: modId(x), name: modName(x), tag: '파일 ' + x.n, says: modDesc(m, x), on: () => go({ t: x.direct ? 'x' : 'd', id: x.path }) })))]) : null,
          el('details', { class: 'at-box', 'data-at-table': '1' }, [el('summary', { text: '연결을 표로 보기 · ' + between.length }), el('div', { class: 'at-scroll' }, el('table', null, [el('thead', null, el('tr', null, ['쓰는 폴더', '쓰이는 폴더', '횟수'].map((t) => el('th', { text: t })))),
            el('tbody', null, between.map((e) => el('tr', null, [el('td', { class: 'mono', text: modName(mods[e.a]) }), el('td', { class: 'mono', text: modName(mods[e.b]) }), el('td', { class: 'num', text: n0(e.w) })])))]))])]),
        el('p', { class: 'faint small at-foot', text: '코드에 바로 적힌 연결(가져오기 · 부르기 · 상속)만 나와요 — 화면이 서버를 HTTP 로 부르는 것처럼 실행할 때 이어지는 연결은 선이 없어요. 비밀 · 설정 파일은 넣지 않아요.' })]
    }
    /* 층으로 놓기: 쓰는 쪽이 위. 되돌아오는 연결은 층을 정할 때만 뺀다 → [[번호…] 줄마다] */
    function layers(ids, edges, per) {
      const left = new Set(ids), first = [], lastOnes = []
      const sum = (i, k) => edges.reduce((s, e) => s + (left.has(e.a) && left.has(e.b) && e[k] === i ? e.w : 0), 0)
      while (left.size) {   // 순서 정하기(Eades — 나가는 무게에서 들어오는 무게를 뺀 값이 큰 것부터)
        const arr = [...left], sink = arr.find((i) => !sum(i, 'a') && sum(i, 'b'))
        if (sink != null) { lastOnes.unshift(sink); left.delete(sink); continue }
        const pick = arr.reduce((p, i) => { const v = sum(i, 'a') - sum(i, 'b'); return !p || v > p[1] ? [i, v] : p }, null)[0]
        first.push(pick); left.delete(pick)
      }
      const seq = first.concat(lastOnes), pos = new Map(seq.map((x, i) => [x, i])), lv = new Map(seq.map((x) => [x, 0]))
      seq.forEach((x) => edges.forEach((e) => { if (e.a === x && pos.get(e.b) > pos.get(x)) lv.set(e.b, Math.max(lv.get(e.b), lv.get(x) + 1)) }))
      const linked = new Set(edges.flatMap((e) => [e.a, e.b])), rows = []
      seq.forEach((x) => { const l = linked.has(x) ? lv.get(x) : 99; (rows[l] = rows[l] || []).push(x) })
      const out = rows.filter(Boolean)
      for (let k = 0; k < 4; k++) out.forEach((r2, i) => {   // 이웃의 가운데로 — 선이 덜 엇갈리게
        const near = (x) => { const v = []; [out[i - 1], out[i + 1]].forEach((o) => o && o.forEach((y, j) => { if (edges.some((e) => (e.a === x && e.b === y) || (e.a === y && e.b === x))) v.push((j + 0.5) / o.length) })); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : 0.5 }
        const v = new Map(r2.map((x) => [x, near(x)])); r2.sort((a, b) => v.get(a) - v.get(b))
      })
      return out.flatMap((r2) => { const o = []; for (let i = 0; i < r2.length; i += per) o.push(r2.slice(i, i + per)); return o })
    }
    const NS = 'http://www.w3.org/2000/svg'
    const svg = (tag, a) => { const n = document.createElementNS(NS, tag); Object.entries(a).forEach(([k, v]) => n.setAttribute(k, v)); return n }
    /* 자리와 선: 상자는 한 격자(줄 · 칸)에 놓고, 선은 상자 뒤가 아니라 줄 사이 · 칸 사이로만 지난다.
       같은 맨 위 폴더의 상자는 한 테두리 안에(상자가 둘 이상일 때) → { at, frames, H, path(e) } */
    function compose(nodes, shown, all, o) {
      const { W, per, gx, gy } = o, ids = nodes.map((n) => n.id), by = new Map(nodes.map((n) => [n.id, n])), G = {}
      ids.forEach((i) => { const g = by.get(i).group || ''; (G[g] = G[g] || []).push(i) })
      const names = Object.keys(G), framed = names.length > 1 ? names.filter((g) => g && G[g].length > 1).sort((a, b) => G[b].length - G[a].length) : []
      const blocks = framed.map((g) => ({ name: g, ids: G[g] })), rest = names.filter((g) => !framed.includes(g)).flatMap((g) => G[g])
      const cell = new Map(), frames = [], grid = [], pre = {}, post = {}   // pre · post: 그 줄 앞뒤에 더 둘 자리(테두리 이름)
      let shelf = { r: 0, c: 0, h: 0 }
      const put = (b, cols) => {
        const rows = layers(b.ids, shown.filter((e) => b.ids.includes(e.a) && b.ids.includes(e.b)), cols)
        if (shelf.c + cols > per) shelf = { r: shelf.r + shelf.h, c: 0, h: 0 }
        rows.forEach((r, y) => r.forEach((x, i) => { const c = shelf.c + Math.floor((cols - r.length) / 2) + i, R = shelf.r + y; cell.set(x, { r: R, c }); (grid[R] = grid[R] || [])[c] = x }))
        if (b.name) { frames.push({ name: b.name, r0: shelf.r, r1: shelf.r + rows.length - 1, c0: shelf.c, c1: shelf.c + cols - 1 }); pre[shelf.r] = 26; post[shelf.r + rows.length - 1] = 12 }
        shelf.c += cols; shelf.h = Math.max(shelf.h, rows.length)
      }
      blocks.forEach((b) => put(b, blocks.length === 1 ? Math.min(per, Math.max(2, Math.min(b.ids.length, rest.length ? per - 1 : per))) : Math.min(per, b.ids.length, per > 3 ? 3 : 2)))
      if (rest.length) { const left = per - shelf.c; put({ ids: rest }, left > 0 && blocks.length && rest.length <= left * shelf.h ? left : per) }
      const bw = Math.min(o.max, (W - gx * per) / per), x0 = (W - per * (bw + gx)) / 2 + gx / 2, cx = (c) => x0 + c * (bw + gx), top = [], hs = []
      let y = 30
      grid.forEach((r, i) => { y += pre[i] || 0; top[i] = y; hs[i] = Math.max(...r.filter((x) => x != null).map((x) => by.get(x).h)); y += hs[i] + (post[i] || 0) + gy })
      const H = y - gy + 26, at = {}
      cell.forEach((k, x) => { at[x] = { x: cx(k.c), y: top[k.r], w: bw, h: by.get(x).h, r: k.r, c: k.c } })
      const gapY = (r) => (r < 0 ? 14 : r >= top.length - 1 ? top[r] + hs[r] + 14 : top[r] + hs[r] + (post[r] || 0) + (top[r + 1] - top[r] - hs[r] - (post[r] || 0) - (pre[r + 1] || 0)) / 2)
      const clearCol = (c, a, b) => { for (let r = Math.min(a, b) + 1; r < Math.max(a, b); r++) if ((grid[r] || [])[c] != null) return false; return true }
      // 상자 변의 자리 — 상대가 왼쪽에 있는 선부터 왼쪽에
      const side = (p, q, me) => { const d = q.r - p.r; return me === 'a' ? (d > 0 ? 'b' : 't') : d < 0 ? 'b' : 't' }, ports = {}
      all.forEach((e) => { const p = at[e.a], q = at[e.b]; e.straight = p.r === q.r && Math.abs(p.c - q.c) === 1; if (e.straight) return; [['a', e.a, q], ['b', e.b, p]].forEach(([me, x, other]) => { const k = x + '|' + side(p, q, me); (ports[k] = ports[k] || []).push([e, me, other.x]) }) })
      Object.entries(ports).forEach(([k, l]) => { const b = at[k.slice(0, k.lastIndexOf('|'))]; l.sort((a, c) => a[2] - c[2]).forEach((z, i) => { z[0]['x' + z[1]] = b.x + (b.w * (i + 1)) / (l.length + 1) }) })
      const lane = {}, off = (k, n, step) => { const i = (lane[k] = (lane[k] ?? -1) + 1) % n; return (i % 2 ? 1 : -1) * Math.ceil(i / 2) * step }
      const path = (e) => {
        const p = at[e.a], q = at[e.b]
        if (e.straight) { const r = q.x > p.x, ky = p.r + 's' + Math.min(p.c, q.c), yy = p.y + Math.min(p.h, q.h) / 2 + off(ky, 5, 9); return `M${r ? p.x + p.w : p.x} ${yy}L${r ? q.x : q.x + q.w} ${yy}` }
        const x1 = e.xa, x2 = e.xb, gapOf = (r) => gapY(r) + off('y' + r, 9, Math.min(4, gy / 14))
        let pts
        if (p.r === q.r) { const g = gapOf(p.r - 1); pts = [[x1, p.y], [x1, g], [x2, g], [x2, q.y]] } else {
          const dn = q.r > p.r, y1 = dn ? p.y + p.h : p.y, y2 = dn ? q.y : q.y + q.h, ra = dn ? p.r : p.r - 1, rb = dn ? q.r - 1 : q.r
          if (ra === rb) { const g = gapOf(ra); pts = [[x1, y1], [x1, g], [x2, g], [x2, y2]] } else {
            const cand = [[clearCol(p.c, p.r, q.r) ? x1 : null, 0], [clearCol(q.c, p.r, q.r) ? x2 : null, 0]].filter((c) => c[0] != null)
            for (let c = 0; c <= per; c++) cand.push([cx(c) - gx / 2, 1, c])
            const best = cand.reduce((a, b) => (Math.abs(x1 - b[0]) + Math.abs(x2 - b[0]) + b[1] * 8 < Math.abs(x1 - a[0]) + Math.abs(x2 - a[0]) + a[1] * 8 ? b : a)), g = best[0] + (best[1] ? off('x' + best[2], 7, gx / 9) : 0), a = gapOf(ra), b = gapOf(rb)
            pts = [[x1, y1], [x1, a], [g, a], [g, b], [x2, b], [x2, y2]]
          }
        }
        return round(pts)
      }
      const fr = frames.map((f) => ({ name: f.name, x: cx(f.c0) - gx / 2 + 3, y: top[f.r0] - 28, w: (f.c1 - f.c0 + 1) * (bw + gx) - 6, h: Math.max(...[...Array(f.r1 - f.r0 + 1)].map((_, i) => top[f.r0 + i] + hs[f.r0 + i])) - top[f.r0] + 28 + 12 }))
      return { at, frames: fr, H, path, order: grid.flatMap((r) => r.filter((x) => x != null)) }
    }
    function round(pts) {   // 꺾인 곳을 둥글게
      const P = pts.filter((p, i) => !i || Math.abs(p[0] - pts[i - 1][0]) > 0.5 || Math.abs(p[1] - pts[i - 1][1]) > 0.5)
      let d = 'M' + P[0].map((v) => v.toFixed(1)).join(' ')
      for (let i = 1; i < P.length - 1; i++) { const [a, b, c] = [P[i - 1], P[i], P[i + 1]], la = Math.hypot(b[0] - a[0], b[1] - a[1]), lc = Math.hypot(c[0] - b[0], c[1] - b[1]), r = Math.min(8, la / 2, lc / 2), u = (q, l) => [b[0] + ((q[0] - b[0]) * r) / l, b[1] + ((q[1] - b[1]) * r) / l], s1 = u(a, la), s2 = u(c, lc); d += `L${s1.map((v) => v.toFixed(1)).join(' ')}Q${b.map((v) => v.toFixed(1)).join(' ')} ${s2.map((v) => v.toFixed(1)).join(' ')}` }
      return d + 'L' + P[P.length - 1].map((v) => v.toFixed(1)).join(' ')
    }
    /* 상자와 선 — 마우스 · 글쇠로 상자에 가면 그 상자의 연결만 또렷이 */
    function paint(pic, L, W, E, show, defs, attr, box) {
      const s = svg('svg', { width: W, height: L.H, 'aria-hidden': 'true' }), nodes = {}
      pic.style.height = L.H + 'px'
      clear(pic)
      L.frames.forEach((f) => pic.appendChild(el('div', { class: 'at-frame', style: `left:${f.x}px;top:${f.y}px;width:${f.w}px;height:${f.h}px` }, el('span', { class: 'mono', text: f.name + '/' }))))
      s.appendChild(defs)
      const paths = E.slice().sort((a, b) => show.has(b) - show.has(a)).map((e) => { const p = svg('path', { d: L.path(e), class: 'at-edge' + (show.has(e) ? '' : ' off'), ...attr(e, '') }); s.appendChild(p); return [e, p] })
      pic.appendChild(s)
      const lit = (x) => {
        pic.classList.toggle('lit', x != null)
        paths.forEach(([e, p]) => { const c = x == null ? '' : e.a === x ? 'out' : e.b === x ? 'in' : ''; p.setAttribute('class', 'at-edge ' + c + (show.has(e) || c ? '' : ' off') + (x != null && !c ? ' dim' : '')); Object.entries(attr(e, c)).forEach(([k, v]) => p.setAttribute(k, v)) })
        Object.values(nodes).forEach(([k, n]) => n.classList.toggle('dim', x != null && k !== x && !E.some((e) => (e.a === x && e.b === k) || (e.b === x && e.a === k))))
      }
      L.order.forEach((x) => { const p = L.at[x], n = box(x); n.style.cssText = `left:${p.x}px;top:${p.y}px;width:${p.w}px;height:${p.h}px`; [['mouseenter', x], ['mouseleave', null], ['focus', x], ['blur', null]].forEach(([ev, v]) => n.addEventListener(ev, () => lit(v))); nodes[x] = [x, n]; pic.appendChild(n) })
    }
    function drawMap(pic, list, between, show) {
      const W = pic.clientWidth, small = W < 640, per = Math.min(small ? 2 : W < 960 ? 4 : 5, Math.max(2, list.length)), by = new Map(list.map((n) => [n.id, Object.assign(n, { h: small ? 112 : 92 })]))
      const L = compose(list, [...show], between, { W, per, gx: small ? 20 : 34, gy: small ? 40 : 50, max: 250 }), defs = svg('defs', {}), max = Math.max(...between.map((e) => e.w), 1)
      ;['', 'out', 'in'].forEach((c) => { const k = svg('marker', { id: 'atArr' + c, viewBox: '0 0 8 8', refX: 7, refY: 4, markerWidth: 8, markerHeight: 8, markerUnits: 'userSpaceOnUse', orient: 'auto', class: 'at-arr ' + c }); k.appendChild(svg('path', { d: 'M0 0L8 4L0 8z' })); defs.appendChild(k) })
      paint(pic, L, W, between, show, defs, (e, c) => ({ 'stroke-width': (1 + 3 * Math.sqrt(e.w / max)).toFixed(1), 'marker-end': 'url(#atArr' + c + ')' }), (x) => {
        const n = by.get(x)
        return el('button', { type: 'button', class: 'at-node', 'data-at-go': n.go, title: n.name + (n.says || n.desc ? '\n' + (txt(n.says) || n.desc) : ''), onclick: n.on }, [el('span', { class: 'at-n-t' }, [el('b', { class: 'mono', text: n.name }), el('span', { class: 'num', title: '파일 ' + n.n + '개', text: n0(n.n) })]), el('span', { class: 'at-n-d' }, [mark(n.says), txt(n.says) || n.desc || ''])])
      })
      pic.appendChild(el('p', { class: 'at-legend', 'aria-hidden': 'true' }, [el('i', { class: 'out' }), '이 폴더가 쓰는 곳 ', el('i', { class: 'in' }), '이 폴더를 쓰는 곳']))
    }
    /* 폴더 */
    const dirCrumbs = (m, p, tail) => {
      const parts = p ? p.split('/') : [], list = [{ text: A.repo, on: () => go(null) }]
      parts.forEach((x, i) => list.push({ text: x, on: () => go({ t: 'd', id: parts.slice(0, i + 1).join('/') }) }))
      return crumbs(list.concat(tail || []))
    }
    function dirView(m, x) {
      const mine = m.files.map((f, i) => i).filter((i) => inside(m.files[i][0], x)), set = new Set(mine), code = mine.filter((i) => !m.files[i][4])
      const cur = m.core.modules.find((y) => y.path === x.path && !!y.direct === !!x.direct)
      const place = (i) => { const y = m.mod[i]; return y && !(y.path === x.path || (x.path + '/').startsWith(y.path + '/')) || !y ? (y ? modId(y) : 'd:') : 'x:' + dir(m.files[i][0]) }   // 같은 큰 폴더 안의 이웃은 바로 위 폴더로
      const group = (side) => { const g = {}; mine.forEach((i) => { if (!m.files[i][4]) m[side][i].forEach(([j, w]) => { if (set.has(j) || m.files[j][4]) return; const k = place(j); g[k] = (g[k] || 0) + w }) }); return Object.entries(g).sort((a, b) => b[1] - a[1]) }
      const near = ([k, w]) => { const y = { path: k.slice(2), direct: k[0] === 'x' }; return item({ go: k, name: modName(y), tag: n0(w) + '번', says: modDesc(m, y), on: () => go({ t: k[0], id: y.path }) }) }
      const used = (i) => m.in[i].reduce((s, [j, w]) => s + (m.files[j][4] ? 0 : w), 0)
      const subs = {}
      if (!x.direct) mine.forEach((i) => { const p = m.files[i][0].slice(x.path ? x.path.length + 1 : 0); if (p.includes('/')) { const d = (x.path ? x.path + '/' : '') + p.split('/')[0]; subs[d] = (subs[d] || 0) + 1 } })
      const direct = mine.filter((i) => dir(m.files[i][0]) === x.path).sort((a, b) => m.files[a][4] - m.files[b][4] || used(b) - used(a))
      const count = (src) => { const g = {}; code.forEach((i) => (src[i] || []).forEach((l) => { const k = l[0]; if (src === m.fileSpecs && l[2]) return; (g[k] = g[k] || new Set()).add(i) })); return Object.entries(g).map(([k, v]) => [k, v.size]).sort((a, b) => b[1] - a[1]) }
      const specs = count(m.fileSpecs), tables = count(m.fileTables), d = modDesc(m, x), d2 = d && d.from === 'readme' ? ai(m.notes, m.notes.d[x.path]) : null
      const topOf = (p) => mine.filter((i) => m.files[i][0].startsWith(p + '/') && !m.files[i][4]).sort((a, b) => used(b) - used(a)).slice(0, 3).map((i) => m.files[i][0].split('/').slice(/^(index|__init__)\./.test(base(m.files[i][0])) ? -2 : -1).join('/')).join(' · ')
      const kids = Object.entries(subs).sort((a, b) => b[1] - a[1]).map(([p, n]) => ({ id: p, name: base(p), n, says: dirSays(m, { path: p }), desc: (topOf(p) ? '많이 쓰이는 파일: ' + topOf(p) : ''), go: 'd:' + p, on: () => go({ t: 'd', id: p }) }))
      let pic = null
      if (kids.length > 2) {   // 안의 폴더끼리의 연결 — 큰 것 열넷까지
        const drawn = kids.slice(0, 14), W = {}, own = (i) => { const f = m.files[i][0]; return drawn.find((k) => f.startsWith(k.id + '/')) }
        code.forEach((a) => m.out[a].forEach(([b, w]) => { if (!set.has(b) || m.files[b][4]) return; const p = own(a), q = own(b); if (p && q && p !== q) { const k = p.id + '\n' + q.id; W[k] = (W[k] || 0) + w } }))
        const E = Object.entries(W).map(([k, w]) => { const [a, b] = k.split('\n'); return { a, b, w } }).sort((a, b) => b.w - a.w)
        if (E.length) { const show = strongest(drawn.map((k) => k.id), E); pic = el('div', { class: 'at-pic', 'data-at-draw': 'dir', 'data-at-nodes': drawn.length }); pic.__draw = () => drawMap(pic, drawn, E, show) }
      }
      const files = direct.length ? col('files', kids.length ? '바로 아래 파일' : '파일', direct, 8, (i) => fileItem(m, i, m.files[i][4] ? '시험' : used(i) ? used(i) + '번 쓰임' : '', true)) : null
      const subList = kids.length && (!pic || kids.length > 14) ? col('subs', '안의 폴더', kids, 10, (k) => item({ go: k.go, name: k.name, tag: '파일 ' + k.n, says: k.says, desc: k.desc, on: k.on })) : null
      return [dirCrumbs(m, x.path),
        flow(col('in', '이 폴더를 쓰는 곳', group('in'), 6, near, '다른 폴더에서 바로 쓰는 곳이 없어요'),
          [head(modName(x)), says(m, d, m.notes), says(m, d2, m.notes), el('p', { class: 'faint small', text: '파일 ' + n0(mine.length) + (mine.length - code.length ? ' (시험 ' + n0(mine.length - code.length) + ')' : '') }), files || subList],
          col('out', '이 폴더가 쓰는 곳', group('out'), 6, near, '다른 폴더를 바로 쓰지 않아요')),
        pic ? [el('h4', { class: 'at-sec', text: '안의 폴더 ' + kids.length + (kids.length > 14 ? ' — 큰 것 14개의 연결' : ' — 서로 어떻게 이어지나') }), pic] : null,
        el('div', { class: 'at-two' }, [files ? subList : null,
          specs.length ? col('specs', '이 폴더를 말하는 스펙', specs, 6, ([k, n]) => item({ go: 'e:' + m.core.specs[k], mono: false, name: specName(m.core.specs[k]), tag: '파일 ' + n, on: () => toSpec(m.core.specs[k]) })) : null,
          tables.length ? col('tables', '이 폴더가 이름을 적은 테이블', tables, 6, ([k, n]) => item({ go: 't:' + k, name: tname(k), tag: '파일 ' + n, on: () => toTable(k) })) : null])]
    }
    const flow = (left, mid, right) => el('div', { class: 'at-flow' }, [left, el('div', { class: 'at-now', 'data-at-now': '1' }, mid), right])
    const specName = (p) => { const a = p.split('/'); return /^spec\.md$/.test(a[a.length - 1]) ? a[a.length - 2] : base(p).replace(/\.md$/, '') }
    const tname = (id) => id.replace(/^public\./, '')
    const specEv = (m, l) => (l[2] ? '같은 change 가 고침 · ' + l[3].map((c) => m.core.changes[c]).join(', ') : '스펙 글에 적힘' + (l[3] ? ' · ' + String(l[3]).split('/').slice(-1)[0] : ''))
    const specItem = (m, l) => item({ go: 'e:' + m.core.specs[l[0]], mono: false, name: specName(m.core.specs[l[0]]), desc: specEv(m, l), on: () => toSpec(m.core.specs[l[0]]) })
    /* 파일 */
    function fileView(m, i, reqs) {
      const f = m.files[i], ids = m.fileSyms[i] || [], by = (a, b) => m.files[a[0]][4] - m.files[b[0]][4] || b[1] - a[1], near = ([j, w]) => fileItem(m, j, (m.files[j][4] ? '시험 · ' : '') + w + '번')
      const calls = (s) => (m.callsIn[s] || []).length
      const syms = col('syms', '함수 · 클래스', ids.slice().sort((a, b) => m.syms[a][3] - m.syms[b][3]), 15, (s) => item({ go: 's:' + m.syms[s][1], name: m.syms[s][1], tag: SYM[m.syms[s][2]] + ' · ' + m.syms[s][3] + '줄' + (calls(s) ? ' · ' + calls(s) + '곳에서 부름' : ''), says: symSays(m, s), on: () => toSym(m, s) }))
      return [dirCrumbs(m, dir(f[0]), [{ text: base(f[0]) }]),
        flow(col('in', '이 파일을 쓰는 곳', m.in[i].slice().sort(by), 8, near, '바로 쓰는 파일이 없어요'),
          [head(base(f[0]), ghLink(f[0])), says(m, fileSays(m, i), m.notes, f[4] ? '' : '설명 없음'), el('p', { class: 'faint small', text: n0(f[2]) + '줄 · 함수 · 클래스 ' + n0(f[1]) + (f[4] ? ' · 시험 파일' : '') }), f[4] ? null : syms],
          col('out', '이 파일이 쓰는 곳', m.out[i].slice().sort(by), 8, near, '다른 파일을 바로 쓰지 않아요')),
        el('div', { class: 'at-two' }, [reqs,
          col('specs', '이어진 스펙', (m.fileSpecs[i] || []).slice().sort((a, b) => a[2] - b[2]), 6, (l) => specItem(m, l), '이 파일을 말하는 스펙을 찾지 못했어요'),
          (m.fileTables[i] || []).length ? col('tables', '이름을 적은 테이블', m.fileTables[i], 8, (t) => item({ go: 't:' + t[0], name: tname(t[0]), tag: t[2] ? t[2] + '줄' : '', on: () => toTable(t[0]) })) : null])]
    }
    /* 함수 */
    function symView(m, s, reqs) {
      const x = m.syms[s], p = m.files[x[0]][0], near = (j) => item({ go: 's:' + m.syms[j][1], name: m.syms[j][1], sub: m.files[m.syms[j][0]][0], tag: SYM[m.syms[j][2]], says: symSays(m, j), on: () => toSym(m, j) })
      return [dirCrumbs(m, dir(p), [{ text: base(p), on: () => toFile(p) }, { text: x[1] }]),
        flow(col('in', '이것을 부르는 곳', m.callsIn[s] || [], 10, near, '코드에서 바로 부르는 곳을 찾지 못했어요'),
          [head(x[1], ghLink(p, x[3])), says(m, symSays(m, s), m.notes, '설명 없음 — AI 설명은 다른 파일이 많이 부르는 함수에만 써요.'), el('p', { class: 'faint small', text: SYM[x[2]] + ' · ' + p + ' ' + x[3] + '줄' })],
          col('out', '이것이 부르는 곳', m.callsOut[s] || [], 10, near, '다른 함수를 바로 부르지 않아요')), reqs ? el('div', { class: 'at-two' }, [reqs]) : null]
    }

    /* ── ERD ── */
    async function erdView() {
      const erd = await doc('erd'), N = await notes()
      if (!erd.sets.length) return note('이 저장소에는 테이블을 만드는 SQL 이 없어요' + (erd.testSql ? '(시험용 SQL ' + erd.testSql + '개는 넣지 않음)' : '') + '.')
      if (A.at && A.at.t === 't') { const k = erd.sets.findIndex((s) => s.tables.some((t) => t.id === A.at.id)); if (k >= 0) { const m = await map().catch(() => null); return tableView(erd, k, A.at.id, m, N) } }
      const set = erd.sets[A.set] || erd.sets[0], G = groups(set), g = G.find((x) => x.id === A.group) || G[0]
      const pic = el('div', { class: 'at-pic erd', 'data-at-draw': 'erd', 'data-at-nodes': g.tables.length })
      pic.__draw = () => drawErd(pic, set, g.tables, N, erd.sets.indexOf(set))
      return [
        el('div', { class: 'at-intro' }, [el('h3', { tabindex: '-1', 'data-at-head': '1', text: '지금의 DB 설계' }),
          el('p', { class: 'faint small' }, ['SQL 파일 ' + set.files + '개(', el('span', { class: 'mono', text: set.dir || '맨 위 폴더' }), ')를 순서대로 읽어 마지막 상태를 그렸어요 — 테이블 ' + set.tables.length + ' · 뷰 ' + (set.views || 0) + ' · 운영 DB 에는 접속하지 않아요.']),
          (() => { const k = erd.sets.indexOf(set), cs = set.tables.flatMap((t) => t.cols.map((c) => !!(c.desc || ((tableNote(N, k, t).c || {})[c.name] || {}).d))), ts = set.tables.map((t) => !!tableSays(N, k, t)), no = (l) => l.filter((x) => !x).length
            return el('p', { class: 'faint small', 'data-at-none': no(ts) + '/' + no(cs), text: '설명 없음: 테이블 ' + n0(no(ts)) + ' / ' + n0(ts.length) + ' · 열 ' + n0(no(cs)) + ' / ' + n0(cs.length) + (N.left ? ' · 설명을 아직 쓰는 중이에요(남은 것 ' + n0(N.left) + ')' : ' — 근거를 찾지 못한 것은 비워 두었어요.') }) })()]),
        erd.sets.length > 1 ? el('div', { class: 'lv-chips', role: 'group', 'aria-label': 'SQL 묶음' }, erd.sets.map((s, i) => el('button', { type: 'button', class: 'lv-chip', 'aria-pressed': String(s === set), 'data-at-set': i, onclick: () => { A.set = i; A.group = ''; body() } }, [(s.dir || '맨 위 폴더') + ' ', el('b', { class: 'num', text: s.tables.length })]))) : null,
        G.length > 1 ? el('div', { class: 'at-groups', role: 'group', 'aria-label': '테이블 묶음' }, G.map((x) => el('button', { type: 'button', class: 'lv-chip', 'aria-pressed': String(x === g), 'data-at-group': x.id, onclick: () => { A.group = x.id; A.more = {}; body() } }, [x.name + ' ', el('b', { class: 'num', text: x.tables.length })]))) : null,
        g.linked ? [el('p', { class: 'faint small at-hint', text: '선 = 외래 키. 끝이 갈래진 쪽이 여러 줄, 막대 쪽이 한 줄이에요 · 상자에 마우스나 글쇠로 가면 그 테이블의 선만 또렷해지고, 누르면 열마다 담는 값 · 종류 · 정해진 값의 뜻이 나와요 · 좁은 화면에서는 옆으로 밀어 보세요.' }), el('div', { class: 'at-scroll', tabindex: '0', role: 'region', 'aria-label': 'ERD 그림' }, pic)] : byFile(set, g.tables, N, erd.sets.indexOf(set)),
        el('details', { class: 'at-box' }, [el('summary', { text: '이 그림에 없는 것' }), el('ul', { class: 'at-plain' }, [
          el('li', { text: '외래 키로 선언하지 않은 관계는 그리지 않아요(이름이 비슷하다고 짐작하지 않음).' }),
          set.dynamic ? el('li', { text: '실행할 때 만들어지는 SQL ' + set.dynamic + '곳은 읽을 수 없어요.' }) : null,
          set.unreadCount ? el('li', { text: '읽지 못한 문장 ' + set.unreadCount + '개: ' + set.unread.slice(0, 5).map((u) => (typeof u === 'string' ? u : (u.file || u[0] || '') + ':' + (u.line || u[1] || ''))).join(' · ') }) : null,
          (set.elsewhere || []).length ? el('li', { text: '다른 곳에서 만든 테이블을 가리킴: ' + set.elsewhere.slice(0, 12).join(', ') }) : null,
          erd.testSql ? el('li', { text: '시험용 SQL ' + erd.testSql + '개는 넣지 않았어요.' }) : null])])]
    }
    function groups(set) {   // 외래 키로 이어진 것끼리(그래프의 연결 요소)
      const by = new Map(set.tables.map((t) => [t.id, t])), seen = new Set(), adj = {}, out = [], deg = {}
      set.tables.forEach((t) => t.fks.forEach((f) => { if (by.has(f.to) && f.to !== t.id) { (adj[t.id] = adj[t.id] || []).push(f.to); (adj[f.to] = adj[f.to] || []).push(t.id); deg[f.to] = (deg[f.to] || 0) + 1 } }))
      set.tables.forEach((t) => { if (seen.has(t.id) || !adj[t.id]) return; const q = [t.id], c = []; seen.add(t.id); while (q.length) { const x = q.pop(); c.push(by.get(x)); adj[x].forEach((y) => { if (!seen.has(y)) { seen.add(y); q.push(y) } }) } out.push(c) })
      out.sort((a, b) => b.length - a.length)
      const list = out.map((c) => { const hub = c.reduce((p, t) => ((deg[t.id] || 0) > (deg[p.id] || 0) ? t : p)); return { id: hub.id, name: tname(hub.id) + ' 둘레', tables: c, linked: true } })
      const alone = set.tables.filter((t) => !adj[t.id])
      if (alone.length) list.push({ id: '-', name: '이어지지 않은 테이블', tables: alone })
      return list
    }
    const tcard = (N, k) => (t) => item({ go: 't:' + t.id, name: tname(t.id), tag: '열 ' + t.cols.length, says: tableSays(N, k, t), desc: t.cols.slice(0, 5).map((c) => c.name).join(' · ') + (t.cols.length > 5 ? ' …' : ''), on: () => toTable(t.id) })
    function byFile(set, tables, N, k) {
      const g = {}
      tables.forEach((t) => (g[t.file] = g[t.file] || []).push(t))
      const files = Object.keys(g).sort()
      return el('div', { class: 'at-files' }, more('erdfiles', files, 24, (f) => el('section', { class: 'at-col' }, [el('h4', { class: 'mono', text: base(f) }), el('ul', { class: 'at-ul' }, g[f].map(tcard(N, k)))])).map((n) => (n.tagName === 'LI' ? el('ul', { class: 'at-ul' }, n) : n)))
    }
    const uniq = (t, cols) => [t.pk, ...(t.uniq || [])].some((u) => u && u.length && u.every((c) => cols.includes(c)))
    function drawErd(pic, set, tables, N, k) {
      const outer = pic.parentNode.clientWidth, SHOW = 6, LH = 19, gx = 44, W = Math.max(outer, Math.min(tables.length, 3) * 250), per = Math.max(2, Math.min(5, Math.floor(W / 246), Math.max(2, tables.length)))
      const by = new Map(tables.map((t) => [t.id, t])), E = []
      tables.forEach((t) => t.fks.forEach((f) => { if (by.has(f.to) && f.to !== t.id) E.push({ a: t.id, b: f.to, w: 1, one: uniq(t, f.cols) }) }))
      const cols = (t) => { const fk = new Set(t.fks.flatMap((f) => f.cols)), key = t.cols.filter((c) => t.pk.includes(c.name) || fk.has(c.name)), rest = t.cols.filter((c) => !key.includes(c)); return key.concat(rest).slice(0, SHOW) }
      pic.style.width = W + 'px'
      const L = compose(tables.map((t) => ({ id: t.id, h: 42 + (tableSays(N, k, t) ? 36 : 0) + cols(t).length * LH + (t.cols.length > SHOW ? LH : 0) })), E, E, { W, per, gx, gy: 72, max: 250 })
      const defs = svg('defs', {}), mk = (id, d, refX) => { const k = svg('marker', { id, viewBox: '-1 -7 14 14', refX, refY: 0, markerWidth: 14, markerHeight: 14, markerUnits: 'userSpaceOnUse', orient: 'auto', class: 'at-foot-mk' }); k.appendChild(svg('path', { d })); defs.appendChild(k) }
      mk('atMany', 'M0 -6L11 0L0 6', 0); mk('atOne', 'M6 -6V6', 12); mk('atOneS', 'M6 -6V6', 0)
      paint(pic, L, W, E, new Set(E), defs, (e) => ({ 'stroke-width': 1.4, 'marker-start': e.one ? 'url(#atOneS)' : 'url(#atMany)', 'marker-end': 'url(#atOne)' }), (x) => {
        const t = by.get(x), fk = new Set(t.fks.flatMap((f) => f.cols)), d = tableSays(N, k, t), n = tableNote(N, k, t).c || {}, vals = (c) => c.vals || (n[c.name] && n[c.name].v)
        return el('button', { type: 'button', class: 'at-node tbl', 'data-at-go': 't:' + x, title: tname(x) + (d ? '\n' + d.d : ''), onclick: () => toTable(x) }, [
          el('b', { class: 'mono at-t-h', text: tname(x) }), d ? el('span', { class: 'at-t-d' }, [mark(d), d.d]) : null,
          cols(t).map((c) => el('span', { class: 'at-t-c' }, [el('i', { text: t.pk.includes(c.name) ? 'PK' : fk.has(c.name) ? 'FK' : '' }), el('span', { class: 'mono', text: c.name }), vals(c) ? el('em', { class: 'v', text: '값 ' + vals(c).length + '가지' }) : el('em', { text: c.type })])),
          t.cols.length > SHOW ? el('span', { class: 'at-t-c more', text: '+ 열 ' + (t.cols.length - SHOW) + '개' }) : null])
      })
    }
    /* 칸 하나 — 닫힌 줄에 담는 값 · 종류 · 값 목록이 보이고, 열면 값마다의 뜻과 근거 */
    const TYPE_KIND = (c, pk, fk) => (fk ? '참조' : pk ? '식별자' : /^(date|time)/.test(c.type) ? '날짜 · 때' : c.type === 'boolean' ? '예 / 아니오' : /^json/.test(c.type) ? '묶음(JSON)' : '')
    function colRow(t, c, fk, n, N, m) {
      const g = n[c.name] || {}, pk = t.pk.includes(c.name), d = said(c.desc, c.from, c.at) || ai(N, g), byType = TYPE_KIND(c, pk && t.pk.length === 1, fk), kind = byType || g.k || ''
      const mean = Object.fromEntries((g.v || []).map((v) => [v[0], v])), vals = c.vals ? c.vals.map((v) => mean[v] || [v]) : g.v || []
      return el('li', null, el('details', { 'data-at-c': c.name }, [
        el('summary', null, [el('span', { class: 'at-c-top' }, [el('span', { class: 'at-k', text: pk ? 'PK' : fk ? 'FK' : '' }), el('b', { class: 'mono', text: c.name }), el('span', { class: 'mono at-c-t', text: c.type }), kind ? el('span', { class: 'at-kind', title: byType ? '열쇠 · 형식에서 정해지는 종류' : 'AI 가 읽은 종류', text: kind }) : null]),
          d ? el('span', { class: 'at-c-d' }, [mark(d), d.d]) : el('span', { class: 'at-c-d none', text: '설명 없음' }),
          vals.length ? el('span', { class: 'at-c-v' }, vals.slice(0, 6).map((v) => el('code', { text: v[0] === '' ? '(빈 글)' : v[0] })).concat(vals.length > 6 ? '외 ' + (vals.length - 6) : [])) : null]),
        el('div', { class: 'at-c-more' }, [
          says(m, d, N, '설명 없음 — 적힌 글이 없고, 코드와 스펙에서도 근거를 찾지 못했어요.'),
          el('p', { class: 'faint small', text: [kind ? '종류: ' + kind + (byType ? '' : ' (AI 가 읽음)') : '', c.nn || pk ? '빈 값 안 됨' : '비어 있을 수 있음', c.range ? '범위 ' + c.range : ''].filter(Boolean).join(' · ') }),
          fk ? el('p', { class: 'small' }, ['가리키는 테이블 ', el('button', { type: 'button', class: 'at-link mono', 'data-at-go': 't:' + fk.to, onclick: () => toTable(fk.to) }, tname(fk.to))]) : null,
          vals.length ? [el('p', { class: 'at-src' }, [el('span', { class: 'pill ' + (c.vals ? 'good' : 'draft'), text: c.vals ? '정해진 값 · 명시 ' + (c.by === 'enum' ? 'enum 형' : 'CHECK 제약') : '코드에서 본 값 · AI 가 읽음' }), c.vals ? '' : ' 이 밖의 값이 더 있을 수 있어요']),
            el('dl', { class: 'at-vals', 'data-at-vals': vals.length }, vals.flatMap((v) => [el('dt', { class: 'mono', text: v[0] === '' ? '(빈 글)' : v[0] }), el('dd', null, v[1] ? [mark({ from: 'ai' }), v[1] + ' ', evid(m, [[N.p[v[2]], v[3]]], N.commit)] : el('span', { class: 'at-none', text: '설명 없음' }))]))] : null])]))
    }
    function tableView(erd, k, id, m, N) {
      const set = erd.sets[k], t = set.tables.find((x) => x.id === id), fk = {}, ins = [], note = tableNote(N, k, t)
      t.fks.forEach((f) => f.cols.forEach((c) => { fk[c] = f }))
      set.tables.forEach((o) => o.fks.forEach((f) => { if (f.to === id && o.id !== id) ins.push([o.id, f]) }))
      const DEL = { CASCADE: '함께 지움', 'SET NULL': '비움', RESTRICT: '지우지 못함' }
      const near = ([to, f]) => { const o = set.tables.find((x) => x.id === to), tag = f.cols.join(', ') + (DEL[f.del] ? ' · 지우면 ' + DEL[f.del] : ''); return o ? item({ go: 't:' + to, name: tname(to), sub: tag, tag: '열 ' + o.cols.length, says: tableSays(N, k, o), on: () => toTable(to) }) : el('li', { class: 'at-none', text: tname(to) + ' — ' + tag + ' (이 SQL 묶음 밖)' }) }
      const files = m && k === 0 ? (m.tableFiles[id] || []).slice().sort((a, b) => m.files[a[1]][4] - m.files[b[1]][4]) : [], specs = m && k === 0 ? m.tableSpecs[id] || [] : []
      return [crumbs([{ text: A.repo + ' ERD', on: () => { A.set = k; const g = groups(set).find((x) => x.tables.includes(t)); A.group = g ? g.id : ''; go(null) } }, { text: tname(id) }]),
        flow(col('in', '이 테이블을 가리키는 곳', ins, 10, near, '외래 키로 가리키는 테이블이 없어요'),
          [head(tname(id), ghLink(t.file, t.line, 'SQL 보기')), says(m, tableSays(N, k, t), N, '설명 없음 — 적힌 글이 없고, 코드와 스펙에서도 근거를 찾지 못했어요.'), el('p', { class: 'faint small mono', text: t.file + ' ' + t.line + '줄' }),
            t.checks ? el('p', { class: 'faint small', text: '값 목록이 아닌 검사 제약 ' + t.checks + '개는 내용을 옮기지 않았어요(SQL 보기에서 확인).' }) : null,
            el('p', { class: 'at-c-hint' }, ['열 ' + t.cols.length + ' — 누르면 값의 뜻과 근거가 나와요 ', el('button', { type: 'button', class: 'btn sm', 'data-at-all': '1', onclick: (e) => { const l = [...$('atBody').querySelectorAll('.at-cols details')], open = l.some((x) => !x.open); l.forEach((x) => { x.open = open }); e.currentTarget.textContent = open ? '모두 접기' : '모두 펼치기' } }, '모두 펼치기')]),
            el('ul', { class: 'at-cols', 'data-at-cols': t.cols.length }, t.cols.map((c) => colRow(t, c, fk[c.name], note.c || {}, N, m)))],
          col('out', '이 테이블이 가리키는 곳', t.fks.filter((f) => f.to !== id).map((f) => [f.to, f]), 10, near, '다른 테이블을 가리키는 외래 키가 없어요')),
        m && k === 0 ? el('div', { class: 'at-two' }, [col('files', '이 테이블 이름을 적은 파일', files, 10, (x) => fileItem(m, x[1], (m.files[x[1]][4] ? '시험 · ' : '') + (x[2] ? x[2] + '줄' : '')), '이름을 적은 파일을 찾지 못했어요'),
          col('specs', '이 테이블을 말하는 스펙', specs, 8, (i) => item({ go: 'e:' + m.core.specs[i], mono: false, name: specName(m.core.specs[i]), on: () => toSpec(m.core.specs[i]) }), '이 테이블을 말하는 스펙을 찾지 못했어요')]) : null]
    }

    /* ── 찾기 — 이름에 그 글자가 있는 것(같음 → 앞이 같음 → 들어 있음) ── */
    async function search() {
      const q = A.q.toLowerCase(), has = (id) => { const r = row(id); return r && r.commit && r.ready }
      const m = has('map') ? await map(true) : null, erd = has('erd') ? await doc('erd') : { sets: [] }, sp = has('specs') ? await doc('specs') : { specs: [] }, N = await notes()
      const rank = (names) => { let r = 9; names.forEach((n, i) => { const s = String(n || '').toLowerCase(); const v = s === q ? 0 : s.startsWith(q) ? 1 : s.includes(q) ? 2 : 9; r = Math.min(r, v === 9 ? 9 : v + i * 3) }); return r }
      const pick = (list, names) => list.map((x) => [rank(names(x)), x]).filter((x) => x[0] < 9).sort((a, b) => a[0] - b[0]).map((x) => x[1])
      const files = m ? pick(m.files.map((f, i) => i), (i) => [base(m.files[i][0]), m.files[i][0], txt(fileSays(m, i))]).sort((a, b) => m.files[a][4] - m.files[b][4]) : []
      const syms = m ? pick(m.syms.map((s, i) => i), (i) => [m.syms[i][1], txt(symSays(m, i))]) : [], setOf = new Map(erd.sets.flatMap((s, k) => s.tables.map((t) => [t, k]))), tables = pick([...setOf.keys()], (t) => [t.name, txt(tableSays(N, setOf.get(t), t)), (t.cols.find((c) => c.name.toLowerCase().includes(q)) || {}).name]), specs = pick(sp.specs, (s) => [s.id, s.t, s.d])
      const tot = files.length + syms.length + tables.length + specs.length
      return [el('p', { class: 'at-hint', role: 'status', 'data-at-found': tot, text: '「' + A.q + '」 ' + (tot ? n0(tot) + '개' : '— 찾지 못했어요. 이름의 일부만 넣어 보세요.') }),
        el('div', { class: 'at-two' }, [files.length ? col('qf', '파일', files, 8, (i) => fileItem(m, i)) : null,
          syms.length ? col('qs', '함수 · 클래스', syms, 8, (i) => item({ go: 's:' + m.syms[i][1], name: m.syms[i][1], sub: m.files[m.syms[i][0]][0], tag: SYM[m.syms[i][2]], says: symSays(m, i), on: () => toSym(m, i) })) : null,
          tables.length ? col('qt', '테이블', tables, 8, (t) => tcard(N, setOf.get(t))(t)) : null, specs.length ? col('qe', '스펙', specs, 8, (s) => item({ go: 'e:' + s.p, mono: false, name: s.t || s.id, sub: s.id, on: () => toSpec(s.p) })) : null])]
    }
    return { COLS, norm, on, apply, render, rows: () => A.rows || [], row: (part, repo) => row(part, repo), repos, doc, statusBox, forget: () => { A.cache = {}; A.idx = {} },
      hasErd: (repo) => { const r = row('erd', repo); return !!(r && r.commit && r.ready) },
      open: (repo, doc, at, from) => { Object.assign(A, { repo, doc, at, q: '', group: '', more: {}, back: from ? [{ ret: from }] : [] }); h.show('atlas'); render({ focus: true }) },
      toTableOf: (repo, id) => { Object.assign(A, { repo, doc: 'erd', at: { t: 't', id }, q: '' }) }, status: () => { if ($('atStatus')) status() }, leave: toUrl, state: A }
  }
})()
