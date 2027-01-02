// 이 컴퓨터의 Chrome 을 화면 없이 켜서 부린다. 바깥 패키지 대신 Chrome 이 여는 파이프로 명령(DevTools Protocol)을 보낸다.
import { spawn } from 'node:child_process'
import { existsSync, mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

const PLACES = [process.env.CHROME, '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser', 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe']
export const CHROME = PLACES.find((p) => p && existsSync(p))

export async function openChrome() {
  const profile = mkdtempSync(join(tmpdir(), 'muldang-chrome-'))
  const child = spawn(CHROME, ['--headless=new', '--remote-debugging-pipe', '--no-first-run', `--user-data-dir=${profile}`, 'about:blank'], { stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'] })
  const waiting = new Map()
  const listeners = new Set()
  let last = 0
  let rest = ''
  child.stdio[4].setEncoding('utf8').on('data', (text) => {
    const messages = (rest + text).split('\0')
    rest = messages.pop()
    for (const message of messages.map((m) => JSON.parse(m))) {
      if (message.id) { const { done, fail } = waiting.get(message.id); waiting.delete(message.id); message.error ? fail(new Error(message.error.message)) : done(message.result) }
      else for (const hear of listeners) hear(message)
    }
  })
  const call = (method, params = {}, sessionId) => new Promise((done, fail) => {
    waiting.set(++last, { done, fail })
    child.stdio[3].write(JSON.stringify({ id: last, method, params, sessionId }) + '\0')
  })

  /** 빈 창 하나. scripts 는 {주소의 끝: 대신 내줄 스크립트 또는 null(막음)}, delay 는 내주기 전에 기다릴 시간 */
  async function tab({ width, scripts = {}, delay = 0 }) {
    const { browserContextId } = await call('Target.createBrowserContext')
    const { targetId } = await call('Target.createTarget', { url: 'about:blank', browserContextId })
    const { sessionId } = await call('Target.attachToTarget', { targetId, flatten: true })
    const send = (method, params) => call(method, params, sessionId)
    const problems = []
    let loaded = () => {}
    listeners.add(async ({ method, params, sessionId: from }) => {
      if (from !== sessionId) return
      if (method === 'Page.loadEventFired') loaded()
      if (method === 'Runtime.exceptionThrown') problems.push(params.exceptionDetails.exception?.description ?? params.exceptionDetails.text)
      if (method === 'Log.entryAdded' && params.entry.source === 'security') problems.push(params.entry.text)
      if (method === 'Fetch.requestPaused') {
        const code = scripts[Object.keys(scripts).find((end) => params.request.url.endsWith(end))]
        await new Promise((r) => setTimeout(r, delay))
        if (code === null) await send('Fetch.failRequest', { requestId: params.requestId, errorReason: 'BlockedByClient' })
        else await send('Fetch.fulfillRequest', { requestId: params.requestId, responseCode: 200, responseHeaders: [{ name: 'content-type', value: 'text/javascript' }], body: Buffer.from(code).toString('base64') })
      }
    })
    for (const domain of ['Page', 'Runtime', 'Log']) await send(domain + '.enable')
    if (Object.keys(scripts).length) await send('Fetch.enable', { patterns: Object.keys(scripts).map((end) => ({ urlPattern: '*' + end })) })
    await send('Emulation.setDeviceMetricsOverride', { width, height: 900, deviceScaleFactor: 1, mobile: width < 768 })

    const run = async (code) => {
      const { result, exceptionDetails } = await send('Runtime.evaluate', { expression: code, awaitPromise: true, returnByValue: true })
      if (exceptionDetails) throw new Error(exceptionDetails.exception?.description ?? exceptionDetails.text)
      return result.value
    }
    const load = async (act) => { const wait = new Promise((done) => { loaded = done }); await act(); await wait }
    return {
      problems, run, load,
      cookie: (pair, url) => { const [name, value] = pair.split('='); return send('Network.setCookie', { name, value, url, httpOnly: true }) },
      go: (url) => load(() => send('Page.navigate', { url })),
      type: async (selector, text) => { await run(`document.querySelector(${JSON.stringify(selector)}).focus()`); await send('Input.insertText', { text }) },
      enter: async () => { for (const type of ['keyDown', 'keyUp']) await send('Input.dispatchKeyEvent', { type, key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13, text: type === 'keyDown' ? '\r' : undefined }) },
      shot: async () => Buffer.from((await send('Page.captureScreenshot', { captureBeyondViewport: true, clip: { x: 0, y: 0, width, height: await run('document.documentElement.scrollHeight'), scale: 1 } })).data, 'base64'),
    }
  }
  return {
    tab,
    close: async () => {
      const gone = new Promise((done) => child.once('exit', done))
      await call('Browser.close').catch(() => {})
      await gone
      rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 })
    },
  }
}
