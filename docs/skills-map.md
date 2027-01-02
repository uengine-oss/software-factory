# 스킬 · 자산 지도

> 「우리가 일하는 방식」의 각 단계에서 어떤 스킬(절차서), 도구(스크립트), 기록(메모리 · 저장소)을 쓰는지 정리한 지도입니다. 무언가를 바꿔야 할 때 수정할 곳을 찾는 데 활용합니다.

이 문서는 원래 회사가 정리한 「스킬 · 자산 지도」를 이 템플릿에 들어 있는 스킬과 change 모델(요청 1건 = OpenSpec change 1건)에 맞춰 다시 쓴 것입니다.
작업 흐름은 [우리가 일하는 방식](how-we-work.md)에, 설치와 첫 사용 안내는 [이식 튜토리얼](tutorial/README.md)에 있습니다.

## 실행 흐름

```mermaid
flowchart TB
  U[사람의 말 · 녹화] --> CB{{change-board 스킬<br/>오케스트레이터 절차}}
  DASH[대시보드<br/>새 요청 · 승인 · Accept] --> EV[(구글 시트<br/>「받은 사건」 탭)]
  EV --> COL[수집기 collect.py<br/>1분마다 schedule.py]
  COL --> IB[(inbox.jsonl)]
  IB --> W[watch.sh 감시]
  W --> CB
  CB --> NC[new-change.sh<br/>change · 작업 트리 · feat/이름]
  NC --> FSS[feature-ship-studio<br/>기능 묶음 아홉 칸]
  NC --> SRS[screen-review-ship<br/>녹화 한 바퀴의 지휘자]
  SRS --> FSS
  FSS --> TVS[tutorial-video-studio<br/>튜토리얼 · 장 영상 · 유튜브]
  FSS --> REPO[저장소 스킬<br/>openspec-* · e2e-tests]
  FSS --> T2[영상 도구<br/>그림 · 녹화 · 편집 · 업로드]
  FSS --> RR[review-request.sh<br/>검수 대기]
  RR --> CH[(저장소의 change 폴더<br/>openspec/changes)]
  CH --> COL
  COL --> SH[(구글 시트<br/>변경 · 문서 · 정보 · 역할)]
  SH --> DASH
  COL -->|Accept| MG[archive · 병합]
  CB -.->|운영 반영 · 켜면 Accept · 아니면 채팅 승인| SD[service-deploy<br/>운영 배포 · SQL]
  AX[software-factory 스킬<br/>초기 설정] --> DR[install/doctor.sh 점검]
  FSS --> MEM[(메모리 · 결정 기록)]
```

스킬은 절차를 적은 문서이고, 실제 일은 스킬에서 호출하는 도구가 수행합니다. 같은 절차를 두 곳에 적지 않습니다. 예를 들어
`screen-review-ship`은 구현 · 시험 · 스펙 칸을 직접 적지 않고 `feature-ship-studio`를 불러 그 절차를 따르며, change 생성과 검수 요청은 `change-board` 절차를 따릅니다. 수정할 때도 해당 절차가 정의된 스킬을 고칩니다.
훅은 SessionStart의 `load-env.sh` 하나뿐입니다. 요청과 진행 상황은 훅이 아니라 수집기가 저장소의 change 폴더에서 읽어 시트에 씁니다.

## 스킬 — 템플릿에 들어 있는 것(`.claude/skills/`)

Claude Code는 `.claude/skills/<스킬>/SKILL.md`를 자동으로 찾습니다. 사람이 `/<스킬 이름>`으로 부르거나, 요청 내용이 스킬 설명과 맞으면 Claude가 골라 씁니다.
[스킬 · 도구 목록](skills-index.md)은 같은 스킬을 등급별로 나누어 보여 줍니다. 등급 1(아래 「일하는 고리」 표)은 일하는 방식의 중심이므로 회사에 맞게 꼭 고쳐 쓰고, 등급 2(나머지 세 표)는 그대로 써도 됩니다.

### 일하는 고리 — 요청에서 운영 · 영상까지

