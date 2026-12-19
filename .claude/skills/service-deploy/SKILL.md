---
name: service-deploy
description: >
  <YOUR_PRODUCT>를 운영에 배포하는 절차(템플릿). 앱 저장소 CI → GitOps 저장소(<YOUR_DEPLOY_REPO>) → Argo CD →
  필요하면 게이트웨이 라우트 → 운영 DB는 검토한 SQL 파일을 사람이 승인한 뒤 실행하는 순서로, 작업 종류에 맞게 진행하고
  운영 화면에서 실제 사용자 흐름으로 확인한다. "운영에 배포", "운영 반영", "운영 설정 바꿔줘", "운영 SQL",
  "GitOps 저장소 수정", "매니페스트 수정", "게이트웨이 라우트 추가", "새 서비스 추가", "백엔드 서버 배포", "워커 추가",
  "/xxx 경로로 붙이기", "롤백" 같은 요청에 사용한다.
---

# 운영 배포: 앱 CI → GitOps → Argo CD → 운영 SQL

> 템플릿이다. 처음 한 번 아래 「이 회사 값」을 채우고 `deploy.conf`를 만든다.
> 원본 회사가 자사 제품을 운영에 배포하던 절차에서 회사 고유의 값만 뺐다. 방법·순서·안전 규칙은 그대로다.

Argo CD가 `<YOUR_DEPLOY_REPO>`의 기본 브랜치를 운영에 그대로 적용한다. 따라서 **앱 저장소 기본 브랜치에 푸시하면 CI를 거쳐 곧 운영에 반영된다.**
운영 클러스터와 운영 DB에는 직접 접근하지 않는다. 운영 화면, 배포 워크플로, 매니페스트로 검증한다.

## 이 회사 값 (처음 한 번)

| 자리 | 뜻 |
|---|---|
| `<YOUR_GITHUB_ORG>` | 앱 저장소와 GitOps 저장소가 있는 GitHub 조직 |
| `<YOUR_PRODUCT_REPO>` | 운영에 배포하는 앱 저장소 |
| `<YOUR_DEPLOY_REPO>` | Argo CD가 참조하는 GitOps 저장소(매니페스트: `deployments/`, `services/`) |
| `<YOUR_GATEWAY_REPO>` | 경로 라우트가 있는 게이트웨이 저장소. 게이트웨이 없이 인그레스만 쓰면 GitOps 저장소의 인그레스 파일 |
| `<YOUR_REGISTRY>` | 이미지 레지스트리(예: `ghcr.io/<YOUR_GITHUB_ORG>`) |
| `<YOUR_PROD_URL>` | 운영 주소 |
| `<YOUR_TENANT>` | 운영 확인에 쓰는 시험 테넌트(다중 테넌트일 때) |
| `<YOUR_DB_PROJECT_REF>` | 운영 DB 콘솔의 프로젝트 식별자(Supabase라면 project ref) |
| `<CHROME_DEBUG_PORT>` | 사람이 운영 DB 콘솔에 로그인해 둔 크롬의 원격 디버깅 포트 |

`deploy.conf.example`을 같은 폴더의 `deploy.conf`로 복사해 값을 채운다. `scripts/preflight.sh`가 읽는다. 로컬 경로가 들어가므로 커밋하지 않는다(`.gitignore`).

## 0. 시작하기 전에

**작업 종류를 고르고 해당 파일만 읽는다.**

| 하려는 일 | 볼 곳 |
|---|---|
| 앱 코드를 운영에 반영 | [references/app-release.md](references/app-release.md) 4장 |
| 앱 운영 설정 변경, 구성요소 추가 | [references/app-release.md](references/app-release.md) 2·5장 |
| 여러 앱이 함께 쓰는 공용 서비스 반영 | [references/shared-services.md](references/shared-services.md) 1·2장 |
| 공용 설정(LLM 프록시, ConfigMap, 게이트웨이, 메일) 변경 | [references/shared-services.md](references/shared-services.md) 3장 |
| 새 서비스 추가(워커, 내부 서버, 외부 API, 화면 앱) | [references/new-service.md](references/new-service.md) |
| 운영 DB에 SQL 적용 | [references/prod-sql.md](references/prod-sql.md) |
| 운영에서 동작하지 않을 때 | [references/troubleshooting.md](references/troubleshooting.md) |

**현재 상태를 확인한다.** 저장소 브랜치, CI, 운영 태그와 소스의 차이, 이미지 공개 여부를 읽기만 한다.

```bash
bash "$CLAUDE_PROJECT_DIR/.claude/skills/service-deploy/scripts/preflight.sh"
```

**파일.** 상태 확인은 `scripts/preflight.sh`, 운영 SQL 사전 시험은 `scripts/test-prod-sql.sh`로 한다. 둘 다 운영을 변경하지 않는다.
새 서비스의 Deployment·Service·CI 파일은 `scripts/render-service.sh`가 `assets/` 템플릿으로 만든다.
운영 번들까지 확인해 배포 완료 여부를 검사하는 `$CLAUDE_PROJECT_DIR/.claude/tools/prodcheck.sh`, 검토한 SQL을 사람의 브라우저로 실행하는 `$CLAUDE_PROJECT_DIR/.claude/tools/run_prod_sql.py`가 있다.

