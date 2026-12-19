---
name: feature-ship-studio
description: >
  <YOUR_PRODUCT> 에 기능 하나를 "끝까지" 내보내는 작업 방식: 기존 구현 조사 → 계획 → 워크트리에서 구현(병렬 에이전트) →
  단위·HTTP E2E 시험 → 회귀 시험(사례 JSON·Playwright 카탈로그)에 반영 → change 의 OpenSpec 스펙 델타(한국어 Requirement/Scenario,
  e2e 증거 폴더 — Accept 때 archive 로 합쳐짐)에 반영 → 시험을 실행하면서 그 장면을 그대로 녹화해 나레이션 영상(구현 설명 · 데모 두 편) → 유튜브 일부 공개 →
  그 영상으로 튜토리얼 장 작성 → 제품 소개 페이지(기능 카드·영상 갤러리·영문판)에 반영 → 변경 기록·메모리 → 검수 요청까지.
  "구현하고 테스트까지", "회귀 테스트에 넣어", "스펙에 반영", "영상도 찍어", "작업과 함께 영상", "튜토리얼에 넣어",
  "제품 소개 페이지에 반영", "쭉 다 해", "끝까지 완주", "PoC 로 먼저 만들고 영상까지", "/feature-ship-studio" 같은 요청,
  또는 <YOUR_PRODUCT> 에 새 기능을 넣는 요청에는 일부만 말해도 이 절차로 묶음 전체를 챙긴다. 튜토리얼 사이트 전체·영문판
  전체를 새로 만드는 일은 tutorial-video-studio, 화면 녹화로 받은 검토 지적을 고치는 회차는 screen-review-ship,
  운영 배포는 service-deploy 를 쓴다.
---

# 기능 하나를 끝까지: 구현 · 시험 · 회귀 · 스펙 · 영상 · 튜토리얼 · 제품 페이지

이 팀의 기능 작업은 **코드만으로 끝나지 않는다.** 한 기능의 작업은 아래 아홉 칸을 모두 채워야 끝난다. 요청하는 사람은 "쭉 다 해",
"완주해"라고 말하며 중간에 묻지 않기를 바란다. 따라서 처음에 칸을 정하고, 마지막에 `scripts/ship_check.py`로 빈칸이 없는지 확인한다.

**접수 · 병합은 소프트웨어 공장으로 한다(`change-board` 스킬).**
- 요청 하나는 OpenSpec change 하나다. `bash .claude/tools/change/new-change.sh` 가 change 폴더 · 작업 트리 · 가지를 만든다.
- proposal 에는 사람이 한 말(원문)과 해석을 적는다. specs · design(ADR) · tasks · record.md 도 그 폴더에 둔다.
- 끝나면 `bash .claude/tools/change/review-request.sh <change 폴더>` 로 「검수 대기」를 걸고, PR 이 있으면 draft 를 푼다(`gh pr ready`).
- 병합 · archive · 운영 반영(deploy.json)은 PO 의 Accept 뒤 수집기가 한다. 에이전트가 스스로 `gh pr merge` 를 하지 않는다 —
  사람이 채팅으로 「병합해」라고 승인했을 때만 `change-board` 6절대로 병합한다.
- Accept 로 덮이지 않는 일(운영 SQL · 회사 사이트 main · 지우기 등)은 `bash .claude/tools/change/ask.sh new` 로 승인 요청을 올린다.
- 영상 ID · 시험 · 결정은 change 의 `record.md` 에 적는다.

