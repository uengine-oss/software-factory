/* (v1.43 · 2026-12-29 effort-estimate-ui-first) 예상 시간 · 모델과 생각 깊이 · 화면 시안 — 새 요청의 고르기 · 카드의 예상 · 자세히의 근거와 바꾸기 · 통계의 「예상이 얼마나 맞나」.
   자료는 시트 「예상 시간」 · 「예상 식」(스냅숏 effort · effortFit) 두 곳 — 수집기 effort.py 가 만든다. 셈은 모두 수집기가 하고 여기서는 보이기만 한다.
   고르는 길은 새 요청 첫 줄의 낱말(model= effort= ui=)과 받은 사건 effort 한 줄뿐이다. */
window.CB_EFFORT = function (h) {
  'use strict'
  const { S, $, el, add, clear, parseTime, fmtFull, svgEl } = h
  const str = (v) => String(v == null ? '' : v).trim()
  const CONTRACT = '1.43', SEP = ' · '
  const COLS = ['key', '저장소', '제목', '단계', '고름', '추천', '쓴 것', '예상', '비슷한 일', '실제', '요인', '시안', '상태', '일한 시간']
  const FIT_COLS = ['구분', '이름', '값', '둘째 값', '셋째 값']
  const MODELS = [['haiku', 'Haiku', '가장 빠름, 글자·색 수정'], ['sonnet', 'Sonnet', '빠름, 할 일이 분명할 때'], ['opus', 'Opus', '꼼꼼함, 화면·저장 함께 수정'], ['fable', 'Fable', '최고 성능·고비용·직접 선택만']]
  const EFFORTS = [['low', '낮음', '짧게 생각하고 바로 만듦'], ['medium', '보통', ''], ['high', '높음', ''], ['xhigh', '매우 높음', '오래 생각해 더 걸림'], ['max', '최대', '가장 오래 생각, 직접 선택만']]
  const UIS = [['auto', 'AI 추천', '1시간 초과 예상·화면 있으면 먼저'], ['on', '화면부터 보기', '예상 시간과 상관없이'], ['off', '끝까지 만들기', '화면 시안 없이']]
  const GROUPS = { model: MODELS, effort: EFFORTS, ui: UIS }
  const NAMES = { model: '모델', effort: '생각 깊이', ui: '화면 시안' }
  const FACTS = { ui: '화면이 바뀜', browser: '브라우저 시험', app: '앱에서 확인', data: '저장하는 꼴이 바뀜', outside: '바깥 서비스를 이음', unknown: '원인부터 알아봐야 함', docs: '글 · 영상이 주된 결과물' }
  const ko = (k, v) => { const g = (GROUPS[k] || []).find((x) => x[0] === v); return g ? g[1] : v }
  const FAMILY = (id) => { const g = MODELS.find((x) => str(id).includes(x[0])); return g ? g[1] : str(id) }

  /* ── 읽기 ── */
  const lines = (v) => str(v).split('\n').map((x) => x.trim()).filter(Boolean)
  function tokens(t) {
    const o = {}
    str(t).split(/\s+/).forEach((w) => { const i = w.indexOf('='), k = w.slice(0, i), v = w.slice(i + 1); if ((GROUPS[k] || []).some((x) => x[0] === v)) o[k] = v })
    return o
  }
  function norm(g) {
    const key = str(g.key)
    if (!key) return null
    const cut = (v, n) => { const p = str(v).split(SEP); return p.slice(0, n).concat(p.slice(n).join(SEP)) }
    const p = cut(g['고름'], 2), a = cut(g['추천'], 1), u = cut(g['쓴 것'], 1), e = str(g['예상']).split(SEP), r = cut(g['실제'], 2), k = lines(g['시안']), k0 = str(k[0]).split(SEP)
    const f = {}
    str(g['요인']).split(/\s+/).filter(Boolean).forEach((w) => { if (w.startsWith('size=')) f.size = +w.slice(5) || 0; else if (w.startsWith('lang:')) (f.langs = f.langs || []).push(w.slice(5)); else if (FACTS[w]) f[w] = true })
    return { key, title: str(g['제목']) || key, stage: str(g['단계']), pick: tokens(p[0]), pickBy: p[1], pickAt: parseTime(p[2]), advice: tokens(a[0]), adviceWhy: str(a[1]),
      used: str(u[0]) ? { model: u[0], effort: str(u[1]) } : null,
      est: e.length >= 6 && +e[1] ? { lo: +e[0], mid: +e[1], hi: +e[2], basis: e[3], n: +e[4], at: parseTime(e[5]) } : null,
      similar: lines(g['비슷한 일']).map((x) => { const q = x.split(SEP); return q.length >= 4 ? { key: q[0], min: +q[1], title: q[2], why: q.slice(3).join(SEP) } : null }).filter(Boolean),
      real: +r[0] ? { min: +r[0], wait: +r[1] || 0, bad: str(r[2]) } : null, lost: +r[0] ? '' : str(r[2]), facts: f,
      mock: k.length ? { first: k0[0] === '먼저', why: k0.length > 2 ? k0.slice(1, -1).join(SEP) : str(k0[1]), ask: /^A-\d{4}-\d+$/.test(k0[k0.length - 1]) ? k0[k0.length - 1] : '',
        pics: k.slice(1).map((x) => { const i = x.indexOf(' '), id = i > 0 ? x.slice(0, i) : x; return /^[\w-]{10,}$/.test(id) ? { id, name: i > 0 ? x.slice(i + 1) : '화면 시안' } : null }).filter(Boolean) } : null,
      state: str(g['상태']), live: liveOf(g['일한 시간']) }
  }
  // (v1.44) 「일한 시간」 — 가는 중이면 「멈춘 적 없이 달렸다면 시작했을 때」, 멈췄으면 그때까지 일한 초. 모르는 꼴 · 옛 수집기면 null
  function liveOf(cell) {
    const p = str(cell).split(SEP), t = parseTime(p[p.length - 1])
    if (p[0] === '끝') return { end: true }
    if (p[0] === '가는 중' && isFinite(t)) return { from: t }
    return p[0] === '멈춤' && /^\d+$/.test(p[1]) ? { work: +p[1] / 60, why: p[2], since: t } : null
  }
  function normFit(g) { const k = str(g['구분']); return k ? { k, name: str(g['이름']), a: str(g['값']), b: str(g['둘째 값']), c: str(g['셋째 값']) } : null }
  function apply(list, fit) { S.effort = list || null; S.effortFit = fit || null; S.effortOf = {}; (S.effort || []).forEach((v) => { S.effortOf[v.key] = v }); form() }
  const on = () => !!S.effort
  const get = (key) => (S.effortOf || {})[key] || null
  const canPick = () => on() && h.contractAtLeast(CONTRACT)
  function dur(m) { m = Math.round(m); return m < 60 ? m + '분' : Math.floor(m / 60) + '시간' + (m % 60 ? ' ' + m % 60 + '분' : '') }
  const span = (e) => dur(e.lo) + ' ~ ' + dur(e.hi)

  /* ── 새 요청 · 카드에서 바꾸기: 고르는 칸 셋 ── */
  function selects(cur, change, tag) {
    return ['model', 'effort', 'ui'].map((k) => {
      const s = el('select', { 'data-ef-sel': tag + k, 'aria-label': NAMES[k] }, (k === 'ui' ? [] : [['', 'AI 추천', '요청을 보고 고름']]).concat(GROUPS[k]).map((o) => el('option', { value: k === 'ui' && o[0] === 'auto' ? '' : o[0], text: o[1] + (o[2] ? ' — ' + o[2] : '') })))
      s.value = cur[k] && cur[k] !== 'auto' ? cur[k] : ''
      s.addEventListener('change', () => { if (s.value) cur[k] = s.value; else delete cur[k]; change() })
      return el('label', { class: 'nr-field' }, [el('span', { text: NAMES[k] }), s])
    })
  }
  const says = (d) => ['model', 'effort', 'ui'].filter((k) => d[k]).map((k) => (k === 'ui' ? ko(k, d[k]) : NAMES[k] + ' ' + ko(k, d[k]))).join(SEP)
  const draft = {}
  function form() {
    const box = $('efNew')
    if (!box) return
    box.hidden = !canPick()
    if (box.hidden || box.firstChild) return
    const sum = el('span', { class: 'ef-sum', 'data-ef-sum': '1' })
    const sync = () => { sum.textContent = says(draft) || 'AI 추천' }
    add(box, el('details', { class: 'ef-pick' }, [el('summary', null, ['AI 모델 · 생각 깊이 · 화면 시안 ', sum]), el('div', { class: 'ef-sels' }, selects(draft, sync, 'new-')),
      el('p', { class: 'faint small', text: '셋 다 고르지 않아도 돼요. 고르지 않으면 AI가 요청을 보고 정해요. 화면 시안은 화면만 먼저 만들어 보여 줘요. 1시간 안에 의견을 주지 않으면 나머지를 계속 만들어요.' })]))
    sync()
  }
  function reset() { ['model', 'effort', 'ui'].forEach((k) => delete draft[k]); const b = $('efNew'); if (b) { clear(b); form() } }
  // 새 요청 첫 줄에 붙는 낱말 — 고른 것이 없거나 옛 수집기면 빈 글(옛 꼴 그대로)
  const words = () => (canPick() ? ['model', 'effort', 'ui'].filter((k) => draft[k]).map((k) => ' ' + k + '=' + draft[k]).join('') : '')
  const isToken = (t) => { const o = tokens(t); return Object.keys(o).length === 1 }
  const say = (t) => says(Object.assign({}, tokens(t))) || 'AI 추천으로'

  /* ── (v1.44) 걸린 시간과 남은 시간 — 걸린 것은 AI가 일한 시간, 남은 것은 가운데 예상에서 그것을 뺀 것. 셈은 여기서만 하고 시계는 app.js 의 tick 하나를 함께 쓴다 ── */
  const PAUSED = { 답: ['답 기다림', '질문에 답하면 시간이 다시 흘러요.'], 보류: ['보류 중', '‘재생’을 누르면 시간이 다시 흘러요.'], '앞 작업': ['앞 작업을 기다림', '앞 작업이 끝나면 시간이 다시 흘러요.'], 조용: ['30분 넘게 멈춤', 'AI가 다시 일하면 시간이 다시 흘러요.'] }
  const LOST_MS = 15 * 60000 // 수집이 이만큼 끊기면 그 자리에서 선다(머리의 「N분 전 수집」이 빨개지는 때)
  function left(key) {
    const v = get(key), c = h.findChange(key)
    if (!v || !v.est || v.real || v.lost || !c || ['종료', '버림', '스펙 반영 대기', '검수 대기'].includes(c.stage)) return null
    const few = v.est.basis === '적음' ? '(자료 적음)' : '', l = v.live
    if (l && l.end) return null
    if (!l || c.stage !== '구현 중') return { kind: 'before', text: '예상 약 ' + dur(v.est.mid) + few }
    const now = Math.min(Date.now(), isFinite(S.info.collectedAt) ? S.info.collectedAt + LOST_MS : Infinity)
    const worked = l.from ? Math.max(0, now - l.from) / 60000 : l.work, mid = Math.round(v.est.mid), took = Math.floor(worked + 1e-6), past = took - mid, over = past > 0, stop = l.from ? null : PAUSED[l.why] || ['멈춤', '']
    return { kind: over ? 'over' : 'go', stop, since: l.since, few, part: Math.min(1, Math.max(0, 1 - worked / mid)), past: over ? Math.min(1, past / mid) : 0,
      say: dur(took) + ' 걸림' + SEP + (over ? dur(past) + ' 넘김' : past ? '약 ' + dur(-past) + ' 남음' : '예상만큼 씀') }
  }
  const ringName = (x) => (x.stop ? '멈춤, ' : '') + (x.kind === 'over' ? (x.past < 1 ? '예상 시간을 ' + Math.round(x.past * 100) + '% 넘김' : '예상 시간의 두 배 이상 걸림') : '예상 시간의 ' + Math.round(x.part * 100) + '% 남음')
  // 링: 남은 만큼 찬 고리. 멈추면 가운데에 두 막대, 넘기면 넘친 만큼 굵은 붉은 띠와 느낌표(예상의 두 배부터는 꽉 참) — 색을 몰라도 모양과 글로 안다
  function ring(size) {
    const s = svgEl('svg', { class: 'ef-ring', viewBox: '0 0 36 36', width: size, height: size, role: 'img' })
    add(s, [svgEl('circle', { class: 'ef-rt', cx: 18, cy: 18, r: 14 }), svgEl('circle', { class: 'ef-ra', cx: 18, cy: 18, r: 14, pathLength: 100, transform: 'rotate(-90 18 18)' }),
      svgEl('path', { class: 'ef-rp', d: 'M14.5 12.5v11M21.5 12.5v11' }), svgEl('path', { class: 'ef-rx', d: 'M18 10.5v9M18 24.2v.6' })])
    return s
  }
  function paint(n) {
    const x = left(n.getAttribute('data-ef-left'))
    n.hidden = !x
    if (!x) return
    const g = n.querySelector('.ef-ring'), t = n.querySelector('[data-ef-say]'), big = n.classList.contains('ef-now'), text = x.text || (x.stop && !big ? x.stop[0] + SEP : '') + x.say + (big ? '' : x.few)
    if (t.textContent !== text) add(clear(t), text.split(SEP).flatMap((w, i, a) => [el('span', { class: 'ef-w', text: w + (i < a.length - 1 ? ' ·' : '') }), i < a.length - 1 ? ' ' : null]).filter(Boolean)) // 좁으면 덩어리째 줄을 바꾼다
    n.classList.toggle('is-stop', !!x.stop); n.classList.toggle('is-over', x.kind === 'over'); n.classList.toggle('is-before', x.kind === 'before')
    if (x.kind === 'before') return
    g.setAttribute('aria-label', ringName(x))
    g.querySelector('.ef-ra').setAttribute('stroke-dasharray', ((x.kind === 'over' ? Math.max(.03, x.past) : x.part) * 100).toFixed(1) + ' 100')
    const sub = n.querySelector('[data-ef-sub]')
    if (sub) add(clear(sub), ['AI가 일한 시간만 넣었어요.' + x.few, x.stop ? [el('br'), x.stop[0], isFinite(x.since) ? [SEP + '멈춘 때 ', el('span', { 'data-t': x.since, text: (h.rel || fmtFull)(x.since) })] : null, SEP + x.stop[1]] : null].flat(2))
  }
  const tick = () => document.querySelectorAll('[data-ef-left]').forEach(paint)

  /* ── 카드 ── */
  function pill(c) {
    const v = get(c.key)
    if (!left(c.key)) return null
    const n = el('span', { class: 'pill ef-pill', 'data-ef-left': c.key, 'data-ef-pill': String(v.est.mid), title: '처음 예상은 ' + span(v.est) + '이에요. 걸린 시간은 AI가 일한 시간이고, 남은 시간은 완료 시각을 뜻하지 않아요. 답을 기다리거나 보류 중이거나 앞 작업을 기다리는 동안에는 세지 않아요.' }, [ring(22), el('span', { 'data-ef-say': '1' })])
    paint(n)
    return n
  }

  // 접힌 줄 — 걸린 · 남은 시간(시계가 함께 간다) · 끝났으면 실제와 예상 · 모델
  function brief(c) {
    const v = get(c.key), e = v && v.est, r = v && v.real, m = v && (v.used ? FAMILY(v.used.model) : ko('model', v.pick.model || v.advice.model || ''))
    const time = pill(c) || (r ? dur(r.min) + ' 걸림' + (e ? SEP + '처음 예상 약 ' + dur(e.mid) : '') : v && v.lost ? '걸린 시간 기록 없음' : e ? '예상 약 ' + dur(e.mid) : '아직 예상하지 않음')
    return [time, m ? el('span', { text: m }) : null]
  }

  /* ── 자세히 ── */
  function box(key) { const n = el('div', { class: 'ef-box', 'data-ef-box': key }); fill(n, key); return n }
  const link = (key, title) => (h.findChange(key) ? el('button', { type: 'button', class: 'wt-link', 'data-ef-ref': key, title: key, onclick: () => h.openDetail(key, S.opener) }, title) : el('span', { 'data-ef-ref': key, title: key, text: title }))
  function basis(e) {
    const f = fitOf()
    if (e.basis === '적음') return '참고할 지난 작업이 ' + e.n + '건뿐이라 대략 예상했어요. 실제 시간과 크게 다를 수 있어요.'
    if (e.basis !== '식') return '계산식이 예상을 맞히는 데 도움이 되지 않아, 지난 작업 ' + e.n + '건을 걸린 시간순으로 놓았을 때 가운데에 있는 시간을 썼어요.'
    return '지난 작업 ' + e.n + '건의 기록으로 예상 범위를 계산했어요.' + (f && f.covered ? ' 같은 방법으로 지난 작업에 걸린 시간을 예상해 보니, ' + Math.round(f.covered * 100) + '%는 실제 시간이 예상 범위 안에 들었어요.' : '')
  }
  function estimateBox(v) {
    const e = v.est, r = v.real, lost = v.lost ? el('p', { class: 'va-note', 'data-ef-lost': '1', text: '실제 시간은 알 수 없어요 — ' + v.lost + '.' }) : null
    if (lost && !e) return lost
    if (!e && !r) return el('p', { class: 'va-note', 'data-ef-none': '1', text: v.state ? '예상 시간을 내지 못했어요 — ' + v.state + '.' : '예상 시간은 구현 전 확인이 끝나면 나와요.' })
    const inside = e && r && r.min >= e.lo && r.min <= e.hi
    const x = left(v.key), now = x && x.kind !== 'before' ? el('div', { class: 'ef-now', 'data-ef-left': v.key }, [ring(64), el('div', { class: 'ef-stat' }, [el('span', { class: 'ef-l', text: '걸린 시간 · 남은 시간' }), el('b', { class: 'ef-big num', 'data-ef-say': '1' }), el('span', { class: 'ef-s', 'data-ef-sub': '1' })])]) : null
    if (now) paint(now)
    return el('div', { class: 'ef-top' }, [now,
      e ? el('div', { class: 'ef-stat' }, [el('span', { class: 'ef-l', text: '예상' }), el('b', { class: 'ef-big num', 'data-ef-est': '1', text: span(e) }), el('span', { class: 'ef-s', text: '가운데 ' + dur(e.mid) + ' · AI 가 일하는 시간' })]) : null,
      r ? el('div', { class: 'ef-stat' }, [el('span', { class: 'ef-l', text: '실제' }), el('b', { class: 'ef-big num', 'data-ef-real': '1', text: dur(r.min) }),
        el('span', { class: 'ef-s', text: (e ? (inside ? '예상 범위 안' : r.min > e.hi ? '예상보다 오래 걸림' : '예상보다 빨리 끝남') + ' · ' : '') + '답을 기다린 시간 ' + dur(r.wait) })]) : null,
      e ? el('p', { class: 'va-note', text: basis(e) }) : null, lost,
      r && r.bad ? el('p', { class: 'va-note', text: '기록이 빠져 실제 시간을 정확히 알 수 없어요. 이 기록은 예상 시간을 계산할 때 쓰지 않아요 — ' + r.bad }) : null])
  }
  function similarBox(v) {
    if (!v.similar.length) return null
    return el('div', { class: 'va-sim' }, [el('h4', { text: '비슷한 지난 작업' }), el('ul', { class: 'ef-sim' }, v.similar.map((s) => el('li', { 'data-ef-sim': s.key }, [
      el('span', { class: 'ef-simt' }, link(s.key, s.title)), el('b', { class: 'num', text: dur(s.min) }), el('span', { class: 'ef-simw', text: s.why })])))])
  }
  const factLine = (f) => [f.size ? '크기 5단계 가운데 ' + f.size : ''].concat(Object.keys(FACTS).filter((k) => f[k]).map((k) => FACTS[k]), f.langs || []).filter(Boolean)
  function modelBox(v) {
    const cell = (k) => { const p = v.pick[k], a = v.advice[k]; return [el('b', { text: p ? ko(k, p) : a ? ko(k, a) : '기본값' }), ' ', el('span', { class: 'pill ' + (p ? 'good' : ''), 'data-ef-from': k, text: p ? '사람이 고름' : a ? 'AI 추천' : '정하지 않음' }), p && a && p !== a ? el('span', { class: 'faint small', text: ' AI 추천은 ' + ko(k, a) }) : null] }
    return el('dl', { class: 'ef-kv' }, [
      el('dt', { text: '모델' }), el('dd', null, cell('model')), el('dt', { text: '생각 깊이' }), el('dd', null, cell('effort')),
      v.adviceWhy ? [el('dt', { text: '추천한 까닭' }), el('dd', { text: v.adviceWhy })] : null,
      v.used ? [el('dt', { text: '쓴 모델·깊이' }), el('dd', { 'data-ef-used': '1', text: FAMILY(v.used.model) + (v.used.effort ? SEP + ko('effort', v.used.effort) : '') + ' (' + v.used.model + ')' })] : null,
      factLine(v.facts).length ? [el('dt', { text: '예상 근거' }), el('dd', { text: factLine(v.facts).join(SEP) })] : null,
      v.mock ? [el('dt', { text: '화면 시안' }), el('dd', null, [el('b', { 'data-ef-mock': v.mock.first ? 'on' : 'off', text: v.mock.first ? '먼저 보기' : '없이 끝까지' }), v.mock.why ? el('span', { class: 'faint small', text: ' ' + v.mock.why }) : null])] : null])
  }
  function fill(n, key) {
    clear(n)
    const v = get(key) || norm({ key }), c = h.findChange(key), pend = h.eventsOf(key).filter((e) => e.kind === 'effort' && h.evStatus(e) === 'pending').pop(), busy = !!pend || S.sending[key] === 'effort'
    const ended = !c || h.ended(c), why = !h.contractAtLeast(CONTRACT) ? '수집기를 새 판으로 올린 뒤에 바꿀 수 있어요.' : h.sendWhy(['po'])
    add(n, [estimateBox(v), similarBox(v), modelBox(v)])
    if (v.mock && v.mock.pics.length) n.appendChild(el('div', null, [el('h4', { class: 'ef-h', text: '화면 시안' }), h.picRow(v.mock.pics, 'mock:' + key)]))
    if (busy) n.appendChild(el('p', { class: 'va-note', 'data-ef-busy': '1' }, [el('span', { class: 'pill wait', text: '처리 중' }), ' 고른 내용을 1분 안에 저장해요.']))
    else if (!ended && why) n.appendChild(el('p', { class: 'va-note', text: '모델과 생각 깊이를 바꿀 수 없어요 — ' + why }))
    else if (!ended && S.efEdit[key]) n.appendChild(editor(key, v))
    else if (!ended) n.appendChild(el('button', { type: 'button', class: 'btn sm', 'data-ef-open': key, onclick: () => { S.efEdit[key] = Object.assign({}, v.pick); refresh(key) } }, '모델·깊이·시안 바꾸기'))
    const m = S.actMsg[key]
    if (m && m.kind === 'effort' && m.bad) n.appendChild(el('p', { class: 'act-msg bad', role: 'status', text: m.text }))
    const last = h.eventsOf(key).filter((e) => e.kind === 'effort').pop()
    if (last && !busy && ['bad', 'rej'].includes(h.evStatus(last))) n.appendChild(el('p', { class: 'act-msg bad', role: 'status', text: '바꾸지 못했어요 — ' + last.result }))
  }
  function editor(key, v) {
    const cur = S.efEdit[key]
    const save = el('button', { type: 'button', class: 'btn sm primary', 'data-ef-save': '1' }, '저장하기')
    const same = () => ['model', 'effort', 'ui'].every((k) => (cur[k] || '') === (v.pick[k] || ''))
    const sync = () => { save.disabled = same() }
    const f = el('div', { class: 'va-edit', 'data-ef-edit': key }, [el('div', { class: 'ef-sels' }, selects(cur, sync, '')), el('p', { class: 'va-note', text: 'AI가 하던 일은 멈추지 않아요. 다음에 AI에게 일을 맡길 때부터 바꾼 대로 진행해요.' }),
      el('div', { class: 'va-ef' }, [el('span'), el('button', { type: 'button', class: 'btn sm', onclick: () => { delete S.efEdit[key]; refresh(key) } }, '취소'), save])])
    save.addEventListener('click', () => { const t = 'model=' + (cur.model || 'ai') + ' effort=' + (cur.effort || 'ai') + ' ui=' + (cur.ui || 'auto'); delete S.efEdit[key]; h.send({ key }, 'effort', t) })
    sync()
    return f
  }
  function refresh(key) {
    document.querySelectorAll('.ef-box[data-ef-box]').forEach((n) => { const k = n.getAttribute('data-ef-box'); if ((!key || k === key) && !(n.contains(document.activeElement) && S.efEdit[k] && !key)) fill(n, k) })
  }

  /* ── 화면 시안 사진 — 승인 요청 카드와 자세히 ── */
  const mockPics = (a) => { const v = a.change && get(a.change); return v && v.mock && v.mock.ask === a.id ? v.mock.pics : [] }
  function askPics(a) { const l = mockPics(a); return l.length ? h.picRow(l, 'ask:' + a.id) : null }

  /* ── 통계: 예상이 얼마나 맞나 ── */
  function fitOf() {
    const rs = S.effortFit
    if (!rs || !rs.length) return null
    const one = (k, n) => rs.find((r) => r.k === k && r.name === n) || { a: '', b: '', c: '' }, kind = one('식', '종류'), err = one('식', '오차'), cov = one('식', '범위 안'), shown = one('카드', '보였던 예상')
    const o = { kind: kind.a, no: +kind.b, at: parseTime(kind.c), n: +one('식', '배운 일').a || 0, err: +err.a || 0, base: +err.b || 0, tested: +err.c || 0, covered: +cov.a || 0, lo: +cov.b || 0, hi: +cov.c || 0,
      shown: +shown.a || 0, hit: +shown.b || 0, left: rs.filter((r) => r.k === '뺀 요인').map((r) => r.name),
      parts: rs.filter((r) => r.k === '요인').map((r) => ({ name: r.name, x: +r.a, help: r.b === '' ? null : +r.b })), trials: rs.filter((r) => r.k === '견줌').map((r) => ({ at: parseTime(r.name), old: +r.a, now: +r.b, kept: r.c !== '바꿈' })),
      points: rs.filter((r) => r.k === '맞힘').map((r) => ({ key: r.name, est: +r.a, real: +r.b })).filter((p) => p.est > 0 && p.real > 0) }
    return o
  }
  const mult = (e) => Math.exp(e).toFixed(2).replace(/0$/, '') + '배'
  function render() {
    const card = $('efCard'), f = fitOf()
    if (!card) return
    card.hidden = !on()
    if (card.hidden) return
    const has = !!(f && f.kind), body = clear($('efBody'))
    if (!has) { body.appendChild(el('p', { class: 'sub-note', 'data-ef-few': '1', text: '참고할 지난 작업 기록이 아직 30건 미만이라 예상 시간을 계산할 방법을 만들지 않았어요. 30건부터 만들어요.' })); return }
    const tile = (l, v, s, id) => el('div', { class: 'va-tile ef-tile', 'data-ef-tile': id }, [el('span', { class: 'va-tl', text: l }), el('b', { class: 'va-tv num', text: v }), el('span', { class: 'va-ts', text: s })])
    const better = f.kind === '식'
    add(body, [el('div', { class: 'va-kpi' }, [
      tile('실제와 평균 몇 배', mult(f.err), better ? '지난 작업 가운데 시간만 쓰면 ' + mult(f.base) : '회귀가 더 틀려 가운데 값을 씀', 'err'),
      tile('범위 안에 든 비율', Math.round(f.covered * 100) + '%', '가운데 값의 ' + f.lo.toFixed(1) + '배~' + f.hi.toFixed(1) + '배', 'cov'),
      tile('계산에 쓴 작업 수', f.n + '건', '그중 ' + f.tested + '건은 실제와 비교', 'n'),
      tile('카드 예상의 결과', f.shown ? f.hit + ' / ' + f.shown : '아직 없음', f.shown ? '범위 안 작업 / 끝난 작업' : '끝난 일이 생기면 세요', 'live')]),
    el('div', { class: 'cols-2' }, [
      el('div', null, [el('h3', { text: '예상과 실제' }), el('p', { class: 'sub-note', text: '가로는 예상 시간, 세로는 실제 시간이에요. 점 하나는 지난 작업 하나예요. 선에 가까울수록 예상이 잘 맞았고, 선 위의 점은 예상보다 오래 걸린 작업이에요.' }), el('div', { class: 'tp-chart', id: 'efDots' })]),
      el('div', null, [el('h3', { text: '무엇이 시간을 바꾸나요?' }), el('p', { class: 'sub-note', text: '다른 조건이 같을 때, 이 조건에 따라 시간이 몇 배가 되는지 보여 줘요. 1배는 차이가 없다는 뜻이에요.' }), el('div', { id: 'efParts' })])]),
    el('ul', { class: 'ef-left' }, f.left.map((x) => el('li', { text: '뺀 조건·까닭: ' + x }))),
    f.trials.length ? el('details', { class: 'va-tablebox' }, [el('summary', { text: '새 계산 방법 비교 기록 ' + f.trials.length }), el('ul', { class: 'ef-left' }, f.trials.map((t) => el('li', { text: fmtFull(t.at) + ' — 지금 방법 ' + mult(t.old) + ', 새 방법 ' + mult(t.now) + ' → ' + (t.kept ? '그대로 둠' : '새 방법으로 바꿈') })))]) : null,
    el('details', { class: 'va-tablebox' }, [el('summary', { text: '예상해 본 지난 작업을 표로 보기' }), pointTable(f.points)]),
    el('p', { class: 'vs-rule', text: '예상에는 작업을 시작할 때 아는 내용만 써요. 지난 작업의 시간을 예상해 볼 때도 그 작업보다 먼저 끝난 작업만 참고해요. 새 계산 방법은 그 뒤에 끝난 작업의 시간을 지금 방법보다 더 정확하게 예상할 때만 써요. 시간은 AI가 일한 시간만 세고, 답과 검수를 기다린 시간은 빼요.' })])
    dots($('efDots'), f)
    parts($('efParts'), f)
  }
  const nameOf = (key) => { const v = get(key); return (v && v.title) || key }
  function pointTable(ps) {
    return el('table', { class: 'rv-table', 'aria-label': '맞혀 본 지난 일' }, [el('thead', null, el('tr', null, ['작업', '예상', '실제', '차이'].map((x) => el('th', { scope: 'col', text: x })))),
      el('tbody', null, ps.slice().reverse().map((p) => el('tr', null, [el('th', { scope: 'row' }, link(p.key, nameOf(p.key))), el('td', { class: 'num', text: dur(p.est) }), el('td', { class: 'num', text: dur(p.real) }), el('td', { class: 'num', text: (p.real / p.est).toFixed(1) + '배' })])))])
  }
  function dots(box, f) {
    clear(box)
    const ps = f.points, W = Math.max(260, box.clientWidth || 480), H = Math.min(340, W * 0.72), L = 46, R = 10, T = 10, B = 34, TICKS = [5, 15, 30, 60, 120, 240, 480, 960]
    const all = ps.flatMap((p) => [p.est, p.real]), lo = TICKS.filter((t) => t <= Math.min(...all)).pop() || TICKS[0], hi = TICKS.find((t) => t >= Math.max(...all)) || TICKS[TICKS.length - 1]
    const at = (v) => (Math.log(v) - Math.log(lo)) / (Math.log(hi) - Math.log(lo)), X = (v) => L + at(v) * (W - L - R), Y = (v) => H - B - at(v) * (H - T - B)
    const s = svgEl('svg', { viewBox: '0 0 ' + W + ' ' + H, width: W, height: H, role: 'group', 'aria-label': '예상과 실제 — 지난 일 ' + ps.length + '건' })
    const text = (cls, x, y, t, a) => { const n = svgEl('text', { class: cls, x, y, 'text-anchor': a }); n.textContent = t; s.appendChild(n) }
    TICKS.filter((t) => t >= lo && t <= hi).forEach((t) => {
      s.appendChild(svgEl('line', { class: 'grid', x1: L, x2: W - R, y1: Y(t), y2: Y(t) })); s.appendChild(svgEl('line', { class: 'grid', x1: X(t), x2: X(t), y1: T, y2: H - B }))
      const n = t < 60 ? t + '분' : t / 60 + '시간'
      text('tick num', L - 6, Y(t) + 4, n, 'end'); text('tick num', X(t), H - B + 15, n, t === hi ? 'end' : 'middle')
    })
    text('tick', (L + W - R) / 2, H - 3, '예상(가운데)', 'middle'); text('tick', L + 6, T + 12, '실제', 'start')
    // 범위 띠 — 가운데의 lo 배 ~ hi 배
    const clampY = (v) => Math.max(T, Math.min(H - B, Y(v)))
    const steps = Array.from({ length: 41 }, (_, i) => Math.exp(Math.log(lo) + (Math.log(hi) - Math.log(lo)) * i / 40))
    s.appendChild(svgEl('path', { class: 'ef-band', d: 'M' + steps.map((v) => X(v) + ',' + clampY(v * f.hi)).join('L') + 'L' + steps.slice().reverse().map((v) => X(v) + ',' + clampY(v * f.lo)).join('L') + 'Z' }))
    s.appendChild(svgEl('line', { class: 'ef-diag', x1: X(lo), y1: Y(lo), x2: X(hi), y2: Y(hi) }))
    const tip = el('div', { class: 'tp-tip', role: 'status', hidden: true })
    ps.forEach((p) => {
      const g = svgEl('g', { class: 'ef-dot', tabindex: '0', role: h.findChange(p.key) ? 'button' : 'img', 'data-ef-dot': p.key, 'aria-label': nameOf(p.key) + ': 예상 ' + dur(p.est) + ', 실제 ' + dur(p.real) })
      g.appendChild(svgEl('circle', { class: 'ef-hit', cx: X(p.est), cy: Y(p.real), r: 11 })); g.appendChild(svgEl('circle', { class: 'ef-mark', cx: X(p.est), cy: Y(p.real), r: 4 }))
      const show = () => { add(clear(tip), [el('div', { class: 'tp-tip-h', text: nameOf(p.key) }), el('div', { class: 'tp-tip-r' }, ['예상 ', el('b', { class: 'num', text: dur(p.est) }), ' · 실제 ', el('b', { class: 'num', text: dur(p.real) })])]); tip.hidden = false; const w = box.clientWidth || W, tw = tip.offsetWidth || 160; tip.style.left = Math.max(0, Math.min(w - tw, X(p.est) * w / W - tw / 2)) + 'px' }
      const hide = () => { tip.hidden = true }, go = () => { if (h.findChange(p.key)) h.openDetail(p.key, g) }
      ;[['pointerenter', show], ['pointerleave', hide], ['focus', show], ['blur', hide], ['click', go]].forEach((x) => g.addEventListener(x[0], x[1]))
      g.addEventListener('keydown', (e) => { if (e.key === 'Enter') go() })
      s.appendChild(g)
    })
    add(box, [s, tip])
  }
  function parts(box, f) {
    clear(box)
    if (!f.parts.length) { box.appendChild(el('div', { class: 'empty', text: '가운데 값만 쓰고 있어 요인이 없습니다.' })); return }
    const max = Math.max(...f.parts.map((p) => Math.abs(Math.log(p.x))), 0.1)
    add(box, el('table', { class: 'ef-parts', 'aria-label': '요인마다의 가중치' }, [el('thead', null, el('tr', null, ['요인', '', '시간', '예상에 도움'].map((x) => el('th', { scope: 'col', text: x })))),
      el('tbody', null, f.parts.map((p) => {
        const l = Math.log(p.x), w = Math.abs(l) / max * 50
        return el('tr', { 'data-ef-part': p.name }, [el('th', { scope: 'row', text: p.name }), el('td', { class: 'ef-bar', 'aria-hidden': 'true' }, el('i', { class: l >= 0 ? 'is-up' : 'is-down', style: 'width:' + w + '%;' + (l >= 0 ? 'left:50%' : 'right:50%') })),
          el('td', { class: 'num', text: p.x.toFixed(2) + '배' }), el('td', { class: 'ef-help', text: p.help == null ? '-' : p.help >= 0.005 ? '도움이 큼' : p.help > 0.0005 ? '조금 도움' : '뚜렷하지 않음' })])
      }))]))
  }
  S.efEdit = {}; S.effort = null; S.effortFit = null; S.effortOf = {}
  return { COLS, FIT_COLS, norm, normFit, apply, on, get, fitOf, pill, brief, box, refresh, render, words, isToken, reset, draft, say, askPics, mockPics, dur, form, tick }
}
