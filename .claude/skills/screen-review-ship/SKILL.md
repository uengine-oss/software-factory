---
name: screen-review-ship
description: >
  <YOUR_PRODUCT> 화면을 녹화한 영상(.mov/.mp4, 말로 지적하는 검토 영상)을 받으면 그 지적을 고치고 끝까지 내보내는
  한 바퀴: 녹화 한 편 = change 하나(new-change.sh --attach) → 녹화 읽기(로컬 받아쓰기 + 장면 사진) → 지적 목록 →
  작업 트리에서 구현(병렬 에이전트) → 단위 · Playwright 시험 → 회귀 → change 의 스펙 델타 → 의사결정 기록(docs/decisions) →
  튜토리얼 → 검수 요청(「검수 대기」) → 사람의 Accept(또는 채팅 「병합해」) 뒤 병합 · 운영(<YOUR_PROD_URL>) 반영 · 확인 → 결과 보고서. "이 녹화 보고 고쳐", "화면 기록 …mov", "영상 기반으로 개선", "녹화만 넘기면 바로 개선",
  "검토 영상 반영", 데스크톱의 「화면 기록」 파일 경로만 보내는 메시지, "/screen-review-ship" 에 사용한다. 이전 회차에서
  하다 만 일(보류된 PR · 배포 · 튜토리얼 영상 업로드)도 같은 바퀴에서 이어서 한다.
---

# 녹화 한 편 → 개선 → 운영까지

검토자는 화면을 녹화하며 말로 지적한다("이건 전달받은 산출물로", "여기 폭을 낭비해요"). 녹화 파일을 넘기는 것은
곧 **"이 지적을 고쳐서 시험 · 스펙 · 결정 기록 · 튜토리얼 · VM · 운영까지 반영하고 보고해"**라는 요청이다(팀 규칙).
중간에는 묻지 않는다. 로그인 · 권한 문제로 막힌 경우와 사업 결정이 필요한 경우에만 묻는다.

**접수 · 병합은 소프트웨어 공장으로 한다(`change-board` 스킬).**
- **새 일**이면 녹화에서 받아쓴 말을 원문으로 두고 해석을 붙여 `bash .claude/tools/change/new-change.sh --repo <저장소> --name <kebab> --title … --request-file <받아쓴 글> --proposal-file <원문 + 해석>` 로 change 를 만들고, 위치를 사람에게 알린다.
- **진행 중인 change 에 이어지는 지적**이면 그 change 의 proposal 에 원문과 해석을 덧붙인다. 녹화 · 장면은 그 저장소 안에서 `python3 .claude/tools/change/attach.py --change <이름> <녹화> <장면…>` 로 드라이브에 붙인다.
- 보드 · 대시보드 · 내 도구 같은 단순 작업은 change 없이 main 에서 한다(`change-board` 7절).
- 일을 마치면 `bash .claude/tools/change/review-request.sh <change 폴더>` 를 실행한다. 그러면 「검수 대기」가 되고, PR 은 draft 를 푼다.
- **병합은 PO 가 대시보드에서 Accept 하거나 채팅으로 승인할 때만 한다.** Accept 하면 수집기가 병합 · archive · deploy.json 반영을 한다.
  에이전트가 스스로 `gh pr merge` 를 하지 않는다(채팅 승인을 받았을 때만 `change-board` 6절대로 병합).
- 운영 SQL · 회사 사이트 main · 지우기처럼 Accept 로 덮이지 않는 일은 `bash .claude/tools/change/ask.sh new` 로 승인 요청을 올린다.

**이 스킬은 지휘자다.** 녹화에만 해당하는 일(1 읽기 · 2 지적 목록 · 튜토리얼 VM 개발 서버 · 운영 확인)은 여기서 하고,
나머지 칸은 기존 스킬을 불러 그 절차를 따른다. 같은 절차를 여기에 다시 적지 않는다 — 수정할 때도 원래 스킬을 고친다.

