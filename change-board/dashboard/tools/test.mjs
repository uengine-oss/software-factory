// change 보드 대시보드 시험 — 빌드한 배포판을 가짜 Google(로그인 GIS · userinfo · Sheets API values)과 예시 데이터(tools/example.mjs,
// 지어낸 이름)로 연다. 페이지 주소(https://www.example.com/change-board/ — 지어낸 회사 도메인)와 Google 주소를 모두
// Playwright route 로 받아 답한다(네트워크 없이). Mermaid 는 고정 판(SRI)을 이 맥에 있는 같은 파일로 답한다(무결성 확인은 브라우저가 그대로 한다).
//   node dashboard/tools/test.mjs [--shots <폴더>]        (기본: dashboard/shots)
//   PW=<…/node_modules/playwright/index.mjs> MERMAID_JS=<…/mermaid@11.12.2/dist/mermaid.min.js> 로 바꿀 수 있다(찾는 차례는 tools/deps.mjs).
// 보는 것: 로그인 문 · 회사 도메인 · 읽기 전용 범위 / 보드(단계 열 · 카드) / 목록 보기(?view=list · 거르기 · 그 자리에서 펼치기) / 자세히 보기
// (요청 · PR · CI · 작업 트리 · 브랜치 · 출처 링크 · 영상 · 문서 탭 · 마크다운 · Mermaid) / 1분마다 다시 읽기 · 「N분 전 수집」 · 수집 멈춤 알림 / 로그인 실패 ·
// 시트 권한 없음 / 빈 상태 / Mermaid 못 읽음 · 그림 문법 틀림 / 문서 안 HTML · javascript: 링크는 글자로 / 휴대폰 390 폭 / 설치 앱(PWA) /
// 2단계 검수 · 피드백(받은 사건 덧붙이기 · 쓰기 권한은 누를 때 · 확인 창 · 처리 결과 표시 · 소유자만 · 403) /
// (v1.3) 새 요청(서랍 · 받은 사건 propose 줄 그대로 · 드라이브 첨부 — 가짜 Drive API · 끌어다 놓기 · 드라이브 실패는 글을 막지 않음) · 접수 대기 ·
// 계획 검토 열 · 역할(「역할」 탭 — 지어낸 계정) · 문서 승인(approve 줄) · 역할 없음 · 「역할」 탭이 없을 때 /
// (v1.4) 음성 요청(가짜 getUserMedia · MediaRecorder — 녹음 · 멈추기 · 들어 보기 · 다시 녹음 · 지우기 · 10분 상한 · 마이크 거절 · 사파리 mp4) ·
// 글 없이 음성만 · 저장소 「알아서」(key auto) · 드라이브 실패는 녹음을 남김 · 접수 대기 🎙 · change 여럿으로 이음.
// (2026-12-06) 「병합 실패」의 까닭(충돌 — main 합치기 필요 · CI 실패) — 고르기 단위 · 요약 칸 · 카드 · 칩 · 설명(1280 · 390).
// (v1.5 · 2026-12-06) 단계 열 개(접수 → proposal · spec · design 검토 → 구현 중 → …) · 문서는 순서대로 승인 · 거절(까닭 필수) · proposal 거절 = 버림 ·
// spec · design 거절 = 작업자에게 되돌림(고치는 중 → 고침 → 다시 승인) · 휴대폰 390 · 어두운 화면 · 약속 v1.4 시트 호환(옛 단계 이름 · 거절 단추 닫힘).
// (2026-12-06) 붙여 넣기 — 서랍에서 ⌘V 한 그림(파일)은 알아서 첨부(이름 · 안내 띠 · 글은 그대로 · 한도 · 닫힌 서랍 · 휴대폰 390). 실제 붙여 넣기는 헤드리스 클립보드로.
// (v1.6 · 2026-12-07) Accept 하면 운영에 나가는 것 — 시트 「반영」 칸 · 카드 「운영 반영 N」 · 자세히 보기 목록(병합 전 · 병합 뒤) · 확인 창 경고 · 걸음마다 상태 ·
// 병합 전 실패(다시 Accept) · 병합 뒤 실패(코드는 병합됨) · 꼴 틀림이면 Accept 닫힘 · 휴대폰 390.
// (v1.7 · 2026-12-07) 누적 승인 — 뒤 문서 「승인」은 앞의 미승인 문서 역할을 다 가지면 열림(「앞 문서 … 도 함께 승인돼요」) · 보내면 함께 승인될 문서
// 모두 처리 중 · 앞 문서 역할 없음 · 앞 문서 없음 · 앞 문서 처리 중이면 닫힘 · 거절 걸린 spec 이 design 승인으로 풀림 · 거절은 차례대로 · 휴대폰 390 · 약속 v1.6 시트 호환.
// (v1.8.1 · 2026-12-07) 버림 · 지우기 — 버림 · proposal 거절 확인 창의 빨간 경고 「…지워요 … 보관본이 남아요」 · 「버리고 지우기」 · 카드 「지움 · 보관본 14일」 ·
// 「작업 트리 정리됨 · 보관본 14일」 · 「지우지 못함」(빨강) · 자세히 보기 「작업 트리 정리」 줄 · 휴대폰 390(밝게 · 어둡게) · 약속 1.8 시트는 예전 문구.
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import http from 'node:http'
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { example, marketingExample, toSheet, kstIso, EVENT_HEAD, HEAD, deployText } from './example.mjs'
import { playwrightPath, mermaidPath } from './deps.mjs'
// (v1.8.1) 버림(drop · proposal 거절)이 지울 때의 경고 — app.js DROP_WARN 과 같음
const DROP_WARN = '이 change 의 작업 트리 · 로컬 가지 · 원격 가지를 지워요. PR 은 닫아요. 이 맥에 14일 동안 보관본이 남아요(그 뒤 자동으로 지움).'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const DASH = path.dirname(HERE)
const argv = process.argv.slice(2)
const SHOTS = path.resolve(argv.includes('--shots') ? argv[argv.indexOf('--shots') + 1] : path.join(DASH, 'shots'))
const PW = playwrightPath()
const MERMAID_JS = mermaidPath()
const MERMAID_URL = 'https://cdn.jsdelivr.net/npm/mermaid@11.12.2/dist/mermaid.min.js'
const { chromium } = await import(PW)

