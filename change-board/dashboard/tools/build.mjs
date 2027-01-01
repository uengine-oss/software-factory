// change 보드 대시보드 빌드 — 정적 파일 한 폴더(index.html · app.js · sheets.js · sw.js · manifest · 아이콘).
//   배포판:   node dashboard/tools/build.mjs <출력 폴더> --client-id <OAuth 웹 클라이언트 ID> [--domain <회사 도메인>] --base /factory/ [--sheet-id <ID>]
//   미리 보기: node dashboard/tools/build.mjs <출력 폴더> --preview <snapshot.json> [--atlas <자료 폴더>]   (로컬 전용 — 로그인 · 시트 없음)
//   이 컴퓨터판은 빌드하지 않는다 — collector/dashboard.py 가 이 폴더를 그대로 내준다(구글 없이 이 컴퓨터에서 보고 누름)
// 시트 ID 를 안 주면 수집기 설정 폴더(CHANGEBOARD_CONFIG_DIR, 기본 <작업 공간>/.change-board/config)의 sheet.json(수집기가 만든다)에서,
// 도메인을 안 주면 CHANGEBOARD_DOMAIN 에서, 클라이언트 ID 를 안 주면 CHANGEBOARD_CLIENT_ID 에서 읽는다(환경 변수 > 작업 공간 .env).
// 도메인이 비면 회사 계정 제한 없이(시트를 볼 수 있는 계정이면) 들어온다. 클라이언트 ID · 시트 ID 는 공개값이다(누가 시트를 읽을 수
// 있는지는 Google 이 정한다) — 비밀값은 쓰지 않는다.
// 미리 보기는 이 인자로만 켜진다: 배포판에는 preview.js · 데이터가 없고, 미리 보기판에는 sheets.js · 서비스 워커가 없다. 미리 보기판은 실제
// 데이터를 담을 수 있으므로 공개 위치(홈페이지 저장소 · *.github.io)에는 쓰지 않는다 — 그런 곳이면 멈춘다.
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import crypto from 'node:crypto'
import { fileURLToPath } from 'node:url'
import { iconSet } from './icons.mjs'

const HERE = path.dirname(path.dirname(fileURLToPath(import.meta.url)))
const argv = process.argv.slice(2)
const out = argv[0]
const USAGE = 'usage: node dashboard/tools/build.mjs <out-dir> --client-id <id> [--domain <company.example>] [--base /factory/] [--sheet-id <id>]\n' +
  '       node dashboard/tools/build.mjs <out-dir> --preview <snapshot.json>'