| 칸 | 결과물 | 어디에(기본 모양) |
|---|---|---|
| 1 계획 | 기존 구현 대조, 범위, 시나리오 목록 | `docs/<feature>/plan.md` |
| 2 구현 | 코드, SQL 이주, 화면 | change 작업 트리(`new-change.sh` 가 만든 `<저장소>-<이름>`, `feat/<이름>` 브랜치) |
| 3 시험 | 단위 + HTTP E2E(실제 DB·실제 서버) | `server/test/*.test.js`, `*.e2e.mjs` |
| 4 회귀 | 판단 사례 JSON + Playwright 회귀 묶음 + 카탈로그 표 | `server/test/*-cases.json`, `e2e/tests/feature/*.spec.js`, `e2e/README.md` |
| 5 스펙 | change 의 스펙 델타(한국어 Requirement/Scenario) + 시험 증거 + 설계 노트(`docs/<feature>/design.md`의 날짜별 절) + 아키텍처가 바뀌면 **ADR**(그 change 의 `design.md`, Mermaid 그림) — 모두 같은 change · 브랜치에, archive 는 Accept 때 수집기가 | 작업 트리의 `openspec/changes/<이름>/specs/<service>_<feature>/spec.md`, 증거 `e2e/results/` |
| 6 영상 | **두 편 — 빠짐없이**: ① 구현 설명(문제 · 원인 · 구성도 · 흐름 · 새로 정한 것 · 설계와 달라진 것 · 검토에서 고친 것 · 시험, 그림과 슬라이드에 나레이션 추가) ② 데모(시험 시나리오를 실제 앱에서 녹화). 유튜브 일부 공개 → change 의 `record.md` 「## 영상」 절(보드 「영상」 칸) | 설명 `demo/explain/`, 데모 `demo/product/<slug>/`(제품 저장소) · 도구 `.claude/tools/video/` |
| 7 튜토리얼 | 따라 하기 장 하나(그림·영상 포함) | 사이트 `tools/<docs>/src/<chapter>.md` |
| 8 제품 페이지 | 기능 카드 + 영상 갤러리 카드 + 영문판 한 페이지 빌드 | 사이트 `contents/<product-page>.html`(+ `en/`) |
| 9 기록 | CHANGELOG, 메모리, 마무리 보고 | 저장소 `CHANGELOG.md`, 메모리 폴더 |

경로는 Node 서버 + 웹 앱 + 정적 사이트 구성에서 쓰는 기본 형태다. 스택이 다르면 **칸은 그대로 두고** 경로만 해당 환경에 맞게 바꿔
`ship.json`에 적는다. 대문자 `<YOUR_…>`는 회사가 한 번 정하는 값(설치할 때 바꾼다)이고, 소문자 `<feature>` · `<slug>`는 기능마다 정하는 값이다.

## 원칙: 각 판단은 여기서 나온다

- **시나리오 하나가 네 가지 결과물이 된다.** 계획에 적은 시나리오 하나에서 시험, 녹화, 스펙, 튜토리얼이 모두 나온다.
  - 시험: E2E 단계
  - 녹화: `record.mjs` 단계와 마크
  - 스펙: `#### Scenario:`의 WHEN/THEN
  - 튜토리얼: 「따라 하기」 단계

  따라서 시나리오는 처음부터 사람이 화면에서 따라 할 수 있는 말로 쓴다. 예: "정하윤이 채팅으로 안건을 부탁한다 → 한도에 걸린다 → 관리자가 올린다".
  넷이 어긋나면 "실제 동작과 더 먼 쪽"부터 고친다. 튜토리얼보다 스펙을, 스펙보다 시험을, 시험보다 실제 앱 동작을 기준으로 삼는다.
- **실제로 돌린 것만 보여 준다.** 영상은 실제 앱에서 시험을 실행할 때 찍는다. 수치·ID는 해당 실행에서 나온 값을 `NOTES.md`에 적는다. 지어낸 화면이나 숫자는
  튜토리얼을 따라 하는 사람을 막히게 한다.
- **기존 구현을 먼저 찾는다.** 회사 제품에 이미 있는 채팅방·알림·인계·스케줄·권한·MCP·스킬 같은 구현을 찾아 그 위에 기능을 더한다. 같은 것을 따로 만들지 않는다.
- **사람에게만 묻는다.** 질문은 로그인, 권한 때문에 막힌 배포, 공개 범위, 목소리 같은 취향에 한정한다. 그 밖의 사항은 합리적으로 결정해 계획 문서의 「결정」 칸에
  적고 진행한다. 요청한 사람이 중간에 질문하면(예: "중간에 바꾸면 정산은?") 답변에 그치지 말고 구현과 시험에도 반영한다.
