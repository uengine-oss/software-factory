// node dashboard/tools/test-maintenance.mjs --shots <local directory>
// Browser test against the built dashboard. All Google endpoints are intercepted.
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import fs from 'node:fs'
import path from 'node:path'
import { pathToFileURL } from 'node:url'
import { SHOTS, ORIGIN, NOW, WIKI, INBOX, CS_USER, SALES_USER, stand, csBook0, chromium } from './cs-fakes.mjs'

const statuses = ['접수', '분석중', '확인필요', '현장대기', '해결', '실패']
const symptoms = ['백업 처리 시간이 길어짐', '새 버전 설치 후 목록 로딩 지연', '조직도 동기화 뒤 영업팀 문서 열기 실패', '시험 환경과 현장의 응답 차이', '검색 결과에 중복 문서 표시', '검증용 환경 정보를 읽지 못함']
const code = n => n.toString(16).padStart(16, '0')
const encode = obj => 'MAINT1:' + JSON.stringify(obj)
const logs = [
  {at:'2026-12-21T09:22:04+09:00',stage:'분석',message:'조직도 동기화 이력을 확인했습니다.'},
  {at:'2026-12-21T09:22:21+09:00',stage:'환경',message:'테스트용 데이터베이스를 준비했습니다.'},
  {at:'2026-12-21T09:22:48+09:00',stage:'컨테이너',message:'웹 프런트 컨테이너 실행 중'}
]
const example = (id, status) => ({
  logs: [...logs, {at:'2026-12-21T09:23:15+09:00',stage:'구현',message:'부서 코드 변경 시 권한을 다시 확인하도록 수정했습니다.'}],
  caseId: id, status, summary: '부서 코드 변경 전후 권한 매핑을 비교합니다.', evidence: '이전 방문 기록과 시험용 조직도 연동 계약',
  question: '동기화 뒤 부서 코드도 바뀌었나요?', simulation: '기본 설정에서 정상, 부서 코드 변경 시 재현', gap: '현장의 연동 주기를 추가로 확인해야 합니다.',
  forkUrl: 'https://github.com/example/project/tree/maintenance/test',
  draft: '검토 대기 · 발송 전', draftUrl: 'https://drive.google.com/file/d/DEMO_DRAFT/view', scriptUrl: 'https://drive.google.com/file/d/DEMO_SCRIPT/view',
  supportId: 'SP-0003', defect: true, defectTitle: '조직도 갱신 후 권한 매핑 재검증', defectBody: '부서 코드 변경을 가상 데이터로 재현합니다.',
  reusable: true, wikiPreview: '조직도 변경 전후 권한 매핑 비교 방법', answer: '변경 전후 부서 코드를 대조해 주세요.'
})
function book() {
  const d = csBook0()
  d.고객거울 = [['고객ID','고객명'], ['CU-0101','한빛정밀']]
  d.사이트[1][2] = '창원 2공장'
  d.사이트[2][2] = '창원 1공장'
  d.사이트[3][2] = '김해 1공장'
  statuses.forEach((status, i) => {
    const caseId = 'MC-' + code(i + 1)
    d.접수함.push(['2026-12-21T09:2' + i + ':00+09:00', 'ST-000' + (1 + i % 3), '2026-12-21', symptoms[i], '', encode({caseId, kind: 'open', files: []}), '', '', '현장', '원격', code(i + 1),
      i ? (i === 1 ? '처리중' : '처리됨') : '', i ? encode(i === 2 ? example(caseId, status) : {caseId, status, logs: i === 1 ? logs : []}) : '', ''])
  })
  return d
}
// Stand-alone, offline fixture. No OAuth config, no real sheet IDs or uploads.
function offlineDemo(data) {
  const who = { email: 'demo@example.invalid', name: '체험 담당자' }
  const events = [], customerIds = new Map()
  window.CB_SOURCE = {
    me: () => who, access: async () => ({write:true}),
    read: async () => ({change:[], events, roles:[[who.email, who.name, true, false, false, false, true]]}),
    send: async ev => {
      if (ev.kind !== 'propose' || !ev.text.includes('[maintenance-case]') && !ev.text.includes('[site-registration]')) throw new Error('로컬 체험판은 전송할 수 없습니다.')
      events.push([new Date().toISOString(),who.email,ev.key,ev.kind,ev.text])
      if (ev.text.includes('[site-registration]')) {
        const row = data.intake.find(r => r[10] === ev.text.split(' ').at(-1))
        const site = JSON.parse(row[5].slice(6)), siteId = 'ST-' + String(data.sites.length).padStart(4,'0')
        const name = site.고객명?.trim().normalize().toLowerCase()
        if (name && !customerIds.has(name)) customerIds.set(name, 'CU-' + String(1000 + customerIds.size).padStart(4,'0'))
        const customerId = site.고객ID || customerIds.get(name)
        data.sites.push([siteId,customerId,site.사이트명,'Lite',site['설치 판'],'','','','','','','운영'])
        row[11] = '처리됨'
        row[12] = 'SITE1:' + JSON.stringify({siteId,customerId,status:'완료',message:'로컬 실습용 사이트입니다. 실제 저장소는 만들지 않습니다.'})
      }
    },
    cs: {
      enabled: true, wikiEnabled: false,
      read: async () => ({...data, settings:[['폴러 마지막 시각',new Date().toISOString()]]}),
      append: async (tab, row) => {
        if (tab !== '접수함') throw new Error('유지보수 접수만 체험할 수 있습니다.')
        data.intake.push(row.slice())
      },
      maintenanceUpload: async (_, files) => files.map(f => ({id:'',name:f.name,mime:f.type}))
    }
  }
  const timer = setInterval(() => {
    const button = document.querySelector('[data-cs-view="maintenance"]')
    if (!button) return
    clearInterval(timer)
    window.__cb.space('cs')
    button.click()
  }, 40)
}
function writeDemo() {
  const d = book(), intake = d.접수함.filter((r,i) => i === 0 || r[5].startsWith('MAINT1:'))
  const row = intake[3]
  row[12] = encode({...example('MC-' + code(3), '확인필요'),scriptUrl:'',draftUrl:'',forkUrl:''})
  const data = {sites:d.사이트, customers:d.고객거울, support:[d.지원이력[0], d.지원이력[3]], intake, questions:[]}
  const src = name => fs.readFileSync(new URL('../' + name, import.meta.url), 'utf8')
  const inline = code => '<script>' + code.replaceAll('</script','<\\/script') + '</script>'
  const html = src('index.html')
    .replace('<head>', `<head><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; media-src blob:; form-action 'none'">`)
    .replace('<body>', '<body><div style="text-align:center;padding:8px;background:#14453b;color:white">로컬 체험 · 가상 데이터만 사용하세요. 외부 전송 없이 새로고침하면 초기화합니다.</div>')
    .replace('<!--CB:SOURCE-->', () => inline('(' + offlineDemo.toString() + ')(' + JSON.stringify(data) + ')'))
    .replace('<script src="app.js"></script>', () => inline(src('app.js')))
  const file = path.join(SHOTS, 'demo.html')
  fs.writeFileSync(file, html)
  return pathToFileURL(file).href
}
function checkNotice(row, csRow) {
  const id = JSON.parse(csRow[5].slice(7)).caseId
  assert.match(csRow[10], /^[0-9a-f]{16}$/)
  assert.deepEqual(row.slice(1), [CS_USER.email, 'auto', 'propose', 'review=none\n\n[maintenance-case] ' + id + ' ' + csRow[10]])
}
const browser = await chromium.launch()
const problems = []
async function fixture(opt = {}, width = 1380) {
  const ctx = await browser.newContext({ viewport: { width, height: width < 600 ? 844 : 910 }, locale: 'ko-KR', serviceWorkers: 'block' })
  await ctx.route('**/*', r => r.abort())
  const st = await stand(ctx, { csBook: book(), forward:true, ...opt })
  const p = await ctx.newPage()
  p.setDefaultTimeout(4500)
  p.on('pageerror', e => problems.push(e.message))
  await p.clock.install({ time: NOW })
  await p.goto(ORIGIN + '?space=cs')
  await p.locator('.cb-gate .cb-in').click()
  await p.locator('[data-cs-view="maintenance"]').click()
  await p.locator('#csBody .mc-head, .cs-deny').first().waitFor()
  return { ctx, st, p }
}
async function shot(p, name) {
  await p.evaluate(() => { document.querySelector('#toast').hidden = true })
  assert.equal(await p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth), 0, name)
  await p.screenshot({ path:path.join(SHOTS, name + '.png'), fullPage: !['intake-mobile','customer-pick-mobile','progress-feedback'].includes(name) && !name.startsWith('site-add-'), animations: 'disabled' })
}
async function testLookup() {
  const {p, st, ctx} = await fixture({roles},390)
  assert.ok(st.csRanges.includes("'고객거울'!A:B"))
  const cards = p.locator('.mc-card')
  await p.fill('#csSiteSearch','한빛정밀')
  assert.equal(await cards.count(), 4)
  assert.equal(await p.locator('#csSite option').count(),3)
  await p.fill('#csSiteSearch','한빛정밀 창원 2공장')
  assert.equal(await cards.count(), 2)
  assert.deepEqual(await p.locator('#csSite option').allTextContents(), ['검색 결과 1곳','한빛정밀 · 창원 2공장 · ST-0001'])
  assert.match(await cards.first().innerText(), /한빛정밀 · 창원 2공장/)
  await shot(p,'customer-filter-mobile')
  await p.fill('#csSiteSearch','')
  await p.fill('#csQuery','김해')
  assert.equal(await cards.count(), 2)
  await p.fill('#csQuery','')
  await p.click('#mcOpen')
  await p.fill('#mcSiteSearch','창원')
  assert.equal(await p.locator('#mcSite option').count(),3)
  await p.fill('#mcSiteSearch','한빛정밀 2공장')
  assert.equal(await p.locator('#mcSite option').count(),2)
  await p.selectOption('#mcSite','ST-0001')
  await shot(p,'customer-pick-mobile')
  await p.fill('#mcSiteSearch','없는 사업장')
  assert.equal(await p.inputValue('#mcSite'),'')
  assert.equal(await p.locator('#mcSite option').count(),1)
  await p.click('#newDrawer header .close')
  await p.setViewportSize({width:1380,height:900})
  await p.click('[data-cs-view="list"]')
  await p.fill('#csSiteSearch','한빛정밀')
  assert.equal(await p.locator('.cs-card').count(),3)
  assert.match(await p.innerText('.cs-list'),/한빛정밀 · 창원/)
  assert.doesNotMatch(await p.innerText('.cs-list'),/김해/)
  await shot(p,'customer-list-pc')
  await p.fill('#csSiteSearch','')
  await p.click('[data-cs-view="maintenance"]')
  await p.click('[data-case="MC-0000000000000003"]')
  assert.match(await p.innerText('#csBody'), /김해 1공장/)
  const row = st.cs.접수함.find(r => r[10] === code(3))
  const reply = JSON.parse(row[12].slice(7))
  reply.defectBody = '한빛정밀 비공개 정보'
  row[12] = encode(reply)
  await p.click('#csRefresh')
  await p.waitForFunction(() => !window.__cb.cs.state.loading)
  await p.click('#mcDefect')
  assert.ok(await p.isHidden('#newDrawer'))
  assert.match(await p.innerText('#csMsg'),/고객 정보/)
  await p.click('[data-space="changes"]')
  assert.doesNotMatch(await p.innerText('body'),/한빛정밀|창원 2공장/)
  assert.doesNotMatch(await p.evaluate(() => JSON.stringify(localStorage)),/한빛정밀|창원 2공장/)
  assert.equal(st.factWrites,0)
  await ctx.close()
  const fallback = await fixture({noMirror:true})
  assert.match(await fallback.p.locator('.mc-card').first().innerText(), /창원 2공장/)
  assert.doesNotMatch(await fallback.p.innerText('#csBody'),/한빛정밀/)
  await fallback.ctx.close()
  console.log('PASS named CS sites, search, optional mirror and customer isolation')
}
async function testProgress() {
  const { p, st, ctx } = await fixture()
  const id = 'MC-' + code(2)
  const card = p.locator('[data-case="' + id + '"]')
  await p.click('[data-case="MC-' + code(1) + '"]')
  await p.click('#mc-feedback')
  assert.ok(await p.isEnabled('#mcStop'))
  await p.click('#newDrawer header .close')
  await p.click('#mcBack')
  assert.match(await card.innerText(), /컨테이너/)
  await card.click()
  const log = p.locator('#mcLog')
  const row = st.cs.접수함.find(r => r[10] === code(2))
  const reply = JSON.parse(row[12].slice(7))
  const entry = (n, stage, message) => ({at:'2026-12-21T09:23:' + String(n).padStart(2, '0') + '+09:00',stage,message})
  reply.logs = Array.from({length:31}, (_,n) => entry(n,'구현','시험 자료 확인 ' + n))
  reply.logs[30] = entry(30,'구현','<em>권한 매핑 수정</em>')
  row[12] = encode(reply)
  await p.clock.fastForward(15000)
  await log.getByText('<em>권한 매핑 수정</em>').waitFor()
  assert.equal(await log.locator('em').count(),0)
  assert.equal(await log.locator('li').count(),30)
  await log.evaluate(n => { n.scrollTop = 32; n.focus() })
  reply.logs.push(entry(31,'시험','테스트 실행'))
  row[12] = encode(reply)
  await p.clock.fastForward(15000)
  await log.getByText('테스트 실행').waitFor()
  assert.equal(await log.evaluate(n => n.scrollTop),32)
  assert.equal(await p.evaluate(() => document.activeElement.id),'mcLog')
  await p.click('#mc-feedback')
  await p.fill('#mcText','상세 재현 조건 변경')
  await p.check('#mcConsent')
  await p.click('#nrSend')
  await p.waitForSelector('#newDrawer',{state:'hidden'})
  const feedback = st.cs.접수함.at(-1)
  assert.equal(JSON.parse(feedback[5].slice(7)).kind,'feedback')
  checkNotice(st.fact['받은 사건'].at(-1),feedback)
  feedback[11] = '처리됨'
  feedback[12] = encode({caseId:id,status:'해결',summary:'덮어쓰면 안 되는 의견'})
  await p.clock.fastForward(15000)
  assert.match(await p.innerText('#csBody'),/분석중/)
  assert.doesNotMatch(await p.innerText('#csBody'),/덮어쓰면 안 되는 의견/)
  await log.getByText('테스트 실행').waitFor()
  await p.click('#mc-feedback')
  await shot(p,'progress-feedback')
  await p.click('#mcStop')
  await p.waitForSelector('#newDrawer',{state:'hidden'})
  const stop = st.cs.접수함.at(-1)
  assert.equal(JSON.parse(stop[5].slice(7)).kind,'stop')
  assert.equal(stop[3],'작업 중지 요청')
  checkNotice(st.fact['받은 사건'].at(-1),stop)
  assert.match(await p.innerText('#csBody'),/작업자 확인 대기/)
  assert.doesNotMatch(await p.innerText('#csBody'),/중지됨/)
  await p.click('#mcBack')
  assert.match(await card.innerText(),/중지 요청/)
  await card.click()
  stop[11] = '처리됨'
  stop[12] = encode({caseId:id,status:'중지됨',logs:[entry(32,'중지','실행 종료 확인')]})
  await p.clock.fastForward(15000)
  await log.getByText('실행 종료 확인').waitFor()
  assert.equal(await log.locator('li').count(),31)
  await p.click('#mc-retry')
  await p.check('#mcConsent')
  await p.click('#nrSend')
  await p.waitForSelector('#newDrawer',{state:'hidden'})
  assert.equal(JSON.parse(st.csAppends.at(-1).row[5].slice(7)).kind,'retry')
  assert.equal(await log.locator('li').count(),31)
  await ctx.close()
  console.log('PASS 15s progress, scroll, early feedback, pending and confirmed stop, resume')
}
async function testSites() {
  const csBook = book()
  csBook.사이트.length = csBook.접수함.length = csBook.지원이력.length = 1
  const {p, st, ctx} = await fixture({csBook}, 390)
  const customerId = 'CU-0001'
  const req = {고객명:'가상정밀', 사이트명:'가상 작업장', '설치 판':'2.3', OS:'Ubuntu',
    'DB 종류·확장':'PostgreSQL', 'DB 판':'16', '반입용 이메일':'contact@example.invalid'}
  const fillSite = async () => {
    for (const [field, value] of Object.entries(req)) await p.fill('#siteForm [name="' + field + '"]', value)
  }
  const click = selector => p.click(selector)
  await click('#mcOpen')
  await p.fill('#mcText','입력 유지')
  await click('#mcSiteAdd')
  await p.keyboard.press('Escape')
  await p.waitForSelector('#siteDialog',{state:'hidden'})
  assert.equal(await p.inputValue('#mcText'),'입력 유지')
  await click('#mcSiteAdd')
  assert.equal(await p.locator('#siteForm [name="고객ID"]').count(), 0)
  assert.ok(await p.locator('#siteCustomer').evaluate(n => n.required && n.name === '고객명'))
  await p.fill('#siteName',req.사이트명)
  await p.fill('#siteCustomer','    ')
  await click('#siteSubmit')
  assert.equal(st.csAppends.length, 0)
  assert.match(await p.innerText('#siteMsg'),/고객명/)
  await fillSite()
  assert.ok(await p.isHidden('#siteMsg'))
  await shot(p, 'site-add-mobile')
  st.lostCsReply = true
  await click('#siteSubmit')
  await p.waitForFunction(() => document.querySelector('#siteMsg').textContent.includes('저장 결과'))
  assert.equal(st.factWrites, 0)
  st.lostCsReply = false
  st.factoryDeny = true
  await click('#siteSubmit')
  await p.waitForSelector('#siteDialog',{state:'hidden'})
  assert.match(await p.innerText('#nrMsg'), /편집 권한/)
  assert.equal(st.csAppends.length, 1)
  const first = st.csAppends[0].row
  assert.equal(st.csAppends[0].raw, "'접수함'!A:K")
  assert.match(first[10],/^[a-f0-9]{16}$/)
  assert.deepEqual(first.slice(1,10), ['', first[0].slice(0,10), req.사이트명, '', 'SITE1:' + JSON.stringify(req), '', '', CS_USER.name, '원격'])
  const checkSent = fp => assert.deepEqual(st.fact['받은 사건'].at(-1).slice(1),
    [CS_USER.email,'auto','propose','review=none\n\n[site-registration] ' + fp])
  st.factoryDeny = false
  st.lostReply = true
  const status = p.locator('#mcSiteStatus')
  const action = name => status.getByRole('button',{name}).click()
  await action('사이트 공장 접수 재시도')
  await p.waitForFunction(() => document.querySelector('#nrMsg').textContent.includes('확인하지 못했습니다'))
  st.lostReply = false
  await action('사이트 공장 접수 재시도')
  await status.getByRole('button',{name:'사이트 공장 접수 재시도'}).waitFor({state:'hidden'})
  assert.equal(st.factWrites, 2)
  checkSent(first[10])
  await click('#mcSiteAdd')
  await fillSite()
  await click('#siteSubmit')
  await p.waitForFunction(() => document.querySelector('#siteMsg').textContent.includes('이미 등록'))
  await click('#siteCancel')
  assert.equal(st.csAppends.length, 1)

  const reserved = ['ST-0001', customerId, req.사이트명, 'Lite', '2.3','','','','','','','구축중']
  st.cs.사이트.push(reserved)
  const update = async (state, result) => {
    const row = st.cs.접수함.at(-1)
    row[11] = state; row[12] = 'SITE1:' + JSON.stringify({customerId,...result})
    await action('등록 상태 새로 읽기')
    await status.getByText(result.message,{exact:true}).waitFor()
  }
  await update('처리중',{status:'생성중',siteId:'ST-0001',message:'원본 확인 중'})
  assert.equal(await p.locator('#mcSite option').count(),1)
  await update('검토필요',{status:'실패',siteId:'ST-0001',message:'저장소 생성 재시도 필요'})
  assert.equal(await p.locator('#mcSite option').count(),1)
  await action('사이트 등록 재시도')
  assert.ok(await p.locator('#siteName').evaluate(n => n.readOnly))
  assert.ok(await p.locator('#siteCustomer').evaluate(n => n.readOnly))
  await click('#siteSubmit')
  await p.waitForSelector('#siteDialog',{state:'hidden'})
  const retry = st.csAppends.at(-1).row
  assert.notEqual(first[10],retry[10])
  assert.equal(first[5],retry[5])
  checkSent(retry[10])
  reserved[11] = '운영'
  const repoUrl = 'https://github.com/example-org/lite-site-st-0001'
  await update('처리됨',{status:'완료',siteId:'ST-0001',message:'등록 완료',repoUrl})
  assert.match(await status.innerText(), /고객 ID · CU-0001/)
  assert.match(await status.innerText(), /가상정밀 · 가상 작업장/)
  assert.match(await p.locator('#mcSite option:checked').innerText(), /가상정밀 · 가상 작업장 · ST-0001/)
  await p.fill('#mcSiteSearch','가상정밀')
  assert.equal(await p.locator('#mcSite option').count(),2)
  await p.selectOption('#mcSite','ST-0001')
  assert.equal(await p.inputValue('#mcSite'),'ST-0001')
  assert.equal(await p.inputValue('#mcText'),'입력 유지')
  assert.equal(await status.locator('a').getAttribute('href'),repoUrl)
  assert.doesNotMatch(await p.evaluate(() => JSON.stringify(localStorage)),/가상정밀|가상 작업장|contact@example.invalid/)
  await click('#newDrawer header .close')
  await p.setViewportSize({width:1380,height:900})
  await shot(p,'site-ready-pc')
  await click('[data-cs-view="board"]')
  assert.doesNotMatch(await p.innerText('#csBody'),/SITE1:|contact@example.invalid/)
  await click('#csSiteAdd')
  await fillSite()
  await p.fill('#siteName','별도 현장')
  await shot(p,'site-add-pc')
  await click('#siteSubmit')
  await p.waitForSelector('#siteDialog',{state:'hidden'})
  assert.equal(st.csAppends.length,3)
  checkSent(st.csAppends.at(-1).row[10])
  const rejected = st.cs.접수함.at(-1)
  rejected[11] = '거절'
  rejected[12] = 'SITE1:' + JSON.stringify({status:'실패',message:'고객명을 확인하세요.'})
  await click('#csRefresh')
  await p.getByRole('button',{name:'새로 입력'}).click()
  assert.equal(await p.inputValue('#siteCustomer'),'')
  assert.equal(await p.inputValue('#siteName'),'')
  await click('#siteCancel')
  const old = {고객ID:'CU-0042', 사이트명:'이전 접수', '설치 판':'3', OS:'', 'DB 종류·확장':'', 'DB 판':'', '반입용 이메일':''}
  const legacy = first.slice()
  legacy[3] = old.사이트명
  legacy[5] = 'SITE1:' + JSON.stringify(old)
  legacy[10] = '1234567812345678'
  legacy[11] = '검토필요'
  legacy[12] = 'SITE1:' + JSON.stringify({status:'실패',siteId:'ST-0042',message:'이전 자료'})
  st.cs.접수함.push(legacy)
  await click('#csRefresh')
  const oldStatus = p.locator('[data-registration="1234567812345678"]')
  await oldStatus.waitFor()
  assert.match(await oldStatus.innerText(), /CU-0042/)
  await oldStatus.getByRole('button',{name:'사이트 등록 재시도'}).click()
  assert.equal(await p.innerText('#siteLegacyId'),'CU-0042')
  assert.ok(await p.isHidden('#siteCustomer'))
  await click('#siteSubmit')
  await p.waitForSelector('#siteDialog',{state:'hidden'})
  const repeated = st.csAppends.at(-1).row
  assert.deepEqual(JSON.parse(repeated[5].slice(6)),old)
  checkSent(repeated[10])
  assert.notEqual(repeated[10],legacy[10])
  await ctx.close()
  console.log('PASS name-only registration, automatic ID display, private name, legacy ID retry')
  console.log('PASS site registration, CS-only input, private repository, deduplication, retry, empty and reserved sites')
}
const roles = [[CS_USER.email, CS_USER.name, true, false, false, false, true]]
const media = { name: 'demo.mp4', mimeType: 'video/mp4', buffer: Buffer.from('mock') }
try {
  await testLookup()
  await testProgress()
  await testSites()
  const demo = await browser.newPage()
  await demo.route(/^https?:/, r => { problems.push('external request'); return r.abort() })
  demo.on('pageerror', e => { problems.push(e.message); console.log(e.message) })
  demo.setDefaultTimeout(5000)
  await demo.goto(writeDemo())
  await demo.waitForSelector('.mc-card')
  await demo.click('#mcOpen')
  await demo.click('#mcSiteAdd')
  await demo.fill('#siteCustomer','가상정밀')
  await demo.fill('#siteName','오프라인 예시')
  await demo.click('#siteSubmit')
  await demo.waitForSelector('#siteDialog',{state:'hidden'})
  await demo.getByRole('button',{name:'등록 상태 새로 읽기'}).click()
  await demo.waitForFunction(() => document.querySelector('#mcSite').value === 'ST-0004')
  assert.match(await demo.innerText('#mcSiteStatus'), /CU-1000/)
  await demo.fill('#mcText','화면이 늦게 열립니다.')
  await demo.check('#mcConsent')
  await demo.click('#nrSend')
  await demo.waitForSelector('#mcBack')
  assert.match(await demo.innerText('#csBody'), /화면이 늦게/)
  await demo.close()
  console.log('PASS offline demo', SHOTS)
  const { p, st, ctx } = await fixture({ roles })
  assert.equal(await p.locator('.mc-card').count(), 6)
  assert.match(await p.locator('#csBody').innerText(),/한빛정밀 · 창원/)
  await shot(p, 'board-pc')
  await p.selectOption('#csSite','ST-0003')
  assert.equal(await p.locator('.mc-card').count(), 2)
  await p.fill('#csQuery','영업팀')
  await p.locator('.mc-card').click()
  await p.locator('#mcBack').waitFor()
  assert.match(await p.locator('#csBody').innerText(), /SP-0003/)
  assert.equal(await p.locator('#csBody a').count(),3)
  assert.equal(await p.getByRole('link',{name:'작업 브랜치 열기'}).getAttribute('href'), example().forkUrl)
  await shot(p, 'detail-pc')
  p.on('dialog', d => d.accept())
  await p.click('#mcDefect')
  assert.match(await p.inputValue('#nrText'), /가상 데이터/)
  assert.doesNotMatch(await p.inputValue('#nrText'), /영업팀|ST-0003|drive.google|MC-/)
  await p.fill('#nrText', '일반 요청 초안')
  await p.check('#mcToggle')
  await p.selectOption('#mcSite', 'ST-0001')
  await p.fill('#mcText', '현장 정보 전용')
  await p.check('#mcConsent')
  await p.setInputFiles('#mcFiles', {...media,name:'other.txt'})
  await p.click('#nrSend')
  assert.match(await p.innerText('#nrMsg'),/허용된/)
  assert.equal(st.csAppends.length,0)
  assert.doesNotMatch(await p.evaluate(() => JSON.stringify(localStorage)),/현장 정보 전용/)
  const minutes = {name:'회의록.md',mimeType:'text/plain',buffer:Buffer.from('# 가상 회의록\n' + '테스트 자료입니다.\n'.repeat(5000))}
  const plain = {name:'후속.TXT',mimeType:'text/plain',buffer:Buffer.from('\ufeff가상 후속 회의록')}
  for (const [buffer, expected] of [[Buffer.from([0xff]), /UTF-8/], [Buffer.from('a\0b'), /본문/],
    [Buffer.alloc(1024*1024+1,65), /1 MiB/], [Buffer.from('  '), /본문/]]) {
    await p.setInputFiles('#mcFiles', [media, {...minutes, buffer}])
    await p.click('#nrSend')
    await p.locator('#nrMsg').filter({hasText:expected}).waitFor()
    assert.equal(st.csAppends.length,0)
    assert.equal(st.driveReqs.length,0)
  }
  await p.setInputFiles('#mcFiles', media)
  const folders = [], files = []
  await ctx.route(/^https:\/\/www\.googleapis\.com\/(upload\/)?drive\/v3\/files/, async r => {
    const req = r.request(), url = new URL(req.url()), q = url.searchParams.get('q')
    const headers = {'access-control-allow-origin':'*','access-control-expose-headers':'Location,Range'}
    if (q) {
      if (q.includes("name = '_inbox'")) { assert.ok(q.includes(WIKI)); return r.fulfill({headers,json:{files:[{id:INBOX}]}}) }
      return r.fulfill({headers,json:{files:[]}})
    }
    if (req.method() === 'PUT') {
      const doc = [minutes,plain].find(f => f.name === files.at(-1).name)
      assert.deepEqual(req.postDataBuffer(), doc?.buffer || media.buffer)
      return r.fulfill({headers,json:{id:doc ? 'DOC_' + files.length : 'FAKE_FILE'}})
    }
    const data = req.postDataJSON()
    if (url.pathname.startsWith('/upload/')) {
      files.push(data)
      return r.fulfill({headers:{...headers,Location:'https://www.googleapis.com/upload/drive/v3/files?upload_id=demo'},body:''})
    }
    folders.push(data)
    return r.fulfill({headers,json:{id:'FOLDER_' + folders.length}})
  })
  await p.evaluate(() => { window.__driveMode = 'denied' })
  await p.click('#nrSend')
  await p.waitForFunction(() => document.querySelector('#nrMsg').textContent.includes('첨부를 올리지'))
  assert.equal(st.csAppends.length, 0)
  await p.evaluate(() => { window.__driveMode = '' })
  await p.click('#nrSend')
  await p.waitForSelector('#newDrawer',{state:'hidden'})
  assert.equal(st.csAppends.length,1)
  const open = st.csAppends[0].row
  assert.equal(st.csAppends[0].raw, "'접수함'!A:K")
  assert.equal(open[9], '원격')
  assert.equal(open.length,11); assert.equal(open[3], '현장 정보 전용')
  const payload = JSON.parse(open[5].slice(7))
  assert.match(payload.caseId,/^MC-[a-f0-9]{16}$/); assert.match(open[10],/^[a-f0-9]{16}$/)
  assert.deepEqual(payload.files,[{id:'FAKE_FILE',name:'demo.mp4',mime:'video/mp4'}])
  assert.deepEqual(folders.map(f=>[f.name, f.parents[0]]),[['maintenance',INBOX],[payload.caseId,'FOLDER_1']])
  assert.equal(files[0].parents[0],'FOLDER_2')
  await p.click('#newReqBtn')
  assert.equal(await p.inputValue('#nrText'),'일반 요청 초안')
  await p.click('#newDrawer header .close')
  for (const kind of ['question','field','retry']) {
    await p.click('#mc-' + kind)
    if (kind !== 'field') await p.fill('#mcText','추가 기록 ' + kind)
    await p.check('#mcConsent')
    if (kind === 'field') await p.setInputFiles('#mcFiles',[{...media,name:'audio.wav',mimeType:'audio/wav'},minutes,plain])
    await p.click('#nrSend')
    await p.waitForSelector('#newDrawer',{state:'hidden'})
    const ev = JSON.parse(st.csAppends.at(-1).row[5].slice(7))
    assert.equal(ev.kind,kind); assert.equal(ev.caseId,payload.caseId)
    if (kind === 'field') {
      assert.equal(ev.files[0].mime,'audio/wav')
      assert.deepEqual(ev.files.slice(1), [minutes,plain].map((doc,i) => ({
        id:'DOC_' + (3+i), name:doc.name, mime:i ? 'text/plain' : 'text/markdown',
        size:doc.buffer.length, sha256:createHash('sha256').update(doc.buffer).digest('hex')
      })))
      assert.doesNotMatch(JSON.stringify(st.csAppends), /테스트 자료입니다|가상 후속 회의록/)
      assert.equal(st.csAppends.at(-1).row[3],'')
    }
  }
  assert.equal(new Set(st.csAppends.map(e=>e.row[10])).size,4)
  await p.click('#mcBack')
  await p.click('[data-case="MC-0000000000000003"]')
  await p.click('#mcPromote')
  await p.locator('#mcPromote').waitFor({state:'hidden'})
  assert.equal(JSON.parse(st.csAppends.at(-1).row[5].slice(7)).kind, 'promote')
  await p.click('#mcBack')
  await p.click('#mcOpen')
  await p.selectOption('#mcSite','ST-0002')
  await p.check('#mcConsent')
  assert.ok(await p.isDisabled('#nrSend'))
  await p.setInputFiles('#mcFiles', minutes)
  st.writeDeny = true
  await p.click('#nrSend')
  await p.waitForFunction(() => document.querySelector('#nrMsg').textContent.includes('쓸 권한이 없습니다'))
  const rejected = st.csAppends.at(-1).row
  assert.equal(rejected[3],'')
  const docRefs = JSON.parse(rejected[5].slice(7)).files
  assert.equal(docRefs.length, 1)
  assert.equal(docRefs[0].sha256, createHash('sha256').update(minutes.buffer).digest('hex'))
  assert.match(rejected[10], /^[a-f0-9]{16}$/)
  st.writeDeny = false
  await p.click('#nrSend')
  await p.waitForSelector('#newDrawer',{state:'hidden'})
  assert.deepEqual(st.csAppends.at(-1).row,rejected)
  assert.match(await p.innerText('#csBody'),/첨부로 접수/)
  assert.equal(st.factWrites, 6)
  const sent = st.fact['받은 사건'].slice(-6)
  const successful = st.cs.접수함.slice(-6)
  sent.forEach((r,i) => checkNotice(r, successful[i]))
  await p.click('[data-cs-view="board"]')
  assert.doesNotMatch(await p.innerText('#csBody'),/MAINT1:|현장 정보 전용/)
  await ctx.close()
  console.log('PASS board, privacy, Drive, append, follow-up, promotion')
  const mobile = await fixture({},390)
  await shot(mobile.p,'board-mobile')
  await mobile.p.click('[data-case="MC-0000000000000003"]')
  await shot(mobile.p,'detail-mobile')
  assert.equal(await mobile.p.locator('#mcDefect').count(),0)
  await mobile.p.click('#newReqBtn')
  assert.ok(await mobile.p.isChecked('#mcToggle'))
  await mobile.p.selectOption('#mcSite','ST-0003')
  await mobile.p.fill('#mcText',symptoms[2])
  await mobile.p.setInputFiles('#mcFiles',media)
  await shot(mobile.p,'intake-mobile')
  // A CS-only user may forward opaque references without having a general PO role.
  mobile.st.factoryDeny = true
  await mobile.p.setInputFiles('#mcFiles', [])
  await mobile.p.check('#mcConsent')
  await mobile.p.click('#nrSend')
  await mobile.p.waitForSelector('#newDrawer', {state:'hidden'})
  assert.match(await mobile.p.innerText('#csMsg'), /받은 사건.*편집 권한/)
  assert.equal(mobile.st.factWrites, 1)
  mobile.st.factoryDeny = false
  const forward = mobile.p.locator('button[id^="mcForward-"]')
  await forward.click()
  await forward.waitFor({state:'hidden'})
  assert.equal(mobile.st.csAppends.length, 1)
  assert.equal(mobile.st.factWrites, 2)
  checkNotice(mobile.st.fact['받은 사건'].at(-1), mobile.st.csAppends[0].row)
  // A timed-out response may already have been persisted by either sheet.
  mobile.st.lostReply = mobile.st.lostCsReply = true
  await mobile.p.click('#mc-question')
  await mobile.p.fill('#mcText','현장 고객 질문')
  await mobile.p.check('#mcConsent')
  await mobile.p.click('#nrSend')
  await mobile.p.waitForFunction(() => document.querySelector('#nrMsg').textContent.includes('같은 접수 번호'))
  assert.equal(mobile.st.factWrites, 2)
  await mobile.p.click('#nrSend')
  await mobile.p.waitForSelector('#newDrawer', {state:'hidden'})
  assert.match(await mobile.p.innerText('#csMsg'), /확인하지 못했습니다/)
  await forward.click()
  await forward.waitFor({state:'hidden'})
  assert.equal(mobile.st.csAppends.length, 2)
  assert.equal(mobile.st.factWrites, 3)
  checkNotice(mobile.st.fact['받은 사건'].at(-1), mobile.st.csAppends[1].row)
  console.log('PASS CS-only forwarding, denied writes, lost responses and idempotent retry')
  await mobile.ctx.close()
  const sales = await fixture({who:SALES_USER})
  assert.ok(await sales.p.isHidden('#csSiteAdd'))
  assert.ok(await sales.p.isHidden('#csSiteSearch'))
  assert.ok(!sales.st.csRanges.some(x => x.includes('고객거울')))
  assert.doesNotMatch(await sales.p.innerText('#csView'),/한빛정밀|창원 2공장/)
  await sales.p.click('[data-case="MC-0000000000000003"]')
  assert.equal(await sales.p.locator('.mc-actions button').count(),0)
  await sales.ctx.close()
  const changedBook = book()
  changedBook.접수함.find(r => r[10] === code(3))[11] = '변경경고'
  const changed = await fixture({roles, csBook:changedBook})
  await changed.p.click('[data-case="MC-0000000000000003"]')
  assert.match(await changed.p.innerText('#csBody'), /실패/)
  assert.equal(await changed.p.locator('#mcDefect, #mcPromote, #csBody a').count(),0)
  await changed.ctx.close()
  const empty = book(); empty.사이트.length = 1; empty.접수함.length = 1
  const zero = await fixture({csBook:empty})
  await zero.p.click('#mcOpen')
  assert.match(await zero.p.innerText('#mcHint'),/사이트 탭/)
  assert.ok(await zero.p.isDisabled('#nrSend'))
  await zero.ctx.close()
  assert.deepEqual(problems,[])
  console.log('PASS mobile, read-only, no sites')
} finally { await browser.close() }