| 스킬 | 언제 | 하는 일 | 결과물 | 우리 회사에 맞출 곳 |
|---|---|---|---|---|
| `change-board` | 늘(회차 시작 · 채팅 요청 · 감시 줄 「change 보드: …」) · 「change 만들어」 「검수 요청」 「감시 시작」 | 오케스트레이터 절차입니다. 요청 1건을 change 1건으로 만들고(해석 proposal → `new-change.sh` → 위치 알림), 곧바로 구현하거나 계획 검토 승인을 기다린 뒤 구현하며, 끝나면 `review-request.sh`로 「검수 대기」에 올립니다. 감시가 알린 사건(propose · approve · plan-approved · reject · feedback · accept · hold · drop · answer · qa-* · research)을 처리하고, 사람 승인이 필요한 일은 승인 요청(`ask.sh`), 질문 · 단순 작업은 질문 큐(`qa.sh`)에 올립니다 | change 폴더(proposal · 스펙 델타 · design · tasks · record) · 작업 트리 · 검수 요청 | 지켜볼 저장소(`change-board/collector/repos.json`), proposal · 스펙 델타 · record 꼴(`references/`) |
| `software-factory` | 「소프트웨어 공장 실행해」 · 「초기 설정 해 줘」 「환경 점검」 「수집기 다시 올려」 「시트 다시 연결」 | 처음과 끝에 `install/doctor.sh`를 돌리고, 단계 0~11(기본 설치 · 회사 값 · 지켜볼 저장소 · 보드 설정값 · 구글 연결 · 역할과 시트 · 1분마다 실행되는 수집기 · 대시보드 · GitHub · 비밀값 · 마무리)과 선택 단계 12(운영 반영) · 13(추가 연구)을 사람 몫과 Claude 몫으로 나눠 진행합니다. 이미 완료된 단계는 건너뜁니다 | 설치된 작업 공간 · 시트 · launchd 수집기 · 대시보드 | 회사 값(`install/values.txt`), 역할 계정, 대시보드를 올릴 곳 |
| `tech-spike` | 대시보드 「추가 연구」(design 검토부터) · 「기술 검증」 「스파이크」 「프로토타입으로 먼저」 | 우려를 판정 가능한 질문으로 바꾸고, 서로 독립인 조사 갈래(웹 · 오픈소스 · Gemini 딥리서치 · codex 반대 의견)를 병렬로 돌려 조율한 뒤, 제품과 무관한 아주 작은 프로토타입으로 벤치해 「가능 / 조건부 가능 / 불가」를 냅니다 | change 폴더 `research/` 보고서 · record.md 「## 연구」 · 스파이크 저장소 | 스파이크 자리(`TECH_SPIKE_ROOT`), 웹 조사 Chrome 포트 · 계정 번호 |
| `feature-ship-studio` | 기능 하나를 끝까지 완성할 때(「구현하고 시험까지」 「쭉 다 해」) | 계획 · 구현(change 작업 트리) · 시험 · 회귀 · 스펙 델타 · 영상 두 편 · 튜토리얼 · 제품 페이지 · 기록. 마지막에 `scripts/ship_check.py`로 빈칸을 찾습니다 | 아홉 칸을 모두 채운 기능 | 작업 폴더(`<YOUR_WORKSPACE>`), 제품 · 스펙 · 사이트 저장소, 포트, 스펙 ID 규칙 |
| `screen-review-ship` | 화면 녹화(.mov · .mp4) 경로를 넘겼을 때 | 받아쓰기 · 장면 사진 → 지적 사항 목록 → change 하나 → 다른 스킬을 불러 구현 · 시험 · 스펙 · 결정 → 검수 요청 → 운영 확인까지 한 바퀴 | change · PR · 결정 기록 · 결과 보고서 | 튜토리얼 VM 주소(`<YOUR_TUTORIAL_VM>`), 운영 주소(`<YOUR_PROD_URL>`), 프런트 저장소 |
| `tutorial-video-studio` | 튜토리얼 사이트 · 장별 영상 · 영문판을 만들 때 | 장 원문 → 장면 그림 → 나레이션 → 자막 영상 → 유튜브 재생목록 → 사이트에 넣기 | 튜토리얼 사이트 · 재생목록 | 사이트 저장소, 채널, 목소리 |
| `service-deploy` | 운영 반영 · 설정 · 운영 SQL · 새 서비스 추가 | 앱 CI → 배포 저장소(GitOps) → 게이트웨이 · 라우트 → 운영 SQL 파일을 작업 종류에 맞는 순서로 진행하고 운영 화면에서 확인합니다. 채팅 승인을 받습니다(운영 반영을 켰으면 change의 `deploy.json` → Accept가 승인). 우리 회사의 배포 방식에 맞게 고쳐 쓰는 **견본**입니다 | 운영 태그 · SQL 파일 | 배포 저장소 · 클러스터 · 게이트웨이 · DB 전부 |
| `product-shorts-studio` | 「쇼츠 만들어」 「광고 콘티」 | 세로(9:16) 30~55초 광고: 실사 앞뒤 장면 + 모바일 모드로 찍은 실제 제품 화면 + 독백 나레이션 + 엔드 카드 → 유튜브(일부 공개) | 쇼츠 영상 | 광고 인물(가상의 사람) · 목소리 · 채널, 실사 장면을 만드는 유료 영상 생성 서비스(사전 승인) |
| `video-cleanup` | 「영상 정리」 · 디스크가 찰 때 | 7일 넘게 바뀌지 않은 영상 원본을 구글 드라이브 「영상 원본/」으로 올리고, 크기 · MD5가 일치하는 것만 로컬에서 지웁니다. `pull`로 다시 받습니다 | 디스크 여유 공간 · 드라이브 사본 | 찾을 폴더(`scripts/config.example.json`을 `config.json`으로 복사해 채움), rclone 원격 |
| `growth-loop` | 「학습용 회사 켜 줘」 「홍보할 글의 초안을 써 줘」 「사용자 반응을 분석해 줘」 「개선안을 써 줘」 「개선 효과를 측정해 줘」라고 요청합니다. 예전 요청인 「반응 읽어 줘」 「다음에 뭘 만들까」도 그대로 통하며, 감시 메시지 「루프: …」에서도 이어서 작업할 수 있습니다 | 병합된 기능을 홍보하고, 기록 수집에 동의한 방문자의 반응을 분석해 개선안을 만든 뒤, 사람이 승인한 개선안만 change로 만들어 병합하고 개선 효과를 측정합니다. 계산과 기록은 도구가, 홍보 글과 개선안 작성은 Claude가 맡으며, 결정은 사람이 합니다 | 홍보 글의 change, 사용자 반응 분석 보고서, 승인된 개선안, 결과 화면을 만듭니다 | 먼저 학습용 회사에서 실습합니다. 측정할 항목은 저장소의 `growth.plan.json`에서 정합니다 |
| `factory-start` | 「공장돌려」 · CS 판을 함께 쓸 때 | 수집기와 감시를 켜고, CS 판이면 빠진 설치 단계를 이어 합니다 | 돌고 있는 수집기 · 감시 | CS 판을 쓸 때만([CS 유지보수 연결](../change-board-cs/docs/CS.md)) |
| `worktree-cleanup` | 「워크트리 정리」 | 병합이 끝났거나 커밋이 없는 작업 트리만 `--force` 없이 지웁니다. 버린 change의 작업 트리도 이 스킬로 정리합니다. `restore`로 되살립니다 | 디스크 여유 공간 | 저장소 목록(`scripts/config.example.json`을 `config.json`으로 복사해 채움) |

