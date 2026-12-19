#!/usr/bin/env node
/**
 * 브로셔 렌더 + 검증
 *   node render.mjs <입력.html> <출력.pdf>
 *
 * 넘치는 쪽(내용이 푸터를 침범)과 여유가 큰 쪽(아래가 휑한 쪽)을 함께 보고한다.
 * 넘침이 남아 있으면 종료 코드 1 로 끝난다 — CI 에 걸어 쓸 수 있다.
 */
import { createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'
import { resolve } from 'node:path'

// 스킬 폴더가 아니라 **실행 위치**에서 playwright 를 찾는다
// (프로젝트의 node_modules 를 쓰기 위함)
const req = createRequire(resolve(process.cwd(), 'package.json'))
let chromium
try {
  ;({ chromium } = req('@playwright/test'))
} catch {
  console.error('@playwright/test 를 찾을 수 없습니다. playwright 가 설치된 디렉터리에서 실행하세요.')
  process.exit(2)
}

const [, , inPath, outPath] = process.argv
if (!inPath || !outPath) {
  console.error('usage: node render.mjs <input.html> <output.pdf>')
  process.exit(2)
}
const SRC = resolve(inPath)
const OUT = resolve(outPath)
const MM = 3.7795 // px per mm @96dpi

const browser = await chromium.launch()
const page = await browser.newPage()
const errors = []
page.on('pageerror', (e) => errors.push(String(e).slice(0, 200)))

await page.goto(pathToFileURL(SRC).href, { waitUntil: 'networkidle' })
await page.waitForTimeout(2500)

const report = await page.evaluate((mm) => {
  return [...document.querySelectorAll('.page')].map((el, i) => {
    const foot = el.querySelector('.foot')
    const kids = [...el.children].filter((c) => !c.classList.contains('foot'))
    const bottom = kids.length ? Math.max(...kids.map((c) => c.getBoundingClientRect().bottom)) : 0
    const limit = foot ? foot.getBoundingClientRect().top : el.getBoundingClientRect().bottom
    const d = Math.round((bottom - limit) / mm)
    return { page: i + 1, over: d > 2 ? d : 0, slack: d < 0 ? -d : 0, hasFigure: !!el.querySelector('figure'), isCover: el.classList.contains('cover') }
  })
}, MM)

const over = report.filter((r) => r.over)
// 그림이 있으면 키울 수 있고, 없으면 내용을 보강해야 한다
const loose = report.filter((r) => !r.isCover && (r.hasFigure ? r.slack > 15 : r.slack > 80))

console.log(`쪽수: ${report.length}`)
console.log(over.length ? `넘침: ${JSON.stringify(over.map((r) => ({ p: r.page, mm: r.over })))}` : '넘침: 없음')
if (loose.length) console.log(`여유(보강 필요): ${JSON.stringify(loose.map((r) => ({ p: r.page, mm: r.slack, fig: r.hasFigure })))}`)
if (errors.length) console.log(`페이지 오류: ${errors.length}건 — ${errors[0]}`)

await page.pdf({
  path: OUT,
  format: 'A4',
  printBackground: true,
  margin: { top: 0, right: 0, bottom: 0, left: 0 },
  preferCSSPageSize: true
})
console.log(`생성: ${OUT}`)
await browser.close()
process.exit(over.length ? 1 : 0)
