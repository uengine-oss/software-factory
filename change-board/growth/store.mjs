// 기록을 파일에 두고 읽는다 — 데이터베이스 없이 날짜마다 파일 하나(한 줄이 기록 하나).
//   <상태 폴더>/growth/<app>/<real|practice>/<YYYY-MM-DD>.jsonl   이 컴퓨터의 나만 읽을 수 있게(0600)
//   <상태 폴더>/growth/<app>/<real|practice>/dropped.json         버린 수(날짜마다). 내용은 남기지 않는다
// 실제와 연습용은 폴더가 다르고, 둘을 함께 여는 함수는 없다. 날짜는 이 컴퓨터의 시간대다.
import { appendFileSync, mkdirSync, readFileSync, readdirSync, renameSync, rmSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'

const two = (n) => String(n).padStart(2, '0')
export const dayOf = (time) => { const d = new Date(time); return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}` }
export const shiftDay = (day, n) => { const [y, m, d] = day.split('-').map(Number); return dayOf(new Date(y, m - 1, d + n)) }
/** 두 날 사이의 날수. 같은 날이면 1. */
export const daysBetween = (from, to) => { const at = (day) => Date.UTC(...day.split('-').map((v, i) => v - (i === 1))); return Math.round((at(to) - at(from)) / 864e5) + 1 }

export function openStore(state, app, source) {
  if (!['service', 'site'].includes(app) || !['real', 'practice'].includes(source)) throw new Error('app 은 service · site, source 는 real · practice')
  const dir = join(state, 'growth', app, source), lost = join(dir, 'dropped.json')
  const at = (day) => join(dir, day + '.jsonl')
  const days = () => { try { return readdirSync(dir).filter((f) => /^\d{4}-\d\d-\d\d\.jsonl$/.test(f)).map((f) => f.slice(0, 10)).sort() } catch { return [] } }
  const lines = (day) => readFileSync(at(day), 'utf8').split('\n').filter(Boolean)
  // 쓰다 끊겨도 옛 파일이 남게, 새 파일을 다 쓴 뒤 이름을 바꾼다
  const replace = (file, text) => { mkdirSync(dir, { recursive: true, mode: 0o700 }); writeFileSync(file + '.new', text, { mode: 0o600 }); renameSync(file + '.new', file) }
  const text = (rows) => rows.map((r) => JSON.stringify(r) + '\n').join('')
  const counts = () => { try { return JSON.parse(readFileSync(lost, 'utf8')) } catch { return {} } }

  return {
    days,
    add(day, rows) { mkdirSync(dir, { recursive: true, mode: 0o700 }); appendFileSync(at(day), text(rows), { mode: 0o600 }) },
    write(day, rows) { replace(at(day), text(rows)) },
    /** 그날부터의 줄 — [{ day, row }]. 쓰다 끊긴 줄은 건너뛴다. */
    read(since = '') {
      return days().filter((day) => day >= since).flatMap((day) => lines(day).flatMap((line) => { try { return [{ day, row: JSON.parse(line) }] } catch { return [] } }))
    },
    /** 그 방문자의 줄을 모든 날짜에서 지운다. */
    forget(visitor) {
      for (const day of days()) {
        const all = lines(day), rest = all.filter((line) => !line.includes(visitor))
        if (rest.length < all.length) replace(at(day), rest.map((l) => l + '\n').join(''))
      }
    },
    /** 오늘까지 keep 일만 남긴다. 그보다 앞선 날짜의 파일은 지운다. */
    prune(keep, now = Date.now()) {
      const last = shiftDay(dayOf(now), -keep), old = days().filter((day) => day <= last), kept = counts()
      for (const day of old) rmSync(at(day), { force: true })
      const stale = Object.keys(kept).filter((day) => day <= last)
      if (stale.length) { for (const day of stale) delete kept[day]; replace(lost, JSON.stringify(kept)) }
      return old
    },
    drop(day, kind, n) { const all = counts(); all[day] = { unknownName: 0, tooMany: 0, ...all[day] }; all[day][kind] += n; replace(lost, JSON.stringify(all)) },
    dropped(since = '') {
      const sum = { unknownName: 0, tooMany: 0 }
      for (const [day, n] of Object.entries(counts())) if (day >= since) for (const k of Object.keys(sum)) sum[k] += n[k] ?? 0
      return sum
    },
    wipe() { const had = days().length; rmSync(dir, { recursive: true, force: true }); return had },
  }
}
