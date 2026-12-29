// (CS) 「현장 · CS」 메뉴용 가짜 Google · 가짜 CS 시트 · 위키 — test-cs.mjs(시험)와 record-cs.mjs(영상 녹화)가 함께 쓴다.
// (CS) 「현장 · CS」 메뉴 시험 — 빌드한 배포판을 가짜 Google(GIS · userinfo · Sheets · Drive)으로 연다(실제 Google 로그인 · 실제 CS 시트 없음).
//   node dashboard/tools/test-cs.mjs [--shots <폴더>]   (기본: dashboard/shots/cs)
// 보는 것: cs · sales · 역할 없음 · 「역할」 탭 없음의 메뉴 가림 / 칸반(접수 · 처리중 · 해결 · 보류 · 접수함 대기 카드) · 목록 · 사이트 거르기 · 찾기 · 자세히 /
// 이슈 올리기(접수함 새 줄 · 지문 · 이슈 번호 꼴) · 질문 칸(출처 화면 · 읽기 등급 · 확인 비움) · 위키(드라이브 읽기 동의 · 거절해도 나머지 그대로 · 블로그 · 상대 링크 ·
// HTML 비실행 · 초안 보내기 = _inbox 새 파일) · sales 는 읽기 전용(쓰기 단추 없음 · 요청 없음) · 공유받지 않은 계정(403) 안내 · 폴러 꺼짐 안내 ·
// 휴대폰 390 폭에서 넘치지 않음(밝게 · 어둡게). 사진은 shots/cs/ 에 남는다.
// (cs-customer-wiki-model) 위키 범위 — 일반(general/…) · 고객사 전용(customers/<CU>/…) 칩 · 묶음 · 범위 거르기 · 범위 어긋남 경고 · 「설정」 탭 위키 폴더 줄로 따로 걷기 ·
// 고객사 폴더만 공유받은 영업 담당(가짜 드라이브가 보이는 ID 만 답함) · 「고객거울」 탭(없으면 ID 만) · 초안 앞머리 scope · customer.
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import crypto from 'node:crypto'
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { playwrightPath, mermaidPath } from './deps.mjs'
import { example, toSheet, ROLES_HEAD } from './example.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const DASH = path.dirname(HERE)
const argv = process.argv.slice(2)
const SHOTS = path.resolve(argv.includes('--shots') ? argv[argv.indexOf('--shots') + 1] : process.argv[1].endsWith('test-maintenance.mjs') ? fs.mkdtempSync(path.join(os.tmpdir(), 'cb-mc-')) : path.join(DASH, 'shots', 'cs'))
const PW = playwrightPath()
const MERMAID_JS = mermaidPath()
const MERMAID_URL = 'https://cdn.jsdelivr.net/npm/mermaid@11.12.2/dist/mermaid.min.js'
const { chromium } = await import(PW)

const TMP = fs.mkdtempSync(path.join(os.tmpdir(), 'cb-cs-test-'))
const OUT = path.join(TMP, 'change-board')
const FACT = 'FACTORYSHEET000000000000', CSID = 'CSSHEET0000000000000000', WIKI = 'WIKIFOLDER00000000000000', INBOX = 'INBOXFOLDER0000000000000'
execFileSync('node', [path.join(HERE, 'build.mjs'), OUT, '--client-id', 'test.apps.googleusercontent.com', '--sheet-id', FACT, '--cs-sheet-id', CSID, '--cs-wiki-folder-id', WIKI,
  '--domain', 'example.com', '--base', '/change-board/'], { stdio: 'inherit' })