### 알리고 기록하는 산출물

| 스킬 | 언제 | 하는 일 | 결과물 |
|---|---|---|---|
| `brochure` | 「제품 소개서」 「도입 제안서 PDF」 | 실제 화면을 캡처해 넣은 A4 HTML → PDF, 쪽 넘침 검사, 고객용 문체 교정 | 소개서 PDF |
| `manual` | 「spec 기반 매뉴얼」 | 스펙(spec.md) 시나리오를 Playwright로 시연 · 캡처해 DOCX 사용자 매뉴얼을 만듭니다 | DOCX 매뉴얼 |
| `playwright-docx-manual` | 「스크린샷으로 매뉴얼」 | Playwright 헤디드 데모에서 캡처한 화면을 DOCX 매뉴얼에 배치합니다 | DOCX 매뉴얼 |
| `impl-spec` | 「구현 문서」 「시퀀스 다이어그램」 | 코드를 읽고 Mermaid 클래스 · 시퀀스 그림, API, 데이터 흐름을 담은 개발자용 구현 명세(MD)를 씁니다 | `INTEGRATION.md` 등 |
| `lecture-studio` | 「강의계획서로 강의 만들어」 | 강의계획서를 바탕으로 동작하는 실습 시스템, 차수별 교재(DOCX · HTML · PDF), 실습 과제, 실습 영상까지 만듭니다 | 강의 패키지 |