- **공용 자원은 건드리지 않는다.**
  - 여러 사람이 함께 쓰는 개발 서버(에이전트 서버, LLM 프록시 등)나 공용 DB의 `public` 스키마에 새 서비스를 붙이지 않는다. 필요하면 사본이나 별도로 쓸 포트·스키마·역할을 만든다.
  - 다른 작업이 진행 중인 로컬 체크아웃에서는 커밋하지 않는다. 워크트리를 쓴다.
  - 비밀값은 출력하지 않는다. `.env`에서 환경변수로만 넘긴다.

## 0. 시작: change 와 칸 정하기 (5분)

요청 하나는 OpenSpec change 하나다. 채팅으로 받은 요청이면 `change-board` 스킬 2절대로 해석한 proposal 을 쓰고
`bash .claude/tools/change/new-change.sh --repo <저장소 경로> --name <이름> --title "<제목>" --request-file … --proposal-file …` 로 change · 작업 트리 · 가지를 한 번에 만든다
(대시보드에서 들어온 요청이면 오케스트레이터가 이미 만들어 두었다). 사람이 「계획 검토 후」라고 했으면 `--review-plan` 을 붙이고
proposal · spec · design 이 대시보드에서 승인될 때까지 구현하지 않는다(`change-board` 3절).

기능 계획 폴더에 `ship.json`을 만든다. 빈칸 확인 스크립트가 이 파일을 읽는다. 형식은 `references/ship-manifest.md`에 있다.
정할 사항은 다음과 같다.
- 기능 slug
- 워크트리 경로와 브랜치
- 스펙 ID `<service>_<feature>`. lowercase kebab, 프론트 레이어 이름(`ui`, `page`, `frontend`) 금지
- 영상 slug 목록. 시나리오마다 2~4분짜리 하나
- 튜토리얼 장 slug와 해당 장이 들어갈 부(CHAPTERS의 파트 이름)
- 제품 페이지 카드 위치

## 1. 계획

1. **대조표**를 만든다. 필요한 개념마다 "이미 있음(어디) / 비어 있음 / 이번에 할 것"을 적는다. 회사 제품의 서비스, 개발 사본, 공개 저장소 순서로 찾는다.
2. **시나리오 3~5개**를 쓴다. 등장인물(시험 계정), 데이터, 단계, 기대 결과를 적는다. 이것이 곧 녹화 대본의 뼈대다.
3. **단계(P0…Pn)**를 나눈다. 공통 핵심(P0~P1)은 내가 직접 맡고, 시나리오별 단계는 병렬로 나누어 진행한다.
4. **결정**을 적는다. "알아서 정해"라는 말을 들었으면 기본값을 고르고 그 이유를 한 줄로 적는다.

## 2. 워크트리와 구현

`references/worktree-and-agents.md`에 명령과 브리프 견본이 있다. 요점은 다음과 같다.
- **워크트리를 준비한다.** change 를 만들 때 `new-change.sh` 가 이미 `../<YOUR_PRODUCT_REPO>-<이름>`(가지 `feat/<이름>`)을 만들었다. 손으로 만들 일이 있으면 `git worktree add ../<YOUR_PRODUCT_REPO>-<feature> -b feat/<feature> <base>`.
  - `node_modules`는 심볼릭 링크로 연결하고 `.env`는 복사한다.
  - 서버마다 별도 포트를 할당한다(예: 서버 879x, Vite 519x).
  - 개발 서버의 백그라운드 루프(예약 작업·폴링)는 끈다. 공용 DB에서 다른 서버의 작업과 겹치지 않게 하기 위해서다.
  - 환경 설정은 scratchpad의 `<feature>-env.sh`로 묶는다. 키는 파일에서 읽고 출력하지 않는다.
- **SQL 이주**는 `server/sql/0NN_<feature>.sql`로 만든다. 번호는 기존 번호의 다음 번호를 쓰고, 여러 번 실행해도 결과가 같도록 작성한다(`create … if not exists`). 공용 개발 DB에 적용한 뒤
  적용 사실을 기록한다. 운영 DB에는 `service-deploy`의 절차(파일 · 시험 실행 · 사람 승인)에 따라서만 반영한다.
