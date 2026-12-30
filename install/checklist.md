# 자리표시자 점검표

> **처음 설치할 때는 채우지 않아도 된다.** 필수 설정은 `bash install/setup.sh` 가 안내하고, 자리표시자가 남아 있어도 요청 → 구현 → 검수 → 병합이 모두 된다.
> 영상 · 배포 · 회사 사이트 스킬을 쓰기 시작할 때 그 스킬이 쓰는 줄만 채운다(「쓰이는 곳」 칸).

템플릿에서 회사마다 다른 값은 `<YOUR_…>`처럼 꺾쇠 자리표시자로 들어 있다. 위에서부터 값을 정해 「우리 값」 칸에 적고,
한꺼번에 바꾼다. 비밀값(API 키 · 토큰 · 비밀번호)은 여기에 적지 않고 `.env`에만 넣는다.

```bash
cp install/values.example.txt install/values.txt     # 값 적기(이 파일은 커밋하지 않는다)
git add -A && git commit -m "Before placeholders"     # 되돌릴 자리
python3 install/fill-placeholders.py install/values.txt           # 바꿀 곳만 보기
python3 install/fill-placeholders.py install/values.txt --write   # 실제로 바꾸기
```

설정값 가운데 `.env` 로 가는 것(소프트웨어 공장 등)은 `install/env.example` 에 이름이 있고, Claude 는 `python3 install/envset.py NAME=값` 으로 넣는다.
`software-factory` 스킬은 사람이 켠 기능에 필요한 값만 묻는다. 「쓰이는 곳」은 이 점검표를 만들 때 확인한 것이다. 튜토리얼(`docs/tutorial/`)의 자리표시자는 설명용이라 바꾸지 않는다.

## 회사 · 저장소

| 자리표시자 | 뜻 | 예 | 우리 값 | 쓰이는 곳 |
|---|---|---|---|---|
| `<YOUR_ORG>` | 회사 이름(문서 · 시트 · 영상에 보이는 이름) | 가나소프트 | | CLAUDE.md · 스킬 product-shorts-studio · 튜토리얼 · install/values.example.txt 외 2곳 |
| `<YOUR_GITHUB_ORG>` | GitHub 조직 이름 | ganasoft | | 스킬 service-deploy · 스킬 screen-review-ship · install/env.example · .claude/tools/prodcheck.sh 외 12곳 |
| `<YOUR_DOMAIN>` | 회사 사이트 도메인(튜토리얼 · 제품 페이지 · 대시보드 주소) | ganasoft.example | | .claude/tools/video/video.config.example.json · 스킬 feature-ship-studio · 스킬 screen-review-ship · 스킬 tutorial-video-studio 외 5곳 |
| `<YOUR_WORKSPACE_DOMAIN>` | 회사 메일 · Google Workspace 도메인(대시보드 로그인 · 첨부 공유 범위). .env 의 CHANGEBOARD_DOMAIN 과 같은 값 | ganasoft.example | | 튜토리얼 · install/values.example.txt · install/env.example |
| `<YOUR_WORKSPACE>` | 저장소들을 받아 두는 작업 폴더 | ~/work | | 스킬 feature-ship-studio · 스킬 video-cleanup · 스킬 worktree-cleanup · 튜토리얼 외 8곳 |
| `<YOUR_PRODUCT>` | 제품 이름(화면 · 영상 · 매니페스트 이름에 쓰임) | gana-crm | | .claude/tools/video/video.config.example.json · 스킬 product-shorts-studio · 스킬 rnd-proposal · 스킬 tutorial-video-studio 외 9곳 |
| `<YOUR_PRODUCT_REPO>` | 제품 저장소 이름(조직 이름 제외) | gana-crm | | 스킬 feature-ship-studio · 스킬 service-deploy · 스킬 screen-review-ship · 스킬 worktree-cleanup 외 8곳 |
| `<YOUR_SPEC_REPO>` | OpenSpec 스펙을 두는 저장소 | 보통 제품 저장소와 같게 | | 스킬 feature-ship-studio · 스킬 screen-review-ship · install/values.example.txt · docs/how-we-work.md |
| `<YOUR_DECISIONS_REPO>` | 결정 기록(docs/decisions/YYYY-MM.md)을 두는 저장소 | 보통 제품 저장소와 같게 | | 스킬 screen-review-ship · 튜토리얼 · CLAUDE.md · install/values.example.txt 외 7곳 |
| `<YOUR_DEPLOY_REPO>` | 배포 매니페스트 저장소(GitOps, Argo CD가 참조하는 곳) | gana-k8s | | 스킬 service-deploy · install/values.example.txt · install/env.example · .claude/tools/prodcheck.sh 외 5곳 · install/deploy.example.json |
| `<YOUR_GATEWAY_REPO>` | 게이트웨이(라우트) 설정이 있는 저장소. 없으면 「없음」 | gana-gateway | | 스킬 service-deploy · install/values.example.txt |
| `<YOUR_SITE_REPO>` | 회사 사이트 저장소(튜토리얼 · 제품 페이지 · 대시보드) | ganasoft.github.io | | 스킬 feature-ship-studio · install/values.example.txt · 스킬 screen-review-ship · 튜토리얼 |
| `<YOUR_PUBLIC_REPOS>` | 공개 저장소 목록(보안 취약점을 적으면 안 되는 곳) | gana-crm, gana-sdk | | install/values.example.txt · 메모리 where-things-live |
| `<YOUR_DOCS_SITE>` | 튜토리얼 사이트 주소 | https://ganasoft.example/docs/ | | install/values.example.txt · 메모리 where-things-live |
| `<YOUR_SITE_TREE>` | 회사 사이트 저장소를 받아 둔 폴더(영상 도구가 튜토리얼 원문 · 그림을 읽는 곳) | ~/work/ganasoft.github.io | | .claude/tools/video/video.config.example.json · install/values.example.txt · install/deploy.example.json |
| `<YOUR_DOCS>` | 사이트 안의 튜토리얼 원문 폴더 이름(tools/<…>/src) | gana-docs | | .claude/tools/video/video.config.example.json · install/values.example.txt |
| `<YOUR_PRODUCT_PAGE>` | 사이트 안의 제품 소개 페이지 경로(영상 설명 끝에 붙는 링크) | contents/gana-crm.html | | .claude/tools/video/video.config.example.json · install/values.example.txt |