| 칸 | 결과물 | 쓰는 스킬 · 도구 |
|---|---|---|
| 1 읽기 | 받아쓴 말(시각), 말한 시각의 화면 | 이 스킬의 `scripts/read_recording.sh` · `frames_at.sh` |
| 2 지적 목록 | 시각 · 화면 · 말 · 해석 · 고칠 곳 · 결정 | 이 스킬(아래 2) |
| 3 구현 | 기능 브랜치 커밋 | **`feature-ship-studio`** 칸 2(`references/worktree-and-agents.md` — 작업 트리 · 병렬 에이전트 브리프) + 아래 3 |
| 4 시험 · 회귀 | 단위 + Playwright(VM) + 빌드 | **`feature-ship-studio`** 칸 3 · 4(`references/tests-and-regression.md`), 스펙 저장소에 E2E 시험 스킬이 있으면 해당 SKILL.md를 읽고 따른다 + 이 스킬의 `scripts/devserver/start.sh` |
| 5 스펙 | OpenSpec 요구사항/시나리오 + 설계 노트(`docs/<기능>/design.md`) + 아키텍처가 바뀌면 ADR(OpenSpec 변경의 `design.md` + Mermaid 그림, feature-ship-studio 칸 5) | **`feature-ship-studio`** 칸 5(`references/spec.md`), 큰 변경은 스펙 저장소의 OpenSpec 스킬(`openspec-propose` → 병합 전 검증 → `openspec-sync-specs`) |
| 5' 결정 기록 | `docs/decisions/YYYY-MM.md` D-MMDD-NN | 아래 5 |
| 6 튜토리얼 · 영상 | 해당 장의 글 · 그림 · 장 영상 + **기능마다 구현 설명 · 데모 영상 두 편 → 유튜브 → change `record.md` 「영상」 줄**(feature-ship-studio 칸 6) | **`tutorial-video-studio`**(장 영상 · 업로드), 기능 소개 영상은 **`feature-ship-studio`** 칸 6(`references/video.md`) |
| 7 VM | 튜토리얼 VM 프런트 | 이 스킬의 `scripts/vm-deploy.sh` |
| 8 운영 | 검수 요청 → Accept(사람) → 수집기가 병합 · 반영 → 배포 · 스모크 확인 | 프런트는 이 스킬의 `scripts/prod-verify.sh`, 백엔드 · 매니페스트 · 운영 SQL은 **`service-deploy`** |
| 8' 품질 | 병합 전 검토 회차: 1차(새 문맥 · diff만) → 수정 → 확인 검토(같은 검토자 · 수정한 커밋만) → 최종 검토, 지적 사항이 없을 때까지 반복 | 검토 에이전트, 변경이 크거나 보안 · 권한을 수정하면 **`code-review`**도 실행 |
| 9 보고 · 점검 | 결과 보고서 + 메모리 | **`feature-ship-studio`**의 `scripts/ship_check.py <ship.json>`로 빈칸 확인(이번 회차에 해당하지 않는 칸은 `{"skip": "이유"}`) + 아래 9 |

한국어 글(스펙 · 결정 · 튜토리얼 · 나레이션)은 팀이 정한 다듬기 도구(예: codex)로 다듬고, 「」 · 백틱 · ID · 표가 그대로인지 확인한다.

## 이 회사 값 (설치 때 한 번 정한다)

| 값 | 뜻 | 쓰는 곳 |
|---|---|---|
| `<YOUR_PRODUCT_REPO>` | 화면(프런트) 저장소, `<YOUR_GITHUB_ORG>/<YOUR_PRODUCT_REPO>` | 작업 트리, `prod-verify.sh`의 `PROD_FRONT_REPO` |
| `<YOUR_PROD_URL>` | 운영 화면 주소(예: `https://<YOUR_TENANT>.<YOUR_DOMAIN>`) | `prod-verify.sh`의 `PROD_URL` |
| `<YOUR_TUTORIAL_VM>` | 튜토리얼 촬영 · 시험용 설치본(VM 또는 스테이징)의 게이트웨이 주소 | `devserver/`의 `VM_GATEWAY`, `vm-deploy.sh` |
| `<YOUR_SPEC_REPO>` | OpenSpec 스펙 저장소 | 칸 5 |
| `<YOUR_DECISIONS_REPO>` | 결정 기록 저장소(`docs/decisions/`) | 칸 5' |
| 시험 계정 파일 | Playwright가 읽는 시험 계정 목록(저장소 밖, 예: `~/.config/<YOUR_PRODUCT>/test-accounts.json`) | 칸 4 |

스크립트는 이 값을 환경 변수로 받는다. 각 스크립트 상단 주석에 변수 이름이 있다. `.env`나 셸 설정에 넣어 두고 사용한다.

## 1. 녹화 읽기

```bash
K=$CLAUDE_PROJECT_DIR/.claude/skills/screen-review-ship/scripts; W=<scratchpad>/rec-<시각>
$K/read_recording.sh "<녹화 파일>" $W          # 소리 → 로컬 whisper(medium, 한국어) → transcript.txt, 장면 사진
$K/frames_at.sh "<녹화 파일>" $W 4 10 20 …       # 말한 시각마다 화면 한 장(scale 1200)
```