- **핵심을 먼저 직접 만든다**(공통 라이브러리·라우트·카드의 기본 틀). 그다음 시나리오별로 에이전트를 2~4개 띄운다. 각 에이전트에게 전달할 내용은 다음과 같다.
  - 담당 파일 목록. 공용 파일은 손대지 않거나 정해진 한 줄만 고친다
  - 전용 포트
  - 커밋 금지. 커밋은 내가 한다
  - 녹화용 **초기화 명령**, 화면에 보여 주기 적절한 시드 데이터, 녹화 단계 순서를 보고에 포함할 것
- 에이전트의 결과는 검토한 뒤 통합한다. 시험을 통과하면 단계마다 커밋하고, 커밋 메시지에 칸 번호와 작업 내용을 적는다.

## 3. 시험 (단위 + HTTP E2E)

`references/tests-and-regression.md`에 자세한 내용이 있다.
- **단위 시험**: 판단 로직(DSL·계산·분류)은 DB 없이 `node --test`로 시험한다.
- **HTTP E2E**(`*.e2e.mjs`): 실제 서버와 실제 DB를 대상으로 한다. 시나리오 단계를 그대로 API로 수행하고, 실패 메시지에 기대값과 실제값을 넣는다.
- **전체 시험을 병렬로 한꺼번에 돌리지 않는다.** 시간이 오래 걸리는 시험(브라우저를 띄우는 시험 등) 때문에 실행이 멈춘다.
  - 이번 기능의 시험과 관련 묶음만 이름을 지정해 실행한다.
  - 전체 시험이 필요하면 `--test-concurrency=1`로 백그라운드에서 실행하고, 완료 여부는 결과 파일로 판단한다.
- 결과 출력은 스펙 증거로 쓴다. `tee e2e/results/<name>.txt`로 바로 남기고, record.md 「## 시험」에 명령과 통과 수를 적는다.
- 브라우저 · 녹화 · 공용 포트를 쓰는 시험은 다른 세션과 겹치지 않도록 공용 잠금을 사용해 실행한다:
  `$CLAUDE_PROJECT_DIR/.claude/tools/reclock.sh run <이름> -- <명령>`.

## 4. 회귀에 넣기

- **판단 사례 JSON**(`server/test/<feature>-cases.json`): 입력, 기대 결정, 승인자를 한 줄씩 적는다.
  - 경계값을 반드시 넣는다(경계, 허용 오차, 그 끝, 바로 위). 정책·계산이 바뀌어 결정 결과가 달라지면 이 시험에서 실패한다.
  - 사례 수를 고정된 숫자와 비교하지 말고 카탈로그 길이와 비교한다.
- **Playwright 회귀 묶음**(`e2e/tests/feature/<feature>.spec.js`): 시나리오마다 `F-XX-NN` ID를 붙인다.
- **카탈로그 표**(`e2e/README.md` 「테스트 카탈로그」)에 절을 하나 추가한다. 형식은 `### N. <기능> (spec \`<service>_<feature>\`, 영상 \`<id>\`)`이고 요구사항·시험·단계·✅/◐/✗를 적는다. 「단계별 시험 수」 표도 고친다.
  ✗ 칸은 숨기지 말고 아직 채우지 못한 항목으로 표시한다.
- 작은 결함 하나를 고칠 때도 같은 규칙을 적용한다: 스펙 시나리오 하나 + 회귀 시험 하나(`F-XX-NN`).

## 5. 스펙에 반영

**설계 노트도 같은 PR로 git에 남긴다.** 해당 기능의 `docs/<feature>/design.md`에 날짜 절(변경 내용과 이유 · 구성 요소와 흐름 · 선택한 안과 제외한 안(D 번호) · 시험 ID)을
덧붙이거나 새로 만든다. 소프트웨어 공장은 그 change 의 proposal · specs · design · tasks · record 를 대시보드 「문서」에서 바로 보여 준다 — change 폴더에 없는 문서(설계 노트 등)는 record.md 에 경로를 적어 둔다.