## 운영

| 자리표시자 | 뜻 | 예 | 우리 값 | 쓰이는 곳 |
|---|---|---|---|---|
| `<YOUR_PROD_URL>` | 운영 화면 주소(끝에 / 없이) | https://app.ganasoft.example | | 스킬 screen-review-ship · 스킬 service-deploy · install/values.example.txt · install/env.example 외 3곳 |
| `<YOUR_TENANT>` | 운영 주소의 테넌트(하위 도메인). 없으면 운영 주소에서 지운다 | demo | | 스킬 service-deploy · 스킬 screen-review-ship · install/values.example.txt · 튜토리얼 |
| `<YOUR_TUTORIAL_VM>` | 튜토리얼 촬영 · 시험용 설치본 주소(VM 또는 스테이징) | http://localhost:8088 | | 스킬 screen-review-ship · install/values.example.txt · docs/skills-map.md · 튜토리얼 |
| `<YOUR_REGISTRY>` | 컨테이너 이미지 레지스트리 | ghcr.io/ganasoft | | 스킬 service-deploy · install/values.example.txt |
| `<YOUR_DB_PROJECT_REF>` | 운영 DB 콘솔의 프로젝트 ID(run_prod_sql.py가 여는 SQL 편집기) | — | | 스킬 service-deploy · 튜토리얼 · install/values.example.txt · .claude/tools/run_prod_sql.py · install/deploy.example.json |

## 소프트웨어 공장 · 구글

| 자리표시자 | 뜻 | 예 | 우리 값 | 쓰이는 곳 |
|---|---|---|---|---|
| `<YOUR_DASHBOARD_URL>` | 소프트웨어 공장 대시보드(배포판)를 올린 주소 — 시트는 첫 수집 회차가 만들고 주소는 `bash install/doctor.sh` 의 「시트」 줄에 나온다 | https://ganasoft.example/change-board/ | | 메모리 where-things-live |
| `<YOUR_GCP_PROJECT>` | 소프트웨어 공장 OAuth 클라이언트(데스크톱 앱 · 웹)를 만든 Google Cloud 프로젝트 | gana-change-board | | install/values.example.txt |
| `<YOUR_OAUTH_CLIENT_ID>` | 대시보드용 OAuth 웹 클라이언트 ID(비밀값이 아니며, 비밀 키는 만들지도 적지도 않는다). .env 의 CHANGEBOARD_CLIENT_ID 와 같은 값 | …apps.googleusercontent.com | | install/values.example.txt · install/env.example |

## 영상

| 자리표시자 | 뜻 | 예 | 우리 값 | 쓰이는 곳 |
|---|---|---|---|---|
| `<YOUR_VOICE_ID>` | 내레이션 목소리 ID(ElevenLabs). .env의 ELEVENLABS_VOICE_ID와 같은 값 | — | | 메모리 narration-voice-fixed · 스킬 tutorial-video-studio · 스킬 feature-ship-studio · 튜토리얼 외 5곳 |
| `<YOUR_EN_VOICE_ID>` | 영문 내레이션 목소리 ID(같은 목소리를 다국어 모델로 쓰면 같은 값) | — | | 메모리 narration-voice-fixed · install/values.example.txt · 메모리 team-profile |
| `<YOUR_NARRATOR>` | 목소리 이름(사람이 부르는 이름) | — | | 스킬 tutorial-video-studio · 스킬 feature-ship-studio · install/values.example.txt · 튜토리얼 |
| `<YOUR_YOUTUBE_CHANNEL>` | 영상을 올리는 유튜브 채널 | — | | 스킬 tutorial-video-studio · install/values.example.txt · .claude/tools/video/build.py · .claude/tools/video/video.config.example.json 외 6곳 |
| `<YOUR_PLAYLIST_ID>` | 튜토리얼 재생목록 ID(한국어) | — | | 스킬 tutorial-video-studio · install/values.example.txt |
| `<YOUR_PLAYLIST_ID_EN>` | 튜토리얼 재생목록 ID(영문) | — | | install/values.example.txt · 스킬 tutorial-video-studio |
| `<YOUR_DRIVE_REMOTE>` | 영상 원본을 올릴 rclone 리모트 이름(video-cleanup) | gdrive | | 스킬 video-cleanup · install/values.example.txt |
| `<YOUR_VIDEO_DRIVE_FOLDER>` | 드라이브의 영상 원본 폴더 | 영상 원본/ | | install/values.example.txt · 메모리 where-things-live |
| `<CHROME_DEBUG_PORT>` | 업로드 · 운영 SQL 전용 Chrome의 원격 디버깅 포트(다른 작업이 쓰는 포트는 피한다). .env의 CHROME_DEBUG_PORT와 같은 값 | 9250 | | 스킬 tutorial-video-studio · 튜토리얼 · 스킬 service-deploy · 스킬 feature-ship-studio 외 6곳 · install/deploy.example.json |

