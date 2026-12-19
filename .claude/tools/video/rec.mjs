// 녹화기 — 실제 앱을 Playwright 로 몰며 녹화하고, 화면에서 일이 일어날 때마다 mark() 로 시각을 남긴다.
// 편집기(edit.py)는 그 마크로 녹화를 잘라 나레이션 절마다 붙인다. 형식 전체는 README.md.
//
//   import { session, sleep, until, done } from '<프로젝트>/.claude/tools/video/rec.mjs'
//   import { login, reset } from '<회사의 로그인 훅>.mjs'          // examples/login.example.mjs 를 본떠 만든다
//   const s = await session('my-video', { who: { email: 'test-my-video@example.com', name: '정하윤' }, login, reset })
//   await s.page.goto(s.WEB + '/'); s.mark('start'); await s.cap('첫 단계', 1500) … await s.close(); await done()
//
// 쓰는 것: <영상 폴더>/rec/<session>.webm 과 rec/marks.json ([[이름, 초], …] — 모든 세션이 시계 하나를 같이 쓴다).
// 화면: 1280×720 페이지를 1.5배 크기(1920×1080) 프레임으로 찍는다. 페이지는 프레임의 왼쪽 위에 그려지고, edit.py 가 그 부분을
// 잘라 1920×1080 으로 키운다(글씨가 크게 보인다).
//
// 환경변수(명령줄 또는 .env): WEB_URL · API_URL(앱 주소, 기본은 video.config.json 의 rec.web_url · rec.api_url),
// REC_LANG(ko · en — 브라우저 언어, 기본 설정 lang 또는 ko), REC_KEEP=1(멈춘 긴 녹화를 이어서),
// VIDEO_PG_URL · VIDEO_PG_PASSWORD(q() 로 DB 를 쓸 때만 — 비밀번호는 .env 에서 읽고 출력하지 않는다).
// Playwright 는 이 폴더의 node_modules 에서 찾는다(이 폴더에서 한 번 `npm i`).
import fs from 'node:fs'
import path from 'node:path'
import { chromium, _electron } from 'playwright'
import { cfg, env, videoDir } from './config.mjs'

export { videoDir, videosDir, env, PROJECT, TOOLS } from './config.mjs'
export const WEB = env('WEB_URL', cfg('rec.web_url', 'http://localhost:3000'))
export const API = env('API_URL', cfg('rec.api_url', WEB.replace(/\/$/, '') + '/api'))
export const LANG = env('REC_LANG', cfg('lang', 'ko'))
const LOCALE = cfg('rec.locale', { ko: 'ko-KR', en: 'en-US' }[LANG] || LANG)
const TZ = cfg('rec.timezone', 'Asia/Seoul')

// Node 쪽 타이머(녹화 중인 headless 페이지의 타이머는 느려진다)
export const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
// 조건이 참이 될 때까지(0.7초 간격) — 고정 sleep 대신 DB(q)나 화면을 보고 기다린다
export async function until(fn, ms, what) {
  const end = Date.now() + ms
  while (Date.now() < end) { const v = await fn().catch(() => null); if (v) return v; await sleep(700) }
  throw new Error('timeout: ' + what)
}

// 녹화 전 데이터 초기화 · 확인용 Postgres 질의(선택). 처음 부를 때 연결한다 — 이 폴더에 pg 가 설치돼 있어야 한다.
// VIDEO_PG_URL=postgres://<사용자>@<호스트>:<포트>/<DB> (비밀번호 없이) + VIDEO_PG_PASSWORD
let pool
export async function q(text, params) {
  if (!pool) {
    const url = env('VIDEO_PG_URL')
    if (!url) throw new Error('q(): .env 에 VIDEO_PG_URL(postgres://user@host:port/db)과 VIDEO_PG_PASSWORD 를 넣어야 DB 를 씁니다')
    const u = new URL(url)
    const { default: pg } = await import('pg')
    pool = new pg.Pool({ host: u.hostname, port: +(u.port || 5432), user: decodeURIComponent(u.username), database: u.pathname.slice(1) || 'postgres',
      password: env('VIDEO_PG_PASSWORD', ''), max: 2 })
  }
  return (await pool.query(text, params)).rows
}