if (!out || out.startsWith('--')) { console.error(USAGE); process.exit(2) }
const opt = (k, d) => { const i = argv.indexOf(k); return i >= 0 ? argv[i + 1] : d }
// 작업 공간 .env 의 CHANGEBOARD_* (비밀값 · 자리표시자 · 빈 값은 읽지 않음) — 환경 변수가 먼저
const WS = path.dirname(path.dirname(HERE))
const ENV = (() => {
  const out = {}
  try {
    for (let line of fs.readFileSync(process.env.CHANGEBOARD_ENV_FILE || path.join(WS, '.env'), 'utf8').split(/\r?\n/)) {
      line = line.trim().replace(/^export\s+/, '')
      const m = /^(CHANGEBOARD_[A-Z0-9_]+)=(.*)$/.exec(line)
      if (!m || /KEY|TOKEN|SECRET|PASS/i.test(m[1].slice(12))) continue
      let v = m[2].trim().replace(/^(['"])(.*)\1$/, '$2')
      if (!v || /<[A-Z][A-Z0-9_]*>/.test(v)) continue
      if (v === '~' || v.startsWith('~/')) v = path.join(os.homedir(), v.slice(1))
      out[m[1]] = v
    }
  } catch { /* .env 없음 */ }
  return out
})()
const envv = (k, d = '') => process.env[k] || ENV[k] || d
const has = (k) => argv.includes(k)
const preview = opt('--preview', '')
const outAbs = path.resolve(out)

const LIGHT_PAGE = '#f4f5f7', DARK_PAGE = '#0b0b0b'
const APP_NAME = '소프트웨어 공장', APP_SHORT = '소프트웨어 공장'
const GATE_CSS = `
.cb-gate { position: fixed; inset: 0; z-index: 100; display: grid; place-items: center; padding: 16px; background: var(--page); }
.cb-gate[hidden] { display: none; }
.cb-card { width: min(420px, 100%); padding: 28px 24px; border-radius: 16px; background: var(--surface); border: 1px solid var(--line); box-shadow: var(--shadow-lg); display: grid; gap: 12px; }
.cb-card h2 { margin: 0; font-size: 20px; }
.cb-sub { margin: 0; color: var(--ink-2); font-size: 14px; line-height: 1.55; }
.cb-msg { margin: 0; min-height: 1em; font-size: 13px; color: var(--ink-2); }
.cb-msg.bad { color: var(--crit); }
.cb-foot { margin: 4px 0 0; font-size: 12px; color: var(--ink-3); }
.cb-in { justify-self: start; }
.cb-who { display: inline-flex; align-items: center; gap: 8px; font-size: 13px; color: var(--ink-2); }
.cb-name { max-width: 14ch; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
@media (max-width: 640px) { .cb-name { display: none; } }
`

let html = fs.readFileSync(path.join(HERE, 'index.html'), 'utf8')
if (!html.includes('</head>') || !html.includes('<!--CB:SOURCE-->')) throw new Error('index.html 에 </head> 또는 <!--CB:SOURCE--> 가 없어요')
fs.mkdirSync(outAbs, { recursive: true })
const copy = (f, to = f) => fs.copyFileSync(path.join(HERE, f), path.join(outAbs, to))
copy('prompts.js'); copy('prompts.css'); copy('specs.js'); copy('specs.css'); copy('specgraph.js'); copy('specgraph.css') // (v1.39) 배포판 · 미리 보기판 모두
copy('effort.js'); copy('effort.css') // (v1.43)
copy('pics.js'); copy('pics.css') // 그림 크게 보기
copy('journal.js'); copy('journal.css'); copy('tv.js'); copy('tv.css') // 저널 · TV 모드
copy('talk.js'); copy('talk.css') // 저널의 반응 · 의견
const json = (v) => JSON.stringify(v).replace(/</g, '\\u003c')

if (preview) {
  // ---------- 미리 보기(로컬 전용) ----------
  for (let d = outAbs; d !== path.dirname(d); d = path.dirname(d)) {
    if (/\.github\.io$/i.test(path.basename(d)) || fs.existsSync(path.join(d, 'CNAME'))) {
      console.error(`미리 보기판은 실제 데이터를 담을 수 있어 공개 위치에 쓰지 않아요: ${d}`); process.exit(2)
    }
  }
  const snap = JSON.parse(fs.readFileSync(preview, 'utf8'))
  const docs = {}
  let nDocs = 0
  // (v1.39) 수집기가 스냅숏 곁에 남긴 프롬프트 줄(prompts.json) — 코드에서 읽은 것이라 change 폴더에는 없다
  const pmFile = path.join(path.dirname(path.resolve(preview)), 'prompts.json')
  const pm = fs.existsSync(pmFile) ? JSON.parse(fs.readFileSync(pmFile, 'utf8')) : {}
  const CUT = 45000
  const body = (t) => (t.length > CUT ? t.slice(0, CUT) + '…(잘림)' : t)
  for (const c of snap.changes || []) {
    // 문서 본문: 스냅숏에 있으면(docBodies) 그것, 없으면 작업 트리의 change 폴더(archive 아래 포함)에서 — 시트 「문서」 탭과 같은 모양으로
    let list = Array.isArray(c.docBodies) ? c.docBodies.map((d) => ({ doc: d.doc, body: body(String(d.body || '')) })) : null
    if (!list) {
      list = []
      const root = c.where && c.where.worktree
      const cands = root ? [path.join(root, 'openspec/changes', c.name)] : []
      if (root && fs.existsSync(path.join(root, 'openspec/changes/archive'))) {
        for (const a of fs.readdirSync(path.join(root, 'openspec/changes/archive'))) if (a.endsWith('-' + c.name)) cands.push(path.join(root, 'openspec/changes/archive', a))
      }
      const dir = cands.find((d) => fs.existsSync(d))
      if (dir) {
        const rd = (f) => fs.readFileSync(f, 'utf8')
        for (const f of ['proposal', 'design']) if (fs.existsSync(path.join(dir, f + '.md'))) list.push({ doc: f, body: body(rd(path.join(dir, f + '.md'))) })
        const sd = path.join(dir, 'specs')
        if (fs.existsSync(sd)) for (const cap of fs.readdirSync(sd).sort()) { const f = path.join(sd, cap, 'spec.md'); if (fs.existsSync(f)) list.push({ doc: 'spec:' + cap, body: body(rd(f)) }) }
        // 연구 보고서 · 근거 — 수집기가 시트에 싣는 이름 그대로(research:<보고서>.md · research:<이름>/<근거>.md)
        const rs = path.join(dir, 'research'), md = (d) => (fs.existsSync(d) ? fs.readdirSync(d, { withFileTypes: true }) : [])
        for (const x of md(rs)) {
          if (x.isFile() && x.name.endsWith('.md')) list.push({ doc: 'research:' + x.name, body: body(rd(path.join(rs, x.name))) })
          else if (x.isDirectory()) for (const y of md(path.join(rs, x.name))) if (y.isFile() && y.name.endsWith('.md')) list.push({ doc: 'research:' + x.name + '/' + y.name, body: body(rd(path.join(rs, x.name, y.name))) })
        }
        for (const f of ['tasks', 'record']) if (fs.existsSync(path.join(dir, f + '.md'))) list.push({ doc: f, body: body(rd(path.join(dir, f + '.md'))) })
      }
    }
    if (!list.some((d) => d.doc === 'prompts')) list = list.concat((pm[c.key] || []).map(([doc, body]) => ({ doc, body })))
    if (list.length) { docs[c.key] = list; nDocs += list.length }
  }
  const head = `<meta name="robots" content="noindex,nofollow">\n<script>window.CB_CONFIG = ${json({ preview: true })};</script>\n`
  html = html.replace('</head>', `${head}</head>`).replace('<!--CB:SOURCE-->', '<script src="preview-data.js"></script>\n<script src="preview.js"></script>')
  fs.writeFileSync(path.join(outAbs, 'index.html'), html)
  copy('app.js'); copy('preview.js'); copy('atlas.js'); copy('atlas.css'); copy('values.js'); copy('values.css'); copy('constitution.js'); copy('constitution.css'); copy('impact.js'); copy('impact.css')
  // (v1.29) --atlas <폴더> — collector/atlas.py 가 만든 자료(<폴더>/<약칭>/*.json)
  const atlas = {}, ad = opt('--atlas', '')
  if (ad) for (const r of fs.readdirSync(ad)) { atlas[r] = {}; for (const f of fs.readdirSync(path.join(ad, r))) if (f.endsWith('.json')) atlas[r][f.slice(0, -5)] = JSON.parse(fs.readFileSync(path.join(ad, r, f), 'utf8')) }
  fs.writeFileSync(path.join(outAbs, 'preview-data.js'), `window.CB_PREVIEW = ${json({ snapshot: snap, docs, atlas })};\n`)
  for (const f of ['sheets.js', 'sw.js', 'version.json', 'manifest.webmanifest']) fs.rmSync(path.join(outAbs, f), { force: true })
  console.log(`built preview ${outAbs} (change ${(snap.changes || []).length}개 · 문서 ${nDocs}개 · 로컬 전용, 로그인 · 시트 없음)`)
  process.exit(0)
}

// ---------- 배포판 ----------
let sheetId = opt('--sheet-id', '')
if (!sheetId) {
  const f = path.join(envv('CHANGEBOARD_CONFIG_DIR', path.join(WS, '.change-board', 'config')), 'sheet.json')
  try { const j = JSON.parse(fs.readFileSync(f, 'utf8')); sheetId = j.spreadsheet_id || j.spreadsheetId || j.sheet_id || j.sheetId || j.id || '' } catch { sheetId = '' }
}
if (!sheetId) { console.error('시트 ID 가 없어요 — --sheet-id 를 주거나 수집기가 설정 폴더의 sheet.json 을 만든 뒤(첫 회차) 다시 하세요.'); process.exit(2) }
if (!/^[A-Za-z0-9_-]{20,}$/.test(sheetId)) { console.error('시트 ID 모양이 이상해요(값은 숨김)'); process.exit(2) }
const clientId = opt('--client-id', process.env.CB_CLIENT_ID || envv('CHANGEBOARD_CLIENT_ID'))
if (clientId && !/^[\w.-]+\.apps\.googleusercontent\.com$/.test(clientId)) { console.error('클라이언트 ID 모양이 이상해요: ' + clientId); process.exit(2) }
const BUILD_MARK = '__CB_BUILD__' // (v1.27) 판 번호 자리 — 껍데기 내용의 지문을 셈한 뒤 채운다
const cfg = { clientId, sheetId, domain: opt('--domain', envv('CHANGEBOARD_DOMAIN')), build: BUILD_MARK }
// (CS) 「현장 · CS」 메뉴 — CS 시트 · 위키 폴더 ID(없으면 메뉴가 안 생긴다). 사용자 본인 토큰으로 직접 읽는다(서버 없음)
const csSheet = opt('--cs-sheet-id', process.env.CB_CS_SHEET_ID || ''), csWiki = opt('--cs-wiki-folder-id', process.env.CB_CS_WIKI_FOLDER_ID || '')
if (csSheet && !/^[A-Za-z0-9_-]{20,}$/.test(csSheet)) { console.error('CS 시트 ID 모양이 이상해요: ' + csSheet); process.exit(2) }
if (csWiki && !/^[A-Za-z0-9_-]{20,}$/.test(csWiki)) { console.error('CS 위키 폴더 ID 모양이 이상해요: ' + csWiki); process.exit(2) }
if (csSheet) cfg.csSheetId = csSheet
if (csWiki) cfg.csWikiFolderId = csWiki
if (has('--redirect')) cfg.signIn = 'redirect'
let base = opt('--base', '/factory/')
if (!base.startsWith('/')) base = '/' + base
if (!base.endsWith('/')) base += '/'

const head = `<meta name="robots" content="noindex,nofollow">
<link rel="manifest" href="manifest.webmanifest">
<link rel="icon" type="image/png" sizes="192x192" href="icon-192.png">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<meta name="theme-color" content="${LIGHT_PAGE}" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="${DARK_PAGE}" media="(prefers-color-scheme: dark)">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="${APP_SHORT}">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<style>${GATE_CSS}</style>
<script>window.CB_CONFIG = ${json(cfg)};</script>
<script src="https://accounts.google.com/gsi/client" async></script>
`
html = html.replace('<script src="prompts.js"></script>', `<script src="prompts.js?v=${BUILD_MARK}"></script>`).replace('href="prompts.css"', `href="prompts.css?v=${BUILD_MARK}"`) // (v1.39)
html = html.replace('<script src="pics.js"></script>', `<script src="pics.js?v=${BUILD_MARK}"></script>`).replace('href="pics.css"', `href="pics.css?v=${BUILD_MARK}"`)
html = html.replace('<script src="journal.js"></script>', `<script src="journal.js?v=${BUILD_MARK}"></script>`).replace('href="journal.css"', `href="journal.css?v=${BUILD_MARK}"`)
  .replace('<script src="talk.js"></script>', `<script src="talk.js?v=${BUILD_MARK}"></script>`).replace('href="talk.css"', `href="talk.css?v=${BUILD_MARK}"`)
html = html.replace('<script src="tv.js"></script>', `<script src="tv.js?v=${BUILD_MARK}"></script>`).replace('href="tv.css"', `href="tv.css?v=${BUILD_MARK}"`)
html = html.replace('<script src="specs.js"></script>', `<script src="specs.js?v=${BUILD_MARK}"></script>`).replace('href="specs.css"', `href="specs.css?v=${BUILD_MARK}"`) // (v1.42)
html = html.replace('</head>', `${head}</head>`).replace('<!--CB:SOURCE-->', `<script src="sheets.js?v=${BUILD_MARK}"></script>`)
  .replace('<script src="app.js"></script>', `<script src="app.js?v=${BUILD_MARK}"></script>`)
  .replace('<script src="atlas.js"></script>', `<script src="atlas.js?v=${BUILD_MARK}"></script>`).replace('href="atlas.css"', `href="atlas.css?v=${BUILD_MARK}"`)
  .replace('<script src="effort.js"></script>', `<script src="effort.js?v=${BUILD_MARK}"></script>`).replace('href="effort.css"', `href="effort.css?v=${BUILD_MARK}"`)
  .replace('<script src="values.js"></script>', `<script src="values.js?v=${BUILD_MARK}"></script>`).replace('href="values.css"', `href="values.css?v=${BUILD_MARK}"`)
  .replace('<script src="constitution.js"></script>', `<script src="constitution.js?v=${BUILD_MARK}"></script>`).replace('href="constitution.css"', `href="constitution.css?v=${BUILD_MARK}"`)
  .replace('<script src="impact.js"></script>', `<script src="impact.js?v=${BUILD_MARK}"></script>`).replace('href="impact.css"', `href="impact.css?v=${BUILD_MARK}"`) // 새 페이지가 캐시에 남은 옛 스크립트를 쓰지 않게
fs.writeFileSync(path.join(outAbs, 'index.html'), html)
copy('app.js'); copy('sheets.js'); copy('atlas.js'); copy('atlas.css'); copy('values.js'); copy('values.css'); copy('constitution.js'); copy('constitution.css'); copy('impact.js'); copy('impact.css')
for (const f of ['preview.js', 'preview-data.js']) fs.rmSync(path.join(outAbs, f), { force: true })
const manifest = {
  id: base, name: APP_NAME, short_name: APP_SHORT, description: '여러 저장소의 열린 OpenSpec change 를 단계별로 보는 보드(읽기 전용)',
  lang: 'ko', dir: 'ltr', start_url: base, scope: base, display: 'standalone', orientation: 'any',
  background_color: LIGHT_PAGE, theme_color: LIGHT_PAGE,
  icons: [{ src: 'icon-192.png', sizes: '192x192', type: 'image/png', purpose: 'any' },
    { src: 'icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'any' },
    { src: 'icon-maskable-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' }],
}
fs.writeFileSync(path.join(outAbs, 'manifest.webmanifest'), JSON.stringify(manifest, null, 1) + '\n')
for (const [name, bytes] of iconSet()) fs.writeFileSync(path.join(outAbs, name), bytes)
const SHELL = ['./', 'index.html', 'app.js', 'atlas.js', 'atlas.css', 'values.js', 'values.css', 'effort.js', 'effort.css', 'constitution.js', 'constitution.css', 'impact.js', 'impact.css', 'sheets.js', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'icon-maskable-512.png', 'apple-touch-icon.png']
const h = crypto.createHash('sha256')
SHELL.push('journal.js', 'journal.css', 'talk.js', 'talk.css', 'tv.js', 'tv.css', 'pics.js', 'pics.css', 'prompts.js', 'prompts.css', 'specs.js', 'specs.css') // (v1.39)
for (const f of SHELL.slice(1).concat('specgraph.js', 'specgraph.css')) h.update(f + '\0').update(fs.readFileSync(path.join(outAbs, f)))
// (v1.45) 관계 그림(specgraph)은 껍데기에 넣지 않는다 — 그림을 열 때만 받는다. 내용이 바뀌면 판은 바뀐다
const version = h.digest('hex').slice(0, 12)
fs.writeFileSync(path.join(outAbs, 'index.html'), html.replaceAll(BUILD_MARK, version))
fs.writeFileSync(path.join(outAbs, 'version.json'), JSON.stringify({ build: version }) + '\n') // 열어 둔 탭이 견줄 지금 판(껍데기 캐시에는 넣지 않음)
fs.writeFileSync(path.join(outAbs, 'sw.js'), fs.readFileSync(path.join(HERE, 'sw.js'), 'utf8').replace('__CB_VERSION__', version).replace('__CB_SHELL__', JSON.stringify(SHELL)))
console.log(`built ${outAbs} (client id ${clientId ? 'set' : 'NOT set — 로그인 문이 그렇다고 말함'}, domain ${cfg.domain || '(제한 없음)'}, sheet connected (ID hidden), app ${base} · shell ${version})`)
