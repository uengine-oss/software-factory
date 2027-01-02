// 비밀번호와 로그인 열쇠. 비밀번호는 되돌릴 수 없는 값으로만, 열쇠는 그 지문만 저장한다.
import { createHash, randomBytes, scrypt, timingSafeEqual } from 'node:crypto'
import { promisify } from 'node:util'

const run = promisify(scrypt)
const COST = { N: 2 ** 15, r: 8, p: 3, maxmem: 64 * 1024 * 1024 }

export async function hashPassword(password, salt = randomBytes(16)) {
  const hash = await run(password, salt, 32, COST)
  return `${salt.toString('base64')}.${hash.toString('base64')}`
}

// 없는 사람이어도 같은 시간이 걸리게 견줄 값. 걸린 시간으로 누가 있는지 알아내지 못한다.
const NOBODY = `${randomBytes(16).toString('base64')}.${randomBytes(32).toString('base64')}`

export async function checkPassword(password, saved) {
  const [salt, hash] = (saved ?? NOBODY).split('.').map((v) => Buffer.from(v, 'base64'))
  const same = timingSafeEqual(await run(password, salt, 32, COST), hash)
  return same && saved !== undefined
}

export const newToken = () => randomBytes(32).toString('base64url')
export const fingerprint = (token) => createHash('sha256').update(token).digest('hex')

/** 같은 이름으로 잇따라 틀리면 잠시 막는다. 서버를 다시 켜면 처음부터 센다. */
export function makeTries(max = 5, wait = 5 * 60 * 1000) {
  const seen = new Map()
  return {
    /** 비밀번호를 견주기 전에 센다. 한꺼번에 여러 번 보내도 max 번까지만 견준다. */
    allow(key, now) {
      for (const [k, t] of seen) if (t.until <= now) seen.delete(k)
      const mine = seen.get(key) ?? { count: 0, until: now + wait }
      seen.set(key, mine)
      mine.count += 1
      return mine.count <= max
    },
    clear: (key) => seen.delete(key),
  }
}