// 서버 API 한 번(로그인한 사람으로 부를 때는 token). 실패하면 throw.
export async function api(method, p, body, { token, headers } = {}) {
  const r = await fetch(API + p, { method, headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(headers || {}) },
    body: body ? JSON.stringify(body) : undefined })
  const t = await r.text(); let j = t; try { j = JSON.parse(t) } catch { /* 글자 그대로 */ }
  if (!r.ok) throw new Error(`${method} ${p}: ${r.status} ${String(t).slice(0, 200)}`)
  return j
}

// 캡션 알약(s.cap) + 멈추지 않는 2px 점. Playwright 는 페이지가 다시 그려질 때만 영상 프레임을 받고, 영상은 첫 프레임에서 시작한다.
// 가만히 있는 페이지는 프레임이 없어 영상 시작이 :open 마크보다 늦어지고 모든 마크가 그만큼 어긋난다 — 계속 다시 그려지는 점이 막는다
// (문서가 생긴 뒤 한 번 붙인다). 점은 background-color 를 바꾼다: transform 애니메이션은 합성 단계에서만 돌아 headless Chromium 이
// 프레임을 보내지 않았다(예제 hello 에서 영상 시작이 2.7초 늦었고, 바꾼 뒤 마크와 화면 차이 0.05초 안).
const CAP_TOP = cfg('rec.caption_top', 84)
const CAP = `window.__cap = (t) => { let el = document.getElementById('__cap');
  if (!el) { el = document.createElement('div'); el.id='__cap';
    el.style.cssText='position:fixed;left:50%;top:${CAP_TOP}px;transform:translateX(-50%);z-index:99999;padding:10px 22px;border-radius:999px;background:rgba(20,22,30,.8);color:#fff;font:600 17px "Pretendard Variable",Pretendard,"Noto Sans KR","Apple SD Gothic Neo","Malgun Gothic",Inter,sans-serif;box-shadow:0 6px 24px rgba(0,0,0,.25);transition:opacity .4s;pointer-events:none;white-space:nowrap';
    document.body.appendChild(el) }
  el.style.opacity = t ? 1 : 0; if (t) el.textContent = t; };
const __ka = () => { try { if (document.getElementById('__ka')) return;
  const st = document.createElement('style'); st.textContent = '@keyframes __ka { 50% { background-color: #fff } }'; document.head.appendChild(st);
  const ka = document.createElement('div'); ka.id = '__ka'; ka.style.cssText = 'position:fixed;right:0;bottom:0;width:2px;height:2px;opacity:.02;background-color:#000;pointer-events:none;z-index:2147483647;animation:__ka .5s steps(2) infinite';
  document.body.appendChild(ka) } catch (e) { /* 점 없이 */ } };
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', __ka); else __ka();`

// 영상의 시계 — 그 영상의 첫 세션(브라우저든 데스크톱이든)이 만든다. rec/ 는 비우고 시작한다(REC_KEEP=1 이면 이어서:
// 시계가 마지막 마크 뒤에서 계속 가므로 세션마다의 :open 마크로 영상이 맞는다)
const clocks = {}
function clockOf(slug) {
  const DIR = videoDir(slug)
  const REC = path.join(DIR, 'rec')
  if (!clocks[DIR]) {
    const keep = process.env.REC_KEEP === '1' && fs.existsSync(path.join(REC, 'marks.json'))
    const old = keep ? JSON.parse(fs.readFileSync(path.join(REC, 'marks.json'), 'utf8')) : []
    if (!keep) fs.rmSync(REC, { recursive: true, force: true })
    fs.mkdirSync(REC, { recursive: true })
    clocks[DIR] = { t0: Date.now() - ((old.at(-1)?.[1] || 0) + (keep ? 10 : 0)) * 1000, marks: old }
  }
  return { REC, clock: clocks[DIR] }
}
const marker = (REC, clock) => (n, extra) => {
  clock.marks.push([n, +((Date.now() - clock.t0) / 1000).toFixed(2), ...(extra ? [extra] : [])])
  console.log(clock.marks.at(-1))
  fs.writeFileSync(path.join(REC, 'marks.json'), JSON.stringify(clock.marks))
}
const initOf = (init) => (typeof init === 'function' ? `(${init.toString()})()` : init || '')