### 제안 · 과제 문서

| 스킬 | 언제 | 하는 일 | 결과물 |
|---|---|---|---|
| `si-proposal` | SI · 구축 입찰 RFP를 받았을 때 | 참여 자격 · 사업성 · 수주 가능성을 먼저 검토한 뒤, 사내 자원을 실제로 확인하고 RFP 목차에 맞춰 제안서를 쓰며 「없는 자원」 표를 만듭니다 | 제안서 · 비교표 · 보유하지 않은 자원 표 |
| `rnd-proposal` | 국가 R&D 과제 제안요구서(RFP)를 받았을 때 | 양식에 맞춰 사업계획서를 씁니다(아키텍처 그림 포함) | 사업계획서 |

### 설계 방법론

| 스킬 | 언제 | 하는 일 |
|---|---|---|
| `ddd-starter` | 「도메인 모델링」 「이벤트스토밍」 | DDD 모델링 과정을 단계별로 안내하고 산출물(이벤트스토밍 · 바운디드 컨텍스트 캔버스 등)을 만듭니다 |
| `essence-board` | 「에센스 보드」 | Essence 커널 알파 7개의 상태를 Mermaid 보드(`.essence/essence-board.md`)로 그립니다 |
| `essence-user-story` | 「사용자 스토리」 「인수 조건」 | 사용자 스토리를 쓰고 Requirements · Stakeholders 알파를 체크리스트로 추적합니다 |
| `essence-ci-pipeline` | 「CI 파이프라인」 | CI 구축을 Software System · Way of Working 알파로 추적합니다 |
| `oda-specify` · `oda-plan` · `oda-componentize` | TM Forum ODA 표준을 따르는 기능 | 표준(SID · TMF Open API)에 맞춰 스펙 작성 → 설계 → ODA 컴포넌트로 포장 · 배포 · 검증을 진행합니다 |

## 저장소 스킬 — 제품 저장소마다 따로 둡니다

스펙과 시험 스킬은 이 템플릿이 아니라 **제품 저장소의 `.claude/skills/`**에 둡니다. 스펙 규칙과 시험 구조가 저장소마다 다르기 때문입니다.
`feature-ship-studio`와 `screen-review-ship`은 4 · 5번 칸에서 이 스킬을 찾아 읽고 따릅니다.

| 스킬 | 만드는 법 | 하는 일 |
|---|---|---|
| `openspec-*`(propose · explore · apply-change · sync-specs · archive-change · verify-change) | `software-factory` 3단계가 지켜볼 저장소마다 `openspec init --tools claude`(OpenSpec CLI, `npm install -g @fission-ai/openspec@1.3.1`)를 실행합니다. 버전 · 프로필에 따라 생성되는 스킬 수가 다릅니다 | 변경 제안 · 스펙 반영 · 보관 |
| `e2e-tests` | 저장소마다 직접 씁니다. 시험 카탈로그와 증거 형식은 `feature-ship-studio/references/tests-and-regression.md`와 [튜토리얼 8장](tutorial/08-feature-bundle.md)에 있습니다 | 스펙 시나리오를 바탕으로 Playwright 시험을 짜고, 시험 카탈로그와 증거를 남깁니다 |
| `site-product` · `site-blog` · `site-news` · `site-seo` | 학습용 회사를 켜면 웹사이트 저장소(`company/site`)에 함께 들어옵니다. 우리 회사 사이트에 쓰려면 복사한 뒤 주소와 규칙을 고칩니다 | 제품 소개, 블로그 글, 변경 소식을 근거에 맞춰 작성합니다. 검색 결과와 공유 화면에 쓰이는 정보도 맞춥니다 |

스펙 규칙은 `openspec/config.yaml`의 `context`에 적습니다. 원래 회사에서 정한 규칙의 요지는 다음과 같습니다. 모든 산출물은 한국어로 쓰되, `### Requirement:` · `#### Scenario:` 제목과 코드 식별자만 원문으로 씁니다.
스펙 폴더 이름은 `<서비스>_<기능>`(소문자 kebab)으로 짓고, 스펙은 함수 이름 · 파일 경로 대신 관찰 가능한 입력 · 출력 · 상태 · 오류로 씁니다.
ADR을 OpenSpec 스키마로 고정하려면 템플릿의 `templates/openspec-schema/spec-driven-adr`를 그 저장소의 `openspec/schemas/`로 복사합니다([튜토리얼 6장](tutorial/06-plan-review.md)).

