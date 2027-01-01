// change 보드 — 화면(docs/CONTRACT.md 「대시보드」). 옛 작업 흐름 대시보드의 보드 · 목록 보기 · 그 자리에서 펼치는 카드 · 서랍(자세히 보기) ·
// 영상 썸네일 · 밝기 · 말투를 이어받은 새 파일이다. 데이터는 이 파일이 가져오지 않는다: 빌드가 붙인 출처(window.CB_SOURCE)를 부른다.
//   CB_SOURCE.read()      → { kind: 'sheet', change: [[…]], info: [[…]], events: [[…]], roles: [[…]] | null, title } (sheets.js — 로그인한 사람 권한으로
//                           「변경」 · 「정보」 · 「받은 사건」 · (v1.3) 「역할」(값 그대로 — 체크박스 = 참 · 거짓))
//                         | { kind: 'snapshot', snapshot }                       (preview.js — 빌드 인자 --preview 로만, 로컬 미리 보기)
//   CB_SOURCE.docs(c)     → [{ doc: 'proposal' | 'design' | 'spec:<capability>' | 'tasks' | 'record', body }] (시트 「문서」 — 자세히 보기를 열 때만)
//   CB_SOURCE.access()    → { write: true | false | null }  (「받은 사건」에 덧붙일 수 있는지 — 모르면 null, 미리 보기판에는 없음)
//   CB_SOURCE.send(ev)    → 「받은 사건」에 A~E 한 줄(시각 · 누가 · key · 종류 · 글) — 처리(「처리 시각」 · 「처리 결과」)는 수집기가 채운다
//   CB_SOURCE.grant(o) · upload(file, onProgress) → (v1.3 「새 요청」 첨부) 쓰기 + drive.file 한 번의 동의 · 내 드라이브에 올리고 회사 읽기 권한
//                         (v1.4 서랍에서 녹음한 음성도 같은 길 — 저장소는 기본 「알아서 정하기」 = propose key auto)
//   (v1.8) CB_SOURCE.readQueues() → { asks: [[…]] | null, qa: [[…]] | null } — 「승인 요청」 · 「질문」 탭만(20초마다 — 종 · 토스트 · 알림)
//   (v1.9) 「종료」 change 의 「마케팅 · 홍보」 — marketing · marketing-skip 사건, 상태는 질문 큐(분류 「마케팅」)에서
//   (v1.10) 영상이 없는 change 의 「영상 만들기」 — video 사건 · 상태는 「영상 만들기」 칸(record.md 「## 영상 요청」)
//   (v1.13) 「통계」 보기 — 유형별 · 재작업 · 사람 · 영상 · 검수자 평가(시트 「통계」 · 「검수자 평가」 탭, 수집기가 셈) · 거르기(기간 · 요청자 · 유형 · 저장소)
// 1분마다 다시 읽고(보이는 탭일 때), 헤더에 「N분 전 수집」(시트 「정보」의 마지막 수집 시각)을 보인다.
(function () {
  'use strict'
  const CFG = window.CB_CONFIG || {}
  const SRC = window.CB_SOURCE
  // (v1.33) 이 컴퓨터의 출처(localhost.js — collector/dashboard.py) — 읽는 곳은 이 컴퓨터의 장부, 보낼 수 있는 종류는 로컬 사건 길이 받는 것뿐.
  // kindWhy(종류) = 그 종류를 여기서 보낼 수 없는 까닭(보낼 수 있으면 ''). 시트 · 미리 보기 출처에는 없다(늘 '').
  const LOCAL = !!(SRC && SRC.local)
  const EMBED = LOCAL && !SRC.alone // 다른 화면에 끼운 때 — 방문 기록 · 보기 기억 · 알림은 바깥 화면의 것
  const kindWhy = (kind) => (SRC && SRC.kindWhy ? SRC.kindWhy(kind || '') || '' : '')
  const REFRESH_MS = Number(window.CB_REFRESH_MS || CFG.refreshMs) || 60000
  // 수집기는 1분마다 돌지만 바뀐 게 없으면 「정보」의 마지막 수집 시각을 10분마다만 고친다(약속 v1.1) — 그보다 넉넉히 넘으면 「작업 PC 가 조용함」
  const STALE_MIN = 15
  const CONTRACT_MAJOR = '1'
  const KST = 9 * 3600 * 1000
  // Mermaid(문서 안 그림): 고정 판 + SRI. 문서에 그림이 있을 때만 읽는다.
  const MERMAID = CFG.mermaid || {
    src: 'https://cdn.jsdelivr.net/npm/mermaid@11.12.2/dist/mermaid.min.js',
    integrity: 'sha384-1ggI9FC3CkghppRD/XCR4aD+jp4DxwXlJIW0wxhyTLNKuiZEW3c4BwcjKXl0iVAJ',
  }

  /* ── 약속: 단계(CONTRACT 「단계」 — 수집기가 계산한 이름 그대로). (v1.5) 열 개 — 흐름 순서(보드 열 · 목록 칩) ── */
  const STAGES = [
    { name: '접수', cls: 'st-recv', desc: 'proposal 이 아직 요청뿐 — 작업자가 의도 · Why 를 채우면 proposal 검토로', review: 'proposal' }, // (v1.5)
    { name: 'proposal 검토', cls: 'st-gate', desc: 'PO 의 proposal 승인 · 거절을 기다림 — 승인하면 구현(계획 검토면 spec 검토)으로', review: 'proposal' },
    { name: 'spec 검토', cls: 'st-gate', desc: '계획 검토 — 비즈니스 그룹(PO · UI/UX)의 spec 승인 · 거절을 기다림', review: 'spec' },
    { name: 'design 검토', cls: 'st-gate', desc: '계획 검토 — 아키텍트의 design 승인 · 거절을 기다림', review: 'design' },
    { name: '구현 중', cls: 'st-work', desc: '구현하는 중 — PR 이 초안이거나, PR 없는 change 가 아직 검수 요청 전' }, // (v1.5) v1.4 「작업 중」
    { name: '검수 대기', cls: 'st-review', desc: '열린 PR(초안 아님) 또는 PR 없는 change 의 검수 요청 — Accept 는 이 단계와 병합 실패에서' }, // (v1.3) record.md 「- 검수 요청 · <시각>」
    { name: '판단 보류', cls: 'st-hold', desc: 'PO 가 멈추거나 미뤄 둔 작업 — 구현 중이던 작업은 재생하면 이어서 하고, 검수 대기였던 작업은 바로 Accept · 반려 가능' }, // (v1.41) 화면에만 있는 열 — colOf
    { name: '병합 실패', cls: 'st-fail', desc: '열린 PR 이 충돌하거나 필수 CI 가 실패 — Accept 하면 풀린 뒤 이어서 병합' },
    { name: '스펙 반영 대기', cls: 'st-spec', desc: 'PR 병합됨 — archive(스펙 반영)를 기다림' },
    { name: '종료', cls: 'st-done', desc: 'archive 끝 — 30일 동안 보임', end: true },
    { name: '버림', cls: 'st-drop', desc: 'PR 이 병합 없이 닫혔거나 proposal 이 거절됨 — 30일 동안 보임', end: true },
  ]
  const STAGE_BY = {}
  const skey = (s) => String(s == null ? '' : s).replace(/\s+/g, '')
  STAGES.forEach((s, i) => { s.i = i; STAGE_BY[skey(s.name)] = s })
  const IMPL = '구현 중', REVIEW = '검수 대기', HOLD_COL = '판단 보류'
  const HOLD_FROM = [IMPL, REVIEW] // 보류하면 「판단 보류」 열로 옮겨 보이는 단계(Q-1229-06 — 구현 중 더함). 다른 단계의 보류는 제 열에
  const REVIEW_STAGE = { proposal: 'proposal 검토', spec: 'spec 검토', design: 'design 검토' }
  // (v1.5 호환) v1.4 수집기가 쓴 이름: 「작업 중」 = 「구현 중」, 「계획 검토」 = 승인 칸으로 차례 문서의 검토 단계(legacyStage)
  const STAGE_ALIAS = { [skey('작업 중')]: IMPL }
  function stageOf(name) {
    const k = skey(name)
    return STAGE_BY[k] || STAGE_BY[skey(STAGE_ALIAS[k])] || { name: String(name || '단계 없음'), cls: 'st-drop', desc: '약속에 없는 단계 — 수집기가 적은 값 그대로', i: 50, unknown: true }
  }
  const isReviewStage = (name) => !!stageOf(name).review
  // 시트 「변경」의 칸(순서 고정 — 머리 이름으로 찾고, 머리가 없으면 이 순서)
  const COLS = ['key', '저장소', '이름', '제목', '단계', '만든 때', '바뀐 때', '작업 트리', '브랜치', '미커밋', '안 올린 커밋', 'PR', 'PR 상태', 'CI', '문서', '진행', '영상', '요청',
    '미커밋(작업 트리 전체)', 'archive 된 때', // (약속 v1.1)
    'PR head', '보류', '사건 진행', // (약속 v1.2 — PR 마지막 커밋 sha · 보류 사건의 시각 · 「accept: <처리 결과>」)
    'archive 폴더', '계획 검토', '승인', // (약속 v1.3 — 계획 검토 표시 「먼저」 · 문서마다 한 줄 「<문서> · <시각> · <그룹> · <이름>」)
    '거절', // (약속 v1.5 — 걸려 있는 거절 「<문서> · <시각> · <그룹> · <이름> · [고침 <시각> · ]까닭: <까닭>」)
    '반영', // (약속 v1.6 — Accept 하면 운영에 나가는 것: 항목마다 「<종류> · <대상> · <병합 전|병합 뒤> · <상태>[ · <메모>]」, 꼴이 틀리면 「꼴 틀림 · <까닭>」)
    '연구', // (약속 v1.8 — 추가 연구: 「<요청됨|진행 중|가능|조건부 가능|불가|중단> · <시각>[ · <이름>]」)
    '정리', // (약속 v1.8.1 — 작업 트리 정리: 「지움 · 보관본 14일」 · 「작업 트리 정리됨 · 보관본 14일」 · 「정리 남음(<까닭>)」(2026-12-19 전 수집기는 「지우지 못함(<까닭>)」))
    '영상 만들기', // (약속 v1.10 — 「있음 · N편」 · 「없음」 · 「<요청됨|만드는 중|못 만듦> · <시각>[ · <메모>]」)
    '유형', '요청자', '재작업', // (약속 v1.13 — 유형(시트 주인이 고를 수 있음) · 요청자 이름 · 재작업 횟수)
    '작업 진행', // (약속 v1.26 — 진행 훅이 모은 마지막 움직임 · 시험 · 사진 · 최근 일: 수집기 progress.progress_text)
    '기다림', // (약속 v1.30 — 앞 change 를 기다림 · 영향 알림: 수집기 waits.cell)
    '구현 전 확인', // (약속 v1.35 — 가정 · 모르는 것 · 찾은 것: 수집기 preflight.cell)
    '기존 설계', // (약속 v1.36 — 앞선 change 의 그때 설계와 이번 판단: 수집기 prior.cell)
    '영향 수준', // (약속 v1.38 — 자료 · API · 더하기 · 코드 · 화면 가운데 무엇이 바뀌나)
    '프롬프트', // (약속 v1.39 — 모델 호출 수와 바뀐 수: 수집기 prompts.cell)
    '결과물', // (2026-12-30 — 검수 결과물: 첫 줄은 사람이 읽는 글, 둘째 줄은 JSON. 수집기 results.cell.)
    '소식'] // (저널 — 사진 · 결과물 · 단계가 바뀐 때: 수집기 journal.cell. 맨 끝)
  // 「받은 사건」(약속 v1.2 — 대시보드는 A~E 만 덧붙이고, 수집기가 뒤 두 칸을 채운다)
  const EVENT_COLS = ['시각', '누가', 'key', '종류', '글', '처리 시각', '처리 결과']
  const KIND_KO = { accept: 'Accept', feedback: '피드백', hold: '보류', unhold: '보류 풀기', drop: '버림', propose: '새 요청', approve: '승인', reject: '거절',
    answer: '답', 'qa-ack': '확인함', 'qa-followup': '다시 묻기', 'qa-reclass': 'change 로 바꾸기', research: '추가 연구', // (v1.8)
    marketing: '마케팅 · 홍보', 'marketing-skip': '홍보 안 함', // (v1.9)
    video: '영상 만들기', // (v1.10)
    'qa-ask': '질문하기', // (v1.25)
    unwait: '기다림 풀기', // (v1.30)
    'request-drop': '요청 버리기', // (v1.40)
    'impact-report': '영향 보고서', // (v1.38)
    'opinion-send': '의견을 피드백으로', 'opinion-lane': '의견 갈래 바꾸기', // (v1.47)
    value: '가치 점수' } // (v1.32)
  // 처리 결과 글(약속 v1.2 표): 「진행 중 — …」은 accept 가 걸음마다 고쳐 쓰는 중, 실패 · 거절 · 멈춤 꼴은 빨강, 나머지는 끝남.
  // (v1.5) 「거절 — spec(비즈니스) · …」(문서를 거절함 — 받아들여진 거절 사건)은 주황 'rej', 「거절: …」(사건을 받지 않음)은 그대로 빨강
  function resultClass(r) {
    r = str(r)
    if (!r) return 'pending'
    if (/^진행\s*중/.test(r)) return 'progress'
    if (/^거절\s+—/.test(r)) return 'rej'
    if (/^(실패|거절|먼저 병합 필요|작업 트리에 미커밋|이미 진행 중|모르는|병합 실패)/.test(r)) return 'bad' // (v1.6 「병합 실패 — 홈페이지 충돌(…)」)
    return 'ok'
  }
  const EV_SHOW_MS = 24 * 3600 * 1000 // 카드에는 처리 중이거나 하루 안에 처리된 마지막 사건만
  const SOURCE_KO = { worktree: '작업 트리', pr: 'PR 브랜치', main: 'main' }
  const DOC_ORDER = { proposal: 0, design: 1, research: 1.5, spec: 2, tasks: 3, record: 4 }
  const DOC_KO = { proposal: '제안 · 요청', design: '설계', research: '연구 보고서(research/)', spec: '스펙 델타', tasks: '할 일', record: '기록' }

  const S = {
    changes: [], info: {}, title: '', preview: !!(SRC && SRC.preview), sig: '',
    view: 'board', layout: 'cols', repo: '', q: '', lvStage: '', lvSort: 'changed', lvOpen: {}, kbAll: {}, only: null, // only = (v1.33) 고른 단계만(null 이면 모두)
    open: null, opener: null, loading: false, lastRead: 0, readOk: false, docCache: {}, docTab: {}, specTab: {}, pop: {},
    // 2단계(검수 · 피드백): 시트 「받은 사건」 · 방금 보낸 것(시트에 보일 때까지) · 쓸 수 있는지(null = 모름) · 보내는 중 · 알림 · 피드백 초안
    events: [], localEv: [], evSig: '', write: null, me: null, sending: {}, actMsg: {}, fb: {},
    roles: null, // (v1.3) 「역할」 탭: { 이메일(소문자): { name, roles: ['po' …] } } — null 이면 못 읽음(탭 없음)
    // (v1.8) 「승인 요청」 · 「질문」 탭 — 둘 다 없으면(옛 수집기) queuesOn 거짓: 칸 · 종을 보이지 않는다
    asks: [], qa: [], queuesOn: false, qSig: null, qRead: 0, qLoading: false, space: 'changes', qMsg: {}, qaOpen: {}, justRead: {}, sendingDec: {},
    // (v1.13) 「통계」 · 「검수자 평가」 탭(null = 탭 없음 · 옛 수집기) · 거르기(기간 · 요청자 · 유형)
    stats: null, reviewers: null, period: 'all', requester: '', type: '', level: '', // (v1.38) level = 영향 수준 거르기
    throughput: null, tpSel: null, // (v1.21) 「처리 현황」 탭(null = 탭 없음) · 누른 칸 { unit, from, kind, type }
  }
  const $ = (id) => document.getElementById(id)

  /* ── 작은 도구 ── */
  function el(tag, attrs, kids) {
    const n = document.createElement(tag)
    if (attrs) {
      for (const k of Object.keys(attrs)) {
        const v = attrs[k]
        if (v == null || v === false) continue
        if (k === 'text') n.textContent = v
        else if (k === 'class') n.className = v
        else if (k.startsWith('on') && typeof v === 'function') n.addEventListener(k.slice(2), v)
        else if (k === 'hidden') n.hidden = !!v
        else n.setAttribute(k, v === true ? '' : String(v))
      }
    }
    add(n, kids)
    return n
  }
  function add(n, kids) {
    if (kids == null) return n
    if (!Array.isArray(kids)) kids = [kids]
    for (const k of kids) {
      if (k == null || k === false) continue
      if (Array.isArray(k)) add(n, k)
      else n.appendChild(typeof k === 'object' ? k : document.createTextNode(String(k)))
    }
    return n
  }
  function clear(n) { while (n.firstChild) n.removeChild(n.firstChild); return n }
  function svgIcon(d, cls) {
    const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg')
    s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('fill', 'none'); s.setAttribute('stroke', 'currentColor'); s.setAttribute('stroke-width', '2')
    s.setAttribute('stroke-linecap', 'round'); s.setAttribute('stroke-linejoin', 'round'); s.setAttribute('aria-hidden', 'true')
    if (cls) s.setAttribute('class', cls)
    const p = document.createElementNS('http://www.w3.org/2000/svg', 'path'); p.setAttribute('d', d); s.appendChild(p)
    return s
  }
  const str = (v) => (v == null ? '' : String(v).trim())
  function esc(s) { return String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]) }
  function int(v) { const n = parseInt(String(v == null ? '' : v).replace(/[^\d-]/g, ''), 10); return isFinite(n) ? n : null }

  /* ── 시각(한국 시각으로 보인다) ── */
  // ISO(+09:00 · Z) · 「2026-12-05 21:00(:00)」(한국 시각) · 「2026. 12. 5 오후 9:00:00」(시트 표시 형식) · 시트 날짜 일련번호
  function parseTime(v) {
    if (v == null || v === '') return NaN
    if (typeof v === 'number') return v > 1e11 ? v : (v - 25569) * 86400000 - KST
    const s = String(v).trim()
    if (!s) return NaN
    if (/^\d+(\.\d+)?$/.test(s)) return parseTime(Number(s))
    if (/[zZ]$|[+-]\d\d:?\d\d$/.test(s)) { const t = Date.parse(s.replace(' ', 'T')); if (isFinite(t)) return t }
    let m = /^(\d{4})-(\d{1,2})-(\d{1,2})(?:[T ](\d{1,2}):(\d{2})(?::(\d{2}))?)?/.exec(s)
    if (m) return Date.UTC(+m[1], +m[2] - 1, +m[3], +(m[4] || 0), +(m[5] || 0), +(m[6] || 0)) - KST
    m = /^(\d{4})\.\s*(\d{1,2})\.\s*(\d{1,2})\.?(?:\s*(오전|오후)?\s*(\d{1,2}):(\d{2})(?::(\d{2}))?)?/.exec(s)
    if (m) {
      let h = +(m[5] || 0)
      if (m[4] === '오후' && h < 12) h += 12
      if (m[4] === '오전' && h === 12) h = 0
      return Date.UTC(+m[1], +m[2] - 1, +m[3], h, +(m[6] || 0), +(m[7] || 0)) - KST
    }
    const t = Date.parse(s)
    return isFinite(t) ? t : NaN
  }
  const p2 = (n) => (n < 10 ? '0' : '') + n
  function kst(ms) { return new Date(ms + KST) }
  function fmtFull(ms) {
    if (!isFinite(ms)) return '—'
    const k = kst(ms), now = kst(Date.now())
    return (k.getUTCFullYear() !== now.getUTCFullYear() ? k.getUTCFullYear() + '-' : '') + p2(k.getUTCMonth() + 1) + '-' + p2(k.getUTCDate()) + ' ' + p2(k.getUTCHours()) + ':' + p2(k.getUTCMinutes())
  }
  function dayOf(ms) { return kst(ms).toISOString().slice(0, 10) }
  const isDateOnly = (v) => /^\d{4}-\d{2}-\d{2}$/.test(str(v))
  function fmtDay(ms) { if (!isFinite(ms)) return '—'; const k = kst(ms); return k.getUTCFullYear() + '-' + p2(k.getUTCMonth() + 1) + '-' + p2(k.getUTCDate()) }
  function relDay(ms) {
    if (!isFinite(ms)) return '—'
    if (dayOf(ms) === dayOf(Date.now())) return '오늘'
    if (dayOf(ms) === dayOf(Date.now() - 86400000)) return '어제'
    const k = kst(ms)
    return (k.getUTCMonth() + 1) + '/' + k.getUTCDate()
  }
  function rel(ms) {
    if (!isFinite(ms)) return '—'
    const d = Date.now() - ms
    if (d < 60000) return '방금'
    if (d < 3600000) return Math.floor(d / 60000) + '분 전'
    if (d < 86400000 && dayOf(ms) === dayOf(Date.now())) return Math.floor(d / 3600000) + '시간 전'
    if (dayOf(ms) === dayOf(Date.now() - 86400000)) { const k = kst(ms); return '어제 ' + p2(k.getUTCHours()) + ':' + p2(k.getUTCMinutes()) }
    const k = kst(ms)
    return (k.getUTCMonth() + 1) + '/' + k.getUTCDate()
  }

  /* ── 데이터 → 모델 ── */
  function parsePr(cell, stateCell, ciCell, repo) {
    cell = str(cell); stateCell = str(stateCell); ciCell = str(ciCell)
    let number = null, url = ''
    const u = /https:\/\/github\.com\/[^\s"'<>]+?\/pull\/(\d+)/.exec(cell)
    if (u) { url = u[0]; number = +u[1] } else { const n = /(?:^|#|\s)(\d{1,7})\b/.exec(cell); if (n) number = +n[1] }
    if (!url && number && /^[\w.-]+\/[\w.-]+$/.test(repo)) url = 'https://github.com/' + repo + '/pull/' + number
    if (!number && !stateCell) return null
    return normPr({ number, url, state: stateCell, ci: ciCell, text: stateCell })
  }
  function normPr(p) {
    if (!p) return null
    const t = String(p.state || '') + ' ' + String(p.text || '')
    const state = /MERGED|병합됨|병합/.test(t) ? 'MERGED' : /CLOSED|닫힘/.test(t) ? 'CLOSED' : /OPEN|열림|초안|DRAFT/i.test(t) ? 'OPEN' : ''
    const draft = p.draft === true || /DRAFT|초안/i.test(t)
    const conflict = p.mergeable === 'CONFLICTING' || /CONFLICT|충돌/i.test(t)
    // (2026-12-18) CI 칸 「SUCCESS · main 에서도 깨진 검사 2개 건너뜀」 — 상태는 앞 낱말로만, 뒤는 알림 글(ciNote).
    // 수집기가 기준 가지에서도 실패하는 검사(원래 깨진 검사)를 빼고 본 상태다. 스냅숏(미리 보기)은 ciSkipped · ciBase 로 같은 글.
    const ciRaw = str(p.ci)
    const cut = ciRaw.indexOf(' · ')
    const c = (cut < 0 ? ciRaw : ciRaw.slice(0, cut)).toUpperCase()
    const ci = /SUCCESS|PASS|통과|성공/.test(c) ? 'SUCCESS' : /FAIL|ERROR|실패/.test(c) ? 'FAILURE' : /PENDING|RUNNING|QUEUED|EXPECTED|진행|도는/.test(c) ? 'PENDING' : ''
    const skipped = Array.isArray(p.ciSkipped) ? p.ciSkipped.map(str).filter(Boolean) : []
    const ciNote = !ci ? '' : cut >= 0 ? ciRaw.slice(cut + 3).trim() : skipped.length ? (str(p.ciBase) || 'main') + ' 에서도 깨진 검사 ' + skipped.length + '개 건너뜀' : ''
    const url = /^https:\/\//.test(String(p.url || '')) ? String(p.url) : ''
    const h = str(p.head || p.headSha || p.headRefOid)
    return { number: p.number == null ? null : +p.number, url, state, draft, conflict, ci, ciNote, mergedAt: parseTime(p.mergedAt), head: /^[0-9a-f]{7,40}$/i.test(h) ? h.toLowerCase() : '' }
  }
  function parseTasks(v) {
    if (Array.isArray(v)) return v.length === 2 && isFinite(v[0]) && isFinite(v[1]) && +v[1] > 0 ? [+v[0], +v[1]] : null
    const m = /(\d+)\s*\/\s*(\d+)/.exec(str(v))
    return m && +m[2] > 0 ? [+m[1], +m[2]] : null
  }
  const YT = /(?:youtu\.be\/|youtube\.com\/(?:watch\?(?:[^\s#]*&)?v=|shorts\/|embed\/|live\/))([A-Za-z0-9_-]{11})/
  // 유튜브 주소 · 썸네일 그림 — 자세히 보기 썸네일 · 칸반 카드 썸네일 · 기록 링크가 같이 쓴다(그림은 일부 공개 영상도 보이는 mqdefault)
  const ytWatch = (id) => 'https://www.youtube.com/watch?v=' + id
  const ytThumb = (id) => 'https://i.ytimg.com/vi/' + id + '/mqdefault.jpg'
  function parseVideos(v) {
    if (Array.isArray(v)) return v.map((x) => ({ id: str(x && x.id), label: str(x && x.label) })).filter((x) => /^[A-Za-z0-9_-]{11}$/.test(x.id))
    const out = []
    for (const line of str(v).split(/\n+/)) {
      let id = '', rest = line
      const m = YT.exec(line)
      if (m) { id = m[1]; rest = line.replace(/https?:\/\/\S+/, '') } else {
        const b = /(?:^|[\s(])([A-Za-z0-9_-]{11})(?=$|[\s)·|,])/.exec(line)
        if (b) { id = b[1]; rest = line.replace(b[1], '') }
      }
      if (!id || out.some((x) => x.id === id)) continue
      out.push({ id, label: rest.replace(/^[\s·|:,()\-–—]+|[\s·|:,()\-–—]+$/g, '') })
    }
    return out
  }
  /* (2026-12-30 review-results-visible) 검수 결과물 — 수집기 results.py 가 record.md 「## 영상」 · 「## 결과물」에서 읽은 것. 스냅숏 results · 시트 「결과물」 칸(첫 줄 글 + JSON).
     칸이 없는 옛 수집기면 유튜브 영상만으로 만들고 known 을 거짓으로 둔다(「결과물 없음」이라 말하지 않는다). key 가 다르면 옛 수집기로 되돌린 시트에 남은 남의 줄이라 버린다. */
  const RES_KO = { video: '영상', image: '사진', doc: '문서', folder: '폴더', file: '파일' }
  const RES_APPS = { document: 1, presentation: 1, spreadsheets: 1 }
  const resUrl = (x) => (x.src === 'yt' ? ytWatch(x.id) : x.src === 'drive' ? pgView(x.id) : x.src === 'folder' ? 'https://drive.google.com/drive/folders/' + x.id : RES_APPS[x.src] ? 'https://docs.google.com/' + x.src + '/d/' + x.id + '/edit' : '')
  function parseResults(v, key, videos) {
    let r = null
    if (v && typeof v === 'object') r = v
    else if (str(v)) { try { r = JSON.parse(String(v).slice(String(v).indexOf('\n') + 1)) } catch (e) { r = null } if (r && r.key !== key) r = null }
    if (!r || !Array.isArray(r.items)) return { known: false, now: videos.map((x) => ({ kind: 'video', src: 'yt', id: x.id, name: x.label || '영상' })), old: [], fixed: [], none: '' }
    const items = r.items.map((x) => ({ kind: RES_KO[x && x.kind] ? x.kind : 'file', src: str(x && x.src), id: str(x && x.id), name: str(x && x.name) || RES_KO[x && x.kind] || '파일', old: !!(x && x.old) }))
      .filter((x) => (x.src === 'report' ? /^[^/\s]+\.md$/.test(x.id) : /^[A-Za-z0-9_-]{10,}$/.test(x.id) && resUrl(x)))
    return { known: true, now: items.filter((x) => !x.old), old: items.filter((x) => x.old), fixed: (Array.isArray(r.fixed) ? r.fixed : []).map(str).filter(Boolean), none: str(r.none) }
  }
  function normChange(c) {
    const key = str(c.key)
    const repo = str(c.repo)
    const tasks = parseTasks(c.tasks)
    return {
      key, repo,
      repoShort: str(c.repoShort) || key.split('/')[0] || repo,
      name: str(c.name) || key.split('/').slice(1).join('/') || key,
      title: str(c.title),
      stage: legacyStage(c.stage, c.approvals),
      createdAt: parseTime(c.createdAt), updatedAt: parseTime(c.updatedAt), createdDay: isDateOnly(c.createdAt),
      request: String(c.request == null ? '' : c.request).replace(/\r\n?/g, '\n').trim(),
      worktree: str(c.worktree), branch: str(c.branch), dirty: int(c.dirty), dirtyAll: int(c.dirtyAll), ahead: int(c.ahead),
      sources: Array.isArray(c.sources) ? c.sources.map(str).filter(Boolean) : [],
      pr: c.pr, tasks, videos: parseVideos(c.videos), results: parseResults(c.results, key, parseVideos(c.videos)),
      docsText: str(c.docsText), docsFlags: c.docsFlags || null,
      archivedAt: parseTime(c.archivedAt),
      held: c.held == null ? null : !!c.held, heldAt: parseTime(c.heldAt),
      returned: parseTime(c.returned && c.returned.at), // 검수 대기에서 피드백을 받아 구현 중으로 돌아간 때 | NaN
      action: c.action && str(c.action.result) ? { kind: str(c.action.kind) || 'accept', result: str(c.action.result), step: str(c.action.step), at: parseTime(c.action.at) } : null,
      planReview: !!c.planReview, approvals: parseApprovals(c.approvals), // (v1.3)
      rejections: parseRejections(c.rejections), // (v1.5)
      deploy: parseDeploy(c.deploy), // (v1.6) { items: [{ kind, target, phase, state, note }], error } | null
      research: parseResearch(c.research), // (v1.8) { state: 요청됨 · 진행 중 · 가능 · 조건부 가능 · 불가 · 중단, at, name } | null
      cleanup: parseCleanup(c.cleanup), // (v1.8.1) { state: removed · kept · pruned, text, backup, gone } | null
      videoReq: parseVideoReq(c.videoReq), // (v1.10) { state: 요청됨 · 만드는 중 · 못 만듦, at, note } | null
      type: normType(c.type), requester: str(c.requester), rework: int(c.rework), // (v1.13)
      prompts: PROMPTS.parse(c.prompts), // (v1.39) 모델 호출 수 · 새로 · 바꿈 | null
      waits: parseWaits(c.waits), // (v1.30) [{ id, mode: wait · notify, on, until, at, stuck, why }]
      check: RULES.parseCheck(c.check), // (v1.35) 구현 전 확인 · 가정 | null
      level: IMPACT.parse(c.impactLevel), // (v1.38) 영향 수준 | null(칸 없음 · 빈칸)
      prior: RULES.parsePrior(c.prior), // (v1.36) 앞선 change 의 그때 설계 · 이번 판단 | null
      news: JOURNAL ? JOURNAL.parse(c.news, key) : null, // 저널 { hidden, items } | null(칸 없음)
      progress: parseProgress(c.progress), // (v1.26) { lastAt, stale, staleMin, test, media, thumb, recent, uploadError } | null
    }
  }
  /* (v1.26 agent-progress-hook) 작업 진행 — 스냅숏 progress(사전) · 시트 「작업 진행」 칸(줄마다 정해진 앞말 — 수집기 progress.progress_text).
     훅이 도구 호출마다 남긴 것(도구 · 경로 · 끝 코드)만 — 뜻은 읽지 않는다. 「N분 전」은 여기서 지금 시각으로 센다(칸 값은 1분마다 바뀌지 않게 시각만 담음). */
  const PG_DRIVE = /^https:\/\/drive\.google\.com\/[^\s]+$/
  // 시험 상태 → ok(통과) · wait(배경 실행 · 중단 · 끝 코드 모름 — 결과를 모름, 회색) · bad(실패)
  const pgTestKind = (t) => (t.ok ? 'ok' : /^(배경|중단|끝 코드 모름)/.test(t.state) ? 'wait' : 'bad')
  const PG_PILL = { ok: 'good', wait: 'pg-unk', bad: 'bad' }   // 결과를 모르는 시험은 회색(파랑 .wait 는 「기다림」 뜻이라 쓰지 않음)
  const pgFileId = (id) => (/^[A-Za-z0-9_-]{10,}$/.test(str(id)) ? str(id) : '')
  // 한 번 드라이브에서 못 받아 미리보기로 바꾼 그림은 다시 그릴 때도 그것으로(드라이브에 또 묻지 않음)
  const picSrc = (id, w) => (w <= 800 && PICS && PICS.kept(id)) || 'https://drive.google.com/thumbnail?id=' + encodeURIComponent(id) + '&sz=w' + w
  const pgThumb = (id) => picSrc(id, 640)
  const pgView = (id) => 'https://drive.google.com/file/d/' + encodeURIComponent(id) + '/view'
  /* (2026-12-29 image-carousel) 그림 — 링크에 표시(data-pic …)만 하면 pics.js 가 화면 안에서 크게 연다. 그 파일이 없으면 예전처럼 새 탭.
     그림인지는 형식(mime)이나 파일 이름의 끝으로만 안다. 모르면 지금처럼 드라이브에서 연다 */
  const PIC_EXT = /\.(png|jpe?g|gif|webp|avif|bmp|svg|heic|heif|tiff?)$/i
  const picId = (url) => (/^https:\/\/drive\.google\.com\/(?:file\/d\/|(?:open|uc|thumbnail)\?(?:[^#\s]*&)?id=)([A-Za-z0-9_-]{10,})/.exec(str(url)) || [])[1] || ''
  const isPic = (name, mime) => (mime ? /^image\//.test(mime) : PIC_EXT.test(str(name)))
  function picAttrs(url, name, mime) {
    const id = isPic(name, mime) ? picId(url) : ''
    return id ? { 'data-pic': id, 'data-pic-name': name, 'aria-haspopup': 'dialog' } : {}
  }
  // 그림 줄 — list = [{ id, name }], group = 함께 넘겨 볼 묶음 이름
  function picRow(list, group, cls) {
    return el('div', { class: 'pic-row' + (cls ? ' ' + cls : ''), 'data-pics': group, 'data-warm': '1' }, list.map((p) => el('a', { class: 'pic-c', href: pgView(p.id), target: '_blank', rel: 'noopener noreferrer', title: p.name + ' — 크게 보기', 'data-pic': p.id, 'data-pic-name': p.name, 'aria-haspopup': 'dialog' }, [
      el('img', { src: picSrc(p.id, 800), alt: '', loading: 'lazy', decoding: 'async', referrerpolicy: 'no-referrer', draggable: 'false', onerror: (e) => e.currentTarget.parentNode.classList.add('pic-broken') }), el('span', { text: p.name.replace(/\.\w+$/, '') })])))
  }
  // 첨부 목록 가르기 → [그림(줄로), 나머지(링크로)]
  const splitPics = (att) => { const p = att.filter((a) => isPic(a.name, a.mime) && picId(a.url)); return [p.map((a) => ({ id: picId(a.url), name: a.name })), att.filter((a) => !p.includes(a))] }
  // (v1.28 progress-plan-reports) 계획 — 갈래는 수집기가 쓴 정해진 이름(보고 명령의 인자 · 부른 도구)으로만 안다
  const PLAN_KO = { plan: '계획', change: '방향 바꿈', blocked: '막힘', question: '물을 것', list: '할 일 목록', doc: '계획 문서' }
  const PLAN_KEY = Object.fromEntries(Object.entries(PLAN_KO).map(([k, v]) => [v, k]))
  const ASK_ID = /^A-\d{4}-\d{2,3}$/
  function planOf(q) {
    if (!q) return null
    const one = (h) => (h && str(h.text) && PLAN_KO[h.kind] ? { at: parseTime(h.at), kind: h.kind, text: str(h.text), why: str(h.why), ask: ASK_ID.test(str(h.ask)) ? str(h.ask) : '' } : null)
    const l = q.left
    return { state: str(q.state), since: parseTime(q.since), now: one(q.now), last: one(q.last),
      left: l && int(l.total) ? { from: str(l.from), done: int(l.done) || 0, total: int(l.total), next: str(l.next) } : null,
      history: (q.history || []).map(one).filter(Boolean), dropped: int(q.dropped) || 0 }
  }
  function parseProgress(v) {
    if (v && typeof v === 'object') {
      const t = v.test, m = v.media || {}, th = v.thumb
      const lastAt = parseTime(v.lastAt), n = v.now, cm = v.commit, tk = v.tasks
      // (v1.27) events 0 = 훅 기록이 없는 구현 중 change(아는 것만 담음) — 옛 스냅숏에는 없다
      if (!isFinite(lastAt) && v.events !== 0) return null
      return { lastAt,
        now: n && str(n.text) ? { at: parseTime(n.at), agent: str(n.agent), text: str(n.text) } : null,
        commit: cm && isFinite(parseTime(cm.at)) ? { at: parseTime(cm.at), subject: str(cm.subject) } : null,
        tasks: tk && int(tk.total) ? { done: int(tk.done) || 0, total: int(tk.total) } : null,
        plan: planOf(v.plan), stale: !!v.stale, staleMin: int(v.staleMin) || 30,
        test: t && str(t.cmd) ? { cmd: str(t.cmd), state: str(t.state), ok: str(t.state) === '통과', at: parseTime(t.at) } : null,
        media: { count: int(m.count) || 0, uploaded: int(m.uploaded) || 0, folder: PG_DRIVE.test(str(m.folder)) ? str(m.folder) : '' },
        thumb: th && pgFileId(th.id) ? { id: pgFileId(th.id), name: str(th.name) } : null,
        recent: (v.recent || []).map((r) => ({ when: isFinite(parseTime(r.at)) ? fmtFull(parseTime(r.at)) : '', at: parseTime(r.at), agent: str(r.agent), text: str(r.text) })).filter((r) => r.text),
        uploadError: v.uploadError ? str(v.uploadError.why) || '올리지 못함' : '' }
    }
    const lines = str(v).split(/\n/)
    let lastAt = NaN, stale = false, staleMin = 30, test = null, uploadError = ''
    const media = { count: 0, uploaded: 0, folder: '' }
    let thumb = null, none = false, now = null, commit = null, tasks = null
    const recent = []
    let plan = null, said = null // said = 바로 앞에 읽은 계획 줄(다음 「까닭」 줄이 붙을 곳)
    const pl = () => (plan = plan || { state: '', since: NaN, now: null, last: null, left: null, history: [], dropped: 0 })
    for (const raw of lines) {
      const line = raw.trim()
      let m
      if (said && (m = /^물음 번호 (A-\d{4}-\d{2,3})$/.exec(line))) { said.ask = m[1]; continue } // (v1.31) 이 물음의 승인 요청
      if (!line.startsWith('까닭 ')) said = null // 까닭은 바로 앞 줄의 것만 — 모르는 갈래 줄의 까닭이 그 앞 줄에 붙지 않게
      if ((m = /^마지막 움직임 (\d{4}-\d{2}-\d{2} \d{2}:\d{2})(?: · 멈춘 듯\((\d+)분)?/.exec(line))) {
        lastAt = parseTime(m[1]); stale = !!m[2]; if (m[2]) staleMin = +m[2]
      } else if ((m = /^계획 보고 (없음|전) · 첫 움직임 (\d{4}-\d{2}-\d{2} \d{2}:\d{2})$/.exec(line))) { // (v1.28)
        pl().state = m[1] === '없음' ? 'missing' : 'early'; plan.since = parseTime(m[2])
      } else if ((m = /^(계획|방향 바꿈) (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) · (.+)$/.exec(line))) {
        said = pl().now = { at: parseTime(m[2]), kind: PLAN_KEY[m[1]], text: m[3], why: '' }
      } else if ((m = /^그 뒤 (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) · ([^·]+) · (.+)$/.exec(line)) && PLAN_KEY[m[2]]) {
        said = pl().last = { at: parseTime(m[1]), kind: PLAN_KEY[m[2]], text: m[3], why: '' }
      } else if ((m = /^\* (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) · ([^·]+) · (.+)$/.exec(line)) && PLAN_KEY[m[2]]) {
        pl().history.push(said = { at: parseTime(m[1]), kind: PLAN_KEY[m[2]], text: m[3], why: '' })
      } else if (said && (m = /^까닭 (.+)$/.exec(line))) {
        said.why = m[1] // (v1.31) 뒤에 「물음 번호」 줄이 이어질 수 있다
      } else if ((m = /^남은 할 일 (할 일 목록|tasks\.md) (\d+)\/(\d+) · (.+)$/.exec(line))) {
        pl().left = { from: m[1], done: +m[2], total: +m[3], next: m[4] }
      } else if ((m = /^계획이 바뀌어 온 차례(?: · 앞의 (\d+)개 줄임)?$/.exec(line))) {
        pl().dropped = +(m[1] || 0)
      } else if (line === '진행 기록 없음') { // (v1.27) 구현 중인데 훅 기록이 없음
        none = true
      } else if ((m = /^지금 하는 일 (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) · (?:\[([^\]]+)\] )?(.+)$/.exec(line))) {
        now = { at: parseTime(m[1]), agent: str(m[2]), text: m[3] }
      } else if ((m = /^마지막 커밋 (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) · (.*)$/.exec(line))) {
        commit = { at: parseTime(m[1]), subject: m[2] }
      } else if ((m = /^체크 (\d+)\/(\d+)$/.exec(line))) {
        tasks = { done: +m[1], total: +m[2] }
      } else if ((m = /^시험 (.+)$/.exec(line))) {
        const p = m[1].split(' · ')
        const when = p.length >= 3 && /^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$/.test(p[p.length - 1]) ? p.pop() : ''
        const state = p.length >= 2 ? p.pop() : ''
        test = { cmd: p.join(' · '), state, ok: state === '통과', at: when ? parseTime(when) : NaN }
      } else if ((m = /^사진 · 영상 (\d+)(?: · 드라이브에 올림 (\d+))?/.exec(line))) {
        media.count = +m[1]; media.uploaded = +(m[2] || 0)
      } else if ((m = /^드라이브 (\S+)$/.exec(line))) {
        if (PG_DRIVE.test(m[1])) media.folder = m[1]
      } else if ((m = /^썸네일 (\S+)(?: · (.*))?$/.exec(line))) {
        if (pgFileId(m[1])) thumb = { id: m[1], name: str(m[2]) }
      } else if ((m = /^올리기 실패 (.*)$/.exec(line))) {
        uploadError = m[1].split(' · ').slice(1).join(' · ') || '올리지 못함'
      } else if ((m = /^- ((?:\d{2}-\d{2} )?\d{2}:\d{2}) (?:\[([^\]]+)\] )?(.+)$/.exec(line))) {
        recent.push({ when: m[1], at: NaN, agent: str(m[2]), text: m[3] })
      }
    }
    return isFinite(lastAt) || none ? { lastAt, now, commit, tasks, plan, stale, staleMin, test, media, thumb, recent, uploadError } : null
  }
  // (v1.10) 영상 만들기 — 스냅숏 videoReq { state, at, note } · 시트 「영상 만들기」 칸(있음 · N편 / 없음 / <상태> · <시각>[ · <메모>])
  const VR_STATES = ['요청됨', '만드는 중', '못 만듦']
  function parseVideoReq(v) {
    if (v && typeof v === 'object') return VR_STATES.includes(str(v.state)) ? { state: str(v.state), at: str(v.at), note: str(v.note) } : null
    const p = str(v).split(' · ').map((x) => x.trim())
    return VR_STATES.includes(p[0]) ? { state: p[0], at: p[1] || '', note: p.slice(2).join(' · ') } : null
  }
  // (v1.8.1) 작업 트리 정리 — 스냅숏 cleanup { state, text, backup } · 시트 「정리」 칸 = text 그대로(수집기 discard 가 쓴 글)
  function parseCleanup(v) {
    const o = v && typeof v === 'object' ? v : { text: v }
    const text = str(o.text)
    if (!text) return null
    const state = ['removed', 'kept', 'pruned'].includes(str(o.state)) ? str(o.state)
      : (text.startsWith('정리 남음') || text.startsWith('지우지 못함')) ? 'kept' : text.startsWith('작업 트리 정리됨') ? 'pruned' : 'removed'
    return { state, text, backup: str(o.backup), gone: text.includes('보관본 지남') }
  }
  // (v1.8) 추가 연구 — 스냅숏 research { state, at, name, report } · 시트 「연구」 칸 「<상태> · <시각>[ · <이름>]」(수집기가 record.md 「## 연구」 마지막 줄에서)
  const RS_STATES = ['요청됨', '진행 중', '가능', '조건부 가능', '불가', '중단']
  function parseResearch(v) {
    if (v && typeof v === 'object') return RS_STATES.includes(str(v.state)) ? { state: str(v.state), at: str(v.at), name: str(v.name) } : null
    const p = str(v).split(' · ').map((x) => x.trim())
    return RS_STATES.includes(p[0]) ? { state: p[0], at: p[1] || '', name: p.slice(2).join(' · ') } : null
  }
  // (v1.6) 「반영」 칸 · 스냅숏 deploy → { items, error } | null(운영에 나갈 것 없음)
  const DEPLOY_KIND = { '운영 SQL': 'sql', '홈페이지': 'homepage', '대시보드': 'dashboard', 'k8s PR': 'k8s', '배포 확인': 'check' }
  const DEPLOY_KIND_KO = { sql: '운영 SQL', homepage: '홈페이지', dashboard: '대시보드', k8s: 'k8s PR', check: '배포 확인' }
  const DEPLOY_STATE = { '할 일': 'todo', '하는 중': 'run', '끝': 'done', '건너뜀': 'skip', '실패': 'fail' }
  const DEPLOY_STATE_KO = { todo: '할 일', run: '하는 중', done: '끝', skip: '건너뜀', fail: '실패' }
  function parseDeploy(v) {
    if (v && typeof v === 'object') {
      const items = (v.items || []).map((x) => ({ kind: str(x.kind), target: str(x.target) + (x.verify ? '(확인 ' + str(x.verify) + ')' : ''), phase: x.phase === 'pre' ? 'pre' : 'post',
        state: DEPLOY_STATE_KO[x.state] ? x.state : 'todo', note: str(x.note) }))
      return items.length || v.error ? { items, error: str(v.error) } : null
    }
    const t = str(v)
    if (!t) return null
    const m = /^꼴 틀림 · ([\s\S]*)$/.exec(t)
    if (m) return { items: [], error: m[1].trim() || '꼴이 틀림' }
    const items = []
    for (const line of t.split(/\n+/)) {
      const p = line.split(' · ')
      if (p.length < 4) continue
      items.push({ kind: DEPLOY_KIND[p[0].trim()] || p[0].trim(), target: p[1].trim(), phase: p[2].trim() === '병합 전' ? 'pre' : 'post',
        state: DEPLOY_STATE[p[3].trim()] || 'todo', note: p.slice(4).join(' · ').trim() })
    }
    return items.length ? { items, error: '' } : null
  }
  // (v1.5 호환) v1.4 「계획 검토」 → 승인 칸으로 차례 문서의 검토 단계(셋 다 승인됐으면 구현 중), 그 밖은 stageOf(별칭 포함)
  function legacyStage(name, approvals) {
    if (skey(name) !== skey('계획 검토')) return stageOf(name).name
    const a = parseApprovals(approvals)
    const d = APPR_DOCS.find((x) => !a[x])
    return d ? REVIEW_STAGE[d] : IMPL
  }
  // 「사건 진행」 칸: 「accept: 진행 중 — CI 기다림」 · 「feedback: 피드백 받아 고치는 중 · <시각>」(그동안은 accept 글 대신)
  function parseAction(v) {
    const m = /^\s*([a-z]+)\s*:\s*([\s\S]+)$/.exec(str(v))
    return m ? { kind: m[1], result: m[2].trim() } : str(v) ? { kind: 'accept', result: str(v) } : null
  }
  function fromSnapshot(snap, raw) { // raw.events · raw.roles · raw.repos = 로컬 출처만 — 이 컴퓨터에서 보낸 사건 줄 · 보는 사람의 역할
    snap = snap || {}
    const changes = (snap.changes || []).map((c) => {
      const w = c.where || {}
      const d = c.docs || null
      return normChange({ key: c.key, repo: c.repo, repoShort: c.repoShort, name: c.name, title: c.title, stage: c.stage, createdAt: c.createdAt,
        updatedAt: c.updatedAt, request: c.request, worktree: w.worktree, branch: w.branch, dirty: w.dirty, dirtyAll: w.dirtyAll, ahead: w.ahead,
        pr: c.pr ? normPr(c.pr) : null, tasks: d && d.tasks, videos: c.videos, results: c.results, docsFlags: d, archivedAt: c.archivedAt, sources: c.sources,
        held: 'hold' in c ? !!c.hold : null, heldAt: c.hold && c.hold.at, returned: c.returned, action: c.returned ? null : c.action || null, planReview: c.planReview, approvals: c.approvals,
        rejections: c.rejections, prompts: c.prompts, deploy: c.deploy, research: c.research, cleanup: c.cleanup, videoReq: c.videoReq,
        type: c.type, requester: c.requester, rework: c.rework, progress: c.progress, waits: c.waits, check: c.preflight, prior: c.prior, impactLevel: c.impactLevel, news: c.news })
    }).filter((c) => c.key)
    return { changes, events: parseEvents((raw && raw.events) || []), roles: (raw && raw.roles) || null, info: { collectedAt: parseTime(snap.generatedAt), host: str(snap.host), version: str(snap.collectorVersion || ''), count: changes.length, repos: (raw && raw.repos) || [] }, title: '',
      // (v1.8) 스냅숏의 asks · qa = 시트 줄과 같은 칸(머리 이름 → 값)
      asks: Array.isArray(snap.asks) ? snap.asks.map(normAsk).filter(Boolean) : null, qa: Array.isArray(snap.qa) ? snap.qa.map(normQa).filter(Boolean) : null,
      // (v1.13) 스냅숏의 stats · reviewers(수집기 people 이 만든 그대로)
      stats: Array.isArray(snap.stats) ? snap.stats.map(normStat).filter(Boolean) : null, reviewers: Array.isArray(snap.reviewers) ? snap.reviewers.map(normReviewer).filter(Boolean) : null,
      scout: Array.isArray(snap.scout) ? snap.scout.map(normScout).filter(Boolean) : null, // (v1.14) 조사
      values: Array.isArray(snap.values) ? snap.values.map(VALUES.norm).filter(Boolean) : null, // (v1.32) 비즈니스 가치
      effort: Array.isArray(snap.effort) ? snap.effort.map(EFFORT.norm).filter(Boolean) : null, effortFit: Array.isArray(snap.effortFit) ? snap.effortFit.map(EFFORT.normFit).filter(Boolean) : null, // (v1.43) 예상 시간
      constitutions: Array.isArray(snap.constitutions) ? snap.constitutions.map(RULES.norm).filter(Boolean) : null, // (v1.35) 컨스티튜션
      atlas: Array.isArray(snap.atlas) ? snap.atlas.map(ATLAS.norm).filter(Boolean) : null, // (v1.29) 아키텍처 현황
      requests: Array.isArray(snap.requests) ? snap.requests.map(normReq).filter(Boolean) : null, // (v1.20) 요청 장부
      talk: Array.isArray(snap.talk) ? snap.talk : null, // (v1.47) 저널의 반응 · 의견
      throughput: tpFromSnap(snap.throughput) } // (v1.21) 처리 현황
  }
  function fromSheet(raw) {
    const rows = raw.change || []
    const norm = (s) => String(s == null ? '' : s).replace(/\s+/g, '').toLowerCase()
    const head = rows[0] || []
    const hasHead = norm(head[0]) === 'key'
    const idx = {}
    COLS.forEach((c, i) => { const j = head.map(norm).indexOf(norm(c)); idx[c] = hasHead ? j : i })
    const changes = []
    rows.slice(hasHead ? 1 : 0).forEach((row) => {
      const g = (n) => { const j = idx[n]; return j >= 0 && row[j] != null ? String(row[j]) : '' }
      if (!str(g('key'))) return
      const repo = str(g('저장소'))
      const pr = parsePr(g('PR'), g('PR 상태'), g('CI'), repo), act = parseAction(g('사건 진행')), back = act && act.kind === 'feedback'
      if (pr) { const h = str(g('PR head')); if (/^[0-9a-f]{7,40}$/i.test(h)) pr.head = h.toLowerCase() }
      changes.push(normChange({ key: g('key'), repo, name: g('이름'), title: g('제목'), stage: g('단계'), createdAt: g('만든 때'), updatedAt: g('바뀐 때'),
        worktree: g('작업 트리'), branch: g('브랜치'), dirty: g('미커밋'), ahead: g('안 올린 커밋'), pr,
        docsText: g('문서'), tasks: g('진행'), videos: g('영상'), results: g('결과물'), request: g('요청'), dirtyAll: g('미커밋(작업 트리 전체)'), archivedAt: g('archive 된 때'),
        held: idx['보류'] >= 0 ? !!str(g('보류')) : null, heldAt: g('보류'), action: back ? null : act, returned: back ? { at: act.result.split(' · ').pop() } : null,
        planReview: !!str(g('계획 검토')), approvals: g('승인'), rejections: g('거절'), deploy: g('반영'), research: g('연구'), cleanup: g('정리'), videoReq: g('영상 만들기'), prompts: g('프롬프트'),
        type: g('유형'), requester: g('요청자'), rework: g('재작업'), progress: g('작업 진행'), waits: g('기다림'), check: g('구현 전 확인'), prior: g('기존 설계'), impactLevel: g('영향 수준'), news: idx['소식'] >= 0 ? g('소식') : null }))
    })
    return { changes, events: parseEvents(raw.events || []), info: parseInfo(raw.info || []), roles: parseRoles(raw.roles), domainRoles: parseDomainRoles(raw.roles), title: str(raw.title),
      asks: parseQueue(raw.asks, ASK_COLS, normAsk), qa: parseQueue(raw.qa, QA_COLS, normQa),
      stats: raw.stats ? statsFromSheet(raw.stats) : null, reviewers: raw.reviewers ? reviewersFromSheet(raw.reviewers) : null, // (v1.13)
      scout: parseQueue(raw.scout, SCOUT_COLS, normScout), // (v1.14) 조사
      values: parseQueue(raw.values, VALUES.COLS, VALUES.norm), // (v1.32) 비즈니스 가치
      effort: parseQueue(raw.effort, EFFORT.COLS, EFFORT.norm), effortFit: parseQueue(raw.effortFit, EFFORT.FIT_COLS, EFFORT.normFit), // (v1.43) 예상 시간
      constitutions: parseQueue(raw.constitutions, RULES.COLS, RULES.norm), // (v1.35) 컨스티튜션
      atlas: parseQueue(raw.atlas, ATLAS.COLS, ATLAS.norm), // (v1.29) 아키텍처 현황
      requests: parseQueue(raw.requests, REQ_COLS, normReq), // (v1.20) 요청 장부
      talk: raw.talk && TALK ? tabRows(raw.talk, TALK.COLS) : null, // (v1.47) 저널의 반응 · 의견
      throughput: raw.throughput ? tpFromSheet(raw.throughput) : null } // (v1.21) 처리 현황
  }
  // 「받은 사건」: 머리 이름으로 칸을 찾는다(없으면 약속 순서). 처리 결과는 수집기가 쓴 글 그대로 — 「실패: …」로 시작하면 실패
  function parseEvents(rows) {
    const norm = (s) => String(s == null ? '' : s).replace(/\s+/g, '')
    const head = rows[0] || []
    const hasHead = norm(head[0]) === norm(EVENT_COLS[0])
    const idx = {}
    EVENT_COLS.forEach((c, i) => { const j = head.map(norm).indexOf(norm(c)); idx[c] = hasHead ? j : i })
    const out = []
    rows.slice(hasHead ? 1 : 0).forEach((row, i) => {
      const g = (n) => { const j = idx[n]; return j >= 0 && row[j] != null ? String(row[j]) : '' }
      const key = str(g('key')), kind = str(g('종류')).toLowerCase()
      if (!key || !kind) return
      out.push({ n: i, row: i + (hasHead ? 2 : 1), at: parseTime(g('시각')), atText: str(g('시각')), who: str(g('누가')), key, kind, text: String(g('글')).replace(/\r\n?/g, '\n').trim(),
        doneAt: parseTime(g('처리 시각')), result: str(g('처리 결과')) })
    })
    return out
  }
  // 「정보」: 머리 한 줄 + 값 한 줄, 또는 한 줄에 [이름, 값]
  function parseInfo(rows) {
    const kv = {}
    const r0 = rows[0] || []
    if (r0.length > 2 && rows[1]) r0.forEach((h, i) => { kv[str(h)] = rows[1][i] })
    else rows.forEach((r) => { if (r && str(r[0])) kv[str(r[0])] = r[1] })
    const find = (re) => { const k = Object.keys(kv).find((x) => re.test(x.replace(/\s+/g, ''))); return k ? kv[k] : '' }
    return { collectedAt: parseTime(find(/^마지막수집시각$|generatedAt/i)), wroteAt: parseTime(find(/^마지막반영시각$/)), host: str(find(/^수집한맥$|^host$/i)),
      version: str(find(/^수집기판$|^version$/i)), count: int(find(/^change수$/i)), stages: str(find(/^단계별수$/)), contract: str(find(/^약속판$/)),
      // (v1.3) 「등록 저장소」: `약칭=owner/repo · 약칭 · …`(약속한 꼴) — 「새 요청」의 저장소 고르기
      repos: str(find(/^등록저장소$/)).split(/\s+·\s+/).map(str).filter(Boolean).map((x) => { const i = x.indexOf('='); return i > 0 ? { short: x.slice(0, i), repo: x.slice(i + 1) } : { short: x, repo: '' } }) }
  }
  // 문서: 순서 proposal · design · spec:* · tasks · record
  function normDocs(list) {
    return (list || []).map((d) => {
      const id = str(d.doc), base = id.split(':')[0]
      return { id, base, cap: id.includes(':') ? id.slice(id.indexOf(':') + 1) : '', body: String(d.body == null ? '' : d.body) }
    }).filter((d) => d.id).sort((a, b) => (DOC_ORDER[a.base] ?? 9) - (DOC_ORDER[b.base] ?? 9) || a.id.localeCompare(b.id))
  }

  /* ── 거르기 ── */
  function matches(c, words) {
    if (!words.length) return true
    const hay = [c.key, c.title, c.repo, c.branch, c.worktree, colOf(c), c.request, c.pr && c.pr.number ? '#' + c.pr.number : ''].join('\n').toLowerCase()
    return words.every((w) => hay.includes(w))
  }
  function visible() {
    const words = S.q.toLowerCase().split(/\s+/).filter(Boolean)
    const st = statsOn() // (v1.13) 요청자 · 유형 거르기는 보드 · 목록에도
    return S.changes.filter((c) => (!S.repo || c.repoShort === S.repo) && (!S.only || S.only.includes(colOf(c))) && matches(c, words) && IMPACT.ok(c) &&
      (!st || ((!S.requester || c.requester === S.requester) && typeOk(c.type))))
  }
  const KB_LIMIT = 12
  const byChanged = (a, b) => (b.updatedAt || 0) - (a.updatedAt || 0) || a.key.localeCompare(b.key)

  /* ── 그리기 ── */
  function render() {
    if (S.view === 'stats' && S.readOk && !statsOn()) { S.view = 'board'; applyView() } // (v1.13) 옛 수집기 시트 — 통계 보기 없음
    fillStatsFilters()
    IMPACT.fill() // (v1.38) 통계 탭과 상관없이
    const list = visible(), reqs = visibleReqs().concat(visibleTasks())
    S.rqSig = reqSig(); S.tkSig = taskSig(); S.holdSig = holdSig()
    $('clearFilter').hidden = !(S.only || S.repo || S.q || S.requester || S.type || S.level || S.period !== 'all')
    renderKpis(list)
    if (S.view === 'list') renderList(list.concat(reqs)); else if (S.view === 'stats') renderStats(); else renderBoard(list.concat(reqs))
    renderFoot()
    updateNewBtn()
    refreshFlow()
    if (JOURNAL) JOURNAL.refresh()
  }
  function renderKpis(list) {
    const box = clear($('kpis'))
    if (!S.readOk) return
    const open = list.filter((c) => !stageOf(c.stage).end)
    const n = (st) => list.filter((c) => colOf(c) === st).length
    const nHeld = (st) => list.filter((c) => colOf(c) === HOLD_COL && c.stage === st).length // 판단 보류 — 어느 단계에서 왔는지
    const dirty = list.filter((c) => c.dirty > 0), ahead = list.filter((c) => c.ahead > 0)
    const today = list.filter((c) => isFinite(c.updatedAt) && dayOf(c.updatedAt) === dayOf(Date.now()))
    const last = list.reduce((m, c) => Math.max(m, c.updatedAt || 0), 0)
    const tile = (o) => el(o.go ? 'button' : 'div', { class: 'kpi' + (o.hero ? ' kpi-hero' : '') + (o.alert ? ' alert' : '') + (o.cls ? ' ' + o.cls : ''),
      type: o.go ? 'button' : null, 'data-kpi': o.id, title: o.go ? '목록에서 이것만 보기' : null, onclick: o.go || null }, [
      el('span', { class: 'kpi-label' }, [o.dot ? el('i', { style: 'background:var(--st)' }) : null, o.label]),
      el('span', { class: 'kpi-value num' }, [String(o.value), el('span', { class: 'kpi-unit', text: '건' })]),
      o.sub ? el('span', { class: 'kpi-sub', text: o.sub }) : null,
    ])
    const toList = (st) => () => { S.lvStage = st; setView('list') }
    // (v1.5) 승인 기다림 = 접수 · proposal · spec · design 검토(문서 차례를 기다리는 change)
    const gate = list.filter(awaits)
    const nWait = (st) => gate.filter((c) => c.stage === st).length, nSurvey = list.filter(surveying).length
    const gateSub = STAGES.filter((s) => s.review && nWait(s.name)).map((s) => s.name.replace(' 검토', '') + ' ' + nWait(s.name)).concat(nSurvey ? ['조사 중 ' + nSurvey] : []).join(' · ')
    add(box, [
      tile({ id: 'open', hero: true, label: '열린 change', value: open.length, sub: '구현 중 ' + n(IMPL) + (nHeld(IMPL) ? ' · 멈춤 ' + nHeld(IMPL) : '') + ' · 종료 ' + n('종료') + ' · 버림 ' + n('버림') + '(끝난 것은 30일 동안 보임)' }),
      tile({ id: 'gate', cls: 'st-gate', dot: true, label: '승인 기다림', value: gate.length, sub: gateSub || '접수 · proposal · spec · design 검토', go: toList('@gate') }),
      tile({ id: 'review', cls: 'st-review', dot: true, label: '검수 대기', value: n('검수 대기'), sub: nHeld(REVIEW) ? 'Accept 기다림 · 판단 보류 ' + nHeld(REVIEW) + ' 따로' : 'Accept 기다림 — 열린 PR · 검수 요청한 change', go: toList('검수 대기') }),
      tile({ id: 'fail', cls: 'st-fail', dot: true, label: '병합 실패', value: n('병합 실패'), alert: n('병합 실패') > 0, sub: failSummary(list).text, go: toList('병합 실패') }),
      tile({ id: 'dirty', label: '미커밋 있음', value: dirty.length, sub: '안 올린 커밋 있는 곳 ' + ahead.length, go: toList('@dirty') }),
      tile({ id: 'today', label: '오늘 바뀐 것', value: today.length, sub: last ? '마지막 ' + rel(last) : '' }),
    ])
  }
  /* ── 「병합 실패」의 까닭 — 단계 이름(약속 · 수집기 · 시험이 쓰는 이름)은 그대로 두고 까닭을 함께 보인다.
     「병합 실패」만 보면 병합을 해 보다 실패한 것처럼 읽히지만, 대개는 main 이 앞서 나가 PR 이 충돌한 것이다(2026-12-06 「병합 실패 9」 = 충돌 9).
     까닭은 normPr 가 만든 pr.conflict(mergeable=CONFLICTING · 시트 PR 상태의 「· 충돌」)와 pr.ci 에서 고른다. ── */
  const FAIL_WHY = {
    conflict: { label: '충돌 — main 합치기 필요', desc: 'main 이 앞서 나가 PR 과 충돌해요 — PR 브랜치에 main 을 합치면 풀려요' },
    ci: { label: 'CI 실패', desc: '필수 CI 가 실패했어요 — 고쳐서 다시 돌려야 해요' },
  }
  const FAIL_BOTH_DESC = 'main 과 충돌하고 필수 CI 도 실패했어요 — main 을 합치고 CI 를 고쳐야 해요'
  // → [] | ['conflict'] | ['ci'] | ['conflict', 'ci'] (「병합 실패」가 아니거나 까닭을 모르면 [])
  function failReasons(c) {
    if (!c || stageOf(c.stage).name !== '병합 실패' || !c.pr) return []
    return [c.pr.conflict && 'conflict', c.pr.ci === 'FAILURE' && 'ci'].filter(Boolean)
  }
  const failLabel = (why) => why.map((w) => FAIL_WHY[w].label).join(' · ')
  // 단계 설명: 「병합 실패」는 그 change 의 까닭으로, 까닭을 모르거나 다른 단계면 약속의 설명 그대로
  // (v1.36) 먼저 검토하는 change 가 기존 설계 조사를 기다림 — 수집기는 이때 spec · design 검토 대신 「접수」에 둔다(core.decide_stage)
  const priorHeld = (c) => !!(c.planReview && c.prior && c.prior.hold)
  const surveying = (c) => priorHeld(c) && c.stage === '접수' && !!c.approvals.proposal // 승인할 것이 없이 조사만 기다림
  const surveyFailed = (c) => c.prior.state === '조사하지 못함' // 저절로 풀리지 않는다 — 다시 돌리거나 까닭을 적어야 한다
  const awaits = (c) => isReviewStage(c.stage) && !surveying(c) // 「승인 기다림」 — 요약 수 · 목록이 함께 쓴다
  function stageDesc(c) {
    if (surveying(c)) return surveyFailed(c) ? '앞선 설계를 조사하지 못함 — 작업자가 다시 조사하거나 까닭을 적으면 spec 검토로 올라와요' : '스펙 · 설계를 쓰기 전에 앞선 설계를 조사하는 중 — 끝나면 spec 검토로 올라와요'
    if (colOf(c) === HOLD_COL) return stoppedImpl(c) ? '구현 중에 멈춘 작업 — 재생하면 구현 중으로 돌아가 이어서 해요' : 'PO가 판단을 미뤄 둔 검수 대기 — 바로 Accept 하거나 반려할 수 있고, 보류를 풀면 검수 대기로 돌아가요'
    if (reworking(c)) return FB_DESC
    const why = failReasons(c)
    return why.length === 2 ? FAIL_BOTH_DESC : why.length ? FAIL_WHY[why[0]].desc : stageOf(c.stage).desc
  }
  // 요약 칸: 「충돌 N · CI 실패 M」(0 은 뺌 · 까닭 모름도 셈). 병합 실패가 없으면 단계 뜻 그대로
  function failSummary(list) {
    const fails = list.filter((c) => stageOf(c.stage).name === '병합 실패')
    const n = { conflict: 0, ci: 0, unknown: 0 }
    fails.forEach((c) => { const w = failReasons(c); if (!w.length) n.unknown++; w.forEach((x) => n[x]++) })
    const text = fails.length ? [n.conflict && '충돌 ' + n.conflict, n.ci && 'CI 실패 ' + n.ci, n.unknown && '까닭 모름 ' + n.unknown].filter(Boolean).join(' · ') : '충돌 · 필수 CI 실패'
    return { total: fails.length, conflict: n.conflict, ci: n.ci, unknown: n.unknown, text }
  }
  function stageChip(c) {
    const st = stageOf(colOf(c))
    const why = failReasons(c)
    return el('span', { class: 'chip-stage ' + st.cls + (why.length ? ' has-why' : ''), title: stageDesc(c), 'data-fail': why.join(' ') || null }, [
      el('i'), st.name, why.length ? [el('span', { class: 'chip-sep', 'aria-hidden': 'true', text: '·' }), el('span', { class: 'chip-why', text: failLabel(why) })] : null])
  }
  // 보드 카드: 열 머리가 이미 「병합 실패」이므로 까닭만 한 줄
  function failLine(c) {
    const why = failReasons(c)
    return why.length ? el('span', { class: 'kc-why', 'data-fail': why.join(' '), title: stageDesc(c), text: failLabel(why) }) : null
  }
  // 검수 대기에서 피드백을 받아 구현 중으로 돌아간 카드 — 수집기가 단계를 돌리고(returns.py) 다시 검수를 요청하면 풀린다
  const FB_DESC = '피드백을 받아 구현 중으로 돌아왔어요 — 작업자가 고친 뒤 다시 검수를 요청하면 검수 대기로 돌아와요'
  const reworking = (c) => c.stage === IMPL && isFinite(c.returned)
  function backLine(c, cls) {
    if (!reworking(c)) return null
    return el('span', { class: cls + ' fb-back', 'data-returned': c.returned, title: FB_DESC + ' · 피드백 ' + fmtFull(c.returned) }, [
      el('b', { text: stoppedImpl(c) ? '피드백 받은 뒤 멈춤' : '피드백 받아 고치는 중' }), el('span', { class: 'pl-when', 'data-t': c.returned, 'data-pre': ' ', text: ' ' + rel(c.returned) })])
  }
  function prPill(pr, long) {
    if (!pr || !pr.number) return null
    const cls = pr.conflict ? 'pill bad' : pr.state === 'MERGED' ? 'pill good' : pr.draft ? 'pill draft' : pr.state === 'CLOSED' ? 'pill' : 'pill wait'
    const ci = pr.ci ? el('i', { class: 'ci ' + (pr.ci === 'SUCCESS' ? 'ok' : pr.ci === 'FAILURE' ? 'bad' : 'wait'), title: ciText(pr) }) : null
    return el('span', { class: cls, 'data-pr': pr.number, title: prLabel(pr) + (pr.ci ? ' · ' + ciText(pr) : '') }, ['#' + pr.number, long ? ' ' + prLabel(pr) : '', ci])
  }
  function prLabel(pr) {
    const s = pr.state === 'MERGED' ? '병합됨' : pr.state === 'CLOSED' ? '닫힘(병합 안 함)' : pr.draft ? '초안' : pr.state === 'OPEN' ? '열림' : '상태 모름'
    return s + (pr.conflict ? ' · 충돌' : '')
  }
  function ciLabel(ci) { return ci === 'SUCCESS' ? 'CI 통과' : ci === 'FAILURE' ? 'CI 실패' : ci === 'PENDING' ? 'CI 도는 중' : 'CI 없음' }
  // (2026-12-18) 원래 깨진 검사를 건너뛴 CI 면 「CI 통과 · main 에서도 깨진 검사 2개 건너뜀」
  function ciText(pr) { return ciLabel(pr && pr.ci) + (pr && pr.ciNote ? ' · ' + pr.ciNote : '') }
  function meter(t) {
    const pct = Math.round((t[0] / t[1]) * 100)
    return el('span', { class: 'meter' + (t[0] >= t[1] ? ' full' : ''), title: '할 일(tasks.md) ' + t[0] + '/' + t[1] + ' · ' + pct + '%' },
      [el('span', { class: 'bar' }, [el('i', { style: 'width:' + pct + '%' })]), el('b', { class: 'num', text: t[0] + '/' + t[1] })])
  }
  function vidPill(c) {
    const n = resVideos(c).length
    if (n) return el('span', { class: 'pill', title: '영상 ' + n + '편', 'data-videos': n }, ['▶ ', String(n)])
    // (v1.10) 영상이 없고 만들기를 요청했으면 그 상태
    const r = c.videoReq
    return r ? el('span', { class: 'pill vr', 'data-video-req': r.state, title: '영상 만들기 — ' + r.state + (r.at ? ' · ' + r.at : '') + (r.note ? ' · ' + r.note : ''), text: '▶ ' + r.state }) : null
  }
  function dirtyPill(c) { return c.dirty > 0 ? el('span', { class: 'pill dirty', title: '작업 트리에 커밋하지 않은 파일 ' + c.dirty + '개', 'data-dirty': c.dirty, text: '미커밋 ' + c.dirty }) : null }

  /* ── 받은 사건(2단계) — 시트의 줄 + 방금 보내 아직 시트에서 못 읽은 줄 ── */
  function eventsOf(key) {
    const list = S.events.filter((e) => e.key === key)
    S.localEv.forEach((e) => { if (e.key === key) list.push(e) })
    return list.sort((a, b) => (a.at || 0) - (b.at || 0) || (a.n || 0) - (b.n || 0))
  }
  function evStatus(e) { return !e.result && !isFinite(e.doneAt) ? 'pending' : resultClass(e.result || '처리됨') }
  const busyStatus = (st) => st === 'pending' || st === 'progress'
  const pillCls = (st) => (busyStatus(st) ? 'wait' : st === 'bad' ? 'bad' : st === 'rej' ? 'rej' : 'good')
  /* (2026-12-28) 처리 중 테두리 — 사람이 누른 것이 가는 중 · 접수를 기다리는 중 · 수집기가 진행하는 중인 카드의 테두리에 점선이 흐른다.
     따로 들고 있는 상태는 없다: 보내는 중(S.sending)과 받은 사건 · 「사건 진행」 칸에서 그때마다 끌어낸다(다른 사람이 누른 것 · 새로 고침 뒤에도 같다).
     멈추는 때: 결과가 옴 · 전송 실패 · 사람이 풀어야 하는 기다림(아래 고정 글 — 약속 「accept(v1.11 병합 실패)」) ·
     수집이 STALE_MIN 넘게 끊김(머리의 「N분 전 수집」이 빨개지는 때와 같음) · 접수가 그만큼 안 됨. 진행의 상한(CI 60분 등)은 수집기가 정해 「실패」로 끝낸다. */
  const FLOW_TEXT = { send: '보내는 중', wait: '접수를 기다리는 중', run: '처리하는 중' }
  const FLOW_BLOCKED = ['진행 중 — 검수 끝 · 충돌 — ', '진행 중 — 검수 끝 · CI 실패 — ']
  const runs = (result) => resultClass(result) === 'progress' && !FLOW_BLOCKED.some((x) => str(result).startsWith(x))
  function flowMap() {
    const m = {}, accepted = {}, now = Date.now(), limit = STALE_MIN * 60000
    if (now - S.info.collectedAt <= limit) {
      S.events.concat(S.localEv).forEach((e) => {
        const st = evStatus(e)
        if (st === 'pending') { if (now - e.at <= limit) m[e.key] = 'wait' } else if (e.kind === 'accept') accepted[e.key] = e.result // (시트 차례 = 온 차례 — 마지막 것)
      })
      S.changes.forEach((c) => { const x = c.action && c.action.kind === 'accept' ? c.action.result : accepted[c.key]; if (!m[c.key] && x && runs(x)) m[c.key] = 'run' })
    }
    reqItems().forEach((c) => { if (c.rq.state === 'wait' && now - S.info.collectedAt <= limit && now - c.rq.e.at <= limit) m[c.key] = 'wait' }) // (v1.40) 아직 접수되지 않은 새 요청
    Object.keys(S.sending).forEach((k) => { m[k] = 'send' })
    S.asks.forEach((a) => { if (m[a.id] && a.change && !m[a.change]) m[a.change] = m[a.id] }) // 걸린 승인 요청 · 질문에 답한 것은 그 change 카드에도
    S.qa.forEach((q) => { if (m[q.id] && q.change && !m[q.change]) m[q.change] = m[q.id] })
    return m
  }
  const FLOW_MS = 900 // index.html .flow 의 한 바퀴와 같다
  function flowLine() {
    const NS = 'http://www.w3.org/2000/svg', s = document.createElementNS(NS, 'svg')
    s.setAttribute('class', 'flow'); s.setAttribute('role', 'img')
    ;['flow-bed', 'flow-dash'].forEach((cls) => { // 바탕(썸네일 위에서도 점선이 보이게) · 흐르는 점선
      const b = document.createElementNS(NS, 'rect')
      b.setAttribute('class', cls); b.setAttribute('width', '100%'); b.setAttribute('height', '100%'); b.setAttribute('rx', '11')
      s.appendChild(b)
    })
    s.lastChild.style.animationDelay = -(Date.now() % FLOW_MS) + 'ms' // 1분마다 다시 그려도 흐름이 처음으로 튀지 않게
    return s
  }
  function refreshFlow() {
    const m = flowMap()
    document.querySelectorAll('[data-flow-key]').forEach((n) => {
      const st = m[n.getAttribute('data-flow-key')] || ''
      let f = Array.from(n.children).find((x) => x.classList.contains('flow'))
      if (!st) { if (f) f.remove(); n.classList.remove('flowing'); return }
      if (!f) n.appendChild(f = flowLine())
      n.classList.add('flowing')
      f.setAttribute('data-flow', st); f.setAttribute('aria-label', FLOW_TEXT[st])
    })
  }
  // 보류: 「변경」의 보류 칸(v1.2), 없으면 받은 사건에서. 아직 처리되지 않은 hold · unhold 가 있으면 그쪽(누르자마자 바뀌어 보이게)
  function isHeld(c) {
    let h = c.held != null ? c.held : false
    const hu = eventsOf(c.key).filter((e) => e.kind === 'hold' || e.kind === 'unhold')
    if (c.held == null) hu.forEach((e) => { if (evStatus(e) === 'ok') h = e.kind === 'hold' })
    const last = hu[hu.length - 1]
    if (last && evStatus(last) === 'pending') h = last.kind === 'hold'
    return h
  }
  /* (v1.41) 판단 보류 — 검수 대기에서 「보류」, 구현 중에서 「멈춤」을 누른 것(HOLD_FROM). 단계는 그대로고(수집기 · 시트 · 통계도 그대로) 화면의 열만 다르다.
     다른 단계의 보류는 제 열에 「보류」 표시로 남는다. */
  function colOf(c) { return HOLD_FROM.includes(c.stage) && !c.rq && !c.tk && isHeld(c) ? HOLD_COL : c.stage }
  const stoppedImpl = (c) => c.stage === IMPL && colOf(c) === HOLD_COL // 구현 중에 멈춘 것 — Accept 없이 「재생」만
  const holdSig = () => S.changes.filter(isHeld).map((c) => c.key).join(' ')
  const heldAccept = () => contractAtLeast('1.41') // 옛 수집기는 보류 중 Accept 를 거절하고, 반려해도 보류를 풀지 않는다
  function pendingOf(c, kind) { return eventsOf(c.key).some((e) => busyStatus(evStatus(e)) && (!kind || e.kind === kind)) }
  function acceptBusy(c) { return pendingOf(c, 'accept') || !!(c.action && c.action.kind === 'accept' && resultClass(c.action.result) === 'progress') }
  // (v1.41) 검수 대기에서 보내는 피드백은 화면에서 「반려」라 부른다(사건은 같은 feedback)
  const kindName = (c, kind) => (kind === 'feedback' && c && c.stage === REVIEW ? '반려' : c && c.stage === IMPL && IMPL_KO[kind] || KIND_KO[kind] || kind)
  const IMPL_KO = { hold: '멈춤', unhold: '재생' } // 구현 중에서 부르는 이름(사건은 같은 hold · unhold)
  function evLabel(e) {
    return evStatus(e) === 'pending' ? '처리 중 · ' + kindName(findChange(e.key), e.kind) : e.result || (KIND_KO[e.kind] || e.kind) + ' 처리됨'
  }
  function evTitle(e) {
    return (KIND_KO[e.kind] || e.kind) + ' · ' + (e.who || '?') + ' · ' + fmtFull(e.at) + ' → ' + (evStatus(e) === 'pending' ? '처리 중(수집기가 다음 회차에 처리)' : (e.result || '처리됨') + (isFinite(e.doneAt) ? ' · ' + fmtFull(e.doneAt) : ''))
  }
  const cut = (t, n) => (t.length > n ? t.slice(0, n - 1) + '…' : t)
  // 카드: accept 진행(「사건 진행」 칸) · 다른 마지막 사건(처리 중이거나 하루 안) · 보류
  function evPills(c) {
    const out = [apprCard(c)]
    const list = eventsOf(c.key)
    const held = isHeld(c)
    const acc = list.filter((e) => e.kind === 'accept').pop()
    if (acc && evStatus(acc) === 'pending') out.push(el('span', { class: 'pill ev wait', 'data-ev': 'pending', 'data-ev-kind': 'accept', title: evTitle(acc), text: evLabel(acc) }))
    else if (c.action) {
      const st = resultClass(c.action.result)
      out.push(el('span', { class: 'pill ev ' + pillCls(st), 'data-ev': st, 'data-ev-kind': c.action.kind, title: (KIND_KO[c.action.kind] || c.action.kind) + ' — ' + c.action.result, text: cut(c.action.result, 26) }))
    }
    const other = list.filter((e) => e.kind !== 'accept' && !(e.kind === 'hold' && held && evStatus(e) !== 'bad')).pop()
    if (other) {
      const st = evStatus(other)
      const t = isFinite(other.doneAt) ? other.doneAt : other.at
      if (busyStatus(st) || (isFinite(t) && Date.now() - t < EV_SHOW_MS)) {
        out.push(el('span', { class: 'pill ev ' + pillCls(st), 'data-ev': st, 'data-ev-kind': other.kind, title: evTitle(other), text: cut(evLabel(other), 26) }))
      }
    }
    if (colOf(c) === HOLD_COL) out.push(el('span', { class: 'pill held', 'data-held-from': c.stage, title: stageDesc(c) + (isFinite(c.heldAt) ? ' · ' + fmtFull(c.heldAt) + '부터' : ''), text: c.stage === IMPL ? '구현 중에서 멈춤' : '검수 대기에서 보류' }))
    else if (held) out.push(el('span', { class: 'pill held', 'data-held': '1', title: '보류 중' + (isFinite(c.heldAt) ? '(' + fmtFull(c.heldAt) + '부터)' : '') + ' — 「보류 풀기」 전까지 Accept 를 받지 않아요', text: '보류' }))
    return out
  }
  function evSlot(c) { return el('span', { class: 'ev-slot', 'data-ev-key': c.key }, evPills(c)) }

  function emptyMsg(tag, filtered) {
    return el(tag, { class: 'state-msg', style: tag === 'div' ? 'grid-column:1/-1' : null }, filtered
      ? [el('b', { text: '찾는 change 가 없어요' }), '찾는 글이나 저장소를 바꿔 보세요.']
      : [el('b', { text: '열린 change 가 없어요' }), '수집기가 모은 change 가 아직 없거나, 끝난 지 30일이 지나 빠졌어요.'])
  }
  function renderBoard(list) {
    const host = clear($('board'))
    host.style.gridTemplateColumns = 'minmax(0, 1fr)'
    if (!S.readOk) { host.appendChild(el('div', { class: 'state-msg', style: 'grid-column:1/-1', text: '데이터를 아직 읽지 못했습니다.' })); return }
    if (!list.length) { host.appendChild(emptyMsg('div', S.changes.length + reqItems().length + taskItems().length > 0)); return }
    const cols = S.only ? STAGES.filter((x) => S.only.includes(x.name)) : STAGES.slice()
    list.forEach((c) => { const st = stageOf(c.stage); if (st.unknown && !cols.some((x) => x.name === st.name)) cols.push(st) })
    // (v1.5) 열 열 개 — 카드가 있는 열은 넓게, 빈 열은 좁게(너비는 CSS 변수 · 좁은 화면 규칙). 넘치면 보드를 옆으로 민다
    // (2026-12-10) 세로 보기는 같은 열을 한 줄씩 위에서 아래로(모양은 CSS body.layout-rows) — 열 너비는 쓰지 않는다
    host.style.gridTemplateColumns = S.layout === 'rows' ? '' : cols.map((st) => list.some((c) => colOf(c) === st.name) ? (st.end ? 'var(--kb-col-end)' : 'var(--kb-col)') : 'var(--kb-col-empty)').join(' ')
    host.setAttribute('data-layout', S.layout)
    for (const st of cols) {
      const items = list.filter((c) => colOf(c) === st.name).sort(byChanged)
      const ul = el('ul', { class: 'kb-cards' })
      if (!items.length) ul.appendChild(el('li', { class: 'kb-empty', text: '없음' }))
      // 한 열이 길면 앞 KB_LIMIT 장만 — 나머지는 「N개 더 보기」(찾기 · 저장소로 좁히면 다 보일 때가 많다)
      const shown = S.kbAll[st.name] || items.length <= KB_LIMIT + 2 ? items : items.slice(0, KB_LIMIT)
      shown.forEach((c) => {
        if (c.rq) { ul.appendChild(el('li', { class: 'kb-li', 'data-flow-key': c.key }, [rqCard(c, st)])); return } // (v1.40) change 가 되기 전의 새 요청
        if (c.tk) { ul.appendChild(el('li', { class: 'kb-li', 'data-flow-key': c.key }, [tkCard(c, st), tkActs(c), askSlot(c)])); return } // 단순 작업(Q-)
        // (v1.9) 종료 카드 아래 홍보 단추 · 결과물이 있으면 카드 위에 대표 하나
        const vt = kcThumb(c, st) || kcProgThumb(c, st) // (v1.26) 결과물이 없으면 진행 사진(가장 최근 올린 한 장)
        ul.appendChild(el('li', { class: 'kb-li' + (vt ? ' has-vt' : ''), 'data-flow-key': c.key }, [vt, kcCard(c, st), HOLD_FROM.includes(c.stage) ? rvRow(c) : null, askSlot(c), ansSlot(c), waitLines(c), c.stage === '종료' ? mkRow(c) : null]))
      })
      if (shown.length < items.length) {
        ul.appendChild(el('li', { class: 'kb-more-li' }, [el('button', { type: 'button', class: 'kb-more', 'data-more': st.name,
          onclick: () => { S.kbAll[st.name] = 1; render() } }, (items.length - shown.length) + '개 더 보기')]))
      }
      host.appendChild(el('section', { class: 'kb-col ' + st.cls + (items.length ? '' : ' is-empty'), 'data-stage': st.name, 'aria-label': st.name + ' ' + items.length + '건' }, [
        el('div', { class: 'kb-head' }, [el('i', { class: 'dot' }), el('h2', { text: st.name }), el('span', { class: 'kb-count num', text: String(items.length) })]),
        el('p', { class: 'kb-desc', text: st.desc }),
        ul,
      ]))
    }
  }
  /* 카드 바로 위의 대표 결과물(2026-12-25 kanban-card-video-thumbnail · 2026-12-30 review-results-visible) — 카드는 단추라 그 안에 링크를 넣지 않고 곁에(li 안) 둔다.
     c.results.now 는 수집기가 새것부터 담는다(이전 버전은 old). 대표 = 첫 데모 > 첫 영상 > 첫 사진 > 그 밖의 첫째. 드라이브 것은 회사 계정으로 로그인한 브라우저에서만 보인다. */
  const resVideos = (c) => c.results.now.filter((x) => x.kind === 'video')
  const resDrive = (list) => list.some((x) => x.src !== 'yt' && x.src !== 'report')
  const resCount = (list) => Object.keys(RES_KO).map((k) => [k, list.filter((x) => x.kind === k).length]).filter((x) => x[1]).map((x) => RES_KO[x[0]] + ' ' + x[1]).join(' · ')
  // 검수할 차례인데 볼 것이 없음 — 까닭이 적혔으면 까닭을, 아니면 적힌 것이 없다고 말한다
  const resMissing = (c) => c.results.known && !c.results.now.length && ['검수 대기', '병합 실패'].includes(c.stage)
  const RES_NOLOGIN = '회사 구글 계정으로 로그인하면 보여요'
  function cardResult(c) {
    const list = c.results.now
    return list.find((x) => x.kind === 'video' && x.name.includes('데모')) || list.find((x) => x.kind === 'video') || list.find((x) => x.kind === 'image') || list[0] || null
  }
  // 결과물 하나를 여는 요소 — 사진은 화면 안에서 크게, 보고서는 이 카드의 「문서」에서, 나머지는 새 탭
  function resOpener(c, x, attrs, kids) {
    if (x.src === 'report') return el('button', { type: 'button', ...attrs, onclick: (e) => openReport(c, x, e.currentTarget) }, kids)
    const pic = x.kind === 'image' && x.src === 'drive' ? { 'data-pic': x.id, 'data-pic-name': x.name, 'aria-haspopup': 'dialog' } : {}
    return el('a', { href: resUrl(x), target: '_blank', rel: 'noopener noreferrer', ...pic, ...attrs }, kids)
  }
  function openReport(c, x, from) {
    const id = 'research:' + x.id.replace(/\.md$/, ''), box = from.closest('.detail')
    if (!box) openDetail(c.key, from, id)
    toTab(box || document.querySelector('#drawer .detail'), id)
  }
  const resImg = (x, onbad) => el('img', { src: x.src === 'yt' ? ytThumb(x.id) : pgThumb(x.id), alt: '', loading: 'lazy', decoding: 'async', draggable: 'false', referrerpolicy: x.src === 'yt' ? null : 'no-referrer', onerror: onbad })
  function kcThumb(c, st) {
    const x = cardResult(c)
    if (!x) return null
    const n = c.results.now.length, drive = resDrive([x]), look = x.kind === 'video' || x.kind === 'image'
    const tip = x.name + (x.kind === 'video' && !x.name.includes('영상') ? ' 영상' : '') + ' — ' + (x.src === 'yt' ? '유튜브 새 탭에서 바로 보기' : x.src === 'report' ? '자세히 보기에서 보고서 읽기' : x.kind === 'image' ? '크게 보기' : '구글 드라이브 새 탭에서 열기') +
      (drive ? '(회사 구글 계정으로 로그인한 브라우저에서만 열려요)' : '') + (n > 1 ? ' · ' + (resVideos(c).length === n ? '영상' : '결과물') + ' 총 ' + n + (resVideos(c).length === n ? '편' : '개') + ' · 나머지는 카드를 눌러 자세히 보기에서 확인하세요' : '')
    const label = el('span', { class: 'kc-vt-label' }, [look ? null : el('b', { text: RES_KO[x.kind] + ' ' }), x.name + (drive ? ' · 회사 계정' : '')])
    const more = n > 1 ? el('span', { class: 'kc-vt-more', 'aria-hidden': 'true', text: '+' + (n - 1) }) : null
    const attrs = { class: 'kc-vt' + (look ? '' : ' kc-doc') + (st && st.end ? ' compact' : ''), 'data-kc-result': x.kind, 'data-kc-video': x.kind === 'video' ? x.id : null, 'data-kc-videos': x.kind === 'video' ? String(resVideos(c).length) : null, title: tip, 'aria-label': c.key + ' — ' + tip }
    // 그림을 못 받으면 깨진 그림 표 대신 어두운 바탕만 — 재생 표시 · 이름 · +N · 링크는 그대로. 드라이브면 로그인하라는 말을 보인다
    return resOpener(c, x, attrs, look ? [
      resImg(x, (e) => { e.currentTarget.classList.add('vt-broken'); if (drive) e.currentTarget.parentNode.classList.add('kc-pt', 'pt-broken') }),
      drive ? el('span', { class: 'kc-pt-fallback', 'aria-hidden': 'true', text: RES_NOLOGIN }) : null,
      x.kind === 'video' ? el('span', { class: 'vplay', 'aria-hidden': 'true' }) : null, label, more] : [label, more])
  }
  // 카드의 한 줄 — 재작업이면 고친 것, 볼 것이 없으면 까닭
  function resLine(c) {
    const r = c.results
    if (resMissing(c)) return el('span', { class: 'kc-now kc-res', 'data-kc-res': 'none', title: '결과물 없음' + (r.none ? ' — ' + r.none : '') }, [el('b', { text: '결과물 없음' }), ' ', r.none || '왜 없는지는 적혀 있지 않아요'])
    if (!r.fixed.length || !['검수 대기', '병합 실패'].includes(c.stage)) return null
    return el('span', { class: 'kc-now kc-res', 'data-kc-res': 'fixed', title: '이번에 고친 내용\n' + r.fixed.join('\n') }, [el('b', { text: '고친 내용' }), ' ', r.fixed.join(' / ')])
  }
  // 자세히 맨 앞의 「결과물」 — 고친 것 → 새것 → 이전 버전(접어 둠)
  function resGrid(c, list, group) {
    const look = list.filter((x) => x.kind === 'video' || x.kind === 'image'), rest = list.filter((x) => !look.includes(x))
    return [look.length ? el('div', { class: 'vthumbs', 'data-pics': group + ':' + c.key }, look.map((x) => resOpener(c, x, { class: 'vcard', 'data-res': x.kind, 'data-video': x.kind === 'video' ? x.id : null, title: x.name + ' — ' + (x.src === 'yt' ? '유튜브에서 열기' : x.kind === 'image' ? '크게 보기' : '드라이브에서 열기') }, [
      resImg(x, (e) => { if (x.src !== 'yt') e.currentTarget.parentNode.classList.add('res-broken') }),
      x.src === 'yt' ? null : el('span', { class: 'res-bad', text: RES_NOLOGIN }),
      x.kind === 'video' ? el('span', { class: 'vplay', 'aria-hidden': 'true' }) : null,
      el('span', { class: 'vcap', text: x.name + ' · ' + (x.src === 'yt' ? '유튜브' : x.kind === 'video' ? '드라이브' : '사진') })]))) : null,
    rest.length ? el('div', { class: 'res-docs' }, rest.map((x) => resOpener(c, x, { class: 'prov-link', 'data-res': x.kind, 'data-prov': x.kind === 'folder' ? 'folder' : 'file', title: x.src === 'report' ? '전체 보고서 보기' : resUrl(x) }, [
      el('span', { class: 'prov-kind', text: RES_KO[x.kind] }), el('span', { class: 'prov-label', text: x.name }), el('span', { class: 'prov-sub', text: x.src === 'report' ? '전체 보고서' : '구글 드라이브' })]))) : null]
  }
  function resBox(c) {
    const r = c.results, end = stageOf(c.stage).end, early = !end && !r.now.length && !resMissing(c)
    const box = el('div', { class: 'res-box', 'data-res-box': c.key })
    if (reworking(c)) box.appendChild(el('p', { class: 'res-note', 'data-res-back': '1', text: '피드백을 받아 고치는 중이에요. 아래에는 고치기 전 결과물이 보일 수 있어요.' }))
    if (early && !r.old.length && !r.fixed.length) add(box, resEarly(c))
    const pr = c.pr && c.pr.number, meta = [c.stage === REVIEW ? el('span', { 'data-res-asked': '1', hidden: true }) : null,
      pr ? (c.pr.url ? el('a', { class: 'lnk res-pr', href: c.pr.url, target: '_blank', rel: 'noopener noreferrer', 'data-res-pr': c.pr.number, text: 'PR #' + c.pr.number }) : el('span', { class: 'res-pr', 'data-res-pr': c.pr.number, text: 'PR #' + c.pr.number })) : null,
      pr ? el('span', { text: prLabel(c.pr) + (c.pr.ci ? ' · ' + ciText(c.pr) : '') }) : null].filter(Boolean)
    if (r.fixed.length) box.appendChild(el('div', { class: 'res-fixed' }, [el('b', { text: '이번에 고친 내용' }), el('ul', null, r.fixed.map((x) => el('li', { text: x })))]))
    // 조사는 보고서의 결론이 곧 결과다 — 영상 · 사진이 있으면 그 다음에
    const rep = r.now.find((x) => x.src === 'report'), look = r.now.some((x) => x.kind === 'video' || x.kind === 'image')
    const lead = rep || (c.type === '조사' && !early) ? el('div', { class: 'res-lead', 'data-lead': rep ? 'research:' + rep.id.replace(/\.md$/, '') : '', hidden: !rep }, rep ? el('p', { class: 'faint small', text: '보고서를 읽는 중…' }) : null) : null
    if (lead && (c.type === '조사' || !look)) box.appendChild(lead)
    const rest = r.now.filter((x) => x !== rep) // 결론을 편 보고서는 그 아래 단추로 연다
    if (rest.length) add(box, resGrid(c, rest, 'res'))
    else if (rep) { /* 보고서뿐 */ } else if (!early) box.appendChild(el('p', { class: 'res-none', 'data-res-none': r.none ? 'why' : 'empty' }, [el('b', { text: '결과물 없음' }), ' — ' + (r.none || '왜 없는지는 적혀 있지 않아요. record 탭에서 작업 기록을 확인해 보세요.')]))
    else if (r.old.length || r.fixed.length) add(box, resEarly(c))
    if (lead && !lead.parentNode) box.appendChild(lead)
    if (meta.length) box.appendChild(el('p', { class: 'res-meta' }, meta))
    if (r.old.length) {
      const old = el('details', { class: 'res-old', 'data-res-old': r.old.length }, el('summary', { text: '이전 버전 ' + r.old.length + '개 보기 — ' + resCount(r.old) }))
      old.addEventListener('toggle', () => { if (old.open && old.children.length === 1) add(old, resGrid(c, r.old, 'res-old')) }) // 펼칠 때 그림을 받는다
      box.appendChild(old)
    }
    return [r.now.length ? secTitle((midway(c) && !reworking(c) ? '지금까지 나온 결과' : '결과물') + ' · ' + resCount(r.now), resDrive(r.now.concat(r.old)) ? el('span', { class: 'sec-note', text: '구글 드라이브 파일은 회사 구글 계정으로 로그인하면 열려요' }) : null) : null, box]
  }
  // 아직 나온 것이 없음 — 지금 하는 일 한 줄만(다음 할 일 · 진행 사진은 「중간 결과」 탭에)
  function resEarly(c) {
    const w = pgNow(c), now = w && w.kind !== 'none' ? w : null
    return el('p', { class: 'res-none', 'data-res-none': 'early' }, [el('b', { text: '아직 결과가 없어요.' }), ' ', now ? now.label + ': ' + now.text : stageDesc(c),
      now && isFinite(now.at) ? el('span', { class: 'rc-when', title: fmtFull(now.at), 'data-t': now.at, 'data-pre': ' ', text: ' ' + rel(now.at) }) : null])
  }
  // (v1.26) 영상이 없는 카드 — 진행 사진 썸네일(드라이브 · example.com 로그인한 브라우저에서만 보임). 누르면 크게 보기
  // (image-carousel). 다른 화면 사진이 든 첨부 폴더(Q-1229-05)는 그 안의 「첨부 폴더 열기」로 — 시트에는 대표 사진 한 장만 있다
  function kcProgThumb(c, st) {
    const p = c.progress
    if (!p || !p.thumb || st.end) return null
    const tip = '진행 사진 ' + (p.thumb.name || '') + ' — 크게 보기(회사 구글 계정으로 로그인한 브라우저에서만 보여요)'
    return el('a', { class: 'kc-vt kc-pt', href: p.media.folder || pgView(p.thumb.id), target: '_blank', rel: 'noopener noreferrer', 'data-kc-progress-thumb': p.thumb.id,
      'data-pic': p.thumb.id, 'data-pic-name': p.thumb.name || '진행 사진', 'data-pic-folder': p.media.folder || null, 'aria-haspopup': 'dialog', title: tip, 'aria-label': c.key + ' — ' + tip }, [
      el('img', { src: pgThumb(p.thumb.id), alt: '', loading: 'lazy', decoding: 'async', draggable: 'false', referrerpolicy: 'no-referrer',
        onerror: (e) => { e.currentTarget.classList.add('vt-broken'); e.currentTarget.parentNode.classList.add('pt-broken') } }),
      el('span', { class: 'kc-pt-fallback', 'aria-hidden': 'true', text: '못 불러왔어요. 눌러 보세요' }),
      el('span', { class: 'kc-vt-label', text: '진행 사진' }),
      p.media.count > 1 ? el('span', { class: 'kc-vt-more', 'aria-hidden': 'true', text: '사진 · 영상 ' + p.media.count }) : null,
    ])
  }
  /* (v1.27 progress-readable) 카드 · 목록에 보이는 글 한 줄 — 「지금 하는 일」(에이전트가 쓴 설명 글) > 가지의 마지막 커밋 > 최근 일 > 「진행 기록 없음」.
     구현 중이거나 방금(멈춘 듯 기준 안에) 움직인 change 만 — 검수 대기로 며칠 있는 카드가 옛 일을 「지금」이라 하지 않게. */
  function pgNow(c) {
    const p = c.progress
    if (!p || stageOf(c.stage).end) return null
    const live = Date.now() - p.lastAt < p.staleMin * 60000
    if (c.stage !== '구현 중' && !live) return null
    if (quiet(c) && !p.now && !live) return null // (v1.30) 기다리느라 조용한 것 — 「진행 기록 없음」이라 하지 않는다
    if (p.now) return { kind: 'now', label: !p.stale ? '지금' : waiting(c) ? '기다리기 전' : '멈추기 전', text: p.now.text, at: p.now.at, agent: p.now.agent }
    if (p.commit) return { kind: 'commit', label: '마지막 커밋', text: p.commit.subject, at: p.commit.at, agent: '' }
    if (p.recent[0]) return { kind: 'recent', label: '최근', text: p.recent[0].text, at: p.lastAt, agent: p.recent[0].agent }
    if (isFinite(p.lastAt)) return { kind: 'recent', label: '최근', text: '파일을 읽고 찾기만 했어요', at: p.lastAt, agent: '' } // 기록은 있음(읽기 · 찾기는 글로 남지 않음)
    return { kind: 'none', label: '', text: '진행 기록 없음', at: NaN, agent: '' }
  }
  function nowLine(c, cls) {
    const w = pgNow(c)
    if (!w) return null
    return el('span', { class: cls + (w.kind === 'none' ? ' none' : ''), 'data-now': w.kind, title: (w.label ? w.label + ' — ' : '') + w.text + (isFinite(w.at) ? ' · ' + fmtFull(w.at) : '') }, [
      w.label ? el('b', { class: 'kc-now-k', text: w.label }) : null, w.label ? ' ' : null, w.text])
  }
  /* (v1.28 progress-plan-reports) 카드 · 목록의 계획 두 줄 — 지금 계획(없으면 「계획 보고 없음」과 남은 할 일) · 그 뒤 마지막으로 바뀐 것(까닭 먼저).
     구현 중인 change 만. 훅 기록이 아예 없으면 「진행 기록 없음」이 다 말하므로 남은 할 일이 있을 때만. */
  // 지금 계획 뒤에 방향이 바뀌었는데 마지막 것(막힘 등)에 밀려 보이지 않는 수 — 카드의 계획이 옛 방향인 채로 읽히지 않게
  function turnedAfter(q) {
    if (!q.now || q.now.kind !== 'plan') return ''
    const h = q.history, i = h.map((x) => x.kind).lastIndexOf('plan')
    const n = i < 0 ? 0 : h.slice(i + 1).filter((x) => x.kind === 'change').length - (q.last && q.last.kind === 'change' ? 1 : 0)
    return n > 0 ? '(그 뒤 방향 ' + n + '번 바꿈) ' : ''
  }
  function planLines(c, cls) {
    const q = c.progress && c.progress.plan
    if (!q || c.stage !== '구현 중') return null
    const line = (kind, label, text, tip, when) => el('span', { class: cls + ' pl-' + kind, 'data-plan': kind, title: tip }, [el('b', { class: 'pl-k', text: label }), when || null, kind === 'missing' ? '' : ' ', text])
    const out = []
    const left = q.left ? '남은 할 일 ' + (q.left.total - q.left.done) + '개 — ' + q.left.next : ''
    if (q.now) out.push(line(q.now.kind, PLAN_KO[q.now.kind], turnedAfter(q) + q.now.text + (q.now.kind === 'change' && q.now.why ? ' — ' + q.now.why : ''), PLAN_KO[q.now.kind] + ' — ' + q.now.text + (q.now.why ? ' · 까닭: ' + q.now.why : '') + ' · ' + fmtFull(q.now.at)))
    else if (q.state === 'missing') {
      if (!quiet(c)) out.push(line('missing', '계획 보고 없음', '부터 일하는 중' + (left ? ' · ' + left : ''), '일을 시작한 지 오래됐는데(첫 움직임 ' + fmtFull(q.since) + ') 에이전트가 계획을 알리지 않았어요' + (left ? ' · ' + q.left.from + ' ' + q.left.done + '/' + q.left.total + ' · ' + q.left.next : ''),
        el('span', { 'data-t': q.since, 'data-pre': ' ', text: ' ' + rel(q.since) })))
    } else if (q.state === 'early') out.push(line('early', '계획 보고 전', left, '방금 시작했어요 — 첫 움직임 ' + fmtFull(q.since)))
    else if (left) out.push(line('left', '할 일', left, q.left.from + ' ' + q.left.done + '/' + q.left.total + ' · ' + q.left.next))
    const h = q.last
    if (h && h.kind === 'question' && h.ask) out.push(askPlanSlot(h, cls)) // (v1.31) 물음은 답했는지에 따라 달라진다
    else if (h && (q.now || !PLAN_TRACE[h.kind])) {
      const when = isFinite(h.at) ? el('span', { class: 'pl-when', 'data-t': h.at, 'data-pre': ' ', text: ' ' + rel(h.at) }) : null
      out.push(line(h.kind, PLAN_KO[h.kind], h.text + (h.why ? ' — ' + h.why : ''), PLAN_KO[h.kind] + ' — ' + h.text + (h.why ? ' · 까닭: ' + h.why : '') + ' · ' + fmtFull(h.at), when))
    }
    return out.length ? out : null
  }
  const PLAN_TRACE = { list: 1, doc: 1 } // 기계로 잡은 것(할 일 목록 · 문서) — 보고가 아니다
  // 자세히 — 계획 · 그 뒤 바뀐 것 · 계획이 바뀌어 온 차례(이른 것부터, 까닭과 함께)
  function planBox(c) {
    const q = c.progress.plan
    if (!q) return null
    const box = el('div', { class: 'pg-plan', 'data-plan-box': q.state || 'none' })
    if ((q.state === 'missing' && !quiet(c)) || q.state === 'early') { // (v1.30) 기다리는 중이면 재촉하지 않는다
      box.appendChild(el('p', { class: 'pl-none ' + q.state }, [el('b', { text: q.state === 'missing' ? '계획 보고 없음' : '계획 보고 전' }),
        q.state === 'missing' ? ' — 에이전트가 계획을 알리지 않은 채 일하고 있어요(첫 움직임 ' : ' — 방금 시작했어요(첫 움직임 ',
        el('span', { 'data-t': q.since, 'data-pre': '', text: rel(q.since) }), '). ', q.state === 'missing' ? '계획이 없다는 뜻이 아니라 보고가 빠진 것이에요.' : '']))
    }
    if (q.now) box.appendChild(el('p', { class: 'pl-now' }, [el('b', { text: PLAN_KO[q.now.kind] }), ' ', turnedAfter(q) + q.now.text + (q.now.kind === 'change' && q.now.why ? ' — ' + q.now.why : '')]))
    if (q.last && q.last.kind === 'question' && q.last.ask) box.appendChild(askPlanSlot(q.last, 'pl-now pl-turn', 'p'))
    else if (q.last && (q.now || !PLAN_TRACE[q.last.kind])) box.appendChild(el('p', { class: 'pl-now pl-turn pl-' + q.last.kind }, [el('b', { class: 'pl-k', text: PLAN_KO[q.last.kind] }),
      el('span', { class: 'pl-when', 'data-t': q.last.at, 'data-pre': ' ', text: ' ' + rel(q.last.at) }), ' ', q.last.text + (q.last.why ? ' — ' + q.last.why : '')]))
    if (q.left) box.appendChild(el('p', { class: 'pl-left small' }, [el('b', { text: '남은 할 일 ' + (q.left.total - q.left.done) + '개' }), ' — ' + q.left.next, el('span', { class: 'faint', text: ' · ' + q.left.from + ' ' + q.left.done + '/' + q.left.total + ' 마침' })]))
    if (q.history.length) {
      box.appendChild(el('div', { class: 'pl-h small', text: '계획이 바뀌어 온 차례' + (q.dropped ? ' · 앞의 ' + q.dropped + '개 줄임' : '') }))
      box.appendChild(el('ol', { class: 'pl-hist', 'aria-label': '계획이 바뀌어 온 차례' }, q.history.map((h) => el('li', { 'data-plan-kind': h.kind }, [
        el('span', { class: 'pl-top' }, [el('span', { class: 'pill pl-pill ' + h.kind, text: PLAN_KO[h.kind] }), el('span', { class: 'pg-when mono', title: fmtFull(h.at), text: fmtFull(h.at) }),
          PLAN_TRACE[h.kind] ? el('span', { class: 'faint small', text: '저절로 잡힘' }) : null]),
        el('span', { class: 'pg-text', text: h.text }),
        h.why ? el('span', { class: 'pl-why', text: '까닭 — ' + h.why }) : null,
        h.ask ? askPlanAnswer(h.ask) : null, // (v1.31)
      ]))))
    }
    return box
  }
  // (v1.26) 카드의 「진행」 줄 — 마지막 움직임 N분 전 · 멈춘 듯 · 마지막 시험(v1.27 — 결과를 알 때만) · 사진 수(끝난 · 버린 카드에는 없음)
  function progLine(c, st) {
    const p = c.progress
    if (!p || (st && st.end)) return null
    const t = p.test && pgTestKind(p.test) !== 'wait' ? p.test : null
    const live = isFinite(p.lastAt), at = live ? p.lastAt : p.commit ? p.commit.at : NaN // 훅 기록이 없으면 마지막 커밋 때
    if (!isFinite(at)) return null
    return el('span', { class: 'kc-prog' + (p.stale && !quiet(c) ? ' stale' : ''), 'data-progress': p.stale ? 'stale' : live ? 'live' : 'commit',
      title: live ? '진행(훅) — 마지막 움직임 ' + fmtFull(p.lastAt) + (p.stale ? ' · ' + p.staleMin + '분 넘게 움직임 없음' : '') : '훅 기록 없음 — 마지막 커밋 ' + fmtFull(at) }, [
      el('b', { class: 'kc-prog-k', text: live ? '진행' : '커밋' }),
      el('span', { class: 'kc-prog-when', 'data-t': at, text: rel(at) }),
      p.stale && !quiet(c) ? el('span', { class: 'pill bad', 'data-stale': '1', text: '멈춘 듯' }) : null, // (v1.30) 기다리는 중이면 멈춘 것이 맞다
      t ? el('span', { class: 'pill ' + PG_PILL[pgTestKind(t)], 'data-test': pgTestKind(t), title: '마지막 시험 ' + t.cmd + ' · ' + t.state,
        text: '시험 ' + (t.ok ? '통과' : t.state.replace(/\(끝 코드 (\d+)\)/, ' $1')) }) : null,
      p.media.count ? el('span', { class: 'kc-prog-media', 'data-media': String(p.media.count), text: '사진 · 영상 ' + p.media.count }) : null,
    ])
  }
  function kcCard(c, st) {
    return el('button', { type: 'button', class: 'kc ' + st.cls + (st.end ? ' compact' : ''), 'data-key': c.key, 'aria-haspopup': 'dialog',
      onclick: (e) => openDetail(c.key, e.currentTarget) }, [
      el('span', { class: 'kc-top' }, [IMPACT.signal(c), el('span', { class: 'mono kc-key', text: c.key, title: c.key })]), // (v1.38) 신호는 늘 카드 맨 윗줄 왼쪽
      el('span', { class: 'kc-title', text: c.title || c.name }),
      IMPACT.reason(c), // (v1.38) 그 수준인 까닭 한 줄
      failLine(c),
      backLine(c, 'kc-now'),
      resLine(c),
      planLines(c, 'kc-plan'), // (v1.28) 지금 계획 · 마지막으로 바뀐 것
      nowLine(c, 'kc-now'), // (v1.27) 지금 하는 일(두 줄까지)
      progLine(c, st), // (v1.26)
      el('span', { class: 'kc-meta' }, [
        el('span', { class: 'kc-when', 'data-t': c.updatedAt, title: '바뀐 때 ' + fmtFull(c.updatedAt), text: rel(c.updatedAt) }),
        VALUES.pill(c), // (v1.32)
        EFFORT.pill(c), // (v1.43) 예상 시간
        RULES.pill(c), // (v1.35) 가정 · 물을 것
        RULES.priorPill(c), // (v1.36) 앞선 설계
        PROMPTS.pill(c), // (v1.39) 프롬프트 수
        typePill(c), reworkPill(c), // (v1.13)
        prPill(c.pr),
        st.end ? null : dirtyPill(c),
        st.end || !c.tasks ? null : meter(c.tasks),
        vidPill(c),
        st.end ? null : deployPill(c),
        researchPill(c),
        c.stage === '종료' ? mkSlot(c) : null, // (v1.9) 홍보 상태
        cleanupPill(c),
        evSlot(c),
      ]),
    ])
  }
  // (v1.8.1) 버림 · 종료 카드: 작업 트리를 지웠는지. (2026-12-19) 아직 못 지운 버림은 「정리 남음」(노랑 — 단계는 버림, 쓰는 프로세스가
  // 끝나면 수집기가 다시 지움 · 까닭은 title · 자세히 보기에)
  const KEPT_HINT = '쓰는 프로세스가 끝나면 수집기가 5분마다 다시 지워 봐요'
  function cleanupPill(c) {
    const x = c.cleanup
    if (!x) return null
    return el('span', { class: 'pill cl' + (x.state === 'kept' ? ' wait' : ''), 'data-cleanup': x.state,
      title: '작업 트리 정리 — ' + x.text + (x.state === 'kept' ? ' · ' + KEPT_HINT : ''),
      text: x.state === 'kept' ? '정리 남음' : x.text })
  }
  // (v1.8) 연구 상태 배지 — 요청됨 · 진행 중 · 끝: 가능 · 조건부 가능 · 불가 · 중단
  function researchLabel(r) { return r.state === '요청됨' ? '연구 요청됨' : r.state === '진행 중' ? '연구 진행 중' : '연구 끝: ' + r.state }
  function researchPill(c) {
    const r = c.research
    if (!r) return null
    return el('span', { class: 'pill rs', 'data-research': r.state, title: '추가 연구 · 기술 검증 — ' + researchLabel(r) + (r.name ? ' · ' + r.name : '') + (r.at ? ' · ' + r.at : ''), text: researchLabel(r) })
  }
  // (v1.6) 카드: Accept 하면 운영에 나가는 것이 있으면 「운영 반영 N」(꼴이 틀리면 빨강)
  function deployPill(c) {
    const d = c.deploy
    if (!d) return null
    if (d.error) return el('span', { class: 'pill bad', 'data-deploy': 'error', title: 'deploy.json 꼴이 틀려요 — ' + d.error, text: '반영 꼴 틀림' })
    return el('span', { class: 'pill deploy', 'data-deploy': d.items.length, title: 'Accept 하면 운영에 나가는 것 — ' + d.items.map(deployLabel).join(' · '), text: '운영 반영 ' + d.items.length })
  }
  // 짧은 이름(수집기 deployplan.label 과 같은 꼴) — 운영 SQL 은 파일 이름만, 대시보드는 이름만. 전체 경로는 자세히 보기 목록에
  function deployLabel(x) {
    const t = x.kind === 'sql' ? x.target.replace(/\(확인 [^)]*\)$/, '').split('/').pop() : x.kind === 'dashboard' ? '' : x.target
    return ((DEPLOY_KIND_KO[x.kind] || x.kind) + ' ' + t).trim()
  }

  /* ── (v1.30 change-impact-hold) 기다림 — 앞 change 의 설계 승인 · 병합을 기다리는 change ──
     원천은 수집기 waits.json 하나: 스냅숏 waits · 시트 「기다림」 칸(줄마다 「<대기|알림> · <번호> · <앞 key> · <design|merge> · <시각> · <-|dropped|gone> · 까닭: …」).
     앞 작업 쪽(「이 작업을 기다리는 것 N개」)은 다른 change 의 줄에서 센다. 사람이 누른 「보류」와 따로고, 풀기는 unwait 사건(PO)이다. */
  const UNTIL_KO = { design: '설계 승인', merge: '병합' }
  const STUCK_KO = { dropped: '앞 작업이 버려졌어요 — 저절로 풀리지 않으니 이어 갈지 정해 주세요', gone: '앞 작업이 보드에 없어요 — 저절로 풀리지 않으니 이어 갈지 정해 주세요' }
  function parseWaits(v) {
    const one = (o) => (/^W-\d{4}-\d{2,3}$/.test(str(o.id)) && UNTIL_KO[o.until] ? { id: str(o.id), mode: o.mode === 'notify' ? 'notify' : 'wait', on: str(o.on), until: o.until, at: parseTime(o.at), stuck: STUCK_KO[o.stuck] ? o.stuck : '', why: str(o.why) } : null)
    if (Array.isArray(v)) return v.map(one).filter(Boolean)
    return str(v).split('\n').map((line) => {
      const i = line.indexOf(' · 까닭: '), p = line.slice(0, i).split(' · ').map(str)
      return i < 0 || p.length !== 6 ? null : one({ mode: p[0] === '알림' ? 'notify' : 'wait', id: p[1], on: p[2], until: p[3], at: p[4], stuck: p[5], why: line.slice(i + ' · 까닭: '.length) })
    }).filter(Boolean)
  }
  const waitsOf = (c) => (stageOf(c.stage).end ? [] : c.waits.filter((w) => w.mode === 'wait'))
  const notesOf = (c) => (stageOf(c.stage).end ? [] : c.waits.filter((w) => w.mode === 'notify'))
  const waiting = (c) => waitsOf(c).length > 0
  const quiet = (c) => waiting(c) || isHeld(c) // 기다리거나 보류해 조용한 것이 맞는 change — 「멈춘 듯」 · 「계획 보고 없음」이라 재촉하지 않는다
  const waitersOf = (key) => S.changes.filter((c) => waitsOf(c).some((w) => w.on === key))
  const titleOf = (key) => { const c = findChange(key); return (c && (c.title || c.name)) || key }
  const waitPhrase = (w, n) => cut(titleOf(w.on), n || 60) + '의 ' + UNTIL_KO[w.until] + '을 기다림'
  // 카드(목록 행) 바로 아래 한 줄 — 카드가 단추라 그 안에 단추를 넣지 않고 곁에 둔다. 누르면 앞 작업으로, 앞 작업에서는 기다리는 작업으로
  function waitLines(c) {
    const out = [], ws = waitsOf(c), notes = notesOf(c), by = waitersOf(c.key)
    const line = (kind, to, part, tip, kids) => out.push(el('button', { type: 'button', class: 'wt-line ' + kind, 'data-wt': kind, 'data-wt-to': to, title: tip, onclick: (e) => openAt(to, e.currentTarget, part) }, kids)) // 그 이야기가 있는 칸에서 연다(접혀 있으면 편다)
    if (ws.length) {
      const w = ws.find((x) => x.stuck) || ws[0]
      line(w.stuck ? 'wait stuck' : 'wait', findChange(w.on) ? w.on : c.key, findChange(w.on) ? 'deps' : 'stop', waitPhrase(w) + '\n까닭: ' + w.why + '\n' + fmtFull(w.at) + '부터' + (w.stuck ? '\n' + STUCK_KO[w.stuck] : '') + '\n(눌러서 앞 작업 보기)',
        [el('b', { text: '대기 중' }), ' — ' + waitPhrase(w, 24) + (ws.length > 1 ? ' 외 ' + (ws.length - 1) : ''), w.stuck ? el('b', { class: 'wt-stuck', text: w.stuck === 'dropped' ? ' · 앞 작업 버려짐' : ' · 앞 작업 없음' }) : null])
    } else if (notes.length) {
      line('note', c.key, 'deps', notes.map((w) => titleOf(w.on) + ' — ' + w.why).join('\n') + '\n(멈추지 않고 알리기만 — 눌러서 자세히)', [el('b', { text: '영향 알림' }), ' — ' + cut(titleOf(notes[0].on), 24) + (notes.length > 1 ? ' 외 ' + (notes.length - 1) : '')])
    }
    if (by.length) line('by', by.length === 1 ? by[0].key : c.key, by.length === 1 ? 'stop' : 'deps', by.map((x) => x.title || x.key).join('\n') + '\n(눌러서 보기)', ['이 작업을 기다리는 것 ', el('b', { class: 'num', text: by.length + '개' })])
    return out
  }
  // part = stop(지금 이 일을 멈추게 한 기다림 — 위쪽에 편 채로) · rel(멈추지 않는 영향 알림 · 이 작업을 기다리는 것 — 「다른 작업과의 관계」에 접어 둠)
  function waitBox(c, part) {
    const box = el('div', { class: 'wt-box', 'data-wt-box': c.key, 'data-wt-part': part })
    fillWaitBox(box, c)
    return box
  }
  function fillWaitBox(box, c) {
    clear(box)
    const stop = box.getAttribute('data-wt-part') === 'stop', list = stop ? waitsOf(c) : notesOf(c), by = stop ? [] : waitersOf(c.key)
    box.hidden = !list.length && !by.length
    if (box.hidden) return
    const link = (key) => (findChange(key) ? el('button', { type: 'button', class: 'wt-link', 'data-wt-open': key, title: key, onclick: () => openDetail(key, S.opener) }, titleOf(key)) : el('span', { class: 'mono', text: key }))
    if (list.length) {
      if (stop) box.appendChild(secTitle('기다림', el('span', { class: 'sec-note', text: '앞 작업의 조건이 이뤄지면 저절로 풀려요' })))
      list.forEach((w) => {
        const wait = w.mode === 'wait'
        const busy = eventsOf(c.key).some((e) => e.kind === 'unwait' && evStatus(e) === 'pending' && str(e.text) === 'wait=' + w.id) || S.sending[c.key] === 'unwait'
        box.appendChild(el('div', { class: 'wt-item ' + (wait ? 'wait' : 'note') + (w.stuck ? ' stuck' : ''), 'data-wt-id': w.id }, [
          el('p', { class: 'wt-what' }, [el('b', { text: wait ? '대기 중' : '영향 알림' }), ' — ', link(w.on), wait ? '의 ' + UNTIL_KO[w.until] + '을 기다림' : '의 바뀐 방향이 이 작업에 영향을 줘요(멈추지 않음)']),
          el('p', { class: 'wt-why' }, [el('b', { text: '까닭 ' }), w.why]),
          w.stuck ? el('p', { class: 'wt-stuck', text: STUCK_KO[w.stuck] }) : null,
          el('div', { class: 'wt-foot' }, [
            el('span', { class: 'faint', title: fmtFull(w.at) }, [fmtFull(w.at) + '부터 · ', el('span', { 'data-t': w.at, text: rel(w.at) })]),
            canSend() && !kindWhy('unwait') && S.write !== false && contractAtLeast('1.30') && can(PO_KINDS_ROLE)
              ? el('button', { type: 'button', class: 'btn sm', 'data-unwait': w.id, disabled: busy || !!S.sending[c.key], onclick: () => unwait(c, w) }, busy ? '처리 중…' : wait ? '지금 풀기' : '확인함') : null,
          ]),
        ]))
      })
    }
    if (by.length) {
      box.appendChild(secTitle('이 작업을 기다리는 것 · ' + by.length + '개'))
      box.appendChild(el('ul', { class: 'wt-by' }, by.map((x) => { const w = waitsOf(x).find((y) => y.on === c.key); return el('li', null, [link(x.key), el('span', { class: 'wt-why', text: UNTIL_KO[w.until] + '을 기다림 · ' + w.why })]) })))
    }
    const m = S.actMsg[c.key]
    if (m && m.kind === 'unwait' && (stop || !waitsOf(c).length)) box.appendChild(el('p', { class: 'act-msg' + (m.bad ? ' bad' : ''), role: 'status', text: m.text }))
  }
  function unwait(c, w) {
    if (w.mode !== 'wait') { send(c, 'unwait', 'wait=' + w.id); return }
    confirmBox({ title: '기다림 풀기 — 지금 이어 가기', ok: '지금 풀기',
      body: [el('b', { text: c.title || c.key }), ' — ' + waitPhrase(w) + '. 풀면 앞 작업이 정해지지 않은 채로 오케스트레이터가 이 작업을 이어 가요. 앞 작업의 결과에 따라 고친 것을 다시 고칠 수 있어요.'] })
      .then((r) => { if (r) send(c, 'unwait', 'wait=' + w.id) })
  }
  // 새로 생긴 기다림 · 앞 작업이 버려짐은 한 번 알린다(토스트 · 켠 사람만 시스템 알림) — 까닭과 함께
  function notifyWaits() {
    if (S.preview) return
    const now = {}, fresh = []
    S.changes.forEach((c) => waitsOf(c).forEach((w) => { const v = w.stuck || 'wait'; now[w.id] = v; if (S.seen.w[w.id] !== v) fresh.push([c, w]) }))
    if (JSON.stringify(now) === JSON.stringify(S.seen.w)) return
    S.seen.w = now
    seenSave()
    if (!fresh.length) return
    const [c, w] = fresh[0]
    const text = '대기 중 — ' + cut(c.title || c.name, 30) + ': ' + (w.stuck ? STUCK_KO[w.stuck] : waitPhrase(w, 30) + '. 까닭: ' + cut(w.why, 80)) + (fresh.length > 1 ? ' 외 ' + (fresh.length - 1) + '건' : '')
    const go = () => openDetail(c.key, null)
    if ($('toast').hidden) flash(text, go); else setTimeout(() => flash(text, go), 10500) // 떠 있는 알림(10초)을 덮지 않는다
    if (notifyOn()) sysNotify('소프트웨어 공장 — 앞 작업을 기다림', text, go)
  }

  /* ── 목록 보기 ── */
  const LIST_SORTS = [['changed', '바뀐 때 최근 순'], ['created', '만든 때 최근 순'], ['stage', '단계 순'], ['key', '저장소 · 이름 순']]
  function lvSorted(list) {
    const cmp = {
      changed: byChanged,
      created: (a, b) => (b.createdAt || 0) - (a.createdAt || 0) || byChanged(a, b),
      stage: (a, b) => stageOf(colOf(a)).i - stageOf(colOf(b)).i || byChanged(a, b),
      key: (a, b) => a.key.localeCompare(b.key),
      impact: (a, b) => IMPACT.rank(a) - IMPACT.rank(b) || byChanged(a, b), // (v1.38)
    }[S.lvSort] || byChanged
    return list.slice().sort(cmp)
  }
  function renderList(list) {
    S.lvLate = !!S.byData && typing($('lvList')) // 펼친 카드에서 글을 쓰는 중이면 1분 읽기가 지우지 않는다 — 다 쓴 뒤의 다음 읽기에
    if (S.lvLate) return
    const kept = {}
    $('lvList').querySelectorAll('.lv-card.is-open').forEach((n) => { kept[n.getAttribute('data-key')] = openDetails(n) })
    const chips = $('lvChips'), keep = chips.scrollLeft
    clear(chips)
    const counts = {}
    list.forEach((c) => { const k = colOf(c); counts[k] = (counts[k] || 0) + 1 })
    const nDirty = list.filter((c) => c.dirty > 0).length
    const nGate = list.filter((c) => !c.rq && !c.tk && awaits(c)).length
    const opts = [['', '전체', list.length, '']]
    if (nGate > 1 || S.lvStage === '@gate') opts.push(['@gate', '승인 기다림', nGate, 'st-gate']) // (v1.5) 요약 카드에서 오는 묶음
    opts.push(...STAGES.filter((s) => counts[s.name] || S.lvStage === s.name).map((s) => [s.name, s.name, counts[s.name] || 0, s.cls]))
    Object.keys(counts).filter((k) => stageOf(k).unknown).forEach((k) => opts.push([k, k, counts[k], 'st-drop']))
    if (nDirty || S.lvStage === '@dirty') opts.push(['@dirty', '미커밋 있음', nDirty, ''])
    opts.forEach((o) => chips.appendChild(el('button', { type: 'button', class: 'lv-chip ' + o[3], 'aria-pressed': String(S.lvStage === o[0]), 'data-stage': o[0] },
      [o[3] ? el('i', { class: 'dot' }) : null, o[1] + ' ', el('b', { class: 'num', text: String(o[2]) })])))
    chips.scrollLeft = keep
    const shown = lvSorted(list.filter((c) => !S.lvStage || (S.lvStage === '@dirty' ? c.dirty > 0 : S.lvStage === '@gate' ? !c.rq && !c.tk && awaits(c) : colOf(c) === S.lvStage)))
    const total = S.changes.length + reqItems().length + taskItems().length
    const sortName = (LIST_SORTS.concat([IMPACT.SORT]).find((o) => o[0] === S.lvSort) || LIST_SORTS[0])[1]
    $('lvSum').textContent = S.readOk ? (shown.length === total ? shown.length + '건' : total + '건 중 ' + shown.length + '건') + ' · ' + sortName : ''
    const ul = clear($('lvList'))
    if (!S.readOk) { ul.appendChild(el('li', { class: 'state-msg', text: '데이터를 아직 읽지 못했습니다.' })); return }
    if (!shown.length) { ul.appendChild(emptyMsg('li', total > 0)); return }
    shown.forEach((c) => ul.appendChild(c.rq ? rqRow(c) : c.tk ? tkListRow(c) : lvCard(c)))
    ul.querySelectorAll('.lv-card.is-open').forEach((n) => reopen(n, kept[n.getAttribute('data-key')]))
  }
  function lvCard(c) {
    const open = !!S.lvOpen[c.key]
    const bodyId = 'lv-' + c.key.replace(/[^A-Za-z0-9_-]/g, '_')
    const st = stageOf(colOf(c)), stale = !!(c.progress && c.progress.stale) && !quiet(c) // (v1.30) 기다리는 중이면 「멈춘 듯」 아님
    const toggle = el('button', { type: 'button', class: 'lv-toggle', 'aria-expanded': String(open), 'aria-controls': bodyId }, [
      el('span', { class: 'lv-main' }, [
        el('span', { class: 'lv-top' }, [IMPACT.signal(c), el('span', { class: 'mono lv-key', text: c.key }), stageChip(c), VALUES.pill(c), EFFORT.pill(c), RULES.pill(c), typePill(c), reworkPill(c), prPill(c.pr, true), dirtyPill(c), c.stage === '종료' ? mkSlot(c) : null, evSlot(c)]),
        el('span', { class: 'lv-title', text: c.title || c.name }),
        backLine(c, 'lv-now'),
        planLines(c, 'lv-plan'), // (v1.28)
        nowLine(c, 'lv-now'), // (v1.27)
        el('span', { class: 'lv-meta' }, [
          el('span', null, '저장소 ' + (c.repo || c.repoShort)),
          el('span', { title: fmtFull(c.updatedAt), 'data-t': c.updatedAt, 'data-pre': '바뀐 때 ' }, '바뀐 때 ' + rel(c.updatedAt)),
          c.createdDay ? el('span', { title: fmtDay(c.createdAt) }, '만든 때 ' + relDay(c.createdAt))
            : el('span', { title: fmtFull(c.createdAt), 'data-t': c.createdAt, 'data-pre': '만든 때 ' }, '만든 때 ' + rel(c.createdAt)),
          c.tasks ? el('span', null, ['진행 ', meter(c.tasks)]) : null,
          c.progress && isFinite(c.progress.lastAt) && !st.end ? el('span', { class: stale ? 'lv-prog stale' : 'lv-prog', title: fmtFull(c.progress.lastAt), 'data-t': c.progress.lastAt, 'data-pre': stale ? '멈춘 듯 · 마지막 움직임 ' : '마지막 움직임 ' },
            (stale ? '멈춘 듯 · 마지막 움직임 ' : '마지막 움직임 ') + rel(c.progress.lastAt)) : null, // (v1.26)
          c.results.now.length ? el('span', { 'data-lv-res': c.results.now.length }, resCount(c.results.now)) : resMissing(c) ? el('span', { 'data-lv-res': '0', text: '결과물 없음' }) : null,
          c.branch ? el('span', { class: 'mono' }, c.branch) : null,
        ]),
      ]),
      svgIcon('M6 9l6 6 6-6', 'lv-chev'),
    ])
    const body = el('div', { class: 'lv-body', id: bodyId, hidden: !open })
    const li = el('li', { class: 'lv-card ' + st.cls + (open ? ' is-open' : ''), 'data-key': c.key, 'data-flow-key': c.key }, [toggle, ansSlot(c), waitLines(c), body, askSlot(c)])
    if (open) body.appendChild(detail(c))
    toggle.addEventListener('click', () => {
      const on = !S.lvOpen[c.key]
      if (on) { S.lvOpen[c.key] = 1; S.docTab[c.key] = ''; delete S.pop[c.key] } else delete S.lvOpen[c.key] // 펼칠 때마다 「결과」부터(서랍과 같음)
      toggle.setAttribute('aria-expanded', String(on))
      li.classList.toggle('is-open', on)
      clear(body)
      if (on) body.appendChild(detail(c)) // (펼칠 때만 만든다 — 문서 · 썸네일도 그때 읽음)
      body.hidden = !on
    })
    return li
  }

  /* ── 자세히 보기(서랍 · 목록 카드 안 — 같은 조각) ── */
  function secTitle(t, extra) { return el('div', { class: 'sec-title', 'data-sec': str(t).split(' · ')[0] }, [t, extra || null]) }
  function copyBtn(text, label) {
    return el('button', { type: 'button', class: 'copy', title: label + ' 복사', onclick: (e) => {
      const b = e.currentTarget
      e.stopPropagation()
      const done = () => { b.textContent = '복사함'; setTimeout(() => { b.textContent = '복사' }, 1500) }
      try { navigator.clipboard.writeText(text).then(done, () => { b.textContent = '복사 못 함' }) } catch (x) { b.textContent = '복사 못 함' }
    } }, '복사')
  }
  /* 자세히의 탭(2026-12-30 card-detail-outputs-first, 재작업) — 규칙은 docs/CONTRACT.md 「자세히 보기의 탭」.
     탭 줄 위에는 단계 · 가치 숫자 · 영향 수준 표시와 「사람이 할 일」 한 줄씩만 온다. 첫 탭은 늘 「결과」다. 새 칸은 위에 끼우지 않고 맞는 탭에 더한다. */
  const TABS = [ // [이름, 화면의 이름, 그 안의 칸(문서 탭은 칸 다음에 문서)]
    ['result', '결과', ['result', 'done', 'ask', 'stop', 'deploy', 'acts', 'market', 'video']],
    ['proposal', 'proposal', ['approve', 'request', 'prior']],
    ['design', 'design', ['approve']],
    ['spec', 'spec', ['approve', 'check']],
    ['mid', '중간 결과', ['progress', 'effort']],
    ['more', '더 보기', ['approve', 'asked', 'deps', 'research', 'prompts', 'sources', 'info']], // 연구 보고서 · tasks · record 탭 다음, 맨 끝
  ]
  const DOC_TABS = { proposal: 1, design: 1, spec: 1 }
  // 승인할 차례인 문서의 탭에 「문서 승인」을 함께 둔다(읽고 바로 누르게). 차례가 없으면 「더 보기」
  const apprTab = (c) => { const d = awaits(c) ? turnOf(c) : ''; return d && hasDoc(c, d) ? d : 'more' }
  const PARTS = {
    result: (c) => resBox(c), // 검수자가 먼저 볼 것
    done: (c) => (stageOf(c.stage).end ? recentBox(c) : null), // 끝났으면 반영 결과까지
    ask: (c) => askBox(c, 'wait'), // (v1.31) 답을 기다리는 물음
    stop: (c) => waitBox(c, 'stop'), // (v1.30) 지금 이 일을 멈추게 한 기다림 — 접지 않는다
    progress: (c) => (c.progress ? [secTitle('작업 진행', el('span', { class: 'sec-note', text: '훅과 에이전트 보고 · 1분마다' })), progBox(c)] : null), // (v1.26) 「정보」의 「진행」은 tasks 체크 수라 이름을 나눔
    acts: (c) => (stageOf(c.stage).end && !eventsOf(c.key).length && !endFeedback() && !qaAskOn() ? null : [secTitle('검수 · 피드백'), actsBox(c)]), // (v1.19) 끝난 change 도 피드백 · (v1.25) 질문하기
    market: (c) => (mkVisible(c) ? [secTitle('마케팅 · 홍보'), mkBox(c)] : null), // (v1.9) Accept 반영이 끝난 종료 change
    request: (c) => (c.request || !hasDoc(c, 'proposal') ? [secTitle('요청'), c.request ? mdBox(c.request, 'req-body md') : el('p', { class: 'faint small', text: '요청 글이 없어요 — proposal 의 「## 요청」 절이 비어 있습니다.' })] : null),
    check: (c) => RULES.box(c), // (v1.35) 가정 · 모르는 것 · 있는 것과 견준 결과
    sources: (c) => [secTitle('출처 · 산출물'), provBox(c)],
    deploy: (c) => (c.deploy || c.stage === '검수 대기' ? [secTitle('Accept 하면 운영에 나가는 것'), deployBox(c)] : null), // (v1.6) 검수 단추 곁에 — 접지 않는다
  }
  // 접어 두는 칸 — title · note(편 자리의 첫 줄) · brief(접힌 줄의 짧은 값, null 이면 칸이 없음) · body
  const FOLDS = {
    prior: { title: '앞선 설계와 이어진 작업', brief: (c) => RULES.priorBrief(c), body: (c) => RULES.priorBox(c) }, // (v1.36)
    asked: { title: '승인 요청 · 정한 것', brief: (c) => { const l = S.asks.filter(asksOf(c.key)).filter((a) => a.answer !== ASK_WAIT), n = l.filter((a) => a.q && a.q.auto).length; return l.length ? l.length + '건' + (n ? ' · 자동 결정 ' + n : '') : null }, body: (c) => askBox(c, 'done') }, // (v1.8)
    approve: { title: '문서 승인', brief: (c) => (stageOf(c.stage).end && !(c.stage === '버림' && c.rejections.proposal) ? null : apprBrief(c)), body: (c) => apprBox(c) }, // (v1.5) proposal 거절로 버린 change 는 거절 까닭을 보인다
    effort: { title: '예상 시간 · 모델', note: '답·검수 대기 제외, 완료 시각은 아니에요', brief: (c) => (EFFORT.on() ? EFFORT.brief(c) : null), body: (c) => EFFORT.box(c.key) }, // (v1.43)
    deps: { title: '다른 작업과의 관계', brief: (c) => { const n = notesOf(c).length, by = waitersOf(c.key).length; return n || by ? [n ? '영향 알림 ' + n : '', by ? '이 작업을 기다리는 것 ' + by + '개' : ''].filter(Boolean).join(' · ') : null }, body: (c) => waitBox(c, 'rel') },
    video: { title: '영상 만들기', brief: (c) => (!resVideos(c).length && videoVisible(c) ? vidPill(c) || '아직 영상 없음' : null), body: (c) => videoBox(c) }, // (v1.10) 있는 영상은 「결과물」에
    research: { title: '추가 연구 · 기술 검증', brief: (c) => (c.research ? researchPill(c) : RS_STAGES.includes(c.stage) ? '요청한 것 없음' : null), body: (c) => researchBox(c) }, // (v1.8)
    prompts: { title: '프롬프트와 호출 흐름', brief: (c) => (c.prompts ? PROMPTS.pill(c) || '기록 있음' : null), body: (c) => PROMPTS.box(c) }, // (v1.39)
    info: { title: '정보', brief: (c) => [prPill(c.pr, true) || c.repoShort, dirtyPill(c)], body: (c) => infoKv(c) },
  }
  // 머리의 작은 표시 — 누르면 바로 아래에 펴진다. [단추 이름, 단추 안, 편 내용]
  const POPS = {
    value: ['비즈니스 가치', (c) => (VALUES.on() ? VALUES.short(c) : null), (c) => [secTitle('비즈니스 가치', el('span', { class: 'sec-note', text: 'BV = 지연 비용(늦추면 잃는 것)' })), VALUES.box(c.key)]], // (v1.32)
    impact: ['영향 수준', (c) => IMPACT.mark(c), (c) => [secTitle('영향 수준'), IMPACT.box(c)]], // (v1.38)
  }
  function stageHead(c) {
    return [stageChip(c), backLine(c, 'd-back'), el('span', { class: 'd-marks' }, Object.keys(POPS).map((k) => {
      const kids = POPS[k][1](c)
      return kids ? el('button', { type: 'button', class: 'd-mark', 'data-pop': k, 'aria-expanded': String(popOf(c.key) === k), onclick: (e) => setPop(e.currentTarget.closest('.detail'), popOf(c.key) === k ? '' : k) }, kids) : null
    }))]
  }
  const popOf = (key) => S.pop[key] || ''
  function setPop(host, k) {
    S.pop[host.getAttribute('data-key')] = k
    host.querySelectorAll('.d-pop').forEach((n) => { n.hidden = n.getAttribute('data-part') !== k })
    host.querySelectorAll('.d-mark').forEach((n) => n.setAttribute('aria-expanded', String(n.getAttribute('data-pop') === k)))
  }
  function partsOf(c, names, tab) {
    return names.map((k) => {
      if (k === 'approve' && apprTab(c) !== tab) return null
      const n = FOLDS[k] ? fold(c, k) : PARTS[k](c)
      return n && (!Array.isArray(n) || n.some(Boolean)) ? el('section', { class: 'd-part', 'data-part': k }, n) : null
    }).filter(Boolean)
  }
  function detail(c) {
    const box = el('div', { class: 'detail', 'data-key': c.key }, [
      el('div', { class: 'd-stage', 'data-stage-of': c.key }, stageHead(c)),
      Object.keys(POPS).map((k) => (POPS[k][1](c) ? el('div', { class: 'd-pop', 'data-part': k, hidden: popOf(c.key) !== k }, POPS[k][2](c)) : null)),
      el('div', { class: 'd-hangs', 'data-hangs-of': c.key }, hangLines(c))])
    tabsOf(c, box)
    return box
  }
  /* 탭 줄과 탭마다의 자리 — 칸은 곧바로 만들고(찾기 · 짚기 · 1분 고침이 닿게), 문서 글은 그 탭을 처음 열 때 그린다.
     문서가 있는지는 카드 자료로 먼저 알고, 시트 「문서」를 읽은 뒤 맞춘다. */
  function tabsOf(c, box) {
    const bar = el('div', { class: 'tabs d-tabs', role: 'tablist', 'aria-label': '카드 상세 보기 탭' })
    const host = el('div', { class: 'docs', 'data-docs': c.key }, [bar])
    let docs = null, bad = null
    const uid = 'dt-' + c.key.replace(/[^A-Za-z0-9_-]/g, '_') + '-' + (S.tabSeq = (S.tabSeq || 0) + 1) + '-'
    const put = (id, label, title, kids, doc, before) => {
      const pid = uid + id.replace(/[^A-Za-z0-9_-]/g, '_')
      const tab = el('button', { type: 'button', class: 'tab', role: 'tab', id: pid + 't', 'aria-controls': pid, 'data-tab': id, 'data-doc': doc ? id : null, title: title || null, 'aria-selected': 'false', tabindex: '-1', onclick: () => { host._show(id); toTabTop(host) } }, label)
      const panel = el('div', { class: 'd-panel', role: 'tabpanel', id: pid, 'aria-labelledby': pid + 't', 'data-panel': id, hidden: true }, [kids, doc ? el('div', { class: 'doc-panel', 'data-doc-of': id }) : null])
      const at = before && bar.querySelector('[data-tab="' + before + '"]')
      if (at) { at.before(tab); host.querySelector('[data-panel="' + before + '"]').before(panel) } else { bar.appendChild(tab); host.appendChild(panel) }
    }
    TABS.forEach(([id, label, names]) => {
      const kids = partsOf(c, names, id), doc = !!DOC_TABS[id]
      if (id === 'result' || kids.length || (doc && hasDoc(c, id))) put(id, label, DOC_KO[id], kids, doc)
    })
    const say = (body, kids) => clear(body).appendChild(el('p', { class: 'doc-msg' }, kids))
    // 문서 한 자리를 그린다 — spec 은 여럿이면 고르는 줄을 앞에
    const fill = (id) => {
      const body = host.querySelector('[data-doc-of="' + CSS.escape(id) + '"]')
      if (!body || body._done) return
      if (bad) { clear(body).appendChild(el('p', { class: 'doc-msg bad' }, ['문서를 읽지 못했어요 — ' + ((bad && bad.message) || bad) + ' ', el('button', { type: 'button', class: 'btn sm', onclick: () => { bad = null; fill(id); go() } }, '다시 읽기')])); return }
      if (!docs) { say(body, '문서를 읽는 중…'); return }
      const mine = docs.filter((d) => (id === 'spec' ? d.base === 'spec' : d.id === id))
      if (!mine.length) { clear(body); if (hasDoc(c, id)) say(body, '시트 「문서」에 이 문서의 내용이 없어요.'); return }
      body._done = true
      if (id !== 'spec' || mine.length < 2) { drawDoc(clear(body), mine[0], c); if (id === 'spec') body.setAttribute('data-spec', mine[0].id); return }
      const text = el('div', { class: 'd-spec' }), row = el('div', { class: 'd-subs', role: 'group', 'aria-label': '요구사항 문서 고르기' }, mine.map((d) => el('button', { type: 'button', class: 'd-sub', 'data-doc': d.id, title: d.id, onclick: () => pick(d.id) }, d.cap)))
      const pick = (want) => {
        const d = mine.find((x) => x.id === want) || mine[0]
        S.specTab[c.key] = d.id
        body.setAttribute('data-spec', d.id)
        row.querySelectorAll('.d-sub').forEach((n) => n.setAttribute('aria-pressed', String(n.getAttribute('data-doc') === d.id)))
        drawDoc(clear(text), d, c)
      }
      host._spec = pick
      add(clear(body), [row, text])
      pick(S.specTab[c.key])
    }
    host._show = (want) => {
      const cap = /^spec:/.test(want) ? want : '', id = cap ? 'spec' : want
      if (cap) { S.specTab[c.key] = cap; if (host._spec) host._spec(cap) }
      const on = bar.querySelector('[data-tab="' + CSS.escape(id) + '"]') ? id : 'result'
      S.docTab[c.key] = docs || on === id ? on : id // 아직 읽지 않은 문서의 탭이면 읽은 뒤에
      bar.querySelectorAll('.tab').forEach((t) => { const y = t.getAttribute('data-tab') === on; t.setAttribute('aria-selected', String(y)); t.tabIndex = y ? 0 : -1; if (y) seeTab(bar, t) })
      host.querySelectorAll(':scope > .d-panel').forEach((p) => { p.hidden = p.getAttribute('data-panel') !== on })
      fill(on)
      return on === id
    }
    bar.addEventListener('keydown', (e) => {
      const list = [...bar.querySelectorAll('.tab')], i = list.indexOf(document.activeElement), j = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: list.length - 1 }[e.key]
      if (i < 0 || j == null) return
      e.preventDefault()
      const t = list[(j + list.length) % list.length]
      host._show(t.getAttribute('data-tab')); t.focus()
    })
    const go = () => loadDocs(c).then((docs0) => {
      docs = groupResearch(docs0.filter((d) => d.base !== 'prior' && d.id !== IMPACT.DOC)) // (v1.36) prior:<이름> 은 「앞선 설계」에서 펼친다
      const has = (id) => !!bar.querySelector('[data-tab="' + CSS.escape(id) + '"]')
      docs.forEach((d) => {
        const id = d.base === 'spec' ? 'spec' : d.id
        if (has(id)) return
        const later = id === 'proposal' ? ['design', 'spec', 'mid', 'more'] : id === 'design' ? ['spec', 'mid', 'more'] : id === 'spec' ? ['mid', 'more'] : ['more']
        put(id, d.base === 'research' ? docLabel(d) : id, (DOC_KO[d.base] || d.id) + (d.base === 'research' ? ' — ' + d.cap : ''), null, true, later.find(has))
      })
      const own = docs.find((d) => d.id === 'proposal'), req = host.querySelector('[data-part="request"]'), same = (t) => String(t || '').replace(/\s+/g, '')
      if (own && req && c.request && same(mdSection(own.body, '요청')) === same(c.request)) req.remove() // 바로 아래 proposal 에 똑같은 글이 있다
      fillLead(host, c, docs)
      host.querySelectorAll('[data-doc-of]').forEach((n) => { if (n.firstChild) fill(n.getAttribute('data-doc-of')) })
      host._show(S.docTab[c.key] || 'result')
    }, (err) => { bad = err || '알 수 없는 까닭'; fillLead(host, c, null, () => { bad = null; go() }); host._show(S.docTab[c.key] || 'result') })
    box.appendChild(host)
    host._show(S.docTab[c.key] || 'result')
    go()
  }
  // 고른 탭이 가려졌을 때만 탭 줄을 옆으로 민다 — 맨 앞의 「결과」가 괜히 밀려나지 않게
  function seeTab(bar, t) {
    const l = t.offsetLeft - bar.offsetLeft, r = l + t.offsetWidth + 36
    if (l < bar.scrollLeft) bar.scrollLeft = l - 36; else if (r > bar.scrollLeft + bar.clientWidth) bar.scrollLeft = r - bar.clientWidth
  }
  // 탭을 바꾸면 그 탭의 처음부터 — 탭 줄이 위에 붙어 있을 때만(머리를 보고 있으면 그대로)
  function toTabTop(host) {
    const b = host.closest('.drawer-body'), bar = host.firstChild
    if (b && bar.getBoundingClientRect().top <= b.getBoundingClientRect().top + 1) b.scrollTop += host.getBoundingClientRect().top - b.getBoundingClientRect().top
  }
  /* 접는 칸 — 한 번 편 칸은 종류마다 이 브라우저에 기억한다. 저절로 편 것(문서를 검토할 차례 · AI CTO 가 짚음 · 띠를 누름)은 이 카드에서만. */
  const FOLD_KEY = 'change-board-folds'
  function foldSaved() { try { return JSON.parse(localStorage.getItem(FOLD_KEY) || '{}') || {} } catch (e) { return {} } }
  const foldAuto = (c, kind) => (isReviewStage(c.stage) && (kind === 'approve' || (kind === 'prior' && c.stage !== '접수'))) || (kind === 'approve' && c.stage === '버림' && !!c.rejections.proposal)
  const foldNow = {} // key → { 종류: 펴짐 } — 이 카드에서 방금 편 것 · 접은 것
  const foldOpen = (c, kind) => { const v = (foldNow[c.key] || {})[kind]; return v != null ? v : foldAuto(c, kind) || !!foldSaved()[kind] }
  function setFold(n, on) { n.open = on; const k = n.getAttribute('data-fold-of'); (foldNow[k] = foldNow[k] || {})[n.getAttribute('data-fold')] = on }
  function fold(c, kind) {
    const f = FOLDS[kind], body = f.brief(c) == null && kind !== 'deps' && kind !== 'asked' ? null : f.body(c)
    if (!body || (Array.isArray(body) && !body.some(Boolean))) return null
    const box = el('details', { class: 'd-fold', 'data-fold': kind, 'data-fold-of': c.key, open: foldOpen(c, kind) }, [
      el('summary', { class: 'sec-title d-sum', 'data-sec': f.title.split(' · ')[0] }, [el('span', { class: 'd-sum-t', text: f.title }), el('span', { class: 'd-brief' })]),
      el('div', { class: 'd-fold-body' }, [f.note ? el('p', { class: 'sec-note d-fold-note', text: f.note }) : null, body])])
    box.firstChild.addEventListener('click', (e) => {
      e.preventDefault()
      const on = !box.open, saved = foldSaved()
      setFold(box, on)
      if (foldAuto(c, kind)) return
      if (on) saved[kind] = 1; else delete saved[kind]
      try { localStorage.setItem(FOLD_KEY, JSON.stringify(saved)) } catch (x) { /* 없음 */ }
    })
    fillFold(box, c)
    return box
  }
  function fillFold(box, c) {
    const b = FOLDS[box.getAttribute('data-fold')].brief(c)
    box.hidden = b == null
    add(clear(box.querySelector('.d-brief')), b)
  }
  // 열어 둔 자세히에서 「지금 막는 것」 띠와 접힌 줄의 짧은 값만 고친다(사건 · 승인 요청이 바뀔 때)
  function refreshBriefs() {
    document.querySelectorAll('.d-hangs[data-hangs-of]').forEach((n) => { const c = findChange(n.getAttribute('data-hangs-of')); if (c) add(clear(n), hangLines(c)) })
    document.querySelectorAll('.d-fold[data-fold-of]').forEach((n) => { const c = findChange(n.getAttribute('data-fold-of')); if (c) fillFold(n, c) })
  }
  // 단계 바로 아래의 짧은 띠 — 사람을 기다리거나 일을 막는 것만. 누르면 그 자리로 간다(전체는 결과물 · 최근 진행 다음에)
  function hangLines(c) {
    if (stageOf(c.stage).end) return []
    const out = [], asks = S.asks.filter(asksOf(c.key)).filter(askOpen).sort(newest), ws = waitsOf(c), q = c.progress && c.progress.plan, last = q && q.last, act = c.action
    const line = (kind, label, text, to) => out.push(el('button', { type: 'button', class: 'd-hang ' + kind, 'data-hang': kind, title: text, onclick: (e) => toPart(e.currentTarget.closest('.detail'), to) }, [el('b', { text: label }), ' ' + text]))
    if (awaits(c) && turnOf(c)) line('approve', '문서 승인', turnOf(c) + ' 문서가 승인을 기다려요', 'approve')
    if (asks.length) line('ask', '답할 것 ' + asks.length + '건', asks[0].title, 'ask')
    if (ws.length) line('wait', '대기 중', waitPhrase(ws[0]) + (ws.length > 1 ? ' 외 ' + (ws.length - 1) : ''), 'stop')
    if (c.stage === IMPL && last && last.kind === 'blocked') line('blocked', '막힘', last.text + (last.why ? ' — ' + last.why : ''), 'progress')
    if (act && act.kind === 'accept' && resultClass(act.result) === 'bad') line('blocked', 'Accept 후 멈춤', act.result, 'acts')
    else if (c.stage === '병합 실패') line('blocked', '병합 실패', stageDesc(c), 'acts')
    if (c.stage === REVIEW) line('review', isHeld(c) ? '판단 보류' : '검수할 차례', 'Accept 하거나 피드백을 보내 주세요', 'acts')
    return out
  }
  // 그 칸이 든 탭을 열고(머리의 작은 표시면 편다) 접힌 칸을 편다 — 띠 · 카드의 줄 · AI CTO 의 짚기가 함께 쓴다
  function reveal(n) {
    const pop = n.closest('.d-pop'), panel = n.closest('.d-panel'), d = n.closest('.d-fold')
    if (pop && pop.hidden) setPop(pop.closest('.detail'), pop.getAttribute('data-part'))
    if (panel && panel.hidden) panel.parentNode._show(panel.getAttribute('data-panel'))
    if (d && !d.open) setFold(d, true)
  }
  function toPart(host, name, jump) {
    const n = host && host.querySelector('[data-part="' + name + '"]')
    if (!n) return
    reveal(n)
    const d = n.querySelector(':scope > .d-fold')
    if (d && !d.open) setFold(d, true)
    n.scrollIntoView({ block: 'start', behavior: jump || matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })
  }
  function toTab(host, id) { // 문서 · 보고서로
    const t = host && host.querySelector('.docs')
    if (!t) return
    t._show(id)
    requestAnimationFrame(() => t.scrollIntoView({ block: 'start' }))
  }
  // 끝난 change 의 반영 결과(수집기가 남긴 것) 또는 끝난 날짜 — 만드는 중의 보고 · 커밋은 「중간 결과」 탭에
  const midway = (c) => c.stage === IMPL // 나온 것이 아직 중간인 때
  function recentBox(c) {
    const act = c.action, x = act && act.kind === 'accept' ? { label: '반영 결과', text: act.result.split(' · ').filter((y) => !y.startsWith('archive ')).join(' · '), at: act.at }
      : isFinite(c.archivedAt) ? { label: '끝난 날짜', text: fmtDay(c.archivedAt), at: NaN } : null
    return x ? el('div', { class: 'rc-box', 'data-recent': c.key }, el('p', { 'data-recent-kind': 'done' }, [el('b', { text: x.label }), ' ', el('span', { class: 'rc-t', text: x.text }),
      isFinite(x.at) ? el('span', { class: 'rc-when', title: fmtFull(x.at), 'data-t': x.at, 'data-pre': ' ', text: ' ' + rel(x.at) }) : null])) : null
  }
  // 진행 사진 한 장(시트에는 대표 한 장만 실려 있다)
  function progPic(p) {
    return el('a', { class: 'pg-thumb', href: pgView(p.thumb.id), target: '_blank', rel: 'noopener noreferrer', 'data-pg-thumb': p.thumb.id, title: '크게 보기',
      'data-pic': p.thumb.id, 'data-pic-name': p.thumb.name || '진행 사진', 'data-pic-folder': p.media.folder || null, 'aria-haspopup': 'dialog' }, [
      el('img', { src: pgThumb(p.thumb.id), alt: '진행 사진 ' + (p.thumb.name || ''), loading: 'lazy', decoding: 'async', referrerpolicy: 'no-referrer',
        onerror: (e) => e.currentTarget.parentNode.classList.add('pt-broken') }),
      el('span', { class: 'pg-thumb-cap mono', text: p.thumb.name || '진행 사진' }),
      el('span', { class: 'kc-pt-fallback', text: '못 불러왔어요. 눌러 보세요' }),
    ])
  }
  // (v1.26) 자세히 「진행」 칸 — 마지막 움직임 · 멈춘 듯 · 마지막 시험 · 사진 · 영상 수와 드라이브 · 진행 사진 · 최근 일(훅이 남긴 도구 · 경로 · 끝 코드)
  function progBox(c) {
    const p = c.progress
    const box = el('div', { class: 'pg-box', 'data-pg-box': c.key })
    const dl = el('dl', { class: 'kv pg-kv' })
    const put = (k, v) => { dl.appendChild(el('dt', { text: k })); dl.appendChild(el('dd', null, v)) }
    if (p.thumb) box.appendChild(progPic(p)) // 중간 사진 → 보고(v1.28 계획 · 방향 바꿈) → 움직임 → 명령 기록(접어 둠)
    const pb = planBox(c)
    if (pb) box.appendChild(pb)
    const w = p.now
    if (w) put(p.stale ? (waiting(c) ? '기다리기 전' : '멈추기 전') : c.stage === '구현 중' ? '지금 하는 일' : '마지막으로 한 일', [el('span', { class: 'pg-now', text: w.text }), w.agent ? el('span', { class: 'pill pg-agent', title: '서브 에이전트', text: w.agent }) : null,
      el('span', { class: 'faint small', 'data-t': w.at, 'data-pre': ' · ', text: ' · ' + rel(w.at) })])
    if (!isFinite(p.lastAt)) put('마지막 움직임', '진행 기록 없음')
    else put('마지막 움직임', [el('span', { 'data-t': p.lastAt, 'data-pre': '', text: rel(p.lastAt) }), el('span', { class: 'faint small', text: ' · ' + fmtFull(p.lastAt) }),
      p.stale && !quiet(c) ? el('span', { class: 'pill bad pg-stale', 'data-stale': '1', text: '멈춘 듯 — ' + p.staleMin + '분 넘게 움직임 없음' }) : null])
    if (p.commit) put('마지막 커밋', [p.commit.subject, el('span', { class: 'faint small', text: ' · ' + fmtFull(p.commit.at) })])
    if (p.tasks) put('할 일 체크', p.tasks.done + ' / ' + p.tasks.total)
    if (p.test) put('마지막 시험', [el('span', { class: 'mono', text: p.test.cmd }), ' ',
      el('span', { class: 'pill ' + PG_PILL[pgTestKind(p.test)], 'data-test': pgTestKind(p.test), text: p.test.state }),
      isFinite(p.test.at) ? el('span', { class: 'faint small', text: ' · ' + fmtFull(p.test.at) }) : null])
    if (p.media.count) put('사진 · 영상', [p.media.count + '개' + (p.media.uploaded ? ' · 드라이브에 ' + p.media.uploaded + '장' : ''),
      p.media.folder ? [' · ', el('a', { class: 'lnk', href: p.media.folder, target: '_blank', rel: 'noopener noreferrer', text: '첨부 폴더 열기' })] : null])
    if (p.uploadError) put('사진 올리기', el('span', { class: 'bad-ink', text: '실패 — ' + p.uploadError + ' (10분 뒤 다시 해 봐요)' }))
    box.appendChild(dl)
    const log = p.recent.length ? el('details', { class: 'pg-log' }, el('summary', { text: '명령 기록 ' + p.recent.length + '개' })) : box
    if (p.recent.length) {
      log.appendChild(el('ol', { class: 'pg-recent', 'aria-label': '최근 일' }, p.recent.map((r) => el('li', null, [
        el('span', { class: 'pg-when mono', text: r.when }),
        r.agent ? el('span', { class: 'pill pg-agent', title: '서브 에이전트', text: r.agent }) : null,
        el('span', { class: 'pg-text', text: r.text }),
      ]))))
    }
    log.appendChild(el('p', { class: 'faint small pg-note', text: !isFinite(p.lastAt) ? '이 change 작업 트리에서 훅이 남긴 기록이 아직 없어요 — 커밋과 할 일 체크만 보여요.' : '구현 에이전트가 도구를 쓸 때마다 훅이 도구 · 경로 · 끝 코드와 에이전트가 쓴 짧은 설명만 남겨요(명령 전체 · 파일 내용은 남기지 않음). 사진은 10분에 한 번 묶어 드라이브 첨부 폴더에 올려요.' }))
    if (log !== box) box.appendChild(log)
    return box
  }
  // (v1.6) 반영 목록 — Accept 전에는 「할 일」, Accept 가 진행되면 걸음마다 상태(수집기 action 이 고정한 목록)
  function deployBox(c) {
    const box = el('div', { class: 'deploy-box', 'data-deploy-key': c.key })
    const d = c.deploy
    if (!d) {
      box.appendChild(el('p', { class: 'faint small', 'data-deploy': 'none', text: '운영에 따로 나가는 것은 없어요 — Accept 하면 병합 · archive 만 해요(운영 SQL · 홈페이지 · k8s · 대시보드 없음).' }))
      return box
    }
    if (d.error) {
      box.appendChild(el('p', { class: 'deploy-err', 'data-deploy': 'error' }, [el('b', { text: 'deploy.json 꼴이 틀려요' }), ' — ' + d.error + '. 작업자가 고치기 전에는 Accept 를 보내도 수집기가 병합 전에 멈춰요.']))
      return box
    }
    const running = c.action && c.action.kind === 'accept' && d.items.some((x) => x.state !== 'todo')
    const fail = d.items.find((x) => x.state === 'fail')
    const allDone = d.items.every((x) => x.state === 'done' || x.state === 'skip')
    const lead = fail ? ['fail', '멈췄어요 — ' + deployLabel(fail) + ' 에서 실패했어요. ' + (fail.phase === 'pre'
      ? '병합 전이라 코드는 병합하지 않았어요. 고친 뒤 다시 Accept 하면 이미 적용한 운영 SQL 은 건너뛰어요.'
      : '코드는 이미 병합됐어요 — 남은 항목은 손으로 마무리해야 해요.')]
      : allDone ? ['done', '모두 반영됐어요.']
      : running ? ['run', '수집기가 걸음마다 고쳐 써요(1분마다). 병합 전 항목이 실패하면 병합하지 않고 멈춰요.']
      : ['todo', 'Accept 가 곧 운영 반영 승인이에요 — 수집기가 아래 차례대로 해요. 병합 전 항목(운영 SQL 등)이 실패하면 병합하지 않고 멈춰요.']
    box.appendChild(el('p', { class: 'deploy-lead' + (fail ? ' bad' : ''), 'data-deploy-lead': lead[0], text: lead[1] }))
    const ol = el('ol', { class: 'deploy-list' })
    d.items.forEach((x) => {
      ol.appendChild(el('li', { 'data-deploy-kind': x.kind, 'data-deploy-state': x.state }, [
        el('span', { class: 'dp-kind', text: DEPLOY_KIND_KO[x.kind] || x.kind }),
        el('span', { class: 'dp-target mono', text: x.target }),
        el('span', { class: 'pill dp-phase ' + x.phase, text: x.phase === 'pre' ? '병합 전' : '병합 뒤' }),
        el('span', { class: 'pill dp-state ' + x.state, text: DEPLOY_STATE_KO[x.state] || x.state }),
        x.note ? el('span', { class: 'dp-note', text: x.note }) : null,
      ]))
    })
    box.appendChild(ol)
    return box
  }
  // (v1.8) 추가 연구 · 기술 검증 — design 검토부터 끝나기 전까지 아키텍트 · PO 가 요청(우려 · 질문 글 필수 · 첨부는 새 요청과 같은 방식).
  // 보내면 research 사건 → 수집기가 record.md 「## 연구」에 요청 줄 · 작업자가 tech-spike 로 조사해 research/ 에 보고서(문서 탭 「연구 · …」).
  const RS_STAGES = ['design 검토', '구현 중', '검수 대기', '병합 실패', '스펙 반영 대기']
  const RS_ROLES = ['architect', 'po']
  function researchWhy(c) {
    if (!c) return '보드에 없는 change 예요'
    if (!canSend()) return S.preview ? '미리 보기에서는 보내지 않아요 — 배포판에서 로그인하면 보낼 수 있어요.' : '이 화면에서는 보낼 수 없어요.'
    if (kindWhy('research')) return kindWhy('research')
    if (!contractAtLeast('1.8')) return '시트의 약속 판이 1.8 보다 낮아요 — 수집기를 새 판으로 올린 뒤에 보낼 수 있어요.'
    if (!RS_STAGES.includes(c.stage)) return 'design 검토부터 끝나기 전까지만 요청할 수 있어요(지금 ' + c.stage + ').'
    if (S.write === false) return '시트 「받은 사건」에 쓸 수 있는 사람(지금은 시트 소유자)만 보낼 수 있어요.'
    if (!can(RS_ROLES)) return '아키텍트 · PO 만 요청할 수 있어요 — 역할은 시트 주인이 「역할」 탭에 넣어요.'
    return ''
  }
  function researchBox(c) {
    const box = el('div', { class: 'rs-box', 'data-rs-box': c.key })
    fillResearch(box, c)
    return box
  }
  function fillResearch(box, c) {
    clear(box)
    const r = c.research
    const evs = eventsOf(c.key).filter((e) => e.kind === 'research')
    const pend = evs.filter((e) => evStatus(e) === 'pending').pop()
    const last = evs[evs.length - 1]
    if (r) {
      const tail = r.state === '요청됨' ? ' — 작업자가 tech-spike 로 조사를 시작해요'
        : r.state === '진행 중' ? ' — 웹 · 오픈소스 · 딥리서치 · 반대 의견 · 작은 프로토타입으로 확인하는 중'
          : ' — 문서 탭 「연구 · …」에서 보고서를 봐요'
      box.appendChild(el('p', { class: 'rs-line', 'data-rs-state': r.state }, [researchPill(c), (r.name ? r.name + ' · ' : '') + (r.at || '') + tail]))
    } else box.appendChild(el('p', { class: 'rs-line faint', 'data-rs-state': 'none', text: '설계가 마음에 들지 않거나 「정말 되나?」 싶으면 우려 · 질문을 적어 보내요 — 작업자가 조사 · 작은 프로토타입 · 벤치마크로 확인해 「가능 · 조건부 가능 · 불가」로 답해요.' }))
    if (pend) {
      box.appendChild(el('p', { class: 'act-note', 'data-rs-pending': '1', text: '처리 중 — 수집기가 1분 안에 작업자에게 전해요.' }))
      return
    }
    if (!RS_STAGES.includes(c.stage)) return
    const why = researchWhy(c)
    if (why) box.appendChild(el('p', { class: 'act-note', 'data-rs-why': S.preview ? 'preview' : !contractAtLeast('1.8') ? 'contract' : S.write === false ? 'write' : 'role', text: why }))
    else box.appendChild(el('button', { type: 'button', class: 'btn', 'data-research-btn': c.key, onclick: (e) => openResearch(c, e.currentTarget) }, '추가 연구 · 기술 검증 요청'))
    if (last && evStatus(last) === 'bad') box.appendChild(el('p', { class: 'act-msg bad', role: 'status', text: '연구 요청을 받지 않았어요 — ' + last.result }))
    else if (last && evStatus(last) === 'ok' && isFinite(last.doneAt) && Date.now() - last.doneAt < EV_SHOW_MS) box.appendChild(el('p', { class: 'act-msg', role: 'status', text: last.result }))
  }
  // (v1.10) 영상 만들기 — 영상이 아직 없는 change(구현 중부터 끝나기 전까지)에 단추. 보내면 video 사건 → 수집기가 record.md
  // 「## 영상 요청」에 요청 줄 · 작업자가 시험 화면을 찍고 데모 · 구현 설명 영상을 만들어 「## 영상」에 링크(→ 이 자리가 썸네일로 바뀜).
  const VIDEO_STAGES = ['구현 중', '검수 대기', '병합 실패', '스펙 반영 대기']
  function videoVisible(c) { return !!c && (VIDEO_STAGES.includes(c.stage) || !!c.videoReq) && contractAtLeast('1.10') }
  function videoWhy(c) {
    if (!c) return '보드에 없는 change 예요'
    if (!VIDEO_STAGES.includes(c.stage)) return '구현 중부터 끝나기 전까지만 요청할 수 있어요(지금 ' + c.stage + ').'
    return sendWhy(ROLES, 'video')
  }
  function videoBox(c) {
    const box = el('div', { class: 'vr-box', 'data-vr-box': c.key })
    fillVideo(box, c)
    return box
  }
  function fillVideo(box, c) {
    clear(box)
    const r = c.videoReq
    const evs = eventsOf(c.key).filter((e) => e.kind === 'video')
    const pend = evs.filter((e) => evStatus(e) === 'pending').pop()
    const last = evs[evs.length - 1]
    if (r) {
      const tail = r.state === '요청됨' ? ' — 작업자가 곧 시험 화면 녹화를 시작해요'
        : r.state === '만드는 중' ? ' — 시험 화면 사진 · 데모 영상 · 구현 설명 영상을 만드는 중(다 되면 여기에 썸네일로 채워져요)'
          : ' — 다시 요청할 수 있어요'
      box.appendChild(el('p', { class: 'vr-line', 'data-vr-state': r.state }, [vidPill(c), (r.at || '') + (r.note ? ' · ' + r.note : '') + tail]))
    } else box.appendChild(el('p', { class: 'vr-line faint', 'data-vr-state': 'none', text: '아직 영상이 없어요. 「영상 만들기」를 누르면 작업자가 시험을 돌리며 화면을 찍고, 데모 영상과 구현 설명 영상을 만들어 이 자리에 채워요.' }))
    if (pend) {
      box.appendChild(el('p', { class: 'act-note', 'data-vr-pending': '1', text: '처리 중 — 수집기가 1분 안에 작업자에게 전해요.' }))
      return
    }
    if (r && r.state !== '못 만듦') return
    if (!VIDEO_STAGES.includes(c.stage)) return
    const why = videoWhy(c)
    if (why) box.appendChild(el('p', { class: 'act-note', 'data-vr-why': S.preview ? 'preview' : S.write === false ? 'write' : 'role', text: why }))
    else box.appendChild(el('button', { type: 'button', class: 'btn', 'data-video-btn': c.key, disabled: S.sending[c.key] ? '' : null, onclick: () => askVideo(c) }, r ? '영상 다시 만들기' : '영상 만들기'))
    if (last && evStatus(last) === 'bad') box.appendChild(el('p', { class: 'act-msg bad', role: 'status', text: '영상 만들기를 받지 않았어요 — ' + last.result }))
    else if (last && evStatus(last) === 'ok' && isFinite(last.doneAt) && Date.now() - last.doneAt < EV_SHOW_MS) box.appendChild(el('p', { class: 'act-msg', role: 'status', text: last.result }))
  }
  function askVideo(c) {
    if (videoWhy(c) || S.sending[c.key]) return
    confirmBox({ title: '영상 만들기', ok: '영상 만들기 보내기', input: '덧붙일 말(선택 — 보여 줄 장면 · 휴대폰 화면 등)',
      body: [el('b', { text: c.key }), ' 의 시험을 돌리며 화면을 찍고, 데모 영상과 구현 설명 영상(유튜브 일부 공개)을 만들어 「영상」에 채워요. 보통 한두 시간 걸려요.'] })
      .then((x) => { if (x) send(c, 'video', x.text) })
  }
  function infoKv(c) {
    const dl = el('dl', { class: 'kv info-kv' })
    const put = (k, v) => { if (v == null || v === '') return; dl.appendChild(el('dt', { text: k })); dl.appendChild(el('dd', null, v)) }
    const gh = /^[\w.-]+\/[\w.-]+$/.test(c.repo) ? 'https://github.com/' + c.repo : ''
    put('저장소', gh ? el('a', { class: 'lnk', href: gh, target: '_blank', rel: 'noopener noreferrer', text: c.repo }) : c.repo || c.repoShort)
    put('change', [el('span', { class: 'mono', text: c.name })])
    if (statsOn()) { // (v1.13) 유형 · 요청자 · 재작업(회차마다 — 언제 · 갈래 · 누가)
      const e = statOf(c.key)
      put('유형', c.type ? [typePill(c), e && e.typeFrom ? el('span', { class: 'faint small', text: e.typeFrom + '에서' }) : null] : el('span', { class: 'faint', text: '없음' }))
      if (c.requester) put('요청자', c.requester + (e && e.via ? ' · ' + e.via : ''))
      const rs = roundsOf(c)
      put('재작업', rs.length ? el('ul', { class: 'rw-rounds' }, rs.map((r) => el('li', { 'data-round': r.kind, 'data-round-root': r.root || null,
        title: r.root ? '사슬의 뿌리 ' + r.root + ' 에서 세요(여기서는 보이기만)' : null }, roundText(r)))) : el('span', { class: 'faint', text: c.rework > 0 ? c.rework + '번' : '없음' }))
    }
    put('단계', [stageOf(colOf(c)).name + ' — ', el('span', { class: 'd-stage-desc', text: stageDesc(c) })])
    put('만든 때', c.createdDay ? fmtDay(c.createdAt) + ' · ' + relDay(c.createdAt) : fmtFull(c.createdAt) + ' · ' + rel(c.createdAt))
    put('바뀐 때', fmtFull(c.updatedAt) + ' · ' + rel(c.updatedAt))
    put('작업 트리', c.worktree ? [el('span', { class: 'mono', text: c.worktree }), copyBtn(c.worktree, '작업 트리 경로')] : el('span', { class: 'faint', text: '없음(PR 브랜치 · main 에서 읽음)' }))
    if (c.branch) put('브랜치', [el('span', { class: 'mono', text: c.branch }), copyBtn(c.branch, '브랜치 이름')])
    if (c.cleanup) { // (v1.8.1) 버리거나 끝나서 지운 작업 트리 · 가지 — 보관본은 이 컴퓨터에 14일
      const x = c.cleanup
      put('작업 트리 정리', [el('span', { class: 'cl-text' + (x.state === 'kept' ? ' wait' : ''), 'data-cleanup-text': x.state, text: x.text }),
        x.state === 'kept' ? el('span', { class: 'faint small cl-hint', text: KEPT_HINT }) : null,
        x.backup ? el('span', { class: 'mono cl-backup', text: x.backup }) : null,
        x.state !== 'kept' && !x.gone ? copyBtn('python3 tools/restore-dropped.py ' + c.key, '되살리는 명령') : null])
    }
    if (c.worktree) {
      put('로컬 상태', [c.dirty > 0 ? el('span', { class: 'pill dirty', text: '미커밋 ' + c.dirty + '개 파일' }) : el('span', { class: 'faint', text: '미커밋 없음' }),
        c.ahead > 0 ? el('span', { class: 'pill', text: '안 올린 커밋 ' + c.ahead + '개' }) : null,
        c.dirtyAll > (c.dirty || 0) ? el('span', { class: 'faint small', 'data-dirty-all': c.dirtyAll, text: '작업 트리 전체 미커밋 ' + c.dirtyAll + '개' }) : null])
    }
    if (c.sources.length) put('찾은 곳', c.sources.map((x) => el('span', { class: 'pill', text: SOURCE_KO[x] || x })))
    if (c.pr && c.pr.number) {
      put('PR', [c.pr.url ? el('a', { class: 'lnk', href: c.pr.url, target: '_blank', rel: 'noopener noreferrer', 'data-pr-link': c.pr.number, text: '#' + c.pr.number + ' 열기' }) : '#' + c.pr.number,
        el('span', { class: c.pr.conflict ? 'pill bad' : c.pr.state === 'MERGED' ? 'pill good' : c.pr.draft ? 'pill draft' : 'pill wait', text: prLabel(c.pr) })])
      put('CI', el('span', { class: 'pill ' + (c.pr.ci === 'SUCCESS' ? 'good' : c.pr.ci === 'FAILURE' ? 'bad' : c.pr.ci === 'PENDING' ? 'dirty' : ''), 'data-ci': c.pr.ci || 'none', 'data-ci-note': c.pr.ciNote || null, text: ciText(c.pr) }))
      if (isFinite(c.pr.mergedAt)) put('병합된 때', fmtFull(c.pr.mergedAt))
    } else put('PR', el('span', { class: 'faint', text: '없음' }))
    put('진행', c.tasks ? [meter(c.tasks), el('span', { class: 'faint small', text: 'tasks.md 체크 ' + c.tasks[0] + ' / ' + c.tasks[1] })] : el('span', { class: 'faint', text: 'tasks.md 없음' }))
    if (c.docsFlags) {
      const f = c.docsFlags
      const names = [f.proposal && 'proposal', f.design && 'design'].concat((f.specs || []).map((s) => 'spec · ' + s), [f.tasks && 'tasks', f.record && 'record']).filter(Boolean)
      put('문서', names.length ? names.map((n) => el('span', { class: 'pill', text: n })) : el('span', { class: 'faint', text: '없음' }))
    } else if (c.docsText) put('문서', c.docsText.split(/\s+·\s+/).filter(Boolean).map((n) => el('span', { class: 'pill', text: n })))
    if (isFinite(c.archivedAt)) put('archive', fmtFull(c.archivedAt))
    return dl
  }
  /* ── 출처 · 산출물 링크: 요청의 첨부(드라이브 파일 · 첨부 폴더) · record.md 의 PR · 영상 · (종료) 본 스펙 ──
     요청 글(「변경」의 요청 칸)로 먼저 그리고, 문서(proposal · record — 「문서」 탭)를 읽으면 채운다. 링크는 http(s) 만. */
  const MD_LINK = /\[([^\]]+)\]\(\s*<?(https?:\/\/[^)\s>]+)>?(?:\s+"[^"]*")?\s*\)/g
  const BARE_URL = /https?:\/\/[^\s<>"'`)\]|]*[^\s<>"'`)\]|.,;:!?」』]/g
  const trimCtx = (t) => t.replace(/^\s*(?:[-*+>]|\d+[.)])\s+/, '').replace(/[\s:：·(（\-–—]+$/, '').replace(/^[\s:：·)）\-–—]+/, '').trim()
  // 한 줄의 링크들 — 표 줄은 링크 없는 첫 칸이 이름, 나머지는 「 · 」로 나눈 조각마다 링크 앞 글이 이름
  function lineLinks(line) {
    const t = String(line).trim()
    const out = []
    if (/^\|.*\|$/.test(t)) {
      const cells = t.slice(1, -1).split('|').map((x) => x.trim())
      const name = cells.find((x) => x && !/https?:\/\//.test(x) && !/^:?-{3,}:?$/.test(x)) || ''
      cells.forEach((x) => segLinks(x).forEach((l) => out.push({ url: l.url, text: l.text, ctx: name })))
      return out
    }
    t.replace(/^\s*(?:[-*+>]|\d+[.)])\s+/, '').split(/\s+·\s+/).forEach((seg) => segLinks(seg).forEach((l) => out.push(l)))
    return out
  }
  function segLinks(seg) {
    const found = []
    seg.replace(MD_LINK, (m, text, url, at) => { found.push({ at, end: at + m.length, url, text: text.trim() }); return m })
    seg.replace(BARE_URL, (url, at) => { if (!found.some((f) => at >= f.at && at < f.end)) found.push({ at, end: at + url.length, url, text: '' }); return url })
    found.sort((a, b) => a.at - b.at)
    return found.map((f, i) => ({ url: f.url, text: f.text, ctx: trimCtx(seg.slice(i ? found[i - 1].end : 0, f.at).replace(MD_LINK, '')) }))
  }
  function mdSection(body, name) {
    const lines = String(body || '').split('\n')
    const i = lines.findIndex((l) => new RegExp('^##\\s+' + name + '\\s*$').test(l.trim()))
    if (i < 0) return ''
    const j = lines.findIndex((l, k) => k > i && /^#{1,2}\s/.test(l))
    return lines.slice(i + 1, j < 0 ? lines.length : j).join('\n')
  }
  // 요청의 첨부: 드라이브 · 문서 주소는 모두, 그 밖의 주소는 「첨부」로 시작하는 줄에서. 폴더 주소 · 「첨부 폴더」 조각은 폴더
  function attachments(text) {
    const out = []
    String(text || '').split('\n').forEach((line) => {
      const head = trimCtx(line.replace(/^\s*>\s*/, ''))
      lineLinks(line).forEach((l) => {
        let host = ''
        try { host = new URL(l.url).hostname } catch (e) { return }
        const drive = /(^|\.)(drive|docs)\.google\.com$/.test(host)
        if (!drive && !/^첨부/.test(head)) return
        const folder = /\/folders\//.test(l.url) || /^첨부\s*폴더/.test(l.ctx)
        if (!out.some((x) => x.url === l.url)) out.push({ kind: folder ? 'folder' : 'file', url: l.url, label: l.text || (folder ? '첨부 폴더' : l.ctx && !/^첨부$/.test(l.ctx) ? l.ctx : '첨부 파일'), host })
      })
    })
    return out
  }
  // record.md 의 PR · 유튜브 링크(이름은 링크 앞 글 · 표의 첫 칸)
  // (12-08) 다시 찍어 밀려난 영상: 링크 앞 글(괄호 안 제외)이나 그 줄의 제목에 이 말 — 수집기 textutil.OLD_VIDEO_MARKS 와 같음
  const OLD_VIDEO_MARKS = ['이전 버전', '이전 판', '이전 영상', '예전']
  function stripParens(s) {
    let out = '', depth = 0
    for (const ch of String(s)) { if (ch === '(' || ch === '（') depth++; else if ((ch === ')' || ch === '）') && depth) depth--; else if (!depth) out += ch }
    return out
  }
  const hasOldMark = (s) => OLD_VIDEO_MARKS.some((m) => s.includes(m))
  function recordLinks(body) {
    const prs = [], videos = []
    let heading = ''
    String(body || '').split('\n').forEach((line) => {
      const h = /^\s{0,3}#{1,6}\s+(.*)$/.exec(line)
      if (h) { heading = stripParens(h[1]); return }
      lineLinks(line).forEach((l) => {
        const pm = /^https:\/\/github\.com\/([\w.-]+)\/([\w.-]+)\/pull\/(\d+)/.exec(l.url)
        if (pm) { if (!prs.some((x) => x.url === pm[0])) prs.push({ url: pm[0], repo: pm[1] + '/' + pm[2], number: +pm[3], label: l.text && !/^#?\d+$/.test(l.text) && !/^https?:/.test(l.text) ? l.text : l.ctx }); return }
        const ym = YT.exec(l.url)
        if (!ym) return
        const at = line.indexOf(l.url)
        const before = stripParens(at < 0 ? '' : line.slice(0, at))
        const old = hasOldMark(heading) || hasOldMark(before)
        // 이전 판은 「이전 버전 · 데모|설명」 — 링크 앞에서 가장 가까운 이름(수집기 _last_kind 와 같은 규칙)
        const kind = before.lastIndexOf('설명') > before.lastIndexOf('데모') ? '설명' : before.includes('데모') ? '데모' : '영상'
        const label = old ? '이전 버전 · ' + kind : l.text && !/^https?:/.test(l.text) ? l.text : l.ctx
        const seen = videos.find((x) => x.id === ym[1])
        if (seen) { if (seen.old && !old) Object.assign(seen, { old: false, label }) ; return }
        videos.push({ url: ytWatch(ym[1]), id: ym[1], label, old })
      })
    })
    videos.sort((a, b) => a.old - b.old)
    return { prs, videos }
  }
  function specCaps(c) {
    if (c.docsFlags && Array.isArray(c.docsFlags.specs)) return c.docsFlags.specs.map(str).filter(Boolean)
    const m = /specs\(([^)]*)\)/.exec(c.docsText || '')
    return m ? m[1].split(',').map(str).filter(Boolean) : []
  }
  function provLink(kind, url, label, sub) {
    return el('a', { class: 'prov-link', href: url, target: '_blank', rel: 'noopener noreferrer', 'data-prov': kind, title: url }, [
      el('span', { class: 'prov-kind', text: { file: '파일', folder: '폴더', pr: 'PR', video: '영상', spec: '스펙' }[kind] }),
      el('span', { class: 'prov-label', text: label }), sub ? el('span', { class: 'prov-sub', text: sub }) : null])
  }
  function provBox(c) {
    const box = el('div', { class: 'prov', 'data-prov-key': c.key })
    const fill = (docs, settled) => {
      clear(box)
      const prop = docs && docs.find((d) => d.base === 'proposal')
      const rec = docs && docs.find((d) => d.base === 'record')
      const att = attachments([c.request, prop ? mdSection(prop.body, '요청') : ''].join('\n'))
      const r = rec ? recordLinks(rec.body) : { prs: [], videos: [] }
      const gh = /^[\w.-]+\/[\w.-]+$/.test(c.repo) ? c.repo : ''
      const caps = c.stage === '종료' && gh ? specCaps(c) : []
      const dl = el('dl', { class: 'kv prov-kv' })
      const put = (k, v) => { dl.appendChild(el('dt', { text: k })); dl.appendChild(el('dd', null, v)) }
      const [pics, rest] = splitPics(att.map((a) => ({ ...a, name: a.label })))
      if (pics.length) put('요청 그림', picRow(pics, 'att:' + c.key, 'is-sm'))
      if (rest.length) put('요청 첨부', rest.map((a) => provLink(a.kind, a.url, a.label, /(^|\.)(drive|docs)\.google\.com$/.test(a.host) ? '구글 드라이브' : a.host)))
      if (r.prs.length) put('PR(기록)', r.prs.map((p) => provLink('pr', p.url, (p.repo === c.repo ? '' : p.repo.split('/')[1] + ' ') + '#' + p.number, p.label && p.label !== 'PR' ? p.label : '')))
      if (r.videos.length) put('영상(기록)', r.videos.map((v) => provLink('video', v.url, v.label || '영상', '유튜브')))
      if (caps.length) put('본 스펙', caps.map((cap) => provLink('spec', 'https://github.com/' + gh + '/blob/HEAD/openspec/specs/' + encodeURIComponent(cap) + '/spec.md', cap, 'openspec/specs')))
      if (dl.children.length) box.appendChild(dl)
      else box.appendChild(el('p', { class: 'faint small', text: settled ? '요청 첨부 · 기록(record.md)의 PR · 영상 링크가 없어요.' : '문서를 읽는 중…' }))
    }
    fill(null, !(SRC && SRC.docs))
    if (SRC && SRC.docs) loadDocs(c).then((docs) => fill(docs, true), () => fill(null, true))
    return box
  }

  /* ── 검수 · 피드백: 「받은 사건」에 한 줄(시각 · 누가 · key · 종류 · 글)을 덧붙인다. 처리는 수집기가 하고 결과를 그 줄 뒤 두 칸에 쓴다 ── */
  function canSend() { return !S.preview && !!(SRC && SRC.send) }
  // Accept 를 받을 수 있는 때(약속 v1.2 의 확인 걸음을 미리): 검수 대기 · 보류 아님 · 진행 중인 accept 없음 ·
  // 열린 PR 이면 초안 아님 · 충돌 없음 · 지금 head 를 앎(검수한 그 커밋만 병합하도록 head=<sha> 를 실어 보낸다).
  // PR 없는 검수 대기(원격 없는 저장소 · 코드 없는 change)는 head 없이 보낸다 — 수집기가 로컬 archive · 병합
  function acceptWhy(c) {
    if (kindWhy('accept')) return kindWhy('accept')
    const w = waitsOf(c)[0] // (v1.30)
    if (w) return '대기 중이에요 — ' + waitPhrase(w) + '(까닭: ' + w.why + '). 조건이 이뤄지거나 ' + (EMBED ? '대시보드의' : '위') + ' 「기다림」에서 풀면 열려요'
    // (v1.3) Accept 는 「검수 대기」에서만 — 수집기도 다른 단계의 Accept 는 「거절: 아직 검수 대기가 아님(…)」으로 닫는다
    // (v1.11) 「병합 실패」(열린 PR)에서도 받는다 — 검수 끝 · 풀리면(main 합치기 · CI) 수집기가 다시 검수하지 않고 이어서 병합
    const blockedOk = c.stage === '병합 실패' && acceptWhileBlocked()
    if (c.stage === '병합 실패' && !blockedOk) return '충돌 · CI 실패를 먼저 풀어야 병합할 수 있어요'
    if (blockedOk && !(c.pr && c.pr.number && c.pr.state === 'OPEN')) return '열린 PR 이 없어요'
    // (v1.5) 문서 검토 단계 · 구현 중
    if (surveying(c)) return (surveyFailed(c) ? '앞선 설계를 조사하지 못했어요 — 작업자가 다시 조사하거나 까닭을 적으면 spec 검토로 올라와요' : '앞선 설계를 조사하는 중이에요 — 끝나면 spec 검토로 올라와요') + '. Accept 는 구현이 끝나 검수 대기가 되면 열려요'
    if (c.stage === '접수') return '아직 접수 단계예요 — 작업자가 proposal 을 채우면 PO 가 「문서 승인」에서 승인해요. Accept 는 구현이 끝나 검수 대기가 되면 열려요'
    if (isReviewStage(c.stage)) return c.stage + ' 중이에요 — 위 「문서 승인」에서 문서를 승인하고, Accept 는 구현이 끝나 검수 대기가 되면 열려요'
    if (c.stage === IMPL) {
      const rej = rejectedDocs(c)
      if (rej.length) return rej.join(' · ') + ' 이(가) 거절돼 작업자가 고치는 중이에요 — 고친 문서를 다시 승인하고 검수 요청이 오면 열려요'
      if (reworking(c)) return '피드백을 받아 고치는 중이에요(' + fmtFull(c.returned) + ' 피드백) — 작업자가 고친 뒤 다시 검수를 요청하면 Accept 를 누를 수 있어요'
      return c.pr && c.pr.state === 'OPEN' && c.pr.draft ? 'PR 이 아직 초안이에요(구현 중) — 검수 대기가 되면 열려요'
        : '아직 구현 중이에요 — 작업자가 검수 요청을 하면 검수 대기가 되고 그때 열려요. 문서 승인은 「문서 승인」에서'
    }
    if (c.stage !== '검수 대기' && !blockedOk) return '검수 대기에서만 보낼 수 있어요(지금: ' + stageOf(c.stage).name + ')'
    if (c.deploy && c.deploy.error) return 'deploy.json 꼴이 틀려요(' + c.deploy.error + ') — 작업자가 고치면 열려요' // (v1.6)
    if (isHeld(c) && !(c.stage === REVIEW && heldAccept())) return '보류 중이에요 — 먼저 보류를 풀어 주세요' // (v1.41) 판단 보류는 수집기가 보류를 풀고 이어서
    if (acceptBusy(c)) return '보낸 Accept 를 처리하는 중이에요'
    const pr = c.pr
    if (pr && pr.number && pr.state === 'OPEN') {
      if (pr.draft) return 'PR 이 초안이에요'
      if (pr.conflict && !acceptWhileBlocked()) return 'PR 이 충돌해요'
      if (!pr.head) return 'PR 의 지금 커밋(head)을 아직 몰라요 — 수집기가 5분 안에 시트에 적어요'
    } else if (pr && pr.number && pr.state === 'MERGED') return 'PR 이 이미 병합됐어요'
    return ''
  }
  const acceptPr = (c) => (c.pr && c.pr.number && c.pr.state === 'OPEN' && c.pr.head ? c.pr : null)
  const acceptWhileBlocked = () => contractAtLeast('1.11') // (v1.11)
  // (v1.11) 충돌 · CI 실패 중의 Accept — 확인 창에 「바로 병합하지 않고 기다림」을 말한다
  const blockedNow = (c) => c.stage === '병합 실패' || !!(c.pr && c.pr.conflict)
  const SHEET_ROW = LOCAL ? '이 컴퓨터의 사건 장부' : '시트 「받은 사건」'
  const FB_PLACEHOLDER = '무엇을 고치면 좋을지 적어 주세요 — 그 change 의 작업자에게 그대로 전해져요.'
  const FB_INPUT = '무엇을 고칠지 꼭 적어 주세요 — 작업자에게 그대로 전해져요' // (v1.41) 카드의 「반려」
  const FB_PLACEHOLDER_END = '무엇을 고치면 좋을지 적어 주세요 — 끝난 change 라 이 글로 후속 change(재작업)를 만들어요.' // (v1.19)
  /* 구현 중 카드 아래 「멈춤」, 거기서 멈춘 판단 보류 카드 아래 「재생」(PO 만 · 확인 없이 — 되돌릴 수 있다). */
  function fillStopRow(row, c) {
    row.hidden = !canSend() || S.write === false || !can(PO_KINDS_ROLE) || pendingOf(c, 'drop')
    if (row.hidden) return
    const held = isHeld(c), kind = held ? 'unhold' : 'hold', busy = S.sending[c.key], m = S.actMsg[c.key], bad = m && m.bad && (m.kind === 'hold' || m.kind === 'unhold')
    row.classList.toggle('slim', !held && !bad)
    add(row, [
      bad ? el('span', { class: 'kc-mk-lead bad', role: 'status', 'data-rv-lead': 'bad', text: m.text })
        : held ? el('span', { class: 'kc-mk-lead', 'data-rv-lead': 'stopped' }, ['작업을 멈춰 뒀어요', heldAgo(c)]) : null,
      el('div', { class: 'mk-acts' }, [el('button', { type: 'button', class: 'btn sm' + (held ? ' primary' : ''), 'data-rv-act': kind, disabled: !!busy || !!kindWhy(kind),
        title: kindWhy(kind) || (held ? HOLD_SUB.unhold : HOLD_SUB.hold), 'aria-label': IMPL_KO[kind] + ' — ' + (c.title || c.key), onclick: (e) => { e.stopPropagation(); act(c, kind) } }, busy === kind ? '보내는 중…' : IMPL_KO[kind])]),
    ])
  }
  const HOLD_SUB = { hold: '작업을 멈추고 판단 보류로 옮김', unhold: '구현 중으로 돌려 이어서 함' }
  const heldAgo = (c) => (isFinite(c.heldAt) ? el('span', { 'data-t': c.heldAt, 'data-pre': ' · ', title: fmtFull(c.heldAt), text: ' · ' + rel(c.heldAt) }) : null)
  /* (v1.41) 검수 대기 · 판단 보류 카드 아래 줄 — 카드를 열지 않고 Accept · 반려(종료 카드의 홍보 줄과 같은 자리 · 같은 모양).
     Accept 는 자세히의 Accept 와 같은 길(act — 닫힘 조건 · 확인 창), 반려는 피드백 보내기와 같은 사건. 처리되는 동안은 거둔다(테두리가 흐름). */
  function rvRow(c) { const row = el('div', { class: 'kc-mk kc-rv', 'data-rv-row': c.key }); fillRvRow(row, c); return row }
  function fillRvRow(row, c) {
    clear(row)
    if (c.stage === IMPL) { fillStopRow(row, c); return }
    row.classList.remove('slim')
    row.hidden = c.stage !== REVIEW || !canSend() || S.write === false || !can(ROLES) || acceptBusy(c) || pendingOf(c, 'feedback') || pendingOf(c, 'drop')
    if (row.hidden) return
    const busy = S.sending[c.key], po = can(PO_KINDS_ROLE), why = po ? kindWhy('accept') || acceptWhy(c) : '', m = S.actMsg[c.key], held = isHeld(c)
    const b = (kind, cls, label, dis) => el('button', { type: 'button', class: 'btn sm ' + cls, 'data-rv-act': kind, disabled: !!busy || dis || !!kindWhy(kind), title: (kind === 'accept' ? why : kindWhy(kind)) || null,
      onclick: (e) => { e.stopPropagation(); if (kind === 'accept') act(c, kind); else rejectWork(c) } }, busy === kind ? '보내는 중…' : label)
    add(row, [
      m && m.bad && ['accept', 'feedback', 'hold', 'unhold', 'drop'].includes(m.kind) ? el('span', { class: 'kc-mk-lead bad', role: 'status', 'data-rv-lead': 'bad', text: m.text })
        : why ? el('span', { class: 'kc-mk-lead', 'data-rv-lead': 'why', title: why, text: 'Accept 할 수 없어요 — ' + why })
        : held ? el('span', { class: 'kc-mk-lead', 'data-rv-lead': 'held' }, ['판단을 미뤄 뒀어요', heldAgo(c)])
        : el('span', { class: 'kc-mk-lead', 'data-rv-lead': 'ask', text: '검수를 마쳤나요?' }),
      el('div', { class: 'mk-acts' }, [po ? b('accept', 'primary', 'Accept', !!why) : null, b('feedback', '', fbNever() ? '의견' : '반려', false), po ? moreBtn(c, !!busy) : null]),
    ])
  }
  /* 카드의 「…」 — 보류(판단 보류면 보류 풀기) · 버림. 자세히의 단추와 같은 길(act). PO 에게만 보인다.
     메뉴는 body 에 띄운다: 열이 잘라내지 않고, 1분마다 카드를 다시 그려도 그대로 있다. */
  let closeMore = null
  function moreBtn(c, dis) {
    return el('button', { type: 'button', class: 'btn sm rv-more', 'data-rv-more': c.key, 'aria-haspopup': 'menu', 'aria-expanded': 'false', 'aria-label': '더 보기 — 보류 · 버림', title: '보류 · 버림', disabled: dis,
      onclick: (e) => { e.stopPropagation(); openMore(c.key, e.currentTarget) } }, '…')
  }
  function openMore(key, opener) {
    const again = closeMore && closeMore.key === key
    if (closeMore) closeMore()
    const c = findChange(key)
    if (again || !c) return
    const item = (kind, label, sub) => el('button', { type: 'button', role: 'menuitem', class: 'rv-item' + (kind === 'drop' ? ' danger' : ''), 'data-rv-act': kind, disabled: !!kindWhy(kind) || pendingOf(c, kind), title: kindWhy(kind) || null,
      onclick: (e) => { e.stopPropagation(); shut(true); act(c, kind) } }, [el('b', { text: label }), el('span', { text: sub })])
    const menu = el('div', { class: 'rv-menu', role: 'menu', 'aria-label': (c.title || c.key) + ' — 더 보기', 'data-rv-menu': key }, [
      isHeld(c) ? item('unhold', '보류 풀기', '검수 대기로 되돌림') : item('hold', '보류', '판단 보류로 옮겨 둠'),
      item('drop', '버림', dropWipes() ? '병합 안 함 · PR 닫고 지움' : '병합 안 함 · PR 닫기'),
    ])
    const btnNow = () => document.querySelector('[data-rv-more="' + CSS.escape(key) + '"]') // 카드를 다시 그렸으면 새 단추
    const items = () => [...menu.querySelectorAll('button:not(:disabled)')]
    const outside = (e) => { if (!menu.contains(e.target) && !(btnNow() && btnNow().contains(e.target))) shut(false) }
    const away = (e) => { if (!menu.contains(e.target)) shut(false) }
    const keys = (e) => {
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); shut(true); return }
      if (e.key === 'Tab') { shut(true); return }
      const to = { ArrowDown: 1, ArrowUp: -1 }[e.key], all = items()
      if (!to || !all.length) return
      e.preventDefault()
      const at = all.indexOf(document.activeElement)
      all[at < 0 ? (to > 0 ? 0 : all.length - 1) : (at + to + all.length) % all.length].focus()
    }
    function shut(focus) {
      if (!menu.isConnected) return
      menu.remove(); closeMore = null
      document.removeEventListener('pointerdown', outside, true); document.removeEventListener('keydown', keys, true)
      window.removeEventListener('scroll', away, true); window.removeEventListener('resize', away)
      const b = btnNow()
      if (b) { b.setAttribute('aria-expanded', 'false'); if (focus) b.focus() }
    }
    document.body.appendChild(menu)
    const r = opener.getBoundingClientRect(), w = menu.offsetWidth, h = menu.offsetHeight, gap = 6
    menu.style.left = Math.max(8, Math.min(r.right - w, document.documentElement.clientWidth - w - 8)) + 'px'
    menu.style.top = Math.max(8, r.bottom + gap + h > window.innerHeight - 8 ? r.top - gap - h : r.bottom + gap) + 'px'
    opener.setAttribute('aria-expanded', 'true')
    document.addEventListener('pointerdown', outside, true); document.addEventListener('keydown', keys, true)
    window.addEventListener('scroll', away, true); window.addEventListener('resize', away)
    closeMore = () => shut(false); closeMore.key = key
    if (items()[0]) items()[0].focus({ preventScroll: true })
  }
  // 카드의 「반려」 — 무엇을 고칠지 글이 있어야 보낸다. 쓰던 글은 자세히의 글 칸과 한 벌(취소하거나 보내지 못해도 남는다)
  function rejectWork(c) {
    c = findChange(c.key) || c
    if (kindWhy('feedback') || !can(ROLES) || S.sending[c.key]) return
    const fb = S.fb[c.key] || (S.fb[c.key] = { open: false, text: '' })
    const slot = el('div'), word = () => (fbOfficial(fb) ? '반려 보내기' : '의견 보내기')
    fillLane(slot, fb, () => { const b = document.querySelector('.cf-wrap [data-confirm="ok"]'); if (b) b.textContent = word() })
    confirmBox({ title: fbNever() ? '의견 보내기' : '반려 — 다시 작업', ok: word(), extra: slot.firstChild ? slot : null, input: FB_INPUT, required: true, need: '무엇을 고칠지 적어야 보낼 수 있어요.', draft: fb, max: 4000,
      body: [el('b', { text: c.title || c.key }), fbNever() ? ' — 의견을 보내도 이 작업은 검수 대기 상태로 남아요.' : ' — 고칠 내용을 작업자에게 보내요. change 를 버리지는 않아요.' + (!isHeld(c) ? '' : heldAccept() && can(PO_KINDS_ROLE) ? ' 보류도 함께 풀려요.' : ' 보류는 그대로 남아요.')] })
      .then((r) => { if (r && r.text) send(c, 'feedback', TALK ? TALK.feedbackText(fb, r.text) : r.text, fbOfficial(fb) ? '' : '의견') })
  }
  // (v1.47) 이 사람이 고른 갈래로 보내면 공식 피드백인지 — 아니면 의견으로 간다(정하는 것은 수집기)
  const fbOfficial = (fb) => !TALK || TALK.route(fb && fb.lane || '').official
  const fbNever = () => !!TALK && !['spec', 'arch'].some((x) => TALK.route(x).official) // 어느 갈래도 정하지 못하는 역할(UI/UX)
  const FB_SEND = (c, fb) => (!fbOfficial(fb) ? '의견 보내기' : c.stage === REVIEW ? '반려 보내기' : '피드백 보내기')
  // 갈래 고르는 칸을 자리에 채운다 — 쓰던 글을 건드리지 않게, 바뀌었을 때만
  function fillLane(slot, fb, onPick) {
    const sig = JSON.stringify([myRoles(), S.info.contract, TALK && TALK.needOf('arch')])
    if (!TALK || slot._fb === fb && slot._sig === sig) return
    slot._fb = fb; slot._sig = sig
    add(clear(slot), TALK.feedbackLane(fb, onPick))
  }
  function actsBox(c) {
    const root = el('div', { class: 'acts', 'data-acts': c.key })
    const fb = S.fb[c.key] || (S.fb[c.key] = { open: false, text: '' })
    const ta = el('textarea', { 'aria-label': '피드백 글', maxlength: '4000', placeholder: FB_PLACEHOLDER })
    ta.value = fb.text
    ta.addEventListener('input', () => { fb.text = ta.value; const b = root.querySelector('[data-fb-send]'); if (b) b.disabled = !ta.value.trim() || !!S.sending[c.key] })
    ta.addEventListener('keydown', (e) => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey) && ta.value.trim()) { e.preventDefault(); sendFeedback(c, ta) } })
    const fbBox = el('div', { class: 'fb-box', 'data-fb': c.key, hidden: true }, [
      ta,
      el('div', { class: 'fb-lane' }), // (v1.47)
      el('div', { class: 'fb-foot' }, [
        el('span', { class: 'faint', text: SHEET_ROW + '에 한 줄로 남아요(⌘/Ctrl + Enter 로 보내기).' }),
        el('button', { type: 'button', class: 'btn sm', onclick: () => { fb.open = false; fillActs(root, findChange(c.key) || c) } }, '접기'),
        el('button', { type: 'button', class: 'btn sm primary', 'data-fb-send': '1', onclick: () => sendFeedback(c, ta) }, FB_SEND(c, fb)),
      ]),
    ])
    add(root, [el('div', { class: 'acts-top' }), fbBox, TALK ? TALK.cardBox(c) : null, cqBox(c), el('p', { class: 'act-msg', role: 'status', 'aria-live': 'polite' }), el('ol', { class: 'ev-list', 'aria-label': '이 change 에 보낸 사건' })])
    fillActs(root, c)
    return root
  }
  // 단추 · 알림 · 지난 사건만 다시 그린다(피드백 글 칸은 그대로 — 1분마다 읽어도 쓰던 글 · 커서가 흔들리지 않게)
  function fillActs(root, c) {
    const key = c.key
    const st = stageOf(c.stage)
    const top = clear(root.querySelector('.acts-top'))
    const fbBox = root.querySelector('.fb-box')
    const fb = S.fb[key] || (S.fb[key] = { open: false, text: '' })
    const busy = S.sending[key] || ''
    const endFb = st.end && endFeedback() // (v1.19) 끝난(종료 · 버림) change — 피드백만, 후속 change(재작업)로 이어 감
    let open = false
    const btn = (kind, cls, label, sub, dis, title) => el('button', { type: 'button', class: 'btn ' + cls, 'data-act': kind, disabled: !!(busy || dis || kindWhy(kind)), title: kindWhy(kind) || title || null,
      'aria-expanded': kind === 'feedback' ? String(!!fb.open) : null, onclick: () => act(c, kind) },
      [el('b', { text: busy === kind ? '보내는 중…' : label }), sub ? el('span', { class: 'act-sub', text: sub }) : null])
    const whoLine = () => {
      const me = S.me || (SRC && SRC.me && SRC.me())
      return el('p', { class: 'act-who', text: '누르면 ' + SHEET_ROW + '에 한 줄을 덧붙이고(보내는 사람 ' + (me && (LOCAL ? me.name : me.email) || '로그인한 계정') + '), 수집기가 1분 안에 처리해 결과를 여기에 보여 줘요.' +
        (S.write == null ? ' 처음 보낼 때 시트 편집 권한을 한 번 물어요.' : '') })
    }
    fbBox.querySelector('textarea').placeholder = endFb ? FB_PLACEHOLDER_END : FB_PLACEHOLDER
    if (!canSend()) {
      top.appendChild(el('p', { class: 'act-note', 'data-write': 'preview', text: S.preview ? '미리 보기에서는 보내지 않아요 — 배포판에서 로그인하면 Accept · 피드백 · 보류 · 버림을 보낼 수 있어요.' : '이 화면에서는 보낼 수 없어요.' }))
    } else if (LOCAL && S.write === false) { // (v1.33) 이름 붙은 현장 키 · 읽기만 연 외부 접속 — 결정 단추 없음
      top.appendChild(el('p', { class: 'act-note', 'data-write': 'no', text: kindWhy('feedback') + '.' }))
    } else if (S.write === false) {
      top.appendChild(el('p', { class: 'act-note', 'data-write': 'no' }, [el('b', { text: '소유자만' }), ' — Accept · 피드백 · 보류 · 버림은 시트 「받은 사건」에 쓸 수 있는 사람(지금은 시트 소유자)만 보낼 수 있어요. 보는 것은 그대로 됩니다.']))
    } else if ((!st.end || endFb) && !can(ROLES)) {
      // (v1.3) 「역할」 탭에 없는 사람 — 보기만
      top.appendChild(el('p', { class: 'act-note', 'data-role': 'none' }, [el('b', { text: '역할 없음' }), S.talk && S.talk.on ? ' — 검수 · 승인은 시트 「역할」 탭에 있는 사람만 할 수 있어요. 의견은 아래에 누구나 남길 수 있어요.' : ' — 검수 · 피드백 · 승인은 시트 「역할」 탭에 있는 사람(PO · UI/UX · 아키텍트)만 보낼 수 있어요. 역할은 시트 주인이 넣어요. 보는 것은 그대로 됩니다.']))
    } else if (endFb) {
      // (v1.19) 끝난 change — Accept · 보류 · 버림은 없고 피드백만. 수집기는 이 change 를 다시 열지 않고 오케스트레이터가 후속 change 를 만든다
      top.appendChild(el('p', { class: 'act-note', 'data-ended': c.stage }, [el('b', { text: '끝난 change(' + c.stage + ')' }),
        ' — 피드백을 보내면 이 change 를 고치는 후속 change(재작업)로 이어 가요. 이 change 를 다시 열지는 않아요.']))
      top.appendChild(el('div', { class: 'act-row' }, [btn('feedback', fb.open ? 'on' : '', fbNever() ? '의견 보내기' : '피드백 보내기', fbNever() ? '승인되면 후속 change 생성' : '후속 change(재작업)로', false)]))
      top.appendChild(whoLine())
      open = fb.open
    } else if (!st.end) {
      const held = isHeld(c)
      const why = acceptWhy(c)
      const po = can(PO_KINDS_ROLE)
      const rv = c.stage === REVIEW, impl = c.stage === IMPL // (v1.41) · 구현 중은 「멈춤」 · 「재생」
      const stopped = impl && held
      const poTitle = 'PO 만 보낼 수 있어요'
      top.appendChild(el('div', { class: 'act-row' }, [
        stopped ? null : btn('accept', 'primary', 'Accept', c.deploy && c.deploy.items.length ? '검수 통과 → 병합 · 운영 반영 ' + c.deploy.items.length + '가지' : '검수 통과 → 병합 · archive', !!why || !po, !po ? poTitle : why || (acceptPr(c) ? 'PR #' + c.pr.number + ' 의 지금 커밋 ' + c.pr.head.slice(0, 7) + ' 을 승인' : 'PR 없는 change — 수집기가 archive 하고 main 에 합쳐요')),
        btn('feedback', fb.open ? 'on' : '', fbNever() ? '의견 보내기' : rv ? '반려' : '피드백 보내기', fbNever() ? 'AI가 답하고 승인을 요청해요' : rv ? '고칠 것을 작업자에게 글로' : '작업자에게 글로', false),
        held ? btn('unhold', stopped ? 'primary' : 'on', kindName(c, 'unhold'), rv ? '검수 대기로 되돌림' : impl ? HOLD_SUB.unhold : '다시 병합할 수 있게', pendingOf(c, 'unhold') || !po, po ? null : poTitle) : btn('hold', '', kindName(c, 'hold'), rv ? '판단 보류로 옮겨 둠' : impl ? HOLD_SUB.hold : '병합을 멈춰 둠', pendingOf(c, 'hold') || !po, po ? null : poTitle),
        btn('drop', 'danger', '버림', dropWipes() ? '병합 안 함 · PR 닫고 지움' : '병합 안 함 · PR 닫기', pendingOf(c, 'drop') || !po, po ? null : poTitle),
      ]))
      if (!po) top.appendChild(el('p', { class: 'act-why', 'data-why': 'role', text: 'Accept · 보류 · 버림은 PO 만 보낼 수 있어요(내 역할: ' + (myRoles() || []).map((x) => ROLE_KO[x]).join(' · ') + '). ' + (fbNever() ? '의견 · 문서 승인은 할 수 있어요.' : '피드백 · 문서 승인은 그대로 됩니다.') }))
      else if (stopped) top.appendChild(el('p', { class: 'act-why', 'data-why': 'stopped', text: '구현 중이던 작업이라 Accept할 수 없어요. 재생하면 이어서 해요.' }))
      else if (why) top.appendChild(el('p', { class: 'act-why', 'data-why': 'accept', text: 'Accept — ' + why + '.' }))
      top.appendChild(whoLine())
      open = fb.open
    }
    fbBox.hidden = !open
    const sendB = fbBox.querySelector('[data-fb-send]')
    if (sendB) { sendB.disabled = !fb.text.trim() || !!busy; sendB.textContent = busy === 'feedback' ? '보내는 중…' : FB_SEND(c, fb) }
    fillLane(fbBox.querySelector('.fb-lane'), fb, () => { if (sendB) sendB.textContent = FB_SEND(c, fb) })
    const m = S.actMsg[key] && S.actMsg[key].kind !== 'approve' && S.actMsg[key].kind !== 'reject' && S.actMsg[key].kind !== 'unwait' && S.actMsg[key].kind !== 'value' && S.actMsg[key].kind !== 'effort' ? S.actMsg[key] : null // (승인 · 거절 알림은 「문서 승인」 칸에 · (v1.32) 점수는 「비즈니스 가치」 칸에 · (v1.30) 풀기는 「기다림」 칸에)
    const msg = root.querySelector('.act-msg')
    msg.textContent = m ? m.text : ''
    msg.className = 'act-msg' + (m && m.bad ? ' bad' : '')
    const ol = clear(root.querySelector('.ev-list'))
    const list = eventsOf(key).slice().reverse()
    ol.hidden = !list.length
    list.slice(0, 20).forEach((e) => {
      const stt = evStatus(e)
      const hm = e.kind === 'accept' ? /(?:^|\s)head=([0-9a-f]{7,40})(?=\s|$)/i.exec(e.text) : null
      const text = hm ? '커밋 ' + hm[1].slice(0, 7) : e.kind === 'accept' ? '' : e.kind === 'approve' ? approveDoc(e) + ' 승인'
        : e.kind === 'reject' ? approveDoc(e) + ' 거절 — 까닭: ' + rejectReason(e) : e.kind === 'unwait' ? '' : e.kind === 'value' ? VALUES.say(e.text) : e.kind === 'effort' ? EFFORT.say(e.text) : e.kind === 'feedback' && TALK ? TALK.plain(e.text) : e.kind === 'opinion-send' ? e.text.split('\n').slice(1).join('\n') : e.text
      ol.appendChild(el('li', { 'data-ev-kind': e.kind, 'data-ev': stt }, [
        el('span', { class: 'ev-when', title: fmtFull(e.at), 'data-t': isFinite(e.at) ? e.at : null }, rel(e.at)),
        el('span', { class: 'ev-what', title: e.who }, [el('b', { text: KIND_KO[e.kind] || e.kind }), ' · ' + whoName(e.who)]),
        el('span', { class: 'pill ev ' + pillCls(stt), title: evTitle(e), text: stt === 'pending' ? '처리 중' : e.result || '처리됨' }),
        text ? el('span', { class: 'ev-text', text: text.length > 400 ? text.slice(0, 400) + '…' : text }) : null,
      ]))
    })
  }
  function act(c, kind) {
    c = findChange(c.key) || c
    if (kindWhy(kind)) return
    if (kind !== 'feedback' && !can(PO_KINDS_ROLE)) return // (v1.3) Accept · 보류 · 버림은 PO 만
    if (kind === 'feedback') {
      const fb = S.fb[c.key] || (S.fb[c.key] = { open: false, text: '' })
      fb.open = !fb.open
      refreshEvents()
      if (fb.open) setTimeout(() => { const t = document.querySelector('.acts[data-acts="' + CSS.escape(c.key) + '"] textarea'); if (t) t.focus() }, 20)
      return
    }
    if (kind === 'accept') {
      const why = acceptWhy(c)
      if (why) return
      const pr = acceptPr(c)
      const freed = isHeld(c) ? ' 보류가 먼저 풀려요.' : '' // (v1.41)
      const dep = c.deploy && c.deploy.items.length ? c.deploy.items : null // (v1.6) Accept = 운영 반영 승인
      confirmBox({ title: dep ? 'Accept — 검수 통과 · 운영 반영' : 'Accept — 검수 통과', ok: dep ? 'Accept · 운영 반영 보내기' : 'Accept 보내기',
        warn: dep ? 'Accept 하면 운영에 나가요 — ' + dep.map((x) => (x.phase === 'pre' ? '(병합 전) ' : '') + deployLabel(x)).join(' · ') + '. 따로 묻지 않아요.' : null,
        body: pr && blockedNow(c)
          ? [el('b', { text: c.key }), ' — PR #' + pr.number + ' 의 지금 커밋 ', el('code', { text: pr.head.slice(0, 7) }), ' 을 검수 통과로 보냅니다. 지금은 병합 실패(충돌 · CI 실패)라 바로 병합하지 않고 기다려요 — 작업자가 main 을 합치거나 CI 를 다시 돌려 풀면, 다시 검수하지 않고 이어서 병합해요(main 합치기 말고 다른 커밋이 오면 멈추고 다시 검수를 받아요). 기다리는 동안 카드는 병합 실패 칸에 있어요.' + freed, IMPACT.confirmLine(c)]
          : pr
          ? [el('b', { text: c.key }), ' — PR #' + pr.number + ' 의 지금 커밋 ', el('code', { text: pr.head.slice(0, 7) }), ' 을 검수 통과로 보냅니다. 수집기가 change 를 archive 하고 CI 를 기다려 그 커밋을 병합해요(그 사이 PR 에 새 커밋이 오면 멈춰요). 걸음마다 이 카드에 보여 줘요.' + freed, IMPACT.confirmLine(c)]
          : [el('b', { text: c.key }), ' — PR 이 없는 change 예요. 수집기가 change 를 archive 하고 main 에 합친 뒤 결과를 이 카드에 보여 줘요.' + freed, IMPACT.confirmLine(c)] })
        .then((r) => { if (r) send(c, 'accept', pr ? 'head=' + pr.head : '') })
      return
    }
    if (kind === 'drop') {
      const wipe = dropWipes() // (v1.8.1) 새 수집기는 버리면 작업 트리 · 가지 · 원격 가지를 지운다(보관본 14일)
      confirmBox({ title: '버림 — 병합하지 않음', ok: wipe ? '버리고 지우기' : '버림 보내기', danger: true, input: '까닭(선택 — 작업자에게 전해져요)', warn: wipe ? DROP_WARN : null,
        body: [el('b', { text: c.key }), ' 를 병합하지 않고 버립니다. 수집기가 ' + (c.pr && c.pr.number ? 'PR #' + c.pr.number + ' 을 닫고' : '') + (wipe ? ' 지운 뒤' : '') + ' 결과를 이 카드에 보여 줘요.'] })
        .then((r) => { if (r) send(c, 'drop', r.text) })
      return
    }
    send(c, kind, '') // hold · unhold — 확인 없이(되돌릴 수 있다)
  }
  // (v1.35) 가정 하나에 대한 의견 — 지금의 피드백 글 칸을 채워 연다(보내기는 사람이 누른다)
  function feedbackAbout(c, prefix) {
    const fb = S.fb[c.key] || (S.fb[c.key] = { open: false, text: '' })
    fb.open = true
    if (!fb.text.includes(prefix.trim())) fb.text = (fb.text.trim() ? fb.text.trim() + '\n\n' : '') + prefix
    refreshEvents()
    setTimeout(() => {
      document.querySelectorAll('.acts[data-acts="' + CSS.escape(c.key) + '"] textarea').forEach((t) => { reveal(t); t.value = fb.text; t.focus(); t.setSelectionRange(t.value.length, t.value.length); t.scrollIntoView({ block: 'center' }) })
      refreshEvents()
    }, 20)
  }
  function sendFeedback(c, ta) {
    const text = ta.value.trim()
    if (!text || S.sending[c.key]) return
    const fb = S.fb[c.key] || {}
    send(c, 'feedback', TALK ? TALK.feedbackText(fb, text) : text, fbOfficial(fb) ? '' : '의견')
  }
  function send(c, kind, text, note) {
    const key = c.key, name = kindName(findChange(key), kind)
    if (S.sending[key] || !canSend()) return
    S.sending[key] = kind
    S.actMsg[key] = null
    refreshEvents()
    Promise.resolve().then(() => SRC.send({ key, kind, text: text || '' })).then((r) => {
      const row = (r && r.row) || []
      actedOn(key); S.localEv.push({ local: true, at: parseTime(row[0]) || Date.now(), atText: str(row[0]), who: str(row[1]) || (S.me && S.me.email) || '', key, kind, text: text || '', doneAt: NaN, result: '', sentAt: Date.now() })
      S.write = true
      S.me = S.me || (SRC.me && SRC.me())
      if (kind === 'feedback') S.fb[key] = { open: false, text: '' }
      const doc = kind === 'approve' || kind === 'reject' ? String(text).split('\n')[0].slice(4) : ''
      S.actMsg[key] = kind === 'feedback' && note === '의견' ? { kind, text: '의견으로 보냈어요. 작업은 아직 바뀌지 않았어요. AI 답과 승인 요청은 1~3분 뒤 아래 ' + (S.talk && S.talk.on ? '「의견」' : '보낸 기록의 처리 결과') + '에서 볼 수 있어요.' } : { kind, text: '「' + name + (doc ? ' — ' + doc : '') + (note ? ' · ' + note : '') + '」 보냈어요 — 수집기가 1분 안에 처리하고 결과를 여기에 보여 줘요.' }
    }, (err) => {
      if (err && err.code === 'forbidden') S.write = false
      S.actMsg[key] = { kind, text: '보내지 못했어요 — ' + ((err && err.message) || err), bad: true }
    }).then(() => {
      delete S.sending[key]
      refreshEvents()
      if (S.localEv.some((e) => e.key === key)) setTimeout(load, 300) // (덧붙인 줄을 곧바로 다시 읽는다)
    })
  }
  // 확인 창 — Accept · 버림 · 승인 · (v1.5) 거절. 결과: null(취소) | { text }
  // (v1.41) o.draft: 쓰던 글을 담는 자리({ text } — 취소해도 남음) · o.max: 글 길이(기본 2000)
  // o.required: 글이 비면 보내기 단추를 닫고 까닭을 보인다(거절의 까닭). o.warn: 눈에 띄는 경고 한 줄(proposal 거절 = 버림)
  function confirmBox(o) {
    return new Promise((resolve) => {
      const prev = document.activeElement
      const ta = o.input ? el('textarea', { 'aria-label': o.input, maxlength: String(o.max || 2000), placeholder: o.input, 'aria-required': o.required ? 'true' : null }) : null
      if (ta && o.draft) { ta.value = o.draft.text; ta.addEventListener('input', () => { o.draft.text = ta.value }) }
      let viaBack = false // (뒤로 가기 = 취소 — 위 「뒤로 가기 = 열린 팝업 닫기」)
      const finish = (v) => { if (!viaBack) popLayer('confirm'); document.removeEventListener('keydown', onKey, true); wrap.remove(); if (prev && prev.isConnected) prev.focus(); resolve(v) }
      // (v1.9) o.extra: 글 칸 위에 넣을 칸(고르기 등) · o.valid(): 참이어야 보냄(아니면 o.need 를 보인다)
      const okNow = () => (!o.required || !!ta.value.trim()) && (!o.valid || !!o.valid())
      const okB = el('button', { type: 'button', class: 'btn primary' + (o.danger ? ' danger' : ''), 'data-confirm': 'ok',
        onclick: () => { if (!okNow()) return; finish({ text: ta ? ta.value.trim() : '' }) } }, o.ok || '보내기')
      const need = o.required || o.valid ? el('p', { class: 'cf-need', 'data-need': '1', text: o.need || '까닭을 적어야 보낼 수 있어요.' }) : null
      const sync = () => { if (!need) return; const bad = !okNow(); okB.disabled = bad; need.hidden = !bad }
      if (ta) ta.addEventListener('input', sync)
      if (o.extra) o.extra.addEventListener('change', sync)
      const wrap = el('div', { class: 'cf-wrap' }, [
        el('div', { class: 'scrim', onclick: () => finish(null) }),
        el('div', { class: 'cf-box', role: 'alertdialog', 'aria-modal': 'true', 'aria-labelledby': 'cfTitle' }, [
          el('h4', { id: 'cfTitle', text: o.title }),
          o.warn ? el('p', { class: 'cf-warn', 'data-warn': '1', text: o.warn }) : null,
          el('p', null, o.body),
          o.extra || null,
          ta ? [el('label', { text: o.input }), ta, need] : need,
          el('div', { class: 'cf-foot' }, [el('button', { type: 'button', class: 'btn', 'data-confirm': 'cancel', onclick: () => finish(null) }, '취소'), okB]),
        ]),
      ])
      const onKey = (e) => {
        if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); finish(null) }
        if (e.key === 'Tab') { const f = Array.prototype.filter.call(wrap.querySelectorAll('button, textarea, input'), (n) => !n.disabled); const i = f.indexOf(document.activeElement); if (e.shiftKey ? i <= 0 : i === f.length - 1) { e.preventDefault(); f[e.shiftKey ? f.length - 1 : 0].focus() } }
      }
      document.addEventListener('keydown', onKey, true)
      document.body.appendChild(wrap)
      pushLayer('confirm', () => { viaBack = true; finish(null) })
      sync()
      setTimeout(() => (ta || okB).focus(), 20)
    })
  }
  // 사건만 바뀌었을 때: 카드의 사건 표시 · 자세히 보기의 단추 · 지난 사건만 그 자리에서 고친다
  function refreshEvents() {
    document.querySelectorAll('.ev-slot[data-ev-key]').forEach((n) => { const c = findChange(n.getAttribute('data-ev-key')); clear(n); if (c) add(n, evPills(c)) })
    document.querySelectorAll('.acts[data-acts]').forEach((n) => { const c = findChange(n.getAttribute('data-acts')); if (c) fillActs(n, c) })
    document.querySelectorAll('.appr-box[data-appr-box]').forEach((n) => { const c = findChange(n.getAttribute('data-appr-box')); if (c) fillAppr(n, c) })
    document.querySelectorAll('.wt-box[data-wt-box]').forEach((n) => { const c = findChange(n.getAttribute('data-wt-box')); if (c) fillWaitBox(n, c) }) // (v1.30)
    document.querySelectorAll('.kc-rv[data-rv-row]').forEach((n) => { const c = findChange(n.getAttribute('data-rv-row')); if (c) fillRvRow(n, c) }) // (v1.41)
    document.querySelectorAll('.d-stage[data-stage-of]').forEach((n) => { const c = findChange(n.getAttribute('data-stage-of')); if (c) add(clear(n), stageHead(c)) })
    VALUES.refresh() // (v1.32)
    EFFORT.refresh() // (v1.43)
    if (TALK) TALK.refresh() // (v1.47)
    refreshBriefs()
    if (S.readOk && S.holdSig !== holdSig()) render() // (v1.41) 보류 · 보류 풀기를 누르면 곧바로 열을 옮긴다
    syncReqs() // (v1.40) 「접수」 · 「버림」 열의 요청 카드
    updateNewBtn()
    renderQueues() // (v1.8) 승인 요청 · 질문 카드의 「처리 중」도 받은 사건으로 정한다
    document.querySelectorAll('.rs-box[data-rs-box]').forEach((n) => { const c = findChange(n.getAttribute('data-rs-box')); if (c) fillResearch(n, c) })
    document.querySelectorAll('[data-il-req]').forEach((n) => { const c = findChange(n.getAttribute('data-il-req')); if (c) IMPACT.fillRequest(n, c) }) // (v1.38)
    document.querySelectorAll('.vr-box[data-vr-box]').forEach((n) => { const c = findChange(n.getAttribute('data-vr-box')); if (c) fillVideo(n, c) }) // (v1.10)
    refreshMk() // (v1.9)
    refreshFlow()
  }

  /* ── 문서(시트 「문서」 — 열 때 읽고, 그 change 의 바뀐 때와 프롬프트의 지문이 같으면 다시 읽지 않는다) ── */
  function loadDocs(c) {
    const at = c.updatedAt + ((c.prompts && c.prompts.mark) || ''), hit = S.docCache[c.key] // (v1.39) 코드의 프롬프트만 바뀌면 바뀐 때는 그대로다
    if (hit && hit.at === at) return hit.p
    const p = Promise.resolve().then(() => SRC.docs(c)).then(normDocs)
    S.docCache[c.key] = { at, p }
    p.catch(() => { if (S.docCache[c.key] && S.docCache[c.key].p === p) delete S.docCache[c.key] })
    return p
  }
  // (v1.8) research:<이름>.md(보고서) · research:<이름>/<근거>.md → 연구 하나에 탭 하나(보고서 먼저 · 근거는 아래 접어서). 새 연구(이름 앞 날짜)가 앞
  const RS_SUB_ORDER = ['brief.md', 'web.md', 'oss.md', 'gemini.md', 'codex.md', 'codex2.md', 'claude.md']
  function groupResearch(docs) {
    const out = [], rs = {}
    docs = docs.filter((d) => !PROMPTS.owns(d)) // (v1.39) 「프롬프트와 호출 흐름」에서 보인다
    docs.forEach((d) => {
      if (d.base !== 'research') { out.push(d); return }
      const i = d.cap.indexOf('/')
      const name = (i >= 0 ? d.cap.slice(0, i) : d.cap).replace(/\.md$/, '')
      const g = rs[name] || (rs[name] = { id: 'research:' + name, base: 'research', cap: name, body: '', report: false, subs: [] })
      if (i >= 0) g.subs.push({ file: d.cap.slice(i + 1), body: d.body })
      else { g.body = d.body; g.report = true }
    })
    const rank = (f) => { const k = RS_SUB_ORDER.indexOf(f); return k < 0 ? 99 : k }
    Object.keys(rs).forEach((k) => rs[k].subs.sort((a, b) => rank(a.file) - rank(b.file) || a.file.localeCompare(b.file)))
    return out.concat(Object.keys(rs).map((k) => rs[k])).sort((a, b) => (DOC_ORDER[a.base] ?? 9) - (DOC_ORDER[b.base] ?? 9) ||
      (a.base === 'research' ? b.id.localeCompare(a.id) : a.id.localeCompare(b.id)))
  }
  const docLabel = (d) => (d.base === 'spec' ? 'spec · ' + d.cap : d.base === 'research' ? '연구 · ' + d.cap.replace(/^\d{8}-/, '') : d.id)
  function docMd(panel, body) {
    const cut = /…\(잘림\)\s*$/.test(body)
    panel.appendChild(mdBox(body.replace(/…\(잘림\)\s*$/, ''), 'md'))
    if (cut) panel.appendChild(el('p', { class: 'doc-msg', text: '…(잘림) — 시트 칸 하나에 45000자까지라 뒤가 잘렸어요. 전체는 작업 트리나 PR 에서 보세요.' }))
  }
  // 문서 한 편을 그린다(탭 줄은 tabsOf)
  function drawDoc(panel, d, c) {
    if (d.base === 'research') {
      if (d.report && d.body.trim()) docMd(panel, d.body)
      else panel.appendChild(el('p', { class: 'doc-msg', 'data-rs-noreport': '1', text: '보고서는 아직 없어요 — 조사 중이에요(아래는 지금까지 모은 근거).' }))
      if (d.subs.length) {
        panel.appendChild(el('div', { class: 'rs-subs', 'data-rs-subs': d.subs.length }, d.subs.map((x) => {
          const det = el('details', { class: 'rs-sub', 'data-rs-sub': x.file }, [el('summary', { text: '근거 · ' + x.file })])
          // 펼칠 때 그린다(근거는 길고 많다)
          det.addEventListener('toggle', () => { if (det.open && det.children.length === 1) docMd(det, x.body || '') })
          return det
        })))
      }
      return
    }
    if (!d.body.trim()) { panel.appendChild(el('p', { class: 'doc-msg', text: '빈 문서예요.' })); return }
    docMd(panel, d.body)
    if (d.base === 'spec') RULES.spec(panel, d.body, c, d.cap) // (v1.35) Spec Kit 꼴 · (v1.36) 요구사항이 온 곳
  }
  /* 보고서의 결론 첫머리 — 약속한 꼴만 읽는다(CONTRACT 「자세히 보기의 탭」): 첫 「## 」 앞의 「결론:」 · 「**결론**」 줄, 없으면 「## 결론」 절.
     둘 다 없으면 첫 「## 」 앞의 글이고, 그 글이 짧으면 첫 절까지. 적힌 글을 그대로 옮긴다. */
  const RE_LEAD_LINE = /^[\s>-]*(?:\*\*)?결론(?:\*\*|\s*[:：])/, RE_LEAD_HEAD = /^##\s+(?:\d+[.)]\s*)?결론(?![가-힣])/
  function leadOf(body) {
    const L = String(body || '').replace(/\r\n?/g, '\n').replace(/^---\n[\s\S]*?\n---\n/, '').split('\n')
    let fence = false
    const heads = [] // 울타리(```) 밖의 「## 」 줄
    L.forEach((l, i) => { if (RE_FENCE.test(l)) fence = !fence; else if (!fence && /^##\s/.test(l)) heads.push(i) })
    const from = Math.max(0, L.findIndex((l) => /^#\s/.test(l)) + 1), at = (a, b) => L.slice(a, b).join('\n').trim()
    const top = L.slice(from, heads.length ? heads[0] : L.length).findIndex((l) => RE_LEAD_LINE.test(l))
    if (top >= 0) return at(from + top, heads[0])
    const own = heads.findIndex((i) => RE_LEAD_HEAD.test(L[i]))
    if (own >= 0) return at(heads[own] + 1, heads[own + 1])
    const lead = at(from, heads[0])
    return lead.length >= 160 || !heads.length ? lead : at(from, heads[1])
  }
  // 결과 탭의 두 자리를 문서로 채운다 — 보고서 결론 · 검수를 요청한 때
  function fillLead(host, c, docs, again) {
    host.querySelectorAll('[data-lead]').forEach((n) => {
      const id = n.getAttribute('data-lead'), d = docs && (id ? docs.find((x) => x.id === id) : docs.find((x) => x.base === 'research' && x.report))
      const text = d && leadOf(d.body)
      n.hidden = !id && !d
      if (n.hidden) return
      add(clear(n), [text ? mdBox(text, 'md res-lead-t') : el('p', { class: 'faint small', text: docs ? '보고서 글이 아직 보드에 올라오지 않았어요.' : '보고서를 읽지 못했어요.' }),
        d ? el('button', { type: 'button', class: 'btn sm', 'data-lead-open': d.id, onclick: () => toTab(n.closest('.detail'), d.id) }, '전체 보고서 보기')
          : docs ? null : el('button', { type: 'button', class: 'btn sm', 'data-lead-again': '1', onclick: again }, '다시 읽기')])
    })
    const rec = docs && docs.find((x) => x.id === 'record'), m = rec && [...mdSection(rec.body, '검수 요청').matchAll(/^\s*-\s*검수 요청 · (.+?)\s*$/gm)].pop()
    host.querySelectorAll('[data-res-asked]').forEach((n) => { n.hidden = !m; if (m) n.textContent = '검수 요청 ' + m[1] })
  }

  /* ── 마크다운(글은 모두 이스케이프 — 원 HTML 은 그대로 글자로 보인다) · Mermaid ── */
  // 글 속 그림 — 누르면 크게. 드라이브의 보기 주소는 그림이 아니라 화면이라 작은 그림 주소로 바꿔 보인다. 링크 안에 든 그림은 그 링크를 따른다(아래에서 벗김)
  function picTag(url, alt) {
    const id = picId(url), a = (o) => Object.entries(o).map(([k, v]) => ' ' + k + '="' + esc(v) + '"').join('')
    return '<a class="md-pic"' + a({ href: url, target: '_blank', rel: 'noopener noreferrer', [id ? 'data-pic' : 'data-pic-url']: id || url, 'data-pic-name': alt || '그림', 'aria-haspopup': 'dialog' }) + '>' +
      '<img' + a({ src: id ? picSrc(id, 800) : url, alt, loading: 'lazy', referrerpolicy: 'no-referrer' }) + '></a>'
  }
  function safeHref(u) { return /^https?:\/\/[^\s"'<>]+$/i.test(u) }
  function inline(s) {
    const keep = []
    const put = (h) => '\u0000' + (keep.push(h) - 1) + '\u0000'
    s = String(s)
    s = s.replace(/(`+)([^`]|[^`][\s\S]*?[^`])\1(?!`)/g, (_, t, code) => put('<code>' + esc(code.replace(/^ ([\s\S]*) $/, '$1')) + '</code>'))
    s = s.replace(/!\[([^\]]*)\]\(\s*<?([^)\s>]+)>?(?:\s+"[^"]*")?\s*\)/g, (_, alt, url) => safeHref(url)
      ? put(picTag(url, alt)) : put('<span class="faint">[그림' + (alt ? ': ' + esc(alt) : '') + ']</span>'))
    s = s.replace(/\[([^\]]+)\]\(\s*<?([^)\s>]+)>?(?:\s+"[^"]*")?\s*\)/g, (_, text, url) => safeHref(url)
      ? put('<a href="' + esc(url) + '" target="_blank" rel="noopener noreferrer"' + Object.entries(picAttrs(url, text)).map(([k, v]) => ' ' + k + '="' + esc(v) + '"').join('') + '>') +
        text.replace(/\u0000(\d+)\u0000/g, (t, n) => { const m = /^<a class="md-pic"[^>]*>(<img [^>]*>)<\/a>$/.exec(keep[n]); if (m) keep[n] = m[1]; return t }) + put('</a>')
      : put('<span class="rel-link" title="' + esc(url) + '">') + text + put('</span>'))
    s = s.replace(/https?:\/\/[^\s<>"'`\u0000]*[^\s<>"'`\u0000.,;:!?)\]」』>]/g, (u) => put('<a href="' + esc(u) + '" target="_blank" rel="noopener noreferrer">' + esc(u) + '</a>'))
    s = esc(s)
    s = s.replace(/\*\*(?=\S)([\s\S]*?\S)\*\*/g, '<strong>$1</strong>').replace(/(^|[^\w])__(?=\S)([\s\S]*?\S)__(?!\w)/g, '$1<strong>$2</strong>')
    s = s.replace(/(^|[^*\w])\*(?=[^\s*])([^*]*?[^\s*])\*(?!\*)/g, '$1<em>$2</em>')
    s = s.replace(/(^|[^_\w])_(?=[^\s_])([^_]*?[^\s_])_(?![_\w])/g, '$1<em>$2</em>')
    s = s.replace(/~~(?=\S)([\s\S]*?\S)~~/g, '<del>$1</del>')
    return s.replace(/\u0000(\d+)\u0000/g, (_, n) => keep[+n])
  }
  const RE_FENCE = /^ {0,3}(`{3,}|~{3,})\s*([\w+#.-]*)/
  const RE_LIST = /^(\s*)([-*+]|\d{1,9}[.)])\s+(.*)$/
  const RE_TSEP = /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/
  const indentOf = (l) => /^\s*/.exec(l)[0].length
  function isBlockStart(lines, i) {
    const l = lines[i]
    return RE_FENCE.test(l) || /^ {0,3}#{1,6}\s/.test(l) || /^ {0,3}>/.test(l) || RE_LIST.test(l) || /^ {0,3}([-*_])(\s*\1){2,}\s*$/.test(l) ||
      (l.includes('|') && i + 1 < lines.length && RE_TSEP.test(lines[i + 1]))
  }
  function cells(l) { return l.trim().replace(/^\|/, '').replace(/\|$/, '').split(/(?<!\\)\|/).map((x) => x.trim().replace(/\\\|/g, '|')) }
  function blocks(lines, codes) {
    let out = '', i = 0
    while (i < lines.length) {
      const line = lines[i]
      let m = RE_FENCE.exec(line)
      if (m) {
        const fence = m[1], lang = m[2].toLowerCase(), ind = indentOf(line), buf = []
        const close = new RegExp('^ {0,3}' + (fence[0] === '`' ? '`' : '~') + '{' + fence.length + ',}\\s*$')
        i++
        while (i < lines.length && !close.test(lines[i])) { buf.push(lines[i].slice(Math.min(ind, indentOf(lines[i])))); i++ }
        i++
        const code = buf.join('\n')
        if (lang === 'mermaid') { codes.push(code); out += '<div class="mmd" data-state="todo" data-i="' + (codes.length - 1) + '"></div>' }
        else out += '<pre><code' + (lang ? ' data-lang="' + esc(lang) + '"' : '') + '>' + esc(code) + '</code></pre>'
        continue
      }
      if (/^\s*$/.test(line)) { i++; continue }
      m = /^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$/.exec(line)
      if (m) { const n = m[1].length; out += '<h' + n + '>' + inline(m[2]) + '</h' + n + '>'; i++; continue }
      if (/^ {0,3}([-*_])(\s*\1){2,}\s*$/.test(line)) { out += '<hr>'; i++; continue }
      if (/^ {0,3}>/.test(line)) {
        const buf = []
        while (i < lines.length && /^ {0,3}>/.test(lines[i])) { buf.push(lines[i].replace(/^ {0,3}> ?/, '')); i++ }
        out += '<blockquote>' + blocks(buf, codes) + '</blockquote>'
        continue
      }
      if (line.includes('|') && i + 1 < lines.length && RE_TSEP.test(lines[i + 1])) {
        const head = cells(line)
        const al = cells(lines[i + 1]).map((a) => (/^:-+:$/.test(a) ? ' style="text-align:center"' : /-:$/.test(a) ? ' style="text-align:right"' : ''))
        i += 2
        const rows = []
        while (i < lines.length && lines[i].includes('|') && !/^\s*$/.test(lines[i])) { rows.push(cells(lines[i])); i++ }
        out += '<div class="tbl"><table><thead><tr>' + head.map((h, k) => '<th' + (al[k] || '') + '>' + inline(h) + '</th>').join('') + '</tr></thead><tbody>' +
          rows.map((r) => '<tr>' + head.map((_, k) => '<td' + (al[k] || '') + '>' + inline(r[k] || '') + '</td>').join('') + '</tr>').join('') + '</tbody></table></div>'
        continue
      }
      if (RE_LIST.test(line)) { const r = list(lines, i, codes); out += r.html; i = r.next; continue }
      const buf = [line.trim()]
      i++
      while (i < lines.length && !/^\s*$/.test(lines[i]) && !isBlockStart(lines, i)) { buf.push(lines[i].trim()); i++ }
      out += '<p>' + buf.map(inline).join('<br>') + '</p>'
    }
    return out
  }
  function list(lines, i, codes) {
    const first = RE_LIST.exec(lines[i])
    const base = first[1].length, ordered = /\d/.test(first[2])
    const start = ordered ? parseInt(first[2], 10) : 1
    let html = ordered ? '<ol' + (start !== 1 ? ' start="' + start + '"' : '') + '>' : '<ul>'
    while (i < lines.length) {
      const m = RE_LIST.exec(lines[i])
      if (!m || m[1].length !== base || /\d/.test(m[2]) !== ordered) break
      const contentIndent = m[1].length + m[2].length + 1
      const item = [m[3]]
      i++
      while (i < lines.length) {
        const l = lines[i]
        if (/^\s*$/.test(l)) {
          let j = i + 1
          while (j < lines.length && /^\s*$/.test(lines[j])) j++
          if (j < lines.length && indentOf(lines[j]) > base && !(RE_LIST.test(lines[j]) && indentOf(lines[j]) === base)) { item.push(''); i++; continue }
          break
        }
        const ind = indentOf(l)
        if (ind > base) { item.push(l.slice(Math.min(ind, contentIndent))); i++; continue }
        if (!isBlockStart(lines, i)) { item.push(l.trim()); i++; continue }
        break
      }
      let task = null
      const t = /^\[([ xX])\]\s+([\s\S]*)$/.exec(item[0])
      if (t) { task = t[1] !== ' '; item[0] = t[2] }
      let k = 0
      const para = []
      while (k < item.length && item[k] !== '' && !(k > 0 && isBlockStart(item, k))) { para.push(item[k].trim()); k++ }
      const inner = para.map(inline).join('<br>') + (k < item.length ? blocks(item.slice(k), codes) : '')
      html += task === null ? '<li>' + inner + '</li>' : '<li class="task"><input type="checkbox" disabled' + (task ? ' checked' : '') + ' aria-label="' + (task ? '끝남' : '안 끝남') + '">' + inner + '</li>'
      // 항목 사이 빈 줄: 다음이 같은 깊이의 항목이면 이어 간다
      let j = i
      while (j < lines.length && /^\s*$/.test(lines[j])) j++
      if (j > i && j < lines.length) { const n = RE_LIST.exec(lines[j]); if (n && n[1].length === base && /\d/.test(n[2]) === ordered) i = j }
    }
    return { html: html + (ordered ? '</ol>' : '</ul>'), next: i }
  }
  function mdBox(text, cls) {
    const codes = []
    const box = el('div', { class: cls })
    box.innerHTML = blocks(String(text).replace(/\r\n?/g, '\n').replace(/\t/g, '    ').split('\n'), codes)
    box.querySelectorAll('.mmd').forEach((n) => { n.__code = codes[+n.getAttribute('data-i')] })
    if (codes.length) setTimeout(() => drawMermaid(box), 0)
    return box
  }
  let mmdP = null, mmdQueue = Promise.resolve(), mmdN = 0, mmdTheme = ''
  function isDark() {
    const t = document.documentElement.getAttribute('data-theme')
    return t ? t === 'dark' : !!(window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches)
  }
  function mermaidLib() {
    if (window.mermaid && window.mermaid.render) return Promise.resolve(window.mermaid)
    if (mmdP) return mmdP
    if (MERMAID.load) return (mmdP = MERMAID.load().catch(() => { mmdP = null; throw new Error('그림 도구(Mermaid)를 불러오지 못했어요') })) // (v1.33) 바깥 스크립트를 들이지 않는 화면
    mmdP = new Promise((resolve, reject) => {
      const s = document.createElement('script')
      s.src = MERMAID.src
      if (MERMAID.integrity) { s.integrity = MERMAID.integrity; s.crossOrigin = 'anonymous' }
      s.referrerPolicy = 'no-referrer'
      s.onload = () => (window.mermaid && window.mermaid.render ? resolve(window.mermaid) : reject(new Error('Mermaid 가 없어요')))
      s.onerror = () => { mmdP = null; s.remove(); reject(new Error('그림 도구(Mermaid)를 불러오지 못했어요 — 네트워크나 무결성 확인(SRI)이 막았습니다')) }
      document.head.appendChild(s)
    })
    return mmdP
  }
  function drawMermaid(root) {
    const nodes = Array.prototype.filter.call(root.querySelectorAll('.mmd'), (n) => n.getAttribute('data-state') === 'todo')
    if (!nodes.length) return
    nodes.forEach((n) => { n.setAttribute('data-state', 'wait'); n.classList.add('wait') })
    mermaidLib().then((m) => { nodes.forEach((n) => { mmdQueue = mmdQueue.then(() => drawOne(m, n)) }) },
      (err) => nodes.forEach((n) => mmdFallback(n, err.message)))
  }
  async function drawOne(m, n) {
    if (!n.isConnected) { n.setAttribute('data-state', 'todo'); return }
    const theme = isDark() ? 'dark' : 'default'
    if (mmdTheme !== theme) {
      m.initialize({ startOnLoad: false, securityLevel: 'strict', theme, fontFamily: 'system-ui, -apple-system, "Apple SD Gothic Neo", "Malgun Gothic", "Noto Sans KR", sans-serif' })
      mmdTheme = theme
    }
    const id = 'cb-mmd-' + (++mmdN)
    try {
      const r = await m.render(id, n.__code || '')
      n.innerHTML = r.svg
      // 칸보다 넓은 그림은 맞춰 줄여 보이고(한눈에), 「크게 보기」로 원래 크기 · 옆으로 밀어 보기(긴 시퀀스의 작은 글씨)
      const svg = n.querySelector('svg')
      const natural = svg ? parseFloat(svg.style.maxWidth) || (svg.viewBox && svg.viewBox.baseVal ? svg.viewBox.baseVal.width : 0) : 0
      const prev = n.previousElementSibling
      if (prev && prev.classList.contains('mmd-bar')) prev.remove()
      n.classList.remove('wide')
      if (natural && natural > n.clientWidth - 26) {
        const b = el('button', { type: 'button', class: 'mmd-zoom', 'aria-pressed': 'false', text: '크게 보기' })
        b.addEventListener('click', () => {
          const on = !n.classList.contains('wide')
          n.classList.toggle('wide', on)
          svg.style.width = on ? Math.round(natural) + 'px' : ''
          b.textContent = on ? '맞춰 보기' : '크게 보기'
          b.setAttribute('aria-pressed', String(on))
        })
        n.parentNode.insertBefore(el('div', { class: 'mmd-bar' }, [b]), n)
      }
      n.classList.remove('wait', 'bad')
      n.setAttribute('data-state', 'done')
      n.setAttribute('data-theme', theme)
    } catch (e) {
      mmdFallback(n, '그림 문법을 읽지 못했어요 — ' + String((e && (e.message || e.str)) || e).split('\n')[0].slice(0, 160))
    } finally {
      const junk = document.getElementById('d' + id) || document.getElementById(id)
      if (junk && !n.contains(junk)) junk.remove()
    }
  }
  function mmdFallback(n, msg) {
    n.classList.remove('wait'); n.classList.add('bad'); n.setAttribute('data-state', 'bad')
    clear(n)
    add(n, [el('p', { class: 'mmd-note', text: msg + ' — 그림 대신 원문을 보여 드려요.' }), el('pre', null, [el('code', { text: n.__code || '' })])])
  }
  function redrawMermaid() {
    const theme = isDark() ? 'dark' : 'default'
    document.querySelectorAll('.mmd[data-state="done"]').forEach((n) => { if (n.getAttribute('data-theme') !== theme) { n.setAttribute('data-state', 'todo'); drawMermaid(n.parentNode) } })
  }

  /* ── (v1.3) 역할 · 문서 승인 — 「역할」 탭(시트 주인이 고침)과 record.md 「## 승인」(수집기가 「변경」의 「승인」 칸으로 옮김) ── */
  const ROLES = ['po', 'uiux', 'architect']
  const ROLE_KO = { po: 'PO', uiux: 'UI/UX', architect: '아키텍트' }
  const APPR_DOCS = ['proposal', 'spec', 'design']
  const DOC_ROLES = { proposal: ['po'], spec: ['po', 'uiux'], design: ['architect'] }
  const DOC_GROUP = { proposal: 'PO', spec: '비즈니스', design: '아키텍트' }
  const DOC_GROUP_LONG = { proposal: 'PO', spec: '비즈니스 그룹(PO · UI/UX)', design: '아키텍트' }
  const PO_KINDS_ROLE = ['po'] // Accept · 보류 · 보류 풀기 · 버림
  const checkedCell = (v) => v === true || str(v).toUpperCase() === 'TRUE'
  // 「역할」 탭 2행부터(값 그대로): A 이메일 · B 이름(선택) · C po · D uiux · E architect(체크박스). 수집기 roles.parse_rows 와 같은 규칙
  function parseRoles(rows) {
    if (!Array.isArray(rows)) return null
    const out = {}
    rows.forEach((r) => {
      r = Array.isArray(r) ? r : []
      const email = str(r[0]).toLowerCase()
      const has = ROLES.filter((x, i) => checkedCell(r[2 + i]))
      if (email.indexOf('@') < 0 || !has.length) return
      const p = out[email] || (out[email] = { name: '', roles: [] })
      p.name = p.name || str(r[1]).replace(/\s+/g, ' ')
      p.roles = ROLES.filter((x) => p.roles.includes(x) || has.includes(x))
    })
    return out
  }
  const rolesOn = () => !!(S.roles && Object.keys(S.roles).length)
  function meEmail() { const me = S.me || (SRC && SRC.me && SRC.me()); return me && me.email ? String(me.email).trim().toLowerCase() : '' }
  // 내 역할 — null 이면 「역할」 탭이 없거나 비었음: 시트에 쓸 수 있는 사람 = 모든 역할(수집기의 owners.json 검사와 같은 뜻, 판단은 수집기가)
  function myRoles() { if (!rolesOn()) return null; const p = S.roles[meEmail()]; return p ? p.roles.slice() : [] }
  function can(need) { const mine = myRoles(); return mine === null || need.some((r) => mine.includes(r)) }
  const needText = (need) => need.map((r) => ROLE_KO[r] || r).join(' 또는 ')
  // 보낸 사람: 「역할」 탭 이름, 없으면 계정의 @ 앞(남의 메일 주소를 화면에 늘어놓지 않는다 — 전체 주소는 풍선 도움말에만)
  function whoName(who) { const p = S.roles && S.roles[str(who).toLowerCase()]; return (p && p.name) || str(who).split('@')[0] || '?' }
  // 승인: 스냅숏은 { 문서: { at, group, by } }, 시트 「승인」 칸은 한 줄에 「<문서> · <시각> · <그룹> · <이름>」(약속 v1.3)
  function parseApprovals(v) {
    const out = {}
    if (v && typeof v === 'object') {
      APPR_DOCS.forEach((d) => { const a = v[d]; if (a && typeof a === 'object') out[d] = { at: parseTime(a.at), atText: str(a.at), group: str(a.group) || DOC_GROUP[d], by: str(a.by) } })
      return out
    }
    str(v).split('\n').forEach((line) => {
      const p = line.split(' · ').map(str)
      if (p.length !== 4 || !APPR_DOCS.includes(p[0]) || out[p[0]]) return
      out[p[0]] = { at: parseTime(p[1]), atText: p[1], group: p[2], by: p[3] }
    })
    return out
  }
  function hasDoc(c, d) {
    const f = c.docsFlags
    if (f) return d === 'spec' ? !!(f.specs && f.specs.length) : !!f[d]
    const parts = c.docsText.split(/\s+·\s+/)
    return d === 'spec' ? parts.some((x) => x.indexOf('specs(') === 0) : parts.includes(d)
  }
  // approve · (v1.5) reject 줄의 글 첫 줄 = doc=<문서>(약속한 낱말). reject 는 둘째 줄부터 까닭
  function approveDoc(e) { const t = String(e.text || '').split('\n')[0].trim(); return t.indexOf('doc=') === 0 && APPR_DOCS.includes(t.slice(4)) ? t.slice(4) : '' }
  const rejectReason = (e) => String(e.text || '').split('\n').slice(1).join('\n').trim()
  /* (v1.5) 걸려 있는 거절: 스냅숏은 { 문서: { at, group, by, reason, fixedAt } }, 시트 「거절」 칸은 한 줄에
     「<문서> · <시각> · <그룹> · <이름> · [고침 <시각> · ]까닭: <까닭>」(까닭은 늘 맨 뒤 — 「 · 」가 들어 있어도 됨) */
  function parseRejections(v) {
    const out = {}
    const put = (d, o) => { out[d] = { at: parseTime(o.at), atText: str(o.at), group: str(o.group) || DOC_GROUP[d], by: str(o.by), reason: str(o.reason), fixedAt: parseTime(o.fixedAt) } }
    if (v && typeof v === 'object') { APPR_DOCS.forEach((d) => { if (v[d] && typeof v[d] === 'object') put(d, v[d]) }); return out }
    str(v).split('\n').forEach((line) => {
      const i = line.indexOf(' · 까닭: ')
      if (i < 0) return
      const p = line.slice(0, i).split(' · ').map(str)
      if (p.length < 4 || !APPR_DOCS.includes(p[0]) || out[p[0]]) return
      const fix = p.slice(4).find((x) => x.indexOf('고침 ') === 0)
      put(p[0], { at: p[1], group: p[2], by: p[3], reason: line.slice(i + ' · 까닭: '.length), fixedAt: fix ? fix.slice(3) : '' })
    })
    return out
  }
  // 승인 차례 — proposal → spec → design 가운데 아직 승인 안 된 첫 문서(수집기 textutil.turn_of 와 같음)
  const turnOf = (c) => APPR_DOCS.find((d) => !c.approvals[d]) || null
  const rejectedDocs = (c) => APPR_DOCS.filter((d) => c.rejections && c.rejections[d] && !c.approvals[d])
  // 시트 「정보」 약속 판이 v 이상인지(모르면 참 — 판단은 수집기가). (v1.8.1) 끝자리(1.8.1)까지 견준다
  function contractAtLeast(v) {
    const have = str(S.info.contract).split('.').map((x) => parseInt(x, 10)), want = v.split('.').map(Number)
    if (!isFinite(have[0])) return true
    for (let i = 0; i < 3; i++) {
      const h = isFinite(have[i]) ? have[i] : 0, w = want[i] || 0
      if (h !== w) return h > w
    }
    return true
  }
  // (v1.8.1) 버림(drop · proposal 거절)이 작업 트리 · 가지 · 원격 가지를 지우는 수집기인지 — 옛 수집기(PR 만 닫음)면 예전 문구
  const dropWipes = () => contractAtLeast('1.8.1')
  const DROP_WARN = '이 change 의 작업 트리 · 로컬 가지 · 원격 가지를 지워요. PR 은 닫아요. 이 컴퓨터에 14일 동안 보관본이 남아요(그 뒤 자동으로 지움).'
  const canReject = () => contractAtLeast('1.5')
  // (v1.7) 누적 승인 — 뒤 문서를 승인하면 앞의 아직 승인 안 된 문서도 함께 승인된다(수집기 events._prev_docs). 시트 약속 판이
  // 1.7 보다 낮으면(옛 v1.5 · v1.6 수집기는 차례가 아닌 문서를 「거절: 아직 차례가 아님」으로 닫음) v1.5 처럼 차례인 문서만 연다.
  const cumulative = () => contractAtLeast('1.7')
  // (v1.19) 끝난(종료 · 버림) change 에도 「피드백 보내기」 — 수집기가 inbox 에 ended 줄을 쓰고 오케스트레이터가 후속 change(재작업)로 잇는다.
  // 시트 약속 판이 1.19 보다 낮으면(옛 수집기는 끝난 change 의 피드백을 진행 중인 것처럼 넘김) 예전처럼 지난 사건만 보인다.
  const endFeedback = () => contractAtLeast('1.19')
  // 함께 승인될 앞 문서 — d 앞의 아직 승인 안 된 문서(차례대로)
  const prevDocs = (c, d) => APPR_DOCS.slice(0, APPR_DOCS.indexOf(d)).filter((x) => !c.approvals[x])
  // 문서 상태: done(승인) · pending(보낸 승인 · 거절 처리 중 — (v1.7) 뒤 문서 승인과 함께 승인될 앞 문서도) · missing(문서 없음) ·
  // locked(차례 아님 — v1.6 이하 시트) · later((v1.7) 차례 아님 — 승인하면 앞 문서도 함께) · rejected(거절됨 — 차례) · todo(차례)
  function apprState(c, d) {
    if (c.approvals[d]) return 'done'
    const busyEv = eventsOf(c.key).filter((e) => (e.kind === 'approve' || e.kind === 'reject') && busyStatus(evStatus(e)))
    if (busyEv.some((e) => approveDoc(e) === d)) return 'pending'
    if (!hasDoc(c, d)) return 'missing'
    if (d !== 'proposal' && priorHeld(c)) return 'hold' // (v1.36)
    const cum = cumulative()
    if (cum && busyEv.some((e) => e.kind === 'approve' && APPR_DOCS.indexOf(approveDoc(e)) > APPR_DOCS.indexOf(d))) return 'pending'
    if (turnOf(c) !== d) return cum ? 'later' : 'locked'
    return c.rejections && c.rejections[d] ? 'rejected' : 'todo'
  }
  // (v1.7) 뒤 문서(later)의 「승인」을 열 수 있는지 → { prev, why: null | [data-why, 까닭] }. 수집기와 같은 차례 — 앞 문서가 있는지 →
  // 그 역할(로그인한 사람). 앞 문서가 처리 중이면(보낸 승인 · 거절) 끝날 때까지 닫는다(거절 뒤에 곧바로 함께 승인되지 않게).
  function laterInfo(c, d) {
    const prev = prevDocs(c, d)
    const busy = prev.filter((x) => apprState(c, x) === 'pending')
    if (busy.length) return { prev, why: ['prev-pending', '앞 문서 ' + busy.join(' · ') + ' 처리를 기다려요 — 수집기가 1분 안에'] }
    const miss = prev.find((x) => !hasDoc(c, x))
    if (miss) return { prev, why: ['prev-missing', '앞 문서 ' + miss + ' 이 아직 없어요 — 작업자가 쓰면 열려요'] }
    const lack = prev.filter((x) => !can(DOC_ROLES[x]))
    if (lack.length) return { prev, why: ['prev-role', '앞 문서 ' + lack.map((x) => x + '(' + DOC_GROUP[x] + ')').join(' · ') + ' 승인이 먼저 — 그 역할이 없어요'] }
    return { prev, why: null }
  }
  const withText = (prev) => '앞 문서 ' + prev.join(' · ') + ' 도 함께 승인돼요'
  const APPR_MARK = { done: '✓', pending: '…', todo: '○', missing: '○', locked: '○', later: '○', rejected: '✕', hold: '○' }
  function apprTitle(c, d, s) {
    const a = c.approvals[d], r = c.rejections && c.rejections[d]
    return d + ' — ' + DOC_GROUP_LONG[d] + (s === 'done' ? ' 승인 · ' + (a.by || '?') + ' · ' + (isFinite(a.at) ? fmtFull(a.at) : a.atText)
      : s === 'pending' ? ' 보냄 — 수집기가 처리하는 중' : s === 'missing' ? ' — 아직 없는 문서'
        : s === 'rejected' ? ' 거절됨 · ' + (r.by || '?') + ' · ' + (isFinite(r.at) ? fmtFull(r.at) : r.atText) + ' · 까닭: ' + r.reason
          : s === 'locked' ? ' — 차례가 아님(' + turnOf(c) + ' 승인 뒤)' : s === 'later' ? ' 승인 전 — 승인하면 ' + withText(prevDocs(c, d)) : s === 'hold' ? ' — 기존 설계를 조사한 뒤에 검토' : ' 승인 전')
  }
  function apprRow(c) {
    const out = []
    APPR_DOCS.forEach((d, i) => {
      const s = apprState(c, d)
      if (i) out.push(' → ')
      out.push(el('span', { class: 'appr-i ' + s, 'data-doc': d, 'data-state': s, title: apprTitle(c, d, s) }, d + ' ' + APPR_MARK[s] + ' ' + DOC_GROUP[d]))
    })
    return out
  }
  // 카드: 거절된 문서(「spec 거절됨 — 고치는 중」) · 계획 검토 change 는 세 문서 승인 줄 · 승인 없이 구현에 들어간 change 는 「proposal 승인 전」 ·
  // 계획 검토가 아닌 검수 대기 카드는 빠진 승인을 살짝만(아무것도 막지 않음 — design.md 「맡긴 판단」)
  function apprCard(c) {
    const out = []
    if (stageOf(c.stage).end) {
      const r = c.stage === '버림' && c.rejections && c.rejections.proposal
      return r ? el('span', { class: 'appr-note rej', 'data-appr': 'rejected', title: 'proposal 거절 · ' + (r.by || '?') + ' · 까닭: ' + r.reason, text: 'proposal 거절됨 · ' + cut(r.reason, 30) }) : null
    }
    rejectedDocs(c).forEach((d) => {
      const r = c.rejections[d]
      out.push(el('span', { class: 'pill rej', 'data-rej': d, 'data-fixed': isFinite(r.fixedAt) ? '1' : null, title: d + ' 거절 · ' + (r.by || '?') + ' · 까닭: ' + r.reason,
        text: d + ' 거절됨 — ' + (isFinite(r.fixedAt) ? '고침, 다시 승인 기다림' : '고치는 중') }))
    })
    if (c.planReview) out.push(el('span', { class: 'appr', 'data-appr': 'plan' }, apprRow(c)))
    else if (!c.approvals.proposal && !isReviewStage(c.stage)) {
      out.push(el('span', { class: 'appr-note', 'data-appr': 'pre', title: 'proposal 승인 없이 구현을 시작한 change 예요 — 승인하면 기록으로 남아요(막지는 않음)', text: 'proposal 승인 전' }))
    } else if (c.stage === '검수 대기') {
      const miss = APPR_DOCS.filter((d) => hasDoc(c, d) && apprState(c, d) !== 'done' && !(c.rejections && c.rejections[d]))
      if (miss.length) out.push(el('span', { class: 'appr-note', 'data-appr': 'note', title: '승인은 기록으로만 남아요 — 검수 · Accept 를 막지 않아요', text: miss.join(' · ') + ' 승인 전' }))
    }
    return out
  }
  function apprBox(c) {
    const box = el('div', { class: 'appr-box', 'data-appr-box': c.key })
    fillAppr(box, c)
    return box
  }
  // 접힌 줄 — 문서마다 승인 · 거절 · 승인 전
  function apprBrief(c) {
    const by = (label, f) => { const l = APPR_DOCS.filter(f); return l.length ? label + ' ' + l.join(' · ') : '' }
    const rej = (d) => !c.approvals[d] && !!(c.rejections && c.rejections[d])
    return [by('승인', (d) => c.approvals[d]), by('거절', rej), by('승인 전', (d) => !c.approvals[d] && !rej(d) && hasDoc(c, d))].filter(Boolean).join(' · ') || '아직 문서 없음'
  }
  function apprLead(c) {
    const all = APPR_DOCS.every((d) => c.approvals[d])
    if (stageOf(c.stage).end) return ['end', c.stage === '버림' && c.rejections.proposal ? 'proposal 이 거절돼 버림으로 갔어요. 되살리려면 채팅으로 말해 주세요.' : '끝난 change 예요 — 승인 · 거절을 더 받지 않아요.']
    if (c.planReview) return [all ? 'done' : 'wait', all ? '계획 승인 끝 — 세 문서가 모두 승인돼 구현을 시작했어요.'
      : cumulative() ? '계획 검토 — proposal(PO) → spec(비즈니스) → design(아키텍트) 차례예요. 뒤 문서를 승인하면 아직 승인 안 된 앞 문서도 함께 승인돼요(그 역할이 다 있을 때). 셋 다 승인되면 구현을 시작해요. 받아들이지 않으면 까닭을 적어 거절해요(차례인 문서만) — proposal 거절은 버림, spec · design 거절은 작업자에게 되돌려 고치게 해요.'
        : '계획 검토 — proposal(PO) → spec(비즈니스) → design(아키텍트) 차례로 하나씩 승인해요. 셋 다 승인되면 구현을 시작해요. 받아들이지 않으면 까닭을 적어 거절해요 — proposal 거절은 버림, spec · design 거절은 작업자에게 되돌려 고치게 해요.']
    if (!c.approvals.proposal) return ['none', isReviewStage(c.stage) ? 'proposal 을 승인하면 곧바로 구현을 시작해요(계획 검토가 아닌 change). 거절하면 버림으로 가요.'
      : '이 change 는 proposal 승인 전에 구현을 시작했어요(약속 v1.5 전에 만든 change). 승인하면 기록으로 남아요 — 막지는 않아요.']
    return ['none', (cumulative() ? '문서는 proposal → spec → design 차례예요 — 뒤 문서를 승인하면 앞 문서도 함께 승인되고, 거절은 차례인 문서만 해요.'
      : '문서는 proposal → spec → design 차례로만 승인 · 거절할 수 있어요.') + ' 승인은 record.md 「## 승인」에 이름과 시각으로 남고, 계획 검토가 아니라서 검수 · Accept 를 막지 않아요.']
  }
  function fillAppr(box, c) {
    clear(box)
    const lead = apprLead(c)
    box.appendChild(el('p', { class: 'appr-lead', 'data-plan': lead[0], text: lead[1] }))
    const end = stageOf(c.stage).end
    const sendable = canSend() && S.write !== false && !end && !kindWhy('approve')
    if (kindWhy('approve') && !end) box.appendChild(el('p', { class: 'appr-why', 'data-why': 'source', text: kindWhy('approve') }))
    const busy = S.sending[c.key] || ''
    const ul = el('ul', { class: 'appr-list' })
    APPR_DOCS.forEach((d) => {
      const s = apprState(c, d), a = c.approvals[d], r = c.rejections && c.rejections[d], need = DOC_ROLES[d]
      const turn = turnOf(c)
      const mine = sendable && can(need)
      const later = s === 'later' ? laterInfo(c, d) : null // (v1.7) 뒤 문서 — 앞 문서와 함께 승인
      let right = null
      if (sendable && (s === 'todo' || s === 'rejected' || s === 'locked' || s === 'later')) {
        if (!mine) right = el('span', { class: 'appr-why', 'data-why': 'role', text: needText(need) + ' 만' })
        else {
          const locked = s === 'locked', shut = locked || !!(later && later.why)
          const noRej = !canReject()
          right = el('span', { class: 'appr-btns' }, [
            el('button', { type: 'button', class: 'btn sm primary', 'data-appr-act': d, 'data-with': later && !later.why ? later.prev.join(' ') : null, disabled: !!busy || shut,
              title: locked ? turn + ' 승인 뒤에 열려요' : later ? (later.why ? later.why[1] : withText(later.prev)) : null,
              onclick: () => approveAct(c, d) }, busy === 'approve' ? '보내는 중…' : '승인'),
            el('button', { type: 'button', class: 'btn sm danger-line', 'data-appr-rej': d, disabled: !!busy || locked || !!later || noRej,
              title: locked ? turn + ' 승인 뒤에 열려요' : later ? '거절은 차례인 문서만 — ' + turn + ' 승인 뒤에 열려요' : noRej ? '수집기가 약속 v1.5 가 되면 거절할 수 있어요' : d === 'proposal' ? '까닭을 적어 거절 — 버림으로 가요' : '까닭을 적어 거절 — 작업자에게 되돌려요',
              onclick: () => rejectAct(c, d) }, busy === 'reject' ? '보내는 중…' : '거절'),
          ])
        }
      }
      const rejLine = r && !a ? el('span', { class: 'appr-rej', 'data-rej': d }, [
        el('b', { text: '거절됨' }), ' · 까닭: ', el('q', { text: r.reason || '(까닭 없음)' }), ' · ' + (r.by || '?') + ' · ',
        el('span', { title: r.atText, text: isFinite(r.at) ? fmtFull(r.at) : r.atText }),
        end ? null : el('span', { class: 'appr-fix', 'data-fixed': isFinite(r.fixedAt) ? '1' : '0', text: isFinite(r.fixedAt) ? ' — 고침 ' + fmtFull(r.fixedAt) + ', 다시 승인 기다림' : ' — 작업자가 고치는 중' }),
      ]) : null
      ul.appendChild(el('li', { 'data-doc': d, 'data-state': s }, [
        el('span', { class: 'appr-doc' }, [el('b', { class: 'mono', text: d }), el('span', { class: 'faint small', text: DOC_GROUP_LONG[d] })]),
        el('span', { class: 'appr-st ' + s }, [
          s === 'done' ? ['✓ 승인 · ', el('b', { text: a.by || '?' }), ' · ', el('span', { title: a.atText, text: isFinite(a.at) ? fmtFull(a.at) : a.atText })]
            : s === 'pending' ? '처리 중 — 수집기가 1분 안에 적어요' : s === 'missing' ? '아직 없는 문서' : s === 'hold' ? el('span', { 'data-why': 'prior', text: surveyFailed(c) ? '기존 설계를 조사하지 못함 — 다시 조사하거나 까닭을 적으면 열려요' : '기존 설계를 조사하는 중 — 끝나면 열려요' })
              : s === 'locked' ? el('span', { 'data-why': 'order', text: '차례가 아니에요 — ' + turn + ' 승인 뒤에 열려요' })
                : s === 'later' ? (end ? '승인 안 됨' : !mine ? '승인 전 — 지금 차례는 ' + turn
                  : later.why ? el('span', { 'data-why': later.why[0], text: later.why[1] }) : el('span', { class: 'appr-with', 'data-why': 'with', text: withText(later.prev) }))
                  : s === 'rejected' ? null : end ? '승인 안 됨' : '승인 전 — 지금 차례',
          rejLine,
        ]),
        right,
      ]))
    })
    box.appendChild(ul)
    if (sendable && !canReject()) box.appendChild(el('p', { class: 'appr-why', 'data-why': 'contract', text: '거절은 수집기가 약속 v1.5 가 된 뒤에 보낼 수 있어요(지금 시트의 약속 판 ' + S.info.contract + ').' }))
    const m = S.actMsg[c.key]
    if (m && (m.kind === 'approve' || m.kind === 'reject')) box.appendChild(el('p', { class: 'act-msg' + (m.bad ? ' bad' : ''), role: 'status', text: m.text }))
  }
  function approveAct(c, d) {
    c = findChange(c.key) || c
    const s = apprState(c, d)
    const later = s === 'later' ? laterInfo(c, d) : null
    if (!can(DOC_ROLES[d]) || !(s === 'todo' || s === 'rejected' || (later && !later.why))) return
    const prev = later ? later.prev : [] // (v1.7) 함께 승인될 앞 문서
    const start = !c.planReview && (d === 'proposal' || prev.includes('proposal')) && isReviewStage(c.stage)
    const next = APPR_DOCS.find((x) => x !== d && !prev.includes(x) && !c.approvals[x])
    const note = prev.length ? '앞 문서 ' + prev.join(' · ') + ' 함께' : ''
    confirmBox({ title: d + ' 승인 — ' + DOC_GROUP_LONG[d] + (note ? ' · ' + note : ''), ok: '승인 보내기',
      body: [el('b', { text: c.key }), ' 의 ' + d + ' 문서를 ' + DOC_GROUP_LONG[d] + '(으)로 승인해요. ' +
        (prev.length ? '앞 문서 ' + prev.map((x) => x + '(' + DOC_GROUP[x] + ')').join(' · ') + ' 도 함께 승인돼요 — 수집기가 record.md 「## 승인」에 문서마다 같은 이름 · 시각으로 한 줄씩 남겨요'
          : '수집기가 record.md 「## 승인」에 이름과 시각을 한 줄로 남겨요') + '(메일 주소는 남기지 않음).' +
        (c.planReview ? (next ? ' 다음 차례는 ' + next + ' 이에요.' : ' 세 문서가 모두 승인돼 구현을 시작해요.') : start ? ' 승인하면 곧바로 구현을 시작해요.' : ''), IMPACT.confirmLine(c)] })
      .then((r) => { if (r) send(c, 'approve', 'doc=' + d, note) })
  }
  // (v1.5) 거절 — 까닭 필수(빈 까닭은 보내지 못함). proposal 거절 = 버림(PR 닫기), spec · design 거절 = 작업자에게 되돌림
  function rejectAct(c, d) {
    c = findChange(c.key) || c
    const s = apprState(c, d)
    if (!can(DOC_ROLES[d]) || !canReject() || (s !== 'todo' && s !== 'rejected')) return
    const pr = c.pr && c.pr.number && c.pr.state === 'OPEN' ? c.pr : null
    const wipe = d === 'proposal' && dropWipes() // (v1.8.1) proposal 거절 = 버림 = 지우기(보관본 14일)
    confirmBox({ title: d + ' 거절 — ' + (d === 'proposal' ? '버림' : '작업자에게 되돌림'), ok: wipe ? '버리고 지우기' : '거절 보내기', danger: d === 'proposal', required: true,
      input: '까닭(꼭 적어 주세요 — 작업자에게 그대로 전해져요)',
      warn: wipe ? '버림으로 가요 — ' + DROP_WARN
        : d === 'proposal' ? '버림으로 가요(PR 닫기) — ' + (pr ? 'PR #' + pr.number + ' 을 닫고 ' : '') + '이 change 는 「버림」 열로 가요. 브랜치 · 작업 트리는 남아요.' : null,
      body: [el('b', { text: c.key }), ' 의 ' + d + ' 문서를 ' + DOC_GROUP_LONG[d] + '(으)로 거절해요. ' + (d === 'proposal'
        ? '수집기가 record.md 「## 승인」에 거절 줄(까닭 · 이름 · 시각)을 남기고 버림으로 보내요.'
        : '수집기가 record.md 「## 승인」에 거절 줄을 남기고 까닭을 작업자에게 보내요. 작업자가 고친 뒤 다시 승인을 받아요 — change 는 버리지 않아요.')] })
      .then((r) => { if (r && r.text) send(c, 'reject', 'doc=' + d + '\n' + r.text) })
  }

  /* ── (v1.40) 새 요청 카드 — change 로 만들기 전의 요청을 「접수」 열에(버린 것은 「버림」 열에 30일). 「받은 사건」의 propose 줄에서 바로 만든다(약속 「새 요청」 끝의 규칙) ── */
  // propose 글(약속한 꼴): 첫 줄 review=plan|none · 빈 줄 · 요청 글 · (빈 줄 · 「첨부:」 · 「- <이름> <주소>」 줄들)
  // (v1.4) 글이 없어도 된다(review=none · 빈 줄 · 첨부:). 첨부 항목 앞의 약속 낱말 kind=audio|file|link · mime=<형식> · dur=<초>
  // — 수집기 events.parse_attachment 와 같은 모양. kind 가 없으면 드라이브 파일 주소는 file, 나머지는 link
  const AUTO = 'auto' // (v1.4) propose key — 저장소 미정(「알아서 정하기」)
  const ATT_KINDS = ['audio', 'file', 'link']
  const ATT_TOKEN = /^(kind|mime|dur)=(\S+)$/
  const MIME_RE = /^[a-z0-9][a-z0-9.+-]*\/[a-z0-9][a-z0-9.+-]*$/
  const DRIVE_FILE = /^https:\/\/drive\.google\.com\/file\/d\/[A-Za-z0-9_-]+/
  const ATT_NAME = { audio: '음성', file: '파일', link: '링크' }
  function parseAttLine(line) {
    const s = String(line || '').trim()
    if (s.indexOf('- ') !== 0) return null
    const body = s.slice(2).trim()
    const k = body.search(/\S+$/)
    const url = k >= 0 ? body.slice(k) : ''
    if (!/^https?:\/\//.test(url)) return null
    let rest = body.slice(0, k).trim()
    const meta = {}
    while (rest) {
      const m = /^(\S+)\s*([\s\S]*)$/.exec(rest)
      const t = ATT_TOKEN.exec(m[1])
      if (!t) break
      if (t[1] === 'kind' && ATT_KINDS.includes(t[2])) meta.kind = t[2]
      else if (t[1] === 'mime' && MIME_RE.test(t[2].toLowerCase())) meta.mime = t[2].toLowerCase()
      else if (t[1] === 'dur' && /^\d{1,6}$/.test(t[2])) meta.seconds = +t[2]
      rest = m[2].trim()
    }
    const kind = meta.kind || (DRIVE_FILE.test(url) ? 'file' : 'link')
    return { name: rest || ATT_NAME[kind], url, kind, mime: meta.mime || '', seconds: meta.seconds == null ? null : meta.seconds }
  }
  function parseProposeText(t) {
    let lines = String(t || '').replace(/\r\n?/g, '\n').split('\n')
    let review = false, hint = ''
    // 첫 줄이 약속 낱말로만: review=plan|none (v1.3) · (v1.8) hint=question|task(사람이 고른 종류)
    const toks = (lines[0] || '').trim().split(/\s+/).filter(Boolean)
    const isTok = (t) => t === 'review=plan' || t === 'review=none' || t === 'hint=question' || t === 'hint=task' || EFFORT.isToken(t)
    if (toks.length && toks.every(isTok) && toks.some((t) => t.indexOf('review=') === 0)) {
      review = toks.includes('review=plan')
      hint = toks.includes('hint=question') ? 'question' : toks.includes('hint=task') ? 'task' : ''
      lines = lines.slice(1)
      if (lines.length && !lines[0].trim()) lines = lines.slice(1)
    }
    while (lines.length && !lines[lines.length - 1].trim()) lines.pop()
    let att = []
    const i = lines.map((l) => l.trim()).lastIndexOf('첨부:')
    if (i >= 0 && i + 1 < lines.length && (i === 0 || !lines[i - 1].trim())) {
      const items = lines.slice(i + 1).map(parseAttLine)
      if (items.every(Boolean)) { att = items; lines = lines.slice(0, i) }
    }
    return { review, hint, text: lines.join('\n').trim(), att }
  }
  const fmtDur = (s) => { s = Math.max(0, Math.floor(s)); return Math.floor(s / 60) + ':' + p2(s % 60) }
  // 처리 결과 「change 만듦 — <key> · <key>」(수집기가 쓰는 글 그대로 — v1.4 key 여럿은 「 · 」)
  function madeKeys(result) {
    const m = /^change 만듦 — (.+)$/.exec(str(result))
    return m ? m[1].split(/\s+·\s+/).map(str).filter((k) => /^[^/\s]+\/[^/\s]+$/.test(k)) : null
  }
  const REQ_DROPPED = /^요청 버림 — (\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}) · (.+?)(?: · ([\s\S]+))?$/ // 수집기가 쓰는 글 그대로: 때 · 이름 · 까닭
  const REQ_END_MS = 30 * 86400000 // 버린 요청이 「버림」 열에 남는 동안(끝난 change 와 같음)
  const isReqKey = (k) => /^(row:\d+|new:.+)$/.test(str(k))
  /* 요청 카드 목록 — 정렬 · 단계 셈에 쓰는 이름(key · stage · updatedAt …)은 change 와 같고 `rq` 가 있다.
     key = `row:<행 번호>`(방금 보내 시트에서 아직 못 읽은 것은 `new:<때>`). 상태: wait(처리 전) · received(접수) · made(change 만듦 — 보드에 아직 없음) · bad(받지 않음 — 하루) · dropped(버림).
     질문으로 간 요청은 「질문 · 단순 작업」 칸에, change 카드가 보드에 있으면 그 카드만 보인다. */
  function reqItems() {
    if (!S.readOk) return []
    const keys = {}, out = [], now = Date.now()
    S.changes.forEach((c) => { keys[c.key] = 1 })
    S.events.concat(S.localEv).forEach((e) => {
      if (e.kind !== 'propose') return
      const st = evStatus(e), fresh = now - (isFinite(e.doneAt) ? e.doneAt : e.at) < EV_SHOW_MS, made = madeKeys(e.result), d = REQ_DROPPED.exec(e.result)
      const put = (state, more) => out.push(Object.assign({ key: e.local ? 'new:' + e.atText : 'row:' + e.row, stage: '접수', updatedAt: e.at, createdAt: e.at, dirty: 0, rq: Object.assign({ e, state, p: parseProposeText(e.text) }, more) }))
      if (d) {
        const at = parseTime(d[1] + ' ' + d[2])
        if (now - at < REQ_END_MS) { put('dropped', { by: d[3], why: d[4] || '', at }); Object.assign(out[out.length - 1], { stage: '버림', updatedAt: at }) }
      } else if (made && made.length) { if (fresh && !made.some((k) => keys[k])) put('made', { keys: made }) }
      else if (QA_MADE.test(str(e.result))) { // 질문은 「질문 · 단순 작업」 칸으로. 단순 작업은 그 카드가 이어받고, 아직 읽지 못한 사이에만 여기 남는다
        const m = QA_MADE.exec(str(e.result))
        if (m[1] === TASK_CLS && S.queuesOn && fresh && !S.qa.some((q) => q.id === m[2])) put('moving', { qa: m[2] })
      }
      else if (st === 'pending') put('wait')
      else if (e.result.indexOf('접수') === 0) put('received')
      else if (st === 'bad' && fresh) put('bad')
    })
    return out
  }
  const findReq = (key) => reqItems().find((c) => c.key === key) || null
  const reqSig = () => JSON.stringify(reqItems().map((c) => [c.key, c.rq.state, c.rq.e.result]))
  function visibleReqs() {
    if (S.type || S.level) return [] // 유형 · 영향 수준은 change 가 되어야 정해진다
    const words = S.q.toLowerCase().split(/\s+/).filter(Boolean)
    return reqItems().filter((c) => {
      const e = c.rq.e, who = whoName(e.who)
      const hay = [e.key, c.stage, c.rq.p.text, who, c.rq.why].concat(c.rq.p.att.map((a) => a.name)).join('\n').toLowerCase()
      return (!S.repo || e.key === S.repo) && (!S.only || S.only.includes(c.stage)) && (!statsOn() || !S.requester || who === S.requester) && words.every((w) => hay.includes(w))
    })
  }
  // 받은 사건만 바뀌었을 때(요청이 들어옴 · 접수됨 · 버려짐) — 보드 · 목록을 다시 그리고 열어 둔 요청의 자세히를 맞춘다
  function syncReqs() {
    if (S.readOk && S.rqSig !== reqSig()) render()
    if (isReqKey(S.open)) renderDrawer(true)
    document.querySelectorAll('.lv-body > .rq-detail').forEach((n) => { const c = findReq(n.getAttribute('data-rq-id')); if (c) n.replaceWith(rqDetail(c)) })
  }
  function voicePill(a) {
    const dur = a.seconds != null ? fmtDur(a.seconds) : '음성'
    const t = '음성 요청' + (a.seconds != null ? ' · ' + fmtDur(a.seconds) : '') + ' — 드라이브에서 열기(회사 계정) · ' + a.name
    return safeHref(a.url)
      ? el('a', { class: 'pill voice', href: a.url, target: '_blank', rel: 'noopener', 'data-voice': a.seconds == null ? '' : a.seconds, title: t, 'aria-label': t }, [el('span', { 'aria-hidden': 'true', text: '🎙' }), ' ' + dur])
      : el('span', { class: 'pill voice', 'data-voice': a.seconds == null ? '' : a.seconds, title: t }, [el('span', { 'aria-hidden': 'true', text: '🎙' }), ' ' + dur])
  }
  const RQ_TEXT = { wait: '접수 기다림', received: '접수됨', made: 'change 만듦', moving: '단순 작업으로', bad: '접수 안 됨', dropped: '버림' }
  const RQ_SUB = { wait: '1분 안에 접수해요', made: 'change 카드가 곧 보드에 나타나요', moving: '단순 작업 카드가 곧 나타나요', bad: '하루 뒤 이 열에서 사라져요', dropped: '30일 동안 이 열에 남아요' }
  function rqSub(c) {
    const x = c.rq, auto = x.e.key === AUTO
    return x.state === 'bad' ? (x.e.result ? x.e.result + ' · ' : '') + RQ_SUB.bad : x.state === 'received' ? (auto ? '작업자가 저장소를 정하고 있어요' : '작업자가 change 로 만들고 있어요') : RQ_SUB[x.state]
  }
  const rqTitle = (c) => c.rq.p.text || (c.rq.p.att.some((a) => a.kind === 'audio') ? '음성으로 보낸 요청' : c.rq.p.att.length ? '첨부로 보낸 요청' : '내용이 없는 요청')
  function rqPills(c, links) {
    const { e, p, state } = c.rq, voices = p.att.filter((a) => a.kind === 'audio'), others = p.att.length - voices.length
    return [
      el('span', { class: 'pill ev ' + (state === 'bad' ? 'bad' : state === 'made' || state === 'moving' ? 'good' : state === 'dropped' ? '' : 'wait'), 'data-rq-state': state, title: evTitle(e), text: RQ_TEXT[state] }),
      p.review ? el('span', { class: 'pill plan', 'data-review': 'plan', title: '스펙 · 설계를 먼저 검토하고 구현', text: '계획 먼저' }) : null,
      p.hint ? el('span', { class: 'pill ' + (p.hint === 'task' ? 'cls-t' : 'cls-q'), 'data-hint': p.hint, title: '보낸 사람이 고른 종류', text: p.hint === 'task' ? '작업으로' : '질문으로' }) : null,
      links ? null : voices.map((a) => el('span', { class: 'pill voice', 'data-voice': a.seconds == null ? '' : a.seconds, title: '음성 — 자세히에서 열기' }, [el('span', { 'aria-hidden': 'true', text: '🎙' }), ' ' + (a.seconds == null ? '음성' : fmtDur(a.seconds))])),
      others && !links ? el('span', { class: 'pill', 'data-att': others, title: p.att.filter((a) => a.kind !== 'audio').map((a) => a.name).join(', '), text: '첨부 ' + others }) : null,
    ]
  }
  const rqRepo = (c) => (c.rq.e.key === AUTO ? '저장소 미정' : c.rq.e.key)
  const rqWho = (c, cls) => el('span', { class: cls, title: fmtFull(c.rq.e.at) }, [whoName(c.rq.e.who) + ' · ', el('span', { 'data-t': isFinite(c.rq.e.at) ? c.rq.e.at : null }, rel(c.rq.e.at))])
  function rqCard(c, st) {
    return el('button', { type: 'button', class: 'kc rq-card ' + st.cls + (st.end ? ' compact' : ''), 'data-rq-id': c.key, 'data-rq': c.rq.state, 'data-repo': c.rq.e.key, 'aria-haspopup': 'dialog', onclick: (e) => openDetail(c.key, e.currentTarget) }, [
      el('span', { class: 'kc-top' }, [el('span', { class: 'kc-key', text: '새 요청 · ' + rqRepo(c) })]),
      el('span', { class: 'kc-title', text: rqTitle(c) }),
      el('span', { class: 'rq-sub', text: rqSub(c) }),
      el('span', { class: 'kc-meta' }, [rqWho(c, 'kc-when'), rqPills(c)]),
    ])
  }
  function rqRow(c) {
    const open = !!S.lvOpen[c.key], id = 'lv-' + c.key.replace(/[^A-Za-z0-9_-]/g, '_'), st = stageOf(c.stage)
    const body = el('div', { class: 'lv-body', id, hidden: !open }, open ? [rqDetail(c)] : [])
    const toggle = el('button', { type: 'button', class: 'lv-toggle', 'aria-expanded': String(open), 'aria-controls': id, onclick: () => { if (open) delete S.lvOpen[c.key]; else S.lvOpen[c.key] = 1; li.replaceWith(rqRow(findReq(c.key) || c)); refreshFlow(); const n = document.querySelector('.lv-card[data-rq-id="' + CSS.escape(c.key) + '"] .lv-toggle'); if (n) n.focus() } }, [
      el('span', { class: 'lv-main' }, [
        el('span', { class: 'lv-top' }, [el('span', { class: 'lv-key', text: '새 요청 · ' + rqRepo(c) }), stageChip(c), rqPills(c)]),
        el('span', { class: 'lv-title', text: rqTitle(c) }),
        el('span', { class: 'lv-meta' }, [rqWho(c, ''), el('span', { text: rqSub(c) })]),
      ]),
      svgIcon('M6 9l6 6 6-6', 'lv-chev'),
    ])
    const li = el('li', { class: 'lv-card ' + st.cls + (open ? ' is-open' : ''), 'data-rq-id': c.key, 'data-rq': c.rq.state, 'data-flow-key': c.key }, [toggle, body])
    return li
  }
  // 자세히 — 요청 글 · 보낸 사람 · 첨부 · 버리기. change 에만 있는 것(Accept · 피드백 · 승인 · 보류 · 질문하기)은 없다
  function rqDetail(c) {
    const { e, p, state, keys } = c.rq
    const dl = el('dl', { class: 'kv' })
    const put = (k, v) => { dl.appendChild(el('dt', { text: k })); dl.appendChild(el('dd', null, v)) }
    put('상태', el('span', { class: state === 'bad' ? 'bad-ink' : null, 'data-rq-result': '1', text: state === 'dropped' ? fmtFull(c.rq.at) + ' · ' + c.rq.by + (c.rq.why ? ' · ' + c.rq.why : '') : e.result || RQ_TEXT[state] }))
    put('저장소', rqRepo(c))
    put('보낸 사람', el('span', { title: e.who, text: whoName(e.who) }))
    put('보낸 때', fmtFull(e.at) + ' · ' + rel(e.at))
    if (keys) put('만든 change', keys.map((k) => el('span', { class: 'pill key', 'data-made-key': k, text: k })))
    const [pics, rest] = splitPics(p.att)
    if (pics.length) put('그림', picRow(pics, 'rq:' + c.key, 'is-sm'))
    if (rest.length) put('첨부', el('ul', { class: 'rq-att' }, rest.map((a) => el('li', null, a.kind === 'audio' ? [voicePill(a), ' ' + a.name] : safeHref(a.url) ? el('a', { class: 'lnk', href: a.url, target: '_blank', rel: 'noopener noreferrer', text: a.name }) : a.name))))
    return el('div', { class: 'detail rq-detail', 'data-rq-id': c.key }, [
      el('div', { class: 'd-stage' }, [stageChip(c), rqPills(c, true), el('span', { class: 'd-stage-desc', text: rqSub(c) })]),
      secTitle('요청'),
      p.text ? el('p', { class: 'req-body rq-full', text: p.text }) : el('p', { class: 'faint small', text: '글 없이 첨부만 보낸 요청이에요.' }),
      secTitle('정보'), dl,
      state === 'dropped' || state === 'made' || state === 'moving' ? null : rqActs(c),
    ])
  }
  function rqActs(c) {
    if (!contractAtLeast('1.40')) return null // 옛 수집기는 요청 버리기를 모른다
    const why = c.key.indexOf('row:') !== 0 ? '요청이 시트에 기록되면 버릴 수 있어요. 잠시만 기다려 주세요.' : sendWhy(['po'], 'request-drop')
    const busy = S.sending[c.key], last = eventsOf(c.key).filter((e) => e.kind === 'request-drop').pop(), st = last && evStatus(last), m = S.actMsg[c.key]
    const msg = busy ? '' : st === 'pending' ? '버리는 중이에요. 1분 안에 처리해요.' : st === 'bad' ? '버리지 못했어요 — ' + last.result : m && m.bad ? m.text : ''
    return [secTitle('요청 버리기'), el('div', { class: 'act-row' }, [
      el('button', { type: 'button', class: 'btn danger', 'data-rq-drop': c.key, disabled: !!(why || busy || st === 'pending'), title: why || null, onclick: () => dropReq(c) },
        [el('b', { text: busy ? '보내는 중…' : '버리기' }), el('span', { class: 'act-sub', text: 'change 로 만들지 않음' })])]),
    why ? el('p', { class: 'act-why', 'data-why': 'request-drop', text: why }) : null,
    el('p', { class: 'act-msg' + (st === 'bad' || (m && m.bad) ? ' bad' : ''), role: 'status', text: msg })]
  }
  function dropReq(c) {
    confirmBox({ title: '요청 버리기 — change 로 만들지 않음', ok: '버리기', danger: true, input: '까닭(선택 — 작업자에게 전해져요)',
      body: [el('b', { text: cut(rqTitle(c), 60) }), ' 요청을 버려요. 「버림」 열에 30일 동안 남아요.'] })
      .then((r) => { if (r) send(c, 'request-drop', 'at=' + c.rq.e.atText + (r.text ? '\n' + r.text : '')) })
  }

  /* ── (Q-1229-06) 단순 작업 카드 — 「질문」 탭의 분류 「단순 작업」을 보드 · 목록에 보인다 ──
     따로 저장하는 것은 없다: 열은 그 항목의 상태에서 끌어낸다. 접수 → 「접수」 · 답하는 중 → 「구현 중」 · 답함 · 못 함 → 「검수 대기」(확인할 때까지) ·
     확인함 → 「종료」(30일). 다시 요청해 새 번호가 이어받은 것도 「종료」. change 로 옮긴 것은 그 change 카드만. change 통계(요약 칸 · 통계 보기)에는 넣지 않는다. */
  const TASK_CLS = '단순 작업', TASK_STAGE = { 접수: '접수', '답하는 중': IMPL, 답함: REVIEW, '못 함': REVIEW, 확인함: '종료' }
  const TASK_ST = { '답하는 중': '작업 중', 답함: '다 됨' } // 화면 이름만 — 저장하는 값은 그대로
  const TASK_LINK_MS = 3 * 60000 // 새 요청이 단순 작업으로 이어질 때 두 탭이 따로 읽히는 틈
  const isTaskKey = (k) => /^Q-\d{4}-\d{2,3}$/.test(str(k))
  const isTask = (q) => q.cls === TASK_CLS
  const qaStName = (q) => (isTask(q) && TASK_ST[q.status]) || q.status
  const qaEvName = (q, kind) => (isTask(q) && kind === 'qa-followup' ? '다시 요청' : QA_EV[kind])
  const qaPend = (q) => eventsOf(q.id).filter((e) => QA_EV[e.kind] && evStatus(e) === 'pending').pop()
  function taskItems() {
    if (!S.readOk) return []
    const now = Date.now(), linked = {}, next = {}, open = reqItems().some((c) => c.rq.state === 'wait' || c.rq.state === 'received')
    S.events.forEach((e) => { const m = e.kind === 'propose' && QA_MADE.exec(str(e.result)); if (m) linked[m[2]] = 1 })
    S.qa.forEach((q) => { if (q.follow) next[q.follow] = q.id })
    return S.qa.filter(isTask).map((q) => {
      let stage = TASK_STAGE[q.status]
      if (stage === REVIEW && next[q.id]) stage = '종료'
      const t = Math.max(q.ackAt || 0, q.answeredAt || 0, q.at || 0)
      if (!stage || (stage === '종료' && now - t > REQ_END_MS)) return null
      // 요청 카드가 아직 「접수」에 있는 동안은 그 카드만(어느 요청인지 이어진 줄을 곧 읽는다)
      if (open && q.source === '대시보드' && !q.follow && !linked[q.id] && now - q.at < TASK_LINK_MS) return null
      return { key: q.id, stage, updatedAt: t, createdAt: q.at, dirty: 0, tk: q, next: next[q.id] || '' }
    }).filter(Boolean)
  }
  const findTask = (key) => taskItems().find((c) => c.key === key) || null
  const tkState = (c) => JSON.stringify([c.stage, c.tk, c.next, S.sending[c.key], S.qMsg[c.key], eventsOf(c.key).map((e) => [e.kind, e.result])])
  const taskSig = () => taskItems().map(tkState).join('\n')
  function visibleTasks() {
    if (S.type || S.level || S.requester) return [] // 유형 · 영향 수준 · 요청자는 change 에만 있다
    const words = S.q.toLowerCase().split(/\s+/).filter(Boolean)
    return taskItems().filter((c) => {
      const q = c.tk, hay = [q.id, q.cls, c.stage, qaStName(q), q.text, q.interpret, q.answer, q.change].join('\n').toLowerCase()
      return (!S.repo || q.change.split('/')[0] === S.repo) && (!S.only || S.only.includes(c.stage)) && words.every((w) => hay.includes(w))
    })
  }
  // 질문 큐나 받은 사건이 바뀌었을 때 — 보드 · 목록과 열어 둔 자세히를 맞춘다
  function syncTasks() {
    if (!S.readOk || S.tkSig === undefined) return
    if (S.tkSig !== taskSig()) render()
    if (isReqKey(S.open) && !findReq(S.open)) renderDrawer(true)
    if (isTaskKey(S.open)) { const c = findTask(S.open); if (S.drawerTk !== (c ? tkState(c) : '')) renderDrawer(true) }
  }
  const tkTitle = (c) => c.tk.text || c.tk.interpret || '(글 없음)'
  const tkPlain = (t) => firstLine(t).replace(/^[#>*\s-]+/, '').replace(/[*`]+/g, '') // 마크다운 표시를 뺀 첫 줄
  function tkSub(c) {
    const q = c.tk
    if (c.next) return '이어서 ' + c.next + '로 다시 요청했어요'
    if (q.status === '접수') return '작업자가 곧 시작해요'
    if (q.status === '답하는 중') return q.interpret || '작업자가 진행 중이에요'
    return (q.status === '못 함' ? '이유 — ' : '결과 — ') + (tkPlain(q.answer) || '적은 글이 없어요')
  }
  const tkPills = (c) => [el('span', { class: 'pill cls-t', 'data-cls': TASK_CLS, title: 'OpenSpec change 를 만들지 않고 바로 하는 작은 일', text: TASK_CLS }),
    el('span', { class: 'pill ' + qaStCls(c.tk.status), 'data-tk-status': c.tk.status, text: qaStName(c.tk) })]
  const tkWhen = (c, cls) => el('span', { class: cls, title: fmtFull(c.updatedAt), 'data-t': c.updatedAt, text: rel(c.updatedAt) })
  function tkCard(c, st) {
    return el('button', { type: 'button', class: 'kc tk-card ' + st.cls + (st.end ? ' compact' : ''), 'data-tk-id': c.key, 'data-tk': c.tk.status, 'aria-haspopup': 'dialog', onclick: (e) => openDetail(c.key, e.currentTarget) }, [
      el('span', { class: 'kc-top' }, [el('span', { class: 'mono kc-key', text: c.key })]),
      el('span', { class: 'kc-title', text: tkTitle(c) }),
      el('span', { class: 'rq-sub', text: tkSub(c) }),
      el('span', { class: 'kc-meta' }, [tkWhen(c, 'kc-when'), tkPills(c)]),
    ])
  }
  // 「검수 대기」 카드 아래 줄 — 확인함 · 다시 요청(자세히의 단추와 같은 길). 처리되는 동안은 거둔다(테두리가 흐름)
  function tkActs(c) {
    const q = c.tk
    if (c.stage !== REVIEW || qaPend(q) || sendWhy(ROLES)) return null
    const busy = S.sending[c.key], bad = qaMsg(q)
    return el('div', { class: 'kc-mk kc-rv', 'data-tk-row': c.key }, [
      bad && bad.bad ? el('span', { class: 'kc-mk-lead bad', role: 'status', text: bad.text }) : el('span', { class: 'kc-mk-lead', text: q.status === '못 함' ? '하지 못했어요. 이유를 봐 주세요.' : '결과를 확인해 주세요.' }),
      el('div', { class: 'mk-acts' }, [['qa-ack', 'primary', '확인함'], ['qa-followup', '', '다시 요청']].map(([kind, cls, label]) => el('button', { type: 'button', class: 'btn sm ' + cls, 'data-tk-act': kind, disabled: !!busy,
        onclick: (e) => { e.stopPropagation(); qaAct(q, kind) } }, busy === kind ? '보내는 중…' : label))),
    ])
  }
  function tkListRow(c) {
    const open = !!S.lvOpen[c.key], id = 'lv-' + c.key, st = stageOf(c.stage)
    const toggle = el('button', { type: 'button', class: 'lv-toggle', 'aria-expanded': String(open), 'aria-controls': id, onclick: () => { if (open) delete S.lvOpen[c.key]; else S.lvOpen[c.key] = 1; li.replaceWith(tkListRow(findTask(c.key) || c)); refreshFlow(); const n = document.querySelector('.lv-card[data-tk-id="' + c.key + '"] .lv-toggle'); if (n) n.focus() } }, [
      el('span', { class: 'lv-main' }, [
        el('span', { class: 'lv-top' }, [el('span', { class: 'mono lv-key', text: c.key }), stageChip(c), tkPills(c)]),
        el('span', { class: 'lv-title', text: tkTitle(c) }),
        el('span', { class: 'lv-meta' }, [tkWhen(c, ''), el('span', { text: tkSub(c) })]),
      ]),
      svgIcon('M6 9l6 6 6-6', 'lv-chev'),
    ])
    const li = el('li', { class: 'lv-card ' + st.cls + (open ? ' is-open' : ''), 'data-tk-id': c.key, 'data-tk': c.tk.status, 'data-flow-key': c.key }, [toggle, el('div', { class: 'lv-body', id, hidden: !open }, open ? [tkDetail(c)] : []), askSlot(c)])
    return li
  }
  function tkDetail(c) {
    const q = c.tk, dl = el('dl', { class: 'kv' }), links = lineLinks(q.related)
    const put = (k, v) => { dl.appendChild(el('dt', { text: k })); dl.appendChild(el('dd', null, v)) }
    const go = (id) => el('button', { type: 'button', class: 'pill key on', 'data-tk-go': id, onclick: (e) => (findTask(id) ? openDetail(id, e.currentTarget) : (closeDetail(), showQa(id))) }, id)
    put('받은 때', fmtFull(q.at) + (q.source ? ' · ' + q.source : ''))
    if (isFinite(q.answeredAt)) put(q.status === '못 함' ? '못 한 때' : '다 된 때', fmtFull(q.answeredAt))
    if (isFinite(q.ackAt)) put('확인한 때', fmtFull(q.ackAt))
    if (q.follow) put('앞 작업', go(q.follow))
    if (c.next) put('이어서 요청', go(c.next))
    if (q.change) put('관련 change', findChange(q.change) ? el('button', { type: 'button', class: 'pill key on', onclick: (e) => openDetail(q.change, e.currentTarget) }, q.change) : q.change)
    if (links.length) put('관련', links.map((l, i) => [i ? ' · ' : '', safeHref(l.url) ? el('a', { class: 'lnk', ...picAttrs(l.url, l.text || l.ctx), href: l.url, target: '_blank', rel: 'noopener noreferrer', text: l.text || l.ctx || l.url }) : l.url]))
    return el('div', { class: 'detail tk-detail', 'data-tk-detail': c.key }, [
      askBox(c, 'wait'),
      el('div', { class: 'd-stage' }, [stageChip(c), tkPills(c)]),
      secTitle('요청'), el('p', { class: 'req-body rq-full', text: tkTitle(c) }),
      q.interpret && q.text ? [secTitle('작업자가 이해한 내용'), el('p', { class: 'req-body rq-full', text: q.interpret })] : null,
      q.answer ? [secTitle(q.status === '못 함' ? '못 한 이유' : '결과'), mdBox(q.answer, 'req-body md')] : null,
      secTitle(c.stage === REVIEW ? '확인' : '할 수 있는 것'), qaActs(q, qaPend(q)),
      askBox(c, 'done'),
      secTitle('정보'), dl,
    ])
  }

  /* ── (v1.3) 새 요청(서랍) — 「받은 사건」에 propose 한 줄. 파일은 보내는 사람의 드라이브에 올려 첨부 줄로 ──
     (v1.4) 저장소는 기본 「알아서 정하기」(key auto) · 그 자리에서 음성 녹음(보낼 때 드라이브에) · 글 · 음성 · 파일 · 링크 가운데 하나만 있어도 보냄 */
  const NR = { open: false, opener: null, files: [], sending: false, seq: 0, failed: false, voice: null, loaded: false,
    research: null, stash: null, rsDraft: {} } // (v1.8) research = 연구 요청으로 연 change key · stash = 새 요청 글(돌려놓을 것) · rsDraft = change 마다 쓰던 연구 글
  const DRAFT_KEY = 'change-board-new-draft'
  const UP = (SRC && SRC.UPLOAD) || { MAX_FILES: 20, MAX_BYTES: 5 * 1024 * 1024 * 1024, FOLDER: 'change 보드 첨부' }
  const cleanName = (s) => String(s == null ? '' : s).replace(/\s+/g, ' ').trim()
  function repoOptions() {
    if (S.info.repos && S.info.repos.length) return S.info.repos.filter((r) => r.short !== AUTO).map((r) => ({ short: r.short, repo: r.repo }))
    const seen = {}
    S.changes.forEach((c) => { if (c.repoShort && c.repoShort !== AUTO && !(c.repoShort in seen)) seen[c.repoShort] = c.repo && c.repo !== c.repoShort ? c.repo : '' })
    return Object.keys(seen).sort().map((k) => ({ short: k, repo: seen[k] }))
  }
  function newWhy() {
    if (!canSend()) return S.preview ? '미리 보기에서는 보내지 않아요' : '이 화면에서는 보낼 수 없어요'
    if (kindWhy('propose')) return kindWhy('propose')
    if (S.write === false) return '시트 「받은 사건」에 쓸 수 있는 사람만 보낼 수 있어요'
    if (!can(ROLES)) return '역할이 있는 사람(PO · UI/UX · 아키텍트)만 보낼 수 있어요 — 역할은 시트 주인이 「역할」 탭에 넣어요'
    return ''
  }
  function updateNewBtn() {
    const b = $('newReqBtn')
    if (!b) return
    b.hidden = !S.readOk || S.preview || !(SRC && SRC.send) || !!kindWhy('propose')
    const why = mcAllowed() ? '' : newWhy()
    b.disabled = !!why
    b.title = why || '새 요청 — ' + (LOCAL ? '글 · 링크를 이 컴퓨터의 사건 장부에' : '글 · 음성 · 첨부를 시트 「받은 사건」에') + ' 한 줄로 보내요(저장소는 알아서 정해도 돼요)'
    b.setAttribute('data-why', why ? (S.write === false ? 'write' : 'role') : '')
    const up = !!(SRC && SRC.upload) // 이 컴퓨터의 화면은 올릴 곳(드라이브)이 없다 — 글 · 링크만
    $('nrVoiceField').hidden = $('nrFileField').hidden = !up; $('nrNoUpload').hidden = up
    if (LOCAL) { $('nrWhere').textContent = '이 컴퓨터의 사건 장부에 한 줄'; $('nrTextHint').textContent = '(글이나 링크 가운데 하나만 있어도 돼요)'; if (!NR.research && !NR.scout) $('nrText').placeholder = NR_PH }
    if (NR.open) { $('mcSwitch').hidden = !mcAllowed(); fillNewFoot() }
  }
  function fillNewRepos() {
    const sel = $('nrRepo'), keep = sel.value
    const opts = repoOptions()
    clear(sel).appendChild(el('option', { value: AUTO }, '알아서 정하기 — 작업자가 내용을 보고 정해요'))
    opts.forEach((o) => sel.appendChild(el('option', { value: o.short }, o.repo ? o.short + ' — ' + o.repo : o.short)))
    sel.value = opts.some((o) => o.short === keep) ? keep : AUTO
  }
  function loadDraft() {
    let d = {}
    try { d = JSON.parse(localStorage.getItem(DRAFT_KEY) || '{}') || {} } catch (e) { d = {} }
    // 저장소는 이 페이지에서 처음 열 때만 쓰던 것으로(기본 「알아서 정하기」)
    if (!NR.loaded && d.repo && repoOptions().some((o) => o.short === d.repo)) $('nrRepo').value = d.repo
    NR.loaded = true
    if (!$('nrText').value && d.text) $('nrText').value = String(d.text)
    if (!$('nrLinks').value && d.links) $('nrLinks').value = String(d.links)
    if (d.review === true) $('nrReview').checked = true
    if (d.kind === 'question' || d.kind === 'task') $('nrKind').value = d.kind
    syncKind()
  }
  // (v1.8) 종류: 알아서 · 질문 · 작업 — 약속 v1.8 시트에서만(옛 수집기는 hint 낱말을 모른다). 질문 · 작업은 OpenSpec 없이 가므로 「계획 먼저」를 닫는다
  function syncKind() {
    const on = contractAtLeast('1.8')
    $('nrKindField').hidden = !on
    if (!on) $('nrKind').value = ''
    const k = $('nrKind').value
    $('nrReview').disabled = !!k
    if (k) $('nrReview').checked = false
    $('nrReviewHint').textContent = k ? '질문 · 작업은 OpenSpec 없이 답하거나 바로 해요 — 계획 검토는 change 에만 있어요.'
      : '켜면 change 를 만든 뒤 proposal(PO) · spec(비즈니스) · design(아키텍트) 승인을 받은 다음에 구현해요. 끄면 바로 구현해요.'
  }
  function saveDraft() {
    try { localStorage.setItem(DRAFT_KEY, JSON.stringify({ repo: $('nrRepo').value, text: $('nrText').value, review: $('nrReview').checked, links: $('nrLinks').value, kind: $('nrKind').value })) } catch (e) { /* 없음 */ }
  }
  // (v1.8) 새 요청 서랍을 연구 요청으로 연다 — 저장소 · 종류 · 음성 · 계획 먼저는 숨기고, 글(필수) · 첨부 · 링크만. 쓰던 새 요청은 닫을 때 그대로 돌려놓는다
  const NR_PH = '무엇이 불편한지, 무엇을 바라는지 적어 주세요. 적은 글이 그대로 proposal 의 「요청」이 돼요.' + (LOCAL ? '' : ' 말로 하려면 아래 「녹음」을 누르세요. 화면 캡처는 여기에 붙여 넣으면 바로 첨부돼요.')
  const RS_PH = '무엇이 걱정되는지, 무엇을 확인하고 싶은지 적어 주세요. 예: 이 설계로 동시 편집이 정말 되나요? 다른 제품은 어떻게 하나요? 화면 캡처는 여기에 붙여 넣으면 바로 첨부돼요.'
  function openResearch(c, opener) {
    if (!c || researchWhy(c) || NR.open) return
    NR.stash = { text: $('nrText').value, links: $('nrLinks').value, files: NR.files, voice: NR.voice }
    const d = NR.rsDraft[c.key] || {}
    NR.research = c.key
    NR.files = d.files || []
    NR.voice = null
    $('nrText').value = d.text || ''
    $('nrLinks').value = d.links || ''
    $('nrText').placeholder = RS_PH
    $('nrRsSub').textContent = c.key + ' — 우려 · 질문을 보내면 작업자가 조사해 research/ 에 「가능 · 조건부 가능 · 불가」 보고서를 남겨요'
    document.querySelector('.nr-drawer').classList.add('nr-research')
    S.touched = NR.open = true
    pushLayer('new', () => closeNew(true)) // (뒤로 가기 = 닫기)
    NR.opener = opener || null
    $('toast').hidden = true
    renderNrFiles()
    nrMsg('')
    $('newDrawer').hidden = false
    document.body.style.overflow = 'hidden'
    fillNewFoot()
    setTimeout(() => { $('nrText').focus() }, 30)
  }
  function leaveResearch(sent) {
    const key = NR.research
    if (!key) return
    if (sent) delete NR.rsDraft[key]
    else NR.rsDraft[key] = { text: $('nrText').value, links: $('nrLinks').value, files: NR.files }
    const st = NR.stash || {}
    $('nrText').value = st.text || ''
    $('nrLinks').value = st.links || ''
    NR.files = st.files || []
    NR.voice = st.voice || null
    NR.stash = null
    NR.research = null
    $('nrText').placeholder = NR_PH
    document.querySelector('.nr-drawer').classList.remove('nr-research')
    leaveScoutReq() // (v1.14) 조사 요청으로 열었으면 그 표시도
    renderNrFiles(); renderVoice()
  }
  const nrWhy = () => (NR.scout ? scoutReqWhy() : NR.research ? researchWhy(findChange(NR.research)) : newWhy()) // (v1.14 조사 요청)
  // (v1.35) 쓰던 글이 있으면 지우지 않고 그 아래에 이어 붙인다
  function prefillNew(opt) {
    const t = $('nrText'), cur = t.value.trim()
    if (!cur.includes(opt.text.trim())) t.value = (cur ? cur + '\n\n' : '') + opt.text
    if (repoOptions().some((o) => o.short === opt.repo)) $('nrRepo').value = opt.repo
    setTimeout(() => { t.setSelectionRange(t.value.length, t.value.length) }, 40)
  }
  function openNew(opener, opt) {
    if (NR.open || (newWhy() && !mcAllowed())) return
    S.touched = NR.open = true
    pushLayer('new', () => closeNew(true)) // (뒤로 가기 = 닫기)
    NR.opener = opener || null
    $('toast').hidden = true
    fillNewRepos()
    loadDraft()
    if (opt && opt.text) prefillNew(opt) // (v1.35) 원칙에 대한 의견
    $('mcSwitch').hidden = !mcAllowed()
    if (mcAllowed() && (newWhy() || opt?.maintenance)) mcStart(opt?.maintenance || 'open', opt?.item)
    renderNrFiles()
    renderVoice()
    nrMsg('')
    $('newDrawer').hidden = false
    document.body.style.overflow = 'hidden'
    fillNewFoot()
    if (!(opt && opt.noFocus)) setTimeout(() => { $(NR.mc ? 'mcText' : 'nrText').focus() }, 30) // (되살려 저절로 열 때는 휴대폰 자판을 띄우지 않는다)
  }
  /* ── (2026-12-19 dashboard-resumable-upload) 새로 고침 · 다시 열기 뒤 — 이 기기에 남은 올리던 첨부를 서랍에 되살려 이어 올린다 ──
     휴대폰 브라우저는 뒤에 둔 탭을 지웠다가 돌아오면 다시 읽는다(안드로이드 크롬). 「보내기」를 누른 뒤 올리던 파일 · 음성은 sheets.js 가 IndexedDB 에
     두었으므로(파일 · 세션 · 드라이브가 받은 바이트) 첫 읽기가 끝나면 서랍에 되살린다. 최근(30분 안)에 올리던 것이면 서랍을 열고 곧바로 이어 올린다 —
     다 올라가면 「보내기」를 다시 누른다(되살린 뒤 저절로 보내지 않는다 — 보낸 줄이 두 번 생기지 않게). 오래된 것은 목록에만 두고 보낼 때 이어 올린다. */
  const RESTORE_RECENT_MS = 30 * 60000
  function restoreUploads() {
    if (!SRC || !SRC.pendingUploads || S.preview) return
    Promise.resolve().then(() => SRC.pendingUploads()).then((list) => {
      if (!list || !list.length) return
      const now = Date.now(), resume = []
      let recent = false, n = 0
      list.forEach((p) => {
        const live = now - (p.touchedAt || 0) < RESTORE_RECENT_MS
        const base = { name: p.name, size: p.size || 0, state: p.result ? 'done' : 'ready', sent: p.offset || 0, sending: 0, wait: false, err: '',
          shareError: (p.result && p.result.shareError) || '', upKey: p.key, file: p.file, restored: true }
        if (p.kind === 'audio') {
          if (NR.voice) return
          const blob = p.file
          NR.voice = Object.assign(base, { blob, url: blob ? URL.createObjectURL(blob) : '', mime: p.type || 'audio/webm', seconds: p.seconds || 0, driveUrl: (p.result && p.result.url) || '' })
          if (!p.result && blob && live) resume.push([NR.voice, true])
        } else {
          if (NR.files.length >= UP.MAX_FILES || NR.files.some((x) => x.upKey === p.key)) return
          const it = Object.assign(base, { id: ++NR.seq, name: cleanName(p.name) || '파일', mime: p.type || '', big: false, url: (p.result && p.result.url) || '', pasted: false, fresh: false })
          NR.files.push(it)
          if (!p.result && p.file && live) resume.push([it, false])
        }
        n++
        if (live) recent = true
      })
      if (!n) return
      if (recent && !NR.open && !S.open && !newWhy()) openNew(null, { noFocus: true }) // (주소로 자세히 보기를 열었으면 서랍은 열지 않고 목록에만)
      renderNrFiles(); renderVoice(); fillNewFoot()
      if (NR.open) nrMsg(resume.length ? '새로 고침 전에 올리던 첨부 ' + n + '개를 받은 데부터 이어 올려요 — 다 올라가면 「보내기」를 눌러 주세요(누르면 기다렸다 보내요).'
        : '새로 고침 전에 붙인 첨부 ' + n + '개를 되살렸어요 — 「보내기」를 누르면 받은 데부터 이어 올려요.')
      let chain = Promise.resolve()
      // (차례가 오기 전에 뺐거나 「보내기」가 먼저 맡았으면 건너뜀)
      resume.forEach(([f, v]) => { chain = chain.then(() => (f.state === 'ready' && (v ? NR.voice === f : NR.files.includes(f)) ? upOne(f, v) : null)) })
      chain.then(() => { if (NR.open && !NR.sending) fillNewFoot() })
    }, () => {})
  }
  function closeNew(fromBack) {
    if (!NR.open) return
    if (NR.mc?.busy) { nrMsg('접수가 끝나면 닫을 수 있습니다.'); return }
    if (fromBack !== true) popLayer('new')
    if (NR.mc) mcEnd()
    // 녹음 중이면 멈추고 그 녹음은 남긴다(다시 열면 그대로) · 마이크를 묻는 중이면 그만둔다
    if (VO.rec && VO.rec.recorder) stopVoice()
    else if (VO.rec) { VO.rec = null; renderVoice() }
    NR.open = false
    const rsBack = NR.research && NR.opener && NR.opener.isConnected ? NR.opener : null
    leaveResearch(false) // (v1.8) 연구 요청이었으면 쓰던 새 요청을 돌려놓는다(연구 글은 그 change 몫으로 남김)
    saveDraft()
    clearTimeout(pasteT); $('nrPasted').textContent = ''
    $('newDrawer').hidden = true
    document.body.classList.remove('dragging')
    document.body.style.overflow = S.open ? 'hidden' : ''
    const a = $('nrAudio')
    if (a && !a.paused) { try { a.pause() } catch (e) { /* 없음 */ } }
    const back = rsBack || (NR.opener && NR.opener.isConnected ? NR.opener : $('newReqBtn'))
    if (back && !back.hidden) back.focus()
  }
  function fmtSize(n) { return n < 1024 ? n + 'B' : n < 1048576 ? Math.round(n / 1024) + 'KB' : n < 1073741824 ? (n / 1048576).toFixed(1) + 'MB' : (n / 1073741824).toFixed(1) + 'GB' }
  // 첨부에 넣는다(고르기 · 끌어다 놓기 · 붙여 넣기). 넣은 것과 한도 때문에 빠진 수를 돌려준다
  function addFiles(list, opt) {
    const r = { added: [], over: 0 }
    if (!NR.open || NR.sending) return r
    if (NR.mc) { nrMsg('유지보수 첨부는 파일 선택을 이용해 주세요.', true); return r }
    const pasted = !!(opt && opt.pasted), now = Date.now()
    Array.prototype.forEach.call(list || [], (f0) => {
      if (NR.files.length >= UP.MAX_FILES) { r.over++; return }
      const f = pasted ? pastedFile(f0, now) : f0
      const big = (f.size || 0) > UP.MAX_BYTES
      const it = { id: ++NR.seq, file: f, name: cleanName(f.name) || '파일', size: f.size || 0, mime: f.type || '', state: big ? 'bad' : 'ready', big, sent: 0, url: '', err: big ? '5GB 가 넘는 파일은 올릴 수 없어요' : '', shareError: '', pasted, fresh: pasted }
      NR.files.push(it)
      r.added.push(it)
    })
    renderNrFiles()
    r.added.forEach((it) => { it.fresh = false }) // 막 붙여 넣은 줄은 한 번만 반짝인다
    fillNewFoot()
    if (r.over) nrMsg('파일은 한 번에 ' + UP.MAX_FILES + '개까지예요 — ' + r.over + '개는 넣지 않았어요.', true)
    return r
  }

  /* ── (2026-12-06) 붙여 넣기 — 서랍이 열려 있을 때 클립보드에 그림(파일)이 있으면 첨부에 바로 넣는다 ──
     브라우저는 화면 캡처를 대개 「image.png」로 준다 → 「붙여 넣은 그림 21-05-09.png」(한국 시각)로, 이미 있는 이름이면 「(2)」를 붙인다.
     Finder 등에서 복사한 파일은 제 이름 그대로 둔다. 글이 함께 있으면(웹 · 문서에서 복사) 글은 평소대로 칸에 들어가게 둔다. */
  const PASTE_EXT = { 'image/png': 'png', 'image/jpeg': 'jpg', 'image/gif': 'gif', 'image/webp': 'webp', 'image/avif': 'avif', 'image/bmp': 'bmp', 'image/tiff': 'tiff', 'image/heic': 'heic', 'image/heif': 'heif', 'image/svg+xml': 'svg' }
  const isImage = (type) => /^image\//i.test(String(type || ''))
  function pasteName(f, ms) {
    const name = cleanName(f.name), type = String(f.type || '').toLowerCase()
    if (name && !/^image\.[a-z0-9]+$/i.test(name)) return name
    const ext = ((/\.([a-z0-9]+)$/i.exec(name) || [])[1] || PASTE_EXT[type] || (type.split('/')[1] || '').replace(/[^a-z0-9]/g, '') || 'png').toLowerCase()
    const k = kst(ms)
    return (isImage(type) || !type ? '붙여 넣은 그림 ' : '붙여 넣은 파일 ') + p2(k.getUTCHours()) + '-' + p2(k.getUTCMinutes()) + '-' + p2(k.getUTCSeconds()) + '.' + ext
  }
  function uniqueName(name) {
    const taken = (n) => NR.files.some((x) => x.name === n)
    if (!taken(name)) return name
    const m = /^(.*?)(\.[^.\s]{1,8})?$/.exec(name)
    for (let i = 2; ; i++) { const n = m[1] + ' (' + i + ')' + (m[2] || ''); if (!taken(n)) return n }
  }
  // 드라이브에 올라가는 이름도 같게 — 이름이 바뀌면 같은 바이트로 새 File 을 만든다
  function pastedFile(f, ms) {
    const name = uniqueName(pasteName(f, ms))
    if (name === f.name) return f
    try { return new File([f], name, { type: f.type || '', lastModified: f.lastModified || ms }) } catch (e) { return f }
  }
  function clipFiles(cd) {
    const out = []
    Array.prototype.forEach.call(cd.items || [], (it) => { if (it && it.kind === 'file') { const f = it.getAsFile(); if (f) out.push(f) } })
    if (!out.length) Array.prototype.forEach.call(cd.files || [], (f) => out.push(f)) // items 가 없는 브라우저(같은 파일을 두 번 넣지 않게 한쪽만)
    return out
  }
  let pasteT = null
  function pasteNote(r) {
    const n = $('nrPasted')
    const img = r.added.filter((f) => isImage(f.mime)).length, other = r.added.length - img
    const parts = []
    if (img) parts.push('그림 ' + img + '장')
    if (other) parts.push('파일 ' + other + '개')
    const said = [parts.length ? parts.join(' · ') + (other ? '를' : '을') + ' 첨부했어요.' : '',
      r.over ? '파일은 한 번에 ' + UP.MAX_FILES + '개까지예요 — ' + r.over + '개는 넣지 않았어요.' : ''].filter(Boolean).join(' ')
    clearTimeout(pasteT)
    // 같은 글이 이어져도 화면 읽기 프로그램이 다시 읽도록 한 번 비운 뒤 쓴다
    n.textContent = ''
    n.className = 'nr-pasted' + (r.over ? ' bad' : '')
    n.setAttribute('data-n', String(r.added.length))
    pasteT = setTimeout(() => {
      n.textContent = said
      pasteT = setTimeout(() => { n.textContent = '' }, r.over ? 10000 : 6000)
    }, 30)
  }
  function onPaste(e) {
    if (NR.mc || !NR.open || NR.sending) return
    const cd = e.clipboardData
    if (!cd) return
    // 서랍 안(글 칸 · 링크 칸 · 단추 등)이나 아무 데도 고르지 않은 화면에서 붙여 넣은 것만
    const t = e.target
    if (t && t.nodeType === 1 && t !== document.body && t !== document.documentElement && !$('newDrawer').contains(t)) return
    const files = clipFiles(cd)
    if (!files.length) return
    // 글이 없거나 붙여 넣은 파일 이름뿐이면(Finder 에서 파일 복사) 글 칸에 넣지 않는다. 글이 있으면 그대로 들어가게 둔다
    const names = files.map((f) => f.name)
    const text = String(cd.getData('text/plain') || '').trim()
    const onlyNames = !text || text.split(/\r?\n/).every((s) => { const x = s.trim(); return !x || names.indexOf(x) >= 0 || names.indexOf(x.split('/').pop()) >= 0 })
    if (onlyNames) e.preventDefault()
    pasteNote(addFiles(files, { pasted: true }))
  }
  // (2026-12-19 dashboard-resumable-upload) 퍼센트 = 드라이브가 받았다고 답한 바이트(sent). 끊겨 기다리는 동안은 「연결 기다림」 — 다시 보이거나 연결되면 이어서
  const pctOf = (f) => (f.size ? Math.floor((Math.min(f.sent || 0, f.size) / f.size) * 100) : 0)
  function upState(f) {
    const pct = pctOf(f)
    return f.state === 'up' ? (f.wait ? '연결 기다림 ' : '올리는 중 ') + pct + '%' : f.state === 'done' ? '올림 ✓' + (f.shareError ? ' · 회사 읽기 권한을 못 줌(나만 열림)' : '')
      : f.state === 'bad' ? '못 올림 — ' + f.err : f.sent > 0 ? '보낼 때 ' + pct + '%부터 이어 올려요' : '보낼 때 드라이브에 올려요'
  }
  function upTitle(f, st) {
    if (f.state !== 'up') return st
    return (f.wait ? '연결이 끊겨 기다리는 중이에요 — 화면이 다시 보이거나 다시 연결되면 ' + pctOf(f) + '%부터 이어 올려요.' : '드라이브가 받은 만큼: ' + fmtSize(Math.min(f.sent || 0, f.size)) + ' / ' + fmtSize(f.size) + '.')
      + (f.restarted ? ' 드라이브가 이어 올리기를 잊어(일주일이 지남) 처음부터 다시 올려요.' : '')
  }
  // 줄 아래 막대: 진한 칸 = 드라이브가 받은 만큼, 옅은 칸 = 지금 조각에서 보내는 중(아직 받았는지 모름)
  function upBar(f) {
    if (f.state !== 'up' || !f.size) return null
    const p = Math.min(100, (Math.min(f.sent || 0, f.size) / f.size) * 100), q = Math.min(100, p + ((f.sending || 0) / f.size) * 100)
    return '--p:' + p.toFixed(2) + '%;--q:' + q.toFixed(2) + '%'
  }
  function forgetUp(f) { if (f && SRC && SRC.forgetUpload && (f.file || f.upKey)) SRC.forgetUpload(f.upKey || f.file) }
  // (image-carousel) 붙인 그림 — 이 기기의 파일을 바로 보이고(<img> 로만 · 새 탭으로 여는 길은 두지 않음), 빼거나 비우면 주소를 놓는다
  const nrUrls = new Map()
  function nrPic(f) {
    if (!f.file || !isPic(f.name, f.mime)) return null
    if (!nrUrls.has(f.id)) nrUrls.set(f.id, URL.createObjectURL(f.file))
    const url = nrUrls.get(f.id)
    return el('button', { type: 'button', class: 'nr-pic', 'data-pic-url': url, 'data-pic-name': f.name, 'aria-haspopup': 'dialog', 'aria-label': f.name + ' 크게 보기', title: '크게 보기' },
      [el('img', { src: url, alt: '', draggable: 'false', onerror: (e) => e.currentTarget.parentNode.remove() })])
  }
  function renderNrFiles() {
    for (const [id, url] of nrUrls) if (!NR.files.some((f) => f.id === id)) { URL.revokeObjectURL(url); nrUrls.delete(id) }
    const ul = clear($('nrFiles'))
    ul.hidden = !NR.files.length
    NR.files.forEach((f) => {
      const st = upState(f)
      ul.appendChild(el('li', { 'data-file': f.name, 'data-state': f.state, 'data-sent': f.state === 'up' || f.sent ? String(Math.min(f.sent || 0, f.size)) : null, 'data-wait': f.state === 'up' && f.wait ? '1' : null,
        'data-pasted': f.pasted ? '1' : null, class: f.fresh ? 'fresh' : null, style: upBar(f) }, [
        nrPic(f) || el('span'),
        el('span', { class: 'nr-fname', text: f.name, title: f.name }),
        el('span', { class: 'nr-fsize faint', text: fmtSize(f.size) }),
        el('span', { class: 'nr-fst ' + f.state, text: st, title: upTitle(f, st) }),
        el('button', { type: 'button', class: 'nr-x', 'aria-label': f.name + ' 빼기', title: '빼기', disabled: NR.sending,
          onclick: () => { NR.files = NR.files.filter((x) => x.id !== f.id); forgetUp(f); if (!nrFailed().length) NR.failed = false; renderNrFiles(); fillNewFoot() } }, '×'),
      ]))
    })
  }
  // (2026-12-19) 파일 · 음성 하나를 드라이브에 — 같은 파일은 sheets.js 가 세션 · 받은 바이트를 기억해 이어 올린다(다시 보내기 · 새로 고침 뒤 되살림).
  // 이미 올리는 중이면 그 올리기에 붙는다(되살린 올리기를 「보내기」가 기다림)
  function upOne(f, voice) {
    const paint = voice ? renderVoice : renderNrFiles
    f.state = 'up'; f.err = ''; f.wait = false
    paint()
    const opt = voice ? { kind: 'audio', seconds: f.seconds } : { kind: 'file' }
    return Promise.resolve().then(() => SRC.upload(f.file, (n, info) => {
      if (f.state !== 'up') return
      f.sent = n; f.sending = (info && info.sending) || 0; f.wait = !!(info && info.waiting); f.restarted = !!(info && info.restarted)
      paint()
    }, opt)).then((r) => {
      f.state = 'done'; f.sent = f.size; f.sending = 0; f.wait = false; f.shareError = r.shareError || ''
      if (voice) f.driveUrl = r.url; else f.url = r.url
    }, (e) => {
      if (e && e.code === 'cancel') return
      f.state = 'bad'; f.sending = 0; f.wait = false; f.err = (e && e.message) || String(e)
    }).then(paint)
  }

  /* ── (v1.4) 음성 — 서랍에서 바로 녹음(MediaRecorder). 보낼 때 파일과 같은 길로 드라이브에 올려 첨부 줄(kind=audio)로 ── */
  const VOICE_MAX_SEC = Number(window.CB_VOICE_MAX_SEC) || 600 // 10분까지 — 끝나기 1분 전에 알린다
  const VOICE_WARN_SEC = 60
  // 고르는 차례: webm(opus — 크롬 · 엣지 · 파이어폭스) → mp4(사파리 · 아이폰) → 브라우저가 고른 것
  const VOICE_TYPES = [['audio/webm;codecs=opus', 'audio/webm', 'webm'], ['audio/mp4', 'audio/mp4', 'm4a'], ['audio/webm', 'audio/webm', 'webm'], ['audio/ogg;codecs=opus', 'audio/ogg', 'ogg']]
  const VO = { rec: null } // 녹음 중: { asking } → { recorder, stream, chunks, t0, type, timer, warned }
  function pickVoiceType() {
    const MR = window.MediaRecorder
    for (const t of VOICE_TYPES) { try { if (MR && MR.isTypeSupported && MR.isTypeSupported(t[0])) return { want: t[0], mime: t[1], ext: t[2] } } catch (e) { /* 없음 */ } }
    return { want: '', mime: '', ext: '' }
  }
  function typeOf(mimeType) {
    const m = String(mimeType || '').toLowerCase().split(';')[0].trim()
    if (/mp4|aac|m4a/.test(m)) return { mime: 'audio/mp4', ext: 'm4a' }
    if (/ogg/.test(m)) return { mime: 'audio/ogg', ext: 'ogg' }
    return { mime: 'audio/webm', ext: 'webm' }
  }
  // 파일 이름 = 녹음을 시작한 한국 시각: 「음성 요청 2026-12-06 13-05.webm」
  function voiceName(ms, ext) {
    const k = kst(ms)
    return '음성 요청 ' + k.getUTCFullYear() + '-' + p2(k.getUTCMonth() + 1) + '-' + p2(k.getUTCDate()) + ' ' + p2(k.getUTCHours()) + '-' + p2(k.getUTCMinutes()) + '.' + ext
  }
  function micError(err) {
    const n = err && err.name
    if (n === 'NotAllowedError' || n === 'SecurityError' || n === 'PermissionDeniedError') {
      return '마이크를 쓰도록 허락하지 않았어요 — 주소창 옆 사이트 설정(자물쇠)에서 마이크를 「허용」으로 바꾼 뒤 다시 눌러 주세요. 휴대폰은 설정의 브라우저 마이크 권한도 확인해 주세요.'
    }
    if (n === 'NotFoundError' || n === 'DevicesNotFoundError' || n === 'OverconstrainedError') return '마이크를 찾지 못했어요 — 마이크가 연결돼 있는지 확인해 주세요.'
    if (n === 'NotReadableError' || n === 'TrackStartError' || n === 'AbortError') return '마이크를 열지 못했어요 — 다른 앱(회의 · 녹음)이 마이크를 쓰고 있으면 닫고 다시 눌러 주세요.'
    return '녹음을 시작하지 못했어요 — ' + ((err && (err.message || err.name)) || String(err))
  }
  function voiceMsg(text, kind) {
    const m = $('nrVMsg')
    if (!m) return
    m.textContent = text || ''
    m.className = 'nr-vmsg' + (kind === true ? ' bad' : kind ? ' ' + kind : '')
  }
  function startVoice() {
    if (!NR.open || NR.sending || VO.rec) return
    const md = navigator.mediaDevices
    if (!(md && md.getUserMedia) || !window.MediaRecorder) {
      voiceMsg('이 브라우저에서는 바로 녹음할 수 없어요 — 녹음 앱으로 녹음한 파일을 아래 「파일 고르기」로 넣어 주세요.', true)
      return
    }
    const asked = { asking: true }
    VO.rec = asked
    voiceMsg('마이크를 쓰도록 허락해 주세요 — 브라우저가 묻는 창에서 「허용」을 누르면 바로 녹음이 시작돼요.')
    renderVoice(); fillNewFoot()
    Promise.resolve().then(() => md.getUserMedia({ audio: true })).then((stream) => {
      if (VO.rec !== asked || !NR.open) { stream.getTracks().forEach((t) => { try { t.stop() } catch (e) { /* 없음 */ } }); return }
      const ty = pickVoiceType()
      let recorder
      try { recorder = ty.want ? new MediaRecorder(stream, { mimeType: ty.want }) : new MediaRecorder(stream) } catch (e) { stream.getTracks().forEach((t) => t.stop()); throw e }
      const r = { recorder, stream, chunks: [], t0: Date.now(), type: ty, timer: null, warned: false }
      VO.rec = r
      recorder.ondataavailable = (e) => { if (e.data && e.data.size) r.chunks.push(e.data) }
      recorder.onstop = () => finishVoice(r)
      recorder.onerror = (e) => { voiceMsg('녹음이 끊겼어요 — ' + ((e && e.error && e.error.message) || '알 수 없는 까닭') + '. 녹음된 데까지 남겼어요.', true); stopVoice() }
      recorder.start(1000)
      r.timer = setInterval(() => voiceTick(r), 250)
      voiceMsg('녹음 중이에요 — 다 말했으면 「멈추기」를 눌러 주세요. ' + fmtDur(VOICE_MAX_SEC) + '까지 녹음돼요.')
      renderVoice(); fillNewFoot()
    }).catch((err) => {
      if (VO.rec === asked) VO.rec = null
      voiceMsg(micError(err), true)
      renderVoice(); fillNewFoot()
    })
  }
  function voiceTick(r) {
    if (VO.rec !== r) return
    const s = (Date.now() - r.t0) / 1000
    if (s >= VOICE_MAX_SEC) { r.capped = true; stopVoice(); return }
    if (!r.warned && s >= VOICE_MAX_SEC - VOICE_WARN_SEC) {
      r.warned = true
      $('nrVoice').setAttribute('data-warn', '1')
      voiceMsg('1분 남았어요 — ' + fmtDur(VOICE_MAX_SEC) + '이 되면 녹음이 저절로 멈춰요.', 'warn')
    }
    const t = $('nrVTime')
    if (t) t.textContent = fmtDur(s)
  }
  function stopVoice() {
    const r = VO.rec
    if (!r || !r.recorder) return
    clearInterval(r.timer)
    r.t1 = Math.min(Date.now(), r.t0 + VOICE_MAX_SEC * 1000)
    try { if (r.recorder.state !== 'inactive') r.recorder.stop(); else finishVoice(r) } catch (e) { finishVoice(r) }
  }
  function finishVoice(r) {
    if (r.done) return
    r.done = true
    clearInterval(r.timer)
    try { r.stream.getTracks().forEach((t) => t.stop()) } catch (e) { /* 없음 */ }
    if (VO.rec === r) VO.rec = null
    const ty = r.type.mime ? r.type : typeOf(r.recorder.mimeType)
    const blob = new Blob(r.chunks, { type: ty.mime })
    if (!blob.size) { voiceMsg('녹음된 소리가 없어요 — 다시 눌러 녹음해 주세요.', true); renderVoice(); fillNewFoot(); return }
    dropVoice() // (다시 녹음 — 앞 녹음을 이것으로 바꾼다)
    const seconds = Math.max(1, Math.round(((r.t1 || Date.now()) - r.t0) / 1000))
    const vname = voiceName(r.t0, ty.ext)
    // (2026-12-19) 올릴 File 은 한 번만 만든다(이름 · 크기 · 고친 때가 같아야 다시 보낼 때 · 새로 고침 뒤에 같은 올리기로 이어진다)
    let vfile
    try { vfile = new File([blob], vname, { type: ty.mime, lastModified: r.t0 }) } catch (e) { vfile = blob }
    NR.voice = { blob, file: vfile, url: URL.createObjectURL(blob), name: vname, mime: ty.mime, seconds, size: blob.size, state: 'ready', sent: 0, driveUrl: '', err: '', shareError: '' }
    if (!nrFailed().length) NR.failed = false
    voiceMsg(r.capped ? fmtDur(VOICE_MAX_SEC) + '이 되어 녹음을 멈췄어요 — 들어 보고 보내 주세요.' : '녹음했어요 — 들어 보고 보내거나, 다시 녹음할 수 있어요.')
    renderVoice(); fillNewFoot()
  }
  function dropVoice() {
    if (NR.voice && NR.voice.url) { try { URL.revokeObjectURL(NR.voice.url) } catch (e) { /* 없음 */ } }
    forgetUp(NR.voice) // (2026-12-19) 이 기기에 둔 올리기 기록도
    NR.voice = null
  }
  function deleteVoice() {
    if (NR.sending || VO.rec) return
    dropVoice()
    if (!nrFailed().length) NR.failed = false
    voiceMsg('녹음을 지웠어요.')
    renderVoice(); fillNewFoot()
    $('nrRec').focus()
  }
  function renderVoice() {
    const host = $('nrVoice')
    if (!host) return
    const v = NR.voice, r = VO.rec
    const st = r ? (r.asking ? 'asking' : 'recording') : v ? v.state : 'idle'
    host.setAttribute('data-state', st)
    if (!r) host.removeAttribute('data-warn')
    const rec = $('nrRec')
    rec.disabled = NR.sending || st === 'asking'
    rec.setAttribute('data-rec', st === 'recording' ? 'stop' : 'start')
    clear(rec)
    if (st === 'recording') add(rec, [el('span', { class: 'nr-dot', 'aria-hidden': 'true' }), '멈추기'])
    else add(rec, [svgIcon('M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3zM5 11a7 7 0 0 0 14 0M12 18v3', 'nr-mic'), st === 'asking' ? '마이크 묻는 중…' : v ? '다시 녹음' : '녹음'])
    rec.setAttribute('aria-label', st === 'recording' ? '녹음 멈추기' : v ? '다시 녹음 — 지금 녹음을 새 녹음으로 바꿔요' : '녹음 시작')
    const time = $('nrVTime')
    time.hidden = !(st === 'recording' || v)
    if (st === 'recording') time.textContent = fmtDur((Date.now() - r.t0) / 1000)
    else if (v) time.textContent = fmtDur(v.seconds)
    $('nrVMax').hidden = st !== 'recording'
    $('nrVMax').textContent = '/ ' + fmtDur(VOICE_MAX_SEC)
    const del = $('nrVDel')
    del.hidden = !v || !!r
    del.disabled = NR.sending
    const info = $('nrVInfo')
    info.hidden = !v || !!r
    if (v && !r) {
      // (까닭은 아래 알림 줄에 — 여기는 짧게)
      const up = v.state === 'bad' ? '못 올림' : upState(v)
      clear(info)
      add(info, [el('span', { class: 'nr-fname', text: v.name, title: v.name }),
        el('span', { class: 'nr-vmeta' }, [el('span', { class: 'faint', text: fmtSize(v.size) }), el('span', { class: 'nr-fst ' + v.state, 'data-vstate': v.state,
          'data-sent': v.state === 'up' || v.sent ? String(Math.min(v.sent || 0, v.size)) : null, 'data-wait': v.state === 'up' && v.wait ? '1' : null,
          text: up, title: v.state === 'bad' ? v.err : upTitle(v, up) })])])
    }
    const a = $('nrAudio')
    const show = !!v && !r && !!v.url // (되살린 음성 중 다 올라가 파일을 지운 것은 들어 보기 없음 — 드라이브에 있음)
    a.hidden = !show
    if (show && a.getAttribute('data-url') !== v.url) { a.src = v.url; a.setAttribute('data-url', v.url) }
    if (!v && a.getAttribute('data-url')) { try { a.pause() } catch (e) { /* 없음 */ } a.removeAttribute('src'); a.removeAttribute('data-url'); try { a.load() } catch (e) { /* 없음 */ } }
  }

  // 붙여 넣은 링크: 한 줄에 하나 — 「이름 주소」 · 「주소 이름」 · 주소만(이름은 「링크」). 주소 = http(s) 로 시작하는 마지막 낱말
  function parseLinks(t) {
    const links = [], bad = []
    String(t || '').split('\n').map((l) => l.trim()).filter(Boolean).forEach((l) => {
      const words = l.replace(/^[-*•]\s+/, '').split(/\s+/)
      const k = words.map((w) => /^https?:\/\/\S+$/.test(w)).lastIndexOf(true)
      if (k < 0) { bad.push(l); return }
      links.push({ name: cleanName(words.filter((_, j) => j !== k).join(' ')) || '링크', url: words[k], kind: 'link' })
    })
    return { links, bad }
  }
  // 첨부 한 줄: (v1.4) 음성 · 올린 파일은 앞에 kind= · mime= · (음성) dur= 낱말. 링크는 「- <이름> <주소>」 그대로
  function attLine(a) {
    const toks = []
    if (a.kind === 'audio' || a.kind === 'file') toks.push('kind=' + a.kind)
    const mime = String(a.mime || '').toLowerCase().split(';')[0].trim()
    if (a.kind !== 'link' && MIME_RE.test(mime)) toks.push('mime=' + mime)
    if (a.kind === 'audio' && a.seconds != null) toks.push('dur=' + Math.round(a.seconds))
    return '- ' + toks.concat([cleanName(a.name) || ATT_NAME[a.kind || 'link'], a.url]).join(' ')
  }
  function composeText(text, review, att, hint) {
    const body = String(text || '').trim()
    let t = 'review=' + (review ? 'plan' : 'none') + (hint ? ' hint=' + hint : EFFORT.words()) + '\n\n' + body
    if (att.length) t += (body ? '\n\n' : '') + '첨부:\n' + att.map(attLine).join('\n')
    return t
  }
  function nrMsg(text, bad) {
    const m = $('nrMsg')
    m.textContent = text || ''
    m.className = 'nr-msg' + (bad ? ' bad' : '')
  }
  // 보낼 것이 하나라도 있는지(글 · 음성 · 파일 · 링크) — 모두 비면 「보내기」를 닫는다
  function nrHasContent() { return NR.scout ? !!($('nrText').value.trim() || $('nrLinks').value.trim() || NR.files.length) // (v1.14) 조사 요청: 글 또는 첨부
    : NR.research ? !!$('nrText').value.trim() : !!($('nrText').value.trim() || $('nrLinks').value.trim() || NR.files.length || NR.voice) }
  function nrFailed() { return NR.files.filter((f) => f.state === 'bad').concat(NR.voice && NR.voice.state === 'bad' ? [NR.voice] : []) }
  // 「… 빼고 보내기」를 눌러도 보낼 것이 남는지 — 글 · 링크 · 이미 올린 것. 음성만(또는 파일만) 있는 요청은 빈 채로 보내지 않는다
  function nrRestAfterSkip() {
    return !!($('nrText').value.trim() || $('nrLinks').value.trim() || NR.files.some((f) => f.state === 'done') || (NR.voice && NR.voice.state === 'done'))
  }
  function skipLabel() {
    const parts = []
    if (NR.voice && NR.voice.state === 'bad') parts.push('음성')
    if (NR.files.some((f) => f.state === 'bad')) parts.push('파일')
    return (parts.join(' · ') || '파일') + ' 빼고 보내기'
  }
  function fillNewFoot() {
    if (NR.mc) return mcFoot()
    const me = S.me || (SRC && SRC.me && SRC.me())
    const mine = myRoles()
    $('nrWho').textContent = '보내는 사람 ' + ((me && (me.name || me.email)) || '로그인한 계정') + (mine && mine.length ? '(' + mine.map((r) => ROLE_KO[r]).join(' · ') + ')' : '') +
      (S.write == null ? ' · 처음 보낼 때 시트 편집 권한(음성 · 파일이 있으면 드라이브도)을 한 번 물어요' : '')
    const send = $('nrSend')
    const why = nrWhy(), empty = !nrHasContent(), rec = !!VO.rec
    send.disabled = NR.sending || !!why || empty || rec
    send.textContent = NR.sending ? '보내는 중…' : NR.scout ? '조사 요청 보내기' : NR.research ? '연구 요청 보내기' : '보내기' // (v1.14 조사 요청)
    send.title = rec ? '녹음을 멈춘 뒤 보낼 수 있어요' : empty ? (NR.scout ? SCOUT_REQ_EMPTY : NR.research ? '우려 · 질문 글을 적어야 보낼 수 있어요' : '글 · 음성 · 파일 · 링크 가운데 하나는 있어야 보낼 수 있어요') : why || ''
    send.setAttribute('data-why', NR.sending ? 'sending' : why ? 'role' : rec ? 'recording' : empty ? 'empty' : '')
    const skip = $('nrSkip')
    skip.hidden = !(NR.failed && !NR.sending && nrFailed().length && nrRestAfterSkip())
    skip.textContent = skipLabel()
    skip.disabled = NR.sending
  }
  function sendNew(opt) {
    if (NR.mc) return mcSubmit()
    if (NR.sending) return
    const why = nrWhy()
    if (why) { nrMsg(why, true); return }
    if (VO.rec) { nrMsg('녹음을 멈춘 뒤 보내 주세요.', true); return }
    if (!nrHasContent()) { nrMsg(NR.scout ? SCOUT_REQ_EMPTY + '.' : NR.research ? '우려 · 질문 글을 적어야 보낼 수 있어요.' : '글 · 음성 · 파일 · 링크 가운데 하나는 있어야 보낼 수 있어요.', true); $('nrText').focus(); return }
    const rsKey = NR.research // (v1.8) 연구 요청 — key = change, 종류 research, 글은 review= 줄 없이 글 + 첨부
    const scReq = !!NR.scout // (v1.14) 조사 요청 — key new, 종류 scout-request, 글은 연구 요청과 같은 꼴(글 + 첨부)
    const hint = !rsKey && contractAtLeast('1.8') ? $('nrKind').value : '' // (v1.8) 질문 · 작업 — 분류는 작업자가 하되 사람이 고르면 그대로
    const repo = rsKey || $('nrRepo').value || AUTO, text = $('nrText').value.trim(), review = !rsKey && !hint && $('nrReview').checked
    const lk = parseLinks($('nrLinks').value)
    if (lk.bad.length) { nrMsg('링크 줄에 http(s) 주소가 없어요 — 「' + cut(lk.bad[0], 40) + '」', true); $('nrLinks').focus(); return }
    if (opt && opt.skipFiles) {
      if (!nrRestAfterSkip()) { nrMsg('빼고 나면 보낼 것이 없어요 — 다시 보내 보세요.', true); return }
      NR.files.filter((f) => f.state !== 'done').forEach(forgetUp) // (2026-12-19) 뺀 파일의 올리기 기록도
      NR.files = NR.files.filter((f) => f.state === 'done')
      if (NR.voice && NR.voice.state !== 'done') { dropVoice(); voiceMsg('') }
    }
    const todo = NR.files.filter((f) => f.state !== 'done' && !f.big)
    const voice = NR.voice && NR.voice.state !== 'done' ? NR.voice : null
    NR.sending = true
    NR.failed = false
    nrMsg(todo.length || voice ? '드라이브에 올리는 중…' : '보내는 중…')
    fillNewFoot(); renderNrFiles(); renderVoice()
    // 쓰기(+ 음성 · 파일이 있으면 drive.file)를 누른 그 자리에서 한 번의 동의로 묻는다(팝업은 사람이 누른 직후에만 열린다)
    const first = (todo.length || voice) && SRC.grant ? SRC.grant({ drive: true }) : Promise.resolve(null)
    first.then(() => {
      // (2026-12-19) 차례로 올린다 — 같은 파일은 받은 데부터 이어서(다시 보내기 · 되살린 올리기에 붙음), 진행률은 드라이브가 받은 바이트
      let chain = Promise.resolve()
      if (voice) {
        if (!voice.file) { try { voice.file = new File([voice.blob], voice.name, { type: voice.mime }) } catch (e) { voice.file = voice.blob } }
        chain = chain.then(() => upOne(voice, true))
      }
      todo.forEach((f) => { chain = chain.then(() => upOne(f, false)) })
      return chain
    }).then(() => {
      const failed = NR.files.filter((f) => f.state !== 'done')
      const vbad = NR.voice && NR.voice.state !== 'done' ? NR.voice : null
      if (failed.length || vbad) {
        NR.failed = true
        const rest = nrRestAfterSkip()
        let msg
        if (vbad) {
          msg = '음성을 드라이브에 올리지 못했어요 — ' + vbad.err + ' 녹음은 그대로 있어요 — 다시 보내면 다시 올려요.' +
            (failed.length ? ' (파일 ' + failed.length + '개도 못 올렸어요)' : '') +
            (rest ? ' 「' + skipLabel() + '」로 글과 링크만 보낼 수도 있어요.' : ' 음성만 있는 요청은 음성이 올라가야 보내요.')
          voiceMsg('드라이브에 올리지 못했어요 — ' + vbad.err + ' 녹음은 그대로 있어요 — 다시 보내면 다시 올려요.', true)
        } else {
          msg = '파일 ' + failed.length + '개를 올리지 못했어요 — ' + failed[0].err +
            (rest ? ' 글은 그대로 있어요: 「' + skipLabel() + '」로 글과 링크만 보내거나, 다시 보내 보세요.' : ' 파일만 있는 요청은 파일이 올라가야 보내요 — 다시 보내 보세요.')
        }
        const e = new Error(msg)
        e.nr = 'files'
        throw e
      }
      const att = (NR.voice ? [{ name: NR.voice.name, url: NR.voice.driveUrl, kind: 'audio', mime: NR.voice.mime, seconds: NR.voice.seconds }] : [])
        .concat(NR.files.map((f) => ({ name: f.name, url: f.url, kind: 'file', mime: f.mime })), lk.links)
      const body = rsKey ? text + (att.length ? '\n\n첨부:\n' + att.map(attLine).join('\n') : '') : composeText(text, review, att, hint)
      return Promise.resolve(SRC.send({ key: scReq ? SCOUT_REQ_KEY : repo, kind: scReq ? 'scout-request' : rsKey ? 'research' : 'propose', text: body })).then((r) => ({ r, body }))
    }).then((done) => {
      const row = (done.r && done.r.row) || []
      S.localEv.push({ local: true, at: parseTime(row[0]) || Date.now(), atText: str(row[0]), who: str(row[1]) || meEmail(), key: scReq ? SCOUT_REQ_KEY : repo, kind: scReq ? 'scout-request' : rsKey ? 'research' : 'propose', text: done.body, doneAt: NaN, result: '', sentAt: Date.now() })
      S.write = true
      S.me = S.me || (SRC.me && SRC.me())
      const shareBad = NR.files.filter((f) => f.shareError).length + (NR.voice && NR.voice.shareError ? 1 : 0)
      NR.files.forEach(forgetUp) // (2026-12-19) 보냈으니 이 기기에 둔 올리기 기록(IndexedDB)을 지운다 — 음성은 dropVoice 가
      if (rsKey) {
        NR.files = []; NR.sending = false; NR.failed = false
        $('nrText').value = ''; $('nrLinks').value = ''
        leaveResearch(true)
        closeNew()
        flash((scReq ? SCOUT_REQ_SENT : '연구 요청을 보냈어요 — 수집기가 1분 안에 작업자에게 전하고, 보고서는 문서 탭 「연구 · …」에 보여요.') + (shareBad ? ' (파일 ' + shareBad + '개는 회사 읽기 권한을 못 줘 나만 열 수 있어요)' : '')) // (v1.14 조사 요청)
        refreshEvents()
        setTimeout(load, 300)
        return
      }
      NR.files = []; NR.sending = false; NR.failed = false
      dropVoice(); voiceMsg('')
      $('nrText').value = ''; $('nrLinks').value = ''; $('nrReview').checked = false; $('nrRepo').value = AUTO; $('nrKind').value = ''; syncKind(); EFFORT.reset()
      saveDraft()
      closeNew()
      flash('새 요청을 보냈어요 — 1분 안에 접수해요. 「접수」 열에서 볼 수 있어요.' + (shareBad ? ' (파일 ' + shareBad + '개는 회사 읽기 권한을 못 줘 나만 열 수 있어요)' : ''))
      updateNewBtn(); refreshEvents()
      setTimeout(load, 300)
    }, (err) => {
      NR.sending = false
      if (err && err.code === 'forbidden') S.write = false
      if (NR.voice && NR.voice.state === 'up') NR.voice.state = 'ready'
      nrMsg((err && err.nr ? '' : '보내지 못했어요 — ') + ((err && err.message) || err), true)
      renderNrFiles(); renderVoice(); updateNewBtn(); fillNewFoot()
    })
  }
  let toastT = null
  // go: 'asks' | 'qa' 이면 「보기」 단추(그 칸으로) — (v1.8) 새 승인 요청 · 새 답
  const goTo = (go) => (typeof go === 'function' ? go() : setSpace(go, { focus: true })) // 칸 이름 또는 (v1.30) 할 일
  function flash(text, go) {
    const t = $('toast')
    t.textContent = text
    t.dataset.go = typeof go === 'string' ? go : ''
    if (go) t.appendChild(el('button', { type: 'button', class: 'toast-go', onclick: () => { t.hidden = true; goTo(go) } }, '보기'))
    t.hidden = false
    clearTimeout(toastT)
    toastT = setTimeout(() => { t.hidden = true }, go ? 10000 : 6000)
  }

  /* ── (v1.8) 승인 요청 · 질문 — 수집기가 비추는 「승인 요청」 · 「질문」 탭(docs/CONTRACT.md 「승인 요청」 · 「질문」) ──
     승인 요청: 작업자(오케스트레이터)가 하기 전에 묻고 사람이 답한다 — answer 사건(글 첫 줄 decision=approve|reject|comment, 그 아래 글).
     질문: 사람이 「새 요청」으로 묻고 작업자가 질문 · 단순 작업으로 나눠 답한다 — 확인함(qa-ack) · 다시 묻기(qa-followup) · change 로 바꾸기(qa-reclass).
     두 탭은 20초마다 따로 읽어 종 · 제목 (N) · 토스트 · (켠 사람만) 시스템 알림. 서비스 워커 · 푸시 서버는 없다 — 탭이 열려 있을 때만.
     화면은 뜻을 읽지 않는다: 칸 값 그대로 보이고, 사건 줄을 덧붙이기만 한다. */
  const QUEUE_MS = Number(window.CB_QUEUE_MS || CFG.queueMs) || 20000
  const ASK_COLS = ['번호', '올린 때', '올린 쪽', 'change', '종류', '제목', '내용', '답함', '답', '답한 때', '답한 사람', '답 글', '처리', '처리 결과', '처리한 때', '답할 역할',
    '고른 것', '자동 진행', '물음 자료'] // (약속 v1.31 — 앞 두 칸은 시트에서 사람이 읽는 글, 화면은 「물음 자료」 JSON 을 읽는다)
  const QA_COLS = ['번호', '받은 때', '받은 곳', '분류', '요청', '해석', '상태', '답함', '답', '답한 때', '관련', '이어진 번호', '확인한 때',
    'change', '승인 요청'] // (약속 v1.9 뒤에 덧붙임 — 걸린 change · 걸린 승인 요청 번호)
  const ASK_WAIT = '기다림'
  const QA_OPEN = ['접수', '답하는 중']
  const QA_DONE = ['확인함', 'change 로 옮김', '안 함', '못 함'] // (v1.9 안 함 · 못 함)
  const QA_MADE = /^(질문|단순 작업) (Q-\d{4}-\d{2,3}) 으로 접수$/
  const ROLE_BY_KO = { PO: 'po', 'UI/UX': 'uiux', 아키텍트: 'architect' }
  const DEC_CLS = { 승인: 'good', 거절: 'rej', 의견: 'wait', 고름: 'good' }
  const DEC_TOKEN = { approve: '승인', reject: '거절', comment: '의견', choose: '고름', change: '바꾸기', wait: '기다려 주세요' }
  const QA_EV = { 'qa-ack': '확인함', 'qa-followup': '다시 묻기', 'qa-reclass': 'change 로 바꾸기' }
  const SEEN_KEY = 'change-board-queue-seen', NOTIFY_KEY = 'change-board-notify'
  const SPACES = ['changes', 'requests', 'qa', 'asks', 'specs', 'rules', 'atlas', 'scout', 'cs'] // 탭의 차례이기도 하다(putTab) — (v1.42) 스펙 → 컨스티튜션 → 아키텍처 // (v1.35 컨스티튜션) (v1.14 조사 · v1.20 요청 · v1.29 아키텍처)
  // 칸이 켜져 있는지 — 변경은 늘, 조사 · 요청은 그 탭이 있는 약속 판 시트에서만, 질문 · 승인 요청은 두 탭이 있을 때
  const spaceOn = (sp) => sp === 'changes' || (sp === 'cs' ? csOn() : sp === 'scout' ? scoutOn() : sp === 'atlas' ? ATLAS.on() : sp === 'specs' ? SPECS.on() : sp === 'rules' ? RULES.on() : sp === 'requests' ? reqOn() : S.queuesOn)
  // 칸 단추를 SPACES 의 차례에 놓는다 — 어느 칸이 먼저 켜지든 같은 자리
  function putTab(tab) { const next = SPACES.slice(SPACES.indexOf(tab.dataset.space) + 1).map((x) => $('spTab-' + x)).find(Boolean); if (next) next.before(tab); else document.querySelector('#spaces .sp-tabs').appendChild(tab) }
  const showSpace = (sp) => { closeDetail(); setSpace(sp, { focus: true }) }
  // (v1.29) 「아키텍처」 칸 — 화면은 atlas.js(도우미만 넘긴다)
  const ATLAS = window.CB_ATLAS({ putTab, show: showSpace, toSpec: (repo, at, from) => SPECS.open(repo, at, from), codeBox: (...a) => SPECS.codeBox(...a), S, $, el, add, clear, svgIcon, mdBox, rel, fmtFull, parseTime, ROLES, eventsOf, evStatus, sendWhy, sendQ, src: () => SRC })
  // (v1.35) 컨스티튜션 · 시작하기 전에 확인한 것 · Spec Kit 꼴 스펙 — 화면은 constitution.js(도우미만 넘긴다)
  const RULES = window.CB_CONSTITUTION({ putTab, show: showSpace, ruleBox: (repo, id) => SPECS.ruleBox(repo, id), S, $, el, clear, svgIcon, mdBox, newWhy, openNew, ended: (c) => stageOf(c.stage).end, fbWhy: (c) => (!canSend() || LOCAL && S.write === false ? '-' : sendWhy(ROLES, 'feedback')), feedback: feedbackAbout,
    findChange, openDetail: (key) => openDetail(key, S.opener), titleOf, loadDocs, // (v1.36) 앞선 설계
    sameOf: (c) => { const e = issuesOn() ? statOf(c.key) : null; return e && e.same ? issueDetail(e) : null },
    canSpec: (repo) => SPECS.has(repo), openSpec: (repo, cap) => SPECS.open(repo, { t: 'e', id: 'openspec/specs/' + cap + '/spec.md' }) })
  // (v1.42) 「스펙」 칸 — 업무 묶음 → 스펙 → 요구 → 코드 · 시험. 화면은 specs.js. 그 파일을 아직 내주지 않는 곳에서는 칸이 보이지 않을 뿐 나머지는 그대로 된다
  const SPECS = (window.CB_SPECS || (() => ({ on: () => false, has: () => false, apply() {}, render() {}, status() {}, leave() {}, open() {}, isOld: () => false, ruleBox: () => null, codeBox: async () => null })))({
    putTab, show: showSpace, atlas: () => ATLAS, specLook: (box, body, repo) => RULES.spec(box, body, { repoShort: repo }), ruleOf: RULES.ruleOf, toRule: RULES.go, toAtlas: ATLAS.open, toSpec: (...a) => SPECS.open(...a),
    S, $, el, add, clear, svgIcon, mdBox, rel, fmtFull, parseTime, findChange, titleOf, openDetail: (key) => openDetail(key, S.opener) })
  // (v1.38) 영향 수준 — 화면은 impact.js(도우미만 넘긴다). 그 파일을 아직 내주지 않는 곳(음성 앞단의 옛 판)에서는 보이지 않을 뿐 나머지는 그대로 된다
  const none = () => null
  const IMPACT = (window.CB_IMPACT || (() => ({ DOC: 'impact-level', SORT: ['impact', '영향 큰 순'], parse: none, signal: none, mark: none, ok: () => true, rank: () => 0, fill: () => { if (S.lvSort === 'impact') S.lvSort = 'changed' }, box: none, reason: none, confirmLine: none })))({
    ROLES, eventsOf, evStatus, send, confirmBox, contractAtLeast, sendWhy, ended: (c) => stageOf(c.stage).end,
    S, $, el, clear, svgIcon, mdBox, feedback: feedbackAbout, fbWhy: (c) => (!canSend() || LOCAL && S.write === false ? '-' : sendWhy(ROLES, 'feedback')),
    findChange, openDetail: (key) => openDetail(key, S.opener), titleOf, loadDocs, waitsOf, waitersOf, pushLayer: (n, f) => pushLayer(n, f), popLayer: (n) => popLayer(n),
    hasErd: (repo) => ATLAS.hasErd(repo), openTable: (repo, id) => { closeDetail(); ATLAS.toTableOf(repo, id); setSpace('atlas', { focus: true }) } })
  // (v1.32) 비즈니스 가치 — 화면은 values.js(도우미만 넘긴다)
  const VALUES = window.CB_VALUES({ S, $, el, add, clear, parseTime, fmtFull, fmtMD: (t) => fmtMD(t), kst, weekStart, svgEl, colPath: tpColPath, niceMax: tpNiceMax, typeOk: (t) => typeOk(t), whoName, eventsOf, evStatus, sendWhy, send,
    contractAtLeast, findChange, openDetail, statsAll: () => (S.stats || []).filter((e) => (!S.repo || e.repoShort === S.repo) && (!S.requester || e.requester === S.requester) && typeOk(e.type)) })
  // (v1.39) 프롬프트와 호출 흐름 — 화면은 prompts.js. 그 파일을 아직 내주지 않는 곳에서는 보이지 않을 뿐 나머지는 그대로 된다
  const PROMPTS = window.CB_PROMPTS ? window.CB_PROMPTS({ el, add, clear, loadDocs }) : { parse: () => null, pill: () => null, box: () => null, owns: (d) => /^prompt/.test(d.id) }
  // (v1.43) 예상 시간 · 모델과 생각 깊이 · 화면 시안 — 화면은 effort.js. 그 파일을 아직 내주지 않는 곳에서는 보이지 않을 뿐 나머지는 그대로 된다
  const EFFORT = window.CB_EFFORT ? window.CB_EFFORT({ S, $, el, add, clear, parseTime, fmtFull, rel, svgEl, eventsOf, evStatus, sendWhy, send, contractAtLeast, findChange, openDetail, picRow, ended: (c) => stageOf(c.stage).end })
    : { COLS: [], FIT_COLS: [], norm: none, normFit: none, apply: none, on: () => false, pill: none, brief: none, box: none, refresh: none, render: none, words: () => '', isToken: () => false, reset: none, say: str, askPics: none, tick: none }
  // (2026-12-29 image-carousel) 그림 크게 보기 — 화면은 pics.js. 그 파일을 아직 내주지 않는 곳에서는 그림이 예전처럼 새 탭으로 열린다
  const PICS = window.CB_PICS ? window.CB_PICS({ el, clear, svgIcon, picSrc, local: LOCAL, pic: SRC && SRC.pic, shown: SRC && SRC.onPicture, me: () => (SRC && SRC.me ? SRC.me() : null), pushLayer: (n, f) => pushLayer(n, f), popLayer: (n) => popLayer(n) }) : null
  // (2026-12-30 dashboard-journal-panel) 저널 — 화면은 journal.js. 그 파일을 아직 내주지 않는 곳에서는 패널이 없을 뿐 나머지는 그대로 된다
  // (v1.47 journal-votes-opinions) 반응 · 의견 · 누가 공식 피드백을 보내는지 — 화면은 talk.js. 그 파일을 아직 내주지 않는 곳에서는 예전처럼 역할이 있으면 피드백을 보낸다
  const TALK = window.CB_TALK ? window.CB_TALK({ S, el, add, clear, svgIcon, str, parseTime, rel, fmtFull, SRC, local: LOCAL, myRoles, whoName, findChange, ended: (c) => stageOf(c.stage).end, eventsOf, evStatus, showAsk: (id) => showAsk(id), sendWhy,
    canFeedback: () => canSend() && S.write !== false && can(ROLES), confirmBox, send, sendQ, contractAtLeast }) : null
  const JOURNAL = window.CB_JOURNAL ? window.CB_JOURNAL({ foot: TALK && TALK.foot, footOn: () => !!(S.talk && S.talk.on), S, el, add, clear, svgIcon, str, cut, firstLine: (t) => firstLine(t), parseTime, rel, fmtFull, fileId: pgFileId, picSrc, pgView, ytThumb, resOpener, findChange, local: LOCAL, ASK_WAIT,
    askKeys: (a) => askKeys(a), askOpen: (a) => askOpen(a), answerSum: (a) => answerSum(a), mockPics: (a) => EFFORT.mockPics ? EFFORT.mockPics(a) : [],
    visible, filterOn: () => !!(S.only || S.repo || S.q || S.requester || S.type || S.level), busy: () => !!S.open || NR.open, openDetail, showAsk, showQa: (id) => showQa(id), pushLayer: (n, f) => pushLayer(n, f), popLayer: (n) => popLayer(n), tv: window.CB_TV ? () => TV.open() : null }) : null
  // (2026-12-30 journal-tv-mode) TV 모드 — 화면은 tv.js. 글은 저널 패널의 것 그대로. 묻기 · 말로 묻기 · 틀 넓히기는 AI CTO 에 끼운 화면에서만 온다(SRC.tv)
  const TV = JOURNAL && window.CB_TV ? window.CB_TV({ el, clear, svgIcon, kinds: JOURNAL.kinds, posts: JOURNAL.posts, now: () => Date.now(), bv: (key) => ((S.valueOf || {})[key] || {}).bv || 0,
    pic: picSrc, poster: (v) => (v.src === 'yt' ? ['https://i.ytimg.com/vi/' + v.id + '/maxresdefault.jpg', ytThumb(v.id)] : [picSrc(v.id, 1600)]),
    clip: (v, o) => (v.src !== 'yt' || !navigator.onLine ? null : el('iframe', { class: 'tv-film', title: v.name, allow: 'autoplay; encrypted-media', referrerpolicy: 'strict-origin-when-cross-origin', tabindex: '-1',
      src: 'https://www.youtube-nocookie.com/embed/' + encodeURIComponent(v.id) + '?autoplay=1&mute=1&playsinline=1&rel=0&enablejsapi=1&origin=' + encodeURIComponent(location.origin) + (o.controls ? '' : '&controls=0&disablekb=1&loop=1&playlist=' + encodeURIComponent(v.id)) })),
    health: tvHealth, signIn: () => SRC.signIn(), newBuild: () => reloadBuild(), layer: (on, close) => (on ? pushLayer('tv', close) : popLayer('tv')), ...((SRC && SRC.tv) || {}) }) : null
  function tvHealth() {
    if (SRC && SRC.signedOut && SRC.signedOut()) return { state: 'signin' }
    if (S.noAccess) return { state: 'denied' }
    const t = S.info.collectedAt, now = Date.now(), old = !S.preview && (now - S.goodRead > REFRESH_MS * 3 || now - t > STALE_MIN * 60000)
    return { state: old ? 'stale' : 'ok', at: isFinite(t) ? Math.min(t, S.goodRead) : S.goodRead }
  }
  const BASE_TITLE = document.title
  const multi = (v) => String(v == null ? '' : v).replace(/\r\n?/g, '\n').trim()
  // 머리 이름으로 칸을 찾는다(없으면 약속 순서) → [{머리: 값}]
  function tabRows(rows, cols) {
    const norm = (x) => String(x == null ? '' : x).replace(/\s+/g, '')
    const head = rows[0] || []
    const hasHead = norm(head[0]) === norm(cols[0])
    const idx = {}
    cols.forEach((c, i) => { const j = head.map(norm).indexOf(norm(c)); idx[c] = hasHead ? j : i })
    return rows.slice(hasHead ? 1 : 0).map((row) => { const o = {}; cols.forEach((c) => { const j = idx[c]; o[c] = j >= 0 && row[j] != null ? String(row[j]) : '' }); return o })
  }
  function parseQueue(rows, cols, norm) { return rows == null ? null : tabRows(rows, cols).map(norm).filter(Boolean) }
  function normAsk(g) {
    const id = str(g['번호'])
    if (!/^A-\d{4}-\d{2,3}$/.test(id)) return null
    return { id, at: parseTime(g['올린 때']), from: str(g['올린 쪽']), change: str(g.change), kind: str(g['종류']) || '기타', title: str(g['제목']) || id,
      body: multi(g['내용']), answer: str(g['답']) || ASK_WAIT, answeredAt: parseTime(g['답한 때']), by: str(g['답한 사람']), text: multi(g['답 글']),
      handled: str(g['처리']), result: multi(g['처리 결과']), handledAt: parseTime(g['처리한 때']), role: ROLE_BY_KO[str(g['답할 역할'])] || 'po', q: parseAskData(g['물음 자료']), secret: /"private":true/.test(str(g['물음 자료'])) } // secret = 저널에 싣지 않는 물음(ask.py new --private)
  }
  function normQa(g) {
    const id = str(g['번호'])
    if (!/^Q-\d{4}-\d{2,3}$/.test(id)) return null
    return { id, at: parseTime(g['받은 때']), source: str(g['받은 곳']), cls: str(g['분류']) || '질문', text: multi(g['요청']), interpret: str(g['해석']),
      status: str(g['상태']) || '접수', answer: multi(g['답']), answeredAt: parseTime(g['답한 때']), answeredText: str(g['답한 때']), related: str(g['관련']),
      follow: str(g['이어진 번호']), ackAt: parseTime(g['확인한 때']), change: str(g.change), ask: str(g['승인 요청']) }
  }
  const newest = (a, b) => (b.at || 0) - (a.at || 0) || (a.id < b.id ? 1 : -1)
  const firstLine = (t) => (String(t || '').split('\n').find((x) => x.trim()) || '').trim()

  // 읽은 것 · 알린 것(이 브라우저 — localStorage): a = 알린 승인 요청 번호, q = 알린 답(번호 → 답한 때), r = 읽은 답(번호 → 답한 때)
  function seenLoad() {
    let d = null
    try { d = JSON.parse(localStorage.getItem(SEEN_KEY) || 'null') } catch (e) { d = null }
    d = d && typeof d === 'object' ? d : {}
    return { a: d.a || {}, q: d.q || {}, r: d.r || {}, w: d.w || {} } // (v1.30) w = 알린 기다림 번호 → 멈춘 까닭
  }
  S.seen = seenLoad()
  function seenSave() { try { localStorage.setItem(SEEN_KEY, JSON.stringify(S.seen)) } catch (e) { /* 없음 */ } }
  function unreadQa() { return S.qa.filter((q) => q.status === '답함' && q.answeredText && S.seen.r[q.id] !== q.answeredText) }

  // 읽기 결과를 넣는다(1분 읽기 · 20초 읽기 둘 다) — 바뀐 게 없으면 종 · 제목만
  function applyQueues(asks, qa) {
    S.queuesOn = asks != null || qa != null
    S.asks = asks || []
    S.qa = qa || []
    S.qRead = Date.now()
    const sig = JSON.stringify([asks, qa, holdSig()]) // 보류하면 걸린 승인 요청이 감춰지고, 재생하면 다시 보인다
    if (sig === S.qSig) { renderBell(); return }
    S.qSig = sig
    renderQueues()
    notifyQueues()
    if (JOURNAL) JOURNAL.refresh()
    if (TV) TV.refresh()
  }
  function pollQueues() {
    if (S.preview || !SRC || !SRC.readQueues || !S.readOk || !S.queuesOn || S.loading || S.qLoading) return
    if (document.hidden && !notifyOn()) return
    if (Date.now() - S.lastRead < QUEUE_MS - 2000 || Date.now() - S.qRead < QUEUE_MS - 2000) return
    S.qLoading = true
    Promise.resolve().then(() => SRC.readQueues()).then((r) => {
      S.qLoading = false
      const got = parseQueue(r && r.qa, QA_COLS, normQa) || []
      if (got.some((q) => isTask(q) && !S.qa.some((x) => x.id === q.id))) { load(); return } // 새 단순 작업 — 이어진 요청 줄도 함께 읽어 카드가 겹치지 않게
      applyQueues(parseQueue(r && r.asks, ASK_COLS, normAsk), parseQueue(r && r.qa, QA_COLS, normQa))
    }, () => { S.qLoading = false })
  }

  /* 칸 · 종 */
  function setSpace(sp, opt) {
    sp = SPACES.includes(sp) && spaceOn(sp) ? sp : 'changes' // (v1.14 조사 · v1.20 요청은 따로)
    const changed = S.space !== sp
    S.space = sp
    document.body.classList.toggle('space-other', sp !== 'changes')
    $('asksView').hidden = sp !== 'asks'
    $('qaView').hidden = sp !== 'qa'
    if ($('scoutView')) $('scoutView').hidden = sp !== 'scout' // (v1.14)
    if ($('reqView')) $('reqView').hidden = sp !== 'requests' // (v1.20)
    if ($('atlasView')) $('atlasView').hidden = sp !== 'atlas' // (v1.29)
    if ($('rulesView')) $('rulesView').hidden = sp !== 'rules' // (v1.35)
    if ($('specsView')) $('specsView').hidden = sp !== 'specs' // (v1.42)
    if ($('csView')) $('csView').hidden = sp !== 'cs' // (CS) 현장 · CS
    if (sp === 'cs' && changed) { renderCs(); if (!S.cs.data) csLoad(); else if (S.cs.view === 'wiki') csWikiLoad() }
    SPACES.forEach((x) => { const t = $('spTab-' + x); if (!t) return; t.setAttribute('aria-selected', String(x === sp)); t.tabIndex = x === sp ? 0 : -1 })
    setUrl()
    if (changed) { renderQueues(); if (sp === 'atlas') ATLAS.render(); else ATLAS.leave(); if (sp === 'rules') RULES.render(); else RULES.leave(); if (sp === 'specs') SPECS.render(); else SPECS.leave() }
    if (changed) { const t = $('spTab-' + sp), bar = t && t.closest('.sp-tabs'); if (bar && bar.scrollWidth > bar.clientWidth) { const a = t.getBoundingClientRect(), b = bar.getBoundingClientRect(); bar.scrollLeft += a.left + a.width / 2 - b.left - b.width / 2 } } // (v1.42) 좁은 화면에서 지금 탭이 가려지지 않게
    if (opt && opt.focus) { const t = $('spTab-' + sp); if (t) { t.focus(); try { t.scrollIntoView({ block: 'nearest', inline: 'nearest' }) } catch (e) { /* 없음 */ } } }
  }
  function showQa(id) {
    setSpace('qa')
    setTimeout(() => {
      const n = document.querySelector('.qa[data-qa="' + CSS.escape(id) + '"]')
      if (!n) return
      const d = n.closest('details')
      if (d && !d.open) d.open = true // 끝난 것(접힘) 안이면 펼침
      try { n.scrollIntoView({ block: 'center' }) } catch (e) { /* 없음 */ }
      n.classList.add('flash')
    }, 30)
  }
  function spN(name, n, hot) { const x = $('spN-' + name); x.textContent = n ? String(n) : ''; x.classList.toggle('hot', !!hot) }
  function renderBell() {
    const b = $('bellBtn')
    if (!b) return
    const waiting = S.asks.filter(askOpen).length, unread = unreadQa().length, n = waiting + unread
    b.hidden = !S.queuesOn
    const c = $('bellCount')
    c.hidden = !n
    c.textContent = String(n)
    b.classList.toggle('on', n > 0)
    b.dataset.count = String(n)
    const parts = []
    if (waiting) parts.push('답 기다리는 승인 요청 ' + waiting)
    if (unread) parts.push('질문 새 답 ' + unread)
    const nWait = S.changes.filter((c) => waitsOf(c).length).length
    if (nWait) parts.push('앞 작업을 기다리는 change ' + nWait) // (v1.30) 사람이 할 일은 아니라 수에는 넣지 않음
    const label = '알림 — ' + (parts.join(' · ') || '새 것 없음')
    b.setAttribute('aria-label', label)
    b.title = label
    document.title = (n && S.queuesOn ? '(' + n + ') ' : '') + BASE_TITLE
  }
  function renderQueues() {
    if (!$('spaces')) return
    $('spaces').hidden = !(S.queuesOn || scoutOn() || reqOn() || csOn() || ATLAS.on() || RULES.on()) // (v1.14 조사 · v1.20 요청 칸만 있어도)
    if (!spaceOn(S.space)) setSpace('changes')
    const waiting = S.asks.filter(askOpen)
    spN('changes', S.changes.filter((c) => !stageOf(c.stage).end).length, false)
    spN('qa', S.qa.filter((q) => !qaEnded(q)).length, unreadQa().length > 0)
    spN('asks', waiting.length, waiting.length > 0)
    renderNotifyBtn()
    renderAsks()
    renderQa()
    document.querySelectorAll('.ask-box[data-ask-box]').forEach(fillAskBox)
    refreshBriefs()
    document.querySelectorAll('.cq-box[data-cq-box]').forEach(fillCq) // (v1.25) change 카드의 질문 · 답
    refreshAskBells() // (2026-12-20) 카드 · 목록 행의 종 표시
    syncTasks() // 단순 작업 카드(보드 · 목록 · 열어 둔 자세히)
    refreshMk() // (v1.9) 홍보 상태는 질문 큐 항목 · 걸린 승인 요청에서
    // 질문 칸을 보고 있으면 새 답을 읽은 것으로(이 방문 동안은 「새 답」 표시를 남긴다)
    if (S.space === 'qa' && !document.hidden) {
      const fresh = unreadQa()
      fresh.forEach((q) => { S.seen.r[q.id] = q.answeredText; S.justRead[q.id] = q.answeredText })
      if (fresh.length) { seenSave(); spN('qa', S.qa.filter((q) => !qaEnded(q)).length, false) }
    }
    renderBell()
    renderScout() // (v1.14) 조사 — 처리 중도 받은 사건으로 정한다
    renderReqLedger() // (v1.20) 요청 장부
    if (S.space === 'atlas') ATLAS.status() // (v1.29) 갱신 요청의 처리 중
    if (S.space === 'specs') SPECS.status()
    refreshFlow()
  }

  /* 알림: 화면 안 토스트 · (켠 사람만) 시스템 알림 */
  function notifyQueues() {
    if (S.preview || !S.queuesOn) return
    const newAsks = S.asks.filter((a) => askOpen(a) && !S.seen.a[a.id]).sort(newest)
    const newAns = S.qa.filter((q) => q.status === '답함' && q.answeredText && S.seen.q[q.id] !== q.answeredText).sort(newest)
    newAsks.forEach((a) => { S.seen.a[a.id] = 1 })
    newAns.forEach((q) => { S.seen.q[q.id] = q.answeredText })
    // 지금 목록에 없는 번호는 잊는다(파일이 끝없이 크지 않게)
    const ids = {}
    S.asks.concat(S.qa).forEach((x) => { ids[x.id] = 1 })
    ;['a', 'q', 'r'].forEach((k) => Object.keys(S.seen[k]).forEach((id) => { if (!ids[id]) delete S.seen[k][id] }))
    seenSave()
    if (!newAsks.length && !newAns.length) return
    const parts = []
    if (newAsks.length) parts.push(newAsks.length === 1 ? '새 승인 요청 — ' + newAsks[0].title : '새 승인 요청 ' + newAsks.length + '건 — ' + newAsks[0].title + ' 외')
    if (newAns.length) parts.push(newAns.length === 1 ? '새 답 — ' + newAns[0].id + ' ' + cut(firstLine(newAns[0].text), 40) : '질문 새 답 ' + newAns.length + '건')
    const go = newAsks.length ? 'asks' : 'qa'
    flash(parts.join(' · '), go)
    if (notifyOn()) sysNotify(newAsks.length ? '소프트웨어 공장 — 승인 요청' : '소프트웨어 공장 — 질문 새 답', parts.join('\n'), go)
  }
  const notifySupported = () => !S.preview && !EMBED && typeof window.Notification === 'function'
  function notifyOn() {
    try { return notifySupported() && Notification.permission === 'granted' && localStorage.getItem(NOTIFY_KEY) === 'on' } catch (e) { return false }
  }
  function sysNotify(title, body, go) {
    try {
      const n = new Notification(title, { body, tag: 'change-board-' + (typeof go === 'string' ? go : 'wait') })
      n.onclick = () => { try { window.focus() } catch (e) { /* 없음 */ } goTo(go); try { n.close() } catch (e) { /* 없음 */ } }
    } catch (e) { /* 서비스 워커 없이는 new Notification 을 막는 브라우저(안드로이드 크롬) — 토스트만 */ }
  }
  function renderNotifyBtn() {
    const b = $('notifyBtn')
    b.hidden = !S.queuesOn || !notifySupported()
    if (b.hidden) return
    const p = Notification.permission, on = notifyOn()
    b.disabled = p === 'denied'
    b.setAttribute('aria-pressed', String(on))
    b.dataset.notify = p === 'denied' ? 'denied' : on ? 'on' : 'off'
    b.textContent = p === 'denied' ? '알림 막힘' : on ? '알림 켜짐' : '알림 켜기'
    b.title = p === 'denied' ? '브라우저가 이 사이트의 알림을 막았어요 — 주소창의 사이트 설정에서 알림을 허용하면 켤 수 있어요'
      : on ? '이 탭이 열려 있는 동안 새 승인 요청 · 질문 새 답을 시스템 알림으로도 알려요 — 누르면 꺼요'
        : '새 승인 요청 · 질문 새 답을 시스템 알림으로도 받기(이 탭이 열려 있는 동안만 — 닫으면 오지 않아요)'
  }
  function toggleNotify() {
    if (!notifySupported()) return
    if (notifyOn()) {
      try { localStorage.setItem(NOTIFY_KEY, 'off') } catch (e) { /* 없음 */ }
      renderNotifyBtn()
      flash('시스템 알림을 껐어요 — 화면 안 알림(토스트)만 보여요.')
      return
    }
    let called = false
    const done = (p) => {
      if (called) return
      called = true
      if (p === 'granted') {
        try { localStorage.setItem(NOTIFY_KEY, 'on') } catch (e) { /* 없음 */ }
        flash('시스템 알림을 켰어요 — 이 탭이 열려 있는 동안 새 승인 요청 · 질문 새 답을 알려요.')
      } else if (p === 'denied') flash('브라우저가 알림을 막았어요 — 주소창의 사이트 설정에서 알림을 허용해 주세요.')
      renderNotifyBtn()
    }
    try {
      if (Notification.permission === 'granted') { done('granted'); return }
      const r = Notification.requestPermission(done)
      if (r && r.then) r.then(done, () => done('default'))
    } catch (e) { renderNotifyBtn() }
  }

  /* 보내기(승인 요청 답 · 질문 사건) — 받은 사건 한 줄. 처리 중은 받은 사건(방금 보낸 지역 사본 포함)으로 정한다 */
  function sendQ(key, kind, text, label, confirmed) { // confirmed = 되돌리기 어려운 물음의 확인 창에서 「이대로 진행」을 누름(로컬 출처가 서버에서 한 번 더 확인)
    if (S.sending[key] || !canSend()) return
    S.sending[key] = kind
    S.qMsg[key] = null
    renderQueues()
    Promise.resolve().then(() => SRC.send({ key, kind, text: text || '', confirmed: !!confirmed })).then((r) => {
      const row = (r && r.row) || []
      S.localEv.push({ local: true, at: parseTime(row[0]) || Date.now(), atText: str(row[0]), who: str(row[1]) || meEmail(), key, kind, text: text || '', doneAt: NaN, result: '', sentAt: Date.now() })
      S.write = true
      S.me = S.me || (SRC.me && SRC.me())
      S.qMsg[key] = { text: '「' + label + '」 보냈어요 — 수집기가 1분 안에 작업자에게 전해요.' }
    }, (err) => {
      if (err && err.code === 'forbidden') S.write = false
      S.qMsg[key] = { text: '보내지 못했어요 — ' + ((err && err.message) || err), bad: true }
    }).then(() => {
      delete S.sending[key]
      renderQueues()
      if (kind === 'answer') keepInView(key)
      if (S.localEv.some((e) => e.key === key)) setTimeout(load, 300)
    })
  }
  // (v1.31) 아래쪽 안을 고르고 보내면 카드가 짧아져 화면 밖으로 밀린다 — 보낸 답이 보이게 그 카드로
  function keepInView(id) {
    const n = [...document.querySelectorAll('.q-card[data-ask]')].filter((x) => x.dataset.ask === id && x.offsetParent).sort((x, y) => !!y.closest('#drawer') - !!x.closest('#drawer'))[0] // 열린 자세히 보기의 것이 먼저
    const r = n && n.getBoundingClientRect()
    if (r && (r.top < 60 || r.top > innerHeight - 80)) n.scrollIntoView({ block: 'center' })
  }
  function sendWhy(need, kind) { // kind = 보낼 종류((v1.33) 로컬 출처는 받지 않는 종류 · 종류를 밝히지 않은 것을 막는다)
    if (!canSend()) return S.preview ? '미리 보기에서는 보내지 않아요 — 배포판에서 로그인하면 보낼 수 있어요.' : '이 화면에서는 보낼 수 없어요.'
    if (kindWhy(kind)) return kindWhy(kind)
    if (S.write === false) return '시트 「받은 사건」에 쓸 수 있는 사람(지금은 시트 소유자)만 보낼 수 있어요. 보는 것은 그대로 됩니다.'
    if (!can(need)) {
      const mine = myRoles() || []
      return need.map((r) => ROLE_KO[r]).join(' · ') + ' 역할이 있어야 보낼 수 있어요(내 역할: ' + (mine.map((r) => ROLE_KO[r]).join(' · ') || '없음') + ') — 역할은 시트 주인이 「역할」 탭에 넣어요.'
    }
    return ''
  }
  const whyTag = () => (S.preview ? 'preview' : !canSend() ? 'none' : S.write === false ? 'write' : 'role')

  /* 승인 요청 카드
     (v1.31 question-answer-in-asks) 작업자의 물음은 「물음 자료」를 싣고 온다: 정할 것마다 안(장점 · 단점 · 추천) · 누르면 일어나는 일 · 설계 문서의 그 절 ·
     추천안으로 진행하는 때. 답은 받은 사건 answer 한 줄 — `decision=choose` + 둘째 줄 `picks=1,2,0`(1부터, 0 = 글로 답함) + 덧붙일 말.
     저절로 정한 것을 바꾸면 `decision=change`, 저절로 진행을 멈추면 `decision=wait`. 자료가 없는 옛 요청은 예전처럼 승인 · 거절 · 의견. */
  const HARD_KIND_KO = ['push', '병합', '배포', '운영 SQL', '지우기'] // 수집기 questions.HARD_KINDS 와 같은 종류
  const AUTO_NO = { hard: '되돌리기 어려운 일이라 저절로 진행하지 않아요 — 답을 기다려요.', kind: '이 종류의 물음은 저절로 진행하지 않아요 — 답을 기다려요.', none: '추천안이 없어 저절로 진행하지 않아요 — 답을 기다려요.',
    unmarked: '되돌릴 수 있다는 표시가 없어 저절로 진행하지 않아요 — 답을 기다려요.', off: '저절로 진행하기가 꺼져 있어요 — 답을 기다려요.', paused: '작업이 멈춰 있는 동안에는(검토 단계 · 보류 · 앞 작업을 기다림) 저절로 진행하는 시계도 멈춰요.',
    opinion: '승인하기 전에는 아무것도 바뀌지 않아요 — 답이 없으면 그대로 기다려요.',
    old: '손으로 올린 요청이라 저절로 진행하지 않아요 — 답을 기다려요.' }
  function parseAskData(v) {
    let d = null
    try { d = v ? JSON.parse(v) : null } catch (e) { return null }
    const said = d && typeof d === 'object' && TALK ? TALK.askData(d) : null // (v1.47) 의견에서 온 승인 요청 — 저절로 진행하지 않는다
    if (said && said.length) return { choices: [], rec: null, picks: null, effect: '', hard: false, touches: [], doc: null, due: NaN, autoNo: 'opinion', wait: null, auto: null, changed: [], opinions: said }
    if (!d || typeof d !== 'object' || !('choices' in d || d.v !== 1 || !d.private)) return null
    const choices = (Array.isArray(d.choices) ? d.choices : []).map((c) => ({ q: str(c && c.q), options: (Array.isArray(c && c.options) ? c.options : []).map((o) => ({ name: str(o.name), pros: str(o.pros), cons: str(o.cons), rec: !!o.recommended })) }))
    if (choices.some((c) => c.options.length < 2 || c.options.some((o) => !o.name))) return null
    const picks = (p) => (Array.isArray(p) && p.length === choices.length ? p.map((x) => int(x) || 0) : null)
    const rec = choices.map((c) => c.options.findIndex((o) => o.rec) + 1)
    const changed = (Array.isArray(d.changed) ? d.changed : []).map((x) => ({ at: parseTime(x.at), by: str(x.by), picks: picks(x.picks) || [], text: multi(x.text) }))
    return { choices, rec: choices.length && rec.every(Boolean) ? rec : null, picks: picks(d.picks), effect: str(d.effect), hard: !!d.hard, touches: (Array.isArray(d.touches) ? d.touches : []).map(str),
      doc: d.doc && str(d.doc.path) ? { path: str(d.doc.path), section: str(d.doc.section), text: multi(d.doc.text) } : null,
      due: d.due ? parseTime(d.due) : NaN, autoNo: str(d.autoNo), wait: d.wait ? { at: parseTime(d.wait.at), by: str(d.wait.by), lost: !!d.wait.lost } : null,
      auto: d.auto ? { min: int(d.auto.waitedMin) || 0 } : null, changed }
  }
  const hhmm = (t) => fmtFull(t).slice(-5)
  const askDec = (e) => { const t = firstLine(e.text); return t.indexOf('decision=') === 0 ? t.slice(9) : '' }
  const answerDecision = (e) => DEC_TOKEN[askDec(e)] || ''
  const askEvents = (a) => eventsOf(a.id).filter((e) => e.kind === 'answer')
  // 처리 중인 답 — 「기다려 주세요」는 답이 아니라 따로 본다(그 사이에도 답할 수 있게)
  const askPend = (a) => askEvents(a).filter((e) => evStatus(e) === 'pending' && askDec(e) !== 'wait').pop() || null
  const pickName = (c, n) => (n ? (c.options[n - 1] || {}).name || '?' : '글로 답함')
  const livePicks = (a) => (a.q ? (a.q.changed.length ? a.q.changed[a.q.changed.length - 1].picks : a.q.picks) : null)
  function pickText(a, picks) { return a.q && picks ? a.q.choices.map((c, i) => pickName(c, picks[i])).join(' · ') : '' }
  const waitedKo = (n) => (n < 60 ? n + '분' : Math.floor(n / 60) + '시간' + (n % 60 ? ' ' + (n % 60) + '분' : ''))

  // 목록을 맞춘다 — 바뀌지 않은 카드는 그대로 둔다(고르던 것 · 쓰던 글 · 커서가 1분 읽기에 흔들리지 않게)
  function syncAsks(ul, list, inDetail) {
    const old = {}
    Array.from(ul.children).forEach((n) => { if (n._ask) old[n._ask] = n; else n.remove() })
    const nodes = list.map((a) => {
      const last = askEvents(a).pop()
      const sig = JSON.stringify([a, last ? [last.text, last.result, evStatus(last)] : 0, S.sending[a.id] || 0, S.qMsg[a.id] || 0, askWhy(a), !!findChange(a.change), a.q && a.q.due <= Date.now()])
      const o = old[a.id]
      if (o && o._sig === sig) return o
      const n = askCard(a, inDetail)
      n._ask = a.id
      n._sig = sig
      return n
    })
    Object.values(old).forEach((n) => { if (!nodes.includes(n)) n.remove() })
    nodes.forEach((n, i) => { if (ul.children[i] !== n) ul.insertBefore(n, ul.children[i] || null) })
  }
  function askCard(a, inDetail) {
    const pend = askPend(a), waiting = a.answer === ASK_WAIT
    const st = waiting ? (pend ? 'busy' : 'wait') : a.answer === '취소' ? 'cancel' : 'done'
    const c = a.change ? findChange(a.change) : null
    const auto = a.q && a.q.auto
    return el('li', { class: 'q-card ask' + (auto ? ' auto' : ''), 'data-ask': a.id, 'data-flow-key': a.id, 'data-state': st }, [
      el('div', { class: 'q-top' }, [
        el('span', { class: 'q-id mono', text: a.id }),
        el('span', { class: 'pill', 'data-ask-kind': a.kind, title: '종류', text: a.kind }),
        st === 'wait' ? el('span', { class: 'pill dirty', 'data-answer': ASK_WAIT, text: '답 기다림' })
          : st === 'busy' ? el('span', { class: 'pill wait', 'data-answer': 'busy', text: '처리 중' })
            : auto ? el('span', { class: 'pill au', 'data-answer': '자동', title: '사람이 답한 것이 아니라 시간이 지나 추천안으로 정한 것', text: a.q.changed.length ? '자동 → 바꿈' : '자동 · 추천안' })
              : el('span', { class: 'pill ' + (DEC_CLS[a.answer] || ''), 'data-answer': a.answer, text: a.answer === '고름' ? '답함' : a.answer }),
        a.role !== 'po' ? el('span', { class: 'pill', 'data-ask-role': a.role, title: '답할 역할', text: ROLE_KO[a.role] + ' 답' }) : null,
        el('span', { class: 'q-when', title: '올린 때 ' + fmtFull(a.at), 'data-t': isFinite(a.at) ? a.at : null }, rel(a.at)),
        a.from ? el('span', { class: 'q-from', text: '· ' + a.from }) : null,
      ]),
      el('h3', { class: 'q-title', text: a.title }),
      a.change && !inDetail ? el('p', { class: 'q-change' }, ['걸린 change',
        c ? el('button', { type: 'button', class: 'pill key on ttl', 'data-ask-change': a.change, title: a.change + ' — 눌러서 자세히 보기', onclick: (e) => openDetail(a.change, e.currentTarget) }, c.title || a.change)
          : el('span', { class: 'pill key', 'data-ask-change': a.change, title: '지금 보드에 없는 change', text: a.change })]) : null,
      a.q && a.q.opinions ? TALK.askBox(a.q.opinions) : a.body ? askBody(a) : null,
      EFFORT.askPics(a), // (v1.43) 화면 시안
      a.q && a.q.doc ? askDoc(a, c) : null,
      waiting ? null : auto ? autoBox(a, pend) : askAnswerBox(a),
      waiting ? askActs(a, pend) : null,
    ])
  }
  // 까닭 — 고를 안이 있으면 긴 글은 접어 두고 안을 먼저 보인다
  function askBody(a) {
    if (!a.q || !a.q.choices.length || a.body.length <= 200) return mdBox(a.body, 'md q-body')
    return el('details', { class: 'q-more', 'data-ask-body': '1' }, [el('summary', { text: '까닭 — ' + cut(firstLine(a.body).replace(/[*#`]/g, ''), 60) }), mdBox(a.body, 'md q-body')])
  }
  // 설계 문서의 그 절 — 여기서 펼쳐 읽고, 전체 문서는 자세히의 그 문서 탭으로
  function askDoc(a, c) {
    const d = a.q.doc, m = /^specs\/([^/]+)\/spec\.md$/.exec(d.path)
    const id = m ? 'spec:' + m[1] : /^(proposal|design|tasks|record)\.md$/.test(d.path) ? d.path.slice(0, -3) : ''
    return el('details', { class: 'q-more', 'data-ask-doc': d.path }, [
      el('summary', { text: '문서 읽기 — ' + d.path + (d.section ? ' 「' + d.section + '」' : '') }),
      d.text ? mdBox(d.text, 'md q-body') : el('p', { class: 'faint small', text: '이 절의 글을 싣지 못했어요 — 전체 문서에서 읽어 주세요.' }),
      c && id && SRC && SRC.docs ? el('button', { type: 'button', class: 'btn sm', 'data-ask-doc-open': id, onclick: (e) => openDoc(c, id, e.currentTarget) }, '전체 문서 열기') : null,
    ])
  }
  function openDoc(c, id, opener) {
    if (S.open !== c.key || $('drawer').hidden) openDetail(c.key, opener, id)
    toTab(document.querySelector('#drawer .detail'), id)
  }
  // 고른 것 — 정할 것마다 한 줄
  function pickList(a, picks) {
    return el('ul', { class: 'pk-sum' }, a.q.choices.map((c, i) => el('li', null, [a.q.choices.length > 1 || c.q !== a.title ? el('span', { class: 'pk-sq', text: c.q + ' → ' }) : null, el('b', { text: pickName(c, picks[i]) }),
      picks[i] && c.options[picks[i] - 1] && c.options[picks[i] - 1].rec ? el('span', { class: 'faint small', text: ' 추천' }) : null])))
  }
  function handledLine(a) {
    const h = a.handled === '처리함' ? ['good', '처리함'] : a.handled === '못 함' ? ['bad', '못 함'] : ['wait', '처리 대기']
    return el('p', { class: 'q-line', 'data-handled': h[1] }, [el('span', { class: 'pill ' + h[0], text: h[1] }),
      ' ' + (a.result || (h[1] === '처리 대기' ? '작업자가 답을 받아 이어서 해요' : '')) + (isFinite(a.handledAt) ? ' · ' + fmtFull(a.handledAt) : '')])
  }
  function askAnswerBox(a) {
    if (a.answer === '취소') {
      return el('div', { class: 'q-ans', 'data-ask-ans': '취소' }, [el('p', { class: 'q-line', text: '작업자가 취소했어요' + (isFinite(a.handledAt) ? ' · ' + fmtFull(a.handledAt) : '') }),
        a.result ? el('p', { class: 'q-line q-quote', text: a.result.replace(/^취소:\s*/, '') }) : null])
    }
    return el('div', { class: 'q-ans', 'data-ask-ans': a.answer }, [
      el('p', { class: 'q-line' }, [el('b', { text: a.answer === '고름' ? '답함' : a.answer }), ' · ' + (a.by || '?') + (isFinite(a.answeredAt) ? ' · ' + fmtFull(a.answeredAt) : '')]),
      a.q && a.q.picks ? pickList(a, a.q.picks) : null,
      a.text ? el('p', { class: 'q-line q-quote', 'data-ask-text': '1', text: a.text }) : null,
      handledLine(a),
    ])
  }
  // 저절로 정한 것 — 어떤 안들 가운데 무엇으로 · 까닭 · 얼마나 기다렸는지 · 사람이 바꾼 것 · 「바꾸기」
  function autoBox(a, pend) {
    const q = a.q, live = livePicks(a) || [], d = askDraft(a)
    const box = el('div', { class: 'q-ans auto', 'data-ask-ans': '자동' }, [
      el('p', { class: 'q-line' }, [el('b', { text: '추천안으로 정함' }), ' · ' + fmtFull(a.answeredAt) + ' · 까닭: ' + waitedKo(q.auto.min) + ' 동안 답이 없었어요']),
      el('ul', { class: 'pk-hist' }, q.choices.map((c, i) => el('li', null, [q.choices.length > 1 || c.q !== a.title ? el('span', { class: 'pk-q', text: c.q }) : null,
        el('span', { class: 'pk-opts' }, c.options.map((o, k) => el('span', { class: 'pk-o' + (live[i] === k + 1 ? ' on' : ''), 'data-live': live[i] === k + 1 ? '1' : null, title: [o.pros && '장점 ' + o.pros, o.cons && '단점 ' + o.cons].filter(Boolean).join('\n') }, [live[i] === k + 1 ? '✓ ' : null, o.name]))),
        !q.changed.length && live[i] && c.options[live[i] - 1] && c.options[live[i] - 1].pros ? el('span', { class: 'pk-pro', text: '추천한 까닭 — ' + c.options[live[i] - 1].pros }) : null]))),
      q.changed.map((x) => el('p', { class: 'q-line pk-changed' }, [el('b', { text: '바꿈' }), ' · ' + x.by + ' · ' + fmtFull(x.at) + ' — ' + pickText(a, x.picks) + (x.text ? ' · ' + x.text : '')])),
      handledLine(a),
    ])
    const last = askEvents(a).pop()
    if (pend) { d.change = false; box.appendChild(el('p', { class: 'act-note', 'data-ask-pending': answerDecision(pend) || '1', text: '바꾸는 중 — 수집기가 1분 안에 이 change 의 피드백으로 전해요.' })); return box }
    const why = askWhy(a)
    if (why) { if (!S.preview) box.appendChild(el('p', { class: 'act-note', 'data-ask-why': whyTag(), text: why })) } else if (!d.change) {
      box.appendChild(el('button', { type: 'button', class: 'btn sm', 'data-ask-change-open': a.id, onclick: (e) => { const host = e.currentTarget.parentElement; d.change = true; d.p = live.slice(); d.text = ''; e.currentTarget.replaceWith(pickForm(a, live)); const r = host.querySelector('input:checked'); if (r) r.focus() } }, '바꾸기'))
    } else box.appendChild(pickForm(a, live))
    addAskMsg(box, a, last)
    return box
  }
  function addAskMsg(box, a, last) {
    const m = S.qMsg[a.id] || (last && evStatus(last) === 'bad' ? { text: '보낸 답을 받지 않았어요 — ' + last.result, bad: true } : null)
    if (m) box.appendChild(el('p', { class: 'act-msg' + (m.bad ? ' bad' : ''), role: 'status', text: m.text }))
  }
  // 쓰던 답(이 방문 동안) — 처음에는 추천안이 골라져 있다(하나만 바꿔도 두 번이면 끝)
  function askDraft(a) {
    S.askDraft = S.askDraft || {}
    return S.askDraft[a.id] || (S.askDraft[a.id] = { p: a.q ? a.q.choices.map((c, i) => (a.q.rec ? a.q.rec[i] : c.options.findIndex((o) => o.rec) + 1 || null)) : [], text: '', change: false })
  }
  let pickSeq = 0
  // 고르는 칸 — base 가 있으면 「바꾸기」(지금 정해진 것과 달라야 보낼 수 있다). bar 가 있으면 「고른 대로 보내기」를 거기(「모두 추천안으로」 옆)에 늘 보인다
  function pickForm(a, base, bar) {
    const q = a.q, d = askDraft(a), uid = 'pk' + (++pickSeq), busy = !!S.sending[a.id], many = q.choices.length > 1
    const from = base || q.rec
    const form = el('div', { class: 'pk-form', 'data-pick-form': a.id })
    const ta = el('textarea', { 'data-pick-text': '1', rows: '2', maxlength: '2000', 'aria-label': '덧붙일 말', placeholder: '덧붙일 말(선택) — 작업자에게 그대로 전해져요' })
    ta.value = d.text
    const send = el('button', { type: 'button', class: 'btn primary', 'data-pick-send': base ? 'change' : 'choose', onclick: () => sendPicks(a, d.p.slice(), d.text, base ? 'change' : 'choose') })
    const need = el('p', { class: 'cf-need', 'data-pick-need': '1' })
    const sync = () => {
      const left = d.p.filter((x) => x == null).length, diff = from ? d.p.filter((x, i) => x !== from[i]).length : 0
      const noText = d.p.includes(0) && !d.text.trim(), touched = !from || diff > 0 || !!d.text.trim()
      need.textContent = left ? '아직 고르지 않은 것 ' + left + '개' : noText ? '「글로 답할게요」를 골랐어요 — 아래 칸에 적어 주세요.' : base && !touched ? '다른 안을 고르면 보낼 수 있어요.' : ''
      need.hidden = !need.textContent
      send.disabled = busy || left > 0 || noText || (!!base && !touched)
      send.textContent = busy ? '보내는 중…' : base ? '이 안으로 바꾸기' : '고른 대로 보내기' + (diff && q.rec && many ? ' · 추천과 다른 것 ' + diff : '')
    }
    q.choices.forEach((c, i) => {
      const opt = (n, kids, cls) => {
        const r = el('input', { type: 'radio', name: uid + '-' + i, value: String(n), 'data-pick': i + 1 + ':' + n, disabled: busy })
        r.checked = d.p[i] === n
        r.addEventListener('change', () => { d.p[i] = n; if (!n) ta.focus(); sync() })
        return el('label', { class: 'pk-opt ' + (cls || '') }, [r, el('span', { class: 'pk-main' }, kids)])
      }
      form.appendChild(el('fieldset', { class: 'pk-set' }, [
        el('legend', { class: many || c.q !== a.title ? 'pk-q' : 'pk-sr' }, (many ? i + 1 + '. ' : '') + c.q),
        c.options.map((o, k) => opt(k + 1, [el('span', { class: 'pk-name' }, [el('b', { text: o.name }), o.rec ? el('span', { class: 'pill pk-rec', text: '추천' }) : null, base && base[i] === k + 1 ? el('span', { class: 'pill', text: '지금 안' }) : null]),
          o.pros ? el('span', { class: 'pk-pc' }, [el('b', { class: 'pro', text: '장점' }), ' ' + o.pros]) : null, o.cons ? el('span', { class: 'pk-pc' }, [el('b', { class: 'con', text: '단점' }), ' ' + o.cons]) : null])),
        opt(0, '글로 답할게요', 'txt'),
      ]))
    })
    ta.addEventListener('input', () => { d.text = ta.value; sync() })
    form.appendChild(ta)
    if (bar) { bar.appendChild(send); bar.appendChild(need) } else form.appendChild(el('div', { class: 'pk-foot' }, [need, el('div', { class: 'q-acts' }, [send])]))
    sync()
    return form
  }
  // 답을 보낼 수 없는 까닭 — (v1.33) 되돌리기 어려운 물음은 출처가 따로 막을 수 있다(바깥에서 접속한 앞단 화면)
  const askWhy = (a) => sendWhy([a.role], 'answer') || (SRC.hardWhy && isHardAsk(a) ? SRC.hardWhy() : '')
  const isHardAsk = (a) => !!(a.q && a.q.hard) || HARD_KIND_KO.includes(a.kind)
  function sendPicks(a, picks, text, verb) {
    if (askWhy(a) || S.sending[a.id]) return
    const go = (confirmed) => { S.sendingDec[a.id] = verb; sendQ(a.id, 'answer', 'decision=' + verb + '\npicks=' + picks.join(',') + (text.trim() ? '\n' + text.trim() : ''), verb === 'change' ? '바꾸기' : '답', confirmed) }
    if (!isHardAsk(a) || verb === 'change') { go(); return }
    confirmBox({ title: '되돌리기 어려운 일이에요', ok: '이대로 진행', warn: '누르면 — ' + (a.q.effect || a.title), body: [el('b', { text: a.title }), ' → ' + pickText(a, picks)] }).then((r) => { if (r) go(true) })
  }
  // 저절로 진행하는 때 — 「16:32 에 추천안으로 진행해요」 · 「기다려 주세요」
  function dueLine(a) {
    const q = a.q
    if (!q) return null
    const asking = askEvents(a).some((e) => askDec(e) === 'wait' && evStatus(e) === 'pending')
    if (q.wait && q.wait.lost) return el('p', { class: 'au-line held', 'data-auto': 'lost', text: '보낸 답을 처리하지 못했어요 — 다시 답해 주세요. 그때까지 저절로 진행하지 않아요.' })
    if (q.wait) return el('p', { class: 'au-line held', 'data-auto': 'held', text: '답할 때까지 기다려요 — 「기다려 주세요」 · ' + q.wait.by + ' · ' + hhmm(q.wait.at) })
    if (asking) return el('p', { class: 'au-line held', 'data-auto': 'holding', text: '저절로 진행하기를 멈추는 중 — 수집기가 1분 안에 받아요.' })
    if (!isFinite(q.due)) return AUTO_NO[q.autoNo] ? el('p', { class: 'au-line', 'data-auto': q.autoNo, text: AUTO_NO[q.autoNo] }) : null
    const late = q.due <= Date.now()
    return el('div', { class: 'au-line on', 'data-auto': late ? 'late' : 'due' }, [
      el('span', null, late ? '곧 추천안으로 진행해요 — 지금 답하면 그 답이 먼저예요.' : [el('b', { text: hhmm(q.due) + ' 에 추천안으로 진행해요' }), ' — 그 전에 답하면 답대로 해요.']),
      askWhy(a) ? null : el('button', { type: 'button', class: 'btn sm', 'data-ask-hold': a.id, disabled: !!S.sending[a.id], onclick: () => { S.sendingDec[a.id] = 'wait'; sendQ(a.id, 'answer', 'decision=wait', '기다려 주세요') } }, '기다려 주세요'),
    ])
  }
  function askActs(a, pend) {
    const box = el('div', { class: 'q-act-box' }), q = a.q
    const last = askEvents(a).pop()
    if (q && isHardAsk(a) && q.effect) {
      box.appendChild(el('p', { class: 'ask-effect', 'data-ask-effect': '1' }, [el('b', { text: '답하면 일어나는 일' }), ' — ' + q.effect, q.touches.length ? el('span', { class: 'faint', text: ' (' + q.touches.join(' · ') + ')' }) : null]))
    }
    if (pend) {
      const d = answerDecision(pend), ps = /^picks=([\d,]+)$/.exec(str(pend.text).split('\n')[1] || '')
      box.appendChild(el('p', { class: 'act-note', 'data-ask-pending': d || '1', text: '처리 중 — 수집기가 1분 안에 작업자에게 전해요' + (ps && q ? '(보낸 답: ' + pickText(a, ps[1].split(',').map(Number)) + ')' : d ? '(보낸 답: ' + d + ')' : '') + '.' }))
      return box
    }
    const why = askWhy(a), busy = S.sending[a.id]
    const due = dueLine(a)
    const b = (dec, cls, label, go) => el('button', { type: 'button', class: 'btn ' + cls, 'data-ask-act': dec, disabled: !!busy, onclick: go || (() => answerAct(a, dec)) }, busy && S.sendingDec[a.id] === dec ? '보내는 중…' : label)
    if (q && q.choices.length) {
      if (due) box.appendChild(due)
      if (why) { box.appendChild(pickRead(a)); box.appendChild(el('p', { class: 'act-note', 'data-ask-why': whyTag(), text: why })) } else {
        const bar = el('div', { class: 'q-acts pk-all' }, q.rec ? [b('recommend', '', q.choices.length > 1 ? '모두 추천안으로' : '추천안으로 — ' + cut(pickName(q.choices[0], q.rec[0]), 26), () => sendPicks(a, q.rec.slice(), '', 'choose'))] : null)
        box.appendChild(bar)
        box.appendChild(pickForm(a, null, bar))
      }
    } else if (q && q.opinions) { // (v1.47) 의견 — 승인 아니면 거절
      if (why) box.appendChild(el('p', { class: 'act-note', 'data-ask-why': whyTag(), text: why }))
      else box.appendChild(el('div', { class: 'q-acts' }, [b('approve', 'primary', '승인'), b('reject', 'danger-line', '거절')]))
    } else if (q && !isHardAsk(a)) { // 안 없이 온 물음 — 글로 답한다
      if (due) box.appendChild(due)
      if (why) box.appendChild(el('p', { class: 'act-note', 'data-ask-why': whyTag(), text: why }))
      else {
        const d = askDraft(a), ta = el('textarea', { 'data-pick-text': '1', rows: '3', maxlength: '2000', 'aria-label': '답', placeholder: '답을 적어 주세요 — 작업자에게 그대로 전해져요' })
        const send = b('comment', 'primary', '답 보내기', () => { if (d.text.trim()) { S.sendingDec[a.id] = 'comment'; sendQ(a.id, 'answer', 'decision=comment\n' + d.text.trim(), '답') } })
        ta.value = d.text
        send.disabled = !!busy || !d.text.trim()
        ta.addEventListener('input', () => { d.text = ta.value; send.disabled = !d.text.trim() })
        box.appendChild(el('div', { class: 'pk-form' }, [ta, el('div', { class: 'q-acts' }, [send])]))
      }
    } else {
      if (due) box.appendChild(due)
      if (why) box.appendChild(el('p', { class: 'act-note', 'data-ask-why': whyTag(), text: why }))
      else box.appendChild(el('div', { class: 'q-acts' }, [b('approve', 'primary', '승인'), b('reject', 'danger-line', '거절'), b('comment', '', '의견 보내기')]))
    }
    addAskMsg(box, a, last)
    return box
  }
  // 보낼 수 없는 사람 · 미리 보기 — 안을 읽기만
  function pickRead(a) {
    return el('ul', { class: 'pk-read' }, a.q.choices.map((c, i) => el('li', null, [el('span', { class: 'pk-q', text: (a.q.choices.length > 1 ? i + 1 + '. ' : '') + c.q }),
      c.options.map((o) => el('span', { class: 'pk-main' }, [el('span', { class: 'pk-name' }, [el('b', { text: o.name }), o.rec ? el('span', { class: 'pill pk-rec', text: '추천' }) : null]),
        o.pros ? el('span', { class: 'pk-pc' }, [el('b', { class: 'pro', text: '장점' }), ' ' + o.pros]) : null, o.cons ? el('span', { class: 'pk-pc' }, [el('b', { class: 'con', text: '단점' }), ' ' + o.cons]) : null]))])))
  }
  function answerAct(a, dec) {
    if (askWhy(a)) return
    const said = !!(a.q && a.q.opinions)
    const T = {
      approve: ['승인 — ', '승인 보내기', '덧붙일 말(선택)', '작업자가 이 일을 해도 된다고 답해요.'],
      reject: ['거절 — ', '거절 보내기', '까닭(선택 — 작업자에게 그대로 전해져요)', '작업자에게 하지 말라고 답해요.'],
      ...(a.q && a.q.opinions ? { approve: ['승인 — ', '승인하고 보내기', '덧붙일 말(선택) — 의견 앞에 붙여 작업자에게 전해요', '의견 ' + a.q.opinions.length + '개를 공식 피드백으로 작업자에게 보내요.'],
        reject: ['거절 — ', '거절 보내기', '까닭(필수) — 의견을 남긴 사람과 대시보드를 보는 사람에게 보여요', '작업은 바뀌지 않아요.'] } : null),
      comment: ['의견 — ', '의견 보내기', '의견', '승인 · 거절 대신 의견을 보내요 — 작업자가 읽고 고쳐서 다시 물어요.'],
    }[dec]
    // (v1.31) 되돌리기 어려운 일의 승인 — 누르기 전에 무엇이 일어나는지(적힌 효과, 없으면 요청 글)를 다시 보인다
    const hard = dec === 'approve' && isHardAsk(a), effect = hard && a.q ? a.q.effect : ''
    confirmBox({ title: T[0] + a.title, ok: T[1], danger: dec === 'reject', input: T[2], required: dec === 'comment' || said && dec === 'reject', need: said ? '까닭을 적어야 거절할 수 있어요.' : '의견을 적어야 보낼 수 있어요.',
      warn: effect ? '승인하면 — ' + effect : '', extra: hard && !effect && a.body ? el('div', { class: 'cf-effect', 'data-cf-effect': '1' }, [el('b', { class: 'small', text: '승인하면 일어나는 일' }), mdBox(a.body, 'md q-body')]) : null,
      body: [el('b', { text: a.id }), ' — ' + T[3] + ' ' + SHEET_ROW + '에 한 줄로 남고, 수집기가 1분 안에 작업자에게 전해요. 먼저 온 답 하나만 받아요.'] })
      .then((r) => {
        if (!r) return
        S.sendingDec[a.id] = dec
        sendQ(a.id, 'answer', 'decision=' + dec + (said && (dec === 'approve' || dec === 'reject') ? '\nseen=' + a.q.opinions.map((o) => o.id).join(',') : '') + (r.text ? '\n' + r.text : ''), DEC_TOKEN[dec], hard)
      })
  }
  // (v1.31) 카드 · 목록 행 바로 아래 「답하기」 한 줄 — 누르면 자세히의 「답할 것」으로 곧바로
  function ansSlot(c) { const n = el('span', { class: 'ans-slot', 'data-ans-key': c.key }); fillAnsSlot(n, c); return n }
  function fillAnsSlot(n, c) {
    clear(n)
    const list = S.asks.filter((a) => a.q && asksOf(c.key)(a) && askBellState(a) === 'wait').sort(newest)
    n.hidden = !list.length
    if (!list.length) return
    const a = list[0], k = a.q.choices.length, due = list.map((x) => x.q.due).filter(isFinite).sort((x, y) => x - y)[0]
    n.appendChild(el('button', { type: 'button', class: 'wt-line ans', 'data-ans': a.id, title: list.map((x) => x.title).join('\n') + '\n(눌러서 바로 답하기)', onclick: (e) => openAnswer(c, e.currentTarget) },
      el('span', { class: 'ans-in' }, [el('b', { text: '답하기' }), due ? ' · ' + (due <= Date.now() ? '곧' : hhmm(due) + ' 에') + ' 추천안으로' : null,
        ' — ' + (list.length > 1 ? '물음 ' + list.length + '개' : (k > 1 ? '정할 것 ' + k + '개 · ' : '') + a.title)])))
  }
  const openAnswer = (c, opener) => openAt(c.key, opener, 'ask')
  function openAt(key, opener, part) {
    openDetail(key, opener)
    toPart($('drawerBody').querySelector('.detail'), part, true)
  }
  // 계획 줄의 물음 — 답을 기다리면 「물을 것」, 답했으면 「답함 — … 이어서 진행」(승인 요청 번호로 잇는다)
  function askPlanAnswer(id) {
    const n = el('span', { class: 'pl-why', 'data-plan-ask': id })
    n._fill = () => { const a = S.asks.find((x) => x.id === id); n.textContent = !a || a.answer === '취소' ? '' : a.answer === ASK_WAIT ? (askHidden(a) ? '' : '답 기다림 · ' + id) : '답함 — ' + answerSum(a); n.hidden = !n.textContent }
    n._fill()
    return n
  }
  const answerSum = (a) => pickText(a, livePicks(a)) + (a.q && a.q.auto && !a.q.changed.length ? '(자동 · 추천안)' : '') || (a.text ? firstLine(a.text) : a.answer)
  function askPlanSlot(h, cls, tag) {
    const n = el(tag || 'span', { 'data-plan-ask': h.ask })
    n._fill = () => {
      const a = S.asks.find((x) => x.id === h.ask)
      n.hidden = !!a && askHidden(a)
      const done = a && a.answer !== ASK_WAIT && a.answer !== '취소'
      n.className = cls + ' pl-' + (done ? 'answered' : 'question')
      n.setAttribute('data-plan', done ? 'answered' : 'question')
      const text = done ? answerSum(a) + ' — 이어서 진행해요' : h.text + (h.why ? ' — ' + h.why : ''), at = done && isFinite(a.answeredAt) ? a.answeredAt : h.at
      n.title = '물을 것 — ' + h.text + (h.why ? ' · 까닭: ' + h.why : '') + (done ? '\n답함 — ' + answerSum(a) : '')
      add(clear(n), [el('b', { class: 'pl-k', text: done ? '답함' : '물을 것' }), isFinite(at) ? el('span', { class: 'pl-when', 'data-t': at, 'data-pre': ' ', text: ' ' + rel(at) }) : null, ' ', text])
    }
    n._fill()
    return n
  }
  function renderAsks() {
    const wait = S.asks.filter(askOpen).sort(newest)
    const t = (a) => Math.max(a.answeredAt || 0, a.handledAt || 0, a.at || 0)
    const rest = S.asks.filter((a) => a.answer !== ASK_WAIT).sort((a, b) => t(b) - t(a))
    const auto = rest.filter((a) => a.q && a.q.auto).sort((a, b) => b.answeredAt - a.answeredAt), done = rest.filter((a) => !auto.includes(a))
    $('asksCount').textContent = String(wait.length)
    const ul = $('asksList')
    syncAsks(ul, wait)
    if (!wait.length) ul.appendChild(el('li', { class: 'q-empty', text: S.asks.length ? '답을 기다리는 승인 요청이 없어요.' : '아직 승인 요청이 없어요 — 작업자가 정할 것이 생기거나 push · 병합 · 배포 같은 일을 하기 전에 여기로 물어요.' }))
    // (v1.31) 저절로 정한 것 — 사람이 답한 것과 섞지 않는다. 하루 안의 것이 있으면 펼쳐 둔다(그 뒤는 사람이 접고 편 대로)
    const au = $('asksAuto')
    if (au.hidden && auto.length) au.open = Date.now() - auto[0].answeredAt < 24 * 3600 * 1000
    au.hidden = !auto.length
    $('asksAutoN').textContent = String(auto.length)
    syncAsks($('asksAutoList'), auto.slice(0, 60))
    $('asksDone').hidden = !done.length
    $('asksDoneN').textContent = String(done.length)
    syncAsks($('asksDoneList'), done.slice(0, 60))
  }
  /* (2026-12-20 dashboard-card-ask-bell) 칸반 카드 · 목록 행의 종 — 답 기다리는 승인 요청이 걸린 change 는 그 요청이 멈추게 하는 것이다.
     상태: 답 기다림(wait — 진한 빨강 「🔔 N」) · 답을 보냈거나 답을 받아 처리 중(busy — 흐린 「🔔 처리 중」) · 처리함 · 못 함 · 취소(없음).
     걸린 change 가 없는 요청은 여기 오지 않는다(종 알림 · 탭에만). 원천은 S.asks(탭 「승인 요청」 · 스냅숏 asks)의 change 칸 하나뿐. */
  function askBellState(a) {
    if (a.answer === ASK_WAIT) return askHidden(a) ? null : askPend(a) ? 'busy' : 'wait'
    if (a.answer === '취소') return null
    return a.handled === '처리함' || a.handled === '못 함' ? null : 'busy'
  }
  // 그 카드에 걸린 승인 요청 — change 는 change 칸, 단순 작업(Q-)은 「질문」의 승인 요청 칸
  function asksOf(key) {
    const q = isTaskKey(key) ? S.qa.find((x) => x.id === key) : null
    return isTaskKey(key) ? (a) => !!q && q.ask === a.id : (a) => askKeys(a).includes(key)
  }
  // 승인 요청이 걸린 change — change 칸과, 그 요청이 걸린 질문(Q-)의 change
  const askKeys = (a) => [a.change].concat(S.qa.filter((q) => q.ask === a.id).map((q) => q.change)).filter(Boolean)
  /* 보류한 change 에 걸린, 아직 답하지 않은 승인 요청은 감춘다(지우거나 취소하지 않음 — 재생하면 그대로 다시 보인다).
     목록 · 개수 · 종 · 카드의 종 · 「답하기」 · 알림이 모두 askOpen 하나로 정한다. */
  const askHidden = (a) => a.answer === ASK_WAIT && askKeys(a).some((k) => { const c = findChange(k); return !!c && !stageOf(c.stage).end && isHeld(c) })
  const askOpen = (a) => a.answer === ASK_WAIT && !askHidden(a)
  const findCard = (key) => findChange(key) || findTask(key)
  function askBellsOf(key) {
    const out = { wait: [], busy: [] }
    S.asks.filter(asksOf(key)).sort(newest).forEach((a) => { const st = askBellState(a); if (st) out[st].push(a) })
    return out
  }
  // (v1.25) 이 change 에 한 질문의 칸반 표시: 기다림(접수 · 답하는 중 + 보냈는데 수집기가 아직 못 받은 것) · 아직 안 읽은 답
  function qaBadgeOf(key) {
    const list = qaAskList(key)
    const pend = eventsOf(key).filter((e) => e.kind === 'qa-ask' && evStatus(e) === 'pending').length
    return { wait: list.filter((q) => QA_OPEN.includes(q.status)).length + pend,
      unread: list.filter((q) => q.status === '답함' && q.answeredText && S.seen.r[q.id] !== q.answeredText).length }
  }
  function askSlot(c) { const n = el('span', { class: 'ask-slot', 'data-ask-key': c.key }); fillAskSlot(n, c); return n }
  function fillAskSlot(n, c) {
    clear(n)
    const g = askBellsOf(c.key)
    const mk = (st, list) => {
      const label = st === 'wait' ? String(list.length) : '처리 중' + (list.length > 1 ? ' ' + list.length : '')
      const tip = (st === 'wait' ? '답을 기다리는 승인 요청 — 이 작업이 멈춰 있어요' : '답을 받아 처리 중인 승인 요청') + '\n' + list.map((a) => a.id + ' ' + a.title).join('\n') + '\n(눌러서 승인 요청 칸으로)'
      return el('button', { type: 'button', class: 'ask-bell ' + st, 'data-ask-bell': st, 'data-ask-n': String(list.length), 'data-ask-ids': list.map((a) => a.id).join(' '),
        title: tip, 'aria-label': tip.replace(/\n/g, ' · '), onclick: (e) => { e.stopPropagation(); showAsk(list[0].id) } }, ['🔔 ', el('span', { class: 'ask-bell-n', text: label })])
    }
    if (g.wait.length) n.appendChild(mk('wait', g.wait))
    if (g.busy.length) n.appendChild(mk('busy', g.busy))
    // (v1.25) 질문하기 — 답 기다림 「❓ 답 기다림」 · 답이 와서 아직 안 읽음 「💬 답 옴」(자세히를 열면 읽은 것으로 사라짐). 누르면 그 change 자세히
    const qk = qaAskOn() ? qaBadgeOf(c.key) : { wait: 0, unread: 0 }
    const mkQ = (st, count, label, tip) => el('button', { type: 'button', class: 'ask-bell qk-bell ' + st, 'data-qk-bell': st, 'data-qk-n': String(count), title: tip, 'aria-label': tip,
      onclick: (e) => { e.stopPropagation(); openDetail(c.key, e.currentTarget) } }, [label])
    if (qk.wait) n.appendChild(mkQ('wait', qk.wait, '❓ 답 기다림' + (qk.wait > 1 ? ' ' + qk.wait : ''), '질문에 답을 기다리는 중이에요(눌러서 자세히)'))
    if (qk.unread) n.appendChild(mkQ('new', qk.unread, '💬 답 옴' + (qk.unread > 1 ? ' ' + qk.unread : ''), '질문에 답이 왔어요 — 자세히를 열면 읽은 것으로 쳐요'))
    const host = n.parentElement
    const pad = (g.wait.length ? 52 : 0) + (g.busy.length ? 80 : 0) + (qk.wait ? 108 : 0) + (qk.unread ? 84 : 0)
    if (host) { host.classList.toggle('has-ask', pad > 0); host.style.setProperty('--ask-pad', pad ? pad + 8 + 'px' : '0px') }
  }
  function refreshAskBells() {
    document.querySelectorAll('.ask-slot[data-ask-key]').forEach((n) => { const c = findCard(n.getAttribute('data-ask-key')); if (c) fillAskSlot(n, c) })
    document.querySelectorAll('.ans-slot[data-ans-key]').forEach((n) => { const c = findChange(n.getAttribute('data-ans-key')); if (c) fillAnsSlot(n, c) }) // (v1.31)
    document.querySelectorAll('[data-plan-ask]').forEach((n) => { if (n._fill) n._fill() })
  }
  // 종을 누르면 그 승인 요청 카드로(끝난 것 칸이 접혀 있으면 펼침) — 답하는 단추는 그 카드에 그대로 있다
  function showAsk(id) {
    setSpace('asks')
    setTimeout(() => {
      const n = document.querySelector('#asksView .q-card.ask[data-ask="' + CSS.escape(id) + '"]')
      if (!n) return
      const d = n.closest('details')
      if (d && !d.open) d.open = true
      try { n.scrollIntoView({ block: 'center' }) } catch (e) { /* 없음 */ }
      n.classList.remove('flash')
      void n.offsetWidth
      n.classList.add('flash')
    }, 30)
  }
  // 자세히 보기 안 — 그 change 에 걸린 승인 요청. (v1.31) 답 기다림은 위쪽(which=wait — 단계 아래 띠가 가리킨다), 답한 것 · 저절로 정한 것은 접어서(done)
  function askBox(c, which) {
    const box = el('div', { class: 'ask-box ' + which, 'data-ask-box': c.key, 'data-ask-which': which, hidden: true }, [
      which === 'wait' ? secTitle('답할 것') : null, el('ul', { class: 'q-list' })])
    fillAskBox(box)
    return box
  }
  function fillAskBox(box) {
    const key = box.getAttribute('data-ask-box'), wait = box.getAttribute('data-ask-which') === 'wait'
    const mine = S.asks.filter(asksOf(key)).sort(newest)
    const list = mine.filter((a) => (wait ? askOpen(a) : a.answer !== ASK_WAIT)), hid = wait ? mine.filter(askHidden) : []
    box.hidden = !list.length && !hid.length
    if (wait) box.querySelector('.sec-title').hidden = !list.length
    syncAsks(box.querySelector('.q-list'), list, true)
    const old = box.querySelector('.ask-held')
    if (old) old.remove()
    if (hid.length) box.appendChild(el('div', { class: 'ask-held', 'data-ask-held': String(hid.length) }, [
      el('b', { text: '보류 중이라 숨긴 승인 요청 ' + hid.length + '건' }),
      el('ul', null, hid.map((a) => el('li', null, [el('span', { class: 'mono', text: a.id }), ' ' + a.title]))),
      el('p', { class: 'faint small', text: '재생하면 승인 요청 목록에 다시 나와요.' }),
    ]))
  }

  /* (v1.25) change 카드의 「질문하기」 — 피드백(재작업 지시)과 따로, 작업 지시가 아닌 단순 질문.
     qa-ask 사건(key = change, 글 = 질문) → 수집기가 질문 큐에 분류 「질문」 · change 칸으로 두고 오케스트레이터가 qa.py answer 로 답한다.
     답은 이 자리와 「질문 · 단순 작업」 칸 양쪽에 같은 카드로 보인다. 질문인지 피드백인지는 사람이 단추로 고른다 — 글 뜻은 읽지 않는다. */
  const qaAskOn = () => S.queuesOn && contractAtLeast('1.25')
  const qaAskList = (key) => S.qa.filter((q) => q.cls === '질문' && q.change === key && q.status !== 'change 로 옮김')
  function cqBox(c) {
    const box = el('div', { class: 'cq-box', 'data-cq-box': c.key })
    fillCq(box)
    return box
  }
  function fillCq(box) {
    const key = box.getAttribute('data-cq-box')
    const c = findChange(key)
    clear(box)
    box.hidden = !c || !qaAskOn()
    if (box.hidden) return
    const evs = eventsOf(key).filter((e) => e.kind === 'qa-ask')
    const pend = evs.filter((e) => evStatus(e) === 'pending').pop()
    const last = evs[evs.length - 1]
    box.appendChild(el('p', { class: 'cq-lead faint small', text: '진행 상황 · 이유 같은 것을 물어요. 질문은 작업 지시가 아니라서 재작업 · 보류가 되지 않고, 답은 여기와 「질문 · 단순 작업」 칸에 보여요.' }))
    const why = sendWhy(ROLES, 'qa-ask')
    if (why) box.appendChild(el('p', { class: 'act-note', 'data-cq-why': whyTag(), text: why }))
    else box.appendChild(el('button', { type: 'button', class: 'btn', 'data-cq-ask': key, disabled: S.sending[key] || pend ? '' : null, onclick: () => askQuestion(c) },
      [el('b', { text: S.sending[key] === 'qa-ask' ? '보내는 중…' : '질문하기' }), el('span', { class: 'act-sub', text: '답만 받아요 · 재작업 아님' })]))
    if (pend) box.appendChild(el('p', { class: 'act-note', 'data-cq-pending': '1', text: '처리 중 — 수집기가 1분 안에 질문으로 받아요.' }))
    else if (last && evStatus(last) === 'bad') box.appendChild(el('p', { class: 'act-msg bad', role: 'status', 'data-cq-bad': '1', text: '질문을 받지 않았어요 — ' + last.result }))
    const list = qaAskList(key)
    const wait = list.filter((q) => QA_OPEN.includes(q.status)).sort(newest), rest = list.filter((q) => !QA_OPEN.includes(q.status)).sort(newest)
    if (list.length) {
      const ul = el('ul', { class: 'q-list' })
      wait.concat(rest).forEach((q) => ul.appendChild(qaCard(q, true)))
      box.appendChild(ul)
    }
    // 이 자세히 보기에서 답을 봤으면 읽은 것으로(질문 칸을 열어 보는 것과 같음 — 종 · 새 답 표시가 줄어듦)
    if (!box.isConnected) queueMicrotask(() => { if (box.isConnected) fillCq(box) }) // 자세히에 붙은 뒤 한 번 더(그때 읽은 것으로 침 — renderDrawer 가 같은 차례에 붙인다)
    // (2026-12-20) 서랍이 지금 이 change 로 열려 있을 때만 — 닫힌 서랍(hidden)에 남은 칸이 20초 읽기마다 새 답을 읽은 것으로 치면 칸반 「💬 답 옴」이 뜨지 않았다
    if (!document.hidden && box.isConnected && S.open === key && !$('drawer').hidden) {
      const fresh = list.filter((q) => q.status === '답함' && q.answeredText && S.seen.r[q.id] !== q.answeredText)
      if (fresh.length) {
        fresh.forEach((q) => { S.seen.r[q.id] = q.answeredText; S.justRead[q.id] = q.answeredText })
        seenSave()
        spN('qa', S.qa.filter((q) => !qaEnded(q)).length, unreadQa().length > 0)
        renderBell()
        setTimeout(refreshAskBells, 0) // 칸반 「답 옴」 배지는 자세히를 열면 사라짐(justRead 는 이 방문 동안 질문 칸 표시용이라 따로 센다)
      }
    }
  }
  function askQuestion(c) {
    if (sendWhy(ROLES, 'qa-ask') || S.sending[c.key]) return
    confirmBox({ title: '질문하기 — ' + c.key, ok: '질문 보내기', input: '묻고 싶은 것', required: true, need: '물을 것을 적어야 보낼 수 있어요.',
      body: [el('b', { text: c.key }), ' 에 대해 물어요. 오케스트레이터가 답하고, 답은 이 자리와 「질문 · 단순 작업」 칸에 보여요. 질문은 작업 지시가 아니에요 — 고치게 하려면 「' + (c.stage === REVIEW ? '반려' : '피드백 보내기') + '」를 쓰세요.'] })
      .then((r) => { if (r) send(c, 'qa-ask', r.text) })
  }

  /* 질문 카드 */
  const qaStCls = (s) => (s === '답함' ? 'good' : s === '확인함' || s === '안 함' ? '' : s === 'change 로 옮김' ? 'moved' : s === '못 함' ? 'bad' : 'wait')
  const QA_CLS_PILL = { 질문: 'cls-q', '단순 작업': 'cls-t', 마케팅: 'cls-m' } // (v1.9 마케팅)
  function qaCard(q, inDetail) {
    const pend = qaPend(q)
    const unread = q.status === '답함' && q.answeredText && (S.seen.r[q.id] !== q.answeredText || S.justRead[q.id] === q.answeredText)
    const follows = S.qa.filter((x) => x.follow === q.id).sort(newest)
    const moved = /^change (\S+\/\S+)/.exec(q.related)
    const mc = moved ? findChange(moved[1]) : null
    return el('li', { class: 'q-card qa', 'data-qa': q.id, 'data-flow-key': q.id, 'data-status': q.status, 'data-state': pend ? 'busy' : QA_OPEN.includes(q.status) ? 'wait' : q.status === '답함' ? 'answered' : 'done' }, [
      el('div', { class: 'q-top' }, [
        el('span', { class: 'q-id mono', text: q.id }),
        el('span', { class: 'pill ' + (QA_CLS_PILL[q.cls] || 'cls-q'), 'data-cls': q.cls, title: q.cls === '마케팅' ? '분류 — 종료 change 의 「마케팅 · 홍보 진행」에서 왔어요' : '분류 — 작업자가 접수할 때 정해요', text: q.cls }),
        el('span', { class: 'pill ' + qaStCls(q.status), 'data-qa-status': q.status, text: qaStName(q) }),
        unread ? el('span', { class: 'pill new', 'data-new': '1', text: '새 답' }) : null,
        el('span', { class: 'q-when', title: '받은 때 ' + fmtFull(q.at), 'data-t': isFinite(q.at) ? q.at : null }, rel(q.at)),
        q.source ? el('span', { class: 'q-from', text: '· ' + q.source }) : null,
        q.follow ? el('button', { type: 'button', class: 'pill key on', 'data-follow': q.follow, title: '앞 질문 ' + q.follow + ' 에 이어서 물은 것 — 눌러서 앞 질문 보기', onclick: () => showQa(q.follow) }, '← ' + q.follow) : null,
      ]),
      el('p', { class: 'q-text', text: q.text || '(글 없음)' }),
      q.interpret ? el('p', { class: 'q-interp', text: '작업자 해석: ' + q.interpret }) : null,
      q.answer ? qaAnswerBox(q, unread) : null,
      moved && !(inDetail && q.cls === '질문' && q.status !== 'change 로 옮김') ? el('p', { class: 'q-change' }, [q.status === 'change 로 옮김' ? 'change 로 옮김' : q.cls === '마케팅' ? '홍보할 change' : q.cls === '질문' ? '질문한 change' : '관련 change',
        mc ? el('button', { type: 'button', class: 'pill key on', 'data-moved': moved[1], onclick: (e) => openDetail(moved[1], e.currentTarget) }, moved[1])
          : el('span', { class: 'pill key', 'data-moved': moved[1], text: moved[1] })]) : null,
      follows.length ? el('p', { class: 'q-follow' }, ['이어서 물음: '].concat(follows.map((f, i) => [i ? ' · ' : '',
        el('button', { type: 'button', class: 'pill key on', 'data-followed': f.id, onclick: () => showQa(f.id) }, f.id + ' ' + qaStName(f))]))) : null,
      q.status === 'change 로 옮김' ? null : qaActs(q, pend),
    ])
  }
  function qaAnswerBox(q, unread) {
    const related = q.related.replace(/^change \S+(\s+·\s+)?/, '')
    const links = related ? lineLinks(related) : []
    const d = el('details', { class: 'q-ans', 'data-qa-ans': q.id }, [
      el('summary', { text: '답' + (isFinite(q.answeredAt) ? ' · ' + fmtFull(q.answeredAt) : '') }),
      mdBox(q.answer, 'md'),
      related ? el('p', { class: 'q-line faint small', 'data-related': '1' }, ['관련: ', links.length ? links.map((l, i) => [i ? ' · ' : '',
        safeHref(l.url) ? el('a', { href: l.url, target: '_blank', rel: 'noopener', text: l.text || l.ctx || l.url }) : l.url]) : related]) : null,
    ])
    d.open = q.id in S.qaOpen ? S.qaOpen[q.id] : !!unread
    d.addEventListener('toggle', () => { S.qaOpen[q.id] = d.open })
    return d
  }
  function qaMsg(q) {
    const last = eventsOf(q.id).filter((e) => QA_EV[e.kind]).pop()
    return S.qMsg[q.id] || (last && evStatus(last) === 'bad' ? { text: qaEvName(q, last.kind) + ' — 받지 않았어요. ' + last.result, bad: true } : null)
  }
  // 사람이 볼 것 — 답이 온 것, 단순 작업은 하지 못한 것도(확인할 때까지)
  const toCheck = (q) => q.status === '답함' || (isTask(q) && q.status === '못 함')
  const qaEnded = (q) => QA_DONE.includes(q.status) && !toCheck(q)
  function qaActs(q, pend) {
    const box = el('div', { class: 'q-act-box' })
    if (pend) {
      box.appendChild(el('p', { class: 'act-note', 'data-qa-pending': pend.kind, text: '처리 중 · ' + qaEvName(q, pend.kind) + ' — 수집기가 1분 안에 받아요.' }))
      return box
    }
    const why = sendWhy(ROLES)
    if (why) box.appendChild(el('p', { class: 'act-note', 'data-qa-why': whyTag(), text: why }))
    else {
      const busy = S.sending[q.id]
      const b = (kind, cls, label) => el('button', { type: 'button', class: 'btn ' + cls, 'data-qa-act': kind, disabled: !!busy, onclick: () => qaAct(q, kind) }, busy === kind ? '보내는 중…' : label)
      const mk = q.cls === '마케팅' // (v1.9) 홍보 항목은 확인함만 — 다시 하려면 그 change 에서
      const acts = [
        toCheck(q) ? b('qa-ack', 'primary', '확인함') : null,
        !mk && (toCheck(q) || q.status === '확인함') ? b('qa-followup', '', qaEvName(q, 'qa-followup')) : null,
        mk ? null : b('qa-reclass', '', 'change 로 바꾸기'),
      ].filter(Boolean)
      if (acts.length) box.appendChild(el('div', { class: 'q-acts' }, acts))
    }
    const m = qaMsg(q)
    if (m) box.appendChild(el('p', { class: 'act-msg' + (m.bad ? ' bad' : ''), role: 'status', text: m.text }))
    return box
  }
  function qaAct(q, kind) {
    if (sendWhy(ROLES)) return
    if (kind === 'qa-ack') { sendQ(q.id, 'qa-ack', '', '확인함'); return }
    if (kind === 'qa-followup' && isTask(q)) {
      confirmBox({ title: '다시 요청 — ' + q.id, ok: '다시 요청 보내기', input: '더 하거나 고칠 것', required: true, need: '할 일을 적어야 보낼 수 있어요.',
        body: ['작업자가 새 번호로 받아 ' + q.id + '에 이어서 해요.'] })
        .then((r) => { if (r) sendQ(q.id, 'qa-followup', r.text, '다시 요청') })
      return
    }
    if (kind === 'qa-followup') {
      confirmBox({ title: '다시 묻기 — ' + q.id, ok: '다시 묻기 보내기', input: '이어서 물을 것', required: true, need: '물을 것을 적어야 보낼 수 있어요.',
        body: ['답을 보고 이어서 물어요. 작업자가 새 번호로 받아 이 질문(' + q.id + ')에 이어 답해요.'] })
        .then((r) => { if (r) sendQ(q.id, 'qa-followup', r.text, '다시 묻기') })
      return
    }
    confirmBox({ title: 'change 로 바꾸기 — ' + q.id, ok: 'change 로 바꾸기 보내기', input: '덧붙일 말(선택)',
      body: ['답만 하는 질문이 아니라 기능 change 로 다뤄 달라고 보내요. 작업자가 OpenSpec change 를 만들어 보드에 올리고, 이 질문은 「change 로 옮김」이 돼요.'] })
      .then((r) => { if (r) sendQ(q.id, 'qa-reclass', r.text, 'change 로 바꾸기') })
  }
  function renderQa() {
    const ans = S.qa.filter(toCheck).sort((a, b) => (b.answeredAt || 0) - (a.answeredAt || 0))
    const open = S.qa.filter((q) => QA_OPEN.includes(q.status)).sort(newest)
    const done = S.qa.filter(qaEnded).sort((a, b) => Math.max(b.ackAt || 0, b.answeredAt || 0, b.at || 0) - Math.max(a.ackAt || 0, a.answeredAt || 0, a.at || 0))
    $('qaCount').textContent = String(ans.length + open.length)
    const ul = clear($('qaList'))
    if (!ans.length && !open.length) ul.appendChild(el('li', { class: 'q-empty', text: S.qa.length ? '답을 기다리거나 확인할 질문이 없어요.' : '아직 질문이 없어요 — 「새 요청」에서 종류를 「질문」 · 「작업」으로 고르거나, 작업자가 답만 하면 되는 요청을 여기로 나눠요.' }))
    // 진행 중인 것(새것부터) 먼저, 그 아래 답이 온 것
    ;[['open', '진행 중', open], ['answered', '확인할 것', ans]].forEach(([k, name, list]) => {
      if (!list.length) return
      ul.appendChild(el('li', { class: 'q-group', 'data-qa-group': k }, [el('h3', null, [name + ' ', el('span', { class: 'num', text: String(list.length) })])]))
      list.forEach((q) => ul.appendChild(qaCard(q)))
    })
    $('qaDone').hidden = !done.length
    $('qaDoneN').textContent = String(done.length)
    const dl = clear($('qaDoneList'))
    done.slice(0, 60).forEach((q) => dl.appendChild(qaCard(q)))
  }


  /* ── (v1.9) 마케팅 · 홍보 — Accept 반영이 끝난 「종료」 change 의 홍보를 PO 가 정한다(docs/CONTRACT.md 「마케팅 · 홍보」) ──
     「마케팅 · 홍보 진행」(확인 창에서 할 것 · 강조할 점 · 「다 되면 홈페이지에 바로 올리기」) → marketing 사건(글 첫 줄 `items=… auto=on|off`)
     「홍보 안 함」 → marketing-skip. 상태는 질문 큐 항목(분류 「마케팅」 · change 칸)과 그 항목에 걸린 승인 요청으로 낸다 — 작업 트리가
     지워져도 남는다. 화면은 뜻을 읽지 않는다: 칸 값 그대로. */
  const MK_CLS = '마케팅'
  const MK_KINDS = ['marketing', 'marketing-skip']
  // [약속 낱말, 이름, 기본으로 고름, 덧붙임]
  const MK_ITEMS = [['blog', '블로그 글(한 · 영)', true, ''], ['card', '메인 페이지 최근 소식 카드', true, ''], ['tutorial', '튜토리얼 반영', true, ''],
    ['shorts', '쇼츠 영상(세로)', false, ''], ['product', '제품 페이지 강조', false, '이미 반영한 튜토리얼 · 제품 페이지 말고 추가로']]
  // (v1.12) 튜토리얼 반영 — 1.12 수집기만 이 낱말을 받는다. Accept 때 홈페이지(튜토리얼 · 제품 페이지)를 이미 반영한 change 는 기본으로 끈다
  const mkHomepageDone = (c) => !!(c.deploy && c.deploy.items && c.deploy.items.some((x) => x.kind === 'homepage'))
  function mkItemsFor(c) {
    return MK_ITEMS.filter((x) => x[0] !== 'tutorial' || contractAtLeast('1.12')).map((x) => x[0] !== 'tutorial' ? x
      : mkHomepageDone(c) ? [x[0], x[1], false, 'Accept 때 홈페이지를 이미 반영했어요 — 장을 더 고치거나 영상을 바꿀 때만']
        : [x[0], x[1], true, '그 기능을 다루는 장에 따라 하기 · 화면 그림 · 장 영상을 넣어요'])
  }
  const MK_LABEL = { pending: '홍보 처리 중', req: '홍보 요청됨', make: '홍보 만드는 중', preview: '홍보 미리 보기', done: '홈페이지 반영됨', skip: '홍보 안 함', fail: '홍보 못 함', open: '홍보 정하기 전' }
  const MK_CLS_PILL = { pending: 'wait', req: 'wait', make: 'wait', preview: 'rej', done: 'good', skip: '', fail: 'bad', open: '' }
  function mkItem(c) { return S.qa.filter((q) => q.cls === MK_CLS && q.change === c.key).sort(newest)[0] || null }
  // 상태: pending(보낸 사건 처리 중 · 받았지만 질문 칸을 아직 못 읽음) · req(접수) · make(답하는 중) · preview(답하는 중 + 걸린 승인 요청이 답 기다림) ·
  // done(답함 · 확인함 — 홈페이지 반영됨) · skip(안 함) · fail(못 함 — 다시 요청할 수 있음) · null(아직 정하지 않음)
  function mkState(c) {
    const q = mkItem(c)
    const last = eventsOf(c.key).filter((e) => MK_KINDS.includes(e.kind)).pop()
    const lst = last ? evStatus(last) : ''
    const after = () => !q || (q.status === '못 함' && (last.at || 0) > (q.answeredAt || 0)) // 못 함 뒤 다시 보낸 것
    if (last && (busyStatus(lst) || lst === 'ok') && after()) return { st: 'pending', q: null, ev: last }
    if (!q) return { st: null, q: null, ev: last }
    const ask = q.ask ? S.asks.find((a) => a.id === q.ask) || null : null
    const st = q.status === '접수' ? 'req' : q.status === '답하는 중' ? (ask && askOpen(ask) ? 'preview' : 'make')
      : q.status === '답함' || q.status === '확인함' ? 'done' : q.status === '안 함' ? 'skip' : q.status === '못 함' ? 'fail' : 'make'
    return { st, q, ask, ev: last }
  }
  // Accept 반영이 끝났는지 — 진행 중 · 멈춤(「사건 진행」 칸의 처리 결과)이나 하는 중 · 실패 항목이 있으면 까닭. 기록이 없는(7일 지남 · 채팅 병합) 종료 change 는 끝난 것으로
  function mkDeployWhy(c) {
    if (c.stage !== '종료') return '종료된 change 에만 정할 수 있어요'
    const a = c.action
    if (a && a.kind === 'accept') {
      const st = resultClass(a.result)
      if (busyStatus(st)) return 'Accept 반영이 아직 진행 중이에요'
      if (st !== 'ok') return 'Accept 반영이 끝나지 않았어요 — ' + a.result
    }
    if (c.deploy && c.deploy.items.some((x) => x.state === 'run' || x.state === 'fail')) return '운영 반영이 끝나지 않았어요'
    return ''
  }
  // 줄을 보일지 — 약속 1.9 시트 · 종료 · (정한 것이 있거나 반영이 끝남)
  function mkVisible(c) { return !!c && c.stage === '종료' && contractAtLeast('1.9') && (!!mkState(c).st || !mkDeployWhy(c)) }
  function mkWhy(c) {
    if (!canSend()) return S.preview ? '미리 보기에서는 보내지 않아요 — 배포판에서 로그인하면 정할 수 있어요.' : '이 화면에서는 보낼 수 없어요.'
    if (kindWhy('marketing')) return kindWhy('marketing')
    const d = mkDeployWhy(c)
    if (d) return d + '.'
    if (S.write === false) return '시트 「받은 사건」에 쓸 수 있는 사람(지금은 시트 소유자)만 보낼 수 있어요.'
    if (!can(PO_KINDS_ROLE)) return '홍보는 PO 만 정할 수 있어요(Accept 와 같아요) — 역할은 시트 주인이 「역할」 탭에 넣어요.'
    return ''
  }
  const mkWhyTag = (c) => (S.preview ? 'preview' : !canSend() ? 'none' : mkDeployWhy(c) ? 'deploy' : S.write === false ? 'write' : 'role')
  const mkOpen = (s) => !s.st || s.st === 'fail' // 정할 수 있는 때(못 함이면 다시)
  function mkPill(st, s) {
    const q = s && s.q
    return el('span', { class: 'pill mk ' + MK_CLS_PILL[st], 'data-mk': st, title: '마케팅 · 홍보 — ' + MK_LABEL[st] + (q ? ' · ' + q.id : ''), text: MK_LABEL[st] })
  }
  // 카드 · 목록: 상태 배지(정하기 전이고 내가 정할 수 없으면 「홍보 정하기 전」)
  function mkPills(c) {
    if (!mkVisible(c)) return []
    const s = mkState(c)
    if (s.st) return [mkPill(s.st, s)]
    return mkWhy(c) ? [mkPill('open', s)] : []
  }
  function mkSlot(c) { return el('span', { class: 'mk-slot', 'data-mk-key': c.key }, mkPills(c)) }
  // 보드 카드 아래 줄 — 정할 수 있는 사람에게만 두 단추(카드는 단추라 그 안에 단추를 넣지 않는다)
  function mkRow(c) { const row = el('div', { class: 'kc-mk', 'data-mk-row': c.key }); fillMkRow(row, c); return row }
  function fillMkRow(row, c) {
    clear(row)
    const s = mkVisible(c) ? mkState(c) : null
    row.hidden = !s || !mkOpen(s) || !!mkWhy(c)
    if (row.hidden) return
    add(row, [el('span', { class: 'kc-mk-lead', text: s.st === 'fail' ? '홍보 다시' : '홍보할까요?' }), mkButtons(c, true)])
  }
  function mkButtons(c, small) {
    const busy = S.sending[c.key]
    const b = (kind, cls, label) => el('button', { type: 'button', class: 'btn ' + cls + (small ? ' sm' : ''), 'data-mk-act': kind, disabled: !!busy,
      onclick: (e) => { e.stopPropagation(); mkAct(c, kind, e.currentTarget) } }, busy === kind ? '보내는 중…' : label)
    return el('div', { class: 'mk-acts' }, [b('marketing', 'primary', '마케팅 · 홍보 진행'), b('marketing-skip', '', '홍보 안 함')])
  }
  // 자세히 보기 「마케팅 · 홍보」
  function mkBox(c) { const box = el('div', { class: 'mk-box', 'data-mk-box': c.key }); fillMk(box, c); return box }
  const MK_DESC = {
    pending: '보냈어요 — 수집기가 1분 안에 받아 작업자에게 전해요.',
    req: '작업자가 곧 만들기 시작해요.',
    make: '작업자가 만드는 중이에요.',
    preview: '다 만들었어요 — 위 「승인 요청」에서 미리 보기를 보고 승인하면 홈페이지에 올려요.',
    done: '홈페이지에 올렸어요.',
    skip: '이 change 는 홍보하지 않기로 했어요.',
    fail: '작업자가 마치지 못했어요 — 까닭을 보고 다시 요청할 수 있어요.',
  }
  function fillMk(box, c) {
    clear(box)
    const s = mkState(c), q = s.q
    if (s.st) {
      box.appendChild(el('p', { class: 'mk-line', 'data-mk-state': s.st }, [mkPill(s.st, s), MK_DESC[s.st],
        q ? el('button', { type: 'button', class: 'pill key on', 'data-mk-qa': q.id, title: '「질문 · 단순 작업」 칸에서 보기', onclick: () => { closeDetail(); showQa(q.id) } }, q.id) : null]))
    } else {
      box.appendChild(el('p', { class: 'mk-line faint', 'data-mk-state': 'none', text: 'Accept 반영이 끝났어요 — 블로그 글 · 메인 페이지 카드 · 튜토리얼 · 쇼츠 같은 홍보를 할지 정해요. 「진행」이면 작업자가 만들어 다 되면 홈페이지에 올리고(또는 미리 보기로 먼저 물어요), 「안 함」이면 여기서 끝나요.' }))
    }
    if (q && s.st !== 'pending') {
      box.appendChild(el('div', { class: 'mk-req', 'data-mk-req': q.id }, [mdBox(q.text, 'md')]))
      if (s.st === 'preview' && s.ask) {
        box.appendChild(el('p', { class: 'mk-sub' }, ['미리 보기 승인 요청 ',
          el('button', { type: 'button', class: 'pill key on', 'data-mk-ask': s.ask.id, onclick: () => { const n = document.querySelector('#drawer .q-card[data-ask="' + CSS.escape(s.ask.id) + '"]'); if (n) { reveal(n); try { n.scrollIntoView({ block: 'center' }) } catch (e) { /* 없음 */ } n.classList.add('flash') } else setSpace('asks', { focus: true }) } }, s.ask.id),
          ' — ' + s.ask.title]))
      }
      if ((s.st === 'done' || s.st === 'fail' || s.st === 'skip') && q.answer) {
        const related = q.related.replace(/^change \S+(\s+·\s+)?/, '')
        const links = related ? lineLinks(related) : []
        box.appendChild(el('div', { class: 'mk-ans' + (s.st === 'fail' ? ' bad' : ''), 'data-mk-ans': s.st }, [
          el('b', { text: s.st === 'done' ? '작업자 답' + (isFinite(q.answeredAt) ? ' · ' + fmtFull(q.answeredAt) : '') : s.st === 'fail' ? '못 한 까닭' : '안 하는 까닭' }),
          mdBox(q.answer, 'md'),
          links.length ? el('p', { class: 'mk-links', 'data-mk-links': links.length }, links.map((l, i) => [i ? ' · ' : '',
            safeHref(l.url) ? el('a', { href: l.url, target: '_blank', rel: 'noopener', text: l.text || l.ctx || l.url }) : l.url])) : null,
        ]))
      }
    }
    if (mkOpen(s)) {
      const why = mkWhy(c)
      if (why) box.appendChild(el('p', { class: 'act-why', 'data-mk-why': mkWhyTag(c), text: why }))
      else box.appendChild(mkButtons(c, false))
    }
    const m = S.actMsg[c.key] && MK_KINDS.includes(S.actMsg[c.key].kind) ? S.actMsg[c.key] : null
    const bad = s.ev && evStatus(s.ev) === 'bad' ? s.ev : null
    // 보내지 못함 > 수집기가 받지 않음 > 보냈어요
    if (m && (m.bad || !bad)) box.appendChild(el('p', { class: 'act-msg' + (m.bad ? ' bad' : ''), role: 'status', text: m.text }))
    else if (bad) box.appendChild(el('p', { class: 'act-msg bad', 'data-mk-bad': '1', text: (KIND_KO[bad.kind] || bad.kind) + ' 를 받지 않았어요 — ' + bad.result }))
  }
  function refreshMk() {
    document.querySelectorAll('.mk-slot[data-mk-key]').forEach((n) => { const c = findChange(n.getAttribute('data-mk-key')); clear(n); if (c) add(n, mkPills(c)) })
    document.querySelectorAll('.kc-mk[data-mk-row]').forEach((n) => { const c = findChange(n.getAttribute('data-mk-row')); if (c) fillMkRow(n, c) })
    document.querySelectorAll('.mk-box[data-mk-box]').forEach((n) => { const c = findChange(n.getAttribute('data-mk-box')); if (c) fillMk(n, c) })
  }
  function mkAct(c, kind) {
    c = findChange(c.key) || c
    if (mkWhy(c) || S.sending[c.key]) return
    const name = c.title || c.name
    if (kind === 'marketing-skip') {
      confirmBox({ title: '홍보 안 함 — ' + c.key, ok: '홍보 안 함 보내기', input: '까닭(선택 — 작업자에게 전해져요)',
        body: [el('b', { text: name }), ' 은(는) 블로그 · 메인 카드 · 쇼츠 같은 홍보를 하지 않아요. 보드에 「홍보 안 함」으로 남아요.'] })
        .then((r) => { if (r) send(c, 'marketing-skip', r.text) })
      return
    }
    const checks = mkItemsFor(c).map((x) => { const i = el('input', { type: 'checkbox', value: x[0], 'data-mk-item': x[0] }); i.checked = x[2]; return { k: x[0], i, label: x[1], sub: x[3] } })
    const auto = el('input', { type: 'checkbox', 'data-mk-auto': '1' })
    auto.checked = true
    const sub = el('small', { 'data-mk-auto-sub': '1' })
    const syncSub = () => { sub.textContent = auto.checked ? '작업자가 다 만들고 확인한 뒤 홈페이지에 바로 올려요(홈페이지 반영 자동화).' : '다 만든 뒤 미리 보기 주소와 함께 「승인 요청」으로 물어요 — 승인하면 올려요.' }
    auto.addEventListener('change', syncSub)
    syncSub()
    const extra = el('div', { class: 'mk-form' }, [
      el('fieldset', { class: 'mk-items' }, [el('legend', { text: '무엇을 할까요(여러 개)' })].concat(checks.map((x) =>
        el('label', { class: 'mk-check' }, [x.i, el('span', null, [x.label, x.sub ? el('small', { text: x.sub }) : null])])))),
      el('label', { class: 'mk-auto' }, [auto, el('span', null, [el('b', { text: '다 되면 홈페이지에 바로 올리기' }), sub])]),
    ])
    confirmBox({ title: '마케팅 · 홍보 진행 — ' + c.key, ok: '홍보 요청 보내기', input: '강조할 점 · 대상 독자(선택)', extra,
      valid: () => checks.some((x) => x.i.checked), need: '하나 이상 골라야 보낼 수 있어요.',
      body: ['알릴 것: ', el('b', { text: name }), '. 작업자가 고른 것을 만들고, 진행은 이 카드에 보여 줘요.'] })
      .then((r) => {
        if (!r) return
        const items = checks.filter((x) => x.i.checked).map((x) => x.k)
        send(c, 'marketing', 'items=' + items.join(',') + ' auto=' + (auto.checked ? 'on' : 'off') + (r.text ? '\n' + r.text : ''))
      })
  }

  /* ── 뒤로 가기 = 열린 팝업 닫기(2026-12-09 사용자 「팝업을 닫는 행위를 보통 모바일에서는 백 버튼을 누를 거기 때문에」) ──
     팝업(자세히 보기 · 새 요청 서랍 · 확인 창)을 열 때 방문 기록에 같은 주소로 한 칸을 넣고, 뒤로 가기(popstate)면 가장 위의
     팝업을 닫는다. 단추 · Esc · 바깥 누르기로 닫으면 넣어 둔 칸을 history.back() 으로 걷는다(그 popstate 는 건너뜀). */
  const LAYERS = [] // [{ name, close(fromBack) }]
  let backWalk = 0
  function pushLayer(name, close) {
    LAYERS.push({ name, close })
    if (EMBED) return // (v1.33) 끼운 화면 여럿이 방문 기록 하나를 섞지 않게 — 뒤로 가기는 바깥 화면의 것
    try { history.pushState({ cbLayer: LAYERS.length }, '', location.href) } catch (e) { /* (file: 주소 등) */ }
  }
  function popLayer(name) {
    let i = LAYERS.length - 1
    while (i >= 0 && LAYERS[i].name !== name) i--
    if (i < 0) return
    LAYERS.splice(i, 1)
    if (EMBED) return
    backWalk++
    try { history.back() } catch (e) { backWalk-- }
  }
  window.addEventListener('popstate', () => {
    if (backWalk > 0) { backWalk--; setUrl(); return }
    const top = LAYERS.pop()
    if (top) top.close(true)
  })

  /* ── 서랍 ── */
  function findChange(key) { return S.changes.find((c) => c.key === key) || null }
  function openDetail(key, opener, tab) { // tab = 처음 열 탭(없으면 「결과」)
    const was = S.open
    S.open = key
    S.docTab[key] = tab || ''
    delete S.pop[key]
    S.opener = opener || null
    $('drawer').hidden = false
    document.body.style.overflow = 'hidden'
    renderDrawer(false)
    if (SRC && SRC.onOpen && !isReqKey(key) && !isTaskKey(key)) SRC.onOpen(key, findChange(key))
    if (!was) pushLayer('detail', () => closeDetail(true)) // (다른 change 로 건너가면 칸을 더 넣지 않는다)
    setUrl()
    setTimeout(() => { const x = document.querySelector('#drawer .close'); if (x) x.focus() }, 30)
  }
  function closeDetail(fromBack) {
    if (!S.open) return
    if (fromBack !== true) popLayer('detail')
    const key = S.open
    S.open = null
    $('drawer').hidden = true
    document.body.style.overflow = ''
    setUrl()
    if (SRC && SRC.onClose && !isReqKey(key) && !isTaskKey(key)) SRC.onClose(key)
    const back = S.opener && S.opener.isConnected ? S.opener : document.querySelector('.kc[data-key="' + CSS.escape(key) + '"], .kc[data-rq-id="' + CSS.escape(key) + '"], .kc[data-tk-id="' + CSS.escape(key) + '"]')
    if (back) back.focus()
  }
  // keep = 같은 change 를 다시 그릴 때 읽던 자리를 지킨다(「다시 보기」). 처음 열 때만 맨 위.
  function renderDrawer(keep) {
    if (isReqKey(S.open) && S.readOk && !findReq(S.open)) { // 보고 있던 요청이 단순 작업이 됐으면 그 카드로 잇는다
      const e = S.events.find((x) => 'row:' + x.row === S.open), m = e && QA_MADE.exec(str(e.result))
      if (m && findTask(m[2])) { S.open = m[2]; setUrl() }
    }
    const c = findChange(S.open)
    const top = keep ? $('drawerBody').scrollTop : 0, kept = keep ? openDetails($('drawerBody')) : null
    if (keep && c) $('drawerBody').querySelectorAll('.d-fold').forEach((n) => { if (n.open !== foldOpen(c, n.getAttribute('data-fold'))) setFold(n, n.open) }) // 찾기 · AI CTO 의 짚기가 편 칸도
    else delete foldNow[S.open] // 새로 열면 기억한 대로
    const t = clear($('drawerTitle')), b = clear($('drawerBody'))
    document.querySelector('#drawer .drawer').setAttribute('data-flow-key', S.open)
    drawerFresh(null)
    if (isReqKey(S.open)) { // (v1.40)
      const q = findReq(S.open)
      add(t, q ? [cut(rqTitle(q), 80), el('span', { class: 'sub', text: '새 요청 · ' + rqRepo(q) })] : ['새 요청'])
      b.appendChild(q ? rqDetail(q) : el('p', { class: 'state-msg', text: S.readOk ? '이 요청은 이제 「접수」 열에 없어요. change 나 질문으로 옮겨졌을 수 있어요.' : '시트를 읽는 중…' }))
      refreshFlow()
      holdScroll(b, top)
      S.drawerSig = ''
      return
    }
    if (isTaskKey(S.open)) {
      const k = findTask(S.open)
      add(t, k ? [cut(tkTitle(k), 80), el('span', { class: 'sub', text: TASK_CLS + ' · ' + k.key })] : [S.open])
      b.appendChild(k ? tkDetail(k) : el('p', { class: 'state-msg', text: S.readOk ? '이 단순 작업은 보드에서 빠졌어요. 「질문 · 단순 작업」 칸에서 볼 수 있어요.' : '시트를 읽는 중…' }))
      S.drawerTk = k ? tkState(k) : ''
      if (k && k.tk.status === '답함' && S.seen.r[k.key] !== k.tk.answeredText) { S.seen.r[k.key] = k.tk.answeredText; S.justRead[k.key] = k.tk.answeredText; seenSave(); spN('qa', S.qa.filter((q) => !qaEnded(q)).length, unreadQa().length > 0); renderBell() } // 자세히에서 봤으면 읽은 것
      refreshFlow()
      holdScroll(b, top)
      S.drawerSig = ''
      return
    }
    if (!c) {
      t.textContent = S.open
      b.appendChild(el('p', { class: 'state-msg', text: S.readOk ? '이 change 는 이제 보드에 없어요 — 끝난 지 30일이 지났거나 이름이 바뀌었어요.' : '시트를 읽는 중…' }))
      S.drawerSig = ''
      return
    }
    add(t, [c.title || c.name, el('span', { class: 'sub mono', text: c.key })])
    b.appendChild(detail(c))
    reopen(b, kept)
    refreshFlow()
    holdScroll(b, top)
    S.drawerSig = sigOf(c)
  }
  // 칸 안의 작은 접기(이전 버전 · 점수 이력 …)도 1분 읽기에 도로 접히지 않게 — 어느 칸의 몇째 접기인지로 잇는다
  function detailsOf(root) {
    const n = {}, out = {}
    root.querySelectorAll('details:not(.d-fold)').forEach((d) => { const p = d.closest('[data-part]'), k = (p ? p.getAttribute('data-part') : '') + '/' + d.className; n[k] = (n[k] || 0) + 1; out[k + n[k]] = d })
    return out
  }
  const openDetails = (root) => Object.fromEntries(Object.entries(detailsOf(root)).filter((x) => x[1].open))
  const reopen = (root, kept) => { if (kept) Object.entries(detailsOf(root)).forEach(([k, n]) => { if (kept[k] && !n.open) n.open = true }) }
  // 글을 쓰는 중이면 그 자리를 다시 그리지 않는다(커서가 사라진다 — 쓰던 글은 따로 남는다) — 서랍은 띠로만 알린다
  const typing = (root) => { const a = document.activeElement; return !!a && root.contains(a) && a.matches('textarea, select, input:not([type=radio]):not([type=checkbox])') } // 고른 안은 다시 그려도 남는다
  // 다시 그린 뒤 문서 · 그림이 늦게 차면서 높이가 바뀌어도 읽던 자리로 — 사람이 스스로 움직이면 그만둔다(3초까지)
  function holdScroll(b, top) {
    b.scrollTop = top
    if (!top || typeof ResizeObserver === 'undefined') return
    let moved = false
    const stop = () => { moved = true }
    ;['wheel', 'touchstart', 'keydown', 'pointerdown'].forEach((e) => b.addEventListener(e, stop, { once: true, passive: true }))
    const ro = new ResizeObserver(() => { if (!moved && b.scrollTop < top) b.scrollTop = top })
    Array.prototype.forEach.call(b.children, (n) => ro.observe(n))
    setTimeout(() => ro.disconnect(), 3000)
  }
  // 이 화면에서 사건을 보낸 change — 30분 동안은 바뀌면 서랍을 저절로 새로 그림(걸음 · 결과를 지켜보는 중)
  function actedOn(key) { if (key) (S.acted = S.acted || {})[key] = Date.now() }
  function recentlyActed(key) { const t = (S.acted || {})[key]; return !!t && Date.now() - t < 30 * 60000 }
  // 1분 다시 읽기에서 띄워 둔 change 가 바뀌면 다시 그리지 않고 띠로만 알린다(뒤의 보드 · 목록 · 단추 칸은 그대로 새로 고침)
  function drawerFresh(msg) {
    const bar = $('drawerFresh')
    if (!bar) return
    bar.hidden = !msg
    if (msg) $('drawerFreshText').textContent = msg
  }
  function sigOf(c) { return JSON.stringify(c) }

  // 「N분 전」 글을 그 자리에서 고친다(데이터가 같아 다시 그리지 않을 때도 시간은 흐른다)
  function tick() {
    refreshFlow() // 끝을 정한 때가 지난 테두리를 거둔다
    document.querySelectorAll('[data-t]').forEach((n) => { const t = +n.getAttribute('data-t'); if (isFinite(t)) n.textContent = (n.getAttribute('data-pre') || '') + rel(t) })
    EFFORT.tick() // (v1.44) 남은 시간 · 링 — 카드가 많아도 시계는 이것 하나
    const late = S.asks.filter((a) => askOpen(a) && a.q && a.q.due <= Date.now()).map((a) => a.id).join(' ') // (v1.31) 마감이 지난 물음의 글
    if (late !== (S.lateAsks || '')) { S.lateAsks = late; renderQueues() }
  }

  /* ── (v1.13) 통계 보기 — 유형별 · 재작업 · 사람 · 영상 · 검수자 평가(옛 작업 보드 대시보드의 패널을 change 모델로) ──
     숫자는 수집기가 셈해 시트 「통계」(change 마다 한 줄 — 보드에서 빠진 것도 365일) · 「검수자 평가」(역할별)에 쓴 것이다. 이 화면은 거르기
     (기간 · 요청자 · 유형 · 저장소)와 묶어 세기만 한다. 검수자 평가는 거르기와 상관없이 수집기 숫자 그대로. 약속 판 1.13 미만 시트(옛 수집기)에서는 숨긴다. */
  const TYPES = ['결함 수정', '기능 추가', '개선', '운영', '문서 · 영상', '조사'] // 옛 작업 보드와 같은 낱말 · 같은 순서(수집기 people.TYPES)
  const NO_TYPE = '유형 없음'
  const UNKNOWN = '알 수 없음'
  const ROLE_ROWS = ['PO', '비즈니스', '아키텍트']
  const STATS_COLS = ['key', '저장소', '제목', '단계', '유형', '유형 출처', '요청자', '받은 곳', '만든 때', '처음 결과', '끝난 때', '재작업', '사람', '영상', '고치는 change',
    '같은 이슈'] // (v1.15 뒤에 덧붙임)
  const RVW_COLS = ['검수자', '역할', '승인', '놓침', '잡아냄', '지켜보는 중', '유지율', '잡아낸 비율', '점수(하한)', '마지막 검수']
  const RVW_HELP = [['검수자', ''], ['역할', 'PO = proposal 승인 · Accept, 비즈니스 = spec 승인, 아키텍트 = design 승인 — 한 사람이 여러 역할이면 줄을 나눔'],
    ['승인', '그 역할로 승인한 change 회차 수'], ['놓침', '승인한 뒤 14일 안에 같은 change 에 재작업이 생긴 수'],
    ['잡아냄', '그 사람이 낸 이슈로 실제 재작업이 생긴 수 · spec · design 을 거절한 뒤 고쳐진 수'], ['지켜보는 중', '승인한 지 14일이 안 됐고 아직 재작업이 없는 승인'],
    ['유지율', '(승인 − 놓침) ÷ 승인'], ['잡아낸 비율', '잡아냄 ÷ (잡아냄 + 놓침)'], ['점수(하한)', '유지율의 윌슨 하한(95%) — 승인이 적으면 낮게'], ['마지막 검수', '마지막으로 승인 · 거절하거나 이슈를 낸 때']]
  const DAY = 86400000
  const statsOn = () => !!S.stats && contractAtLeast('1.13')
  function normType(v) { v = str(v).replace(/\s*[·•‧・]\s*/g, ' · '); return TYPES.includes(v) ? v : '' }
  const lines = (v) => String(v == null ? '' : v).split(/\n+/).map((x) => x.trim()).filter(Boolean)
  // 「재작업」 칸: 회차마다 `<시각> · <검수 중|Accept 뒤|후속 change> · <누가(「 / 」로)|기록 없음>[ · <후속 key>]`
  //   (v1.15) 후속 change 는 그 뒤 `[ · 같은 문제 다시|같은 요청 다시][ · 거쳐 <key>][ · → 뿌리 <key>][ · 까닭: <까닭>]` — 「→ 뿌리」 줄은 보이기만(세지 않음)
  const SAME_KO = { 'same-problem': '같은 문제 다시', 'same-request': '같은 요청 다시', related: '관련' }
  const SAME_ORDER = ['같은 문제 다시', '같은 요청 다시', '후속 change']
  const KEY_LIKE = /^[A-Za-z0-9._-]+\/[a-z0-9][a-z0-9-]*$/
  function parseRounds(v) {
    if (Array.isArray(v)) return v.map((r) => ({ at: parseTime(r.at), kind: str(r.kind), by: (r.by || []).map(str).filter(Boolean), ref: str(r.ref),
      same: SAME_KO[r.same] || '', via: str(r.via), root: str(r.root), why: str(r.why) }))
    return lines(v).map((l) => {
      const p = l.split(' · ')
      const r = { at: parseTime(p[0]), kind: str(p[1]), by: p[2] && str(p[2]) !== '기록 없음' ? p[2].split(' / ').map(str).filter(Boolean) : [], ref: '', same: '', via: '', root: '', why: '' }
      const rest = p.slice(3)
      if (rest.length && KEY_LIKE.test(str(rest[0]))) r.ref = str(rest.shift())
      for (let i = 0; i < rest.length; i++) {
        const t = str(rest[i])
        if (t.startsWith('까닭: ')) { r.why = str(rest.slice(i).join(' · ').slice(4)); break }
        if (t === '같은 문제 다시' || t === '같은 요청 다시') r.same = t
        else if (t.startsWith('거쳐 ')) r.via = str(t.slice(3))
        else if (t.startsWith('→ 뿌리 ')) r.root = str(t.slice(5))
        else r.ref = r.ref ? r.ref + ' · ' + t : t // (모르는 낱말은 예전처럼 ref 에 붙임)
      }
      return r
    })
  }
  // (v1.15) 「같은 이슈」 칸: 뒤에 온 change `<뿌리 key> · <같은 문제 다시|같은 요청 다시|후속 change>[ · 거쳐 <key>][ · 까닭: …]` ·
  //   뿌리 `뿌리 · 뒤에 온 change N · 묶음 재작업 M[ · 난제: <까닭> / …]` · 관련 `관련 · <key>[ · 까닭: …]` · 그 밖 빈칸
  function parseSame(v, o) {
    if (o && typeof v !== 'string' && (o.root || o.issue || o.related)) { // 스냅숏(수집기 people 이 만든 그대로)
      if (o.root && o.root !== o.key) return { role: 'member', root: str(o.root), kind: SAME_KO[o.followsKind] || '후속 change', via: (o.chain || []).length > 1 ? str(o.chain[0]) : '', why: str(o.followsWhy) }
      if (o.issue) return { role: 'root', members: (o.issue.members || []).length, rework: +o.issue.rework || 0, hard: (o.issue.hard || []).map(str) }
      return { role: 'related', key: str(o.related.key), why: str(o.related.why) }
    }
    const t = str(v)
    if (!t) return null
    const p = t.split(' · ')
    const whyAt = p.findIndex((x) => str(x).startsWith('까닭: '))
    const why = whyAt >= 0 ? str(p.slice(whyAt).join(' · ').slice(4)) : ''
    const head = whyAt >= 0 ? p.slice(0, whyAt) : p
    if (head[0] === '뿌리') {
      const o2 = { role: 'root', members: 0, rework: 0, hard: [] }
      head.slice(1).forEach((x) => {
        let m
        if ((m = /^뒤에 온 change (\d+)$/.exec(x))) o2.members = +m[1]
        else if ((m = /^묶음 재작업 (\d+)$/.exec(x))) o2.rework = +m[1]
        else if (x.startsWith('난제: ')) o2.hard = x.slice(4).split(' / ').map(str).filter(Boolean)
      })
      return o2
    }
    if (head[0] === '관련') return { role: 'related', key: str(head[1]), why }
    if (KEY_LIKE.test(str(head[0]))) return { role: 'member', root: str(head[0]), kind: str(head[1]) || '후속 change', via: str((head.find((x) => x.startsWith('거쳐 ')) || '').slice(3)), why }
    return null
  }
  // 「사람」 칸: 일마다 `<역할> · <이름> · <일> · <시각>` — 역할 = 등록 · PO · 비즈니스 · 아키텍트 · 피드백
  function parseActs(v) {
    if (Array.isArray(v)) return v.map((a) => ({ role: str(a.role), name: str(a.name) || UNKNOWN, act: str(a.act), at: parseTime(a.at) }))
    return lines(v).map((l) => { const p = l.split(' · '); return p.length >= 3 ? { role: str(p[0]), name: str(p[1]) || UNKNOWN, act: str(p[2]), at: parseTime(p.slice(3).join(' · ')) } : null }).filter(Boolean)
  }
  // 「영상」 칸: `<N>편 · 이전 <M> · 요청 <…> · 마케팅 <…> · 제작 파일 <지움|남김|모름>`
  function parseVideoStat(v) {
    if (v && typeof v === 'object') return { now: +v.now || 0, old: +v.old || 0, req: str(v.req), marketing: str(v.marketing), files: str(v.files) || '모름' }
    const o = { now: 0, old: 0, req: '', marketing: '', files: '모름' }
    for (const t of str(v).split(' · ')) {
      let m
      if ((m = /^(\d+)편$/.exec(t))) o.now = +m[1]
      else if ((m = /^이전 (\d+)$/.exec(t))) o.old = +m[1]
      else if (t.startsWith('요청 ')) o.req = t.slice(3) === '없음' ? '' : t.slice(3)
      else if (t.startsWith('마케팅 ')) o.marketing = t.slice(4) === '안 정함' ? '' : t.slice(4)
      else if (t.startsWith('제작 파일 ')) o.files = t.slice(6) || '모름'
    }
    return o
  }
  function normStat(o) {
    const key = str(o && o.key)
    if (!key) return null
    return Object.assign({ key, repo: str(o.repo), repoShort: str(o.repoShort) || key.split('/')[0], title: str(o.title) || key, stage: stageOf(o.stage).name,
      type: normType(o.type), typeFrom: str(o.typeFrom), requester: str(o.requester) || UNKNOWN, via: str(o.via),
      createdAt: parseTime(o.createdAt), firstResultAt: parseTime(o.firstResultAt), endedAt: parseTime(o.endedAt),
      acts: parseActs(o.acts), video: parseVideoStat(o.video), follows: str(o.follows), same: parseSame(o.same, o) }, splitRounds(parseRounds(o.rounds)))
  }
  // 세는 회차(rounds)와 사슬의 「→ 뿌리」 줄(echo — 보이기만)
  function splitRounds(all) { return { rounds: all.filter((r) => !r.root), echo: all.filter((r) => r.root) } }
  function statsFromSheet(rows) {
    return tabRows(rows, STATS_COLS).map((g) => normStat({ key: g['key'], repo: g['저장소'], title: g['제목'], stage: g['단계'], type: g['유형'], typeFrom: g['유형 출처'],
      requester: g['요청자'], via: g['받은 곳'], createdAt: g['만든 때'], firstResultAt: g['처음 결과'], endedAt: g['끝난 때'], rounds: g['재작업'], acts: g['사람'],
      video: g['영상'], follows: g['고치는 change'], same: g['같은 이슈'] })).filter(Boolean)
  }
  function rvNum(v) {
    if (typeof v === 'number') return v
    const s = str(v)
    if (!s) return null
    const m = /^(-?[\d.]+)\s*%$/.exec(s)
    if (m) return +m[1] / 100
    const n = Number(s)
    return isFinite(n) ? n : null
  }
  function normReviewer(o) {
    const name = str(o && o.name)
    if (!name) return null
    const unknown = o.unknown === true || name === UNKNOWN
    const rate = (x) => { const n = rvNum(x); return unknown || n == null ? null : Math.max(0, Math.min(1, n)) }
    const cnt = (x) => { const n = parseInt(x, 10); return isFinite(n) && n > 0 ? n : 0 }
    return { name, role: str(o.role) || 'PO', unknown, approvals: cnt(o.approvals), escaped: cnt(o.escaped), caught: cnt(o.caught), watching: cnt(o.watching),
      held: rate(o.held), catchRate: rate(o.catchRate), score: rate(o.score), last: parseTime(o.last) }
  }
  // 「검수자 평가」 탭: 2행부터 첫 빈 「검수자」까지(그 아래 「읽는 법」은 읽지 않음)
  function reviewersFromSheet(rows) {
    const out = []
    for (const g of tabRows(rows, RVW_COLS)) {
      if (!str(g['검수자'])) break
      const r = normReviewer({ name: g['검수자'], role: g['역할'], approvals: g['승인'], escaped: g['놓침'], caught: g['잡아냄'], watching: g['지켜보는 중'],
        held: g['유지율'], catchRate: g['잡아낸 비율'], score: g['점수(하한)'], last: g['마지막 검수'] })
      if (r) out.push(r)
    }
    return out
  }
  const statOf = (key) => (S.stats || []).find((e) => e.key === key) || null
  const roundsOf = (c) => { const e = statOf(c.key); return e ? e.rounds.concat(e.echo || []).sort((a, b) => (a.at || 0) - (b.at || 0)) : [] }
  // (v1.15) 같은 이슈 묶음 — 「같은 이슈」 칸으로 뿌리 ↔ 뒤에 온 change 를 잇는다(같은 이슈인지는 수집기 · 모델이 정한 것 그대로).
  //   뒤에 온 change(isMember)는 재작업률 분모에서 빼고 뿌리 하나로 센다. issueRes = 묶음 안에서 결과가 처음 나온 때.
  const issuesOn = () => statsOn() && contractAtLeast('1.15')
  function linkIssues(list) {
    const by = {}, on = contractAtLeast('1.15') // (약속 1.15 미만 시트는 잇지 않음 — 재작업률은 예전대로 change 마다)
    ;(list || []).forEach((e) => { by[e.key] = e; e.members = []; e.isMember = false })
    ;(list || []).forEach((e) => {
      const s = e.same
      if (on && s && s.role === 'member' && s.root !== e.key && by[s.root]) { e.isMember = true; by[s.root].members.push(e) }
    })
    ;(list || []).forEach((e) => {
      e.members.sort((a, b) => (a.createdAt || 0) - (b.createdAt || 0))
      const rs = [e.firstResultAt].concat(e.members.map((m) => m.firstResultAt)).filter((t) => isFinite(t))
      e.issueRes = rs.length ? Math.min.apply(null, rs) : NaN
    })
  }
  const issueRw = (e) => e.rounds.length + (e.members || []).reduce((a, m) => a + m.rounds.length, 0) // 묶음 재작업(뿌리에 모은 수)
  function roundText(r) {
    return fmtFull(r.at) + ' · ' + r.kind + (r.same ? ' · ' + r.same : '') + ' · ' + (r.by.join(' / ') || '기록 없음') + (r.ref ? ' · ' + r.ref : '') +
      (r.via ? ' · 거쳐 ' + r.via : '') + (r.root ? ' · → 뿌리 ' + r.root : '') + (r.why ? ' — ' + r.why : '')
  }
  function typePill(c) {
    if (!statsOn() || !c.type) return null
    return el('span', { class: 'pill type', 'data-type': c.type, title: '유형' + (statOf(c.key) && statOf(c.key).typeFrom ? ' — ' + statOf(c.key).typeFrom + '에서' : ''), text: c.type })
  }
  function reworkPill(c) {
    if (!statsOn() || !(c.rework > 0)) return null
    return el('span', { class: 'pill rw', 'data-rework': c.rework, title: '재작업 ' + c.rework + '번 — 결과가 나온 뒤 다시 일이 더해짐', text: '↺ ' + c.rework })
  }
  // 거르기(통계 보기): 기간(만든 때) · 요청자 · 유형 · 저장소 · 찾기
  function periodOk(t) {
    if (S.period === 'all') return true
    if (!isFinite(t)) return false
    if (S.period === 'month') { const a = kst(t), b = kst(Date.now()); return a.getUTCFullYear() === b.getUTCFullYear() && a.getUTCMonth() === b.getUTCMonth() }
    return t >= Date.now() - 28 * DAY
  }
  const typeOk = (t) => !S.type || (S.type === NO_TYPE ? !t : t === S.type)
  function statsVisible() {
    const words = S.q.toLowerCase().split(/\s+/).filter(Boolean)
    return (S.stats || []).filter((e) => (!S.repo || e.repoShort === S.repo) && (!S.requester || e.requester === S.requester) && typeOk(e.type) && periodOk(e.createdAt) &&
      (!words.length || words.every((w) => [e.key, e.title, e.requester, e.type, e.stage].join('\n').toLowerCase().includes(w))))
  }
  function fillStatsFilters() {
    const on = statsOn()
    $('requesterSelWrap').hidden = !on
    $('typeSelWrap').hidden = !on
    $('statsViewBtn').hidden = !on
    $('periodSeg').hidden = !on || S.view !== 'stats'
    if (!on) { S.requester = ''; S.type = ''; return }
    const reqs = {}, types = {}
    for (const e of S.stats) { reqs[e.requester] = (reqs[e.requester] || 0) + 1; const t = e.type || NO_TYPE; types[t] = (types[t] || 0) + 1 }
    const rs = clear($('requesterSel'))
    rs.appendChild(el('option', { value: '' }, '모두'))
    Object.keys(reqs).sort((a, b) => reqs[b] - reqs[a] || a.localeCompare(b, 'ko')).forEach((n) => rs.appendChild(el('option', { value: n }, n + ' (' + reqs[n] + ')')))
    if (S.requester && !reqs[S.requester]) rs.appendChild(el('option', { value: S.requester }, S.requester))
    rs.value = S.requester
    const ts = clear($('typeSel'))
    ts.appendChild(el('option', { value: '' }, '모두'))
    TYPES.concat([NO_TYPE]).forEach((t) => { if (types[t] || S.type === t) ts.appendChild(el('option', { value: t }, t + ' (' + (types[t] || 0) + ')')) })
    ts.value = S.type
  }
  function setType(t) { S.type = TYPES.includes(t) || t === NO_TYPE ? t : ''; $('typeSel').value = S.type; render() }
  function setRequester(n) { S.requester = n || ''; $('requesterSel').value = S.requester; render() }
  const pct = (k, n) => (n ? Math.round(k / n * 100) : 0)

  // 가로 막대(옛 보드 hbars): rows = [{ name, label?, n, rw?, x?(값 옆 덧말), title? }]
  function hbars(box, rows, opts) {
    clear(box)
    if (!rows.length) { box.appendChild(el('div', { class: 'empty', text: opts.empty })); return }
    const max = rows.reduce((a, r) => Math.max(a, r.n), 1), lim = opts.limit || 8
    rows.slice(0, lim).forEach((r) => {
      const track = el('span', { class: 'hbar-track', 'aria-hidden': 'true' })
      if (opts.split) {
        const plain = r.n - r.rw
        if (plain) track.appendChild(el('i', { class: 'c-blue', style: 'width:' + (plain / max * 100) + '%' }))
        if (r.rw) track.appendChild(el('i', { class: 'c-orange', style: 'width:' + (r.rw / max * 100) + '%' }))
      } else track.appendChild(el('i', { class: 'c-blue', style: 'width:' + (r.n / max * 100) + '%' }))
      const on = !!(opts.isOn && opts.isOn(r.name))
      const x = r.x != null ? r.x : opts.split && r.rw ? '재작업 ' + r.rw : ''
      box.appendChild(el(opts.onClick ? 'button' : 'div', { type: opts.onClick ? 'button' : null, class: 'hbar' + (on ? ' is-on' : ''), 'aria-pressed': opts.isOn ? String(on) : null,
        'data-name': r.name, title: r.title || null, onclick: opts.onClick ? () => opts.onClick(r.name) : null }, [
        el('span', { class: 'hbar-name', text: r.label || r.name }), track,
        el('span', { class: 'hbar-val' }, [el('b', { class: 'num', text: String(r.n) }), opts.unit || '건', x ? el('span', { class: 'x', text: ' · ' + x }) : null])]))
    })
    if (rows.length > lim) box.appendChild(el('div', { class: 'more', text: '그 밖 ' + (rows.length - lim) + (opts.more || '명') }))
  }
  // 재작업률 막대(0~100%)
  function rateBars(box, rows, opts) {
    clear(box)
    if (!rows.length) { box.appendChild(el('div', { class: 'empty', text: opts.empty })); return }
    rows.forEach((r) => {
      const p = pct(r.rwres, r.res), on = !!opts.isOn(r.name)
      box.appendChild(el('button', { type: 'button', class: 'hbar' + (on ? ' is-on' : ''), 'aria-pressed': String(on), 'data-name': r.name,
        title: r.name + ' 재작업률 ' + p + '% — 결과가 나온 ' + r.res + '건 중 ' + r.rwres + '건', onclick: () => opts.onClick(r.name) }, [
        el('span', { class: 'hbar-name', text: r.name }),
        el('span', { class: 'hbar-track', 'aria-hidden': 'true' }, r.rwres ? el('i', { class: 'c-orange', style: 'width:' + (r.rwres / r.res * 100) + '%' }) : null),
        el('span', { class: 'hbar-val' }, [el('b', { class: 'num', text: p + '%' }), el('span', { class: 'x', text: ' · ' + r.res + '건 중 ' + r.rwres })])]))
    })
  }
  function groupType(list) {
    const g = {}
    list.forEach((e) => {
      const t = e.type || NO_TYPE
      const x = g[t] = g[t] || { name: t, n: 0, rw: 0, res: 0, rwres: 0 }
      const rw = e.rounds.length > 0
      x.n++; if (rw) x.rw++
      if (!e.isMember && isFinite(e.issueRes)) { x.res++; if (rw) x.rwres++ } // (v1.15) 같은 이슈는 뿌리 하나로
    })
    const order = TYPES.concat([NO_TYPE])
    return Object.values(g).sort((a, b) => b.n - a.n || order.indexOf(a.name) - order.indexOf(b.name))
  }
  function weekStart(ms) { const k = kst(ms); return Date.UTC(k.getUTCFullYear(), k.getUTCMonth(), k.getUTCDate() - (k.getUTCDay() + 6) % 7) - KST }
  const fmtMD = (ms) => { const k = kst(ms); return (k.getUTCMonth() + 1) + '/' + k.getUTCDate() }
  function svgEl(tag, attrs) {
    const n = document.createElementNS('http://www.w3.org/2000/svg', tag)
    Object.keys(attrs || {}).forEach((k) => n.setAttribute(k, attrs[k]))
    return n
  }
  // 주별 재작업률 — 결과가 처음 나온 주(월~일, 한국 시각) 기준 · 재작업 1번 이상 ÷ 결과가 나온 건
  function drawWeekChart(box, list) {
    clear(box)
    const map = {}
    list.forEach((e) => {
      if (e.isMember || !isFinite(e.issueRes)) return // (v1.15) 같은 이슈는 뿌리 하나로 · 묶음에서 결과가 처음 나온 주
      const w = weekStart(e.issueRes)
      const g = map[w] = map[w] || { w, n: 0, k: 0 }
      g.n++; if (e.rounds.length) g.k++
    })
    const keys = Object.keys(map).map(Number)
    if (!keys.length) { box.appendChild(el('div', { class: 'empty', text: '결과가 나온 change 가 아직 없습니다.' })); return }
    const cur = weekStart(Date.now()), span = window.innerWidth < 560 ? 5 : 8
    const from = Math.max(Math.min.apply(null, keys), cur - (span - 1) * 7 * DAY)
    const weeks = []
    for (let w = from; w <= cur + 1; w += 7 * DAY) weeks.push(map[w] || { w, n: 0, k: 0 })
    const W = Math.max(260, box.clientWidth || 480), Ht = 210, L = 38, R = 6, T = 22, B = 42
    const ph = Ht - T - B, pw = W - L - R, band = pw / weeks.length, bw = Math.min(24, band * 0.5)
    const s = svgEl('svg', { viewBox: '0 0 ' + W + ' ' + Ht, width: W, height: Ht, role: 'img',
      'aria-label': '주별 재작업률: ' + weeks.map((w) => fmtMD(w.w) + ' 주 ' + (w.n ? pct(w.k, w.n) + '%' : '결과 없음')).join(', ') })
    ;[0, 50, 100].forEach((v) => {
      const y = T + ph - v / 100 * ph
      s.appendChild(svgEl('line', { class: v ? 'grid' : 'base', x1: L, x2: W - R, y1: y, y2: y }))
      const t = svgEl('text', { class: 'tick num', x: L - 8, y: y + 4, 'text-anchor': 'end' }); t.textContent = v + '%'; s.appendChild(t)
    })
    weeks.forEach((w, i) => {
      const cx = L + band * i + band / 2, g = svgEl('g', { 'data-week': fmtMD(w.w) })
      const h = w.n ? Math.max(w.k / w.n * ph, w.k ? 2 : 0) : 0, x = cx - bw / 2, y0 = T + ph, y = y0 - h
      const tt = svgEl('title', {}); tt.textContent = fmtMD(w.w) + ' 주(월~일) — ' + (w.n ? '결과가 나온 ' + w.n + '건 중 재작업 있음 ' + w.k + '건 · ' + pct(w.k, w.n) + '%' : '결과 없음'); g.appendChild(tt)
      if (h > 0) { const r = Math.min(4, h, bw / 2); g.appendChild(svgEl('path', { class: 'col', d: 'M' + x + ',' + y0 + 'V' + (y + r) + 'Q' + x + ',' + y + ' ' + (x + r) + ',' + y + 'H' + (x + bw - r) + 'Q' + (x + bw) + ',' + y + ' ' + (x + bw) + ',' + (y + r) + 'V' + y0 + 'Z' })) }
      const cap = svgEl('text', { class: 'cap num', x: cx, y: y - 6, 'text-anchor': 'middle' }); cap.textContent = w.n ? pct(w.k, w.n) + '%' : '—'; g.appendChild(cap)
      const xl = svgEl('text', { class: 'xl num', x: cx, y: y0 + 17, 'text-anchor': 'middle' }); xl.textContent = fmtMD(w.w); g.appendChild(xl)
      const xn = svgEl('text', { class: 'xn num', x: cx, y: y0 + 32, 'text-anchor': 'middle' }); xn.textContent = w.n ? w.n + '건 중 ' + w.k : '결과 없음'; g.appendChild(xn)
      s.appendChild(g)
    })
    box.appendChild(s)
  }
  function renderStats() {
    const list = statsVisible()
    // (v1.15) 재작업률은 이슈 단위 — 같은 이슈로 뒤에 온 change 는 분모에서 빼고 뿌리 하나로(묶음에서 결과가 처음 나온 때)
    const res = list.filter((e) => !e.isMember && isFinite(e.issueRes)), rw = res.filter((e) => e.rounds.length)
    const nRounds = list.reduce((a, e) => a + e.rounds.length, 0)
    const nSame = list.filter((e) => e.isMember).length, unit = issuesOn() ? '이슈' : '건'
    const sum = clear($('stSum'))
    add(sum, [el('span', null, ['change ', el('b', { class: 'num', text: String(list.length) }), '건(보드에서 빠진 것 포함)']),
      el('span', null, ['결과가 나온 ' + unit + ' ', el('b', { class: 'num', text: String(res.length) })]),
      el('span', { 'data-st': 'rate', title: issuesOn() ? '재작업 1번 이상인 이슈 ÷ 결과가 나온 이슈 — 같은 이슈로 뒤에 온 change 는 뿌리 하나로 셈' : null },
        ['재작업률 ', el('b', { class: 'num', text: res.length ? pct(rw.length, res.length) + '%' : '—' }), ' (' + res.length + unit.replace('이슈', '개') + ' 중 ' + rw.length + ')']),
      el('span', null, ['재작업 ', el('b', { class: 'num', text: String(nRounds) }), '번']),
      issuesOn() ? el('span', { 'data-st': 'same' }, ['같은 이슈 재요청 ', el('b', { class: 'num', text: String(nSame) }), '건']) : null,
      el('span', null, ['영상 있는 change ', el('b', { class: 'num', text: String(list.filter((e) => e.video.now > 0).length) })]),
      archTile()]) // (v1.16) 아키텍처 경고 — 거르기와 상관없이 「조사」 칸의 열린 위반
    $('typeRwNote').textContent = issuesOn() ? '재작업 1번 이상인 이슈 ÷ 결과가 나온 이슈(같은 이슈는 뿌리 하나로)' : '재작업 1번 이상 ÷ 결과가 나온 change'
    $('weekNote').textContent = issuesOn() ? '결과가 처음 나온 주 기준 · 재작업 1번 이상인 이슈 ÷ 결과가 나온 이슈(같은 이슈는 뿌리 하나로)' : '결과가 처음 나온 주 기준 · 재작업 1번 이상 ÷ 결과가 나온 change'
    // 유형별
    const types = groupType(list)
    const anyType = (S.stats || []).some((e) => e.type)
    const isOn = (n) => S.type === n, onType = (n) => setType(S.type === n ? '' : n)
    hbars($('byType'), types, { split: true, empty: anyType ? '이 거르기에는 change 가 없습니다.' : '아직 유형이 붙은 change 가 없습니다 — 수집기가 약속 1.13 이 되면 proposal 의 「- 유형:」 줄 · types.json · 시트 「유형」 칸에서 붙습니다.', isOn, onClick: onType, limit: 8, more: '가지' })
    rateBars($('typeRework'), types.filter((r) => r.res).sort((a, b) => b.rwres / b.res - a.rwres / a.res || b.res - a.res), { empty: '이 거르기에는 결과가 나온 change 가 없습니다.', isOn, onClick: onType })
    const none = list.filter((e) => !e.type).length
    $('typeSub').textContent = 'change 유형마다 건수와 재작업률 — 막대를 누르면 그 유형만 봅니다' + (none ? ' · 유형이 없는 change ' + none + '건은 「유형 없음」' : '')
    // 재작업이 많은 건 · 주별 재작업률
    const box = clear($('reworkTop'))
    // (v1.15) 같은 이슈로 뒤에 온 change 는 따로 줄을 세우지 않고 뿌리에 모은 수로(묶음 재작업)
    const lastAt = (e) => Math.max.apply(null, [0].concat(e.rounds.map((r) => r.at || 0), (e.members || []).map((m) => Math.max.apply(null, [0].concat(m.rounds.map((r) => r.at || 0))))))
    const top = list.filter((e) => !e.isMember && issueRw(e)).sort((a, b) => issueRw(b) - issueRw(a) || lastAt(b) - lastAt(a)).slice(0, 6)
    if (!top.length) box.appendChild(el('div', { class: 'empty', text: '재작업한 change 가 없습니다.' }))
    top.forEach((e) => {
      const kinds = {}
      const all = (e.members || []).reduce((a, m) => a.concat(m.rounds), e.rounds.slice())
      all.forEach((r) => { kinds[r.kind] = (kinds[r.kind] || 0) + 1 })
      const onBoard = !!findChange(e.key)
      box.appendChild(el(onBoard ? 'button' : 'div', { type: onBoard ? 'button' : null, class: 'rw-item', 'data-key': e.key,
        onclick: onBoard ? (ev) => openDetail(e.key, ev.currentTarget) : null, title: all.map(roundText).join('\n') }, [
        el('span', { class: 'rw-count num' }, [String(all.length), el('small', null, '회')]),
        el('span', { style: 'min-width:0' }, [
          el('span', { class: 'rw-title', text: e.title, style: 'display:block' }),
          el('span', { class: 'rw-meta', style: 'display:block', text: e.key + ' · ' + e.requester + ' · ' + Object.keys(kinds).map((k) => k + ' ' + kinds[k]).join(' · ') +
            ((e.members || []).length ? ' · 같은 이슈 ' + e.members.length : '') + ' · 지금 ' + e.stage }),
        ]),
      ]))
    })
    renderSameIssues(list)
    drawWeekChart($('weekChart'), list)
    // 사람 — 요청자별(재작업 나눔) · 역할별 검수 · 피드백 · 이슈
    const rq = {}
    list.forEach((e) => { const x = rq[e.requester] = rq[e.requester] || { name: e.requester, n: 0, rw: 0 }; x.n++; if (e.rounds.length) x.rw++ })
    hbars($('byRequester'), Object.values(rq).sort((a, b) => b.n - a.n || a.name.localeCompare(b.name, 'ko')), { split: true, empty: '요청이 없습니다.',
      isOn: (n) => S.requester === n, onClick: (n) => setRequester(S.requester === n ? '' : n) })
    const roles = {}, fb = {}
    list.forEach((e) => e.acts.forEach((a) => {
      if (ROLE_ROWS.includes(a.role)) {
        const k = a.name + '\u0000' + a.role
        const x = roles[k] = roles[k] || { name: k, label: a.name + ' · ' + a.role, n: 0, keys: {}, acts: {} }
        x.keys[e.key] = 1; x.acts[a.act] = (x.acts[a.act] || 0) + 1
      } else if (a.role === '피드백') {
        const x = fb[a.name] = fb[a.name] || { name: a.name, n: 0, issues: 0 }
        x.n++; if (a.act === '이슈') x.issues++
      }
    }))
    const roleRows = Object.values(roles).map((x) => {
      x.n = Object.keys(x.keys).length
      const acts = Object.keys(x.acts).sort((a, b) => x.acts[b] - x.acts[a])
      x.x = acts.slice(0, 2).map((a) => a + ' ' + x.acts[a]).join(' · ')
      x.title = x.label + ' — change ' + x.n + '건: ' + acts.map((a) => a + ' ' + x.acts[a]).join(' · ')
      return x
    }).sort((a, b) => b.n - a.n || ROLE_ROWS.indexOf(a.label.split(' · ').pop()) - ROLE_ROWS.indexOf(b.label.split(' · ').pop()))
    hbars($('byRole'), roleRows, { empty: '아직 검수 · 승인한 사람이 없습니다.', more: '줄' })
    hbars($('byIssuer'), Object.values(fb).sort((a, b) => b.n - a.n).map((x) => Object.assign(x, { x: x.issues ? '이슈 ' + x.issues : '', unit: '번',
      title: x.name + ' — 피드백 ' + x.n + '번 가운데 이슈(검수 중 · Accept 뒤에 낸 것) ' + x.issues + '번' })), { empty: '아직 피드백을 보낸 사람이 없습니다.', unit: '번' })
    renderVideoStats(list)
    renderReviewerTable()
    renderStatsFoot()
    EFFORT.render() // (v1.43) 예상이 얼마나 맞나
    VALUES.render() // (v1.32) 가치 창출(맨 앞) — 저장소 · 유형 · 요청자 · 찾기 거르기만 따름
    renderThroughput() // (v1.21) 처리 현황 — 저장소 · 유형 · 요청자 거르기만 따름
  }
  // (v1.15) 같은 이슈 묶음 — 뿌리(처음 change)마다 뒤에 온 change 수 · 갈래 · 까닭 · 난제 · 조사, 누르면 펼침(뿌리 · 뒤에 온 change 줄)
  function renderSameIssues(list) {
    const wrap = $('sameIssueBlock')
    wrap.hidden = !issuesOn()
    if (wrap.hidden) return
    const keys = {}
    list.forEach((e) => { keys[e.key] = 1 })
    const roots = (S.stats || []).filter((e) => e.members && e.members.length && (keys[e.key] || e.members.some((m) => keys[m.key])))
    roots.sort((a, b) => b.members.length - a.members.length || issueRw(b) - issueRw(a) || (b.createdAt || 0) - (a.createdAt || 0))
    $('siCount').textContent = '같은 이슈 재요청 ' + list.filter((e) => e.isMember).length + '건 · 묶음 ' + roots.length + '개'
    const box = clear($('sameIssues'))
    if (!roots.length) {
      box.appendChild(el('div', { class: 'empty', 'data-si-empty': '1', text: '같은 이슈로 다시 온 change 가 없습니다 — 작업자가 요청을 받을 때 예전 change 와 같은 이슈인지 판정해 적으면 여기에 묶여요.' }))
      return
    }
    roots.forEach((r) => box.appendChild(issueItem(r)))
  }
  function issueItem(r) {
    const kinds = {}
    r.members.forEach((m) => { const k = m.same.kind || '후속 change'; kinds[k] = (kinds[k] || 0) + 1 })
    const hard = (r.same && r.same.role === 'root' && r.same.hard) || []
    const sc = (S.scout || []).filter((x) => x.issue === r.key).sort((a, b) => (b.at || 0) - (a.at || 0))
    const why = (r.members.find((m) => m.same.why) || { same: {} }).same.why
    const d = el('details', { class: 'si-item' + (hard.length ? ' is-hard' : ''), 'data-root': r.key }, [
      el('summary', null, [
        el('span', { class: 'rw-count num' }, [String(r.members.length), el('small', null, '번 다시')]),
        el('span', { class: 'si-main' }, [
          el('span', { class: 'rw-title', text: r.title }),
          el('span', { class: 'rw-meta', 'data-si-kinds': '1', text: r.key + ' · ' + Object.keys(kinds).sort((a, b) => SAME_ORDER.indexOf(a) - SAME_ORDER.indexOf(b)).map((k) => k + ' ' + kinds[k]).join(' · ') +
            ' · 묶음 재작업 ' + issueRw(r) + '회' }),
          why ? el('span', { class: 'si-why', text: '까닭: ' + why }) : null,
          hard.length || sc.length ? el('span', { class: 'si-tags' }, [
            hard.length ? el('span', { class: 'pill si-hard', 'data-si-hard': '1', title: '해결되지 않은 난제 — ' + hard.join(' / '), text: '난제' }) : null,
            sc.length ? el('span', { class: 'pill si-scout', 'data-si-scout': String(sc.length), title: sc.map((x) => x.id + ' · ' + x.title).join('\n'),
              text: '조사 ' + sc.length + '건(최근: ' + sc[0].id + ')' }) : null]) : null,
        ]),
      ]),
      el('ul', { class: 'si-rows' }, [issueRow(r, null)].concat(r.members.map((m) => issueRow(m, m.same)))),
      hard.length ? el('p', { class: 'si-note', 'data-si-hard-note': '1' }, [el('b', { text: '난제 ' }), hard.join(' · ') +
        ' — 조사 에이전트가 새벽 5시에 Gemini Deep Research 로 다른 제품 · 오픈소스 · 연구의 해법을 먼저 찾아요(새 재작업이 오기 전에는 다시 하지 않아요).']) : null,
      sc.length ? el('ul', { class: 'si-scouts' }, sc.map((x) => el('li', null, el('button', { type: 'button', class: 'si-link', 'data-si-scout-item': x.id,
        onclick: () => showScout(x.id) }, '조사 ' + x.id + ' · ' + x.status + ' · ' + x.title)))) : null,
    ])
    if (S.openIssue === r.key) d.open = true
    d.addEventListener('toggle', () => { if (d.open) S.openIssue = r.key; else if (S.openIssue === r.key) S.openIssue = '' })
    return d
  }
  function keyPill(k, attr) {
    const c = findChange(k)
    return c ? el('button', { type: 'button', class: 'pill key on', [attr]: k, title: '눌러서 이 change 자세히 보기', onclick: (ev) => openDetail(k, ev.currentTarget) }, k)
      : el('span', { class: 'pill key', [attr]: k, title: '지금 보드에 없는 change(통계에만 — 끝난 지 30일 지남)', text: k })
  }
  function issueRow(e, s) {
    return el('li', { 'data-si-row': e.key }, [
      el('span', { class: 'si-role' + (s ? '' : ' is-root'), text: s ? s.kind : '뿌리' }), keyPill(e.key, 'data-si-key'), el('span', { class: 'si-t', text: e.title }),
      el('span', { class: 'faint small', text: e.stage + ' · ' + fmtDay(e.createdAt) + (s && s.via ? ' · 거쳐 ' + s.via : '') + ' · 재작업 ' + e.rounds.length }),
      s && s.why ? el('span', { class: 'si-why', text: '까닭: ' + s.why }) : null,
    ])
  }
  // 자세히 보기 「같은 이슈」 — 뒤에 온 change: 「이 change 는 <뿌리> 와 같은 이슈 — 같은 문제 다시: <까닭>」 · 뿌리: 「같은 이슈로 다시 온 요청 N」
  function issueDetail(e) {
    const s = e.same
    const toBundle = (root) => el('button', { type: 'button', class: 'si-link', 'data-si-open': root, onclick: () => { closeDetail(); openIssue(root) } }, '묶음 보기')
    if (s.role === 'member') {
      return el('span', { class: 'si-detail', 'data-si-detail': 'member' }, ['이 change 는 ', keyPill(s.root, 'data-si-root'), ' 와 같은 이슈 — ' + s.kind + (s.why ? ': ' + s.why : '') +
        (s.via ? ' (거쳐 ' + s.via + ')' : '') + ' ', toBundle(s.root)])
    }
    if (s.role === 'root') {
      const ms = e.members || []
      return el('span', { class: 'si-detail', 'data-si-detail': 'root' }, ['같은 이슈로 다시 온 요청 ' + (ms.length || s.members) + ' — 묶음 재작업 ' + (ms.length ? issueRw(e) : s.rework) + '회 ',
        s.hard.length ? el('span', { class: 'pill si-hard', title: s.hard.join(' / '), text: '난제' }) : null, ' '].concat(ms.map((m) => [keyPill(m.key, 'data-si-member'), ' ']), [toBundle(e.key)]))
    }
    return el('span', { class: 'si-detail', 'data-si-detail': 'related' }, [keyPill(s.key, 'data-si-related'), ' 와 같은 영역의 새 요구(재작업 아님)' + (s.why ? ' — ' + s.why : '')])
  }
  function openIssue(root) {
    S.openIssue = root
    if (S.space !== 'changes') setSpace('changes')
    setView('stats')
    setTimeout(() => {
      const d = document.querySelector('.si-item[data-root="' + CSS.escape(root) + '"]')
      if (!d) return
      d.open = true
      try { d.scrollIntoView({ block: 'center' }) } catch (e) { /* 없음 */ }
      d.classList.add('flash')
    }, 30)
  }
  function showScout(id) {
    const x = (S.scout || []).find((y) => y.id === id)
    if (x && !(SCOUT_STATES.find((s) => s[0] === S.scoutState) || SCOUT_STATES[0])[2](x)) S.scoutState = 'all'
    S.scoutKind = ''
    setSpace('scout')
    renderScout()
    setTimeout(() => {
      const n = document.querySelector('#scoutList .q-card.sc[data-scout="' + CSS.escape(id) + '"]')
      if (!n) return
      try { n.scrollIntoView({ block: 'center' }) } catch (e) { /* 없음 */ }
      n.classList.add('flash')
    }, 30)
  }
  // 영상 — 유형별: change 수 · 영상 있음 · 없음 · 이전 판(편) · 못 만듦 · 마케팅 함 · 제작 파일 지움 · 모름
  function renderVideoStats(list) {
    const box = clear($('videoBox'))
    const g = {}
    list.forEach((e) => {
      const t = e.type || NO_TYPE, v = e.video
      const x = g[t] = g[t] || { name: t, n: 0, has: 0, none: 0, old: 0, fail: 0, mk: 0, del: 0, unk: 0 }
      x.n++; if (v.now > 0) x.has++; else x.none++
      x.old += v.old; if (v.req === '못 만듦') x.fail++
      if (['요청됨', '만드는 중', '홈페이지 반영됨', '못 함'].includes(v.marketing)) x.mk++
      if (v.files === '지움') x.del++; else if (v.files !== '남김') x.unk++
    })
    const order = TYPES.concat([NO_TYPE])
    const rows = Object.values(g).sort((a, b) => order.indexOf(a.name) - order.indexOf(b.name))
    if (!rows.length) { box.appendChild(el('div', { class: 'empty', text: '이 거르기에는 change 가 없습니다.' })); return }
    const tot = rows.reduce((a, r) => { Object.keys(r).forEach((k) => { if (k !== 'name') a[k] = (a[k] || 0) + r[k] }); return a }, { name: '모두' })
    const COLSV = [['유형', ''], ['change', ''], ['영상 있음', '「## 영상」에 지금 판 링크가 있는 change'], ['영상 없음', ''], ['이전 판', '다시 찍어 밀려난 영상 편수'],
      ['못 만듦', '영상 만들기가 「못 만듦」으로 끝난 change'], ['마케팅 함', '홍보를 요청한 change(요청됨 · 만드는 중 · 반영됨 · 못 함)'],
      ['제작 파일 지움', 'record.md 에 「- 제작 파일 삭제 · <시각>」 줄이 있는 change'], ['모름', '제작 파일 줄이 없는 change']]
    const tr = (r, cls) => el('tr', { class: cls || null, 'data-type-row': r.name }, [el('td', { text: r.name }), ...['n', 'has', 'none', 'old', 'fail', 'mk', 'del', 'unk'].map((k) => el('td', { class: 'num', text: String(r[k] || 0) }))])
    box.appendChild(el('div', { class: 'rv-wrap' }, el('table', { class: 'rv-table vs-table', 'aria-label': '유형별 영상' }, [
      el('thead', null, el('tr', null, COLSV.map((c) => el('th', { scope: 'col', title: c[1] || null, text: c[0] })))),
      el('tbody', null, rows.map((r) => tr(r)).concat(rows.length > 1 ? [tr(tot, 'is-total')] : [])),
    ])))
    box.appendChild(el('p', { class: 'vs-rule' }, [el('b', null, '제작 파일 '), '결함 수정처럼 홍보하지 않는 change 의 영상은 올린 뒤 보고 확인만 합니다. 녹화 · 편집 · 나레이션 같은 제작 파일은 바로 지웁니다(영상 브리프 8번). ' +
      '파일을 지운 change 는 record.md 에 「- 제작 파일 삭제 · <시각>」 한 줄을 남깁니다. 이 줄이 없으면 「모름」으로 셉니다.']))
  }
  function rvPct(x) { return x == null ? '—' : Math.round(x * 100) + '%' }
  function renderReviewerTable() {
    const box = clear($('reviewerBox'))
    box.appendChild(el('ul', { class: 'rv-help' }, [
      el('li', null, [el('b', null, '역할'), ' — PO 는 proposal 승인과 Accept(결과 검수)로, 비즈니스는 spec 승인으로, 아키텍트는 design 승인으로 셉니다. 한 사람이 여러 역할을 맡으면 각 역할의 줄을 따로 나눕니다.']),
      el('li', null, [el('b', null, '승인'), ' — 그 역할로 승인한 change 회차 수입니다(같은 회차에 두 번 승인해도 한 번). ', el('b', null, '놓침'), ' — 승인한 뒤 14일 안에 같은 change 에 재작업이 생긴 수입니다(누가 이슈를 냈든). 자기가 낸 이슈로 다시 작업하면 놓침이 아니라 잡아냄입니다.']),
      el('li', null, [el('b', null, '잡아냄'), ' — 그 사람이 낸 이슈(검수 중 · Accept 뒤 피드백, 후속 change 요청)로 실제 재작업이 생긴 수와, 그 사람이 spec · design 을 거절한 뒤 고쳐진 수입니다. ', el('b', null, '지켜보는 중'), ' — 승인한 지 14일이 안 됐고 아직 재작업이 없는 승인입니다(승인 수에 들어 있고, 놓침으로 바뀔 수 있음).']),
      el('li', null, [el('b', null, '유지율'), ' = (승인 − 놓침) ÷ 승인 · ', el('b', null, '잡아낸 비율'), ' = 잡아냄 ÷ (잡아냄 + 놓침).']),
      el('li', null, [el('b', null, '점수(하한)'), ' = 유지율의 윌슨 하한(95%) — 승인이 적으면 낮게 나옵니다. 몇 건만 보고 모두 통과시킨 사람이 높은 점수를 받지 않게 하려는 것입니다. 「알 수 없음」 = 검수자 이름 없이 끝난 병합(옛 기록) — 점수에서 뺍니다. 「채팅」 = 채팅에서 승인해 병합한 것.']),
    ]))
    box.appendChild(el('p', { class: 'rv-ex' }, '예: 승인 10 · 놓침 2 → 유지율 80% · 점수 49%. 승인 2 · 놓침 0 → 유지율 100% 이지만 점수 34%. 승인 10 · 놓침 0 → 점수 72%.'))
    if (!S.reviewers) { box.appendChild(el('div', { class: 'empty', 'data-rv': 'no-tab', text: '시트에 「검수자 평가」 탭이 아직 없어요 — 수집기가 약속 1.13 이 되면 생깁니다.' })); return }
    if (!S.reviewers.length) { box.appendChild(el('div', { class: 'empty', 'data-rv': 'empty', text: '아직 승인한 기록이 없습니다.' })); return }
    const body = el('tbody', null, S.reviewers.map((r) => {
      const score = r.score == null ? el('span', { class: 'faint', title: r.unknown ? '검수자 이름이 없어 점수에서 뺌' : '승인이 없어 셈할 수 없음', text: '—' })
        : el('span', { class: 'rv-score' }, [el('span', { class: 'rv-meter', 'aria-hidden': 'true' }, el('i', { style: 'width:' + Math.round(r.score * 1000) / 10 + '%' })), el('b', { class: 'num', text: rvPct(r.score) })])
      return el('tr', { class: r.unknown ? 'is-unknown' : null, 'data-reviewer': r.name + ' · ' + r.role }, [
        el('td', { title: r.unknown ? '검수자 이름 없이 끝난 병합 — 점수에서 뺌' : r.name, text: r.name }), el('td', { class: 'rv-role', text: r.role }),
        el('td', { class: 'num', text: String(r.approvals) }), el('td', { class: 'num', text: String(r.escaped) }), el('td', { class: 'num', text: String(r.caught) }),
        el('td', { class: 'num', text: String(r.watching) }), el('td', { class: 'num', text: rvPct(r.held) }), el('td', { class: 'num', text: rvPct(r.catchRate) }),
        el('td', null, score), el('td', { class: 'num', text: isFinite(r.last) ? fmtFull(r.last) : '—' }),
      ])
    }))
    box.appendChild(el('div', { class: 'rv-wrap' }, el('table', { class: 'rv-table', 'aria-label': '검수자 평가' }, [
      el('thead', null, el('tr', null, RVW_HELP.map((c) => el('th', { scope: 'col', title: c[1] || null, text: c[0] })))), body])))
  }
  function renderStatsFoot() {
    const f = clear($('statsFoot'))
    add(f, [el('b', null, '읽는 법 '),
      '재작업 = 결과가 나온 뒤 일이 다시 더해진 것입니다. 세 갈래로 나누어 셉니다. 「검수 중」은 검수 요청(검수 대기) 뒤에 피드백이 오고 그다음 change 폴더에 커밋이 더해졌거나, 검수 요청을 거두고 「구현 중」으로 돌아갔다가 다시 검수를 요청한 때입니다(피드백에 답만 하고 끝나면 세지 않습니다). 「Accept 뒤」는 Accept 로 끝난 change 에 다시 피드백이 온 때입니다. 「후속 change」는 새 change 가 「- 고치는 change: <key>」로 그 change 를 고칠 때입니다' +
        (issuesOn() ? '(같은 이슈로 판정된 change 도 — 아래 「같은 이슈」). ' : '. '),
      issuesOn() ? '재작업률 = 재작업이 1번 이상인 이슈 ÷ 결과가 나온 이슈입니다. 같은 이슈로 뒤에 온 change 는 분모에서 빼고 뿌리(처음 change) 하나로 셉니다. 같은 이슈를 change 여럿으로 냈을 때 재작업률이 낮아 보이지 않게 하려는 것입니다. 결과가 나온 때 = 묶음에서 처음 검수를 요청하거나 병합 · Accept 된 때입니다. 주별 재작업률은 이때가 속한 주(월~일)로 셉니다. '
        : '재작업률 = 재작업 1번 이상 ÷ 결과가 나온 change 입니다. 결과가 나온 때 = 처음 검수를 요청하거나 병합 · Accept 된 때입니다. 주별 재작업률은 이때가 속한 주(월~일)로 셉니다. ',
      '이슈 = 검수 중이거나 Accept 뒤에 낸 피드백입니다(그 전의 피드백은 방향을 잡는 말로 봅니다). 기간 거르기는 만든 때(요청을 받은 때)를 기준으로 합니다. 검수자 평가는 거르기와 상관없이 지금까지의 모든 기록을 봅니다.',
      issuesOn() ? el('br') : null, issuesOn() ? el('b', null, '같은 이슈 ') : null,
      issuesOn() ? '들어온 요청이 예전 change 와 같은 이슈인지는 작업자(모델)가 요청을 읽고 판단합니다. 「같은 문제 다시」는 같은 증상 · 결함이 다시 온 것(고친 것이 안 됐거나 되돌아감)이고, 「같은 요청 다시」는 같은 것을 다시 요청하거나 같은 요청을 고쳐 다시 낸 것입니다. 둘 다 처음 change(뿌리)의 재작업으로 셉니다. A ← B ← C 처럼 이어지면 뿌리 A 에 모으고, 가운데 B 의 재작업 줄에는 「→ 뿌리 A」로 보이기만 합니다. 같은 영역의 새 요구(관련)는 재작업으로 세지 않습니다. ' +
        '난제 = 묶음에 끝나지 않은 change 가 있거나, 끝난 뒤 30일 안에 같은 이슈가 다시 왔거나, 묶음 재작업이 2회 이상인 것입니다. 조사 에이전트가 새벽 5시에 Gemini Deep Research 로 다른 제품 · 오픈소스 · 연구의 해법을 먼저 찾습니다(새 재작업이 오기 전에는 같은 묶음을 다시 조사하지 않습니다).' : null,
      el('br'), el('b', null, '유형 '), 'change 마다 하나(' + TYPES.map((t) => t === '문서 · 영상' ? '「문서 · 영상」' : t).join(' · ') + ')입니다. 시트 「변경」의 「유형」 칸에서 고른 값을 먼저 따릅니다. 그다음은 proposal 의 「- 유형:」 줄, 마지막은 이 맥의 types.json(작업자가 proposal 을 읽고 정한 것)을 따릅니다.',
      el('br'), el('b', null, '영상 '), '홍보하지 않는 change(결함 수정 같은 것)의 영상은 보고 확인만 한 뒤 제작 파일을 바로 지웁니다. 지웠다는 줄이 없으면 그 change 는 「모름」으로 셉니다.'])
  }

  /* ── (v1.21) 처리 현황 — 일별(최근 14일) · 주별(최근 8주), 한국 시각 · 주는 월요일부터 ── */
  // 수집기 throughput(스냅숏) · 시트 「처리 현황」 탭(없으면 칸을 숨김 — 옛 수집기). 칸 숫자는 사건 줄로 다시 센다 — 저장소 · 유형 · 요청자
  // 거르기를 따르게(기간 · 찾기는 따르지 않음 — 이 칸의 기간은 늘 최근 14일 · 8주). 정의는 수집기 throughput.py 와 같다.
  const TP_KINDS = ['구현 끝', '재검수', '검수', '버림', '홍보 게시', '홍보 안 함']
  const TP_TYPES = ['기능 추가', '개선', '결함 수정', '운영', '문서 · 영상', '조사', NO_TYPE] // 요청 원문 순서(기능 · 기능 개선 · 오류 수정 …)
  const TP_COLS = ['구분', '기간', '시작', '끝', '기록'].concat(TP_KINDS, TP_TYPES, ['사건'])
  const TP_HELP = {
    '구현 끝': '처음 검수를 요청한 날(처음 결과가 나온 때) — change 하나는 한 번',
    '재검수': '피드백 · 재작업 · 병합 실패를 고친 뒤 다시 한 검수 요청 — 회차마다',
    '검수': 'Accept 해서 병합 · archive 까지 된 날',
    '버림': '버린 change(대시보드 버림 · proposal 거절 · 병합 없이 닫힌 PR)',
    '홍보 게시': '홍보가 홈페이지에 반영된 날',
    '홍보 안 함': '「홍보 안 함」을 고른 날',
  }
  const TP_NO_RR = ['비었음', '일부', '재검수 모름'] // 단계 기록 전 — 재검수는 모름(0 이 아님)
  const TP_COVER_KO = { '비었음': '기록 없음', '일부': '일부', '재검수 모름': '재검수 모름', '재검수 일부': '재검수 일부' }
  const TP_DOW = '일월화수목금토'
  const tpMonday = (d) => dayOf(weekStart(parseTime(d))) // 'YYYY-MM-DD'(한국 시각 날) → 그 주 월요일 — 주별 재작업률과 같은 weekStart
  const tpOf = (unit, x) => (unit === '일' ? x.day : x.week)
  function tpEvent(x) {
    const at = parseTime(x.at), key = str(x.key), kind = str(x.kind)
    if (!KEY_LIKE.test(key) || !TP_KINDS.includes(kind) || !isFinite(at)) return null
    const day = dayOf(at)
    return { at, kind, key, repoShort: str(x.repoShort) || key.split('/')[0], type: normType(x.type), day, week: tpMonday(day) }
  }
  function tpPeriod(p) {
    const unit = str(p.unit), from = str(p.from), coverText = str(p.coverText)
    if ((unit !== '일' && unit !== '주') || !/^\d{4}-\d{2}-\d{2}$/.test(from)) return null
    return { unit, from, to: str(p.to) || from, label: str(p.label) || from, cover: str(p.cover) || str(coverText.split(' · ')[0]), coverText }
  }
  function tpFromSnap(o) {
    if (!o || !Array.isArray(o.periods)) return null
    return { periods: o.periods.map(tpPeriod).filter(Boolean), events: (o.events || []).map(tpEvent).filter(Boolean) }
  }
  // 시트: 2행부터 첫 빈 「구분」까지(그 아래 「읽는 법」은 읽지 않음). 사건 줄은 주 줄에 다시 나오므로 (칸 · key · 시각)으로 하나만
  function tpFromSheet(rows) {
    const periods = [], events = [], seen = {}
    for (const g of tabRows(rows, TP_COLS)) {
      if (!str(g['구분'])) break
      const p = tpPeriod({ unit: g['구분'], label: g['기간'], from: g['시작'], to: g['끝'], coverText: g['기록'] })
      if (p) periods.push(p)
      lines(g['사건']).forEach((l) => {
        const q = l.split(' · ')
        const id = q.slice(0, 3).join('|')
        if (q.length < 3 || seen[id]) return
        seen[id] = 1
        const x = tpEvent({ kind: q[0], key: q[1], at: q[2], type: q.slice(3).join(' · ') })
        if (x) events.push(x)
      })
    }
    return { periods, events }
  }
  function tpEvents() {
    return ((S.throughput || {}).events || []).filter((x) => (!S.repo || x.repoShort === S.repo) && typeOk(x.type) &&
      (!S.requester || (statOf(x.key) || {}).requester === S.requester))
  }
  function tpCount(p, evs) {
    const mine = evs.filter((x) => tpOf(p.unit, x) === p.from), c = {}, ty = {}
    TP_KINDS.forEach((k) => { c[k] = 0 })
    TP_TYPES.forEach((t) => { ty[t] = 0 })
    mine.forEach((x) => { c[x.kind]++; if (x.kind === '검수') ty[x.type || NO_TYPE]++ })
    return { p, mine, c, ty, rrUnknown: TP_NO_RR.includes(p.cover) }
  }
  const tpTypeOk = (sel, x) => !sel.type || (sel.type === NO_TYPE ? !x.type : x.type === sel.type)
  function renderThroughput() {
    const card = $('tpCard')
    card.hidden = !(statsOn() && S.throughput && S.throughput.periods.length)
    if (card.hidden) return
    const evs = tpEvents()
    const days = S.throughput.periods.filter((p) => p.unit === '일').map((p) => tpCount(p, evs))
    const weeks = S.throughput.periods.filter((p) => p.unit === '주').map((p) => tpCount(p, evs))
    const f = [S.repo ? '저장소 ' + S.repo : '', S.type ? '유형 ' + S.type : '', S.requester ? '요청자 ' + S.requester : ''].filter(Boolean)
    $('tpSub').textContent = '그날(그 주) 몇 개를 끝냈는지 — 한국 시각 · 주는 월요일부터 · ' + (f.length ? f.join(' · ') + ' 만' : '모든 저장소') +
      ' · 칸을 누르면 그 change 목록'
    const kpi = clear($('tpKpi'))
    ;[[days[0], '오늘'], [weeks[0], '이번 주']].forEach(([r, name]) => {
      if (!r) return
      add(kpi, el('span', { class: 'tp-kpi-row', 'data-tp-kpi': r.p.unit }, [el('span', { class: 'tp-kpi-h', text: name + ' ' + r.p.label }),
        ...TP_KINDS.map((k) => el('span', { class: 'tp-kpi-i' }, [k + ' ', el('b', { class: 'num', text: k === '재검수' && r.rrUnknown ? '—' : String(r.c[k]) })]))]))
    })
    const dr = days.length ? days[days.length - 1].p.from.slice(5) + ' ~ ' + days[0].p.from.slice(5) : ''
    $('tpDayTitle').textContent = '일별 — 최근 ' + days.length + '일' + (dr ? ' (' + dr + ')' : '')
    $('tpWeekTitle').textContent = '주별 — 최근 ' + weeks.length + '주'
    drawTpChart($('tpDayChart'), days.slice().reverse(), '일')
    drawTpChart($('tpWeekChart'), weeks.slice().reverse(), '주')
    tpTable($('tpDayTable'), days, '일')
    tpTable($('tpWeekTable'), weeks, '주')
    tpList()
    add(clear($('tpRule')), tpRule())
  }
  // 막대: 구현 끝(파랑 · 1번 색) · 검수(주황 · 2번 색) 한 쌍씩 — 칸(기간)이 누르는 곳 · 가리키면 그 기간의 숫자를 모두 보인다
  function tpNiceMax(n) { if (n <= 4) return 4; const m = Math.pow(10, Math.floor(Math.log10(n))), s = [1, 2, 2.5, 5, 10].find((x) => x * m >= n); return s * m }
  function tpColPath(x, y0, w, h) {
    const y = y0 - h, r = Math.min(4, h, w / 2)
    return 'M' + x + ',' + y0 + 'V' + (y + r) + 'Q' + x + ',' + y + ' ' + (x + r) + ',' + y + 'H' + (x + w - r) + 'Q' + (x + w) + ',' + y + ' ' + (x + w) + ',' + (y + r) + 'V' + y0 + 'Z'
  }
  function tpSay(r) {
    return r.p.label + (r.p.cover ? '(' + (TP_COVER_KO[r.p.cover] || r.p.cover) + ')' : '') + ': ' +
      TP_KINDS.map((k) => k + ' ' + (k === '재검수' && r.rrUnknown ? '모름' : r.c[k])).join(', ')
  }
  function drawTpChart(box, list, unit) {
    clear(box)
    if (!list.length) { box.appendChild(el('div', { class: 'empty', text: '기간이 없습니다.' })); return }
    const W = Math.max(260, box.clientWidth || 480), Ht = 200, L = 28, R = 4, T = 18, B = unit === '일' ? 38 : 26
    const ph = Ht - T - B, pw = W - L - R, band = pw / list.length, y0 = T + ph
    const top = tpNiceMax(Math.max(0, ...list.map((r) => Math.max(r.c['구현 끝'], r.c['검수']))))
    const gw = Math.min(50, band * 0.72), bw = Math.max(2, (gw - 2) / 2)
    const s = svgEl('svg', { viewBox: '0 0 ' + W + ' ' + Ht, width: W, height: Ht, role: 'group', 'aria-label': (unit === '일' ? '일별' : '주별') + ' 구현 끝 · 검수' })
    ;[0, top / 2, top].forEach((v) => {
      const y = y0 - v / top * ph
      s.appendChild(svgEl('line', { class: v ? 'grid' : 'base', x1: L, x2: W - R, y1: y, y2: y }))
      const t = svgEl('text', { class: 'tick num', x: L - 6, y: y + 4, 'text-anchor': 'end' }); t.textContent = String(v); s.appendChild(t)
    })
    const tip = el('div', { class: 'tp-tip', role: 'status', hidden: true })
    list.forEach((r, i) => {
      const x0 = L + band * i, cx = x0 + band / 2, last = i === list.length - 1
      const g = svgEl('g', { class: 'tp-band' + (last ? ' is-now' : '') + (S.tpSel && S.tpSel.unit === unit && S.tpSel.from === r.p.from && !S.tpSel.kind ? ' is-on' : ''),
        tabindex: '0', role: 'button', 'data-tp-band': unit + '|' + r.p.from, 'aria-label': tpSay(r) + ' — 눌러서 목록' })
      if (r.p.cover === '비었음' || r.p.cover === '일부') g.appendChild(svgEl('rect', { class: 'tp-cov' + (r.p.cover === '비었음' ? ' is-empty' : ''), x: x0 + 1, y: T - 8, width: band - 2, height: ph + 8 }))
      g.appendChild(svgEl('rect', { class: 'tp-hit', x: x0, y: T - 12, width: band, height: Ht - T + 12 }))
      ;[['구현 끝', 'tp-impl', cx - gw / 2], ['검수', 'tp-rev', cx - gw / 2 + bw + 2]].forEach(([k, cls, x]) => {
        const n = r.c[k], h = n ? Math.max(2, n / top * ph) : 0
        if (h) g.appendChild(svgEl('path', { class: 'tp-col ' + cls, d: tpColPath(x, y0, bw, h) }))
        if (last && n) { const c = svgEl('text', { class: 'cap num', x: x + bw / 2, y: y0 - h - 5, 'text-anchor': 'middle' }); c.textContent = String(n); g.appendChild(c) }
      })
      if (r.p.cover === '비었음') { const t = svgEl('text', { class: 'tp-none', x: cx, y: y0 - 6, 'text-anchor': 'middle' }); t.textContent = '—'; g.appendChild(t) }
      const d = new Date(Date.parse(r.p.from + 'T00:00:00Z'))
      const xl = svgEl('text', { class: 'xl num', x: cx, y: y0 + 15, 'text-anchor': 'middle' })
      xl.textContent = unit === '일' ? String(d.getUTCDate()) : (d.getUTCMonth() + 1) + '/' + d.getUTCDate()
      g.appendChild(xl)
      if (unit === '일') { const w = svgEl('text', { class: 'xn', x: cx, y: y0 + 29, 'text-anchor': 'middle' }); w.textContent = TP_DOW[d.getUTCDay()]; g.appendChild(w) }
      const show = () => {
        clear(tip)
        add(tip, [el('div', { class: 'tp-tip-h', text: r.p.label + (r.p.cover ? ' · ' + (TP_COVER_KO[r.p.cover] || r.p.cover) : '') }),
          el('div', { class: 'tp-tip-r' }, [el('i', { class: 'tp-key tp-impl' }), el('b', { class: 'num', text: String(r.c['구현 끝']) }), ' 구현 끝']),
          el('div', { class: 'tp-tip-r' }, [el('i', { class: 'tp-key tp-rev' }), el('b', { class: 'num', text: String(r.c['검수']) }), ' 검수']),
          el('div', { class: 'tp-tip-x', text: '재검수 ' + (r.rrUnknown ? '모름' : r.c['재검수']) + ' · 버림 ' + r.c['버림'] + ' · 홍보 게시 ' + r.c['홍보 게시'] + ' · 홍보 안 함 ' + r.c['홍보 안 함'] })])
        tip.hidden = false
        const bw2 = box.clientWidth || W, k = bw2 / W, tw = tip.offsetWidth || 170
        tip.style.left = Math.max(0, Math.min(bw2 - tw, cx * k - tw / 2)) + 'px'
      }
      const hide = () => { tip.hidden = true }
      const pick = () => selectTp(unit, r.p.from, '', '')
      g.addEventListener('pointerenter', show)
      g.addEventListener('pointerleave', hide)
      g.addEventListener('focus', show)
      g.addEventListener('blur', hide)
      g.addEventListener('click', pick)
      g.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick() } })
      s.appendChild(g)
    })
    box.appendChild(s)
    box.appendChild(tip)
  }
  // 표: 기간마다 한 줄(최근이 위) — 처리 여섯 칸 · 검수된 것의 유형 칸, 숫자를 누르면 아래에 그 change 목록
  function tpTable(tbl, list, unit) {
    clear(tbl)
    const types = TP_TYPES.filter((t) => t !== NO_TYPE || list.some((r) => r.ty[NO_TYPE]))
    const sel = S.tpSel && S.tpSel.unit === unit ? S.tpSel : null
    const cell = (r, kind, type, n, unknown) => {
      if (unknown) return el('td', { class: 'num tp-u', title: '단계 기록이 시작되기 전 — 재검수는 모름' }, '—')
      if (!n) return el('td', { class: 'num tp-z' }, '0')
      const on = !!sel && sel.from === r.p.from && sel.kind === kind && sel.type === (type || '')
      return el('td', { class: 'num' }, el('button', { type: 'button', class: 'tp-n' + (on ? ' is-on' : ''), 'aria-pressed': String(on),
        'data-tp': unit + '|' + r.p.from + '|' + kind + '|' + (type || ''), title: r.p.label + ' · ' + (type ? '검수 · ' + type : kind) + ' ' + n + '건 — 눌러서 목록',
        onclick: () => selectTp(unit, r.p.from, kind, type || '') }, String(n)))
    }
    const tot = { c: {}, ty: {}, rrUnknown: false }
    list.forEach((r) => {
      TP_KINDS.forEach((k) => { tot.c[k] = (tot.c[k] || 0) + (k === '재검수' && r.rrUnknown ? 0 : r.c[k]) })
      types.forEach((t) => { tot.ty[t] = (tot.ty[t] || 0) + r.ty[t] })
      if (r.rrUnknown) tot.rrUnknown = true
    })
    add(tbl, [
      el('thead', null, [
        el('tr', null, [el('th', { scope: 'col', rowspan: '2', class: 'tp-pc', text: unit === '일' ? '날' : '주(월~일)' }),
          el('th', { scope: 'colgroup', colspan: String(TP_KINDS.length), class: 'tp-grp', text: '처리' }),
          el('th', { scope: 'colgroup', colspan: String(types.length), class: 'tp-grp tp-grp-t', text: '검수된 것의 유형' })]),
        el('tr', null, TP_KINDS.map((k) => el('th', { scope: 'col', title: TP_HELP[k], text: k })).concat(types.map((t, i) => el('th', { scope: 'col', class: i ? null : 'tp-t0', text: t })))),
      ]),
      el('tbody', null, list.map((r, i) => el('tr', { class: (i === 0 ? 'is-now' : '') + (r.p.cover === '비었음' ? ' is-empty' : ''), 'data-tp-row': unit + '|' + r.p.from }, [
        el('th', { scope: 'row', class: 'tp-pc' }, [
          r.mine.length ? el('button', { type: 'button', class: 'tp-p' + (sel && sel.from === r.p.from && !sel.kind ? ' is-on' : ''), title: r.p.label + ' 사건 모두 보기',
            onclick: () => selectTp(unit, r.p.from, '', '') }, r.p.label) : el('span', { class: 'tp-p0', text: r.p.label }),
          r.p.cover ? el('span', { class: 'pill tp-cover', 'data-cover': r.p.cover, title: r.p.coverText, text: TP_COVER_KO[r.p.cover] || r.p.cover }) : null]),
        ...TP_KINDS.map((k) => cell(r, k, '', r.c[k], k === '재검수' && r.rrUnknown)),
        ...types.map((t, j) => { const td = cell(r, '검수', t, r.ty[t], false); if (!j) td.classList.add('tp-t0'); return td }),
      ]))),
      el('tfoot', null, el('tr', null, [el('th', { scope: 'row', class: 'tp-pc', text: '합계' }),
        ...TP_KINDS.map((k) => el('td', { class: 'num', title: k === '재검수' && tot.rrUnknown ? '재검수를 모르는 기간은 빼고 셈' : null, text: String(tot.c[k]) + (k === '재검수' && tot.rrUnknown ? '+' : '') })),
        ...types.map((t, j) => el('td', { class: 'num' + (j ? '' : ' tp-t0'), text: String(tot.ty[t]) }))])),
    ])
  }
  function selectTp(unit, from, kind, type) {
    const s = S.tpSel
    S.tpSel = s && s.unit === unit && s.from === from && s.kind === kind && s.type === type ? null : { unit, from, kind, type }
    renderThroughput()
    const box = $(unit === '일' ? 'tpDayList' : 'tpWeekList')
    if (S.tpSel && !box.hidden) { try { box.scrollIntoView({ block: 'nearest' }) } catch (e) { /* 없음 */ } }
  }
  // 누른 칸의 change 목록(표 바로 아래) — key 를 누르면 보드에 있는 change 는 자세히 보기
  function tpList() {
    ;['일', '주'].forEach((unit) => {
      const box = clear($(unit === '일' ? 'tpDayList' : 'tpWeekList'))
      const sel = S.tpSel && S.tpSel.unit === unit ? S.tpSel : null
      const p = sel && S.throughput.periods.find((x) => x.unit === unit && x.from === sel.from)
      box.hidden = !p
      if (!p) return
      const evs = tpEvents().filter((x) => tpOf(unit, x) === sel.from && (!sel.kind || x.kind === sel.kind) && tpTypeOk(sel, x))
        .sort((a, b) => TP_KINDS.indexOf(a.kind) - TP_KINDS.indexOf(b.kind) || a.at - b.at)
      const what = sel.kind ? sel.kind + (sel.type ? ' · ' + sel.type : '') : '모든 처리'
      add(box, [
        el('div', { class: 'tp-list-h' }, [el('b', { text: p.label + ' · ' + what }), el('span', { class: 'faint', text: ' ' + evs.length + '건' }),
          el('button', { type: 'button', class: 'tp-x', 'aria-label': '목록 닫기', onclick: () => { S.tpSel = null; renderThroughput() } }, '×')]),
        p.cover ? el('p', { class: 'tp-list-note', text: p.coverText }) : null,
        evs.length ? el('ul', { class: 'tp-items' }, evs.map((x) => {
          const e = statOf(x.key)
          return el('li', { 'data-tp-item': x.kind + '|' + x.key }, [
            el('span', { class: 'tp-when num', text: unit === '일' ? fmtFull(x.at).slice(-5) : fmtFull(x.at) }),
            el('span', { class: 'pill tp-kind', 'data-kind': x.kind, text: x.kind }),
            keyPill(x.key, 'data-tp-key'),
            el('span', { class: 'tp-t', text: e ? e.title : '' }),
            x.type ? el('span', { class: 'pill type', 'data-type': x.type, text: x.type }) : el('span', { class: 'pill tp-notype', text: NO_TYPE })])
        })) : el('div', { class: 'empty', text: '이 거르기에는 없습니다.' }),
      ])
    })
  }
  function tpRule() {
    return [el('b', null, '세는 법 '), '구현 끝 = 처음 검수를 요청한 날(처음 결과가 나온 때 — 검수 요청 줄 · 검수 대기 · 병합 가운데 이른 것, change 하나는 한 번). ' +
      '재검수 = 그 뒤 다시 한 검수 요청(피드백 · 재작업 · 병합 실패를 고친 뒤 — 회차마다). 검수 = Accept 해서 병합 · archive 까지 된 날이고, 오른쪽 유형 칸은 이 검수를 유형으로 나눈 것입니다. ' +
      '버림 = 버린 change. 홍보 게시 = 홍보가 홈페이지에 반영된 날 · 홍보 안 함 = 「홍보 안 함」을 고른 날. ',
    el('b', null, '기록 '), '보드가 사건을 받기 전 기간은 「일부」(지금 장부로 되살린 것만)나 「기록 없음」, 단계 기록(재검수를 아는 곳)이 시작되기 전은 재검수를 「—」(모름)로 둡니다. 시트 「처리 현황」 탭에 같은 표가 있습니다.']
  }

  /* ── 머리 · 바닥 ── */
  function renderHeader() {
    const ra = clear($('readAt'))
    const t = S.info.collectedAt
    const stale = isFinite(t) && Date.now() - t > STALE_MIN * 60000
    ra.classList.toggle('stale', stale)
    if (!S.readOk) { ra.textContent = (LOCAL ? '보드 자료를' : '시트를') + (S.lastRead ? ' 읽지 못했어요' : ' 읽는 중…'); return }
    add(ra, [el('strong', { class: 'num', text: isFinite(t) ? rel(t) : '—' }), ' 수집'])
    ra.title = '마지막 수집 ' + fmtFull(t) + '(한국 시각)' + (isFinite(S.info.wroteAt) ? ' · 마지막 반영 ' + fmtFull(S.info.wroteAt) : '') + (S.info.host ? ' · 수집한 컴퓨터 ' + S.info.host : '') +
      ' · ' + (S.preview ? '미리 보기는 다시 읽지 않습니다' : LOCAL ? '이 컴퓨터의 장부를 1분마다 다시 읽습니다' : '시트를 1분마다 다시 읽습니다(바뀐 게 없으면 수집 시각은 10분마다 바뀝니다)')
    const notes = []
    if (stale) notes.push('작업 PC 가 조용해요 — 수집기가 ' + Math.floor((Date.now() - t) / 60000) + '분째 소식이 없어요. 수집한 컴퓨터' + (S.info.host ? '(' + S.info.host + ')' : '') + '이 켜져 있는지, 수집기가 도는지 확인해 주세요. 보이는 내용은 ' + fmtFull(t) + ' 때의 것이에요.')
    if (S.info.contract && S.info.contract.split('.')[0] !== CONTRACT_MAJOR) notes.push('시트의 약속 판(' + S.info.contract + ')이 이 화면이 아는 판(' + CONTRACT_MAJOR + '.x)과 달라요 — 대시보드를 새로 빌드해야 할 수 있어요.')
    staleBanner(notes.join(' '))
  }
  let bannerErr = '', bannerStale = ''
  function errBanner(msg) { bannerErr = msg || ''; showBanner() }
  function staleBanner(msg) { bannerStale = msg || ''; showBanner() }
  function showBanner() {
    const b = $('banner')
    const msg = bannerErr || bannerStale
    b.textContent = msg
    b.className = 'banner' + (bannerErr ? ' bad' : '')
    b.hidden = !msg
  }
  function renderFoot() {
    const f = clear($('footnote'))
    if (S.preview) {
      add(f, [el('b', { text: '미리 보기' }), ' — 수집기 스냅숏(' + fmtFull(S.info.collectedAt) + ')을 넣은 로컬 전용 화면입니다. 로그인 · 시트 없이 보며, 다시 읽지 않습니다.'])
      return
    }
    if (!S.readOk) return
    if (LOCAL) { f.textContent = '이 컴퓨터에서만 보이는 화면 · 수집기 자료(' + fmtFull(S.info.collectedAt) + ') · change ' + S.changes.length + '개'; return }
    add(f, [S.title ? '시트 「' + S.title + '」' : '시트', S.info.host ? ' · 수집한 컴퓨터 ' + S.info.host : '', S.info.version ? ' · 수집기 판 ' + S.info.version : '',
      S.info.contract ? ' · 약속 판 ' + S.info.contract : '', ' · change ' + S.changes.length + '개',
      isFinite(S.info.wroteAt) ? ' · 마지막 반영 ' + fmtFull(S.info.wroteAt) : '', ' · 마지막으로 읽은 때 ' + fmtFull(S.lastRead), el('br'),
      '시트는 수집기만 씁니다(사람이 칸을 고치지 않음 — 「역할」 탭만 시트 주인이 고침) — 원천은 각 저장소의 change 폴더입니다. 1분마다 다시 읽습니다.'])
  }
  function fillRepos() {
    const sel = $('repoSel'), keep = S.repo
    const seen = {}
    S.changes.forEach((c) => { if (!seen[c.repoShort]) seen[c.repoShort] = c.repo })
    clear(sel).appendChild(el('option', { value: '' }, '모두'))
    Object.keys(seen).sort().forEach((k) => sel.appendChild(el('option', { value: k }, seen[k] && seen[k] !== k ? k + ' (' + seen[k] + ')' : k)))
    if (keep && !seen[keep]) { sel.appendChild(el('option', { value: keep }, keep)) }
    sel.value = keep
  }

  /* ── (v1.14) 조사 — 조사 에이전트(이 컴퓨터 · 매일 새벽 5시)가 찾은 시장 · UI/UX · 재작업 해법 · 기술 동향(docs/CONTRACT.md 「조사」) ──
     시트 「조사」 탭(수집기만 씀)을 그대로 보인다 — 화면은 뜻을 읽지 않는다. 사람이 고르는 것은 받은 사건 셋:
     「추가 조사」 scout-deepen(역할 있는 누구나 — 블로그식 보고) · 「채택」 scout-adopt(PO — 새 요청 → change) · 「버림」 scout-drop(PO — 글 첫 줄 `reason=…`).
     약속 1.14 시트(또는 스냅숏의 scout)에서만 보인다 — 1.13 이하 시트는 칸 · 단추를 모두 숨긴다. */
  const SCOUT_COLS = ['번호', '찾은 때', '갈래', '제목', '요약', '쓸모', '관련 기능', '출처', '상태', '보고', '보고한 때', 'change', '처리', '같은 이슈', // (v1.15 뒤에 덧붙임)
    '심각도', '위반'] // (v1.16 뒤에 덧붙임) 아키텍처 점검 — 높음 · 중간 · 낮음 / 규칙 · 파일:줄 · 커밋 · PR
  const SCOUT_KINDS = ['재작업 해법', 'UI/UX', '신제품', '뉴스', '기술', '요청'] // 요청 = 사람이 직접 맡긴 조사(대시보드 「조사 요청」 · 채팅)
  const SCOUT_KIND_CLS = { '재작업 해법': 'k-rework', 'UI/UX': 'k-uiux', 신제품: 'k-product', 뉴스: 'k-news', 기술: 'k-tech', 요청: 'k-request', 아키텍처: 'k-arch' }
  // (v1.16) 아키텍처 점검 — 조사 에이전트가 새벽 5시에 규칙 파일(change 보드 저장소 scout/arch-rules/<약칭>.md) 대비로 찾은 위반. 약속 1.16 시트에서만
  // 거르기 칩 · 통계 「아키텍처 경고」 칸을 보인다. 심각도 · 위반 칸은 수집기가 쓴 글 그대로(화면은 뜻을 읽지 않음).
  const ARCH_KIND = '아키텍처'
  const SCOUT_SEVS = ['높음', '중간', '낮음']
  const SEV_CLS = { 높음: 'sev-high', 중간: 'sev-med', 낮음: 'sev-low' }
  const ARCH_ADOPT = ['scout-adopt-change', 'as=change', '채택 · 개선', '개선']
  const SCOUT_OPEN = ['새로', '추가 조사 중', '보고 있음']
  const SCOUT_ADOPTED = ['채택', 'change 만듦']
  const SCOUT_ST_CLS = { 새로: 'wait', '추가 조사 중': 'wait', '보고 있음': 'dirty', 채택: 'plan', 'change 만듦': 'good', 버림: '' }
  const SCOUT_EV = { 'scout-deepen': '추가 조사', 'scout-adopt': '채택', 'scout-drop': '버림' }
  // 채택 두 갈래 — [단추 이름표(data-sc-act), 글 첫 줄 낱말, 단추 글, 처리 줄의 이름]
  const SCOUT_ADOPT = [['scout-adopt-change', 'as=change', '채택 · 새 기능', '새 기능'], ['scout-adopt-demo', 'as=demo', '채택 · 데모 · 예제', '데모 · 예제']]
  // (조사 요청) 받은 사건 scout-request — key 는 약속 낱말 new, 글은 연구 요청과 같은 꼴(요청 글 · 빈 줄 · 「첨부:」 · 「- … <이름> <주소>」)
  const SCOUT_REQ_KEY = 'new', SCOUT_REQ_DRAFT = 'scout:new'
  const SCOUT_REQ_EMPTY = '조사할 글 · 링크 · 파일 가운데 하나는 있어야 보낼 수 있어요'
  const SCOUT_REQ_SENT = '「조사 요청」 보냈어요 — 수집기가 1분 안에 받아 조사 에이전트를 바로 깨워요.'
  const SCOUT_REQ_PH = '무엇을 조사할지 적어 주세요. 예: 이 회의 녹음으로 우리 제품 데모를 만들 수 있을까요? 이 제품은 우리와 무엇이 다른가요? 파일 · 링크만 줘도 돼요. 화면 캡처는 여기에 붙여 넣으면 바로 첨부돼요.'
  // 버림 까닭 — [약속 낱말, 이름]
  const SCOUT_DROP = [['known', '이미 알고 있음'], ['irrelevant', '우리 제품과 상관없음'], ['low', '가치가 낮음'], ['dup', '다른 항목과 같음'], ['other', '기타']]
  const SCOUT_STATES = [['open', '열린 것', (x) => SCOUT_OPEN.includes(x.status)], ['adopted', '채택 · change 만듦', (x) => SCOUT_ADOPTED.includes(x.status)],
    ['dropped', '버림', (x) => x.status === '버림'], ['all', '전체', () => true]]
  const SCOUT_SEEN_KEY = 'change-board-scout-seen'
  const SCOUT_DEEPEN_ON = ['새로', '보고 있음']
  Object.assign(S, { scout: null, scoutKind: '', scoutState: 'open', scoutJust: {}, scoutRepOpen: {} })
  NR.scout = false // 새 요청 서랍을 조사 요청으로 열었는지(연구 요청 길을 함께 쓴다 — NR.research = SCOUT_REQ_DRAFT)
  const scoutOn = () => S.scout != null && contractAtLeast('1.14')
  // 출처 칸: 줄마다 `<제목> <주소>`(주소 = 마지막 낱말, http(s))
  function scoutSources(v) {
    return multi(v).split('\n').map((ln) => {
      const t = ln.trim().split(/\s+/)
      const url = t.length && /^https?:\/\//i.test(t[t.length - 1]) ? t.pop() : ''
      const title = t.join(' ').trim()
      return title || url ? { title: title || url, url } : null
    }).filter(Boolean)
  }
  const splitDot = (v) => str(v).split(/\s+·\s+/).map(str).filter(Boolean)
  function normScout(g) {
    const id = str(g['번호'])
    if (!/^R-\d{4}-\d{2,3}$/.test(id)) return null
    return { id, at: parseTime(g['찾은 때']), kind: str(g['갈래']), title: str(g['제목']) || id, summary: multi(g['요약']), value: str(g['쓸모']),
      caps: splitDot(g['관련 기능']), sources: scoutSources(g['출처']), status: str(g['상태']) || '새로', report: multi(g['보고']),
      reportedAt: parseTime(g['보고한 때']), reportedText: str(g['보고한 때']), changes: splitDot(g.change),
      history: multi(g['처리']).split('\n').map(str).filter(Boolean), issue: KEY_LIKE.test(str(g['같은 이슈'])) ? str(g['같은 이슈']) : '',
      sev: SCOUT_SEVS.includes(str(g['심각도'])) ? str(g['심각도']) : '', viol: str(g['위반']) } // (v1.16)
  }
  const archOn = () => scoutOn() && contractAtLeast('1.16')
  const isArch = (x) => x.kind === ARCH_KIND
  const archOpen = () => (S.scout || []).filter((x) => isArch(x) && x.sev && SCOUT_OPEN.includes(x.status)) // (주간 요약은 심각도가 없어 세지 않음)
  // 통계 첫 화면의 한 칸 — 「아키텍처 경고 N(높음 n)」, 누르면 「조사」 칸을 아키텍처로 걸러 연다
  function archTile() {
    if (!archOn()) return null
    const open = archOpen(), hi = open.filter((x) => x.sev === '높음').length
    return el('button', { type: 'button', class: 'st-arch' + (hi ? ' hot' : ''), 'data-st': 'arch', title: '「조사」 칸의 열린 아키텍처 위반(새로 · 보고 있음) — 눌러서 보기',
      onclick: () => showScoutKind(ARCH_KIND) }, ['아키텍처 경고 ', el('b', { class: 'num', 'data-st-n': '1', text: String(open.length) }),
      '(높음 ', el('b', { class: 'num', 'data-st-hi': '1', text: String(hi) }), ')'])
  }
  function refreshArchTile() {
    const sum = $('stSum')
    if (!sum || S.view !== 'stats') return
    const old = sum.querySelector('[data-st="arch"]'), t = archTile()
    if (old && t) old.replaceWith(t); else if (old) old.remove(); else if (t) sum.appendChild(t)
  }
  function showScoutKind(k) {
    S.scoutKind = k
    S.scoutState = 'open'
    setSpace('scout')
    renderScout()
  }
  // 이 브라우저가 본 것(localStorage): i = 본 항목 번호, r = 본 보고(번호 → 보고한 때)
  function scoutSeenLoad() {
    let d = null
    try { d = JSON.parse(localStorage.getItem(SCOUT_SEEN_KEY) || 'null') } catch (e) { d = null }
    d = d && typeof d === 'object' ? d : {}
    return { i: d.i || {}, r: d.r || {} }
  }
  S.scoutSeen = scoutSeenLoad()
  function scoutSeenSave() { try { localStorage.setItem(SCOUT_SEEN_KEY, JSON.stringify(S.scoutSeen)) } catch (e) { /* 없음 */ } }
  const scoutNewItem = (x) => !S.scoutSeen.i[x.id]
  const scoutNewReport = (x) => x.status === '보고 있음' && !!x.reportedText && S.scoutSeen.r[x.id] !== x.reportedText
  function ensureScoutDom() {
    if ($('scoutView')) return
    putTab(el('button', { type: 'button', class: 'sp', role: 'tab', id: 'spTab-scout', 'data-space': 'scout', 'aria-selected': 'false', 'aria-controls': 'scoutView', tabindex: '-1' }, [
      svgIcon('M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-4.2-4.2M11 8v6M8 11h6'), '조사 ', el('span', { class: 'sp-n num', id: 'spN-scout' })]))
    const view = el('section', { class: 'qv', id: 'scoutView', 'aria-labelledby': 'scoutTitle', role: 'tabpanel', hidden: true }, [
      el('div', { class: 'qv-head' }, [el('h2', { id: 'scoutTitle', text: '조사' }), el('span', { class: 'kb-count num', id: 'scoutCount', title: '열린 것(새로 · 추가 조사 중 · 보고 있음)', text: '0' }),
        el('span', { class: 'faint small', text: '조사 에이전트가 매일 새벽 5시에 시장 · UI/UX · 재작업 해법 · 기술 동향에서 새로 본 것만 올려요 — 처리하지 않은 조사가 많이 쌓이면 주 1회로 줄여요' }), // (2026-12-20 V-1220-04 — 기준 · 요일은 이 맥 설정, 지금 빈도는 run.py status)
        el('div', { class: 'sc-req', id: 'scoutReq' })]),
      el('div', { class: 'sc-filters' }, [
        el('div', { class: 'lv-chips', id: 'scoutKinds', role: 'group', 'aria-label': '갈래로 거르기' }),
        el('div', { class: 'lv-chips', id: 'scoutStates', role: 'group', 'aria-label': '상태로 거르기' })]),
      el('ul', { class: 'q-list', id: 'scoutList' }),
    ])
    $('qaView').after(view)
    $('scoutKinds').addEventListener('click', (e) => { const b = e.target.closest('button[data-sc-kind]'); if (!b) return; const k = b.getAttribute('data-sc-kind'); S.scoutKind = S.scoutKind === k ? '' : k; renderScout() })
    $('scoutStates').addEventListener('click', (e) => { const b = e.target.closest('button[data-sc-state]'); if (b) { S.scoutState = b.getAttribute('data-sc-state'); renderScout() } })
  }
  function applyScout(list) {
    S.scout = list || null
    const on = scoutOn()
    if (on) ensureScoutDom()
    if ($('spTab-scout')) $('spTab-scout').hidden = !on
    $('spaces').hidden = !(S.queuesOn || on || reqOn() || csOn() || ATLAS.on() || RULES.on())
    if (!on && S.space === 'scout') setSpace('changes')
    renderScout()
    refreshArchTile() // (v1.16) 통계 「아키텍처 경고」 — 조사 줄만 바뀌어도
  }
  function renderScout() {
    if (!$('scoutView')) return
    const on = scoutOn()
    $('spTab-scout').hidden = !on
    if (!on) return
    const all = S.scout || []
    const open = all.filter((x) => SCOUT_OPEN.includes(x.status))
    // 칸을 보고 있으면 본 것으로(이 방문 동안은 「새로 옴」 · 펼친 보고를 남긴다)
    if (S.space === 'scout' && !document.hidden) {
      let n = 0
      all.forEach((x) => {
        if (scoutNewItem(x)) { S.scoutSeen.i[x.id] = 1; S.scoutJust[x.id] = Object.assign(S.scoutJust[x.id] || {}, { i: 1 }); n++ }
        if (scoutNewReport(x)) { S.scoutSeen.r[x.id] = x.reportedText; S.scoutJust[x.id] = Object.assign(S.scoutJust[x.id] || {}, { r: x.reportedText }); n++ }
      })
      // 지금 목록에 없는 번호는 잊는다
      ;['i', 'r'].forEach((k) => Object.keys(S.scoutSeen[k]).forEach((id) => { if (!all.some((x) => x.id === id)) delete S.scoutSeen[k][id] }))
      if (n) scoutSeenSave()
    }
    spN('scout', all.filter((x) => x.status === '새로' || x.status === '보고 있음').length, all.some((x) => scoutNewItem(x) || scoutNewReport(x)))
    if (S.space === 'scout') { // 칸 단추 줄이 휴대폰에서 넘치면 고른 칸(맨 끝)이 보이게 — 가로로만 민다
      const t = $('spTab-scout'), bar = t.parentNode, tr = t.getBoundingClientRect(), br = bar.getBoundingClientRect()
      if (tr.right > br.right) bar.scrollLeft += tr.right - br.right + 6
    }
    $('scoutCount').textContent = String(open.length)
    fillScoutReq()
    // 거르기: 갈래(전체 + 다섯) · 상태(열린 것 · 채택 · change 만듦 · 버림 · 전체)
    const stF = (SCOUT_STATES.find((s) => s[0] === S.scoutState) || SCOUT_STATES[0])[2]
    const byState = all.filter(stF)
    const kinds = clear($('scoutKinds')), keepK = kinds.scrollLeft
    const kOpts = [['', '전체', byState.length]].concat(SCOUT_KINDS.concat(archOn() ? [ARCH_KIND] : []).map((k) => [k, k, byState.filter((x) => x.kind === k).length])) // (v1.16 아키텍처)
    all.forEach((x) => { if (x.kind && !SCOUT_KINDS.includes(x.kind) && !kOpts.some((o) => o[0] === x.kind)) kOpts.push([x.kind, x.kind, byState.filter((y) => y.kind === x.kind).length]) })
    kOpts.forEach((o) => kinds.appendChild(el('button', { type: 'button', class: 'lv-chip', 'aria-pressed': String(S.scoutKind === o[0]), 'data-sc-kind': o[0] },
      [o[0] ? el('i', { class: 'dot sc-dot ' + (SCOUT_KIND_CLS[o[0]] || '') }) : null, o[1] + ' ', el('b', { class: 'num', text: String(o[2]) })])))
    kinds.scrollLeft = keepK
    const states = clear($('scoutStates'))
    SCOUT_STATES.forEach((s) => states.appendChild(el('button', { type: 'button', class: 'lv-chip', 'aria-pressed': String(S.scoutState === s[0]), 'data-sc-state': s[0] },
      [s[1] + ' ', el('b', { class: 'num', text: String(all.filter(s[2]).length) })])))
    const shown = byState.filter((x) => !S.scoutKind || x.kind === S.scoutKind) // (줄 순서는 수집기가 정한 그대로)
    const ul = clear($('scoutList'))
    if (!shown.length) {
      ul.appendChild(el('li', { class: 'q-empty', 'data-sc-empty': '1', text: !all.length
        ? '아직 조사한 것이 없어요 — 조사 에이전트가 매일 새벽 5시에 웹 · SNS · 딥 리서치로 찾아 새로 본 것만 여기에 올려요(하루 5개까지).'
        : S.scoutKind === ARCH_KIND && !all.some(isArch) ? '아직 아키텍처 위반이 없어요 — 조사 에이전트가 매일 새벽 5시에 새로 들어온 커밋을, 월요일에는 저장소 전체를 규칙 파일 대비로 점검해 여기에 올려요.'
          : '이 거르기에 맞는 항목이 없어요.' }))
    }
    shown.forEach((x) => ul.appendChild(scoutCard(x)))
  }
  function scoutCard(x) {
    const evs = eventsOf(x.id).filter((e) => SCOUT_EV[e.kind])
    const pend = evs.filter((e) => evStatus(e) === 'pending').pop()
    const just = S.scoutJust[x.id] || {}
    const isNew = scoutNewItem(x) || !!just.i
    const freshRep = scoutNewReport(x) || (!!just.r && just.r === x.reportedText)
    const kindCls = SCOUT_KIND_CLS[x.kind] || ''
    return el('li', { class: 'q-card sc', 'data-scout': x.id, 'data-flow-key': x.id, 'data-status': x.status, 'data-sev': x.sev ? SEV_CLS[x.sev] : null, 'data-state': pend ? 'busy' : SCOUT_OPEN.includes(x.status) ? (x.status === '보고 있음' ? 'answered' : 'open') : 'done' }, [
      el('div', { class: 'q-top' }, [
        el('span', { class: 'q-id mono', text: x.id }),
        x.kind ? el('span', { class: 'pill sc-kind ' + kindCls, 'data-sc-kind-pill': x.kind, title: '갈래', text: x.kind }) : null,
        x.sev ? el('span', { class: 'pill sc-sev ' + SEV_CLS[x.sev], 'data-sc-sev': x.sev, title: '심각도(아키텍처 규칙 위반)', text: x.sev }) : null, // (v1.16)
        el('span', { class: 'pill ' + (pend ? 'wait' : SCOUT_ST_CLS[x.status] || ''), 'data-sc-status': pend ? 'busy' : x.status, text: pend ? '처리 중' : x.status }),
        SCOUT_ADOPTED.includes(x.status) && adoptAs(x) ? el('span', { class: 'pill sc-as', 'data-sc-adopt': adoptAs(x), title: '채택한 갈래', text: adoptAs(x) === 'demo' ? '데모 · 예제' : adoptAs(x) === 'improve' ? '개선' : '새 기능' }) : null,
        isNew ? el('span', { class: 'pill new', 'data-sc-new': '1', text: '새로 옴' }) : freshRep ? el('span', { class: 'pill new', 'data-sc-new': 'report', text: '새 보고' }) : null,
        el('span', { class: 'q-when', title: '찾은 때 ' + fmtFull(x.at), 'data-t': isFinite(x.at) ? x.at : null }, rel(x.at)),
      ]),
      el('h3', { class: 'q-title', text: x.title }),
      x.summary ? el('p', { class: 'q-text sc-sum', text: x.summary }) : null,
      x.viol ? el('p', { class: 'sc-line sc-viol', 'data-sc-viol': '1' }, [el('b', { text: isArch(x) && !x.sev ? '점검' : '위반' }), ' ', el('span', { class: 'mono', text: x.viol })]) : null, // (v1.16)
      x.value ? el('p', { class: 'sc-line', 'data-sc-value': '1' }, [el('b', { text: '쓸모' }), ' ' + x.value]) : null,
      x.caps.length ? el('p', { class: 'sc-line sc-caps', 'data-sc-caps': '1' }, [el('b', { text: '관련 기능' })].concat(x.caps.map((c) => [' ', el('span', { class: 'pill', text: c })]))) : null,
      x.issue && issuesOn() ? el('p', { class: 'sc-line', 'data-sc-issue': x.issue }, [el('b', { text: '같은 이슈' }), ' 난제 묶음 ',
        el('button', { type: 'button', class: 'pill key on', 'data-sc-issue-btn': x.issue, title: '눌러서 통계 「같은 이슈 묶음」에서 보기', onclick: () => openIssue(x.issue) }, x.issue),
        ' — 채택하면 그 change 도 이 묶음에 들어가요']) : null,
      x.sources.length ? el('div', { class: 'sc-src' }, [el('b', { text: '출처' }), el('ul', null, x.sources.map((s) => el('li', null,
        s.url && safeHref(s.url) ? el('a', { href: s.url, target: '_blank', rel: 'noopener', title: s.url, text: s.title }) : s.title)))]) : null,
      x.report ? scoutReport(x, freshRep) : x.status === '추가 조사 중' ? el('p', { class: 'sc-line faint', 'data-sc-wait': '1', text: '보고를 쓰는 중이에요 — 조사 에이전트가 매시 정각에 이어서 써요.' }) : null,
      x.changes.length ? el('p', { class: 'q-change', 'data-sc-changes': '1' }, ['만든 change'].concat(x.changes.map((k) => {
        const c = findChange(k)
        return c ? el('button', { type: 'button', class: 'pill key on', 'data-sc-change': k, title: '눌러서 이 change 자세히 보기', onclick: (e) => openDetail(k, e.currentTarget) }, k)
          : el('span', { class: 'pill key', 'data-sc-change': k, title: '지금 보드에 없는 change', text: k })
      }))) : null,
      x.history.length ? el('details', { class: 'sc-hist' }, [el('summary', { text: '처리 ' + x.history.length }),
        el('ul', null, x.history.map((h) => el('li', { text: h })))]) : null,
      SCOUT_OPEN.includes(x.status) || pend ? scoutActs(x, pend, evs) : null,
    ])
  }
  function scoutReport(x, fresh) {
    const d = el('details', { class: 'q-ans sc-rep', 'data-sc-report': x.id }, [
      el('summary', { text: '보고' + (isFinite(x.reportedAt) ? ' · ' + fmtFull(x.reportedAt) : '') }),
      mdBox(x.report.replace(/…\(잘림\)\s*$/, ''), 'md'),
      /…\(잘림\)\s*$/.test(x.report) ? el('p', { class: 'q-line faint small', text: '…(잘림) — 시트 칸 하나에 45000자까지라 뒤가 잘렸어요.' }) : null,
    ])
    d.open = x.id in S.scoutRepOpen ? S.scoutRepOpen[x.id] : !!fresh
    d.addEventListener('toggle', () => { S.scoutRepOpen[x.id] = d.open })
    return d
  }
  function scoutActs(x, pend, evs) {
    const box = el('div', { class: 'q-act-box' })
    if (pend) {
      box.appendChild(el('p', { class: 'act-note', 'data-sc-pending': pend.kind, text: '처리 중 · ' + SCOUT_EV[pend.kind] + ' — 수집기가 1분 안에 받아요.' }))
      return box
    }
    const why = sendWhy(ROLES)
    if (why) box.appendChild(el('p', { class: 'act-note', 'data-sc-why': whyTag(), text: why }))
    else {
      const busy = S.sending[x.id]
      const b = (act, cls, label) => el('button', { type: 'button', class: 'btn ' + cls, 'data-sc-act': act, disabled: !!busy, onclick: () => scoutAct(x, act) }, busy === act ? '보내는 중…' : label)
      const po = !sendWhy(['po'])
      // (v1.16) 아키텍처 항목: 추가 조사 없이 「채택 · 개선」(리팩토링 change) · 「버림」만
      const acts = isArch(x) ? [po ? b(ARCH_ADOPT[0], 'primary', ARCH_ADOPT[2]) : null, po ? b('scout-drop', 'danger-line', '버림') : null].filter(Boolean)
        : [SCOUT_DEEPEN_ON.includes(x.status) ? b('scout-deepen', x.status === '새로' ? 'primary' : '', '추가 조사') : null]
          .concat(po ? SCOUT_ADOPT.map((a, i) => b(a[0], x.status !== '새로' && !i ? 'primary' : '', a[2])) : [], [po ? b('scout-drop', 'danger-line', '버림') : null]).filter(Boolean)
      if (acts.length) box.appendChild(el('div', { class: 'q-acts' }, acts))
      if (!po) box.appendChild(el('p', { class: 'act-note', 'data-sc-why': 'po', text: '채택 · 버림은 ' + sendWhy(['po']) }))
    }
    const last = evs[evs.length - 1]
    const m = S.qMsg[x.id] || (last && /^(bad|rej)$/.test(evStatus(last)) ? { text: '「' + SCOUT_EV[last.kind] + '」 보낸 것을 받지 않았어요 — ' + last.result, bad: true } : null)
    if (m) box.appendChild(el('p', { class: 'act-msg' + (m.bad ? ' bad' : ''), role: 'status', text: m.text }))
    return box
  }
  function scoutAct(x, act) {
    const kind = act // (추가 조사 · 버림은 단추 이름표가 곧 종류)
    if (sendWhy(act === 'scout-deepen' ? ROLES : ['po'])) return
    if (kind === 'scout-deepen') {
      confirmBox({ title: '추가 조사 — ' + x.title, ok: '추가 조사 보내기', input: '더 알고 싶은 것(선택)',
        body: [el('b', { text: x.id }), ' — 조사 에이전트가 매시 정각에 이 항목을 더 깊이 조사해 블로그식 보고(무엇인가 · 어떻게 동작하나 · 다른 제품은 · 우리 제품에 넣는다면 · 위험 · 출처)를 써요. 다 쓰면 「보고 있음」이 돼요.'] })
        .then((r) => { if (r) sendScout(x.id, kind, r.text, '추가 조사') })
      return
    }
    if (isArch(x) && act === ARCH_ADOPT[0]) { // (v1.16) 아키텍처 — 개선(리팩토링) change 요청
      confirmBox({ title: ARCH_ADOPT[2] + ' — ' + x.title, ok: ARCH_ADOPT[2] + ' 보내기', input: '덧붙일 말(선택)',
        body: [el('b', { text: x.id }), ' — 이 위반을 고치는 개선(리팩토링) change 요청으로 넘겨요. 저장소는 위반이 있는 곳, 유형은 「개선」이에요. 같은 위반을 앞서 고친 change 가 있으면 그 change 에 이어져요(같은 이슈 — 재작업으로 셈). 만들면 「change 만듦」이 돼요.'] })
        .then((r) => { if (r) sendScout(x.id, 'scout-adopt', ARCH_ADOPT[1] + (r.text ? '\n' + r.text : ''), ARCH_ADOPT[2], act) })
      return
    }
    const ad = SCOUT_ADOPT.find((a) => a[0] === act)
    if (ad) {
      confirmBox({ title: ad[2] + ' — ' + x.title, ok: ad[2] + ' 보내기', input: '덧붙일 말(선택)',
        body: [el('b', { text: x.id }), ad[1] === 'as=demo'
          ? ' — 지금 기능만으로 따라 할 수 있는 데모 · 예제를 만드는 새 요청으로 넘겨요(요청 글 머리에 「데모 · 예제 만들기」). 작업자(오케스트레이터)가 change 를 만들어 데모 · 예제를 만들어요. 만들면 「change 만듦」이 되고 그 change 로 이어져요.'
          : ' — 이 항목을 새 기능 요청(change)으로 넘겨요. 작업자(오케스트레이터)가 내용을 보고 저장소를 정해 change 를 만들고 구현해요. 만들면 「change 만듦」이 되고 그 change 로 이어져요.'] })
        .then((r) => { if (r) sendScout(x.id, 'scout-adopt', ad[1] + (r.text ? '\n' + r.text : ''), ad[2], act) })
      return
    }
    const box = el('fieldset', { class: 'sc-reasons', 'data-sc-reasons': '1' }, [el('legend', { text: '버리는 까닭' })].concat(SCOUT_DROP.map((o) =>
      el('label', { class: 'sc-reason' }, [el('input', { type: 'radio', name: 'scReason', value: o[0], 'data-sc-reason': o[0] }), o[1]]))))
    const picked = () => { const n = box.querySelector('input[name="scReason"]:checked'); return n ? n.value : '' }
    confirmBox({ title: '버림 — ' + x.title, ok: '버리기', danger: true, input: '메모(선택)', extra: box, valid: () => !!picked(), need: '까닭을 골라야 보낼 수 있어요.',
      body: [el('b', { text: x.id }), isArch(x) ? ' — 조사 에이전트가 이 위반을 다시 올리지 않아요(지문 장부에 까닭과 함께 남고, 주간 보고에는 「버림」으로 보여요).'
        : ' — 조사 에이전트가 이 항목을 다시 제안하지 않아요(본 것 장부에 까닭과 함께 남아요).'] })
      .then((r) => { if (r && picked()) sendScout(x.id, kind, 'reason=' + picked() + (r.text ? '\n' + r.text : ''), '버림') })
  }
  // (조사 요청) 칸 머리의 단추 · 마지막 조사 요청의 처리 줄(처리 중 · 받음 · 실패 — 하루 안의 것만)
  const scoutReqWhy = () => (!scoutOn() ? '약속 1.14 시트에서만 조사 요청을 보낼 수 있어요.' : sendWhy(ROLES))
  function fillScoutReq() {
    const box = $('scoutReq')
    if (!box) return
    clear(box)
    const why = scoutReqWhy()
    if (why) box.appendChild(el('p', { class: 'act-note', 'data-sc-req-why': whyTag(), text: '조사 요청 — ' + why }))
    else box.appendChild(el('button', { type: 'button', class: 'btn sm primary', 'data-sc-req': '1', disabled: NR.open && NR.scout, title: '글 · 링크 · 파일을 주면 조사 에이전트가 바로 조사해 블로그식 보고를 써요',
      onclick: (e) => openScoutReq(e.currentTarget) }, [svgIcon('M12 5v14M5 12h14'), '조사 요청']))
    const last = eventsOf(SCOUT_REQ_KEY).filter((e) => e.kind === 'scout-request').pop()
    if (!last) return
    const st = evStatus(last)
    if (st === 'pending') { box.appendChild(el('p', { class: 'act-note', 'data-sc-req-pending': '1', text: '처리 중 · 조사 요청 — 수집기가 1분 안에 받아 조사 에이전트를 바로 깨워요.' })); return }
    if (Date.now() - ((isFinite(last.doneAt) ? last.doneAt : last.at) || 0) > EV_SHOW_MS) return
    const m = /R-\d{4}-\d{2,3}/.exec(last.result || ''), it = m ? (S.scout || []).find((x) => x.id === m[0]) : null
    box.appendChild(el('p', { class: 'act-msg' + (/^(bad|rej)$/.test(st) ? ' bad' : ''), role: 'status', 'data-sc-req-last': st }, ['조사 요청 · ' + last.result,
      it ? [' ', el('button', { type: 'button', class: 'pill key on', 'data-sc-goto': it.id, title: '눌러서 그 항목 보기', onclick: () => showScout(it.id) }, it.id)] : null]))
  }
  function showScout(id) {
    const it = (S.scout || []).find((x) => x.id === id)
    if (!it) return
    if (S.scoutKind && S.scoutKind !== it.kind) S.scoutKind = ''
    const stF = (SCOUT_STATES.find((x) => x[0] === S.scoutState) || SCOUT_STATES[0])[2]
    if (!stF(it)) S.scoutState = 'all'
    setSpace('scout')
    renderScout()
    const n = document.querySelector('#scoutList .q-card.sc[data-scout="' + CSS.escape(id) + '"]')
    if (n) { try { n.scrollIntoView({ block: 'center' }) } catch (e) { /* 없음 */ } n.classList.add('flash') }
  }
  // 새 요청 서랍을 조사 요청으로 연다 — 연구 요청과 같은 길(저장소 · 종류 · 음성 · 계획 먼저는 숨김 · 글 · 파일 · 링크만 · 쓰던 새 요청은 닫을 때 돌려놓음)
  function ensureScoutDrawer() {
    if (document.querySelector('.nr-drawer .nr-sc-only')) return
    $('nrTitle').appendChild(el('span', { class: 'nr-sc-only' }, ['조사 요청', el('span', { class: 'sub', text: '글 · 링크 · 파일을 주면 조사 에이전트가 바로 조사해 블로그식 보고를 써요' })]))
    $('nrText').before(el('span', { class: 'nr-sc-only' }, ['조사할 것 ', el('em', { text: '(글 · 링크 · 파일 가운데 하나만 있어도 돼요 — 그대로 조사 에이전트에게 전해져요)' })]))
  }
  function openScoutReq(opener) {
    if (scoutReqWhy() || NR.open) return
    ensureScoutDrawer()
    NR.stash = { text: $('nrText').value, links: $('nrLinks').value, files: NR.files, voice: NR.voice }
    const d = NR.rsDraft[SCOUT_REQ_DRAFT] || {}
    NR.research = SCOUT_REQ_DRAFT
    NR.scout = true
    NR.files = d.files || []
    NR.voice = null
    $('nrText').value = d.text || ''
    $('nrLinks').value = d.links || ''
    $('nrText').placeholder = SCOUT_REQ_PH
    document.querySelector('.nr-drawer').classList.add('nr-research', 'nr-scout')
    S.touched = NR.open = true
    pushLayer('new', () => closeNew(true)) // (뒤로 가기 = 닫기)
    NR.opener = opener || null
    $('toast').hidden = true
    renderNrFiles()
    nrMsg('')
    $('newDrawer').hidden = false
    document.body.style.overflow = 'hidden'
    fillNewFoot()
    setTimeout(() => { $('nrText').focus() }, 30)
  }
  function leaveScoutReq() {
    if (!NR.scout) return
    NR.scout = false
    document.querySelector('.nr-drawer').classList.remove('nr-scout')
  }
  // 채택 갈래 — 처리 칸의 마지막 「채택 · <시각> · <이름> · <새 기능|데모 · 예제>[ · <메모>]」 줄에서
  function adoptAs(x) {
    const ln = x.history.filter((h) => /^채택 · /.test(h)).pop() || ''
    return / · 데모 · 예제( · |$)/.test(ln) ? 'demo' : / · 새 기능( · |$)/.test(ln) ? 'change' : / · 개선( · |$)/.test(ln) ? 'improve' : '' // (v1.16 아키텍처 — 개선)
  }
  // 받은 사건 한 줄(승인 요청 · 질문의 sendQ 와 같은 길 — 처리 중은 받은 사건으로 정한다)
  function sendScout(key, kind, text, label, act) {
    if (S.sending[key] || !canSend()) return
    S.sending[key] = act || kind // 누른 단추(채택 두 갈래를 가른다)
    S.qMsg[key] = null
    renderScout(); refreshFlow()
    Promise.resolve().then(() => SRC.send({ key, kind, text: text || '' })).then((r) => {
      const row = (r && r.row) || []
      S.localEv.push({ local: true, at: parseTime(row[0]) || Date.now(), atText: str(row[0]), who: str(row[1]) || meEmail(), key, kind, text: text || '', doneAt: NaN, result: '', sentAt: Date.now() })
      S.write = true
      S.me = S.me || (SRC.me && SRC.me())
      S.qMsg[key] = { text: '「' + label + '」 보냈어요 — 수집기가 1분 안에 받아요.' }
    }, (err) => {
      if (err && err.code === 'forbidden') S.write = false
      S.qMsg[key] = { text: '보내지 못했어요 — ' + ((err && err.message) || err), bad: true }
    }).then(() => {
      delete S.sending[key]
      renderScout(); refreshFlow()
      if (S.localEv.some((e) => e.key === key)) setTimeout(load, 300)
    })
  }

  /* ── (v1.20) 요청 — 시트 「요청」 탭(요청 장부: 대시보드 · 채팅 · 음성으로 받은 요청과 그 요청으로 만든 change, docs/CONTRACT.md 「요청 장부」) ──
     수집기가 비춘 칸 값을 그대로 보인다(화면은 뜻을 읽지 않음). 받은 곳 갈래로 거르고, change key 를 누르면 그 change 자세히 보기,
     질문으로 접수된 요청은 그 질문 카드로 간다. 보내는 단추는 없다(새 요청은 머리의 「새 요청」). 약속 1.20 시트에서만 칸이 보인다. */
  const REQ_COLS = ['번호', '받은 때', '받은 곳', '요청자', '요청', 'change', '결과']
  const REQ_VIAS = ['대시보드', '채팅', '음성', '조사', '그 밖']
  const REQ_VIA_CLS = { 대시보드: 'v-dash', 채팅: 'v-chat', 음성: 'v-voice', 조사: 'v-scout', '그 밖': 'v-other' }
  const REQ_PAGE = 60, REQ_CLIP = 280
  Object.assign(S, { reqs: null, reqVia: '', reqShow: REQ_PAGE, reqOpen: {} })
  const reqOn = () => S.reqs != null && contractAtLeast('1.20')
  const reqViaOf = (place) => { const h = str(place).split(' · ')[0]; return REQ_VIAS.includes(h) ? h : '그 밖' }
  function normReq(g, i) {
    const text = multi(g['요청']), place = str(g['받은 곳']), keys = multi(g.change).split('\n').map(str).filter(Boolean)
    if (!text && !keys.length && !place) return null
    return { id: str(g['번호']), at: parseTime(g['받은 때']), atText: str(g['받은 때']), place, via: reqViaOf(place), by: str(g['요청자']), text, keys,
      result: multi(g['결과']), n: i || 0 }
  }
  // 줄 상태 — made(change 를 만듦) · qa(질문 · 단순 작업으로 접수) · wait(접수 — 만드는 중) · bad(실패 · 거절)
  function reqState(r) {
    if (r.keys.length) return 'made'
    if (QA_MADE.test(r.result)) return 'qa'
    if (REQ_DROPPED.test(r.result)) return 'dropped' // (v1.40)
    if (/^(실패|거절|모르는)/.test(r.result)) return 'bad'
    return 'wait'
  }
  const reqUid = (r) => r.id || ('#' + r.atText + '|' + r.n)
  function ensureReqDom() {
    if ($('reqView')) return
    const tabs = document.querySelector('#spaces .sp-tabs')
    const tab = el('button', { type: 'button', class: 'sp', role: 'tab', id: 'spTab-requests', 'data-space': 'requests', 'aria-selected': 'false', 'aria-controls': 'reqView', tabindex: '-1' }, [
      svgIcon('M4 5h16v11H8l-4 4zM8 9h8M8 12h5'), '요청 ', el('span', { class: 'sp-n num', id: 'spN-requests' })])
    tabs.insertBefore(tab, $('spTab-changes').nextSibling)
    const view = el('section', { class: 'qv', id: 'reqView', 'aria-labelledby': 'reqTitle', role: 'tabpanel', hidden: true }, [
      el('div', { class: 'qv-head' }, [el('h2', { id: 'reqTitle', text: '요청' }), el('span', { class: 'kb-count num', id: 'reqCount', title: '보이는 요청 수', text: '0' }),
        el('span', { class: 'faint small', text: '대시보드 「새 요청」 · 채팅 · 음성으로 맡긴 요청과 그 요청으로 만든 change — 작업자가 change 를 만들면 저절로 남아요(시트 「요청」 탭)' })]),
      el('div', { class: 'lv-chips', id: 'reqVias', role: 'group', 'aria-label': '받은 곳으로 거르기' }),
      el('ul', { class: 'q-list', id: 'reqList' }),
      el('div', { class: 'rq-more-wrap' }, [el('button', { type: 'button', class: 'btn sm', id: 'reqMore', hidden: true, onclick: () => { S.reqShow += REQ_PAGE; renderReqLedger() } }, '더 보기')]),
    ])
    $('asksView').before(view)
    $('reqVias').addEventListener('click', (e) => { const b = e.target.closest('button[data-rq-via]'); if (!b) return; const v = b.getAttribute('data-rq-via'); S.reqVia = S.reqVia === v ? '' : v; S.reqShow = REQ_PAGE; renderReqLedger() })
  }
  function applyReqs(list) {
    S.reqs = list || null
    const on = reqOn()
    if (on) ensureReqDom()
    if ($('spTab-requests')) $('spTab-requests').hidden = !on
    $('spaces').hidden = !(S.queuesOn || scoutOn() || on || csOn() || ATLAS.on() || RULES.on())
    if (!on && S.space === 'requests') setSpace('changes')
    renderReqLedger()
  }
  function reqCard(r) {
    const st = reqState(r), uid = reqUid(r), open = !!S.reqOpen[uid], long = r.text.length > REQ_CLIP
    const qa = st === 'qa' ? QA_MADE.exec(r.result) : null
    const head = r.place.split(' · ')
    return el('li', { class: 'q-card rqx', 'data-rq': uid, 'data-via': r.via, 'data-state': st }, [
      el('div', { class: 'q-top' }, [
        el('span', { class: 'pill rq-via ' + (REQ_VIA_CLS[r.via] || 'v-other'), 'data-rq-place': r.place, title: '받은 곳 — ' + r.place, text: r.via === '그 밖' ? cut(r.place || '그 밖', 24) : head[0] }),
        head.length > 1 && r.via !== '그 밖' ? el('span', { class: 'q-id mono', text: head.slice(1).join(' · ') }) : null,
        r.id && !(r.via === '음성' && r.place.indexOf(r.id) >= 0) ? el('span', { class: 'q-id mono', 'data-rq-id': r.id, title: '요청 번호', text: r.id }) : null,
        el('span', { class: 'q-when', title: '받은 때 ' + fmtFull(r.at), 'data-t': isFinite(r.at) ? r.at : null }, rel(r.at)),
        r.by ? el('span', { class: 'q-from', 'data-rq-by': r.by, text: '· ' + r.by }) : null,
      ]),
      el('p', { class: 'q-text rqx-text', 'data-rq-text': '1', text: long && !open ? r.text.slice(0, REQ_CLIP - 1) + '…' : (r.text || '(글 없음)') }),
      long ? el('button', { type: 'button', class: 'rq-toggle', 'data-rq-toggle': '1', 'aria-expanded': String(open), onclick: () => { S.reqOpen[uid] = !open; renderReqLedger() } }, open ? '접기' : '전체 보기') : null,
      st === 'made' ? el('div', { class: 'rq-made' }, [el('span', { class: 'rq-lead', text: r.keys.length > 1 ? '만든 change ' + r.keys.length + '개' : '만든 change' })].concat(r.keys.map((k) => {
        const c = findChange(k)
        return el('span', { class: 'rq-key' }, [c ? el('button', { type: 'button', class: 'pill key on', 'data-rq-key': k, title: c.title || k, onclick: (e) => openDetail(k, e.currentTarget) }, k)
          : el('span', { class: 'pill key', 'data-rq-key': k, title: '보드에서 빠진 change(끝난 지 30일이 지났거나 아직 수집 전)', text: k }),
        el('span', { class: 'faint small rq-stage', 'data-rq-stage': c ? c.stage : '', text: c ? c.stage : '보드에 없음' })])
      })))
        : el('p', { class: 'rq-result' }, [el('span', { class: 'pill ' + (st === 'bad' ? 'bad' : st === 'qa' ? 'plan' : st === 'dropped' ? '' : 'wait'), 'data-rq-state': st,
          text: st === 'bad' ? '만들지 않음' : st === 'dropped' ? '버림' : st === 'qa' ? qa[1] : '접수 — change 만드는 중' }), ' ',
        qa ? el('button', { type: 'button', class: 'pill key on', 'data-rq-qa': qa[2], onclick: () => showQa(qa[2]) }, qa[2])
          : el('span', { class: 'faint small', text: r.result })]),
    ])
  }
  function renderReqLedger() {
    if (!$('reqView')) return
    const on = reqOn()
    $('spTab-requests').hidden = !on
    if (!on) return
    const all = S.reqs || []
    const wait = all.filter((r) => reqState(r) === 'wait').length
    spN('requests', wait, false)
    if (S.space === 'requests') { // 칸 단추 줄이 휴대폰에서 넘치면 고른 칸이 보이게 — 가로로만 민다
      const t = $('spTab-requests'), bar = t.parentNode, tr = t.getBoundingClientRect(), br = bar.getBoundingClientRect()
      if (tr.right > br.right) bar.scrollLeft += tr.right - br.right + 6
      else if (tr.left < br.left) bar.scrollLeft -= br.left - tr.left + 6
    }
    const vias = clear($('reqVias')), keep = vias.scrollLeft
    const opts = [['', '전체', all.length]].concat(REQ_VIAS.map((v) => [v, v, all.filter((r) => r.via === v).length]).filter((o) => o[2] || o[0] === S.reqVia))
    opts.forEach((o) => vias.appendChild(el('button', { type: 'button', class: 'lv-chip', 'aria-pressed': String(S.reqVia === o[0]), 'data-rq-via': o[0] },
      [o[0] ? el('i', { class: 'dot rq-dot ' + REQ_VIA_CLS[o[0]] }) : null, o[1] + ' ', el('b', { class: 'num', text: String(o[2]) })])))
    vias.scrollLeft = keep
    const shown = all.filter((r) => !S.reqVia || r.via === S.reqVia) // (줄 순서는 수집기가 정한 그대로 — 받은 때 늦은 것부터)
    $('reqCount').textContent = String(shown.length)
    const ul = clear($('reqList'))
    if (!shown.length) {
      ul.appendChild(el('li', { class: 'q-empty', 'data-rq-empty': '1', text: !all.length
        ? '아직 요청이 없어요 — 「새 요청」 · 채팅 · 음성으로 맡기면 작업자가 change 를 만들 때 여기에 쌓여요.' : '이 받은 곳에서 온 요청이 없어요.' }))
    }
    shown.slice(0, S.reqShow).forEach((r) => ul.appendChild(reqCard(r)))
    const more = $('reqMore'), rest = shown.length - Math.min(shown.length, S.reqShow)
    more.hidden = rest <= 0
    more.textContent = '더 보기(' + rest + '개 더)'
  }

  /* ── (CS) 「현장 · CS」 메뉴 — 사이트 · 지원이력(이슈) 칸반 · 목록 · 위키 블로그 · 이슈 올리기(접수함) · 질문 칸 ──
     `cs` 역할 = 쓰기(접수함 · 질문 · `_inbox` 새 줄만), `sales` 역할 = 읽기 전용(쓰기 단추 없음). 메뉴 가림은 편의일 뿐이고 접근 통제는 구글 공유 권한이다:
     CS 시트 · 위키 폴더는 사용자 본인 토큰으로 직접 읽는다(서버 · 프록시 없음). 시트 · 위키 글은 모두 글자로(HTML 로 실행하지 않음). */
  const CS_STATUS = ['접수', '처리중', '해결', '보류']
  const CS_DESC = { 접수: '올라왔고 CS 가 아직 안 봤어요', 처리중: 'CS 담당이 처리하는 중', 해결: '처리가 끝났어요', 보류: '기다리는 중 · 나중에' }
  const CS_COLOR = { 접수: 'var(--blue)', 처리중: 'var(--warn)', 해결: 'var(--green)', 보류: 'var(--gray-bar)' }
  const CS_VIEWS = [['board', '칸반'], ['maintenance', '유지보수'], ['list', '목록'], ['wiki', '위키'], ['ask', '질문']]
  const CS_HEARTBEAT = '폴러 마지막 시각', CS_STALE_MS = 5 * 60000
  S.cs = { view: 'board', site: '', q: '', data: null, denied: null, err: '', wiki: { list: null, path: '', text: '', err: '', need: false, loading: false, sel: '', scope: '', roots: '' }, msg: '', busy: false, open: {} }
  const csSrc = () => (SRC && SRC.cs && SRC.cs.enabled ? SRC.cs : null)
  // 「역할」 탭 F(sales) · G(cs) 열 — 공장 안 역할(C~E)과 따로 읽는다(이 메뉴만 열어 주고 공장의 승인 · 사건 쓰기 권한은 주지 않는다)
  function parseDomainRoles(rows) {
    if (!Array.isArray(rows)) return null
    const out = {}
    rows.forEach((r) => {
      r = Array.isArray(r) ? r : []
      const email = str(r[0]).toLowerCase()
      if (email.indexOf('@') < 0) return
      const sales = checkedCell(r[5]), cs = checkedCell(r[6])
      if (!sales && !cs) return
      const p = out[email] || (out[email] = { sales: false, cs: false, name: '' })
      p.sales = p.sales || sales; p.cs = p.cs || cs
      p.name = p.name || str(r[1]).replace(/\s+/g, ' ')
    })
    return out
  }
  // 「역할」 탭이 없거나 비었으면 cs · sales 는 아무에게도 주지 않는다(메뉴 · 드라이브 동의가 닫힌다)
  function csMine() { const p = S.domainRoles && S.domainRoles[meEmail()]; return p || null }
  const csName = () => (csMine() && csMine().name) || whoName(meEmail()) // 접수자 이름 — 「역할」 탭 이름, 없으면 계정의 @ 앞
  const csOn = () => !!(csSrc() && csMine() && (csMine().cs || csMine().sales))
  const csWrite = () => !!(csMine() && csMine().cs)
  const CS_COLS = {
    sites: ['사이트ID', '고객ID', '사이트명', '제품', '설치 판', '상태'],
    support: ['지원ID', '사이트ID', '날짜', '증상', '원인', '조치', '올리기 전 판', '올린 판', '남은 위험', '출처', '상태', '접수자', '처리상태', '이슈ID'],
    intake: ['접수시각', '사이트ID', '날짜', '증상', '원인', '조치', '판', '남은 위험', '접수자', '출처', '지문', '처리', '처리 메모', '이슈ID'],
    questions: ['질문ID', '시각', '출처', '접수자', '등급', '질문', '확인', '마감', '상태', '답', '근거', '처리 시각'],
    customers: ['고객ID', '고객명', '업종', '지역', '담당 영업'], // 「고객거울」 탭(없거나 비면 고객 이름 없이 ID 만)
  }
  const CS_WIKI_ROOT = '위키 폴더 ' // 「설정」 탭 항목 = 이 말 + 위키 경로 접두(끝 `/` 포함), 값 = 드라이브 폴더 ID
  function csNorm(raw) {
    const t = (k) => tabRows(raw[k] || [], CS_COLS[k])
    const settings = Array.isArray(raw.settings) ? raw.settings : []
    const intake = t('intake')
    return {
      sites: t('sites').filter((s) => /^ST-\d{4}$/.test(s['사이트ID'])),
      support: t('support').filter((r) => /^SP-\d{4}$/.test(r['지원ID']) && r['상태'] !== '취소됨').map((r) => ({ ...r, 처리상태: CS_STATUS.includes(r['처리상태']) ? r['처리상태'] : '접수' })),
      intake: intake.filter(r => (r.사이트ID || r.증상) && !/^(?:MAINT1|SITE1):/.test(r.조치)),
      registrations: intake.filter(r => r.조치.startsWith('SITE1:')),
      maintenance: intake.filter((r) => r['조치'].startsWith('MAINT1:')),
      questions: t('questions').filter((r) => r['질문ID']),
      customers: t('customers').map((c) => ({ ...c, 고객ID: str(c['고객ID']), 고객명: str(c['고객명']) })).filter((c) => c['고객ID']),
      settings,
      beat: parseTime((settings.find((x) => str(x[0]) === CS_HEARTBEAT) || [])[1]),
    }
  }
  // 「설정」 탭의 `위키 폴더 <접두>` 줄 → [{ prefix, id }] — 위키 목록이 루트에서 못 내려가는 고객사 전용 폴더를 따로 걷는다(sheets.js wikiList)
  function csWikiRoots(d) {
    return ((d && d.settings) || []).map((x) => [str(x && x[0]), str(x && x[1])])
      .filter((x) => x[0].indexOf(CS_WIKI_ROOT) === 0 && x[1]).map((x) => ({ prefix: x[0].slice(CS_WIKI_ROOT.length).trim(), id: x[1] }))
      .filter((x) => x.prefix.endsWith('/'))
  }
  const csSiteName = (id) => { const s = (S.cs.data ? S.cs.data.sites : []).find((x) => x['사이트ID'] === id); return s ? s['사이트명'] : '' }
  const csCustName = (id) => { const c = (S.cs.data ? S.cs.data.customers : []).find((x) => x['고객ID'] === id); return c ? c['고객명'] : '' }
  const csCustLabel = (id) => id + (csCustName(id) ? ' ' + csCustName(id) : '')
  const csUid = () => { const d = new Date(Date.now() + 9 * 3600000), p = (n) => (n < 10 ? '0' : '') + n; return p(d.getUTCMonth() + 1) + p(d.getUTCDate()) + p(d.getUTCHours()) + p(d.getUTCMinutes()) + p(d.getUTCSeconds()) }
  const csNow = () => { const d = new Date(Date.now() + 9 * 3600000), p = (n) => (n < 10 ? '0' : '') + n; return d.getUTCFullYear() + '-' + p(d.getUTCMonth() + 1) + '-' + p(d.getUTCDate()) + 'T' + p(d.getUTCHours()) + ':' + p(d.getUTCMinutes()) + ':' + p(d.getUTCSeconds()) + '+09:00' }
  const csSay = (m) => { S.cs.msg = m || ''; const n = $('csMsg'); if (n) { n.textContent = S.cs.msg; n.hidden = !S.cs.msg } }
  function ensureCsDom() {
    if ($('csView')) return
    putTab(el('button', { type: 'button', class: 'sp', role: 'tab', id: 'spTab-cs', 'data-space': 'cs', 'aria-selected': 'false', 'aria-controls': 'csView', tabindex: '-1' },
      [svgIcon('M3 21h18M5 21V8l7-4 7 4v13M9 21v-6h6v6'), '현장 · CS ', el('span', { class: 'sp-n num', id: 'spN-cs' })]))
    const seg = el('div', { class: 'seg', role: 'radiogroup', 'aria-label': 'CS 보기', id: 'csSeg' }, CS_VIEWS.map((v) => el('button', { type: 'button', role: 'radio', 'data-cs-view': v[0], 'aria-checked': 'false' }, v[1])))
    seg.addEventListener('click', (e) => { const b = e.target.closest('button[data-cs-view]'); if (!b) return; S.cs.caseId = ''; S.cs.view = b.getAttribute('data-cs-view'); csSay(''); renderCs(); if (S.cs.view === 'wiki') csWikiLoad() })
    const view = el('section', { class: 'qv cs', id: 'csView', 'aria-labelledby': 'csTitle', role: 'tabpanel', hidden: true }, [
      el('div', { class: 'qv-head' }, [el('h2', { id: 'csTitle', text: '현장 · CS' }), el('span', { class: 'kb-count num', id: 'csCount', title: '처리 중인 이슈 수', text: '0' }),
        el('span', { class: 'faint small', id: 'csHint' })]),
      el('div', { class: 'cs-bar' }, [seg,
        el('label', { class: 'sel', id: 'csSiteWrap' }, [el('span', { text: '사이트' }), el('select', { id: 'csSite', 'aria-label': '사이트' }, [el('option', { value: '', text: '모두' })])]),
        mcButton('사이트 추가', () => openSiteDialog(), 'csSiteAdd'),
        el('label', { class: 'search', id: 'csSearchWrap' }, [svgIcon('M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-4.2-4.2'),
          el('input', { id: 'csQuery', type: 'search', autocomplete: 'off', placeholder: '증상 · 조치 · 번호로 찾기', 'aria-label': 'CS 찾기' })]),
        el('button', { type: 'button', class: 'btn sm', id: 'csRefresh', title: 'CS 시트 다시 읽기', onclick: () => csLoad(true) }, '새로 읽기')]),
      el('p', { class: 'cs-msg', id: 'csMsg', role: 'status', hidden: true }),
      el('div', { id: 'csBody' }),
    ])
    $('asksView').before(view)
    $('csSite').addEventListener('change', (e) => { S.cs.site = e.target.value; S.cs.caseId = ''; renderCs() })
    $('csQuery').addEventListener('input', (e) => { S.cs.q = e.target.value; S.cs.caseId = ''; renderCs() })
  }
  function applyCs() {
    const on = csOn()
    if (on) ensureCsDom()
    if ($('spTab-cs')) $('spTab-cs').hidden = !on
    $('spaces').hidden = !(S.queuesOn || scoutOn() || reqOn() || on || ATLAS.on() || RULES.on())
    if (!on && S.space === 'cs') { setSpace('changes'); return }
    if (!on) return
    if (S.cs.data == null && !S.cs.loading && S.space === 'cs') csLoad()
    renderCs()
  }
  function csLoad(manual) {
    const src = csSrc()
    if (!src || !csOn() || S.cs.loading) return
    S.cs.loading = true
    Promise.resolve().then(() => src.read()).then((raw) => {
      S.cs.loading = false; S.cs.denied = null; S.cs.err = ''
      S.cs.data = csNorm(raw || {})
      S.cs.read = Date.now()
      const w = S.cs.wiki // 「설정」 탭의 위키 폴더 줄이 바뀌었으면 위키 목록을 다시 걷는다(다음에 위키를 그릴 때)
      if (w.list && !w.loading && JSON.stringify(csWikiRoots(S.cs.data)) !== w.roots) w.list = null
      renderCs()
    }, (e) => {
      S.cs.loading = false
      if (e && e.code === 'no-access') S.cs.denied = e; else S.cs.err = (e && e.message) || '읽지 못했어요'
      renderCs()
    })
  }
  function csPoll() { if ((S.space === 'cs' || NR.mc?.waitingSite) && csOn() && !document.hidden && (!S.cs.read || Date.now() - S.cs.read > 55000)) csLoad() }
  function renderCs() {
    if (NR.mc) mcSites()
    if (!$('csView') || !csOn()) return
    const body = clear($('csBody')), d = S.cs.data
    if (S.space === 'cs') { const t = $('spTab-cs'), bar = t.parentNode, tr = t.getBoundingClientRect(), br = bar.getBoundingClientRect() // 휴대폰에서 칸 단추 줄이 넘치면 고른 칸이 보이게 — 가로로만 민다
      if (tr.right > br.right) bar.scrollLeft += tr.right - br.right + 6; else if (tr.left < br.left) bar.scrollLeft -= br.left - tr.left + 6 }
    $('csSeg').querySelectorAll('button').forEach((b) => b.setAttribute('aria-checked', String(b.getAttribute('data-cs-view') === S.cs.view)))
    const v = S.cs.view
    $('csSiteAdd').hidden = !siteAllowed() || !['board', 'maintenance'].includes(v)
    $('csSiteWrap').hidden = !d || v === 'wiki' || v === 'ask'
    $('csSearchWrap').hidden = v === 'ask' // 위키 보기에서는 글 경로 · 고객으로 찾는다(범위 거르기와 함께 걸림)
    $('csQuery').placeholder = v === 'wiki' ? '위키 글 · 고객으로 찾기' : '증상 · 조치 · 번호로 찾기'
    if (S.cs.denied) {
      body.appendChild(el('div', { class: 'cs-deny', 'data-cs': 'denied' }, [el('h3', { text: 'CS 시트를 볼 권한이 없어요' }),
        el('p', { text: '이 계정은 CS 시트를 공유받지 않았어요. 접근을 요청하면 CS 담당이 공유해 줘요(공유받기 전에는 아무것도 열리지 않아요).' }),
        el('a', { class: 'btn primary sm', href: csSrc().accessUrl(), target: '_blank', rel: 'noopener noreferrer' }, '접근 요청 열기'),
        el('button', { type: 'button', class: 'btn sm', onclick: () => csLoad(true) }, '다시 읽기')]))
      return
    }
    if (!d) { body.appendChild(el('p', { class: 'q-empty', text: S.cs.err || (S.cs.loading ? 'CS 시트를 읽는 중이에요…' : '아직 읽지 않았어요.') })); return }
    if (S.cs.err) body.appendChild(el('p', { class: 'cs-warn', text: 'CS 시트를 다시 읽지 못했어요 — ' + S.cs.err }))
    const sel = $('csSite')
    if (sel._sites !== d.sites || sel._mode !== v) {
      clear(sel).appendChild(el('option', { value: '', text: '모두' }))
      d.sites.filter(s => v !== 'maintenance' || siteReady(s)).forEach((s) => sel.appendChild(el('option', { value: s['사이트ID'], text: v === 'maintenance' ? s['사이트ID'] : s['사이트ID'] + ' · ' + (s['사이트명'] || '') })))
      sel._sites = d.sites; sel._mode = v; sel.value = S.cs.site
    }
    const open = v === 'maintenance' ? mcCases(d).filter(t => t.status !== '해결').length : d.support.filter((r) => r['처리상태'] === '접수' || r['처리상태'] === '처리중').length
    if (v === 'maintenance') $('csHint').textContent = csWrite() ? '현장 접수부터 본사 시험과 현장 확인까지 추적합니다. 고객 이름은 입력하지 마세요.' : '읽기 전용 · 유지보수 진행 상황과 처리 기록을 볼 수 있습니다.'
    else $('csHint').textContent = csWrite() ? '사이트와 지원이력을 확인하고 이슈와 질문을 올립니다.' : '읽기 전용 · 사이트, 지원이력, 위키를 볼 수 있습니다.'
    $('csCount').textContent = String(open)
    spN('cs', open, false)
    if (d.beat && Date.now() - d.beat > CS_STALE_MS) body.appendChild(el('p', { class: 'cs-warn', 'data-cs': 'stale', text: 'CS 오케스트레이터가 꺼져 있는 것 같아요(마지막 폴링 ' + rel(d.beat) + ') — 올린 것은 켜진 뒤에 처리돼요.' }))
    if (siteAllowed() && ['board','maintenance'].includes(v)) {
      const status = el('div')
      siteStatus(status, false); body.appendChild(status)
    }
    if (v === 'board') renderCsBoard(body, d)
    else if (v === 'maintenance') renderMaintenance(body, d)
    else if (v === 'list') renderCsList(body, d)
    else if (v === 'wiki') renderCsWiki(body)
    else renderCsAsk(body, d)
  }
  const csMatch = (r) => {
    if (S.cs.site && r['사이트ID'] !== S.cs.site) return false
    const q = S.cs.q.trim().toLowerCase()
    return !q || [r['지원ID'], r['사이트ID'], r['증상'], r['원인'], r['조치'], r['이슈ID'], r['접수자']].some((x) => String(x || '').toLowerCase().includes(q))
  }
  function csCard(r, pending) {
    const id = r['지원ID'] || '접수함', st = r['처리상태'] || '접수'
    const title = cut(String(r['증상'] || '(증상 없음)'), 90)
    const site = r['사이트ID'], det = [['원인', r['원인']], ['조치', r['조치']], ['남은 위험', r['남은 위험']]].filter((x) => str(x[1]))
    const key = (pending ? 'in:' : 'sp:') + (r['지원ID'] || r['지문'] || r['접수시각'])
    return el('article', { class: 'kc cs-card' + (pending ? ' pending' : ''), 'data-cs-card': r['지원ID'] || '', 'data-cs-state': pending ? '접수함' : st, style: '--st:' + (pending ? 'var(--axis)' : CS_COLOR[st]) }, [
      el('span', { class: 'kc-key mono' }, [id, r['이슈ID'] ? el('span', { class: 'pill key', 'data-cs-issue': r['이슈ID'], title: '영업 이슈 번호', text: r['이슈ID'] }) : null]),
      el('span', { class: 'kc-title', text: title }),
      el('span', { class: 'kc-meta' }, [
        site ? el('span', { class: 'mono', 'data-cs-site': site, title: csSiteName(site), text: site }) : null,
        csSiteName(site) ? el('span', { text: cut(csSiteName(site), 16) }) : null,
        r['날짜'] ? el('span', { text: r['날짜'] }) : null,
        (r['올리기 전 판'] || r['올린 판'] || r['판']) ? el('span', { class: 'mono', text: (r['올리기 전 판'] || r['판'] || '?') + (r['올린 판'] ? ' → ' + r['올린 판'] : '') }) : null,
        pending ? el('span', { class: 'pill draft', 'data-cs-pill': 'pending', title: '접수함에 올라왔고 CS 오케스트레이터가 아직 확인하지 않았어요', text: 'CS 확인 전' })
          : (r['상태'] === '현장등록' ? el('span', { class: 'pill draft', 'data-cs-pill': 'field', title: '현장에서 올린 기록 — 확정 전', text: '확정 전 현장 기록' }) : null),
        r['접수자'] ? el('span', { class: 'faint', text: r['접수자'] }) : null]),
      det.length ? el('details', { class: 'cs-det', 'data-cs-det': '1' }, [el('summary', { text: '자세히' })].concat(det.map((x) => el('p', {}, [el('b', { text: x[0] + ' ' }), String(x[1])])))) : null,
    ])
  }
  function renderCsBoard(body, d) {
    const rows = d.support.filter(csMatch)
    const pend = d.intake.filter((r) => !r['처리']).filter(csMatch)
    const wrap = el('div', { class: 'kb-wrap cs-kb' }, [])
    const kb = el('div', { class: 'kb', style: 'grid-template-columns: repeat(4, minmax(236px, 1fr))', role: 'list' })
    CS_STATUS.forEach((st) => {
      const list = rows.filter((r) => r['처리상태'] === st).sort((a, b) => (b['지원ID'] < a['지원ID'] ? -1 : 1))
      const cards = (st === '접수' ? pend.map((r) => csCard(r, true)) : []).concat(list.map((r) => csCard(r, false)))
      const n = list.length + (st === '접수' ? pend.length : 0)
      kb.appendChild(el('section', { class: 'kb-col' + (n ? '' : ' is-empty'), 'data-cs-col': st, role: 'listitem' }, [
        el('div', { class: 'kb-head' }, [el('i', { class: 'dot', style: 'background:' + CS_COLOR[st] }), el('h2', { text: st }), el('span', { class: 'kb-count num', text: String(n) })]),
        el('p', { class: 'kb-desc', text: CS_DESC[st] }),
        el('ul', { class: 'kb-cards' }, n ? cards.map((c) => el('li', {}, c)) : [el('li', { class: 'kb-empty', text: '없어요' })])]))
    })
    wrap.appendChild(kb)
    body.appendChild(wrap)
    const bad = d.intake.filter((r) => r['처리'] === '거절' || r['처리'] === '변경경고').filter(csMatch)
    if (bad.length) body.appendChild(el('details', { class: 'cs-bad', open: '' }, [el('summary', {}, ['접수함에서 옮기지 못한 것 ', el('b', { class: 'num', text: String(bad.length) })]),
      el('ul', { class: 'q-list' }, bad.map((r) => el('li', { class: 'q-card', 'data-cs-bad': r['처리'] }, [el('div', { class: 'q-top' }, [el('span', { class: 'pill bad', text: r['처리'] }), el('span', { class: 'q-id mono', text: r['사이트ID'] || '' }), el('span', { class: 'q-from', text: r['접수자'] || '' })]),
        el('p', { class: 'q-text', text: cut(String(r['증상'] || ''), 140) }), el('p', { class: 'faint small', text: r['처리 메모'] || '' })])))]))
    if (csWrite()) body.appendChild(csIntakeForm(d))
  }
  function renderCsList(body, d) {
    const rows = d.support.filter(csMatch).sort((a, b) => (b['날짜'] < a['날짜'] ? -1 : b['날짜'] > a['날짜'] ? 1 : b['지원ID'] < a['지원ID'] ? -1 : 1))
    const pend = d.intake.filter((r) => !r['처리']).filter(csMatch)
    const ul = el('ul', { class: 'cs-list' })
    pend.map((r) => csCard(r, true)).concat(rows.map((r) => csCard(r, false))).forEach((c) => ul.appendChild(el('li', {}, [c, ])))
    if (!ul.children.length) ul.appendChild(el('li', { class: 'q-empty', text: '이슈가 없어요.' }))
    body.appendChild(ul)
    if (csWrite()) body.appendChild(csIntakeForm(d))
  }
  // 접수함 한 줄 — 지문은 CS 오케스트레이터가 같은 방식으로 다시 계산해 맞춰 본다(공백을 접고 | 로 이은 글의 sha256 앞 16자리)
  async function csFingerprint(site, date, symptom, action) {
    const text = [site, date, symptom, action, ''].map((p) => String(p || '').split(/\s+/).filter(Boolean).join(' ')).join('|')
    const h = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text))
    return Array.from(new Uint8Array(h)).map((b) => b.toString(16).padStart(2, '0')).join('').slice(0, 16)
  }
  function csIntakeForm(d) {
    const f = {}
    const field = (k, label, node) => el('label', { class: 'cs-f' }, [el('span', { text: label }), (f[k] = node)])
    const input = (type, ph) => el('input', { type, placeholder: ph || '', autocomplete: 'off' })
    const today = csNow().slice(0, 10)
    f.site = el('select', { 'aria-label': '사이트' }, [el('option', { value: '', text: '사이트 고르기' })].concat(d.sites.map((s) => el('option', { value: s['사이트ID'], text: s['사이트ID'] + ' · ' + (s['사이트명'] || '') }))))
    f.date = input('date'); f.date.value = today
    f.symptom = el('textarea', { rows: '3', placeholder: '무슨 일이 있었나요(증상)', maxlength: '800' })
    f.cause = el('textarea', { rows: '2', placeholder: '원인(모르면 비워 두세요)', maxlength: '800' })
    f.action = el('textarea', { rows: '3', placeholder: '한 조치', maxlength: '800' })
    f.ver = input('text', '판(예: 4.2)'); f.risk = input('text', '남은 위험'); f.issue = input('text', 'IS-0123(영업 이슈가 있을 때만)')
    const btn = el('button', { type: 'button', class: 'btn primary', id: 'csIntakeSend' }, '이슈 올리기')
    const form = el('form', { class: 'cs-form', id: 'csIntake', 'data-cs-form': 'intake' }, [
      el('h3', { text: '이슈 올리기' }), el('p', { class: 'faint small', text: '접수함에 새 줄로 덧붙여요 — CS 오케스트레이터가 확인해 지원이력에 옮기고, 올린 뒤에는 고칠 수 없어요(정정은 새 줄로).' }),
      el('div', { class: 'cs-fgrid' }, [field('site', '사이트', f.site), field('date', '날짜', f.date)]),
      field('symptom', '증상', f.symptom), field('cause', '원인', f.cause), field('action', '조치', f.action),
      el('div', { class: 'cs-fgrid' }, [field('ver', '판', f.ver), field('risk', '남은 위험', f.risk)]), field('issue', '영업 이슈 번호(선택)', f.issue),
      el('div', { class: 'cs-fact' }, [btn])])
    form.addEventListener('submit', (e) => e.preventDefault())
    btn.addEventListener('click', async () => {
      if (S.cs.busy) return
      const site = f.site.value, symptom = f.symptom.value.trim(), action = f.action.value.trim(), issue = f.issue.value.trim()
      if (!site) { csSay('사이트를 골라 주세요.'); return }
      if (!symptom || !action) { csSay('증상과 조치를 적어 주세요.'); return }
      if (issue && !/^IS-\d{4,}$/.test(issue)) { csSay('영업 이슈 번호는 IS- 와 숫자 4자리 이상이에요(예: IS-0123). 없으면 비워 두세요.'); return }
      S.cs.busy = true; btn.disabled = true; csSay('보내는 중…')
      try {
        const date = f.date.value || today, fp = await csFingerprint(site, date, symptom, action)
        const row = [csNow(), site, date, symptom, f.cause.value.trim(), action, f.ver.value.trim(), f.risk.value.trim(), csName(), '원격', fp, '', '', issue]
        await csSrc().append('접수함', row)
        d.intake.push(Object.fromEntries(CS_COLS.intake.map((k, i) => [k, row[i]])))
        csSay('접수함에 올렸어요 — CS 가 확인하면 칸반의 「접수」 칸에서 지원이력으로 바뀌어요.')
        ;[f.symptom, f.cause, f.action, f.ver, f.risk, f.issue].forEach((n) => { n.value = '' })
        setTimeout(() => csLoad(true), 4000)
      } catch (e) { csSay('보내지 못했어요 — ' + ((e && e.message) || e)) } finally { S.cs.busy = false; btn.disabled = false; renderCs() }
    })
    return form
  }
  // 질문 칸 — 출처 「화면」 · 등급 「읽기」 · 확인 칸 비움. 답은 CS 오케스트레이터가 응답 칸에 써서 같은 칸에 보인다(이 화면에서는 고치지 않음)
  function renderCsAsk(body, d) {
    if (!csWrite()) { body.appendChild(el('p', { class: 'q-empty', 'data-cs': 'ask-ro', text: '질문 칸은 CS(현장) 역할만 쓸 수 있어요. 영업은 영업 비서에게 물어 주세요.' })); return }
    const me = csName()
    const ta = el('textarea', { rows: '3', placeholder: 'CS 에게 물어볼 것(예: ST-0003 판 올리기에서 걸리는 것)', maxlength: '1000', id: 'csAskText' })
    const btn = el('button', { type: 'button', class: 'btn primary', id: 'csAskSend' }, '질문 보내기')
    btn.addEventListener('click', async () => {
      const text = ta.value.trim()
      if (!text) { csSay('물어볼 것을 적어 주세요.'); return }
      if (S.cs.busy) return
      S.cs.busy = true; btn.disabled = true; csSay('보내는 중…')
      try {
        const dl = new Date(Date.now() + 9 * 3600000 + 120000).toISOString().slice(0, 19) + '+09:00'
        const row = ['Q-' + csUid(), csNow(), '화면', me, '읽기', text, '', dl]
        await csSrc().append('질문', row)
        d.questions.push(Object.fromEntries(CS_COLS.questions.map((k, i) => [k, row[i] || ''])))
        ta.value = ''; csSay('질문을 보냈어요 — CS 가 답하면 아래에 보여요.'); setTimeout(() => csLoad(true), 5000)
      } catch (e) { csSay('보내지 못했어요 — ' + ((e && e.message) || e)) } finally { S.cs.busy = false; btn.disabled = false; renderCs() }
    })
    body.appendChild(el('div', { class: 'cs-form', 'data-cs-form': 'ask' }, [el('h3', { text: '질문 칸' }), el('p', { class: 'faint small', text: '읽기 질문만 보내요(출처 「화면」 · 확인 칸 비움). 사례 등록은 이슈 올리기로 해요.' }), ta, el('div', { class: 'cs-fact' }, [btn])]))
    const mine = d.questions.filter((q) => q['접수자'] === me && q['출처'] === '화면').sort((a, b) => (b['질문ID'] < a['질문ID'] ? -1 : 1)).slice(0, 12)
    const ul = el('ul', { class: 'q-list cs-asks' })
    mine.forEach((q) => ul.appendChild(el('li', { class: 'q-card', 'data-cs-q': q['질문ID'], 'data-status': q['상태'] || '접수' }, [
      el('div', { class: 'q-top' }, [el('span', { class: 'q-id mono', text: q['질문ID'] }), el('span', { class: 'pill ' + (q['상태'] === '답함' ? 'good' : q['상태'] === '실패' ? 'bad' : 'wait'), text: q['상태'] || '접수' }),
        el('span', { class: 'q-when', text: q['마감'] === '만료' ? '시간 제한이 지났어요' : '' })]),
      el('p', { class: 'q-text', text: cut(q['질문'], 200) }),
      q['답'] ? mdBox(q['답'], 'md cs-answer') : null,
      q['근거'] ? el('p', { class: 'faint small', text: '근거 ' + String(q['근거']).split('\n').filter(Boolean).join(' · ') }) : null])))
    if (!mine.length) ul.appendChild(el('li', { class: 'q-empty', text: '보낸 질문이 아직 없어요.' }))
    body.appendChild(ul)
  }
  // ── 위키 블로그 ──
  function csFront(text) {
    const t = String(text).replace(/\r\n?/g, '\n')
    const m = /^---\n([\s\S]*?)\n---\n?/.exec(t)
    if (!m) return { front: {}, body: t }
    const front = {}
    m[1].split('\n').forEach((ln) => { const i = ln.indexOf(':'); if (i > 0 && !/^[\s-]/.test(ln)) front[ln.slice(0, i).trim()] = ln.slice(i + 1).trim().replace(/^\[|\]$/g, '').replace(/^(["'])(.*)\1$/, '$2') })
    return { front, body: t.slice(m[0].length) }
  }
  // (cs-customer-wiki-model) 위키 글의 범위 — 경로 꼴로만 정한다(글의 뜻은 읽지 않음):
  //   customers/<CU>/… = 고객사 전용(그 CU) · general/… = 일반 · 루트 index.md · map.md = 색인 · _inbox/… = 초안(확정 전) · 그 밖 = 범위 밖(옛 경로)
  function csWikiScope(p) {
    const seg = String(p || '').split('/')
    if (seg[0] === 'customers' && seg.length >= 3 && seg[1]) return { scope: 'customer', customer: seg[1], rest: seg.slice(2).join('/') }
    if (seg[0] === 'general' && seg.length >= 2) return { scope: 'general', customer: '', rest: seg.slice(1).join('/') }
    if (seg[0] === '_inbox' && seg.length >= 2) return { scope: 'inbox', customer: '', rest: seg.slice(1).join('/') }
    if (seg.length === 1 && (seg[0] === 'index.md' || seg[0] === 'map.md')) return { scope: 'index', customer: '', rest: seg[0] }
    return { scope: 'other', customer: '', rest: String(p || '') }
  }
  const CS_WSCOPE = { index: '색인', general: '일반', customer: '고객사 전용', other: '범위 밖(옛 경로)', inbox: '초안(확정 전)' }
  const CS_WORDER = { index: 0, general: 1, customer: 2, other: 3, inbox: 4 }
  const csScopeText = (s) => (s.scope === 'customer' ? '고객사 전용 · ' + csCustLabel(s.customer) : CS_WSCOPE[s.scope])
  const csScopeTip = (s) => ({ general: '일반 위키 — 모든 고객 · 사이트에 쓰는 제품 공통 지식', customer: '고객사 전용 — 이 고객과 CS 만 보는 기록', index: '위키 색인 — 일반 문서와 고객사 폴더 목록',
    inbox: '현장에서 보낸 초안 — CS 담당이 확인해 확정해요', other: '일반 · 고객사 폴더 밖의 글(옛 경로)' })[s.scope]
  function csScopeChip(s, short) { // short = 범위 말만(묶음 제목 — 고객 이름은 옆에 따로)
    return el('span', { class: 'pill cs-scope ' + s.scope, 'data-cs-wscope': s.scope, 'data-cs-wcustomer': s.customer || null, title: csScopeTip(s), text: short ? CS_WSCOPE[s.scope] : csScopeText(s) })
  }
  // 경로와 앞머리(scope · customer)가 어긋나면 그 까닭 한 줄(맞으면 빈 글) — 칸 값 비교만 한다
  function csScopeClash(s, front) {
    const fs = str(front.scope), fc = str(front.customer)
    if (s.scope === 'customer') {
      if (fs && fs !== 'customer') return '경로는 고객사 전용(customers/' + s.customer + '/)인데 앞머리 scope 는 ' + fs + ' 예요'
      if (fc && fc !== s.customer) return '경로는 customers/' + s.customer + '/ 인데 앞머리 customer 는 ' + fc + ' 예요'
    } else if (s.scope === 'general') {
      if (fs && fs !== 'general') return '경로는 일반(general/)인데 앞머리 scope 는 ' + fs + ' 예요'
      if (fc) return '경로는 일반(general/)인데 앞머리에 customer ' + fc + ' 가 있어요'
    }
    return ''
  }
  // 범위 · 고객 · 폴더 깊이 · 경로 순(색인 → 일반 → 고객사마다 → 범위 밖 → 초안)
  function csWikiSorted(list) {
    const cmp = (a, b) => (a < b ? -1 : a > b ? 1 : 0)
    return list.map((x) => ({ x, s: csWikiScope(x.path) })).sort((a, b) => (CS_WORDER[a.s.scope] - CS_WORDER[b.s.scope]) || cmp(a.s.customer, b.s.customer)
      || (a.s.rest.split('/').length - b.s.rest.split('/').length) || cmp(a.x.path, b.x.path))
  }
  // 범위 거르기 — '' = 전체, 'general' = 일반(+ 색인), 그 밖 = 그 고객사 전용 글만
  const csWikiIn = (s, scope) => !scope || (scope === 'general' ? s.scope === 'general' || s.scope === 'index' : s.scope === 'customer' && s.customer === scope)
  const csWikiHit = (d, q) => !q || d.x.path.toLowerCase().includes(q) || (d.s.scope === 'customer' && csCustLabel(d.s.customer).toLowerCase().includes(q))
  function csWikiFilter(v) {
    const w = S.cs.wiki
    w.scope = v
    // 열린 글이 거르기 밖이면 그 범위의 첫 글(고객사면 그 폴더 바로 아래 글 — customer.md · index.md)을 연다
    const docs = w.list ? csWikiSorted(w.list).filter((d) => csWikiIn(d.s, v)) : []
    if (docs.length && !docs.some((d) => d.x.path === w.sel)) { csWikiPick(docs[0].x.path); return }
    renderCs()
  }
  function csWikiLoad() {
    const src = csSrc(), w = S.cs.wiki
    if (!src || w.loading || w.list) return
    if (!src.wikiEnabled) { w.err = '위키 폴더가 설정되지 않았어요.'; renderCs(); return }
    if (!src.hasDriveRead()) { w.need = true; renderCs(); return }
    if (!S.cs.data) return // 「설정」 탭(위키 폴더 줄)을 읽은 뒤에 걷는다 — 다 읽으면 renderCsWiki 가 다시 부른다
    const roots = csWikiRoots(S.cs.data)
    w.loading = true; w.need = false; w.roots = JSON.stringify(roots)
    src.wikiList(roots).then((list) => { w.loading = false; w.list = list; w.err = ''
      csWikiPick(w.sel && list.some((x) => x.path === w.sel) ? w.sel : (list.find((x) => x.path === 'index.md') || list[0] || {}).path) },
      (e) => { w.loading = false; if (e && e.code === 'need-drive') w.need = true; else w.err = (e && e.message) || '위키를 읽지 못했어요'; renderCs() })
  }
  function csWikiPick(path) {
    const w = S.cs.wiki, src = csSrc(), item = w.list && w.list.find((x) => x.path === path)
    if (!item) { renderCs(); return }
    // 글 안 링크로 거르기 밖 글(예: 고객사 거르기에서 일반 절차)로 가면 목록에서도 고른 글이 보이게 거르기를 「전체」로 푼다
    if (w.scope && !csWikiIn(csWikiScope(path), w.scope)) w.scope = ''
    // 읽는 동안 글 상자 높이를 지켜 휴대폰에서 화면이 맨 위로 튀지 않게(녹화에서 찾음)
    const pg = document.querySelector('#csBody .cs-wpage'); w.keepH = pg ? pg.offsetHeight : 0
    w.sel = path; w.text = ''; w.err = ''; w.docLoading = true; renderCs()
    src.wikiRead(item.id).then((t) => { w.docLoading = false; w.text = t; renderCs() }, (e) => { w.docLoading = false; w.err = (e && e.message) || '글을 읽지 못했어요'; renderCs() })
  }
  function renderCsWiki(body) {
    const w = S.cs.wiki
    if (w.need || !csSrc().hasDriveRead()) {
      body.appendChild(el('div', { class: 'cs-deny', 'data-cs': 'need-drive' }, [el('h3', { text: '구글 드라이브 읽기 권한이 필요해요' }),
        el('p', { text: '위키 글(.md)을 읽으려면 구글 드라이브 읽기 권한을 한 번 허락해야 해요. 허락하지 않아도 사이트 · 이슈 보기는 그대로 써요.' }),
        el('button', { type: 'button', class: 'btn primary sm', id: 'csGrant', onclick: () => { csSrc().wikiGrant().then(() => { w.need = false; w.list = null; csWikiLoad() }, (e) => { w.err = (e && e.message) || ''; renderCs() }) } }, '권한 주기'),
        w.err ? el('p', { class: 'cs-warn', text: w.err }) : null]))
      return
    }
    if (w.err && !w.list) { body.appendChild(el('p', { class: 'cs-warn', text: w.err })); return }
    if (!w.list) { body.appendChild(el('p', { class: 'q-empty', text: '위키를 읽는 중이에요…' })); csWikiLoad(); return }
    const q = S.cs.q.trim().toLowerCase()
    const all = csWikiSorted(w.list)
    // 범위 거르기(전체 · 일반 · 고객사마다 — 이 계정이 볼 수 있는 고객사만). 고른 고객사가 목록에서 사라졌으면 전체로
    const custs = all.filter((d) => d.s.scope === 'customer').map((d) => d.s.customer).filter((c, i, a) => a.indexOf(c) === i)
    if (w.scope && w.scope !== 'general' && !custs.includes(w.scope)) w.scope = ''
    const chips = [['', '전체', all.length], ['general', '일반', all.filter((d) => csWikiIn(d.s, 'general')).length]]
      .concat(custs.map((c) => [c, '고객사 · ' + csCustLabel(c), all.filter((d) => csWikiIn(d.s, c)).length]))
    const bar = el('div', { class: 'lv-chips cs-wfilter', role: 'group', 'aria-label': '위키 범위 거르기' }, chips.map((c) => el('button', { type: 'button', class: 'lv-chip',
      'data-wiki-filter': c[0] || 'all', 'data-wiki-scope': c[0] === '' ? null : c[0] === 'general' ? 'general' : 'customer', 'data-wiki-customer': c[0] && c[0] !== 'general' ? c[0] : null,
      'aria-pressed': String(w.scope === c[0]), onclick: () => csWikiFilter(c[0]) }, [c[1] + ' ', el('b', { class: 'num', text: String(c[2]) })])))
    const docs = all.filter((d) => csWikiIn(d.s, w.scope) && csWikiHit(d, q))
    const gkey = (s) => (s.scope === 'customer' ? 'customer:' + s.customer : s.scope)
    // 휴대폰: 선택 상자(묶음 = optgroup) · 넓은 화면: 묶음 제목(범위 칩) 아래 글
    const sel = el('select', { class: 'cs-wsel', 'aria-label': '위키 글 고르기' })
    if (!docs.some((d) => d.x.path === w.sel)) sel.appendChild(el('option', { value: '', text: docs.length ? '글 고르기(' + docs.length + '개)' : '맞는 글이 없어요' }))
    const tree = el('nav', { class: 'cs-wtree', 'aria-label': '위키 목록' })
    let g0 = null, og = null
    docs.forEach((d) => {
      const { x, s } = d, g = gkey(s)
      const attrs = { 'data-wiki-scope': s.scope, 'data-wiki-customer': s.customer || null }
      if (g !== g0) {
        g0 = g
        og = sel.appendChild(el('optgroup', { label: s.scope === 'customer' ? '고객사 전용 · ' + csCustLabel(s.customer) : CS_WSCOPE[s.scope], 'data-wiki-group': g, ...attrs }))
        tree.appendChild(el('h4', { class: 'cs-wgroup', 'data-wiki-group': g, ...attrs }, s.scope === 'customer' || s.scope === 'general'
          ? [csScopeChip(s, true), ' ', el('span', { class: 'cs-wgname', text: s.scope === 'customer' ? csCustLabel(s.customer) : '모든 고객' })] : [el('span', { class: 'cs-wgname', text: CS_WSCOPE[s.scope] })]))
      }
      og.appendChild(el('option', { value: x.path, text: s.rest, ...attrs }))
      tree.appendChild(el('button', { type: 'button', class: 'cs-wlink' + (x.path === w.sel ? ' on' : ''), 'data-wiki': x.path, ...attrs, title: x.path, onclick: () => csWikiPick(x.path), text: s.rest }))
    })
    if (!docs.length) tree.appendChild(el('p', { class: 'q-empty', 'data-cs': 'wiki-none', text: '맞는 글이 없어요.' }))
    sel.value = docs.some((d) => d.x.path === w.sel) ? w.sel : ''
    sel.addEventListener('change', () => { if (sel.value) csWikiPick(sel.value) })
    const page = el('article', { class: 'cs-wpage', 'data-cs': 'wiki-page' })
    if (w.docLoading) { page.appendChild(el('p', { class: 'q-empty', text: '글을 읽는 중이에요…' })); if (w.keepH) page.style.minHeight = w.keepH + 'px' }
    else if (w.err) page.appendChild(el('p', { class: 'cs-warn', text: w.err }))
    else if (w.text) {
      const { front, body: md } = csFront(w.text)
      const s = csWikiScope(w.sel), clash = csScopeClash(s, front)
      const fScope = str(front.scope), fCust = str(front.customer)
      page.appendChild(el('div', { class: 'cs-wmeta' }, [csScopeChip(s),
        clash ? el('span', { class: 'pill bad', 'data-cs-wwarn': 'scope', title: clash, text: '범위 어긋남' }) : null,
        front.type ? el('span', { class: 'pill plan', text: front.type }) : null,
        front.status ? el('span', { class: 'pill ' + (front.status === 'verified' ? 'good' : 'draft'), 'data-cs-wstatus': front.status, text: front.status === 'verified' ? '확정' : front.status === 'draft' || front.status === 'field-reported' ? '확정 전' : front.status }) : null,
        fScope || fCust ? el('span', { class: 'mono faint small cs-wfront', 'data-cs-wfront': fScope || '', 'data-cs-wfront-customer': fCust || null, title: '글 앞머리의 범위(scope · customer)',
          text: [fScope ? 'scope: ' + fScope : '', fCust ? 'customer: ' + fCust : ''].filter(Boolean).join(' · ') }) : null,
        front.sites ? el('span', { class: 'mono faint', text: front.sites }) : null, el('span', { class: 'faint small mono cs-wpath', text: w.sel })]))
      if (clash) page.appendChild(el('p', { class: 'cs-warn', 'data-cs-wwarn-why': 'scope', text: '범위 어긋남 — ' + clash + '. CS 담당이 확인해 맞는 폴더로 옮기거나 앞머리를 고쳐야 해요.' }))
      // 글 상자는 같은 글이면 다시 만들지 않는다(찾기 칸을 칠 때 · 다시 읽기 때 mermaid 그림이 깜빡이지 않게)
      let box = w.box && w.box.sel === w.sel && w.box.text === w.text && w.box.list === w.list ? w.box.node : null
      if (!box) {
        box = mdBox(md, 'md cs-wmd')
        // 상대 링크(.md)는 위키 안 이동 — 그 밖은 글자로 남는다(HTML · 스크립트는 실행하지 않음). 볼 수 없는 글(다른 고객사 등)로 가는 링크도 글자로 남는다
        box.querySelectorAll('.rel-link').forEach((n) => {
          const url = n.getAttribute('title') || '', base = w.sel.split('/').slice(0, -1)
          if (!/\.md(#.*)?$/.test(url) || /^[a-z]+:/i.test(url)) return
          const parts = base.slice(); url.replace(/#.*$/, '').split('/').forEach((p) => { if (p === '..') parts.pop(); else if (p && p !== '.') parts.push(p) })
          const target = parts.join('/')
          if (w.list.some((x) => x.path === target)) { n.classList.add('on'); n.setAttribute('role', 'link'); n.setAttribute('tabindex', '0'); n.setAttribute('data-wiki-link', target)
            n.addEventListener('click', () => csWikiPick(target)); n.addEventListener('keydown', (e) => { if (e.key === 'Enter') csWikiPick(target) }) }
        })
        w.box = { sel: w.sel, text: w.text, list: w.list, node: box }
      } else if (box.querySelector('.mmd[data-state="todo"]')) setTimeout(() => drawMermaid(box), 0)
      page.appendChild(box)
    } else page.appendChild(el('p', { class: 'q-empty', text: '왼쪽(또는 위)에서 글을 골라 주세요.' }))
    body.appendChild(bar)
    // 휴대폰에서 알약 줄이 넘치면 고른 알약이 보이게 — 줄 안에서 가로로만 민다(다시 그려도 앞 위치를 이어 받음)
    const on = bar.querySelector('[aria-pressed="true"]')
    bar.scrollLeft = w.barX || 0
    if (on && bar.scrollWidth > bar.clientWidth) {
      const br = bar.getBoundingClientRect(), r = on.getBoundingClientRect()
      if (r.right > br.right) bar.scrollLeft += r.right - br.right + 8
      else if (r.left < br.left) bar.scrollLeft -= br.left - r.left + 8
    }
    w.barX = bar.scrollLeft
    bar.addEventListener('scroll', () => { w.barX = bar.scrollLeft }, { passive: true })
    body.appendChild(el('div', { class: 'cs-wiki' }, [el('div', { class: 'cs-wside' }, [sel, tree]), page]))
    if (csWrite()) body.appendChild(w.form || (w.form = csDraftForm())) // 폼은 다시 그려도 적던 글이 남게 같은 것을 붙인다
  }
  // 초안 보내기 — 사이트 ID 를 적었고 그 사이트가 「사이트」 탭에 있으면 앞머리에 scope: customer · customer: <그 사이트의 고객ID>,
  // 사이트를 비우면(또는 탭에 없으면) scope 를 넣지 않는다(CS 담당이 확정 때 정함). 초안은 여전히 `_inbox/` 새 파일 하나
  function csDraftCustomer(siteId) {
    const row = siteId && S.cs.data ? S.cs.data.sites.find((x) => x['사이트ID'] === siteId) : null
    const cu = row ? str(row['고객ID']) : ''
    return /^[A-Za-z0-9_-]+$/.test(cu) ? cu : '' // 앞머리 한 줄에 그대로 들어가므로 ID 꼴만
  }
  function csDraftForm() {
    const title = el('input', { type: 'text', placeholder: '제목(예: 4.3 올리기에서 알게 된 것)', maxlength: '120', autocomplete: 'off' })
    const site = el('input', { type: 'text', placeholder: '사이트 ID(선택, 예: ST-0003)', maxlength: '12', autocomplete: 'off' })
    const text = el('textarea', { rows: '4', placeholder: '위키에 남기고 싶은 현장 지식 — 연락처 · 비밀번호 · 키는 쓰지 마세요', maxlength: '4000' })
    const scopeNote = el('p', { class: 'faint small', 'data-cs-draft-scope': '' })
    const showScope = () => {
      const id = site.value.trim(), cu = /^ST-\d{4}$/.test(id) ? csDraftCustomer(id) : ''
      clear(scopeNote)
      scopeNote.setAttribute('data-cs-draft-scope', cu ? 'customer' : '')
      if (cu) add(scopeNote, ['범위: ', csScopeChip({ scope: 'customer', customer: cu }), ' — ' + id + ' 의 고객사 전용 초안으로 보내요.'])
      else add(scopeNote, [id ? '「사이트」 탭에 없는 사이트예요 — 범위는 CS 담당이 확정 때 정해요.' : '사이트를 적으면 그 사이트 고객사의 전용 초안이 돼요. 비우면 범위는 CS 담당이 확정 때 정해요.'])
    }
    site.addEventListener('input', showScope)
    showScope()
    const btn = el('button', { type: 'button', class: 'btn primary', id: 'csDraftSend' }, '초안 보내기')
    btn.addEventListener('click', async () => {
      if (S.cs.busy) return
      if (!title.value.trim() || !text.value.trim()) { csSay('제목과 글을 적어 주세요.'); return }
      if (site.value.trim() && !/^ST-\d{4}$/.test(site.value.trim())) { csSay('사이트 ID 는 ST- 와 숫자 4자리예요.'); return }
      S.cs.busy = true; btn.disabled = true; csSay('보내는 중…')
      try {
        const id = 'field-' + csUid(), siteId = site.value.trim(), cu = siteId ? csDraftCustomer(siteId) : ''
        const md = '---\nid: ' + id + '\ntype: case\ntitle: ' + title.value.trim().replace(/\n/g, ' ') + '\nsummary: ' + title.value.trim().replace(/\n/g, ' ')
          + (cu ? '\nscope: customer\ncustomer: ' + cu : '') + '\nsites: [' + siteId + ']\nstatus: draft\nsource: field\nupdated: ' + csNow().slice(0, 10) + '\n---\n\n' + text.value.trim() + '\n'
        await csSrc().wikiPut(id + '.md', md)
        title.value = ''; text.value = ''; site.value = ''; showScope()
        csSay('위키 「_inbox」 에 초안으로 보냈어요 — CS 담당이 확인해 반영해요(원문은 이 화면에서 고치지 않아요).')
      } catch (e) { csSay('보내지 못했어요 — ' + ((e && e.message) || e)) } finally { S.cs.busy = false; btn.disabled = false }
    })
    return el('div', { class: 'cs-form', 'data-cs-form': 'draft' }, [el('h3', { text: '위키 초안 보내기' }), el('p', { class: 'faint small', text: '위키 「_inbox」 폴더에 새 파일 하나로만 보내요. 확정은 CS 담당이 해요.' }), title, site, scopeNote, text, el('div', { class: 'cs-fact' }, [btn])])
  }
  // 유지보수는 일반 새 요청과 파일, 임시 저장, 전송 경로를 공유하지 않는다.
  const MC_STATES = ['접수', '분석중', '확인필요', '현장대기', '해결', '실패']
  const MC_ACTION = { open: '유지보수 접수', question: '질문 등록', field: '현장 결과 등록', retry: '보완 후 재시험', promote: '일반 위키 검토 요청' }
  const mcAllowed = () => !!(csOn() && csWrite() && !S.preview)
  const mcId = () => Array.from(crypto.getRandomValues(new Uint8Array(8)), b => b.toString(16).padStart(2, '0')).join('')
  // SITE1은 CS 접수함에서만 읽고 쓴다. 일반 공장으로 가는 참조에는 지문만 넣는다.
  const siteAllowed = () => mcAllowed() && !!S.cs.data && !S.cs.denied && !S.cs.err
  const siteNotice = fp => 'review=none\n\n[site-registration] ' + fp
  const siteKey = data => data.고객ID + '/' + data.사이트명.trim().normalize().toLowerCase().replace(/\s+/g, ' ')
  const siteReady = t => !(t.제품 === '노트 앱' && t.상태 === '구축중')
  const siteFields = Array.from($('siteForm').querySelectorAll('input[name]'))
  let siteDraft = null
  function siteRegistrations(d) {
    const latest = new Map()
    for (const row of d.registrations) {
      if (!/^[0-9a-f]{16}$/.test(row.지문)) continue
      const data = mcParse(row.조치, 'SITE1:')
      if (typeof data?.사이트명 !== 'string' || !/^CU-\d{4}$/.test(data.고객ID)) continue
      const result = mcParse(row['처리 메모'], 'SITE1:')
      const status = ['거절', '변경경고', '검토필요'].includes(row.처리) ? '실패'
        : ['생성중', '완료', '실패'].includes(result?.status) ? result.status : row.처리 ? '생성중' : '접수'
      const siteId = /^ST-\d{4}$/.test(result?.siteId) ? result.siteId : ''
      const repo = 'https://github.com/example-org/notes-site-' + siteId.toLowerCase()
      const key = siteKey(data)
      latest.delete(key)
      latest.set(key, { data, status, siteId, fp: row.지문, state: row.처리,
        message: typeof result?.message === 'string' ? result.message : '',
        repo: status === '완료' && siteId && result?.repoUrl === repo ? repo : '' })
    }
    return Array.from(latest.values()).reverse()
  }
  function siteStatus(host, drawer) {
    const items = siteAllowed() ? siteRegistrations(S.cs.data) : []
    const expanded = host.querySelector('details')?.open
    clear(host).hidden = !items.length
    if (!items.length) return
    const details = el('details', { class: 'site-status', open: expanded ?? true },
      el('summary', { text: '사이트 등록 현황 · ' + items.length + '건' }))
    for (const it of items) {
      const entry = el('article', { class: 'mc-actions', 'data-registration': it.fp }, [
        el('strong', { text: it.status + ' · ' + (it.siteId || 'ID 배정 전') }),
        el('span', { text: it.data.사이트명 }), it.message && el('span', { text: it.message }),
        it.repo ? el('a', { href: it.repo, rel: 'noopener noreferrer', target: '_blank', text: '비공개 저장소 열기' }) : null])
      if (it.status === '접수' && !mcKnown(siteNotice(it.fp))) {
        entry.appendChild(mcButton('사이트 공장 접수 재시도', async e => {
          e.currentTarget.disabled = true
          const warning = await csForward(siteNotice(it.fp), true)
          siteSay(warning || '사이트 등록 요청을 일반 공장에 전달했습니다.')
          renderCs()
        }))
      } else if (it.status === '실패' && it.state === '검토필요') {
        entry.appendChild(mcButton('사이트 등록 재시도', () => openSiteDialog(it)))
      } else if (it.state === '거절') {
        entry.appendChild(mcButton('새로 입력', () => openSiteDialog()))
      }
      details.appendChild(entry)
    }
    if (drawer) details.appendChild(mcButton('등록 상태 새로 읽기', () => csLoad(true)))
    host.appendChild(details)
  }
  function siteSay(msg) { if (NR.mc) nrMsg(msg); else csSay(msg) }
  function closeSiteDialog(back = false) {
    if (!siteDraft) return
    if (siteDraft.busy) {
      if (back) pushLayer('site', closeSiteDialog)
      return
    }
    if (!back) popLayer('site')
    $('siteDialog').close()
    $('siteForm').reset()
    siteDraft = null
  }
  function siteMessage(msg) {
    $('siteMsg').textContent = msg
    $('siteMsg').hidden = !msg
  }
  function openSiteDialog(retry) {
    if (!siteAllowed() || siteDraft || NR.mc?.busy) return
    siteDraft = { owner: meEmail(), retry }
    $('siteForm').reset()
    for (const input of siteFields) {
      input.value = typeof retry?.data[input.name] === 'string' ? retry.data[input.name] : ''
      input.readOnly = !!retry
    }
    $('siteTitle').textContent = retry ? '사이트 등록 재시도' : '사이트 추가'
    $('siteSubmit').textContent = retry ? '다시 요청' : '사이트 등록 요청'
    siteMessage('')
    pushLayer('site', closeSiteDialog)
    $('siteDialog').showModal()
  }
  $('mcSiteAdd').addEventListener('click', () => openSiteDialog())
  for (const id of ['siteClose', 'siteCancel']) $(id).addEventListener('click', () => closeSiteDialog())
  $('siteDialog').addEventListener('cancel', e => { e.preventDefault(); closeSiteDialog() })
  $('siteDialog').addEventListener('keydown', e => { if (e.key === 'Escape') e.stopPropagation() })
  $('siteForm').addEventListener('submit', async e => {
    e.preventDefault()
    const draft = siteDraft
    if (!draft || draft.busy) return
    const active = () => siteDraft === draft && siteAllowed() && draft.owner === meEmail()
    if (!active()) return siteMessage('CS 역할과 시트 편집 권한을 확인하세요.')
    const data = Object.fromEntries(siteFields.map(f => [f.name, f.value.trim().normalize()]))
    if (!/^CU-\d{4}$/.test(data.고객ID) || data.고객ID === 'CU-0000' || !data.사이트명) return siteMessage('영업에서 부여한 고객 ID와 사이트명을 입력하세요.')
    if (Object.values(data).some(v => v.length > 160 || /^[=+@-]|[\x00-\x1f\x7f]/.test(v))) return siteMessage('각 항목은 160자 이내로 작성하고 =, +, @, -로 시작하지 마세요.')
    if (data['반입용 이메일'] && !/^[a-zA-Z0-9_+%-]+(?:\.[a-zA-Z0-9_+%-]+)*@[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+$/.test(data['반입용 이메일'])) return siteMessage('반입용 이메일 주소 한 개를 확인하세요.')
    if (draft.retry && siteFields.some(f => (draft.retry.data[f.name] || '') !== data[f.name])) return siteMessage('기존 등록 정보를 유지하세요.')
    const controls = [$('siteSubmit'), $('siteCancel'), $('siteClose'), ...siteFields]
    draft.busy = true
    controls.forEach(n => { n.disabled = true })
    siteMessage('등록 내역을 확인하고 있습니다.')
    try {
      if (!draft.row) {
        const current = csNorm(await csSrc().read())
        if (!active()) return siteMessage('CS 계정을 다시 확인하세요.')
        const prior = siteRegistrations(current).find(it => siteKey(it.data) === siteKey(data))
        if ((prior && (prior.state !== '거절' && !(prior.state === '검토필요' && prior.fp === draft.retry?.fp))) ||
            current.sites.some(t => siteKey(t) === siteKey(data) && (!draft.retry || t.사이트ID !== prior?.siteId || siteReady(t)))) {
          S.cs.data = current; renderCs()
          return siteMessage('이미 등록했거나 처리 중입니다. 사이트 등록 현황에서 확인하세요.')
        }
        const now = csNow()
        draft.row = [now, '', now.slice(0, 10), data.사이트명, '', 'SITE1:' + JSON.stringify(data), '', '', csName(), '원격', mcId()]
      }
      const warning = await mcAppend(draft.row, 'registrations')
      if (!active()) return
      if (NR.mc) NR.mc.waitingSite = draft.row[10]
      draft.busy = false; closeSiteDialog()
      renderCs()
      siteSay(warning || '사이트 등록을 요청했습니다. 완료되면 사이트 ID와 저장소가 표시됩니다.')
    } catch (err) {
      if (draft.row) siteFields.forEach(n => { n.readOnly = true })
      siteMessage(err.code === 'forbidden' ? 'CS 접수함 편집 권한을 확인하세요.'
        : '저장 결과를 확인하지 못했습니다. 다시 누르면 중복 여부를 확인합니다.')
    } finally {
      draft.busy = false
      controls.forEach(n => { n.disabled = false })
    }
  })
  const mcEmpty = '사용 가능한 사이트가 없습니다. 사이트 추가로 등록하거나 CS 관리 시트의 사이트 탭을 확인하세요.'
  const mcAllowsMediaOnly = kind => kind === 'open' || kind === 'field'
  const mcHasContent = kind => !!$('mcText').value.trim() || (mcAllowsMediaOnly(kind) && $('mcFiles').files.length > 0)
  function mcStart(kind, item) {
    if (!mcAllowed() || NR.sending || VO.rec || NR.research || NR.mc) return
    NR.mc = { kind, caseId: item ? item.id : 'MC-' + mcId(), site: item ? item.site : '', owner: meEmail() }
    document.querySelector('.nr-drawer').classList.add('mc-mode')
    $('mcInput').hidden = false
    $('mcToggle').checked = true
    $('mcToggle').disabled = !!newWhy() || !!item
    $('mcLabel').textContent = (kind === 'open' ? '현장 상황과 증상' : MC_ACTION[kind]) + (mcAllowsMediaOnly(kind) ? ' (영상·음성 첨부 시 생략 가능)' : '')
    $('mcText').placeholder = { open: '어떤 작업에서 문제가 생겼나요? 환경, 최근 변경, 기대한 결과를 적어 주세요.',
      field: '실제 실행 결과와 시험 결과가 어떻게 달랐나요?', question: '이 건에 관해 본사에 물어볼 내용을 적어 주세요.',
      retry: '질문에 대한 답이나 보완한 조건을 적어 주세요.' }[kind]
    $('mcText').value = ''; $('mcFiles').value = ''; $('mcConsent').checked = false
    $('mcFileList').textContent = ''
    nrMsg(''); mcSites()
    if (!S.cs.data || S.cs.denied || S.cs.err) csLoad()
  }
  function mcEnd() {
    NR.mc = null
    clear($('mcSiteStatus')).hidden = true
    document.querySelector('.nr-drawer').classList.remove('mc-mode')
    $('mcInput').hidden = true
    $('mcToggle').checked = false; $('mcToggle').disabled = false
    $('mcText').value = ''; $('mcFiles').value = ''; $('mcFileList').textContent = ''
    $('mcConsent').checked = false; clear($('mcSite')); $('mcHint').textContent = ''
    for (const id of ['mcText', 'mcFiles', 'mcConsent']) $(id).disabled = false
    nrMsg('')
  }
  function mcSites() {
    const m = NR.mc
    if (!m) return
    const sel = $('mcSite'), sites = (S.cs.data?.sites || []).filter(siteReady)
    if (!m.site && siteAllowed()) {
      siteStatus($('mcSiteStatus'), true)
      const ready = m.waitingSite && siteRegistrations(S.cs.data).find(t => t.fp === m.waitingSite && t.status === '완료')
      if (ready && sites.some(t => t.사이트ID === ready.siteId)) {
        if (!sel.value) m.newSite = ready.siteId
        m.waitingSite = null
      }
    } else clear($('mcSiteStatus')).hidden = true
    const keep = m.site || sel.value || m.newSite || S.cs.site
    m.newSite = ''
    clear(sel).appendChild(el('option', { value: '', text: '사이트 고르기' }))
    sites.forEach(t => sel.appendChild(el('option', { value: t.사이트ID, text: t.사이트ID })))
    sel.value = keep
    if (sel.selectedIndex === -1) sel.value = ''
    $('mcHint').textContent = S.cs.denied ? 'CS 시트 열람 권한이 필요합니다.' : S.cs.err ? '사이트 목록을 다시 읽어 주세요.'
      : !S.cs.data ? '사이트를 확인하고 있어요.' : !sites.length ? mcEmpty
      : m.site ? m.caseId + '에 이어서 기록합니다.' : '영상과 음성은 이 건의 CS 전용 폴더에만 저장합니다.'
    mcFoot()
  }
  function mcFoot() {
    const m = NR.mc, busy = !!m.busy
    const denied = !mcAllowed() || m.owner !== meEmail() || S.cs.denied || S.cs.err
    $('nrWho').textContent = denied ? 'CS 계정과 시트 권한을 확인하세요.' : '현장 · CS 전용'
    $('nrSkip').hidden = true
    $('nrSend').textContent = busy ? '접수 중…' : MC_ACTION[m.kind]
    $('nrSend').disabled = !!(busy || denied || !$('mcSite').value || !mcHasContent(m.kind) || !$('mcConsent').checked)
    $('nrSend').title = mcAllowsMediaOnly(m.kind) ? '사이트와 서술 또는 첨부, 반출 확인이 필요합니다.' : '사이트, 서술, 반출 확인이 필요합니다.'
    $('mcSiteAdd').hidden = !siteAllowed() || !!m.site
    $('mcSiteAdd').disabled = busy || !!m.row
    $('mcSite').disabled = busy || !!m.site || !!m.row
    $('mcToggle').disabled = busy || !!m.site || !!newWhy()
    for (const id of ['mcText', 'mcFiles', 'mcConsent']) $(id).disabled = busy || !!m.row
  }
  $('mcToggle').addEventListener('change', () => {
    if ($('mcToggle').checked) {
      mcStart('open')
      if (!NR.mc) { $('mcToggle').checked = false; nrMsg('기존 요청의 녹음이나 전송을 마친 뒤 선택하세요.', true) }
    } else if (NR.mc && !NR.mc.busy) { mcEnd(); fillNewFoot() }
  })
  for (const id of ['mcText', 'mcSite', 'mcConsent', 'mcFiles']) $(id).addEventListener('input', () => {
    if (NR.mc) {
      $('mcFileList').textContent = Array.from($('mcFiles').files, f => f.name + ' (' + fmtSize(f.size) + ')').join(', ')
      mcFoot()
    }
  })
  async function mcSubmit() {
    const m = NR.mc
    if (!m || m.busy || $('nrSend').disabled) return
    const site = $('mcSite').value, text = $('mcText').value.trim(), files = Array.from($('mcFiles').files)
    if (!mcHasContent(m.kind) || !$('mcConsent').checked || !S.cs.data?.sites.some(t => siteReady(t) && t.사이트ID === site) || (m.site && site !== m.site)) return
    if (files.length > 5 || files.some(f => !/\.(mp4|mov|webm|m4a|mp3|wav|ogg)$/i.test(f.name) || !f.size || f.size > 400 * 1024 * 1024)) {
      nrMsg('허용된 영상·음성 파일을 최대 5개, 각 400 MiB 이내로 선택해 주세요.', true); return
    }
    const active = () => NR.mc === m && m.owner === meEmail() && mcAllowed() && !S.cs.denied
    if (!active()) return
    m.busy = true; mcFoot(); nrMsg(files.length ? '첨부 권한과 폴더를 확인합니다.' : '접수 중…')
    try {
      if (!m.row) {
        const refs = files.length ? await csSrc().maintenanceUpload(m.caseId, files, (i, pct) => {
          if (active()) nrMsg('첨부 ' + i + '/' + files.length + '  ' + pct + '%')
        }) : []
        if (!active()) return
        m.row = mcRow(m.caseId, site, m.kind, text, refs)
      }
      const warning = await mcAppend(m.row)
      if (!active()) return
      m.busy = false; closeNew()
      S.cs.view = 'maintenance'; S.cs.caseId = m.caseId; S.cs.q = ''; S.cs.site = ''
      $('csQuery').value = ''; $('csSite').value = ''
      setSpace('cs', { focus: true }); renderCs(); csSay(warning || MC_ACTION[m.kind] + ' 완료. 다음 처리 결과는 이 건에 표시됩니다.')
    } catch (e) {
      if (NR.mc === m) nrMsg(e.code === 'forbidden' ? 'CS 접수함에 쓸 권한이 없습니다. 편집 공유를 확인하세요.'
        : m.row ? '접수 결과를 확인하지 못했습니다. 다시 누르면 같은 접수 번호로 확인합니다.' : '첨부를 올리지 못했습니다. CS 드라이브 폴더와 권한을 확인하세요. ' + e.message, true)
    } finally { m.busy = false; if (NR.mc === m) mcFoot() }
  }
  function mcRow(caseId, site, kind, text, files) {
    const now = csNow()
    return [now, site, now.slice(0, 10), text, '', 'MAINT1:' + JSON.stringify({ caseId, kind, files }), '', '', csName(), '원격', mcId()]
  }
  // 일반 공장에는 불투명한 사건 번호와 지문만 보낸다. 서술·사이트·첨부는 CS 전용이다.
  const mcForwarded = new Set(), mcForwarding = new Set()
  const mcNotice = (id, fp) => 'review=none\n\n[maintenance-case] ' + id + ' ' + fp
  const mcKnown = (text, events = S.events) => mcForwarded.has(text) ||
    events.some(e => e.key === 'auto' && e.kind === 'propose' && e.text === text)
  async function mcForward(id, fp, retry = false) {
    if (!/^MC-[a-f0-9]{16}$/.test(id) || !/^[a-f0-9]{16}$/.test(fp)) return '접수 번호를 확인하세요.'
    return csForward(mcNotice(id, fp), retry)
  }
  async function csForward(text, retry = false) {
    const owner = meEmail()
    if (mcKnown(text)) return ''
    if (mcForwarding.has(text)) return '공장 접수 중입니다.'
    const denied = 'CS 저장 완료. 일반 공장의 「받은 사건」 편집 권한을 확인한 뒤 공장 접수를 재시도하세요.'
    mcForwarding.add(text)
    try {
      if (retry) {
        const raw = await SRC.read()
        if (!Array.isArray(raw.events)) return denied
        if (mcKnown(text, parseEvents(raw.events))) { mcForwarded.add(text); return '' }
      }
      if (!mcAllowed() || S.cs.denied || !canSend() || S.write === false || owner !== meEmail()) return denied
      await SRC.send({ key: 'auto', kind: 'propose', text })
      mcForwarded.add(text)
      return ''
    } catch (e) {
      return e.code === 'forbidden' ? denied : 'CS 저장 완료. 일반 공장 접수를 확인하지 못했습니다. 아래 기록에서 공장 접수를 재시도하세요.'
    } finally { mcForwarding.delete(text) }
  }
  const mcUncertain = new Set(), mcPromotions = new Map()
  async function mcAppend(row, bucket = 'maintenance') {
    const owner = meEmail(), fp = row[10]
    const allowed = () => mcAllowed() && !S.cs.denied && meEmail() === owner
    if (!allowed()) throw new Error('CS 역할을 확인하세요.')
    if (mcUncertain.has(fp)) {
      const prior = csNorm(await csSrc().read())[bucket].find(e => e.지문 === fp)
      if (prior && (prior.조치 !== row[5] || prior.사이트ID !== row[1])) throw new Error('접수 번호를 확인하세요.')
      if (!prior) mcUncertain.delete(fp)
    }
    if (!allowed()) throw new Error('CS 역할을 확인하세요.')
    if (!mcUncertain.has(fp)) {
      mcUncertain.add(fp)
      await csSrc().append('접수함', row)
    }
    mcUncertain.delete(fp)
    if (!allowed()) throw new Error('CS 역할을 확인하세요.')
    const events = S.cs.data?.[bucket]
    if (events && !events.some(e => e.지문 === fp)) events.push(Object.fromEntries(CS_COLS.intake.map((k, i) => [k, row[i] ?? ''])))
    S.cs.read = 0
    return bucket === 'registrations' ? csForward(siteNotice(fp)) : mcForward(mcParse(row[5]).caseId, fp)
  }
  // 접수함은 추가 전용이다. 같은 사건의 최신 처리 결과와 과거 대화를 별도로 보여 준다.
  function mcParse(value, prefix = 'MAINT1:') {
    if (!value.startsWith(prefix)) return null
    try { return JSON.parse(value.slice(prefix.length)) } catch { return null }
  }
  function mcCases(d) {
    const cases = new Map(), seen = new Set()
    for (const row of d.maintenance) {
      const ev = mcParse(row.조치), reply = mcParse(row['처리 메모'])
      if (!ev || !/^MC-[a-f0-9]{16}$/.test(ev.caseId) || !Object.hasOwn(MC_ACTION, ev.kind) ||
          !/^ST-\d{4}$/.test(row.사이트ID) || !/^[a-f0-9]{16}$/.test(row.지문) || seen.has(row.지문)) continue
      const id = ev.caseId
      if (ev.kind === 'open' && !cases.has(id)) cases.set(id, { id, site: row.사이트ID, text: row.증상 || '첨부로 접수한 현장 기록', history: [], result: {}, status: '접수' })
      const item = cases.get(id)
      if (!item || item.site !== row.사이트ID) continue
      seen.add(row.지문)
      const ok = !['거절', '변경경고', '검토필요'].includes(row.처리) && reply?.caseId === id && MC_STATES.includes(reply.status)
      const out = {}
      if (ok) {
        for (const k of ['summary', 'answer', 'gap', 'question', 'simulation', 'draft', 'scriptUrl', 'draftUrl', 'forkUrl', 'wiki', 'supportId', 'defectTitle', 'defectBody', 'wikiPreview', 'evidence']) {
          if (typeof reply[k] === 'string') out[k] = reply[k]
        }
        for (const k of ['defect', 'reusable']) if (typeof reply[k] === 'boolean') out[k] = reply[k]
      }
      item.status = ok ? reply.status : (row.처리 || row['처리 메모']) ? '실패' : '접수'
      item.date = row.접수시각
      item.history.push({ fp: row.지문, kind: ev.kind, time: row.접수시각, text: row.증상 || '현장 기록 첨부', refs: Array.isArray(ev.files) ? ev.files : [], out, status: item.status })
      // 처리 중이거나 반려된 건에 이전 반입 파일·승격 버튼을 노출하지 않는다.
      item.result = out
      if (item.status === '실패') {
        if (!out.question) out.question = '접수 내용과 사이트, 처리 상태를 CS 담당자에게 확인해 주세요.'
        out.scriptUrl = out.draftUrl = out.forkUrl = ''
        out.defect = out.reusable = false
      }
      if (ev.kind === 'promote') item.promoted = item.status !== '실패'
    }
    return Array.from(cases.values()).reverse()
  }
  function mcButton(text, onclick, id, primary) {
    return el('button', { type: 'button', class: 'btn sm' + (primary ? ' primary' : ''), id, onclick }, text)
  }
  function renderMaintenance(body, d) {
    const list = mcCases(d)
    const selected = list.find(t => t.id === S.cs.caseId)
    if (selected) { mcDetail(body, selected, d); return }
    const matches = list.filter(t => (!S.cs.site || S.cs.site === t.site) &&
      [t.id, t.site, t.text, t.result.summary, t.result.supportId].join(' ').toLowerCase().includes(S.cs.q.trim().toLowerCase()))
    body.appendChild(el('div', { class: 'mc-head' }, [el('h3', { text: '유지보수 ' + matches.length + '건' }),
      mcAllowed() ? mcButton('유지보수 접수', e => openNew(e.currentTarget, { maintenance: 'open' }), 'mcOpen', true) : null]))
    if (!d.sites.some(siteReady)) body.appendChild(el('p', { class: 'cs-msg', text: mcEmpty }))
    if (!matches.length) { body.appendChild(el('p', { class: 'q-empty', text: list.length ? '조건에 맞는 유지보수 건이 없습니다.' : '접수한 건이 없습니다. 현장 증상부터 등록하세요.' })); return }
    const colors = ['var(--axis)', 'var(--blue)', 'var(--warn)', 'var(--plan)', 'var(--good)', 'var(--crit)']
    const kb = el('div', { class: 'kb' })
    MC_STATES.forEach((state, i) => {
      const items = matches.filter(t => t.status === state).sort((a, b) => b.date.localeCompare(a.date))
      const cards = items.map(t => el('li', {}, el('button', { type: 'button', class: 'kc mc-card', 'data-case': t.id, style: '--st:' + colors[i],
        onclick: () => { S.cs.caseId = t.id; csSay(''); renderCs(); $('mcBack').focus() } }, [
        el('span', { class: 'mono', text: t.site + '  /  ' + t.id.slice(-6) }),
        el('span', { class: 'kc-title', text: cut(t.text, 88) }),
        el('span', { class: 'kc-meta', text: cut(t.result.question || t.result.summary || '처리 결과 대기', 60) }),
        el('span', { class: 'faint small', text: t.date.slice(5, 16).replace('T', ' ') + '   기록 ' + t.history.length + '개' })])))
      kb.appendChild(el('section', { class: 'kb-col' + (items.length ? '' : ' is-empty'), 'data-mc-state': state }, [
        el('div', { class: 'kb-head' }, [el('i', { class: 'dot', style: 'background:' + colors[i] }), el('h2', { text: state }), el('span', { class: 'kb-count', text: String(items.length) })]),
        el('ul', { class: 'kb-cards' }, cards)]))
    })
    body.appendChild(el('div', { class: 'kb-wrap mc-board' }, kb))
  }
  const mcLink = (url, label) => /^https:\/\/drive\.google\.com\/(file\/d\/|open\?id=)[\w-]+(?:\/[^\s]*)?$/.test(url || '')
    ? el('a', { href: url, target: '_blank', rel: 'noopener noreferrer', text: label }) : null
  function mcDetail(body, item, data) {
    const r = item.result
    const actions = el('div', { class: 'mc-actions' })
    body.appendChild(el('div', { class: 'mc-head' }, [mcButton('유지보수 목록', () => { S.cs.caseId = ''; csSay(''); renderCs()
      document.querySelector('[data-case="' + item.id + '"]')?.focus() }, 'mcBack'), actions]))
    const part = (k, v) => v ? el('div', { class: 'mc-part' }, [el('strong', { text: k }), el('p', { text: v })]) : null
    const support = data.support.find(t => t.지원ID === r.supportId && t.사이트ID === item.site)
    const summary = el('section', { class: 'mc-panel' }, [
      el('h3', { text: item.site + '  /  ' + item.status }), el('span', { class: 'mono faint small', text: item.id }),
      el('p', { class: 'cs-msg', text: item.text }), part('분석 요약', r.summary), part('분석 근거', r.evidence),
      part('추가 확인 질문', r.question), part('재현 및 시험 결과', r.simulation || '시험 전'),
      part('현장과 시험의 차이', r.gap || '현장 결과 대기'), part('반입 메일 초안', r.draft || '초안 대기'),
      /^https:\/\/github\.com\/[\w-]+\/[\w.-]+\/tree\/[\w./-]+$/.test(r.forkUrl || '') && !r.forkUrl.includes('..')
        ? el('a', {href:r.forkUrl, target:'_blank', rel:'noopener noreferrer', text:'작업 브랜치 열기'}) : null,
      mcLink(r.scriptUrl, '반입용 Python 스크립트 열기'), mcLink(r.draftUrl, '메일 초안 파일 열기'),
      part('지원이력', support ? support.지원ID + '  ' + support.증상 : r.supportId ? '현재 사이트의 지원이력에서 번호를 확인해 주세요.' : ''),
      part('일반 위키 검토', r.wiki), r.reusable && part('일반화한 위키 초안', r.wikiPreview),
      r.defect && part('제품개선 검토', r.defectTitle || '제품 결함 후보')])
    const history = el('section', { class: 'mc-panel' }, [el('h3', { text: '현장과 본사의 기록' })])
    for (const h of item.history.slice().reverse()) {
      const files = h.refs.map((file, i) => /^[\w-]+$/.test(file?.id || '') ? mcLink('https://drive.google.com/file/d/' + file.id + '/view', '첨부 ' + (i + 1)) : null)
      history.appendChild(el('article', { class: 'mc-part' }, [
        el('strong', { text: MC_ACTION[h.kind] + '  /  ' + h.status + '  /  ' + h.time.slice(0, 16).replace('T', ' ') }),
        h.status === '접수' && mcAllowed() && !mcKnown(mcNotice(item.id, h.fp))
          ? mcButton('공장 접수 재시도', async e => {
            e.currentTarget.disabled = true
            const warning = await mcForward(item.id, h.fp, true)
            csSay(warning || '일반 공장 접수를 확인했습니다.'); renderCs()
          }, 'mcForward-' + h.fp) : null,
        el('p', { text: h.text }), el('div', { class: 'mc-actions' }, files),
        h.out.answer && el('p', { class: 'cs-answer', text: '본사 답변  ' + h.out.answer }),
        h.out.question && el('p', { class: 'cs-answer', text: '본사 질문  ' + h.out.question }),
        h.out.gap && el('p', { text: '현장 차이  ' + h.out.gap })]))
    }
    body.appendChild(el('div', { class: 'mc-cols' }, [summary, history]))
    if (!mcAllowed()) return
    for (const kind of ['question', 'field', 'retry']) {
      actions.appendChild(mcButton(MC_ACTION[kind], e => openNew(e.currentTarget, { maintenance: kind, item }), 'mc-' + kind, kind === 'field'))
    }
    if (r.reusable && r.wikiPreview && !item.promoted) actions.appendChild(mcButton('일반 위키 승격', async e => {
      if (S.cs.busy || !confirm('고객명과 내부 정보가 없는지 확인하세요. 아래 내용을 일반 위키 검토 초안으로 등록할까요?\n\n' + r.wikiPreview)) return
      S.cs.busy = true; e.currentTarget.disabled = true
      try {
        const key = JSON.stringify([meEmail(), item.site, item.id])
        if (!mcPromotions.has(key)) mcPromotions.set(key, mcRow(item.id, item.site, 'promote', '일반 위키 검토 초안 등록 요청', []))
        const warning = await mcAppend(mcPromotions.get(key))
        mcPromotions.delete(key)
        csSay(warning || '일반 위키 검토를 요청했습니다. 검토가 끝나기 전에는 게시되지 않습니다.')
      } catch { csSay('위키 검토 요청에 실패했습니다. CS 시트 권한과 접수 상태를 확인하세요.') }
      finally { S.cs.busy = false; renderCs() }
    }, 'mcPromote'))
    if (r.defect) {
      if (newWhy()) summary.appendChild(el('p', { class: 'faint', text: '제품개선 요청은 일반 공장 등록 권한이 필요합니다.' }))
      else actions.appendChild(mcButton('제품개선 요청', e => {
        const draft = [r.defectTitle, r.defectBody].filter(Boolean).join('\n\n')
        if (!draft || /https?:|\b(?:ST|SP|MC|CU)-[\w-]+|@/i.test(draft) || data.sites.some(t => t.사이트명 && draft.includes(t.사이트명))) {
          csSay('고객 정보가 없는 제품개선 초안을 먼저 확인해 주세요.'); return
        }
        if (!confirm('아래 글에 고객 정보가 없는지 확인하세요. 일반 공장의 새 요청에 검토용으로 채울까요?\n\n' + draft)) return
        openNew(e.currentTarget)
        if (!NR.open || NR.mc) return
        if (nrHasContent()) { nrMsg('작성 중인 일반 요청을 먼저 마치거나 비운 뒤 제품개선을 다시 선택하세요.', true); return }
        $('nrKind').value = ''; $('nrRepo').value = AUTO; syncKind()
        $('nrText').value = draft; nrMsg('검토용 초안입니다. 개인 정보와 고객 정보가 없는지 확인한 뒤 직접 보내세요.'); fillNewFoot()
      }, 'mcDefect'))
    }
  }
  setInterval(csPoll, 20000)

  /* ── 불러오기 ── */
  function load() {
    if (S.loading || !SRC) return
    S.loading = true
    document.body.classList.add('is-loading')
    const done = () => { S.loading = false; document.body.classList.remove('is-loading') }
    Promise.resolve().then(() => SRC.read()).then((raw) => { done(); S.byData = true; try { onData(raw) } finally { S.byData = false } }, (err) => { done(); onFail(err) })
  }
  function onData(raw) {
    let m
    try { m = raw && raw.kind === 'snapshot' ? fromSnapshot(raw.snapshot, raw) : fromSheet(raw || {}) } catch (e) { onFail(e); return }
    const sig = JSON.stringify([m.changes, m.title, m.stats, m.reviewers, m.throughput, m.values, m.effort, m.effortFit])
    const first = !S.readOk
    S.changes = m.changes; S.info = m.info; S.title = m.title || S.title
    S.roles = m.roles || null
    S.domainRoles = m.domainRoles || null // (CS) 「역할」 탭 F(sales) · G(cs)
    S.stats = m.stats || null; S.reviewers = m.reviewers || null // (v1.13)
    linkIssues(S.stats) // (v1.15) 같은 이슈 묶음
    S.throughput = m.throughput || null // (v1.21) 처리 현황
    VALUES.apply(m.values) // (v1.32) 비즈니스 가치
    EFFORT.apply(m.effort, m.effortFit) // (v1.43)
    const talkTurned = !!TALK && TALK.apply(m.talk) // (v1.47)
    S.lastRead = S.goodRead = Date.now(); S.readOk = true
    showNoAccess(null) // (2026-12-19 V-1219-03) 권한을 받아 다시 읽혔으면 안내를 걷는다
    // 받은 사건: 시트에 보이게 된 내 줄은 지역 사본에서 뺀다(같은 key · 종류 · 누가 · 시각). 3분이 지나도 안 보이면 버린다
    S.events = m.events || []
    S.localEv = S.localEv.filter((e) => Date.now() - e.sentAt < 180000 && !S.events.some((x) => x.key === e.key && x.kind === e.kind && x.who === e.who && x.atText === e.atText))
    const evSig = JSON.stringify([S.events, S.localEv.length, S.roles])
    errBanner('')
    renderHeader()
    applyQueues(m.asks, m.qa) // (v1.8) 승인 요청 · 질문 — 종 · 칸 · 알림
    notifyWaits() // (v1.30) 새 기다림 — 까닭과 함께(승인 요청 알림이 떠 있으면 그 뒤에)
    ATLAS.apply(m.atlas) // (v1.29) 아키텍처
    RULES.apply(m.constitutions) // (v1.35) 컨스티튜션
    SPECS.apply() // (v1.42) 스펙 — 아키텍처의 현황에서
    applyScout(m.scout) // (v1.14) 조사
    applyReqs(m.requests) // (v1.20) 요청 장부
    applyCs() // (CS) 「현장 · CS」 메뉴(cs · sales 역할)
    if (first || sig !== S.sig) {
      S.sig = sig
      fillRepos()
      render()
      if (S.open && !isReqKey(S.open) && !isTaskKey(S.open)) { // 요청 카드의 자세히는 refreshEvents 가 맞춘다
        const c = findChange(S.open)
        const top = $('drawerBody').scrollTop
        if (!S.drawerSig) { if (c) renderDrawer(false) }   // 시트를 읽기 전에 연 서랍(주소의 ?open=) — 처음 그림
        else if (!c) drawerFresh('이 change 가 보드에서 빠졌어요 — 끝났거나 이름이 바뀌었어요.')
        else if (sigOf(c) === S.drawerSig) { /* 그대로 */ }
        // 방금 이 화면에서 누른 change(Accept 걸음 · 승인 결과를 지켜봄)이거나 맨 위를 보고 있으면 그 자리 그대로 다시 그림,
        // 아래를 읽는 중이면 다시 그리지 않고 띠로만(사용자 12-07 「읽고 있는 중에 리프레시가 벌어지면 스크롤이 자꾸 위로」)
        else if (!typing($('drawerBody')) && (top < 24 || recentlyActed(c.key))) renderDrawer(true)
        else drawerFresh('새 내용이 있어요(' + (colOf(c) || '') + ')')
      }
      S.evSig = evSig
      refreshEvents()
    } else {
      if (S.lvLate && S.view === 'list') render(); else { renderFoot(); tick() } // 글을 쓰느라 미룬 목록
      if (evSig !== S.evSig) { S.evSig = evSig; refreshEvents() }
    }
    if (talkTurned && JOURNAL) JOURNAL.redraw()
    if (SRC.onData) SRC.onData(S)
    if (TV) { TV.refresh(); if (first) TV.again() }
    if (first && canSend() && SRC.access) {
      S.me = SRC.me && SRC.me()
      Promise.resolve().then(() => SRC.access()).then((a) => { if (S.write !== true) S.write = a ? a.write : null; refreshEvents() }, () => {})
    }
    if (first) {
      const sp = new URLSearchParams(location.search).get('space') // (v1.8) ?space=asks · qa · (v1.14) scout — 칸이 없으면 setSpace 가 「변경」으로
      if (sp) setSpace(SPECS.isOld() ? 'specs' : sp) // (v1.42) 아키텍처 안에 있던 스펙 문서의 옛 주소
      const want = new URLSearchParams(location.search).get('open')
      if (want && !S.open) openDetail(want, null)
      restoreUploads() // (2026-12-19) 새로 고침 전에 올리던 첨부 — 이어 올리기
    }
  }
  function onFail(err) {
    S.lastRead = Date.now()
    if (err && err.code === 'no-access') { errBanner(''); showNoAccess(err); renderHeader(); if (TV) TV.refresh(); return } // (2026-12-19 V-1219-03) 빈 보드 대신 안내 · 권한 요청
    errBanner((LOCAL ? '보드 자료를' : '시트를') + ' 읽지 못했어요 — ' + ((err && err.message) || err || '알 수 없는 오류') + ' 1분 뒤 다시 읽습니다.')
    renderHeader()
    if (!S.readOk) render()
    if (TV) TV.refresh()
  }

  /* ── (2026-12-19 V-1219-03) 시트 권한 없음 — 빈 보드 대신 안내와 「권한 요청」 ──
     대시보드는 보는 사람의 Google 계정 토큰으로 Sheets API 를 읽는다(sheets.js). 시트를 공유받지 않은 계정에는 Google 이 403(없는 시트면 404)으로
     답하고, sheets.js 가 그 오류에 code 'no-access' 를 붙인다. 그때 보드 · 거르기 · 요약을 숨기고 이 안내를 보인다:
     「권한 요청」 = Google 시트 주소를 그 계정으로 새 탭에 연다 → Google 이 「액세스 권한 필요 · 액세스 요청」 화면을 보이고, 거기서 보낸 요청은
     Google 이 시트 주인에게 메일로 알린다(공식 흐름). 대시보드는 권한을 주거나 공유를 바꾸지 않는다 — 읽기 권한이 없는 사람은 「받은 사건」에도
     쓸 수 없어 보드 안에 요청을 남길 수도 없다. 1분 읽기는 그대로 돌아, 주인이 공유하면 저절로 보드로 돌아온다. */
  function showNoAccess(err) {
    const was = !!S.noAccess
    S.noAccess = err ? { status: err.status || 403, at: Date.now() } : null
    document.body.classList.toggle('no-access', !!S.noAccess)
    let box = $('accessView')
    if (!S.noAccess) { if (box) box.hidden = true; if (was) render(); return }
    if (!box) {
      box = el('section', { class: 'access-view', id: 'accessView', 'aria-labelledby': 'accessTitle', role: 'region' })
      $('main').insertBefore(box, $('main').firstChild)
    }
    box.hidden = false
    const me = (SRC && SRC.me && SRC.me()) || null
    const url = SRC && SRC.accessUrl ? SRC.accessUrl() : ''
    const missing = S.noAccess.status === 404
    clear(box)
    add(box, el('div', { class: 'access-card', 'data-access': missing ? 'not-found' : 'denied' }, [
      el('div', { class: 'access-icon', 'aria-hidden': 'true' }, svgIcon('M7 11V8a5 5 0 0 1 10 0v3M5 11h14v10H5zM12 15v2')),
      el('h2', { id: 'accessTitle', text: '이 대시보드를 보려면 change 보드 시트를 볼 권한이 필요해요' }),
      el('p', { class: 'access-lead' }, me && me.email
        ? ['지금 로그인한 계정 ', el('b', { 'data-access-who': '1', text: me.email }), missing
          ? ' 으로 시트를 열지 못했어요(Google 이 「찾을 수 없음」으로 답함 — 볼 권한이 없거나 시트 주소가 바뀌었을 때예요).'
          : ' 에는 이 시트를 볼 권한이 없어요(Google 이 「권한 없음」으로 답함).']
        : [missing ? '시트를 열지 못했어요(Google 이 「찾을 수 없음」으로 답함).' : '이 계정에는 시트를 볼 권한이 없어요(Google 이 「권한 없음」으로 답함).']),
      el('ol', { class: 'access-steps' }, [
        el('li', null, ['「권한 요청」을 누르면 Google 시트의 ', el('b', { text: '「액세스 요청」' }), ' 화면이 새 탭으로 열려요.']),
        el('li', null, '같은 계정인지 확인하고, 하고 싶은 말을 적어 「요청」을 누르면 Google 이 시트 주인에게 메일로 알려요.'),
        el('li', null, '주인이 공유하면 이 화면이 1분 안에 저절로 보드로 바뀌어요. 바로 보려면 「다시 읽기」를 누르세요.'),
      ]),
      el('div', { class: 'access-acts' }, [
        url ? el('a', { class: 'btn primary', 'data-access-act': 'request', href: url, target: '_blank', rel: 'noopener',
          title: 'Google 시트의 「액세스 요청」 화면 — 요청은 Google 이 시트 주인에게 메일로 보내요' }, [svgIcon('M15 3h6v6M10 14 21 3M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6'), '권한 요청']) : null,
        el('button', { type: 'button', class: 'btn', 'data-access-act': 'reload', onclick: () => load() }, '다시 읽기'),
        SRC && SRC.signOut ? el('button', { type: 'button', class: 'btn', 'data-access-act': 'switch', onclick: () => SRC.signOut() }, '다른 계정으로 로그인') : null,
      ]),
      el('p', { class: 'access-foot faint small', text: '권한은 시트 주인이 정해요 — 이 화면은 권한을 주거나 공유 설정을 바꾸지 않아요. 회사 계정이 여럿이면 권한이 있는 계정으로 다시 로그인해 보세요.' }),
    ]))
  }

  /* ── 보기 · 주소 ── */
  function setUrl() {
    try {
      const u = new URL(location.href)
      if (S.view === 'list' || S.view === 'stats') u.searchParams.set('view', S.view); else u.searchParams.delete('view')
      if (S.view === 'board' && S.layout === 'rows') u.searchParams.set('layout', 'rows'); else u.searchParams.delete('layout') // (2026-12-10) 세로 보기
      if (S.open) u.searchParams.set('open', S.open); else u.searchParams.delete('open')
      if (S.space && S.space !== 'changes') u.searchParams.set('space', S.space); else u.searchParams.delete('space') // (v1.8)
      history.replaceState(null, '', u.pathname + (u.search ? u.search : '') + u.hash)
    } catch (e) { /* (file: 주소 등) */ }
  }
  function applyView() {
    const isList = S.view === 'list', isStats = S.view === 'stats'
    $('boardView').hidden = isList || isStats
    $('listView').hidden = !isList
    $('statsView').hidden = !isStats
    $('periodSeg').hidden = !isStats || !statsOn()
    document.body.classList.toggle('view-list', isList)
    document.body.classList.toggle('view-stats', isStats)
    Array.prototype.forEach.call(document.querySelectorAll('#viewSeg button'), (b) => b.setAttribute('aria-checked', String(b.getAttribute('data-view') === S.view)))
    // (2026-12-10) 보드 모양(가로 · 세로) — 보드 보기에서만
    $('layoutSeg').hidden = isList || isStats
    document.body.classList.toggle('layout-rows', S.layout === 'rows')
    Array.prototype.forEach.call(document.querySelectorAll('#layoutSeg button'), (b) => b.setAttribute('aria-checked', String(b.getAttribute('data-layout') === S.layout)))
  }
  function setView(v) {
    if (v !== 'list' && v !== 'board' && v !== 'stats') return
    S.view = v
    if (!EMBED) try { localStorage.setItem('change-board-view', v) } catch (e) { /* 없음 */ }
    applyView(); setUrl(); render()
  }
  // (2026-12-10) 보드 모양: 가로(cols — 기본) · 세로(rows). 고른 값은 이 기기에 남고(change-board-layout), 세로면 주소에 ?layout=rows
  const LAYOUTS = ['cols', 'rows']
  function setLayout(v) {
    if (!LAYOUTS.includes(v)) return
    S.layout = v
    if (!EMBED) try { localStorage.setItem('change-board-layout', v) } catch (e) { /* 없음 */ }
    applyView(); setUrl(); render()
  }

  /* ── 화면 밝기 ── */
  const THEMES = ['auto', 'light', 'dark'], THEME_KO = { auto: '자동', light: '밝게', dark: '어둡게' }
  function applyTheme(t) {
    if (t === 'light' || t === 'dark') document.documentElement.setAttribute('data-theme', t)
    else document.documentElement.removeAttribute('data-theme')
    const b = $('themeBtn')
    b.setAttribute('aria-label', '화면 밝기: ' + THEME_KO[t])
    b.title = '화면 밝기: ' + THEME_KO[t] + ' (눌러서 바꾸기)'
    redrawMermaid()
  }
  let theme = 'auto'
  try { theme = localStorage.getItem('change-board-theme') || 'auto' } catch (e) { theme = 'auto' }
  try { const q = new URLSearchParams(location.search).get('theme'); if (THEMES.includes(q)) theme = q } catch (e) { /* 없음 */ }
  if (!THEMES.includes(theme)) theme = 'auto'
  applyTheme(theme)
  $('themeBtn').addEventListener('click', () => {
    theme = THEMES[(THEMES.indexOf(theme) + 1) % THEMES.length]
    applyTheme(theme)
    try { localStorage.setItem('change-board-theme', theme) } catch (e) { /* 없음 */ }
  })
  if (window.matchMedia) { try { matchMedia('(prefers-color-scheme: dark)').addEventListener('change', redrawMermaid) } catch (e) { /* 옛 브라우저 */ } }

  /* ── 이벤트 ── */
  try {
    const q = new URLSearchParams(location.search)
    const saved = EMBED ? '' : localStorage.getItem('change-board-view')
    S.view = ['list', 'board', 'stats'].includes(q.get('view')) ? q.get('view') : ['list', 'stats'].includes(saved) ? saved : 'board' // (v1.13) 통계 보기
    const savedLayout = EMBED ? '' : localStorage.getItem('change-board-layout')
    S.layout = LAYOUTS.includes(q.get('layout')) ? q.get('layout') : LAYOUTS.includes(savedLayout) ? savedLayout : 'cols' // (2026-12-10) 세로 보기
    S.lvSort = localStorage.getItem('change-board-sort') || 'changed'
  } catch (e) { /* 없음 */ }
  applyView()
  $('viewSeg').addEventListener('click', (e) => { const b = e.target.closest('button[data-view]'); if (b && b.getAttribute('data-view') !== S.view) setView(b.getAttribute('data-view')) })
  $('layoutSeg').addEventListener('click', (e) => { const b = e.target.closest('button[data-layout]'); if (b && b.getAttribute('data-layout') !== S.layout) setLayout(b.getAttribute('data-layout')) })
  LIST_SORTS.forEach((o) => $('lvSort').appendChild(el('option', { value: o[0] }, o[1])))
  if (S.lvSort !== IMPACT.SORT[0] && !LIST_SORTS.some((o) => o[0] === S.lvSort)) S.lvSort = 'changed'
  $('lvSort').value = S.lvSort
  $('lvSort').addEventListener('change', (e) => { S.lvSort = e.target.value; try { localStorage.setItem('change-board-sort', S.lvSort) } catch (x) { /* 없음 */ } render() })
  $('lvChips').addEventListener('click', (e) => {
    const b = e.target.closest('button[data-stage]')
    if (!b) return
    const s = b.getAttribute('data-stage')
    S.lvStage = S.lvStage === s ? '' : s
    render()
    const on = $('lvChips').querySelector('[aria-pressed="true"]')
    if (on) { on.focus(); try { on.scrollIntoView({ block: 'nearest', inline: 'nearest' }) } catch (x) { /* 없음 */ } }
  })
  $('repoSel').addEventListener('change', (e) => { S.repo = e.target.value; render() })
  // (v1.13) 거르기: 기간(통계 보기) · 요청자 · 유형
  $('requesterSel').addEventListener('change', (e) => setRequester(e.target.value))
  $('typeSel').addEventListener('change', (e) => setType(e.target.value))
  $('levelSel').addEventListener('change', (e) => { S.level = e.target.value; render() }) // (v1.38)
  $('periodSeg').addEventListener('click', (e) => {
    const b = e.target.closest('button[data-period]')
    if (!b) return
    S.period = b.getAttribute('data-period')
    document.querySelectorAll('#periodSeg button').forEach((x) => x.setAttribute('aria-checked', String(x === b)))
    render()
  })
  let qt = null
  $('query').addEventListener('input', (e) => { clearTimeout(qt); const v = e.target.value; qt = setTimeout(() => { S.q = v; render() }, 120) })
  $('clearFilter').addEventListener('click', () => {
    S.only = null; S.repo = ''; S.q = ''; S.requester = ''; S.type = ''; S.level = ''; S.period = 'all'; $('repoSel').value = ''; $('query').value = ''
    document.querySelectorAll('#periodSeg button').forEach((x) => x.setAttribute('aria-checked', String(x.getAttribute('data-period') === 'all')))
    render()
  })
  $('refreshBtn').addEventListener('click', () => load())
  // (v1.8) 칸 · 종 · 알림 켜기 · 새 요청 종류
  $('spaces').addEventListener('click', (e) => { const b = e.target.closest('button[data-space]'); if (b) setSpace(b.getAttribute('data-space')) })
  $('spaces').addEventListener('keydown', (e) => {
    if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return
    const b = e.target.closest('button[data-space]')
    if (!b) return
    const vis = SPACES.filter((x) => $('spTab-' + x) && !$('spTab-' + x).hidden) // (v1.14) 숨은 칸(조사)은 건너뜀
    const i = vis.indexOf(b.getAttribute('data-space')), j = (i + (e.key === 'ArrowRight' ? 1 : vis.length - 1)) % vis.length
    setSpace(vis[j]); $('spTab-' + vis[j]).focus()
  })
  $('bellBtn').addEventListener('click', () => { const w = S.asks.some(askOpen); setSpace(w || !unreadQa().length ? 'asks' : 'qa', { focus: true }) })
  $('notifyBtn').addEventListener('click', toggleNotify)
  $('nrKind').addEventListener('change', () => { syncKind(); saveDraft() })
  $('drawerFreshBtn').addEventListener('click', () => { if (S.open) renderDrawer(true) })
  document.querySelectorAll('[data-close]').forEach((n) => n.addEventListener('click', closeDetail))
  // (v1.3) 새 요청 서랍 · 첨부(서랍이 열려 있는 동안 화면 어디에든 끌어다 놓기)
  $('newReqBtn').addEventListener('click', (e) => openNew(e.currentTarget))
  document.querySelectorAll('[data-nr-close]').forEach((n) => n.addEventListener('click', closeNew))
  $('nrSend').addEventListener('click', () => sendNew())
  $('nrSkip').addEventListener('click', () => sendNew({ skipFiles: true }))
  $('nrPick').addEventListener('click', () => $('nrFile').click())
  $('nrFile').addEventListener('change', (e) => { addFiles(e.target.files); e.target.value = '' })
  $('nrRepo').addEventListener('change', saveDraft)
  $('nrReview').addEventListener('change', saveDraft)
  $('nrText').addEventListener('input', () => { saveDraft(); fillNewFoot() })
  $('nrLinks').addEventListener('input', () => { saveDraft(); fillNewFoot() })
  // (v1.4) 음성: 녹음 · 멈추기 · 다시 녹음(같은 단추) · 지우기. 보내지 않은 녹음이 있으면 페이지를 떠나기 전에 묻는다(녹음은 이 탭에만 있다)
  $('nrRec').addEventListener('click', () => { if (VO.rec && VO.rec.recorder) stopVoice(); else startVoice() })
  $('nrVDel').addEventListener('click', deleteVoice)
  window.addEventListener('beforeunload', (e) => { if (NR.voice || (VO.rec && VO.rec.recorder)) { e.preventDefault(); e.returnValue = '' } })
  $('nrText').addEventListener('keydown', (e) => { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); sendNew() } })
  let dragDepth = 0
  const hasFiles = (e) => !!(e.dataTransfer && Array.prototype.indexOf.call(e.dataTransfer.types || [], 'Files') >= 0)
  document.addEventListener('dragenter', (e) => { if (!NR.open || NR.sending || !hasFiles(e)) return; e.preventDefault(); dragDepth++; document.body.classList.add('dragging') })
  document.addEventListener('dragover', (e) => { if (!NR.open || NR.sending || !hasFiles(e)) return; e.preventDefault(); e.dataTransfer.dropEffect = 'copy' })
  document.addEventListener('dragleave', (e) => { if (!NR.open || !hasFiles(e)) return; dragDepth = Math.max(0, dragDepth - 1); if (!dragDepth) document.body.classList.remove('dragging') })
  document.addEventListener('drop', (e) => { if (!NR.open || !hasFiles(e)) return; e.preventDefault(); dragDepth = 0; document.body.classList.remove('dragging'); addFiles(e.dataTransfer.files) })
  // (2026-12-06) 붙여 넣기 — 서랍이 열려 있으면 클립보드의 그림(파일)을 첨부에 넣는다. 글쇠 안내: 맥 · 아이폰 · 아이패드 ⌘V, 나머지 Ctrl+V, 손가락만 쓰는 화면은 길게 누르기
  document.addEventListener('paste', onPaste)
  {
    const mm = (q) => !!(window.matchMedia && window.matchMedia(q).matches)
    const touch = mm('(pointer: coarse)') && !mm('(any-pointer: fine)')
    const k = $('nrPasteKey')
    k.textContent = touch ? '칸을 길게 눌러 「붙여넣기」' : /Mac|iPhone|iPad|iPod/i.test(navigator.platform || navigator.userAgent || '') ? '⌘V' : 'Ctrl+V'
    k.classList.toggle('touch', touch)
  }
  document.addEventListener('keydown', (e) => { if (e.key !== 'Escape') return; if (NR.open) closeNew(); else if (S.open) closeDetail() })
  if (S.preview) { $('previewBadge').hidden = false; $('refreshBtn').title = '미리 보기는 다시 읽지 않습니다' }
  const idle = () => !!(SRC && SRC.idle && SRC.idle()) // (v1.33) 끼운 화면이 가려져 있으면 읽지 않는다
  setInterval(() => { if (!document.hidden && !S.preview && !idle()) load() }, REFRESH_MS)
  setInterval(() => { if (S.readOk) { renderHeader(); tick() } }, 20000)
  setInterval(pollQueues, QUEUE_MS) // (v1.8) 「승인 요청」 · 「질문」만 — 숨은 탭은 알림을 켠 때만
  document.addEventListener('visibilitychange', () => { if (!document.hidden && !S.preview && Date.now() - S.lastRead > REFRESH_MS) load() })
  /* (v1.27 progress-readable) 열어 둔 탭은 데이터만 다시 읽고 코드는 옛 판 그대로였다 — 배포판 옆 version.json 의 판 번호를 5분마다 · 다시 볼 때
     견주어 다르면: 숨은 탭이고 쓰던 것이 없으면 스스로 새로 고침, 아니면 「새로 고침」 띠. 같은 판으로는 10분에 한 번만 스스로 다시 연다(CDN 이
     옛 페이지를 줄 때 되풀이하지 않게). */
  const BUILD = str(CFG.build)
  let newBuild = ''
  const editing = () => !!(S.open || NR.open || NR.sending || NR.voice || NR.files.length || (VO.rec && VO.rec.recorder) || document.querySelector('dialog[open]') || S.touched)
  // 연 뒤로 무엇이든 적거나 붙였거나 요청 서랍을 연 탭은 스스로 새로 고치지 않는다(닫아 둔 서랍의 글 · 첨부는 메모리에만 있을 수 있음) — 띠만
  for (const ev of ['input', 'change', 'drop', 'paste']) document.addEventListener(ev, (e) => { if (!(e.target.closest && e.target.closest('.tv'))) S.touched = true }, true)
  function applyBuild() {
    if (!newBuild) return
    $('updateBar').hidden = false
    if (document.hidden) reloadBuild()
  }
  // 새 판으로 스스로 다시 연다(같은 판으로는 10분에 한 번) → 열었으면 true. 틀어 둔 TV 모드는 한 바퀴가 끝날 때 부른다 — 누를 사람이 없다
  function reloadBuild() {
    if (!newBuild || editing()) return false
    try {
      const k = 'cb-build-tried', p = (sessionStorage.getItem(k) || '').split(' ')
      if (p[0] === newBuild && Date.now() - +p[1] < 600000) return false
      sessionStorage.setItem(k, newBuild + ' ' + Date.now())
    } catch (e) { return false }
    location.reload()
    return true
  }
  function checkBuild() {
    if (!BUILD || newBuild) { applyBuild(); return }
    fetch('version.json?t=' + Date.now(), { cache: 'no-store' }).then((r) => (r.ok ? r.json() : null))
      .then((v) => { if (v && str(v.build) && str(v.build) !== BUILD) { newBuild = str(v.build); applyBuild() } }).catch(() => {})
  }
  if (BUILD && !S.preview) {
    $('updateBtn').addEventListener('click', () => location.reload())
    setInterval(checkBuild, Number(window.CB_BUILD_MS) || 300000)
    document.addEventListener('visibilitychange', checkBuild)
  }

  // (v1.33) 바깥 코드(시험 · 끼운 화면)가 보기 · 거르기를 바꿀 때 쓰는 것 — 사람이 단추를 누른 것과 같은 함수만
  const VIEW = { render, applyView, colOf, applyTheme, tpKinds: TP_KINDS, tp: (week) => { S.tpSel = week ? { unit: '주', from: week, kind: '', type: '' } : null; renderThroughput() }, reveal, reqs: () => renderReqLedger(), drawer: () => renderDrawer(true) }
  // 시험 · 화면 사진용 손잡이(데이터를 바꾸지 않는다)
  window.__cb = { ui: VIEW, pics: PICS, journal: JOURNAL, tv: TV, atlas: ATLAS, specs: SPECS, values: VALUES, effort: EFFORT, rules: RULES, impact: IMPACT, cs: { state: S.cs, load: csLoad, wikiPick: csWikiPick }, state: S, nr: NR, voice: VO, refresh: load, open: openDetail, close: closeDetail, openNew: () => openNew(null), space: setSpace, pollQueues, md: (t) => { const c = []; return blocks(String(t).split('\n'), c) }, links: { attachments, recordLinks, lineLinks },
    fail: { reasons: failReasons, desc: stageDesc, summary: failSummary, normPr, ciText },
    stats: { parseRounds, parseActs, parseVideoStat, statsVisible, statsOn },  // (v1.13)
    throughput: { fromSheet: tpFromSheet, fromSnap: tpFromSnap, count: tpCount, events: tpEvents } } // (v1.21)
  if (!SRC) { errBanner('데이터 출처가 없어요 — tools/build.mjs 로 만든 화면을 여세요.'); return }
  load()
})()
