# 시험과 회귀

## 세 겹

| 겹 | 파일 | 무엇을 | 실행 |
|---|---|---|---|
| 단위 | `server/test/<x>.test.js` | 판단 로직(DSL·계산·분류·일할 계산) — DB 없이 | `cd server && node --test test/<x>.test.js` |
| HTTP E2E | `server/test/<x>.e2e.mjs` | 실제 서버 + 실제 DB, 시나리오 단계를 API 로 | 서버를 띄우고 `node test/<x>.e2e.mjs` (`API_URL`) |
| 회귀 | `server/test/<x>-cases.json` + `<x>-regression.test.js`, `e2e/tests/feature/<x>.spec.js` | 결정이 움직이면 실패 | 아래 |

## 판단 사례 JSON (데이터만 바꿔 늘리는 회귀)

```json
[
 {"name": "결제 10만 원 (경계)", "kind": "browser.payment", "facts": {"amount": 100000}, "expect": "allow"},
 {"name": "결제 10.5만 원 (허용 오차)", "kind": "browser.payment", "facts": {"amount": 105000}, "expect": "allow_audit"},
 {"name": "결제 11.1만 원", "kind": "browser.payment", "facts": {"amount": 111000}, "expect": "require_approval", "approver": "팀장"}
]
```

```js
// <x>-regression.test.js: 깨끗한 테넌트에 카탈로그만 시드하고 사례마다 test() 하나
const TEN = '<x>-regression'
after(async () => { await q('delete from … where tenant_id=$1', [TEN]); await pool.end() })
test('seed the catalog for a clean tenant', async () => { …; assert.equal((await policiesOf(TEN)).length, CATALOG.length) })
for (const c of CASES) test(c.name, async () => { const r = await evaluate({ tenant: TEN, … }); assert.equal(r.decision, c.expect, `${c.name}: ${…matched}`) })
```

- 경계값 네 개를 넣는다: 경계, 허용 오차 안, 허용 오차 끝, 바로 위. "정책이 없는 행위"도 하나 넣는다.
- 사례 수를 숫자로 박지 않는다. 카탈로그를 하나 더하면 깨진다. `CATALOG.length` 와 비교한다.
- 회귀용 테넌트는 따로 쓰고 `after` 에서 지운다. 데모 테넌트(튜토리얼 · 영상 촬영용)를 더럽히지 않기 위해서다.
- 카탈로그의 판단을 확인하는 시험은 데모 테넌트의 실제 정책을 읽지 않는다. 시연(예: 리포트 영상의 「적용」)이 정책을 바꿔 두면 시험이 흔들린다. 자기 테넌트에 카탈로그를 새로 시드해 쓴다.
- 데모 계정이 필요한 시험(승인자 역할 등)은 끝나면 자기가 만든 판단·알림을 모두 지운다. 승인자에게 간 알림과 요청자에게 간 결과 알림 둘 다다. 남으면 다음 녹화의 홈 화면에 보인다.
- 사용자가 시나리오 중에 새 질문을 하면, 답한 내용을 사례 한 줄로 바로 추가한다. 예: "중간에 요금제를 바꾸면?" → 일할 계산 사례 3개.

## HTTP E2E 쓰는 법

- 단계 이름을 시나리오 문장으로 쓴다(`step('관리자가 한도를 올린다', …)`). 실패하면 그 단계의 응답 본문을 출력한다.
- 실제 모델을 부르는 단계는 답이 매번 다르다. 내용이 아니라 **구조**(카드 kind, 상태 전이, 기록 행)로 단언한다.
- 비율이나 한도처럼 결정적인 수치가 필요하면 mock 모델(예: LLM 프록시의 `mock_response`)로 돌린다. 실제 모델은 영상 쪽에서 쓴다.
- 시간 창(5시간, 주, 달)이 있으면 경계 시각을 DB 의 `now()` 기준으로 만든다. pg 는 `timestamp without time zone` 을 로컬로 읽는다.
  비교할 값은 `::text` 로 꺼낸다(9시간 어긋남 함정).
- rate limit(rpm)에 걸리면 RateError 로 따로 분류하고 시험은 기다렸다 다시 시도한다. 한도 거절과 섞지 않는다.

## Playwright 회귀 묶음 (제품 저장소 `e2e/`)

- `e2e/tests/feature/<x>.spec.js`. 시나리오마다 `test('F-<XX>-NN <시나리오>', …)`. 에이전트가 실제로 답해야 하면 `tests/agent/`(A-NN)에 둔다.
- 실행: `cd e2e && npm run test:feature -- <x>.spec.js` (환경변수는 `e2e/README.md` 「환경 변수」 절).
- 카탈로그(`e2e/README.md` 「테스트 카탈로그」)에 절을 추가한다.

```markdown
### 16. 정책 가드레일 — 정책·결정 브리프·최적화 (spec `<service>_agentic-guardrails`, 영상 `XXXXXXXXXXX`)

| 요구사항 | 시험 | 단계 | |
|---|---|---|---|
| 외부 메일 + 개인정보 3건 → 개인정보 책임자 승인 카드, 승인 전 발송 안 됨 | F-AG-01 | feature | ✅ |
| 결제 허용 오차 안 → 실행 후 기록·되돌림 10분 | F-AG-02 | feature | ✅ |
| 승인자가 실제로 사람인 화면 흐름(두 브라우저) | — | — | ✗ |
```

- 「단계별 시험 수」 표의 파일 수와 시험 수, 「openspec 명세 N개의 요구사항 M개: 덮음 · 일부 · 공백」 줄을 고친다.
- ✗ 를 지우지 않는다. 그 줄이 「남은 공백」 절이 된다.

## 전체 시험을 돌릴 때

- `node --test test/*.test.js` 를 병렬로 돌리면 브라우저를 오래 붙잡는 시험에서 멈출 수 있다. 그런 시험은 혼자 돌리면 통과한다.
- 브라우저 · 녹화 · 공용 포트를 쓰는 시험은 `$CLAUDE_PROJECT_DIR/.claude/tools/reclock.sh run <이름> -- <명령>` 으로 한 번에 하나씩 돌린다.
- 기능 시험과 이웃 묶음만 이름으로 돌린다. 전체를 돌려야 하면 다음처럼 한다.
  ```bash
  cd server && node --test --test-concurrency=1 test/*.test.js > <scratch>/all-tests.txt 2>&1   # run_in_background
  ```
  끝났는지는 결과 파일의 `# pass` / `# fail` 줄로 판단한다. 멈춘 시험은 `TaskStop` 으로 세우고 혼자 다시 돌린다.
- 보고에는 통과 수를 적는다. 실패가 있으면 출력을 그대로 붙인다. "대부분 통과"라고 쓰지 않는다.