## 소프트웨어 공장 — `change-board/`

| 무엇 | 위치 | 하는 일 |
|---|---|---|
| 수집기 | `change-board/collector/` | 파이썬 표준 라이브러리만 씁니다. `collect.py`(한 회차 — 등록 저장소의 change를 모아 시트에 쓰고 받은 사건을 처리, `link-request`로 대시보드 새 요청을 change에 연결하기) · `schedule.py`(`install` · `status` · `uninstall`, 1분마다 — 맥 launchd · 리눅스 systemd 타이머 또는 crontab · Windows 작업 스케줄러, 옛 이름 `launchd.py` 도 같음) · `auth.py`(구글 연결 `login` · `status`) · `repos.example.json`(등록 저장소 견본) · `tests/` |
| 대시보드 | `change-board/dashboard/` | 시트를 읽는 정적 페이지(Google 로그인)입니다. `tools/build.mjs`(배포판 · 미리 보기판) · `tools/test.mjs`(구글을 모의 구현해 실행하는 시험) · `tools/shoot.mjs`(미리 보기 사진) |
| 약속 | `change-board/docs/CONTRACT.md` | 수집기 ↔ 시트 ↔ 대시보드 약속(단계 · 스냅숏 · 시트 탭 · 받은 사건 · 역할 · 검수 요청). 바꿀 때는 이 문서를 먼저 고칩니다 |
| 코드 · 스펙 그래프(선택) | `change-board/tools/code-graph/` | 코드(Graphify) × OpenSpec 스펙 × DB 테이블 지식 그래프를 이 컴퓨터 안에서만 만듭니다. `code-graph build · update · find · query · gaps · status · schedule`. 설치는 `install/install.sh --with-code-graph`, 쓰는 법은 `software-factory` 스킬의 「코드 · 구조 질문은 그래프 단서로 답한다」 |

설정은 작업 공간 `.env`의 `CHANGEBOARD_*`입니다(상태 · 설정 폴더, 등록 저장소 목록, 주기 실행 라벨, 회사 도메인, 대시보드 OAuth 클라이언트 ID). 자세한 표는 `change-board/README.md`에 있습니다.

## 학습용 회사에서 그로스 해킹 실습하기(켰을 때만)

그로스 해킹은 제품을 만들고 홍보한 뒤 사용자의 반응을 숫자로 확인하고, 그 결과로 제품을 조금씩 고쳐 가입과 이용을 늘리는 방법입니다. 학습용 회사에서는 기능을 만든 뒤 홍보하고, 사용자 반응을 분석해 개선안을 적용하고, 개선 효과를 측정하는 과정을 배웁니다. `bash install/setup.sh company on`으로 켜고 `off`로 끕니다.

아래 그림은 병합된 기능의 홍보 글을 작성하고 개선 효과를 측정하기까지의 순서를 보여 줍니다. 개선안을 구현하기 전에는 사람의 승인을 받습니다.

```mermaid
flowchart LR
  M[기능이 병합됨] --> N[홍보 글의 change<br/>company/site]
  N --> V[방문 기록 수집<br/>수집에 동의한 방문자만]
  V --> R[사용자 반응 분석 보고서<br/>growth.mjs]
  R --> P[개선안 작성<br/>loop.py]
  P --> H{{사람의 승인}}
  H -->|승인| C[change 생성 · 구현 · 병합]
  H -->|거절| E[진행 기록에 거절 이유를 남김]
  C --> A[개선 효과 측정<br/>loop.py compare]
  C --> M
```