// 녹화하는 브라우저 하나. 한 영상에 여럿(두 사람)을 열 수 있다 — 각자 rec/<name>.webm, 마크는 한 시계.
//   slug      영상 이름(<videos_dir>/<slug>) 또는 영상 폴더 경로
//   who       이 세션의 사람({ email, name } 등 — 훅에 그대로 넘긴다)
//   reset     async ({ q, api, who, WEB, API, LANG }) => {}   녹화 전에 이번 영상이 만든 데이터만 지운다(멱등)
//   login     async ({ page, ctx, browser, who, WEB, API, LANG, q, api, sleep, until }) => auth
//             녹화하지 않는 별도 창에서 로그인한다. 그 창의 쿠키 · localStorage 를 녹화 창이 이어받는다.
//             돌려준 값은 s.auth 로 남고, 그 안의 token 은 s.call 의 Bearer 가 된다.
//   storageState  이미 로그인한 상태(Playwright storageState 파일 경로나 객체) — login 대신
//   init      녹화 창의 모든 페이지에 먼저 도는 스크립트(문자열이나 함수) — 언어 · 테마 같은 localStorage 값
//   name 'main' · record · viewport 1280×720 · dpr(기본 1.5; 캔버스 편집기처럼 포인터가 어긋나면 1) · touch(휴대폰 터치) ·
//   args(Chromium 옵션 더) · media(카메라 · 마이크 허용) · ua(사용자 에이전트) · channel('chromium' = headless 가 아닌 전체 브라우저)
export async function session(slug, { name = 'main', who = null, reset = null, login = null, storageState = null, init = '', record = true,
  viewport = { width: 1280, height: 720 }, dpr = 1.5, touch = false, args = [], media = false, ua = null, channel = null } = {}) {
  const { REC, clock } = clockOf(slug)
  if (reset) await reset({ q, api, who, WEB, API, LANG })
  const browser = await chromium.launch({ headless: true, ...(channel ? { channel } : {}), args: ['--use-gl=angle', '--ignore-gpu-blocklist', '--use-fake-ui-for-media-stream', ...args] })
  const base = { viewport, deviceScaleFactor: dpr, locale: LOCALE, timezoneId: TZ, ...(media ? { permissions: ['camera', 'microphone'] } : {}),
    ...(touch ? { hasTouch: true, isMobile: true } : {}), ...(ua ? { userAgent: ua } : {}) }
  let auth = null
  if (login) {
    const pre = await browser.newContext(base)
    const p0 = await pre.newPage()
    auth = await login({ page: p0, ctx: pre, browser, who, WEB, API, LANG, q, api, sleep, until })
    storageState = await pre.storageState()
    await pre.close()
  }
  const dir = path.join(REC, name)
  const ctx = await browser.newContext({ ...base, ...(storageState ? { storageState } : {}),
    // (반올림: 가로로 돌린 휴대폰 915×412 는 1.5배가 1372.5 — Playwright 는 정수 픽셀만 받는다)
    ...(record ? { recordVideo: { dir, size: { width: Math.round(viewport.width * 1.5), height: Math.round(viewport.height * 1.5) } } } : {}) })
  await ctx.addInitScript(`if (window.top === window) { ${initOf(init)}
${CAP} }`)
  const page = await ctx.newPage()
  const mark = marker(REC, clock)
  // 한 창의 영상은 그 페이지가 열릴 때 시작한다 — 공유 시계 위의 그 자리
  mark(`${name}:open`)
  const cap = async (t, w = 0) => { await page.evaluate((x) => window.__cap && window.__cap(x), t).catch(() => {}); if (w) await sleep(w) }
  const close = async () => {
    const v = page.video()
    await ctx.close()
    await browser.close()
    if (v) {
      const dst = path.join(REC, `${name}.webm`)
      fs.renameSync(await v.path(), dst)
      fs.rmSync(dir, { recursive: true, force: true })
      console.log('video', dst)
    }
    mark(`${name}:closed`)
  }
  const token = auth && typeof auth === 'object' ? auth.token : undefined
  return { page, ctx, browser, auth, who, WEB, API, LANG, mark, cap, sleep, until, q, close,
    call: (method, p, body, headers) => api(method, p, body, { token, headers }) }
}

