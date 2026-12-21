// (CS) 「현장 · CS」 메뉴용 가짜 Google · 가짜 CS 시트 · 위키 — test-cs.mjs(시험)와 record-cs.mjs(영상 녹화)가 함께 쓴다.
// (CS) 「현장 · CS」 메뉴 시험 — 빌드한 배포판을 가짜 Google(GIS · userinfo · Sheets · Drive)으로 연다(실제 Google 로그인 · 실제 CS 시트 없음).
//   node dashboard/tools/test-cs.mjs [--shots <폴더>]   (기본: openspec/changes/cs-domain-orchestrator-wiki/e2e)
// 보는 것: cs · sales · 역할 없음 · 「역할」 탭 없음의 메뉴 가림 / 칸반(접수 · 처리중 · 해결 · 보류 · 접수함 대기 카드) · 목록 · 사이트 거르기 · 찾기 · 자세히 /
// 이슈 올리기(접수함 새 줄 · 지문 · 이슈 번호 꼴) · 질문 칸(출처 화면 · 읽기 등급 · 확인 비움) · 위키(드라이브 읽기 동의 · 거절해도 나머지 그대로 · 블로그 · 상대 링크 ·
// HTML 비실행 · 초안 보내기 = _inbox 새 파일) · sales 는 읽기 전용(쓰기 단추 없음 · 요청 없음) · 공유받지 않은 계정(403) 안내 · 폴러 꺼짐 안내 ·
// 휴대폰 390 폭에서 넘치지 않음(밝게 · 어둡게). 사진은 change 폴더 e2e/ 에 남는다.
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import crypto from 'node:crypto'
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { example, toSheet, ROLES_HEAD } from './example.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const DASH = path.dirname(HERE)
const argv = process.argv.slice(2)
const SHOTS = path.resolve(argv.includes('--shots') ? argv[argv.indexOf('--shots') + 1] : process.argv[1].endsWith('test-maintenance.mjs') ? fs.mkdtempSync(path.join(os.tmpdir(), 'cb-mc-')) : path.join(DASH, '..', 'openspec', 'changes', 'cs-domain-orchestrator-wiki', 'e2e'))
const PW = process.env.PW || 'playwright'
const MERMAID_JS = process.env.MERMAID_JS || path.join(DASH, 'node_modules/mermaid/dist/mermaid.min.js')
const MERMAID_URL = 'https://cdn.jsdelivr.net/npm/mermaid@11.12.2/dist/mermaid.min.js'
const { chromium } = await import(PW)

const TMP = fs.mkdtempSync(path.join(os.tmpdir(), 'cb-cs-test-'))
const OUT = path.join(TMP, 'change-board')
const FACT = 'FACTORYSHEET000000000000', CSID = 'CSSHEET0000000000000000', WIKI = 'WIKIFOLDER00000000000000', INBOX = 'INBOXFOLDER0000000000000'
execFileSync('node', [path.join(HERE, 'build.mjs'), OUT, '--client-id', 'test.apps.googleusercontent.com', '--sheet-id', FACT, '--cs-sheet-id', CSID, '--cs-wiki-folder-id', WIKI,
  '--domain', 'example.invalid', '--base', '/change-board/'], { stdio: 'inherit', env: { ...process.env, CS_GITHUB_ORG: 'example-org' } })
fs.mkdirSync(SHOTS, { recursive: true })
const ORIGIN = 'https://www.example.invalid/change-board/'
const NOW = Date.parse('2026-12-21T01:00:00Z')
const WRITE_SCOPE = 'https://www.googleapis.com/auth/spreadsheets'
const DRIVE_FILE = 'https://www.googleapis.com/auth/drive.file'
const DRIVE_READ = 'https://www.googleapis.com/auth/drive.readonly'
const person = (email, name) => ({ email, hd: 'example.invalid', name, email_verified: true })
const CS_USER = person('cs@example.invalid', '김현장'), SALES_USER = person('sales@example.invalid', '이영업'), NOBODY = person('nobody@example.invalid', '박무역'), HELP_NOROLE = person('x@example.invalid', '최없음')

