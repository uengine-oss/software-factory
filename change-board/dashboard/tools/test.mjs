// change 보드 대시보드 시험 — 빌드한 배포판을 가짜 Google(로그인 GIS · userinfo · Sheets API values)과 예시 데이터(tools/example.mjs,
// 지어낸 이름)로 연다. 옛 작업 흐름 대시보드의 web-test.mjs 방식: 페이지 주소(https://www.example.com/factory/)와 Google 주소를 모두
// Playwright route 로 받아 답한다(네트워크 없이). Mermaid 는 고정 판(SRI)을 이 컴퓨터에 있는 같은 파일로 답한다(무결성 확인은 브라우저가 그대로 한다).
//   node dashboard/tools/test.mjs [--shots <폴더>]        (기본: dashboard/shots)
//   전체를 나란히(빠름): node dashboard/tools/test-all.mjs [--groups 4] [--shots <폴더>] — 이 파일을 SHARD 로 나눠 돌리고 이름과 수를 견준다.
//   --list 는 시험 이름만 차례대로(JSON 한 줄, 브라우저 없이). RESULTS=<파일> 은 시험이 끝날 때마다 결과 한 줄(test-all.mjs 가 읽음).
//   PW=<…/node_modules/playwright/index.mjs> MERMAID_JS=<…/mermaid@11.12.2/dist/mermaid.min.js> 로 바꿀 수 있다(찾는 차례는 tools/deps.mjs).
// 보는 것: 로그인 문 · 회사 도메인 · 읽기 전용 범위 / 보드(단계 열 · 카드) / 목록 보기(?view=list · 거르기 · 그 자리에서 펼치기) / 자세히 보기
// (요청 · PR · CI · 작업 트리 · 브랜치 · 출처 링크 · 영상 · 문서 탭 · 마크다운 · Mermaid) / 1분마다 다시 읽기 · 「N분 전 수집」 · 수집 멈춤 알림 / 로그인 실패 ·
// 시트 권한 없음 / 빈 상태 / Mermaid 못 읽음 · 그림 문법 틀림 / 문서 안 HTML · javascript: 링크는 글자로 / 휴대폰 390 폭 / 설치 앱(PWA) /
// 2단계 검수 · 피드백(받은 사건 덧붙이기 · 쓰기 권한은 누를 때 · 확인 창 · 처리 결과 표시 · 소유자만 · 403) /
// (v1.3) 새 요청(서랍 · 받은 사건 propose 줄 그대로 · 드라이브 첨부 — 가짜 Drive API · 끌어다 놓기 · 드라이브 실패는 글을 막지 않음) · 「접수」 열 카드 ·
// 계획 검토 열 · 역할(「역할」 탭 — 지어낸 계정) · 문서 승인(approve 줄) · 역할 없음 · 「역할」 탭이 없을 때 /
// (v1.4) 음성 요청(가짜 getUserMedia · MediaRecorder — 녹음 · 멈추기 · 들어 보기 · 다시 녹음 · 지우기 · 10분 상한 · 마이크 거절 · 사파리 mp4) ·
// 글 없이 음성만 · 저장소 「알아서」(key auto) · 드라이브 실패는 녹음을 남김 · 「접수」 열 카드 🎙 · change 여럿으로 이음.
// (2026-12-06) 「병합 실패」의 까닭(충돌 — main 합치기 필요 · CI 실패) — 고르기 단위 · 요약 칸 · 카드 · 칩 · 설명(1280 · 390).
// (v1.5 · 2026-12-06) 단계 열 개(접수 → proposal · spec · design 검토 → 구현 중 → …) · 문서는 순서대로 승인 · 거절(까닭 필수) · proposal 거절 = 버림 ·
// spec · design 거절 = 작업자에게 되돌림(고치는 중 → 고침 → 다시 승인) · 휴대폰 390 · 어두운 화면 · 약속 v1.4 시트 호환(옛 단계 이름 · 거절 단추 닫힘).
// (2026-12-06) 붙여 넣기 — 서랍에서 ⌘V 한 그림(파일)은 알아서 첨부(이름 · 안내 띠 · 글은 그대로 · 한도 · 닫힌 서랍 · 휴대폰 390). 실제 붙여 넣기는 헤드리스 클립보드로.
// (v1.6 · 2026-12-07) Accept 하면 운영에 나가는 것 — 시트 「반영」 칸 · 카드 「운영 반영 N」 · 자세히 보기 목록(병합 전 · 병합 뒤) · 확인 창 경고 · 걸음마다 상태 ·
// 병합 전 실패(다시 Accept) · 병합 뒤 실패(코드는 병합됨) · 꼴 틀림이면 Accept 닫힘 · 휴대폰 390.
// (v1.7 · 2026-12-07) 누적 승인 — 뒤 문서 「승인」은 앞의 미승인 문서 역할을 다 가지면 열림(「앞 문서 … 도 함께 승인돼요」) · 보내면 함께 승인될 문서
// 모두 처리 중 · 앞 문서 역할 없음 · 앞 문서 없음 · 앞 문서 처리 중이면 닫힘 · 거절 걸린 spec 이 design 승인으로 풀림 · 거절은 차례대로 · 휴대폰 390 · 약속 v1.6 시트 호환.
// (v1.8.1 · 2026-12-07) 버림 · 지우기 — 버림 · proposal 거절 확인 창의 빨간 경고 「…지워요 … 보관본이 남아요」 · 「버리고 지우기」 · 카드 「지움 · 보관본 14일」 ·
// 「작업 트리 정리됨 · 보관본 14일」 · 「정리 남음」(노랑 — 2026-12-19 전 「지우지 못함」 빨강) · 자세히 보기 「작업 트리 정리」 줄 · 휴대폰 390(밝게 · 어둡게) · 약속 1.8 시트는 예전 문구.
// (2026-12-19 drop-stage-when-cleanup-fails) 정리 남음 버림 — 「버림」 칸의 카드 · 「정리 남음」 배지 · 자세히 보기 까닭 · 다시 지움 안내 · 옛 수집기의 「지우지 못함(…)」 칸도 같게 ·
// 휴대폰 390(밝게 · 어둡게) · 1280 어둡게.
// (2026-12-10) 보드 「가로 · 세로」 — 세로는 단계마다 한 줄(순서 · 건수 · 빈 단계는 얇게) · 기억(localStorage · ?layout=rows) · 카드 열기 · 거르기 · 더 보기 · 휴대폰 390 · 태블릿 820 · 어둡게.
// (v1.16 · 2026-12-10) 아키텍처 점검 — 「조사」 갈래 아키텍처 칩 · 심각도 배지 · 위반 줄 · 주간 점검 보고 · 채택 · 개선만(추가 조사 없음) · 통계 「아키텍처 경고 N(높음 n)」 → 조사 칸 ·
// 휴대폰 390(밝게 · 어둡게) · 1280 어둡게 · 약속 1.15 시트는 칸 없음.
// (2026-12-12 Q-1212-02) 로그인 이어 가기 — 새 탭 · 새로 고침은 그대로(localStorage) · 끝난 토큰은 조용히(prompt none + login_hint) · 막히면 「계속하기」 ·
// 열어 둔 탭은 끝나기 10분 전 누를 때 새로(실패하면 5분 쉼) · 로그아웃은 지움 · 옛 탭 토큰 옮겨 오기.
// (2026-12-19 V-1219-03) 시트 권한 없음 — 빈 보드 · 빨간 띠 대신 안내 · 「권한 요청」(그 계정으로 Google 시트의 「액세스 요청」 화면을 새 탭에) · 다시 읽기 ·
// 공유되면 1분 안에 저절로 보드 · 404 · 다른 계정으로 · 쓰지 않음 · 휴대폰 390(밝게 · 어둡게) · 1280 어둡게.
// (v1.19 · 2026-12-19) 끝난 change 피드백 — 종료 · 버림 서랍에 「피드백 보내기」만 · 「후속 change(재작업)로」 안내 · 보내기 → 받은 사건 feedback 줄 ·
// 처리 결과 · 역할 없음은 보기만 · 약속 1.18 시트는 예전처럼 · 휴대폰 390(밝게 · 어둡게).
// (v1.20 · 2026-12-19) 요청 장부 — 「요청」 칸(대시보드 · 채팅 · 음성 · 조사 · 그 밖) · 받은 곳 거르기 · 만든 change(누르면 자세히) · 접수 중 · 질문으로 접수 ·
// 만들지 않음 · 보드에서 빠진 change · 긴 글 접기 · 약속 1.19 시트는 칸 없음 · 미리 보기판 · 휴대폰 390(밝게 · 어둡게) · 1280 어둡게.
// (2026-12-25 kanban-card-video-thumbnail) 칸반 카드 위 대표 영상 썸네일 — 첫 데모 · 없으면 첫 영상 · +N · 지연 로딩 · 카드 바로 위 · 높이 상한(종료는 더 낮게) ·
// 누르면 유튜브 새 탭(자세히 안 엶 · 키보드 · 손가락) · 영상 없는 카드 그대로 · 그림을 못 받을 때 · 세로 보기 · 종 · 질문 배지와 함께 · 휴대폰 390(밝게 · 어둡게) · 1280 어둡게.
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import http from 'node:http'
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { example, marketingExample, statsExample, toSheet, kstIso, EVENT_HEAD, HEAD, deployText } from './example.mjs'
import { playwrightPath, mermaidPath } from './deps.mjs'
import { scoutExample } from './example.mjs' // (v1.14) 조사
import { issuesExample, ISSUE_ROOT } from './example.mjs' // (v1.15) 같은 이슈
import { archExample, ARCH_REPORT_PATH } from './example.mjs' // (v1.16) 아키텍처 점검
import { requestsExample } from './example.mjs' // (v1.20) 요청 장부
import { cardAskTests } from './card-ask.test.mjs' // (v1.24) change 카드 질문하기
import { progressTests } from './progress.test.mjs' // (v1.26) 작업 진행(훅)
import { waitsTests } from './waits.test.mjs'
import { questionsTests } from './questions.test.mjs'
import { atlasTests } from './atlas.test.mjs' // (v1.29) 아키텍처
import { constitutionTests } from './constitution.test.mjs' // (v1.35) 컨스티튜션 · 구현 전 확인
import { specsTests } from './specs.test.mjs' // (v1.42) 스펙
import { specGraphTests } from './specgraph.test.mjs' // (v1.45) 관계 그림
import { effortTests } from './effort.test.mjs' // (v1.43) 예상 시간 · 모델과 생각 깊이
import { picsTests } from './pics.test.mjs' // (2026-12-29) 그림 크게 보기
import { previewsTests } from './previews.test.mjs' // (2026-12-30) 드라이브가 그림을 주지 않는 브라우저
import { journalTests } from './journal.test.mjs' // (2026-12-30) 저널
import { talkTests } from './talk.test.mjs' // (v1.47) 반응 · 의견
import { tvTests } from './tv.test.mjs' // (2026-12-30) 저널 TV 모드
import { priorTests } from './prior.test.mjs' // (v1.36) 앞선 설계
import { impactTests } from './impact.test.mjs' // (v1.38) 영향 수준
import { promptsTests } from './prompts.test.mjs' // (v1.39) 프롬프트
import { requestCardTests } from './request-cards.test.mjs'
import { reviewCardTests } from './review-cards.test.mjs'
import { taskCardTests } from './task-cards.test.mjs'
import { holdTests } from './hold.test.mjs'
import { returnedTests } from './returned.test.mjs' // 검수에서 피드백을 받아 구현 중으로
import { resultsTests } from './results.test.mjs' // 검수 결과물
import { detailOrderTests } from './detail-order.test.mjs' // (2026-12-30) 자세히 보기의 차례 · 접힘
import { flowTests } from './flow.test.mjs' // (2026-12-28) 처리 중 테두리
import { valuesTests } from './values.test.mjs' // (v1.32) 비즈니스 가치
import { throughputExample } from './example.mjs' // (v1.21) 처리 현황
// (v1.8.1) 버림(drop · proposal 거절)이 지울 때의 경고 — app.js DROP_WARN 과 같음
const DROP_WARN = '이 change 의 작업 트리 · 로컬 가지 · 원격 가지를 지워요. PR 은 닫아요. 이 컴퓨터에 14일 동안 보관본이 남아요(그 뒤 자동으로 지움).'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const DASH = path.dirname(HERE)
const argv = process.argv.slice(2)
const SHOTS = path.resolve(argv.includes('--shots') ? argv[argv.indexOf('--shots') + 1] : path.join(DASH, 'shots'))
const PW = playwrightPath()
const MERMAID_JS = mermaidPath()
const MERMAID_URL = 'https://cdn.jsdelivr.net/npm/mermaid@11.12.2/dist/mermaid.min.js'
const LIST = argv.includes('--list')
const RESULTS = process.env.RESULTS || ''
const note = (o) => { if (RESULTS) fs.appendFileSync(RESULTS, JSON.stringify(o) + '\n') }
if (RESULTS) process.stdin.on('end', () => process.exit(3)).resume() // test-all.mjs 가 죽으면 이어진 입력이 닫힌다 — 묶음만 남아 돌지 않게
const { chromium } = await import(PW)

// ---------- 빌드 ----------
const TMP = fs.mkdtempSync(path.join(os.tmpdir(), 'cb-test-'))
const OUT = path.join(TMP, 'factory')
const SHEET_ID = 'TESTSHEET0000000000000000'
if (!LIST) execFileSync('node', [path.join(HERE, 'build.mjs'), OUT, '--client-id', 'test.apps.googleusercontent.com', '--sheet-id', SHEET_ID, '--domain', 'example.com', '--base', '/factory/'], { stdio: 'inherit' })
if (!LIST) fs.mkdirSync(SHOTS, { recursive: true })
const ORIGIN = 'https://www.example.com/factory/'
const NOW = Date.parse('2026-12-05T12:00:00Z') // 21:00 한국 시각
const ME = { email: 'tester@example.com', hd: 'example.com', name: '시험 사용자', email_verified: true }

// (v1.4) 가짜 마이크 — getUserMedia · MediaRecorder(브라우저 권한 창 · 실제 마이크 없이). 멈추면 진짜 webm(opus, 1초 — ffmpeg 로 만든 것)
// 바이트를 마지막 조각으로 내놓아 서랍의 <audio> 가 실제로 읽을 수 있다(ffmpeg 가 없으면 아무 바이트 — 들어 보기 확인만 건너뜀).
//   window.__mic = { mode: 'ok' | 'NotAllowedError' | 'NotFoundError' | 'NotReadableError', types: [지원하는 mimeType…], none: 참이면 MediaRecorder 없음 }
let TONE_B64 = ''
try {
  // (파이프로 써서 길이 머리가 없는 webm — MediaRecorder 가 내놓는 것처럼 재생 막대에 전체 길이가 없다)
  TONE_B64 = execFileSync('ffmpeg', ['-v', 'error', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=1', '-c:a', 'libopus', '-b:a', '24k', '-f', 'webm', 'pipe:1'], { maxBuffer: 1 << 22 }).toString('base64')
} catch (e) { TONE_B64 = '' }
const REAL_WEBM = !!TONE_B64
const FAKE_MIC = `(() => {
  const cfg = window.__mic = Object.assign({ mode: 'ok', types: ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4'], none: false, asks: 0, stops: 0, recorders: [] }, window.__micInit || {})
  const tone = ${JSON.stringify(TONE_B64)}
  const toneBytes = () => { if (!tone) return new Uint8Array(512).fill(7); const b = atob(tone), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u }
  class Track { constructor() { this.readyState = 'live'; this.kind = 'audio' } stop() { if (this.readyState !== 'ended') { this.readyState = 'ended'; cfg.stops++ } } }
  class Stream { constructor() { this.t = [new Track()] } getTracks() { return this.t } getAudioTracks() { return this.t } }
  const md = navigator.mediaDevices || {}
  try { Object.defineProperty(navigator, 'mediaDevices', { configurable: true, get: () => md }) } catch (e) {}
  md.getUserMedia = (c) => { cfg.asks++; cfg.constraints = c; return new Promise((res, rej) => setTimeout(() => cfg.mode === 'ok' ? res(new Stream()) : rej(new DOMException('fake ' + cfg.mode, cfg.mode)), 20)) }
  class Rec {
    static isTypeSupported(t) { return cfg.types.includes(t) }
    constructor(stream, o) { this.stream = stream; this.mimeType = (o && o.mimeType) || cfg.types[0] || 'audio/webm'; this.state = 'inactive'; this.n = 0; cfg.recorders.push(this) }
    start(slice) { this.state = 'recording'; this.slice = slice; this.iv = setInterval(() => this.emit(new Uint8Array(0)), slice || 1000) }
    emit(bytes) { this.n++; const b = new Blob([bytes], { type: this.mimeType }); if (this.ondataavailable) this.ondataavailable({ data: b }) }
    stop() { if (this.state === 'inactive') return; clearInterval(this.iv); this.state = 'inactive'; this.emit(toneBytes()); setTimeout(() => { if (this.onstop) this.onstop() }, 0) }
  }
  if (cfg.none) { try { delete window.MediaRecorder } catch (e) {} window.MediaRecorder = undefined } else window.MediaRecorder = Rec
})();`
const micInit = (o) => 'window.__micInit = ' + JSON.stringify(o) + ';' + FAKE_MIC

// ---------- 가짜 시트 ----------
function freshBook(now = NOW) { return toSheet(example(now)) }
const colN = (s) => [...s].reduce((n, ch) => n * 26 + ch.charCodeAt(0) - 64, 0)
function rangeOf(book, r) {
  const line = /^'([^']+)'!(\d+):(\d+)$/.exec(r) // 행 통째로('탭'!1:1)
  if (line) return book[line[1]] ? { range: r, majorDimension: 'ROWS', values: book[line[1]].slice(+line[2] - 1, +line[3]).map((x) => x.slice()) } : null
  const m = /^'([^']+)'(?:!([A-Z]+)(\d+)?(?::([A-Z]+)(\d+)?)?)?$/.exec(r)
  if (!m || !book[m[1]]) return null
  const tab = book[m[1]]
  let rows = tab
  if (m[2]) {
    const c0 = colN(m[2]) - 1, r0 = (m[3] ? +m[3] : 1) - 1, c1 = colN(m[4] || m[2]) - 1, r1 = m[5] ? +m[5] - 1 : tab.length - 1
    rows = tab.slice(r0, r1 + 1).map((x) => x.slice(c0, c1 + 1))
  }
  rows = rows.map((x) => { const y = x.slice(); while (y.length && (y[y.length - 1] === '' || y[y.length - 1] == null)) y.pop(); return y })
  while (rows.length && !rows[rows.length - 1].length) rows.pop()
  return { range: r, majorDimension: 'ROWS', values: rows }
}
const THUMB = (id) => `<svg xmlns="http://www.w3.org/2000/svg" width="320" height="180"><defs><linearGradient id="g" x1="0" x2="1" y1="0" y2="1"><stop offset="0" stop-color="#1b64be"/><stop offset="1" stop-color="#7b3fe4"/></linearGradient></defs><rect width="320" height="180" fill="url(#g)"/><text x="16" y="164" font-family="sans-serif" font-size="16" fill="#fff" opacity=".85">${id}</text></svg>`

const WRITE_SCOPE = 'https://www.googleapis.com/auth/spreadsheets'
const DRIVE_SCOPE = 'https://www.googleapis.com/auth/drive.file'
async function stand(ctx, opt = {}) {
  // canWrite: 「받은 사건」 보호의 requestingUserCanEdit — true(소유자) · false(보기만) · null(보호 정보 없음 → 보내 봐야 앎)
  const st = { book: opt.book || freshBook(), gets: 0, qGets: 0, docReads: 0, who: opt.who || ME, sheets403: !!opt.sheets403, sheets404: !!opt.sheets404,
    canWrite: 'canWrite' in opt ? opt.canWrite : true, write403: !!opt.write403, appends: [], metas: 0, roleReads: [],
    // (v1.3) 가짜 드라이브: mode 'ok' | 'off'(Drive API 꺼짐 — 403 accessNotConfigured)
    drive: { mode: opt.drive || 'ok', lists: 0, folders: [], made: [], inits: [], puts: [], perms: [], auth: [],
      // (2026-12-19 이어 올리기) 세션 · 고장 · 드라이브가 받았다고 답한 양(acks) · 겹쳐 다시 받은 바이트 · 붙잡아 둔 조각
      sessions: [], faults: {}, chunks: 0, queries: [], acks: [], overlaps: 0, held: [], release() { this.held.splice(0).forEach((f) => f()) } } }
  await ctx.route(`${ORIGIN}**`, (r) => {
    const u = new URL(r.request().url())
    const f = u.pathname.replace('/factory/', '') || 'index.html'
    const file = path.join(OUT, f)
    if (!fs.existsSync(file)) return r.fulfill({ status: 404, body: '' })
    r.fulfill({ status: 200, contentType: f.endsWith('.html') ? 'text/html; charset=utf-8' : f.endsWith('.js') ? 'text/javascript; charset=utf-8' : f.endsWith('.css') ? 'text/css; charset=utf-8' : f.endsWith('.png') ? 'image/png' : 'application/json', body: fs.readFileSync(file) })
  })
  await ctx.route('https://accounts.google.com/gsi/client', (r) => r.fulfill({ contentType: 'text/javascript', body: `
    window.google = window.google || {};
    google.accounts = {
      oauth2: {
        initTokenClient: function (o) {
          window.__gisOpts = { client_id: o.client_id, scope: o.scope, hd: o.hd };
          return {
            requestAccessToken: function (over) {
              (window.__gisReqs = window.__gisReqs || []).push(over || {});
              var scope = (over && over.scope) || o.scope;
              var write = scope.split(' ').indexOf(${JSON.stringify(WRITE_SCOPE)}) >= 0;
              // (2026-12-19) __gisIncludeGranted: 실제 Google 처럼(include_granted_scopes) 전에 허락한 범위를 새 토큰에도 담는다 — 끄면 예전 가짜 그대로
              var granted = function (s) {
                if (!window.__gisIncludeGranted) return s;
                var g = window.__gisGranted = window.__gisGranted || [];
                s.split(' ').forEach(function (x) { if (x && g.indexOf(x) < 0) g.push(x); });
                return g.join(' ');
              };
              setTimeout(function () {
                // (Q-1212-02) 조용히 이어 가기(prompt 'none'): __gisSilent 'ok'(팝업 허용 · 이미 허락) · 'popup_failed_to_open'(누르지 않은 팝업 막힘) ·
                // 'interaction_required'(Google 이 다시 물어야 함)
                if (over && over.prompt === 'none') {
                  var sm = window.__gisSilent || 'ok';
                  if (sm === 'ok') o.callback({ access_token: 'tok-1', expires_in: 3600, scope: granted(o.scope) });
                  else if (sm === 'popup_failed_to_open') o.error_callback({ type: sm });
                  else o.callback({ error: sm });
                  return;
                }
                if (write) {
                  var w = window.__gisWriteMode || 'ok';
                  if (w === 'ok') o.callback({ access_token: 'tok-2', expires_in: 3600, scope: granted(scope) });
                  else if (w === 'nodrive') o.callback({ access_token: 'tok-2', expires_in: 3600, scope: scope.split(' ').filter(function (x) { return x !== ${JSON.stringify(DRIVE_SCOPE)} }).join(' ') });
                  else if (w === 'noscope') o.callback({ access_token: 'tok-3', expires_in: 3600, scope: o.scope });
                  else o.error_callback({ type: w });
                  return;
                }
                var m = window.__gisMode || 'ok';
                if (m === 'ok') o.callback({ access_token: 'tok-1', expires_in: 3600, scope: granted(o.scope) });
                else if (m === 'denied') o.callback({ error: 'access_denied' });
                else o.error_callback({ type: m });
              }, 30);
            }
          };
        },
        revoke: function (t, cb) { window.__revoked = t; if (cb) cb(); }
      }
    };` }))
  await ctx.route('https://www.googleapis.com/oauth2/v3/userinfo', (r) => r.fulfill({ json: st.who }))
  await ctx.route(/^https:\/\/i\.ytimg\.com\//, (r) => r.fulfill({ contentType: 'image/svg+xml', body: THUMB(/\/vi\/([^/]+)\//.exec(r.request().url())[1]) }))
  await ctx.route(/^https:\/\/www\.youtube\.com\//, (r) => r.fulfill({ contentType: 'text/html', body: '<title>youtube stand-in</title><p>영상</p>' }))
  await ctx.route(MERMAID_URL, (r) => opt.noMermaid ? r.abort('failed')
    : MERMAID_JS ? r.fulfill({ status: 200, headers: { 'content-type': 'application/javascript; charset=utf-8', 'access-control-allow-origin': '*' }, body: fs.readFileSync(MERMAID_JS) })
      : r.continue())
  await ctx.route('https://sheets.googleapis.com/**', async (r) => {
    const req = r.request()
    const auth = req.headers().authorization
    assert.ok(auth === 'Bearer tok-1' || auth === 'Bearer tok-2', auth)
    const u = new URL(req.url())
    assert.ok(u.pathname.startsWith(`/v4/spreadsheets/${SHEET_ID}`), u.pathname)
    if (req.method() !== 'GET') {
      // 쓰기는 「받은 사건」 A~E 덧붙이기와 (v1.47) 「저널 의견 쓰기」의 내 칸 · 자리 신청뿐
      assert.equal(req.method(), 'POST')
      const path_ = decodeURIComponent(u.pathname)
      if (path_.endsWith('/values:batchUpdate')) {
        const body = JSON.parse(req.postData() || '{}'), tab = st.book['저널 의견 쓰기']
        assert.equal(body.valueInputOption, 'RAW')
        ;(st.seatWrites = st.seatWrites || []).push(...body.data.map((d) => ({ range: d.range, v: d.values[0][0] })))
        if (st.seat403) return r.fulfill({ status: 403, json: { error: { code: 403, message: 'The caller does not have permission' } } })
        for (const d of body.data) {
          const m = /^'저널 의견 쓰기'!([A-Z]+)(\d+)$/.exec(d.range)
          assert.ok(m, '저널 의견 쓰기의 칸 하나만: ' + d.range)
          const col = colN(m[1]) - 1, row = +m[2] - 1
          assert.ok(row >= 1 && (col === 0 || tab[0][col] === st.who.email), '남의 칸에 씀: ' + d.range)
          while (tab.length <= row) tab.push([])
          while (tab[row].length <= col) tab[row].push('')
          assert.equal(tab[row][col], '', '비어 있지 않은 칸에 씀')
          tab[row][col] = d.values[0][0]
        }
        return r.fulfill({ json: { spreadsheetId: SHEET_ID } })
      }
      assert.equal(path_, `/v4/spreadsheets/${SHEET_ID}/values/'받은 사건'!A:E:append`, 'only appends to 받은 사건 A:E')
      const body = JSON.parse(req.postData() || '{}')
      st.appends.push({ auth, query: Object.fromEntries(u.searchParams), body })
      if (st.write403) return r.fulfill({ status: 403, json: { error: { code: 403, message: 'The caller does not have permission', status: 'PERMISSION_DENIED' } } })
      const tab = st.book['받은 사건']
      for (const row of body.values) tab.push([...row, '', ''].slice(0, 7))
      return r.fulfill({ json: { spreadsheetId: SHEET_ID, updates: { updatedRange: `'받은 사건'!A${tab.length}:E${tab.length}`, updatedRows: 1 } } })
    }
    if (st.sheets403) return r.fulfill({ status: 403, json: { error: { code: 403, message: 'The caller does not have permission' } } })
    if (st.sheets404) return r.fulfill({ status: 404, json: { error: { code: 404, message: 'Requested entity was not found.', status: 'NOT_FOUND' } } }) // (V-1219-03)
    await new Promise((res) => setTimeout(res, 60))
    if (/sheets\(/.test(u.searchParams.get('fields') || '')) {
      st.metas++
      const ev = { properties: { title: '받은 사건' } }
      if (st.canWrite != null) ev.protectedRanges = [st.canWrite ? { protectedRangeId: 3, requestingUserCanEdit: true } : { protectedRangeId: 3 }] // (거짓은 JSON 에서 빠진다)
      const sheets = [{ properties: { title: '변경' } }, { properties: { title: '문서' } }, ev, { properties: { title: '정보' } }]
      if (st.book['역할']) sheets.push({ properties: { title: '역할' }, protectedRanges: [{ protectedRangeId: 5 }] })
      for (const t of ['승인 요청', '질문']) if (st.book[t]) sheets.push({ properties: { title: t }, protectedRanges: [{ protectedRangeId: t === '질문' ? 7 : 6 }] }) // (v1.8)
      for (const t of ['통계', '검수자 평가']) if (st.book[t]) sheets.push({ properties: { title: t }, protectedRanges: [{ protectedRangeId: t === '통계' ? 8 : 9 }] }) // (v1.13)
      if (st.book['조사']) sheets.push({ properties: { title: '조사' }, protectedRanges: [{ protectedRangeId: 10 }] }) // (v1.14)
      if (st.book['요청']) sheets.push({ properties: { title: '요청' }, protectedRanges: [{ protectedRangeId: 11 }] }) // (v1.20) 요청 장부
      if (st.book['처리 현황']) sheets.push({ properties: { title: '처리 현황' }, protectedRanges: [{ protectedRangeId: 12 }] }) // (v1.21)
      for (const t of Object.keys(st.book)) if (t.startsWith('아키텍처')) sheets.push({ properties: { title: t }, protectedRanges: [{ protectedRangeId: 13 }] }) // (v1.29)
      if (st.book['가치']) sheets.push({ properties: { title: '가치' }, protectedRanges: [{ protectedRangeId: 14 }] }) // (v1.32)
      ;['예상 시간', '예상 식'].forEach((t, i) => { if (st.book[t]) sheets.push({ properties: { title: t }, protectedRanges: [{ protectedRangeId: 16 + i }] }) }) // (v1.43)
      if (st.book['미리보기']) sheets.push({ properties: { title: '미리보기' }, protectedRanges: [{ protectedRangeId: 18 }] }) // 그림 미리보기
      ;['저널 의견', '저널 의견 쓰기'].forEach((t, i) => { if (st.book[t]) sheets.push({ properties: { title: t }, protectedRanges: [{ protectedRangeId: 20 + i }] }) }) // (v1.47)
      if (st.book['컨스티튜션']) sheets.push({ properties: { title: '컨스티튜션' }, protectedRanges: [{ protectedRangeId: 15 }] }) // (v1.35)
      return r.fulfill({ json: { properties: { title: 'change 보드' }, sheets } })
    }
    // (v1.3) 「역할」: values.get 하나(값 그대로 — 체크박스는 참 · 거짓)
    const vm = /\/values\/(.+)$/.exec(decodeURIComponent(u.pathname))
    if (vm) {
      st.roleReads.push({ range: vm[1], query: Object.fromEntries(u.searchParams) })
      const v = rangeOf(st.book, vm[1])
      if (!v) return r.fulfill({ status: 400, json: { error: { code: 400, message: 'Unable to parse range' } } })
      return r.fulfill({ json: v })
    }
    if (u.pathname.endsWith('/values:batchGet')) {
      const ranges = u.searchParams.getAll('ranges')
      // (v1.8) 「승인 요청」 · 「질문」만 읽는 20초 읽기는 따로 센다
      if (ranges.some((x) => x.startsWith("'문서'"))) st.docReads++
      else if (ranges.every((x) => x === "'승인 요청'" || x === "'질문'")) { st.qGets++; st.qRanges = ranges }
      else st.gets++
      const vr = ranges.map((x) => rangeOf(st.book, x))
      if (vr.some((x) => !x)) return r.fulfill({ status: 400, json: { error: { code: 400, message: 'Unable to parse range' } } })
      return r.fulfill({ json: { spreadsheetId: SHEET_ID, valueRanges: vr } })
    }
    r.fulfill({ status: 404, json: { error: { code: 404 } } })
  })
  // (v1.3) 가짜 Drive API — 폴더 찾기 · 만들기, 이어 올리기(시작 POST → Location → PUT), 회사 읽기 권한
  // (2026-12-19 dashboard-resumable-upload) 이어 올리기는 실제 규칙대로: 세션마다 받은 바이트를 그대로 모아 두고(다 받으면 200 + 파일),
  // 「bytes */총」 물음에는 308 + Range(받은 데까지 — 받은 것이 없으면 Range 없음), 조각은 받은 데부터만 이어 붙인다(받은 데보다 앞에서 시작하면
  // 겹친 만큼 버리고 overlaps 에 셈, 뒤에서 시작하면 400). 시험이 d.faults[조각 차례 — 0부터, 물음은 세지 않음]에 고장을 끼운다:
  //   { cut: k } 앞 k 바이트만 받고 연결을 끊음 · { status: 503 } 받지 않고 그 상태로 답함 · { hold: true, keep: k } 앞 k 바이트만 받고 답하지 않음
  //   (얼어붙은 연결 — d.release() 가 끊는다) · { gone: true } 세션이 없어짐(404)
  await ctx.route(/^https:\/\/www\.googleapis\.com\/(upload\/)?drive\/v3\/files/, async (r) => {
    const req = r.request(), u = new URL(req.url()), m = req.method(), d = st.drive
    const H = { 'access-control-allow-origin': '*', 'access-control-expose-headers': 'Location, Range' }
    if (m === 'OPTIONS') return r.fulfill({ status: 204, headers: { ...H, 'access-control-allow-methods': 'GET, POST, PUT', 'access-control-allow-headers': 'authorization, content-type, content-range, x-upload-content-type, x-upload-content-length' } })
    d.auth.push([m, req.headers().authorization, u.pathname])
    if (d.mode === 'off') return r.fulfill({ status: 403, headers: H, json: { error: { code: 403, status: 'PERMISSION_DENIED', message: 'Google Drive API has not been used in project 123 before or it is disabled.', errors: [{ reason: 'accessNotConfigured' }] } } })
    if (u.pathname === '/drive/v3/files' && m === 'GET') { d.lists++; return r.fulfill({ headers: H, json: { files: d.folders.map((id) => ({ id })) } }) }
    if (u.pathname === '/drive/v3/files' && m === 'POST') { const id = 'FOLDER' + (d.folders.length + 1); d.folders.push(id); d.made.push(JSON.parse(req.postData())); return r.fulfill({ headers: H, json: { id } }) }
    const pm = /^\/drive\/v3\/files\/([^/]+)\/permissions$/.exec(u.pathname)
    if (pm && m === 'POST') { d.perms.push({ file: pm[1], body: JSON.parse(req.postData()) }); return r.fulfill({ headers: H, json: { id: 'perm' + d.perms.length } }) }
    if (u.pathname === '/upload/drive/v3/files' && m === 'POST') {
      d.inits.push({ query: Object.fromEntries(u.searchParams), type: req.headers()['x-upload-content-type'], length: req.headers()['x-upload-content-length'], body: JSON.parse(req.postData()) })
      d.sessions.push({ n: d.inits.length, name: JSON.parse(req.postData()).name, type: req.headers()['x-upload-content-type'], size: +req.headers()['x-upload-content-length'], got: [], received: 0, done: false, gone: false })
      return r.fulfill({ status: 200, headers: { ...H, location: 'https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable&upload_id=UP' + d.inits.length }, body: '' })
    }
    if (u.pathname === '/upload/drive/v3/files' && m === 'PUT') {
      const n = +String(u.searchParams.get('upload_id')).slice(2), s = d.sessions[n - 1]
      const cr = req.headers()['content-range'] || ''
      const buf = req.postDataBuffer() || Buffer.alloc(0)
      d.puts.push({ n, range: cr, bytes: buf.length })
      if (!s || s.gone) return r.fulfill({ status: 404, headers: H, json: { error: { code: 404, message: 'Not Found' } } })
      const fin = () => { s.done = true; d.acks.push({ n, at: s.size }); return r.fulfill({ status: 200, headers: H, json: { id: 'FILE' + n, name: s.name, mimeType: s.type, size: String(s.size) } }) }
      const more = () => { d.acks.push({ n, at: s.received }); return r.fulfill({ status: 308, headers: s.received ? { ...H, range: 'bytes=0-' + (s.received - 1) } : H, body: '' }) }
      if (/^bytes \*\/\d+$/.test(cr)) { d.queries.push({ n, at: s.received }); return s.done || s.received >= s.size ? fin() : more() }
      const mm = /^bytes (\d+)-(\d+)\/(\d+)$/.exec(cr)
      if (!mm || +mm[2] - +mm[1] + 1 !== buf.length || +mm[3] !== s.size) return r.fulfill({ status: 400, headers: H, json: { error: { code: 400, message: 'Invalid Content-Range ' + cr + ' (' + buf.length + ' bytes)' } } })
      const a = +mm[1], f = d.faults[d.chunks++] || {}
      if (f.status) return r.fulfill({ status: f.status, headers: H, json: { error: { code: f.status, message: 'Backend Error' } } })
      if (f.gone) { s.gone = true; return r.fulfill({ status: 404, headers: H, json: { error: { code: 404, message: 'Not Found' } } }) }
      if (a > s.received) return r.fulfill({ status: 400, headers: H, json: { error: { code: 400, message: 'Invalid range — expected ' + s.received } } })
      const take = (k) => {
        const part = buf.subarray(0, Math.min(k, buf.length)), skip = s.received - a
        if (skip > 0) d.overlaps += Math.min(skip, part.length)
        const add = part.subarray(Math.max(0, skip))
        s.got.push(Buffer.from(add)); s.received += add.length
      }
      if (f.cut != null) { take(f.cut); return r.abort('connectionreset') }
      if (f.hold) { take(f.keep || 0); return new Promise((res) => d.held.push(() => { r.abort('connectionreset').catch(() => {}); res() })) }
      take(buf.length)
      return s.received >= s.size ? fin() : more()
    }
    r.fulfill({ status: 404, headers: H, json: { error: { code: 404 } } })
  })
  return st
}

const browser = LIST ? null : await chromium.launch()
const problems = []
const results = []
// (2026-12-30 card-detail-outputs-first) 자세히는 탭과 접힌 칸으로 나뉘어 있다. 칸 안의 내용을 보는 옛 시험은 접힌 칸을 편 채로, 탭과 머리의 펴는 칸은
// 모두 보이게 한 스타일로 연다(누르고 옮겨 가는 동작은 그대로). 처음 모습과 탭을 누르는 길은 detail-order.test.mjs 가 본다(standOpt.folds = 'default').
const FOLDS_OPEN = () => {
  try { if (!localStorage.getItem('change-board-folds')) localStorage.setItem('change-board-folds', JSON.stringify(Object.fromEntries(['prior', 'asked', 'approve', 'effort', 'deps', 'video', 'research', 'prompts', 'info'].map((k) => [k, 1])))) } catch (e) { /* 없음 */ }
  document.addEventListener('DOMContentLoaded', () => { const s = document.createElement('style'); s.textContent = '.d-panel[hidden], .d-pop[hidden] { display: block !important; }'; document.head.appendChild(s) })
}
async function newPage(tag, ctxOpt = {}, standOpt = {}, init) {
  const ctx = await browser.newContext({ serviceWorkers: 'block', viewport: { width: 1280, height: 860 }, colorScheme: 'light', locale: 'ko-KR', ...ctxOpt })
  const st = await stand(ctx, standOpt)
  const page = await ctx.newPage()
  page.on('pageerror', (e) => problems.push(`[${tag}] pageerror: ${e.message}`))
  // (2026-12-19) 이어 올리기 시험이 세션 주소에 일부러 끼운 고장(503 · 404)은 문제로 세지 않는다
  page.on('console', (m) => { if (m.type() === 'error' && !/status of (403|400)|ERR_FAILED|net::ERR/.test(m.text()) && !/\/upload\/drive\/v3\/files\?uploadType=resumable&upload_id=/.test((m.location() || {}).url || '')) problems.push(`[${tag}] console: ${m.text()}`) })
  await page.clock.install({ time: NOW })
  if (standOpt.folds !== 'default') await page.addInitScript(FOLDS_OPEN)
  if (init) await page.addInitScript(init)
  return { ctx, page, st }
}
async function signIn(page, url = ORIGIN) {
  await page.goto(url)
  await page.locator('.cb-gate .cb-in').click()
  await page.locator('.cb-gate').waitFor({ state: 'hidden' })
}
async function boardReady(page) { await page.locator('.kb-col').first().waitFor() }
const shot = (page, name, full) => page.screenshot({ path: path.join(SHOTS, name), fullPage: !!full })
// 승인 요청 토스트가 찍을 것을 가리지 않게(사진만 — 시험 동작은 그대로)
const hideToast = (page) => page.evaluate(() => document.querySelectorAll('.toast').forEach((t) => { t.hidden = true }))
async function noOverflow(page, tag) {
  const over = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
  if (over > 0) problems.push(`[${tag}] horizontal overflow ${over}px`)
}
// ONLY=<정규식> — 이름이 맞는 시험만(고친 곳만 빨리 볼 때). 끝낼 때는 전체를 돌린다.
const ONLY = process.env.ONLY ? new RegExp(process.env.ONLY) : null
// SHARD=1/4 — 시험을 차례대로 네 묶음에 나누어 그 묶음만(1/4 · 2/4 · 3/4 · 4/4 를 동시에 돌리면 전체)
const SHARD = /^(\d+)\/(\d+)$/.exec(process.env.SHARD || '')
let nth = 0
const names = []
async function check(name, fn) {
  if (ONLY && !ONLY.test(name)) return
  const i = nth++
  if (LIST) return void names.push(name)
  if (SHARD && i % +SHARD[2] !== +SHARD[1] - 1) return
  const t0 = Date.now()
  try { await fn(); results.push(['ok', name]) } catch (e) { results.push(['FAIL', name, e && e.stack ? e.stack.split('\n').slice(0, +process.env.LONG || 4).join('\n') : String(e)]) }
  const [state, , why] = results[results.length - 1]
  note({ i, name, state, why, ms: Date.now() - t0 })
}

// 1. 로그인 문 → 보드
await check('로그인 문 · 회사 도메인 · 읽기 전용 범위 → 보드(단계 열 · 카드 · 지표 · N분 전 수집)', async () => {
  const { ctx, page, st } = await newPage('desktop-light')
  await page.goto(ORIGIN)
  const gate = page.locator('.cb-gate')
  await gate.waitFor()
  assert.match(await gate.textContent(), /example\.com Google 계정으로 로그인하세요/)
  await shot(page, 'gate-1280.png')
  await page.locator('.cb-gate .cb-in').click()
  await gate.waitFor({ state: 'hidden' })
  await boardReady(page)
  const gis = await page.evaluate(() => window.__gisOpts)
  assert.equal(gis.client_id, 'test.apps.googleusercontent.com')
  assert.equal(gis.hd, 'example.com')
  assert.equal(gis.scope, 'https://www.googleapis.com/auth/spreadsheets.readonly openid email profile')
  const cols = await page.$$eval('.kb-col', (n) => n.map((c) => [c.getAttribute('data-stage'), c.querySelectorAll('.kc').length, c.querySelector('.kb-count').textContent]))
  // (v1.41) 열 열한 개 — 흐름 순서: 접수 → proposal · spec · design 검토 → 구현 중 → 검수 대기 · 판단 보류(화면에만 있는 열) · 병합 실패 · 스펙 반영 대기 · 종료 · 버림
  assert.deepEqual(cols, [['접수', 5, '5'], ['proposal 검토', 1, '1'], ['spec 검토', 2, '2'], ['design 검토', 1, '1'], ['구현 중', 4, '4'], ['검수 대기', 2, '2'],
    ['판단 보류', 0, '0'], ['병합 실패', 2, '2'], ['스펙 반영 대기', 1, '1'], ['종료', 1, '1'], ['버림', 2, '2']])
  const trash = page.locator('.kc[data-key="notes/add-trash-bin"]')
  assert.match(await trash.textContent(), /notes\/add-trash-bin/)
  assert.match(await trash.textContent(), /휴지통/)
  assert.equal(await trash.locator('[data-pr]').textContent(), '#41')
  assert.equal(await trash.locator('[data-videos]').getAttribute('data-videos'), '2')
  assert.match(await trash.locator('.meter').textContent(), /5\/5/)
  assert.match(await trash.locator('.kc-when').textContent(), /3분 전/)
  const sync = page.locator('.kc[data-key="notes/offline-sync"]')
  assert.equal(await sync.locator('[data-dirty]').textContent(), '미커밋 3')
  assert.match(await sync.locator('.meter').textContent(), /2\/7/)
  assert.equal(await page.locator('.kc[data-key="notes/search-index-rebuild"] .pill.bad').count(), 1, '충돌 PR 은 빨강')
  assert.equal(await page.locator('.kc[data-key="notes/share-link-expiry"] .pill.draft').count(), 1, '초안 PR')
  // 열 안 순서: 바뀐 때 최근 먼저
  assert.deepEqual(await page.$$eval('.kb-col[data-stage="구현 중"] .kc[data-key]', (n) => n.map((x) => x.dataset.key)), ['notes/offline-sync', 'notes/share-link-expiry', 'notes/keyboard-shortcuts'])
  assert.deepEqual(await page.$$eval('.kb-col[data-stage="spec 검토"] .kc', (n) => n.map((x) => x.dataset.key)), ['book/release-notes', 'notes/tag-colors'])
  const kpi = await page.$$eval('.kpi', (n) => Object.fromEntries(n.map((k) => [k.dataset.kpi, k.querySelector('.kpi-value').firstChild.textContent])))
  // (v1.5) 「승인 기다림」 = 접수 · proposal · spec · design 검토(1 + 1 + 2 + 1) · 열린 change = 16 − 종료 1 − 버림 2
  assert.deepEqual(kpi, { open: '13', gate: '5', review: '2', fail: '2', dirty: '3', today: '13' })
  assert.equal(await page.locator('.kpi[data-kpi="gate"] .kpi-sub').textContent(), '접수 1 · proposal 1 · spec 2 · design 1')
  assert.equal(await page.locator('.kpi[data-kpi="open"] .kpi-sub').textContent(), '구현 중 3 · 종료 1 · 버림 2(끝난 것은 30일 동안 보임)')
  assert.equal(await page.locator('.kpi[data-kpi="review"] .kpi-sub').textContent(), 'Accept 기다림 — 열린 PR · 검수 요청한 change')
  assert.ok(await page.locator('.kpi[data-kpi="fail"].alert').count())
  assert.match(await page.locator('#readAt').textContent(), /^1분 전 수집$/)
  assert.match(await page.locator('.cb-who').textContent(), /시험 사용자/)
  assert.match(await page.locator('#footnote').textContent(), /시트 「change 보드」 · 수집한 컴퓨터 test-mac · 수집기 판 0\.1\.0 · 약속 판 1\.12 · change 16개/)
  // (v1.3) 「역할」은 값 그대로 읽는다 · 계획 검토 카드의 세 문서 승인 줄 · 계획 검토가 아닌 검수 대기는 빠진 승인만 살짝
  assert.deepEqual(st.roleReads.map((x) => [x.range, x.query.valueRenderOption]), [["'역할'!A2:G", 'UNFORMATTED_VALUE']])
  // (v1.5) 승인 줄은 차례(→) — (v1.7) 차례가 아닌 문서는 later(승인하면 앞 문서도 함께)
  assert.equal(await page.locator('.kc[data-key="notes/tag-colors"] .appr').textContent(), 'proposal ✓ PO → spec ○ 비즈니스 → design ○ 아키텍트')
  assert.deepEqual(await page.locator('.kc[data-key="notes/tag-colors"] .appr-i').evaluateAll((n) => n.map((x) => x.dataset.state)), ['done', 'todo', 'later'])
  assert.match(await page.locator('.kc[data-key="notes/tag-colors"] .appr-i[data-doc="proposal"]').getAttribute('title'), /PO 승인 · 하윤 · 12-05 20:21/)
  assert.match(await page.locator('.kc[data-key="notes/tag-colors"] .appr-i[data-doc="design"]').getAttribute('title'), /승인 전 — 승인하면 앞 문서 spec 도 함께 승인돼요$/)
  assert.equal(await trash.locator('.appr-note').textContent(), 'spec · design 승인 전')
  assert.equal(await page.locator('.kc[data-key="book/onboarding-guide"] .appr-note').textContent(), 'proposal 승인 전')
  // (v1.5 이주) 승인 없이 구현에 들어간 change 는 「proposal 승인 전」(막지는 않음) · 문서 검토 단계 카드는 열 이름이 말하므로 표시 없음
  assert.equal(await page.locator('.kc[data-key="notes/offline-sync"] [data-appr="pre"]').textContent(), 'proposal 승인 전')
  assert.equal(await page.locator('.kc[data-key="notes/print-margins"] [data-appr]').count(), 0)
  assert.equal(await page.locator('.kc[data-key="book/glossary"] [data-appr]').count(), 0)
  // (v1.5) 거절: spec 거절 → 「spec 거절됨 — 고치는 중」(까닭은 풍선 도움말) · proposal 거절로 버림 → 「proposal 거절됨 · 까닭」
  const rel = page.locator('.kc[data-key="book/release-notes"]')
  assert.equal(await rel.locator('.pill.rej[data-rej="spec"]').textContent(), 'spec 거절됨 — 고치는 중')
  assert.match(await rel.locator('.pill.rej[data-rej]').getAttribute('title'), /spec 거절 · 민서 · 까닭: 고칠 점과 새 기능을 나눠 적는 시나리오가 빠졌어요/)
  assert.equal(await rel.locator('.appr').textContent(), 'proposal ✓ PO → spec ✕ 비즈니스 → design ○ 아키텍트')
  assert.equal(await rel.locator('.pill.ev').textContent(), '거절 — spec(비즈니스) · 작업자에게 되돌림'.slice(0, 25) + '…')
  assert.equal(await rel.locator('.pill.ev').getAttribute('data-ev'), 'rej')
  assert.match(await page.locator('.kb-col[data-stage="버림"] .kc[data-key="notes/emoji-reactions"] [data-appr="rejected"]').textContent(), /^proposal 거절됨 · 이번 분기는 혼자 쓰는 노트에/)
  assert.equal(await page.locator('.kc[data-key="notes/note-tables"] .appr').textContent(), 'proposal ✓ PO → spec ✓ 비즈니스 → design ○ 아키텍트')
  // (v1.40) 새 요청은 「접수」 열의 카드로: 아직 처리 전 · 접수 · 실패(하루 동안). change 가 하나라도 보드에 있는 요청 · 질문이 된 요청은 없다
  assert.equal(await page.getByText('접수 대기').count(), 0)
  assert.deepEqual(await page.$$eval('.kb-col[data-stage="접수"] .rq-card', (n) => n.map((x) => [x.dataset.rq, x.dataset.repo])),
    [['wait', 'notes'], ['received', 'auto'], ['received', 'book'], ['bad', 'wiki']])
  const rq = page.locator('.rq-card[data-rq="received"][data-repo="book"]')
  assert.equal(await rq.locator('[data-review="plan"]').textContent(), '계획 먼저')
  assert.equal(await rq.locator('[data-att]').textContent(), '첨부 2')
  assert.match(await rq.locator('.kc-title').textContent(), /^장애가 났을 때 할 일을 한 장으로/)
  assert.doesNotMatch(await rq.textContent(), /review=|첨부:|https?:/, '약속 낱말 · 첨부 줄은 떼고 보인다')
  assert.match(await rq.locator('.kc-when').textContent(), /^도현 · 6분 전/)
  assert.match(await page.locator('.rq-card[data-rq="wait"]').textContent(), /민서 · 방금/)
  // (v1.4) 저장소를 고르지 않은 요청 · 음성은 🎙 길이 · 글 없음
  const av = page.locator('.rq-card[data-rq="received"][data-repo="auto"]')
  assert.match(await av.locator('.kc-key').textContent(), /저장소 미정$/)
  assert.equal(await av.locator('.pill.voice').textContent(), '🎙 0:47')
  assert.equal(await av.locator('[data-att]').count(), 0, '음성은 「첨부 N」에 세지 않는다')
  assert.equal(await av.locator('.kc-title').textContent(), '음성으로 보낸 요청')
  assert.ok(!(await page.locator('#newReqBtn').isDisabled()), '역할이 있는 사람은 새 요청')
  // 받은 사건 · 사건 진행 · 보류가 카드에: 끝난 Accept(종료 열) · 보류 · 하루 안에 처리된 피드백
  assert.match(await page.locator('.kc[data-key="notes/dark-theme-tokens"] .pill.ev').textContent(), /^병합됨 9f8e7d6/)
  assert.equal(await page.locator('.kc[data-key="notes/print-margins"] [data-held]').textContent(), '보류')
  assert.match(await page.locator('.kc[data-key="notes/offline-sync"] .pill.ev').textContent(), /^피드백 받음/)
  assert.equal(await trash.locator('.pill.ev').count(), 0)
  assert.equal(st.docReads, 0, '문서는 자세히 보기를 열 때만 읽는다')
  await noOverflow(page, 'desktop-light')
  await shot(page, 'board-1280-light.png')
  await shot(page, 'board-1280-light-full.png', true)
  await ctx.close()
})

// 2. 자세히 보기(서랍): 요청 · PR · CI · 작업 트리 · 브랜치 · 영상 · 문서 탭 · Mermaid
await check('자세히 보기 — 요청 · PR · CI · 작업 트리 · 브랜치 · 영상 썸네일(누르면 유튜브) · 문서 탭 · 마크다운 · Mermaid 그림', async () => {
  const { ctx, page, st } = await newPage('detail-light')
  await signIn(page)
  await boardReady(page)
  await page.locator('.kc[data-key="notes/add-trash-bin"]').click()
  const dr = page.locator('#drawer')
  await dr.waitFor()
  assert.match(page.url(), /[?&]open=notes%2Fadd-trash-bin/)
  assert.match(await page.locator('#drawerTitle').textContent(), /휴지통 — 지운 노트를 30일 동안 되살리기\s*notes\/add-trash-bin/)
  assert.match(await dr.locator('.req-body blockquote').textContent(), /노트를 실수로 지웠을 때/)
  const kv = await dr.locator('.info-kv').textContent()
  for (const s of ['example-org/notes-app', '~/work/notes-app-add-trash-bin', 'feat/add-trash-bin', 'CI 통과', '미커밋 없음', '5 / 5',
    'proposaldesignspecs(trash-bin)tasksrecord']) assert.ok(kv.includes(s), s)
  assert.equal(await dr.locator('a[data-pr-link="41"]').getAttribute('href'), 'https://github.com/example-org/notes-app/pull/41')
  assert.equal(await dr.locator('[data-ci]').getAttribute('data-ci'), 'SUCCESS')
  assert.equal(await dr.locator('.vcard').count(), 2)
  assert.equal(await dr.locator('.vcard').first().getAttribute('href'), 'https://www.youtube.com/watch?v=demoVideo01')
  assert.equal(await dr.locator('.vcard img').first().getAttribute('src'), 'https://i.ytimg.com/vi/demoVideo01/mqdefault.jpg')
  // 문서 탭(읽는 건 「문서」의 그 key 행만)
  await dr.locator('.tab[data-tab="record"]').waitFor()
  assert.deepEqual(await dr.locator('.tab').allTextContents(), ['결과', 'proposal', 'design', 'spec', 'tasks', 'record', '더 보기'])
  assert.equal(st.docReads, 2, 'key · 문서 두 칸 한 번 + 그 행들 한 번')
  assert.equal(await dr.locator('.tab[aria-selected="true"]').textContent(), '결과', '처음 열리는 탭')
  await dr.locator('.tab', { hasText: 'proposal' }).click()
  assert.match(await dr.locator('.d-panel:not([hidden]) .doc-panel h2').first().textContent(), /요청/)
  await dr.locator('.tab', { hasText: 'design' }).click()
  await dr.locator('.mmd[data-state="done"] svg').nth(1).waitFor({ timeout: 20000 })
  assert.equal(await dr.locator('.mmd[data-state="done"]').count(), 2)
  assert.match(await dr.locator('.mmd').first().textContent(), /TrashBin/)
  assert.match(await dr.locator('.mmd').nth(1).textContent(), /POST \/notes\/\{id\}\/restore/)
  assert.equal(await dr.locator('.d-panel:not([hidden]) .doc-panel table th').first().textContent(), '항목')
  await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = b.querySelector('.docs').offsetTop - 60 })
  await shot(page, 'detail-design-1280-light.png')
  await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = 0 })
  await shot(page, 'detail-top-1280-light.png')
  await dr.locator('.tab', { hasText: 'tasks' }).click()
  assert.equal(await dr.locator('.d-panel:not([hidden]) .doc-panel li.task input:checked').count(), 5)
  await dr.locator('.tab', { hasText: /^spec$/ }).click()
  assert.match(await dr.locator('.d-panel:not([hidden]) .doc-panel').textContent(), /WHEN 사용자가 노트를 지운 뒤/)
  // 출처 · 산출물: 요청의 첨부(드라이브 파일 · 첨부 폴더) · record.md 의 PR · 영상
  const prov = (k) => dr.locator(`.prov-link[data-prov="${k}"]`)
  await prov('pr').first().waitFor()
  assert.equal(await prov('file').getAttribute('href'), 'https://drive.google.com/file/d/EXAMPLEfileId000000000000000000/view')
  assert.match(await prov('file').textContent(), /지운 노트 문의 모음\.xlsx/)
  assert.equal(await prov('folder').getAttribute('href'), 'https://drive.google.com/drive/folders/EXAMPLEfolderId0000000000000000')
  assert.deepEqual(await prov('pr').evaluateAll((n) => n.map((x) => [x.getAttribute('href'), x.querySelector('.prov-label').textContent])),
    [['https://github.com/example-org/notes-app/pull/41', '#41'], ['https://github.com/example-org/web-shell/pull/7', 'web-shell #7']])
  assert.deepEqual(await prov('video').evaluateAll((n) => n.map((x) => [x.getAttribute('href'), x.querySelector('.prov-label').textContent])),
    [['https://www.youtube.com/watch?v=demoVideo01', '데모(실제 화면)'], ['https://www.youtube.com/watch?v=explainVd02', '구현 설명'],
      // (12-08) 다시 찍어 밀려난 판은 뒤에 「이전 버전」으로 — 썸네일(.vcard)에는 지금 판 둘만
      ['https://www.youtube.com/watch?v=demoOldV001', '이전 버전 · 데모'], ['https://www.youtube.com/watch?v=explOldV002', '이전 버전 · 설명']])
  assert.equal(st.docReads, 2, '출처 링크도 같은 문서 읽기를 쓴다')
  await page.locator('#drawerBody').evaluate((b) => { const p = b.querySelector('.prov'); b.scrollTop = p.offsetTop - 120 })
  await shot(page, 'detail-prov-videos-1280-light.png')
  await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = 0 })
  // 검수 · 피드백 단추(소유자): Accept 는 열려 있고 넷 다 보인다
  assert.deepEqual(await dr.locator('.acts [data-act]').evaluateAll((n) => n.map((b) => [b.dataset.act, b.disabled])),
    [['accept', false], ['feedback', false], ['hold', false], ['drop', false]])
  // 영상 썸네일을 누르면 유튜브가 새 탭에
  const [pop] = await Promise.all([ctx.waitForEvent('page'), dr.locator('.vcard').first().click()])
  await pop.waitForLoadState()
  assert.equal(pop.url(), 'https://www.youtube.com/watch?v=demoVideo01')
  await pop.close()
  // 다시 열면 문서를 다시 읽지 않는다(바뀐 때가 같으면)
  await page.keyboard.press('Escape')
  await dr.waitFor({ state: 'hidden' })
  assert.doesNotMatch(page.url(), /open=/)
  await page.locator('.kc[data-key="notes/add-trash-bin"]').click()
  await dr.locator('.tab').first().waitFor()
  assert.equal(st.docReads, 2)
  assert.equal(await dr.locator('.tab[aria-selected="true"]').textContent(), '결과', '다시 열면 늘 「결과」부터')
  await page.keyboard.press('Escape')
  // 주소로 바로 열기(?open=)
  await page.goto(ORIGIN + '?open=notes%2Fsearch-index-rebuild')
  await dr.waitFor()
  await dr.locator('.tab').first().waitFor()
  const kv2 = await dr.locator('.info-kv').textContent()
  assert.ok(kv2.includes('열림 · 충돌') && kv2.includes('CI 통과') && kv2.includes('없음(PR 브랜치 · main 에서 읽음)'), kv2)
  await page.keyboard.press('Escape')
  // 작업 트리 전체 미커밋(약속 v1.1 뒤 칸) · 날짜만 아는 만든 때
  await page.locator('.kc[data-key="notes/offline-sync"]').click()
  await dr.locator('[data-dirty-all="5"]').waitFor()
  assert.match(await dr.locator('.info-kv').textContent(), /미커밋 3개 파일안 올린 커밋 2개작업 트리 전체 미커밋 5개/)
  await page.keyboard.press('Escape')
  await page.locator('.kc[data-key="notes/export-pdf"]').click()
  assert.match(await dr.locator('.info-kv').textContent(), /만든 때2026-12-02 · 12\/2/)
  await ctx.close()
})

// 2a. 2단계: 검수 · 피드백 보내기(소유자) — 「받은 사건」에 A~E 한 줄 · 쓰기 권한은 처음 누를 때 · 처리 결과를 다음 읽기에서
// (2026-12-09) 휴대폰 뒤로 가기 = 열린 팝업 닫기 — 자세히 보기 · 새 요청 서랍 · 확인 창
await check('뒤로 가기 — 자세히 보기 · 새 요청 서랍이 열려 있으면 닫고(보드는 그대로), 단추로 닫은 뒤의 뒤로 가기는 남은 칸 없이', async () => {
  const { ctx, page } = await newPage('back-closes', { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true })
  await signIn(page)
  await boardReady(page)
  const back = () => page.evaluate(() => history.back())
  const dr = page.locator('#drawer')
  // 열고 → 뒤로 가기 → 닫힘 · 주소에서 open 빠짐 · 보드 그대로
  await page.locator('.kc[data-key="notes/add-trash-bin"]').click()
  await dr.waitFor()
  assert.match(page.url(), /[?&]open=notes%2Fadd-trash-bin/)
  await back()
  await dr.waitFor({ state: 'hidden' })
  assert.doesNotMatch(page.url(), /[?&]open=/)
  await boardReady(page)
  // 단추로 닫으면 넣어 둔 칸을 걷는다 — 다시 열고 뒤로 가기도 그대로 닫힘(남은 칸이 엉키지 않음)
  const len0 = await page.evaluate(() => history.length)
  await page.locator('.kc[data-key="notes/add-trash-bin"]').click()
  await dr.waitFor()
  await page.locator('#drawer .close').click()
  await dr.waitFor({ state: 'hidden' })
  await page.waitForTimeout(300)
  await page.locator('.kc[data-key="notes/offline-sync"]').click()
  await dr.waitFor()
  await back()
  await dr.waitFor({ state: 'hidden' })
  await boardReady(page)
  assert.ok(await page.evaluate(() => history.length) >= len0)
  // 새 요청 서랍도 뒤로 가기로 닫힘
  if (await page.locator('#newReqBtn').isVisible() && await page.locator('#newReqBtn').isEnabled()) {
    await page.locator('#newReqBtn').click()
    await page.locator('#newDrawer').waitFor()
    await back()
    await page.locator('#newDrawer').waitFor({ state: 'hidden' })
    await boardReady(page)
  }
  await ctx.close()
})

await check('2단계 검수 · 피드백 — Accept(확인 창 · head=) · 피드백 · 보류 · 버림이 「받은 사건」 A~E 덧붙이기, 처리 결과가 카드에', async () => {
  const { ctx, page, st } = await newPage('acts')
  await signIn(page)
  await boardReady(page)
  assert.equal(st.metas, 1, '「받은 사건」 보호(쓸 수 있는지)는 한 번만 읽는다')
  await page.locator('.kc[data-key="notes/add-trash-bin"]').click()
  const dr = page.locator('#drawer')
  const acts = dr.locator('.acts')
  await acts.locator('[data-act="accept"]').waitFor()
  assert.match(await acts.locator('.act-who').textContent(), /보내는 사람 tester@example\.com/)
  // Accept: 확인 창 — 취소하면 아무것도 보내지 않는다
  await acts.locator('[data-act="accept"]').click()
  const cf = page.locator('.cf-box')
  await cf.waitFor()
  assert.match(await cf.textContent(), /PR #41 의 지금 커밋 a1b2c3d/)
  await shot(page, 'confirm-accept-1280.png')
  await page.keyboard.press('Escape')
  await cf.waitFor({ state: 'detached' })
  assert.ok(await dr.isVisible(), 'Esc 는 확인 창만 닫는다')
  assert.equal(st.appends.length, 0)
  assert.equal(await page.evaluate(() => (window.__gisReqs || []).length), 1, '아직 쓰기 권한을 묻지 않았다')
  // 확인 → 쓰기 권한(spreadsheets)을 그때 묻고 → 한 줄 덧붙이기
  await acts.locator('[data-act="accept"]').click()
  await page.locator('.cf-box [data-confirm="ok"]').click()
  await page.waitForFunction(() => /보냈어요/.test(document.querySelector('#drawer .act-msg').textContent))
  const req = await page.evaluate(() => window.__gisReqs[1])
  assert.ok(req.scope.split(' ').includes('https://www.googleapis.com/auth/spreadsheets'), req.scope)
  assert.equal(req.login_hint, 'tester@example.com')
  assert.equal(st.appends.length, 1)
  const a0 = st.appends[0]
  assert.equal(a0.auth, 'Bearer tok-2')
  assert.equal(a0.query.valueInputOption, 'RAW', '글이 수식으로 읽히지 않게')
  assert.equal(a0.query.insertDataOption, 'INSERT_ROWS')
  assert.equal(a0.body.values.length, 1)
  const [at, who, key, kind, text] = a0.body.values[0]
  assert.match(at, /^2026-12-05T21:0\d:\d\d\+09:00$/)
  assert.deepEqual([who, key, kind, text, a0.body.values[0].length], ['tester@example.com', 'notes/add-trash-bin', 'accept', 'head=a1b2c3d4e5f60718293a4b5c6d7e8f9012345678', 5])
  // 보내자마자: 카드 「처리 중 · Accept」, Accept 는 닫힘(처리 중)
  await page.locator('.kc[data-key="notes/add-trash-bin"] .pill.ev[data-ev="pending"]').waitFor()
  assert.equal(await page.locator('.kc[data-key="notes/add-trash-bin"] .pill.ev').textContent(), '처리 중 · Accept')
  assert.ok(await acts.locator('[data-act="accept"]').isDisabled())
  assert.match(await acts.locator('[data-why="accept"]').textContent(), /보낸 Accept 를 처리하는 중/)
  await acts.locator('.ev-list li[data-ev-kind="accept"]').waitFor()
  // 피드백: 글 칸 → 보내기(확인 창 없음, 쓰기 권한은 이미 있음). 쓰던 글은 1분 다시 읽기에도 그대로
  await acts.locator('[data-act="feedback"]').click()
  const ta = acts.locator('.fb-box textarea')
  await ta.fill('되살린 노트가 원래 폴더 맨 위에 오면 좋겠어요.\n폴더가 지워졌으면 「받은 노트」로.')
  // 수집기가 Accept 를 받아 한 걸음 갔다(처리 결과 · 사건 진행) — 다음 읽기에서 보인다
  const ev = st.book['받은 사건']
  ev[ev.length - 1][5] = kstIso(NOW + 30000); ev[ev.length - 1][6] = '진행 중 — archive 커밋 7c7c7c7 푸시 · CI 기다림'
  const row = st.book['변경'].find((r) => r[0] === 'notes/add-trash-bin')
  row[22] = 'accept: 진행 중 — archive 커밋 7c7c7c7 푸시 · CI 기다림'
  await page.clock.fastForward(61000)
  await page.waitForFunction(() => /^진행 중 — archive/.test((document.querySelector('.kc[data-key="notes/add-trash-bin"] .pill.ev') || {}).textContent || ''))
  assert.equal(await page.locator('.kc[data-key="notes/add-trash-bin"] .pill.ev').getAttribute('data-ev'), 'progress')
  assert.equal(await ta.inputValue(), '되살린 노트가 원래 폴더 맨 위에 오면 좋겠어요.\n폴더가 지워졌으면 「받은 노트」로.', '쓰던 글이 그대로')
  await acts.locator('[data-fb-send]').click()
  await page.waitForFunction(() => /「반려」 보냈어요/.test(document.querySelector('#drawer .act-msg').textContent) && document.querySelectorAll('#drawer .ev-list li[data-ev-kind="feedback"]').length === 1)
  assert.equal(st.appends.length, 2)
  assert.deepEqual(st.appends[1].body.values[0].slice(1), ['tester@example.com', 'notes/add-trash-bin', 'feedback', '되살린 노트가 원래 폴더 맨 위에 오면 좋겠어요.\n폴더가 지워졌으면 「받은 노트」로.'])
  assert.equal(await page.evaluate(() => window.__gisReqs.length), 2, '쓰기 권한은 한 번만 묻는다')
  assert.ok(await acts.locator('.fb-box').isHidden(), '보낸 뒤 글 칸을 접는다')
  // 보류: 확인 없이 — 곧바로 「보류 풀기」 · (v1.41) 카드는 「판단 보류」 열로(열이 말하므로 「보류」 표시는 없다)
  await acts.locator('[data-act="hold"]').click()
  await acts.locator('[data-act="unhold"]').waitFor()
  assert.equal(st.appends[2].body.values[0][3], 'hold')
  await page.locator('.kb-col[data-stage="판단 보류"] .kc[data-key="notes/add-trash-bin"]').waitFor()
  assert.equal(await page.locator('.kc[data-key="notes/add-trash-bin"] [data-held]').count(), 0)
  // 버림: 확인 창(까닭은 골라서) — (v1.8.1) 작업 트리 · 가지 · 원격 가지를 지운다는 빨간 경고 · 「버리고 지우기」
  assert.equal(await acts.locator('[data-act="drop"] .act-sub').textContent(), '병합 안 함 · PR 닫고 지움')
  await acts.locator('[data-act="drop"]').click()
  assert.equal(await page.locator('.cf-box .cf-warn').textContent(), DROP_WARN)
  assert.equal(await page.locator('.cf-box [data-confirm="ok"]').textContent(), '버리고 지우기')
  await page.locator('.cf-box textarea').fill('다음 분기로 미뤄요')
  await shot(page, 'confirm-drop-1280.png')
  await page.locator('.cf-box [data-confirm="ok"]').click()
  await page.waitForFunction(() => document.querySelectorAll('#drawer .ev-list li[data-ev-kind="drop"]').length === 1)
  assert.deepEqual(st.appends[3].body.values[0].slice(2), ['notes/add-trash-bin', 'drop', '다음 분기로 미뤄요'])
  // 수집기가 끝까지 처리: Accept 는 보류로 멈춤(실패), 보류함, 버림
  const evs = st.book['받은 사건']
  const done = (kind, res) => { const r = evs.filter((x) => x[2] === 'notes/add-trash-bin' && x[3] === kind).pop(); r[5] = kstIso(NOW + 90000); r[6] = res }
  done('accept', '실패: 보류로 멈춤'); done('feedback', '피드백 받음 — record.md 에 덧붙임'); done('hold', '보류함'); done('drop', '버림 — PR 닫음 · 지움(작업 트리 · 가지 · 원격 가지) · 보관본 14일')
  row[21] = kstIso(NOW + 70000); row[22] = 'accept: 실패: 보류로 멈춤'
  await page.clock.fastForward(61000)
  await page.waitForFunction(() => /^실패: 보류로 멈춤/.test((document.querySelector('.kc[data-key="notes/add-trash-bin"] .pill.ev') || {}).textContent || ''))
  assert.equal(await page.locator('.kc[data-key="notes/add-trash-bin"] .pill.ev').first().getAttribute('data-ev'), 'bad')
  assert.deepEqual(await acts.locator('.ev-list li').evaluateAll((n) => n.map((x) => [x.dataset.evKind, x.dataset.ev])),
    [['drop', 'ok'], ['hold', 'ok'], ['feedback', 'ok'], ['accept', 'bad']])
  assert.match(await acts.locator('[data-why="accept"]').textContent(), /보류 중이에요/)
  await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = b.querySelector('.acts').offsetTop - 120 })
  await shot(page, 'detail-acts-1280-light.png')
  // 처리 결과는 목록 보기 카드에도
  await page.keyboard.press('Escape')
  await page.locator('#viewSeg [data-view="list"]').click()
  assert.match(await page.locator('.lv-card[data-key="notes/add-trash-bin"] .pill.ev').first().textContent(), /^실패: 보류로 멈춤/)
  await ctx.close()
})

// 2b. 2단계: 소유자만 · 쓰기 403 · 쓰기 권한 거절
await check('2단계 — 쓸 수 없는 사람에게는 「소유자만」, 쓰기 403 이면 「소유자만」으로 바뀜, 쓰기 권한을 허락하지 않으면 보내지 않음', async () => {
  {
    const { ctx, page, st } = await newPage('viewer', {}, { canWrite: false })
    await signIn(page)
    await boardReady(page)
    await page.locator('.kc[data-key="notes/add-trash-bin"]').click()
    await page.locator('#drawer .acts [data-write="no"]').waitFor()
    assert.match(await page.locator('#drawer .acts').textContent(), /소유자만/)
    assert.equal(await page.locator('#drawer .acts [data-act]').count(), 0, '단추를 숨김')
    assert.equal(st.appends.length, 0)
    await page.locator('#drawer .tab').first().waitFor()
    await page.waitForTimeout(400) // (서랍이 미끄러져 들어오는 동안)
    await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = b.querySelector('.acts').offsetTop - 160 })
    await shot(page, 'detail-acts-viewer-1280.png')
    await ctx.close()
  }
  {
    // 보호 정보가 없어 모름 → 단추는 보이고, 보내 보니 403 → 「소유자만」
    const { ctx, page, st } = await newPage('write-403', {}, { canWrite: null, write403: true })
    await signIn(page)
    await boardReady(page)
    await page.locator('.kc[data-key="notes/offline-sync"]').click()
    const acts = page.locator('#drawer .acts')
    await acts.locator('[data-act="hold"]').click()
    await acts.locator('[data-write="no"]').waitFor()
    assert.match(await acts.locator('.act-msg').textContent(), /보내지 못했어요 — 이 시트에 쓸 권한이 없어요/)
    assert.equal(st.appends.length, 1)
    assert.equal(await page.locator('.kc[data-key="notes/offline-sync"] [data-held]').count(), 0, '보내지 못한 보류는 보이지 않음')
    await ctx.close()
  }
  for (const mode of ['noscope', 'popup_closed']) {
    const { ctx, page, st } = await newPage('write-' + mode, {}, {}, `window.__gisWriteMode = ${JSON.stringify(mode)}`)
    await signIn(page)
    await boardReady(page)
    await page.locator('.kc[data-key="notes/offline-sync"]').click()
    const acts = page.locator('#drawer .acts')
    await acts.locator('[data-act="hold"]').click()
    await page.waitForFunction(() => /보내지 못했어요/.test(document.querySelector('#drawer .act-msg').textContent))
    assert.match(await acts.locator('.act-msg').textContent(), mode === 'noscope' ? /편집 권한을 허락하지 않아/ : /쓰기 권한을 받지 못해 보내지 않았어요 — popup_closed/)
    assert.equal(st.appends.length, 0)
    assert.equal(await acts.locator('[data-act="hold"]').isDisabled(), false, '다시 누를 수 있다')
    await ctx.close()
  }
  {
    // (v1.11) 병합 실패(충돌)에서도 Accept — 확인 창은 「바로 병합하지 않고 기다림」, 줄은 head=<지금 커밋>. PR 없는 검수 대기는 head 없이
    const { ctx, page, st } = await newPage('accept-rules')
    await signIn(page)
    await boardReady(page)
    await page.goto(ORIGIN + '?open=notes%2Fsearch-index-rebuild')
    await page.locator('#drawer .acts [data-act="accept"]').waitFor()
    assert.equal(await page.locator('#drawer .acts [data-act="accept"]').isDisabled(), false)
    assert.equal(await page.locator('#drawer [data-why="accept"]').count(), 0)
    await page.locator('#drawer .acts [data-act="accept"]').click()
    assert.match(await page.locator('.cf-box').textContent(), /지금은 병합 실패\(충돌 · CI 실패\)라 바로 병합하지 않고 기다려요 — .*다시 검수하지 않고 이어서 병합해요/)
    await shot(page, 'confirm-accept-blocked-1280.png')
    await page.locator('.cf-box [data-confirm="ok"]').click()
    await page.waitForFunction(() => /보냈어요/.test(document.querySelector('#drawer .act-msg').textContent))
    assert.deepEqual(st.appends[0].body.values[0].slice(2), ['notes/search-index-rebuild', 'accept', 'head=39badbad39badbad39badbad39badbad39badbad'])
    st.appends.length = 0
    await page.keyboard.press('Escape')
    await page.locator('.kc[data-key="book/onboarding-guide"]').click()
    await page.locator('#drawer .acts [data-act="accept"]').click()
    assert.match(await page.locator('.cf-box').textContent(), /PR 이 없는 change 예요/)
    await page.locator('.cf-box [data-confirm="ok"]').click()
    await page.waitForFunction(() => /보냈어요/.test(document.querySelector('#drawer .act-msg').textContent))
    assert.deepEqual(st.appends[0].body.values[0].slice(2), ['book/onboarding-guide', 'accept', ''])
    await ctx.close()
  }
  {
    // 약속 1.10 이하 시트(옛 수집기 — 병합 실패의 Accept 를 거절함)면 지금처럼 닫는다
    const { ctx, page } = await newPage('accept-rules-110', {}, { book: toSheet(example(NOW), { contract: '1.10' }) })
    await signIn(page)
    await boardReady(page)
    await page.goto(ORIGIN + '?open=notes%2Fsearch-index-rebuild')
    await page.locator('#drawer .acts [data-act="accept"]').waitFor()
    assert.ok(await page.locator('#drawer .acts [data-act="accept"]').isDisabled())
    assert.match(await page.locator('#drawer [data-why="accept"]').textContent(), /충돌 · CI 실패를 먼저/)
    await ctx.close()
  }
})

// 2c. (v1.3) 새 요청 — 서랍 · 받은 사건 propose 줄(체크 끔 · 켬) · 드라이브 첨부 · 끌어다 놓기 · 링크 · 「접수」 열 카드
await check('새 요청 — 서랍 · 「받은 사건」 propose 줄 그대로(review=none · review=plan + 첨부) · 드라이브에 올리고 회사 읽기 · 끌어다 놓기 · 「접수」 열 카드', async () => {
  const { ctx, page, st } = await newPage('new-request')
  await signIn(page)
  await boardReady(page)
  const btn = page.locator('#newReqBtn')
  assert.equal(await btn.getAttribute('title'), '새 요청 — 글 · 음성 · 첨부를 시트 「받은 사건」에 한 줄로 보내요(저장소는 알아서 정해도 돼요)')
  await btn.click()
  const nr = page.locator('#newDrawer')
  await nr.waitFor()
  // 저장소 = (v1.4) 기본 「알아서 정하기」 + 「정보」 등록 저장소
  assert.deepEqual(await page.$$eval('#nrRepo option', (n) => n.map((o) => [o.value, o.textContent])),
    [['auto', '알아서 정하기 — 작업자가 내용을 보고 정해요'], ['notes', 'notes — example-org/notes-app'], ['book', 'book — example-org/handbook']])
  assert.equal(await page.locator('#nrRepo').inputValue(), 'auto')
  assert.equal(await page.locator('#nrReview').isChecked(), false, '체크는 기본 끔')
  assert.match(await page.locator('#nrWho').textContent(), /보내는 사람 시험 사용자\(PO · UI\/UX\)/)
  // (v1.4) 글 · 음성 · 파일 · 링크가 모두 비면 「보내기」가 닫혀 있다(빈칸만 있는 글도 빈 것)
  const send = page.locator('#nrSend')
  assert.ok(await send.isDisabled())
  assert.equal(await send.getAttribute('data-why'), 'empty')
  assert.equal(await send.getAttribute('title'), '글 · 음성 · 파일 · 링크 가운데 하나는 있어야 보낼 수 있어요')
  await page.locator('#nrText').fill('   \n  ')
  assert.ok(await send.isDisabled())
  await page.locator('#nrText').press('Control+Enter')
  assert.equal(await page.locator('#nrMsg').textContent(), '글 · 음성 · 파일 · 링크 가운데 하나는 있어야 보낼 수 있어요.')
  await page.locator('#nrLinks').fill('https://example.com/x')
  assert.ok(!(await send.isDisabled()), '링크 하나만 있어도 보낼 수 있다')
  await page.locator('#nrLinks').fill('')
  assert.ok(await send.isDisabled())
  await page.setInputFiles('#nrFile', [{ name: 'x.txt', mimeType: 'text/plain', buffer: Buffer.from('x') }])
  assert.ok(!(await send.isDisabled()), '파일 하나만 있어도 보낼 수 있다')
  await page.locator('#nrFiles .nr-x').click()
  assert.ok(await send.isDisabled())
  assert.equal(st.appends.length, 0)
  await page.selectOption('#nrRepo', 'notes')
  // 체크 끔 · 첨부 없음 → review=none · 빈 줄 · 글
  await page.locator('#nrText').fill('  노트를 날짜별로 묶어 보고 싶어요.\n이번 주 · 지난주처럼요.  ')
  await page.locator('#nrSend').click()
  await nr.waitFor({ state: 'hidden' })
  assert.equal(st.appends.length, 1)
  const [at0, who0, key0, kind0, text0] = st.appends[0].body.values[0]
  assert.match(at0, /^2026-12-05T21:0\d:\d\d\+09:00$/)
  assert.deepEqual([who0, key0, kind0, text0, st.appends[0].body.values[0].length], ['tester@example.com', 'notes', 'propose', 'review=none\n\n노트를 날짜별로 묶어 보고 싶어요.\n이번 주 · 지난주처럼요.', 5])
  assert.equal(st.appends[0].query.valueInputOption, 'RAW')
  const req0 = await page.evaluate(() => window.__gisReqs[1])
  assert.ok(req0.scope.split(' ').includes(WRITE_SCOPE) && !req0.scope.split(' ').includes(DRIVE_SCOPE), '파일이 없으면 드라이브를 묻지 않는다: ' + req0.scope)
  assert.equal(st.drive.auth.length, 0)
  assert.match(await page.locator('#toast').textContent(), /새 요청을 보냈어요 — 1분 안에 접수해요. 「접수」 열에서 볼 수 있어요/)
  // 보낸 줄이 곧바로 「접수」 열 맨 앞에
  await page.waitForFunction(() => document.querySelectorAll('.rq-card').length === 5)
  assert.match(await page.locator('.kb-col[data-stage="접수"] .kc').first().textContent(), /notes[\s\S]*노트를 날짜별로 묶어/)
  // 다시 열면 빈 글 · (v1.4) 저장소는 다시 「알아서 정하기」
  await btn.click()
  await nr.waitFor()
  assert.equal(await page.locator('#nrText').inputValue(), '')
  assert.equal(await page.locator('#nrRepo').inputValue(), 'auto')
  // 체크 켬 · 파일 고르기 하나 · 화면 어디든 끌어다 놓기 하나 · 링크 둘
  await page.selectOption('#nrRepo', 'book')
  await page.locator('#nrText').fill('회의록 양식을 하나로 맞춰 주세요.\n\n지금은 팀마다 달라요.')
  await page.locator('#nrReview').check()
  await page.setInputFiles('#nrFile', [{ name: '화면 설계.png', mimeType: 'image/png', buffer: Buffer.from([137, 80, 78, 71, 13, 10, 26, 10, 1, 2, 3]) }])
  const dt = await page.evaluateHandle(() => { const d = new DataTransfer(); d.items.add(new File(['지난 회의록 메모'], '끌어온   메모.txt', { type: 'text/plain' })); return d })
  await page.dispatchEvent('main', 'dragenter', { dataTransfer: dt })
  assert.ok(await page.evaluate(() => document.body.classList.contains('dragging')), '끌어다 놓는 동안 화면 전체가 놓는 곳')
  await page.dispatchEvent('main', 'drop', { dataTransfer: dt })
  assert.ok(!(await page.evaluate(() => document.body.classList.contains('dragging'))))
  assert.deepEqual(await page.$$eval('#nrFiles li', (n) => n.map((x) => [x.dataset.file, x.dataset.state])), [['화면 설계.png', 'ready'], ['끌어온 메모.txt', 'ready']])
  await page.locator('#nrLinks').fill('디자인 시안 https://www.figma.com/file/EXAMPLEdesign\nhttps://example.com/minutes-guide')
  await shot(page, 'new-request-1280-light.png')
  // 링크 줄에 주소가 없으면 보내지 않는다
  await page.locator('#nrLinks').fill('디자인 시안 https://www.figma.com/file/EXAMPLEdesign\n주소 없는 줄')
  await page.locator('#nrSend').click()
  assert.match(await page.locator('#nrMsg').textContent(), /링크 줄에 http\(s\) 주소가 없어요 — 「주소 없는 줄」/)
  await page.locator('#nrLinks').fill('디자인 시안 https://www.figma.com/file/EXAMPLEdesign\nhttps://example.com/minutes-guide')
  await page.locator('#nrSend').click()
  await nr.waitFor({ state: 'hidden' })
  // 쓰기와 drive.file 을 한 번의 동의로
  const req1 = await page.evaluate(() => window.__gisReqs[2])
  assert.ok(req1.scope.split(' ').includes(WRITE_SCOPE) && req1.scope.split(' ').includes(DRIVE_SCOPE), req1.scope)
  // 드라이브: 「change 보드 첨부」 폴더를 찾고(없음) 만들고, 파일마다 이어 올리기 → 회사 읽기(찾기에는 안 나옴)
  assert.equal(st.drive.lists, 1)
  assert.deepEqual(st.drive.made, [{ name: 'change 보드 첨부', mimeType: 'application/vnd.google-apps.folder' }])
  assert.deepEqual(st.drive.inits.map((x) => [x.query.uploadType, x.body.name, x.body.parents, x.type, x.length]),
    [['resumable', '화면 설계.png', ['FOLDER1'], 'image/png', '11'], ['resumable', '끌어온   메모.txt', ['FOLDER1'], 'text/plain', String(Buffer.byteLength('지난 회의록 메모'))]])
  assert.deepEqual(st.drive.puts.map((x) => [x.n, x.range]), [[1, 'bytes 0-10/11'], [2, `bytes 0-${Buffer.byteLength('지난 회의록 메모') - 1}/${Buffer.byteLength('지난 회의록 메모')}`]])
  assert.deepEqual(st.drive.perms, [1, 2].map((n) => ({ file: 'FILE' + n, body: { type: 'domain', role: 'reader', domain: 'example.com', allowFileDiscovery: false } })))
  assert.ok(st.drive.auth.every(([m, a]) => m === 'PUT' ? a === undefined : a === 'Bearer tok-2'), JSON.stringify(st.drive.auth)) // (이어 올리기 주소에는 토큰을 싣지 않는다)
  assert.equal(st.appends.length, 2)
  assert.deepEqual(st.appends[1].body.values[0].slice(1), ['tester@example.com', 'book', 'propose',
    'review=plan\n\n회의록 양식을 하나로 맞춰 주세요.\n\n지금은 팀마다 달라요.\n\n첨부:\n- kind=file mime=image/png 화면 설계.png https://drive.google.com/file/d/FILE1/view\n- kind=file mime=text/plain 끌어온 메모.txt https://drive.google.com/file/d/FILE2/view\n' +
    '- 디자인 시안 https://www.figma.com/file/EXAMPLEdesign\n- 링크 https://example.com/minutes-guide'])
  await page.waitForFunction(() => document.querySelectorAll('.rq-card').length === 6)
  const mine = page.locator('.rq-card').first()
  assert.equal(await mine.getAttribute('data-repo'), 'book')
  assert.equal(await mine.locator('[data-review="plan"]').count(), 1)
  assert.equal(await mine.locator('[data-att]').textContent(), '첨부 4')
  // 수집기: 접수 → (작업자가 만들고 잇기) change 만듦 → 보드에 보이면 요청 카드는 빠짐
  const ev = st.book['받은 사건']
  const mineRow = ev[ev.length - 1]
  mineRow[5] = kstIso(NOW + 60000); mineRow[6] = '접수 — change 로 만드는 중'
  await page.clock.fastForward(61000)
  await page.waitForFunction(() => (document.querySelector('.rq-card[data-repo="book"][data-rq="received"] .kc-title') || {}).textContent === '회의록 양식을 하나로 맞춰 주세요.\n\n지금은 팀마다 달라요.')
  mineRow[6] = 'change 만듦 — book/minutes-template'
  await page.clock.fastForward(61000)
  await page.locator('.rq-card[data-repo="book"][data-rq="made"]').click()
  await page.locator('#drawer [data-made-key="book/minutes-template"]').waitFor()
  await page.locator('#drawer .close').click()
  const row = st.book['변경'].find((r) => r[0] === 'notes/keyboard-shortcuts').slice()
  row[0] = 'book/minutes-template'; row[1] = 'example-org/handbook'; row[2] = 'minutes-template'; row[3] = '회의록 양식 하나로'; row[4] = 'proposal 검토'; row[24] = '먼저'; row[25] = ''
  st.book['변경'].push(row)
  await page.clock.fastForward(61000)
  await page.locator('.kb-col[data-stage="proposal 검토"] .kc[data-key="book/minutes-template"]').waitFor()
  assert.equal(await page.locator('.rq-card[data-repo="book"][data-rq="made"]').count(), 0, '보드에 보이면 요청 카드는 빠진다')
  assert.equal(await page.locator('.kc[data-key="book/minutes-template"] .appr').textContent(), 'proposal ○ PO → spec ○ 비즈니스 → design ○ 아키텍트')
  // 서랍을 닫아도 쓰던 글 · 고른 저장소는 남는다(이 기기에)
  await btn.click()
  await page.locator('#nrText').fill('쓰다 만 글')
  await page.selectOption('#nrRepo', 'book')
  await page.keyboard.press('Escape')
  await nr.waitFor({ state: 'hidden' })
  await page.reload()
  await boardReady(page)
  await page.locator('#newReqBtn').click()
  assert.equal(await page.locator('#nrText').inputValue(), '쓰다 만 글')
  assert.equal(await page.locator('#nrRepo').inputValue(), 'book')
  await ctx.close()
})

// 2d. (v1.3) 드라이브가 막혀도 글은 보낸다
await check('새 요청 — 드라이브 꺼짐 · 드라이브 허락 안 함 · 쓰기 권한 창 닫힘: 까닭을 보이고 「파일 빼고 보내기」로 글은 보냄', async () => {
  {
    const { ctx, page, st } = await newPage('drive-off', {}, { drive: 'off' })
    await signIn(page)
    await boardReady(page)
    await page.locator('#newReqBtn').click()
    await page.selectOption('#nrRepo', 'notes')
    await page.locator('#nrText').fill('첨부가 있는 요청')
    await page.setInputFiles('#nrFile', [{ name: 'a.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.4') }])
    await page.locator('#nrLinks').fill('참고 https://example.com/ref')
    await page.locator('#nrSend').click()
    await page.locator('#nrSkip').waitFor()
    assert.match(await page.locator('#nrMsg').textContent(), /^파일 1개를 올리지 못했어요 — 드라이브 올리기가 아직 켜지지 않았어요\(이 앱의 Google 프로젝트에서 Drive API 가 꺼져 있음\)[\s\S]*「파일 빼고 보내기」/)
    assert.equal(await page.locator('#nrFiles li').getAttribute('data-state'), 'bad')
    assert.equal(st.appends.length, 0, '아직 보내지 않았다')
    assert.equal(await page.locator('#nrText').inputValue(), '첨부가 있는 요청', '글은 그대로')
    await shot(page, 'new-request-drive-off-1280.png')
    await page.locator('#nrSkip').click()
    await page.locator('#newDrawer').waitFor({ state: 'hidden' })
    assert.deepEqual(st.appends[0].body.values[0].slice(2), ['notes', 'propose', 'review=none\n\n첨부가 있는 요청\n\n첨부:\n- 참고 https://example.com/ref'])
    await ctx.close()
  }
  {
    const { ctx, page, st } = await newPage('drive-nodrive', {}, {}, 'window.__gisWriteMode = "nodrive"')
    await signIn(page)
    await boardReady(page)
    await page.locator('#newReqBtn').click()
    await page.selectOption('#nrRepo', 'book')
    await page.locator('#nrText').fill('드라이브는 허락하지 않음')
    await page.setInputFiles('#nrFile', [{ name: 'b.txt', mimeType: 'text/plain', buffer: Buffer.from('b') }])
    await page.locator('#nrSend').click()
    await page.locator('#nrSkip').waitFor()
    assert.match(await page.locator('#nrMsg').textContent(), /드라이브에 파일을 올리도록 허락하지 않았어요/)
    assert.equal(st.drive.auth.length, 0, '드라이브 범위가 없으면 부르지 않는다')
    await page.locator('#nrSkip').click()
    await page.locator('#newDrawer').waitFor({ state: 'hidden' })
    assert.deepEqual(st.appends[0].body.values[0].slice(2), ['book', 'propose', 'review=none\n\n드라이브는 허락하지 않음'])
    await ctx.close()
  }
  {
    const { ctx, page, st } = await newPage('grant-closed', {}, {}, 'window.__gisWriteMode = "popup_closed"')
    await signIn(page)
    await boardReady(page)
    await page.locator('#newReqBtn').click()
    await page.selectOption('#nrRepo', 'book')
    await page.locator('#nrText').fill('창을 닫음')
    await page.setInputFiles('#nrFile', [{ name: 'c.txt', mimeType: 'text/plain', buffer: Buffer.from('c') }])
    await page.locator('#nrSend').click()
    await page.waitForFunction(() => /보내지 못했어요 — 쓰기 권한을 받지 못해 보내지 않았어요 — popup_closed/.test(document.getElementById('nrMsg').textContent))
    assert.equal(st.appends.length, 0)
    assert.equal(st.drive.auth.length, 0)
    assert.equal(await page.locator('#nrFiles li').getAttribute('data-state'), 'ready', '파일은 그대로 — 다시 누르면 다시 묻는다')
    assert.equal(await page.locator('#nrSend').isDisabled(), false)
    await ctx.close()
  }
})

// 2d-2. (2026-12-19 dashboard-resumable-upload) 이어 올리기 — 휴대폰에서 녹화(54MB)를 올리다 다른 앱 · 탭에 다녀오면 처음부터 다시 올라가던 결함.
// 위 가짜 드라이브(실제 규칙의 이어 올리기 서버)에 고장을 끼워: 끊김 · 503 · 연결 없음 · 화면 숨김(얼어붙은 연결) · 새로 고침 · 같은 파일 다시 고르기 ·
// 토큰 만료(한 시간). 조각은 256 KiB(운영 8 MiB), 파일은 조각 다섯(마지막은 짧음). 운영 드라이브는 부르지 않는다(모두 route 가 답함).
const UP_CHUNK = 256 * 1024
const UP_KNOBS = `window.CB_UPLOAD_CHUNK = ${UP_CHUNK}; window.CB_UPLOAD_RETRY_MS = 150; window.CB_UPLOAD_WAKE_MS = 400;`
function bytesOf(n, seed = 7) { const b = Buffer.alloc(n); let x = seed >>> 0; for (let i = 0; i < n; i++) { x = (Math.imul(x, 1103515245) + 12345) >>> 0; b[i] = x >>> 24 } return b }
const REC_NAME = 'Screen_Recording_20261205_210000_Chrome.mp4'
const REC = bytesOf(4 * UP_CHUNK + 12345)
const REC_RANGE = (a, b) => `bytes ${a}-${b - 1}/${REC.length}`
const until = async (fn, ms = 15000, what = '') => { const t0 = Date.now(); while (!fn()) { if (Date.now() - t0 > ms) throw new Error('기다리다 시간 초과 ' + what); await new Promise((r) => setTimeout(r, 25)) } }
// 서랍의 그 파일 줄이 보이는 「드라이브가 받은 바이트」(data-sent)를 바뀔 때마다 적는다 — 진행률이 실제와 맞는지 본다
// (새로 고침 뒤에도 처음부터 적도록 init 스크립트로도 건다 — 되살린 올리기는 서랍이 열리기 전에 시작한다)
const WATCH_SENT = `(() => { const go = () => { if (window.__sentLog) return; const log = window.__sentLog = [];
  const put = () => { const li = document.querySelector('#nrFiles li[data-sent]'); if (!li) return; const v = +li.dataset.sent; if (log[log.length - 1] !== v) log.push(v) };
  new MutationObserver(put).observe(document.getElementById('nrFiles'), { childList: true, subtree: true, attributes: true }); put() };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', go); else go() })()`
const watchSent = (page) => page.evaluate(WATCH_SENT)
function sentMatchesAcks(log, st, size, n = 1) {
  const acked = new Set([0, ...st.drive.acks.filter((a) => a.n === n).map((a) => a.at)])
  assert.ok(log.length >= 2, '진행률이 적혀야 한다: ' + log.join(','))
  log.forEach((v, i) => {
    assert.ok(acked.has(v), `화면의 ${v} 바이트는 드라이브가 받았다고 답한 양이 아니다(${[...acked].join(',')})`)
    if (i) assert.ok(v >= log[i - 1], '진행률은 뒤로 가지 않는다: ' + log.join(','))
  })
  assert.equal(log[log.length - 1], size)
}
const rowSays = (page, re) => page.waitForFunction((src) => new RegExp(src).test((document.querySelector('#nrFiles li .nr-fst') || {}).textContent || ''), re.source)
const setHidden = (page, h) => page.evaluate((h) => {
  Object.defineProperty(document, 'hidden', { configurable: true, get: () => h })
  Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => (h ? 'hidden' : 'visible') })
  document.dispatchEvent(new Event('visibilitychange'))
}, h)
// IndexedDB 의 올리기 기록(meta) · 둔 파일(blob) 수
const upDb = (page) => page.evaluate(() => new Promise((res, rej) => {
  const rq = indexedDB.open('change-board-uploads', 1)
  rq.onupgradeneeded = () => { rq.result.createObjectStore('meta', { keyPath: 'key' }); rq.result.createObjectStore('blob') }
  rq.onerror = () => rej(rq.error)
  rq.onsuccess = () => {
    const db = rq.result, tx = db.transaction(['meta', 'blob']), a = tx.objectStore('meta').getAll(), b = tx.objectStore('blob').getAllKeys()
    tx.oncomplete = () => { db.close(); res({ meta: a.result.map((m) => ({ name: m.name, size: m.size, offset: m.offset, session: !!m.session, result: !!m.result })), blobs: b.result.length }) }
  }
}))
async function waitDb(page, want, what = '') {
  let got = null
  for (let i = 0; i < 100; i++) { got = await upDb(page); try { assert.deepEqual(got, want); return } catch (e) { await page.waitForTimeout(50) } }
  assert.deepEqual(got, want, what)
}
const assembled = (st, n = 1) => Buffer.concat(st.drive.sessions[n - 1].got)
const chunkRanges = (st, from = 0) => st.drive.puts.slice(from).map((p) => p.range)
async function startRec(page, text, file = { name: REC_NAME, mimeType: 'video/mp4', buffer: REC }) {
  await page.locator('#newReqBtn').click()
  await page.locator('#newDrawer').waitFor()
  await page.selectOption('#nrRepo', 'notes')
  await page.locator('#nrText').fill(text)
  await page.setInputFiles('#nrFile', [file])
  await watchSent(page)
  await page.locator('#nrSend').click()
}
const REC_ROW = (text) => ['notes', 'propose', `review=none\n\n${text}\n\n첨부:\n- kind=file mime=video/mp4 ${REC_NAME} https://drive.google.com/file/d/FILE1/view`]

await check('이어 올리기 — 조각 단위 · 끊김(연결 끊김 · 503 · 연결 없음)은 저절로 다시: 받은 양을 물어 그 다음부터, 진행률 = 드라이브가 받은 바이트', async () => {
  const { ctx, page, st } = await newPage('resume-cut', {}, {}, UP_KNOBS)
  const d = st.drive
  d.faults[1] = { cut: 100000 } // 둘째 조각: 앞 100000 바이트만 받고 연결이 끊김
  d.faults[3] = { status: 503 } // 이어 보낸 조각 다음: 드라이브가 잠시 바쁨
  d.faults[5] = { hold: true } // 마지막 조각이 걸린 채 연결이 없어짐(비행기 모드 · 지하철)
  await signIn(page)
  await boardReady(page)
  const text = '녹화를 올리다 다른 앱에 다녀와도 이어서 올라가면 좋겠어요.'
  await startRec(page, text)
  await until(() => d.held.length === 1, 15000, '마지막 조각')
  await ctx.setOffline(true)
  d.release()
  // 연결이 없으면 횟수를 쓰지 않고 기다린다 — 받은 데까지(83%)는 그대로
  await page.locator('#nrFiles li[data-wait="1"]').waitFor()
  assert.equal(await page.locator('#nrFiles li .nr-fst').textContent(), '연결 기다림 83%')
  assert.match(await page.locator('#nrFiles li .nr-fst').getAttribute('title'), /^연결이 끊겨 기다리는 중이에요 — 화면이 다시 보이거나 다시 연결되면 83%부터 이어 올려요\.$/)
  const n0 = d.puts.length
  await page.waitForTimeout(1200)
  assert.equal(d.puts.length, n0, '연결이 없는 동안은 다시 해 보지 않는다')
  await shot(page, 'resumable-upload-wait-1280.png')
  await ctx.setOffline(false) // 다시 연결 → 곧바로 받은 양을 물어 이어 올림
  await page.locator('#newDrawer').waitFor({ state: 'hidden' })
  assert.equal(d.inits.length, 1, '세션은 하나 — 처음부터 다시 올리지 않는다')
  const C = UP_CHUNK, S = REC.length
  // 끊긴 조각 → 묻고(받은 C + 100000 부터) · 503 → 묻고 같은 데부터 · 연결 없음 → 다시 연결되면 묻고 마지막 조각
  assert.deepEqual(chunkRanges(st), [REC_RANGE(0, C), REC_RANGE(C, 2 * C), `bytes */${S}`, REC_RANGE(C + 100000, 2 * C + 100000), REC_RANGE(2 * C + 100000, 3 * C + 100000), `bytes */${S}`,
    REC_RANGE(2 * C + 100000, 3 * C + 100000), REC_RANGE(3 * C + 100000, S), `bytes */${S}`, REC_RANGE(3 * C + 100000, S)])
  assert.equal(d.overlaps, 0, '받은 바이트를 다시 보내지 않는다')
  assert.ok(assembled(st).equals(REC), '드라이브에 모인 바이트 = 원본')
  assert.ok(d.auth.every(([m, a]) => m === 'PUT' ? a === undefined : a === 'Bearer tok-2'), '이어 올리기 주소에는 토큰을 싣지 않는다')
  sentMatchesAcks(await page.evaluate(() => window.__sentLog), st, S)
  assert.deepEqual(st.appends[0].body.values[0].slice(2), REC_ROW(text))
  await waitDb(page, { meta: [], blobs: 0 }, '보내면 이 기기의 올리기 기록을 지운다')
  await ctx.close()
})

await check('이어 올리기 — 화면이 숨은 동안 연결이 얼어도(다른 앱 · 탭), 다시 보이면 걸린 조각을 끊고 받은 양을 물어 이어 올림 · 휴대폰 390 어둡게', async () => {
  const { ctx, page, st } = await newPage('resume-hidden', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: 'dark' }, {}, UP_KNOBS)
  const d = st.drive
  d.faults[2] = { hold: true, keep: 50000 } // 셋째 조각: 앞 50000 바이트를 받은 채 얼어붙음
  await signIn(page)
  await boardReady(page)
  const text = '화면을 옮겼다 와도 업로드가 그대로 이어지면 좋겠어요.'
  await startRec(page, text)
  await until(() => d.held.length === 1, 15000, '셋째 조각')
  await rowSays(page, /^올리는 중 49%$/)
  assert.equal(await page.locator('#nrFiles li').getAttribute('data-sent'), String(2 * UP_CHUNK))
  await page.locator('#nrFiles li').scrollIntoViewIfNeeded() // (휴대폰은 첨부 줄이 아래에 — 보이게 내려서)
  await shot(page, 'resumable-upload-progress-390-dark.png')
  await setHidden(page, true) // 다른 앱으로
  const n0 = d.puts.length
  await page.waitForTimeout(1500)
  assert.equal(d.puts.length, n0, '숨은 동안 조각은 걸린 그대로(얼어붙은 연결)')
  assert.equal(await page.locator('#nrFiles li').getAttribute('data-state'), 'up')
  await setHidden(page, false) // 돌아옴 → 0.4초 동안 움직임이 없으면 끊고 「어디까지 받았나」
  await page.locator('#newDrawer').waitFor({ state: 'hidden' })
  d.release()
  const S = REC.length, back = chunkRanges(st, n0)
  assert.equal(back[0], `bytes */${S}`, '돌아오면 먼저 받은 양을 묻는다')
  assert.equal(back[1], REC_RANGE(2 * UP_CHUNK + 50000, 3 * UP_CHUNK + 50000), '받은 데(조각 둘 + 50000 바이트)부터')
  assert.equal(d.inits.length, 1)
  assert.equal(d.overlaps, 0)
  assert.ok(assembled(st).equals(REC))
  sentMatchesAcks(await page.evaluate(() => window.__sentLog), st, S)
  assert.deepEqual(st.appends[0].body.values[0].slice(2), REC_ROW(text))
  await noOverflow(page, 'resume-hidden-390')
  await ctx.close()
})

await check('이어 올리기 — 새로 고침(휴대폰이 뒤에 둔 탭을 다시 읽음) 뒤 서랍이 되살아나 같은 세션에서 이어 올리고, 보내면 이 기기의 기록을 지움 · 휴대폰 390', async () => {
  const { ctx, page, st } = await newPage('resume-reload', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }, {}, UP_KNOBS)
  const d = st.drive
  d.faults[2] = { hold: true, keep: 30000 }
  await signIn(page)
  await boardReady(page)
  const text = '새로 고침해도 올리던 녹화가 이어서 올라가야 해요.'
  await startRec(page, text)
  await until(() => d.held.length === 1, 15000, '셋째 조각')
  // 이 기기(IndexedDB)에 세션 · 받은 양(조각 둘) · 파일
  await waitDb(page, { meta: [{ name: REC_NAME, size: REC.length, offset: 2 * UP_CHUNK, session: true, result: false }], blobs: 1 })
  const n0 = d.puts.length
  await page.addInitScript(WATCH_SENT)
  await page.reload()
  d.release()
  await boardReady(page)
  // 서랍이 저절로 열리고(자판은 띄우지 않음) 쓰던 글 · 그 파일 — 받은 데부터
  await page.locator('#newDrawer').waitFor()
  assert.equal(await page.locator('#nrText').inputValue(), text)
  assert.notEqual(await page.evaluate(() => document.activeElement && document.activeElement.id), 'nrText')
  assert.match(await page.locator('#nrMsg').textContent(), /^새로 고침 전에 올리던 첨부 1개를 받은 데부터 이어 올려요 — 다 올라가면 「보내기」를 눌러 주세요/)
  await page.locator('#nrFiles li[data-state="done"]').waitFor()
  await page.locator('#nrFiles li').scrollIntoViewIfNeeded() // (휴대폰은 첨부 줄이 아래에 — 보이게 내려서)
  await shot(page, 'resumable-upload-restored-390.png')
  const S = REC.length, back = chunkRanges(st, n0)
  assert.equal(back[0], `bytes */${S}`, '새로 고침 뒤 첫 PUT 은 「어디까지 받았나」')
  assert.equal(back[1], REC_RANGE(2 * UP_CHUNK + 30000, 3 * UP_CHUNK + 30000))
  assert.equal(d.inits.length, 1, '같은 세션 — 처음부터 다시 올리지 않는다')
  assert.equal(d.overlaps, 0)
  assert.ok(assembled(st).equals(REC))
  sentMatchesAcks(await page.evaluate(() => window.__sentLog), st, S)
  assert.equal(st.appends.length, 0, '되살린 뒤 저절로 보내지 않는다(두 번 보내지 않게)')
  // 다 올라간 결과만 남고 파일은 지움 → 보내면 결과도 지움
  await waitDb(page, { meta: [{ name: REC_NAME, size: S, offset: S, session: true, result: true }], blobs: 0 }, '다 올리면 파일은 지우고 결과만')
  await noOverflow(page, 'resume-reload-390')
  await page.locator('#nrSend').click()
  await page.locator('#newDrawer').waitFor({ state: 'hidden' })
  assert.deepEqual(st.appends[0].body.values[0].slice(2), REC_ROW(text))
  await waitDb(page, { meta: [], blobs: 0 }, '보내면 결과도 지운다')
  await ctx.close()
})

await check('이어 올리기 — 되살린 첨부를 빼면(×) 올리기를 멈추고 이 기기의 기록도 지움', async () => {
  const { ctx, page, st } = await newPage('resume-remove', {}, {}, UP_KNOBS)
  const d = st.drive
  d.faults[1] = { hold: true } // 새로 고침 전: 둘째 조각에서 걸림(받은 양 = 조각 하나)
  d.faults[2] = { hold: true } // 새로 고침 뒤: 이어 보낸 조각도 걸림(올리는 중)
  await signIn(page)
  await boardReady(page)
  await startRec(page, '뺄 녹화')
  await until(() => d.held.length === 1, 15000, '둘째 조각')
  await waitDb(page, { meta: [{ name: REC_NAME, size: REC.length, offset: UP_CHUNK, session: true, result: false }], blobs: 1 })
  await page.reload()
  d.release()
  await boardReady(page)
  await page.locator('#newDrawer').waitFor()
  await until(() => d.held.length === 1, 15000, '되살린 조각')
  await rowSays(page, /^올리는 중 24%$/)
  assert.equal(await page.locator('#nrFiles li .nr-x').isDisabled(), false, '되살려 올리는 동안(보내는 중이 아님)은 뺄 수 있다')
  await page.locator('#nrFiles li .nr-x').click()
  assert.equal(await page.locator('#nrFiles li').count(), 0)
  await waitDb(page, { meta: [], blobs: 0 }, '빼면 기록 · 파일을 지운다')
  const n0 = d.puts.length
  d.release()
  await page.waitForTimeout(800)
  assert.equal(d.puts.length, n0, '뺀 뒤에는 더 올리지 않는다')
  assert.equal(st.appends.length, 0)
  assert.equal(await page.locator('#nrMsg').textContent(), '새로 고침 전에 올리던 첨부 1개를 받은 데부터 이어 올려요 — 다 올라가면 「보내기」를 눌러 주세요(누르면 기다렸다 보내요).')
  await ctx.close()
})

await check('이어 올리기 — 파일을 두지 못한 큰 파일도 새로 고침 뒤 같은 파일을 다시 고르면 받은 데부터 · 빼면 기록도 지움', async () => {
  const { ctx, page, st } = await newPage('resume-repick', {}, {}, UP_KNOBS + 'window.CB_UPLOAD_KEEP_MAX = 1;')
  const d = st.drive
  d.faults[1] = { hold: true, keep: 70000 }
  await signIn(page)
  await boardReady(page)
  const LM = Date.parse('2026-12-05T11:58:00Z'), b64 = REC.toString('base64')
  const dropRec = async () => {
    const dt = await page.evaluateHandle(({ b64, name, lm }) => {
      const s = atob(b64), u = new Uint8Array(s.length)
      for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i)
      const t = new DataTransfer(); t.items.add(new File([u], name, { type: 'video/mp4', lastModified: lm })); return t
    }, { b64, name: REC_NAME, lm: LM })
    await page.dispatchEvent('main', 'drop', { dataTransfer: dt })
  }
  await page.locator('#newReqBtn').click()
  await page.selectOption('#nrRepo', 'notes')
  await page.locator('#nrText').fill('큰 녹화')
  await dropRec()
  await page.locator('#nrSend').click()
  await until(() => d.held.length === 1, 15000, '둘째 조각')
  await page.waitForTimeout(200)
  assert.deepEqual(await upDb(page), { meta: [{ name: REC_NAME, size: REC.length, offset: UP_CHUNK, session: true, result: false }], blobs: 0 }, '512 MiB 를 넘는 파일은 두지 않고 기록만')
  const n0 = d.puts.length
  await page.reload()
  d.release()
  await boardReady(page)
  await page.waitForTimeout(300)
  assert.ok(await page.locator('#newDrawer').isHidden(), '파일이 없으니 서랍은 되살리지 않는다')
  await page.locator('#newReqBtn').click()
  await dropRec() // 같은 파일(이름 · 크기 · 고친 때)
  await watchSent(page)
  await page.locator('#nrSend').click()
  await page.locator('#newDrawer').waitFor({ state: 'hidden' })
  const back = chunkRanges(st, n0)
  assert.equal(back[0], `bytes */${REC.length}`)
  assert.equal(back[1], REC_RANGE(UP_CHUNK + 70000, 2 * UP_CHUNK + 70000))
  assert.equal(d.inits.length, 1)
  assert.ok(assembled(st).equals(REC))
  assert.deepEqual(st.appends[0].body.values[0].slice(2), ['notes', 'propose', `review=none\n\n큰 녹화\n\n첨부:\n- kind=file mime=video/mp4 ${REC_NAME} https://drive.google.com/file/d/FILE1/view`])
  await waitDb(page, { meta: [], blobs: 0 })
  await ctx.close()
})

await check('이어 올리기 — 토큰이 끝나도(한 시간) 조각은 그대로 올라가고, 회사 읽기 권한 · 보내기는 새로 받은 토큰으로(처음부터 다시 하지 않음) · 1280 어둡게', async () => {
  const { ctx, page, st } = await newPage('resume-token', { colorScheme: 'dark' }, {}, UP_KNOBS + 'window.__gisIncludeGranted = true;')
  const d = st.drive
  d.faults[1] = { hold: true, keep: 0 }
  await signIn(page)
  await boardReady(page)
  const text = '한 시간 넘게 걸리는 큰 녹화'
  await startRec(page, text)
  await until(() => d.held.length === 1, 15000, '둘째 조각')
  await rowSays(page, /^올리는 중 24%$/)
  await shot(page, 'resumable-upload-progress-1280-dark.png')
  const reqs0 = (await page.evaluate(() => window.__gisReqs)).length
  await page.clock.fastForward(61 * 60000) // 토큰(한 시간)이 끝남 · 걸린 조각은 1분 넘게 움직이지 않아 끊김
  await page.locator('#newDrawer').waitFor({ state: 'hidden', timeout: 20000 })
  d.release()
  assert.equal(d.inits.length, 1, '세션 그대로 — 토큰이 끝나도 처음부터 다시 올리지 않는다')
  assert.ok(assembled(st).equals(REC))
  assert.ok(d.auth.filter(([m]) => m === 'PUT').every(([, a]) => a === undefined), '조각에는 토큰을 싣지 않는다')
  const perm = d.auth.filter(([m, , p]) => m === 'POST' && /\/permissions$/.test(p))
  assert.deepEqual(perm.map((x) => x[1]), ['Bearer tok-1'], '회사 읽기 권한은 새로 받은(조용히) 토큰으로')
  const reqs = (await page.evaluate(() => window.__gisReqs)).slice(reqs0)
  assert.ok(reqs.some((r) => r.prompt === 'none'), '끝난 토큰은 조용히 다시 받는다: ' + JSON.stringify(reqs))
  assert.equal(st.appends.length, 1)
  assert.equal(st.appends[0].auth, 'Bearer tok-1')
  assert.deepEqual(st.appends[0].body.values[0].slice(2), REC_ROW(text))
  await ctx.close()
})

await check('이어 올리기 — 보이는 채 여덟 번 넘게 끊기면 멈추고(「파일 빼고 보내기」) 다시 보내면 받은 데부터 · 세션이 없어지면(404) 그때만 처음부터', async () => {
  {
    // 물음에는 첫 조각까지 받았다고 답하지만 다음 조각만 아홉 번 이어서 503 — 받은 양이 늘지 않으니 횟수가 쌓여 멈춘다(끝없이 돌지 않음)
    const { ctx, page, st } = await newPage('resume-stop', {}, {}, UP_KNOBS + 'window.CB_UPLOAD_RETRY_MS = 10;')
    const d = st.drive
    for (let i = 1; i <= 9; i++) d.faults[i] = { status: 503 }
    await signIn(page)
    await boardReady(page)
    const text = '거듭 끊기는 녹화'
    await startRec(page, text)
    await page.locator('#nrSkip').waitFor()
    assert.equal(await page.locator('#nrFiles li .nr-fst').textContent(), '못 올림 — 연결이 자꾸 끊겨 멈췄어요 — 다시 보내면 24%부터 이어 올려요.')
    assert.equal(await page.locator('#nrFiles li').getAttribute('data-sent'), String(UP_CHUNK))
    assert.match(await page.locator('#nrMsg').textContent(), /^파일 1개를 올리지 못했어요 — 연결이 자꾸 끊겨 멈췄어요 — 다시 보내면 24%부터 이어 올려요\. 글은 그대로 있어요: 「파일 빼고 보내기」로/)
    assert.equal(st.appends.length, 0, '아무것도 보내지 않는다')
    assert.equal(d.chunks, 10, '첫 조각 + 503 아홉 번에서 멈춘다')
    const n0 = d.puts.length
    await page.locator('#nrSend').click() // 다시 보내면 같은 세션에서 받은 데부터
    await page.locator('#newDrawer').waitFor({ state: 'hidden' })
    const back = chunkRanges(st, n0)
    assert.equal(back[0], `bytes */${REC.length}`)
    assert.equal(back[1], REC_RANGE(UP_CHUNK, 2 * UP_CHUNK))
    assert.equal(d.inits.length, 1)
    assert.ok(assembled(st).equals(REC))
    assert.deepEqual(st.appends[0].body.values[0].slice(2), REC_ROW(text))
    await ctx.close()
  }
  {
    // 셋째 조각에서 세션이 없어짐(404) → 새 세션으로 0 부터(풀이에 「처음부터 다시」) → 새 파일 주소로 보냄
    const { ctx, page, st } = await newPage('resume-gone', {}, {}, UP_KNOBS)
    const d = st.drive
    d.faults[2] = { gone: true }
    d.faults[3] = { hold: true } // 새 세션 첫 조각에서 잠깐 붙잡아 화면을 본다
    await signIn(page)
    await boardReady(page)
    await startRec(page, '세션이 없어진 녹화')
    await until(() => d.held.length === 1, 15000, '새 세션 첫 조각')
    assert.equal(d.inits.length, 2, '세션이 없어졌을 때만 새 세션')
    await rowSays(page, /^올리는 중 0%$/)
    assert.match(await page.locator('#nrFiles li .nr-fst').getAttribute('title'), /드라이브가 이어 올리기를 잊어\(일주일이 지남\) 처음부터 다시 올려요\.$/)
    d.release()
    await page.locator('#newDrawer').waitFor({ state: 'hidden' })
    assert.ok(assembled(st, 2).equals(REC), '새 세션에 모인 바이트 = 원본')
    assert.deepEqual(st.appends[0].body.values[0].slice(2), ['notes', 'propose', `review=none\n\n세션이 없어진 녹화\n\n첨부:\n- kind=file mime=video/mp4 ${REC_NAME} https://drive.google.com/file/d/FILE2/view`])
    await ctx.close()
  }
})

await check('이어 올리기 — 로그아웃하면 올리기를 멈추고 이 기기의 기록 · 파일을 지움(세션 주소를 함께 쓰는 기기에 남기지 않음)', async () => {
  const { ctx, page, st } = await newPage('resume-signout', {}, {}, UP_KNOBS)
  const d = st.drive
  d.faults[1] = { hold: true, keep: 1000 }
  await signIn(page)
  await boardReady(page)
  await startRec(page, '로그아웃할 녹화')
  await until(() => d.held.length === 1, 15000, '둘째 조각')
  await waitDb(page, { meta: [{ name: REC_NAME, size: REC.length, offset: UP_CHUNK, session: true, result: false }], blobs: 1 })
  await page.keyboard.press('Escape') // (서랍을 닫고 머리의 로그아웃을 누른다 — 올리기는 그대로 돌고 있음)
  await page.locator('.cb-out').click()
  await page.locator('.cb-gate').waitFor()
  d.release()
  await waitDb(page, { meta: [], blobs: 0 }, '로그아웃하면 이 기기의 올리기 기록 · 파일이 없다')
  const n0 = d.puts.length
  await page.waitForTimeout(600)
  assert.equal(d.puts.length, n0, '로그아웃 뒤에는 더 올리지 않는다')
  assert.equal(st.appends.length, 0)
  // 다른 탭: 한 탭이 올리는 중 같은 기기의 다른 탭에서 로그아웃 → 올리던 탭도 멈추고 기록을 다시 쓰지 않는다
  await signIn(page)
  await boardReady(page)
  d.faults[d.chunks + 1] = { hold: true, keep: 2000 }
  await startRec(page, '다른 탭에서 로그아웃')
  await until(() => d.held.length === 1, 15000, '다른 탭 — 둘째 조각')
  await waitDb(page, { meta: [{ name: REC_NAME, size: REC.length, offset: UP_CHUNK, session: true, result: false }], blobs: 1 })
  const other = await ctx.newPage()
  await other.goto(ORIGIN)
  await other.locator('.kb-col').first().waitFor()
  // (다른 탭도 그 첨부를 되살리지만 같은 파일은 한 탭만 올린다 — Web Locks 로 기다림. 서랍을 닫고 로그아웃)
  await other.locator('#newDrawer').waitFor()
  assert.equal(d.inits.length, 2, '다른 탭은 새 세션을 열지 않는다')
  await other.keyboard.press('Escape')
  await other.locator('#newDrawer').waitFor({ state: 'hidden' })
  await other.locator('.cb-out').click()
  await other.locator('.cb-gate').waitFor()
  await page.waitForFunction(() => /^못 올림 — 다른 탭에서 로그아웃해 올리기를 멈췄어요 — 다시 로그인한 뒤 보내면 처음부터 올려요\.$/.test((document.querySelector('#nrFiles li .nr-fst') || {}).textContent || ''))
  const n1 = d.puts.length
  d.release()
  await page.waitForTimeout(800)
  assert.equal(d.puts.length, n1, '올리던 탭도 더 올리지 않는다')
  await waitDb(page, { meta: [], blobs: 0 }, '기록이 다시 생기지 않는다')
  assert.equal(st.appends.length, 0)
  await ctx.close()
})

// 2e. (2026-12-06) 붙여 넣기 — 서랍이 열려 있을 때 클립보드에 그림이 있으면 알아서 첨부. 실제 붙여 넣기: 헤드리스 크로미엄의 클립보드(이 맥의 클립보드와 따로 —
// 시험이 이 맥의 클립보드를 바꾸지 않는다)에 그림 · 글을 쓰고 ⌘V(Ctrl+V)로 붙여 넣는다. 클립보드 API 로 쓸 수 없는 파일(PDF)과 한도는 ClipboardEvent + DataTransfer 로 합성한다.
const CLIP = { permissions: ['clipboard-read', 'clipboard-write'] }
const clipPut = (page, o) => page.evaluate(async (o) => {
  const parts = {}
  if (o.png) {
    const c = document.createElement('canvas'); c.width = o.png[0]; c.height = o.png[1]
    const g = c.getContext('2d'); g.fillStyle = o.png[2] || '#257de0'; g.fillRect(0, 0, c.width, c.height)
    parts['image/png'] = await new Promise((r) => c.toBlob(r, 'image/png'))
  }
  if (o.text != null) parts['text/plain'] = new Blob([o.text], { type: 'text/plain' })
  await navigator.clipboard.write([new ClipboardItem(parts)])
}, o)
// 합성 붙여 넣기 — files: [{ name, type, size }], 돌려주는 값: 기본 동작을 막았는지(글 칸에 글이 들어가지 않게 했는지)
const pasteFake = (page, sel, files, text) => page.evaluate(({ sel, files, text }) => {
  const dt = new DataTransfer()
  files.forEach((f) => dt.items.add(new File([new Uint8Array(f.size || 8)], f.name, { type: f.type })))
  if (text != null) dt.setData('text/plain', text)
  const t = sel ? document.querySelector(sel) : document.body
  const ev = new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true })
  t.dispatchEvent(ev)
  return ev.defaultPrevented
}, { sel, files, text })
const nrNames = (page) => page.$$eval('#nrFiles li', (n) => n.map((x) => x.dataset.file))
const nrCount = (page, n) => page.waitForFunction((n) => window.__cb.nr.files.length === n, n)
const pastedSays = (page, text) => page.waitForFunction((t) => document.getElementById('nrPasted').textContent === t, text)
await check('붙여 넣기 — 서랍에서 ⌘V 한 그림은 알아서 첨부(「붙여 넣은 그림 시-분-초.png」 · 안내 띠 · 글 칸 그대로) · 글과 그림은 둘 다 · 연달아 붙여도 이름이 다름 · Finder 파일 · 한도 · 서랍 닫힘 · 보내면 「첨부:」 줄', async () => {
  const { ctx, page, st } = await newPage('paste', CLIP)
  await signIn(page)
  await boardReady(page)
  // 서랍이 닫혀 있으면 아무 일도 없다(막지도 않는다)
  await clipPut(page, { png: [64, 40] })
  await page.evaluate(() => document.activeElement && document.activeElement.blur && document.activeElement.blur())
  await page.keyboard.press('ControlOrMeta+V')
  assert.equal(await pasteFake(page, null, [{ name: 'image.png', type: 'image/png' }]), false)
  assert.ok(await page.locator('#newDrawer').isHidden())
  assert.equal(await page.evaluate(() => window.__cb.nr.files.length), 0, '닫힌 서랍에는 넣지 않는다')
  await page.locator('#newReqBtn').click()
  await page.locator('#newDrawer').waitFor()
  // 안내: 첨부 칸 · 글 칸 자리 글
  assert.match(await page.locator('#nrDrop p').first().textContent(), /^파일을 화면 어디에든 끌어다 놓거나 붙여 넣으세요\((⌘V|Ctrl\+V) — 화면 캡처도 바로 첨부돼요\)\. 파일 고르기$/)
  assert.match(await page.locator('#nrText').getAttribute('placeholder'), /화면 캡처는 여기에 붙여 넣으면 바로 첨부돼요\.$/)
  assert.equal(await page.locator('#nrPasted').isVisible(), false, '붙여 넣기 전에는 안내 띠가 없다')
  await page.clock.setFixedTime(NOW + 5000) // 21:00:05(한국 시각) — 이름을 정해 두려고
  // ① 그림만: 글 칸에서 ⌘V → 첨부 1 · 글 칸 그대로 · 안내 띠(화면 읽기 프로그램도 읽음)
  await page.locator('#nrText').fill('저장 단추를 눌러도 반응이 없어요.')
  await clipPut(page, { png: [120, 80] })
  await page.locator('#nrText').press('ControlOrMeta+V')
  await pastedSays(page, '그림 1장을 첨부했어요.')
  assert.deepEqual(await nrNames(page), ['붙여 넣은 그림 21-00-05.png'])
  assert.equal(await page.locator('#nrText').inputValue(), '저장 단추를 눌러도 반응이 없어요.', '그림만이면 글 칸은 그대로')
  assert.deepEqual(await page.$eval('#nrFiles li', (n) => [n.dataset.pasted, n.dataset.state, n.classList.contains('fresh')]), ['1', 'ready', true])
  assert.deepEqual(await page.$eval('#nrPasted', (n) => [n.getAttribute('role'), n.getAttribute('aria-live'), n.parentNode.className]), ['status', 'polite', 'nr-foot'])
  assert.ok(!(await page.locator('#nrSend').isDisabled()))
  await shot(page, 'new-request-pasted-1280.png')
  // ② 글과 그림(문서 · 웹에서 복사): 글은 칸에 들어가고 그림은 첨부 — 같은 초에 같은 이름이면 「(2)」
  await page.locator('#nrText').press('End')
  await clipPut(page, { png: [90, 60, '#7b3fe4'], text: ' 화면은 아래와 같아요.' })
  await page.locator('#nrText').press('ControlOrMeta+V')
  await nrCount(page, 2)
  await pastedSays(page, '그림 1장을 첨부했어요.')
  assert.equal(await page.locator('#nrText').inputValue(), '저장 단추를 눌러도 반응이 없어요. 화면은 아래와 같아요.', '글은 평소대로 들어간다')
  assert.deepEqual(await nrNames(page), ['붙여 넣은 그림 21-00-05.png', '붙여 넣은 그림 21-00-05 (2).png'])
  // ③ 연달아 두 장(다음 초): 이름이 모두 다르다
  await page.clock.setFixedTime(NOW + 9000)
  await clipPut(page, { png: [50, 50] })
  await page.locator('#nrText').press('ControlOrMeta+V')
  await page.locator('#nrText').press('ControlOrMeta+V')
  await nrCount(page, 4)
  const four = await nrNames(page)
  assert.deepEqual(four.slice(2), ['붙여 넣은 그림 21-00-09.png', '붙여 넣은 그림 21-00-09 (2).png'])
  assert.equal(new Set(four).size, 4, '이름이 겹치지 않는다')
  assert.equal(await page.locator('#nrText').inputValue(), '저장 단추를 눌러도 반응이 없어요. 화면은 아래와 같아요.')
  // ④ Finder 에서 복사한 파일(글 = 파일 이름): 제 이름 그대로 넣고, 이름이 글 칸에 들어가지 않게 막는다 · 그림과 파일이 함께면 「그림 1장 · 파일 1개」
  assert.equal(await pasteFake(page, '#nrText', [{ name: '회의 자료.pdf', type: 'application/pdf', size: 20 }, { name: '설계도.png', type: 'image/png', size: 12 }], '회의 자료.pdf\n설계도.png'), true)
  await nrCount(page, 6)
  await pastedSays(page, '그림 1장 · 파일 1개를 첨부했어요.')
  assert.deepEqual((await nrNames(page)).slice(4), ['회의 자료.pdf', '설계도.png'])
  // ⑤ 링크 칸에서 붙여 넣어도 그림은 첨부 · 그림 없는 붙여 넣기(글만)는 그대로 · 서랍 밖(뒤에 깔린 찾기 칸)으로 간 것은 받지 않음
  assert.equal(await pasteFake(page, '#nrLinks', [{ name: 'image.png', type: 'image/png' }]), true)
  await nrCount(page, 7)
  assert.equal((await nrNames(page))[6], '붙여 넣은 그림 21-00-09 (3).png')
  assert.equal(await pasteFake(page, '#nrText', [], '글만'), false)
  assert.equal(await pasteFake(page, '#query', [{ name: 'image.png', type: 'image/png' }]), false)
  assert.equal(await page.evaluate(() => window.__cb.nr.files.length), 7)
  // 빼면 다시 그려도 반짝이지 않는다
  await page.locator('#nrFiles li[data-file="설계도.png"] .nr-x').click()
  assert.equal(await page.locator('#nrFiles li.fresh').count(), 0)
  // ⑥ 보내기: 붙여 넣은 이름 그대로 드라이브에 올리고 「첨부:」 줄에
  await page.locator('#nrSend').click()
  await page.locator('#newDrawer').waitFor({ state: 'hidden' })
  const sent = ['붙여 넣은 그림 21-00-05.png', '붙여 넣은 그림 21-00-05 (2).png', '붙여 넣은 그림 21-00-09.png', '붙여 넣은 그림 21-00-09 (2).png', '회의 자료.pdf', '붙여 넣은 그림 21-00-09 (3).png']
  assert.deepEqual(st.drive.inits.map((x) => x.body.name), sent, '드라이브 파일 이름도 붙여 넣은 이름')
  assert.equal(st.appends.length, 1)
  assert.deepEqual(st.appends[0].body.values[0].slice(2), ['auto', 'propose', 'review=none\n\n저장 단추를 눌러도 반응이 없어요. 화면은 아래와 같아요.\n\n첨부:\n' +
    sent.map((n, i) => '- kind=file mime=' + (n.endsWith('.pdf') ? 'application/pdf' : 'image/png') + ' ' + n + ' https://drive.google.com/file/d/FILE' + (i + 1) + '/view').join('\n')])
  assert.equal(await page.locator('#nrPasted').textContent(), '', '서랍을 닫으면 안내 띠도 지운다')
  // ⑦ 한도: 지금 첨부와 같은 안내(20개까지) — 넣은 것과 못 넣은 것을 띠에 함께
  await page.locator('#newReqBtn').click()
  await page.locator('#newDrawer').waitFor()
  await page.setInputFiles('#nrFile', Array.from({ length: 19 }, (_, i) => ({ name: 'f' + i + '.txt', mimeType: 'text/plain', buffer: Buffer.from('x') })))
  assert.equal(await pasteFake(page, '#nrText', [{ name: 'image.png', type: 'image/png' }, { name: 'image.png', type: 'image/png' }]), true)
  await nrCount(page, 20)
  assert.equal(await page.locator('#nrMsg').textContent(), '파일은 한 번에 20개까지예요 — 1개는 넣지 않았어요.')
  await pastedSays(page, '그림 1장을 첨부했어요. 파일은 한 번에 20개까지예요 — 1개는 넣지 않았어요.')
  assert.equal(await page.locator('#nrPasted').getAttribute('class'), 'nr-pasted bad')
  await shot(page, 'new-request-pasted-limit-1280.png')
  await pasteFake(page, '#nrText', [{ name: 'image.png', type: 'image/png' }])
  await pastedSays(page, '파일은 한 번에 20개까지예요 — 1개는 넣지 않았어요.')
  assert.equal(await page.evaluate(() => window.__cb.nr.files.length), 20)
  // 서랍을 닫은 뒤의 붙여 넣기는 받지 않는다(남아 있는 첨부도 그대로)
  await page.keyboard.press('Escape')
  await page.locator('#newDrawer').waitFor({ state: 'hidden' })
  assert.equal(await pasteFake(page, null, [{ name: 'image.png', type: 'image/png' }]), false)
  assert.equal(await page.evaluate(() => window.__cb.nr.files.length), 20)
  assert.ok(await page.locator('#newDrawer').isHidden())
  await ctx.close()
})

// 2f. (2026-12-06) 붙여 넣기 — 휴대폰 390: 「칸을 길게 눌러 붙여넣기」 안내 · 안내 띠는 화면 안(첨부 칸이 아래로 가려져 있어도 보임) · 옆으로 넘치지 않음
for (const scheme of ['light', 'dark']) {
  await check(`붙여 넣기 — 휴대폰 390(${scheme}): 길게 눌러 붙여넣기 안내 · 그림 첨부 · 안내 띠가 화면 안 · 옆으로 넘치지 않음`, async () => {
    const { ctx, page } = await newPage('paste-phone-' + scheme, { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: scheme, ...CLIP })
    await signIn(page)
    await boardReady(page)
    await page.locator('#newReqBtn').tap()
    await page.locator('#newDrawer').waitFor()
    assert.equal(await page.locator('#nrPasteKey').textContent(), '칸을 길게 눌러 「붙여넣기」')
    await page.locator('.nr-drawer').evaluate((n) => Promise.all(n.getAnimations().map((a) => a.finished))) // 서랍이 다 들어온 뒤에 시계를 멈춘다
    await page.clock.setFixedTime(NOW + 42000)
    await page.locator('#nrText').fill('휴대폰 화면을 캡처해 붙였어요. 목록 맨 위 단추가 잘려요.')
    await clipPut(page, { png: [390, 844, '#e8eef7'] })
    await page.locator('#nrText').press('ControlOrMeta+V')
    await pastedSays(page, '그림 1장을 첨부했어요.')
    assert.deepEqual(await nrNames(page), ['붙여 넣은 그림 21-00-42.png'])
    const r = await page.locator('#nrPasted').evaluate((n) => { const b = n.getBoundingClientRect(); return [b.top, b.bottom, b.left, b.right, innerHeight, innerWidth] })
    assert.ok(r[0] >= 0 && r[1] <= r[4] && r[2] >= 0 && r[3] <= r[5], '안내 띠가 화면 안: ' + r)
    await noOverflow(page, 'paste-phone-' + scheme)
    assert.equal(await page.locator('.nr-drawer .drawer-body').evaluate((n) => n.scrollWidth - n.clientWidth), 0, '서랍 안도 옆으로 넘치지 않음')
    await shot(page, `phone-new-request-pasted-${scheme}.png`)
    await page.locator('#nrFiles').scrollIntoViewIfNeeded()
    await shot(page, `phone-new-request-pasted-list-${scheme}.png`)
    await ctx.close()
  })
}

// 2v. (v1.4) 음성 요청 — 서랍에서 녹음 · 글 없이 음성만 · 저장소 「알아서」
const waitVoice = (page, st) => page.waitForFunction((x) => document.getElementById('nrVoice').dataset.state === x, st)
await check('음성 요청 — 서랍에서 녹음(시간 · 멈추기 · 들어 보기 · 다시 녹음 · 지우기) · 글 없이 음성만 · 저장소 「알아서」 → 「받은 사건」 A~E 그대로 · 드라이브(회사 읽기) · 「접수」 열 카드 🎙 → change 둘', async () => {
  const { ctx, page, st } = await newPage('voice', {}, {}, FAKE_MIC)
  await signIn(page)
  await boardReady(page)
  await page.locator('#newReqBtn').click()
  await page.locator('#newDrawer').waitFor()
  assert.equal(await page.locator('#nrRepo').inputValue(), 'auto', '저장소 기본은 「알아서 정하기」')
  const send = page.locator('#nrSend'), rec = page.locator('#nrRec'), voice = page.locator('#nrVoice'), audio = page.locator('#nrAudio')
  assert.ok(await send.isDisabled())
  assert.deepEqual([await voice.getAttribute('data-state'), await rec.textContent(), await rec.getAttribute('aria-label')], ['idle', '녹음', '녹음 시작'])
  assert.ok(await audio.isHidden())
  // 녹음 — 마이크를 한 번 묻고, 걸린 시간 · 상한(10:00)을 보인다. 녹음 중에는 보내지 않는다
  // 시계를 세워 두고 잰다 — 맥이 붐벼 아래 확인이 1초 넘게 걸려도 녹음 길이가 늘지 않는다
  await page.clock.pauseAt(await page.evaluate(() => Date.now()) + 1000)
  await rec.click()
  await page.clock.runFor(50)
  await waitVoice(page, 'recording')
  assert.deepEqual(await page.evaluate(() => [window.__mic.asks, window.__mic.constraints, window.__mic.recorders[0].mimeType, window.__mic.recorders[0].slice]),
    [1, { audio: true }, 'audio/webm;codecs=opus', 1000])
  assert.deepEqual([await rec.getAttribute('data-rec'), await rec.textContent(), await rec.getAttribute('aria-label')], ['stop', '멈추기', '녹음 멈추기'])
  assert.ok(await send.isDisabled())
  assert.equal(await send.getAttribute('data-why'), 'recording')
  assert.equal(await page.locator('#nrVMax').textContent(), '/ 10:00')
  assert.match(await page.locator('#nrVMsg').textContent(), /^녹음 중이에요 — 다 말했으면 「멈추기」를 눌러 주세요/)
  await page.clock.fastForward(7000)
  await page.waitForFunction(() => document.getElementById('nrVTime').textContent === '0:07')
  await shot(page, 'new-request-voice-recording-1280.png')
  await rec.click()
  await page.clock.runFor(50)
  await waitVoice(page, 'ready')
  await page.clock.resume()
  assert.equal(await page.evaluate(() => window.__mic.stops), 1, '멈추면 마이크를 놓는다')
  assert.equal(await page.locator('#nrVTime').textContent(), '0:07')
  assert.match(await page.locator('#nrVInfo').textContent(), /^음성 요청 2026-12-05 21-00\.webm[\d.]+KB보낼 때 드라이브에 올려요$/)
  // 들어 보기 — 서랍 안 <audio controls>(녹음한 그대로)
  assert.ok(await audio.isVisible())
  assert.match(await audio.getAttribute('src'), /^blob:/)
  assert.equal(await audio.evaluate((a) => a.controls), true)
  if (REAL_WEBM) {
    await page.waitForFunction(() => document.getElementById('nrAudio').readyState >= 1)
    assert.ok(await audio.evaluate((a) => a.play().then(() => { a.pause(); return true }, () => false)), '녹음을 재생할 수 있다')
  }
  assert.equal(await rec.textContent(), '다시 녹음')
  assert.ok(!(await send.isDisabled()), '음성만 있어도 보낼 수 있다')
  assert.equal(await send.getAttribute('data-why'), '')
  await shot(page, 'new-request-voice-1280-light.png')
  // 다시 녹음 — 새 녹음을 멈출 때 앞 녹음을 바꾼다
  const firstUrl = await audio.getAttribute('src')
  await rec.click()
  await waitVoice(page, 'recording')
  assert.ok(await audio.isHidden())
  await page.clock.fastForward(3000)
  await rec.click()
  await waitVoice(page, 'ready')
  assert.equal(await page.locator('#nrVTime').textContent(), '0:03')
  assert.notEqual(await audio.getAttribute('src'), firstUrl)
  // 지우기
  await page.locator('#nrVDel').click()
  assert.deepEqual([await voice.getAttribute('data-state'), await rec.textContent(), await page.locator('#nrVMsg').textContent()], ['idle', '녹음', '녹음을 지웠어요.'])
  assert.ok(await audio.isHidden())
  assert.ok(await send.isDisabled(), '모두 비면 다시 닫힘')
  // 서랍을 닫으면 녹음은 멈추고 남는다(다시 열면 그대로)
  await rec.click()
  await waitVoice(page, 'recording')
  await page.clock.fastForward(83000)
  await page.waitForFunction(() => document.getElementById('nrVTime').textContent === '1:23')
  await page.keyboard.press('Escape')
  await page.locator('#newDrawer').waitFor({ state: 'hidden' })
  await page.locator('#newReqBtn').click()
  await waitVoice(page, 'ready')
  assert.equal(await page.locator('#nrVTime').textContent(), '1:23')
  assert.equal(st.appends.length, 0)
  // 보내기 — 쓰기와 drive.file 을 한 번의 동의로 · 「change 보드 첨부」에 이어 올리기 · 회사 읽기(찾기에는 안 나옴)
  await send.click()
  await page.locator('#newDrawer').waitFor({ state: 'hidden' })
  const req = await page.evaluate(() => window.__gisReqs[1])
  assert.ok(req.scope.split(' ').includes(WRITE_SCOPE) && req.scope.split(' ').includes(DRIVE_SCOPE), req.scope)
  assert.deepEqual(st.drive.made, [{ name: 'change 보드 첨부', mimeType: 'application/vnd.google-apps.folder' }])
  assert.deepEqual(st.drive.inits.map((x) => [x.query.uploadType, x.body.name, x.body.parents, x.type]), [['resumable', '음성 요청 2026-12-05 21-00.webm', ['FOLDER1'], 'audio/webm']])
  assert.equal(st.drive.puts.length, 1)
  assert.ok(st.drive.puts[0].bytes > 0)
  assert.deepEqual(st.drive.perms, [{ file: 'FILE1', body: { type: 'domain', role: 'reader', domain: 'example.com', allowFileDiscovery: false } }])
  // 「받은 사건」 A~E 한 줄 그대로 — key auto · 글 없음 · 첨부 한 줄(kind=audio · mime · dur=초)
  assert.equal(st.appends.length, 1)
  const row = st.appends[0].body.values[0]
  assert.match(row[0], /^2026-12-05T21:0\d:\d\d\+09:00$/)
  assert.deepEqual(row.slice(1), ['tester@example.com', 'auto', 'propose',
    'review=none\n\n첨부:\n- kind=audio mime=audio/webm dur=83 음성 요청 2026-12-05 21-00.webm https://drive.google.com/file/d/FILE1/view'])
  assert.equal(row.length, 5)
  assert.equal(st.appends[0].query.valueInputOption, 'RAW')
  assert.match(await page.locator('#toast').textContent(), /새 요청을 보냈어요/)
  // 「접수」 열: 저장소 미정 · 🎙 1:23, 자세히에서 드라이브 파일로
  await page.waitForFunction(() => document.querySelectorAll('.rq-card').length === 5)
  const mine = page.locator('.rq-card').first()
  assert.deepEqual([await mine.getAttribute('data-repo'), await mine.getAttribute('data-rq')], ['auto', 'wait'])
  assert.equal(await mine.locator('.pill.voice').textContent(), '🎙 1:23')
  assert.equal(await mine.locator('.kc-title').textContent(), '음성으로 보낸 요청')
  await mine.click()
  assert.deepEqual(await page.locator('#drawer a.pill.voice').evaluate((n) => [n.textContent, n.getAttribute('href')]), ['🎙 1:23', 'https://drive.google.com/file/d/FILE1/view'])
  assert.equal(await page.locator('#drawer audio').count(), 0)
  await page.locator('#drawer .close').click()
  // 다시 열면 빈 서랍(녹음도 비움 · 저장소 알아서)
  await page.locator('#newReqBtn').click()
  assert.deepEqual([await voice.getAttribute('data-state'), await page.locator('#nrRepo').inputValue()], ['idle', 'auto'])
  await page.keyboard.press('Escape')
  // 수집기 → 접수(배분 대기) → 작업자가 둘로 나눠 이음 → 하나라도 보드에 보이면 빠짐
  const evs = st.book['받은 사건'], mineRow = evs[evs.length - 1]
  mineRow[5] = kstIso(NOW + 60000); mineRow[6] = '접수 — 저장소 배분 대기'
  await page.clock.fastForward(61000)
  await page.waitForFunction(() => document.querySelectorAll('.rq-card[data-repo="auto"][data-rq="received"]').length === 2)
  mineRow[6] = 'change 만듦 — notes/voice-memo-search · book/voice-request-guide'
  await page.clock.fastForward(61000)
  const made = page.locator('.rq-card[data-rq="made"]')
  await made.click()
  assert.deepEqual(await page.locator('#drawer [data-made-key]').evaluateAll((n) => n.map((x) => x.dataset.madeKey)), ['notes/voice-memo-search', 'book/voice-request-guide'])
  await page.locator('#drawer .close').click()
  const base = st.book['변경'].find((r) => r[0] === 'notes/keyboard-shortcuts')
  const add = (key, repo, title) => { const r = base.slice(); r[0] = key; r[1] = repo; r[2] = key.split('/')[1]; r[3] = title; r[4] = '구현 중'; r[24] = ''; r[25] = ''; st.book['변경'].push(r) }
  add('notes/voice-memo-search', 'example-org/notes-app', '음성 메모 찾기')
  await page.clock.fastForward(61000)
  await page.locator('.kc[data-key="notes/voice-memo-search"]').waitFor()
  assert.equal(await made.count(), 0, 'change 카드와 요청 카드가 같이 보이지 않는다')
  add('book/voice-request-guide', 'example-org/handbook', '음성 요청 안내')
  await page.clock.fastForward(61000)
  await page.locator('.kc[data-key="book/voice-request-guide"]').waitFor()
  await ctx.close()
})

await check('음성 요청 — 드라이브에 못 올리면(꺼짐 · 허락 안 함) 까닭을 보이고 녹음은 서랍에 남김 · 음성만이면 보내지 않음 · 다시 보내면 올림 · 글이 있으면 「음성 빼고 보내기」', async () => {
  {
    const { ctx, page, st } = await newPage('voice-drive-off', {}, { drive: 'off' }, FAKE_MIC)
    await signIn(page)
    await boardReady(page)
    await page.locator('#newReqBtn').click()
    await page.locator('#nrRec').click()
    await waitVoice(page, 'recording')
    await page.clock.fastForward(5000)
    await page.locator('#nrRec').click()
    await waitVoice(page, 'ready')
    const url0 = await page.locator('#nrAudio').getAttribute('src')
    await page.locator('#nrSend').click()
    await waitVoice(page, 'bad')
    await page.waitForFunction(() => !document.getElementById('nrSend').disabled)
    assert.match(await page.locator('#nrMsg').textContent(), /^음성을 드라이브에 올리지 못했어요 — 드라이브 올리기가 아직 켜지지 않았어요\(이 앱의 Google 프로젝트에서 Drive API 가 꺼져 있음\) — 관리자에게 알려 주세요\. 녹음은 그대로 있어요 — 다시 보내면 다시 올려요\. 음성만 있는 요청은 음성이 올라가야 보내요\.$/)
    assert.equal(await page.locator('#nrVInfo [data-vstate]').textContent(), '못 올림')
    assert.match(await page.locator('#nrVMsg').textContent(), /^드라이브에 올리지 못했어요 — 드라이브 올리기가 아직 켜지지 않았어요\(이 앱의 Google 프로젝트에서 Drive API 가 꺼져 있음\) — 관리자에게 알려 주세요\. 녹음은 그대로 있어요 — 다시 보내면 다시 올려요\.$/)
    assert.equal(st.appends.length, 0, '음성만 있는 요청은 빈 채로 보내지 않는다')
    assert.ok(await page.locator('#nrSkip').isHidden(), '빼고 나면 보낼 것이 없으므로 「빼고 보내기」도 없다')
    assert.ok(await page.locator('#nrAudio').isVisible())
    assert.equal(await page.locator('#nrAudio').getAttribute('src'), url0, '녹음은 그대로')
    assert.equal(await page.locator('#nrVTime').textContent(), '0:05')
    await shot(page, 'new-request-voice-upload-fail-1280.png')
    // 관리자가 켠 뒤 다시 보내면 그 녹음을 올리고 보낸다
    st.drive.mode = 'ok'
    await page.locator('#nrSend').click()
    await page.locator('#newDrawer').waitFor({ state: 'hidden' })
    assert.deepEqual(st.appends[0].body.values[0].slice(2), ['auto', 'propose',
      'review=none\n\n첨부:\n- kind=audio mime=audio/webm dur=5 음성 요청 2026-12-05 21-00.webm https://drive.google.com/file/d/FILE1/view'])
    await ctx.close()
  }
  {
    // 드라이브 범위를 빼고 허락 · 글이 있으면 「음성 빼고 보내기」로 글만(음성은 빠짐을 알고 고름)
    const { ctx, page, st } = await newPage('voice-nodrive', {}, {}, 'window.__gisWriteMode = "nodrive";' + FAKE_MIC)
    await signIn(page)
    await boardReady(page)
    await page.locator('#newReqBtn').click()
    await page.selectOption('#nrRepo', 'book')
    await page.locator('#nrRec').click()
    await waitVoice(page, 'recording')
    await page.locator('#nrRec').click()
    await waitVoice(page, 'ready')
    await page.locator('#nrSend').click()
    await waitVoice(page, 'bad')
    assert.match(await page.locator('#nrMsg').textContent(), /^음성을 드라이브에 올리지 못했어요 — 드라이브에 파일을 올리도록 허락하지 않았어요/)
    assert.ok(await page.locator('#nrSkip').isHidden())
    assert.equal(st.appends.length, 0)
    await page.locator('#nrText').fill('목차 페이지를 맨 앞에 두면 좋겠어요.')
    await page.locator('#nrSend').click()
    await page.locator('#nrSkip').waitFor()
    assert.equal(await page.locator('#nrSkip').textContent(), '음성 빼고 보내기')
    assert.match(await page.locator('#nrMsg').textContent(), /「음성 빼고 보내기」로 글과 링크만 보낼 수도 있어요\.$/)
    await page.locator('#nrSkip').click()
    await page.locator('#newDrawer').waitFor({ state: 'hidden' })
    assert.deepEqual(st.appends[0].body.values[0].slice(2), ['book', 'propose', 'review=none\n\n목차 페이지를 맨 앞에 두면 좋겠어요.'])
    assert.equal(st.drive.auth.length, 0)
    await ctx.close()
  }
})

await check('음성 요청 — 마이크 거절 · 마이크 없음 · 녹음 못 하는 브라우저는 까닭을 보임, 사파리(mp4)는 .m4a, 10분 상한(9분에 알림 · 10분에 저절로 멈춤)', async () => {
  for (const [mode, re] of [['NotAllowedError', /^마이크를 쓰도록 허락하지 않았어요 — 주소창 옆 사이트 설정\(자물쇠\)에서 마이크를 「허용」으로/], ['NotFoundError', /^마이크를 찾지 못했어요/], ['NotReadableError', /^마이크를 열지 못했어요 — 다른 앱/]]) {
    const { ctx, page } = await newPage('mic-' + mode, {}, {}, micInit({ mode }))
    await signIn(page)
    await boardReady(page)
    await page.locator('#newReqBtn').click()
    await page.locator('#nrRec').click()
    await page.waitForFunction(() => /bad/.test(document.getElementById('nrVMsg').className))
    assert.match(await page.locator('#nrVMsg').textContent(), re)
    assert.deepEqual([await page.locator('#nrVoice').getAttribute('data-state'), await page.locator('#nrRec').isDisabled()], ['idle', false])
    assert.ok(await page.locator('#nrSend').isDisabled())
    if (mode === 'NotAllowedError') await shot(page, 'new-request-mic-denied-1280.png')
    await ctx.close()
  }
  {
    const { ctx, page } = await newPage('mic-none', {}, {}, micInit({ none: true }))
    await signIn(page)
    await boardReady(page)
    await page.locator('#newReqBtn').click()
    await page.locator('#nrRec').click()
    assert.match(await page.locator('#nrVMsg').textContent(), /^이 브라우저에서는 바로 녹음할 수 없어요 — 녹음 앱으로 녹음한 파일을 아래 「파일 고르기」로/)
    await ctx.close()
  }
  {
    // 사파리 · 아이폰: webm 을 못 쓰면 audio/mp4 → .m4a
    const { ctx, page, st } = await newPage('mic-safari', {}, {}, micInit({ types: ['audio/mp4'] }))
    await signIn(page)
    await boardReady(page)
    await page.locator('#newReqBtn').click()
    await page.locator('#nrRec').click()
    await waitVoice(page, 'recording')
    assert.equal(await page.evaluate(() => window.__mic.recorders[0].mimeType), 'audio/mp4')
    await page.clock.fastForward(4000)
    await page.locator('#nrRec').click()
    await waitVoice(page, 'ready')
    assert.match(await page.locator('#nrVInfo .nr-fname').textContent(), /^음성 요청 2026-12-05 21-00\.m4a$/)
    await page.locator('#nrSend').click()
    await page.locator('#newDrawer').waitFor({ state: 'hidden' })
    assert.deepEqual(st.drive.inits.map((x) => [x.body.name, x.type]), [['음성 요청 2026-12-05 21-00.m4a', 'audio/mp4']])
    assert.equal(st.appends[0].body.values[0][4], 'review=none\n\n첨부:\n- kind=audio mime=audio/mp4 dur=4 음성 요청 2026-12-05 21-00.m4a https://drive.google.com/file/d/FILE1/view')
    await ctx.close()
  }
  {
    // 10분 상한: 9분이 되면 「1분 남았어요」, 10분이 되면 저절로 멈추고 길이는 10:00
    const { ctx, page, st } = await newPage('mic-cap', {}, {}, FAKE_MIC)
    await signIn(page)
    await boardReady(page)
    await page.locator('#newReqBtn').click()
    await page.locator('#nrRec').click()
    await waitVoice(page, 'recording')
    await page.clock.fastForward(540500)
    await page.waitForFunction(() => document.getElementById('nrVoice').dataset.warn === '1')
    assert.equal(await page.locator('#nrVMsg').textContent(), '1분 남았어요 — 10:00이 되면 녹음이 저절로 멈춰요.')
    assert.match(await page.locator('#nrVMsg').getAttribute('class'), /warn/)
    await shot(page, 'new-request-voice-warn-1280.png')
    await page.clock.fastForward(60000)
    await waitVoice(page, 'ready')
    assert.equal(await page.locator('#nrVTime').textContent(), '10:00')
    assert.equal(await page.locator('#nrVMsg').textContent(), '10:00이 되어 녹음을 멈췄어요 — 들어 보고 보내 주세요.')
    assert.equal(await page.evaluate(() => window.__mic.stops), 1)
    await page.locator('#nrSend').click()
    await page.locator('#newDrawer').waitFor({ state: 'hidden' })
    assert.match(st.appends[0].body.values[0][4], /^review=none\n\n첨부:\n- kind=audio mime=audio\/webm dur=600 음성 요청 /)
    await ctx.close()
  }
})

await check('음성 요청 — 어두운 화면의 서랍(녹음 · 들어 보기)', async () => {
  const { ctx, page } = await newPage('voice-dark', { colorScheme: 'dark' }, {}, FAKE_MIC)
  await signIn(page)
  await boardReady(page)
  await page.locator('#newReqBtn').click()
  await page.locator('#nrText').fill('검색 결과에서 음성 메모도 찾아지면 좋겠어요.')
  await page.locator('#nrRec').click()
  await waitVoice(page, 'recording')
  await page.clock.fastForward(9000)
  await page.waitForFunction(() => document.getElementById('nrVTime').textContent === '0:09')
  await shot(page, 'new-request-voice-recording-1280-dark.png')
  await page.locator('#nrRec').click()
  await waitVoice(page, 'ready')
  const bg = await page.locator('#nrVoice').evaluate((n) => getComputedStyle(n).backgroundColor)
  assert.equal(bg, 'rgb(25, 25, 25)', '어두운 바탕')
  await noOverflow(page, 'voice-dark')
  await shot(page, 'new-request-voice-1280-dark.png')
  await ctx.close()
})

// 2e. (v1.3) 계획 검토 · 문서 승인 — 역할마다 단추 · approve 줄 · 세 승인이 모이면 계획 검토 끝
await check('계획 검토 · 문서 승인 — 역할이 있는 사람에게만 「승인」, approve 줄(doc=…), 처리 중 → ✓, 세 승인 뒤 구현 중 · PO 만 Accept · (v1.5) 차례대로', async () => {
  const book = freshBook()
  {
    const { ctx, page, st } = await newPage('approve-po', {}, { book })
    await signIn(page)
    await boardReady(page)
    await page.locator('.kb-col[data-stage="spec 검토"] .kc[data-key="notes/tag-colors"]').click()
    const box = page.locator('#drawer .appr-box')
    await box.waitFor()
    assert.equal(await box.locator('.appr-lead').getAttribute('data-plan'), 'wait')
    // (v1.5) 차례: proposal ✓ → spec(지금 차례) → design((v1.7) 뒤 문서 — 승인하면 spec 도 함께)
    assert.deepEqual(await box.locator('li').evaluateAll((n) => n.map((x) => [x.dataset.doc, x.dataset.state])), [['proposal', 'done'], ['spec', 'todo'], ['design', 'later']])
    assert.match(await box.locator('li[data-doc="proposal"] .appr-st').textContent(), /^✓ 승인 · 하윤 · 12-05 20:21$/)
    // 하윤(PO · UI/UX): spec 은 승인 단추, design 은 「아키텍트 만」(뒤 문서 안내 없이 지금 차례만 알림)
    assert.equal(await box.locator('[data-appr-act]').evaluateAll((n) => n.map((b) => b.dataset.apprAct)).then((x) => x.join()), 'spec')
    assert.equal(await box.locator('li[data-doc="design"] [data-why="role"]').textContent(), '아키텍트 만')
    assert.equal(await box.locator('li[data-doc="design"] .appr-st').textContent(), '승인 전 — 지금 차례는 spec')
    await page.locator('#drawer .tab').first().waitFor()
    await page.waitForTimeout(300)
    await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = b.querySelector('.appr-box').offsetTop - 120 })
    await shot(page, 'detail-approve-1280-light.png')
    await box.locator('[data-appr-act="spec"]').click()
    assert.match(await page.locator('.cf-box').textContent(), /notes\/tag-colors 의 spec 문서를 비즈니스 그룹\(PO · UI\/UX\)\(으\)로 승인해요[\s\S]*다음 차례는 design 이에요/)
    await page.locator('.cf-box [data-confirm="ok"]').click()
    await page.waitForFunction(() => /「승인 — spec」 보냈어요/.test((document.querySelector('#drawer .appr-box .act-msg') || {}).textContent || ''))
    assert.deepEqual(st.appends[0].body.values[0].slice(1), ['tester@example.com', 'notes/tag-colors', 'approve', 'doc=spec'])
    assert.equal(await box.locator('li[data-doc="spec"]').getAttribute('data-state'), 'pending')
    assert.equal(await page.locator('.kc[data-key="notes/tag-colors"] .appr').textContent(), 'proposal ✓ PO → spec … 비즈니스 → design ○ 아키텍트')
    assert.equal(await page.locator('#drawer .acts .act-msg').textContent(), '', '승인 알림은 「문서 승인」 칸에만')
    // 수집기가 처리 → 「승인」 칸 · 처리 결과
    const ev = st.book['받은 사건']; const r = ev[ev.length - 1]
    r[5] = kstIso(NOW + 30000); r[6] = '승인 — spec(비즈니스)'
    const row = st.book['변경'].find((x) => x[0] === 'notes/tag-colors')
    row[25] += '\nspec · ' + kstIso(NOW + 30000) + ' · 비즈니스 · 하윤'
    await page.clock.fastForward(61000)
    await page.waitForFunction(() => (document.querySelector('#drawer .appr-box li[data-doc="spec"]') || {}).dataset?.state === 'done')
    assert.equal(await page.locator('.kc[data-key="notes/tag-colors"] .appr').textContent(), 'proposal ✓ PO → spec ✓ 비즈니스 → design ○ 아키텍트')
    assert.equal(await box.locator('li[data-doc="design"]').getAttribute('data-state'), 'todo', 'spec 이 승인되면 design 차례')
    assert.match(await page.locator('#drawer .acts .ev-list li[data-ev-kind="approve"]').first().textContent(), /승인 · 하윤[\s\S]*승인 — spec\(비즈니스\)[\s\S]*spec 승인/)
    await ctx.close()
  }
  {
    // 도현(아키텍트만): design 승인 단추 · Accept · 보류 · 버림은 「PO 만」 · 새 요청은 열림
    const { ctx, page, st } = await newPage('approve-arch', {}, { book, who: { email: 'architect@example.com', hd: 'example.com', name: '아키텍트 시험', email_verified: true } })
    await signIn(page)
    await boardReady(page)
    assert.ok(!(await page.locator('#newReqBtn').isDisabled()))
    await page.locator('.kc[data-key="notes/add-trash-bin"]').click()
    const acts = page.locator('#drawer .acts')
    await acts.locator('[data-act="accept"]').waitFor()
    assert.deepEqual(await acts.locator('[data-act]').evaluateAll((n) => n.map((b) => [b.dataset.act, b.disabled, b.title])),
      [['accept', true, 'PO 만 보낼 수 있어요'], ['feedback', false, ''], ['hold', true, 'PO 만 보낼 수 있어요'], ['drop', true, 'PO 만 보낼 수 있어요']])
    assert.match(await acts.locator('[data-why="role"]').textContent(), /Accept · 보류 · 버림은 PO 만 보낼 수 있어요\(내 역할: 아키텍트\)/)
    // 계획 검토가 아닌 change 에도 승인은 받지만(아무것도 막지 않음) — (v1.7) design 을 승인하면 spec 도 함께인데 도현은 spec 역할(비즈니스)이
    // 없어 단추를 닫고 까닭(수집기도 「거절: 앞 문서 spec(비즈니스) 승인이 먼저 — 그 역할이 없음」)
    assert.equal(await page.locator('#drawer .appr-box .appr-lead').getAttribute('data-plan'), 'none')
    assert.deepEqual(await page.locator('#drawer .appr-box [data-appr-act]').evaluateAll((n) => n.map((b) => [b.dataset.apprAct, b.disabled, b.title])),
      [['design', true, '앞 문서 spec(비즈니스) 승인이 먼저 — 그 역할이 없어요']])
    assert.equal(await page.locator('#drawer .appr-box [data-appr-rej="design"]').isDisabled(), true)
    assert.equal(await page.locator('#drawer .appr-box li[data-doc="design"] [data-why="prev-role"]').textContent(), '앞 문서 spec(비즈니스) 승인이 먼저 — 그 역할이 없어요')
    assert.deepEqual(await page.locator('#drawer .appr-box [data-why="role"]').allTextContents(), ['PO 또는 UI/UX 만'])
    await page.locator('#drawer .tab').first().waitFor()
    await page.waitForTimeout(300)
    await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = b.querySelector('.appr-box').offsetTop - 120 })
    await shot(page, 'detail-approve-architect-1280.png')
    await page.keyboard.press('Escape')
    await page.locator('.kc[data-key="notes/tag-colors"]').click()
    await page.locator('#drawer .appr-box [data-appr-act="design"]').click()
    await page.locator('.cf-box [data-confirm="ok"]').click()
    await page.waitForFunction(() => /보냈어요/.test((document.querySelector('#drawer .appr-box .act-msg') || {}).textContent || ''))
    const sent = st.appends[st.appends.length - 1].body.values[0]
    assert.deepEqual(sent.slice(1), ['architect@example.com', 'notes/tag-colors', 'approve', 'doc=design'])
    // 수집기: 세 승인이 모임 → 처리 결과 뒤 「계획 승인 끝 — 구현 시작」, 다음 회차부터 보통 규칙((v1.5) 구현 중)
    const ev = st.book['받은 사건']; const r = ev[ev.length - 1]
    r[5] = kstIso(NOW + 30000); r[6] = '승인 — design(아키텍트) · 계획 승인 끝 — 구현 시작'
    const row = st.book['변경'].find((x) => x[0] === 'notes/tag-colors')
    row[4] = '구현 중'
    row[25] += '\ndesign · ' + kstIso(NOW + 30000) + ' · 아키텍트 · 도현'
    await page.clock.fastForward(61000)
    await page.locator('.kb-col[data-stage="구현 중"] .kc[data-key="notes/tag-colors"]').waitFor()
    assert.equal(await page.locator('.kb-col[data-stage="spec 검토"] .kc[data-key="notes/tag-colors"]').count(), 0)
    assert.equal(await page.locator('.kc[data-key="notes/tag-colors"] .appr').textContent(), 'proposal ✓ PO → spec ✓ 비즈니스 → design ✓ 아키텍트')
    await page.waitForFunction(() => document.querySelector('#drawer .appr-box .appr-lead').dataset.plan === 'done')
    assert.match(await page.locator('#drawer .appr-box .appr-lead').textContent(), /^계획 승인 끝/)
    assert.equal(await page.locator('#drawer .appr-box [data-appr-act]').count(), 0)
    await ctx.close()
  }
})

// 2e-2. (12-17 사용자 「spec 과 design, 구현 단계에 있던 상태에서도 "버림" 처리 할 수 있다」) — 검수 대기가 아니어도 PO 는 버림을 보낸다
await check('버림 — spec 검토 · design 검토 · 구현 중(PR 없음 포함)에서도 PO 가 보낸다', async () => {
  const { ctx, page, st } = await newPage('drop-early-stages', {}, { book: freshBook() })
  await signIn(page)
  await boardReady(page)
  const cases = [['spec 검토', 'notes/tag-colors'], ['design 검토', 'notes/note-tables'], ['구현 중', 'notes/offline-sync']]
  for (const [stage, key] of cases) {
    await page.locator(`.kb-col[data-stage="${stage}"] .kc[data-key="${key}"]`).click()
    const drop = page.locator('#drawer .acts [data-act="drop"]')
    await drop.waitFor()
    assert.equal(await drop.isDisabled(), false, stage + ' 에서 버림이 열려 있다')
    await drop.click()
    await page.locator('.cf-box textarea').fill(stage + ' 에서 접어요')
    await page.locator('.cf-box [data-confirm="ok"]').click()
    await page.waitForFunction(() => document.querySelectorAll('#drawer .ev-list li[data-ev-kind="drop"]').length === 1)
    assert.deepEqual(st.appends[st.appends.length - 1].body.values[0].slice(2), [key, 'drop', stage + ' 에서 접어요'])
    await page.keyboard.press('Escape')
  }
  await ctx.close()
})

// 2f. (v1.3) 역할이 없는 사람 · 「역할」 탭이 없는 시트
// 2f. (v1.3 보충 · 2026-12-06) Accept 는 검수 대기에서만 — 이른 단계는 단추를 닫고 짧은 까닭. 「proposal 을 받아들임」은 문서 승인으로
await check('Accept 는 검수 대기에서만 — 구현 중(PR 없음 · 초안 PR) · 문서 검토 · 스펙 반영 대기는 닫고 까닭, 이른 카드에도 문서 「승인」', async () => {
  const { ctx, page, st } = await newPage('accept-stage')
  await signIn(page)
  await boardReady(page)
  const acceptOf = async (key) => {
    await page.locator('.kc[data-key="' + key + '"]').click()
    const acts = page.locator('#drawer .acts')
    await acts.locator('[data-act="accept"]').waitFor()
    const why = acts.locator('[data-why="accept"]')
    return { dis: await acts.locator('[data-act="accept"]').isDisabled(), why: (await why.count()) ? await why.textContent() : null }
  }
  // 구현 중 · PR 없음 · proposal 만(2026-12-06 에 Accept 가 눌린 그 모양)
  let r = await acceptOf('notes/keyboard-shortcuts')
  assert.equal(r.dis, true)
  assert.equal(r.why, 'Accept — 아직 구현 중이에요 — 작업자가 검수 요청을 하면 검수 대기가 되고 그때 열려요. 문서 승인은 「문서 승인」에서.')
  // 같은 카드에서 proposal 승인은 열려 있다 → approve 줄
  assert.deepEqual(await page.locator('#drawer .appr-box [data-appr-act]').evaluateAll((n) => n.map((b) => b.dataset.apprAct)), ['proposal'])
  await page.waitForTimeout(300)
  await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = b.querySelector('.appr-box').offsetTop - 120 })
  await shot(page, 'detail-accept-gate-1280.png')
  await page.locator('#drawer .appr-box [data-appr-act="proposal"]').click()
  await page.locator('.cf-box [data-confirm="ok"]').click()
  await page.waitForFunction(() => /「승인 — proposal」 보냈어요/.test((document.querySelector('#drawer .appr-box .act-msg') || {}).textContent || ''))
  assert.deepEqual(st.appends.map((a) => a.body.values[0].slice(2)), [['notes/keyboard-shortcuts', 'approve', 'doc=proposal']])
  // 닫힌 Accept 는 눌러도 아무것도 보내지 않는다
  await page.locator('#drawer .acts [data-act="accept"]').click({ force: true })
  await page.waitForTimeout(200)
  assert.equal(st.appends.length, 1)
  await page.keyboard.press('Escape')
  // 초안 PR(보류 중이어도 단계가 먼저)
  r = await acceptOf('notes/share-link-expiry')
  assert.equal(r.dis, true)
  assert.equal(r.why, 'Accept — PR 이 아직 초안이에요(구현 중) — 검수 대기가 되면 열려요.')
  await page.keyboard.press('Escape')
  r = await acceptOf('notes/tag-colors')
  assert.equal(r.dis, true)
  assert.match(r.why, /^Accept — spec 검토 중이에요 — 위 「문서 승인」에서 문서를 승인하고, Accept 는 구현이 끝나 검수 대기가 되면 열려요\.$/)
  await page.keyboard.press('Escape')
  r = await acceptOf('book/glossary')
  assert.equal(r.why, 'Accept — 아직 접수 단계예요 — 작업자가 proposal 을 채우면 PO 가 「문서 승인」에서 승인해요. Accept 는 구현이 끝나 검수 대기가 되면 열려요.')
  await page.keyboard.press('Escape')
  r = await acceptOf('book/release-notes')
  assert.equal(r.why, 'Accept — spec 검토 중이에요 — 위 「문서 승인」에서 문서를 승인하고, Accept 는 구현이 끝나 검수 대기가 되면 열려요.')
  await page.keyboard.press('Escape')
  r = await acceptOf('notes/export-pdf')
  assert.deepEqual(r, { dis: true, why: 'Accept — 검수 대기에서만 보낼 수 있어요(지금: 스펙 반영 대기).' })
  await page.keyboard.press('Escape')
  // 검수 대기면 열림(까닭 없음)
  r = await acceptOf('notes/add-trash-bin')
  assert.deepEqual(r, { dis: false, why: null })
  await ctx.close()
})

// 2g. (v1.5) 거절은 차례대로(까닭 필수) — spec 거절은 작업자에게 되돌림(고치는 중 → 고침 → 다시 승인), proposal 거절은 버림.
// (v1.7) 승인은 누적 — 뒤 문서의 「승인」은 열리고(앞 문서도 함께), 거절만 차례인 문서
const scrollAppr = (page) => page.locator('#drawerBody').evaluate((b) => { b.scrollTop = b.querySelector('.appr-box').offsetTop - 120 })
await check('(v1.5) 거절은 차례대로 · (v1.7) 뒤 문서 승인은 열림 — 거절은 까닭이 있어야 보냄, spec 거절 → 고치는 중 → 고침 → 다시 승인', async () => {
  const book = freshBook()
  delete book['역할'] // 「역할」 탭이 없으면 쓸 수 있는 사람 = 모든 역할 — 한 사람이 세 문서를 모두 누를 수 있다(거절은 그래도 차례대로)
  const { ctx, page, st } = await newPage('reject-spec', {}, { book })
  await signIn(page)
  await boardReady(page)
  await page.locator('.kc[data-key="notes/tag-colors"]').click()
  const box = page.locator('#drawer .appr-box')
  await box.waitFor()
  // 차례: proposal ✓ → spec(지금) → design(뒤 문서 — 승인은 열림 · spec 도 함께, 거절은 닫힘)
  assert.deepEqual(await box.locator('[data-appr-act]').evaluateAll((n) => n.map((b) => [b.dataset.apprAct, b.disabled, b.title])),
    [['spec', false, ''], ['design', false, '앞 문서 spec 도 함께 승인돼요']])
  assert.deepEqual(await box.locator('[data-appr-rej]').evaluateAll((n) => n.map((b) => [b.dataset.apprRej, b.disabled, b.title])),
    [['spec', false, '까닭을 적어 거절 — 작업자에게 되돌려요'], ['design', true, '거절은 차례인 문서만 — spec 승인 뒤에 열려요']])
  assert.equal(await box.locator('li[data-doc="design"] [data-why="with"]').textContent(), '앞 문서 spec 도 함께 승인돼요')
  await box.locator('[data-appr-rej="design"]').click({ force: true })
  await page.waitForTimeout(150)
  assert.equal(await page.locator('.cf-box').count(), 0, '닫힌 단추는 창을 열지 않는다')
  // 거절 창: 까닭이 비면 보내기가 닫힘(빈칸만 있어도) · 취소하면 아무것도 보내지 않음
  await box.locator('[data-appr-rej="spec"]').click()
  const cf = page.locator('.cf-box')
  await cf.waitFor()
  assert.equal(await cf.locator('h4').textContent(), 'spec 거절 — 작업자에게 되돌림')
  assert.equal(await cf.locator('.cf-warn').count(), 0, 'spec 거절은 버림이 아니다')
  assert.match(await cf.textContent(), /작업자가 고친 뒤 다시 승인을 받아요 — change 는 버리지 않아요/)
  assert.equal(await cf.locator('label').textContent(), '까닭(꼭 적어 주세요 — 작업자에게 그대로 전해져요)')
  const ok = cf.locator('[data-confirm="ok"]')
  assert.ok(await ok.isDisabled())
  assert.ok(await cf.locator('.cf-need').isVisible())
  assert.equal(await cf.locator('.cf-need').textContent(), '까닭을 적어야 보낼 수 있어요.')
  await cf.locator('textarea').fill('   \n  ')
  assert.ok(await ok.isDisabled())
  await ok.click({ force: true })
  await page.waitForTimeout(100)
  assert.ok(await cf.isVisible())
  await cf.locator('[data-confirm="cancel"]').click()
  await cf.waitFor({ state: 'detached' })
  assert.equal(st.appends.length, 0)
  await box.locator('[data-appr-rej="spec"]').click()
  await cf.locator('textarea').fill('예외 흐름이 빠졌어요.\n오류 표시도 넣어 주세요')
  assert.ok(!(await ok.isDisabled()))
  assert.ok(await cf.locator('.cf-need').isHidden())
  await shot(page, 'reject-dialog-spec-1280.png')
  await ok.click()
  await page.waitForFunction(() => /「거절 — spec」 보냈어요/.test((document.querySelector('#drawer .appr-box .act-msg') || {}).textContent || ''))
  assert.deepEqual(st.appends[0].body.values[0].slice(1), ['tester@example.com', 'notes/tag-colors', 'reject', 'doc=spec\n예외 흐름이 빠졌어요.\n오류 표시도 넣어 주세요'])
  assert.equal(await box.locator('li[data-doc="spec"]').getAttribute('data-state'), 'pending')
  // (v1.7) 앞 문서(spec)의 거절이 처리되는 동안에는 design 승인도 닫는다(거절 뒤에 곧바로 함께 승인되지 않게)
  assert.deepEqual(await box.locator('[data-appr-act]').evaluateAll((n) => n.map((b) => [b.dataset.apprAct, b.disabled])), [['design', true]])
  assert.equal(await box.locator('li[data-doc="design"] [data-why="prev-pending"]').textContent(), '앞 문서 spec 처리를 기다려요 — 수집기가 1분 안에')
  // 수집기: 거절 줄 · 「거절」 칸 · 처리 결과 — 단계는 그대로(spec 검토), 카드에 「spec 거절됨 — 고치는 중」
  const at1 = kstIso(NOW + 30000)
  const ev = st.book['받은 사건']; let r = ev[ev.length - 1]
  r[5] = at1; r[6] = '거절 — spec(비즈니스) · 작업자에게 되돌림'
  const row = st.book['변경'].find((x) => x[0] === 'notes/tag-colors')
  row[26] = 'spec · ' + at1 + ' · 비즈니스 · 하윤 · 까닭: 예외 흐름이 빠졌어요. / 오류 표시도 넣어 주세요'
  await page.clock.fastForward(61000)
  await page.waitForFunction(() => (document.querySelector('#drawer .appr-box li[data-doc="spec"]') || {}).dataset?.state === 'rejected')
  assert.equal(await box.locator('.appr-rej[data-rej="spec"]').textContent(), '거절됨 · 까닭: 예외 흐름이 빠졌어요. / 오류 표시도 넣어 주세요 · 하윤 · 12-05 21:00 — 작업자가 고치는 중')
  assert.deepEqual(await box.locator('[data-appr-act]').evaluateAll((n) => n.map((b) => [b.dataset.apprAct, b.disabled])), [['spec', false], ['design', false]], '고친 뒤 다시 승인 · 거절할 수 있다 — (v1.7) design 승인으로 함께 풀 수도 있다')
  const card = page.locator('.kb-col[data-stage="spec 검토"] .kc[data-key="notes/tag-colors"]')
  assert.equal(await card.locator('.pill.rej[data-rej="spec"]').textContent(), 'spec 거절됨 — 고치는 중')
  assert.equal(await card.locator('.appr').textContent(), 'proposal ✓ PO → spec ✕ 비즈니스 → design ○ 아키텍트')
  assert.match(await page.locator('#drawer .acts .ev-list li[data-ev-kind="reject"]').first().textContent(), /거절 · tester[\s\S]*거절 — spec\(비즈니스\) · 작업자에게 되돌림[\s\S]*spec 거절 — 까닭: 예외 흐름이 빠졌어요/)
  await page.waitForTimeout(300)
  await scrollAppr(page)
  await shot(page, 'detail-reject-spec-1280.png')
  // 작업자가 고침(수집기: 거절 뒤 그 문서를 고친 때) → 「고침, 다시 승인 기다림」
  row[26] = 'spec · ' + at1 + ' · 비즈니스 · 하윤 · 고침 ' + kstIso(NOW + 400000) + ' · 까닭: 예외 흐름이 빠졌어요. / 오류 표시도 넣어 주세요'
  await page.clock.fastForward(61000)
  await page.waitForFunction(() => (document.querySelector('#drawer .appr-box .appr-fix') || {}).dataset?.fixed === '1')
  assert.equal(await box.locator('.appr-fix').textContent(), ' — 고침 12-05 21:06, 다시 승인 기다림')
  assert.equal(await card.locator('.pill.rej[data-rej="spec"]').textContent(), 'spec 거절됨 — 고침, 다시 승인 기다림')
  // 다시 승인 → 거절이 풀리고 design 차례(단계는 design 검토)
  await box.locator('[data-appr-act="spec"]').click()
  await cf.locator('[data-confirm="ok"]').click()
  await page.waitForFunction(() => /「승인 — spec」 보냈어요/.test((document.querySelector('#drawer .appr-box .act-msg') || {}).textContent || ''))
  assert.deepEqual(st.appends[1].body.values[0].slice(2), ['notes/tag-colors', 'approve', 'doc=spec'])
  r = ev[ev.length - 1]
  r[5] = kstIso(NOW + 150000); r[6] = '승인 — spec(비즈니스)'
  row[4] = 'design 검토'; row[25] += '\nspec · ' + kstIso(NOW + 150000) + ' · 비즈니스 · 하윤'; row[26] = ''
  await page.clock.fastForward(61000)
  await page.locator('.kb-col[data-stage="design 검토"] .kc[data-key="notes/tag-colors"]').waitFor()
  await page.waitForFunction(() => (document.querySelector('#drawer .appr-box li[data-doc="spec"]') || {}).dataset?.state === 'done')
  assert.equal(await box.locator('.appr-rej').count(), 0)
  assert.equal(await page.locator('.kc[data-key="notes/tag-colors"] .pill.rej[data-rej]').count(), 0)
  assert.equal(await page.locator('.kc[data-key="notes/tag-colors"] .appr').textContent(), 'proposal ✓ PO → spec ✓ 비즈니스 → design ○ 아키텍트')
  assert.deepEqual(await box.locator('[data-appr-act]').evaluateAll((n) => n.map((b) => [b.dataset.apprAct, b.disabled])), [['design', false]])
  await ctx.close()
})

await check('(v1.5 · v1.8.1) proposal 거절 → 버림 — 「버림으로 가요 — … 지워요」 경고 · 「버리고 지우기」 · 까닭 필수 · 버림 열에 「proposal 거절됨 · 까닭」 · 자세히 보기에 거절됨 · 까닭 · 누가 · 언제', async () => {
  const { ctx, page, st } = await newPage('reject-proposal')
  await signIn(page)
  await boardReady(page)
  // 열린 PR 이 있으면 경고에 PR 번호
  await page.locator('.kc[data-key="notes/search-index-rebuild"]').click()
  await page.locator('#drawer .appr-box [data-appr-rej="proposal"]').click()
  const cf = page.locator('.cf-box')
  await cf.waitFor()
  assert.equal(await cf.locator('.cf-warn').textContent(), '버림으로 가요 — ' + DROP_WARN)
  assert.equal(await cf.locator('[data-confirm="ok"]').textContent(), '버리고 지우기')
  await cf.locator('[data-confirm="cancel"]').click()
  await page.keyboard.press('Escape')
  // proposal 검토 카드 — 승인하면 곧바로 구현, 거절하면 버림
  await page.locator('.kb-col[data-stage="proposal 검토"] .kc[data-key="notes/print-margins"]').click()
  const box = page.locator('#drawer .appr-box')
  await box.waitFor()
  assert.equal(await box.locator('.appr-lead').textContent(), 'proposal 을 승인하면 곧바로 구현을 시작해요(계획 검토가 아닌 change). 거절하면 버림으로 가요.')
  assert.deepEqual(await box.locator('[data-appr-rej]').evaluateAll((n) => n.map((b) => [b.dataset.apprRej, b.disabled, b.title])), [['proposal', false, '까닭을 적어 거절 — 버림으로 가요']])
  await box.locator('[data-appr-rej="proposal"]').click()
  await cf.waitFor()
  assert.equal(await cf.locator('h4').textContent(), 'proposal 거절 — 버림')
  assert.equal(await cf.locator('.cf-warn').textContent(), '버림으로 가요 — ' + DROP_WARN)
  assert.match(await cf.locator('[data-confirm="ok"]').getAttribute('class'), /\bdanger\b/)
  assert.ok(await cf.locator('[data-confirm="ok"]').isDisabled())
  await cf.locator('textarea').press('Enter')
  assert.equal(st.appends.length, 0)
  await cf.locator('textarea').fill('인쇄는 브라우저 설정으로 충분해요. 이번에는 하지 않아요.')
  await shot(page, 'reject-dialog-proposal-1280.png')
  await cf.locator('[data-confirm="ok"]').click()
  await page.waitForFunction(() => /「거절 — proposal」 보냈어요/.test((document.querySelector('#drawer .appr-box .act-msg') || {}).textContent || ''))
  assert.deepEqual(st.appends[0].body.values[0].slice(1), ['tester@example.com', 'notes/print-margins', 'reject', 'doc=proposal\n인쇄는 브라우저 설정으로 충분해요. 이번에는 하지 않아요.'])
  // 수집기: 버림 길(닫을 PR 없음) · 거절 줄 → 단계 「버림」
  const at = kstIso(NOW + 30000)
  const ev = st.book['받은 사건']; const r = ev[ev.length - 1]
  r[5] = at; r[6] = '거절 — proposal(PO) · 버림 — 닫을 PR 없음 · 지움(작업 트리 · 가지) · 보관본 14일'
  const row = st.book['변경'].find((x) => x[0] === 'notes/print-margins')
  row[4] = '버림'; row[6] = at; row[26] = 'proposal · ' + at + ' · PO · 하윤 · 까닭: 인쇄는 브라우저 설정으로 충분해요. 이번에는 하지 않아요.'
  row[7] = ''; row[8] = ''; row[HEAD.indexOf('정리')] = '지움 · 보관본 14일' // (v1.8.1) 작업 트리 · 가지를 지움
  await page.clock.fastForward(61000)
  const card = page.locator('.kb-col[data-stage="버림"] .kc[data-key="notes/print-margins"]')
  await card.waitFor()
  assert.equal(await page.locator('.kb-col[data-stage="proposal 검토"] .kc').count(), 0)
  assert.equal(await card.locator('[data-appr="rejected"]').textContent(), 'proposal 거절됨 · 인쇄는 브라우저 설정으로 충분해요. 이번에는 하지 않…')
  assert.equal(await card.locator('.pill.cl[data-cleanup="removed"]').textContent(), '지움 · 보관본 14일')
  await page.waitForFunction(() => (document.querySelector('#drawer .appr-box .appr-lead') || {}).dataset?.plan === 'end')
  assert.equal(await box.locator('.appr-lead').textContent(), 'proposal 이 거절돼 버림으로 갔어요. 되살리려면 채팅으로 말해 주세요.')
  assert.equal(await box.locator('.appr-rej[data-rej="proposal"]').textContent(), '거절됨 · 까닭: 인쇄는 브라우저 설정으로 충분해요. 이번에는 하지 않아요. · 하윤 · 12-05 21:00')
  assert.equal(await box.locator('button').count(), 0, '끝난 change 는 승인 · 거절을 더 받지 않는다')
  assert.equal(await page.locator('#drawer .d-stage .chip-stage').textContent(), '버림')
  await page.waitForTimeout(300)
  await scrollAppr(page)
  await shot(page, 'detail-reject-proposal-drop-1280.png')
  await page.keyboard.press('Escape')
  await page.locator('#kbWrap').evaluate((n) => { n.scrollLeft = n.scrollWidth })
  await shot(page, 'board-reject-drop-1280.png')
  await ctx.close()
})

// (v1.8.1) 버림이 작업 트리 · 가지 · 원격 가지를 지운다 — 확인 창 경고 · 단추 · 카드 · 자세히 보기의 정리 표시 · 휴대폰 390(밝게 · 어둡게) · 약속 1.8 시트(옛 수집기)는 예전 문구
await check('(v1.8.1) 버림 · 지우기 — 카드 「지움 · 보관본 14일」 · 「작업 트리 정리됨 · 보관본 14일」 · 「정리 남음」(노랑, 까닭은 자세히 보기) · 자세히 보기 「작업 트리 정리」 줄(보관본 · 되살리는 명령 복사)', async () => {
  const { ctx, page } = await newPage('cleanup-cards')
  await signIn(page)
  await boardReady(page)
  const pill = (k) => page.locator('.kc[data-key="' + k + '"] .pill.cl')
  assert.deepEqual(await pill('book/old-faq-cleanup').evaluate((n) => [n.dataset.cleanup, n.textContent, n.title, n.classList.contains('bad')]),
    ['removed', '지움 · 보관본 14일', '작업 트리 정리 — 지움 · 보관본 14일', false])
  assert.deepEqual(await pill('notes/dark-theme-tokens').evaluate((n) => [n.dataset.cleanup, n.textContent]), ['pruned', '작업 트리 정리됨 · 보관본 14일'])
  assert.deepEqual(await pill('notes/emoji-reactions').evaluate((n) => [n.dataset.cleanup, n.textContent, n.title, n.classList.contains('wait')]),
    ['kept', '정리 남음', '작업 트리 정리 — 정리 남음(쓰는 프로세스: node(4242, cwd)) · 쓰는 프로세스가 끝나면 수집기가 5분마다 다시 지워 봐요', true])
  assert.equal(await page.locator('.kc .pill.cl').count(), 3, '정리 표시가 없는 change 는 배지 없음')
  await page.locator('#kbWrap').evaluate((n) => { window.scrollTo(0, n.getBoundingClientRect().top + window.scrollY - 12); n.scrollLeft = n.scrollWidth })
  await hideToast(page)
  await shot(page, 'board-cleanup-1280.png')
  // 자세히 보기 — 지운 것: 글 · 보관본 폴더 · 되살리는 명령 복사
  await page.locator('.kc[data-key="book/old-faq-cleanup"]').click()
  const kv = page.locator('#drawer .info-kv')
  await kv.waitFor()
  const row = kv.locator('dt', { hasText: '작업 트리 정리' })
  assert.equal(await row.count(), 1)
  assert.equal(await kv.locator('[data-cleanup-text]').textContent(), '지움 · 보관본 14일')
  assert.equal(await kv.locator('.cl-backup').count(), 0, '시트 「정리」 칸은 글만 — 보관본 폴더는 스냅숏(미리 보기)에만')
  assert.equal(await kv.locator('dd:has([data-cleanup-text]) .copy').getAttribute('title'), '되살리는 명령 복사')
  await page.locator('#drawerBody').evaluate((b) => { const d = b.querySelector('.info-kv'); b.scrollTop = d.offsetTop - 60 })
  await page.waitForTimeout(200)
  await hideToast(page)
  await shot(page, 'detail-cleanup-1280.png')
  await page.keyboard.press('Escape')
  // 아직 못 지운 것(정리 남음): 노란 까닭 · 다시 지움 안내 · 되살리기 없음(작업 트리가 그대로)
  await page.locator('.kc[data-key="notes/emoji-reactions"]').click()
  await page.locator('#drawer .info-kv [data-cleanup-text]').waitFor()
  assert.deepEqual(await page.locator('#drawer .info-kv [data-cleanup-text]').evaluate((n) => [n.dataset.cleanupText, n.textContent, n.classList.contains('wait')]),
    ['kept', '정리 남음(쓰는 프로세스: node(4242, cwd))', true])
  assert.equal(await page.locator('#drawer .info-kv .cl-hint').textContent(), '쓰는 프로세스가 끝나면 수집기가 5분마다 다시 지워 봐요')
  assert.equal(await page.locator('#drawer .info-kv dd:has([data-cleanup-text]) .copy').count(), 0)
  await page.keyboard.press('Escape')
  // 버림 확인 창(1280) — 빨간 경고 · 「버리고 지우기」
  await page.locator('.kc[data-key="notes/add-trash-bin"]').click()
  await page.locator('#drawer .acts [data-act="drop"]').click()
  const cf = page.locator('.cf-box')
  await cf.waitFor()
  assert.equal(await cf.locator('.cf-warn').textContent(), DROP_WARN)
  assert.equal(await cf.locator('[data-confirm="ok"]').textContent(), '버리고 지우기')
  await cf.locator('textarea').fill('다음 분기로 미뤄요')
  await hideToast(page)
  await shot(page, 'confirm-drop-wipe-1280.png')
  await ctx.close()
})

await check('(v1.8.1) 버림 · 지우기 — 휴대폰 390(밝게 · 어둡게): 버림 확인 창 경고 · 「버리고 지우기」가 화면 안 · proposal 거절 창 · 카드 배지 · 자세히 보기가 옆으로 넘치지 않음', async () => {
  for (const scheme of ['light', 'dark']) {
    const { ctx, page } = await newPage('drop-wipe-phone-' + scheme, { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: scheme })
    await signIn(page)
    await boardReady(page)
    await page.locator('#kbWrap').evaluate((n) => { window.scrollTo(0, n.getBoundingClientRect().top + window.scrollY - 12); n.scrollLeft = n.querySelector('.kb-col[data-stage="버림"]').offsetLeft - 16 })
    await page.waitForTimeout(200)
    const pills = await page.locator('.kc .pill.cl').evaluateAll((ns) => ns.map((n) => { const c = n.closest('.kc').getBoundingClientRect(), r = n.getBoundingClientRect(); return r.right <= c.right + 0.5 && n.scrollWidth <= n.clientWidth + 1 }))
    assert.deepEqual(pills, [true, true, true], '카드 배지가 카드 안 · 글이 넘치지 않음')
    await noOverflow(page, 'drop-wipe-phone-board-' + scheme)
    await hideToast(page)
    if (scheme === 'dark') await shot(page, 'phone-board-cleanup-dark.png')
    // 버림 확인 창
    await page.locator('.kc[data-key="notes/add-trash-bin"]').tap()
    const acts = page.locator('#drawer .acts')
    await acts.locator('[data-act="drop"]').waitFor()
    await acts.locator('[data-act="drop"]').scrollIntoViewIfNeeded()
    await page.evaluate(() => Promise.all(document.getAnimations().filter((a) => a.animationName !== 'flow').map((a) => a.finished.catch(() => null)))) // (서랍이 미끄러져 들어오는 중에 재지 않게)
    const sub = await acts.locator('[data-act="drop"]').evaluate((n) => n.getBoundingClientRect().right)
    assert.ok(sub <= 390, '버림 단추가 화면 안 ' + sub)
    await acts.locator('[data-act="drop"]').tap()
    const cf = page.locator('.cf-box')
    await cf.waitFor()
    assert.equal(await cf.locator('.cf-warn').textContent(), DROP_WARN)
    await cf.locator('textarea').fill('다음 분기로 미뤄요')
    const edges = await cf.evaluate((n) => [n.getBoundingClientRect().right, n.scrollWidth - n.clientWidth, n.querySelector('[data-confirm="ok"]').getBoundingClientRect().right, n.querySelector('.cf-warn').scrollWidth - n.querySelector('.cf-warn').clientWidth])
    assert.ok(edges[0] <= 390 && edges[1] <= 0 && edges[2] <= 390 && edges[3] <= 0, '버림 창 · 경고 · 단추가 화면 안 ' + edges.join(','))
    await noOverflow(page, 'drop-wipe-phone-dialog-' + scheme)
    await hideToast(page)
    await shot(page, 'phone-confirm-drop-wipe-' + scheme + '.png')
    await cf.locator('[data-confirm="cancel"]').tap()
    await page.keyboard.press('Escape')
    // proposal 거절 창
    await page.locator('#kbWrap').evaluate((n) => { n.scrollLeft = n.querySelector('.kb-col[data-stage="proposal 검토"]').offsetLeft - 16 })
    await page.locator('.kc[data-key="notes/print-margins"]').tap()
    const box = page.locator('#drawer .appr-box')
    await box.waitFor()
    await box.locator('[data-appr-rej="proposal"]').scrollIntoViewIfNeeded()
    await box.locator('[data-appr-rej="proposal"]').tap()
    await cf.waitFor()
    assert.equal(await cf.locator('.cf-warn').textContent(), '버림으로 가요 — ' + DROP_WARN)
    assert.equal(await cf.locator('[data-confirm="ok"]').textContent(), '버리고 지우기')
    await cf.locator('textarea').fill('인쇄는 브라우저 설정으로 충분해요.')
    const e2 = await cf.evaluate((n) => [n.getBoundingClientRect().right, n.querySelector('[data-confirm="ok"]').getBoundingClientRect().right])
    assert.ok(e2[0] <= 390 && e2[1] <= 390, 'proposal 거절 창이 화면 안 ' + e2.join(','))
    await noOverflow(page, 'drop-wipe-phone-reject-' + scheme)
    await hideToast(page)
    if (scheme === 'dark') await shot(page, 'phone-reject-proposal-wipe-dark.png')
    await cf.locator('[data-confirm="cancel"]').tap()
    await page.keyboard.press('Escape')
    // 지우지 못한 버림 카드의 자세히 보기 — 긴 까닭이 줄을 바꿔 들어감
    await page.locator('#kbWrap').evaluate((n) => { n.scrollLeft = n.querySelector('.kb-col[data-stage="버림"]').offsetLeft - 16 })
    await page.locator('.kc[data-key="notes/emoji-reactions"]').tap()
    await page.locator('#drawer .info-kv [data-cleanup-text]').waitFor()
    await page.locator('#drawer .info-kv [data-cleanup-text]').scrollIntoViewIfNeeded()
    assert.equal(await page.locator('#drawerBody').evaluate((n) => n.scrollWidth - n.clientWidth), 0, '자세히 보기 안도 옆으로 넘치지 않음')
    await noOverflow(page, 'drop-wipe-phone-detail-' + scheme)
    await hideToast(page)
    if (scheme === 'dark') await shot(page, 'phone-detail-cleanup-dark.png')
    await ctx.close()
  }
})

// (2026-12-19 drop-stage-when-cleanup-fails) 구현 중이던 change 를 버렸는데 작업 트리를 쓰는 프로세스가 있어 지우지 못함 — 수집기는 단계를
// 「버림」으로 굳히고 「정리」 칸에 「정리 남음(<까닭>)」을 쓴다. 대시보드: 그 카드가 「구현 중」이 아니라 「버림」 칸에 · 배지 「정리 남음」(노랑) ·
// 자세히 보기 까닭 · 다시 지움 안내 · 되살리기 없음. 옛 수집기가 쓴 「지우지 못함(…)」 칸도 같게 읽는다.
function keptDropBook() {
  const ex = example(NOW)
  const base = ex.snapshot.changes.find((c) => c.key === 'notes/emoji-reactions')
  ex.snapshot.changes.push(Object.assign(JSON.parse(JSON.stringify(base)), {
    key: 'notes/voice-avatar', name: 'voice-avatar', title: '노트 음성 비서 — 브라우저 아바타 · 목소리',
    request: '> 노트를 읽어 주는 음성 비서를 아바타로 붙여 봐요.', rejections: {},
    where: { worktree: '/Users/dev/work/notes-app-voice-avatar', branch: 'feat/voice-avatar', dirty: 0, dirtyAll: 0, ahead: 21 },
    updatedAt: kstIso(NOW - 4 * 3600000),
    cleanup: { state: 'kept', text: '정리 남음(쓰는 프로세스: Python(41352, cwd), Python(42374, cwd), zsh(44439, cwd) 외 1)', at: kstIso(NOW - 5 * 3600000), backup: null, removed: [], why: null },
  }))
  base.cleanup = Object.assign({}, base.cleanup, { text: '지우지 못함(쓰는 프로세스: node(4242, cwd))' }) // 옛 수집기(2026-12-19 전)가 쓴 칸
  return toSheet(ex)
}

await check('(2026-12-19) 정리 남음 버림 — 「구현 중」이 아니라 「버림」 칸 · 배지 「정리 남음」(노랑) · 자세히 보기 까닭 · 다시 지움 안내 · 되살리기 없음 · 옛 「지우지 못함(…)」 칸도 정리 남음', async () => {
  const { ctx, page } = await newPage('kept-drop', {}, { book: keptDropBook() })
  await signIn(page)
  await boardReady(page)
  const col = (k) => page.locator('.kc[data-key="' + k + '"]').evaluate((n) => n.closest('.kb-col').dataset.stage)
  assert.equal(await col('notes/voice-avatar'), '버림')
  assert.equal(await page.locator('.kb-col[data-stage="구현 중"] .kc[data-key="notes/voice-avatar"]').count(), 0)
  const pill = (k) => page.locator('.kc[data-key="' + k + '"] .pill.cl').evaluate((n) => [n.dataset.cleanup, n.textContent, n.classList.contains('wait'), n.classList.contains('bad')])
  assert.deepEqual(await pill('notes/voice-avatar'), ['kept', '정리 남음', true, false])
  assert.deepEqual(await pill('notes/emoji-reactions'), ['kept', '정리 남음', true, false], '옛 「지우지 못함(…)」 칸')
  await page.locator('#kbWrap').evaluate((n) => { window.scrollTo(0, n.getBoundingClientRect().top + window.scrollY - 12); n.scrollLeft = n.querySelector('.kb-col[data-stage="버림"]').offsetLeft - 16 })
  await page.waitForTimeout(200)
  await noOverflow(page, 'kept-drop-board')
  await hideToast(page)
  await shot(page, 'kept-drop-board-1280.png')
  await page.locator('.kc[data-key="notes/voice-avatar"]').click()
  const kv = page.locator('#drawer .info-kv')
  await kv.locator('[data-cleanup-text]').waitFor()
  assert.deepEqual(await kv.locator('[data-cleanup-text]').evaluate((n) => [n.dataset.cleanupText, n.textContent, n.classList.contains('wait')]),
    ['kept', '정리 남음(쓰는 프로세스: Python(41352, cwd), Python(42374, cwd), zsh(44439, cwd) 외 1)', true])
  assert.equal(await kv.locator('.cl-hint').textContent(), '쓰는 프로세스가 끝나면 수집기가 5분마다 다시 지워 봐요')
  assert.equal(await kv.locator('dd:has([data-cleanup-text]) .copy').count(), 0, '아직 지운 것이 없으니 되살리는 명령도 없음')
  await page.locator('#drawerBody').evaluate((b) => { const d = b.querySelector('[data-cleanup-text]'); b.scrollTop = d.closest('dd').offsetTop - 160 })
  await page.waitForTimeout(200)
  await hideToast(page)
  await shot(page, 'kept-drop-detail-1280.png')
  await ctx.close()
})

await check('(2026-12-19) 정리 남음 버림 — 휴대폰 390(밝게 · 어둡게) · 1280 어둡게: 버림 칸 카드 · 배지 · 자세히 보기가 옆으로 넘치지 않음', async () => {
  for (const scheme of ['light', 'dark']) {
    const { ctx, page } = await newPage('kept-drop-phone-' + scheme, { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: scheme }, { book: keptDropBook() })
    await signIn(page)
    await boardReady(page)
    await page.locator('#kbWrap').evaluate((n) => { window.scrollTo(0, n.getBoundingClientRect().top + window.scrollY - 12); n.scrollLeft = n.querySelector('.kb-col[data-stage="버림"]').offsetLeft - 16 })
    await page.waitForTimeout(200)
    const fit = await page.locator('.kc[data-key="notes/voice-avatar"] .pill.cl').evaluate((n) => { const c = n.closest('.kc').getBoundingClientRect(), r = n.getBoundingClientRect(); return r.right <= c.right + 0.5 && n.scrollWidth <= n.clientWidth + 1 })
    assert.ok(fit, '배지가 카드 안')
    await noOverflow(page, 'kept-drop-phone-board-' + scheme)
    await hideToast(page)
    await shot(page, 'kept-drop-board-390-' + scheme + '.png')
    await page.locator('.kc[data-key="notes/voice-avatar"]').tap()
    await page.locator('#drawer .info-kv [data-cleanup-text]').waitFor()
    await page.locator('#drawer .info-kv [data-cleanup-text]').scrollIntoViewIfNeeded()
    assert.equal(await page.locator('#drawerBody').evaluate((n) => n.scrollWidth - n.clientWidth), 0, '자세히 보기 안도 옆으로 넘치지 않음')
    await noOverflow(page, 'kept-drop-phone-detail-' + scheme)
    await hideToast(page)
    await shot(page, 'kept-drop-detail-390-' + scheme + '.png')
    await ctx.close()
  }
  const { ctx, page } = await newPage('kept-drop-dark', { colorScheme: 'dark' }, { book: keptDropBook() })
  await signIn(page)
  await boardReady(page)
  await page.locator('#kbWrap').evaluate((n) => { window.scrollTo(0, n.getBoundingClientRect().top + window.scrollY - 12); n.scrollLeft = n.querySelector('.kb-col[data-stage="버림"]').offsetLeft - 16 })
  await page.waitForTimeout(200)
  await hideToast(page)
  await shot(page, 'kept-drop-board-1280-dark.png')
  await ctx.close()
})

await check('(v1.8.1 호환) 약속 1.8 시트(옛 수집기 — PR 만 닫음) — 버림 · proposal 거절은 예전 문구(「버림 보내기」 · 「거절 보내기」 · 「브랜치 · 작업 트리는 남아요」) · 「정리」 칸이 없으면 배지 없음', async () => {
  const book = toSheet(example(NOW), { contract: '1.8' })
  const ix = HEAD.indexOf('정리')
  book['변경'] = book['변경'].map((r) => r.slice(0, ix))
  const { ctx, page } = await newPage('drop-compat-18', {}, { book })
  await signIn(page)
  await boardReady(page)
  assert.equal(await page.locator('.kc .pill.cl').count(), 0)
  await page.locator('.kc[data-key="notes/add-trash-bin"]').click()
  const acts = page.locator('#drawer .acts')
  await acts.locator('[data-act="drop"]').waitFor()
  assert.equal(await acts.locator('[data-act="drop"] .act-sub').textContent(), '병합 안 함 · PR 닫기')
  await acts.locator('[data-act="drop"]').click()
  const cf = page.locator('.cf-box')
  await cf.waitFor()
  assert.equal(await cf.locator('.cf-warn').count(), 0)
  assert.equal(await cf.locator('[data-confirm="ok"]').textContent(), '버림 보내기')
  await cf.locator('[data-confirm="cancel"]').click()
  await page.keyboard.press('Escape')
  await page.locator('.kc[data-key="notes/print-margins"]').click()
  await page.locator('#drawer .appr-box [data-appr-rej="proposal"]').click()
  await cf.waitFor()
  assert.equal(await cf.locator('.cf-warn').textContent(), '버림으로 가요(PR 닫기) — 이 change 는 「버림」 열로 가요. 브랜치 · 작업 트리는 남아요.')
  assert.equal(await cf.locator('[data-confirm="ok"]').textContent(), '거절 보내기')
  await ctx.close()
})

await check('(v1.5) 휴대폰 390 · 어두운 화면 — 거절됨 줄 · 거절 창이 넘치지 않음', async () => {
  const { ctx, page } = await newPage('reject-phone-dark', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: 'dark' })
  await signIn(page)
  await boardReady(page)
  await page.locator('#kbWrap').evaluate((n) => { window.scrollTo(0, n.getBoundingClientRect().top + window.scrollY - 12); n.scrollLeft = n.querySelector('.kb-col[data-stage="spec 검토"]').offsetLeft - 16 })
  await shot(page, 'phone-board-review-dark.png')
  await page.locator('.kc[data-key="book/release-notes"]').tap()
  const box = page.locator('#drawer .appr-box')
  await box.waitFor()
  await page.locator('#drawer .tab').first().waitFor()
  assert.equal(await box.locator('li[data-doc="spec"]').getAttribute('data-state'), 'rejected')
  assert.match(await box.locator('.appr-rej[data-rej="spec"]').textContent(), /^거절됨 · 까닭: 고칠 점과 새 기능을 나눠 적는 시나리오가 빠졌어요\. 사용자에게 보낼 글이라 말투도 정해 주세요\. · 민서 · 12-05 20:45 — 작업자가 고치는 중$/)
  await page.waitForTimeout(300)
  await scrollAppr(page)
  await noOverflow(page, 'reject-phone-dark')
  assert.equal(await page.locator('#drawerBody').evaluate((n) => n.scrollWidth - n.clientWidth), 0, '자세히 보기 안도 옆으로 넘치지 않음')
  await shot(page, 'phone-reject-detail-dark.png')
  await box.locator('[data-appr-rej="spec"]').tap()
  const cf = page.locator('.cf-box')
  await cf.waitFor()
  await cf.locator('textarea').fill('시나리오 이름을 사용자 말로 바꿔 주세요.')
  const w = await cf.evaluate((n) => n.getBoundingClientRect().right)
  assert.ok(w <= 390, '거절 창은 화면 안 ' + w)
  await noOverflow(page, 'reject-phone-dialog-dark')
  await shot(page, 'phone-reject-dialog-dark.png')
  await ctx.close()
})

// 2h. (v1.7) 누적 승인 — 뒤 문서를 승인하면 앞의 아직 승인 안 된 문서도 함께(그 역할이 다 있을 때). 거절은 그대로 차례인 문서만
const allRoles = (book) => { book['역할'].find((r) => r[0] === 'tester@example.com').splice(2, 3, true, true, true); return book }
const freshPlan = (book, key) => { const row = book['변경'].find((x) => x[0] === key); row[4] = 'proposal 검토'; row[25] = ''; return row } // 아무것도 승인 안 된 계획 검토 change
const PENDING_TEXT = '처리 중 — 수집기가 1분 안에 적어요'
await check('(v1.7) 누적 승인 — 세 역할이면 design 한 번에 세 문서(「앞 문서 proposal · spec 도 함께 승인돼요」 · 셋 다 처리 중 → ✓) · 거절 걸린 spec 도 design 승인으로 함께 풀림', async () => {
  const book = allRoles(freshBook())
  const row = freshPlan(book, 'notes/tag-colors')
  const { ctx, page, st } = await newPage('approve-cumulative', {}, { book })
  await signIn(page)
  await boardReady(page)
  await page.locator('.kc[data-key="notes/tag-colors"]').click()
  let box = page.locator('#drawer .appr-box')
  await box.waitFor()
  assert.deepEqual(await box.locator('li').evaluateAll((n) => n.map((x) => [x.dataset.doc, x.dataset.state])), [['proposal', 'todo'], ['spec', 'later'], ['design', 'later']])
  assert.match(await box.locator('.appr-lead').textContent(), /뒤 문서를 승인하면 아직 승인 안 된 앞 문서도 함께 승인돼요\(그 역할이 다 있을 때\)/)
  // 승인 단추는 셋 다 열림(뒤 문서는 앞 문서와 함께) · 거절은 차례인 proposal 만
  assert.deepEqual(await box.locator('[data-appr-act]').evaluateAll((n) => n.map((b) => [b.dataset.apprAct, b.disabled, b.dataset.with || ''])),
    [['proposal', false, ''], ['spec', false, 'proposal'], ['design', false, 'proposal spec']])
  assert.deepEqual(await box.locator('[data-why="with"]').allTextContents(), ['앞 문서 proposal 도 함께 승인돼요', '앞 문서 proposal · spec 도 함께 승인돼요'])
  assert.deepEqual(await box.locator('[data-appr-rej]').evaluateAll((n) => n.map((b) => [b.dataset.apprRej, b.disabled])), [['proposal', false], ['spec', true], ['design', true]])
  assert.equal(await page.locator('.kc[data-key="notes/tag-colors"] .appr').textContent(), 'proposal ○ PO → spec ○ 비즈니스 → design ○ 아키텍트')
  await page.locator('#drawer .tab').first().waitFor()
  await page.waitForTimeout(300)
  await scrollAppr(page)
  await shot(page, 'detail-approve-cumulative-1280.png')
  await box.locator('[data-appr-act="design"]').click()
  const cf = page.locator('.cf-box')
  await cf.waitFor()
  assert.equal(await cf.locator('h4').textContent(), 'design 승인 — 아키텍트 · 앞 문서 proposal · spec 함께')
  assert.match(await cf.textContent(), /design 문서를 아키텍트\(으\)로 승인해요\. 앞 문서 proposal\(PO\) · spec\(비즈니스\) 도 함께 승인돼요 — 수집기가 record\.md 「## 승인」에 문서마다 같은 이름 · 시각으로 한 줄씩 남겨요\(메일 주소는 남기지 않음\)\. 세 문서가 모두 승인돼 구현을 시작해요\./)
  await shot(page, 'confirm-approve-cumulative-1280.png')
  await cf.locator('[data-confirm="ok"]').click()
  await page.waitForFunction(() => /「승인 — design · 앞 문서 proposal · spec 함께」 보냈어요/.test((document.querySelector('#drawer .appr-box .act-msg') || {}).textContent || ''))
  assert.equal(st.appends.length, 1, '보내는 줄은 하나(doc=design) — 앞 문서는 수집기가 함께 적는다')
  assert.deepEqual(st.appends[0].body.values[0].slice(1), ['tester@example.com', 'notes/tag-colors', 'approve', 'doc=design'])
  // 함께 승인될 문서 모두 「처리 중」
  assert.deepEqual(await box.locator('li').evaluateAll((n) => n.map((x) => [x.dataset.state, x.querySelector('.appr-st').textContent])),
    [['pending', PENDING_TEXT], ['pending', PENDING_TEXT], ['pending', PENDING_TEXT]])
  assert.equal(await box.locator('li button').count(), 0, '처리 중에는 단추가 없다')
  assert.equal(await page.locator('.kc[data-key="notes/tag-colors"] .appr').textContent(), 'proposal … PO → spec … 비즈니스 → design … 아키텍트')
  // 수집기: 앞 문서부터 세 줄(같은 시각 · 이름) · 처리 결과 · 다음 회차 「구현 중」
  const at = kstIso(NOW + 30000)
  const ev = st.book['받은 사건']; let r = ev[ev.length - 1]
  r[5] = at; r[6] = '승인 — design(아키텍트) · 앞 문서 proposal · spec 함께 · 계획 승인 끝 — 구현 시작'
  row[4] = '구현 중'; row[25] = ['proposal · ' + at + ' · PO · 하윤', 'spec · ' + at + ' · 비즈니스 · 하윤', 'design · ' + at + ' · 아키텍트 · 하윤'].join('\n')
  await page.clock.fastForward(61000)
  await page.locator('.kb-col[data-stage="구현 중"] .kc[data-key="notes/tag-colors"]').waitFor()
  await page.waitForFunction(() => (document.querySelector('#drawer .appr-box .appr-lead') || {}).dataset?.plan === 'done')
  assert.deepEqual(await box.locator('li').evaluateAll((n) => n.map((x) => x.dataset.state)), ['done', 'done', 'done'])
  assert.equal(await page.locator('.kc[data-key="notes/tag-colors"] .appr').textContent(), 'proposal ✓ PO → spec ✓ 비즈니스 → design ✓ 아키텍트')
  assert.match(await page.locator('#drawer .acts .ev-list li[data-ev-kind="approve"]').first().textContent(), /승인 — design\(아키텍트\) · 앞 문서 proposal · spec 함께 · 계획 승인 끝 — 구현 시작/)
  await page.keyboard.press('Escape')
  // 거절 걸린 spec(작업자가 고치는 중) — design 을 승인하면 spec 도 함께 승인돼 거절이 풀린다
  await page.locator('.kc[data-key="book/release-notes"]').click()
  box = page.locator('#drawer .appr-box')
  await box.locator('li[data-doc="spec"][data-state="rejected"]').waitFor()
  assert.deepEqual(await box.locator('[data-appr-act]').evaluateAll((n) => n.map((b) => [b.dataset.apprAct, b.disabled, b.dataset.with || ''])), [['spec', false, ''], ['design', false, 'spec']])
  assert.equal(await box.locator('li[data-doc="design"] [data-why="with"]').textContent(), '앞 문서 spec 도 함께 승인돼요')
  await box.locator('[data-appr-act="design"]').click()
  await cf.waitFor()
  assert.equal(await cf.locator('h4').textContent(), 'design 승인 — 아키텍트 · 앞 문서 spec 함께')
  await cf.locator('[data-confirm="ok"]').click()
  await page.waitForFunction(() => /「승인 — design · 앞 문서 spec 함께」 보냈어요/.test((document.querySelector('#drawer .appr-box .act-msg') || {}).textContent || ''))
  assert.deepEqual(st.appends[1].body.values[0].slice(2), ['book/release-notes', 'approve', 'doc=design'])
  assert.deepEqual(await box.locator('li').evaluateAll((n) => n.map((x) => x.dataset.state)), ['done', 'pending', 'pending'])
  r = ev[ev.length - 1]
  r[5] = kstIso(NOW + 90000); r[6] = '승인 — design(아키텍트) · 앞 문서 spec 함께 · 계획 승인 끝 — 구현 시작'
  const rn = st.book['변경'].find((x) => x[0] === 'book/release-notes')
  rn[4] = '구현 중'; rn[25] += '\nspec · ' + r[5] + ' · 비즈니스 · 하윤\ndesign · ' + r[5] + ' · 아키텍트 · 하윤'; rn[26] = ''
  await page.clock.fastForward(61000)
  await page.locator('.kb-col[data-stage="구현 중"] .kc[data-key="book/release-notes"]').waitFor()
  await page.waitForFunction(() => (document.querySelector('#drawer .appr-box li[data-doc="spec"]') || {}).dataset?.state === 'done')
  assert.equal(await box.locator('.appr-rej').count(), 0, '거절이 풀림')
  assert.equal(await page.locator('.kc[data-key="book/release-notes"] .pill.rej').count(), 0)
  assert.equal(await page.locator('.kc[data-key="book/release-notes"] .appr').textContent(), 'proposal ✓ PO → spec ✓ 비즈니스 → design ✓ 아키텍트')
  await ctx.close()
})

await check('(v1.7) 누적 승인 — 앞 문서 역할이 없으면 닫고 까닭 · 앞 문서가 없으면 닫고 까닭 · 휴대폰 390(어두운 화면)에서 넘치지 않음', async () => {
  {
    // 도현(아키텍트만) — 아무것도 승인 안 된 계획 검토 change 의 design: 앞 문서 proposal(PO) · spec(비즈니스) 역할이 없어 닫힘
    const book = freshBook()
    freshPlan(book, 'notes/tag-colors')
    const { ctx, page, st } = await newPage('approve-cumulative-arch', {}, { book, who: { email: 'architect@example.com', hd: 'example.com', name: '아키텍트 시험', email_verified: true } })
    await signIn(page)
    await boardReady(page)
    await page.locator('.kc[data-key="notes/tag-colors"]').click()
    const box = page.locator('#drawer .appr-box')
    await box.waitFor()
    assert.deepEqual(await box.locator('[data-appr-act]').evaluateAll((n) => n.map((b) => [b.dataset.apprAct, b.disabled, b.title])),
      [['design', true, '앞 문서 proposal(PO) · spec(비즈니스) 승인이 먼저 — 그 역할이 없어요']])
    assert.equal(await box.locator('li[data-doc="design"] [data-why="prev-role"]').textContent(), '앞 문서 proposal(PO) · spec(비즈니스) 승인이 먼저 — 그 역할이 없어요')
    assert.deepEqual(await box.locator('[data-why="role"]').allTextContents(), ['PO 만', 'PO 또는 UI/UX 만'])
    assert.equal(await box.locator('li[data-doc="spec"] .appr-st').textContent(), '승인 전 — 지금 차례는 proposal')
    await box.locator('[data-appr-act="design"]').click({ force: true })
    await page.waitForTimeout(150)
    assert.equal(await page.locator('.cf-box').count(), 0, '닫힌 단추는 창을 열지 않는다')
    assert.equal(st.appends.length, 0)
    await ctx.close()
  }
  {
    // 세 역할 — spec 이 아직 없는 계획 검토 change: design 은 닫힘(앞 문서 spec 이 없음), proposal 은 열림
    const book = allRoles(freshBook())
    const row = freshPlan(book, 'notes/tag-colors')
    row[14] = 'proposal · design · tasks'
    const { ctx, page } = await newPage('approve-cumulative-missing', {}, { book })
    await signIn(page)
    await boardReady(page)
    await page.locator('.kc[data-key="notes/tag-colors"]').click()
    const box = page.locator('#drawer .appr-box')
    await box.waitFor()
    assert.deepEqual(await box.locator('li').evaluateAll((n) => n.map((x) => [x.dataset.doc, x.dataset.state])), [['proposal', 'todo'], ['spec', 'missing'], ['design', 'later']])
    assert.deepEqual(await box.locator('[data-appr-act]').evaluateAll((n) => n.map((b) => [b.dataset.apprAct, b.disabled, b.title])),
      [['proposal', false, ''], ['design', true, '앞 문서 spec 이 아직 없어요 — 작업자가 쓰면 열려요']])
    assert.equal(await box.locator('li[data-doc="design"] [data-why="prev-missing"]').textContent(), '앞 문서 spec 이 아직 없어요 — 작업자가 쓰면 열려요')
    await ctx.close()
  }
  {
    // 휴대폰 390 · 어두운 화면 — 안내 글이 줄을 바꿔 들어가고 단추 · 확인 창이 화면 안
    const book = allRoles(freshBook())
    freshPlan(book, 'notes/tag-colors')
    const { ctx, page } = await newPage('approve-cumulative-phone', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: 'dark' }, { book })
    await signIn(page)
    await boardReady(page)
    await page.locator('.kc[data-key="notes/tag-colors"]').tap()
    const box = page.locator('#drawer .appr-box')
    await box.waitFor()
    await page.locator('#drawer .tab').first().waitFor()
    assert.deepEqual(await box.locator('[data-why="with"]').allTextContents(), ['앞 문서 proposal 도 함께 승인돼요', '앞 문서 proposal · spec 도 함께 승인돼요'])
    await page.waitForTimeout(300)
    await scrollAppr(page)
    await noOverflow(page, 'approve-cumulative-phone')
    assert.equal(await page.locator('#drawerBody').evaluate((n) => n.scrollWidth - n.clientWidth), 0, '자세히 보기 안도 옆으로 넘치지 않음')
    const rights = await box.locator('li, li button, [data-why="with"]').evaluateAll((n) => n.map((x) => Math.round(x.getBoundingClientRect().right)))
    assert.ok(rights.every((x) => x <= 390), '줄 · 단추 · 안내 글이 화면 안 ' + rights.join(','))
    await shot(page, 'phone-approve-cumulative-dark.png')
    await box.locator('[data-appr-act="design"]').tap()
    const cf = page.locator('.cf-box')
    await cf.waitFor()
    const w = await cf.evaluate((n) => n.getBoundingClientRect().right)
    assert.ok(w <= 390, '확인 창은 화면 안 ' + w)
    await noOverflow(page, 'approve-cumulative-phone-dialog')
    await page.waitForTimeout(400) // (누른 자리 강조가 사라진 뒤에 찍는다)
    await shot(page, 'phone-approve-cumulative-confirm-dark.png')
    await ctx.close()
  }
})

await check('(v1.7 호환) 약속 v1.6 시트 — 옛 수집기는 차례인 문서만 받으니 뒤 문서는 닫고 「차례가 아니에요」 · 보낸 뒤 문서 승인으로 앞 문서를 처리 중으로 보이지 않음', async () => {
  const book = toSheet(example(NOW), { contract: '1.6' })
  delete book['역할'] // 모든 역할 — 그래도 v1.6 수집기에는 차례대로
  const { ctx, page, st } = await newPage('compat-v16', {}, { book })
  await signIn(page)
  await boardReady(page)
  await page.locator('.kc[data-key="notes/tag-colors"]').click()
  const box = page.locator('#drawer .appr-box')
  await box.waitFor()
  assert.match(await box.locator('.appr-lead').textContent(), /차례로 하나씩 승인해요/)
  assert.deepEqual(await box.locator('li').evaluateAll((n) => n.map((x) => [x.dataset.doc, x.dataset.state])), [['proposal', 'done'], ['spec', 'todo'], ['design', 'locked']])
  assert.deepEqual(await box.locator('[data-appr-act]').evaluateAll((n) => n.map((b) => [b.dataset.apprAct, b.disabled, b.title])),
    [['spec', false, ''], ['design', true, 'spec 승인 뒤에 열려요']])
  assert.deepEqual(await box.locator('[data-appr-rej]').evaluateAll((n) => n.map((b) => [b.dataset.apprRej, b.disabled])), [['spec', false], ['design', true]])
  assert.equal(await box.locator('li[data-doc="design"] [data-why="order"]').textContent(), '차례가 아니에요 — spec 승인 뒤에 열려요')
  assert.equal(await box.locator('[data-why="with"]').count(), 0)
  await box.locator('[data-appr-act="design"]').click({ force: true })
  await page.waitForTimeout(150)
  assert.equal(await page.locator('.cf-box').count(), 0, '닫힌 단추는 창을 열지 않는다')
  assert.equal(await page.locator('.kc[data-key="notes/tag-colors"] .appr-i[data-doc="design"]').getAttribute('data-state'), 'locked')
  // 다른 곳에서 보낸 design 승인(옛 수집기는 「거절: 아직 차례가 아님」으로 닫을 것) — spec 은 처리 중으로 보이지 않는다
  st.book['받은 사건'].push([kstIso(NOW + 20000), 'architect@example.com', 'notes/tag-colors', 'approve', 'doc=design', '', ''])
  await page.clock.fastForward(61000)
  await page.waitForFunction(() => (document.querySelector('#drawer .appr-box li[data-doc="design"]') || {}).dataset?.state === 'pending')
  assert.deepEqual(await box.locator('li').evaluateAll((n) => n.map((x) => x.dataset.state)), ['done', 'todo', 'pending'])
  await ctx.close()
})

await check('(v1.5 호환) 약속 v1.4 시트 — 「작업 중」은 구현 중 열, 「계획 검토」는 차례 문서의 검토 열, 거절 단추는 닫고 까닭', async () => {
  const book = toSheet(example(NOW), { contract: '1.4' })
  const head = book['변경'][0]
  book['변경'] = book['변경'].map((x) => x.slice(0, 26)) // v1.4 에는 「거절」 칸이 없다
  assert.equal(head[26], '거절')
  const set = (k, v) => { book['변경'].find((x) => x[0] === k)[4] = v }
  ;['notes/offline-sync', 'notes/share-link-expiry', 'notes/keyboard-shortcuts', 'notes/print-margins', 'book/glossary'].forEach((k) => set(k, '작업 중'))
  ;['notes/tag-colors', 'notes/note-tables', 'book/release-notes'].forEach((k) => set(k, '계획 검토'))
  const { ctx, page } = await newPage('compat-v14', {}, { book })
  await signIn(page)
  await boardReady(page)
  const cols = await page.$$eval('.kb-col', (n) => n.map((c) => [c.getAttribute('data-stage'), c.querySelectorAll('.kc').length]))
  assert.deepEqual(cols.filter((c) => c[1]).map((c) => c.join(' ')), ['접수 4', 'spec 검토 2', 'design 검토 1', '구현 중 5', '검수 대기 2', '판단 보류 1', '병합 실패 2', '스펙 반영 대기 1', '종료 1', '버림 2'])
  assert.ok(await page.locator('#banner').isHidden(), '1.x 안의 판 차이는 알리지 않는다')
  assert.match(await page.locator('#footnote').textContent(), /약속 판 1\.4/)
  await page.locator('.kc[data-key="notes/tag-colors"]').click()
  const box = page.locator('#drawer .appr-box')
  await box.waitFor()
  assert.deepEqual(await box.locator('[data-appr-rej]').evaluateAll((n) => n.map((b) => [b.dataset.apprRej, b.disabled, b.title])), [['spec', true, '수집기가 약속 v1.5 가 되면 거절할 수 있어요']])
  assert.equal(await box.locator('[data-appr-act="spec"]').isDisabled(), false, '승인은 v1.4 수집기도 받는다')
  assert.equal(await box.locator('[data-why="contract"]').textContent(), '거절은 수집기가 약속 v1.5 가 된 뒤에 보낼 수 있어요(지금 시트의 약속 판 1.4).')
  await ctx.close()
})

await check('역할 없음 — 보기만(단추 없음 · 새 요청 닫힘 · 「역할 없음」), 「역할」 탭이 없으면 쓸 수 있는 사람 = 모든 역할', async () => {
  {
    const { ctx, page, st } = await newPage('no-role', {}, { who: { email: 'guest@example.com', hd: 'example.com', name: '손님', email_verified: true } })
    await signIn(page)
    await boardReady(page)
    assert.ok(await page.locator('#newReqBtn').isDisabled())
    assert.equal(await page.locator('#newReqBtn').getAttribute('data-why'), 'role')
    assert.match(await page.locator('#newReqBtn').getAttribute('title'), /역할이 있는 사람\(PO · UI\/UX · 아키텍트\)만/)
    await page.evaluate(() => window.__cb.openNew())
    assert.ok(await page.locator('#newDrawer').isHidden(), '손잡이로도 열리지 않는다')
    await page.locator('.kc[data-key="notes/add-trash-bin"]').click()
    await page.locator('#drawer .acts [data-role="none"]').waitFor()
    assert.match(await page.locator('#drawer .acts').textContent(), /역할 없음 — 검수 · 피드백 · 승인은 시트 「역할」 탭에 있는 사람/)
    assert.equal(await page.locator('#drawer .acts [data-act]').count(), 0)
    assert.equal(await page.locator('#drawer .appr-box [data-appr-act]').count(), 0)
    assert.deepEqual(await page.locator('#drawer .appr-box [data-why="role"]').allTextContents(), ['PO 또는 UI/UX 만', '아키텍트 만'])
    assert.equal(st.appends.length, 0)
    await page.locator('#drawer .tab').first().waitFor()
    await page.waitForTimeout(300)
    await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = b.querySelector('.appr-box').offsetTop - 120 })
    await shot(page, 'detail-no-role-1280.png')
    await ctx.close()
  }
  {
    const book = toSheet(example(NOW), { roles: false })
    const { ctx, page, st } = await newPage('no-roles-tab', {}, { book })
    await signIn(page)
    await boardReady(page)
    assert.equal(st.roleReads.length, 0, '탭이 없으면 읽지 않는다')
    assert.ok(!(await page.locator('#newReqBtn').isDisabled()))
    await page.locator('.kc[data-key="notes/tag-colors"]').click()
    await page.locator('#drawer .acts [data-act="accept"]').waitFor()
    assert.equal(await page.locator('#drawer .acts [data-why="role"]').count(), 0)
    assert.deepEqual(await page.locator('#drawer .appr-box [data-appr-act]').evaluateAll((n) => n.map((b) => b.dataset.apprAct)), ['spec', 'design'])
    await ctx.close()
  }
  {
    // 시트에 쓸 수 없는 사람: 새 요청도 닫힘(까닭 = 쓰기)
    const { ctx, page } = await newPage('no-write', {}, { canWrite: false })
    await signIn(page)
    await boardReady(page)
    await page.waitForFunction(() => document.getElementById('newReqBtn').dataset.why === 'write')
    assert.ok(await page.locator('#newReqBtn').isDisabled())
    await ctx.close()
  }
})

// 2g. (2026-12-06) 「병합 실패」 까닭 고르기 — 단위(화면의 window.__cb.fail 손잡이). 단계 이름은 그대로, 까닭만 고른다
await check('병합 실패 까닭 고르기(단위) — 충돌(mergeable · 시트 「· 충돌」) · CI 실패(ERROR 포함) · 둘 다 · 모름 · PR 없음 · 다른 단계 · 요약 칸 글', async () => {
  const { ctx, page } = await newPage('fail-unit')
  await page.goto(ORIGIN)
  await page.waitForFunction(() => window.__cb && window.__cb.fail)
  const r = await page.evaluate(() => {
    const F = window.__cb.fail
    const ch = (stage, pr) => ({ stage, pr: pr ? F.normPr(pr) : null })
    const cases = {
      conflictSnap: ch('병합 실패', { number: 1, state: 'OPEN', mergeable: 'CONFLICTING', ci: 'SUCCESS' }), // 스냅숏(미리 보기)
      conflictSheet: ch('병합 실패', { number: 2, state: 'OPEN · 충돌', ci: 'SUCCESS' }), // 시트 PR 상태 칸(sheet.py pr_state_text)
      ci: ch('병합 실패', { number: 3, state: 'OPEN', mergeable: 'MERGEABLE', ci: 'FAILURE' }),
      ciError: ch('병합 실패', { number: 4, state: 'OPEN', ci: 'ERROR' }),
      both: ch('병합 실패', { number: 5, state: 'OPEN · 충돌', ci: 'FAILURE' }),
      unknown: ch('병합 실패', { number: 6, state: 'OPEN', ci: 'PENDING' }),
      noPr: ch('병합 실패', null),
      spaced: ch(' 병합  실패 ', { number: 7, state: 'OPEN · 충돌' }),
      otherStage: ch('검수 대기', { number: 8, state: 'OPEN · 충돌', ci: 'FAILURE' }),
    }
    const out = {}
    for (const k of Object.keys(cases)) out[k] = [F.reasons(cases[k]), F.desc(cases[k])]
    out.sum = F.summary(Object.values(cases))
    out.sumNone = F.summary([cases.otherStage]).text
    out.sumConflict = F.summary([cases.conflictSnap, cases.conflictSheet]).text
    return out
  })
  const CONFLICT = 'main 이 앞서 나가 PR 과 충돌해요 — PR 브랜치에 main 을 합치면 풀려요'
  const CI = '필수 CI 가 실패했어요 — 고쳐서 다시 돌려야 해요'
  const FAIL = '열린 PR 이 충돌하거나 필수 CI 가 실패 — Accept 하면 풀린 뒤 이어서 병합'
  assert.deepEqual(r.conflictSnap, [['conflict'], CONFLICT])
  assert.deepEqual(r.conflictSheet, [['conflict'], CONFLICT])
  assert.deepEqual(r.ci, [['ci'], CI])
  assert.deepEqual(r.ciError, [['ci'], CI])
  assert.deepEqual(r.both, [['conflict', 'ci'], 'main 과 충돌하고 필수 CI 도 실패했어요 — main 을 합치고 CI 를 고쳐야 해요'])
  assert.deepEqual(r.unknown, [[], FAIL], '까닭을 모르면 지금처럼 단계 뜻')
  assert.deepEqual(r.noPr, [[], FAIL])
  assert.deepEqual(r.spaced, [['conflict'], CONFLICT], '단계 이름의 빈칸은 무시')
  assert.deepEqual(r.otherStage[0], [], '병합 실패가 아니면 까닭을 붙이지 않는다')
  assert.match(r.otherStage[1], /^열린 PR\(초안 아님\)/)
  assert.deepEqual(r.sum, { total: 8, conflict: 4, ci: 3, unknown: 2, text: '충돌 4 · CI 실패 3 · 까닭 모름 2' })
  assert.equal(r.sumNone, '충돌 · 필수 CI 실패', '병합 실패가 없으면 단계 뜻 그대로')
  assert.equal(r.sumConflict, '충돌 2', '0 인 쪽은 뺀다')
  await ctx.close()
})

// 2g-1. (2026-12-18) 원래 깨진 검사 — 수집기가 main 에서도 실패하는 검사를 빼고 본 CI. 시트 칸은 「SUCCESS · main 에서도 깨진 검사 2개 건너뜀」
await check('CI 원래 깨진 검사 건너뜀(단위) — 시트 칸 앞 낱말로 상태 · 뒤는 알림 글 · 스냅숏 ciSkipped · 병합 실패 까닭이 아님', async () => {
  const { ctx, page } = await newPage('ci-skip-unit')
  await page.goto(ORIGIN)
  await page.waitForFunction(() => window.__cb && window.__cb.fail && window.__cb.fail.ciText)
  const r = await page.evaluate(() => {
    const F = window.__cb.fail
    const pr = (x) => F.normPr(Object.assign({ number: 9, state: 'OPEN' }, x))
    const sheetOk = pr({ ci: 'SUCCESS · main 에서도 깨진 검사 2개 건너뜀' })
    const sheetWait = pr({ ci: 'PENDING · main 에서도 깨진 검사 1개 건너뜀' })
    const snap = pr({ ci: 'SUCCESS', ciSkipped: ['IaC · Dockerfile / Kubernetes', 'SCA · npm dependencies'], ciBase: 'main' })
    const plain = pr({ ci: 'FAILURE' })
    const none = pr({ ci: '' })
    return {
      sheetOk: [sheetOk.ci, sheetOk.ciNote, F.ciText(sheetOk)],
      sheetWait: [sheetWait.ci, sheetWait.ciNote, F.ciText(sheetWait)],
      snap: [snap.ci, snap.ciNote],
      plain: [plain.ci, plain.ciNote, F.ciText(plain)],
      none: [none.ci, none.ciNote, F.ciText(none)],
      reasons: F.reasons({ stage: '병합 실패', pr: sheetOk }),
    }
  })
  assert.deepEqual(r.sheetOk, ['SUCCESS', 'main 에서도 깨진 검사 2개 건너뜀', 'CI 통과 · main 에서도 깨진 검사 2개 건너뜀'])
  assert.deepEqual(r.sheetWait, ['PENDING', 'main 에서도 깨진 검사 1개 건너뜀', 'CI 도는 중 · main 에서도 깨진 검사 1개 건너뜀'])
  assert.deepEqual(r.snap, ['SUCCESS', 'main 에서도 깨진 검사 2개 건너뜀'])
  assert.deepEqual(r.plain, ['FAILURE', '', 'CI 실패'], '건너뛴 것이 없으면 예전 그대로')
  assert.deepEqual(r.none, ['', '', 'CI 없음'])
  assert.deepEqual(r.reasons, [], '건너뛴 CI 는 병합 실패 까닭(CI 실패)이 아니다')
  await ctx.close()
})

// 2h. (2026-12-06) 「병합 실패」 까닭 — 화면 1280 · 390: 요약 칸 · 보드 카드 · 목록 칩 · 자세히 보기 설명(예시: 충돌 하나 · CI 실패 하나)
await check('병합 실패 까닭 — 요약 칸 「충돌 1 · CI 실패 1」 · 보드 카드 한 줄 · 목록 · 자세히 보기의 단계 칩과 설명, 둘 다 · 모름, 휴대폰 390 에서 넘치지 않음', async () => {
  const CONFLICT = '충돌 — main 합치기 필요'
  {
    const { ctx, page } = await newPage('fail-1280')
    await signIn(page)
    await boardReady(page)
    assert.equal(await page.locator('.kpi[data-kpi="fail"] .kpi-sub').textContent(), '충돌 1 · CI 실패 1')
    const col = page.locator('.kb-col[data-stage="병합 실패"]')
    assert.deepEqual(await col.locator('.kc').evaluateAll((n) => n.map((x) => { const w = x.querySelector('.kc-why'); return [x.dataset.key, w && w.textContent, w && w.dataset.fail] })),
      [['notes/search-index-rebuild', CONFLICT, 'conflict'], ['notes/attachment-size-limit', 'CI 실패', 'ci']])
    assert.equal(await page.locator('.kc-why').count(), 2, '다른 단계 카드에는 까닭 줄이 없다')
    assert.equal(await col.locator('h2').textContent(), '병합 실패', '단계 이름은 그대로')
    // 자세히 보기: 단계 칩에 까닭 · 설명도 그 change 의 까닭으로
    const dr = page.locator('#drawer')
    await col.locator('.kc[data-key="notes/search-index-rebuild"]').click()
    const chip = dr.locator('.d-stage .chip-stage')
    await dr.locator('.d-stage .chip-stage[data-fail="conflict"]').waitFor()
    assert.equal(await chip.textContent(), '병합 실패·' + CONFLICT)
    assert.equal(await dr.locator('.d-stage-desc').textContent(), 'main 이 앞서 나가 PR 과 충돌해요 — PR 브랜치에 main 을 합치면 풀려요')
    await shot(page, 'fail-reason-detail-1280.png')
    await page.keyboard.press('Escape')
    await col.locator('.kc[data-key="notes/attachment-size-limit"]').click()
    await dr.locator('.d-stage .chip-stage[data-fail="ci"]').waitFor()
    assert.equal(await chip.textContent(), '병합 실패·CI 실패')
    assert.equal(await dr.locator('.d-stage-desc').textContent(), '필수 CI 가 실패했어요 — 고쳐서 다시 돌려야 해요')
    assert.equal(await dr.locator('[data-ci]').getAttribute('data-ci'), 'FAILURE')
    await page.keyboard.press('Escape')
    // 다른 단계의 칩 · 설명은 그대로
    await page.locator('.kc[data-key="notes/add-trash-bin"]').click()
    await dr.locator('.d-stage .chip-stage.st-review').waitFor()
    assert.equal(await chip.textContent(), '검수 대기')
    assert.equal(await chip.getAttribute('data-fail'), null)
    assert.match(await dr.locator('.d-stage-desc').textContent(), /^열린 PR\(초안 아님\)/)
    await page.keyboard.press('Escape')
    // 목록 보기: 단계 칩 옆 까닭
    await page.locator('#viewSeg [data-view="list"]').click()
    await page.locator('.lv-chip[data-stage="병합 실패"]').click()
    await page.waitForFunction(() => document.querySelectorAll('.lv-card').length === 2)
    assert.deepEqual(await page.$$eval('.lv-card .lv-top .chip-stage', (n) => n.map((x) => x.textContent)), ['병합 실패·' + CONFLICT, '병합 실패·CI 실패'])
    await noOverflow(page, 'fail-list-1280')
    await shot(page, 'fail-reason-list-1280.png')
    await page.locator('.lv-chip[data-stage=""]').click()
    await page.waitForFunction(() => document.querySelectorAll('.lv-card').length === 21)
    assert.equal(await page.locator('.lv-card .chip-why').count(), 2, '목록에서도 병합 실패에만')
    await ctx.close()
  }
  {
    // 둘 다(충돌 + CI 실패) · 까닭 모름(시트에 PR 상태 · CI 가 비었음 — 지금처럼 「병합 실패」만)
    const book = freshBook()
    const rowOf = (k) => book['변경'].find((x) => x[0] === k)
    rowOf('notes/search-index-rebuild')[13] = 'FAILURE'
    const u = rowOf('notes/attachment-size-limit'); u[12] = 'OPEN'; u[13] = ''
    const { ctx, page } = await newPage('fail-both', {}, { book })
    await signIn(page)
    await boardReady(page)
    assert.equal(await page.locator('.kpi[data-kpi="fail"] .kpi-sub').textContent(), '충돌 1 · CI 실패 1 · 까닭 모름 1')
    assert.equal(await page.locator('.kc[data-key="notes/search-index-rebuild"] .kc-why').textContent(), CONFLICT + ' · CI 실패')
    assert.equal(await page.locator('.kc[data-key="notes/attachment-size-limit"] .kc-why').count(), 0, '까닭을 모르면 카드에 줄이 없다')
    await page.locator('.kc[data-key="notes/search-index-rebuild"]').click()
    const dr = page.locator('#drawer')
    await dr.locator('.d-stage .chip-stage[data-fail="conflict ci"]').waitFor()
    assert.equal(await dr.locator('.d-stage .chip-stage').textContent(), '병합 실패·' + CONFLICT + ' · CI 실패')
    assert.equal(await dr.locator('.d-stage-desc').textContent(), 'main 과 충돌하고 필수 CI 도 실패했어요 — main 을 합치고 CI 를 고쳐야 해요')
    await shot(page, 'fail-reason-both-1280.png')
    await page.keyboard.press('Escape')
    await page.locator('.kc[data-key="notes/attachment-size-limit"]').click()
    await dr.locator('.d-stage .chip-stage.st-fail:not([data-fail])').waitFor()
    assert.equal(await dr.locator('.d-stage .chip-stage').textContent(), '병합 실패')
    assert.equal(await dr.locator('.d-stage-desc').textContent(), '열린 PR 이 충돌하거나 필수 CI 가 실패 — Accept 하면 풀린 뒤 이어서 병합')
    await ctx.close()
  }
  for (const scheme of ['light', 'dark']) {
    // 휴대폰 390: 카드 · 목록 칩 · 서랍의 까닭이 제 칸 안에(페이지도 넘치지 않음). 둘 다인 가장 긴 글로 본다
    const book = freshBook()
    book['변경'].find((x) => x[0] === 'notes/search-index-rebuild')[13] = 'FAILURE'
    const { ctx, page } = await newPage('fail-phone-' + scheme, { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: scheme }, { book })
    await signIn(page)
    await boardReady(page)
    await page.locator('#kbWrap').evaluate((n) => { n.scrollLeft = n.querySelector('.kb-col[data-stage="병합 실패"]').offsetLeft - 16 })
    await page.locator('.kb-col[data-stage="병합 실패"]').evaluate((n) => window.scrollTo(0, n.getBoundingClientRect().top + window.scrollY - 100))
    await noOverflow(page, 'fail-phone-board-' + scheme)
    const inCard = (sel, card) => page.$$eval(sel, (n, card) => n.map((x) => { const c = x.closest(card).getBoundingClientRect(), r = x.getBoundingClientRect(); return r.left >= c.left - 0.5 && r.right <= c.right + 0.5 }), card)
    assert.deepEqual(await inCard('.kc-why', '.kc'), [true, true], '카드 안')
    if (scheme === 'light') await shot(page, 'phone-fail-reason-board.png')
    await page.locator('.kc[data-key="notes/search-index-rebuild"]').tap()
    await page.locator('#drawer .d-stage .chip-stage[data-fail="conflict ci"]').waitFor()
    await page.locator('#drawer .tab').first().waitFor()
    await page.waitForTimeout(400) // (서랍이 미끄러져 들어오는 동안)
    assert.deepEqual(await inCard('#drawer .d-stage .chip-stage', '.d-stage'), [true], '서랍 안')
    assert.equal(await page.locator('#drawerBody').evaluate((b) => b.scrollWidth - b.clientWidth), 0, '서랍 안도 옆으로 넘치지 않음')
    if (scheme === 'light') await shot(page, 'phone-fail-reason-detail.png')
    await page.locator('#drawer .close').tap()
    await page.locator('#viewSeg [data-view="list"]').tap()
    await page.locator('.lv-chip[data-stage="병합 실패"]').tap()
    await page.waitForFunction(() => document.querySelectorAll('.lv-card').length === 2)
    assert.deepEqual(await inCard('.lv-card .chip-stage', '.lv-card'), [true, true], '목록 카드 안')
    await noOverflow(page, 'fail-phone-list-' + scheme)
    await page.locator('.lv-chips').evaluate((n) => window.scrollTo(0, n.getBoundingClientRect().top + window.scrollY - 60))
    await shot(page, `phone-fail-reason-list-${scheme}.png`)
    await ctx.close()
  }
})

// (v1.6) Accept 하면 운영에 나가는 것 — 수집기가 deploy.json 에서 읽은 항목(스냅숏 deploy · 시트 「반영」 칸)
const DEPLOY_TRASH = () => ({ items: [
  { kind: 'sql', target: 'db/migrations/078_trash_bin.sql', verify: 'db/checks/078_trash_bin_check.sql', phase: 'pre', state: 'todo', note: '' },
  { kind: 'k8s', target: 'example-org/notes-k8s#16', phase: 'post', state: 'todo', note: '' },
  { kind: 'homepage', target: 'publish/trash-bin', phase: 'post', state: 'todo', note: '' },
  { kind: 'check', target: 'deploy.yml', phase: 'post', state: 'todo', note: '' },
], error: null })
const DEPLOY_ERR = 'prod_sql[0].file 은 .sql 파일이어야 함(guide.md)'
const SQL_T = 'db/migrations/078_trash_bin.sql(확인 db/checks/078_trash_bin_check.sql)'
function deployBook(edit) {
  const ex = example(NOW)
  ex.snapshot.changes.find((c) => c.key === 'notes/add-trash-bin').deploy = DEPLOY_TRASH()
  ex.snapshot.changes.find((c) => c.key === 'book/onboarding-guide').deploy = { items: [], error: DEPLOY_ERR }
  if (edit) edit(ex)
  return toSheet(ex)
}
// 사진 전에 서랍이 다 들어올 때까지(끝이 있는 애니메이션만 — 읽는 중 표시 같은 무한 반복은 빼고)
const settle = (page) => page.evaluate(() => Promise.all(document.getAnimations().filter((a) => a.effect && a.effect.getComputedTiming().endTime !== Infinity).map((a) => a.finished.catch(() => {}))))
// 문서를 다 읽은 뒤(본문이 늘어나 자리가 밀리지 않게) 「Accept 하면 운영에 나가는 것」으로 내리고, 서랍이 멈출 때까지
async function toDeployBox(page) {
  await page.waitForFunction(() => !/문서를 읽는 중/.test(document.querySelector('#drawer').textContent))
  await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = b.querySelector('.deploy-box').offsetTop - 90 })
  await settle(page)
}
const deployRows = (box) => box.locator('li').evaluateAll((n) => n.map((x) => [x.dataset.deployKind, x.querySelector('.dp-target').textContent, x.querySelector('.dp-phase').textContent,
  x.dataset.deployState, (x.querySelector('.dp-note') || {}).textContent || '']))

await check('(v1.6) Accept 하면 운영에 나가는 것 — 시트 「반영」 칸 · 카드 「운영 반영 N」 · 자세히 보기 목록(병합 전 · 병합 뒤) · 확인 창에 나가는 것 · 걸음마다 상태 · 병합 뒤 실패(코드는 병합됨) · 꼴 틀림이면 Accept 닫힘 → 고치면 열림', async () => {
  const book = deployBook()
  const head = book['변경'][0], D = head.indexOf('반영')
  assert.equal(D, 27, '「반영」은 「거절」 다음(AB)')
  const rowOf = (k) => book['변경'].find((r) => r[0] === k)
  assert.equal(rowOf('notes/add-trash-bin')[D], ['운영 SQL · ' + SQL_T + ' · 병합 전 · 할 일', 'k8s PR · example-org/notes-k8s#16 · 병합 뒤 · 할 일',
    '홈페이지 · publish/trash-bin · 병합 뒤 · 할 일', '배포 확인 · deploy.yml · 병합 뒤 · 할 일'].join('\n'))
  assert.equal(rowOf('book/onboarding-guide')[D], '꼴 틀림 · ' + DEPLOY_ERR)
  assert.equal(rowOf('notes/offline-sync')[D], '')
  const { ctx, page, st } = await newPage('deploy', {}, { book })
  await signIn(page)
  await boardReady(page)
  const card = page.locator('.kc[data-key="notes/add-trash-bin"]')
  assert.equal(await card.locator('.pill.deploy').textContent(), '운영 반영 4')
  assert.equal(await card.locator('.pill.deploy').getAttribute('title'), 'Accept 하면 운영에 나가는 것 — 운영 SQL 078_trash_bin.sql · k8s PR example-org/notes-k8s#16 · 홈페이지 publish/trash-bin · 배포 확인 deploy.yml')
  assert.equal(await page.locator('.kc[data-key="book/onboarding-guide"] [data-deploy="error"]').textContent(), '반영 꼴 틀림')
  assert.equal(await page.locator('.kc [data-deploy]').count(), 2, '나갈 것이 없는 change 카드에는 없음')
  await noOverflow(page, 'deploy-board')
  await card.scrollIntoViewIfNeeded() // 검수 대기 열이 보이게(보드는 옆으로 민다)
  await shot(page, 'deploy-board-1280.png')
  // 자세히 보기: 차례대로 — 병합 전(운영 SQL) → 병합 뒤(k8s · 홈페이지 · 배포 확인), 모두 「할 일」
  await card.click()
  const dr = page.locator('#drawer'), box = dr.locator('.deploy-box'), acts = dr.locator('.acts')
  await box.waitFor()
  assert.deepEqual(await deployRows(box), [['sql', SQL_T, '병합 전', 'todo', ''], ['k8s', 'example-org/notes-k8s#16', '병합 뒤', 'todo', ''],
    ['homepage', 'publish/trash-bin', '병합 뒤', 'todo', ''], ['check', 'deploy.yml', '병합 뒤', 'todo', '']])
  assert.equal(await box.locator('[data-deploy-lead]').getAttribute('data-deploy-lead'), 'todo')
  assert.match(await box.locator('.deploy-lead').textContent(), /^Accept 가 곧 운영 반영 승인이에요/)
  assert.equal(await acts.locator('[data-act="accept"] .act-sub').textContent(), '검수 통과 → 병합 · 운영 반영 4가지')
  assert.ok(await acts.locator('[data-act="accept"]').isEnabled())
  await toDeployBox(page)
  await shot(page, 'deploy-detail-1280.png')
  // 확인 창: 나가는 것을 한 줄로(병합 전 표시) — 따로 묻지 않음
  await acts.locator('[data-act="accept"]').click()
  const cf = page.locator('.cf-box')
  await cf.waitFor()
  assert.equal(await cf.locator('h4').textContent(), 'Accept — 검수 통과 · 운영 반영')
  assert.equal(await cf.locator('[data-warn]').textContent(), 'Accept 하면 운영에 나가요 — (병합 전) 운영 SQL 078_trash_bin.sql' +
    ' · k8s PR example-org/notes-k8s#16 · 홈페이지 publish/trash-bin · 배포 확인 deploy.yml. 따로 묻지 않아요.')
  assert.equal(await cf.locator('[data-confirm="ok"]').textContent(), 'Accept · 운영 반영 보내기')
  await shot(page, 'deploy-confirm-1280.png')
  await cf.locator('[data-confirm="ok"]').click()
  await page.waitForFunction(() => /보냈어요/.test(document.querySelector('#drawer .act-msg').textContent))
  assert.deepEqual(st.appends[0].body.values[0].slice(1), ['tester@example.com', 'notes/add-trash-bin', 'accept', 'head=a1b2c3d4e5f60718293a4b5c6d7e8f9012345678'])
  // 수집기가 걸음마다 고쳐 씀: 운영 SQL 끝(병합 전) → 병합 → k8s PR 기다림
  const ev = st.book['받은 사건'], row = st.book['변경'].find((r) => r[0] === 'notes/add-trash-bin')
  const items = DEPLOY_TRASH().items
  Object.assign(items[0], { state: 'done', note: '적용 · 확인 끝' })
  Object.assign(items[1], { state: 'run', note: 'k8s PR #16 병합 기다림(CI)' })
  const RUN = '진행 중 — 병합됨 5e5e5e5 · k8s PR #16 병합 기다림(CI)'
  ev[ev.length - 1][5] = kstIso(NOW + 30000); ev[ev.length - 1][6] = RUN
  row[22] = 'accept: ' + RUN; row[D] = deployText({ items })
  await page.clock.fastForward(61000)
  await page.waitForFunction(() => document.querySelector('#drawer .deploy-list li[data-deploy-state="run"]'))
  assert.deepEqual((await deployRows(box)).map((r) => [r[3], r[4]]), [['done', '적용 · 확인 끝'], ['run', 'k8s PR #16 병합 기다림(CI)'], ['todo', ''], ['todo', '']])
  assert.equal(await box.locator('[data-deploy-lead]').getAttribute('data-deploy-lead'), 'run')
  assert.equal(await card.locator('.pill.ev').getAttribute('data-ev'), 'progress')
  assert.ok(await acts.locator('[data-act="accept"]').isDisabled(), '진행 중에는 Accept 닫힘')
  await toDeployBox(page)
  await shot(page, 'deploy-progress-1280.png')
  // 병합 뒤 실패: k8s PR CI 실패 → 멈춤 · 「코드는 병합됨」 · 남은 항목은 할 일
  Object.assign(items[1], { state: 'fail', note: '실패: k8s PR example-org/notes-k8s#16 — CI 실패' })
  const STOP = items[1].note + ' · 코드는 병합됨 5e5e5e5' // (항목 메모는 까닭만, 사건 결과에 「코드는 병합됨」)
  ev[ev.length - 1][5] = kstIso(NOW + 90000); ev[ev.length - 1][6] = STOP
  row[22] = 'accept: ' + STOP; row[D] = deployText({ items })
  await page.clock.fastForward(61000)
  await page.waitForFunction(() => document.querySelector('#drawer .deploy-list li[data-deploy-state="fail"]'))
  assert.equal(await box.locator('[data-deploy-lead]').getAttribute('data-deploy-lead'), 'fail')
  assert.equal(await box.locator('.deploy-lead').textContent(), '멈췄어요 — k8s PR example-org/notes-k8s#16 에서 실패했어요. 코드는 이미 병합됐어요 — 남은 항목은 손으로 마무리해야 해요.')
  assert.equal(await card.locator('.pill.ev').getAttribute('data-ev'), 'bad')
  await page.keyboard.press('Escape')
  // 꼴 틀림: 카드 · 자세히 보기에 까닭, Accept 는 닫고 까닭 → 작업자가 deploy.json 을 지우면(나갈 것 없음) 열림
  await page.locator('.kc[data-key="book/onboarding-guide"]').click()
  const err = dr.locator('.deploy-box [data-deploy="error"]')
  await err.waitFor()
  assert.equal(await err.textContent(), 'deploy.json 꼴이 틀려요 — ' + DEPLOY_ERR + '. 작업자가 고치기 전에는 Accept 를 보내도 수집기가 병합 전에 멈춰요.')
  assert.ok(await acts.locator('[data-act="accept"]').isDisabled())
  assert.equal(await acts.locator('[data-why="accept"]').textContent(), 'Accept — deploy.json 꼴이 틀려요(' + DEPLOY_ERR + ') — 작업자가 고치면 열려요.')
  await toDeployBox(page)
  await shot(page, 'deploy-error-1280.png')
  st.book['변경'].find((r) => r[0] === 'book/onboarding-guide')[D] = ''
  await page.clock.fastForward(61000)
  // (12-07) 아래를 읽는 중이고 이 화면에서 누른 것도 없으면 서랍은 그대로 · 띠로 알림 → 「다시 보기」 · Accept 단추 칸은 그 사이에도 새로 고침
  await page.locator('#drawerFresh').waitFor()
  assert.ok(await acts.locator('[data-act="accept"]').isEnabled(), '단추 칸은 다시 읽을 때 바로 열림')
  await page.locator('#drawerFreshBtn').click()
  await dr.locator('.deploy-box [data-deploy="none"]').waitFor()
  assert.match(await dr.locator('.deploy-box').textContent(), /^운영에 따로 나가는 것은 없어요 — Accept 하면 병합 · archive 만 해요/)
  assert.ok(await acts.locator('[data-act="accept"]').isEnabled())
  assert.equal(await acts.locator('[data-act="accept"] .act-sub').textContent(), '검수 통과 → 병합 · archive')
  await ctx.close()
})

await check('(v1.6) 운영 반영 — 병합 전 실패(운영 SQL)는 병합하지 않았다고 알리고 다시 Accept 를 열어 둠 · 끝나면 「모두 반영됐어요」 · 휴대폰 390(밝게 · 어둡게)에서 넘치지 않음', async () => {
  for (const scheme of ['light', 'dark']) {
    const SQLFAIL = '실패: 운영 SQL 078_trash_bin.sql — [ERROR] relation "notes_trash" already exists'
    const book = deployBook((ex) => {
      const c = ex.snapshot.changes.find((x) => x.key === 'notes/add-trash-bin')
      Object.assign(c.deploy.items[0], { state: 'fail', note: SQLFAIL })
      c.action = { kind: 'accept', step: 'stopped', result: SQLFAIL, at: kstIso(NOW - 120000) }
      ex.events.push([kstIso(NOW - 300000), ME.email, 'notes/add-trash-bin', 'accept', 'head=a1b2c3d4e5f60718293a4b5c6d7e8f9012345678', kstIso(NOW - 120000), SQLFAIL])
      // 다른 change 하나는 끝까지 반영됨(종료 — 카드에는 없고 자세히 보기에만)
      const t = ex.snapshot.changes.find((x) => x.key === 'notes/dark-theme-tokens')
      t.deploy = { items: [{ kind: 'sql', target: 'db/migrations/071_theme.sql', phase: 'pre', state: 'skip', note: '이미 적용함 2026-12-03T10:00:00+09:00' },
        { kind: 'homepage', target: 'publish/theme', phase: 'post', state: 'done', note: '홈페이지 abc1234' }], error: null }
    })
    const { ctx, page } = await newPage('deploy-phone-' + scheme, { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: scheme }, { book })
    await signIn(page)
    await boardReady(page)
    const card = page.locator('.kc[data-key="notes/add-trash-bin"]')
    assert.equal(await card.locator('.pill.ev').getAttribute('data-ev'), 'bad')
    assert.equal(await card.locator('.pill.deploy').textContent(), '운영 반영 4')
    await noOverflow(page, 'deploy-phone-board-' + scheme)
    await card.click() // (tap 은 탭 강조가 서랍 위에 남아 사진을 가린다)
    const dr = page.locator('#drawer'), box = dr.locator('.deploy-box'), acts = dr.locator('.acts')
    await box.waitFor()
    assert.deepEqual((await deployRows(box)).map((r) => [r[0], r[3], r[4]]), [['sql', 'fail', SQLFAIL], ['k8s', 'todo', ''], ['homepage', 'todo', ''], ['check', 'todo', '']])
    assert.equal(await box.locator('.deploy-lead').textContent(), '멈췄어요 — 운영 SQL 078_trash_bin.sql 에서 실패했어요. 병합 전이라 코드는 병합하지 않았어요. 고친 뒤 다시 Accept 하면 이미 적용한 운영 SQL 은 건너뛰어요.')
    assert.ok(await acts.locator('[data-act="accept"]').isEnabled(), '병합 전 실패 — 고친 뒤 다시 Accept')
    await noOverflow(page, 'deploy-phone-detail-' + scheme)
    const over = await box.evaluate((b) => [...b.querySelectorAll('li, li > *')].some((n) => n.getBoundingClientRect().right > b.getBoundingClientRect().right + 1))
    assert.ok(!over, '반영 목록이 칸 밖으로 넘치지 않음')
    await toDeployBox(page)
    await shot(page, `phone-deploy-fail-${scheme}.png`)
    if (scheme === 'light') {
      await page.keyboard.press('Escape')
      await page.locator('.kb-col[data-stage="종료"] .kc[data-key="notes/dark-theme-tokens"]').click()
      await box.waitFor()
      assert.equal(await box.locator('[data-deploy-lead]').getAttribute('data-deploy-lead'), 'done')
      assert.equal(await box.locator('.deploy-lead').textContent(), '모두 반영됐어요.')
      assert.deepEqual((await deployRows(box)).map((r) => [r[3], r[4]]), [['skip', '이미 적용함 2026-12-03T10:00:00+09:00'], ['done', '홈페이지 abc1234']])
      assert.equal(await page.locator('.kc[data-key="notes/dark-theme-tokens"] [data-deploy]').count(), 0, '끝난 change 카드에는 반영 표시 없음')
    }
    await ctx.close()
  }
})

// 3. 어두운 화면
await check('어두운 화면 — 보드 · 자세히 보기 · Mermaid 어두운 테마로 다시 그림', async () => {
  const { ctx, page } = await newPage('desktop-dark', { colorScheme: 'dark' })
  await signIn(page)
  await boardReady(page)
  await shot(page, 'board-1280-dark.png')
  await page.locator('.kc[data-key="notes/add-trash-bin"]').click()
  await page.locator('#drawer .tab', { hasText: 'design' }).click()
  await page.locator('#drawer .mmd[data-state="done"]').nth(1).waitFor({ timeout: 20000 })
  assert.equal(await page.locator('#drawer .mmd').first().getAttribute('data-theme'), 'dark')
  await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = b.querySelector('.docs').offsetTop - 60 })
  await shot(page, 'detail-design-1280-dark.png')
  // 기기의 밝기가 바뀌면(자동) 열린 그림을 밝은 테마로 다시
  await page.emulateMedia({ colorScheme: 'light' })
  await page.waitForFunction(() => [...document.querySelectorAll('#drawer .mmd')].every((n) => n.getAttribute('data-state') === 'done' && n.getAttribute('data-theme') === 'default'), null, { timeout: 20000 })
  await ctx.close()
})

// 4. 목록 보기
await check('목록 보기 — ?view=list · 단계 칩 · 찾기 · 저장소 · 정렬 · 그 자리에서 펼치기(문서 · 그림까지)', async () => {
  const { ctx, page } = await newPage('list-light')
  await signIn(page)
  await boardReady(page)
  await page.locator('#viewSeg [data-view="list"]').click()
  await page.locator('.lv-card').first().waitFor()
  assert.match(page.url(), /[?&]view=list/)
  assert.equal(await page.locator('.lv-card').count(), 21, 'change 16 · 새 요청 4 · 단순 작업 1')
  assert.equal(await page.locator('.lv-card[data-key]').first().getAttribute('data-key'), 'notes/offline-sync', '바뀐 때 최근 순')
  await page.locator('.lv-chip[data-stage="병합 실패"]').click()
  assert.equal(await page.locator('.lv-card').count(), 2)
  await page.locator('.lv-chip[data-stage="@dirty"]').click()
  assert.deepEqual(await page.$$eval('.lv-card', (n) => n.map((x) => x.dataset.key).sort()), ['book/onboarding-guide', 'notes/offline-sync', 'notes/tag-colors'])
  await page.locator('.lv-chip[data-stage=""]').click()
  await page.locator('#query').fill('PDF')
  await page.waitForFunction(() => document.querySelectorAll('.lv-card').length === 2) // change 하나 · 첨부 이름이 .pdf 인 새 요청 하나
  assert.equal(await page.locator('.lv-card[data-key]').getAttribute('data-key'), 'notes/export-pdf')
  await page.locator('#query').fill('')
  await page.selectOption('#repoSel', 'book')
  await page.waitForFunction(() => document.querySelectorAll('.lv-card').length === 5)
  assert.ok(!(await page.locator('#clearFilter').isHidden()))
  await page.locator('#clearFilter').click()
  await page.waitForFunction(() => document.querySelectorAll('.lv-card').length === 21)
  await page.selectOption('#lvSort', 'stage')
  assert.equal(await page.locator('.lv-card[data-key]').last().getAttribute('data-key'), 'book/old-faq-cleanup')
  await page.selectOption('#lvSort', 'changed')
  const card = page.locator('.lv-card[data-key="notes/add-trash-bin"]')
  await card.locator('.lv-toggle').click()
  await card.locator('.tab').first().waitFor()
  await card.locator('.tab', { hasText: 'design' }).click()
  await card.locator('.mmd[data-state="done"]').nth(1).waitFor({ timeout: 20000 })
  await card.scrollIntoViewIfNeeded()
  await page.evaluate(() => window.scrollTo(0, document.querySelector('.lv-card[data-key="notes/add-trash-bin"]').getBoundingClientRect().top + window.scrollY - 160))
  await shot(page, 'list-1280-light-open.png')
  // 다시 열어도 목록 보기
  await page.reload()
  await page.locator('.lv-card').first().waitFor()
  assert.ok(await page.locator('#boardView').isHidden())
  // 지표를 누르면 그 단계만 목록으로
  await page.goto(ORIGIN)
  await page.locator('.kpi[data-kpi="review"]').click()
  await page.locator('.lv-card').first().waitFor()
  assert.deepEqual(await page.$$eval('.lv-card', (n) => n.map((x) => x.dataset.key).sort()), ['book/onboarding-guide', 'notes/add-trash-bin'])
  await ctx.close()
})

// 5. 1분마다 다시 읽기
await check('1분마다 다시 읽기 — 새 change 가 보이고 「N분 전 수집」이 흐르며, 수집이 5분 넘게 멈추면 알림', async () => {
  const { ctx, page, st } = await newPage('refresh')
  await signIn(page)
  await boardReady(page)
  const g0 = st.gets
  // 수집기가 1분 뒤 새 change 하나를 더 썼다
  const next = toSheet(example(NOW + 60000))
  const row = next['변경'][1].slice()
  row[0] = 'notes/pin-notes'; row[2] = 'pin-notes'; row[3] = '노트를 위에 고정하기'; row[4] = '구현 중'; row[6] = kstIso(NOW + 50000)
  row[11] = ''; row[12] = ''; row[13] = ''; row[16] = ''
  next['변경'].push(row)
  next['정보'][1][1] = kstIso(NOW + 55000)
  st.book = next
  await page.clock.fastForward(61000)
  await page.locator('.kc[data-key="notes/pin-notes"]').waitFor()
  assert.equal(st.gets, g0 + 1, '한 번 더 읽음')
  assert.equal(await page.locator('.kb-col[data-stage="구현 중"] .kc').first().getAttribute('data-key'), 'notes/pin-notes')
  assert.match(await page.locator('#readAt').textContent(), /^방금 수집$/)
  // 시간이 흐르면 같은 데이터여도 「N분 전」이 바뀐다 · 바뀐 게 없으면 수집 시각은 10분마다만 바뀌므로 6분은 알리지 않는다
  await page.clock.fastForward(6 * 60000)
  await page.waitForFunction(() => /^6분 전 수집$/.test(document.getElementById('readAt').textContent))
  assert.ok(await page.locator('#banner').isHidden())
  // 15분이 넘으면 「작업 PC 가 조용함」
  await page.clock.fastForward(10 * 60000)
  await page.waitForFunction(() => !document.getElementById('banner').hidden)
  assert.match(await page.locator('#banner').textContent(), /작업 PC 가 조용해요 — 수집기가 1[56]분째 소식이 없어요\. 수집한 컴퓨터\(test-mac\)/)
  assert.ok(await page.locator('#readAt.stale').count())
  await shot(page, 'board-1280-stale.png')
  await ctx.close()
})

await check('띄워 둔 자세히 보기는 1분 다시 읽기에 다시 그리지 않음 — 읽던 자리 그대로 · 「새 내용이 있어요」 띠 · 「다시 보기」는 그 자리에서 새로 그림 · 휴대폰 390', async () => {
  for (const vp of [{ width: 1280, height: 800 }, { width: 390, height: 780 }]) {
    const { ctx, page, st } = await newPage('drawer-keep-' + vp.width, { viewport: vp })
    await signIn(page)
    await boardReady(page)
    await page.locator('.kc[data-key="notes/add-trash-bin"]').click()
    await page.locator('#drawer').waitFor()
    await page.locator('#drawerBody .docs .tab').first().waitFor()
    const body = page.locator('#drawerBody')
    await body.evaluate((b) => { b.scrollTop = Math.min(600, b.scrollHeight - b.clientHeight) })
    const top0 = await body.evaluate((b) => b.scrollTop)
    assert.ok(top0 > 100, '읽던 자리가 아래쪽 — ' + top0)
    assert.ok(await page.locator('#drawerFresh').isHidden())
    // 수집기가 1분 뒤 이 change 의 제목 · 바뀐 때를 고쳐 썼다
    const next = toSheet(example(NOW + 60000))
    const i = next['변경'].findIndex((r) => r[0] === 'notes/add-trash-bin')
    next['변경'][i][3] = '휴지통 — 지운 노트를 60일 동안 되살리기'
    next['변경'][i][6] = kstIso(NOW + 50000)
    next['정보'][1][1] = kstIso(NOW + 55000)
    st.book = next
    await page.clock.fastForward(61000)
    await page.locator('#drawerFresh').waitFor()
    assert.match(await page.locator('#drawerFreshText').textContent(), /새 내용이 있어요/)
    assert.equal(await body.evaluate((b) => b.scrollTop), top0, '다시 읽어도 읽던 자리 그대로')
    assert.match(await page.locator('#drawerTitle').textContent(), /30일/, '서랍은 그대로(다시 그리지 않음)')
    assert.match(await page.locator('.kc[data-key="notes/add-trash-bin"]').textContent(), /60일/, '뒤의 보드는 새로 고침')
    if (vp.width === 390) await shot(page, 'phone-drawer-fresh.png')
    await page.locator('#drawerFreshBtn').click()
    await page.waitForFunction(() => /60일/.test(document.getElementById('drawerTitle').textContent))
    assert.ok(await page.locator('#drawerFresh').isHidden())
    const top1 = await body.evaluate((b) => b.scrollTop)
    assert.ok(Math.abs(top1 - top0) <= 2, '다시 보기도 그 자리에서 — ' + top0 + ' → ' + top1)
    await noOverflow(page, 'drawer-keep-' + vp.width)
    await ctx.close()
  }
})

// 5a. 긴 열은 앞 12장 + 「N개 더 보기」
await check('긴 단계 열은 앞 12장만 보이고 「N개 더 보기」로 나머지', async () => {
  const book = freshBook()
  const base = book['변경'].find((r) => r[0] === 'notes/keyboard-shortcuts')
  for (let i = 0; i < 15; i++) { const r = base.slice(); r[0] = 'notes/extra-' + i; r[2] = 'extra-' + i; r[3] = '덧붙인 시험 change ' + i; book['변경'].push(r) }
  const { ctx, page } = await newPage('more', {}, { book })
  await signIn(page)
  await boardReady(page)
  const col = page.locator('.kb-col[data-stage="구현 중"]')
  assert.equal(await col.locator('.kc').count(), 12)
  assert.equal(await col.locator('.kb-more').textContent(), '7개 더 보기')
  await col.locator('.kb-more').click()
  assert.equal(await col.locator('.kc').count(), 19)
  assert.equal(await col.locator('.kb-more').count(), 0)
  await ctx.close()
})

// 5a-2. (2026-12-10) 세로 보기 — 보드 모양 가로 · 세로(사용자 12-10 Q-1210-02 「가로모드 세로모드 … 기억은 해야 되고 … 밑으로 스크롤 하면서
// 스테이터스를 보는 것」). 세로는 단계마다 한 줄(위 → 아래) · 줄 머리 이름 · 건수 · 설명 · 줄 안 카드는 옆으로 · 빈 단계는 얇게
const BOARD_COLS = [['접수', 5, '5'], ['proposal 검토', 1, '1'], ['spec 검토', 2, '2'], ['design 검토', 1, '1'], ['구현 중', 4, '4'], ['검수 대기', 2, '2'],
  ['판단 보류', 0, '0'], ['병합 실패', 2, '2'], ['스펙 반영 대기', 1, '1'], ['종료', 1, '1'], ['버림', 2, '2']]
const boardCols = (page) => page.$$eval('.kb-col', (n) => n.map((c) => [c.getAttribute('data-stage'), c.querySelectorAll('.kc').length, c.querySelector('.kb-count').textContent]))
const rowBoxes = (page) => page.$$eval('.kb-col', (n) => n.map((c) => {
  const r = c.getBoundingClientRect()
  return { stage: c.dataset.stage, top: r.top + scrollY, bottom: r.bottom + scrollY, left: r.left, width: r.width, height: r.height, empty: c.classList.contains('is-empty') }
}))
// 줄이 위에서 아래로 쌓였는지 — 앞 줄 아래에서 시작 · 왼쪽 끝이 같음 · 너비가 보드 폭
function assertStacked(rows, boardW, tag) {
  for (let i = 1; i < rows.length; i++) {
    assert.ok(rows[i].top >= rows[i - 1].bottom - 0.5, `${tag}: ${rows[i].stage} 줄은 ${rows[i - 1].stage} 줄 아래`)
    assert.ok(Math.abs(rows[i].left - rows[0].left) < 1, `${tag}: ${rows[i].stage} 줄 왼쪽 끝`)
  }
  for (const r of rows) assert.ok(Math.abs(r.width - boardW) < 1, `${tag}: ${r.stage} 줄 너비 ${r.width} = 보드 ${boardW}`)
}
const isRows = (page) => page.evaluate(() => document.body.classList.contains('layout-rows'))
await check('(2026-12-10) 세로 보기 — 가로 · 세로 전환 · 기억(다시 열어도 세로) · ?layout=rows · 단계 줄 순서 · 건수 · 빈 단계는 얇게 · 카드 열기 · 거르기(저장소 · 유형) · 목록에선 숨김', async () => {
  const { ctx, page } = await newPage('layout-rows')
  await signIn(page)
  await boardReady(page)
  // 기본은 가로(지금 모습)
  assert.ok(await page.locator('#layoutSeg').isVisible())
  assert.deepEqual(await page.locator('#layoutSeg button').evaluateAll((n) => n.map((b) => [b.dataset.layout, b.textContent.trim(), b.getAttribute('aria-checked')])),
    [['cols', '가로', 'true'], ['rows', '세로', 'false']])
  assert.equal(await isRows(page), false)
  const colsBox = await rowBoxes(page)
  assert.ok(colsBox[1].left > colsBox[0].left + 100, '가로: 단계 열이 옆으로')
  // 세로로
  await page.locator('#layoutSeg [data-layout="rows"]').click()
  assert.match(page.url(), /[?&]layout=rows/)
  assert.equal(await page.locator('#layoutSeg [data-layout="rows"]').getAttribute('aria-checked'), 'true')
  assert.equal(await page.locator('#layoutSeg [data-layout="cols"]').getAttribute('aria-checked'), 'false')
  assert.equal(await page.evaluate(() => localStorage.getItem('change-board-layout')), 'rows')
  assert.deepEqual(await boardCols(page), BOARD_COLS, '세로도 같은 단계 순서 · 건수')
  const bw = await page.locator('#board').evaluate((n) => n.getBoundingClientRect().width)
  assertStacked(await rowBoxes(page), bw, '1280')
  // 줄 머리: 이름 · 건수 옆에 설명, 카드는 그 아래 옆으로(카드 셋이 한 줄)
  const impl = page.locator('.kb-col[data-stage="구현 중"]')
  const hd = await impl.locator('.kb-head').boundingBox(), ds = await impl.locator('.kb-desc').boundingBox()
  assert.ok(ds.x >= hd.x + hd.width - 1, '설명은 이름 · 건수 옆')
  const cards = await impl.locator('.kc[data-key]').evaluateAll((n) => n.map((x) => { const r = x.getBoundingClientRect(); return [r.top, r.left] }))
  assert.equal(cards.length, 3)
  assert.ok(Math.abs(cards[0][0] - cards[2][0]) < 1 && cards[1][1] > cards[0][1] && cards[2][1] > cards[1][1], '카드 셋이 한 줄에 옆으로')
  assert.ok(cards[0][0] > hd.y + hd.height, '카드는 줄 머리 아래')
  assert.deepEqual(await impl.locator('.kc[data-key]').evaluateAll((n) => n.map((x) => x.dataset.key)), ['notes/offline-sync', 'notes/share-link-expiry', 'notes/keyboard-shortcuts'], '줄 안 순서도 바뀐 때 최근 먼저')
  assert.equal(await page.locator('#kbWrap').evaluate((n) => n.scrollWidth - n.clientWidth), 0, '세로는 보드를 옆으로 밀지 않음')
  await noOverflow(page, 'layout-rows-1280')
  await hideToast(page)
  await page.evaluate(() => window.scrollTo(0, document.getElementById('boardView').getBoundingClientRect().top + window.scrollY - 150))
  await shot(page, 'board-rows-1280-light.png')
  await shot(page, 'board-rows-1280-light-full.png', true)
  // 거르기(저장소)도 같게 — 빈 단계 줄은 얇게(「없음」), 카드 있는 줄은 그대로
  await page.selectOption('#repoSel', 'book')
  await page.waitForFunction(() => document.querySelectorAll('.kc').length === 5)
  const boxes = await rowBoxes(page)
  const empties = boxes.filter((r) => r.empty)
  assert.ok(empties.length >= 5, '빈 단계 ' + empties.length)
  for (const r of empties) assert.ok(r.height <= 40, `빈 단계 ${r.stage} 줄 높이 ${r.height}`)
  for (const r of boxes.filter((x) => !x.empty)) assert.ok(r.height > 80, `카드 있는 줄 ${r.stage} 높이 ${r.height}`)
  assert.equal(await page.locator('.kb-col.is-empty .kb-empty').first().textContent(), '없음')
  assert.equal(await page.locator('.kb-col.is-empty .kb-desc').first().isVisible(), false, '빈 단계는 설명을 숨김')
  await hideToast(page)
  await shot(page, 'board-rows-1280-filtered.png')
  await page.locator('#clearFilter').click()
  await page.waitForFunction(() => document.querySelectorAll('.kc').length === 21)
  // 카드 열기 — 자세히 보기 · 주소에 layout 그대로 · 닫으면 세로 그대로
  await page.locator('.kc[data-key="notes/add-trash-bin"]').click()
  await page.locator('#drawer .tab').first().waitFor()
  assert.match(page.url(), /layout=rows/)
  assert.match(page.url(), /open=notes%2Fadd-trash-bin/)
  await page.keyboard.press('Escape')
  await page.locator('#drawer').waitFor({ state: 'hidden' })
  assert.ok(await isRows(page))
  // 목록 보기에서는 단추를 숨기고 주소에서도 뺌 — 보드로 돌아오면 세로 그대로
  await page.locator('#viewSeg [data-view="list"]').click()
  await page.locator('.lv-card').first().waitFor()
  assert.ok(await page.locator('#layoutSeg').isHidden())
  assert.doesNotMatch(page.url(), /layout=/)
  await page.locator('#viewSeg [data-view="board"]').click()
  await boardReady(page)
  assert.match(page.url(), /layout=rows/)
  assert.equal(await page.locator('#layoutSeg [data-layout="rows"]').getAttribute('aria-checked'), 'true')
  // 기억: 주소 없이 다시 열어도 세로
  await page.goto(ORIGIN)
  await boardReady(page)
  assert.ok(await isRows(page), '다시 열어도 세로')
  assert.equal(await page.locator('#layoutSeg [data-layout="rows"]').getAttribute('aria-checked'), 'true')
  assertStacked(await rowBoxes(page), bw, 'reload')
  assert.deepEqual(await boardCols(page), BOARD_COLS)
  // 주소가 이긴다(?layout=cols) — 기억은 바꾸지 않음
  await page.goto(ORIGIN + '?layout=cols')
  await boardReady(page)
  assert.equal(await isRows(page), false)
  assert.equal(await page.evaluate(() => localStorage.getItem('change-board-layout')), 'rows')
  // 가로로 되돌리면 기억도 가로
  await page.locator('#layoutSeg [data-layout="rows"]').click()
  await page.locator('#layoutSeg [data-layout="cols"]').click()
  assert.doesNotMatch(page.url(), /layout=/)
  assert.equal(await page.evaluate(() => localStorage.getItem('change-board-layout')), 'cols')
  await page.goto(ORIGIN)
  await boardReady(page)
  assert.equal(await isRows(page), false)
  assert.deepEqual(await boardCols(page), BOARD_COLS)
  await ctx.close()
  // 유형 거르기(약속 1.13 시트) · ?layout=rows 로 바로 세로 — 가로와 같은 카드
  const t = await newPage('layout-rows-type', {}, { book: toSheet(statsExample(NOW), { contract: '1.13' }) }) // (STATS_EX 는 아래 통계 시험에서 정함)
  await signIn(t.page, ORIGIN + '?layout=rows')
  await boardReady(t.page)
  assert.ok(await isRows(t.page))
  await t.page.selectOption('#typeSel', '결함 수정')
  const want = statsExample(NOW).snapshot.changes.filter((c) => c.type === '결함 수정').map((c) => c.key).sort()
  assert.deepEqual((await t.page.locator('.kc').evaluateAll((n) => n.map((x) => x.getAttribute('data-key')))).sort(), want)
  await t.ctx.close()
})

for (const scheme of ['light', 'dark']) {
  await check(`(2026-12-10) 세로 보기 — 휴대폰 390(${scheme}): 줄은 위에서 아래로 · 카드는 그 줄 안에서만 옆으로 · 페이지는 옆으로 넘치지 않음 · 카드 누르면 자세히 보기 · 다시 열어도 세로`, async () => {
    const { ctx, page } = await newPage('rows-phone-' + scheme, { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: scheme })
    await signIn(page)
    await boardReady(page)
    // 단추는 보기 단추와 한 줄(휴대폰은 글자만)
    const vs = await page.locator('#viewSeg').boundingBox(), ls = await page.locator('#layoutSeg').boundingBox()
    assert.ok(Math.abs(vs.y - ls.y) < 2 && ls.x > vs.x, '보기 · 모양 단추가 한 줄')
    assert.ok(ls.x + ls.width <= 390, '모양 단추가 화면 안')
    await page.locator('#layoutSeg [data-layout="rows"]').tap()
    await page.waitForFunction(() => document.body.classList.contains('layout-rows'))
    await noOverflow(page, 'rows-phone-' + scheme)
    assert.deepEqual(await boardCols(page), BOARD_COLS)
    const bw = await page.locator('#board').evaluate((n) => n.getBoundingClientRect().width)
    assert.ok(bw <= 390 - 32 + 0.5, '보드 폭 ' + bw)
    assertStacked(await rowBoxes(page), bw, 'phone-' + scheme)
    // 카드가 여럿인 줄만 그 줄 안에서 옆으로 민다(다음 카드가 살짝 보임) · 하나면 줄 폭 그대로
    const strip = await page.locator('.kb-col[data-stage="구현 중"] .kb-cards').evaluate((n) => [n.scrollWidth, n.clientWidth])
    assert.ok(strip[0] > strip[1] * 2, '구현 중 줄은 옆으로 민다 ' + strip)
    const one = await page.locator('.kb-col[data-stage="proposal 검토"] .kb-cards').evaluate((n) => [n.scrollWidth, n.clientWidth])
    assert.equal(one[0], one[1], '카드 하나면 밀 것 없음')
    const peek = await page.locator('.kb-col[data-stage="구현 중"] .kc').nth(1).evaluate((n) => n.getBoundingClientRect().left)
    assert.ok(peek < 390 - 8, '다음 카드가 살짝 보임 ' + peek)
    await hideToast(page)
    await page.evaluate(() => window.scrollTo(0, document.getElementById('boardView').getBoundingClientRect().top + window.scrollY - 12))
    await shot(page, `phone-board-rows-${scheme}.png`)
    await shot(page, `phone-board-rows-${scheme}-full.png`, true)
    // 거르면 빈 단계 줄은 얇게(「없음」) — 휴대폰에서도 한 줄
    await page.selectOption('#repoSel', 'book')
    await page.waitForFunction(() => document.querySelectorAll('.kc').length === 5)
    const empt = (await rowBoxes(page)).filter((r) => r.empty)
    assert.ok(empt.length >= 5)
    for (const r of empt) assert.ok(r.height <= 40, `휴대폰 빈 단계 ${r.stage} 줄 높이 ${r.height}`)
    await noOverflow(page, 'rows-phone-filtered-' + scheme)
    await page.evaluate(() => window.scrollTo(0, document.getElementById('boardView').getBoundingClientRect().top + window.scrollY - 12))
    await shot(page, `phone-board-rows-filtered-${scheme}.png`)
    await page.locator('#clearFilter').tap()
    await page.waitForFunction(() => document.querySelectorAll('.kc').length === 21)
    // 카드 누르기(줄 안에서 밀려 있는 카드도)
    await page.locator('.kc[data-key="notes/add-trash-bin"]').tap()
    await page.locator('#drawer .tab').first().waitFor()
    assert.equal(Math.round(await page.locator('#drawer .drawer').evaluate((n) => n.getBoundingClientRect().width)), 390)
    await page.locator('#drawer .close').tap()
    await noOverflow(page, 'rows-phone-after-' + scheme)
    // 다시 열어도 세로
    await page.goto(ORIGIN)
    await boardReady(page)
    assert.ok(await isRows(page))
    await noOverflow(page, 'rows-phone-reload-' + scheme)
    await ctx.close()
  })
}

await check('(2026-12-10) 세로 보기 — 태블릿 820 · PC 1280 어두운 화면 · 긴 줄은 12장 + 「N개 더 보기」(줄 폭 가득)', async () => {
  const book = freshBook()
  const base = book['변경'].find((r) => r[0] === 'notes/keyboard-shortcuts')
  for (let i = 0; i < 15; i++) { const r = base.slice(); r[0] = 'notes/extra-' + i; r[2] = 'extra-' + i; r[3] = '덧붙인 시험 change ' + i; book['변경'].push(r) }
  const threeCards = freshBook()
  threeCards['질문'] = threeCards['질문'].filter((r) => r[3] !== '단순 작업')
  const tab = await newPage('rows-tablet', { viewport: { width: 820, height: 1180 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }, { book: threeCards })
  await signIn(tab.page, ORIGIN + '?layout=rows')
  await boardReady(tab.page)
  await noOverflow(tab.page, 'rows-tablet')
  const tw = await tab.page.locator('#board').evaluate((n) => n.getBoundingClientRect().width)
  assertStacked(await rowBoxes(tab.page), tw, 'tablet')
  const tops = await tab.page.locator('.kb-col[data-stage="구현 중"] .kc').evaluateAll((n) => n.map((x) => Math.round(x.getBoundingClientRect().top)))
  assert.equal(new Set(tops).size, 1, '태블릿: 구현 중 카드 셋이 한 줄')
  await hideToast(tab.page)
  await tab.page.evaluate(() => window.scrollTo(0, document.getElementById('boardView').getBoundingClientRect().top + window.scrollY - 12))
  await shot(tab.page, 'tablet-board-rows-light.png')
  await tab.ctx.close()
  const { ctx, page } = await newPage('rows-dark', { colorScheme: 'dark' }, { book })
  await signIn(page, ORIGIN + '?layout=rows')
  await boardReady(page)
  const row = page.locator('.kb-col[data-stage="구현 중"]')
  assert.equal(await row.locator('.kc').count(), 12)
  assert.equal(await row.locator('.kb-more').textContent(), '7개 더 보기')
  const rw = await row.locator('.kb-cards').evaluate((n) => n.getBoundingClientRect().width)
  assert.ok(Math.abs(await row.locator('.kb-more').evaluate((n) => n.getBoundingClientRect().width) - rw) < 1, '더 보기는 줄 폭 가득')
  await noOverflow(page, 'rows-dark')
  await hideToast(page)
  await page.evaluate(() => window.scrollTo(0, document.getElementById('boardView').getBoundingClientRect().top + window.scrollY - 150))
  await shot(page, 'board-rows-1280-dark.png')
  await row.locator('.kb-more').click()
  assert.equal(await row.locator('.kc').count(), 19)
  assert.equal(await row.locator('.kb-more').count(), 0)
  await ctx.close()
})

// 5b. 약속 판이 다르면 알린다
await check('시트의 약속 판이 이 화면과 다르면(2.x) 다시 빌드하라고 알림', async () => {
  const book = freshBook()
  book['정보'][7][1] = '2.0'
  const { ctx, page } = await newPage('contract', {}, { book })
  await signIn(page)
  await boardReady(page)
  assert.match(await page.locator('#banner').textContent(), /약속 판\(2\.0\)이 이 화면이 아는 판\(1\.x\)과 달라요/)
  await ctx.close()
})

// 6. 로그인 실패 · 시트 권한 없음
await check('로그인 실패 — 다른 도메인 계정은 돌려보냄 · 창 닫힘 · 거절 · 시트 권한 없음', async () => {
  {
    const { ctx, page, st } = await newPage('wrong-domain', {}, { who: { email: 'someone@example.com', name: '바깥 사람' } })
    await page.goto(ORIGIN)
    await page.locator('.cb-gate .cb-in').click()
    await page.waitForFunction(() => /example\.com 계정으로만/.test(document.querySelector('.cb-gate .cb-msg[role=status]').textContent))
    assert.ok(await page.locator('.cb-gate').isVisible())
    assert.equal(await page.evaluate(() => window.__revoked), 'tok-1', '받은 토큰은 돌려준다')
    assert.equal(st.gets, 0, '시트를 읽지 않는다')
    assert.deepEqual(await page.evaluate(() => [localStorage.getItem('cb-auth'), localStorage.getItem('cb-hint')]), [null, null], '돌려보낸 계정은 기억하지 않는다')
    await shot(page, 'gate-wrong-domain.png')
    await ctx.close()
  }
  {
    // 같은 메일 도메인이어도 Google 이 보증한 hd 가 없으면(개인 계정) 들어올 수 없다
    const { ctx, page, st } = await newPage('no-hd', {}, { who: { email: 'x@example.com', name: 'x' } })
    await page.goto(ORIGIN)
    await page.locator('.cb-gate .cb-in').click()
    await page.waitForFunction(() => /example\.com 계정으로만/.test(document.querySelector('.cb-gate .cb-msg[role=status]').textContent))
    assert.equal(st.gets, 0)
    await ctx.close()
  }
  for (const [mode, re] of [['popup_closed', /로그인하지 못했어요 — popup_closed/], ['denied', /로그인하지 못했어요 — access_denied/]]) {
    const { ctx, page } = await newPage(mode, {}, {}, `window.__gisMode = ${JSON.stringify(mode)}`)
    await page.goto(ORIGIN)
    await page.locator('.cb-gate .cb-in').click()
    await page.waitForFunction((r) => new RegExp(r).test(document.querySelector('.cb-gate .cb-msg[role=status]').textContent), re.source)
    await ctx.close()
  }
  {
    // (2026-12-19 V-1219-03) 권한 없음 — 빨간 띠 · 빈 보드 대신 안내 · 「권한 요청」(아래 따로 자세히)
    const { ctx, page } = await newPage('sheet-403', {}, { sheets403: true })
    await signIn(page)
    await page.locator('#accessView .access-card').waitFor()
    await page.waitForFunction(() => !document.body.classList.contains('is-loading'))
    assert.ok(await page.locator('#banner').isHidden(), '빨간 띠 없음')
    assert.ok(await page.locator('#boardView').isHidden(), '빈 보드 없음')
    await shot(page, 'board-no-access.png')
    await ctx.close()
  }
})

// 6a. (2026-12-19 V-1219-03) 시트 권한 없음 → 안내 · 「권한 요청」(Google 시트의 공식 「액세스 요청」 화면) · 다시 읽기 · 다른 계정 · 공유되면 저절로 보드
await check('(V-1219-03) 시트 권한 없음 — 빈 보드 대신 안내 · 「권한 요청」은 그 계정으로 Google 시트 주소(액세스 요청 화면)를 새 탭에 · 다시 읽기 · 공유되면 1분 안에 저절로 보드 · 404 · 다른 계정으로 · 쓰지 않음', async () => {
  const opened = []
  {
    const { ctx, page, st } = await newPage('access-denied', {}, { sheets403: true })
    // Google 시트 주소는 대역 — 권한 없는 계정에게 Google 이 보이는 「액세스 요청」 화면 흉내(주소만 확인)
    await ctx.route(/^https:\/\/docs\.google\.com\//, (r) => { opened.push(r.request().url()); r.fulfill({ contentType: 'text/html; charset=utf-8', body: '<title>액세스 권한 필요</title><h1>액세스 권한 필요</h1><button>액세스 요청</button>' }) })
    await signIn(page)
    const card = page.locator('#accessView .access-card')
    await card.waitFor()
    assert.equal(await card.getAttribute('data-access'), 'denied')
    assert.equal(await card.locator('h2').textContent(), '이 대시보드를 보려면 change 보드 시트를 볼 권한이 필요해요')
    assert.equal(await card.locator('[data-access-who]').textContent(), 'tester@example.com')
    assert.match(await card.locator('.access-lead').textContent(), /이 시트를 볼 권한이 없어요\(Google 이 「권한 없음」으로 답함\)/)
    assert.deepEqual(await card.locator('.access-steps li').allTextContents(), [
      '「권한 요청」을 누르면 Google 시트의 「액세스 요청」 화면이 새 탭으로 열려요.',
      '같은 계정인지 확인하고, 하고 싶은 말을 적어 「요청」을 누르면 Google 이 시트 주인에게 메일로 알려요.',
      '주인이 공유하면 이 화면이 1분 안에 저절로 보드로 바뀌어요. 바로 보려면 「다시 읽기」를 누르세요.'])
    assert.deepEqual(await card.locator('[data-access-act]').evaluateAll((n) => n.map((x) => [x.dataset.accessAct, x.textContent])),
      [['request', '권한 요청'], ['reload', '다시 읽기'], ['switch', '다른 계정으로 로그인']])
    const req = card.locator('[data-access-act="request"]')
    assert.equal(await req.getAttribute('href'), `https://docs.google.com/spreadsheets/d/${SHEET_ID}/edit?authuser=tester%40example.com`)
    assert.equal(await req.getAttribute('target'), '_blank')
    assert.equal(await req.getAttribute('rel'), 'noopener')
    // 보드 · 거르기 · 요약 · 칸 · 빨간 띠는 숨김, 머리(로그아웃 · 새로 읽기)는 그대로
    for (const sel of ['#boardView', '.filters', '#kpis', '#banner']) assert.ok(await page.locator(sel).isHidden(), sel + ' 숨김')
    assert.equal(await page.locator('#readAt').textContent(), '시트를 읽지 못했어요')
    await page.waitForFunction(() => !document.body.classList.contains('is-loading')) // (다시 읽는 중에는 흐리게 — 사진은 다 읽은 뒤)
    await noOverflow(page, 'access-denied')
    await shot(page, 'access-denied-1280-light.png')
    // 「권한 요청」 → 새 탭에 Google 시트 주소(그 계정)
    const [pop] = await Promise.all([page.waitForEvent('popup'), req.click()])
    await pop.waitForLoadState()
    assert.equal(pop.url(), `https://docs.google.com/spreadsheets/d/${SHEET_ID}/edit?authuser=tester%40example.com`)
    assert.equal(await pop.title(), '액세스 권한 필요')
    await pop.close()
    assert.deepEqual(opened, [`https://docs.google.com/spreadsheets/d/${SHEET_ID}/edit?authuser=tester%40example.com`])
    // 다시 읽기 — 아직 권한 없음이면 안내 그대로
    const gets0 = st.metas
    await card.locator('[data-access-act="reload"]').click()
    await page.waitForFunction((n) => true, gets0)
    await page.waitForTimeout(400)
    assert.ok(await page.locator('#accessView').isVisible())
    // 주인이 공유함 → 1분 읽기가 저절로 보드로(안내를 걷음)
    st.sheets403 = false
    await page.clock.fastForward(61000)
    await boardReady(page)
    assert.ok(await page.locator('#accessView').isHidden(), '공유되면 안내를 걷는다')
    assert.equal(await page.evaluate(() => document.body.classList.contains('no-access')), false)
    assert.ok(await page.locator('.filters').isVisible())
    // 다시 막히면(공유를 거둠) 다시 안내 — 보드 내용은 숨김
    st.sheets403 = true
    await page.locator('#refreshBtn').click()
    await page.locator('#accessView .access-card').waitFor()
    assert.ok(await page.locator('#boardView').isHidden())
    assert.equal(st.appends.length, 0, '시트에 쓰지 않는다')
    await ctx.close()
  }
  {
    // 404(없는 시트 · 주소가 바뀜 — 권한이 없을 때도 이렇게 답할 수 있음): 같은 안내, 「찾을 수 없음」 글
    const { ctx, page } = await newPage('access-404', {}, { sheets404: true })
    await signIn(page)
    const card = page.locator('#accessView .access-card')
    await card.waitFor()
    assert.equal(await card.getAttribute('data-access'), 'not-found')
    assert.match(await card.locator('.access-lead').textContent(), /「찾을 수 없음」으로 답함 — 볼 권한이 없거나 시트 주소가 바뀌었을 때예요/)
    assert.equal(await card.locator('[data-access-act="request"]').count(), 1)
    await ctx.close()
    // (이 시험이 일부러 만든 404 — 브라우저 콘솔의 「Failed to load resource … 404」 줄은 문제로 세지 않는다)
    for (let i = problems.length - 1; i >= 0; i--) if (/^\[access-404\] console: Failed to load resource: .*status of 404/.test(problems[i])) problems.splice(i, 1)
  }
  {
    // 다른 계정으로 로그인 → 로그아웃(토큰 · 계정 메일을 지움) → 로그인 문
    const { ctx, page } = await newPage('access-switch', {}, { sheets403: true })
    await signIn(page)
    await page.locator('#accessView [data-access-act="switch"]').click()
    await page.locator('.cb-gate .cb-in').waitFor()
    assert.equal(await page.evaluate(() => localStorage.getItem('cb-auth') || localStorage.getItem('cb-hint')), null)
    await ctx.close()
  }
  for (const [tag, ctxOpt] of [['390-light', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: 'light' }],
    ['390-dark', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: 'dark' }],
    ['1280-dark', { colorScheme: 'dark' }]]) {
    const { ctx, page } = await newPage('access-' + tag, ctxOpt, { sheets403: true })
    await signIn(page)
    await page.locator('#accessView .access-card').waitFor()
    await page.waitForFunction(() => !document.body.classList.contains('is-loading'))
    const fit = await page.evaluate(() => { const w = document.documentElement.clientWidth; return [...document.querySelectorAll('#accessView .access-card, #accessView .btn')].every((x) => { const r = x.getBoundingClientRect(); return r.left >= -0.5 && r.right <= w + 0.5 }) })
    assert.ok(fit, tag + ': 안내 · 단추가 화면 안에')
    await noOverflow(page, 'access-' + tag)
    await shot(page, 'access-denied-' + tag + '.png')
    await ctx.close()
  }
})

// 6b. (2026-12-12 Q-1212-02) 로그인 이어 가기 — 열 때마다 다시 로그인하지 않게
const SILENT = { prompt: 'none', login_hint: ME.email }
const expireToken = (page) => page.evaluate(() => { const a = JSON.parse(localStorage.getItem('cb-auth')); a.exp = Date.now() - 1000; localStorage.setItem('cb-auth', JSON.stringify(a)) })
await check('(Q-1212-02) 로그인 이어 가기 — 새 탭 · 새로 고침은 그대로 · 토큰이 끝나면 조용히(prompt none + login_hint) · 막히면 「계속하기」(계정 고르기 없이) · 저장은 토큰 · 계정 메일뿐', async () => {
  const { ctx, page, st } = await newPage('keep-signed-in')
  await signIn(page)
  await boardReady(page)
  assert.deepEqual(await page.evaluate(() => window.__gisReqs), [{ prompt: '' }], '처음은 계정 고르기(기억한 계정 없음)')
  // 저장: 한 시간짜리 토큰 · 끝나는 때 · 범위 · 누구 + 계정 메일. 탭 저장소(sessionStorage)에는 두지 않는다 · refresh token 없음
  const kept = await page.evaluate(() => ({ auth: JSON.parse(localStorage.getItem('cb-auth')), hint: localStorage.getItem('cb-hint'), sess: sessionStorage.getItem('cb-auth'),
    left: JSON.parse(localStorage.getItem('cb-auth')).exp - Date.now() }))
  assert.deepEqual(Object.keys(kept.auth).sort(), ['access_token', 'exp', 'me', 'scope'])
  assert.equal(kept.auth.access_token, 'tok-1')
  assert.deepEqual(kept.auth.me, { email: ME.email, name: ME.name })
  assert.ok(kept.left > 3500 * 1000 && kept.left <= 3600 * 1000, String(kept.left))
  assert.equal(kept.hint, ME.email)
  assert.equal(kept.sess, null)
  // 새 탭 — 로그인 문도 Google 요청도 없이 곧장 보드
  const p2 = await ctx.newPage()
  await p2.clock.install({ time: NOW + 5000 })
  await p2.goto(ORIGIN)
  await boardReady(p2)
  assert.equal(await p2.locator('.cb-gate').count(), 0, '새 탭에는 로그인 문이 없다')
  assert.equal(await p2.evaluate(() => window.__gisReqs || null), null, '새 탭은 Google 에 묻지 않는다')
  assert.equal(await p2.locator('.cb-who').getAttribute('title'), ME.email)
  await p2.close()
  // 새로 고침도 그대로
  await page.reload()
  await boardReady(page)
  assert.equal(await page.locator('.cb-gate').count(), 0)
  assert.equal(await page.evaluate(() => window.__gisReqs || null), null)

  // 한 시간이 지나 토큰이 끝남 → 열면 기억한 계정으로 조용히 다시 받아 곧장 보드(단추 · 계정 고르기 없음)
  await expireToken(page)
  await page.reload()
  await boardReady(page)
  assert.deepEqual(await page.evaluate(() => window.__gisReqs), [SILENT])
  assert.ok(await page.locator('.cb-gate').isHidden())
  assert.ok(await page.evaluate(() => JSON.parse(localStorage.getItem('cb-auth')).exp - Date.now() > 3500 * 1000), '새 토큰을 저장')

  // 조용히 못 함 ① 브라우저가 누르지 않은 팝업을 막음 → 「계속하기」 단추 · 팝업 허용 안내 · 토큰 없이는 시트를 읽지 않는다
  await expireToken(page)
  await page.addInitScript(() => { window.__gisSilent = 'popup_failed_to_open' })
  const gets0 = st.gets
  await page.reload()
  const gate = page.locator('.cb-gate')
  const btn = page.locator('.cb-gate .cb-in')
  await btn.waitFor()
  assert.equal(await btn.textContent(), '계속하기')
  assert.match(await gate.locator('.cb-sub').textContent(), /^tester@example\.com 계정으로 계속해요\./)
  await page.waitForFunction(() => /팝업을 허용하면 다음부터는 누르지 않아도 자동으로 연결돼요/.test(document.querySelector('.cb-gate .cb-msg[role=status]').textContent))
  assert.doesNotMatch(await page.locator('.cb-gate .cb-msg[role=status]').getAttribute('class'), /bad/, '빨간 오류가 아니다')
  assert.equal(st.gets, gets0, '토큰 없이는 시트를 읽지 않는다')
  await shot(page, 'gate-continue-1280.png')
  await btn.click()
  await gate.waitFor({ state: 'hidden' })
  await boardReady(page)
  assert.deepEqual(await page.evaluate(() => window.__gisReqs), [SILENT, { prompt: '', login_hint: ME.email }], '단추는 기억한 계정으로(계정 고르기 없이)')
  assert.ok(st.gets > gets0)

  // 조용히 못 함 ② Google 이 다시 물어야 함(로그아웃 · 동의 철회) → 단추
  await expireToken(page)
  await page.addInitScript(() => { window.__gisSilent = 'interaction_required' })
  await page.reload()
  await btn.waitFor()
  await page.waitForFunction(() => document.querySelector('.cb-gate .cb-msg[role=status]').textContent === '눌러서 계속하세요.')
  assert.deepEqual(await page.evaluate(() => window.__gisReqs), [SILENT])
  await ctx.close()

  // 옛 판(탭 저장소)에서 받은 토큰은 옮겨 와 그대로 쓴다 — 배포 직후 다시 로그인하지 않게
  {
    const { ctx, page } = await newPage('migrate', {}, {}, `if (!localStorage.getItem('cb-auth')) sessionStorage.setItem('cb-auth', JSON.stringify({ access_token: 'tok-1', exp: Date.now() + 1800000,
      scope: 'https://www.googleapis.com/auth/spreadsheets.readonly openid email profile', me: { email: ${JSON.stringify(ME.email)}, name: ${JSON.stringify(ME.name)} } }))`)
    await page.goto(ORIGIN)
    await boardReady(page)
    assert.equal(await page.locator('.cb-gate').count(), 0)
    assert.deepEqual(await page.evaluate(() => [JSON.parse(localStorage.getItem('cb-auth')).access_token, localStorage.getItem('cb-hint'), sessionStorage.getItem('cb-auth')]), ['tok-1', ME.email, null])
    await ctx.close()
  }
})

await check('(Q-1212-02) 열어 둔 탭 — 끝나기 10분 전부터 화면을 누르면 그 누름으로 조용히 새 토큰(실패하면 5분 쉼) · 로그아웃은 토큰 · 계정 메일을 지움', async () => {
  const { ctx, page, st } = await newPage('renew')
  await signIn(page)
  await boardReady(page)
  const h1 = page.locator('header.top h1')
  const reqs = () => page.evaluate(() => window.__gisReqs.length)
  const exp0 = await page.evaluate(() => JSON.parse(localStorage.getItem('cb-auth')).exp)
  // 45분: 아직 15분 남음 — 눌러도 묻지 않는다
  await page.clock.fastForward(45 * 60000)
  await h1.click()
  await page.waitForTimeout(150)
  assert.equal(await reqs(), 1)
  // 52분: 8분 남음 — 실패(Google 이 다시 물어야 함)하면 토큰이 남았으니 그대로, 5분 동안은 다시 묻지 않는다
  await page.clock.fastForward(7 * 60000)
  await page.evaluate(() => { window.__gisSilent = 'interaction_required' })
  await h1.click()
  await page.waitForFunction(() => window.__gisReqs.length === 2)
  await page.waitForTimeout(150)
  assert.ok(await page.locator('.cb-gate').count() === 0 || await page.locator('.cb-gate').isHidden(), '토큰이 남았으면 로그인 문 없음')
  await h1.click()
  await page.waitForTimeout(150)
  assert.equal(await reqs(), 2, '실패 뒤 5분은 누를 때마다 묻지 않는다')
  // 다시 되는 때: 5분 뒤 누르면 새 토큰
  await page.evaluate(() => { window.__gisSilent = 'ok' })
  await page.clock.fastForward(5 * 60000 + 1000)
  await h1.click()
  await page.waitForFunction(() => window.__gisReqs.length === 3)
  assert.deepEqual(await page.evaluate(() => window.__gisReqs[2]), SILENT)
  await page.waitForFunction((e) => JSON.parse(localStorage.getItem('cb-auth')).exp > e + 50 * 60000, exp0)
  // 처음 토큰이 끝난 뒤에도 로그인 문 없이 계속 읽는다
  const gets0 = st.gets
  await page.clock.fastForward(10 * 60000)
  await page.clock.fastForward(61000)
  await page.waitForTimeout(300)
  assert.ok(st.gets > gets0, '계속 읽음')
  assert.ok(await page.locator('.cb-gate').count() === 0 || await page.locator('.cb-gate').isHidden())
  // 로그아웃: 토큰을 돌려주고 둘 다 지움 → 다시 열면 처음처럼(조용히 묻지 않음)
  await page.locator('.cb-out').click()
  await page.locator('.cb-gate .cb-in').waitFor()
  assert.equal(await page.locator('.cb-gate .cb-in').textContent(), 'Google 계정으로 로그인')
  assert.deepEqual(await page.evaluate(() => [localStorage.getItem('cb-auth'), localStorage.getItem('cb-hint'), window.__gisReqs || null]), [null, null, null])
  await ctx.close()
})

// 7. 빈 상태
await check('빈 상태 — change 가 하나도 없으면 「열린 change 가 없어요」, 찾는 게 없으면 「찾는 change 가 없어요」', async () => {
  const book = freshBook()
  book['변경'] = [book['변경'][0]]
  book['정보'][5][1] = 0
  book['받은 사건'] = [book['받은 사건'][0]] // 새 요청 카드도 없게
  book['질문'] = book['질문'].filter((r) => r[3] !== '단순 작업') // 단순 작업 카드도
  const { ctx, page } = await newPage('empty', {}, { book })
  await signIn(page)
  await page.waitForFunction(() => /열린 change 가 없어요/.test(document.getElementById('board').textContent))
  assert.equal(await page.locator('.kpi[data-kpi="open"] .kpi-value').evaluate((n) => n.firstChild.textContent), '0')
  await shot(page, 'board-empty.png')
  await page.locator('#viewSeg [data-view="list"]').click()
  assert.match(await page.locator('#lvList').textContent(), /열린 change 가 없어요/)
  await ctx.close()
  const r = await newPage('no-match')
  await signIn(r.page)
  await boardReady(r.page)
  await r.page.locator('#query').fill('없는낱말')
  await r.page.waitForFunction(() => /찾는 change 가 없어요/.test(document.getElementById('board').textContent))
  await r.ctx.close()
})

// 8. Mermaid 못 읽음 · 그림 문법 틀림 · 문서 안 HTML 은 글자로
await check('Mermaid 를 못 읽으면 원문 · 그림 문법이 틀리면 원문 · 문서 안 HTML · javascript: 링크는 실행되지 않음', async () => {
  {
    const { ctx, page } = await newPage('no-mermaid', {}, { noMermaid: true })
    await signIn(page)
    await boardReady(page)
    await page.locator('.kc[data-key="notes/add-trash-bin"]').click()
    await page.locator('#drawer .tab', { hasText: 'design' }).click()
    await page.locator('#drawer .mmd[data-state="bad"]').nth(1).waitFor()
    assert.match(await page.locator('#drawer .mmd').first().textContent(), /그림 도구\(Mermaid\)를 불러오지 못했어요[\s\S]*classDiagram/)
    await ctx.close()
  }
  const book = freshBook()
  book['문서'].push(['notes/keyboard-shortcuts', 'design', [
    '# 위험한 글', '', '<img src=x onerror="window.__xss=1">', '<script>window.__xss=3</script>', '',
    '[눌러 보기](javascript:window.__xss=2) · [바깥](https://example.com/a?b=1&c=2) · [상대](../tasks.md)', '',
    '```mermaid', 'graph TD', '  A[시작 --> ', '```', '', '- [ ] 남은 일', '- [x] 끝난 일', '  - 안쪽 **굵게** `코드`',
  ].join('\n')])
  const { ctx, page } = await newPage('xss', {}, { book })
  await signIn(page)
  await boardReady(page)
  await page.locator('.kc[data-key="notes/keyboard-shortcuts"]').click()
  await page.locator('#drawer .tab', { hasText: 'design' }).click()
  await page.locator('#drawer .mmd[data-state="bad"]').waitFor({ timeout: 20000 })
  assert.match(await page.locator('#drawer .mmd').textContent(), /그림 문법을 읽지 못했어요/)
  const panel = page.locator('#drawer .d-panel:not([hidden]) .doc-panel')
  assert.match(await panel.textContent(), /<img src=x onerror="window.__xss=1">/)
  assert.match(await panel.textContent(), /<script>window.__xss=3<\/script>/)
  assert.equal(await panel.locator('img').count(), 0)
  assert.equal(await panel.locator('script').count(), 0)
  assert.equal(await panel.locator('a[href^="javascript"]').count(), 0)
  assert.equal(await panel.locator('a[href="https://example.com/a?b=1&c=2"]').count(), 1)
  assert.equal(await panel.locator('.rel-link').count(), 2)
  assert.equal(await panel.locator('li.task').count(), 2)
  assert.equal(await panel.locator('li.task li strong').textContent(), '굵게')
  await panel.locator('.rel-link', { hasText: '눌러 보기' }).click()
  assert.equal(await page.evaluate(() => window.__xss), undefined)
  await ctx.close()
})

// 9. 휴대폰 390 폭(밝게 · 어둡게)
for (const scheme of ['light', 'dark']) {
  await check(`휴대폰 390 폭(${scheme}) — 보드는 옆으로 밀고 페이지는 넘치지 않음 · 자세히 보기는 화면 가득`, async () => {
    const { ctx, page } = await newPage('phone-' + scheme, { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: scheme }, {}, FAKE_MIC)
    await signIn(page)
    await boardReady(page)
    await noOverflow(page, 'phone-' + scheme)
    const wrap = await page.locator('#kbWrap').evaluate((n) => [n.scrollWidth, n.clientWidth])
    assert.ok(wrap[0] > wrap[1] * 3, '단계 열은 옆으로 민다')
    await shot(page, `phone-board-${scheme}.png`)
    await shot(page, `phone-board-${scheme}-full.png`, true)
    await page.locator('#kbWrap').evaluate((n) => { n.scrollLeft = n.querySelector('.kb-col[data-stage="검수 대기"]').offsetLeft - 16 })
    await page.locator('.kc[data-key="notes/add-trash-bin"]').tap()
    await page.locator('#drawer .tab').first().waitFor()
    const w = await page.locator('#drawer .drawer').evaluate((n) => n.getBoundingClientRect().width)
    assert.equal(Math.round(w), 390)
    await shot(page, `phone-detail-${scheme}.png`)
    await page.locator('#drawer .acts [data-act="accept"]').waitFor()
    await page.locator('#drawerBody').evaluate((b) => { const t = b.querySelector('.prov').previousElementSibling; b.scrollTop = t.offsetTop - 12 })
    await noOverflow(page, 'phone-acts-' + scheme)
    await shot(page, `phone-detail-links-${scheme}.png`)
    await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = b.querySelector('.acts').offsetTop - 60 })
    await shot(page, `phone-detail-acts-${scheme}.png`)
    await page.locator('#drawer .tab', { hasText: 'design' }).tap()
    await page.locator('#drawer .mmd[data-state="done"]').nth(1).waitFor({ timeout: 20000 })
    await page.locator('#drawer .mmd').first().scrollIntoViewIfNeeded()
    await shot(page, `phone-detail-design-${scheme}.png`)
    // 칸보다 넓은 그림: 맞춰 줄여 보이고 「크게 보기」로 원래 크기(그 그림만 옆으로 밀림 — 페이지는 넘치지 않음)
    const zoom = page.locator('#drawer .mmd-zoom').first()
    assert.ok(await zoom.count(), '휴대폰에서는 그림이 칸보다 넓다')
    const fit = await page.locator('#drawer .mmd svg').first().evaluate((s) => s.getBoundingClientRect().width)
    await zoom.tap()
    assert.equal(await zoom.textContent(), '맞춰 보기')
    const big = await page.locator('#drawer .mmd.wide svg').first().evaluate((s) => s.getBoundingClientRect().width)
    assert.ok(big > fit * 1.05, `크게 보기 ${fit} → ${big}`)
    await noOverflow(page, 'phone-zoom-' + scheme)
    await zoom.tap()
    assert.equal(await page.locator('#drawer .mmd.wide').count(), 0)
    await page.locator('#drawer .close').tap()
    // (v1.3) 새 요청 서랍 · 요청 카드도 옆으로 넘치지 않음
    await page.evaluate(() => window.scrollTo(0, 0))
    assert.ok(await page.locator('.rq-card').first().isVisible())
    await page.locator('#newReqBtn').tap()
    await page.locator('#newDrawer').waitFor()
    await page.selectOption('#nrRepo', 'notes')
    await page.locator('#nrText').fill('휴대폰에서 보낸 요청이에요. 목록 맨 위에 「오늘」 묶음을 보여 주세요.')
    await page.locator('#nrReview').check()
    await page.setInputFiles('#nrFile', [{ name: '아주아주긴이름의-휴대폰-화면-캡처-2026-12-05-오후-9시.png', mimeType: 'image/png', buffer: Buffer.from([1, 2, 3]) }])
    await page.locator('#nrLinks').fill('참고 https://example.com/a-very-long-reference-address/with/many/parts?and=query')
    const nw = await page.locator('.nr-drawer').evaluate((n) => n.getBoundingClientRect().width)
    assert.equal(Math.round(nw), 390)
    await noOverflow(page, 'phone-new-' + scheme)
    const inner = await page.locator('.nr-drawer .drawer-body').evaluate((n) => n.scrollWidth - n.clientWidth)
    assert.equal(inner, 0, '서랍 안도 옆으로 넘치지 않음')
    await shot(page, `phone-new-request-${scheme}.png`)
    // (v1.4) 휴대폰에서 녹음 · 들어 보기: 단추는 손가락 크기(44px), 재생 막대는 서랍 폭 안, 옆으로 넘치지 않음
    await page.locator('#nrText').fill('')
    await page.locator('#nrFiles .nr-x').tap()
    await page.locator('#nrLinks').fill('')
    await page.locator('#nrRec').scrollIntoViewIfNeeded()
    assert.equal(Math.round(await page.locator('#nrRec').evaluate((n) => n.getBoundingClientRect().height)), 44)
    await page.locator('#nrRec').tap()
    await page.waitForFunction(() => document.getElementById('nrVoice').dataset.state === 'recording')
    await page.clock.fastForward(12000)
    await page.waitForFunction(() => document.getElementById('nrVTime').textContent === '0:12')
    await noOverflow(page, 'phone-voice-rec-' + scheme)
    await shot(page, `phone-new-request-recording-${scheme}.png`)
    await page.locator('#nrRec').tap()
    await page.waitForFunction(() => document.getElementById('nrVoice').dataset.state === 'ready')
    const box = await page.evaluate(() => { const a = document.getElementById('nrAudio').getBoundingClientRect(), d = document.querySelector('.nr-drawer').getBoundingClientRect(), x = document.getElementById('nrVDel').getBoundingClientRect(); return { aw: a.width, al: a.left, ar: a.right, dr: d.right, dh: x.height } })
    assert.ok(box.aw > 300 && box.al >= 0 && box.ar <= box.dr, JSON.stringify(box))
    assert.equal(Math.round(box.dh), 44)
    assert.equal(await page.locator('.nr-drawer .drawer-body').evaluate((n) => n.scrollWidth - n.clientWidth), 0, '녹음이 있어도 서랍 안은 옆으로 넘치지 않음')
    await noOverflow(page, 'phone-voice-' + scheme)
    assert.ok(!(await page.locator('#nrSend').isDisabled()), '휴대폰에서도 음성만으로 보낼 수 있다')
    if (REAL_WEBM) await page.waitForFunction(() => document.getElementById('nrAudio').readyState >= 1)
    await page.locator('#nrVoice').scrollIntoViewIfNeeded()
    await shot(page, `phone-new-request-voice-${scheme}.png`)
    await page.locator('#nrVDel').tap()
    await page.locator('#newDrawer .close').tap()
    await page.locator('#viewSeg [data-view="list"]').tap()
    await page.locator('.lv-card').first().waitFor()
    await noOverflow(page, 'phone-list-' + scheme)
    await shot(page, `phone-list-${scheme}.png`)
    await ctx.close()
  })
}

// 10. 설치 앱(PWA): 빈 포트의 로컬 서버(localhost 는 안전한 곳) — manifest · 아이콘 · 서비스 워커가 껍데기만 담음
await check('설치 앱 — manifest · 아이콘 크기 · 서비스 워커 등록 · 껍데기만 캐시', async () => {
  const man = JSON.parse(fs.readFileSync(path.join(OUT, 'manifest.webmanifest'), 'utf8'))
  assert.equal(man.start_url, '/factory/'); assert.equal(man.scope, '/factory/'); assert.equal(man.display, 'standalone')
  const pngSize = (f) => { const b = fs.readFileSync(path.join(OUT, f)); return `${b.readUInt32BE(16)}x${b.readUInt32BE(20)}` }
  for (const ic of man.icons) assert.equal(pngSize(ic.src), ic.sizes, ic.src)
  assert.equal(pngSize('apple-touch-icon.png'), '180x180')
  const sw = fs.readFileSync(path.join(OUT, 'sw.js'), 'utf8')
  assert.ok(!/__CB_(VERSION|SHELL)__/.test(sw))
  assert.ok(!/googleapis|accounts\.google|jsdelivr/.test(sw.replace(/^\/\/.*$/gm, '')), '워커 코드에 Google · CDN 주소 없음')
  assert.ok(!fs.existsSync(path.join(OUT, 'preview.js')) && !fs.existsSync(path.join(OUT, 'preview-data.js')), '배포판에 미리 보기 없음')
  const srv = http.createServer((req, res) => {
    const u = new URL(req.url, 'http://localhost')
    if (!u.pathname.startsWith('/factory/')) { res.writeHead(404); return res.end() }
    const rel = u.pathname.slice('/factory/'.length) || 'index.html'
    const file = path.join(OUT, rel)
    if (rel.includes('..') || !fs.existsSync(file)) { res.writeHead(404); return res.end() }
    const ext = path.extname(rel)
    res.writeHead(200, { 'content-type': { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.png': 'image/png', '.webmanifest': 'application/manifest+json' }[ext] || 'application/octet-stream' })
    res.end(fs.readFileSync(file))
  })
  await new Promise((r) => srv.listen(0, '127.0.0.1', r))
  try {
    const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true })
    await ctx.route('https://accounts.google.com/gsi/client', (r) => r.fulfill({ contentType: 'text/javascript', body: '' }))
    const page = await ctx.newPage()
    await page.goto(`http://localhost:${srv.address().port}/factory/`)
    await page.locator('.cb-gate').waitFor()
    const cached = await page.evaluate(async () => {
      const reg = await navigator.serviceWorker.ready
      for (let i = 0; i < 50; i++) { const ks = await caches.keys(); if (ks.length) { const c = await caches.open(ks[0]); const r = await c.keys(); if (r.length >= 13) return { scope: reg.scope, keys: ks, files: r.map((x) => new URL(x.url).pathname).sort() } } await new Promise((r) => setTimeout(r, 100)) }
      return null
    })
    assert.ok(cached, '껍데기를 캐시함')
    assert.match(cached.scope, /\/factory\/$/)
    assert.ok(cached.keys[0].startsWith('software-factory-'))
    assert.deepEqual(cached.files, ['/factory/', '/factory/app.js', '/factory/apple-touch-icon.png', '/factory/atlas.css', '/factory/atlas.js', '/factory/constitution.css', '/factory/constitution.js', '/factory/effort.css', '/factory/effort.js', '/factory/icon-192.png', '/factory/icon-512.png',
      '/factory/icon-maskable-512.png', '/factory/impact.css', '/factory/impact.js', '/factory/index.html', '/factory/journal.css', '/factory/journal.js', '/factory/manifest.webmanifest', '/factory/pics.css', '/factory/pics.js', '/factory/prompts.css', '/factory/prompts.js', '/factory/sheets.js', '/factory/specs.css', '/factory/specs.js', '/factory/talk.css', '/factory/talk.js', '/factory/tv.css', '/factory/tv.js', '/factory/values.css', '/factory/values.js'])
    await ctx.close()
  } finally { srv.close() }
})

// 12. (v1.8) 승인 요청 · 질문 — 수집기가 비추는 「승인 요청」 · 「질문」 탭(지어낸 줄: example.mjs)
const FAKE_NOTE = `(() => {
  const notes = window.__notes = []
  class N { constructor(t, o) { notes.push({ title: t, body: o && o.body, tag: o && o.tag }) } close() {} }
  N.permission = window.__notePerm0 || 'default'
  N.requestPermission = (cb) => new Promise((res) => setTimeout(() => { N.permission = window.__notePerm || 'granted'; if (cb) cb(N.permission); res(N.permission) }, 10))
  window.Notification = N
})();`
const askCard = (page, id) => page.locator(`.q-card.ask[data-ask="${id}"]`)
const qaCardL = (page, id) => page.locator(`.q-card.qa[data-qa="${id}"]`)
const bellN = (page) => page.locator('#bellBtn').getAttribute('data-count')
await check('(v1.8) 승인 요청 — 종(답 기다림 + 새 답) · 제목 (N) · 토스트 · 칸 머리 수 · 카드 · 승인/거절/의견 확인 창 · answer 줄(decision=…) · 처리 중 → 답한 것(접힘) · change 자세히 보기 안 · 역할', async () => {
  const { ctx, page, st } = await newPage('asks')
  await signIn(page)
  await boardReady(page)
  // 종: 답 기다리는 승인 요청 2(A-1205-03 · A-1205-02) + 질문 새 답 1(Q-1205-02)
  await page.locator('#bellBtn').waitFor()
  assert.equal(await bellN(page), '3')
  assert.equal(await page.locator('#bellCount').textContent(), '3')
  assert.equal(await page.locator('#bellBtn').getAttribute('aria-label'), '알림 — 답 기다리는 승인 요청 2 · 질문 새 답 1')
  assert.equal(await page.title(), '(3) 소프트웨어 공장')
  assert.match(await page.locator('#toast').textContent(), /^새 승인 요청 2건 — 운영 DB 에 휴지통 테이블 만들기\(SQL 012\) 외 · 새 답 — Q-1205-02 오프라인에서 쓰고 다시 연결되면 충돌은 어떻게 푸나요\?보기$/)
  assert.equal(await page.locator('#toast .toast-go').textContent(), '보기')
  // 칸 머리: 변경 · 질문 N · 승인 요청 N(빨강)
  assert.ok(await page.locator('#spaces').isVisible())
  assert.deepEqual(await page.$$eval('#spaces .sp', (n) => n.map((b) => [b.dataset.space, b.getAttribute('aria-selected'), b.querySelector('.sp-n').textContent, b.querySelector('.sp-n').classList.contains('hot')])),
    [['changes', 'true', '13', false], ['qa', 'false', '3', true], ['asks', 'false', '2', true]])
  await shot(page, 'queues-board-1280.png')
  // 종을 누르면 승인 요청 칸(답 기다림이 있으면)
  await page.locator('#bellBtn').click()
  const view = page.locator('#asksView')
  await view.waitFor()
  assert.ok(await page.locator('#boardView').isHidden() && await page.locator('.filters').isHidden(), '다른 칸에서는 보드 · 거르기를 숨김')
  assert.equal(new URL(page.url()).searchParams.get('space'), 'asks')
  assert.equal(await page.locator('#asksCount').textContent(), '2')
  assert.deepEqual(await page.$$eval('#asksList .q-card', (n) => n.map((x) => [x.dataset.ask, x.dataset.state])), [['A-1205-03', 'wait'], ['A-1205-02', 'wait']])
  const a3 = askCard(page, 'A-1205-03').first()
  assert.equal(await a3.locator('[data-ask-kind]').textContent(), '운영 SQL')
  assert.equal(await a3.locator('[data-answer]').textContent(), '답 기다림')
  assert.match(await a3.locator('.q-body').textContent(), /무엇을: migrations\/012_trash\.sql 을 운영 DB 에 적용[\s\S]*되돌리는 법: DROP TABLE notes_trash/)
  assert.equal(await a3.locator('[data-ask-change]').textContent(), '휴지통 — 지운 노트를 30일 동안 되살리기') // (v1.31) 이름 대신 제목
  assert.deepEqual(await a3.locator('[data-ask-act]').evaluateAll((n) => n.map((b) => [b.dataset.askAct, b.textContent, b.disabled])), [['approve', '승인', false], ['reject', '거절', false], ['comment', '의견 보내기', false]])
  // 아키텍트가 답할 요청: 하윤(PO · UI/UX)은 단추 대신 까닭
  const a2 = askCard(page, 'A-1205-02').first()
  assert.equal(await a2.locator('[data-ask-role]').textContent(), '아키텍트 답')
  assert.equal(await a2.locator('[data-ask-act]').count(), 0)
  assert.match(await a2.locator('[data-ask-why="role"]').textContent(), /^아키텍트 역할이 있어야 보낼 수 있어요\(내 역할: PO · UI\/UX\)/)
  // 답한 것: 접혀 있음 — 승인(처리함) · 거절(채팅 · 글) · 취소
  const done = page.locator('#asksDone')
  assert.equal(await done.evaluate((d) => d.open), false)
  assert.equal(await page.locator('#asksDoneN').textContent(), '3')
  await done.locator('> summary').click()
  assert.deepEqual(await page.$$eval('#asksDoneList .q-card', (n) => n.map((x) => [x.dataset.ask, x.dataset.state, x.querySelector('[data-answer]').textContent])),
    [['A-1205-01', 'done', '승인'], ['A-1204-02', 'done', '거절'], ['A-1204-01', 'cancel', '취소']])
  assert.match(await askCard(page, 'A-1205-01').locator('[data-ask-ans]').textContent(), /^승인 · PO · 하윤 · 12-05 \d\d:\d\d처리함 push 함 — 커밋 3개 · /)
  assert.equal(await askCard(page, 'A-1204-02').locator('[data-ask-text]').textContent(), '이번 주는 배포를 멈춰요 — 월요일에 다시 물어 주세요.')
  assert.match(await askCard(page, 'A-1204-02').locator('[data-ask-ans]').textContent(), /^거절 · 채팅 · /)
  assert.match(await askCard(page, 'A-1204-01').locator('[data-ask-ans]').textContent(), /^작업자가 취소했어요 · [\s\S]*정리 도구가 이미 지움$/)
  assert.equal(await page.locator('#asksDoneList [data-ask-act]').count(), 0, '답한 것에는 단추가 없다')
  await done.locator('> summary').click()
  await shot(page, 'asks-1280-light.png')
  // 의견: 글이 있어야 보냄 · 거절: 빨간 단추 · 취소하면 아무것도 보내지 않음
  await a3.locator('[data-ask-act="comment"]').click()
  assert.equal(await page.locator('#cfTitle').textContent(), '의견 — 운영 DB 에 휴지통 테이블 만들기(SQL 012)')
  assert.ok(await page.locator('.cf-box [data-confirm="ok"]').isDisabled())
  assert.equal(await page.locator('.cf-box [data-need]').textContent(), '의견을 적어야 보낼 수 있어요.')
  await page.locator('.cf-box [data-confirm="cancel"]').click()
  await a3.locator('[data-ask-act="reject"]').click()
  assert.ok(await page.locator('.cf-box [data-confirm="ok"]').evaluate((b) => b.classList.contains('danger')))
  assert.ok(!(await page.locator('.cf-box [data-confirm="ok"]').isDisabled()), '거절 까닭은 선택')
  await page.locator('.cf-box [data-confirm="cancel"]').click()
  assert.equal(st.appends.length, 0)
  // 승인 + 덧붙일 말 → 「받은 사건」 answer 줄(첫 줄 decision=approve) → 처리 중(누르자마자 · 다시 읽어도)
  await a3.locator('[data-ask-act="approve"]').click()
  assert.match(await page.locator('.cf-box').textContent(), /A-1205-03 — 작업자가 이 일을 해도 된다고 답해요\.[\s\S]*먼저 온 답 하나만 받아요/)
  await page.locator('.cf-box textarea').fill('좋아요 — 적용 뒤 행 수만 알려 주세요.')
  await page.locator('.cf-box [data-confirm="ok"]').click()
  await page.waitForFunction(() => (document.querySelector('.q-card.ask[data-ask="A-1205-03"]') || {}).dataset?.state === 'busy')
  assert.equal(st.appends.length, 1)
  assert.deepEqual(st.appends[0].body.values[0].slice(1), ['tester@example.com', 'A-1205-03', 'answer', 'decision=approve\n좋아요 — 적용 뒤 행 수만 알려 주세요.'])
  assert.equal(await a3.locator('[data-answer]').textContent(), '처리 중')
  assert.equal(await a3.locator('[data-ask-pending]').textContent(), '처리 중 — 수집기가 1분 안에 작업자에게 전해요(보낸 답: 승인).')
  assert.equal(await a3.locator('[data-ask-act]').count(), 0)
  await page.locator('#refreshBtn').click()
  await page.waitForTimeout(400)
  assert.equal(await askCard(page, 'A-1205-03').first().getAttribute('data-state'), 'busy', '다시 읽어도 처리 중(받은 사건으로 정함)')
  // 그 change 의 자세히 보기 안에도(걸린 change 링크)
  await a3.locator('[data-ask-change]').click()
  const box = page.locator('#drawer .ask-box[data-ask-box="notes/add-trash-bin"]:not([hidden])')
  await box.waitFor()
  assert.equal(await box.locator('.q-card').count(), 1)
  assert.equal(await box.locator('.q-card').getAttribute('data-state'), 'busy')
  assert.equal(await box.locator('[data-ask-change]').count(), 0, '자세히 보기 안에서는 change 링크를 다시 보이지 않음')
  // 수집기: 처리 결과 「승인 — 제목」 · 탭의 답 칸
  const ev = st.book['받은 사건']; const r = ev[ev.length - 1]
  r[5] = kstIso(NOW + 30000); r[6] = '승인 — 운영 DB 에 휴지통 테이블 만들기(SQL 012)'
  const ar = st.book['승인 요청'].find((x) => x[0] === 'A-1205-03')
  ar[7] = '예'; ar[8] = '승인'; ar[9] = kstIso(NOW + 30000); ar[10] = 'PO · 하윤'; ar[11] = '좋아요 — 적용 뒤 행 수만 알려 주세요.'
  await page.clock.fastForward(21000)
  await page.waitForFunction(() => (document.querySelector('#drawer .ask-box .q-card') || {}).dataset?.state === 'done')
  assert.match(await box.locator('[data-ask-ans]').textContent(), /^승인 · PO · 하윤 · [\s\S]*처리 대기 작업자가 답을 받아 이어서 해요$/)
  await page.waitForTimeout(100)
  await shot(page, 'asks-detail-1280-light.png')
  await page.keyboard.press('Escape')
  assert.equal(await page.locator('#asksCount').textContent(), '1')
  assert.equal(await page.locator('#spN-asks').textContent(), '1')
  assert.equal(await page.title(), '(2) 소프트웨어 공장')
  // 작업자 done → 처리함
  ar[12] = '처리함'; ar[13] = 'SQL 012 적용 — notes_trash 0행'; ar[14] = kstIso(NOW + 40000)
  await page.clock.fastForward(21000)
  await page.waitForFunction(() => /SQL 012 적용/.test((document.querySelector('#asksDoneList .q-card[data-ask="A-1205-03"]') || {}).textContent || ''))
  assert.equal(await page.locator('#asksDoneList .q-card[data-ask="A-1205-03"] [data-handled]').getAttribute('data-handled'), '처리함')
  await noOverflow(page, 'asks-1280')
  await ctx.close()
})

await check('(v1.8) 알림 — 20초마다 두 탭만 읽기(1분 읽기와 따로) · 새 승인 요청 → 토스트 「새 승인 요청 — 제목」 · 종 · 제목 · 「알림 켜기」 뒤 시스템 알림 한 번(같은 것은 다시 안 함) · 막힌 브라우저', async () => {
  const { ctx, page, st } = await newPage('notify', {}, {}, FAKE_NOTE)
  await signIn(page)
  await boardReady(page)
  const nb = page.locator('#notifyBtn')
  await nb.waitFor()
  assert.equal(await nb.textContent(), '알림 켜기')
  assert.equal(await nb.getAttribute('data-notify'), 'off')
  await nb.click()
  await page.waitForFunction(() => document.getElementById('notifyBtn').dataset.notify === 'on')
  assert.equal(await nb.textContent(), '알림 켜짐')
  assert.equal(await nb.getAttribute('aria-pressed'), 'true')
  assert.equal(await page.evaluate(() => window.__notes.length), 0, '켤 때 이미 본 것은 다시 알리지 않음')
  const g0 = st.gets, q0 = st.qGets
  // 작업자가 새로 묻는다
  st.book['승인 요청'].splice(1, 0, ['A-1205-04', kstIso(NOW + 10000), '오케스트레이터', 'notes/offline-sync', '병합', 'offline-sync 를 main 에 병합', '- 무엇을: PR #44 병합\n- 왜: 검수 끝\n- 영향(어디가 바뀌나): main\n- 되돌리는 법: revert', '아니오', '기다림', '', '', '', '대기', '', '', 'PO'])
  await page.clock.fastForward(21000)
  await page.waitForFunction(() => document.getElementById('bellBtn').dataset.count === '4')
  assert.equal(st.qGets, q0 + 1, '20초 읽기 한 번')
  assert.deepEqual(st.qRanges, ["'승인 요청'", "'질문'"])
  assert.equal(st.gets, g0, '1분 읽기는 아직')
  assert.match(await page.locator('#toast').textContent(), /^새 승인 요청 — offline-sync 를 main 에 병합보기$/)
  assert.equal(await page.title(), '(4) 소프트웨어 공장')
  assert.deepEqual(await page.evaluate(() => window.__notes), [{ title: '소프트웨어 공장 — 승인 요청', body: '새 승인 요청 — offline-sync 를 main 에 병합', tag: 'change-board-asks' }])
  // 질문에 새 답 → 「질문」 알림 · 같은 것은 다시 알리지 않음
  const q = st.book['질문'].find((x) => x[0] === 'Q-1205-04')
  q[6] = '답함'; q[7] = '예'; q[8] = '아니요 — 휴지통 테이블은 Accept 전에 따로 승인 요청으로 물어요.'; q[9] = kstIso(NOW + 30000)
  await page.clock.fastForward(21000)
  await page.waitForFunction(() => window.__notes.length === 2)
  assert.deepEqual(await page.evaluate(() => window.__notes[1]), { title: '소프트웨어 공장 — 질문 새 답', body: '새 답 — Q-1205-04 검수 대기에 있는 휴지통 change 는 Accept 하면 운영 DB …', tag: 'change-board-qa' })
  assert.equal(await bellN(page), '5')
  // 토스트 「보기」 → 그 칸
  await page.locator('#toast .toast-go').click()
  assert.equal(await page.locator('#spTab-qa').getAttribute('aria-selected'), 'true')
  assert.ok(await page.locator('#toast').isHidden())
  await page.clock.fastForward(61000)
  await page.waitForTimeout(300)
  assert.equal(await page.evaluate(() => window.__notes.length), 2, '같은 것은 한 번만')
  // 끄기
  await nb.click()
  assert.equal(await nb.getAttribute('data-notify'), 'off')
  await ctx.close()
  // 브라우저가 막았으면 「알림 막힘」(닫힘 · 까닭)
  const b = await newPage('notify-denied', {}, {}, 'window.__notePerm0 = "denied";' + FAKE_NOTE)
  await signIn(b.page)
  await boardReady(b.page)
  await b.page.locator('#notifyBtn').waitFor()
  assert.equal(await b.page.locator('#notifyBtn').textContent(), '알림 막힘')
  assert.ok(await b.page.locator('#notifyBtn').isDisabled())
  assert.match(await b.page.locator('#notifyBtn').getAttribute('title'), /사이트 설정에서 알림을 허용/)
  await b.ctx.close()
})

await check('(v1.8) 질문 · 단순 작업 칸 — 분류 배지 · 상태 · 새 답(펼침 · 본 뒤 종 줄어듦) · 확인함(qa-ack) · 다시 묻기(qa-followup, 글 필수) · change 로 바꾸기(qa-reclass) · 옮긴 것 · 처리 중', async () => {
  const { ctx, page, st } = await newPage('qa')
  await signIn(page, ORIGIN + '?space=qa')
  const view = page.locator('#qaView')
  await view.waitFor()
  await page.locator('#qaList .q-card').first().waitFor()
  assert.equal(await page.locator('#spTab-qa').getAttribute('aria-selected'), 'true')
  assert.equal(await page.locator('#qaCount').textContent(), '3')
  // 진행 중인 것(새것 먼저) → 답이 온 것
  assert.deepEqual(await page.$$eval('#qaList .q-card', (n) => n.map((x) => [x.dataset.qa, x.querySelector('[data-cls]').dataset.cls, x.querySelector('[data-qa-status]').textContent, !!x.querySelector('[data-new]')])),
    [['Q-1205-04', '질문', '접수', false], ['Q-1205-03', '단순 작업', '작업 중', false], ['Q-1205-02', '질문', '답함', true]])
  const c2 = qaCardL(page, 'Q-1205-02')
  assert.equal(await c2.locator('details[data-qa-ans]').evaluate((d) => d.open), true, '새 답은 펼쳐서')
  assert.match(await c2.locator('details[data-qa-ans] .md').textContent(), /두 기기에서 같은 노트를 고치면 문단 단위로 맞춰요/)
  assert.equal(await c2.locator('[data-related] a').getAttribute('href'), 'https://github.com/example-org/notes-app/blob/feat/offline-sync/openspec/changes/offline-sync/design.md')
  assert.equal(await qaCardL(page, 'Q-1205-03').locator('.q-interp').textContent(), '작업자 해석: 종료 열의 11월 change 작업 트리 정리(archive 확인 뒤)')
  // 본 것은 읽음(종에서 빠짐) — 이 방문 동안 「새 답」 표시는 남김
  await page.waitForFunction(() => document.getElementById('bellBtn').dataset.count === '2')
  assert.equal(await page.locator('#spN-qa').evaluate((n) => n.classList.contains('hot')), false)
  assert.equal(await c2.locator('[data-new]').count(), 1)
  // 단추: 답함 = 확인함 · 다시 묻기 · change 로 바꾸기, 접수 · 답하는 중 = change 로 바꾸기
  assert.deepEqual(await c2.locator('[data-qa-act]').evaluateAll((n) => n.map((b) => b.dataset.qaAct)), ['qa-ack', 'qa-followup', 'qa-reclass'])
  assert.deepEqual(await qaCardL(page, 'Q-1205-04').locator('[data-qa-act]').evaluateAll((n) => n.map((b) => b.dataset.qaAct)), ['qa-reclass'])
  assert.deepEqual(await qaCardL(page, 'Q-1205-03').locator('[data-qa-act]').evaluateAll((n) => n.map((b) => b.dataset.qaAct)), ['qa-reclass'])
  // 끝난 것(접힘): 확인함 · change 로 옮김
  assert.equal(await page.locator('#qaDoneN').textContent(), '2')
  await page.locator('#qaDone > summary').click()
  assert.deepEqual(await page.$$eval('#qaDoneList .q-card', (n) => n.map((x) => [x.dataset.qa, x.dataset.status])), [['Q-1205-01', '확인함'], ['Q-1204-01', 'change 로 옮김']])
  const moved = qaCardL(page, 'Q-1204-01')
  assert.match(await moved.locator('.q-change').textContent(), /^change 로 옮김notes\/note-tables$/)
  assert.equal(await moved.locator('[data-qa-act]').count(), 0)
  await shot(page, 'qa-1280-light.png')
  // 확인함 → qa-ack 줄(글 없음) → 처리 중
  await c2.locator('[data-qa-act="qa-ack"]').click()
  await page.waitForFunction(() => !!document.querySelector('.q-card.qa[data-qa="Q-1205-02"] [data-qa-pending="qa-ack"]'))
  assert.deepEqual(st.appends[0].body.values[0].slice(1), ['tester@example.com', 'Q-1205-02', 'qa-ack', ''])
  assert.equal(await c2.locator('[data-qa-pending]').textContent(), '처리 중 · 확인함 — 수집기가 1분 안에 받아요.')
  // 다시 묻기: 글 필수
  await qaCardL(page, 'Q-1205-01').locator('[data-qa-act="qa-followup"]').click()
  assert.equal(await page.locator('#cfTitle').textContent(), '다시 묻기 — Q-1205-01')
  assert.ok(await page.locator('.cf-box [data-confirm="ok"]').isDisabled())
  await page.locator('.cf-box textarea').fill('여덟 가지에서 더 늘릴 수도 있나요?')
  await page.locator('.cf-box [data-confirm="ok"]').click()
  await page.waitForFunction(() => !!document.querySelector('.q-card.qa[data-qa="Q-1205-01"] [data-qa-pending="qa-followup"]'))
  assert.deepEqual(st.appends[1].body.values[0].slice(1), ['tester@example.com', 'Q-1205-01', 'qa-followup', '여덟 가지에서 더 늘릴 수도 있나요?'])
  // change 로 바꾸기: 덧붙일 말은 선택
  await qaCardL(page, 'Q-1205-04').locator('[data-qa-act="qa-reclass"]').click()
  assert.match(await page.locator('.cf-box').textContent(), /OpenSpec change 를 만들어 보드에 올리고, 이 질문은 「change 로 옮김」이 돼요/)
  await page.locator('.cf-box [data-confirm="ok"]').click()
  await page.waitForFunction(() => !!document.querySelector('.q-card.qa[data-qa="Q-1205-04"] [data-qa-pending="qa-reclass"]'))
  assert.deepEqual(st.appends[2].body.values[0].slice(1), ['tester@example.com', 'Q-1205-04', 'qa-reclass', ''])
  // 수집기: 확인함은 탭의 상태를 바로 바꿈 · 다시 묻기는 작업자가 새 번호로 이어 받음(이어진 번호)
  const ev = st.book['받은 사건']
  ev[ev.length - 3][5] = kstIso(NOW + 20000); ev[ev.length - 3][6] = '확인함 — Q-1205-02'
  ev[ev.length - 2][5] = kstIso(NOW + 20000); ev[ev.length - 2][6] = '다시 묻기 받음 — 작업자가 이어진 질문으로 받음'
  const q2 = st.book['질문'].find((x) => x[0] === 'Q-1205-02')
  q2[6] = '확인함'; q2[12] = kstIso(NOW + 20000)
  st.book['질문'].splice(1, 0, ['Q-1205-05', kstIso(NOW + 25000), '대시보드', '질문', '여덟 가지에서 더 늘릴 수도 있나요?', '', '접수', '아니오', '', '', '', 'Q-1205-01', ''])
  await page.clock.fastForward(61000)
  await page.waitForFunction(() => !!document.querySelector('#qaList .q-card[data-qa="Q-1205-05"]'))
  assert.equal(await page.locator('#qaDoneList .q-card[data-qa="Q-1205-02"]').getAttribute('data-status'), '확인함')
  assert.equal(await page.locator('#qaList .q-card[data-qa="Q-1205-05"] [data-follow]').textContent(), '← Q-1205-01')
  assert.equal(await page.locator('#qaDoneList .q-card[data-qa="Q-1205-01"] [data-followed]').textContent(), 'Q-1205-05 접수')
  await page.locator('#qaList .q-card[data-qa="Q-1205-05"] [data-follow]').click()
  await page.waitForFunction(() => document.querySelector('.q-card.qa[data-qa="Q-1205-01"]').classList.contains('flash'))
  await noOverflow(page, 'qa-1280')
  // 칸 사이 키보드(← →)
  await page.locator('#spTab-qa').focus()
  await page.keyboard.press('ArrowRight')
  assert.equal(await page.locator('#spTab-asks').getAttribute('aria-selected'), 'true')
  await page.keyboard.press('ArrowRight')
  assert.equal(await page.locator('#spTab-changes').getAttribute('aria-selected'), 'true')
  assert.ok(await page.locator('#boardView').isVisible())
  assert.equal(new URL(page.url()).searchParams.get('space'), null)
  await ctx.close()
})

await check('(v1.8) 새 요청 종류 — 알아서 · 질문 · 작업 → 첫 줄 hint= · 계획 먼저 닫힘, 질문으로 접수되면 「접수」 열에서 질문 칸으로 · 약속 v1.7 시트는 종류를 숨기고 hint 없이', async () => {
  const { ctx, page, st } = await newPage('qa-hint')
  await signIn(page)
  await boardReady(page)
  await page.locator('#newReqBtn').click()
  await page.locator('#newDrawer').waitFor()
  assert.ok(await page.locator('#nrKindField').isVisible())
  assert.deepEqual(await page.$$eval('#nrKind option', (n) => n.map((o) => o.value)), ['', 'question', 'task'])
  await page.locator('#nrReview').check()
  await page.selectOption('#nrKind', 'question')
  assert.ok(await page.locator('#nrReview').isDisabled())
  assert.equal(await page.locator('#nrReview').isChecked(), false)
  assert.match(await page.locator('#nrReviewHint').textContent(), /질문 · 작업은 OpenSpec 없이/)
  await page.locator('#nrText').fill('검수 대기 change 가 몇 개인지, 가장 오래된 것은 언제부터인지 알려 주세요.')
  await shot(page, 'new-request-kind-1280-light.png')
  await page.locator('#nrSend').click()
  await page.locator('#newDrawer').waitFor({ state: 'hidden' })
  assert.deepEqual(st.appends[0].body.values[0].slice(1), ['tester@example.com', 'auto', 'propose', 'review=none hint=question\n\n검수 대기 change 가 몇 개인지, 가장 오래된 것은 언제부터인지 알려 주세요.'])
  const mine = page.locator('.rq-card').first()
  await mine.locator('[data-hint="question"]').waitFor()
  assert.equal(await mine.locator('[data-hint]').textContent(), '질문으로')
  // 다시 열면 종류는 「알아서」로 · 계획 먼저 다시 열림
  await page.locator('#newReqBtn').click()
  assert.equal(await page.locator('#nrKind').inputValue(), '')
  assert.ok(!(await page.locator('#nrReview').isDisabled()))
  await page.keyboard.press('Escape')
  // 작업자가 질문으로 접수 → 「접수」 열에서 빠지고 질문 칸의 카드로
  const ev = st.book['받은 사건']; const r = ev[ev.length - 1]
  r[5] = kstIso(NOW + 30000); r[6] = '질문 Q-1205-05 으로 접수'
  st.book['질문'].splice(1, 0, ['Q-1205-05', kstIso(NOW + 30000), '대시보드', '질문', '검수 대기 change 가 몇 개인지, 가장 오래된 것은 언제부터인지 알려 주세요.', '검수 대기 수 · 가장 오래된 것', '접수', '아니오', '', '', '', '', ''])
  await page.clock.fastForward(61000)
  await page.waitForFunction(() => document.querySelectorAll('.rq-card').length === 4)
  await page.locator('#spaces .sp[data-space="qa"]').click()
  await page.locator('#qaView').waitFor()
  assert.ok(await page.locator('#qaList .q-card[data-qa="Q-1205-05"]').isVisible())
  await ctx.close()
  // 약속 v1.7 시트(옛 수집기): 종류 칸 없음 · hint 없이
  const book = toSheet(example(NOW), { contract: '1.7' })
  const o = await newPage('qa-hint-17', {}, { book })
  await signIn(o.page)
  await boardReady(o.page)
  await o.page.locator('#newReqBtn').click()
  await o.page.locator('#newDrawer').waitFor()
  assert.ok(await o.page.locator('#nrKindField').isHidden())
  await o.page.locator('#nrText').fill('그냥 요청')
  await o.page.locator('#nrSend').click()
  await o.page.locator('#newDrawer').waitFor({ state: 'hidden' })
  assert.equal(o.st.appends[0].body.values[0][4], 'review=none\n\n그냥 요청')
  await o.ctx.close()
})

await check('(v1.8) 닫힌 경우 — 「받은 사건」 쓰기 권한 없음이면 단추 대신 까닭 · 옛 수집기(두 탭 없음)면 칸 · 종 · 20초 읽기 없음', async () => {
  {
    const { ctx, page, st } = await newPage('asks-nowrite', {}, { canWrite: false })
    await signIn(page, ORIGIN + '?space=asks')
    await page.locator('#asksList .q-card').first().waitFor()
    assert.equal(await page.locator('#asksList [data-ask-act]').count(), 0)
    assert.match(await askCard(page, 'A-1205-03').locator('[data-ask-why="write"]').textContent(), /^시트 「받은 사건」에 쓸 수 있는 사람/)
    await page.locator('#spTab-qa').click()
    assert.equal(await page.locator('#qaList [data-qa-act]').count(), 0)
    assert.equal(await page.locator('#qaList [data-qa-why="write"]').count(), 3)
    assert.equal(st.appends.length, 0)
    await ctx.close()
  }
  {
    const book = toSheet(example(NOW), { queues: false, contract: '1.7' })
    const { ctx, page, st } = await newPage('asks-old', {}, { book })
    await signIn(page, ORIGIN + '?space=asks')
    await boardReady(page)
    assert.ok(await page.locator('#spaces').isHidden())
    assert.ok(await page.locator('#bellBtn').isHidden())
    assert.ok(await page.locator('#asksView').isHidden())
    assert.ok(await page.locator('#boardView').isVisible(), '없는 칸을 주소로 열면 보드')
    assert.equal(await page.title(), '소프트웨어 공장')
    const q0 = st.qGets
    await page.clock.fastForward(21000)
    await page.waitForTimeout(200)
    assert.equal(st.qGets, q0, '탭이 없으면 20초 읽기를 하지 않음')
    await ctx.close()
  }
})

await check('(v1.8) 휴대폰 390 · 어두운 화면 — 칸 머리(옆으로 밀기) · 승인 요청 · 질문 카드 · 확인 창 · 토스트가 넘치지 않음', async () => {
  for (const scheme of ['light', 'dark']) {
    const { ctx, page } = await newPage('queues-phone-' + scheme, { viewport: { width: 390, height: 844 }, colorScheme: scheme, isMobile: true, hasTouch: true })
    await signIn(page, ORIGIN + '?space=asks')
    await page.locator('#asksList .q-card').first().waitFor()
    await page.waitForTimeout(200)
    await noOverflow(page, 'asks-phone-' + scheme)
    const w = await page.locator('#asksList .q-card').first().evaluate((n) => n.getBoundingClientRect().right)
    assert.ok(w <= 390, '카드가 화면 안: ' + w)
    await shot(page, `asks-390-${scheme}.png`)
    await askCard(page, 'A-1205-03').locator('[data-ask-act="approve"]').click()
    await page.locator('.cf-box').waitFor()
    await noOverflow(page, 'asks-phone-dialog-' + scheme)
    if (scheme === 'dark') await shot(page, 'asks-390-dialog-dark.png')
    await page.locator('.cf-box [data-confirm="cancel"]').click()
    await page.locator('#spTab-qa').click()
    await page.locator('#qaList .q-card').first().waitFor()
    await noOverflow(page, 'qa-phone-' + scheme)
    await shot(page, `qa-390-${scheme}.png`)
    await ctx.close()
  }
  const { ctx, page } = await newPage('queues-dark-1280', { colorScheme: 'dark' })
  await signIn(page, ORIGIN + '?space=qa')
  await page.locator('#qaList .q-card').first().waitFor()
  await page.waitForTimeout(200)
  await noOverflow(page, 'qa-1280-dark')
  await shot(page, 'qa-1280-dark.png')
  await page.locator('#spTab-asks').click()
  await shot(page, 'asks-1280-dark.png')
  await ctx.close()
})

// 13. (v1.8) 추가 연구 · 기술 검증 — 자세히 보기 단추(design 검토 ~ 끝나기 전 · 아키텍트 · PO) · 새 요청 서랍을 연구 요청으로 · research 사건 · 배지 · 문서 탭
await check('(v1.8) 추가 연구 — 배지(요청됨 · 진행 중 · 끝: 결론) · 단추가 보이는 단계 · 글 필수 · 첨부(드라이브) · research 줄 꼴 · 처리 중 · 쓰던 새 요청은 그대로 · 문서 탭(보고서 먼저 · 근거 접힘)', async () => {
  const { ctx, page, st } = await newPage('research')
  await signIn(page)
  await boardReady(page)
  // 카드 배지
  assert.equal(await page.locator('.kc[data-key="notes/offline-sync"] .pill.rs').textContent(), '연구 끝: 조건부 가능')
  assert.equal(await page.locator('.kc[data-key="notes/offline-sync"] .pill.rs').getAttribute('data-research'), '조건부 가능')
  assert.equal(await page.locator('.kc[data-key="notes/note-tables"] .pill.rs').textContent(), '연구 요청됨')
  assert.equal(await page.locator('.kc[data-key="notes/tag-colors"] .pill.rs').count(), 0)
  // 쓰던 새 요청(닫아도 남는 글)
  await page.locator('#newReqBtn').click()
  await page.locator('#nrText').fill('쓰던 새 요청 글')
  await page.keyboard.press('Escape')
  await page.locator('#newDrawer').waitFor({ state: 'hidden' })
  // spec 검토는 아직 — 칸이 없다
  await page.locator('.kc[data-key="notes/tag-colors"]').click()
  await page.locator('#drawer .detail').waitFor()
  assert.equal(await page.locator('#drawer .rs-box').count(), 0)
  await page.keyboard.press('Escape')
  // design 검토: 상태 줄 + 단추
  await page.locator('.kc[data-key="notes/note-tables"]').click()
  const box = page.locator('#drawer .rs-box[data-rs-box="notes/note-tables"]')
  await box.waitFor()
  assert.equal(await box.locator('[data-rs-state]').getAttribute('data-rs-state'), '요청됨')
  assert.match(await box.locator('[data-rs-state]').textContent(), /^연구 요청됨2026-12-05 20:30 — 작업자가 tech-spike 로 조사를 시작해요$/)
  const btn = box.locator('[data-research-btn]')
  assert.equal(await btn.textContent(), '추가 연구 · 기술 검증 요청')
  await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = b.querySelector('.rs-box').offsetTop - 200 })
  await shot(page, 'research-detail-1280-light.png')
  await btn.click()
  const nr = page.locator('#newDrawer')
  await nr.waitFor()
  assert.ok(await page.locator('.nr-drawer').evaluate((n) => n.classList.contains('nr-research')))
  assert.match(await page.locator('#nrTitle').innerText(), /^추가 연구 · 기술 검증 요청\s*notes\/note-tables — 우려 · 질문을 보내면/)
  for (const id of ['#nrRepo', '#nrKind', '#nrReview', '#nrRec']) assert.ok(await page.locator(id).isHidden(), id + ' 숨김')
  assert.equal(await page.locator('#nrText').inputValue(), '', '연구 글은 새로')
  const send = page.locator('#nrSend')
  assert.equal(await send.textContent(), '연구 요청 보내기')
  assert.ok(await send.isDisabled())
  await page.setInputFiles('#nrFile', [{ name: '표 칸.png', mimeType: 'image/png', buffer: Buffer.from([137, 80, 78, 71, 13, 10, 26, 10, 9]) }])
  assert.ok(await send.isDisabled(), '첨부만으로는 못 보냄 — 글 필수')
  assert.equal(await send.getAttribute('title'), '우려 · 질문 글을 적어야 보낼 수 있어요')
  await page.locator('#nrText').fill('칸 넓히기를 끌어서 하면 휴대폰에서도 되나요?\n다른 편집기는 어떻게 하는지도 궁금해요.')
  assert.ok(!(await send.isDisabled()))
  await shot(page, 'research-drawer-1280-light.png')
  await send.click()
  await nr.waitFor({ state: 'hidden' })
  assert.deepEqual(st.appends[0].body.values[0].slice(1), ['tester@example.com', 'notes/note-tables', 'research',
    '칸 넓히기를 끌어서 하면 휴대폰에서도 되나요?\n다른 편집기는 어떻게 하는지도 궁금해요.\n\n첨부:\n- kind=file mime=image/png 표 칸.png https://drive.google.com/file/d/FILE1/view'])
  assert.match(await page.locator('#toast').textContent(), /^연구 요청을 보냈어요 — 수집기가 1분 안에 작업자에게 전하고/)
  await box.locator('[data-rs-pending]').waitFor()
  assert.equal(await box.locator('[data-research-btn]').count(), 0, '처리 중에는 단추 없음')
  // 쓰던 새 요청은 그대로(저장소 · 종류 다시 보임)
  await page.keyboard.press('Escape')
  await page.locator('#newReqBtn').click()
  await nr.waitFor()
  assert.equal(await page.locator('#nrText').inputValue(), '쓰던 새 요청 글')
  assert.ok(await page.locator('#nrRepo').isVisible())
  assert.equal(await page.locator('#nrFiles li').count(), 0)
  assert.ok(!(await page.locator('.nr-drawer').evaluate((n) => n.classList.contains('nr-research'))))
  await page.keyboard.press('Escape')
  // 수집기: 받음 → 작업자가 tech-spike 시작(진행 중)
  const ev = st.book['받은 사건']; const r = ev[ev.length - 1]
  r[5] = kstIso(NOW + 30000); r[6] = '연구 요청 받음 — 작업자가 조사해 research/ 에 보고서를 남김'
  const row = st.book['변경'].find((x) => x[0] === 'notes/note-tables')
  row[28] = '진행 중 · 2026-12-05 21:05 · table-resize'
  await page.clock.fastForward(61000)
  await page.waitForFunction(() => (document.querySelector('.kc[data-key="notes/note-tables"] .pill.rs') || {}).textContent === '연구 진행 중')
  // 문서 탭: design 다음에 「연구 · crdt-merge」 — 보고서 먼저, 근거(brief · web · codex)는 접어서
  await page.locator('.kc[data-key="notes/offline-sync"]').click()
  await page.locator('#drawer .tab[data-tab="tasks"]').waitFor()
  assert.deepEqual(await page.$$eval('#drawer .tab', (n) => n.map((t) => t.textContent)), ['결과', 'proposal', 'design', 'spec', '연구 · crdt-merge', 'tasks', '더 보기'])
  await page.locator('#drawer .tab', { hasText: '연구 · crdt-merge' }).click()
  const panel = page.locator('#drawer .d-panel:not([hidden]) .doc-panel')
  assert.match(await panel.locator('.md').first().textContent(), /^연구 — 문단 단위 자동 합치기\(CRDT\)[\s\S]*결론: 조건부 가능/)
  assert.equal(await panel.locator('.md').first().locator('table').count(), 1)
  assert.deepEqual(await panel.locator('.rs-sub').evaluateAll((n) => n.map((d) => [d.dataset.rsSub, d.open])), [['brief.md', false], ['web.md', false], ['codex.md', false]])
  await panel.locator('.rs-sub[data-rs-sub="web.md"] > summary').click()
  assert.match(await panel.locator('.rs-sub[data-rs-sub="web.md"] .md').textContent(), /Yjs · Automerge/)
  assert.equal(await page.locator('#drawer .rs-box [data-rs-state]').getAttribute('data-rs-state'), '조건부 가능')
  await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = b.querySelector('.docs').offsetTop - 80 })
  await shot(page, 'research-docs-1280-light.png')
  await noOverflow(page, 'research-1280')
  await ctx.close()
})

await check('(v1.8) 추가 연구 — 닫힌 경우: UI/UX 만 있는 사람 · 약속 v1.7 시트(옛 수집기) · 끝난 change · 휴대폰 390(어두운 화면)에서 서랍이 넘치지 않음', async () => {
  {
    const { ctx, page } = await newPage('research-ux', {}, { who: { email: 'reviewer@example.com', hd: 'example.com', name: '민서', email_verified: true } })
    await signIn(page, ORIGIN + '?open=' + encodeURIComponent('notes/note-tables'))
    const box = page.locator('#drawer .rs-box')
    await box.waitFor()
    assert.equal(await box.locator('[data-research-btn]').count(), 0)
    assert.equal(await box.locator('[data-rs-why]').getAttribute('data-rs-why'), 'role')
    assert.equal(await box.locator('[data-rs-why]').textContent(), '아키텍트 · PO 만 요청할 수 있어요 — 역할은 시트 주인이 「역할」 탭에 넣어요.')
    await ctx.close()
  }
  {
    const book = toSheet(example(NOW), { contract: '1.7' })
    const { ctx, page } = await newPage('research-17', {}, { book })
    await signIn(page, ORIGIN + '?open=' + encodeURIComponent('notes/note-tables'))
    const box = page.locator('#drawer .rs-box')
    await box.waitFor()
    assert.equal(await box.locator('[data-rs-why]').getAttribute('data-rs-why'), 'contract')
    await page.keyboard.press('Escape')
    // 끝난 change(종료)에는 칸이 없다
    await page.locator('.kc[data-key="notes/dark-theme-tokens"]').click()
    await page.locator('#drawer .detail').waitFor()
    assert.equal(await page.locator('#drawer .rs-box').count(), 0)
    await ctx.close()
  }
  const { ctx, page } = await newPage('research-phone', { viewport: { width: 390, height: 844 }, colorScheme: 'dark', isMobile: true, hasTouch: true })
  await signIn(page, ORIGIN + '?open=' + encodeURIComponent('notes/note-tables'))
  await page.locator('#drawer [data-research-btn]').waitFor()
  await page.locator('#drawer [data-research-btn]').click()
  await page.locator('#newDrawer').waitFor()
  await page.locator('#nrText').fill('칸 넓히기를 휴대폰에서 손가락으로 끌 수 있나요? 길게 누르면 메뉴가 뜨는 것과 겹치지 않나요?')
  await page.locator('.nr-drawer').evaluate((n) => Promise.all(n.getAnimations().map((x) => x.finished))) // 미끄러져 들어오는 동안 재지 않는다
  await page.waitForTimeout(200)
  await noOverflow(page, 'research-phone-drawer')
  const w = await page.locator('.nr-drawer').evaluate((n) => n.getBoundingClientRect().right)
  assert.ok(w <= 390, '서랍이 화면 안: ' + w)
  await shot(page, 'research-390-dark.png')
  await ctx.close()
})

// 13b. (v1.10) 영상 만들기 — 영상이 없는 change(구현 중 ~ 끝나기 전)의 자세히 보기 「영상」에 단추 → video 사건 → 「영상 만들기」 칸 상태 → 영상이 채워지면 썸네일
await check('(v1.10) 영상 만들기 — 카드 배지 · 영상 없는 change 의 단추 · 확인 창(덧붙일 말) → video 줄 꼴 · 처리 중 · 만드는 중 · 채워지면 썸네일 · 영상 있는 change · 종료 change 에는 단추 없음', async () => {
  const { ctx, page, st } = await newPage('video')
  await signIn(page)
  await boardReady(page)
  // 카드: 만드는 중 배지 · 요청 없는 change 는 배지 없음 · 영상 있는 change 는 ▶ N
  assert.equal(await page.locator('.kc[data-key="notes/export-pdf"] .pill.vr').textContent(), '▶ 만드는 중')
  assert.equal(await page.locator('.kc[data-key="notes/attachment-size-limit"] .pill.vr').count(), 0)
  assert.equal(await page.locator('.kc[data-key="notes/search-index-rebuild"] [data-videos]').getAttribute('data-videos'), '1')
  // 영상이 있는 change: 썸네일만(단추 없음)
  await page.locator('.kc[data-key="notes/search-index-rebuild"]').click()
  await page.locator('#drawer .vthumbs').waitFor()
  assert.equal(await page.locator('#drawer .vr-box').count(), 0)
  await page.keyboard.press('Escape')
  // 만드는 중: 상태 줄만(단추 없음)
  await page.locator('.kc[data-key="notes/export-pdf"]').click()
  const busy = page.locator('#drawer .vr-box[data-vr-box="notes/export-pdf"]')
  await busy.waitFor()
  assert.equal(await busy.locator('[data-vr-state]').getAttribute('data-vr-state'), '만드는 중')
  assert.match(await busy.locator('[data-vr-state]').textContent(), /^▶ 만드는 중2026-12-08 03:35 — 시험 화면 사진 · 데모 영상 · 구현 설명 영상을 만드는 중/)
  assert.equal(await busy.locator('[data-video-btn]').count(), 0)
  await page.keyboard.press('Escape')
  // 영상 없음 · 요청 없음(병합 실패): 안내 + 「영상 만들기」
  await page.locator('.kc[data-key="notes/attachment-size-limit"]').click()
  const box = page.locator('#drawer .vr-box[data-vr-box="notes/attachment-size-limit"]')
  await box.waitFor()
  assert.equal(await box.locator('[data-vr-state]').getAttribute('data-vr-state'), 'none')
  assert.match(await box.locator('[data-vr-state]').textContent(), /^아직 영상이 없어요\. 「영상 만들기」를 누르면/)
  const btn = box.locator('[data-video-btn]')
  assert.equal(await btn.textContent(), '영상 만들기')
  await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = b.querySelector('.vr-box').offsetTop - 200 })
  await shot(page, 'video-detail-1280-light.png')
  await btn.click()
  const cf = page.locator('.cf-box')
  await cf.waitFor()
  assert.match(await cf.textContent(), /notes\/attachment-size-limit 의 시험을 돌리며 화면을 찍고, 데모 영상과 구현 설명 영상/)
  assert.equal(await cf.locator('[data-confirm="ok"]').textContent(), '영상 만들기 보내기')
  await cf.locator('textarea').fill('휴대폰 화면도 넣어 주세요')
  await shot(page, 'video-confirm-1280-light.png')
  await cf.locator('[data-confirm="ok"]').click()
  await cf.waitFor({ state: 'detached' })
  await page.waitForFunction(() => /보냈어요|보내지 못했어요/.test((document.querySelector('#drawer .act-msg') || {}).textContent || ''))
  assert.match(await page.locator('#drawer .act-msg').first().textContent(), /^「영상 만들기」 보냈어요/)
  await box.locator('[data-vr-pending]').waitFor()
  assert.deepEqual(st.appends[0].body.values[0].slice(1), ['tester@example.com', 'notes/attachment-size-limit', 'video', '휴대폰 화면도 넣어 주세요'])
  assert.equal(await box.locator('[data-video-btn]').count(), 0, '처리 중에는 단추 없음')
  // 수집기: 받음 → 작업자가 만드는 중
  const ev = st.book['받은 사건']; const r = ev[ev.length - 1]
  r[5] = kstIso(NOW + 30000); r[6] = '영상 만들기 받음 — 작업자가 시험 화면을 찍고 데모 · 구현 설명 영상을 만들어 「## 영상」에 채움'
  const row = st.book['변경'].find((x) => x[0] === 'notes/attachment-size-limit')
  assert.equal(row[30], '없음')
  row[30] = '만드는 중 · 2026-12-08 04:00 · 에이전트가 녹화'
  await page.clock.fastForward(61000)
  await page.waitForFunction(() => (document.querySelector('.kc[data-key="notes/attachment-size-limit"] .pill.vr') || {}).textContent === '▶ 만드는 중')
  await page.waitForFunction(() => (document.querySelector('#drawer .vr-box [data-vr-state]') || {}).dataset?.vrState === '만드는 중')
  // 다 되면(「## 영상」에 링크) → 카드 ▶ 2 · 다시 열면 썸네일
  row[16] = 'vidDemo0001 데모\nvidExpl0002 구현 설명'; row[30] = '있음 · 2편'
  await page.clock.fastForward(61000)
  await page.waitForFunction(() => (document.querySelector('.kc[data-key="notes/attachment-size-limit"] [data-videos]') || {}).dataset?.videos === '2')
  // (2026-12-25) 다시 읽은 뒤 카드 위에도 대표 영상 썸네일(데모 · +1)
  const vt = page.locator('.kb-li:has(> .kc[data-key="notes/attachment-size-limit"]) > .kc-vt')
  assert.equal(await vt.getAttribute('data-kc-video'), 'vidDemo0001')
  assert.equal(await vt.locator('.kc-vt-more').textContent(), '+1')
  await page.keyboard.press('Escape')
  await page.locator('.kc[data-key="notes/attachment-size-limit"]').click()
  await page.locator('#drawer .vthumbs .vcard').first().waitFor()
  assert.equal(await page.locator('#drawer .vthumbs .vcard').count(), 2)
  assert.equal(await page.locator('#drawer .vr-box').count(), 0)
  await page.keyboard.press('Escape')
  // 끝난 change(종료)에는 칸이 없다
  await page.locator('.kc[data-key="notes/dark-theme-tokens"]').click()
  await page.locator('#drawer .detail').waitFor()
  assert.equal(await page.locator('#drawer .vr-box').count(), 0)
  await noOverflow(page, 'video-1280')
  await ctx.close()
})

await check('(v1.10) 영상 만들기 — 닫힌 경우: 못 만듦(다시 만들기) · 거절된 사건 까닭 · 약속 1.9 시트(칸 숨김) · 휴대폰 390(어두운 화면)', async () => {
  {
    const data = example(NOW)
    data.snapshot.changes.find((c) => c.key === 'notes/attachment-size-limit').videoReq = { state: '못 만듦', at: '2026-12-08 04:10', note: 'Docker 꺼짐' }
    const { ctx, page } = await newPage('video-fail', {}, { book: toSheet(data) })
    await signIn(page, ORIGIN + '?open=' + encodeURIComponent('notes/attachment-size-limit'))
    const box = page.locator('#drawer .vr-box')
    await box.waitFor()
    assert.equal(await box.locator('[data-vr-state]').getAttribute('data-vr-state'), '못 만듦')
    assert.match(await box.locator('[data-vr-state]').textContent(), /2026-12-08 04:10 · Docker 꺼짐 — 다시 요청할 수 있어요$/)
    assert.equal(await box.locator('[data-video-btn]').textContent(), '영상 다시 만들기')
    await ctx.close()
  }
  {
    const book = toSheet(example(NOW), { contract: '1.9' })
    const { ctx, page } = await newPage('video-19', {}, { book })
    await signIn(page, ORIGIN + '?open=' + encodeURIComponent('notes/attachment-size-limit'))
    await page.locator('#drawer .detail').waitFor()
    assert.equal(await page.locator('#drawer .vr-box').count(), 0, '옛 수집기 시트에는 칸 없음')
    await ctx.close()
  }
  const { ctx, page } = await newPage('video-phone', { viewport: { width: 390, height: 844 }, colorScheme: 'dark', isMobile: true, hasTouch: true })
  await signIn(page, ORIGIN + '?open=' + encodeURIComponent('notes/attachment-size-limit'))
  await page.locator('#drawer [data-video-btn]').waitFor()
  await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = b.querySelector('.vr-box').offsetTop - 160 })
  await page.waitForTimeout(200)
  await noOverflow(page, 'video-phone')
  await shot(page, 'video-390-dark.png')
  await page.locator('#drawer [data-video-btn]').click()
  await page.locator('.cf-box').waitFor()
  await noOverflow(page, 'video-phone-confirm')
  await shot(page, 'video-confirm-390-dark.png')
  await ctx.close()
})

// 14. (v1.9) 마케팅 · 홍보 — Accept 반영이 끝난 「종료」 change 에 「마케팅 · 홍보 진행」 · 「홍보 안 함」(PO). 상태는 질문 큐(분류 「마케팅」)에서
const MK_KEYS = { 'notes/share-links': 'req', 'notes/quick-search': 'make', 'notes/image-paste': 'preview', 'notes/word-count': 'done', 'book/welcome-kit': 'skip', 'book/search-index': 'fail' }
const mkBook = (opt) => toSheet(marketingExample(NOW), opt)
// 사진용: 첫 읽기 토스트를 걷고, 서랍이 미끄러져 들어오는 것(slidein)이 끝나기를 기다린 뒤 그 칸을 서랍 위쪽에
const mkShotPrep = async (page, sel, top = 90) => {
  await page.evaluate(() => { const t = document.getElementById('toast'); if (t) t.hidden = true })
  await page.waitForTimeout(450)
  if (sel) await page.locator('#drawerBody').evaluate((b, a) => { const n = b.querySelector(a[0]); if (n) b.scrollTop += n.getBoundingClientRect().top - b.getBoundingClientRect().top - a[1] }, [sel, top])
}
await check('(v1.9) 마케팅 · 홍보 — 종료 카드에만 줄 · 배지 여섯 상태 · 확인 창(고르기 · 글 · 바로 올리기 켬/끔) → marketing 줄 꼴 · 처리 중 → 요청됨', async () => {
  const { ctx, page, st } = await newPage('marketing', {}, { book: mkBook() })
  await signIn(page)
  await boardReady(page)
  // 단추 줄은 종료 열에만 — 아직 정하지 않은 것(어두운 화면 색 정리) · 못 함(다시)만. 반영이 멈춘 종료(동기화 다시 시도)는 줄도 배지도 없음
  assert.equal(await page.locator('.kb-col:not([data-stage="종료"]) .kc-mk:not(.kc-rv)').count(), 0)
  assert.deepEqual((await page.locator('.kb-col[data-stage="종료"] .kc-mk:not([hidden])').evaluateAll((n) => n.map((x) => x.dataset.mkRow))).sort(), ['book/search-index', 'notes/dark-theme-tokens'])
  for (const [k, v] of Object.entries(MK_KEYS)) assert.equal(await page.locator(`.kc[data-key="${k}"] .pill.mk`).getAttribute('data-mk'), v, k)
  assert.equal(await page.locator('.kc[data-key="notes/sync-retry"] .pill.mk').count(), 0, '반영이 멈춘 종료 change')
  assert.equal(await page.locator('.kc[data-key="notes/dark-theme-tokens"] .pill.mk').count(), 0, '정할 수 있는 사람에게는 배지 대신 단추')
  assert.equal(await page.locator('.kc[data-key="notes/image-paste"] .pill.mk').textContent(), '홍보 미리 보기')
  assert.equal(await page.locator('.kc[data-key="notes/word-count"] .pill.mk').textContent(), '홈페이지 반영됨')
  const row = page.locator('.kc-mk[data-mk-row="notes/dark-theme-tokens"]')
  assert.equal(await row.locator('.kc-mk-lead').textContent(), '홍보할까요?')
  assert.equal(await page.locator('.kc-mk[data-mk-row="book/search-index"] .kc-mk-lead').textContent(), '홍보 다시')
  await page.locator('.kb-wrap').evaluate((w) => { const col = w.querySelector('.kb-col[data-stage="종료"]'); w.scrollLeft = col.offsetLeft - 520 })
  await page.evaluate(() => { const n = document.querySelector('.kc-mk[data-mk-row="notes/dark-theme-tokens"]'); window.scrollBy(0, n.getBoundingClientRect().bottom - window.innerHeight + 24) })
  await mkShotPrep(page)
  await shot(page, 'marketing-board-1280.png')
  // 확인 창: 블로그 · 메인 카드가 기본으로 골라져 있고, 바로 올리기는 켜져 있다
  await row.locator('[data-mk-act="marketing"]').click()
  const box = page.locator('.cf-box')
  await box.waitFor()
  assert.equal(await box.locator('h4').textContent(), '마케팅 · 홍보 진행 — notes/dark-theme-tokens')
  // (v1.12) 튜토리얼 반영 — Accept 때 홈페이지를 반영하지 않은 change 라 기본으로 켬
  assert.deepEqual(await box.locator('[data-mk-item]').evaluateAll((n) => n.map((x) => [x.value, x.checked])), [['blog', true], ['card', true], ['tutorial', true], ['shorts', false], ['product', false]])
  assert.match(await box.locator('label.mk-check:has([data-mk-item="tutorial"])').textContent(), /튜토리얼 반영.*따라 하기 · 화면 그림 · 장 영상/)
  assert.ok(await box.locator('[data-mk-auto]').isChecked())
  assert.match(await box.locator('[data-mk-auto-sub]').textContent(), /바로 올려요/)
  const ok = box.locator('[data-confirm="ok"]')
  await box.locator('[data-mk-item="blog"]').uncheck()
  await box.locator('[data-mk-item="card"]').uncheck()
  await box.locator('[data-mk-item="tutorial"]').uncheck()
  assert.ok(await ok.isDisabled(), '하나도 고르지 않으면 못 보냄')
  assert.equal(await box.locator('[data-need]').textContent(), '하나 이상 골라야 보낼 수 있어요.')
  await box.locator('[data-mk-item="blog"]').check()
  await box.locator('[data-mk-item="shorts"]').check()
  assert.ok(!(await ok.isDisabled()))
  assert.ok(await box.locator('[data-need]').isHidden())
  await box.locator('[data-mk-auto]').uncheck()
  assert.match(await box.locator('[data-mk-auto-sub]').textContent(), /승인 요청」으로 물어요/)
  await box.locator('textarea').fill('밤에 쓰는 개발자에게 — 눈이 덜 피로하다는 점')
  await shot(page, 'marketing-dialog-1280-light.png')
  await ok.click()
  await box.waitFor({ state: 'hidden' })
  await page.waitForFunction(() => document.querySelector('.kc[data-key="notes/dark-theme-tokens"] .pill.mk[data-mk="pending"]'))
  assert.deepEqual(st.appends[0].body.values[0].slice(1), ['tester@example.com', 'notes/dark-theme-tokens', 'marketing', 'items=blog,shorts auto=off\n밤에 쓰는 개발자에게 — 눈이 덜 피로하다는 점'])
  assert.ok(await page.locator('.kc-mk[data-mk-row="notes/dark-theme-tokens"]').isHidden(), '보낸 뒤에는 단추 줄을 닫는다')
  // 수집기: 받음 → 질문 큐에 마케팅 항목(접수) → 요청됨
  const ev = st.book['받은 사건']; const r = ev[ev.length - 1]
  r[5] = kstIso(NOW + 30000); r[6] = '홍보 요청 받음 — Q-1205-10 · 올리기 전에 미리 보기로 승인 요청'
  st.book['질문'].splice(1, 0, ['Q-1205-10', kstIso(NOW + 30000), '대시보드', '마케팅', '홍보 · notes/dark-theme-tokens — 어두운 화면 색 정리\n- 할 것: 블로그 글(한 · 영) · 쇼츠 영상(세로)\n- 홈페이지: 올리기 전에 미리 보기로 승인 요청\n- 강조할 점 · 대상 독자: 밤에 쓰는 개발자에게 — 눈이 덜 피로하다는 점',
    '', '접수', '아니오', '', '', 'change notes/dark-theme-tokens', '', '', 'notes/dark-theme-tokens', ''])
  await page.clock.fastForward(61000)
  await page.waitForFunction(() => (document.querySelector('.kc[data-key="notes/dark-theme-tokens"] .pill.mk') || {}).dataset?.mk === 'req')
  await page.locator('.kc[data-key="notes/dark-theme-tokens"]').click()
  const mb = page.locator('#drawer .mk-box[data-mk-box="notes/dark-theme-tokens"]')
  await mb.waitFor()
  assert.equal(await mb.locator('[data-mk-state]').getAttribute('data-mk-state'), 'req')
  assert.match(await mb.locator('.mk-req').textContent(), /할 것: 블로그 글\(한 · 영\) · 쇼츠 영상\(세로\)/)
  assert.equal(await mb.locator('[data-mk-act]').count(), 0, '정한 뒤에는 단추 없음')
  assert.equal(await mb.locator('[data-mk-qa]').textContent(), 'Q-1205-10')
  await noOverflow(page, 'marketing-1280')
  await ctx.close()
})

await check('(v1.12) 마케팅 · 홍보 — 「튜토리얼 반영」: 홈페이지를 이미 반영한 change 는 기본으로 끔 · 약속 1.11 시트에는 없음', async () => {
  for (const [contract, homepage, want] of [['1.12', true, [['blog', true], ['card', true], ['tutorial', false], ['shorts', false], ['product', false]]],
    ['1.11', false, [['blog', true], ['card', true], ['shorts', false], ['product', false]]]]) {
    const ex = marketingExample(NOW)
    const c = ex.snapshot.changes.find((x) => x.key === 'notes/dark-theme-tokens')
    if (homepage) c.deploy = { items: [{ kind: 'homepage', target: 'notes-tutorial', phase: 'post', state: 'done', note: '튜토리얼 3장' }], error: null }
    const { ctx, page, st } = await newPage('marketing-tutorial-' + contract, {}, { book: toSheet(ex, { contract }) })
    await signIn(page)
    await boardReady(page)
    await page.locator('.kc-mk[data-mk-row="notes/dark-theme-tokens"] [data-mk-act="marketing"]').click()
    const box = page.locator('.cf-box')
    await box.waitFor()
    assert.deepEqual(await box.locator('[data-mk-item]').evaluateAll((n) => n.map((x) => [x.value, x.checked])), want, contract)
    if (homepage) {
      assert.match(await box.locator('label.mk-check:has([data-mk-item="tutorial"])').textContent(), /이미 반영했어요/)
      await shot(page, 'marketing-dialog-tutorial-1280.png')
      await box.locator('[data-mk-item="tutorial"]').check()
      await box.locator('[data-confirm="ok"]').click()
      await box.waitFor({ state: 'hidden' })
      await page.waitForFunction(() => document.querySelector('.kc[data-key="notes/dark-theme-tokens"] .pill.mk[data-mk="pending"]'))
      assert.match(st.appends[0].body.values[0][4], /^items=blog,card,tutorial auto=on/)
    }
    await ctx.close()
  }
})

await check('(v1.9) 마케팅 · 홍보 — 자세히 보기: 미리 보기(걸린 승인 요청) · 홈페이지 반영됨(링크) · 못 함(다시 · 홍보 안 함 보내기) · 안 함 · 질문 칸의 마케팅 항목', async () => {
  const { ctx, page, st } = await newPage('marketing-detail', {}, { book: mkBook() })
  await signIn(page, ORIGIN + '?open=' + encodeURIComponent('notes/image-paste'))
  const mb = page.locator('#drawer .mk-box[data-mk-box="notes/image-paste"]')
  await mb.waitFor()
  assert.equal(await mb.locator('[data-mk-state]').getAttribute('data-mk-state'), 'preview')
  assert.equal(await mb.locator('[data-mk-ask]').textContent(), 'A-1205-09')
  assert.ok(await page.locator('#drawer .ask-box .q-card[data-ask="A-1205-09"]').isVisible(), '걸린 승인 요청은 자세히 보기 위에서 바로 답한다')
  await mkShotPrep(page, '.mk-box', 70)
  await shot(page, 'marketing-detail-preview-1280-light.png')
  await page.keyboard.press('Escape')
  // 홈페이지 반영됨 — 작업자 답 · 링크
  await page.locator('.kc[data-key="notes/word-count"]').click()
  const md = page.locator('#drawer .mk-box[data-mk-box="notes/word-count"]')
  await md.waitFor()
  assert.equal(await md.locator('[data-mk-state]').getAttribute('data-mk-state'), 'done')
  assert.deepEqual(await md.locator('.mk-links a').evaluateAll((n) => n.map((a) => a.getAttribute('href'))), ['https://www.example.com/blog/word-count', 'https://www.example.com/'])
  assert.equal(await md.locator('[data-mk-act]').count(), 0)
  await mkShotPrep(page, '.mk-box', 70)
  await shot(page, 'marketing-detail-done-1280-light.png')
  await page.keyboard.press('Escape')
  // 안 함 — 까닭
  await page.locator('.kc[data-key="book/welcome-kit"]').click()
  const ms = page.locator('#drawer .mk-box[data-mk-box="book/welcome-kit"]')
  await ms.waitFor()
  assert.equal(await ms.locator('[data-mk-state]').getAttribute('data-mk-state'), 'skip')
  assert.match(await ms.locator('[data-mk-ans="skip"]').textContent(), /사내 문서라 밖에 알릴 것이 없어요/)
  await page.keyboard.press('Escape')
  // 반영이 멈춘 종료 — 칸 없음
  await page.locator('.kc[data-key="notes/sync-retry"]').click()
  await page.locator('#drawer .detail').waitFor()
  assert.equal(await page.locator('#drawer .mk-box').count(), 0)
  await page.keyboard.press('Escape')
  // 못 함 — 까닭 · 다시 정할 수 있음 → 홍보 안 함 보내기
  await page.locator('.kc[data-key="book/search-index"]').click()
  const mf = page.locator('#drawer .mk-box[data-mk-box="book/search-index"]')
  await mf.waitFor()
  assert.equal(await mf.locator('[data-mk-state]').getAttribute('data-mk-state'), 'fail')
  assert.match(await mf.locator('.mk-ans.bad').textContent(), /쇼츠 녹화 도구가 멈췄어요/)
  await mf.locator('[data-mk-act="marketing-skip"]').click()
  const box = page.locator('.cf-box')
  await box.waitFor()
  assert.equal(await box.locator('h4').textContent(), '홍보 안 함 — book/search-index')
  assert.ok(!(await box.locator('[data-confirm="ok"]').isDisabled()), '까닭은 선택')
  await box.locator('textarea').fill('다음 달 묶음 소식에 넣어요')
  await box.locator('[data-confirm="ok"]').click()
  await box.waitFor({ state: 'hidden' })
  await mf.locator('[data-mk-state="pending"]').waitFor()
  assert.deepEqual(st.appends[0].body.values[0].slice(1), ['tester@example.com', 'book/search-index', 'marketing-skip', '다음 달 묶음 소식에 넣어요'])
  assert.equal(await mf.locator('[data-mk-act]').count(), 0)
  // 수집기가 받지 않으면 까닭을 보인다
  const ev = st.book['받은 사건']; const r = ev[ev.length - 1]
  r[5] = kstIso(NOW + 30000); r[6] = '거절: 이미 정함 — Q-1205-11(요청됨)'
  await page.clock.fastForward(61000)
  await mf.locator('[data-mk-bad]').waitFor()
  assert.equal(await mf.locator('[data-mk-bad]').textContent(), '홍보 안 함 를 받지 않았어요 — 거절: 이미 정함 — Q-1205-11(요청됨)')
  await page.keyboard.press('Escape')
  // 질문 칸: 분류 「마케팅」(다른 색) · 확인함만(다시 묻기 · change 로 바꾸기 없음) · 홍보할 change
  await page.locator('#spTab-qa').click()
  const q6 = page.locator('#qaList .qa[data-qa="Q-1205-06"]')
  await q6.waitFor()
  assert.equal(await q6.locator('.pill.cls-m').textContent(), '마케팅')
  assert.deepEqual(await q6.locator('[data-qa-act]').evaluateAll((n) => n.map((b) => b.dataset.qaAct)), ['qa-ack'])
  assert.match(await q6.locator('.q-change').textContent(), /^홍보할 change/)
  assert.deepEqual(await page.locator('#qaList .qa[data-qa="Q-1205-08"] [data-qa-act]').count(), 0, '만드는 중인 마케팅 항목은 단추 없음')
  assert.equal(await page.locator('#qaList .qa[data-qa="Q-1205-03"] [data-qa-act="qa-reclass"]').count(), 1, '다른 분류는 그대로')
  await page.locator('#qaDone > summary').click()
  assert.equal(await page.locator('#qaDoneList .qa[data-qa="Q-1204-09"] .pill[data-qa-status="못 함"]').count(), 1)
  assert.equal(await page.locator('#qaDoneList .qa[data-qa="Q-1205-05"] .pill[data-qa-status="안 함"]').count(), 1)
  await mkShotPrep(page)
  await shot(page, 'qa-marketing-1280-light.png')
  await noOverflow(page, 'marketing-detail')
  await ctx.close()
})

await check('(v1.9) 마케팅 · 홍보 — 닫힌 경우: PO 아님(배지 「홍보 정하기 전」 · 까닭) · 약속 1.8 시트(줄 숨김) · 반영 진행 중(줄 없음) · 휴대폰 390 어두운 화면', async () => {
  {
    const { ctx, page } = await newPage('marketing-ux', {}, { book: mkBook(), who: { email: 'reviewer@example.com', hd: 'example.com', name: '민서', email_verified: true } })
    await signIn(page)
    await boardReady(page)
    assert.equal(await page.locator('.kc-mk:not(.kc-rv):not([hidden])').count(), 0)
    assert.equal(await page.locator('.kc[data-key="notes/dark-theme-tokens"] .pill.mk').getAttribute('data-mk'), 'open')
    await page.locator('.kc[data-key="notes/dark-theme-tokens"]').click()
    const mb = page.locator('#drawer .mk-box')
    await mb.waitFor()
    assert.equal(await mb.locator('[data-mk-act]').count(), 0)
    assert.equal(await mb.locator('[data-mk-why]').getAttribute('data-mk-why'), 'role')
    assert.equal(await mb.locator('[data-mk-why]').textContent(), '홍보는 PO 만 정할 수 있어요(Accept 와 같아요) — 역할은 시트 주인이 「역할」 탭에 넣어요.')
    await ctx.close()
  }
  {
    const { ctx, page } = await newPage('marketing-18', {}, { book: mkBook({ contract: '1.8' }) })
    await signIn(page)
    await boardReady(page)
    assert.equal(await page.locator('.pill.mk').count(), 0, '옛 수집기 시트에는 홍보 줄이 없다')
    assert.equal(await page.locator('.kc-mk:not(.kc-rv):not([hidden])').count(), 0)
    await page.locator('.kc[data-key="notes/dark-theme-tokens"]').click()
    await page.locator('#drawer .detail').waitFor()
    assert.equal(await page.locator('#drawer .mk-box').count(), 0)
    await ctx.close()
  }
  {
    const ex = marketingExample(NOW)
    const dt = ex.snapshot.changes.find((c) => c.key === 'notes/dark-theme-tokens')
    dt.action = { kind: 'accept', step: 'post', result: '진행 중 — 병합됨 9f8e7d6 · 병합 뒤 반영 차례(홈페이지 notes-tutorial)', at: kstIso(NOW - 60000) }
    dt.deploy = { items: [{ kind: 'homepage', target: 'notes-tutorial', phase: 'post', state: 'run', note: '' }], error: null }
    const { ctx, page } = await newPage('marketing-run', {}, { book: toSheet(ex) })
    await signIn(page)
    await boardReady(page)
    assert.ok(await page.locator('.kc-mk[data-mk-row="notes/dark-theme-tokens"]').isHidden(), '반영 진행 중에는 줄 없음')
    assert.equal(await page.locator('.kc[data-key="notes/dark-theme-tokens"] .pill.mk').count(), 0)
    await ctx.close()
  }
  const { ctx, page } = await newPage('marketing-phone', { viewport: { width: 390, height: 844 }, colorScheme: 'dark', isMobile: true, hasTouch: true }, { book: mkBook() })
  await signIn(page, ORIGIN + '?open=' + encodeURIComponent('notes/dark-theme-tokens'))
  const mb = page.locator('#drawer .mk-box')
  await mb.waitFor()
  await mkShotPrep(page, '.mk-box', 200)
  await noOverflow(page, 'marketing-phone')
  await shot(page, 'marketing-390-dark.png')
  await mb.locator('[data-mk-act="marketing"]').click()
  const box = page.locator('.cf-box')
  await box.waitFor()
  await box.locator('textarea').fill('밤에 쓰는 개발자에게')
  const r = await box.evaluate((n) => { const b = n.getBoundingClientRect(); return [b.left, b.right, b.bottom, n.scrollHeight > n.clientHeight ? 'scroll' : 'fit'] })
  assert.ok(r[0] >= 0 && r[1] <= 390 && r[2] <= 844, '확인 창이 화면 안: ' + r)
  await noOverflow(page, 'marketing-phone-dialog')
  await shot(page, 'marketing-390-dark-dialog.png')
  await box.locator('[data-confirm="cancel"]').click()
  // 보드 카드 아래 줄(종료 열로 밀어서)
  await page.keyboard.press('Escape')
  await page.locator('.kc-mk[data-mk-row="notes/dark-theme-tokens"]').scrollIntoViewIfNeeded()
  await mkShotPrep(page)
  await noOverflow(page, 'marketing-phone-board')
  const w = await page.locator('.kc-mk[data-mk-row="notes/dark-theme-tokens"]').evaluate((n) => [n.scrollWidth, n.clientWidth])
  assert.ok(w[0] <= w[1] + 1, '단추 줄이 넘치지 않음: ' + w)
  await shot(page, 'marketing-390-dark-board.png')
  await ctx.close()
})

// 11. 미리 보기판: 로그인 없이 스냅숏 JSON — 빌드 인자로만, 공개 위치엔 안 씀

// (v1.13) 통계 보기 — 유형별 · 재작업 · 사람 · 영상 · 검수자 평가 · 거르기(기간 · 요청자 · 유형 · 저장소) · 카드 유형 · 재작업 배지
const STATS_EX = () => statsExample(NOW)
function statsExpect(filter = () => true) {
  const st = STATS_EX().stats.filter(filter)
  const byType = {}
  for (const e of st) {
    const t = e.type || '유형 없음'
    const g = byType[t] = byType[t] || { n: 0, rw: 0, res: 0, rwres: 0, has: 0, del: 0, old: 0 }
    const rw = !!e.rounds
    g.n++; if (rw) g.rw++
    if (e.firstResultAt) { g.res++; if (rw) g.rwres++ }
    const v = e.video.split(' · ')
    if (parseInt(v[0], 10) > 0) g.has++
    g.old += parseInt(v[1].replace('이전 ', ''), 10)
    if (v[4] === '제작 파일 지움') g.del++
  }
  return { n: st.length, byType }
}
await check('(v1.13) 통계 보기 — 유형별 건수 · 재작업률 · 재작업이 많은 change · 주별 재작업률 · 사람 · 영상 · 검수자 평가 · 읽는 법 · 막대 누르면 거르기', async () => {
  const { ctx, page } = await newPage('stats', {}, { book: toSheet(STATS_EX(), { contract: '1.13' }) })
  await signIn(page)
  await boardReady(page)
  // 카드: 유형 · 재작업 배지
  assert.equal(await page.locator('.kc[data-key="notes/attachment-size-limit"] .pill.type').textContent(), '결함 수정')
  assert.equal(await page.locator('.kc[data-key="notes/attachment-size-limit"] .pill.rw').textContent(), '↺ 2')
  assert.equal(await page.locator('.kc[data-key="notes/offline-sync"] .pill.rw').count(), 0)
  assert.ok(await page.locator('#statsViewBtn').isVisible())
  assert.ok(await page.locator('#typeSelWrap').isVisible())
  assert.ok(await page.locator('#requesterSelWrap').isVisible())
  assert.ok(await page.locator('#periodSeg').isHidden(), '기간은 통계 보기에서만')
  await hideToast(page)
  await shot(page, 'board-types-1280.png')
  // 보드도 유형으로 거른다
  await page.selectOption('#typeSel', '결함 수정')
  const want = STATS_EX().snapshot.changes.filter((c) => c.type === '결함 수정').map((c) => c.key).sort()
  assert.deepEqual((await page.locator('.kc').evaluateAll((n) => n.map((x) => x.getAttribute('data-key')))).sort(), want)
  await page.locator('#clearFilter').click()
  // 통계 보기
  await page.locator('#viewSeg [data-view="stats"]').click()
  await page.locator('#statsView').waitFor()
  assert.match(page.url(), /view=stats/)
  assert.ok(await page.locator('#periodSeg').isVisible())
  assert.ok(await page.locator('#boardView').isHidden())
  const all = statsExpect()
  assert.match(await page.locator('#stSum').textContent(), new RegExp('change ' + all.n + '건'))
  const rows = await page.locator('#byType .hbar').evaluateAll((n) => n.map((x) => [x.getAttribute('data-name'), x.querySelector('.hbar-val b').textContent]))
  assert.deepEqual(Object.fromEntries(rows), Object.fromEntries(Object.entries(all.byType).map(([k, g]) => [k, String(g.n)])))
  assert.equal(rows[0][0], '기능 추가', '건수 많은 순')
  const rates = await page.locator('#typeRework .hbar').evaluateAll((n) => n.map((x) => [x.getAttribute('data-name'), x.querySelector('.hbar-val b').textContent]))
  for (const [t, p] of rates) { const g = all.byType[t]; assert.equal(p, Math.round(g.rwres / g.res * 100) + '%', t) }
  const pcts = rates.map((r) => parseInt(r[1], 10))
  assert.deepEqual(pcts, pcts.slice().sort((a, b) => b - a), '재작업률 높은 순')
  // 재작업이 많은 change — 2번 한 change 가 맨 위, 보드에 있는 change 는 누르면 자세히 보기(재작업 회차)
  const top = await page.locator('#reworkTop .rw-item').evaluateAll((n) => n.map((x) => [x.getAttribute('data-key'), x.querySelector('.rw-count').firstChild.textContent]))
  assert.equal(top[0][1], '2')
  assert.ok(top.some((x) => x[0] === 'notes/crash-on-paste'), '보드에서 빠진 지난 change 도')
  await page.locator('#reworkTop .rw-item[data-key="notes/attachment-size-limit"]').click()
  await page.locator('#drawer .info-kv li, #drawer .rw-rounds li').first().waitFor()
  assert.equal(await page.locator('#drawer .rw-rounds li').count(), 2)
  assert.match(await page.locator('#drawer .rw-rounds li').first().textContent(), /검수 중 · 민서/)
  await page.keyboard.press('Escape')
  // 주별 재작업률 — 결과가 처음 나온 주마다 막대
  assert.ok(await page.locator('#weekChart svg g[data-week]').count() >= 3)
  assert.match(await page.locator('#weekChart svg').getAttribute('aria-label'), /주별 재작업률: .*%/)
  // 사람 — 요청자 · 역할별 · 피드백 · 이슈
  assert.ok(await page.locator('#byRequester .hbar[data-name="채팅"]').count() === 1)
  assert.match(await page.locator('#byRole').textContent(), /하윤 · PO/)
  assert.match(await page.locator('#byIssuer .hbar[data-name="민서"]').textContent(), /이슈/)
  // 영상 — 유형별 표(+ 모두)
  const vrow = async (t) => page.locator('#videoBox tr[data-type-row="' + t + '"] td').evaluateAll((n) => n.map((x) => x.textContent))
  const fx = all.byType['결함 수정']
  assert.deepEqual((await vrow('결함 수정')).slice(1, 3).concat((await vrow('결함 수정')).slice(4, 5), (await vrow('결함 수정')).slice(7, 8)),
    [String(fx.n), String(fx.has), String(fx.old), String(fx.del)])
  assert.equal((await vrow('모두'))[1], String(all.n))
  assert.match(await page.locator('#videoBox .vs-rule').textContent(), /제작 파일은 바로 지웁니다/)
  // 검수자 평가 — 역할마다 한 줄 · 알 수 없음은 점수 없음 · 읽는 법 줄(빈 줄 아래)은 읽지 않음
  assert.equal(await page.locator('#reviewerBox tbody tr').count(), 6)
  assert.equal(await page.locator('#reviewerBox tr[data-reviewer="하윤 · PO"] .rv-score b').textContent(), '60%')
  assert.equal(await page.locator('#reviewerBox tr[data-reviewer="하윤 · 비즈니스"] td').nth(7).textContent(), '—')
  assert.ok(await page.locator('#reviewerBox tr.is-unknown').count() === 1)
  assert.match(await page.locator('#statsFoot').textContent(), /읽는 법.*재작업 = 결과가 나온 뒤/)
  await noOverflow(page, 'stats-1280')
  await hideToast(page)
  await shot(page, 'stats-1280-light.png', true)
  // 막대를 누르면 그 유형만(다시 누르면 풀림) · 요청자 · 기간
  await page.locator('#byType .hbar[data-name="결함 수정"]').click()
  assert.equal(await page.locator('#typeSel').inputValue(), '결함 수정')
  assert.match(await page.locator('#stSum').textContent(), new RegExp('change ' + all.byType['결함 수정'].n + '건'))
  await page.locator('#byType .hbar[data-name="결함 수정"]').click()
  assert.equal(await page.locator('#typeSel').inputValue(), '')
  await page.locator('#byRequester .hbar[data-name="민서"]').click()
  assert.match(await page.locator('#stSum').textContent(), new RegExp('change ' + statsExpect((e) => e.requester === '민서').n + '건'))
  assert.equal(await page.locator('#requesterSel').inputValue(), '민서')
  await page.locator('#requesterSel').selectOption('')
  await page.locator('#periodSeg [data-period="4w"]').click()
  const recent = statsExpect((e) => Date.parse(e.createdAt.length === 10 ? e.createdAt + 'T00:00:00+09:00' : e.createdAt) >= NOW - 28 * 86400000)
  assert.ok(recent.n < all.n)
  assert.match(await page.locator('#stSum').textContent(), new RegExp('change ' + recent.n + '건'))
  assert.ok(await page.locator('#clearFilter').isVisible())
  await page.locator('#clearFilter').click()
  assert.equal(await page.locator('#periodSeg [aria-checked="true"]').getAttribute('data-period'), 'all')
  // 새로 열어도 통계 보기(주소 · 이 브라우저에 기억)
  await page.goto(ORIGIN + '?view=stats')
  await page.locator('#statsView #byType .hbar').first().waitFor()
  await ctx.close()
})

await check('(v1.13) 통계 보기 — 휴대폰 390(밝게 · 어둡게)에서 넘치지 않음 · 표는 카드 안에서 옆으로', async () => {
  for (const scheme of ['light', 'dark']) {
    const { ctx, page } = await newPage('stats-phone-' + scheme, { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: scheme },
      { book: toSheet(STATS_EX(), { contract: '1.13' }) })
    await signIn(page, ORIGIN + '?view=stats')
    await page.locator('#statsView #byType .hbar').first().waitFor()
    await noOverflow(page, 'stats-390-' + scheme)
    const w = await page.locator('#reviewerBox .rv-wrap').evaluate((n) => [n.scrollWidth > n.clientWidth, n.getBoundingClientRect().right <= window.innerWidth + 1])
    assert.deepEqual(w, [true, true], '표만 카드 안에서 옆으로 민다')
    await hideToast(page)
    await shot(page, 'stats-390-' + scheme + '.png', true)
    if (scheme === 'dark') {
      await page.locator('#reviewerCard').scrollIntoViewIfNeeded()
      await hideToast(page)
      await shot(page, 'stats-390-dark-reviewers.png')
    }
    await ctx.close()
  }
  const { ctx, page } = await newPage('stats-dark-1280', { colorScheme: 'dark' }, { book: toSheet(STATS_EX(), { contract: '1.13' }) })
  await signIn(page, ORIGIN + '?view=stats')
  await page.locator('#statsView #byType .hbar').first().waitFor()
  await hideToast(page)
  await shot(page, 'stats-1280-dark.png', true)
  await ctx.close()
})

await check('(v1.13) 약속 1.12 시트(옛 수집기)는 통계 보기 · 유형 · 요청자 거르기 · 카드 배지를 숨김 · ?view=stats 는 보드로', async () => {
  const { ctx, page } = await newPage('stats-112', {}, { book: toSheet(STATS_EX(), { contract: '1.12' }) })
  await signIn(page, ORIGIN + '?view=stats')
  await boardReady(page)
  assert.ok(await page.locator('#statsViewBtn').isHidden())
  assert.ok(await page.locator('#typeSelWrap').isHidden())
  assert.ok(await page.locator('#requesterSelWrap').isHidden())
  assert.ok(await page.locator('#statsView').isHidden())
  assert.equal(await page.locator('.kc .pill.type').count(), 0)
  assert.equal(await page.locator('.kc .pill.rw').count(), 0)
  await ctx.close()
  // 탭이 없는 1.13 시트(수집기가 막 올라와 탭을 아직 못 만든 때)도 숨김
  const { ctx: c2, page: p2 } = await newPage('stats-notab', {}, { book: toSheet(STATS_EX(), { contract: '1.13', stats: false }) })
  await signIn(p2)
  await boardReady(p2)
  assert.ok(await p2.locator('#statsViewBtn').isHidden())
  await c2.close()
})

// (v1.15) 같은 이슈 — 「같은 이슈」 칸(뿌리 · 뒤에 온 change · 관련) · 재작업 줄 꼴(같은 문제 다시 · 거쳐 · → 뿌리 · 까닭) · 「조사」 끝 칸(난제 묶음)
const ISS_EX = () => issuesExample(NOW)
const issBook = (contract = '1.15') => toSheet(ISS_EX(), { contract })
function issuesExpect() { // 재작업률 — 뒤에 온 change(「같은 이슈」 칸 첫 낱말이 key)는 분모에서 빼고, 묶음에서 결과가 처음 나온 때로
  const st = ISS_EX().stats
  const by = Object.fromEntries(st.map((e) => [e.key, e]))
  const member = (e) => /^[\w.-]+\/[a-z0-9-]+ · /.test(e.same || '') && by[e.same.split(' · ')[0]]
  const counted = (e) => (e.rounds ? e.rounds.split('\n').filter((l) => !l.includes(' · → 뿌리 ')).length : 0)
  const units = st.filter((e) => !member(e))
  const res = units.filter((e) => e.firstResultAt || st.some((m) => member(m) && m.same.startsWith(e.key + ' · ') && m.firstResultAt))
  return { res: res.length, rw: res.filter((e) => counted(e) > 0).length, members: st.filter(member).length }
}
await check('(v1.15) 같은 이슈 — 「재작업」 같은 이슈 묶음(뿌리 · 뒤에 온 change 수 · kind · 까닭 · 난제 · 조사 N건) · 펼치기 · 재작업률은 뿌리 하나로 · 재작업이 많은 change 는 뿌리에 모음 · 자세히 보기 「같은 이슈」 · 조사 카드에서 묶음으로 · 읽는 법', async () => {
  const { ctx, page } = await newPage('issues', {}, { book: issBook() })
  await signIn(page, ORIGIN + '?view=stats')
  await page.locator('#statsView #byType .hbar').first().waitFor()
  const ex = issuesExpect()
  // 요약: 재작업률은 이슈 단위 · 같은 이슈 재요청 수
  assert.match(await page.locator('#stSum [data-st="rate"]').textContent(), new RegExp('재작업률 ' + Math.round(ex.rw / ex.res * 100) + '% \\(' + ex.res + '개 중 ' + ex.rw + '\\)'))
  assert.match(await page.locator('#stSum [data-st="same"]').textContent(), new RegExp('같은 이슈 재요청 ' + ex.members + '건'))
  assert.match(await page.locator('#typeRwNote').textContent(), /뿌리 하나로/)
  // 재작업이 많은 change — 뒤에 온 change 는 따로 없고 뿌리에 모은 수(뿌리 4 + 가운데 2 = 6)
  const top = await page.locator('#reworkTop .rw-item').evaluateAll((n) => n.map((x) => [x.getAttribute('data-key'), x.querySelector('.rw-count').firstChild.textContent, x.querySelector('.rw-meta').textContent]))
  assert.deepEqual(top[0].slice(0, 2), [ISSUE_ROOT, '6'])
  assert.match(top[0][2], /같은 이슈 2/)
  assert.ok(!top.some((x) => x[0] === 'notes/attachment-size-limit' || x[0] === 'notes/sync-retry'), '뒤에 온 change 는 따로 줄을 세우지 않음')
  // 같은 이슈 묶음 — 하나 · 접힘 · 뒤에 온 2 · kind · 까닭 · 난제 · 조사 1건
  assert.ok(await page.locator('#sameIssueBlock').isVisible())
  assert.match(await page.locator('#siCount').textContent(), /같은 이슈 재요청 3건 · 묶음 2개/)
  const item = page.locator('#sameIssues .si-item[data-root="' + ISSUE_ROOT + '"]')
  assert.deepEqual(await page.locator('#sameIssues .si-item').evaluateAll((n) => n.map((x) => x.getAttribute('data-root'))), [ISSUE_ROOT, 'notes/quick-search']) // 뒤에 온 change 많은 것 먼저
  assert.equal(await item.evaluate((d) => d.open), false)
  assert.equal(await item.locator('summary .rw-count').textContent(), '2번 다시')
  assert.match(await item.locator('[data-si-kinds]').textContent(), /같은 문제 다시 1 · 같은 요청 다시 1 · 묶음 재작업 6회/)
  assert.match(await item.locator('summary .si-why').textContent(), /까닭: 큰 첨부를 붙여 넣으면 또 멈춤/)
  assert.ok(await item.locator('[data-si-hard]').isVisible())
  assert.match(await item.locator('[data-si-scout]').textContent(), /조사 1건\(최근: R-1205-05\)/)
  await item.locator('summary').click()
  assert.equal(await item.evaluate((d) => d.open), true)
  const rows = await item.locator('.si-rows li').evaluateAll((n) => n.map((x) => [x.getAttribute('data-si-row'), x.querySelector('.si-role').textContent]))
  assert.deepEqual(rows, [[ISSUE_ROOT, '뿌리'], ['notes/attachment-size-limit', '같은 문제 다시'], ['notes/sync-retry', '같은 요청 다시']]) // 뿌리 먼저, 뒤는 만든 때 순
  assert.match(await item.locator('.si-rows li[data-si-row="notes/sync-retry"]').textContent(), /거쳐 notes\/attachment-size-limit.*까닭: 맞추기 다시 시도 요청을 고쳐 다시 냄/)
  assert.match(await item.locator('[data-si-hard-note]').textContent(), /끝나지 않은 change 있음.*Gemini Deep Research/)
  await noOverflow(page, 'issues-1280')
  await hideToast(page)
  await item.scrollIntoViewIfNeeded()
  await shot(page, 'issues-1280-light.png')
  // 자세히 보기 — 뒤에 온 change: 「이 change 는 <뿌리> 와 같은 이슈 — 같은 문제 다시: <까닭>」 · 가운데 change 의 「→ 뿌리」 줄(세지 않음)
  await item.locator('[data-si-key="notes/attachment-size-limit"]').click()
  await page.locator('#drawer [data-si-detail="member"]').waitFor()
  assert.equal(await page.locator('#drawer [data-si-detail="member"]').textContent(),
    '이 change 는 ' + ISSUE_ROOT + ' 와 같은 이슈 — 같은 문제 다시: 큰 첨부를 붙여 넣으면 또 멈춤 — 고친 것이 안 됨 묶음 보기')
  const rr = await page.locator('#drawer .rw-rounds li').evaluateAll((n) => n.map((x) => [x.textContent, x.hasAttribute('data-round-root')]))
  assert.equal(rr.length, 3)
  assert.deepEqual(rr.filter((x) => x[1]).map((x) => /후속 change · 같은 요청 다시 · 채팅 · notes\/sync-retry · → 뿌리 notes\/crash-on-paste — 맞추기/.test(x[0])), [true])
  await page.waitForTimeout(400) // (서랍이 밀려 들어오는 동안 찍지 않게)
  const dw = await page.locator('#drawerBody').evaluate((n) => [n.getBoundingClientRect().right <= window.innerWidth + 1, n.scrollWidth <= n.clientWidth + 1])
  assert.deepEqual(dw, [true, true], '자세히 보기가 화면 · 서랍 안')
  await hideToast(page)
  await shot(page, 'issues-detail-member-1280.png')
  // 「묶음 보기」 → 통계에서 그 묶음을 펼침
  await page.locator('#drawer [data-si-open]').click()
  await page.locator('#drawer').waitFor({ state: 'hidden' })
  assert.equal(await item.evaluate((d) => d.open), true)
  // 뿌리 쪽(보드에 없는 지난 change)은 통계에서만 — 가운데 change 의 자세히 보기에서 뿌리 key 는 글자(보드에 없음)
  // 뿌리(보드에 있는 것) — 자세히 보기 「같은 이슈로 다시 온 요청 N」
  await page.goto(ORIGIN + '?open=notes/quick-search')
  await page.locator('#drawer [data-si-detail="root"]').waitFor()
  assert.match(await page.locator('#drawer [data-si-detail="root"]').textContent(), /^같은 이슈로 다시 온 요청 1 — 묶음 재작업 2회 난제 notes\/word-count 묶음 보기$/)
  assert.equal(await page.locator('#drawer [data-si-member="notes/word-count"]').count(), 1)
  await hideToast(page)
  await shot(page, 'issues-detail-root-1280.png')
  await page.keyboard.press('Escape')
  // 관련 change — 자세히 보기 「관련 change」(재작업 아님)
  await page.goto(ORIGIN + '?open=notes/print-margins')
  await page.locator('#drawer [data-si-detail="related"]').waitFor()
  assert.match(await page.locator('#drawer [data-si-detail="related"]').textContent(), /notes\/export-pdf 와 같은 영역의 새 요구\(재작업 아님\) — 같은 인쇄 화면의 새 요구/)
  await page.keyboard.press('Escape')
  // 조사 카드 — 난제 묶음 단추 → 통계 「같은 이슈 묶음」에서 그 묶음
  await page.locator('#spTab-scout').click()
  const sc = page.locator('#scoutList .q-card.sc[data-scout="R-1205-05"]')
  assert.match(await sc.locator('[data-sc-issue]').textContent(), /같은 이슈 난제 묶음 notes\/crash-on-paste — 채택하면 그 change 도 이 묶음에 들어가요/)
  assert.equal(await page.locator('#scoutList [data-sc-issue]').count(), 1)
  await hideToast(page)
  await sc.scrollIntoViewIfNeeded()
  await shot(page, 'issues-scout-card-1280.png')
  await sc.locator('[data-sc-issue-btn]').click()
  await page.locator('#statsView').waitFor()
  assert.match(page.url(), /view=stats/)
  assert.equal(await page.locator('#sameIssues .si-item[data-root="' + ISSUE_ROOT + '"]').evaluate((d) => d.open), true)
  // 묶음의 조사 항목 → 조사 칸 그 카드
  await page.locator('#sameIssues [data-si-scout-item="R-1205-05"]').click()
  await sc.waitFor()
  assert.ok(await sc.isVisible())
  // 읽는 법
  await page.locator('#spTab-changes').click()
  const foot = await page.locator('#statsFoot').textContent()
  assert.match(foot, /재작업률 = 재작업이 1번 이상인 이슈 ÷ 결과가 나온 이슈입니다\. 같은 이슈로 뒤에 온 change 는 분모에서 빼고 뿌리\(처음 change\) 하나로 셉니다/)
  assert.match(foot, /같은 이슈 들어온 요청이 예전 change 와 같은 이슈인지는.*→ 뿌리 A.*난제 = /)
  await ctx.close()
})

await check('(v1.15) 같은 이슈 — 휴대폰 390(밝게 · 어둡게) · PC 1280 어둡게에서 묶음을 펼쳐도 넘치지 않음', async () => {
  for (const [w, scheme] of [[390, 'light'], [390, 'dark'], [1280, 'dark']]) {
    const phone = w === 390
    const { ctx, page } = await newPage('issues-' + w + '-' + scheme, phone ? { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: scheme }
      : { colorScheme: scheme }, { book: issBook() })
    await signIn(page, ORIGIN + '?view=stats')
    const item = page.locator('#sameIssues .si-item[data-root="' + ISSUE_ROOT + '"]')
    await item.waitFor()
    await item.locator('summary').click()
    await noOverflow(page, 'issues-' + w + '-' + scheme)
    const box = await item.evaluate((d) => { const r = d.getBoundingClientRect(); return [r.left >= 0, r.right <= window.innerWidth + 1] })
    assert.deepEqual(box, [true, true], '묶음이 화면 안')
    await hideToast(page)
    await item.scrollIntoViewIfNeeded()
    await shot(page, 'issues-' + w + '-' + scheme + '.png')
    await ctx.close()
  }
})

await check('(v1.15) 같은 이슈 — 약속 1.14 시트(옛 수집기)는 묶음 · 자세히 보기 「같은 이슈」 · 조사 카드 묶음 단추를 숨기고 재작업률은 예전대로', async () => {
  const { ctx, page } = await newPage('issues-114', {}, { book: issBook('1.14') })
  await signIn(page, ORIGIN + '?view=stats')
  await page.locator('#statsView #byType .hbar').first().waitFor()
  assert.ok(await page.locator('#sameIssueBlock').isHidden())
  assert.equal(await page.locator('#stSum [data-st="same"]').count(), 0)
  assert.match(await page.locator('#typeRwNote').textContent(), /^재작업 1번 이상 ÷ 결과가 나온 change$/)
  const per = ISS_EX().stats.filter((e) => e.firstResultAt) // 예전 셈 — change 마다(뒤에 온 change 도 분모에)
  const rwN = per.filter((e) => e.rounds && e.rounds.split('\n').some((l) => !l.includes(' · → 뿌리 '))).length
  assert.match(await page.locator('#stSum [data-st="rate"]').textContent(), new RegExp('\\(' + per.length + '건 중 ' + rwN + '\\)'))
  assert.notEqual(per.length, issuesExpect().res, '두 셈이 달라야 시험이 뜻이 있음')
  await page.goto(ORIGIN + '?open=notes/attachment-size-limit')
  await page.locator('#drawer .rw-rounds li').first().waitFor()
  assert.equal(await page.locator('#drawer [data-si-detail]').count(), 0)
  await page.keyboard.press('Escape')
  await page.locator('#spTab-scout').click()
  await page.locator('#scoutList .q-card.sc').first().waitFor()
  assert.equal(await page.locator('#scoutList [data-sc-issue]').count(), 0)
  await ctx.close()
})

// (v1.16) 아키텍처 점검 — 「조사」 갈래 아키텍처(example.mjs archExample — 지어낸 저장소 notes) · 통계 「아키텍처 경고」 칸
const archBook = (contract = '1.16') => toSheet(archExample(NOW), { contract })
const archCard = (page, id) => page.locator(`#scoutList .q-card.sc[data-scout="${id}"]`)
const archIds = (page) => page.$$eval('#scoutList .q-card.sc', (n) => n.map((x) => x.dataset.scout))
await check('(v1.16) 아키텍처 — 통계 「아키텍처 경고 N(높음 n)」 → 조사 칸(아키텍처로 걸러) · 갈래 칩 · 심각도 배지 · 위반 줄 · 주간 점검 보고(출처 = 보고서 경로) · 채택 · 개선만(추가 조사 없음) · 채택 갈래 「개선」', async () => {
  const { ctx, page, st } = await newPage('arch', {}, { book: archBook() })
  await signIn(page, ORIGIN + '?view=stats')
  await page.locator('#statsView #byType .hbar').first().waitFor()
  const tile = page.locator('#stSum [data-st="arch"]')
  await tile.waitFor()
  assert.equal(await tile.textContent(), '아키텍처 경고 3(높음 1)', '열린 위반(새로 · 보고 있음) — 주간 요약 · change 만듦은 세지 않음')
  assert.ok(await tile.evaluate((b) => b.classList.contains('hot') && b.tagName === 'BUTTON'))
  assert.match(await page.locator('#stSum').textContent(), /^change \d+건/, '첫 칸은 그대로')
  await hideToast(page)
  await shot(page, 'arch-stats-1280.png')
  await tile.click()
  await page.locator('#scoutList .q-card').first().waitFor()
  assert.equal(new URL(page.url()).searchParams.get('space'), 'scout')
  assert.equal(await page.locator('#scoutKinds [data-sc-kind="아키텍처"]').getAttribute('aria-pressed'), 'true')
  assert.equal(await page.locator('#scoutStates [data-sc-state="open"]').getAttribute('aria-pressed'), 'true')
  assert.deepEqual(await archIds(page), ['R-1205-08', 'R-1205-07', 'R-1205-06', 'R-1204-05'], '수집기 줄 순서 그대로(보고 있음 → 새로)')
  const chips = await page.$$eval('#scoutKinds .lv-chip', (n) => n.map((b) => b.textContent))
  assert.equal(chips[chips.length - 1], '아키텍처 4')
  // 심각도 배지 · 위반 줄
  assert.deepEqual(await page.$$eval('#scoutList [data-sc-sev]', (n) => n.map((x) => [x.closest('.q-card').dataset.scout, x.textContent, x.className])),
    [['R-1205-07', '높음', 'pill sc-sev sev-high'], ['R-1205-06', '중간', 'pill sc-sev sev-med'], ['R-1204-05', '낮음', 'pill sc-sev sev-low']])
  const hi = archCard(page, 'R-1205-07')
  assert.equal(await hi.getAttribute('data-sev'), 'sev-high')
  assert.equal(await hi.locator('[data-sc-kind-pill]').textContent(), '아키텍처')
  assert.equal(await hi.locator('[data-sc-viol]').textContent(), '위반 V-41 · 규칙 C1 · 위반 · src/views/ShareDialog.vue:88 · 커밋 9f8e7d6 · PR #41')
  assert.equal(await hi.locator('[data-sc-value]').textContent(), '쓸모 개선 — 규칙 C1 진실의 원천은 서버 — 위반(높음)')
  assert.deepEqual(await hi.locator('.sc-src a').evaluateAll((n) => n.map((a) => a.getAttribute('href'))), ['https://example.com/notes/commit/9f8e7d6', 'https://example.com/notes/pull/41'])
  assert.deepEqual(await hi.locator('[data-sc-act]').evaluateAll((n) => n.map((b) => [b.dataset.scAct, b.textContent])), [['scout-adopt-change', '채택 · 개선'], ['scout-drop', '버림']],
    '아키텍처는 추가 조사 · 데모 채택 없음')
  // 주간 점검 요약 — 심각도 없음 · 「점검」 줄 · 보고서(새 보고는 펼침) · 출처는 보고서 경로(글)
  const wk = archCard(page, 'R-1205-08')
  assert.equal(await wk.locator('[data-sc-sev]').count(), 0)
  assert.equal(await wk.locator('[data-sc-viol]').textContent(), '점검 주간 점검 · notes · 높음 2 · 중간 1 · 낮음 1')
  const rep = wk.locator('details[data-sc-report]')
  assert.equal(await rep.evaluate((d) => d.open), true)
  assert.match(await rep.locator('.md').textContent(), /한눈에[\s\S]*늘고 줄음[\s\S]*공유 링크 · 첨부 상한 판정이 화면에 몰려/)
  assert.equal(await rep.locator('.md table').count(), 2)
  assert.deepEqual(await wk.locator('.sc-src li').evaluateAll((n) => n.map((x) => [x.textContent, !!x.querySelector('a')])),
    [['주간 점검 보고 · ' + ARCH_REPORT_PATH, false], ['점검한 커밋 a1b2c3d', true]])
  await hideToast(page)
  await shot(page, 'arch-scout-1280-light.png')
  // 채택 · 개선 — 확인 창 · 글 첫 줄 as=change
  await hi.locator('[data-sc-act="scout-adopt-change"]').click()
  assert.equal(await page.locator('#cfTitle').textContent(), '채택 · 개선 — 화면이 공유 링크 만료를 정해 그대로 저장')
  assert.match(await page.locator('.cf-box').textContent(), /개선\(리팩토링\) change 요청으로 넘겨요[\s\S]*유형은 「개선」[\s\S]*같은 위반을 앞서 고친 change 가 있으면 그 change 에 이어져요/)
  await page.locator('.cf-box textarea').fill('이번 주 안에')
  await page.locator('.cf-box [data-confirm="ok"]').click()
  await page.waitForFunction(() => (document.querySelector('.q-card.sc[data-scout="R-1205-07"]') || {}).dataset?.state === 'busy')
  assert.deepEqual(st.appends[0].body.values[0].slice(1), ['tester@example.com', 'R-1205-07', 'scout-adopt', 'as=change\n이번 주 안에'])
  // 버림 확인 창 — 지문 장부 설명
  await archCard(page, 'R-1204-05').locator('[data-sc-act="scout-drop"]').click()
  assert.match(await page.locator('.cf-box').textContent(), /이 위반을 다시 올리지 않아요\(지문 장부에 까닭과 함께 남고, 주간 보고에는 「버림」으로 보여요\)/)
  await page.keyboard.press('Escape')
  // 채택 · change 만듦 — 채택 갈래 「개선」
  await page.locator('#scoutStates [data-sc-state="adopted"]').click()
  assert.deepEqual(await page.$$eval('#scoutList [data-sc-adopt]', (n) => n.map((x) => [x.closest('.q-card').dataset.scout, x.dataset.scAdopt, x.textContent])),
    [['R-1203-03', 'improve', '개선']])
  await page.locator('#scoutStates [data-sc-state="open"]').click()
  await page.locator('#scoutKinds [data-sc-kind="아키텍처"]').click()                     // 다시 누르면 풀림
  assert.ok((await archIds(page)).length > 4)
  await noOverflow(page, 'arch-1280')
  await ctx.close()
})

await check('(v1.16) 아키텍처 — 휴대폰 390(밝게 · 어둡게 — 조사 칸 · 통계 칸) · 1280 어둡게 · 위반이 없을 때 · 약속 1.15 시트는 「아키텍처 경고」 칸 · 칩 없음', async () => {
  for (const scheme of ['light', 'dark']) {
    const { ctx, page } = await newPage('arch-phone-' + scheme, { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: scheme }, { book: archBook() })
    await signIn(page, ORIGIN + '?view=stats')
    await page.locator('#statsView #byType .hbar').first().waitFor()
    await page.locator('#stSum [data-st="arch"]').waitFor()
    await noOverflow(page, 'arch-stats-390-' + scheme)
    await hideToast(page)
    await shot(page, `arch-stats-390-${scheme}.png`)
    await page.locator('#stSum [data-st="arch"]').click()
    await archCard(page, 'R-1205-07').waitFor()
    await archCard(page, 'R-1205-07').scrollIntoViewIfNeeded()
    await hideToast(page)
    await noOverflow(page, 'arch-scout-390-' + scheme)
    await shot(page, `arch-scout-390-${scheme}.png`)
    await ctx.close()
  }
  {
    const { ctx, page } = await newPage('arch-dark', { colorScheme: 'dark' }, { book: archBook() })
    await signIn(page, ORIGIN + '?space=scout')
    await page.locator('#scoutList .q-card').first().waitFor()
    await page.locator('#scoutKinds [data-sc-kind="아키텍처"]').click()
    await archCard(page, 'R-1205-07').waitFor()
    await hideToast(page)
    await shot(page, 'arch-scout-1280-dark.png')
    await ctx.close()
  }
  { // 아키텍처 줄이 하나도 없는 1.16 시트 — 칸은 0, 칩을 누르면 빈 안내
    const book = archBook()
    book['조사'] = book['조사'].filter((r, i) => !i || r[2] !== '아키텍처')
    const { ctx, page } = await newPage('arch-none', {}, { book })
    await signIn(page, ORIGIN + '?view=stats')
    await page.locator('#stSum [data-st="arch"]').waitFor()
    assert.equal(await page.locator('#stSum [data-st="arch"]').textContent(), '아키텍처 경고 0(높음 0)')
    assert.ok(!(await page.locator('#stSum [data-st="arch"]').evaluate((b) => b.classList.contains('hot'))))
    await page.locator('#stSum [data-st="arch"]').click()
    await page.locator('#scoutList [data-sc-empty]').waitFor()
    assert.match(await page.locator('#scoutList [data-sc-empty]').textContent(), /^아직 아키텍처 위반이 없어요 — 조사 에이전트가 매일 새벽 5시에/)
    await ctx.close()
  }
  { // 약속 1.15 시트(옛 수집기) — 「아키텍처 경고」 칸 없음, 갈래 칩은 데이터에 있는 갈래만
    const book = archBook('1.15')
    book['조사'] = book['조사'].filter((r, i) => !i || r[2] !== '아키텍처')
    const { ctx, page } = await newPage('arch-115', {}, { book })
    await signIn(page, ORIGIN + '?view=stats')
    await page.locator('#statsView #byType .hbar').first().waitFor()
    assert.equal(await page.locator('#stSum [data-st="arch"]').count(), 0)
    await page.locator('#spTab-scout').click()
    await page.locator('#scoutList .q-card').first().waitFor()
    assert.equal(await page.locator('#scoutKinds [data-sc-kind="아키텍처"]').count(), 0)
    await ctx.close()
  }
})

await check('미리 보기판 — 로그인 · 시트 없이 스냅숏을 보이고, 공개 위치에는 빌드를 거절', async () => {
  const snapFile = path.join(TMP, 'snapshot.json')
  const ex = example(NOW)
  ex.snapshot.changes.find((c) => c.key === 'notes/add-trash-bin').docBodies = ex.docs['notes/add-trash-bin']
  fs.writeFileSync(snapFile, JSON.stringify(ex.snapshot))
  const PV = path.join(TMP, 'preview')
  execFileSync('node', [path.join(HERE, 'build.mjs'), PV, '--preview', snapFile], { stdio: 'pipe' })
  assert.ok(!fs.existsSync(path.join(PV, 'sheets.js')) && !fs.existsSync(path.join(PV, 'sw.js')))
  const pub = path.join(TMP, 'site.github.io', 'factory')
  let refused = false
  try { execFileSync('node', [path.join(HERE, 'build.mjs'), pub, '--preview', snapFile], { stdio: 'pipe' }) } catch (e) { refused = /공개 위치/.test(String(e.stderr)) }
  assert.ok(refused, '*.github.io 아래는 거절')
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 860 } })
  // MERMAID_JS 가 없으면(설치 직후 맥) 다른 시험처럼 CDN 에서 그대로 받는다
  if (MERMAID_JS) await ctx.route(MERMAID_URL, (r) => r.fulfill({ status: 200, headers: { 'content-type': 'application/javascript', 'access-control-allow-origin': '*' }, body: fs.readFileSync(MERMAID_JS) }))
  await ctx.route(/^https:\/\/i\.ytimg\.com\//, (r) => r.fulfill({ contentType: 'image/svg+xml', body: THUMB('x') }))
  const page = await ctx.newPage()
  page.on('pageerror', (e) => problems.push(`[preview] pageerror: ${e.message}`))
  await page.clock.install({ time: NOW })
  await page.goto('file://' + path.join(PV, 'index.html'))
  await page.locator('.kb-col').first().waitFor()
  assert.equal(await page.locator('.cb-gate').count(), 0)
  assert.ok(await page.locator('#previewBadge').isVisible())
  assert.equal(await page.locator('.kc[data-key]').count(), 16)
  assert.ok(await page.locator('#newReqBtn').isHidden(), '미리 보기에는 새 요청이 없다')
  assert.equal(await page.locator('.kc[data-key="notes/tag-colors"] .appr').textContent(), 'proposal ✓ PO → spec ○ 비즈니스 → design ○ 아키텍트')
  await page.locator('.kc[data-key="notes/add-trash-bin"]').click()
  await page.locator('#drawer .tab', { hasText: 'design' }).click()
  await page.locator('#drawer .mmd[data-state="done"]').nth(1).waitFor({ timeout: 20000 })
  assert.equal(await page.locator('#drawer .acts [data-write="preview"]').count(), 1, '미리 보기는 보내지 않는다')
  assert.equal(await page.locator('#drawer .acts [data-act]').count(), 0)
  // (v1.8) 스냅숏의 asks · qa — 칸 · 카드는 보이고 보내는 단추 · 알림 켜기는 없음
  await page.locator('#drawer .tab', { hasText: '결과' }).first().click()
  assert.ok(await page.locator('#drawer .ask-box[data-ask-box="notes/add-trash-bin"]:not([hidden])').isVisible())
  await page.keyboard.press('Escape')
  // (v1.9) 마케팅 · 홍보 — 배지 「홍보 정하기 전」 · 까닭만(보내는 단추 없음)
  assert.equal(await page.locator('.kc[data-key="notes/dark-theme-tokens"] .pill.mk').getAttribute('data-mk'), 'open')
  assert.equal(await page.locator('[data-mk-act]').count(), 0)
  await page.locator('.kc[data-key="notes/dark-theme-tokens"]').click()
  assert.equal(await page.locator('#drawer .mk-box [data-mk-why]').getAttribute('data-mk-why'), 'preview')
  assert.equal(await page.locator('#drawer [data-mk-act]').count(), 0)
  await page.keyboard.press('Escape')
  await page.locator('#spTab-asks').click()
  await page.locator('#asksList .q-card').first().waitFor()
  assert.equal(await page.locator('#asksList [data-ask-act]').count(), 0)
  assert.equal(await page.locator('#asksList [data-ask-why="preview"]').count(), 2)
  assert.ok(await page.locator('#notifyBtn').isHidden())
  await page.locator('#spTab-qa').click()
  assert.equal(await page.locator('#qaList [data-qa-act]').count(), 0)
  assert.equal(await page.locator('#qaList .q-card').count(), 3)
  await ctx.close()
})

// 13. (v1.14) 조사 — 조사 에이전트가 찾은 것(시트 「조사」 탭 · 지어낸 줄: example.mjs scoutExample) · 추가 조사 · 채택 · 버림
const scoutBook = (opt = {}, edit) => { const b = toSheet(scoutExample(NOW), { contract: '1.14', ...opt }); if (edit) edit(b); return b }
const scCard = (page, id) => page.locator(`#scoutList .q-card.sc[data-scout="${id}"]`)
const scIds = (page) => page.$$eval('#scoutList .q-card.sc', (n) => n.map((x) => [x.dataset.scout, x.querySelector('[data-sc-status]').textContent, !!x.querySelector('[data-sc-new]')]))
await check('(v1.14) 조사 칸 — 칸 머리 수(새로 + 보고 있음) · 새로 옴 · 갈래 · 상태 거르기 · 출처 링크 · 보고(새 보고는 펼침) · change 링크 · 추가 조사 · 채택 · 버림(까닭 고르기) 받은 사건 줄', async () => {
  const { ctx, page, st } = await newPage('scout', {}, { book: scoutBook() })
  await signIn(page)
  await boardReady(page)
  // 칸 머리: 변경 · 질문 · 승인 요청 · 조사(새로 2 + 보고 있음 2 = 4, 처음 보는 것이 있어 빨강)
  await page.locator('#spTab-scout').waitFor()
  assert.deepEqual(await page.$$eval('#spaces .sp', (n) => n.filter((b) => !b.hidden).map((b) => b.dataset.space)), ['changes', 'qa', 'asks', 'scout'])
  assert.equal(await page.locator('#spN-scout').textContent(), '4')
  assert.equal(await page.locator('#spN-scout').evaluate((n) => n.classList.contains('hot')), true)
  await page.locator('#spTab-scout').click()
  await page.locator('#scoutList .q-card').first().waitFor()
  assert.equal(new URL(page.url()).searchParams.get('space'), 'scout')
  assert.ok(await page.locator('#boardView').isHidden() && await page.locator('#asksView').isHidden(), '다른 칸은 숨김')
  assert.equal(await page.locator('#scoutCount').textContent(), '5')
  // 열린 것(기본): 수집기 줄 순서 그대로 — 보고 있음 → 새로 → 추가 조사 중, 처음 보는 것은 「새로 옴」
  assert.deepEqual(await scIds(page), [['R-1205-04', '보고 있음', true], ['R-1205-03', '보고 있음', true], ['R-1205-02', '새로', true], ['R-1205-01', '새로', true], ['R-1204-04', '추가 조사 중', true]])
  // 본 뒤에는 칸 머리가 빨갛지 않음(이 방문 동안 「새로 옴」은 남김)
  await page.waitForFunction(() => !document.getElementById('spN-scout').classList.contains('hot'))
  assert.equal(await page.evaluate(() => Object.keys(JSON.parse(localStorage.getItem('change-board-scout-seen')).i).length), 8)
  const c3 = scCard(page, 'R-1205-03')
  assert.equal(await c3.locator('[data-sc-kind-pill]').textContent(), '재작업 해법')
  assert.match(await c3.locator('.sc-sum').textContent(), /^오프라인에서 고친 노트를 맞출 때[\s\S]*두 칸 비교가 흔한 방식이에요\.$/)
  assert.equal(await c3.locator('[data-sc-value]').textContent(), '쓸모 결함 해결 — 충돌 화면 피드백이 세 번 되돌아온 오프라인 맞추기의 근거')
  assert.deepEqual(await c3.locator('[data-sc-caps] .pill').allTextContents(), ['offline-sync', 'note-editor'])
  assert.deepEqual(await c3.locator('.sc-src a').evaluateAll((n) => n.map((a) => [a.textContent, a.getAttribute('href'), a.target])),
    [['메모나무 도움말 — 동기화', 'https://example.com/memonamu/sync', '_blank'], ['흐름노트 블로그 · 충돌 줄이기', 'https://example.com/flownote/blog/conflicts', '_blank']])
  const rep = c3.locator('details[data-sc-report]')
  assert.equal(await rep.evaluate((d) => d.open), true, '새 보고는 펼쳐서')
  assert.match(await rep.locator('summary').textContent(), /^보고 · 12-05 \d\d:\d\d$/)
  assert.match(await rep.locator('.md').textContent(), /문단 단위로 합치고[\s\S]*메모나무[\s\S]*결함 해결/)
  assert.equal(await rep.locator('.md table').count(), 1, '보고 마크다운의 표')
  assert.equal(await c3.locator('.sc-hist summary').textContent(), '처리 2')
  assert.equal(await scCard(page, 'R-1204-04').locator('[data-sc-wait]').count(), 1, '추가 조사 중 — 보고를 쓰는 중')
  // 단추: 새로 · 보고 있음 = 추가 조사 · 채택 · 버림 / 추가 조사 중 = 채택 · 버림
  assert.deepEqual(await c3.locator('[data-sc-act]').evaluateAll((n) => n.map((b) => [b.dataset.scAct, b.textContent])),
    [['scout-deepen', '추가 조사'], ['scout-adopt-change', '채택 · 새 기능'], ['scout-adopt-demo', '채택 · 데모 · 예제'], ['scout-drop', '버림']])
  assert.deepEqual(await scCard(page, 'R-1204-04').locator('[data-sc-act]').evaluateAll((n) => n.map((b) => b.dataset.scAct)), ['scout-adopt-change', 'scout-adopt-demo', 'scout-drop'])
  // (요청 갈래) 사람이 맡긴 조사 — 보고의 라인업 · 데모 절 · 주소 없는 출처는 글로
  const c4 = scCard(page, 'R-1205-04')
  assert.equal(await c4.locator('[data-sc-kind-pill]').textContent(), '요청')
  assert.deepEqual(await c4.locator('.sc-src li').evaluateAll((n) => n.map((x) => [x.textContent, !!x.querySelector('a')])), [['입력 파일 · meeting.m4a', false], ['보낸 링크', true]])
  assert.match(await c4.locator('details[data-sc-report] .md').textContent(), /우리 제품 라인업과의 관계[\s\S]*추가 개발 없이 데모로 보일 수 있는가[\s\S]*개발이 필요하면 무엇을/)
  await hideToast(page)
  await shot(page, 'scout-1280-light.png')
  // 갈래 거르기(같은 것을 다시 누르면 풀림) · 상태 거르기
  assert.deepEqual(await page.$$eval('#scoutKinds .lv-chip', (n) => n.map((b) => b.textContent)), ['전체 5', '재작업 해법 1', 'UI/UX 1', '신제품 1', '뉴스 0', '기술 1', '요청 1'])
  await page.locator('#scoutKinds [data-sc-kind="요청"]').click()
  assert.deepEqual((await scIds(page)).map((x) => x[0]), ['R-1205-04'])
  await page.locator('#scoutKinds [data-sc-kind="요청"]').click()
  await page.locator('#scoutKinds [data-sc-kind="기술"]').click()
  assert.deepEqual((await scIds(page)).map((x) => x[0]), ['R-1205-01'])
  await page.locator('#scoutKinds [data-sc-kind="기술"]').click()
  assert.equal((await scIds(page)).length, 5)
  assert.deepEqual(await page.$$eval('#scoutStates .lv-chip', (n) => n.map((b) => [b.dataset.scState, b.textContent, b.getAttribute('aria-pressed')])),
    [['open', '열린 것 5', 'true'], ['adopted', '채택 · change 만듦 2', 'false'], ['dropped', '버림 1', 'false'], ['all', '전체 8', 'false']])
  await page.locator('#scoutStates [data-sc-state="adopted"]').click()
  assert.deepEqual((await scIds(page)).map((x) => x.slice(0, 2)), [['R-1204-03', '채택'], ['R-1203-02', 'change 만듦']])
  assert.equal(await page.locator('#scoutList [data-sc-act]').count(), 0, '채택 · change 만듦에는 단추가 없다')
  assert.deepEqual(await page.$$eval('#scoutList [data-sc-adopt]', (n) => n.map((x) => [x.closest('.q-card').dataset.scout, x.dataset.scAdopt, x.textContent])),
    [['R-1204-03', 'demo', '데모 · 예제'], ['R-1203-02', 'change', '새 기능']], '채택 갈래는 처리 칸의 마지막 채택 줄에서')
  const ch = scCard(page, 'R-1203-02').locator('[data-sc-change="notes/offline-sync"]')
  assert.equal(await ch.evaluate((b) => b.tagName), 'BUTTON')
  await ch.click()
  await page.locator('#drawer').waitFor()
  assert.match(await page.locator('#drawerTitle').textContent(), /오프라인/)
  await page.keyboard.press('Escape')
  await page.locator('#scoutStates [data-sc-state="dropped"]').click()
  assert.deepEqual((await scIds(page)).map((x) => x.slice(0, 2)), [['R-1203-01', '버림']])
  await scCard(page, 'R-1203-01').locator('.sc-hist summary').click()
  assert.equal(await scCard(page, 'R-1203-01').locator('.sc-hist li').textContent(), '버림 · ' + kstIso(NOW - 60 * 45 * 60000).slice(0, 16).replace('T', ' ') + ' · 하윤 · 까닭: 가치가 낮음 — 이미 지난 소식')
  await page.locator('#scoutKinds [data-sc-kind="UI/UX"]').click()
  assert.equal(await page.locator('#scoutList [data-sc-empty]').textContent(), '이 거르기에 맞는 항목이 없어요.')
  await page.locator('#scoutKinds [data-sc-kind=""]').click()
  await page.locator('#scoutStates [data-sc-state="open"]').click()
  assert.equal(st.appends.length, 0)
  // 추가 조사 — 글은 선택 · 「받은 사건」 scout-deepen 줄 그대로 → 처리 중
  await scCard(page, 'R-1205-02').locator('[data-sc-act="scout-deepen"]').click()
  assert.equal(await page.locator('#cfTitle').textContent(), '추가 조사 — 회의록을 바로 할 일로 바꿔 주는 에이전트 「모아봇」')
  assert.match(await page.locator('.cf-box').textContent(), /R-1205-02 — 조사 에이전트가 매시 정각에[\s\S]*블로그식 보고/)
  assert.ok(!(await page.locator('.cf-box [data-confirm="ok"]').isDisabled()), '글은 선택')
  await page.locator('.cf-box textarea').fill('무료판 한도와 가격표도 봐 주세요')
  await page.locator('.cf-box [data-confirm="ok"]').click()
  await page.waitForFunction(() => (document.querySelector('.q-card.sc[data-scout="R-1205-02"]') || {}).dataset?.state === 'busy')
  assert.equal(st.appends.length, 1)
  assert.deepEqual(st.appends[0].body.values[0].slice(1), ['tester@example.com', 'R-1205-02', 'scout-deepen', '무료판 한도와 가격표도 봐 주세요'])
  assert.equal(await scCard(page, 'R-1205-02').locator('[data-sc-status]').textContent(), '처리 중')
  assert.equal(await scCard(page, 'R-1205-02').locator('[data-sc-pending]').textContent(), '처리 중 · 추가 조사 — 수집기가 1분 안에 받아요.')
  assert.equal(await scCard(page, 'R-1205-02').locator('[data-sc-act]').count(), 0)
  // 채택 · 새 기능 — 새 기능 요청(change)으로 넘긴다는 설명 · 글 첫 줄 as=change
  await c3.locator('[data-sc-act="scout-adopt-change"]').click()
  assert.equal(await page.locator('#cfTitle').textContent(), '채택 · 새 기능 — 다른 노트 앱은 충돌 화면을 어떻게 줄이나')
  assert.match(await page.locator('.cf-box').textContent(), /새 기능 요청\(change\)으로 넘겨요[\s\S]*change 를 만들고 구현해요/)
  await page.locator('.cf-box [data-confirm="ok"]').click()
  await page.waitForFunction(() => (document.querySelector('.q-card.sc[data-scout="R-1205-03"]') || {}).dataset?.state === 'busy')
  assert.deepEqual(st.appends[1].body.values[0].slice(1), ['tester@example.com', 'R-1205-03', 'scout-adopt', 'as=change'])
  // 채택 · 데모 · 예제 — 지금 기능만으로 데모 · 예제를 만드는 새 요청 · 글 첫 줄 as=demo, 그 아래 메모
  await c4.locator('[data-sc-act="scout-adopt-demo"]').click()
  assert.match(await page.locator('.cf-box').textContent(), /지금 기능만으로 따라 할 수 있는 데모 · 예제를 만드는 새 요청으로 넘겨요\(요청 글 머리에 「데모 · 예제 만들기」\)/)
  await page.locator('.cf-box textarea').fill('고객 시연용 — 휴대폰 화면으로')
  await page.locator('.cf-box [data-confirm="ok"]').click()
  await page.waitForFunction(() => (document.querySelector('.q-card.sc[data-scout="R-1205-04"]') || {}).dataset?.state === 'busy')
  assert.deepEqual(st.appends[2].body.values[0].slice(1), ['tester@example.com', 'R-1205-04', 'scout-adopt', 'as=demo\n고객 시연용 — 휴대폰 화면으로'])
  // 버림 — 까닭을 골라야 보냄(고르기 전엔 닫힘) · 글 첫 줄 reason=<낱말>, 그 아래 메모
  await scCard(page, 'R-1205-01').locator('[data-sc-act="scout-drop"]').click()
  const ok = page.locator('.cf-box [data-confirm="ok"]')
  assert.ok(await ok.isDisabled(), '까닭을 고르기 전에는 닫힘')
  assert.equal(await page.locator('.cf-box [data-need]').textContent(), '까닭을 골라야 보낼 수 있어요.')
  assert.ok(await ok.evaluate((b) => b.classList.contains('danger')))
  assert.deepEqual(await page.$$eval('.cf-box .sc-reason', (n) => n.map((x) => [x.querySelector('input').value, x.textContent, x.querySelector('input').checked])),
    [['known', '이미 알고 있음', false], ['irrelevant', '우리 제품과 상관없음', false], ['low', '가치가 낮음', false], ['dup', '다른 항목과 같음', false], ['other', '기타', false]])
  await page.locator('.cf-box [data-sc-reason="low"]').check()
  assert.ok(!(await ok.isDisabled()))
  assert.ok(await page.locator('.cf-box [data-need]').isHidden())
  await page.locator('.cf-box textarea').fill('우리 제품과 먼 규약 변경이에요')
  await ok.click()
  await page.waitForFunction(() => (document.querySelector('.q-card.sc[data-scout="R-1205-01"]') || {}).dataset?.state === 'busy')
  assert.deepEqual(st.appends[3].body.values[0].slice(1), ['tester@example.com', 'R-1205-01', 'scout-drop', 'reason=low\n우리 제품과 먼 규약 변경이에요'])
  // 다시 읽어도 처리 중(받은 사건으로 정함) → 수집기 처리: 결과 · 「조사」 탭 상태
  await page.locator('#refreshBtn').click()
  await page.waitForTimeout(400)
  assert.equal(await scCard(page, 'R-1205-02').getAttribute('data-state'), 'busy')
  const ev = st.book['받은 사건'], tab = st.book['조사']
  const res = { 'R-1205-02': '추가 조사 받음 — 조사 에이전트가 매시 정각에 블로그식 보고를 써요', 'R-1205-03': '채택(새 기능) — 새 요청으로 넘김(저장소 배분 대기)',
    'R-1205-04': '채택(데모 · 예제) — 새 요청으로 넘김(저장소 배분 대기)', 'R-1205-01': '버림 — 가치가 낮음' }
  ev.slice(-4).forEach((r) => { r[5] = kstIso(NOW + 30000); r[6] = res[r[2]] })
  tab.find((r) => r[0] === 'R-1205-04')[8] = '채택'
  tab.find((r) => r[0] === 'R-1205-02')[8] = '추가 조사 중'
  tab.find((r) => r[0] === 'R-1205-03')[8] = '채택'
  tab.find((r) => r[0] === 'R-1205-01')[8] = '버림'
  await page.clock.fastForward(61000)
  await page.waitForFunction(() => (document.querySelector('.q-card.sc[data-scout="R-1205-02"]') || {}).dataset?.state === 'open')
  assert.deepEqual((await scIds(page)).map((x) => x.slice(0, 2)), [['R-1205-02', '추가 조사 중'], ['R-1204-04', '추가 조사 중']])
  assert.deepEqual(await scCard(page, 'R-1205-02').locator('[data-sc-act]').evaluateAll((n) => n.map((b) => b.dataset.scAct)), ['scout-adopt-change', 'scout-adopt-demo', 'scout-drop'])
  assert.equal(await page.locator('#spN-scout').textContent(), '', '새로 · 보고 있음이 없으면 칸 머리 수 없음')
  await noOverflow(page, 'scout-1280')
  await ctx.close()
})

await check('(v1.14) 조사 — PO 아닌 역할(추가 조사만 · 채택 · 버림은 까닭) · 처리 중 줄 · 받지 않은 사건 · 휴대폰 390 · 어두운 화면 · 버림 확인 창', async () => {
  const book = scoutBook({}, (b) => {
    b['역할'].find((r) => r[0] === 'tester@example.com').splice(2, 3, false, true, false) // UI/UX 만
    b['받은 사건'].push([kstIso(NOW - 60000), 'reviewer@example.com', 'R-1205-01', 'scout-deepen', '', '', ''])
    b['받은 사건'].push([kstIso(NOW - 120000), 'tester@example.com', 'R-1205-02', 'scout-adopt', '', kstIso(NOW - 90000), '거절: 역할 없음(po)'])
  })
  const { ctx, page } = await newPage('scout-role', {}, { book })
  await signIn(page, ORIGIN + '?space=scout')
  await page.locator('#scoutList .q-card').first().waitFor()
  assert.equal(await page.locator('#spTab-scout').getAttribute('aria-selected'), 'true')
  const c1 = scCard(page, 'R-1205-01')
  assert.equal(await c1.getAttribute('data-state'), 'busy', '받은 사건에 처리 안 된 줄이 있으면 처리 중')
  assert.equal(await c1.locator('[data-sc-pending]').textContent(), '처리 중 · 추가 조사 — 수집기가 1분 안에 받아요.')
  const c2 = scCard(page, 'R-1205-02')
  assert.deepEqual(await c2.locator('[data-sc-act]').evaluateAll((n) => n.map((b) => b.dataset.scAct)), ['scout-deepen'])
  assert.match(await c2.locator('[data-sc-why="po"]').textContent(), /^채택 · 버림은 PO 역할이 있어야 보낼 수 있어요\(내 역할: UI\/UX\)/)
  assert.equal(await c2.locator('.act-msg.bad').textContent(), '「채택」 보낸 것을 받지 않았어요 — 거절: 역할 없음(po)')
  assert.deepEqual(await scCard(page, 'R-1204-04').locator('[data-sc-act]').count(), 0, '추가 조사 중 · PO 아님 — 단추 없음')
  await ctx.close()
  // 휴대폰 390 · 밝게 · 어둡게 / 1280 어둡게 / 버림 확인 창(390)
  for (const scheme of ['light', 'dark']) {
    const p = await newPage('scout-phone-' + scheme, { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: scheme }, { book: scoutBook() })
    await signIn(p.page, ORIGIN + '?space=scout')
    await p.page.locator('#scoutList .q-card').first().waitFor()
    await hideToast(p.page)
    await noOverflow(p.page, 'scout-390-' + scheme)
    const w = await p.page.locator('#scoutList .q-card').first().evaluate((n) => [n.scrollWidth, n.clientWidth])
    assert.ok(w[0] <= w[1] + 1, '카드가 넘치지 않음: ' + w)
    await shot(p.page, 'scout-390-' + scheme + '.png')
    if (scheme === 'dark') {
      await scCard(p.page, 'R-1205-01').locator('[data-sc-act="scout-drop"]').click()
      await p.page.locator('.cf-box [data-sc-reason="dup"]').check()
      await p.page.locator('.cf-box textarea').fill('R-1203-01 과 같은 소식')
      await shot(p.page, 'scout-drop-dialog-390.png')
      await p.page.locator('.cf-box [data-confirm="cancel"]').click()
      assert.equal(p.st.appends.length, 0, '취소하면 보내지 않음')
    }
    await p.ctx.close()
  }
  const d = await newPage('scout-dark', { colorScheme: 'dark' }, { book: scoutBook() })
  await signIn(d.page, ORIGIN + '?space=scout')
  await d.page.locator('#scoutList .q-card').first().waitFor()
  await hideToast(d.page)
  await shot(d.page, 'scout-1280-dark.png')
  await d.ctx.close()
})

await check('(v1.14) 조사 요청 — 칸 머리 단추 → 새 요청 서랍을 조사 요청으로(저장소 · 종류 · 음성 · 계획 먼저 숨김) · 비면 못 보냄 · scout-request 줄(key new · 글 + 드라이브 파일 + 링크) · 쓰던 새 요청 돌려놓기 · 처리 줄 · 휴대폰 390', async () => {
  const { ctx, page, st } = await newPage('scout-request', {}, { book: scoutBook() })
  await signIn(page)
  await boardReady(page)
  // 쓰던 새 요청 — 조사 요청을 닫으면 그대로 돌아와야 함
  await page.locator('#newReqBtn').click()
  await page.locator('#nrText').fill('쓰던 새 요청 글')
  await page.keyboard.press('Escape')
  await page.locator('#spTab-scout').click()
  const reqBtn = page.locator('#scoutReq [data-sc-req]')
  await reqBtn.waitFor()
  assert.equal(await reqBtn.textContent(), '조사 요청')
  await reqBtn.click()
  const dr = page.locator('.nr-drawer')
  await page.locator('#newDrawer').waitFor()
  assert.ok(await dr.evaluate((n) => n.classList.contains('nr-scout') && n.classList.contains('nr-research')))
  assert.equal(await page.locator('#nrTitle .nr-sc-only').textContent(), '조사 요청글 · 링크 · 파일을 주면 조사 에이전트가 바로 조사해 블로그식 보고를 써요')
  assert.ok(await page.locator('#nrTitle .nr-sc-only').isVisible())
  assert.ok(await page.locator('#nrTitle .nr-only-new').isHidden() && await page.locator('#nrTitle .nr-rs-only').isHidden())
  for (const id of ['#nrRepo', '#nrKind', '#nrRec', '#nrReview']) assert.ok(await page.locator(id).isHidden(), id + ' 숨김')
  assert.ok(await page.locator('#nrPick').isVisible() && await page.locator('#nrLinks').isVisible(), '파일 · 링크는 그대로')
  assert.equal(await page.locator('#nrText').inputValue(), '', '쓰던 새 요청 글은 조사 요청에 오지 않음')
  // 비면 못 보냄(글 · 링크 · 파일 가운데 하나)
  const send = page.locator('#nrSend')
  assert.equal(await send.textContent(), '조사 요청 보내기')
  assert.ok(await send.isDisabled())
  assert.equal(await send.getAttribute('data-why'), 'empty')
  assert.equal(await send.getAttribute('title'), '조사할 글 · 링크 · 파일 가운데 하나는 있어야 보낼 수 있어요')
  await page.locator('#nrText').press('Control+Enter')
  assert.equal(await page.locator('#nrMsg').textContent(), '조사할 글 · 링크 · 파일 가운데 하나는 있어야 보낼 수 있어요.')
  assert.equal(st.appends.length, 0)
  // 링크만 있어도 보낼 수 있음 → 글 · 파일 · 링크를 채워 보냄
  await page.locator('#nrLinks').fill('데모 흐름 https://example.com/demo/flow')
  assert.ok(!(await send.isDisabled()))
  await page.locator('#nrText').fill('이 회의 녹음으로 우리 제품 데모를 만들 수 있을까요?')
  await page.setInputFiles('#nrFile', [{ name: '회의 녹음.m4a', mimeType: 'audio/mp4', buffer: Buffer.from('m4a') }])
  await send.click()
  await page.waitForFunction(() => document.getElementById('newDrawer').hidden)
  assert.equal(st.appends.length, 1)
  assert.deepEqual(st.appends[0].body.values[0].slice(1), ['tester@example.com', 'new', 'scout-request',
    '이 회의 녹음으로 우리 제품 데모를 만들 수 있을까요?\n\n첨부:\n- kind=file mime=audio/mp4 회의 녹음.m4a https://drive.google.com/file/d/FILE1/view\n- 데모 흐름 https://example.com/demo/flow'])
  assert.equal(await page.locator('#toast').textContent(), '「조사 요청」 보냈어요 — 수집기가 1분 안에 받아 조사 에이전트를 바로 깨워요.')
  await page.locator('#scoutReq [data-sc-req-pending]').waitFor()
  assert.equal(await page.locator('#scoutReq [data-sc-req-pending]').textContent(), '처리 중 · 조사 요청 — 수집기가 1분 안에 받아 조사 에이전트를 바로 깨워요.')
  // 쓰던 새 요청은 그대로(조사 요청 글은 보낸 뒤 비움)
  await page.locator('#newReqBtn').click()
  assert.equal(await page.locator('#nrText').inputValue(), '쓰던 새 요청 글')
  assert.ok(await page.locator('#nrTitle .nr-only-new').isVisible() && await page.locator('#nrTitle .nr-sc-only').isHidden())
  await page.keyboard.press('Escape')
  await reqBtn.click()
  assert.equal(await page.locator('#nrText').inputValue(), '', '보낸 조사 요청은 비움')
  await page.locator('#nrText').fill('반쯤 쓴 조사 요청')
  await page.keyboard.press('Escape')
  await reqBtn.click()
  assert.equal(await page.locator('#nrText').inputValue(), '반쯤 쓴 조사 요청', '닫았다 열면 조사 요청 글도 그대로')
  await page.keyboard.press('Escape')
  // 수집기: 받음 — 새 항목(갈래 요청 · 추가 조사 중) · 처리 줄의 번호를 누르면 그 카드
  const ev = st.book['받은 사건']; const r = ev[ev.length - 1]
  r[5] = kstIso(NOW + 30000); r[6] = '조사 요청 받음 — R-1205-05 · 조사 에이전트를 바로 깨움'
  st.book['조사'].splice(3, 0, ['R-1205-05', kstIso(NOW + 30000), '요청', '이 회의 녹음으로 우리 제품 데모를 만들 수 있을까요?', '', '', '', '입력 파일 · 회의 녹음.m4a\n데모 흐름 https://example.com/demo/flow', '추가 조사 중', '', '', '', '조사 요청 · ' + kstIso(NOW + 30000).slice(0, 16).replace('T', ' ') + ' · 하윤'])
  await page.clock.fastForward(61000)
  await page.locator('#scoutReq [data-sc-req-last]').waitFor()
  assert.equal(await page.locator('#scoutReq [data-sc-req-last]').getAttribute('data-sc-req-last'), 'ok')
  assert.equal(await page.locator('#scoutReq [data-sc-req-last]').textContent(), '조사 요청 · 조사 요청 받음 — R-1205-05 · 조사 에이전트를 바로 깨움 R-1205-05')
  await page.locator('#scoutReq [data-sc-goto="R-1205-05"]').click()
  assert.ok(await scCard(page, 'R-1205-05').evaluate((n) => n.classList.contains('flash')))
  assert.equal(await scCard(page, 'R-1205-05').locator('[data-sc-kind-pill]').textContent(), '요청')
  assert.deepEqual(await scCard(page, 'R-1205-05').locator('[data-sc-act]').evaluateAll((n) => n.map((b) => b.dataset.scAct)), ['scout-adopt-change', 'scout-adopt-demo', 'scout-drop'])
  await ctx.close()
  // 실패 결과는 빨갛게
  const b = scoutBook({}, (bk) => bk['받은 사건'].push([kstIso(NOW - 120000), 'tester@example.com', 'new', 'scout-request', '', kstIso(NOW - 90000), '실패: 요청 내용이 없음']))
  const f = await newPage('scout-request-fail', {}, { book: b })
  await signIn(f.page, ORIGIN + '?space=scout')
  await f.page.locator('#scoutReq [data-sc-req-last]').waitFor()
  assert.equal(await f.page.locator('#scoutReq [data-sc-req-last]').getAttribute('data-sc-req-last'), 'bad')
  assert.ok(await f.page.locator('#scoutReq .act-msg.bad').isVisible())
  await f.ctx.close()
  // 휴대폰 390 — 조사 요청 서랍(넘치지 않음)
  const m = await newPage('scout-request-phone', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: 'light' }, { book: scoutBook() })
  await signIn(m.page, ORIGIN + '?space=scout')
  await m.page.locator('#scoutReq [data-sc-req]').click()
  await m.page.locator('#newDrawer').waitFor()
  await m.page.locator('#nrText').fill('이 제품은 우리 노트 앱과 무엇이 다른가요? 우리 기능만으로 비슷한 데모를 보일 수 있는지도 봐 주세요.')
  await m.page.locator('#nrLinks').fill('모아봇 https://example.com/moabot')
  await m.page.setInputFiles('#nrFile', [{ name: '회의 녹음.m4a', mimeType: 'audio/mp4', buffer: Buffer.from('m4a') }])
  await hideToast(m.page)
  await settle(m.page) // 서랍이 다 들어온 뒤에 찍는다
  await noOverflow(m.page, 'scout-request-390')
  const box = await m.page.locator('.nr-drawer').boundingBox()
  assert.ok(box.x >= 0 && box.x + box.width <= 391, '서랍이 화면 안: ' + JSON.stringify(box))
  await shot(m.page, 'scout-request-390.png')
  await m.ctx.close()
})

await check('(v1.14) 조사 — 약속 1.13 시트에서는 칸 · 단추를 모두 숨김(탭이 있어도) · 「조사」 탭이 없는 1.14 시트', async () => {
  for (const [tag, book] of [['1.13', scoutBook({ contract: '1.13' })], ['no-tab', scoutBook({ scout: false })]]) {
    const { ctx, page, st } = await newPage('scout-' + tag, {}, { book })
    await signIn(page, ORIGIN + '?space=scout')
    await boardReady(page)
    await page.waitForTimeout(200)
    assert.equal(await page.locator('#spTab-scout').count(), 0, tag + ': 조사 칸 단추 없음')
    assert.equal(await page.locator('#scoutView').count(), 0)
    assert.equal(await page.locator('#spTab-changes').getAttribute('aria-selected'), 'true', tag + ': ?space=scout 는 변경으로')
    assert.ok(await page.locator('#boardView').isVisible())
    assert.deepEqual(await page.$$eval('#spaces .sp', (n) => n.map((b) => b.dataset.space)), ['changes', 'qa', 'asks'])
    if (tag === '1.13') assert.ok(st.gets >= 1)
    await ctx.close()
  }
})

await check('(v1.14) 조사 — 미리 보기판(스냅숏의 scout): 칸 · 카드는 보이고 보내는 단추 대신 까닭', async () => {
  const snapFile = path.join(TMP, 'snapshot-scout.json')
  fs.writeFileSync(snapFile, JSON.stringify(scoutExample(NOW).snapshot))
  const PV = path.join(TMP, 'preview-scout')
  execFileSync('node', [path.join(HERE, 'build.mjs'), PV, '--preview', snapFile], { stdio: 'pipe' })
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 860 } })
  const page = await ctx.newPage()
  page.on('pageerror', (e) => problems.push(`[preview-scout] pageerror: ${e.message}`))
  await page.clock.install({ time: NOW })
  await page.goto('file://' + path.join(PV, 'index.html') + '?space=scout')
  await page.locator('#scoutList .q-card').first().waitFor()
  assert.equal(await page.locator('#scoutList .q-card').count(), 5)
  assert.equal(await page.locator('#scoutList [data-sc-act]').count(), 0)
  assert.equal(await page.locator('#scoutList [data-sc-why="preview"]').count(), 5)
  assert.equal(await page.locator('[data-sc-req]').count(), 0, '미리 보기에는 조사 요청 단추 대신 까닭')
  assert.equal(await page.locator('#scoutReq [data-sc-req-why="preview"]').count(), 1)
  await ctx.close()
})

// (v1.19 · 2026-12-19) 끝난(종료 · 버림) change 에도 피드백 — 수집기가 inbox 에 ended 줄을 쓰고 오케스트레이터가 후속 change(재작업)로 잇는다
await check('(v1.19) 끝난 change 피드백 — 종료 · 버림 서랍에 「피드백 보내기」만(Accept · 보류 · 버림 없음) · 「후속 change(재작업)로」 안내 · 보내기 → 「받은 사건」 feedback 줄 · 처리 결과 · 역할 없음은 그대로 · 약속 1.18 시트는 예전처럼 · 휴대폰 390', async () => {
  const book19 = () => toSheet(example(NOW), { contract: '1.19' })
  const TEXT = '어두운 화면에서 표 머리 글씨가 여전히 흐려요.\n설정 화면도요.'
  {
    const { ctx, page, st } = await newPage('fb-ended', {}, { book: book19() })
    await signIn(page)
    await boardReady(page)
    // 종료 — 피드백 단추 하나 · 안내 · 지난 사건(Accept)은 그대로
    await page.locator('.kc[data-key="notes/dark-theme-tokens"]').click()
    const acts = page.locator('#drawer .acts')
    await acts.locator('[data-act="feedback"]').waitFor()
    assert.deepEqual(await acts.locator('[data-act]').evaluateAll((n) => n.map((b) => b.dataset.act)), ['feedback'], 'Accept · 보류 · 버림은 없음')
    assert.equal(await acts.locator('[data-ended]').getAttribute('data-ended'), '종료')
    assert.equal(await acts.locator('[data-ended]').textContent(), '끝난 change(종료) — 피드백을 보내면 이 change 를 고치는 후속 change(재작업)로 이어 가요. 이 change 를 다시 열지는 않아요.')
    assert.equal(await acts.locator('[data-act="feedback"] .act-sub').textContent(), '후속 change(재작업)로')
    assert.match(await acts.locator('.act-who').textContent(), /보내는 사람 tester@example\.com/)
    assert.equal(await acts.locator('.ev-list li[data-ev-kind="accept"]').count(), 1, '지난 사건은 그대로')
    assert.equal(await acts.locator('[data-why]').count(), 0)
    // 글 칸 — 끝난 change 의 안내 글
    await acts.locator('[data-act="feedback"]').click()
    const ta = acts.locator('.fb-box textarea')
    await ta.waitFor()
    assert.equal(await acts.locator('[data-act="feedback"]').getAttribute('aria-expanded'), 'true')
    assert.equal(await ta.getAttribute('placeholder'), '무엇을 고치면 좋을지 적어 주세요 — 끝난 change 라 이 글로 후속 change(재작업)를 만들어요.')
    await ta.fill(TEXT)
    await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = b.querySelector('.acts').offsetTop - 120 })
    await page.waitForTimeout(200)
    await hideToast(page)
    await shot(page, 'detail-ended-feedback-1280.png')
    // 보내기 → 「받은 사건」 A~E 한 줄(진행 중 change 와 같은 꼴)
    await acts.locator('[data-fb-send]').click()
    await page.waitForFunction(() => /「피드백」 보냈어요/.test(document.querySelector('#drawer .act-msg').textContent) && document.querySelectorAll('#drawer .ev-list li[data-ev-kind="feedback"]').length === 1)
    assert.equal(st.appends.length, 1)
    assert.equal(st.appends[0].query.valueInputOption, 'RAW')
    assert.deepEqual(st.appends[0].body.values[0].slice(1), ['tester@example.com', 'notes/dark-theme-tokens', 'feedback', TEXT])
    assert.ok(await acts.locator('.fb-box').isHidden(), '보낸 뒤 글 칸을 접는다')
    assert.equal(await acts.locator('.ev-list li[data-ev-kind="feedback"]').getAttribute('data-ev'), 'pending')
    // 수집기가 처리 — 결과(끝난 change · 후속 change 로 이어 감)가 지난 사건에
    const evs = st.book['받은 사건']
    const r = evs.filter((x) => x[2] === 'notes/dark-theme-tokens' && x[3] === 'feedback').pop()
    r[5] = kstIso(NOW + 30000); r[6] = '피드백 받음 — 끝난 change(종료) · 후속 change 로 이어 감'
    await page.clock.fastForward(61000)
    await page.waitForFunction(() => { const li = document.querySelector('#drawer .ev-list li[data-ev-kind="feedback"]'); return li && li.dataset.ev === 'ok' })
    assert.match(await acts.locator('.ev-list li[data-ev-kind="feedback"]').textContent(), /피드백 받음 — 끝난 change\(종료\) · 후속 change 로 이어 감/)
    assert.deepEqual(await acts.locator('[data-act]').evaluateAll((n) => n.map((b) => b.dataset.act)), ['feedback'], '다시 보낼 수 있음')
    await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = b.querySelector('.acts').offsetTop - 120 })
    await page.waitForTimeout(200)
    await hideToast(page)
    await shot(page, 'detail-ended-feedback-sent-1280.png')
    await page.keyboard.press('Escape')
    // 버림(지난 사건 없음 — 예전에는 「검수 · 피드백」 칸이 없었다)
    await page.locator('.kc[data-key="book/old-faq-cleanup"]').click()
    await page.locator('#drawer .acts [data-ended="버림"]').waitFor()
    assert.deepEqual(await page.locator('#drawer .acts [data-act]').evaluateAll((n) => n.map((b) => b.dataset.act)), ['feedback'])
    assert.match(await page.locator('#drawer .acts [data-ended]').textContent(), /^끝난 change\(버림\) — /)
    assert.ok(await page.locator('#drawer .acts .ev-list').isHidden())
    await ctx.close()
  }
  {
    // 역할 검사는 그대로 — 「역할」 탭에 없는 사람은 끝난 change 에도 보기만
    const { ctx, page, st } = await newPage('fb-ended-no-role', {}, { book: book19(), who: { email: 'guest@example.com', hd: 'example.com', name: '손님', email_verified: true } })
    await signIn(page)
    await boardReady(page)
    await page.locator('.kc[data-key="notes/dark-theme-tokens"]').click()
    await page.locator('#drawer .acts [data-role="none"]').waitFor()
    assert.equal(await page.locator('#drawer .acts [data-act]').count(), 0)
    assert.equal(await page.locator('#drawer .acts [data-ended]').count(), 0)
    assert.equal(st.appends.length, 0)
    await ctx.close()
  }
  {
    // 약속 1.18 시트(옛 수집기 — 끝난 change 의 피드백을 진행 중인 것처럼 넘김) — 예전처럼 끝난 change 에는 단추가 없다
    const { ctx, page } = await newPage('fb-ended-118', {}, { book: toSheet(example(NOW), { contract: '1.18' }) })
    await signIn(page)
    await boardReady(page)
    await page.locator('.kc[data-key="notes/dark-theme-tokens"]').click()
    await page.locator('#drawer .acts .ev-list li[data-ev-kind="accept"]').waitFor()
    assert.equal(await page.locator('#drawer .acts [data-act]').count(), 0)
    assert.equal(await page.locator('#drawer .acts [data-ended]').count(), 0)
    await page.keyboard.press('Escape')
    await page.locator('.kc[data-key="book/old-faq-cleanup"]').click()
    await page.locator('#drawer .detail[data-key="book/old-faq-cleanup"]').waitFor()
    assert.equal(await page.locator('#drawer .acts').count(), 0, '사건 없는 끝난 change 는 칸도 없다')
    await ctx.close()
  }
  for (const scheme of ['light', 'dark']) {
    // 휴대폰 390 — 안내 · 단추 · 글 칸이 옆으로 넘치지 않음
    const { ctx, page } = await newPage('fb-ended-phone-' + scheme, { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: scheme }, { book: book19() })
    await signIn(page, ORIGIN + '?open=' + encodeURIComponent('notes/dark-theme-tokens'))
    const acts = page.locator('#drawer .acts')
    await acts.locator('[data-act="feedback"]').waitFor()
    await acts.locator('[data-act="feedback"]').tap()
    await acts.locator('.fb-box textarea').fill(TEXT)
    await page.waitForTimeout(400)
    await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = b.querySelector('.acts').offsetTop - 80 })
    await page.waitForTimeout(200)
    const fit = await acts.evaluate((n) => { const d = n.closest('#drawerBody').getBoundingClientRect(); return [...n.querySelectorAll('.act-note, .act-row .btn, .fb-box textarea, [data-fb-send]')].every((x) => { const r = x.getBoundingClientRect(); return r.left >= d.left - 0.5 && r.right <= d.right + 0.5 }) })
    assert.ok(fit, '서랍 안에 들어감')
    await noOverflow(page, 'fb-ended-phone-' + scheme)
    await hideToast(page)
    await shot(page, 'detail-ended-feedback-390-' + scheme + '.png')
    await ctx.close()
  }
})

// (v1.21) 처리 현황 — 일별(14일) · 주별(8주) 막대 · 표 · 칸을 누르면 change 목록. 예시 장부를 수집기 throughput.py 로 센 것(tp-example.py)을 그대로 시트에 —
//   화면이 다시 센 숫자가 수집기 숫자와 같은지 본다(저장소 · 유형 거르기는 사건 줄로 다시 셈).
const TP_EX = () => throughputExample(NOW)
const tpBook = (opt = {}) => toSheet(TP_EX(), Object.assign({ contract: '1.21' }, opt))
const tpCells = (page, sel) => page.locator(sel + ' tbody tr').evaluateAll((rows) => rows.map((r) => [r.dataset.tpRow, [...r.querySelectorAll('td')].map((td) => td.textContent)]))
await check('(v1.21) 처리 현황 — 통계 보기 맨 위 카드 · 오늘 · 이번 주 · 일별 14줄 · 주별 8줄 = 수집기 숫자 · 기록 일부 · 기록 없음 · 재검수 — · 칸을 누르면 change 목록 · 막대 가리키기 · 저장소 · 유형 · 요청자 거르기', async () => {
  const ex = TP_EX(), tp = ex.snapshot.throughput
  const { ctx, page } = await newPage('tp', {}, { book: tpBook() })
  await signIn(page, ORIGIN + '?view=stats')
  await page.locator('#tpCard').waitFor()
  assert.ok(await page.locator('#tpCard').isVisible())
  assert.equal(await page.evaluate(() => document.querySelector('#statsView .card:not([hidden])').id), 'tpCard', '통계 보기 첫 카드')
  // 표 — 줄 수 · 칸 숫자 = 수집기 · 재검수 모름은 —
  const days = await tpCells(page, '#tpDayTable'), weeks = await tpCells(page, '#tpWeekTable')
  assert.equal(days.length, 14)
  assert.equal(weeks.length, 8)
  const KINDS = ['구현 끝', '재검수', '검수', '버림', '홍보 게시', '홍보 안 함'], TYPES7 = ['기능 추가', '개선', '결함 수정', '운영', '문서 · 영상', '조사', '유형 없음']
  for (const [rowId, cells] of days.concat(weeks)) {
    const [unit, from] = rowId.split('|')
    const p = tp.periods.find((x) => x.unit === unit && x.from === from)
    assert.ok(p, rowId)
    assert.deepEqual(cells.slice(0, 6), KINDS.map((k) => (p.counts[k] == null ? '—' : String(p.counts[k]))), rowId)
    assert.deepEqual(cells.slice(6), TYPES7.map((t) => String(p.types[t])), rowId + ' 유형(유형 없음 칸 포함 — 예시에 유형 없는 change 가 있음)')
  }
  assert.equal(days[0][0], '일|2026-12-05')
  assert.equal(weeks[0][0], '주|2026-11-30')
  const pill = (unit, from) => page.locator(`tr[data-tp-row="${unit}|${from}"] .tp-cover`)
  assert.equal(await pill('일', '2026-11-23').textContent(), '기록 없음')
  assert.equal(await pill('일', '2026-11-22').textContent(), '일부')
  assert.equal(await pill('일', '2026-11-25').textContent(), '재검수 모름')
  assert.equal(await pill('일', '2026-11-27').textContent(), '재검수 일부')
  assert.equal(await pill('일', '2026-12-05').count(), 0)
  assert.equal(await pill('주', '2026-10-12').textContent(), '기록 없음')
  // 오늘 · 이번 주 요약
  const today = tp.periods[0]
  const kpi = await page.locator('#tpKpi [data-tp-kpi="일"]').textContent()
  assert.match(kpi, new RegExp('오늘 12-05\\(토\\).*구현 끝 ' + today.counts['구현 끝'] + '.*검수 ' + today.counts['검수']))
  assert.match(await page.locator('#tpKpi [data-tp-kpi="주"]').textContent(), /이번 주 11-30 ~ 12-06/)
  // 막대 — 일 14 · 주 8 칸, 오늘 막대 끝에만 숫자, 가리키면 그 기간의 숫자
  assert.equal(await page.locator('#tpDayChart g[data-tp-band]').count(), 14)
  assert.equal(await page.locator('#tpWeekChart g[data-tp-band]').count(), 8)
  assert.ok(await page.locator('#tpDayChart g.is-now .cap').count() >= 1)
  assert.equal(await page.locator('#tpDayChart g:not(.is-now) .cap').count(), 0, '숫자는 마지막 칸에만')
  assert.equal(await page.locator('#tpWeekChart g.tp-band rect.tp-cov.is-empty').count(), 2, '기록 없는 주는 회색 바탕')
  await page.locator('#tpDayChart g[data-tp-band="일|2026-12-04"] .tp-hit').hover()
  const tip = page.locator('#tpDayChart .tp-tip')
  await tip.waitFor()
  const d4 = tp.periods.find((x) => x.unit === '일' && x.from === '2026-12-04')
  assert.match(await tip.textContent(), new RegExp('12-04\\(금\\)' + d4.counts['구현 끝'] + ' 구현 끝' + d4.counts['검수'] + ' 검수'))
  assert.match(await page.locator('#tpDayChart g[data-tp-band="일|2026-12-04"]').getAttribute('aria-label'), /구현 끝 \d+, 재검수 \d+, 검수 \d+/)
  await noOverflow(page, 'tp-1280')
  await hideToast(page)
  await page.mouse.move(5, 5)
  await page.locator('#tpCard').screenshot({ path: path.join(SHOTS, 'tp-1280-light.png') })
  // 칸을 누르면 그 change 목록(유형 칸은 검수 중 그 유형만) · 다시 누르면 닫힘
  const ev = (unit, from, kind, type) => tp.events.filter((x) => (unit === '일' ? x.day : x.week) === from && x.kind === kind && (!type || (x.type || '유형 없음') === type))
  await page.locator('button[data-tp="일|2026-12-05|검수|"]').click()
  await page.locator('#tpDayList li').first().waitFor()
  assert.equal(await page.locator('#tpDayList li').count(), ev('일', '2026-12-05', '검수').length)
  assert.match(await page.locator('#tpDayList .tp-list-h').textContent(), /12-05\(토\) · 검수/)
  assert.ok(await page.locator('#tpDayList li[data-tp-item="검수|notes/tp-folder-colors"] .tp-t').textContent() === '폴더 색 고르기', '제목은 「통계」 탭에서')
  assert.equal(await page.locator('button[data-tp="일|2026-12-05|검수|"]').getAttribute('aria-pressed'), 'true')
  await page.locator('#tpDayList').screenshot({ path: path.join(SHOTS, 'tp-list-1280-light.png') })
  await page.locator('button[data-tp="일|2026-12-05|검수|"]').click()
  assert.ok(await page.locator('#tpDayList').isHidden())
  await page.locator('button[data-tp="주|2026-11-30|검수|결함 수정"]').click()
  await page.locator('#tpWeekList li').first().waitFor()
  assert.equal(await page.locator('#tpWeekList li').count(), ev('주', '2026-11-30', '검수', '결함 수정').length)
  assert.ok((await page.locator('#tpWeekList .pill.type').allTextContents()).every((x) => x === '결함 수정'))
  await page.locator('#tpWeekList .tp-x').click()
  // 막대 칸을 누르면 그날의 모든 처리
  await page.locator('#tpDayChart g[data-tp-band="일|2026-12-04"] .tp-hit').click()
  await page.locator('#tpDayList li').first().waitFor()
  assert.equal(await page.locator('#tpDayList li').count(), tp.events.filter((x) => x.day === '2026-12-04').length)
  assert.match(await page.locator('#tpDayList .tp-list-h').textContent(), /모든 처리/)
  await page.keyboard.press('Escape')
  // 저장소 거르기 — 사건 줄로 다시 셈
  await page.selectOption('#repoSel', 'book')
  const bookToday = (k) => String(tp.events.filter((x) => x.day === '2026-12-05' && x.kind === k && x.repoShort === 'book').length)
  const row0 = (await tpCells(page, '#tpDayTable'))[0][1]
  assert.deepEqual([row0[0], row0[2]], [bookToday('구현 끝'), bookToday('검수')])
  const bookWeek = tp.events.filter((x) => x.week === '2026-11-30' && x.kind === '검수' && x.repoShort === 'book').length
  assert.equal((await tpCells(page, '#tpWeekTable'))[0][1][2], String(bookWeek))
  assert.match(await page.locator('#tpSub').textContent(), /저장소 book 만/)
  await page.selectOption('#repoSel', '')
  // 유형 거르기 — 그 유형의 change 만(검수 칸 = 그 유형 칸)
  await page.selectOption('#typeSel', '결함 수정')
  const fx = (await tpCells(page, '#tpWeekTable'))[0][1]
  assert.equal(fx[2], fx[6 + 2], '검수 = 결함 수정 칸')
  assert.equal(fx[2], String(tp.periods.find((x) => x.unit === '주' && x.from === '2026-11-30').types['결함 수정']))
  // 요청자 거르기 — 사건 줄에는 요청자가 없어 「통계」 탭의 그 key 요청자로
  await page.selectOption('#typeSel', '')
  await page.selectOption('#requesterSel', '민서')
  const reqOf = Object.fromEntries(ex.stats.map((e) => [e.key, e.requester]))
  const minW = (k) => String(tp.events.filter((x) => x.week === '2026-11-30' && x.kind === k && reqOf[x.key] === '민서').length)
  const mw = (await tpCells(page, '#tpWeekTable'))[0][1]
  assert.deepEqual([mw[0], mw[2]], [minW('구현 끝'), minW('검수')])
  assert.match(await page.locator('#tpSub').textContent(), /요청자 민서 만/)
  await ctx.close()
})

await check('(v1.21) 처리 현황 — 어둡게 1280 · 휴대폰 390(밝게 · 어둡게)에서 넘치지 않음 · 표는 카드 안에서 옆으로 · 첫 칸 고정', async () => {
  {
    const { ctx, page } = await newPage('tp-dark', { colorScheme: 'dark' }, { book: tpBook() })
    await signIn(page, ORIGIN + '?view=stats')
    await page.locator('#tpCard').waitFor()
    await page.locator('button[data-tp="일|2026-12-05|구현 끝|"]').click()
    await hideToast(page)
    await page.locator('#tpCard').screenshot({ path: path.join(SHOTS, 'tp-1280-dark.png') })
    await ctx.close()
  }
  for (const scheme of ['light', 'dark']) {
    const { ctx, page } = await newPage('tp-phone-' + scheme, { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: scheme },
      { book: tpBook() })
    await signIn(page, ORIGIN + '?view=stats')
    await page.locator('#tpCard').waitFor()
    await noOverflow(page, 'tp-390-' + scheme)
    const w = await page.locator('#tpDayTable').evaluate((t) => { const box = t.parentElement; return [box.scrollWidth > box.clientWidth, box.getBoundingClientRect().right <= window.innerWidth + 1] })
    assert.deepEqual(w, [true, true], '표만 카드 안에서 옆으로 민다')
    const sticky = await page.locator('#tpDayTable').evaluate((t) => { t.parentElement.scrollLeft = 300; const th = t.querySelector('tbody th'); return Math.abs(th.getBoundingClientRect().left - t.parentElement.getBoundingClientRect().left) < 2 })
    assert.ok(sticky, '기간 칸은 옆으로 밀어도 남음')
    await page.locator('#tpDayTable').evaluate((t) => { t.parentElement.scrollLeft = 0 })
    const bars = await page.locator('#tpDayChart svg').evaluate((s) => s.getBoundingClientRect().right <= window.innerWidth + 1)
    assert.ok(bars, '막대 그림이 화면 안')
    await page.locator('#tpDayChart g[data-tp-band="일|2026-12-05"] .tp-hit').tap()
    await page.locator('#tpDayList li').first().waitFor()
    await noOverflow(page, 'tp-390-list-' + scheme)
    await hideToast(page)
    await page.locator('#tpCard').screenshot({ path: path.join(SHOTS, 'tp-390-' + scheme + '.png') })
    await ctx.close()
  }
})

await check('(v1.21) 처리 현황 — 「처리 현황」 탭이 없는 시트(옛 수집기)는 카드를 숨기고 나머지 통계는 그대로 · 미리 보기판(스냅숏 throughput)도 보임', async () => {
  const { ctx, page } = await newPage('tp-notab', {}, { book: tpBook({ throughput: false }) })
  await signIn(page, ORIGIN + '?view=stats')
  await page.locator('#statsView #byType .hbar').first().waitFor()
  assert.ok(await page.locator('#tpCard').isHidden())
  await ctx.close()
  const snapFile = path.join(TMP, 'snapshot-tp.json')
  const snap = TP_EX().snapshot
  fs.writeFileSync(snapFile, JSON.stringify(snap))
  const PV = path.join(TMP, 'preview-tp')
  execFileSync('node', [path.join(HERE, 'build.mjs'), PV, '--preview', snapFile], { stdio: 'pipe' })
  const c2 = await browser.newContext({ viewport: { width: 1280, height: 860 } })
  const p2 = await c2.newPage()
  p2.on('pageerror', (e) => problems.push(`[preview-tp] pageerror: ${e.message}`))
  await p2.clock.install({ time: NOW })
  await p2.goto('file://' + path.join(PV, 'index.html') + '?view=stats')
  await p2.locator('#tpCard').waitFor()
  const d0 = (await tpCells(p2, '#tpDayTable'))[0][1]
  assert.equal(d0[2], String(snap.throughput.periods[0].counts['검수']))
  await c2.close()
})

// (v1.20 · 2026-12-19) 요청 장부 — 시트 「요청」 탭: 대시보드 · 채팅 · 음성으로 받은 요청과 만든 change(수집기 reqledger)
const reqBook = (opt = {}) => toSheet(requestsExample(NOW), { contract: '1.20', ...opt })
const rqCards = (page) => page.$$eval('#reqList .q-card.rqx', (n) => n.map((x) => [x.dataset.via, x.dataset.state, (x.querySelector('[data-rq-id]') || {}).textContent || '', x.querySelector('[data-rq-text]').textContent.slice(0, 20)]))
await check('(v1.20) 요청 칸 — 칸 머리(접수 중 수) · 받은 곳 배지 · 번호 · 요청자 · 만든 change(누르면 자세히) · 접수 중 · 질문으로 접수 · 만들지 않음 · 보드에서 빠진 change · 긴 글 접기 · 받은 곳 거르기', async () => {
  const { ctx, page, st } = await newPage('requests', {}, { book: reqBook() })
  await signIn(page)
  await boardReady(page)
  await page.locator('#spTab-requests').waitFor()
  assert.deepEqual(await page.$$eval('#spaces .sp', (n) => n.filter((b) => !b.hidden).map((b) => b.dataset.space)), ['changes', 'requests', 'qa', 'asks'])
  assert.equal(await page.locator('#spN-requests').textContent(), '1', '접수 중(아직 change 를 만들지 않음) 하나')
  await page.locator('#spTab-requests').click()
  await page.locator('#reqList .q-card').first().waitFor()
  assert.equal(new URL(page.url()).searchParams.get('space'), 'requests')
  assert.ok(await page.locator('#boardView').isHidden() && await page.locator('#qaView').isHidden(), '다른 칸은 숨김')
  assert.equal(await page.locator('#reqCount').textContent(), '11')
  // 줄 순서는 수집기 그대로(받은 때 늦은 것부터)
  assert.deepEqual((await rqCards(page)).map((x) => x.slice(0, 2)), [['음성', 'made'], ['대시보드', 'wait'], ['채팅', 'made'], ['대시보드', 'made'], ['채팅', 'made'],
    ['조사', 'made'], ['대시보드', 'qa'], ['그 밖', 'made'], ['음성', 'made'], ['대시보드', 'bad'], ['채팅', 'made']])
  const card = (uid) => page.locator(`#reqList .q-card.rqx[data-rq="${uid}"]`)
  // 음성: 받은 곳 배지 「음성」 + 접수 번호, 요청자 PO, 만든 change(단계와 함께)
  const v = card('V-1205-03')
  assert.equal(await v.locator('.rq-via').textContent(), '음성')
  assert.equal(await v.locator('.rq-via').getAttribute('title'), '받은 곳 — 음성 · V-1205-03')
  assert.deepEqual(await v.locator('.q-id').allTextContents(), ['V-1205-03'], '번호는 한 번만')
  assert.equal(await v.locator('[data-rq-by]').textContent(), '· PO')
  assert.match(await v.locator('[data-rq-text]').textContent(), /^채팅 · 음성으로 한 요청도 시트 「요청」 탭에 남게 해 주세요\.\n\(음성 받아쓰기/)
  assert.equal(await v.locator('.rq-lead').textContent(), '만든 change')
  assert.equal(await v.locator('[data-rq-stage]').getAttribute('data-rq-stage'), '구현 중')
  // 채팅: 번호 C-…, 누르면 그 change 자세히 보기
  const c = card('C-1205-02')
  assert.equal(await c.locator('.rq-via').textContent(), '채팅')
  assert.deepEqual(await c.locator('.q-id').allTextContents(), ['C-1205-02'])
  await c.locator('[data-rq-key="notes/share-link-expiry"]').click()
  await page.locator('#drawer .detail[data-key="notes/share-link-expiry"]').waitFor()
  await page.keyboard.press('Escape')
  await page.locator('#drawer').waitFor({ state: 'hidden' })
  assert.equal(new URL(page.url()).searchParams.get('space'), 'requests', '닫으면 요청 칸 그대로')
  // 대시보드 음성만 보낸 요청 — change 여럿
  const d = page.locator('#reqList .q-card.rqx[data-via="대시보드"][data-state="made"]')
  assert.equal(await d.locator('[data-rq-text]').textContent(), '(글 없음 — 첨부 음성 1)')
  assert.equal(await d.locator('.rq-lead').textContent(), '만든 change 2개')
  assert.deepEqual(await d.locator('[data-rq-key]').evaluateAll((n) => n.map((x) => x.dataset.rqKey)), ['notes/offline-sync', 'book/onboarding-guide'])
  assert.equal(await d.locator('[data-rq-by]').textContent(), '· 하윤')
  // 접수 중 · 질문으로 접수(누르면 그 질문) · 만들지 않음
  const w = page.locator('#reqList .q-card.rqx[data-state="wait"]')
  assert.equal(await w.locator('[data-rq-state]').textContent(), '접수 — change 만드는 중')
  assert.match(await w.locator('.rq-result').textContent(), /접수 — 저장소 배분 대기/)
  const b = page.locator('#reqList .q-card.rqx[data-state="bad"]')
  assert.equal(await b.locator('[data-rq-state]').textContent(), '만들지 않음')
  assert.equal(await b.locator('[data-rq-text]').textContent(), '(글 없음)')
  // 긴 글은 접어서 — 「전체 보기」 · 「접기」
  const long = card('C-1205-01')
  const short = await long.locator('[data-rq-text]').textContent()
  assert.ok(short.endsWith('…') && short.length <= 280, short.length)
  await long.locator('[data-rq-toggle]').click()
  assert.equal(await card('C-1205-01').locator('[data-rq-toggle]').textContent(), '접기')
  assert.ok((await card('C-1205-01').locator('[data-rq-text]').textContent()).length > 280)
  await card('C-1205-01').locator('[data-rq-toggle]').click()
  // 보드에서 빠진 change 는 누를 수 없고 「보드에 없음」
  const gone = card('C-1201-01')
  assert.equal(await gone.locator('button[data-rq-key]').count(), 0)
  assert.equal(await gone.locator('[data-rq-stage]').textContent(), '보드에 없음')
  // 그 밖(받은 곳 글 그대로) · 조사 채택
  assert.equal(await card('E-1205-01').locator('.rq-via').textContent(), '화면 녹화(채팅 방)')
  assert.equal(await page.locator('#reqList .q-card.rqx[data-via="조사"] .q-id').textContent(), 'R-1203-02')
  await hideToast(page)
  await shot(page, 'requests-1280-light.png')
  // 받은 곳 거르기(같은 것을 다시 누르면 풀림)
  assert.deepEqual(await page.$$eval('#reqVias .lv-chip', (n) => n.map((x) => x.textContent)), ['전체 11', '대시보드 4', '채팅 3', '음성 2', '조사 1', '그 밖 1'])
  await page.locator('#reqVias [data-rq-via="음성"]').click()
  assert.deepEqual((await rqCards(page)).map((x) => x[0]), ['음성', '음성'])
  assert.equal(await page.locator('#reqCount').textContent(), '2')
  await page.locator('#reqVias [data-rq-via="음성"]').click()
  await page.locator('#reqVias [data-rq-via="채팅"]').click()
  assert.deepEqual((await rqCards(page)).map((x) => x[2]), ['C-1205-02', 'C-1205-01', 'C-1201-01'])
  await page.locator('#reqVias [data-rq-via=""]').click()
  assert.equal((await rqCards(page)).length, 11)
  // 질문으로 접수 → 그 질문 카드
  await page.locator('#reqList [data-rq-qa="Q-1205-02"]').click()
  await page.locator('.qa[data-qa="Q-1205-02"]').waitFor()
  assert.equal(await page.locator('#spTab-qa').getAttribute('aria-selected'), 'true')
  // 주소로 바로 열기 — ?space=requests
  await page.goto(ORIGIN + '?space=requests')
  await page.locator('#reqList .q-card').first().waitFor()
  assert.equal(await page.locator('#spTab-requests').getAttribute('aria-selected'), 'true')
  assert.equal(st.appends.length, 0, '보내는 것이 없다')
  await ctx.close()
})

await check('(v1.20) 요청 칸 — 휴대폰 390(밝게 · 어둡게) · 1280 어둡게 — 넘치지 않음', async () => {
  for (const [tag, ctxOpt] of [['390-light', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: 'light' }],
    ['390-dark', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, colorScheme: 'dark' }],
    ['1280-dark', { colorScheme: 'dark' }]]) {
    const { ctx, page } = await newPage('requests-' + tag, ctxOpt, { book: reqBook() })
    await signIn(page, ORIGIN + '?space=requests')
    await page.locator('#reqList .q-card').first().waitFor()
    await page.waitForTimeout(300)
    assert.equal(await page.locator('#spTab-requests').getAttribute('aria-selected'), 'true')
    const fit = await page.evaluate(() => { const w = document.documentElement.clientWidth; return [...document.querySelectorAll('#reqList .q-card.rqx')].every((x) => { const r = x.getBoundingClientRect(); return r.left >= -0.5 && r.right <= w + 0.5 }) })
    assert.ok(fit, tag + ': 카드가 화면 안에')
    await noOverflow(page, 'requests-' + tag)
    await hideToast(page)
    await shot(page, 'requests-' + tag + '.png')
    await ctx.close()
  }
})

await check('(v1.20) 요청 칸 — 약속 1.19 시트(탭이 있어도) · 「요청」 탭이 없는 1.20 시트는 칸 없음 · 빈 탭 안내 · 미리 보기판(스냅숏의 requests)', async () => {
  for (const [tag, book] of [['1.19', reqBook({ contract: '1.19' })], ['no-tab', reqBook({ requests: false })]]) {
    const { ctx, page } = await newPage('requests-' + tag, {}, { book })
    await signIn(page, ORIGIN + '?space=requests')
    await boardReady(page)
    await page.waitForTimeout(200)
    assert.equal(await page.locator('#spTab-requests').count(), 0, tag + ': 요청 칸 단추 없음')
    assert.equal(await page.locator('#spTab-changes').getAttribute('aria-selected'), 'true', tag + ': ?space=requests 는 변경으로')
    assert.deepEqual(await page.$$eval('#spaces .sp', (n) => n.map((b) => b.dataset.space)), ['changes', 'qa', 'asks'])
    await ctx.close()
  }
  {
    // 빈 「요청」 탭(머리글만) — 칸은 보이고 빈 안내 · 칸 머리 숫자 없음
    const book = reqBook()
    book['요청'] = book['요청'].slice(0, 1)
    const { ctx, page } = await newPage('requests-empty', {}, { book })
    await signIn(page, ORIGIN + '?space=requests')
    await page.locator('#reqList [data-rq-empty]').waitFor()
    assert.equal(await page.locator('#reqList [data-rq-empty]').textContent(), '아직 요청이 없어요 — 「새 요청」 · 채팅 · 음성으로 맡기면 작업자가 change 를 만들 때 여기에 쌓여요.')
    assert.equal(await page.locator('#spN-requests').textContent(), '')
    assert.equal(await page.locator('#reqCount').textContent(), '0')
    await ctx.close()
  }
  const ex = requestsExample(NOW)
  const snapFile = path.join(TMP, 'snapshot-requests.json')
  fs.writeFileSync(snapFile, JSON.stringify(ex.snapshot))
  const PV = path.join(TMP, 'preview-requests')
  execFileSync('node', [path.join(HERE, 'build.mjs'), PV, '--preview', snapFile], { stdio: 'pipe' })
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 860 } })
  const page = await ctx.newPage()
  page.on('pageerror', (e) => problems.push(`[preview-requests] pageerror: ${e.message}`))
  await page.clock.install({ time: NOW })
  await page.goto('file://' + path.join(PV, 'index.html') + '?space=requests')
  await page.locator('#reqList .q-card').first().waitFor()
  assert.equal(await page.locator('#reqList .q-card').count(), 11)
  await ctx.close()
})

// 13. (2026-12-20 dashboard-card-ask-bell) 칸반 카드 · 목록 행의 종 — 걸린 승인 요청이 답을 기다리면 진하게 · 처리 중이면 흐리게 · 처리함이면 없음
const bellOf = (page, key) => page.locator(`.ask-slot[data-ask-key="${key}"] .ask-bell`)
const bellBook = (st) => {
  // 처리 중: tag-colors 에 답은 받았고(승인) 처리는 대기 · 둘째 기다림: add-trash-bin 에 하나 더(기다림 2)
  st.book['승인 요청'].splice(1, 0,
    ['A-1205-06', kstIso(NOW + 20000), '오케스트레이터', 'notes/tag-colors', 'push', 'tag-colors 가지를 원격에 올리기', '- 무엇을: 가지 push', '예', '승인', kstIso(NOW + 30000), 'PO · 하윤', '', '대기', '', '', 'PO'],
    ['A-1205-05', kstIso(NOW + 10000), '오케스트레이터', 'notes/add-trash-bin', '결정', '휴지통 보관 기간은 30일로 할까요', '- 무엇을: 30일로 정함', '아니오', '기다림', '', '', '', '대기', '', '', 'PO'])
}
await check('(2026-12-20) 칸반 카드 종 — 기다림 2건 진한 배지 「🔔 2」 · 처리 중 흐린 배지 · 처리함 · 걸린 change 없는 요청은 카드에 없음 · 가리키면 제목 · 누르면 그 요청 카드(승인 요청 칸 · 강조)', async () => {
  const { ctx, page, st } = await newPage('ask-bell')
  bellBook(st)
  await signIn(page)
  await boardReady(page)
  // 기다림 2(A-1205-05 · A-1205-03) — 걸린 change 한 곳
  const w = bellOf(page, 'notes/add-trash-bin')
  assert.equal(await w.count(), 1)
  assert.equal(await w.getAttribute('data-ask-bell'), 'wait')
  assert.equal(await w.getAttribute('data-ask-n'), '2')
  assert.equal((await w.textContent()).trim(), '🔔 2')
  const tip = await w.getAttribute('title')
  assert.ok(tip.includes('A-1205-03 운영 DB 에 휴지통 테이블 만들기(SQL 012)') && tip.includes('A-1205-05 휴지통 보관 기간은 30일로 할까요'), tip)
  // 답을 받아 처리 중 — 흐린 배지(「처리 중」)
  const b = bellOf(page, 'notes/tag-colors')
  assert.equal(await b.getAttribute('data-ask-bell'), 'busy')
  assert.equal((await b.textContent()).trim(), '🔔 처리 중')
  // 처리함(A-1205-01 · offline-sync) · 취소 · 걸린 change 없는 요청(A-1205-02 · A-1204-…)은 카드에 종이 없다
  assert.equal(await bellOf(page, 'notes/offline-sync').count(), 0)
  assert.deepEqual(await page.$$eval('.ask-bell', (n) => n.map((x) => x.closest('.ask-slot').dataset.askKey).sort()), ['notes/add-trash-bin', 'notes/tag-colors'])
  // 스타일: 기다림은 진하게, 처리 중은 흐리게
  const bg = (loc) => loc.evaluate((n) => getComputedStyle(n).backgroundColor)
  assert.notEqual(await bg(w), await bg(b))
  await page.locator('.kc[data-key="notes/add-trash-bin"]').scrollIntoViewIfNeeded()
  await hideToast(page)
  await shot(page, 'ask-bell-board-1280.png')
  // 누르면 서랍이 아니라 그 승인 요청 카드로(승인 요청 칸 · 강조) — 카드의 단추가 열리지 않음
  await w.click()
  await page.locator('#asksView').waitFor()
  assert.equal(await page.locator('#drawer').isHidden(), true)
  assert.equal(new URL(page.url()).searchParams.get('space'), 'asks')
  const target = askCard(page, 'A-1205-05')
  await target.waitFor()
  await page.waitForTimeout(150)
  assert.ok(await target.evaluate((n) => n.classList.contains('flash')), '강조')
  assert.ok(await target.locator('[data-ask-act="approve"]').isVisible(), '답하는 단추가 그 카드에')
  await hideToast(page)
  await shot(page, 'ask-bell-jump-1280.png')
  // 여기서 승인을 보내면(받은 사건 한 줄) 그 카드의 기다림은 하나 줄고 「처리 중」 배지가 하나 는다
  await target.locator('[data-ask-act="approve"]').click()
  await page.locator('.cf-box [data-confirm="ok"]').click()
  await page.locator('#spTab-changes').click()
  await boardReady(page)
  await page.waitForFunction(() => document.querySelector('.ask-slot[data-ask-key="notes/add-trash-bin"] .ask-bell.wait')?.dataset.askN === '1')
  assert.equal((await bellOf(page, 'notes/add-trash-bin').count()), 2)
  assert.deepEqual(await page.$$eval('.ask-slot[data-ask-key="notes/add-trash-bin"] .ask-bell', (n) => n.map((x) => x.dataset.askBell + ':' + x.dataset.askN)), ['wait:1', 'busy:1'])
  await hideToast(page)
  await shot(page, 'ask-bell-sent-processing-1280.png')
  // 처리 중 배지는 접힌 「답한 것」 안 카드로 — 펼쳐서 보여 준다
  await page.locator('#spTab-changes').click()
  await boardReady(page)
  await bellOf(page, 'notes/tag-colors').click()
  const t2 = askCard(page, 'A-1205-06')
  await t2.waitFor()
  assert.ok(await t2.isVisible(), '접힌 칸이 펼쳐짐')
  // 카드 자세히 보기 — 「승인 요청」 칸에 같은 카드 · 같은 단추
  await page.locator('#spTab-changes').click()
  await page.locator('.kc[data-key="notes/add-trash-bin"]').click()
  const box = page.locator('#drawer .ask-box:not([hidden])')
  await box.waitFor()
  assert.deepEqual(await box.locator('.q-card').evaluateAll((n) => n.map((x) => x.dataset.ask)), ['A-1205-05', 'A-1205-03']) // 시트의 답은 아직 기다림이라 새것 먼저(방금 보낸 답은 카드 안에서 「처리 중」)
  assert.ok(await box.locator('[data-ask-act="approve"]').first().isVisible())
  await ctx.close()
})
await check('(2026-12-20) 칸반 카드 종 — 답하면 처리 중으로 · 처리함이면 사라짐(시트가 바뀌면 20초 읽기로 그 자리에서) · 목록 행에도', async () => {
  const { ctx, page, st } = await newPage('ask-bell-live')
  bellBook(st)
  await signIn(page, ORIGIN + '?view=list')
  await page.locator('.lv-card').first().waitFor()
  const row = (k) => page.locator(`.lv-card[data-key="${k}"] .ask-slot .ask-bell`)
  assert.equal(await row('notes/add-trash-bin').getAttribute('data-ask-n'), '2')
  assert.equal(await row('notes/tag-colors').getAttribute('data-ask-bell'), 'busy')
  await page.locator('.lv-card[data-key="notes/add-trash-bin"]').scrollIntoViewIfNeeded()
  await page.evaluate(() => window.scrollBy(0, 200))
  await hideToast(page)
  await shot(page, 'ask-bell-list-1280.png')
  // 행의 종을 눌러도 행이 펼쳐지지 않는다
  await row('notes/add-trash-bin').click()
  await page.locator('#asksView').waitFor()
  await page.locator('#spTab-changes').click()
  assert.equal(await page.locator('.lv-card[data-key="notes/add-trash-bin"]').getAttribute('class').then((c) => c.includes('is-open')), false)
  // A-1205-03 에 답이 와서 처리까지 끝남 → 기다림 1 로, A-1205-06 도 처리함 → 사라짐
  const rows = st.book['승인 요청']
  const r3 = rows.find((x) => x[0] === 'A-1205-03'); r3[7] = '예'; r3[8] = '승인'; r3[9] = kstIso(NOW + 40000); r3[10] = 'PO · 하윤'; r3[12] = '처리함'
  const r6 = rows.find((x) => x[0] === 'A-1205-06'); r6[12] = '처리함'
  await page.clock.fastForward(25000)
  await page.waitForTimeout(400)
  assert.equal(await row('notes/add-trash-bin').getAttribute('data-ask-n'), '1')
  assert.equal(await row('notes/tag-colors').count(), 0)
  await ctx.close()
})
await check('(2026-12-20) 칸반 카드 종 — 「승인 요청」 탭이 없는 옛 약속 시트면 종 없이 보드 그대로', async () => {
  const { ctx, page, st } = await newPage('ask-bell-old')
  delete st.book['승인 요청']
  delete st.book['질문']
  await signIn(page)
  await boardReady(page)
  assert.equal(await page.locator('.ask-bell').count(), 0)
  assert.ok(await page.locator('.kc[data-key="notes/add-trash-bin"]').isVisible())
  await ctx.close()
})
await check('(2026-12-20) 칸반 카드 종 — 휴대폰 390 · 어두운 화면(넘침 없음 · 카드 제목 가리지 않음)', async () => {
  for (const scheme of ['light', 'dark']) {
    const { ctx, page, st } = await newPage('ask-bell-phone-' + scheme, { viewport: { width: 390, height: 844 }, colorScheme: scheme, isMobile: true, hasTouch: true })
    bellBook(st)
    await signIn(page)
    await boardReady(page)
    await hideToast(page)
    await bellOf(page, 'notes/add-trash-bin').waitFor()
    await noOverflow(page, 'ask-bell-board-390-' + scheme)
    const card = page.locator('.kc[data-key="notes/add-trash-bin"]')
    await card.scrollIntoViewIfNeeded()
    // 종이 카드 열쇠 글을 덮지 않는다
    const ov = await page.evaluate(() => {
      const kn = document.querySelector('.kc[data-key="notes/add-trash-bin"] .kc-key'), rg = document.createRange()
      rg.selectNodeContents(kn)
      const k = rg.getBoundingClientRect()
      const b = document.querySelector('.ask-slot[data-ask-key="notes/add-trash-bin"]').getBoundingClientRect()
      return k.right - b.left
    })
    assert.ok(ov <= 1, '종이 열쇠 글을 덮음 ' + ov)
    await shot(page, `ask-bell-board-390-${scheme}.png`)
    await ctx.close()
  }
  const { ctx, page, st } = await newPage('ask-bell-list-390', { viewport: { width: 390, height: 844 }, colorScheme: 'dark', isMobile: true, hasTouch: true })
  bellBook(st)
  await signIn(page, ORIGIN + '?view=list')
  await page.locator('.lv-card .ask-bell').first().waitFor()
  await hideToast(page)
  await noOverflow(page, 'ask-bell-list-390')
  await page.locator('.lv-card[data-key="notes/add-trash-bin"]').scrollIntoViewIfNeeded()
  await shot(page, 'ask-bell-list-390-dark.png')
  await ctx.close()
  const d = await newPage('ask-bell-1280-dark', { colorScheme: 'dark' })
  bellBook(d.st)
  await signIn(d.page)
  await boardReady(d.page)
  await hideToast(d.page)
  await bellOf(d.page, 'notes/add-trash-bin').waitFor()
  await shot(d.page, 'ask-bell-board-1280-dark.png')
  await d.ctx.close()
})

// 13c. (2026-12-25 kanban-card-video-thumbnail) 칸반 카드 위 대표 영상 썸네일 — 원천은 카드의 「영상」 칸(c.videos — 지금 판만, 기록 순서) 하나.
// 대표 = 첫 「데모」, 없으면 첫 영상 · 여러 편이면 +N · 누르면 유튜브 새 탭(자세히는 열지 않음) · 영상 없는 카드는 그대로
const vtData = () => {
  const data = example(NOW)
  const ch = (k) => data.snapshot.changes.find((c) => c.key === k)
  // 설명이 앞서도 데모를, 데모가 둘이면 기록 순서의 첫째(다시 찍으면 그 줄의 링크를 새 판으로 바꾸는 약속 — 첫 데모가 최신판)
  ch('notes/search-index-rebuild').videos = [{ id: 'searchExpl1', label: '설명' }, { id: 'searchDemo3', label: '데모' }, { id: 'searchDemo4', label: '데모' }]
  ch('notes/dark-theme-tokens').videos = [{ id: 'themeDemo05', label: '데모' }, { id: 'themeExpl06', label: '설명' }] // 종료(작은 카드)
  return data
}
const vtOf = (page, key) => page.locator(`.kb-li:has(> .kc[data-key="${key}"]) > .kc-vt`)
// 썸네일과 카드의 자리 — 썸네일은 카드 바로 위에 같은 폭으로 붙는다
const vtGeom = (page, key) => page.locator(`.kb-li:has(> .kc[data-key="${key}"])`).evaluate((li) => {
  const r = (n) => { if (!n) return null; const b = n.getBoundingClientRect(); return { top: b.top, bottom: b.bottom, left: b.left, right: b.right, width: b.width, height: b.height } }
  return { li: r(li), vt: r(li.querySelector(':scope > .kc-vt')), kc: r(li.querySelector(':scope > .kc')), img: r(li.querySelector(':scope > .kc-vt img')),
    play: r(li.querySelector(':scope > .kc-vt .vplay')), label: r(li.querySelector(':scope > .kc-vt .kc-vt-label')), slot: r(li.querySelector(':scope > .ask-slot')) }
})
const near = (a, b, what) => assert.ok(Math.abs(a - b) <= 1, `${what}: ${a} ≠ ${b}`)
await check('(2026-12-25) 칸반 카드 영상 썸네일 — 대표(첫 데모 · 없으면 첫 영상 · 이전 버전 아님) · +N · 지연 로딩 · 카드 바로 위 · 높이 상한(종료는 더 낮게) · 누르면 유튜브 새 탭(자세히 안 엶) · 영상 없는 카드 그대로 · 그림을 못 받아도 재생 표시 · 이름 · 링크 · 1280 밝게 · 어둡게', async () => {
  const { ctx, page } = await newPage('kc-vt', {}, { book: toSheet(vtData()) })
  await signIn(page)
  await boardReady(page)
  // 휴지통(데모 · 설명 — record.md 에는 「이전 버전」 둘도 있다): 데모 demoVideo01 · +1 · 이전 버전(demoOldV001)은 고르지 않음
  const trash = vtOf(page, 'notes/add-trash-bin')
  assert.equal(await trash.getAttribute('data-kc-video'), 'demoVideo01')
  assert.equal(await trash.getAttribute('data-kc-videos'), '2')
  assert.equal(await trash.getAttribute('href'), 'https://www.youtube.com/watch?v=demoVideo01')
  assert.equal(await trash.getAttribute('target'), '_blank')
  assert.match(await trash.getAttribute('rel'), /noopener/)
  assert.equal(await trash.locator('img').getAttribute('src'), 'https://i.ytimg.com/vi/demoVideo01/mqdefault.jpg')
  assert.equal(await trash.locator('img').getAttribute('loading'), 'lazy')
  assert.equal(await trash.locator('.kc-vt-label').textContent(), '데모')
  assert.equal(await trash.locator('.kc-vt-more').textContent(), '+1')
  assert.equal(await trash.locator('.vplay').count(), 1, '재생 표시')
  assert.match(await trash.getAttribute('aria-label'), /^notes\/add-trash-bin — 데모 영상 — 유튜브 새 탭에서 바로 보기 · 영상 총 2편/)
  assert.equal(await page.locator('.kc-vt[data-kc-video="demoOldV001"], .kc-vt[data-kc-video="explOldV002"]').count(), 0, '이전 버전은 대표가 아님')
  // 설명 · 데모 · 데모 → 첫 데모 · +2 / 설명 하나뿐 → 그 설명(+N 없음)
  const search = vtOf(page, 'notes/search-index-rebuild')
  assert.equal(await search.getAttribute('data-kc-video'), 'searchDemo3')
  assert.equal(await search.locator('.kc-vt-more').textContent(), '+2')
  const guide = vtOf(page, 'book/onboarding-guide')
  assert.equal(await guide.getAttribute('data-kc-video'), 'guideVideo4')
  assert.equal(await guide.locator('.kc-vt-label').textContent(), '설명')
  assert.equal(await guide.locator('.kc-vt-more').count(), 0)
  // 썸네일은 카드 단추 밖(단추 안에 링크를 넣지 않음) · 영상 있는 카드 수만큼 · 기존 「▶ N」 알약은 그대로
  assert.equal(await page.locator('.kc .kc-vt').count(), 0)
  assert.equal(await page.locator('.kc-vt').count(), await page.locator('.kc [data-videos]').count())
  assert.equal(await page.locator('.kc-vt').count(), 4)
  assert.equal(await page.locator('.kc[data-key="notes/add-trash-bin"] [data-videos]').getAttribute('data-videos'), '2')
  // 영상 없는 카드는 그대로 — 썸네일 · has-vt 없음, 카드가 li 맨 위
  const plain = await vtGeom(page, 'notes/offline-sync')
  assert.equal(plain.vt, null)
  assert.equal(await page.locator('.kb-li:has(> .kc[data-key="notes/offline-sync"])').getAttribute('class'), 'kb-li')
  near(plain.kc.top, plain.li.top, '영상 없는 카드는 li 맨 위')
  // 카드 바로 위 · 같은 폭 · 16:9 높이 상한(132) · 종료(작은 카드)는 96
  for (const key of ['notes/add-trash-bin', 'notes/search-index-rebuild', 'book/onboarding-guide']) {
    await page.locator(`.kc[data-key="${key}"]`).scrollIntoViewIfNeeded()
    const g = await vtGeom(page, key)
    near(g.vt.bottom, g.kc.top, key + ' 썸네일 아래 = 카드 위')
    near(g.vt.left, g.kc.left, key + ' 왼쪽'); near(g.vt.width, g.kc.width, key + ' 폭')
    assert.ok(g.vt.height <= 132.5 && g.vt.height >= 100, key + ' 높이 ' + g.vt.height)
    near(g.play.top + g.play.height / 2, g.vt.top + g.vt.height / 2, key + ' 재생 표시는 가운데')
  }
  const theme = vtOf(page, 'notes/dark-theme-tokens')
  assert.match(await theme.getAttribute('class'), /\bcompact\b/)
  await page.locator('.kc[data-key="notes/dark-theme-tokens"]').scrollIntoViewIfNeeded()
  const tg = await vtGeom(page, 'notes/dark-theme-tokens')
  assert.ok(tg.vt.height <= 96.5, '종료 카드 썸네일 높이 ' + tg.vt.height)
  near(tg.vt.bottom, tg.kc.top, '종료 카드 썸네일 아래 = 카드 위')
  await page.locator('.kb-col[data-stage="종료"]').evaluate((n) => n.scrollIntoView({ block: 'nearest', inline: 'end' }))
  await hideToast(page)
  await page.waitForTimeout(150)
  await shot(page, 'kc-video-end-1280-light.png')
  // 사진: 검수 대기 열이 보이게
  await page.locator('.kb-col[data-stage="검수 대기"]').evaluate((n) => n.scrollIntoView({ block: 'nearest', inline: 'center' }))
  await hideToast(page)
  await page.waitForTimeout(150)
  await shot(page, 'kc-video-board-1280-light.png')
  // 누르면 유튜브 새 탭 — 자세히 보기는 열리지 않고 주소에 open= 이 붙지 않는다
  const [pop] = await Promise.all([ctx.waitForEvent('page'), trash.click()])
  await pop.waitForLoadState()
  assert.equal(pop.url(), 'https://www.youtube.com/watch?v=demoVideo01')
  await pop.close()
  await page.waitForTimeout(200)
  assert.equal(await page.locator('#drawer').isVisible(), false, '자세히 보기는 열리지 않음')
  assert.doesNotMatch(page.url(), /[?&]open=/)
  // 키보드: 썸네일(링크) 다음 차례가 그 카드(단추) — Enter 는 새 탭, 카드는 그대로 자세히
  await trash.focus()
  const [pop2] = await Promise.all([ctx.waitForEvent('page'), page.keyboard.press('Enter')])
  await pop2.waitForLoadState()
  assert.equal(pop2.url(), 'https://www.youtube.com/watch?v=demoVideo01')
  await pop2.close()
  await page.bringToFront()
  await trash.focus()
  await page.keyboard.press('Tab')
  assert.equal(await page.evaluate(() => document.activeElement && document.activeElement.getAttribute('data-key')), 'notes/add-trash-bin')
  await page.locator('.kc[data-key="notes/add-trash-bin"]').click()
  await page.locator('#drawer .vthumbs .vcard').first().waitFor()
  assert.match(page.url(), /[?&]open=notes%2Fadd-trash-bin/)
  await page.keyboard.press('Escape')
  await noOverflow(page, 'kc-vt-1280')
  await ctx.close()
  // 1280 어둡게 — 그림 하나(searchDemo3)는 연결이 끊긴 것으로
  const d = await newPage('kc-vt-dark', { colorScheme: 'dark' }, { book: toSheet(vtData()) })
  await d.ctx.route(/^https:\/\/i\.ytimg\.com\/vi\/searchDemo3\//, (r) => r.abort('failed'))
  await signIn(d.page)
  await boardReady(d.page)
  await vtOf(d.page, 'notes/add-trash-bin').waitFor()
  // 그림을 못 받을 때 — 같은 크기의 어두운 바탕 위에 재생 표시 · 이름 · +N · 링크는 그대로, 깨진 그림 표 없음(alt="")
  const sv = vtOf(d.page, 'notes/search-index-rebuild')
  await sv.scrollIntoViewIfNeeded()
  await d.page.waitForFunction(() => { const i = document.querySelector('.kc-vt[data-kc-video="searchDemo3"] img'); return i && i.complete })
  assert.equal(await sv.locator('img').evaluate((i) => i.naturalWidth), 0, '그림을 받지 못함')
  assert.equal(await sv.locator('img').getAttribute('alt'), '')
  assert.equal(await sv.locator('img').evaluate((i) => getComputedStyle(i).visibility), 'hidden', '깨진 그림 표 대신 바탕만')
  assert.equal(await d.page.locator('.kc-vt img.vt-broken').count(), 1, '받은 그림은 그대로')
  for (const s of ['.vplay', '.kc-vt-label', '.kc-vt-more']) assert.ok(await sv.locator(s).isVisible(), '그림 없이도 보임 ' + s)
  assert.equal(await sv.getAttribute('href'), 'https://www.youtube.com/watch?v=searchDemo3')
  assert.equal(await sv.evaluate((n) => getComputedStyle(n).backgroundColor), 'rgb(16, 17, 20)')
  const sg = await vtGeom(d.page, 'notes/search-index-rebuild')
  assert.ok(sg.vt.height <= 132.5 && sg.vt.height >= 100, '그림 없이도 같은 높이 ' + sg.vt.height)
  near(sg.vt.bottom, sg.kc.top, '그림 없이도 카드 바로 위')
  await d.page.locator('.kb-col[data-stage="검수 대기"]').evaluate((n) => n.scrollIntoView({ block: 'nearest', inline: 'center' }))
  await hideToast(d.page)
  await d.page.waitForTimeout(150)
  await shot(d.page, 'kc-video-board-1280-dark.png')
  await d.ctx.close()
})

await check('(2026-12-25) 칸반 카드 영상 썸네일 — 세로 보기(카드에 붙음) · 휴대폰 390(밝게 · 어둡게 — 높이 상한 · 넘침 없음) · 종 배지와 함께', async () => {
  {
    const { ctx, page } = await newPage('kc-vt-rows', {}, { book: toSheet(vtData()) })
    await signIn(page, ORIGIN + '?layout=rows')
    await boardReady(page)
    await vtOf(page, 'notes/add-trash-bin').waitFor()
    for (const key of ['notes/add-trash-bin', 'notes/dark-theme-tokens']) {
      await page.locator(`.kc[data-key="${key}"]`).scrollIntoViewIfNeeded()
      const g = await vtGeom(page, key)
      near(g.vt.bottom, g.kc.top, '세로 보기 ' + key + ' 썸네일 아래 = 카드 위')
      near(g.vt.width, g.kc.width, '세로 보기 ' + key + ' 폭')
    }
    await page.locator('.kb-col[data-stage="검수 대기"]').scrollIntoViewIfNeeded()
    await hideToast(page)
    await noOverflow(page, 'kc-vt-rows')
    await shot(page, 'kc-video-rows-1280.png')
    await ctx.close()
  }
  for (const scheme of ['light', 'dark']) {
    // 어둡게: 약속 1.25 시트(질문하기) — 종(답 기다림)과 질문 배지(❓ 답 기다림)가 함께 썸네일 오른쪽 위에 얹힌다
    const book = toSheet(vtData(), scheme === 'dark' ? { contract: '1.25' } : {})
    if (scheme === 'dark') book['질문'].splice(1, 0, ['Q-1225-01', kstIso(NOW + 30000), '대시보드', '질문', '데모 영상 어디서 봐요?', '', '접수', '아니오', '', '',
      'change notes/add-trash-bin', '', '', 'notes/add-trash-bin', ''])
    const { ctx, page, st } = await newPage('kc-vt-390-' + scheme, { viewport: { width: 390, height: 844 }, colorScheme: scheme, isMobile: true, hasTouch: true }, { book })
    if (scheme === 'dark') bellBook(st)
    await signIn(page)
    await boardReady(page)
    const trash = vtOf(page, 'notes/add-trash-bin')
    await page.locator('.kb-col[data-stage="검수 대기"]').evaluate((n) => n.scrollIntoView({ block: 'start', inline: 'start' }))
    await page.waitForTimeout(250)
    const g = await vtGeom(page, 'notes/add-trash-bin')
    assert.ok(g.vt.width > 300, '휴대폰 카드 폭 ' + g.vt.width)
    assert.ok(g.vt.height <= 132.5, '휴대폰에서도 높이 상한 ' + g.vt.height)
    assert.ok(g.img.width >= g.vt.width - 2 && g.img.height <= 132.5, '그림 상자는 썸네일 안')
    near(g.vt.bottom, g.kc.top, '휴대폰 썸네일 아래 = 카드 위')
    if (scheme === 'dark') {
      await bellOf(page, 'notes/add-trash-bin').first().waitFor()
      const qk = page.locator('.ask-slot[data-ask-key="notes/add-trash-bin"] [data-qk-bell="wait"]')
      await qk.waitFor()
      const bell = await bellOf(page, 'notes/add-trash-bin').first().boundingBox()
      assert.ok(bell.y >= g.vt.top && bell.y + bell.height <= g.vt.bottom, '종은 썸네일 위(오른쪽 위)')
      const g2 = await vtGeom(page, 'notes/add-trash-bin')
      assert.ok(g2.slot.bottom <= g2.play.top && g2.slot.bottom <= g2.label.top, '배지 줄은 재생 표시 · 이름 위')
      assert.ok(g2.slot.left >= g2.vt.left && g2.slot.right <= g2.vt.left + g2.vt.width, '배지 줄은 썸네일 안')
      // 종을 누르면 승인 요청 칸(썸네일 링크가 가로채지 않음)
      await hideToast(page)
      await shot(page, 'kc-video-board-390-dark.png')
      const pages = ctx.pages().length
      // 질문 배지를 누르면 그 change 자세히(새 탭 없음) — 닫고 종을 누르면 승인 요청 칸
      await qk.click()
      await page.locator('#drawer .detail').waitFor()
      assert.match(page.url(), /[?&]open=notes%2Fadd-trash-bin/)
      assert.equal(ctx.pages().length, pages, '질문 배지를 눌러도 새 탭 없음')
      await page.keyboard.press('Escape')
      await page.locator('#drawer').waitFor({ state: 'hidden' })
      await bellOf(page, 'notes/add-trash-bin').first().click()
      await page.waitForFunction(() => /[?&]space=asks/.test(location.search))
      assert.equal(ctx.pages().length, pages, '종을 눌러도 새 탭 없음')
    } else {
      await hideToast(page)
      await shot(page, 'kc-video-board-390-light.png')
      // 손가락으로 누르면 새 탭
      const [pop] = await Promise.all([ctx.waitForEvent('page'), trash.tap()])
      await pop.waitForLoadState()
      assert.equal(pop.url(), 'https://www.youtube.com/watch?v=demoVideo01')
      await pop.close()
      assert.equal(await page.locator('#drawer').isVisible(), false)
    }
    await noOverflow(page, 'kc-vt-390-' + scheme)
    await ctx.close()
  }
})

await cardAskTests({ check, newPage, signIn, boardReady, shot, noOverflow, hideToast, example, toSheet, kstIso, NOW }) // (v1.24)
await progressTests({ check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, NOW, browser, problems, tmp: TMP, buildScript: path.join(HERE, 'build.mjs') }) // (v1.26)
await atlasTests({ check, newPage, signIn, boardReady, shot, noOverflow, hideToast, freshBook, NOW }) // (v1.29)

await waitsTests({ check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, kstIso, NOW, browser, problems, tmp: TMP, buildScript: path.join(HERE, 'build.mjs') }) // (v1.30)
await questionsTests({ check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, kstIso, NOW, browser, problems, tmp: TMP, buildScript: path.join(HERE, 'build.mjs') }) // (v1.31)
await valuesTests({ check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, kstIso, NOW, browser, problems, tmp: TMP, buildScript: path.join(HERE, 'build.mjs') }) // (v1.32)
await constitutionTests({ check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, NOW }) // (v1.35)
await specsTests({ check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, NOW }) // (v1.42)
await specGraphTests({ check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, NOW }) // (v1.45)
await priorTests({ check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, NOW }) // (v1.36)
await impactTests({ check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, NOW }) // (v1.38)
await promptsTests({ check, newPage, signIn, boardReady, shot, noOverflow, hideToast, toSheet, NOW }) // (v1.39)
const TOOLS = { check, newPage, signIn, boardReady, shot, noOverflow, hideToast, example, toSheet, kstIso, NOW }
await picsTests(TOOLS) // (2026-12-29) 그림 크게 보기
await previewsTests({ ...TOOLS, stand, TMP, playwright: await import(PW), problems }) // (2026-12-30) 드라이브가 그림을 주지 않는 브라우저
await journalTests({ ...TOOLS, browser, problems, tmp: TMP, buildScript: path.join(HERE, 'build.mjs') }) // (2026-12-30) 저널
await talkTests(TOOLS) // (v1.47) 반응 · 의견
await tvTests({ ...TOOLS, problems }) // (2026-12-30) 저널 TV 모드
await flowTests(TOOLS) // (2026-12-28) 처리 중 테두리
await requestCardTests(TOOLS) // (v1.40) 새 요청 카드
await reviewCardTests(TOOLS) // (v1.41) 검수 대기 카드의 Accept · 반려 · 판단 보류
await taskCardTests(TOOLS) // (Q-1229-06) 단순 작업 카드
await holdTests(TOOLS) // (Q-1229-06) 구현 중 「멈춤」 · 걸린 승인 요청 감추기
await returnedTests(TOOLS) // 검수에서 피드백을 받아 구현 중으로 돌아간 카드
await resultsTests(TOOLS) // (2026-12-30) 검수 결과물
await detailOrderTests(TOOLS) // (2026-12-30) 자세히 보기의 차례 · 접힘

await effortTests({ ...TOOLS, browser, problems, tmp: TMP, buildScript: path.join(HERE, 'build.mjs') }) // (v1.43)

if (browser) await browser.close()
fs.rmSync(TMP, { recursive: true, force: true })
if (LIST) { console.log(JSON.stringify(names)); process.exit(0) }
note({ end: true, problems })
for (const r of results) console.log(`${r[0] === 'ok' ? 'ok  ' : 'FAIL'} ${r[1]}${r[2] ? '\n' + r[2] : ''}`)
if (problems.length) console.log('PROBLEMS:\n' + problems.join('\n'))
const bad = results.filter((r) => r[0] !== 'ok').length + problems.length
console.log(`${results.length - results.filter((r) => r[0] !== 'ok').length}/${results.length} ok · shots ${SHOTS}`)
process.exit(bad ? 1 : 0)