// 녹화하는 데스크톱 앱(Electron) — 브라우저 세션과 같은 시계. Playwright 의 _electron 이 첫 창을 rec/<name>.webm 으로 찍는다.
// 창 내용이 프레임을 꽉 채우므로(1.5배 잘라 내기 없음) cut.json 에 "nocrop": {"<name>": true} 를 둔다.
//   launch  _electron.launch 의 {executablePath, args, env, cwd} (가려진 창도 계속 그리게 하는 옵션은 여기서 더한다)
//   size    창 내용 크기(1280×720 → 1920×1080 영상)
//   origin  init 스크립트를 넣을 주소(그 주소의 페이지에만) · init  그 페이지들에 먼저 도는 스크립트
//   login   async ({ page, app, who, … }) => auth — 데스크톱은 별도 창이 없어 녹화 창에서 한다(편집은 그 뒤 마크부터 자른다)
// 앱의 첫 페이지는 이 스크립트보다 먼저 열렸다: 무엇이든 찍기 전에 origin 의 페이지로 한 번 이동한다.
// (영상은 창의 첫 프레임에서 시작해 :open 마크보다 1초 남짓 늦을 수 있다 — 화면에 보이는 것(캡션 등)으로 맞춘다)
export async function desktopSession(slug, { name = 'desk', launch, size = { width: 1280, height: 720 }, origin = WEB, who = null, reset = null, login = null, init = '' } = {}) {
  const { REC, clock } = clockOf(slug)
  const mark = marker(REC, clock)
  if (reset) await reset({ q, api, who, WEB, API, LANG })
  const dir = path.join(REC, name)
  const app = await _electron.launch({
    timeout: 60_000, ...launch,
    args: ['--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows', '--disable-features=CalculateNativeWinOcclusion', ...(launch.args || [])],
    recordVideo: { dir, size: { width: size.width * 1.5, height: size.height * 1.5 } },
  })
  const page = await app.firstWindow()
  mark(`${name}:open`)
  await app.evaluate(({ BrowserWindow }, s) => { const w = BrowserWindow.getAllWindows()[0]; if (w) w.setContentSize(s.width, s.height) }, size)
  await app.context().addInitScript(`if (window.top === window && location.origin === ${JSON.stringify(new URL(origin).origin)}) { ${initOf(init)}
${CAP} }`)
  const auth = login ? await login({ page, app, ctx: app.context(), who, WEB, API, LANG, q, api, sleep, until }) : null
  const cap = async (t, w = 0) => { await page.evaluate((x) => window.__cap && window.__cap(x), t).catch(() => {}); if (w) await sleep(w) }
  const close = async () => {
    const v = page.video()
    await app.close()
    if (v) {
      const dst = path.join(REC, `${name}.webm`)
      fs.renameSync(await v.path(), dst)
      fs.rmSync(dir, { recursive: true, force: true })
      console.log('video', dst)
    }
    mark(`${name}:closed`)
  }
  const token = auth && typeof auth === 'object' ? auth.token : undefined
  return { app, page, auth, who, WEB, API, LANG, mark, cap, sleep, until, q, close,
    call: (method, p, body, headers) => api(method, p, body, { token, headers }) }
}

// 녹화를 모두 닫은 뒤 한 번(DB 연결을 닫는다)
export async function done() { if (pool) await pool.end() }