- 받아쓰기에는 로컬 `openai-whisper`(python3, 모델은 `~/.cache/whisper`)를 사용한다. 키도 네트워크도 필요 없다(처음 한 번은 모델을 내려받는다). 4분 분량의 녹음은 1분 안에 처리한다.
- 받아쓴 글에는 오류가 있다("넋지키만" = "넘기기만"). **화면과 대조하며 읽는다.** 말한 시각 앞뒤의 화면을 함께 본다.
- 화면은 폭을 1200으로 줄여 본다. 레티나 원본(3456×2234 등)을 그대로 읽지 않는다.

## 2. 지적 목록

지적마다 한 줄로 정리한다: `시각 | 화면(주소) | 한 말(인용) | 해석 | 고칠 곳(파일) | 결정`. 애매한 말("어떻게 하는 게 좋을지 모르겠는데…")은
합리적인 안을 골라 결정 기록에 **위임 판단**으로 적는다. 고칠 곳은 문구로 찾는다:
`grep -rlF '<화면 문구>' src` — 문구가 로케일 파일(예: `src/locales/ko.json`)에 있으면 해당 키로 이어서 찾는다.

## 3. 구현 — `feature-ship-studio` 칸 2 를 따른다

먼저 Skill 도구로 `feature-ship-studio`를 불러 `references/worktree-and-agents.md`(작업 트리 · 병렬 에이전트 ·
브리프 견본)를 따른다. 이번 회차에서 추가로 지킬 사항:

- 녹화 한 편 = change 하나(지적이 서로 다른 기능에 걸치면 기능마다 change 하나). `change-board` 스킬 2절대로 「## 요청」에는 녹화 파일 경로와
  받아쓴 말 원문을, 해석에는 2의 지적 목록을 넣어 `bash .claude/tools/change/new-change.sh --repo <저장소 경로> --name <이름> --title "<제목>" --request-file … --proposal-file … --attach <녹화 파일>` 로 만든다.
  작업 트리(`<저장소>-<이름>`, 가지 `feat/<이름>`)도 이때 생긴다. `node_modules`는 이미 설치된 다른 작업 트리의 것을 심볼릭 링크로 연결한다. 다른 작업이 진행 중인 로컬 체크아웃 · 튜토리얼 트리에서는 커밋하지 않는다.
- 병렬 에이전트는 **화면(파일)이 겹치지 않게** 작업을 나누고, 공통 브리프 파일 하나와 갈래별 브리프를 전달한다. 포함할 사항: 녹화
  장면 경로와 인용, 고칠 파일 · 수정하지 말아야 할 파일, 포트(5301+, `lsof`로 확인), 시험(아래 4), 커밋 금지, 로케일은 **자기
  키만 부분적으로 편집**, 전체 빌드 금지(셋이 동시에 실행하면 맥이 멈춘다 — 합친 뒤 한 번만 실행한다).
- 한 갈래가 만든 도구(라벨 · 미리보기 등)를 다른 갈래에서 사용하면 cherry-pick 하도록 알린다(같은 것을 두 번 만들지 않도록 한다).

## 4. 시험 · 회귀 — `feature-ship-studio` 칸 3 · 4

`references/tests-and-regression.md`를 따른다(판단 로직은 분리해 단위 시험, 지적마다 Playwright `F-XX-NN`, 카탈로그).
화면 저장소에서는 대략 다음과 같이 실행한다(명령 이름 · 환경 변수는 제품의 Playwright 설정에 맞춘다):

```bash
K=$CLAUDE_PROJECT_DIR/.claude/skills/screen-review-ship/scripts
npm run test:unit        # main 에 이미 있는 실패는 목록으로 적어 두고 새 실패만 본다
NODE_OPTIONS=--max-old-space-size=8192 npm run build
VM_GATEWAY=<YOUR_TUTORIAL_VM> $K/devserver/start.sh $PWD 5297 5299   # VM 에 붙은 개발 서버(배포 없이) — 포털 :5297, 휴대폰 웹 :5297/m/
$CLAUDE_PROJECT_DIR/.claude/tools/reclock.sh run rev-<MMDD> -- env BASE_URL=http://127.0.0.1:5297 \
  ACCOUNTS_FILE=<시험 계정 파일> npx playwright test playwright/e2e/<묶음>
$K/devserver/start.sh stop 5297 5299
```

- 런타임 설정(`window._env_`, 기능 플래그)은 `addInitScript`로 대입을 가로채 바꾼다. 문서 요청을 `page.route`로 가로채면
  Chrome의 사설망 접근 검사가 localhost→VM 호출을 막아 로그인이 멈출 수 있다.
