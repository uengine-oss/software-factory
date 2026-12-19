// 회사가 자기 앱에 맞춰 채우는 녹화 훅 견본 — 로그인 · 데이터 초기화 · 앱 설정. 복사해 제품 저장소(예: demo/product/hooks.mjs)에 두고
// 각 영상의 record.mjs 가 가져다 쓴다:
//
//   import { session, done } from '<프로젝트>/.claude/tools/video/rec.mjs'
//   import { login, reset, init } from '../hooks.mjs'
//   const who = { email: 'test-my-video-a@example.com', name: '정하윤' }   // 영상마다 따로 만든 시험 계정, 지어낸 이름
//   const s = await session('my-video', { who, login, reset, init })
//
// 규칙: 비밀번호 · 키는 .env 에서만 읽고(env()) 출력하지 않는다. 실제 사람 · 고객의 이름이나 메일을 쓰지 않는다.
// 데모 테넌트 전체를 지우지 않는다 — 이번 영상이 만든 것만 지워 몇 번이고 다시 찍을 수 있게(멱등).
// (복사한 뒤에는 이 경로를 그 자리에서 본 rec.mjs 경로로 바꾼다 — 예: demo/product/hooks.mjs 이면 '../../.claude/tools/video/rec.mjs')
import { env } from '../rec.mjs'

// 로그인: 녹화하지 않는 별도 창에서 한다. 여기서 만든 쿠키 · localStorage 를 녹화 창이 이어받는다.
// 돌려준 값은 s.auth 가 되고, 그 안의 token 은 s.call(method, path, body) 의 Bearer 로 쓰인다.
export async function login({ page, WEB, API, who, api }) {
  // ① 화면으로 로그인하는 앱(가장 흔한 경우) — 선택자는 우리 앱의 것으로 바꾼다
  await page.goto(`${WEB}/login`)
  await page.getByLabel('이메일').fill(who.email)
  await page.getByLabel('비밀번호').fill(env('VIDEO_TEST_PASSWORD', ''))   // .env 에서만, 출력하지 않는다
  await page.getByRole('button', { name: '로그인' }).click()
  await page.waitForURL((u) => !u.pathname.startsWith('/login'), { timeout: 30_000 })
  return {}

  // ② API 로 토큰을 받아 localStorage 에 넣는 앱이면 위 대신:
  // const r = await api('POST', '/auth/login', { email: who.email, password: env('VIDEO_TEST_PASSWORD', '') })
  // await page.goto(WEB)                                                    // 그 주소의 localStorage 에 써야 이어받는다
  // await page.evaluate((s) => localStorage.setItem('app-session', JSON.stringify(s))   // 'app-session' 은 우리 앱이 세션을 두는 키로, r)
  // return { token: r.access_token }
}

// 데이터 초기화: 녹화 전에 한 번. q 는 VIDEO_PG_URL · VIDEO_PG_PASSWORD 로 붙는 Postgres(선택), api 는 앱 서버 호출.
export async function reset({ q, who }) {
  // 예: 이 영상 계정이 만든 행만 지운다(테이블 · 열 이름은 우리 앱의 것으로)
  // await q(`delete from orders where owner_email = $1`, [who.email])
  // 예: 데모 팀 목록에서 이 영상 계정을 빼 두기(다른 영상의 사람 고르기 · @멘션에 나오지 않게)
  // await q(`delete from team_members where email = $1`, [who.email])
}

// 녹화 창의 모든 페이지에 먼저 도는 스크립트: 언어 · 테마 같은 앱 설정(로그인 정보는 login 이 넘긴다). 'app-lang' 은 우리 앱의 키로
export const init = `try { localStorage.setItem('app-lang', 'ko') } catch (e) {}`
