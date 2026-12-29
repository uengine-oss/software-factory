/* (v1.39 change-prompts) 프롬프트와 호출 흐름. app.js 가 도우미를 넘겨 부른다(window.CB_PROMPTS(h)).
   카드에는 「프롬프트 N」(누르지 않는 표시), 자세히에는 흐름 그림 → 고른 호출의 넣는 것 · 받는 것 · 전문 · 달라진 곳 → 실제로 부른 기록(model-trace/1).
   카드의 수는 시트 「프롬프트」 칸, 나머지는 「문서」의 prompts · prompt:p1 · prompt-diff:p1 · prompt-run 을 자세히를 열 때만 읽는다. 원천은 저장소의 파일이고 여기서 고치지 않는다. */
window.CB_PROMPTS = function (h) {
  'use strict'
  const { el, clear } = h
  const str = (v) => String(v == null ? '' : v).trim()
  const list = (v) => (Array.isArray(v) ? v : [])
  const obj = (v) => (v && typeof v === 'object' && !Array.isArray(v) ? v : {})
  const json = (v) => { try { return JSON.parse(v) } catch (e) { return null } }
  const num = (n) => Number(n).toLocaleString('ko-KR')
  const STATE = { new: ['새로 만듦', 'good'], changed: ['바꿈', 'wait'], same: ['그대로', ''], gone: ['코드에서 못 찾음', 'bad'], unread: ['', ''] }
  const KIND = { person: '사람', code: '코드' }
  const OWN = ['prompts', 'prompt', 'prompt-diff', 'prompt-run']
  const owns = (d) => OWN.includes(d.id.split(':')[0].split('+')[0])
  // 시트 한 칸에 못 담은 글은 <이름> · <이름>+2 … 로 나뉘어 온다
  function read(docs, id) {
    let out = docs.find((d) => d.id === id)
    if (!out) return null
    out = out.body
    for (let i = 2, d; (d = docs.find((x) => x.id === id + '+' + i)); i++) out += d.body
    return out
  }

  /* ── 카드 ── */
  function parse(v) {
    const o = v && typeof v === 'object' ? v : json(String(v || '').split('\n').slice(1).join('\n'))
    if (!o || typeof o !== 'object') return null
    return { n: +o.n || 0, made: +o.new || 0, changed: +o.changed || 0, gone: +o.gone || 0, lacks: +o.lacks || 0, bad: str(o.bad), secret: !!o.private, mark: str(o.mark), extra: !!o.extra, run: !!o.run, names: list(o.names).map(str) }
  }
  function pill(c) {
    const p = c.prompts
    if (!p || (!p.n && !p.bad && !p.lacks)) return null
    const more = [p.made ? '추가 ' + p.made : '', p.changed ? '변경 ' + p.changed : ''].filter(Boolean).join(' · ')
    return el('span', { class: 'pill pm-pill' + (p.bad || p.gone || p.lacks ? ' dirty' : ''), 'data-pm-pill': String(p.n), title: p.bad ? '프롬프트 기록의 형식을 확인해 주세요' : p.lacks && !p.secret ? '카드를 열면 기록에 빠지거나 틀린 곳 ' + p.lacks + '개가 보여요.' : '모델 호출 ' + p.n + '개' + (more ? ' · ' + more : '') }, p.bad ? '프롬프트 읽기 실패' : '프롬프트 ' + p.n + (p.lacks ? ' · 확인 필요' : ''))
  }

  /* ── 자세히 ── */
  function box(c) {
    const p = c.prompts
    if (!p) return null
    const body = el('div', { class: 'pm-body' })
    const out = el('div', { class: 'pm-box', 'data-pm-box': c.key }, [
      el('div', { class: 'sec-title', 'data-sec': '프롬프트' }, ['프롬프트와 호출 흐름', p.extra ? el('span', { class: 'sec-note', text: '작업 완료 후 보드에 추가한 기록' }) : null]), body])
    if (p.bad) { body.append(el('p', { class: 'doc-msg bad', text: '프롬프트 기록을 읽지 못했어요. ' + p.bad })); return out }
    if (p.secret) {
      body.append(el('p', { class: 'doc-msg', 'data-pm-secret': '1', text: '고객사 비공개 저장소라 호출 이름만 보여요. 프롬프트와 호출 기록은 저장소에서 확인해 주세요.' }), el('ol', { class: 'pm-names' }, p.names.map((n) => el('li', { text: n }))))
      return out
    }
    const go = () => {
      clear(body).append(el('p', { class: 'doc-msg', text: '프롬프트를 불러오는 중…' }))
      h.loadDocs(c).then((docs) => {
        const v = json(read(docs, 'prompts') || '')
        clear(body)
        if (!v) { body.append(el('p', { class: 'doc-msg', 'data-pm-none': '1', text: '프롬프트가 아직 준비되지 않았거나 여기서는 볼 수 없어요. 회사 계정으로 대시보드에서 확인해 주세요.' })); return }
        draw(body, c, v, docs)
      }, (e) => { clear(body).append(el('p', { class: 'doc-msg bad' }, ['프롬프트를 불러오지 못했어요. ' + ((e && e.message) || e) + ' ', el('button', { type: 'button', class: 'btn sm', onclick: go }, '다시 불러오기')])) })
    }
    go()
    return out
  }

  function draw(body, c, v, docs) {
    const texts = {}
    list(v.texts).forEach((t) => { texts[t.id] = t })
    const run = trace(docs, list(v.features).flatMap((f) => list(f.steps))), ctx = { c, v, docs, texts, run }
    list(v.features).forEach((f) => body.append(feature(f, ctx)))
    if (list(v.lacks).length) body.prepend(el('div', { class: 'pm-lacks', 'data-pm-lacks': String(v.lacks.length) }, [el('p', { class: 'doc-msg bad', text: '프롬프트 기록에 빠지거나 틀린 곳이 ' + v.lacks.length + '개 있어요. 아래 호출 흐름이 일부 빠지거나 틀릴 수 있어요.' }), el('ul', null, v.lacks.map((x) => el('li', { text: x })))]))
    if (run) body.append(run.node)
    else if (v.runWhy) body.append(el('p', { class: 'doc-msg', text: '실제 호출 기록을 볼 수 없어요. ' + v.runWhy }))
  }

  /* ── 흐름 그림: 앞뒤로 층을 나누고, 이은 선은 그려진 자리에서 잰다 ── */
  function layers(steps) {
    const by = {}, at = {}
    steps.forEach((s) => { by[s.id] = s })
    const depth = (s) => (s.id in at ? at[s.id] : (at[s.id] = list(s.after).filter((a) => by[a]).reduce((m, a) => Math.max(m, depth(by[a]) + 1), 0)))
    const out = []
    steps.forEach((s) => { const d = depth(s); (out[d] = out[d] || []).push(s) })
    return out
  }
  function stateChip(state) { const s = STATE[state] || STATE.unread; return s[0] ? el('span', { class: 'pill ' + s[1], 'data-pm-state': state, text: s[0] }) : null }
  function feature(f, ctx) {
    const steps = list(f.steps), nodes = {}, panel = el('div', { class: 'pm-panel', hidden: true })
    let open = ''
    const pick = (id) => {
      open = open === id ? '' : id
      Object.keys(nodes).forEach((k) => nodes[k].tagName === 'BUTTON' && nodes[k].setAttribute('aria-expanded', String(k === open)))
      clear(panel).hidden = !open
      if (open) panel.append(...detail(steps.find((s) => s.id === open), ctx))
    }
    const node = (s) => {
      const call = !KIND[s.kind], kids = [
        el('span', { class: 'pm-n-top' }, [call ? stateChip(s.state) : el('span', { class: 'pill draft', text: KIND[s.kind] })]),
        el('b', { class: 'pm-n-name', text: s.name || s.id }),
        s.when ? el('span', { class: 'pm-n-when', text: s.when }) : null,
        !call && s.note ? el('span', { class: 'pm-n-when', text: s.note }) : null,
        s.retry ? el('span', { class: 'pm-n-retry', title: s.retry, text: '↻ 재시도 있음' }) : null]
      const attrs = { class: 'pm-node ' + (call ? 'call' : s.kind), 'data-pm-node': s.id }
      return (nodes[s.id] = call ? el('button', { type: 'button', ...attrs, 'aria-expanded': 'false', onclick: () => pick(s.id) }, kids) : el('div', attrs, kids))
    }
    const grid = el('div', { class: 'pm-grid' }, layers(steps).map((row) => el('div', { class: 'pm-row' }, row.map(node))))
    const flow = el('div', { class: 'pm-flow', role: 'group', 'aria-label': (f.name || '기능') + '의 호출 흐름', tabindex: '0' }, grid)
    const wires = () => link(grid, steps, nodes)
    if (window.ResizeObserver) new ResizeObserver(wires).observe(grid); else setTimeout(wires, 0)
    const n = steps.filter((s) => !KIND[s.kind]).length
    return el('section', { class: 'pm-feat', 'data-pm-feature': f.name || '' }, [
      el('h4', { class: 'pm-h' }, [f.name || '기능', el('span', { class: 'faint small', text: ' 모델 호출 ' + n + '개' })]),
      f.note ? el('p', { class: 'pm-note', text: f.note }) : null, flow,
      el('p', { class: 'pm-hint faint small', text: '호출을 누르면 프롬프트와 입력 · 출력을 볼 수 있어요.' }), panel])
  }
  function link(grid, steps, nodes) {
    const NS = 'http://www.w3.org/2000/svg', old = grid.querySelector('svg.pm-wires'), box = grid.getBoundingClientRect()
    if (old) old.remove()
    if (!box.width) return
    const svg = document.createElementNS(NS, 'svg')
    svg.setAttribute('class', 'pm-wires'); svg.setAttribute('aria-hidden', 'true'); svg.setAttribute('width', box.width); svg.setAttribute('height', box.height)
    steps.forEach((s) => list(s.after).forEach((a) => {
      if (!nodes[a] || !nodes[s.id]) return
      const p = nodes[a].getBoundingClientRect(), q = nodes[s.id].getBoundingClientRect()
      const x1 = p.left + p.width / 2 - box.left, y1 = p.bottom - box.top, x2 = q.left + q.width / 2 - box.left, y2 = q.top - box.top - 2, m = y2 - 14
      const w = document.createElementNS(NS, 'path')
      w.setAttribute('d', `M${x1} ${y1}V${m}H${x2}V${y2}M${x2 - 4} ${y2 - 6}L${x2} ${y2}L${x2 + 4} ${y2 - 6}`)
      w.setAttribute('data-pm-wire', a + '>' + s.id)
      svg.appendChild(w)
    }))
    grid.prepend(svg)
  }

  /* ── 고른 호출 ── */
  const kv = (rows) => el('dl', { class: 'pm-kv' }, rows.filter((r) => r[1]).flatMap(([k, t]) => [el('dt', { text: k }), el('dd', null, t)]))
  function detail(s, ctx) {
    const { texts, run } = ctx, out = obj(s.out), schema = texts[out.schema]
    const mine = run && s.trace ? run.of(s.trace) : 0
    return [
      el('h5', { class: 'pm-h5', text: s.name || s.id }),
      kv([['호출 조건', s.when], ['재시도', s.retry], ['모델', s.model], ['출력 한도', s.maxTokens ? num(s.maxTokens) + ' 토큰' : ''], ['온도', s.temperature == null ? '' : String(s.temperature)],
        ['호출 위치', s.called ? el('span', { class: 'mono pm-path', text: s.called.replace('#', ' · ') }) : ''], ['그 밖의 변경', s.change], ['참고', s.note]]),
      el('div', { class: 'pm-io' }, [
        el('div', { 'data-pm-in': '1' }, [el('h6', { text: '입력' }), el('ul', null, list(s.in).map((x) => el('li', null, [x.what, x.limit ? el('span', { class: 'pm-limit', text: x.limit }) : null])))]),
        el('div', { 'data-pm-out': '1' }, [el('h6', { text: '출력' }), out.what ? el('p', { text: out.what }) : null, out.where ? el('p', { class: 'pm-limit', text: '형식: ' + out.where }) : null, schema ? fold('출력 스키마', schema, ctx) : null])]),
      ...words(s, ctx),
      mine ? el('button', { type: 'button', class: 'btn sm', 'data-pm-to-run': s.trace, onclick: () => run.show(s.trace) }, mine + '번 호출한 기록 보기') : null,
    ].filter(Boolean)
  }
  function where(t, { c, v }) {
    const gh = v.commit && /^[\w.-]+\/[\w.-]+$/.test(c.repo) ? 'https://github.com/' + c.repo + '/blob/' + v.commit + '/' + t.path.split('/').map(encodeURIComponent).join('/') + (t.name && t.line ? '#L' + t.line : '') : ''
    const label = t.path + (t.name ? ' · ' + t.name : '')
    return gh ? el('a', { class: 'lnk mono pm-path', href: gh, target: '_blank', rel: 'noopener noreferrer', text: label }) : el('span', { class: 'mono pm-path', text: label })
  }
  // 전문은 글자 그대로 보인다(마크다운으로 그리지 않는다 — 모델이 받는 글이 그것이다)
  function textBox(t, { docs }) {
    const now = read(docs, 'prompt:' + t.id), diff = t.state === 'changed' ? read(docs, 'prompt-diff:' + t.id) : null
    if (now == null) return el('p', { class: 'doc-msg', text: t.state === 'gone' ? '코드에서 이 프롬프트를 찾지 못했어요. 이동했거나 이름이 바뀌었을 수 있어요.' : '지금은 코드를 읽을 수 없어 프롬프트를 보여 드리지 못해요. 저장소에서 확인해 주세요.' })
    const pre = el('pre', { class: 'pm-text', tabindex: '0', 'data-pm-text': t.id })
    const full = () => { clear(pre).append(now); pre.classList.remove('diff') }
    const part = () => {
      clear(pre); pre.classList.add('diff')
      diff.split('\n').forEach((l) => { const k = l[0] === '+' ? 'ins' : l[0] === '-' ? 'del' : l[0] === '@' ? 'gap' : 'eq'; pre.append(el('span', { class: 'pm-' + k, 'data-pm-line': k }, k === 'gap' ? '⋯' : (k === 'ins' ? '+ ' : k === 'del' ? '− ' : '  ') + l.slice(1))) })
    }
    full()
    return el('div', null, [t.cut ? el('p', { class: 'pm-hint faint small', 'data-pm-cut': t.id, text: '글이 길어 앞부분 ' + num(t.cut) + '자만 보여요. 전체는 저장소에서 확인해 주세요.' }) : null, diff == null ? null : choice([['전체', full], ['변경 내용', part]], '프롬프트 보기'), pre])
  }
  function choice(items, label) {
    const g = el('div', { class: 'seg pm-seg', role: 'radiogroup', 'aria-label': label })
    items.forEach(([name, fn], i) => g.append(el('button', { type: 'button', role: 'radio', 'aria-checked': String(!i), onclick: (e) => { [...g.children].forEach((b) => b.setAttribute('aria-checked', String(b === e.currentTarget))); fn() } }, name)))
    return g
  }
  const head = (t, ctx) => el('div', { class: 'pm-t-head' }, [stateChip(t.state), where(t, ctx)])
  function words(s, ctx) {
    const ps = list(s.prompts).map((p) => [p, ctx.texts[p.id]]).filter((x) => x[1])
    if (!ps.length) return []
    const hold = el('div', { class: 'pm-words' }), show = (t) => clear(hold).append(head(t, ctx), textBox(t, ctx))
    show(ps[0][1])
    return [el('h6', { class: 'pm-h6', text: '프롬프트' }), ps.length > 1 ? choice(ps.map(([p, t], i) => [p.role || (i ? '프롬프트 ' + (i + 1) : '기본'), () => show(t)]), '프롬프트 종류') : null, hold]
  }
  function fold(label, t, ctx) {
    const d = el('details', { class: 'pm-fold' }, el('summary', { text: label }))
    d.addEventListener('toggle', () => { if (d.open && d.children.length === 1) d.append(head(t, ctx), textBox(t, ctx)) })
    return d
  }

  /* ── 실제로 부른 기록(model-trace/1 — notes-app docs/model-call-trace/format.md). 모르는 칸은 지나간다 ── */
  const RUN = { ok: ['정상', 'good'], cut: ['답 끊김', 'dirty'], error: ['오류', 'bad'] }
  const WHY = { refused: '모델이 답변을 거절했어요.', cut: '출력 한도에 닿아 답이 중간에 끊겼어요.', unread: '답이 비었거나 형식이 맞지 않았어요.', timeout: '제한 시간 안에 답이 오지 않았어요.', aborted: '호출이 중단됐어요.', network: '연결이 끊겼어요.', error: '원인을 알 수 없는 오류가 났어요.' }
  const NOBODY = { off: '입력과 출력 내용을 저장하지 않은 기록이에요.', excluded: '이 기능은 입력과 출력 내용을 저장하지 않아요.', private: '입력과 출력 내용을 볼 권한이 없는 기록이에요.', expired: '보관 기간이 지나 입력과 출력 내용이 삭제됐어요.', erased: '입력과 출력 내용이 삭제됐어요.' }
  const secs = (ms) => (ms < 1000 ? Math.round(ms) + 'ms' : (ms / 1000).toFixed(1) + '초')
  const tok = (n) => (n == null ? '' : num(n))
  function trace(docs, steps) {
    const w = json(read(docs, 'prompt-run') || ''), d = w && obj(w.trace)
    if (!d || !Array.isArray(d.spans)) return null
    const r = obj(d.run), u = obj(r.usage), spans = d.spans.map(obj).filter((s) => str(s.span_id)), ids = new Set(spans.map((s) => s.span_id))
    const at = (s) => Date.parse(s.start_time), t0 = Math.min(...spans.map(at).filter(isFinite)), total = Math.max(1, +r.duration_ms || 0, ...spans.map((s) => at(s) - t0 + (+s.duration_ms || 0)).filter(isFinite))
    const kids = {}, rows = [], done = new Set()
    spans.forEach((s) => { const p = ids.has(s.parent_span_id) ? s.parent_span_id : ''; (kids[p] = kids[p] || []).push(s) })
    const walk = (p, deep) => list(kids[p]).sort((a, b) => at(a) - at(b)).forEach((s) => { if (done.has(s.span_id)) return; done.add(s.span_id); rows.push([s, deep]); walk(s.span_id, deep + 1) })
    walk('', 0)
    // 사람이 붙인 단계 이름이 있으면 그것을, 없으면 기록의 이름을 보인다
    const say = (s) => { const n = str(obj(s.attributes)['gen_ai.prompt.name']), t = n && steps.find((x) => x.trace === n); return (t && t.name) || str(s.name) || '호출' }
    // 같은 이름이 여럿이면 몇 번째인지 붙인다(어느 것을 다시 호출했는지 가르게)
    const title = (s) => { const same = rows.map((r) => r[0]).filter((y) => say(y) === say(s) && y.kind === s.kind); return say(s) + (same.length > 1 ? ' ' + (same.indexOf(s) + 1) : '') }
    const nameOf = (id) => { const s = spans.find((x) => x.span_id === id); return s ? title(s) : '' }
    const ul = el('ol', { class: 'pm-run-list' }, rows.map(([s, deep]) => span(s, deep, { t0, total, at, title, nameOf, light: !!w.light })))
    const st = RUN[r.status] || ['', '']
    const node = el('section', { class: 'pm-run', 'data-pm-run': str(r.id) }, [
      el('h4', { class: 'pm-h' }, ['실제 호출 기록', el('span', { class: 'faint small', text: ' 가상 자료로 진행한 ' + (r.source === 'eval' ? '평가' : '시험') })]),
      el('p', { class: 'pm-run-sum' }, [st[0] ? el('span', { class: 'pill ' + st[1], text: st[0] + (r.status === 'cut' && r.cuts ? ' ' + num(r.cuts) + '번' : '') }) : null, r.name ? el('b', { text: r.name }) : null,
        el('span', { text: ['호출 ' + num(+r.calls || 0) + '번', secs(+r.duration_ms || 0), '입력 ' + tok(u.input_tokens || 0) + ' 토큰', '출력 ' + tok(u.output_tokens || 0) + ' 토큰' + (u.reasoning_output_tokens ? '(추론 ' + tok(u.reasoning_output_tokens) + ')' : '')].join(' · ') })]),
      ul, d.truncated ? el('p', { class: 'doc-msg', text: '호출이 많아 일부만 표시해요.' }) : null])
    const by = (name) => [...ul.querySelectorAll('[data-pm-prompt]')].filter((n) => n.dataset.pmPrompt === name)
    return { node, of: (name) => by(name).length, show: (name) => { by(name).forEach((n, i) => { n.classList.add('hit'); if (!i) { n.querySelector('details').open = true; n.scrollIntoView({ block: 'center' }) } }) } }
  }
  function span(s, deep, x) {
    const a = obj(s.attributes), st = RUN[s.status] || RUN.ok, ms = +s.duration_ms || 0, from = x.at(s) - x.t0, call = s.kind === 'call'
    const again = list(s.links).find((l) => obj(l).rel === 'retry_of'), out = a['gen_ai.usage.output_tokens'], think = a['gen_ai.usage.reasoning.output_tokens'], input = a['gen_ai.usage.input_tokens']
    const bar = el('span', { class: 'pm-bar', 'aria-hidden': 'true' }, el('i', { class: s.status, style: 'left:' + (isFinite(from) ? from / x.total * 100 : 0).toFixed(2) + '%;width:' + Math.max(1, ms / x.total * 100).toFixed(2) + '%' }))
    const sum = el('summary', null, [el('span', { class: 'pm-s-name', style: 'padding-left:' + Math.min(deep, 5) * 16 + 'px' }, [el('b', { text: x.title(s) }), s.status !== 'ok' ? el('span', { class: 'pill ' + st[1], text: st[0] }) : null, again ? el('span', { class: 'pill wait', text: '재시도' }) : null, call ? null : el('span', { class: 'faint small', text: s.kind === 'agent' ? '에이전트 실행' : '묶음' })]),
      bar, el('span', { class: 'pm-s-num num' }, [el('span', { text: secs(ms) }), input != null || out != null ? el('span', { class: 'faint', text: '입력 ' + (tok(input) || '?') + ' · 출력 ' + (tok(out) || '?') }) : null])])
    const det = el('details', null, sum)
    det.addEventListener('toggle', () => { if (det.open && det.children.length === 1) det.append(spanBody(s, a, { again, think, out, x })) })
    return el('li', { 'data-pm-span': s.span_id, 'data-status': s.status, 'data-pm-prompt': str(a['gen_ai.prompt.name']) || null }, det)
  }
  function spanBody(s, a, { again, think, out, x }) {
    const cap = a['gen_ai.request.max_tokens'], media = list(a['shop.input.media']), b = s.body && typeof s.body === 'object' ? s.body : null
    const box = el('div', { class: 'pm-s-body' }, [
      s.status !== 'ok' ? el('p', { class: 'pm-s-why', text: WHY[a['error.type']] || WHY[s.status === 'cut' ? 'cut' : 'error'] }) : null,
      again ? el('p', { class: 'pm-limit', text: '「' + (x.nameOf(again.span_id) || '앞 호출') + '」 다시 호출했어요.' }) : null,
      kv([['모델', str(a['gen_ai.response.model'] || a['gen_ai.request.model'])], ['출력 토큰', out == null ? '' : num(out) + (cap ? ' / 한도 ' + num(cap) : '') + (think ? ' (추론 ' + num(think) + ')' : '')], ['출력 스키마', str(a['shop.schema.name'])],
        ['프롬프트', a['gen_ai.prompt.name'] ? el('span', { class: 'mono pm-path', text: a['gen_ai.prompt.name'] }) : ''], ['전송 횟수', a['shop.http.attempts'] > 1 ? num(a['shop.http.attempts']) + '번' : ''], ['첨부', media.length ? media.map((m) => obj(m).type + ' ' + num(Math.round((+obj(m).bytes || 0) / 1024)) + 'KB').join(' · ') : '']])])
    if (b) h.add(box, [messages('입력 내용', b['gen_ai.input.messages']), messages('출력 내용', b['gen_ai.output.messages']), b.truncated ? el('p', { class: 'pm-limit', text: '내용이 길어 중간을 생략했어요.' }) : null])
    else if (s.kind === 'call') box.append(el('p', { class: 'doc-msg', 'data-pm-nobody': '1', text: x.light ? '기록 용량이 커서 입력과 출력 내용은 보여 주지 않아요.' : NOBODY[a['shop.body']] || '입력과 출력 내용이 없는 기록이에요.' }))
    else if (s.kind === 'agent') box.append(el('p', { class: 'doc-msg', text: '에이전트가 따로 호출한 모델은 기록에 없어요.' }))
    return box
  }
  const ROLE = { system: '지침', user: '요청', assistant: '모델', tool: '도구' }
  function messages(label, ms) {
    ms = list(ms).map(obj)
    if (!ms.length) return null
    const part = (p) => { p = obj(p); return typeof p.content === 'string' ? p.content : p.type === 'media' ? '[첨부 파일 ' + str(p.media_type) + ']' : JSON.stringify(p, null, 1) }
    return el('div', { class: 'pm-msgs' }, [el('h6', { text: label })].concat(ms.map((m) => el('div', { class: 'pm-msg' }, [el('span', { class: 'pm-role', text: ROLE[m.role] || str(m.role) }), el('pre', { class: 'pm-text', tabindex: '0', text: list(m.parts).map(part).join('\n\n') })]))))
  }
  return { parse, pill, box, owns }
}