**스펙은 이 change 의 스펙 델타로 쓴다.** 요청이 곧 change 이므로(0 절) 스펙은 `openspec/changes/<이름>/specs/<capability>/spec.md`(`## ADDED Requirements` ·
`## MODIFIED Requirements` — 꼴은 `change-board/references/spec-delta.md`)에 쓰고, Accept 때 수집기의 archive 가 `openspec/specs/<capability>/spec.md` 에 합친다.
`openspec/specs/` 를 손으로 고치지 않는다. 시험 증거(`e2e/results/`)는 스펙 폴더가 아니라 제품 저장소 `e2e/` 아래에 둔다.

**구현한 아키텍처는 ADR로도 같은 change 에 남긴다.** 상태를 두는 곳 · 작업을 수행하는 곳 · 권한 경계 · 외부 서비스 · 모델 선택과 실패 · 여러 사용자와 여러 대일 때의
동작 가운데 하나라도 바뀌었으면 그 change 의 `design.md`를 ADR로 쓴다(문구 · 화면 배치 · 시험만 바뀐 change 에는 작성하지 않는다).
Mermaid 클래스 다이어그램 · 시퀀스 다이어그램은 반드시 넣고, 작업을 수행하는 곳이 바뀌면 배포 그림을 넣고, 바뀌지 않았으면 「배포 변화 없음」을 쓴다. 그림은 `.claude/tools/check_mermaid.mjs`로 그려 확인한다.
Accept 때 수집기가 변경을 보관(`openspec/changes/archive/YYYY-MM-DD-<이름>/`)한다. `openspec/adr/README.md` 목록 한 줄은 검수 요청 전에 같은 브랜치에 넣는다. 견본 · 규칙 · 스키마 포크는
`references/design-and-adr.md`에 있다. 결정을 바꿀 때는 새 변경을 만들고 기존 design.md의 상태만 「대체됨」으로 변경.

`references/spec.md`에 스펙 견본과 규칙이 있다. 규칙의 원본은 스펙 저장소의 `openspec/config.yaml`이다.
- change 의 **작업 트리**(`new-change.sh` 가 만든 곳)에서 작업한다. 스펙 저장소가 제품 저장소와 다르면 그 저장소에도 같은 이름의 change 를 만든다. 푸시는 기능 브랜치에만 하고, main에는 하지 않으며 force push도 하지 않는다.
- 스펙 델타 안의 요구사항 형식은 다음과 같다(archive 뒤 `openspec/specs/<service>_<feature>/spec.md` 에 그대로 들어간다).
  - 새 능력이면 archive 가 `# 제목` · `## Purpose` 를 만든다 — 델타에는 요구사항만 쓴다.
  - `### Requirement:` 본문은 한국어 문장 안에 SHALL을 넣어 쓴다.
  - `#### Scenario:`는 `- **WHEN** … - **THEN** … - **AND** …`로 쓴다.
  - 내부 함수명·파일 경로·라인 번호는 쓰지 않고, 관찰할 수 있는 입력·출력·상태·오류만으로 서술한다.
- `e2e/README.md`에 실행 명령, 실행 환경, 「스펙 시나리오 ↔ 시험」 표를 적는다. 증거는 `e2e/results/`에 둔다(시험 출력, 영상 프레임 PNG).
- 제품 저장소 CHANGELOG에 그 change 경로(`openspec/changes/<이름>/`, archive 뒤에는 `openspec/changes/archive/…`)를 표시한다.
- 그 과정에서 사람이 내린 결정이나 내가 맡아서 판단한 내용은 결정 기록(`<YOUR_DECISIONS_REPO>`의 `docs/decisions/YYYY-MM.md`, `D-MMDD-NN`)에 한 항목으로 남긴다. 「」 안에는 사람이 실제로 한 말만 쓴다.

## 6. 영상: 시험을 돌리며 찍는다

