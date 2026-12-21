// node dashboard/tools/test-sites.mjs [--shots <directory>]
// Build locally, use only synthetic Sheets rows, never open any outgoing link.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import os from 'node:os'

if (!process.argv.includes('--shots')) process.argv.push('--shots', fs.mkdtempSync(path.join(os.tmpdir(), 'cb-sites-')))
const { SHOTS, ORIGIN, NOW, CS_USER, SALES_USER, stand, csBook0, chromium } = await import('./cs-fakes.mjs')
const tab = '[data-cs-view="sites"]'
const row = '.cs-site-row'
const folder = 'https://drive.google.com/drive/folders/EXAMPLE_FOLDER_001'
const repo = n => 'https://github.com/example-org/lite-site-st-000' + n
const branch = repo(1) + '/tree/maintenance/ST-0001/MC-0000000000000001'
const manual = 'https://drive.google.com/file/d/DEMO_MANUAL/view'
const script = 'https://drive.google.com/file/d/DEMO_SCRIPT/view'
const at = '2026-12-21T09:23:15+09:00'
const hex = n => n.toString(16).padStart(16, '0')
const id = n => 'ST-000' + n
const caseId = n => 'MC-' + hex(n)

function book() {
  const d = csBook0()
  d.고객거울 = [['고객ID','고객명'], ['CU-0101','한빛정밀'], ['CU-0102','해솔물산']]
  d.사이트[0].push('OS','DB 판','반입용 이메일')
  d.사이트[1][2] = '창원 2공장'
  d.사이트[2][2] = '창원 1공장'
  d.사이트[3][2] = '김해 <b>센터</b>'
  for (let n = 4; n <= 7; n++) {
    const copy = d.사이트[3].slice()
    copy[0] = id(n)
    copy[2] = '김해 ' + n + '공장'
    d.사이트.push(copy)
  }
  const folders = [folder.replace('/drive/', '/drive/u/1/') + '?usp=sharing', 'javascript:alert(1)', folder.replace('.com/', '.com.example.invalid/'),
    'https://drive.google.com@example.invalid/drive/folders/WRONG', folder.replace('https:', 'http:'), folder + '/../../other']
  for (let n = 1; n <= 7; n++) {
    const site = d.사이트[n]
    site[3] = 'Lite'
    site[7] = n === 1 ? 'PostgreSQL' : 'MariaDB'
    site[8] = folders[n-1] || ''
    site.push(n === 1 ? 'Ubuntu' : 'Windows', n === 1 ? '16.1' : '11', 'internal@example.invalid')
    const req = {고객명:d.고객거울[n < 3 ? 1 : 2][1], 사이트명:site[2], '반입용 이메일':'internal@example.invalid'}
    const result = {status:'완료', siteId:id(n), customerId:site[1], repoUrl:repo(n)}
    if (n === 2) result.customerId = 'CU-0102'
    if (n === 3) result.repoUrl = repo(3).replace('.com/', '.com.example.invalid/')
    if (n === 4) result.status = '실패'
    if (n === 5) result.repoUrl = repo(1)
    if (n === 6) result.repoUrl += '?redirect=example.invalid'
    if (n === 7) result.customerId = 'CU-invalid'
    d.접수함.push([at,'','2026-12-21',site[2],'','SITE1:' + JSON.stringify(req),'','','CS','원격',
      hex(n + 10),'처리됨','SITE1:' + JSON.stringify(result),''])
  }
  for (const n of [1,2,3]) {
    const req = {caseId:caseId(n), kind:'open', files:[]}
    const result = {caseId:req.caseId, status:'현장대기', logs:[{at,stage:'검증',message:'재현 작업 ' + n}],
      forkUrl:n === 1 ? branch : n === 3 ? repo(2) + '/tree/maintenance/ST-0002/wrong' : 'https://github.com.example.invalid/a/b/tree/test',
      manualUrl:n === 1 ? manual : 'javascript:alert(1)',manualOnly:n === 2, scriptUrl:n <= 2 ? script : 'javascript:alert(1)'}
    d.접수함.push([at,id(n === 3 ? 1 : n),'2026-12-21','연동 확인 ' + n,'','MAINT1:' + JSON.stringify(req),'','','CS','원격',
      hex(n),'처리됨','MAINT1:' + JSON.stringify(result),''])
  }
  return d
}