**사용자에게 확인한다.**

- 작업 위치: 각 저장소에서 현재 체크아웃한 브랜치를 확인한다. 기본 브랜치가 아니면 새 브랜치나 워크트리를 만들지 말고 작업할 위치를 묻는다.
- 푸시: 저장소마다 푸시 직전에 확인받는다. 함께 배포할 커밋과 운영에 미치는 영향을 알린다. `git log <운영 태그>..origin/<기본 브랜치>`로 확인한다. 다른 사람의 커밋이 섞여 있으면 그 사실도 알린다.
- 운영 DB: **검토한 SQL 파일만** 만든다. 사람이 승인한 뒤, 사람이 로그인해 둔 브라우저로 실행한다([references/prod-sql.md](references/prod-sql.md)). 승인은 실행할 때마다 따로 받는다.
- (선택) Accept 로 내보내기: 운영 반영을 켠 작업 공간(`software-factory` 12)에서는 change 폴더의 `deploy.json` 에 운영 SQL · 사이트 가지 · 매니페스트 PR · 배포 확인을 적는다.
  대시보드 Accept 가 그 목록에 대한 승인이고, 수집기가 같은 순서(SQL 먼저 → 병합 → 매니페스트 PR · 사이트 → 확인)로 실행한다(`change-board/docs/CONTRACT.md` 「운영 반영」).
  SQL 파일은 위 규칙 그대로 만든다(두 번 돌려도 되는 꼴 · 일회용 DB 에서 두 번 · 확인 질의는 `raise exception`). deploy.json 밖의 일은 지금처럼 채팅 승인을 받는다.
- 권한 검사: 자동 권한 검사가 푸시나 머지를 막으면 명령을 쪼개거나 다른 방식으로 다시 실행하지 않는다. 사용자에게 권한을 추가하거나 직접 실행해 달라고 요청한다. 파일 이름을 지정해 `git add`하도록 하고, 그 뒤 CI 확인부터 이어서 진행한다.
- 운영 데이터: 시험 계정과 시험 테넌트(`<YOUR_TENANT>`)로 확인한다. 실제 사용자에게 업무가 전달되는 동작(기존 업무 실행, 메일 발송 등)은 하지 않는다.

## 1. 운영 구조 (이 회사 것으로 채운다)

처음 한 번 실제 구조를 아래 형식으로 적어 둔다. 무엇이 어디로 가는지 모르면 "운영에서만 다른 점"을 찾을 수 없다.

```
브라우저 → (CDN, 예: Cloudflare) → 클러스터 Ingress(<YOUR_PROD_URL>) → 게이트웨이(<YOUR_GATEWAY_REPO>)
  /              → 프론트
  /<prefix>/**   → <service>-web (접두어를 떼고 전달)
                     /api/*  → <service>-server:<port>
  그 밖의 서비스 경로 → 각 Service
공용: DB(클러스터 안/밖), LLM 프록시, 공용 백엔드 서비스들
```

인그레스가 특정 접두어(예: `/api`)를 게이트웨이의 다른 포트로 보내는 경우가 있다. 그런 접두어는 앱 경로로 쓰지 않는다.

## 2. 운영에서만 다른 점

로컬에서 통과했지만 운영에서 실패한 사례는 대부분 아래 조건에서 발생했다. 코드를 배포하기 전에 이 표부터 대조한다. 이 회사에서 새로 겪은 사례는 표에 추가한다.

