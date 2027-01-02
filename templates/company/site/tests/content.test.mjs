// 글의 꼴 검사(tools/check.mjs)가 맞는 것은 통과시키고 틀린 것은 잡는지.
import assert from 'node:assert/strict'
import { cpSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'
import { missingEvidence, nextUp, problems } from '../tools/check.mjs'

const ROOT = fileURLToPath(new URL('..', import.meta.url))
const json = (path) => JSON.parse(readFileSync(join(ROOT, path), 'utf8'))

/** 글만 임시 폴더에 옮겨 하나를 바꾼 뒤 검사한다. */
function after(t, change) {
  const dir = mkdtempSync(join(tmpdir(), 'site-check-'))
  t.after(() => rmSync(dir, { recursive: true, force: true }))
  for (const part of ['blog', 'news', 'tutorial', 'products', 'promo', 'data', 'public']) cpSync(join(ROOT, part), join(dir, part), { recursive: true })
  const write = (path, text) => writeFileSync(join(dir, path), typeof text === 'string' ? text : JSON.stringify(text))
  change(write)
  return problems(dir)
}
const post = (top, body = '본문이에요.') => `---\n${Object.entries({ title: '"시험 글"', date: '2026-12-01', no: 90, summary: '"목록과 검색 결과에 보일 한두 문장이에요. 시험용이에요."', ...top })
  .filter(([, v]) => v !== null).map(([k, v]) => `${k}: ${v}`).join('\n')}\n---\n\n${body}\n`

test('지금 있는 글은 모두 맞다', () => assert.deepEqual(problems(ROOT), []))

test('README 가 지어낸 회사라고 말한다', () => assert.ok(readFileSync(join(ROOT, 'README.md'), 'utf8').includes(json('data/site.json').notice)))

const WRONG = {
  '요약이 없음': [{ summary: null }, /summary 이\(가\) 없음/],
  '요약이 너무 짧음': [{ summary: '"짧아요."' }, /summary 는/],
  '달력에 없는 날': [{ date: '2026-02-30' }, /달력에 있는 날/],
  '아직 오지 않은 날': [{ date: '2999-01-01' }, /오늘보다 뒤/],
  '쓰고 있는 번호': [{ no: 1 }, /와\(과\) 같음\(no\)/],
  '번호가 숫자가 아님': [{ no: 'one' }, /no 는/],
  '같은 제목': [{ title: '"화분 목록도 회사 밖에 두기 어려울 때"' }, /와\(과\) 같음\(title\)/],
  '따옴표 없는 제목': [{ title: '함께: 새 소식' }, /큰따옴표로/],
  '모르는 이름': [{ author: 'x' }, /쓰지 않는 이름/],
  '모르는 제품': [{ product: 'phone' }, /product 는/],
  '없는 공유 그림': [{ image: '/none.png' }, /image 는/],
  'webp 공유 그림': [{ image: '/mark.webp' }, /image 는/],
  '본문의 큰 제목': [{}, /본문의 제목은/, '# 큰 제목'],
  '근거 없는 비율': [{}, /「40%」의 근거가/, '가입이 40% 늘었어요.'],
  '근거 없는 배수': [{}, /「3배」의 근거가/, '3배 빨라졌어요.'],
}
for (const [name, [top, want, body]] of Object.entries(WRONG)) test('잡는다: ' + name, (t) => {
  const out = after(t, (write) => write('blog/wrong.md', post(top, body)))
  assert.ok(out.length && out.every((x) => x.startsWith('blog/')), out.join('\n'))
  assert.match(out.join('\n'), want)
})

test('잡는다: 글 머리가 없음 · 한글 파일 이름', (t) => {
  const out = after(t, (write) => { write('blog/none.md', '본문만'); write('blog/한글.md', post({})) }).join('\n')
  assert.match(out, /none.md: 글 머리\(---\)가 없음/)
  assert.match(out, /파일 이름은 영문 소문자/)
})

const DRAFT = json('promo/two-step-signup.json')
const CLAIM = DRAFT.claims[1]
const PROMO = {
  '근거가 없음': [{ claims: [{ text: CLAIM.text }] }, /근거가 없거나/],
  '말이 하나도 없음': [{ claims: [] }, /claims 가 비어/],
  '글에 없는 말': [{ claims: [{ ...CLAIM, text: '누구나 좋아해요.' }] }, /글에 없는 말/],
  '저장소 밖을 가리킴': [{ claims: [{ ...CLAIM, from: '../secret.md' }] }, /파일 경로가 아님/],
  '연습용 기록을 근거로 씀': [{ claims: [{ ...CLAIM, from: 'g-20270102T0900-service-practice:F1' }] }, /연습용 기록/],
  '없는 글': [{ items: [{ kind: 'blog', path: 'blog/none.md', url: '/blog/none' }] }, /blog\/none.md 이\(가\) 없음/],
  '대본이 주소를 가짐': [{ items: [...DRAFT.items, { kind: 'shorts-script', path: 'promo/two-step-signup.json', url: '/promo/x' }] }, /url 이 맞지 않음/],
  '미리 보기가 다른 쪽': [{ preview: '/news/' }, /preview 는/],
  '꼴의 이름이 다름': [{ v: 'promo-draft/2' }, /v 는 promo-draft\/1/],
}
for (const [name, [change, want]] of Object.entries(PROMO)) test('홍보 묶음에서 잡는다: ' + name, (t) =>
  assert.match(after(t, (write) => write('promo/two-step-signup.json', { ...DRAFT, ...change })).join('\n'), want))

test('실제 보고서의 항목은 근거가 된다', (t) => assert.deepEqual(
  after(t, (write) => write('promo/two-step-signup.json', { ...DRAFT, claims: [DRAFT.claims[0], { ...CLAIM, from: 'g-20270102T0900-service-real:F1' }] })), []))

test('근거로 적은 파일이 그 저장소에 있는지 본다', () => {
  const repo = mkdtempSync(join(tmpdir(), 'site-evidence-'))
  writeFileSync(join(repo, 'growth.plan.json'), '{}')
  assert.deepEqual(missingEvidence({ claims: [{ from: 'growth.plan.json' }, { from: 'g-1-real:F1' }, { from: 'src/none.mjs' }] }, repo), ['근거 파일이 없음: src/none.mjs'])
  rmSync(repo, { recursive: true })
})

test('다음 번호와 지난 묶음 소식의 커밋을 알려 준다', (t) => {
  const dir = mkdtempSync(join(tmpdir(), 'site-next-'))
  t.after(() => rmSync(dir, { recursive: true, force: true }))
  mkdirSync(join(dir, 'news'))
  assert.deepEqual(nextUp(dir), { no: { blog: 1, news: 1, tutorial: 1 }, covers: null })
  for (const [no, covers] of [[9, '"1234567"'], [10, '"12e4567"'], [11, null]]) writeFileSync(join(dir, `news/a${no}.md`), post({ no, covers }))
  assert.deepEqual(nextUp(dir), { no: { blog: 1, news: 12, tutorial: 1 }, covers: '12e4567' })
})

const RELEASE = { v: 'release/1', version: '1.1.0', date: '2026-12-22', notes: ['내보낼 수 있어요.'], needs: [{ tool: 'java', min: '17' }], files: [{ name: 'a.zip', bytes: 1, sha256: '0'.repeat(64) }] }
test('새 버전 목록은 새 버전이 위에 한 번씩', (t) => {
  const list = (...versions) => after(t, (write) => write('data/releases.json', versions.map((version) => ({ ...RELEASE, version }))))
  assert.deepEqual(list('1.10.0', '1.9.0'), [])
  assert.match(list('1.1.0', '1.2.0').join(), /새 버전이 위에/)
  assert.match(list('1.1.0', '1.1.0').join(), /한 번씩만/)
  assert.match(list('one').join(), /꼴이 아님/)
})

// 원본 폴더에서만: 함께 쓰는 약속의 예시와 어긋나지 않는지(켠 저장소에는 contracts 가 없다).
const EXAMPLES = join(ROOT, '../contracts/examples')
test('약속의 예시를 읽는다', { skip: !existsSync(EXAMPLES) && '원본 폴더가 아님' }, (t) => {
  const example = (name) => JSON.parse(readFileSync(join(EXAMPLES, name), 'utf8'))
  const out = after(t, (write) => {
    const draft = example('promo-draft.json')
    write('data/releases.json', [example('release.json')])
    write('blog/rest-days.md', post({}, draft.claims[0].text))
    write('promo/rest-days.json', draft)
  })
  assert.deepEqual(out, [])
})