## 모델 · 글

| 자리표시자 | 뜻 | 예 | 우리 값 | 쓰이는 곳 |
|---|---|---|---|---|
| `<YOUR_POLISH_MODEL>` | 한국어 윤문 모델(3장) | codex의 모델 이름 | | 메모리 korean-polish-codex · 튜토리얼 · install/values.example.txt · 메모리 team-profile |
| `<YOUR_IMPL_MODEL>` | 구현 · 조사와 분석에 쓰는 모델 | — | | install/values.example.txt · 메모리 team-profile · 메모리 model-choice-per-task |
| `<YOUR_DESIGN_MODEL>` | 설계 판단 · 평가에 쓰는 모델 | — | | install/values.example.txt · 메모리 team-profile · 메모리 model-choice-per-task |
| `<YOUR_NL_RULES_CHECK>` | 커밋 전 「뜻을 규칙으로 판단하지 않기」 검사 명령. 없으면 「없음」 | — | | install/values.example.txt · 메모리 skill-routing-progressive-disclosure |
| `<YOUR_WORK_LANGUAGE>` | 업무에 쓰는 언어(대화 · 기록) | 한국어 | | install/values.example.txt · 메모리 team-profile |
| `<YOUR_DOC_LANGUAGES>` | 문서 · 영상에 쓰는 언어 | 한국어 · 영어 | | install/values.example.txt · 메모리 team-profile |
| `<YOUR_TONE>` | 글의 말투 | 「~합니다」 평서 | | install/values.example.txt · 메모리 team-profile |
| `<YOUR_GLOSSARY>` | 용어 규칙(쓰는 말 · 쓰지 않는 말) | DB table은 「테이블」 | | install/values.example.txt · 메모리 team-profile |

## 팀 · 결정

| 자리표시자 | 뜻 | 예 | 우리 값 | 쓰이는 곳 |
|---|---|---|---|---|
| `<DECISION_MAKER_ROLE>` | 결정을 내리는 사람의 역할 | 제품 책임자 | | install/values.example.txt · 메모리 team-profile · 튜토리얼 |
| `<YOUR_AUTONOMY_LEVEL>` | Claude가 묻지 않고 해도 되는 범위 | 묻지 않고 끝까지 + 승인 목록 | | install/values.example.txt · 메모리 team-profile · 튜토리얼 |
| `<YOUR_REVIEW_STYLE>` | 검토 방식 | 화면을 녹화하며 말로 검토 | | install/values.example.txt · 메모리 team-profile · 튜토리얼 |
| `<HUMAN_LOGINS>` | 사람이 직접 해야 하는 로그인 목록 | 업로드 전용 Chrome 프로필, 구글 계정 | | install/values.example.txt · 메모리 team-profile · 튜토리얼 |

## 코드 · 스펙 그래프(선택)

자리표시자는 없다. 쓰려면 `bash install/install.sh --with-code-graph`(Windows PowerShell: `install\install.ps1 -WithCodeGraph`) —
지켜볼 저장소 목록(`change-board/collector/repos.json`)을 먼저 고친 뒤에 돌려야 첫 그래프가 만들어진다. 설정값(`CODE_GRAPH_*` · `PRO_LLM_*`)은 `install/env.example` 의 같은 이름 칸,
확인은 `bash install/doctor.sh`(「코드 그래프」 줄). 그래프는 이 컴퓨터 안에만 쌓이고 밖으로 올리지 않는다.

## 바꾼 뒤 확인

```bash
grep -rnoE '<(YOUR|CHROME|DECISION|HUMAN)_[A-Z0-9_]+>' . --exclude-dir=.git | grep -v 'docs/tutorial\|install/checklist.md\|install/fill-placeholders.py' | wc -l
```

0이 나오면 본문의 자리표시자가 모두 채워진 것이다. 그다음 `CLAUDE.md`를 우리 팀 규칙에 맞게 다듬는다(튜토리얼 3장).