**팀 규칙 — 기능마다 영상 두 편.** 스펙이나 구현을 마치면, 구현 방식을 아키텍처 그림과 함께 설명하는 영상과
데모 과정을 보여 주는 영상을 묻지 않고 만든다. 둘 다 유튜브에 일부 공개(구독자 알림 끔)로 올리고 change 의 `record.md` 「## 영상」 절에 적는다.

- **구현 설명 영상**: 설명 영상 도구 `.claude/tools/video/explain.py`는 장 영상 엔진(같은 폴더의 `build.py`)을 빌려 쓰고, 그림 · 대본은 제품 저장소 `demo/explain/`에 둔다.
  그림은 `diagrams/<slug>-*.html`(1920×1080) → PNG, 대본은 `scripts/<slug>.json`(@title · 슬라이드 · `cap:` 그림 · 시험 사진을 잘라 확대),
  먼저 무료 미리 보기 프레임을 확인 → 나레이션 · 렌더. 영상 작업은 기능마다 **서브에이전트**에 맡겨 토큰 사용량을 구현 · 검토와 구분해 측정한다
  (브리프 견본 `references/explain-demo-video-brief.md`). 유료 나레이션 · 업로드는 주 세션이 맡는다.
- **데모 영상**: `references/video.md`에 녹화기 사용법과 그동안 겪은 문제가 모두 정리되어 있다. 녹화 · 편집 도구는 `.claude/tools/video/`에 있다
  (녹화기 `rec.mjs`는 session · mark · until, 편집기 `edit.py`는 `--estimate` · `--frames` · `--narrate` — 설치 · 설정은 그 폴더의 README.md).

1. **녹화용 서버를 따로 둔다.** 기능 워크트리의 서버를 녹화 전용 포트로 띄우고, 프런트는 `vite build`로 만든 고정 빌드를 `vite preview`로 띄운다. 다른 에이전트가 같은 src를 고쳐도 HMR로 화면이 다시 그려지지 않게 하기 위해서다. 녹화 전에는 모든 시나리오의 reset을 실행한다. 다른 시나리오가 남긴 알림이 홈에 보이기 때문이다.
2. **`<slug>/record.mjs`를 쓴다.** 시나리오 E2E와 같은 단계를 화면에서 수행한다.
   - 녹화 세션은 `session()`으로 연다. 단계마다 `mark()`를 찍고, 기다릴 때는 `until()`을 쓴다.
   - 시작할 때 **초기화**한다. 이번 영상에서 만든 행을 지워 같은 장면을 몇 번이고 다시 찍을 수 있게 한다.
   - 대기가 길면 대기 전에 페이지를 미리 연다.
   - 녹화 중에도 단언(assert)한다. 기대한 화면이 나오지 않으면 해당 영상을 쓰지 않는다.
3. 실행 명령은 `$CLAUDE_PROJECT_DIR/.claude/tools/reclock.sh run <slug> -- env REC_LANG=ko WEB_URL=… API_URL=… node <slug>/record.mjs`다.
4. `sections.json`에 나레이션을 쓴다. 한 절에 1~3문장을 넣고, 속도는 8.5자/초로 잡는다. 영어 낱말은 소리 나는 대로 쓰고 `say`로 자막 표기를 되돌린다. `cut.json`에는 절마다 마크 구간을 적는다.
5. `python3 "$CLAUDE_PROJECT_DIR/.claude/tools/video/edit.py" <slug> --estimate --ko`로 무음 초안을 만든다(`--frames --ko` 로 절마다 프레임). 각 절의 중간 프레임을 PNG로 뽑아 **직접 본다**. 빈 화면, 잘린 결과, 개인정보가 없는지 확인한다.
6. `--narrate --ko`로 유료 나레이션(`<YOUR_NARRATOR>` 목소리, `<YOUR_VOICE_ID>`)을 붙여 최종본을 만든다. 이 단계는 **내가** 실행하고 에이전트에게 맡기지 않는다. `NOTES.md`에 실행한 작업, ID와 수치, 다시 만드는 명령, 작업 중 겪은 일을 적는다.
7. **업로드**는 업로드 전용 Chrome(원격 디버깅 포트 `<CHROME_DEBUG_PORT>`)으로 한다.
   - 업로드용 크롬에는 전용 프로필 하나를 따로 쓴다 · 공유 프로필을 쓰기 전에는 다른 세션에 알린다 · 닫을 때는 내가 연 탭만 닫는다.
   - 업로드는 `.claude/tools/video/upload.py`(속은 `tutorial-video-studio`의 `scripts/yt/upload.py`)로 하고, 기본 공개 범위는 **일부 공개**다. 결과는 `<slug>/youtube.json`.
   - ID는 프로그램으로 읽고 `tutorial-video-studio`의 `scripts/check_youtube_ids.py`로 확인한다.
   - 영상 사본은 제품 저장소 `docs/demo/`에 둔다. 원본 정리는 `video-cleanup`이 맡는다.
