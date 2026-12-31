/* 저널의 반응 · 의견 — 글마다 좋아요 · 싫어요와 의견, 권한자의 「공식 피드백으로 보내기」, 의견에서 온 승인 요청.
   반응과 의견은 시트 「저널 의견 쓰기」의 자기 자리에 적고(SRC.talk), 셈과 답은 수집기가 「저널 의견」 탭에 비춘다. 여기서 누른 것은 셈이 올 때까지 이 브라우저가 먼저 보인다.
   누가 공식 피드백을 보낼 수 있는지는 화면의 안내일 뿐이고, 정하는 것은 수집기다(opinions.py).
   의견은 회사 사람 누구나 쓰는 글이다 — 언제나 글자 그대로(textContent) 보이고 마크다운 · 주소로 바꾸지 않는다. */
window.CB_TALK = function (h) {
  'use strict'
  const { S, el, add, clear, svgIcon, str, parseTime, rel, fmtFull } = h
  const COLS = ['종류', '번호', '글', 'change', '누가', '때', '내용', '갈래', 'AI 답', '상태', '누가 정하나', '자료']
  const OUT = 'change-board-journal-out', MAX = 1000, AGAIN = 6 * 60000, GIVE_UP = 3 * 86400000, FULL = '자리'
  const LANE = { spec: '스펙', arch: '아키텍처' }, NEED = { po: 'PO', architect: '아키텍트' }
  const UP = 'M7 10v10H4V10zM7 10l4-7c1.5 0 2.4 1 2.1 2.6L12.5 9H18a2 2 0 0 1 2 2.4l-1.3 6.6A2.5 2.5 0 0 1 16.2 20H7', DOWN = 'M17 14V4h3v10zM17 14l-4 7c-1.5 0-2.4-1-2.1-2.6l.6-3.4H6a2 2 0 0 1-2-2.4L5.3 6A2.5 2.5 0 0 1 7.8 4H17', SAY = 'M4 5h16v11H10l-5 4v-4H4z'
  const none = () => ({ on: false, react: new Map(), ops: [], refused: new Map() })
  S.talk = none()

  /* ── 읽기 ── */
  const json = (v) => { try { return v && typeof v === 'object' ? v : JSON.parse(v || 'null') || {} } catch (e) { return {} } }
  const people = (v) => (Array.isArray(v) ? v : []).map((x) => ({ u: str(x && x[0]), name: str(x && x[1]) || '?', cid: str(x && x[2]) })).filter((x) => x.u)
  function parse(rows) {
    if (rows == null) return none()
    const out = none()
    out.on = true
    for (const g of rows) {
      const kind = str(g['종류']), d = json(g['자료'])
      if (kind === '반응') out.react.set(str(g['글']), { up: people(d.up), down: people(d.down), off: people(d.off) })
      else if (kind === '받지 않음') out.refused.set(str(g['번호']), str(g['내용']))
      else if (kind === '의견' && str(g['번호'])) out.ops.push({ id: str(g['번호']), post: str(g['글']), key: str(g.change), by: str(g['누가']), at: parseTime(g['때']), text: String(g['내용'] || ''), lane: LANE[d.lane] ? d.lane : '', ai: LANE[d.ai] ? d.ai : '',
        reply: String(g['AI 답'] || ''), state: str(d.state), need: NEED[d.need] ? d.need : 'po', ask: str(d.ask), u: str(d.u), cid: str(d.cid), title: str(d.title), src: str(d.src), note: str(d.note),
        end: d.end ? { by: str(d.end.by), at: parseTime(d.end.at), why: String(d.end.why || ''), text: String(d.end.text || '') } : null })
    }
    return out
  }

  /* ── 나 · 누가 정하나 ── */
  const me = () => { const m = S.me || (h.SRC && h.SRC.me && h.SRC.me()); return m && m.email ? String(m.email).trim().toLowerCase() : '' }
  const meU = () => me().split('@')[0]
  // 아키텍트로 적힌 사람이 아무도 없으면 아키텍처도 PO 가 정한다
  const needOf = (lane) => (lane === 'arch' && (!S.roles || Object.values(S.roles).some((p) => p.roles.includes('architect'))) ? 'architect' : 'po')
  const decides = (lane) => { const mine = h.myRoles(); return mine === null || mine.includes(needOf(lane)) }
  const lanesMine = () => ['spec', 'arch'].filter(decides)
  // 이 화면에서 남길 수 없는 까닭('' = 남길 수 있음)
  function why() {
    if (h.local && h.SRC && h.SRC.alone) return '이 컴퓨터의 대시보드에서는 좋아요와 의견을 남길 수 없어요. 구글 시트를 연결한 대시보드에서 남겨 주세요.'
    if (h.local) return 'AI CTO 화면에서는 누가 눌렀는지 알 수 없어 좋아요와 의견을 남길 수 없어요. 대시보드에서 남겨 주세요.'
    if (S.preview || !h.SRC || !h.SRC.talk) return '미리 보기에서는 남길 수 없어요.'
    return ''
  }

  /* ── 이 브라우저에서 방금 남긴 것 — 시트에 실린 것이 보일 때까지 ── */
  let out = []
  try { out = (JSON.parse(localStorage.getItem(OUT) || '[]') || []).filter((x) => x && x.cid && x.post) } catch (e) { out = [] }
  const keep = () => { try { localStorage.setItem(OUT, JSON.stringify(out)) } catch (e) { /* 이 창에서만 */ } }
  const mine = () => out.filter((x) => x.u === meU())
  function settle() {
    const have = new Set(S.talk.ops.map((o) => o.cid))
    for (const r of S.talk.react.values()) for (const x of r.up.concat(r.down, r.off)) have.add(x.cid)
    const before = out.length, seen = out.map((x) => have.has(x.cid)), later = (x, i) => out.some((y, j) => j > i && seen[j] && y.do !== 'say' && y.post === x.post && y.u === x.u)
    out = out.filter((x, i) => {
      if (seen[i]) return false
      const no = S.talk.refused.get(x.cid)
      if (no) { x.bad = no; x.no = true }
      // 반응은 마지막 것만 남는다 — 뒤에 누른 것이 실렸거나, 보낸 지 오래면(다른 기기에서 바꿈) 다시 보내지 않는다
      if (x.do !== 'say' && !no && (later(x, i) || (x.sent && Date.now() - x.sent > AGAIN))) return false
      if (x.do !== 'say') return Date.now() - x.at < GIVE_UP
      // 의견은 때가 지났다고 말없이 버리지 않는다 — 보낸 지 사흘이 되도록 실리지 않으면 그만 보내고, 글을 보인 채 까닭을 알린다
      if (!no && x.first && Date.now() - x.first > GIVE_UP) { x.bad = '보낸 지 3일이 지났는데 아직 모두에게 보이지 않아요. 글을 복사해 다시 남겨 주세요.'; x.no = true }
      return true
    })
    if (out.length !== before) keep()
  }
  let sending = false
  // 자리에 옮겨 적는다 — 처음이면 자리가 열릴 때까지 기다렸다가 다음 읽기에서 이어 보낸다
  function flush(byHand) {
    const todo = mine().filter((x) => !x.no && (!x.sent || Date.now() - x.sent > AGAIN))
    if (sending || !todo.length || why()) return
    sending = true
    h.SRC.talk.put(todo.map((x) => ({ v: 1, id: x.cid, at: new Date(x.at).toISOString(), post: x.post, do: x.do, ...(x.do === 'say' ? { text: x.text, lane: x.lane } : {}) })), !!byHand).then((r) => {
      for (const x of todo) { delete x.bad; if (r === 'wait') x.wait = true; else { delete x.wait; x.sent = Date.now(); x.first = x.first || x.sent } }
    }, (e) => { for (const x of todo) if (!(e && e.code === 'quiet')) x.bad = (e && e.message) || String(e); else if (x.do === 'say') x.bad = '구글 로그인을 다시 확인해야 해요.' }).then(() => { sending = false; keep(); refresh(); if (mine().some((x) => !todo.includes(x) && !x.sent && !x.wait && !x.bad)) flush(byHand) })
  }
  function push(x) {
    if (x.do !== 'say') out = out.filter((y) => !(y.u === meU() && y.post === x.post && y.do !== 'say' && !y.sent)) // 바꿔 누르면 아직 보내지 않은 앞 것은 뺀다
    const a = new Uint8Array(9)
    crypto.getRandomValues(a)
    out.push({ ...x, cid: 'c' + [...a].map((b) => b.toString(36).padStart(2, '0')).join('').slice(0, 14), u: meU(), at: Date.now() })
    keep(); refresh(); flush(true)
  }

  /* ── 셈 ── */
  function votes(post) {
    const r = S.talk.react.get(post) || { up: [], down: [] }, u = meU(), last = mine().filter((x) => x.post === post && x.do !== 'say' && !x.no).pop()
    const v = { up: r.up.slice(), down: r.down.slice(), my: r.up.some((x) => x.u === u) ? 'up' : r.down.some((x) => x.u === u) ? 'down' : '', busy: !!last }
    if (last) {
      v.up = v.up.filter((x) => x.u !== u); v.down = v.down.filter((x) => x.u !== u); v.my = last.do === 'none' ? '' : last.do
      if (v.my) v[v.my].push({ u, name: h.whoName(me()) })
    }
    return v
  }
  const pendingSays = (post) => mine().filter((x) => x.post === post && x.do === 'say')
  // 보내는 중인 결정 — 받은 사건에 적었지만 아직 처리되지 않은 것
  const deciding = (o) => h.eventsOf(o.key).some((e) => e.kind === 'opinion-send' && h.evStatus(e) === 'pending' && str(e.text).split('\n')[0].slice(9).split(',').includes(o.id)) || h.eventsOf(o.id).some((e) => h.evStatus(e) === 'pending')

  /* ── 의견 한 줄 ── */
  function stateLine(o) {
    const who = NEED[o.need], line = (cls, kids) => el('p', { class: 'tk-state ' + cls, 'data-talk-state': o.state }, kids)
    if (o.end && o.state === 'sent') return line('good', [el('b', { text: o.end.by }), ' 님이 공식 피드백으로 보냈어요', isFinite(o.end.at) ? ' · ' + rel(o.end.at) : ''])
    if (o.end && o.state === 'no') return line('bad', [el('b', { text: o.end.by }), ' 님이 거절했어요', el('span', { class: 'tk-why', text: '까닭: ' + o.end.why })])
    if (deciding(o)) return line('', '보내는 중이에요.')
    if (o.state === 'ask') return line('wait', [who + '의 승인을 기다려요. 승인해야 작업자에게 전해져요. ', o.ask ? el('button', { type: 'button', class: 'tk-link', 'data-talk-ask': o.ask, onclick: () => h.showAsk(o.ask) }, '승인 요청 보기') : null])
    if (o.state === 'own') return line('', '아직 작업자에게 보내지 않았어요. 아래 「공식 피드백으로 보내기」를 눌러야 작업자가 고쳐요.')
    return line('', 'AI가 의견을 읽고 답을 쓰고 있어요. 1~2분 걸려요.')
  }
  function opNode(o, card) {
    const me_ = o.u === meU(), can = o.lane && decides(o.lane) && !h.local && !h.sendWhy(['po', 'architect'], 'opinion-lane') && (o.state === 'ask' || o.state === 'own') && !deciding(o), to = o.lane === 'spec' ? 'arch' : 'spec'
    return el('li', { class: 'tk-op', 'data-op': o.id }, [
      el('div', { class: 'tk-top' }, [el('b', { text: o.by + (me_ ? '(나)' : '') }), el('span', { class: 'tk-when', title: fmtFull(o.at), 'data-t': isFinite(o.at) ? o.at : null }, rel(o.at)),
        el('span', { class: 'pill tk-lane', 'data-lane': o.lane || 'wait', title: o.ai && o.lane && o.ai !== o.lane ? 'AI 는 ' + LANE[o.ai] + '로 봤어요' : null, text: o.lane ? LANE[o.lane] : 'AI가 정하는 중' })]),
      card && o.title && o.post.slice(0, 2) !== 'c:' ? el('p', { class: 'tk-on', text: '저널 글 「' + o.title + '」에 남긴 의견' }) : null,
      el('p', { class: 'tk-text', text: o.text }),
      o.reply ? el('div', { class: 'tk-ai' }, [el('span', { class: 'tk-ai-h', text: 'AI 답 · 결정이 아닌 참고용' }), el('p', { text: o.reply }),
        o.state === 'ask' ? el('p', { class: 'tk-ai-end', text: (o.need === 'po' ? 'PO가' : '아키텍트가') + ' 승인해 주시면 하겠습니다.' }) : null]) : o.note ? el('p', { class: 'tk-note', text: o.note }) : null,
      stateLine(o),
      can && needOf(to) !== needOf(o.lane) ? el('button', { type: 'button', class: 'tk-link', 'data-talk-hand': to, onclick: () => hand(o, to) }, LANE[to] + ' 의견으로 바꾸기') : null,
    ])
  }
  const pendNode = (x) => el('li', { class: 'tk-op is-out', 'data-out': x.cid }, [
    el('div', { class: 'tk-top' }, [el('b', { text: h.whoName(me()) + '(나)' }), el('span', { class: 'tk-when', text: '방금' })]), el('p', { class: 'tk-text', text: x.text }),
    el('p', { class: 'tk-state' + (x.bad ? ' bad' : ''), role: 'status' }, [x.no ? (x.first && !S.talk.refused.has(x.cid) ? '' : '의견을 받지 않았어요 — ') + x.bad : x.bad ? '의견을 보내지 못했어요. ' + x.bad + ' 확인한 뒤 「다시 보내기」를 눌러 주세요.' : x.wait && S.talk.refused.has(FULL) ? S.talk.refused.get(FULL) : x.wait ? '첫 의견은 보내기까지 1분쯤 걸려요. 기다리면 자동으로 보내요. 창을 닫아도 다음에 열면 이어서 보내요.' : '보내는 중… 1분쯤 뒤 모두에게 보여요.', ' ',
      x.bad ? el('button', { type: 'button', class: 'tk-link', onclick: () => { if (x.no) { out = out.filter((y) => y !== x); keep(); refresh() } else { delete x.bad; delete x.sent; flush(true) } } }, x.no ? '지우기' : '다시 보내기') : null])])

  /* ── 고르기 · 쓰기 ── */
  const LANE_SAY = { '': 'AI가 고름', spec: '스펙', arch: '아키텍처' }
  const LANE_TIP = { '': 'AI가 의견을 읽고 스펙인지 아키텍처인지 정해요.', spec: '화면, 동작, 글, 범위처럼 무엇이 어떻게 되어야 하는지에 대한 의견이에요. 받아들일지는 PO가 정해요.', arch: '구조, 저장, 성능, 기술처럼 어떻게 만들지에 대한 의견이에요. 받아들일지는 아키텍트가 정해요.' }
  function laneSeg(name, get, set, opts) {
    const box = el('div', { class: 'tk-seg', role: 'radiogroup', 'aria-label': '무엇에 대한 말인지' })
    const paint = () => { clear(box); opts.forEach((v) => box.appendChild(el('button', { type: 'button', role: 'radio', 'aria-checked': String(get() === v), 'data-lane-pick': v || 'ai', title: v === 'arch' && needOf(v) === 'po' ? LANE_TIP[v].replace('아키텍트가', 'PO가') : LANE_TIP[v], onclick: (e) => { set(v); paint(); const b = box.querySelector('[aria-checked=true]'); if (b && e.detail === 0) b.focus() } }, LANE_SAY[v]))) }
    paint()
    return box
  }
  const drafts = new Map() // 글 번호 → { text, lane } — 1분마다 다시 그려도 쓰던 글이 남는다
  function composer(post, place) {
    const d = drafts.get(post) || { text: '', lane: '' }
    drafts.set(post, d)
    const no = why()
    const ta = el('textarea', { 'aria-label': '의견', maxlength: String(MAX), rows: '2', placeholder: place, disabled: !!no })
    ta.value = d.text
    const go = el('button', { type: 'button', class: 'btn sm primary', 'data-talk-say': post, disabled: !!no || !d.text.trim(), onclick: () => { const t = ta.value.trim(); if (!t) return; ta.value = d.text = ''; go.disabled = true; push({ post, do: 'say', text: t, lane: d.lane }) } }, '의견 남기기')
    ta.addEventListener('input', () => { d.text = ta.value; go.disabled = !ta.value.trim() })
    ta.addEventListener('keydown', (e) => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey) && !e.isComposing) { e.preventDefault(); go.click() } })
    return el('div', { class: 'tk-write' }, [ta, el('div', { class: 'tk-foot' }, [laneSeg(post, () => d.lane, (v) => { d.lane = v }, ['', 'spec', 'arch']), go]), el('p', { class: 'tk-note', text: no || '의견만으로는 작업이 바뀌지 않아요. ' + (needOf('arch') === 'po' ? '스펙과 아키텍처 의견을 받아들일지는 모두 PO가 정해요.' : '의견을 받아들일지는 스펙은 PO가, 아키텍처는 아키텍트가 정해요.') })])
  }

  /* ── 권한자가 보내기 ── */
  const sendable = (list) => list.filter((o) => (o.state !== 'sent') && !deciding(o) && (o.lane ? decides(o.lane) : lanesMine().length === 2)) // 갈래를 모르면 둘 다 정하는 사람만
  function sendBtn(list, c) {
    if (h.local || !c || h.sendWhy(['po', 'architect'], 'opinion-send')) return null
    const mineOps = sendable(list)
    return mineOps.length ? el('button', { type: 'button', class: 'btn sm tk-send', 'data-talk-send': c.key, onclick: () => decide(c, list) }, '공식 피드백으로 보내기') : null
  }
  const officialDraft = new Map()
  function decide(c, list) {
    const can = sendable(list), pick = new Set(can.filter((o) => o.state !== 'no').map((o) => o.id)), rest = list.filter((o) => o.state !== 'sent' && !can.includes(o))
    const d = officialDraft.get(c.key) || { text: '' }
    officialDraft.set(c.key, d)
    const box = el('div', { class: 'tk-picks' }, [el('p', { class: 'tk-picks-h', text: '바탕으로 삼을 의견' })].concat(
      can.map((o) => el('label', { class: 'tk-pick' }, [el('input', { type: 'checkbox', value: o.id, checked: pick.has(o.id), onchange: (e) => { if (e.target.checked) pick.add(o.id); else pick.delete(o.id) } }), el('span', null, [el('b', { text: o.by }), ' ', o.text])])),
      rest.map((o) => el('p', { class: 'tk-pick is-off', text: o.by + ' 님의 의견 — ' + (o.lane ? LANE[o.lane] + ' 의견이라 ' + NEED[needOf(o.lane)] + '만 보낼 수 있어요.' : 'AI가 스펙인지 아키텍처인지 정하고 있어 아직 고를 수 없어요.') }))))
    const st = c.stage, after = h.ended(c) ? '끝난 작업을 다시 열지 않고, 이 작업을 고치는 새 작업을 만들어요.' : st === '검수 대기' ? '보내면 검수 대기에서 「구현 중」으로 돌아가 작업자가 고치기 시작해요.' : '보내면 작업자가 이어서 고쳐요.'
    h.confirmBox({ title: '공식 피드백으로 보내기', ok: '보내기', extra: box, valid: () => pick.size > 0, input: '작업자가 고칠 내용(필수)', required: true, need: '의견을 하나 이상 고르고, 작업자가 고칠 내용을 적어야 보낼 수 있어요.', draft: d, max: 3000,
      body: [el('b', { text: c.title || c.key }), ' — ' + after + ' 고른 의견의 원문과 남긴 사람도 함께 전해요.'] }).then((r) => {
      if (!r || !r.text || !pick.size) return
      officialDraft.delete(c.key)
      h.send(c, 'opinion-send', 'opinions=' + [...pick].join(',') + '\n' + r.text)
      refresh()
    })
  }
  function hand(o, to) {
    h.confirmBox({ title: LANE[to] + ' 의견으로 바꾸기', ok: '바꾸기', body: [el('b', { text: o.by }), ' 님의 의견을 ' + LANE[to] + ' 의견으로 바꾸면, 받아들일지는 ' + NEED[needOf(to)] + '가 정해요.' + (decides(to) ? '' : ' 나는 더 이상 정할 수 없어요.')] }).then((r) => {
      if (r) { h.sendQ(o.id, 'opinion-lane', 'lane=' + to, '바꾸기'); refresh() }
    })
  }

  /* ── 저널 글 아래 ── */
  const feet = new Map(), openAt = new Set()
  const n = (x) => (x ? el('span', { class: 'num', text: String(x) }) : null)
  function names(v) {
    const say = (l) => l.map((x) => x.name + (x.u === meU() ? '(나)' : '')).join(', ')
    return [v.up.length ? '좋아요 ' + say(v.up) : '', v.down.length ? '싫어요 ' + say(v.down) : ''].filter(Boolean).join(' · ')
  }
  function paint(f) {
    const p = f.p, v = votes(p.id), ops = p.key ? S.talk.ops.filter((o) => o.post === p.id) : [], outs = pendingSays(p.id), no = why(), c = p.key ? h.findChange(p.key) : null, bad = mine().find((x) => x.post === p.id && x.do !== 'say' && x.bad)
    const opened = openAt.has(p.id), sig = JSON.stringify([v, ops, outs, no, opened, ops.map(deciding), h.myRoles(), needOf('arch'), c && c.stage, bad && bad.bad, S.write])
    if (sig === f.sig) return
    f.sig = sig
    const vote = (k, icon, name) => el('button', { type: 'button', class: 'tk-b', 'data-vote': k, 'aria-pressed': String(v.my === k), 'aria-label': name + ' ' + v[k].length, title: no || name, disabled: !!no, onclick: () => push({ post: p.id, do: v.my === k ? 'none' : k }) }, [svgIcon(icon), n(v[k].length)])
    const had = document.activeElement, was = had && f.bar.contains(had) ? had.dataset.vote || 'say' : ''
    clear(f.bar)
    add(f.bar, [vote('up', UP, '좋아요'), vote('down', DOWN, '싫어요'),
      p.key ? el('button', { type: 'button', class: 'tk-b', 'data-vote': 'say', 'aria-expanded': String(opened), 'aria-label': '의견 ' + (ops.length + outs.length), title: '의견 보기 · 남기기', onclick: () => { if (openAt.has(p.id)) openAt.delete(p.id); else openAt.add(p.id); paint(f); if (openAt.has(p.id)) { const t = f.box.querySelector('textarea'); if (t && !ops.length) t.focus({ preventScroll: true }) } } }, [svgIcon(SAY), el('span', { text: '의견' }), n(ops.length + outs.length)]) : null])
    if (was) { const b = f.bar.querySelector('[data-vote="' + was + '"]'); if (b) b.focus({ preventScroll: true }) }
    const who = names(v)
    f.who.hidden = !who && !bad; f.who.textContent = bad ? '보내지 못했어요 — ' + bad.bad : who; f.who.title = who; f.who.classList.toggle('bad', !!bad)
    f.box.hidden = !opened
    if (!opened) return
    if (!f.write) { f.box.appendChild(f.ol = el('ol', { class: 'tk-ops' })); f.box.appendChild(f.act = el('div', { class: 'tk-act' })); f.box.appendChild(f.write = composer(p.id, '이 소식에 대한 의견을 적어 주세요')) }
    clear(f.ol); add(f.ol, ops.map((o) => opNode(o)).concat(outs.map(pendNode))); f.ol.hidden = !ops.length && !outs.length
    clear(f.act); const s = sendBtn(ops, c); if (s) f.act.appendChild(s)
  }
  function foot(p) {
    if (!S.talk.on) return null
    let f = feet.get(p.id)
    if (!f) {
      f = { bar: el('div', { class: 'tk-bar', role: 'group', 'aria-label': '반응과 의견' }), who: el('p', { class: 'tk-who', hidden: true }), box: el('div', { class: 'tk-box', hidden: true }) }
      f.root = el('div', { class: 'tk', 'data-talk': p.id }, [f.bar, f.who, f.box])
      f.who.addEventListener('click', () => f.who.classList.toggle('all'))
      feet.set(p.id, f)
    }
    f.p = p
    paint(f)
    // 글을 새로 그리면 이 줄도 자리를 옮긴다 — 쓰던 칸의 커서를 돌려놓는다
    const a = document.activeElement
    if (a && a.tagName === 'TEXTAREA' && f.root.contains(a)) { const s = [a.selectionStart, a.selectionEnd]; setTimeout(() => { if (a.isConnected && document.activeElement !== a) { a.focus({ preventScroll: true }); a.setSelectionRange(...s) } }, 0) }
    return f.root
  }

  /* ── 카드 — 이 일에 모인 의견과, 말을 보내는 길 ── */
  const cards = new Set()
  function cardBox(c) {
    const f = { key: c.key, root: el('div', { class: 'tk tk-card', 'data-talk-card': c.key }), write: null }
    cards.add(f)
    paintCard(f)
    return f.root
  }
  function paintCard(f) {
    const c = h.findChange(f.key), post = 'c:' + f.key, ops = S.talk.ops.filter((o) => o.key === f.key).sort((a, b) => b.at - a.at), outs = pendingSays(post)
    const shut = !c || !c.news || c.news.hidden // 고객 비공개 저장소의 일은 역할 없는 사람의 의견을 받지 않는다
    const write = S.talk.on && !shut && !h.local && !h.canFeedback()
    const sig = JSON.stringify([ops, outs, write, ops.map(deciding), h.myRoles(), needOf('arch'), c && c.stage, S.write])
    if (sig === f.sig) return
    f.sig = sig
    f.root.hidden = !ops.length && !outs.length && !write
    const t = f.write && f.write.contains(document.activeElement) ? f.write.querySelector('textarea') : null, at = t && [t.selectionStart, t.selectionEnd]
    clear(f.root)
    add(f.root, [el('p', { class: 'tk-h' }, ['의견', n(ops.length + outs.length)]), ops.length || outs.length ? el('ol', { class: 'tk-ops' }, outs.map(pendNode).concat(ops.map((o) => opNode(o, true)))) : null, el('div', { class: 'tk-act' }, sendBtn(ops, c)),
      write ? (f.write = f.write || composer(post, '이 작업에 대한 의견을 적어 주세요')) : null])
    if (t) { t.focus({ preventScroll: true }); t.setSelectionRange(...at) }
  }

  // 카드의 「피드백 보내기」 · 「반려」 — 누가 무엇에 대해 보내는지로 공식 피드백인지 의견인지가 갈린다
  const ruled = () => h.contractAtLeast('1.47') && !h.local
  function route(lane) {
    if (!ruled()) return { official: true, need: 'po' }
    const all = lanesMine().length === 2
    return { official: all || (!!lane && decides(lane)), need: needOf(lane || 'spec'), all }
  }
  function laneFirst() { const m = lanesMine(); return m.length === 1 ? m[0] : '' }
  // → { node, lane(), token } — 고를 것이 없으면(두 갈래를 다 정하는 사람 · 옛 수집기 · AI CTO) node 가 없다
  function feedbackLane(state, onPick) {
    if (!ruled() || route('').all) return null
    if (state.lane === undefined) state.lane = laneFirst()
    const note = el('p', { class: 'tk-route', role: 'status' })
    const say = () => {
      const r = route(state.lane), start = '작업자에게 바로 전해지지 않고 의견으로 보내요. '
      note.textContent = r.official ? LANE[state.lane] + ' 의견은 ' + NEED[r.need] + '인 내가 정할 수 있어요. 보내면 작업자에게 바로 전해져 작업자가 고쳐요.' : state.lane ? start + 'AI가 먼저 답하고, ' + NEED[r.need] + '가 승인해야 작업자가 고쳐요.' : start + 'AI가 답하고 스펙인지 아키텍처인지 정해요. 스펙은 PO, 아키텍처는 ' + NEED[needOf('arch')] + '가 승인해야 작업자가 고쳐요.'
      note.dataset.route = r.official ? 'official' : 'opinion'
    }
    say()
    return el('div', { class: 'tk-lane-box' }, [laneSeg('fb', () => state.lane, (v) => { state.lane = v; say(); if (onPick) onPick() }, laneFirst() ? ['spec', 'arch'] : ['', 'spec', 'arch']), note])
  }
  // 받은 사건에 싣는 글 — 첫 줄이 갈래(약속한 낱말). 비우면 수집기가 정한다
  const feedbackText = (state, text) => (ruled() && state.lane && !route('').all ? 'lane=' + state.lane + '\n' + text : text)
  const plain = (text) => String(text || '').replace(/^lane=(spec|arch)\n/, '')

  /* ── 의견에서 온 승인 요청 ── */
  const askData = (d) => (Array.isArray(d.opinions) ? d.opinions.map((o) => ({ id: str(o.id), by: str(o.by), at: parseTime(o.at), text: String(o.text || ''), reply: String(o.reply || '') })).filter((o) => o.id) : null)
  const askBox = (list) => el('div', { class: 'tk-askbox' }, [el('ol', { class: 'tk-ops' }, list.map((o) => el('li', { class: 'tk-op', 'data-op': o.id }, [
    el('div', { class: 'tk-top' }, [el('b', { text: o.by }), el('span', { class: 'tk-when', title: fmtFull(o.at) }, rel(o.at)), el('span', { class: 'mono tk-id', text: o.id })]), el('p', { class: 'tk-text', text: o.text }),
    o.reply ? el('div', { class: 'tk-ai' }, [el('span', { class: 'tk-ai-h', text: 'AI 답 · 결정이 아닌 참고용' }), el('p', { text: o.reply })]) : null]))),
  el('p', { class: 'tk-note', text: '승인하면 위 의견이 공식 피드백으로 작업자에게 전해져 작업자가 고쳐요. 덧붙인 말도 함께 전해요. 거절하면 작업은 그대로이고, 까닭이 의견을 남긴 사람에게 보여요. 답할 때까지 기다리며 자동으로 진행되지 않아요.' })])

  function refresh() {
    for (const [id, f] of feet) if (f.root.isConnected) paint(f); else if (!f.box.querySelector('textarea') || !drafts.get(id) || !drafts.get(id).text) feet.delete(id)
    for (const f of cards) if (f.root.isConnected) paintCard(f); else if (f.seen) cards.delete(f); else f.seen = true
  }
  function apply(rows) {
    const was = S.talk.on
    S.talk = parse(rows)
    settle(); keep()
    refresh(); flush(false)
    return was !== S.talk.on // 참이면 저널을 다시 그린다(줄이 새로 생기거나 없어짐)
  }
  return { COLS, apply, refresh, foot, cardBox, route, feedbackLane, feedbackText, plain, askData, askBox, needOf, state: () => ({ on: S.talk.on, ops: S.talk.ops, out: out.slice() }) }
}