// ---------- 가짜 CS 시트 · 위키 ----------
const SP_HEAD = ['지원ID', '사이트ID', '날짜', '증상', '원인', '조치', '올리기 전 판', '올린 판', '담당', '결과', '남은 위험', '관련 위키 문서', '출처', '상태', '접수자', '정정 대상', '옛 번호', '지문', '처리상태', '이슈ID']
const IN_HEAD = ['접수시각', '사이트ID', '날짜', '증상', '원인', '조치', '판', '남은 위험', '접수자', '출처', '지문', '처리', '처리 메모', '이슈ID']
const Q_HEAD = ['질문ID', '시각', '출처', '접수자', '등급', '질문', '확인', '마감', '상태', '답', '근거', '처리 시각']
const site = (id, cu, name) => [id, cu, name, '제품A(가상)', '4.2', '2026-06-13', '', '', '', '', '예제 CS', '운영', '2026-06-13', '2026-06-13']
const sp = (id, st, date, sym, cause, act, a, b, src, state, who, fp, handling, issue = '') => [id, st, date, sym, cause, act, a, b, '', '', '', '', src, state, who, '', '', fp, handling, issue]
function csBook(now = NOW) {
  const beat = new Date(now - 60000).toISOString().replace('Z', '+00:00')
  return {
    '사이트': [['사이트ID', '고객ID', '사이트명', '제품', '설치 판', '판 설치일', '아키텍처 요약', 'DB 종류·확장', '문서 폴더', '위키 문서', '담당자', '상태', '등록일', '수정일'],
      site('ST-0001', 'CU-0101', '가나정밀 창원 2공장(가상)'), site('ST-0002', 'CU-0101', '가나정밀 창원 1공장(가상)'), site('ST-0003', 'CU-0102', '다라물산 김해 1공장(가상)')],
    '지원이력': [SP_HEAD,
      sp('SP-0001', 'ST-0003', '2026-12-01', '5단계 인덱스 재생성이 4시간 걸림', '인덱스가 마지막 단계에서 한꺼번에 생김', '연동 배치를 멈추고 인덱스를 미리 만듦', '4.2', '4.3', '현장', '확인됨', '김작업', 'a1', '해결'),
      sp('SP-0002', 'ST-0001', '2026-12-02', '백업이 디스크 부족으로 70%에서 멈춤', '', '디스크를 확보하고 다시 백업', '4.1', '4.2', '현장', '현장등록', '박현장', 'a2', '처리중'),
      sp('SP-0003', 'ST-0003', '2026-12-20', '4.3 올리기 잠금 대기', '야간 연동 배치', '', '4.2', '4.3', '원격', '현장등록', '오케스트레이터', 'a3', '접수', 'IS-0101'),
      sp('SP-0004', 'ST-0002', '2026-12-03', (process.env.CS_DEMO_CLEAN ? '저녁 시간대 로그인이 느림' : '로그인 느림(<script>alert(1)</script>)'), '', '세션 시간 늘림', '', '', '전화', '확인됨', '김작업', 'a4', '보류'),
      sp('SP-0005', 'ST-0002', '2026-12-04', '취소된 건', '', '', '', '', '전화', '취소됨', '김작업', 'a5', '접수')],
    '접수함': [IN_HEAD,
      ['2026-12-21T09:30:00+09:00', 'ST-0001', '2026-12-21', '새벽 배치가 멈춤', '', '재시작', '4.2', '', '박현장', '원격', 'f1', '', '', ''],
      ['2026-12-20T09:30:00+09:00', 'ST-9999', '2026-12-20', '없는 사이트 건', '', '조치', '', '', '박현장', '원격', 'f2', '거절', '사이트ID \'ST-9999\' 가 사이트 탭에 없어요', '']],
    '질문': [Q_HEAD,
      ['Q-1221090000', '2026-12-21T09:00:00+09:00', '화면', '김현장', '읽기', 'ST-0003 판 올리기에서 걸리는 것?', '', '2026-12-21T09:02:00+09:00', '답함', '배치를 먼저 멈추세요.\n\n- 자세한 절차: playbooks/db-upgrade.md', 'ST-0003\nplaybooks/db-upgrade.md', '2026-12-21T09:00:30+09:00'],
      ['Q-0009', '2026-12-21T08:00:00+09:00', '대화', '김작업', '현장', '다른 사람이 AI CTO 로 물은 것', '', '', '답함', '다른 줄', '', ''],
    ],
    '설정': [['항목', '값'], ['폴러 마지막 시각', beat]],
  }
}
const WIKI_FILES = {
  'index.md': ('---\nid: index\ntype: index\ntitle: CS 위키\n---\n# CS 위키\n\n- [사이트 메모](sites/st-0003.md)\n- [판 올리기 절차](playbooks/db-upgrade.md)\n' + (process.env.CS_DEMO_CLEAN ? '' : '- [HTML 시험](playbooks/xss.md)\n')),
  'sites/st-0003.md': '---\nid: site-st0003\ntype: site\ntitle: 다라물산 김해 1공장(가상)\nsummary: 폐쇄망\nsites: [ST-0003]\nstatus: verified\n---\n야간 연동 배치가 DB 를 붙잡아요. [절차](../playbooks/db-upgrade.md) 를 먼저 보세요.\n\n```mermaid\nflowchart LR\n  A[연동 멈춤] --> B[올리기]\n```\n',
  'playbooks/db-upgrade.md': '---\nid: pb-upgrade\ntype: playbook\ntitle: 4.3 판 올리기\nstatus: verified\n---\n1. 연동 배치를 멈춘다\n2. 백업한다\n',
  'playbooks/xss.md': '---\nid: xss\ntype: case\ntitle: HTML 시험\nstatus: draft\n---\n<script>window.__pwned=1</script>\n<img src=x onerror="window.__pwned=2">\n[나쁜 링크](javascript:window.__pwned=3)\n',
  '_inbox/draft-1.md': '---\nid: d1\ntype: case\ntitle: 초안 하나\nstatus: draft\nsource: field\n---\n확정 전 초안\n',
}
const FOLDERS = { [WIKI]: [['SUBS', 'sites', 'folder'], ['SUBP', 'playbooks', 'folder'], [INBOX, '_inbox', 'folder'], ['F-index', 'index.md']], SUBS: [['F-st3', 'st-0003.md']], SUBP: [['F-db', 'db-upgrade.md']].concat(process.env.CS_DEMO_CLEAN ? [] : [['F-xss', 'xss.md']]), [INBOX]: [['F-d1', 'draft-1.md']] }
const FILE_BY_ID = { 'F-index': 'index.md', 'F-st3': 'sites/st-0003.md', 'F-db': 'playbooks/db-upgrade.md', 'F-xss': 'playbooks/xss.md', 'F-d1': '_inbox/draft-1.md' }
const colN = (s) => [...s].reduce((n, ch) => n * 26 + ch.charCodeAt(0) - 64, 0)
function rangeOf(book, r) {
  const m = /^'([^']+)'(?:!([A-Z]+)(\d+)?(?::([A-Z]+)(\d+)?)?)?$/.exec(r)
  if (!m || !book[m[1]]) return null
  const tab = book[m[1]]
  let rows = tab
  if (m[2]) { const c0 = colN(m[2]) - 1, r0 = (m[3] ? +m[3] : 1) - 1, c1 = colN(m[4] || m[2]) - 1, r1 = m[5] ? +m[5] - 1 : tab.length - 1; rows = tab.slice(r0, r1 + 1).map((x) => x.slice(c0, c1 + 1)) }
  rows = rows.map((x) => { const y = x.slice(); while (y.length && (y[y.length - 1] === '' || y[y.length - 1] == null)) y.pop(); return y })
  while (rows.length && !rows[rows.length - 1].length) rows.pop()
  return { range: r, majorDimension: 'ROWS', values: rows }
}
const rolesRows = (rows) => rows // 역할 탭 줄: [이메일, 이름, po, uiux, architect, sales, cs]
const ROLE_ROWS = [['po@example.invalid', '하윤', true, true, true, false, false], ['cs@example.invalid', '김현장', false, false, false, false, true], ['sales@example.invalid', '이영업', false, false, false, true, false],
  ['both@example.invalid', '박둘다', false, false, false, true, true]]