8. 업로드한 영상은 change 의 `record.md` 에 「## 영상」 절에 `- 데모: https://youtu.be/<ID>` · `- 설명: https://youtu.be/<ID>` 줄로 적는다(수집기가 읽어 보드 「영상」 칸에 넣는다 — `change-board/references/record.md`).

## 7. 튜토리얼 장

`references/tutorial-and-product-page.md`에 사이트 경로와 명령이 있다.
- 사이트는 **scratchpad의 사이트 worktree**(`git -C <YOUR_WORKSPACE>/<YOUR_SITE_REPO> worktree add --detach <scratch>/site-wt origin/main`)에서 고친다.
  다른 작업이 진행 중인 로컬 checkout은 건드리지 않는다.
- `tools/<docs>/src/<chapter>.md`를 쓴다.
  - 첫 줄은 `# 제목`, 다음 줄은 `> 한 줄 요약`이다.
  - 본문은 「무엇을 · 왜 · 따라 하기(`<ol class="steps" markdown="1">`) · 확인 문제(`<details class="answer" markdown="1">`)」 순서로 쓴다.
  - 따라 하기 단계는 녹화 단계와 같게 한다. 그림은 녹화 프레임에서 잘라 `img/<chapter>-*.webp`(폭 1600)로 넣는다.
- `build.py`의 `CHAPTERS`에 `(slug, 부)`를 추가한다. 영상은 `videos.json`(`{slug: {id, len}}`)에 넣고, 파일이 없으면 새로 만든다.
- 빌드는 `python3 tools/<docs>/build.py`(영문은 `… build.py en`)로 하고, 빌드 결과 HTML도 함께 커밋한다. `sitemap.xml`에 장 URL을 넣는다.
- 영문판(`src-en/`, `videos-en.json`, 영어 모드 화면)은 영문 요청이 있거나 같은 날 영문 제품 페이지를 고칠 때 만든다.
  만들지 않으면 보고에 "영문판 미반영"이라고 적는다.

## 8. 제품 소개 페이지

- `contents/<product-page>.html`에서 다음을 고친다. 형식은 인접한 항목을 그대로 복사한다.
  - 기능 목록(`#features`)의 해당 기능 카드에 한 줄 기능 항목과 영상 링크 `<a href="#v-<id>">▶ 제목</a>`를 넣는다.
  - 영상 갤러리(`#videos`)의 해당 묶음에 카드 `<div … id="v-<id>"><button … data-yt="<id>">…`를 넣는다.
- **머리 버튼은 4개까지**: 히어로와 마무리(Call Action) 줄의 버튼은 각각 4개를 넘기지 않는다. 넘으면 중요도 순으로 남긴다 — ① 바로 써 보기(설치·내려받기·시작하기) ② 따라 하기(튜토리얼) ③ 도입 경로(교육·문의) ④ 그 밖의 항목. 같은 목적지로 가는 버튼은 하나로 묶는다(예: 서버 설치와 데스크톱 앱은 「설치하기」 하나로 묶고, 해당 구역 안에서 나눈다). 「영상 보기」처럼 페이지 안의 구역으로 이동하는 버튼은 먼저 뺀다.
- 영문판은 **그 한 페이지만** 빌드한다. 사이트의 번역 도구로 이번 페이지의 조각만 번역해 합치고 해당 페이지만 다시 만든다.
  **전체 일괄 적용은 하지 않는다.** 다른 페이지의 번역되지 않은 한국어가 섞인다. 영어로 다시 찍은 영상은 영문 영상 대응표(`{한국어 ID: {en_id}}`)에 넣는다.
