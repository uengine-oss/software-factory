// EXAMPLE — a shorts demo recorded for real, in mobile mode. Copy this file next to your product's e2e tests
// and replace the STEPS part with your product's flow; the helpers above it are the reusable pattern.
//
//   PRODUCT_URL=https://<YOUR_PROD_URL or a local dev server> REC=rec node example-flow.js
//   # one recording at a time on this machine:
//   "$CLAUDE_PROJECT_DIR/.claude/tools/reclock.sh" run shorts -- node example-flow.js
//
// Output (what compose/render_beats.py reads):
//   rec/<scene>/000001.jpg …   frames of each scene (CDP Page.startScreencast, thinned to one per 0.08 s —
//                              without thinning a long take grows to tens of GB)
//   rec/index.jsonl            {"scene","file","ts"} per frame, {"mark","ts"} per marked moment
//   rec/facts.json             what really happened: checks, timings, answers, and callout boxes
//                              (frame-pixel coordinates of the element the narration reacts to, at that moment)
//
// Mobile mode, in order of preference:
//   1. the screen folds properly at phone width → record in a phone viewport from the start (430×930, scale 2) — this file
//   2. it does not fold → use a tall desktop window (e.g. 1280×1300) and crop the one column where the action happens
//      (render_beats.py "crop"); 3. wide forms/tables that fit neither → show the user how it looks and decide together.
// Rules: run the product for real (no stills), use sample data that belongs to the ad's fictional company, never the
// product repo's own data; type like a person (pressSequentially 35–45 ms); scroll smoothly (requestAnimationFrame);
// crop away e-mail addresses and local paths later if they show up.
'use strict'
const path = require('path')
const fs = require('fs')
// Playwright comes from the project that runs this file (npm i -D playwright in your product repo or a scratch folder).
const { chromium } = require(require.resolve('playwright', { paths: [process.cwd(), __dirname] }))

const URL = process.env.PRODUCT_URL
if (!URL) throw new Error('PRODUCT_URL is not set (the screen to record, e.g. a local dev server of <YOUR_PRODUCT>)')
const REC = path.resolve(process.env.REC || 'rec')
fs.mkdirSync(REC, { recursive: true })
const PHONE = { width: 430, height: 930 }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const t0 = Date.now()
const log = (...a) => console.log(`[${((Date.now() - t0) / 1000).toFixed(1).padStart(7)}]`, ...a)
const facts = { checks: [], times: {}, callouts: {} }
const index = fs.createWriteStream(path.join(REC, 'index.jsonl'), { flags: 'a' })

// ---------------------------------------------------------------- reusable helpers
let cur = null
async function record(page, scene) {          // one folder per scene; starting a new scene stops the previous one
  if (cur) await cur.stop()
  const dir = path.join(REC, scene); fs.mkdirSync(dir, { recursive: true })
  const cdp = await page.context().newCDPSession(page)
  let n = 0, lastTs = 0
  cdp.on('Page.screencastFrame', (f) => {
    cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {})
    if (f.metadata.timestamp - lastTs < 0.08) return
    lastTs = f.metadata.timestamp
    const file = `${String(++n).padStart(6, '0')}.jpg`
    fs.writeFile(path.join(dir, file), Buffer.from(f.data, 'base64'), () => {})
    index.write(JSON.stringify({ scene, file, ts: f.metadata.timestamp }) + '\n')
  })
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 82, everyNthFrame: 1, maxWidth: PHONE.width * 2, maxHeight: PHONE.height * 2 })
  cur = { scene, stop: async () => { await cdp.send('Page.stopScreencast').catch(() => {}); await cdp.detach().catch(() => {}); log(`  rec ${scene}: ${n} frames`); cur = null } }
  await sleep(400)
}
const mark = (name) => index.write(JSON.stringify({ mark: name, ts: Date.now() / 1000 }) + '\n')
async function check(what, ok, detail) {      // a fact the ad will claim — if it is not true, stop recording
  facts.checks.push({ what, ok: !!ok, detail })
  log(`  ${ok ? '✓' : '✘'} ${what}${detail !== undefined ? ' — ' + JSON.stringify(detail).slice(0, 300) : ''}`)
  if (!ok) throw new Error(what)
}
async function say(page, locator, text) {     // typed like a person, then sent
  await locator.click(); await locator.pressSequentially(text, { delay: 42 }); await sleep(600)
  await locator.press('Enter')
}
async function smooth(page, selector, px, ms = 1400) {   // scroll the nearest scrollable ancestor, eased
  await page.evaluate(async ([sel, px, ms]) => {
    let el = document.querySelector(sel)
    while (el && !(el.scrollHeight > el.clientHeight + 8 && /auto|scroll/.test(getComputedStyle(el).overflowY))) el = el.parentElement
    el = el || document.scrollingElement
    const from = el.scrollTop, start = performance.now()
    await new Promise((res) => { const step = (now) => { const t = Math.min(1, (now - start) / ms); el.scrollTop = from + px * (t * t * (3 - 2 * t)); t < 1 ? requestAnimationFrame(step) : res() }; requestAnimationFrame(step) })
  }, [selector, px, ms])
}
async function callout(page, name, locator) {  // where the narration's "oh, look at that" points, in frame pixels
  const b = await locator.boundingBox()
  const k = 2                                  // deviceScaleFactor below
  facts.callouts[name] = b && { ts: Date.now() / 1000, box: [b.x * k, b.y * k, (b.x + b.width) * k, (b.y + b.height) * k] }
}

// ---------------------------------------------------------------- the flow (replace with your product's)
async function main() {
  const browser = await chromium.launch({ headless: false })
  const ctx = await browser.newContext({ viewport: PHONE, deviceScaleFactor: 2, isMobile: true, hasTouch: true, locale: 'ko-KR' })
  const page = await ctx.newPage()
  try {
    await page.goto(URL, { waitUntil: 'networkidle' })
    await record(page, 'A-open')
    await sleep(1500)

    // STEPS — example only: ask the product one question and show the answer with its evidence.
    const input = page.locator('textarea, input[type=text]').last()
    await record(page, 'B-ask')
    mark('ask')
    const tAsk = Date.now()
    await say(page, input, '이번 주 늦어진 주문, 왜 늦어졌어?')
    const answer = page.locator('[data-testid=answer], .answer, .msg-assistant').last()
    await answer.waitFor({ timeout: 5 * 60 * 1000 })
    facts.times.answer = (Date.now() - tAsk) / 1000
    facts.answer = (await answer.innerText()).slice(0, 3000)
    await check('an answer came back', facts.answer.length > 0)
    await callout(page, 'answer', answer)
    await record(page, 'C-answer')
    await smooth(page, '[data-testid=answer], .answer, .msg-assistant', 600, 3200)
    await sleep(800)
  } finally {
    if (cur) await cur.stop()
    fs.writeFileSync(path.join(REC, 'facts.json'), JSON.stringify(facts, null, 1))
    index.end()
    await browser.close().catch(() => {})
  }
}

main().catch((e) => { console.error(e); process.exit(1) })