export { TMP, OUT, SHOTS, ORIGIN, NOW, WRITE_SCOPE, DRIVE_FILE, DRIVE_READ, CS_USER, SALES_USER, NOBODY, HELP_NOROLE, FACT, CSID, WIKI, INBOX, ROLE_ROWS, chromium }
export function csBook0() { return csBook() }
export async function stand(ctx, opt = {}) {
  const st = { who: opt.who || CS_USER, cs: opt.csBook || csBook(), fact: toSheet(example(NOW)), csAppends: [], csReads: 0, csDeny: !!opt.csDeny, driveReqs: [], uploads: [], factWrites: 0, mermaid: 0 }
  if (opt.noRolesTab) delete st.fact['역할']; else st.fact['역할'] = [ROLES_HEAD, ...ROLE_ROWS.map((r) => r.slice())]
  if (opt.roles) st.fact['역할'] = [ROLES_HEAD, ...opt.roles.map((r) => r.slice())]
  await ctx.route(`${ORIGIN}**`, (r) => {
    const u = new URL(r.request().url()); const f = u.pathname.replace('/change-board/', '') || 'index.html'; const file = path.join(OUT, f)
    if (!fs.existsSync(file)) return r.fulfill({ status: 404, body: '' })
    r.fulfill({ status: 200, contentType: f.endsWith('.html') ? 'text/html; charset=utf-8' : f.endsWith('.js') ? 'text/javascript; charset=utf-8' : f.endsWith('.png') ? 'image/png' : 'application/json', body: fs.readFileSync(file) })
  })
  await ctx.route('https://accounts.google.com/gsi/client', (r) => r.fulfill({ contentType: 'text/javascript', body: `
    window.google = window.google || {};
    google.accounts = { oauth2: { initTokenClient: function (o) { return { requestAccessToken: function (over) {
      (window.__gisReqs = window.__gisReqs || []).push(over || {});
      var scope = (over && over.scope) || o.scope;
      setTimeout(function () {
        if (over && over.prompt === 'none') { o.callback({ access_token: 'tok-1', expires_in: 3600, scope: o.scope }); return; }
        var g = window.__gisGranted = window.__gisGranted || o.scope.split(' ');
        var want = scope.split(' ');
        if (want.indexOf(${JSON.stringify(DRIVE_READ)}) >= 0 && window.__driveMode === 'denied') { o.callback({ access_token: 'tok-1', expires_in: 3600, scope: g.join(' ') }); return; }
        want.forEach(function (x) { if (x && g.indexOf(x) < 0) g.push(x); });
        o.callback({ access_token: 'tok-2', expires_in: 3600, scope: g.join(' ') });
      }, 30);
    } }; }, revoke: function (t, cb) { if (cb) cb(); } } };` }))
  await ctx.route('https://www.googleapis.com/oauth2/v3/userinfo', (r) => r.fulfill({ json: st.who }))
  await ctx.route(MERMAID_URL, (r) => { st.mermaid++; return r.fulfill({ status: 200, headers: { 'content-type': 'application/javascript; charset=utf-8', 'access-control-allow-origin': '*' }, body: fs.readFileSync(MERMAID_JS) }) })
  await ctx.route(/^https:\/\/i\.ytimg\.com\//, (r) => r.fulfill({ contentType: 'image/svg+xml', body: '<svg xmlns="http://www.w3.org/2000/svg" width="4" height="4"/>' }))
  await ctx.route('https://sheets.googleapis.com/**', async (r) => {
    const req = r.request(), u = new URL(req.url()), p = decodeURIComponent(u.pathname)
    const auth = req.headers().authorization
    assert.ok(/^Bearer tok-[12]$/.test(auth || ''), auth)
    const isCs = p.startsWith(`/v4/spreadsheets/${CSID}`), isFact = p.startsWith(`/v4/spreadsheets/${FACT}`)
    assert.ok(isCs || isFact, p)
    if (isFact) {
      if (req.method() !== 'GET') {
        st.factWrites++
        if (!opt.forward || st.factoryDeny) return r.fulfill({ status: 403, json: { error: { code: 403 } } })
        assert.ok(p.endsWith("/values/'받은 사건'!A:E:append"))
        const row = req.postDataJSON().values[0]
        st.fact['받은 사건'].push(row)
        if (st.lostReply) return r.abort()
        return r.fulfill({json:{updates:{}}})
      }
      if (/sheets\(/.test(u.searchParams.get('fields') || '')) return r.fulfill({ json: { properties: { title: 'change 보드' }, sheets: Object.keys(st.fact).map((t) => ({ properties: { title: t } })) } })
      const vm = /\/values\/(.+)$/.exec(p)
      if (vm) { const v = rangeOf(st.fact, vm[1]); return v ? r.fulfill({ json: v }) : r.fulfill({ status: 400, json: {} }) }
      if (p.endsWith('/values:batchGet')) return r.fulfill({ json: { valueRanges: u.searchParams.getAll('ranges').map((x) => rangeOf(st.fact, x) || { values: [] }) } })
      return r.fulfill({ status: 404, json: {} })
    }
    if (st.csDeny) return r.fulfill({ status: 403, json: { error: { code: 403, message: 'The caller does not have permission' } } })
    if (req.method() === 'POST') {
      const m = /\/values\/(.+):append$/.exec(p)
      assert.ok(m && /^(?:'접수함'!A:[NK]|'질문'!A:H)$/.test(m[1]), 'only 접수함 · 질문 appends: ' + p)
      const body = JSON.parse(req.postData() || '{}')
      st.csAppends.push({ tab: m[1].slice(1, 4).replace(/'.*/, ''), raw: m[1], query: Object.fromEntries(u.searchParams), row: body.values[0] })
      if (st.writeDeny) return r.fulfill({ status: 403, json: { error: { code: 403, message: 'protected' } } })
      const tab = /접수함/.test(m[1]) ? '접수함' : '질문'
      st.cs[tab].push(body.values[0].concat(Array(14).fill('')).slice(0, tab === '접수함' ? 14 : 12))
      if (st.lostCsReply) return r.abort()
      return r.fulfill({ json: { updates: { updatedRange: `'${tab}'!A9:N9` } } })
    }
    st.csReads++
    st.csRanges = u.searchParams.getAll('ranges')
    if (opt.noMirror && st.csRanges.some(x => x.includes('고객거울'))) return r.fulfill({status:400,json:{}})
    if (p.endsWith('/values:batchGet')) return r.fulfill({ json: { valueRanges: u.searchParams.getAll('ranges').map((x) => rangeOf(st.cs, x) || { values: [] }) } })
    return r.fulfill({ status: 404, json: {} })
  })
  await ctx.route(/^https:\/\/www\.googleapis\.com\/(upload\/)?drive\/v3\/files/, async (r) => {
    const req = r.request(), u = new URL(req.url()), p = u.pathname, auth = req.headers().authorization
    const H = { 'access-control-allow-origin': '*' }
    st.driveReqs.push([req.method(), p, auth, u.searchParams.get('q') || ''])
    if (req.method() === 'POST' && p === '/upload/drive/v3/files') { st.uploads.push(req.postData() || ''); return r.fulfill({ headers: H, json: { id: 'NEWFILE', name: 'x.md' } }) }
    const mm = /\/drive\/v3\/files\/([^/]+)$/.exec(p)
    if (mm && u.searchParams.get('alt') === 'media') return r.fulfill({ headers: H, contentType: 'text/markdown; charset=utf-8', body: WIKI_FILES[FILE_BY_ID[mm[1]]] || '' })
    if (p === '/drive/v3/files') {
      const q = u.searchParams.get('q') || ''
      const parent = /'([^']+)' in parents/.exec(q)
      if (/name = '_inbox'/.test(q)) return r.fulfill({ headers: H, json: { files: [{ id: INBOX }] } })
      const items = (FOLDERS[parent && parent[1]] || []).map((x) => ({ id: x[0], name: x[1], mimeType: x[2] === 'folder' ? 'application/vnd.google-apps.folder' : 'text/markdown' }))
      return r.fulfill({ headers: H, json: { files: items } })
    }
    r.fulfill({ status: 404, headers: H, json: {} })
  })
  return st
}
