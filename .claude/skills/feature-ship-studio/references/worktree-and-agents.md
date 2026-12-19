# 워크트리와 병렬 에이전트

## 기능 워크트리 (제품 저장소)

```bash
cd <YOUR_WORKSPACE>/<YOUR_PRODUCT_REPO>
git worktree add ../<YOUR_PRODUCT_REPO>-<feature> -b feat/<feature> <base>     # base: main 이나 이어 쌓을 기능 브랜치
cd ../<YOUR_PRODUCT_REPO>-<feature>
ln -s ../<YOUR_PRODUCT_REPO>/node_modules node_modules
ln -s ../../<YOUR_PRODUCT_REPO>/server/node_modules server/node_modules
cp ../<YOUR_PRODUCT_REPO>/server/.env server/.env                                # 내용은 출력하지 않는다
```

- 기능이 이전 기능 위에 쌓이면 base 를 그 기능 브랜치로 한다. 예: `feat/agentic-bpm` ← `feat/usage-plans`. 보고에 쌓인 순서를 적는다.
- git 이 아닌 개발 사본이 따로 있으면, 기능은 워크트리에서 만들고 요청이 있을 때만 개발 사본으로 손 이식한다.
  손 이식할 때는 `git format-patch` 를 쓴다. `git diff` 출력을 요약해 주는 훅(예: 토큰 절약 프록시)을 쓰고 있으면 그 출력은 패치로 쓸 수 없다
  — 훅을 거치지 않는 원래 명령으로 뽑는다.
- 워크트리 정리는 `worktree-cleanup` 스킬이 맡는다(병합된 것만, 미커밋 변경이 있으면 남긴다).
- 환경은 scratchpad 의 `<feature>-env.sh` 에 묶는다.

```bash
# <feature>-env.sh — source 해서 쓴다. 키는 파일에서 읽고 echo 하지 않는다.
export PORT=8791 BACKGROUND_JOBS=0                         # 백그라운드 루프 끔 (공용 DB 에서 다른 서버와 겹치지 않게) — 변수 이름은 제품에 맞춘다
export OPENAI_API_KEY="$(grep -E '^OPENAI_API_KEY=' <YOUR_WORKSPACE>/.env | cut -d= -f2- | tr -d '"')"
export LLM_MODEL=gpt-4.1-mini
```

- 포트: 서버 8790~8799, Vite 5190~5199. 에이전트마다 하나씩 준다. 공용 개발 서버의 포트와 업로드 전용 Chrome 의 `<CHROME_DEBUG_PORT>` 는 쓰지 않는다.
- Vite 를 다른 서버에 붙이려면 `vite.config.js` 의 proxy 대상 환경변수를 쓴다. 저장소 설정을 확인하고, 없으면 `VITE_API_TARGET` 같은 변수를 추가한다.
- SQL 이주: `server/sql/0NN_<feature>.sql`. 번호는 `ls server/sql | tail -1` 다음 번호다. 공용 개발 DB 에 `psql` 로 적용한 뒤 커밋 메시지에 "applied" 라고 적는다.
  `public` 에 다른 서비스(예: LLM 프록시)를 붙이지 않는다. 그런 서비스는 시작할 때 모르는 테이블을 DROP 하기도 한다. 따로 쓰는 역할과 스키마를 만든다.
  운영 DB 반영은 `service-deploy` 절차로만 한다.

## 핵심 먼저, 시나리오는 나눠서

1. 공통 라이브러리, 라우트, DB 이주, 카드 껍데기(stub)를 내가 만들고 커밋한다. 에이전트들은 이 위에서 각자 파일만 채운다.
2. 시나리오마다 에이전트 하나를 띄운다(`Agent`, `run_in_background`). 서로 독립이니 한 메시지에서 동시에 띄운다.
3. 에이전트가 끝나면 `git status` 로 각자 만든 파일을 확인하고, 공용 파일에 대한 손댐은 diff 로 검토한다.
   시험을 모두 돌린 뒤 내가 커밋한다.

## 에이전트 브리프 견본

```
목표: <시나리오 이름> 시나리오를 PoC 로 끝까지 — 서버 로직, API, 화면, 시험, 녹화용 시드·초기화.
배경: plan.md(<경로>)의 <절>. 핵심은 이미 있다(<커밋>): <파일들 — 무엇을 제공하는지 한 줄씩>.
작업 위치: <워크트리>. 내 서버 :<port>, Vite :<vport> (`source <scratch>/<feature>-env.sh; PORT=<port> node server/index.js`).
네 파일(이것만 새로 만들거나 고친다):
  - server/lib/scenarios/<x>.js, server/sql/0NN_<x>.sql, src/components/<X>Card.vue, server/test/scenario-<x>.e2e.mjs, scripts/seed-<x>-demo.mjs
공용 파일 손댐은 이것만: server/index.js 에 라우터 한 줄, 메시지 화면에 kind 한 줄. 그 밖의 공용 파일은 바꾸지 말고 필요하면 보고에 적어라.
규칙:
  - 커밋하지 않는다(리드가 한다). git stash 를 쓰지 않는다.
  - 공용 개발 서버를 재시작하거나 고치지 않는다. 비밀값을 출력하지 않는다.
  - 시험 계정은 test-<x>-*@<YOUR_DOMAIN> 처럼 이 시나리오 전용으로 만든다. 실제 사람의 계정은 쓰지 않는다.
  - 기존 제품 구현을 먼저 찾아 쓴다(<후보 경로>).
  - 브라우저 · 녹화 시험은 `$CLAUDE_PROJECT_DIR/.claude/tools/reclock.sh run <이름> -- <명령>` 으로 돌린다.
완료 조건:
  - `node --test …` 와 `node server/test/scenario-<x>.e2e.mjs` 통과(출력 첨부).
  - 시드 `node scripts/seed-<x>-demo.mjs --reset` 이 여러 번 돌려도 같은 상태를 만든다.
보고(최종 메시지에 모두):
  1. 만든·고친 파일과 각 역할
  2. 시험 출력 요약
  3. 녹화용: 초기화 명령, 등장인물(계정·지어낸 이름), 화면 순서(사람이 누르는 단계마다 기대 화면), 보여 줄 만한 수치
  4. 공용 파일에 필요한데 손대지 않은 변경, 알려진 한계
```

- 녹화까지 에이전트에게 맡길 때는 `--estimate` 까지만 맡긴다. 유료 나레이션, 업로드, 게시, 커밋은 내가 한다.
- 에이전트가 띄운 서버는 끝날 때 끄게 한다. 남아 있으면 포트가 점유된다.
- 한 응답에서 여러 Bash 를 병렬로 부를 때 하나가 실패하면 나머지가 취소된다. 서버를 띄우는 명령은 따로 부른다.