fs.mkdirSync(SHOTS, { recursive: true })
const ORIGIN = 'https://www.example.com/change-board/'
const NOW = Date.parse('2026-12-21T01:00:00Z')
const WRITE_SCOPE = 'https://www.googleapis.com/auth/spreadsheets'
const DRIVE_FILE = 'https://www.googleapis.com/auth/drive.file'
const DRIVE_READ = 'https://www.googleapis.com/auth/drive.readonly'
const person = (email, name) => ({ email, hd: 'example.com', name, email_verified: true })
const CS_USER = person('cs@example.com', '김현장'), SALES_USER = person('sales@example.com', '이영업'), NOBODY = person('nobody@example.com', '박무역'), HELP_NOROLE = person('x@example.com', '최없음')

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
      ['Q-1221090000', '2026-12-21T09:00:00+09:00', '화면', '김현장', '읽기', 'ST-0003 판 올리기에서 걸리는 것?', '', '2026-12-21T09:02:00+09:00', '답함', '배치를 먼저 멈추세요.\n\n- 자세한 절차: general/playbooks/db-schema-upgrade.md', 'ST-0003\ngeneral/playbooks/db-schema-upgrade.md', '2026-12-21T09:00:30+09:00'],
      ['Q-0009', '2026-12-21T08:00:00+09:00', '대화', '김작업', '현장', '다른 사람이 물은 것', '', '', '답함', '다른 줄', '', ''],
    ],
    '설정': [['항목', '값'], ['폴러 마지막 시각', beat],
      // (cs-customer-wiki-model) 위키 폴더 줄 — 항목 = 「위키 폴더 」 + 위키 경로 접두(끝 / 포함), 값 = 드라이브 폴더 ID
      ['위키 폴더 general/', GEN], ['위키 폴더 customers/CU-0101/', CU1], ['위키 폴더 customers/CU-0102/', CU2]],
    // 「고객거울」 — 영업 고객 탭을 CS 시트로 비춘 것(가상)
    '고객거울': [['고객ID', '고객명', '업종', '지역', '담당 영업', '고객 담당자', '등록일'],
      ['CU-0101', '가나정밀(가상)', '정밀가공', '창원', '이영업', '(가상) 김담당', '2026-06-01'],
      ['CU-0102', '다라물산(가상)', '유통', '김해', '이영업', '(가상) 박담당', '2026-06-02']],
  }
}
// ---------- 가짜 위키(드라이브) — 새 꼴: general/… 일반 · customers/<CU>/… 고객사 전용 · 루트 index.md · map.md(색인) · _inbox/…(초안) ----------
const CLEAN = !!process.env.CS_DEMO_CLEAN
const GEN = 'GENFOLDER000000000000000', CUST = 'CUSTFOLDER00000000000000', CU1 = 'CU0101FOLDER000000000000', CU2 = 'CU0102FOLDER000000000000'
const WIKI_FILES = {
  'index.md': '---\nid: index\ntype: index\ntitle: CS 위키\nscope: general\n---\n# CS 위키\n\n## 일반\n\n- [DB 스키마 올리기 절차](general/playbooks/db-schema-upgrade.md)\n- [4.3 판 안내](general/releases/4.3.md)\n'
    + (CLEAN ? '' : '- [HTML 시험](general/playbooks/xss.md)\n') + '\n## 고객사\n\n- [CU-0101 가나정밀(가상)](customers/CU-0101/customer.md)\n- [CU-0102 다라물산(가상)](customers/CU-0102/index.md)\n',
  'map.md': '---\nid: map\ntype: map\ntitle: 위키 지도\n---\n# 위키 지도\n\n```mermaid\nflowchart LR\n  G[일반] --> P[판 올리기 절차]\n  C[고객사] --> C1[CU-0101]\n  C --> C2[CU-0102]\n```\n',
  'general/playbooks/db-schema-upgrade.md': '---\nid: pb-db-schema-upgrade\ntype: playbook\ntitle: DB 스키마 올리기(4.2 → 4.3)\nscope: general\nstatus: verified\n---\n1. 연동 배치를 멈춘다\n2. 백업한다\n3. 인덱스를 미리 만든다\n\n판 안내는 [4.3](../releases/4.3.md) 을 보세요.\n',
  'general/releases/4.3.md': '---\nid: rel-4.3\ntype: release\ntitle: 4.3 판 안내\nscope: general\nstatus: verified\n---\n- 5단계 인덱스 재생성이 길어질 수 있어요.\n- 올리기 전 [DB 스키마 올리기 절차](../playbooks/db-schema-upgrade.md) 를 따르세요.\n',
  'general/playbooks/xss.md': '---\nid: xss\ntype: case\ntitle: HTML 시험\nscope: general\nstatus: draft\n---\n<script>window.__pwned=1</script>\n<img src=x onerror="window.__pwned=2">\n[나쁜 링크](javascript:window.__pwned=3)\n',
  'customers/CU-0101/customer.md': '---\nid: cu-0101\ntype: customer\ntitle: 가나정밀(가상)\nscope: customer\ncustomer: CU-0101\nsites: [ST-0001, ST-0002]\nstatus: verified\n---\n# 가나정밀(가상)\n\n- 사이트: [창원 2공장](sites/ST-0001.md) · 창원 1공장\n- 커스터마이징: 백업 보관 기간 30일(가상)\n',
  'customers/CU-0101/sites/ST-0001.md': '---\nid: site-st0001\ntype: site\ntitle: 가나정밀 창원 2공장(가상)\nscope: customer\ncustomer: CU-0101\nsites: [ST-0001]\nstatus: verified\n---\n백업 디스크가 모자라기 쉬워요 — 올리기 전에 여유를 확인하세요. 공통 절차는 [DB 스키마 올리기](../../../general/playbooks/db-schema-upgrade.md).\n',
  'customers/CU-0101/cases/case-st0003-misfiled.md': '---\nid: case-misfiled\ntype: case\ntitle: 다른 고객 사례가 잘못 놓임(시험)\nscope: customer\ncustomer: CU-0102\nsites: [ST-0003]\nstatus: draft\n---\n경로는 CU-0101 폴더인데 앞머리는 CU-0102 예요(범위 어긋남 시험).\n',
  'customers/CU-0102/index.md': '---\nid: cu-0102-index\ntype: index\ntitle: 다라물산(가상) 색인\nscope: customer\ncustomer: CU-0102\n---\n# 다라물산(가상)\n\n- [고객 정보](customer.md)\n- [김해 1공장](sites/ST-0003.md)\n- [인덱스 재생성 사례](cases/case-st0003-index-rebuild.md)\n',
  'customers/CU-0102/customer.md': '---\nid: cu-0102\ntype: customer\ntitle: 다라물산(가상)\nscope: customer\ncustomer: CU-0102\nsites: [ST-0003]\nstatus: verified\n---\n# 다라물산(가상)\n\n- 폐쇄망 · 야간 연동 배치가 있어요(가상).\n',
  'customers/CU-0102/sites/ST-0003.md': '---\nid: site-st0003\ntype: site\ntitle: 다라물산 김해 1공장(가상)\nsummary: 폐쇄망\nscope: customer\ncustomer: CU-0102\nsites: [ST-0003]\nstatus: verified\n---\n야간 연동 배치가 DB 를 붙잡아요. [절차](../../../general/playbooks/db-schema-upgrade.md) 를 먼저 보세요.\n\n```mermaid\nflowchart LR\n  A[연동 멈춤] --> B[올리기]\n```\n',
  'customers/CU-0102/cases/case-st0003-index-rebuild.md': '---\nid: case-st0003-index-rebuild\ntype: case\ntitle: 5단계 인덱스 재생성 4시간\nscope: customer\ncustomer: CU-0102\nsites: [ST-0003]\nstatus: verified\n---\n인덱스를 미리 만들어 40분으로 줄였어요(가상). [사이트](../sites/ST-0003.md)\n',
  '_inbox/draft-1.md': '---\nid: d1\ntype: case\ntitle: 초안 하나\nscope: customer\ncustomer: CU-0102\nsites: [ST-0003]\nstatus: draft\nsource: field\n---\n확정 전 초안\n',
}
// 폴더 ID → [[ID, 이름, 'folder'?]] · 파일 ID → 위키 경로
const FOLDERS = {
  [WIKI]: [[GEN, 'general', 'folder'], [CUST, 'customers', 'folder'], [INBOX, '_inbox', 'folder'], ['F-index', 'index.md'], ['F-map', 'map.md']],
  [GEN]: [['GENPLAYBOOKS000000000000', 'playbooks', 'folder'], ['GENRELEASES0000000000000', 'releases', 'folder']],
  GENPLAYBOOKS000000000000: [['F-gpb', 'db-schema-upgrade.md']].concat(CLEAN ? [] : [['F-xss', 'xss.md']]),
  GENRELEASES0000000000000: [['F-rel43', '4.3.md']],
  [CUST]: [[CU1, 'CU-0101', 'folder'], [CU2, 'CU-0102', 'folder']],
  [CU1]: [['F-c1', 'customer.md'], ['CU0101SITES0000000000000', 'sites', 'folder']].concat(CLEAN ? [] : [['CU0101CASES0000000000000', 'cases', 'folder']]),
  CU0101SITES0000000000000: [['F-c1s1', 'ST-0001.md']],
  CU0101CASES0000000000000: [['F-c1mis', 'case-st0003-misfiled.md']],
  [CU2]: [['F-c2', 'customer.md'], ['F-c2idx', 'index.md'], ['CU0102SITES0000000000000', 'sites', 'folder'], ['CU0102CASES0000000000000', 'cases', 'folder']],
  CU0102SITES0000000000000: [['F-c2s3', 'ST-0003.md']],
  CU0102CASES0000000000000: [['F-c2c1', 'case-st0003-index-rebuild.md']],
  [INBOX]: [['F-d1', 'draft-1.md']],
}
const FILE_BY_ID = {}
;(function index(id, prefix) { for (const [cid, name, kind] of FOLDERS[id] || []) { if (kind === 'folder') index(cid, prefix + name + '/'); else FILE_BY_ID[cid] = prefix + name } })(WIKI, '')
// 그 폴더 · 파일과 그 아래 전부
const subtree = (id) => [id].concat((FOLDERS[id] || []).flatMap(([cid]) => subtree(cid)))
// 영업 담당(이영업) — CU-0101 폴더 · general 폴더 · 루트 index.md 만 공유받음: 루트 목록에는 general · index.md 만 보이고 customers 폴더는 안 보임,
// customers/CU-0101/ 폴더 ID 를 직접 걸으면 보이고 customers/CU-0102/(와 그 아래)는 403, 볼 수 없는 파일 읽기는 404
const SALES_SEES = new Set([WIKI, 'F-index', ...subtree(GEN), ...subtree(CU1)])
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
const ROLE_ROWS = [['po@example.com', '하윤', true, true, true, false, false], ['cs@example.com', '김현장', false, false, false, false, true], ['sales@example.com', '이영업', false, false, false, true, false],
  ['both@example.com', '박둘다', false, false, false, true, true]]