| 무엇 | 위치 | 하는 일 |
|---|---|---|
| 제품 셋의 원본 | `templates/company/server` · `service` · `site` | 학습용 회사를 켜면 `company/` 아래에 저장소 셋으로 복사되며, 실습은 그 사본에서 합니다. 제품 목록 · 명령 · 포트는 `company.json`에 있습니다 |
| 공통 자료 형식 | `templates/company/contracts/` | 화분 목록 `plants.csv`, 새 버전 목록, 측정 계획, 방문 기록, 보고서, 개선안의 형식과 예시, 형식을 검사하는 `check.py`가 있습니다. 자료 형식을 바꿀 때는 여기를 먼저 고칩니다 |
| 방문 기록 수집 | `change-board/growth/` | 화면에 넣는 `web/growth.js`는 동의 창을 표시하고 방문자에게 두 화면을 나눠 보여 줍니다. 이 컴퓨터에서 실행하는 방문 기록 수집기, 연습용 기록, 판정과 보고서를 제공하며, 기록은 `.change-board/growth/`에만 남습니다 |
| 그로스 해킹 실습 도구 | `change-board/loop/loop.py` | `due`는 할 일 확인, `after-merge`는 홍보 글 작성 준비, `read`는 사용자 반응 분석, `check` · `ask` · `accepted`는 개선안 검사 · 승인 요청 · 승인된 개선안 처리, `compare`는 개선 효과 측정, `page`는 결과 화면 생성에 씁니다. 모델을 호출하지 않습니다 |
| 학습용 회사 실행과 설정 | `install/company.py` | `on` · `open` · `stop` · `auto on·off` · `link site` · `off`를 사용합니다. `auto on·off`는 홍보 글 자동 작성을 켜거나 끄며, 기본으로 꺼져 있습니다 |

## 도구 · 스크립트