- SEO 도구가 `sitemap.xml`을 다시 쓰면 영문(`/en/`) 항목이 빠질 수 있다. 도구를 실행했다면 영문 항목이 남아 있는지 확인한다.
- **공유 미리보기**: 새 제품 페이지를 만들거나 페이지의 한 줄 가치(히어로 문장)가 바뀌면 메타 title을 `제품명 — 한 줄 가치`로 맞추고
  공유 카드(1200×630 JPG, 한국어·영문)를 다시 만든다. 강점이 드러나는 실제 화면을 넣고, 만든 카드는 직접 열어 본다.
- 웹사이트 푸시 권한은 미리 받아 둔다. 사이트 worktree에서 커밋하고 `origin main`으로 푸시하며, 원격 변경으로 뒤처지면 rebase 후 다시 푸시한다. 푸시한 뒤 라이브 페이지(`https://<YOUR_DOMAIN>/…`)에서 iframe·카드의 ID를 확인한다.

## 9. 기록과 마무리

- 제품 저장소 `CHANGELOG.md`의 `[Unreleased] › 추가`에 기능을 적는다. 사용자에게 보이는 동작, 설계 문서 경로, 측정값을 넣는다. 릴리스 태그는 사람이 승인할 때만 붙인다.
- 메모리: 기능마다 파일 하나를 둔다. 위치, 실행 환경, 다시 만드는 명령, 영상 ID, 주의할 점을 적고 `MEMORY.md`에 한 줄을 넣는다. 기존 파일이 있으면 해당 파일을 고친다.
- `python3 $CLAUDE_PROJECT_DIR/.claude/skills/feature-ship-studio/scripts/ship_check.py <ship.json>`을 실행한다. ✗가 남으면 해당 항목을 채우거나, 채우지 못하는 이유를 보고에 적는다.
- **끝은 병합이 아니라 검수 요청이다.** 작업 트리에서 커밋한 뒤 `bash .claude/tools/change/review-request.sh <작업 트리>/openspec/changes/<이름>`(PR 이 있는 저장소는 `gh pr ready` 까지)으로 「검수 대기」에 올린다. 병합 · archive 는 사람이 대시보드에서 Accept 하면 수집기가 한다(`change-board` 4 · 6절).
- 보고는 짧게 쓴다. 영상 링크, 커밋(저장소·브랜치·해시), 시험 결과(통과 수와 실패 시 출력), 스펙 경로, 튜토리얼·제품 페이지 URL, 남은 작업(권한 때문에 막힌 배포, 미반영 영문판)을 넣는다.
- 한국어 글(스펙 · 튜토리얼 · 나레이션 · 보고)은 팀이 정한 다듬기 도구(예: codex)로 다듬고, 「」 · 백틱 · ID · 표가 그대로인지 확인한다.

## 순서 감각

칸 1→2→3은 순서대로 진행한다. 영상은 시험 시나리오가 실제로 통과한 **직후**에 찍는다. 이때는 데이터·서버·마크에 대한 감각이 생생하다.
스펙과 회귀는 녹화가 진행되는 동안(백그라운드) 작성한다. 튜토리얼은 최종 영상과 프레임이 나온 뒤 쓴다. 영상 ID와 그림이 들어가기 때문이다.
제품 페이지와 영문판은 마지막에 한 커밋으로 묶는다.
시나리오가 여러 개면 각각 2~6을 진행하고, 7·8은 모아서 한 번에 한다.

## 본보기

`references/worked-example.md`: 이 방식으로 한 세션에서 연이어 진행한 두 기능(요금제·과금 → 정책 가드레일 PoC)의 칸별 기록과 작업 중 겪은 일.
원본 회사에서 실제로 있었던 일을 회사 고유 이름을 빼고 옮긴 것이다.