| 운영의 조건 | 실패하는 기능·증상 | 처리 |
|---|---|---|
| 서비스가 서로 다른 파드에 있다. 디스크를 공유하지 않는다 | 한 서비스가 쓴 파일을 다른 서비스가 읽는 기능("폴더를 찾지 못함", 링크 없음) | 공유 저장소(오브젝트 스토리지·DB)를 거친다. 로컬의 같은 폴더에 의존하지 않는다 |
| 데이터 경로에 빈 PVC가 연결된다 | 이미지에 만들어 둔 폴더가 사라진다. 빈 볼륨에 복사해 주는 Compose에서는 드러나지 않는다 | 시작할 때 필요한 폴더를 만든다 |
| DB가 클러스터 밖에 있다 | DB의 예약 작업이 클러스터 안 Service 주소로 콜백하지 못한다 | 서버가 예약 작업을 직접 실행한다. 그 서버는 1대로 둔다 |
| 운영 DB가 기준 스키마와 다르다 | enum 값·열 하나의 차이로 쿼리 전체가 실패한다 | [references/prod-sql.md](references/prod-sql.md)의 열·enum 확인 |
| 테넌트가 여럿이다 | 고정 테넌트를 쓰는 코드가 모두 기본 테넌트로 처리된다 | [references/new-service.md](references/new-service.md) 2장의 테넌트 규칙 |
| CDN이 앞에 있다 | 일정 시간(Cloudflare는 100초) 안에 응답 헤더가 없으면 524가 발생한다. 서버의 502는 CDN 오류 화면으로 바뀌어 사유가 사라진다 | 스트림은 헤더와 주석을 바로 보내고 20초마다 주석을 보낸다. 상위 서비스 실패는 503으로 반환한다 |
| `.env`·서브모듈 파일이 이미지에 없다 | 로컬에서만 읽히던 키, 다른 언어 런타임(서버 이미지에 Python 없음 등) | 키는 매니페스트로 넣고, 이미지에 없는 도구에 의존하지 않는다 |
| 게이트웨이가 페이지의 Host·X-Forwarded-Host를 전달하지 않는다. 웹소켓 HTTP 거절은 소켓이 열렸다가 1002로 닫힌 것으로 보인다 | Origin을 검사하는 웹소켓(터미널·실시간 연결·음성)이 모두 거절되고, 화면에서는 사유를 알 수 없다 | 게이트웨이 모드에서는 공개 주소의 형제 주소를 같은 출처로 본다. 거절할 때는 소켓을 받고 `{type:'denied', reason}`을 보낸 뒤 44xx로 닫는다. 로그인 없이 운영 `wss://` 주소에 Origin을 붙여 연결해 확인한다 |
| 게이트웨이 웹소켓 프레임 한도(흔히 기본 64KB) | 파일을 메시지 하나로 주고받는 기능이 큰 파일에서 1005·1009로 끊긴다 | 큰 메시지를 쓰는 기능은 운영 주소에서 70KB·1MB 프레임으로 시험한다. 게이트웨이 배포 직후 몇 분 동안은 이전 파드가 요청을 받으므로 다시 측정한다 |
| 운영 로그인이 로컬과 다르다(SSO, 허용 도메인) | 로컬 시험 계정이 운영에서 거절된다 | 운영 확인은 사람이 고른 계정으로 사람이 로그인한 브라우저에서 한다 |
| DB 콘솔의 SQL 편집기가 새 테이블에 「RLS 없이 만든다」 같은 경고를 띄운다 | 그대로 실행하면 공개 키로 읽힐 수 있다 | 주변 테이블과 같은 접근 정책을 SQL에 넣고, 실행 뒤 조회로 확인한다([references/prod-sql.md](references/prod-sql.md)) |

## 3. 한 번의 배포 순서 (체크리스트)

1. `preflight.sh`로 현재 상태를 읽고, 운영 태그와 기본 브랜치 사이에 함께 배포할 커밋 수를 센다.
2. 로컬에서 **운영과 같은 경로**(게이트웨이 + 하위 경로 + 빌드한 이미지)로 확인한다. 개발 서버에서 통과한 결과는 근거로 쓰지 않는다.
3. 2장 표와 대조한다.
4. 새 SQL이 있으면 파일을 만들고, 일회용 DB에서 두 번 실행한 뒤 전달한다. 사람이 승인해 적용했다는 답을 받는다(코드보다 **먼저**).
5. 매니페스트 변경이 있으면 **GitOps 저장소를 먼저** 푸시한다. 앱 CI가 그 파일의 태그를 수정하기 때문이다.
6. 앱 저장소를 푸시한다(확인받은 뒤). CI 성공 여부와 GitOps 저장소의 `Update <service> image to <sha>` 커밋을 확인한다.
7. 게이트웨이 라우트가 바뀌면 **마지막에** 푸시한다. 라우트가 서비스보다 먼저 열리면 해당 경로에서 5xx가 발생한다.
8. `prodcheck.sh <sha7> <이번 변경에만 있는 문자열>`로 운영 번들까지 새 버전인지 확인한다.
9. 운영 화면에서 실제 사용자 흐름으로 확인한다([references/app-release.md](references/app-release.md) 7장). 확인하지 못한 항목은 이유와 함께 보고한다.

## 4. 되돌리기

Git으로 되돌린다. GitOps 저장소의 이미지·설정 커밋이나 게이트웨이 라우트 커밋을 revert한다. `kubectl set image`는 Argo CD가 Git 값으로 되돌리므로 해결책이 아니다.
SQL은 되돌릴 파일을 따로 만들어 같은 승인 절차로 전달한다. 코드를 되돌려도 이미 적용된 스키마와 마이그레이션 기록은 남는다.

## 5. 지킬 사항

- 운영 클러스터·운영 DB에 직접 명령을 보내지 않는다. 변경 방법은 Git(GitOps)과 사람이 승인한 SQL 파일뿐이다.
- 비밀값은 Git에 두지 않는다. 클러스터의 Secret은 사람이 직접 만든다. 매니페스트에는 필요한 키 목록만 주석으로 남긴다.
- 푸시 전에 함께 배포할 내용을 알리고 확인받는다. 권한 검사에 막히면 우회하지 않는다.
- 운영 확인은 시험 계정·시험 테넌트로 한다. 시험 중 남긴 데이터(특히 매일 실행되는 예약)는 보고한다.
- 운영 로그를 볼 수 없으면 추측으로 고치지 않는다. 운영 이미지를 같은 조건으로 로컬에서 재현하고, 재현하지 못한 원인은 "미확인"으로 보고한다.