export { TMP, OUT, SHOTS, ORIGIN, NOW, WRITE_SCOPE, DRIVE_FILE, DRIVE_READ, CS_USER, SALES_USER, NOBODY, HELP_NOROLE, FACT, CSID, WIKI, INBOX, ROLE_ROWS, chromium }
export { GEN, CUST, CU1, CU2, WIKI_FILES, FILE_BY_ID, SALES_SEES }
export function csBook0() { return csBook() }
// opt: who · csBook · csDeny · noRolesTab · roles · driveSees(Set — 그 계정이 볼 수 있는 드라이브 ID, 예: SALES_SEES)
export async function stand(ctx, opt = {}) {
  const st = { who: opt.who || CS_USER, cs: opt.csBook || csBook(), fact: toSheet(example(NOW)), csAppends: [], csReads: 0, csBad400: 0, csDeny: !!opt.csDeny, driveReqs: [], uploads: [], factWrites: 0, mermaid: 0,
    driveSees: opt.driveSees || null, driveLists: [], drive403: [], wikiReads: [] }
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
  await ctx.route(MERMAID_URL, (r) => { st.mermaid++; if (!MERMAID_JS) return r.continue(); return r.fulfill({ status: 200, headers: { 'content-type': 'application/javascript; charset=utf-8', 'access-control-allow-origin': '*' }, body: fs.readFileSync(MERMAID_JS) }) })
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
    if (p.endsWith('/values:batchGet')) {
      // 실제 Sheets 처럼 — 없는 탭이 하나라도 있으면 batchGet 전체가 400(범위를 못 읽음)
      const ranges = u.searchParams.getAll('ranges'), got = ranges.map((x) => rangeOf(st.cs, x))
      if (got.some((x) => !x)) { st.csBad400++; return r.fulfill({ status: 400, json: { error: { code: 400, message: 'Unable to parse range: ' + ranges[got.indexOf(null)], status: 'INVALID_ARGUMENT' } } }) }
      return r.fulfill({ json: { valueRanges: got } })
    }
    return r.fulfill({ status: 404, json: {} })
  })
  // 가짜 드라이브 — driveSees(Set)를 주면 그 ID 만 보인다(목록은 보이는 것만 · 볼 수 없는 폴더 목록은 403 · 볼 수 없는 파일 읽기는 404)
  const sees = (id) => !st.driveSees || st.driveSees.has(id)
  await ctx.route(/^https:\/\/www\.googleapis\.com\/(upload\/)?drive\/v3\/files/, async (r) => {
    const req = r.request(), u = new URL(req.url()), p = u.pathname, auth = req.headers().authorization
    const H = { 'access-control-allow-origin': '*' }
    st.driveReqs.push([req.method(), p, auth, u.searchParams.get('q') || ''])
    if (req.method() === 'POST' && p === '/upload/drive/v3/files') { st.uploads.push(req.postData() || ''); return r.fulfill({ headers: H, json: { id: 'NEWFILE', name: 'x.md' } }) }
    const mm = /\/drive\/v3\/files\/([^/]+)$/.exec(p)
    if (mm && u.searchParams.get('alt') === 'media') {
      if (!sees(mm[1]) || !FILE_BY_ID[mm[1]]) return r.fulfill({ status: 404, headers: H, json: { error: { code: 404, message: 'File not found: ' + mm[1] } } })
      st.wikiReads.push(FILE_BY_ID[mm[1]])
      return r.fulfill({ headers: H, contentType: 'text/markdown; charset=utf-8', body: WIKI_FILES[FILE_BY_ID[mm[1]]] || '' })
    }
    if (p === '/drive/v3/files') {
      const q = u.searchParams.get('q') || ''
      const parent = /'([^']+)' in parents/.exec(q)
      if (/name = '_inbox'/.test(q)) return r.fulfill({ headers: H, json: { files: sees(INBOX) ? [{ id: INBOX }] : [] } })
      const pid = parent && parent[1]
      if (!sees(pid)) { st.drive403.push(pid); return r.fulfill({ status: 403, headers: H, json: { error: { code: 403, message: 'The user does not have sufficient permissions for file ' + pid } } }) }
      st.driveLists.push(pid)
      const items = (FOLDERS[pid] || []).filter((x) => sees(x[0])).map((x) => ({ id: x[0], name: x[1], mimeType: x[2] === 'folder' ? 'application/vnd.google-apps.folder' : 'text/markdown' }))
      return r.fulfill({ headers: H, json: { files: items } })
    }
    r.fulfill({ status: 404, headers: H, json: {} })
  })
  return st
}
