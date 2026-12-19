// 예제 영상 hello — 키 · 서버 · 로그인 없이 도는 녹화. 같은 폴더의 page.html 을 file:// 로 열어 할 일 하나를 추가하고 끝낸다.
//   node .claude/tools/video/examples/hello/record.mjs        (먼저 .claude/tools/video 에서 npm i 한 번)
// 결과: examples/hello/rec/main.webm + rec/marks.json → python3 .claude/tools/video/edit.py hello --estimate --ko
//
// 실제 영상에서는 session('<slug>', { who, login, reset }) 처럼 회사의 로그인 · 초기화 훅을 넘긴다(../login.example.mjs).
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { session, sleep, until, done } from '../../rec.mjs'

const DIR = path.dirname(fileURLToPath(import.meta.url))
const s = await session(DIR)               // 영상 이름 대신 폴더 경로를 줘도 된다 — 그 폴더의 rec/ 에 쓴다
const { page } = s
await page.goto(pathToFileURL(path.join(DIR, 'page.html')).href)
await page.getByPlaceholder('할 일을 적으세요').waitFor()
await sleep(1200); s.mark('start')
await sleep(1500)   // 첫 절이 멈춰 보여 줄 빈 화면 — 녹화가 마크와 맞는지 이 장면으로 확인한다(edit.py --frames 의 intro.png 에 입력 전 화면)

// 1. 할 일을 적고 추가
await s.cap('할 일을 적고 추가', 1000)
await page.getByPlaceholder('할 일을 적으세요').pressSequentially('주간 보고서 보내기', { delay: 90 }); s.mark('typed')
await sleep(600)
await page.getByRole('button', { name: '추가' }).click()
await until(async () => (await page.locator('li').count()) === 1, 5000, '목록에 한 줄'); s.mark('added')
// 녹화 중에도 단언한다 — 기대한 화면이 아니면 이 판을 버린다
if (!(await page.getByText('남은 일 1개').isVisible())) throw new Error('남은 일 수가 1 이 아니다')
await sleep(2500)

// 2. 끝낸 일은 체크
await s.cap('끝낸 일은 체크', 800)
await page.getByRole('checkbox').check(); s.mark('checked')
await until(async () => page.getByText('남은 일 0개').isVisible(), 5000, '남은 일 0개')
await sleep(2500)
await s.cap('')
s.mark('end')
await sleep(500)

await s.close()
await done()
