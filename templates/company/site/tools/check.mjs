// 글의 꼴 검사 — 글 머리 · 날짜 · 글 번호 · 홍보 묶음의 근거 · 새 판 목록. 바깥 패키지를 쓰지 않는다.
//
//   npm run check                                          사이트 전체
//   npm run check -- promo/<기능>.json --repo ../service    근거로 적은 파일이 그 저장소에 정말 있는지까지
//
// 끊긴 링크와 화면의 이름은 빌드한 결과에서 본다(tests/build.test.mjs).
import { existsSync, readdirSync, readFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const POSTS = ['blog', 'news', 'tutorial']
const KEYS = ['title', 'summary', 'date', 'no', 'product', 'image', 'covers']
const PRODUCTS = ['desktop', 'service']
const SLUG = /^[a-z0-9]+(-[a-z0-9]+)*$/
const EVIDENCE = /^(?!.*\.\.)[a-zA-Z0-9_.][^\s:\\]*$/ // 그 저장소 안의 파일
const REPORT = /^g-[A-Za-z0-9-]+:F\d+$/ // 보고서 번호와 항목
const BOAST = /\d[\d,.]*\s*(?:%|퍼센트|배(?![가-힣])|배[는로가나]?\s)/g // 비율과 배수 — 근거 없이 쓰기 쉬운 수

const names = (dir, ending) => existsSync(dir) ? readdirSync(dir).filter((n) => n.endsWith(ending)).sort() : []
const plain = (text) => text.replace(/[*_`]|\]\([^)]*\)|\[/g, '').replace(/\s+/g, ' ')

/** 글 머리 읽기 — 한 줄에 하나(이름: 값)만 쓴다. 글은 큰따옴표로 감싼다. */
export function head(source) {
  const [, top, body] = source.match(/^---\r?\n([\s\S]*?)\r?\n---\r?\n?([\s\S]*)$/) ?? []
  if (top === undefined) return { problem: '글 머리(---)가 없음' }
  const meta = {}
  for (const line of top.split(/\r?\n/)) {
    const [, key, raw] = line.match(/^([a-z]+): (.+)$/) ?? []
    if (!key) return { problem: `글 머리의 「${line}」을 읽을 수 없음 — 한 줄에 「이름: 값」 하나` }
    try { meta[key] = raw.startsWith('"') ? JSON.parse(raw) : raw.trim() } catch { return { problem: `글 머리 ${key}: 큰따옴표가 맞지 않음(안에 쓰려면 \\")` } }
    if (['title', 'summary'].includes(key) && !raw.startsWith('"')) return { problem: `글 머리 ${key}: 큰따옴표로 감싸야 함` }
  }
  return { meta, body }
}

const realDay = (d) => /^\d{4}-\d{2}-\d{2}$/.test(d) && !Number.isNaN(Date.parse(d)) && new Date(d).toISOString().startsWith(d)

function pageProblems(root, section, file) {
  const { problem, meta, body } = head(readFileSync(join(root, section, file), 'utf8'))
  if (problem) return { out: [problem] }
  const out = [], post = POSTS.includes(section) && file !== 'index.md'
  const need = ['title', 'summary', ...(post ? ['date', 'no'] : []), ...(section === 'products' || (post && section === 'news') ? ['product'] : [])]
  for (const k of need) if (!meta[k]) out.push(`글 머리에 ${k} 이(가) 없음`)
  for (const k of Object.keys(meta)) if (!KEYS.includes(k)) out.push(`글 머리의 ${k} 은(는) 쓰지 않는 이름`)
  if (!SLUG.test(file.slice(0, -3))) out.push('파일 이름은 영문 소문자 · 숫자 · - 로만')
  if (meta.title?.length > 45) out.push('title 이 45자를 넘음 — 검색 결과에서 잘림')
  if (meta.summary && (meta.summary.length < 20 || meta.summary.length > 110)) out.push('summary 는 20~110자')
  if (meta.product && !PRODUCTS.includes(meta.product)) out.push(`product 는 ${PRODUCTS.join(' · ')} 가운데 하나`)
  if (meta.image && !(/^\/[a-z0-9/-]+\.(png|jpg)$/.test(meta.image) && existsSync(join(root, 'public', meta.image)))) out.push('image 는 public 에 있는 png · jpg(이름은 영문 소문자)')
  if (post && meta.date && !realDay(meta.date)) out.push('date 는 달력에 있는 날(YYYY-MM-DD)')
  else if (post && Date.parse(meta.date) > Date.now() + 864e5) out.push('date 가 오늘보다 뒤임')
  if (post && meta.no && !/^[1-9]\d*$/.test(meta.no)) out.push('no 는 1부터 세는 번호')
  if (/^# /m.test(body.replace(/^```[\s\S]*?^```/gm, ''))) out.push('본문의 제목은 ## 부터 — 큰 제목은 title 이 만든다')
  return { out, meta, body }
}

/** 홍보 묶음 하나(promo-draft/1). bodies: 사이트에 있는 글의 경로 → 본문. */
function promoProblems(root, draft, bodies) {
  const out = [], list = (v) => Array.isArray(v) ? v : []
  if (draft?.v !== 'promo-draft/1') return ['v 는 promo-draft/1']
  for (const k of ['of', 'siteChange']) if (!/^[a-z0-9-]+\/[a-z0-9-]+$/.test(draft[k] ?? '')) out.push(`${k} 는 저장소/change 이름`)
  if (!draft.title) out.push('title 이 없음')
  if (!/^\d{4}-\d{2}-\d{2}T/.test(draft.madeAt ?? '')) out.push('madeAt 은 만든 때(YYYY-MM-DDT…)')
  if (!list(draft.items).length) out.push('items 가 비어 있음')
  const texts = []
  for (const { kind, path, url } of list(draft.items)) {
    const script = kind === 'shorts-script'
    if (!['product', 'blog', 'news', 'shorts-script'].includes(kind)) out.push(`items: 모르는 종류 ${kind}`)
    if (!script && bodies[path] === undefined) out.push(`items: ${path} 이(가) 없음`)
    if (script && !(path?.startsWith('promo/') && existsSync(join(root, path)))) out.push(`items: 대본은 promo/ 에 둠(${path})`)
    if (url !== (script ? null : '/' + path?.replace(/\.md$/, ''))) out.push(`items: ${path} 의 url 이 맞지 않음`)
    texts.push(bodies[path] ?? (script && existsSync(join(root, path)) ? readFileSync(join(root, path), 'utf8') : ''))
  }
  if (!list(draft.items).some((i) => i.url && i.url === draft.preview)) out.push('preview 는 items 의 url 가운데 하나')
  if (!list(draft.claims).length) out.push('claims 가 비어 있음 — 된다고 말한 것마다 근거를 적는다')
  const all = plain(texts.join('\n'))
  for (const { text, from } of list(draft.claims)) {
    if (!text || !all.includes(plain(text).trim())) out.push(`claims: 글에 없는 말 「${text}」 — 글에 쓴 그대로 적는다`)
    if (REPORT.test(from ?? '')) { if (from.includes('-practice:')) out.push(`claims: 연습용 기록(${from})은 알리는 글의 근거로 쓸 수 없음`) }
    else if (!EVIDENCE.test(from ?? '')) out.push(`claims: 근거가 없거나 파일 경로가 아님 「${text}」`)
  }
  return out
}

function releaseProblems(releases) {
  const out = [], key = (v) => v.split('.').map((n) => n.padStart(6, '0')).join()
  releases.forEach((r, i) => {
    if (r.v !== 'release/1' || !/^\d+\.\d+\.\d+$/.test(r.version ?? '') || !realDay(r.date ?? '') || !r.notes?.length || !r.files?.length) return out.push(`${i + 1}째 판: release.json 의 꼴이 아님`)
    for (const f of r.files) if (!/^[A-Za-z0-9._-]+$/.test(f.name ?? '') || !['mac', 'windows', 'linux'].includes(f.os) || !/^[0-9a-f]{64}$/.test(f.sha256 ?? '') || typeof f.signed !== 'boolean') out.push(`${r.version}: 파일 ${f.name} 의 꼴이 틀림`)
    const before = releases[i - 1]?.version
    if (before && key(before) <= key(r.version)) out.push(`${r.version}: 새 판이 위에 오게 한 번씩만`)
  })
  return out
}

/** 사이트 전체 → 틀린 곳의 목록 ["파일: 이유", …] */
export function problems(root) {
  const out = [], bodies = {}, seen = new Map()
  const add = (where, list) => out.push(...list.map((x) => `${where}: ${x}`))
  const once = (what, where) => seen.has(what) ? add(where, [`${seen.get(what)} 와(과) 같음(${what.split(' ')[0]})`]) : seen.set(what, where)
  for (const section of [...POSTS, 'products']) for (const file of names(join(root, section), '.md')) {
    const where = `${section}/${file}`, page = pageProblems(root, section, file)
    add(where, page.out)
    if (!page.meta) continue
    bodies[where] = `${page.meta.title}\n${page.meta.summary}\n${page.body}`
    once(`title ${page.meta.title}`, where)
    once(`summary ${page.meta.summary}`, where)
    if (page.meta.no) once(`no ${section} ${page.meta.no}`, where)
  }
  const claims = []
  for (const file of names(join(root, 'promo'), '.json')) {
    try {
      const draft = JSON.parse(readFileSync(join(root, 'promo', file), 'utf8'))
      add(`promo/${file}`, promoProblems(root, draft, bodies))
      claims.push(...(Array.isArray(draft.claims) ? draft.claims : []).map((c) => plain(c.text ?? '')))
    } catch { add(`promo/${file}`, ['JSON 으로 읽을 수 없음']) }
  }
  for (const [where, body] of Object.entries(bodies)) for (const number of new Set(plain(body).match(BOAST) ?? [])) {
    if (!claims.some((c) => c.includes(number.trim()))) add(where, [`「${number.trim()}」의 근거가 promo/*.json 의 claims 에 없음`])
  }
  add('data/releases.json', releaseProblems(JSON.parse(readFileSync(join(root, 'data/releases.json'), 'utf8'))))
  if (!JSON.parse(readFileSync(join(root, 'data/site.json'), 'utf8')).notice) add('data/site.json', ['지어낸 회사라는 안내(notice)가 없음'])
  return out
}

/** 새 글을 쓸 때 알아야 할 것: 종류마다 다음 번호, 가장 새 묶음 소식이 다룬 커밋 */
export function nextUp(root) {
  const heads = (section) => names(join(root, section), '.md').map((f) => head(readFileSync(join(root, section, f), 'utf8')).meta ?? {})
  const round = heads('news').filter((m) => m.covers).sort((a, b) => a.no - b.no).at(-1)
  return { no: Object.fromEntries(POSTS.map((s) => [s, Math.max(0, ...heads(s).map((m) => Number(m.no) || 0)) + 1])), covers: round?.covers ?? null }
}

/** 근거로 적은 파일이 그 저장소에 있는지. 보고서 번호는 건너뛴다. */
export const missingEvidence = (draft, repo) => draft.claims.filter((c) => !REPORT.test(c.from) && !existsSync(join(repo, c.from)))
  .map((c) => `근거 파일이 없음: ${c.from}`)

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const root = fileURLToPath(new URL('..', import.meta.url))
  const [draft, option, repo] = process.argv.slice(2)
  const out = problems(root)
  if (draft) {
    if (option !== '--repo' || !repo) { console.error('쓰는 법: npm run check -- promo/<기능>.json --repo <기능이 있는 저장소>'); process.exit(2) }
    out.push(...missingEvidence(JSON.parse(readFileSync(resolve(draft), 'utf8')), resolve(repo)))
  }
  console.log(out.length ? out.join('\n') : '글의 꼴이 모두 맞아요.')
  const { no, covers } = nextUp(root)
  console.log(`다음 번호(no): ${Object.entries(no).map(([s, n]) => `${s} ${n}`).join(' · ')}   지난 묶음 소식까지: ${covers ?? '아직 없음'}`)
  process.exit(out.length ? 1 : 0)
}
