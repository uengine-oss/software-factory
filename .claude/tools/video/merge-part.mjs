// 나눠 찍은 영상 합치기 — 긴 실제 실행은 나눠 찍는 편이 안전하다(공용 개발 DB 가 가끔 다시 뜬다).
// 뒷부분은 <영상 폴더>-p2/rec 에(세션 이름 'p2' 등) 찍고, 이 스크립트가 그 영상을 <영상 폴더>/rec/<세션>.webm 으로 복사하고
// 마크를 첫 부분의 시계 위로 옮긴다: p2 는 +10000초 · 이름 "b.<마크>", p3 는 +20000초 · "c.<마크>", p4 는 +30000초 · "d.<마크>".
// 세션 자신의 :open · :closed 마크는 이름을 그대로 둔다. cut.json 은 두 부분의 마크를 함께 쓸 수 있다.
//   node merge-part.mjs <slug 또는 영상 폴더> [p2|p3|p4]
import fs from 'node:fs'
import path from 'node:path'
import { videoDir } from './config.mjs'

const slug = process.argv[2]
const part = process.argv[3] || 'p2'
if (!slug || !/^p[234]$/.test(part)) throw new Error('사용법: node merge-part.mjs <slug 또는 영상 폴더> [p2|p3|p4]')
const DIR = videoDir(slug)
const A = path.join(DIR, 'rec'), B = path.join(`${DIR}-${part}`, 'rec')
const OFFSET = { p2: 10000, p3: 20000, p4: 30000 }[part]
const PFX = { p2: 'b.', p3: 'c.', p4: 'd.' }[part]
const sessions = fs.readdirSync(B).filter((f) => f.endsWith('.webm')).map((f) => f.slice(0, -5))
const own = (n) => sessions.some((x) => n === `${x}:open` || n === `${x}:closed`)
const a = JSON.parse(fs.readFileSync(path.join(A, 'marks.json'), 'utf8')).filter(([n]) => !n.startsWith(PFX) && !own(n))
const b = JSON.parse(fs.readFileSync(path.join(B, 'marks.json'), 'utf8'))
const moved = b.map(([n, t, ...x]) => [own(n) ? n : `${PFX}${n}`, +(t + OFFSET).toFixed(2), ...x])
fs.writeFileSync(path.join(A, 'marks.json'), JSON.stringify([...a, ...moved]))
for (const x of sessions) fs.copyFileSync(path.join(B, `${x}.webm`), path.join(A, `${x}.webm`))
for (const f of fs.readdirSync(B).filter((f) => !f.endsWith('.webm') && f !== 'marks.json')) fs.copyFileSync(path.join(B, f), path.join(A, `${part}-${f}`))
console.log('merged', moved.length, 'marks; videos', sessions.join(', '))