| 도구 | 위치 | 하는 일 |
|---|---|---|
| `new-change.sh` | `.claude/tools/change/` | change · 작업 트리 `<저장소>-<이름>` · 브랜치 `feat/<이름>` · proposal(원문 「## 요청」 + 해석)을 한 번에 만듭니다. `--review-plan` · `--attach` · `--no-worktree` |
| `review-request.sh` | `.claude/tools/change/` | archive를 임시 사본에서 미리 돌려 보고, 통과하면 record.md에 검수 요청 줄을 씁니다. 통과하지 못하면 종료 코드 2와 「고칠 곳」을 출력하고, `--clear`로 검수 요청을 철회합니다 |
| `watch.sh` | `.claude/tools/change/` | 감시: 수집기가 남긴 사건(`inbox.jsonl`)과 수집기 오류를 한 줄씩(`--since N`으로 놓친 줄 다시 보기) |
| `attach.py` · `transcribe.py` | `.claude/tools/change/` | 녹화 · 그림을 드라이브 「작업 요청 첨부/<이름>」에 올림 · 음성 요청 받아쓰기(로컬 whisper) |
| `doctor.sh` | `install/` | 작업 공간 점검(준비물 · .env · 자리표시자 · 메모리 · 훅 · change 도구 · 보드 설정 · 저장소 · 수집기 · 대시보드). 아무것도 바꾸지 않고, [실패] · [사람]이 남으면 종료 코드 1. `--quick` · `--json` |
| `install.sh` · `envset.py` · `fill-placeholders.py` | `install/` | 기본 설치(준비물 점검 · 메모리 씨앗 복사 · `.env` · `.change-board/` · `repos.json`) · `.env` 설정값 쓰기(비밀값은 받지 않음) · 자리표시자 바꾸기 |
| `load-env.sh` | `.claude/tools/` | SessionStart 훅이 부릅니다. `.env`의 설정값(비밀값 제외)을 그 회차의 Bash 명령에 넘깁니다 |
| `reclock.sh` | `.claude/tools/` | 긴 시험 · 녹화를 한 번에 하나씩 돌리는 공용 잠금(`reclock.sh run <이름> -- <명령>`) |
| `prodcheck.sh` | `.claude/tools/` | 병합한 커밋의 배포 실행 · 배포 저장소의 이미지 태그 · 운영 화면 번들의 새 문자열을 차례로 확인 |
| `run_prod_sql.py` | `.claude/tools/` | 사람이 승인한 운영 SQL 파일 하나를 실행(먼저 `--dry`로 채우기만) |
| `check_mermaid.mjs` | `.claude/tools/` | Markdown의 Mermaid 그림을 Mermaid 11로 실제로 그려 오류를 보고하고, `--png`이면 각 그림을 PNG로 저장 |
| `video/` | `.claude/tools/` | 녹화기 · 편집기 · 설명 영상 · 업로드 |
| `ship_check.py` | `feature-ship-studio/scripts/` | `ship.json`의 아홉 칸을 검사해 ✅ · ◐ · ✗로 보고 |
| `read_recording.sh` · `frames_at.sh` | `screen-review-ship/scripts/` | 녹화 음성을 로컬 whisper로 받아쓰고, 발언 시점의 화면을 추출합니다 |
| `vm-deploy.sh` · `devserver/start.sh` · `prod-verify.sh` | `screen-review-ship/scripts/` | 튜토리얼 VM에 화면 반영 · VM 데이터에 연결된 개발 서버 · 화면 저장소 병합 뒤 운영 배포와 스모크 확인 |
| `check_youtube_ids.py` · `yt/` | `tutorial-video-studio/scripts/` | 업로드한 영상 ID 확인 · 전용 Chrome 띄우기(`chrome.sh`) · 업로드 · 공개 전환(알림 끔) · 재생목록 정렬 |
| `vidstore.py` | `video-cleanup/scripts/` | 영상 원본 `scan` · `clean` · `pull` · `where` |
| `wtclean.py` | `worktree-cleanup/scripts/` | 작업 트리 `scan` · `clean` · `restore` |
| `preflight.sh` · `render-service.sh` · `test-prod-sql.sh` | `service-deploy/scripts/` | 운영 상태 읽기 · 새 서비스 매니페스트 만들기 · 운영 SQL을 일회용 DB에서 두 번 돌려 보기 |
| `codex exec` | CLI(선택) | 한국어 문장 다듬기. 다른 모델로 바꾸는 법은 [튜토리얼 3장](tutorial/03-customize.md) |

영상 도구(그림 HTML → 슬라이드 영상, Playwright 녹화와 마크, 편집 · 나레이션, 업로드)의 사용법과 사용 중 겪은 문제는
`feature-ship-studio/references/video.md`에, 영상 에이전트 브리프 견본은 `feature-ship-studio/references/explain-demo-video-brief.md`에 있습니다.

## 기록이 남는 곳

| 기록 | 위치 | 규칙 |
|---|---|---|
| change | 제품 저장소 `openspec/changes/<이름>/` → Accept 뒤 `openspec/changes/archive/<날짜>-<이름>/` | 요청 1건 = change 1건. proposal(원문 「## 요청」 + 해석) · 스펙 델타 · design(ADR) · tasks · record |
| 결정 기록 | `<YOUR_DECISIONS_REPO>`의 `docs/decisions/YYYY-MM.md` | `D-MMDD-NN`. 사람의 실제 발언만 「」로, 위임받아 결정한 사항은 「세부(위임 판단)」에 |
| 스펙 · 증거 | 제품 저장소 `openspec/specs/<capability>/` | change의 스펙 델타가 Accept 때 합쳐집니다. 관찰 가능한 것만 SHALL로. 사진 · 시험 출력은 `e2e/results/`에 |
| 시험 카탈로그 | 제품 저장소 `e2e/README.md` | 기능마다 한 절: 요구사항 · 근거 · 시험 · 단계 · ✅/◐/✗ |
| 아키텍처 원본 | 제품 저장소 `docs/architecture/<기능>/` | 구성도 HTML · 영상 대본 |
| 메모리 | `~/.claude/projects/<이 폴더를 바꾼 이름>/memory/` | 사실 하나에 파일 하나, `MEMORY.md`에 한 줄 색인 |
| 소프트웨어 공장 시트 | 구글 시트 「변경」 · 「문서」 · 「받은 사건」 · 「정보」 · 「역할」 탭 | 수집기만 씁니다(「역할」 탭만 시트 소유자가 수정). 원본은 change 폴더에 있습니다 |
| 수집기 상태 | `<작업 공간>/.change-board/state/` | 스냅숏 · 수집기 로그 · `inbox.jsonl`(오케스트레이터에게 가는 알림). 커밋하지 않습니다 |
| 영상 | 유튜브(일부 공개) · 제품 저장소 `demo/` | change의 record.md 「## 영상」에 링크. 원본은 7일 뒤 드라이브로 |

## 이 지도를 고칠 때

- 스킬을 더하거나 빼면 이 표와 `docs/skills-index.md`를 함께 고칩니다.
- 절차가 바뀌면 스킬의 `SKILL.md`를 고치고, 여기서는 한 줄 설명만 그에 맞게 고칩니다. 소프트웨어 공장의 단계 · 사건 · 시트 탭이 바뀌면 `change-board/docs/CONTRACT.md`를 먼저 고칩니다.
- 우리 회사에서 새로 생긴 규칙은 메모리 씨앗(`.claude/memory/`)에 파일 하나로 추가하고 `install/install.sh --force`로 다시 넣습니다([튜토리얼 12장](tutorial/12-memory-hooks-tools.md)).