const browser = await chromium.launch()
const errors = []
async function open(who, width) {
  const ctx = await browser.newContext({viewport:{width,height:880}, serviceWorkers:'block', locale:'ko-KR',
    colorScheme:width < 600 ? 'dark' : 'light'})
  await ctx.route('**/*', r => r.abort())
  const st = await stand(ctx, {who, csBook:book()})
  const p = await ctx.newPage()
  p.on('pageerror', e => errors.push(e.message))
  p.setDefaultTimeout(5000)
  await p.clock.install({time:NOW})
  await p.goto(ORIGIN + '?space=cs')
  await p.locator('.cb-gate .cb-in').click()
  await p.locator('#csBody .kb-col').first().waitFor()
  return {p, st, ctx}
}
async function shot(p, name) {
  await p.evaluate(() => { document.querySelector('#toast').hidden = true })
  assert.equal(await p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth), 0, name)
  await p.screenshot({path:path.join(SHOTS, name+'.png'), animations:'disabled', fullPage:true})
}
function noWrites(st) {
  assert.equal(st.csAppends.length, 0)
  assert.equal(st.factWrites, 0)
  assert.equal(st.driveReqs.length, 0)
}
async function check(width) {
  const {ctx,p,st} = await open(CS_USER, width)
  assert.equal(await p.locator(tab).innerText(), '사이트 목록')
  await p.click(tab)
  const rows = p.locator(row)
  const first = p.locator(row + '[data-site="ST-0001"]')
  await first.waitFor()
  assert.equal(await rows.count(), 7)
  assert.equal(await p.locator('#csCount').innerText(),'7')
  assert.ok(st.csRanges.includes("'고객거울'!A:B"))
  const body = await first.innerText()
  for (const field of ['한빛정밀','창원 2공장','ST-0001','Lite','4.2','운영','Ubuntu','PostgreSQL','16.1'])
    assert.ok(body.includes(field), field)
  assert.doesNotMatch(await p.innerText('#csBody'), /internal@example.invalid|SITE1:|MAINT1:/)
  assert.match(await rows.allTextContents().then(a => a.join(' ')), /김해 <b>센터<\/b>/)
  const links = await rows.locator('a').evaluateAll(nodes => nodes.map(a => [a.href,a.target,a.rel]))
  assert.deepEqual(links.map(([href]) => href).sort(), [folder,repo(1),repo(1) + '/branches',branch,script,manual].sort())
  assert.equal(await first.locator('a').count(),6)
  for (const [,target,rel] of links) {
    assert.equal(target, '_blank')
    assert.match(rel, /\bnoopener\b/)
    assert.match(rel, /\bnoreferrer\b/)
  }
  await p.fill('#csSiteSearch','한빛정밀')
  await shot(p,'sites-' + width)
  await p.fill('#csSiteSearch','')
  await p.selectOption('#csSite',id(2))
  assert.equal(await rows.count(),1)
  assert.equal(await rows.first().getAttribute('data-site'),id(2))
  await p.selectOption('#csSite','')
  await p.fill('#csSiteSearch','한빛정밀')
  assert.equal(await rows.count(),2)
  await p.fill('#csSiteSearch','한빛정밀 창원 2공장')
  assert.equal(await rows.count(),1)
  assert.ok(await first.isVisible())
  await p.fill('#csSiteSearch','st-0002')
  assert.equal(await rows.first().getAttribute('data-site'),id(2))
  await p.fill('#csSiteSearch','검색결과없음')
  assert.equal(await rows.count(),0)
  await p.fill('#csSiteSearch','')
  await p.fill('#csQuery','ubuntu postgresql')
  assert.equal(await rows.count(),1)
  await first.locator('.site-history').click()
  await p.locator('#csBody .mc-head').waitFor()
  assert.equal(await p.inputValue('#csSite'), id(1))
  assert.equal(await p.locator('.mc-card').count(),2)
  assert.deepEqual((await p.locator('.mc-card').evaluateAll(nodes => nodes.map(n => n.dataset.case))).sort(),
                   [caseId(1),caseId(3)])
  await p.click(tab)
  await first.locator('[data-site-case="' + caseId(1) + '"]').click()
  await p.locator('#mcBack').waitFor()
  assert.match(await p.innerText('#mcLog'), /재현 작업 1/)
  assert.doesNotMatch(await p.innerText('#mcLog'), /재현 작업 [23]/)
  await shot(p,'site-log-' + width)
  noWrites(st)
  await ctx.close()
}
try {
  for (const width of [1280,390]) await check(width)
  const {ctx,p,st} = await open(SALES_USER,390)
  assert.equal(await p.locator(tab).isVisible(),false)
  assert.ok(!st.csRanges.some(r => r.includes('고객거울')))
  assert.equal(await p.locator(row).count(),0)
  noWrites(st)
  await ctx.close()
  assert.deepEqual(errors, [])
  console.log('PASS 사이트 목록 · CS 전용 · 검색 · 안전한 링크 · 이력과 작업 로그 · 1280/390', SHOTS)
} finally {
  await browser.close()
}
