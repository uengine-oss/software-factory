# 공용 서비스와 공용 설정

여러 앱·여러 테넌트가 함께 쓰는 서비스(프론트·게이트웨이, 에이전트 서버, 완성 API, LLM 프록시 등)를 배포할 때 확인한다.

## 1. 저장소별 배포 경로

푸시 전에 **기본 브랜치**를 확인한다. 저장소에 따라 main이 아닐 수 있다(master 등). 처음 한 번 이 표를 채워 둔다.

| 서비스 | 저장소 / 워크플로 | 푸시 브랜치 | 수정할 매니페스트 |
|---|---|---|---|
| 프론트 + 게이트웨이 | `<YOUR_GATEWAY_REPO>` `deploy.yaml` | main | `deployments/frontend.yaml`, `deployments/gateway.yaml` |
| (예) 에이전트 서버 | `<YOUR_GITHUB_ORG>/<agent-repo>` `deploy.yml` | master | `deployments/<agent>.yaml` |
| (예) 완성 API | `<YOUR_GITHUB_ORG>/<completion-repo>` `deploy.yaml` | main | `deployments/<completion>.yaml` |

다른 서비스는 해당 저장소의 `.github/workflows`를 먼저 읽는다. 릴리스 생성 시 실행되는 별도 운영 워크플로가 있는지도 확인한다.

- **공용 서비스 재배포는 모든 앱과 모든 테넌트에 영향을 준다.** 한 앱을 위해 공용 서비스의 기능 브랜치를 병합하면 해당 서비스가 재배포된다. 꼭 필요한지 사용자에게 확인한다. 앱이 공용 서비스의 기본 브랜치로 통과하면 병합하지 않는다.
- 푸시 후 CI 성공 여부와 GitOps 저장소의 `Update ... image to <sha>` 커밋을 확인한다.
- 운영 태그와 소스의 차이를 보고한다: `git log <매니페스트 태그>..origin/<기본 브랜치>`.

## 2. 프론트·게이트웨이와 이미지 공개

- 프론트와 게이트웨이가 한 저장소·한 워크플로를 쓰면 푸시 시 **전체를 재배포**한다. 게이트웨이 라우트 한 줄을 바꿔도 그동안 쌓인 프론트 커밋을 함께 배포한다.
- 푸시 전에 파이프라인이 정상 작동하는지 확인한다: `gh run list -R <YOUR_GITHUB_ORG>/<YOUR_GATEWAY_REPO> --workflow deploy.yaml -L 5`. 오랫동안 실패했다면 운영 버전은 기본 브랜치보다 한참 뒤처져 있다. 한꺼번에 배포할 커밋 수를 알리고 사용자가 결정하게 한다.
- 파이프라인 실패의 흔한 원인은 다음과 같다: 정적 분석 도구 버전 변경으로 인한 비정상 종료(버전을 고정한다), 타입 검사·빌드의 메모리 부족(`NODE_OPTIONS=--max-old-space-size=6144`), 빌드 JDK·런타임 버전 불일치(`setup-java` 등 버전을 맞춘다). 수정한 내용은 이 목록에 추가한다.

**이미지 패키지 공개.** 클러스터 매니페스트에 imagePullSecrets가 없으면 공개 패키지만 받는다. 개인 토큰으로 처음 올린 패키지는 비공개로 생성되고, 공개 저장소의 `GITHUB_TOKEN`으로 올린 패키지는 공개로 생성되는 경우가 많다.
어느 쪽이든 첫 CI 후 `gh api /orgs/<YOUR_GITHUB_ORG>/packages/container/<image> --jq .visibility`로 확인하고, `private`이면 사용자에게 패키지 화면(Package settings → Danger Zone → Change visibility → Public)에서 변경하도록 요청한다. API로는 변경할 수 없으며, 이미지마다 따로 변경한다.
비공개로 유지해야 하는 회사라면 사람이 클러스터에 pull Secret을 만들고 매니페스트에 `imagePullSecrets`를 넣는다.

## 3. 공용 설정

| 변경 항목 | 변경 위치 | 주의 |
|---|---|---|
| 공용 서비스 설정 | GitOps 저장소의 해당 서비스 ConfigMap | 여러 워크로드(예: 채팅 Deployment와 작업 파드 템플릿)가 함께 쓰면 env를 어느 한쪽에만 넣지 않는다. 파드를 다시 실행해야 반영되므로 재시작 여부를 확인한다 |
| 공용 서비스 비밀값 | `<service>-env` Secret | 사람이 클러스터에 만든다 |
| LLM 모델·제공사 키 | LLM 프록시(예: LiteLLM) 관리 화면 | 키 갱신과 모델 추가는 프록시 한 곳에서 하고 사용량도 그곳에 기록한다. 서비스는 프록시 주소와 프록시 키만 쓴다 |
| 여러 서비스가 함께 쓰는 제공사 키 Secret | 사람이 클러스터에서 교체 | 변경 후 해당 키를 쓰는 화면(채팅·에이전트 답)까지 확인한다 |
| 게이트웨이 라우트 | `<YOUR_GATEWAY_REPO>` | 2장의 전체 재배포 |
| 메일 발송 | 인증 서비스(예: Supabase Auth) 대시보드의 SMTP | 사용자가 수정한다. 오류 ID로 인증 로그에서 찾는다. Gmail의 `535 BadCredentials`는 앱 비밀번호가 필요하다는 뜻이다 |
| 공용 Secret·ConfigMap | 클러스터 | 사람이 처리한다. 값을 Git에 두지 않는다 |