- 시험에서 생성한 데이터는 지운다(VM은 튜토리얼 촬영 환경이다). 화면 사진을 **직접 본다**(폭 390 포함). 개발 서버는 종료한다.

## 5. 스펙 — `feature-ship-studio` 칸 5 + OpenSpec 스킬, 결정 기록

- `references/spec.md` 규칙과 저장소의 `openspec/config.yaml`을 따른다. 스펙은 3에서 만든 change 의 **스펙 델타**
  (`openspec/changes/<이름>/specs/<service>_<feature>/spec.md` — `change-board/references/spec-delta.md`)에 같은 작업 트리에서 쓴다.
  화면에서 시작한 변경도 스펙 이름은 연결된 백엔드 기능을 기준으로 정한다(`<service>_<feature>` — `frontend_`/`ui_` 금지).
  스펙 저장소가 제품 저장소와 다르면 그 저장소에도 같은 이름의 change 를 만든다. 메인 스펙(`openspec/specs/`)은 Accept 때 archive 가 합친다.
- 설계 노트(`docs/<기능>/design.md`의 날짜별 절)를 같은 브랜치에 넣고, 아키텍처가 바뀌었으면 그 change 의 `design.md`를 ADR로 쓴다 — Mermaid 클래스 · 시퀀스 그림(작업을 수행하는 곳이 바뀌면 배포 그림),
  `feature-ship-studio/references/design-and-adr.md`. 소프트웨어 공장 대시보드 「문서」에 그대로 보인다.
- 녹화 파일과 장면 사진은 change 이름으로 된 드라이브 폴더에 올린다(`python3 .claude/tools/change/attach.py --change <이름> --title "<제목>" <경로>…` — 마지막 줄 JSON 의 주소를 proposal 「첨부」 줄에 적는다).
- 결정: `<YOUR_DECISIONS_REPO>`의 `docs/decisions/YYYY-MM.md` 맨 위 날짜 절(결정한 사람(역할) · 근거 · 반영)에 `### D-MMDD-NN` — 결정(사람의 말을 인용할 때는
  **실제 발언만** 「」로 표기) · 세부(위임 판단) · 함께 고친 결함 · 상태(PR 번호)를 적는다. 쓰기 직전에 pull 해서 그날의 마지막 번호를 다시 확인한다.

## 6. 튜토리얼 · 영상 — `tutorial-video-studio`

Skill 도구로 `tutorial-video-studio`를 불러 장의 글 · 그림 · 장 영상 · 업로드 절차를 따른다. 이번 회차에서는:
사이트 작업 트리는 `git -C <YOUR_WORKSPACE>/<YOUR_SITE_REPO> worktree add --detach <scratchpad>/site-wt origin/main`,
튜토리얼 원문은 `tools/<docs>/`(`src/*.md`, `videos.json`, `python3 tools/<docs>/build.py`), 장 영상은 `.claude/tools/video/build.py`(장 영상 엔진)로 만들고
업로드는 원격 디버깅 포트 `<CHROME_DEBUG_PORT>`의 업로드 전용 Chrome으로 한다 —
업로드용 크롬은 전용 프로필 하나를 따로 사용한다 · 공유 프로필을 쓰기 전에는 다른 세션에 알린다 · 닫을 때는 자신이 연 탭만 닫는다.
그림은 VM에 반영한 뒤 찍는다. 새 기능을 따로 소개하는 영상이 필요하면 `feature-ship-studio` 칸 6(`references/video.md`)을 따른다.

## 7. 튜토리얼 VM 반영

```bash
cd <튜토리얼 프런트 트리> && git cherry-pick <커밋들>     # 튜토리얼 전용 커밋이 있는 트리에 얹는다
$K/vm-deploy.sh <튜토리얼 프런트 트리>                       # 빌드 → overrides 폴더 → 컨테이너 재시작 (환경 변수는 스크립트 머리)
```

반영한 뒤 같은 Playwright를 VM 화면(`BASE_URL=<YOUR_TUTORIAL_VM>`)에서 한 번 더 실행한다.

## 8. 운영(<YOUR_PROD_URL>) 반영 — 프런트는 여기, 그 밖은 `service-deploy`

