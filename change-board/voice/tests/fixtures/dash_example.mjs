// 대시보드 예시 자료(dashboard/tools/example.mjs — 지어낸 change · 물음만)를 한 스냅숏으로 모아 표준 출력에 — dash_fixture.py 가 부른다.
//   node dash_example.mjs <지금(ms)>  → { snapshot, docs }
import { questionsExample, valuesExample, waitsExample, scoutExample, requestsExample } from '../../../dashboard/tools/example.mjs'

const now = Number(process.argv[2]) || Date.now()
const q = questionsExample(now), v = valuesExample(now), w = waitsExample(now)
const snap = q.snapshot, have = new Set(snap.changes.map((c) => c.key))
snap.changes.push(...v.snapshot.changes.filter((c) => !have.has(c.key)))
for (const c of snap.changes) c.waits = ((w.snapshot.changes.find((x) => x.key === c.key) || {}).waits) || []
for (const c of snap.changes) c.waitedBy = snap.changes.filter((x) => x.waits.some((y) => y.mode === 'wait' && y.on === c.key)).map((x) => x.key)
for (const k of ['stats', 'reviewers', 'throughput', 'values']) snap[k] = v.snapshot[k]
snap.scout = scoutExample(now).snapshot.scout
snap.requests = requestsExample(now).snapshot.requests
process.stdout.write(JSON.stringify({ snapshot: snap, docs: { ...v.docs, ...q.docs } }))