// ---------- 빌드 ----------
const TMP = fs.mkdtempSync(path.join(os.tmpdir(), 'cb-test-'))
const OUT = path.join(TMP, 'change-board')
const SHEET_ID = 'TESTSHEET0000000000000000'
execFileSync('node', [path.join(HERE, 'build.mjs'), OUT, '--client-id', 'test.apps.googleusercontent.com', '--sheet-id', SHEET_ID, '--domain', 'example.com', '--base', '/change-board/'], { stdio: 'inherit' })
fs.mkdirSync(SHOTS, { recursive: true })
const ORIGIN = 'https://www.example.com/change-board/'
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
  const st = { book: opt.book || freshBook(), gets: 0, qGets: 0, docReads: 0, who: opt.who || ME, sheets403: !!opt.sheets403,
    canWrite: 'canWrite' in opt ? opt.canWrite : true, write403: !!opt.write403, appends: [], metas: 0, roleReads: [],
    // (v1.3) 가짜 드라이브: mode 'ok' | 'off'(Drive API 꺼짐 — 403 accessNotConfigured)
    drive: { mode: opt.drive || 'ok', lists: 0, folders: [], made: [], inits: [], puts: [], perms: [], auth: [] } }
  await ctx.route(`${ORIGIN}**`, (r) => {
    const u = new URL(r.request().url())
    const f = u.pathname.replace('/change-board/', '') || 'index.html'
    const file = path.join(OUT, f)
    if (!fs.existsSync(file)) return r.fulfill({ status: 404, body: '' })
    r.fulfill({ status: 200, contentType: f.endsWith('.html') ? 'text/html; charset=utf-8' : f.endsWith('.js') ? 'text/javascript; charset=utf-8' : f.endsWith('.png') ? 'image/png' : 'application/json', body: fs.readFileSync(file) })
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
              setTimeout(function () {
                if (write) {
                  var w = window.__gisWriteMode || 'ok';
                  if (w === 'ok') o.callback({ access_token: 'tok-2', expires_in: 3600, scope: scope });
                  else if (w === 'nodrive') o.callback({ access_token: 'tok-2', expires_in: 3600, scope: scope.split(' ').filter(function (x) { return x !== ${JSON.stringify(DRIVE_SCOPE)} }).join(' ') });
                  else if (w === 'noscope') o.callback({ access_token: 'tok-3', expires_in: 3600, scope: o.scope });
                  else o.error_callback({ type: w });
                  return;
                }
                var m = window.__gisMode || 'ok';
                if (m === 'ok') o.callback({ access_token: 'tok-1', expires_in: 3600, scope: o.scope });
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
      // 쓰기는 「받은 사건」 A~E 덧붙이기 하나뿐
      assert.equal(req.method(), 'POST')
      const path_ = decodeURIComponent(u.pathname)
      assert.equal(path_, `/v4/spreadsheets/${SHEET_ID}/values/'받은 사건'!A:E:append`, 'only appends to 받은 사건 A:E')
      const body = JSON.parse(req.postData() || '{}')
      st.appends.push({ auth, query: Object.fromEntries(u.searchParams), body })
      if (st.write403) return r.fulfill({ status: 403, json: { error: { code: 403, message: 'The caller does not have permission', status: 'PERMISSION_DENIED' } } })
      const tab = st.book['받은 사건']
      for (const row of body.values) tab.push([...row, '', ''].slice(0, 7))
      return r.fulfill({ json: { spreadsheetId: SHEET_ID, updates: { updatedRange: `'받은 사건'!A${tab.length}:E${tab.length}`, updatedRows: 1 } } })
    }
    if (st.sheets403) return r.fulfill({ status: 403, json: { error: { code: 403, message: 'The caller does not have permission' } } })
    await new Promise((res) => setTimeout(res, 60))
    if (/sheets\(/.test(u.searchParams.get('fields') || '')) {
      st.metas++
      const ev = { properties: { title: '받은 사건' } }
      if (st.canWrite != null) ev.protectedRanges = [st.canWrite ? { protectedRangeId: 3, requestingUserCanEdit: true } : { protectedRangeId: 3 }] // (거짓은 JSON 에서 빠진다)
      const sheets = [{ properties: { title: '변경' } }, { properties: { title: '문서' } }, ev, { properties: { title: '정보' } }]
      if (st.book['역할']) sheets.push({ properties: { title: '역할' }, protectedRanges: [{ protectedRangeId: 5 }] })
      for (const t of ['승인 요청', '질문']) if (st.book[t]) sheets.push({ properties: { title: t }, protectedRanges: [{ protectedRangeId: t === '질문' ? 7 : 6 }] }) // (v1.8)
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
  await ctx.route(/^https:\/\/www\.googleapis\.com\/(upload\/)?drive\/v3\/files/, async (r) => {
    const req = r.request(), u = new URL(req.url()), m = req.method(), d = st.drive
    const H = { 'access-control-allow-origin': '*', 'access-control-expose-headers': 'Location, Range' }
    if (m === 'OPTIONS') return r.fulfill({ status: 204, headers: { ...H, 'access-control-allow-methods': 'GET, POST, PUT', 'access-control-allow-headers': 'authorization, content-type, content-range, x-upload-content-type, x-upload-content-length' } })
    d.auth.push([m, req.headers().authorization])
    if (d.mode === 'off') return r.fulfill({ status: 403, headers: H, json: { error: { code: 403, status: 'PERMISSION_DENIED', message: 'Google Drive API has not been used in project 123 before or it is disabled.', errors: [{ reason: 'accessNotConfigured' }] } } })
    if (u.pathname === '/drive/v3/files' && m === 'GET') { d.lists++; return r.fulfill({ headers: H, json: { files: d.folders.map((id) => ({ id })) } }) }
    if (u.pathname === '/drive/v3/files' && m === 'POST') { const id = 'FOLDER' + (d.folders.length + 1); d.folders.push(id); d.made.push(JSON.parse(req.postData())); return r.fulfill({ headers: H, json: { id } }) }
    const pm = /^\/drive\/v3\/files\/([^/]+)\/permissions$/.exec(u.pathname)
    if (pm && m === 'POST') { d.perms.push({ file: pm[1], body: JSON.parse(req.postData()) }); return r.fulfill({ headers: H, json: { id: 'perm' + d.perms.length } }) }
    if (u.pathname === '/upload/drive/v3/files' && m === 'POST') {
      d.inits.push({ query: Object.fromEntries(u.searchParams), type: req.headers()['x-upload-content-type'], length: req.headers()['x-upload-content-length'], body: JSON.parse(req.postData()) })
      return r.fulfill({ status: 200, headers: { ...H, location: 'https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable&upload_id=UP' + d.inits.length }, body: '' })
    }
    if (u.pathname === '/upload/drive/v3/files' && m === 'PUT') {
      const n = +String(u.searchParams.get('upload_id')).slice(2)
      const buf = req.postDataBuffer()
      d.puts.push({ n, range: req.headers()['content-range'], bytes: buf ? buf.length : 0 })
      return r.fulfill({ status: 200, headers: H, json: { id: 'FILE' + n, name: d.inits[n - 1].body.name, mimeType: d.inits[n - 1].type, size: String(buf ? buf.length : 0) } })
    }
    r.fulfill({ status: 404, headers: H, json: { error: { code: 404 } } })
  })
  return st
}

const browser = await chromium.launch()
const problems = []
const results = []
async function newPage(tag, ctxOpt = {}, standOpt = {}, init) {
  const ctx = await browser.newContext({ serviceWorkers: 'block', viewport: { width: 1280, height: 860 }, colorScheme: 'light', locale: 'ko-KR', ...ctxOpt })
  const st = await stand(ctx, standOpt)
  const page = await ctx.newPage()
  page.on('pageerror', (e) => problems.push(`[${tag}] pageerror: ${e.message}`))
  page.on('console', (m) => { if (m.type() === 'error' && !/status of (403|400)|ERR_FAILED|net::ERR/.test(m.text())) problems.push(`[${tag}] console: ${m.text()}`) })
  await page.clock.install({ time: NOW })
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
async function check(name, fn) {
  try { await fn(); results.push(['ok', name]) } catch (e) { results.push(['FAIL', name, e && e.stack ? e.stack.split('\n').slice(0, 4).join('\n') : String(e)]) }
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
  // (v1.5) 열 열 개 — 흐름 순서: 접수 → proposal · spec · design 검토 → 구현 중 → 검수 대기 · 병합 실패 · 스펙 반영 대기 · 종료 · 버림
  assert.deepEqual(cols, [['접수', 1, '1'], ['proposal 검토', 1, '1'], ['spec 검토', 2, '2'], ['design 검토', 1, '1'], ['구현 중', 3, '3'], ['검수 대기', 2, '2'],
    ['병합 실패', 2, '2'], ['스펙 반영 대기', 1, '1'], ['종료', 1, '1'], ['버림', 2, '2']])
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
  assert.deepEqual(await page.$$eval('.kb-col[data-stage="구현 중"] .kc', (n) => n.map((x) => x.dataset.key)), ['notes/offline-sync', 'notes/share-link-expiry', 'notes/keyboard-shortcuts'])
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
  assert.match(await page.locator('#footnote').textContent(), /시트 「change 보드」 · 수집한 맥 test-mac · 수집기 판 0\.1\.0 · 약속 판 1\.9 · change 16개/)
  // (v1.3) 「역할」은 값 그대로 읽는다 · 계획 검토 카드의 세 문서 승인 줄 · 계획 검토가 아닌 검수 대기는 빠진 승인만 살짝
  assert.deepEqual(st.roleReads.map((x) => [x.range, x.query.valueRenderOption]), [["'역할'!A2:E", 'UNFORMATTED_VALUE']])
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
  // (v1.3) 접수 대기: 아직 처리 전 · 접수 · 실패(하루 동안). change 를 만들어 보드에 있는 요청은 빠진다
  assert.ok(await page.locator('#reqs').isVisible())
  assert.equal(await page.locator('#reqsCount').textContent(), '5')
  assert.deepEqual(await page.$$eval('#reqsList .rq', (n) => n.map((x) => [x.dataset.rq, x.dataset.repo])),
    [['wait', 'notes'], ['received', 'auto'], ['received', 'book'], ['made', 'auto'], ['bad', 'wiki']])
  const rq = page.locator('#reqsList .rq[data-rq="received"][data-repo="book"]')
  assert.equal(await rq.locator('[data-review="plan"]').textContent(), '계획 먼저')
  assert.equal(await rq.locator('[data-att]').textContent(), '첨부 2')
  assert.match(await rq.locator('.rq-text').textContent(), /^장애가 났을 때 할 일을 한 장으로/)
  assert.doesNotMatch(await rq.textContent(), /review=|첨부:|https?:/, '약속 낱말 · 첨부 줄은 떼고 보인다')
  assert.match(await rq.locator('.rq-meta').textContent(), /^도현 · 6분 전/)
  assert.match(await page.locator('#reqsList .rq[data-rq="wait"]').textContent(), /처리 중 · 새 요청[\s\S]*민서 · 방금/)
  assert.match(await page.locator('#reqsList .rq[data-rq="bad"] .pill.ev').textContent(), /^모르는 저장소$/)
  // (v1.4) 저장소를 고르지 않은 요청: 「저장소: 알아서(배분 중)」 · 음성은 🎙 길이(드라이브 파일로 감 — 화면 안 재생은 없음) · 글 없음
  const av = page.locator('#reqsList .rq[data-rq="received"][data-repo="auto"]')
  assert.equal(await av.locator('.pill.auto').textContent(), '저장소: 알아서(배분 중)')
  assert.equal(await av.locator('.pill.ev').textContent(), '접수 — 저장소 배분 대기')
  assert.deepEqual(await av.locator('a.pill.voice').evaluate((n) => [n.textContent, n.getAttribute('href'), n.target, n.rel, n.dataset.voice]),
    ['🎙 0:47', 'https://drive.google.com/file/d/EXAMPLEvoice000000000000000000/view', '_blank', 'noopener', '47'])
  assert.equal(await av.locator('[data-att]').count(), 0, '음성은 「첨부 N」에 세지 않는다')
  assert.equal(await av.locator('.rq-text').textContent(), '(음성으로 보낸 요청 — 글 없음)')
  assert.match(await av.locator('.rq-meta').textContent(), /^민서 · 3분 전 · 작업자가 내용을 보고\(음성은 받아써서\) 저장소를 정하는 중이에요$/)
  assert.equal(await page.locator('#reqsList audio').count(), 0)
  // (v1.4) 작업자가 change 둘로 나눠 이음 — 둘 다 보드에 보일 때까지 남고, 보드에 있는 것은 눌러서 연다
  const mk = page.locator('#reqsList .rq[data-rq="made"]')
  assert.equal(await mk.locator('.pill.auto').textContent(), '저장소: 알아서')
  assert.equal(await mk.locator('.pill.ev').textContent(), 'change 만듦 2개')
  assert.deepEqual(await mk.locator('[data-made-key]').evaluateAll((n) => n.map((x) => [x.dataset.madeKey, x.tagName, x.textContent])),
    [['notes/share-link-expiry', 'BUTTON', 'notes/share-link-expiry ✓'], ['book/share-link-guide', 'SPAN', 'book/share-link-guide']])
  assert.ok(!(await page.locator('#newReqBtn').isDisabled()), '역할이 있는 사람은 새 요청')
  // 받은 사건 · 사건 진행 · 보류가 카드에: 끝난 Accept(종료 열) · 보류 · 하루 안에 처리된 피드백
  assert.match(await page.locator('.kc[data-key="notes/dark-theme-tokens"] .pill.ev').textContent(), /^병합됨 9f8e7d6/)
  assert.equal(await page.locator('.kc[data-key="notes/share-link-expiry"] [data-held]').textContent(), '보류')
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
  await dr.locator('.tab').first().waitFor()
  assert.deepEqual(await dr.locator('.tab').allTextContents(), ['proposal', 'design', 'spec · trash-bin', 'tasks', 'record'])
  assert.equal(st.docReads, 2, 'key · 문서 두 칸 한 번 + 그 행들 한 번')
  assert.match(await dr.locator('.doc-panel h2').first().textContent(), /요청/)
  await dr.locator('.tab', { hasText: 'design' }).click()
  await dr.locator('.mmd[data-state="done"] svg').nth(1).waitFor({ timeout: 20000 })
  assert.equal(await dr.locator('.mmd[data-state="done"]').count(), 2)
  assert.match(await dr.locator('.mmd').first().textContent(), /TrashBin/)
  assert.match(await dr.locator('.mmd').nth(1).textContent(), /POST \/notes\/\{id\}\/restore/)
  assert.equal(await dr.locator('.doc-panel table th').first().textContent(), '항목')
  await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = b.querySelector('.docs').offsetTop - 60 })
  await shot(page, 'detail-design-1280-light.png')
  await page.locator('#drawerBody').evaluate((b) => { b.scrollTop = 0 })
  await shot(page, 'detail-top-1280-light.png')
  await dr.locator('.tab', { hasText: 'tasks' }).click()
  assert.equal(await dr.locator('.doc-panel li.task input:checked').count(), 5)
  await dr.locator('.tab', { hasText: 'spec · trash-bin' }).click()
  assert.match(await dr.locator('.doc-panel').textContent(), /WHEN 사용자가 노트를 지운 뒤/)
  // 출처 · 산출물: 요청의 첨부(드라이브 파일 · 첨부 폴더) · record.md 의 PR · 영상
  const prov = (k) => dr.locator(`.prov-link[data-prov="${k}"]`)
  await prov('pr').first().waitFor()
  assert.equal(await prov('file').getAttribute('href'), 'https://drive.google.com/file/d/EXAMPLEfileId000000000000000000/view')
  assert.match(await prov('file').textContent(), /지운 노트 문의 모음\.xlsx/)
  assert.equal(await prov('folder').getAttribute('href'), 'https://drive.google.com/drive/folders/EXAMPLEfolderId0000000000000000')
  assert.deepEqual(await prov('pr').evaluateAll((n) => n.map((x) => [x.getAttribute('href'), x.querySelector('.prov-label').textContent])),
    [['https://github.com/example-org/notes-app/pull/41', '#41'], ['https://github.com/example-org/web-shell/pull/7', 'web-shell #7']])
  assert.deepEqual(await prov('video').evaluateAll((n) => n.map((x) => [x.getAttribute('href'), x.querySelector('.prov-label').textContent])),
    [['https://www.youtube.com/watch?v=demoVideo01', '데모(실제 화면)'], ['https://www.youtube.com/watch?v=explainVd02', '구현 설명']])
  assert.equal(st.docReads, 2, '출처 링크도 같은 문서 읽기를 쓴다')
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
  assert.equal(await dr.locator('.tab[aria-selected="true"]').textContent(), 'spec · trash-bin', '고른 탭을 기억')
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
  await page.waitForFunction(() => /「피드백」 보냈어요/.test(document.querySelector('#drawer .act-msg').textContent) && document.querySelectorAll('#drawer .ev-list li[data-ev-kind="feedback"]').length === 1)
  assert.equal(st.appends.length, 2)
  assert.deepEqual(st.appends[1].body.values[0].slice(1), ['tester@example.com', 'notes/add-trash-bin', 'feedback', '되살린 노트가 원래 폴더 맨 위에 오면 좋겠어요.\n폴더가 지워졌으면 「받은 노트」로.'])
  assert.equal(await page.evaluate(() => window.__gisReqs.length), 2, '쓰기 권한은 한 번만 묻는다')
  assert.ok(await acts.locator('.fb-box').isHidden(), '보낸 뒤 글 칸을 접는다')
  // 보류: 확인 없이 — 곧바로 「보류 풀기」 · 카드에 보류
  await acts.locator('[data-act="hold"]').click()
  await acts.locator('[data-act="unhold"]').waitFor()
  assert.equal(st.appends[2].body.values[0][3], 'hold')
  assert.equal(await page.locator('.kc[data-key="notes/add-trash-bin"] [data-held]').count(), 1)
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
    // Accept 를 받지 않는 때: 병합 실패(충돌) · 보류 중 · PR 없는 검수 대기는 head 없이
    const { ctx, page, st } = await newPage('accept-rules')
    await signIn(page)
    await boardReady(page)
    await page.goto(ORIGIN + '?open=notes%2Fsearch-index-rebuild')
    await page.locator('#drawer .acts [data-act="accept"]').waitFor()
    assert.ok(await page.locator('#drawer .acts [data-act="accept"]').isDisabled())
    assert.match(await page.locator('#drawer [data-why="accept"]').textContent(), /충돌 · CI 실패를 먼저/)
    await page.keyboard.press('Escape')
    await page.locator('.kc[data-key="book/onboarding-guide"]').click()
    await page.locator('#drawer .acts [data-act="accept"]').click()
    assert.match(await page.locator('.cf-box').textContent(), /PR 이 없는 change 예요/)
    await page.locator('.cf-box [data-confirm="ok"]').click()
    await page.waitForFunction(() => /보냈어요/.test(document.querySelector('#drawer .act-msg').textContent))
    assert.deepEqual(st.appends[0].body.values[0].slice(2), ['book/onboarding-guide', 'accept', ''])
    await ctx.close()
  }
})

// 2c. (v1.3) 새 요청 — 서랍 · 받은 사건 propose 줄(체크 끔 · 켬) · 드라이브 첨부 · 끌어다 놓기 · 링크 · 접수 대기
await check('새 요청 — 서랍 · 「받은 사건」 propose 줄 그대로(review=none · review=plan + 첨부) · 드라이브에 올리고 회사 읽기 · 끌어다 놓기 · 접수 대기', async () => {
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
  assert.match(await page.locator('#toast').textContent(), /새 요청을 보냈어요 — 수집기가 1분 안에 받아 「접수 대기」에 보여 줘요/)
  // 보낸 줄이 곧바로 「접수 대기」 맨 앞에(처리 중)
  await page.waitForFunction(() => document.getElementById('reqsCount').textContent === '6')
  assert.match(await page.locator('#reqsList .rq').first().textContent(), /notes처리 중 · 새 요청[\s\S]*노트를 날짜별로 묶어/)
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
  await page.waitForFunction(() => document.getElementById('reqsCount').textContent === '7')
  const mine = page.locator('#reqsList .rq').first()
  assert.equal(await mine.getAttribute('data-repo'), 'book')
  assert.equal(await mine.locator('[data-review="plan"]').count(), 1)
  assert.equal(await mine.locator('[data-att]').textContent(), '첨부 4')
  // 수집기: 접수 → (작업자가 만들고 잇기) change 만듦 → 보드에 보이면 접수 대기에서 빠짐
  const ev = st.book['받은 사건']
  const mineRow = ev[ev.length - 1]
  mineRow[5] = kstIso(NOW + 60000); mineRow[6] = '접수 — change 로 만드는 중'
  await page.clock.fastForward(61000)
  await page.waitForFunction(() => (document.querySelector('#reqsList .rq[data-repo="book"][data-rq="received"] .rq-text') || {}).textContent === '회의록 양식을 하나로 맞춰 주세요.\n\n지금은 팀마다 달라요.')
  mineRow[6] = 'change 만듦 — book/minutes-template'
  await page.clock.fastForward(61000)
  await page.locator('#reqsList .rq[data-repo="book"][data-rq="made"] [data-made-key="book/minutes-template"]').waitFor()
  assert.equal(await page.locator('#reqsList .rq[data-repo="book"][data-rq="made"] .pill.ev').textContent(), 'change 만듦')
  assert.equal(await page.locator('#reqsList .rq[data-repo="book"][data-rq="made"] .pill.ev').getAttribute('data-ev'), 'made')
  const row = st.book['변경'].find((r) => r[0] === 'notes/keyboard-shortcuts').slice()
  row[0] = 'book/minutes-template'; row[1] = 'example-org/handbook'; row[2] = 'minutes-template'; row[3] = '회의록 양식 하나로'; row[4] = 'proposal 검토'; row[24] = '먼저'; row[25] = ''
  st.book['변경'].push(row)
  await page.clock.fastForward(61000)
  await page.locator('.kb-col[data-stage="proposal 검토"] .kc[data-key="book/minutes-template"]').waitFor()
  assert.equal(await page.locator('#reqsList .rq[data-repo="book"][data-rq="made"]').count(), 0, '보드에 보이면 접수 대기에서 빠진다')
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
await check('음성 요청 — 서랍에서 녹음(시간 · 멈추기 · 들어 보기 · 다시 녹음 · 지우기) · 글 없이 음성만 · 저장소 「알아서」 → 「받은 사건」 A~E 그대로 · 드라이브(회사 읽기) · 접수 대기 🎙 → change 둘', async () => {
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
  await rec.click()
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
  await waitVoice(page, 'ready')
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
  // 접수 대기: 처리 중 · 저장소 알아서(배분 중) · 🎙 1:23(드라이브 파일로)
  await page.waitForFunction(() => document.getElementById('reqsCount').textContent === '6')
  const mine = page.locator('#reqsList .rq').first()
  assert.deepEqual([await mine.getAttribute('data-repo'), await mine.getAttribute('data-rq')], ['auto', 'wait'])
  assert.equal(await mine.locator('.pill.auto').textContent(), '저장소: 알아서(배분 중)')
  assert.deepEqual(await mine.locator('a.pill.voice').evaluate((n) => [n.textContent, n.getAttribute('href')]), ['🎙 1:23', 'https://drive.google.com/file/d/FILE1/view'])
  assert.equal(await mine.locator('.rq-text').textContent(), '(음성으로 보낸 요청 — 글 없음)')
  // 다시 열면 빈 서랍(녹음도 비움 · 저장소 알아서)
  await page.locator('#newReqBtn').click()
  assert.deepEqual([await voice.getAttribute('data-state'), await page.locator('#nrRepo').inputValue()], ['idle', 'auto'])
  await page.keyboard.press('Escape')
  // 수집기 → 접수(배분 대기) → 작업자가 둘로 나눠 이음 → 둘 다 보드에 보이면 빠짐
  const evs = st.book['받은 사건'], mineRow = evs[evs.length - 1]
  mineRow[5] = kstIso(NOW + 60000); mineRow[6] = '접수 — 저장소 배분 대기'
  await page.clock.fastForward(61000)
  await page.waitForFunction(() => !!document.querySelector('#reqsList .rq[data-repo="auto"][data-rq="received"] a.pill.voice[href$="FILE1/view"]'))
  const got = page.locator('#reqsList .rq[data-rq="received"]', { has: page.locator('a.pill.voice[href$="FILE1/view"]') })
  assert.match(await got.locator('.rq-meta').textContent(), /작업자가 내용을 보고\(음성은 받아써서\) 저장소를 정하는 중이에요$/)
  await page.locator('#reqs').screenshot({ path: path.join(SHOTS, 'reqs-auto-voice-1280.png') })
  mineRow[6] = 'change 만듦 — notes/voice-memo-search · book/voice-request-guide'
  await page.clock.fastForward(61000)
  const made = page.locator('#reqsList .rq[data-rq="made"]', { has: page.locator('[data-made-key="notes/voice-memo-search"]') })
  await made.waitFor()
  assert.equal(await made.locator('.pill.ev').textContent(), 'change 만듦 2개')
  assert.deepEqual(await made.locator('[data-made-key]').evaluateAll((n) => n.map((x) => [x.dataset.madeKey, x.tagName])), [['notes/voice-memo-search', 'SPAN'], ['book/voice-request-guide', 'SPAN']])
  const base = st.book['변경'].find((r) => r[0] === 'notes/keyboard-shortcuts')
  const add = (key, repo, title) => { const r = base.slice(); r[0] = key; r[1] = repo; r[2] = key.split('/')[1]; r[3] = title; r[4] = '구현 중'; r[24] = ''; r[25] = ''; st.book['변경'].push(r) }
  add('notes/voice-memo-search', 'example-org/notes-app', '음성 메모 찾기')
  await page.clock.fastForward(61000)
  await made.locator('button[data-made-key="notes/voice-memo-search"]').waitFor()
  await page.locator('#reqs').screenshot({ path: path.join(SHOTS, 'reqs-made-two-1280.png') })
  await made.locator('button[data-made-key="notes/voice-memo-search"]').click()
  await page.waitForFunction(() => new URL(location.href).searchParams.get('open') === 'notes/voice-memo-search')
  await page.locator('#drawer .close').click()
  add('book/voice-request-guide', 'example-org/handbook', '음성 요청 안내')
  await page.clock.fastForward(61000)
  await page.locator('.kc[data-key="book/voice-request-guide"]').waitFor()
  assert.equal(await page.locator('#reqsList [data-made-key="book/voice-request-guide"]').count(), 0, '둘 다 보드에 보이면 접수 대기에서 빠진다')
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
  assert.equal(r.why, 'Accept — 아직 구현 중이에요 — 작업자가 검수 요청을 하면 검수 대기가 되고 그때 열려요. 문서 승인은 위 「문서 승인」에서.')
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
  assert.match(r.why, /^Accept — spec 검토 중이에요 — 문서는 위 「문서 승인」에서 문서를 승인하고, Accept 는 구현이 끝나 검수 대기가 되면 열려요\.$/)
  await page.keyboard.press('Escape')
  r = await acceptOf('book/glossary')
  assert.equal(r.why, 'Accept — 아직 접수 단계예요 — 작업자가 proposal 을 채우면 PO 가 「문서 승인」에서 승인해요. Accept 는 구현이 끝나 검수 대기가 되면 열려요.')
  await page.keyboard.press('Escape')
  r = await acceptOf('book/release-notes')
  assert.equal(r.why, 'Accept — spec 검토 중이에요 — 문서는 위 「문서 승인」에서 문서를 승인하고, Accept 는 구현이 끝나 검수 대기가 되면 열려요.')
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
await check('(v1.8.1) 버림 · 지우기 — 카드 「지움 · 보관본 14일」 · 「작업 트리 정리됨 · 보관본 14일」 · 「지우지 못함」(빨강, 까닭은 자세히 보기) · 자세히 보기 「작업 트리 정리」 줄(보관본 · 되살리는 명령 복사)', async () => {
  const { ctx, page } = await newPage('cleanup-cards')
  await signIn(page)
  await boardReady(page)
  const pill = (k) => page.locator('.kc[data-key="' + k + '"] .pill.cl')
  assert.deepEqual(await pill('book/old-faq-cleanup').evaluate((n) => [n.dataset.cleanup, n.textContent, n.title, n.classList.contains('bad')]),
    ['removed', '지움 · 보관본 14일', '작업 트리 정리 — 지움 · 보관본 14일', false])
  assert.deepEqual(await pill('notes/dark-theme-tokens').evaluate((n) => [n.dataset.cleanup, n.textContent]), ['pruned', '작업 트리 정리됨 · 보관본 14일'])
  assert.deepEqual(await pill('notes/emoji-reactions').evaluate((n) => [n.dataset.cleanup, n.textContent, n.title, n.classList.contains('bad')]),
    ['kept', '지우지 못함', '작업 트리 정리 — 지우지 못함(쓰는 프로세스: node(4242, cwd))', true])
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
  // 지우지 못한 것: 빨간 까닭 · 되살리기 없음(작업 트리가 그대로)
  await page.locator('.kc[data-key="notes/emoji-reactions"]').click()
  await page.locator('#drawer .info-kv [data-cleanup-text]').waitFor()
  assert.deepEqual(await page.locator('#drawer .info-kv [data-cleanup-text]').evaluate((n) => [n.dataset.cleanupText, n.textContent, n.classList.contains('bad')]),
    ['kept', '지우지 못함(쓰는 프로세스: node(4242, cwd))', true])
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
  assert.deepEqual(cols.filter((c) => c[1]).map((c) => c.join(' ')), ['spec 검토 2', 'design 검토 1', '구현 중 5', '검수 대기 2', '병합 실패 2', '스펙 반영 대기 1', '종료 1', '버림 2'])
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
  const FAIL = '열린 PR 이 충돌하거나 필수 CI 가 실패'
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
    await page.waitForFunction(() => document.querySelectorAll('.lv-card').length === 16)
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
    assert.equal(await dr.locator('.d-stage-desc').textContent(), '열린 PR 이 충돌하거나 필수 CI 가 실패')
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
  assert.equal(await page.locator('.lv-card').count(), 16)
  assert.equal(await page.locator('.lv-card').first().getAttribute('data-key'), 'notes/offline-sync', '바뀐 때 최근 순')
  await page.locator('.lv-chip[data-stage="병합 실패"]').click()
  assert.equal(await page.locator('.lv-card').count(), 2)
  await page.locator('.lv-chip[data-stage="@dirty"]').click()
  assert.deepEqual(await page.$$eval('.lv-card', (n) => n.map((x) => x.dataset.key).sort()), ['book/onboarding-guide', 'notes/offline-sync', 'notes/tag-colors'])
  await page.locator('.lv-chip[data-stage=""]').click()
  await page.locator('#query').fill('PDF')
  await page.waitForFunction(() => document.querySelectorAll('.lv-card').length === 1)
  assert.equal(await page.locator('.lv-card').getAttribute('data-key'), 'notes/export-pdf')
  await page.locator('#query').fill('')
  await page.selectOption('#repoSel', 'book')
  await page.waitForFunction(() => document.querySelectorAll('.lv-card').length === 4)
  assert.ok(!(await page.locator('#clearFilter').isHidden()))
  await page.locator('#clearFilter').click()
  await page.waitForFunction(() => document.querySelectorAll('.lv-card').length === 16)
  await page.selectOption('#lvSort', 'stage')
  assert.equal(await page.locator('.lv-card').last().getAttribute('data-key'), 'book/old-faq-cleanup')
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
  assert.match(await page.locator('#banner').textContent(), /작업 PC 가 조용해요 — 수집기가 1[56]분째 소식이 없어요\. 수집한 맥\(test-mac\)/)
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
  assert.equal(await col.locator('.kb-more').textContent(), '6개 더 보기')
  await col.locator('.kb-more').click()
  assert.equal(await col.locator('.kc').count(), 18)
  assert.equal(await col.locator('.kb-more').count(), 0)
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
    const { ctx, page } = await newPage('sheet-403', {}, { sheets403: true })
    await signIn(page)
    await page.waitForFunction(() => !document.getElementById('banner').hidden)
    assert.match(await page.locator('#banner').textContent(), /시트를 읽지 못했어요 — 이 시트를 볼 권한이 없어요/)
    assert.match(await page.locator('#board').textContent(), /데이터를 아직 읽지 못했습니다/)
    await shot(page, 'board-no-access.png')
    await ctx.close()
  }
})

// 7. 빈 상태
await check('빈 상태 — change 가 하나도 없으면 「열린 change 가 없어요」, 찾는 게 없으면 「찾는 change 가 없어요」', async () => {
  const book = freshBook()
  book['변경'] = [book['변경'][0]]
  book['정보'][5][1] = 0
  const { ctx, page } = await newPage('empty', {}, { book })
  await signIn(page)
  await page.waitForFunction(() => /열린 change 가 없어요/.test(document.getElementById('board').textContent))
  assert.equal(await page.locator('.kpi[data-kpi="open"] .kpi-value').evaluate((n) => n.firstChild.textContent), '0')
  for (const width of [1280, 390]) {
    await page.setViewportSize({ width, height: 900 })
    const geometry = await page.locator('#board').evaluate((board) => {
      const wrap = board.parentElement.getBoundingClientRect()
      const msg = board.querySelector('.state-msg').getBoundingClientRect()
      return { offset: Math.abs((msg.left + msg.right) / 2 - (wrap.left + wrap.right) / 2), overflow: board.parentElement.scrollWidth - board.parentElement.clientWidth }
    })
    assert.ok(geometry.offset < 2, JSON.stringify(geometry))
    assert.ok(geometry.overflow < 2, JSON.stringify(geometry))
  }
  await page.setViewportSize({ width: 1280, height: 900 })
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
  const panel = page.locator('#drawer .doc-panel')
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
    // (v1.3) 새 요청 서랍 · 접수 대기도 옆으로 넘치지 않음
    await page.evaluate(() => window.scrollTo(0, 0))
    assert.ok(await page.locator('#reqs').isVisible())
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
  assert.equal(man.start_url, '/change-board/'); assert.equal(man.scope, '/change-board/'); assert.equal(man.display, 'standalone')
  const pngSize = (f) => { const b = fs.readFileSync(path.join(OUT, f)); return `${b.readUInt32BE(16)}x${b.readUInt32BE(20)}` }
  for (const ic of man.icons) assert.equal(pngSize(ic.src), ic.sizes, ic.src)
  assert.equal(pngSize('apple-touch-icon.png'), '180x180')
  const sw = fs.readFileSync(path.join(OUT, 'sw.js'), 'utf8')
  assert.ok(!/__CB_(VERSION|SHELL)__/.test(sw))
  assert.ok(!/googleapis|accounts\.google|jsdelivr/.test(sw.replace(/^\/\/.*$/gm, '')), '워커 코드에 Google · CDN 주소 없음')
  assert.ok(!fs.existsSync(path.join(OUT, 'preview.js')) && !fs.existsSync(path.join(OUT, 'preview-data.js')), '배포판에 미리 보기 없음')
  const srv = http.createServer((req, res) => {
    const u = new URL(req.url, 'http://localhost')
    if (!u.pathname.startsWith('/change-board/')) { res.writeHead(404); return res.end() }
    const rel = u.pathname.slice('/change-board/'.length) || 'index.html'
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
    await page.goto(`http://localhost:${srv.address().port}/change-board/`)
    await page.locator('.cb-gate').waitFor()
    const cached = await page.evaluate(async () => {
      const reg = await navigator.serviceWorker.ready
      for (let i = 0; i < 50; i++) { const ks = await caches.keys(); if (ks.length) { const c = await caches.open(ks[0]); const r = await c.keys(); if (r.length >= 9) return { scope: reg.scope, keys: ks, files: r.map((x) => new URL(x.url).pathname).sort() } } await new Promise((r) => setTimeout(r, 100)) }
      return null
    })
    assert.ok(cached, '껍데기를 캐시함')
    assert.match(cached.scope, /\/change-board\/$/)
    assert.ok(cached.keys[0].startsWith('change-board-'))
    assert.deepEqual(cached.files, ['/change-board/', '/change-board/app.js', '/change-board/apple-touch-icon.png', '/change-board/icon-192.png', '/change-board/icon-512.png',
      '/change-board/icon-maskable-512.png', '/change-board/index.html', '/change-board/manifest.webmanifest', '/change-board/sheets.js'])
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
  assert.ok(await page.locator('#boardView').isHidden() && await page.locator('.filters').isHidden() && await page.locator('#reqs').isHidden(), '다른 칸에서는 보드 · 거르기 · 접수 대기를 숨김')
  assert.equal(new URL(page.url()).searchParams.get('space'), 'asks')
  assert.equal(await page.locator('#asksCount').textContent(), '2')
  assert.deepEqual(await page.$$eval('#asksList .q-card', (n) => n.map((x) => [x.dataset.ask, x.dataset.state])), [['A-1205-03', 'wait'], ['A-1205-02', 'wait']])
  const a3 = askCard(page, 'A-1205-03').first()
  assert.equal(await a3.locator('[data-ask-kind]').textContent(), '운영 SQL')
  assert.equal(await a3.locator('[data-answer]').textContent(), '답 기다림')
  assert.match(await a3.locator('.q-body').textContent(), /무엇을: migrations\/012_trash\.sql 을 운영 DB 에 적용[\s\S]*되돌리는 법: DROP TABLE notes_trash/)
  assert.equal(await a3.locator('[data-ask-change]').textContent(), 'notes/add-trash-bin')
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
  const box = page.locator('#drawer .ask-box[data-ask-box="notes/add-trash-bin"]')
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
  // 답이 온 것 먼저 → 답 기다림(새것 먼저)
  assert.deepEqual(await page.$$eval('#qaList .q-card', (n) => n.map((x) => [x.dataset.qa, x.querySelector('[data-cls]').dataset.cls, x.querySelector('[data-qa-status]').textContent, !!x.querySelector('[data-new]')])),
    [['Q-1205-02', '질문', '답함', true], ['Q-1205-04', '질문', '접수', false], ['Q-1205-03', '단순 작업', '답하는 중', false]])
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

await check('(v1.8) 새 요청 종류 — 알아서 · 질문 · 작업 → 첫 줄 hint= · 계획 먼저 닫힘, 접수 대기 「질문 Q-… 으로 접수」 → 질문 칸으로 · 약속 v1.7 시트는 종류를 숨기고 hint 없이', async () => {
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
  const mine = page.locator('#reqsList .rq').first()
  await mine.locator('[data-hint="question"]').waitFor()
  assert.equal(await mine.locator('[data-hint]').textContent(), '질문으로')
  // 다시 열면 종류는 「알아서」로 · 계획 먼저 다시 열림
  await page.locator('#newReqBtn').click()
  assert.equal(await page.locator('#nrKind').inputValue(), '')
  assert.ok(!(await page.locator('#nrReview').isDisabled()))
  await page.keyboard.press('Escape')
  // 작업자가 질문으로 접수 → 접수 대기에 「질문 Q-1205-05 으로 접수」 · 누르면 질문 칸의 그 카드
  const ev = st.book['받은 사건']; const r = ev[ev.length - 1]
  r[5] = kstIso(NOW + 30000); r[6] = '질문 Q-1205-05 으로 접수'
  st.book['질문'].splice(1, 0, ['Q-1205-05', kstIso(NOW + 30000), '대시보드', '질문', '검수 대기 change 가 몇 개인지, 가장 오래된 것은 언제부터인지 알려 주세요.', '검수 대기 수 · 가장 오래된 것', '접수', '아니오', '', '', '', '', ''])
  await page.clock.fastForward(61000)
  const qrow = page.locator('#reqsList .rq[data-rq="qa"]')
  await qrow.waitFor()
  assert.equal(await qrow.locator('.pill.ev').textContent(), '질문 Q-1205-05 으로 접수')
  assert.match(await qrow.locator('.rq-meta').textContent(), /「질문 · 단순 작업」 칸에서 답을 봐요/)
  await qrow.locator('[data-qa-link="Q-1205-05"]').click()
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
  await page.locator('#drawer .tab').first().waitFor()
  assert.deepEqual(await page.$$eval('#drawer .tab', (n) => n.map((t) => t.textContent)), ['proposal', 'design', '연구 · crdt-merge', 'spec · sync', 'tasks'])
  await page.locator('#drawer .tab', { hasText: '연구 · crdt-merge' }).click()
  const panel = page.locator('#drawer .doc-panel')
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
  await page.waitForTimeout(200)
  await noOverflow(page, 'research-phone-drawer')
  const w = await page.locator('.nr-drawer').evaluate((n) => n.getBoundingClientRect().right)
  assert.ok(w <= 390, '서랍이 화면 안: ' + w)
  await shot(page, 'research-390-dark.png')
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
  assert.equal(await page.locator('.kb-col:not([data-stage="종료"]) .kc-mk').count(), 0)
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
  assert.deepEqual(await box.locator('[data-mk-item]').evaluateAll((n) => n.map((x) => [x.value, x.checked])), [['blog', true], ['card', true], ['shorts', false], ['product', false]])
  assert.ok(await box.locator('[data-mk-auto]').isChecked())
  assert.match(await box.locator('[data-mk-auto-sub]').textContent(), /바로 올려요/)
  const ok = box.locator('[data-confirm="ok"]')
  await box.locator('[data-mk-item="blog"]').uncheck()
  await box.locator('[data-mk-item="card"]').uncheck()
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
    assert.equal(await page.locator('.kc-mk:not([hidden])').count(), 0)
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
    assert.equal(await page.locator('.kc-mk:not([hidden])').count(), 0)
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
await check('미리 보기판 — 로그인 · 시트 없이 스냅숏을 보이고, 공개 위치에는 빌드를 거절', async () => {
  const snapFile = path.join(TMP, 'snapshot.json')
  const ex = example(NOW)
  ex.snapshot.changes.find((c) => c.key === 'notes/add-trash-bin').docBodies = ex.docs['notes/add-trash-bin']
  fs.writeFileSync(snapFile, JSON.stringify(ex.snapshot))
  const PV = path.join(TMP, 'preview')
  execFileSync('node', [path.join(HERE, 'build.mjs'), PV, '--preview', snapFile], { stdio: 'pipe' })
  assert.ok(!fs.existsSync(path.join(PV, 'sheets.js')) && !fs.existsSync(path.join(PV, 'sw.js')))
  const pub = path.join(TMP, 'site.github.io', 'change-board')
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
  assert.equal(await page.locator('.kc').count(), 16)
  assert.ok(await page.locator('#newReqBtn').isHidden(), '미리 보기에는 새 요청이 없다')
  assert.equal(await page.locator('.kc[data-key="notes/tag-colors"] .appr').textContent(), 'proposal ✓ PO → spec ○ 비즈니스 → design ○ 아키텍트')
  await page.locator('.kc[data-key="notes/add-trash-bin"]').click()
  await page.locator('#drawer .tab', { hasText: 'design' }).click()
  await page.locator('#drawer .mmd[data-state="done"]').nth(1).waitFor({ timeout: 20000 })
  assert.equal(await page.locator('#drawer .acts [data-write="preview"]').count(), 1, '미리 보기는 보내지 않는다')
  assert.equal(await page.locator('#drawer .acts [data-act]').count(), 0)
  // (v1.8) 스냅숏의 asks · qa — 칸 · 카드는 보이고 보내는 단추 · 알림 켜기는 없음
  assert.ok(await page.locator('#drawer .ask-box[data-ask-box="notes/add-trash-bin"]').isVisible())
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

await browser.close()
fs.rmSync(TMP, { recursive: true, force: true })
for (const r of results) console.log(`${r[0] === 'ok' ? 'ok  ' : 'FAIL'} ${r[1]}${r[2] ? '\n' + r[2] : ''}`)
if (problems.length) console.log('PROBLEMS:\n' + problems.join('\n'))
const bad = results.filter((r) => r[0] !== 'ok').length + problems.length
console.log(`${results.length - results.filter((r) => r[0] !== 'ok').length}/${results.length} ok · shots ${SHOTS}`)
process.exit(bad ? 1 : 0)