- 녹화를 전달하는 것은 구현부터 검수 요청까지 하라는 지시다. 검수 요청 전에 검토를 진행한다: 1차에는 새 문맥에서 시작하는 검토 에이전트에게 결론 없이 패치 원문과 스펙 · 카탈로그 절만 주고,
  수정한 뒤 **같은 검토자**에게 수정한 커밋만 보여 주어 확인 검토, 그다음 최종 검토를 받는다 — 「깨끗함」이 나올 때까지 반복한다. 지적 사항을 수정할 때마다 시험을 추가하고 PR 본문에
  「독립 검토 N번」과 회차별 지적 사항 · 수정한 커밋을 적는다. 변경이 크거나 보안 · 권한을 수정하면 `code-review`도 실행한다.
- **병합은 검수로 한다.** 검토가 깨끗해지면 작업 트리에서 커밋 → `bash .claude/tools/change/review-request.sh <작업 트리>/openspec/changes/<이름>` → PR 이 있으면 `gh pr ready`.
  사람이 대시보드에서 Accept 하면 수집기가 archive · 병합하고(`change-board` 6절), 병합된 main 은 저장소 CI 가 배포한다(아래 prod-verify 로 확인).
  에이전트가 스스로 `gh pr merge` 를 하지 않는다. 채팅으로 「병합해」라고 승인받았을 때만 `change-board` 6절대로 archive 커밋 → 병합한다
  (archive 없이 병합하면 보드에 「스펙 반영 대기」로 남는다). 검수 뒤 충돌이 나면(보드 「병합 실패 · 충돌」) main 을 합치고 시험한 뒤 바로 병합한다.
  권한 검사기가 「검토 없는 병합」으로 차단하면 **우회하지 말고** 보고서에서 한 줄로 묻는다.
- 프런트 확인: `PROD_URL=<YOUR_PROD_URL> PROD_FRONT_REPO=<YOUR_GITHUB_ORG>/<YOUR_PRODUCT_REPO> $K/prod-verify.sh <병합 sha> '<바뀐 번들 문자열>'`
  (headSha로 배포 실행 · 스모크 · 롤백 결과 · 번들 문자열 확인).
  배포 워크플로가 스모크 실패 시 배포 전 이미지로 **자동 롤백**하도록 설정되어 있다면, 스모크 잡만 다시 실행해도 이전 이미지를 시험할 뿐이다.
  원인이 브라우저 설치(apt · DNS)에 있으면 `gh run rerun <id>`로 실행 전체를 다시 돌린다.
- 백엔드 · 매니페스트(`<YOUR_DEPLOY_REPO>`) · 게이트웨이 · 운영 SQL이 포함되면 Skill 도구로 `service-deploy`를 불러 해당
  순서를 따른다(앱 CI → GitOps → Argo CD). 운영 DB SQL · RLS는 **파일로만** 작성하고 사람의 승인을 받으며, 운영 시험은 시험 계정으로만 진행한다.

## 9. 결과 보고서 · 빈칸 점검

`references/ship-review-round.json`을 회차 폴더에 복사해 채우고 `python3 $CLAUDE_PROJECT_DIR/.claude/skills/feature-ship-studio/scripts/ship_check.py
<ship.json>`로 빈칸을 확인한다(이번 회차에 해당하지 않는 칸 — CHANGELOG · 제품 페이지 등 — 은 `{"skip": "이유"}`). 이어서 대화에 보고서를 쓴다
(요청자는 다른 기기에서도 보고서를 본다):
1. 한 줄 결론(운영에 무엇이 반영되었는가)
2. 지적 ↔ 반영 표: `시각 | 지적(인용) | 바꾼 것 | 확인(시험 ID · 사진)`
3. 함께 고친 결함
4. 시험 결과(통과 수, 실패는 출력 그대로 기록하고 기존 실패와 구분)
5. 반영: PR · 커밋 · VM · 운영 번들 · 스모크 · 스펙 · 결정 D 번호 · 튜토리얼 URL · 영상
6. 막힌 일 / 다음 회차로 넘긴 일(이전 회차에서 이어 온 일 포함)

메모리: 회차마다 파일 하나(`ux-review-MMDD.md` 형식)에 위치 · PR · 주의할 점을 적고, MEMORY.md에 한 줄로 기록한다.

## 순서 감각

1 → 2는 빠르게 진행한다(10분 안). 3은 지적을 화면별로 묶어 병렬로 진행한다. 4의 시험이 통과하면 7(VM)과 5(스펙 · 결정)를 함께 진행하고,
8(운영)은 VM 확인 뒤에 진행한다. 6(튜토리얼 그림)은 VM 화면이 바뀐 뒤 찍는다. 이전 회차에서 막혀 있던 일(업로드 · 보류 PR)은
이번 회차의 8 · 9 사이에 다시 시도하고 결과를 보고서에 적는다.
