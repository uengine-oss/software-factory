# 11장. 운영 반영

> 운영 반영은 `service-deploy` 절차를 따릅니다. 순서는 앱 CI → GitOps 저장소 → Argo CD이고, 운영 DB에는 검토한 SQL 파일을 일회용 DB에서 두 번 돌려 본 뒤 실행할 때마다 사람의 승인을 받습니다. 처음 설치하면 운영 반영은 꺼져 있어 Accept와 별개입니다. Accept 뒤의 운영 SQL · 사이트 올리기 · 배포는 채팅으로 승인받습니다. 운영 반영을 켜면(`software-factory` 12단계 · 7장 ④) Accept가 곧 그 change의 운영 반영 승인이 되고, 수집기가 이 일까지 맡습니다.

Argo CD는 `<YOUR_DEPLOY_REPO>`의 기본 브랜치를 운영에 그대로 적용합니다. 그래서 앱 저장소의 기본 브랜치에 푸시하면 CI를 거쳐 곧 운영에 반영됩니다.
Claude는 운영 클러스터와 운영 DB에 직접 명령을 보내지 않습니다. 변경하는 방법은 Git(GitOps)과 사람이 승인한 SQL 파일뿐입니다.

## Accept와 운영 반영의 관계

Accept는 「이 결과를 운영에 낸다」는 뜻입니다. 그래서 Accept 뒤의 반영 작업(PR 병합, 그 change의 운영 SQL, 사이트 올리기, 배포 매니페스트 PR)은 사람의 Accept를 받아 작동하는 **수집기**가 맡습니다. Claude가 스스로 권한을 넓히는 것이 아닙니다.

| 일 | 운영 반영 꺼짐(처음 설치) | 운영 반영 켬(`software-factory` 12단계) |
|---|---|---|
| PR 병합 · archive | Accept를 받은 수집기가 합니다(7장) | 같음 |
| 운영 SQL · 사이트 푸시 · 배포 PR · 배포 확인 | Accept와 별개로 채팅에서 한 줄로 승인을 받습니다. Accept만으로 Claude가 직접 실행하지 않습니다 | change 폴더의 `deploy.json`에 적은 것을 Accept 때 수집기가 합니다. 운영 SQL은 병합 전, 나머지는 병합 뒤 |

운영 반영이 꺼져 있을 때 deploy.json이 있는 change를 Accept하면 `실패: 반영 준비 — 설정 없음(…)`으로 멈추고 아무것도 바꾸지 않습니다. deploy.json이 없는 change는 영향을 받지 않습니다.

main 병합이 곧 운영 배포인 저장소라면 운영 반영이 꺼져 있어도 Accept가 사실상 배포 승인이 됩니다. 그래서 Claude는 검수 요청 **전에** 그 change가 운영에서 무엇을 바꾸는지(SQL 파일 · 사이트 브랜치 · 배포 PR)를 record.md에 적어 둡니다(운영 반영을 켰다면 `deploy.json`에도). 검수하는 사람이 Accept를 누르기 전에 볼 수 있게 하기 위해서입니다.

## ① 말로 시키기

### 처음 한 번 — 우리 배포 방식에 맞추기

```text
service-deploy 를 우리 배포 방식에 맞춰 줘. 앱은 ganasoft/notes-app, 매니페스트 저장소는 gana-k8s,
게이트웨이는 없고, 운영 주소는 <YOUR_PROD_URL> 이야.
```

Claude는 스킬의 「이 회사 값」과 `deploy.conf`를 채우고, 「1. 운영 구조」에 무엇이 어디로 가는지 적습니다. 무엇이 어디로 가는지 알아야 「운영에서만 다른 점」을 찾을 수 있습니다.
「2. 운영에서만 다른 점」 표(서로 다른 파드라 디스크를 공유하지 않음, 빈 PVC, CDN 시간 초과, 웹소켓 프레임 한도 등)는 그대로 두고, 우리 회사에서 새로 겪은 일만 덧붙이게 합니다.

### 한 번의 배포

```text
add-dark-mode-toggle 운영에 반영해
```

Claude가 따르는 순서는 다음과 같습니다.

1. `preflight.sh`로 현재 상태를 확인하고, 운영 태그와 기본 브랜치 사이에 함께 배포될 커밋 수를 셉니다.
2. 로컬에서 **운영과 같은 경로**(게이트웨이 + 하위 경로 + 빌드한 이미지)로 확인합니다. 개발 서버에서 통과한 것은 근거로 쓰지 않습니다.
3. 「운영에서만 다른 점」 표와 대조합니다.
4. 새 SQL이 있으면 파일을 만들고 일회용 DB에서 두 번 돌린 뒤 전달합니다. 사람이 승인해 적용했다는 답을 받습니다(코드보다 **먼저**).
5. 매니페스트가 바뀌면 GitOps 저장소를 **먼저** 푸시합니다. 앱 CI가 그 파일의 태그를 고치기 때문입니다.
6. 앱 저장소를 푸시합니다(확인받은 뒤). CI 성공과 GitOps 저장소의 `Update <service> image to <sha>` 커밋을 확인합니다.
7. 게이트웨이 라우트가 바뀌면 **마지막에** 푸시합니다. 라우트가 서비스보다 먼저 열리면 그 경로에서 5xx가 발생합니다.
8. `prodcheck.sh <sha7> <이번 변경에만 있는 문자열>`로 운영 번들까지 새 버전인지 확인합니다.
9. 운영 화면에서 시험 계정 · 시험 테넌트(`<YOUR_TENANT>`)로 실제 사용자 흐름을 확인합니다. 확인하지 못한 것은 까닭과 함께 보고합니다.

저장소마다 푸시 직전에 Claude는 함께 배포될 커밋과 운영에 미치는 영향을 알리고 확인을 받습니다. 다른 사람의 커밋이 섞여 있으면 그 사실도 알립니다.

### 운영 SQL

```text
SQL 적용 화면 보여 줘
```

Claude가 이렇게 부릅니다.

```bash
# 일회용 DB에서 두 번(두 번째도 오류가 없어야 다시 돌려도 안전하다)
bash "$CLAUDE_PROJECT_DIR/.claude/skills/service-deploy/scripts/test-prod-sql.sh" <기준 스키마 폴더> <out-dir>/prod-core.sql
# 빈 실행: 사람이 로그인해 둔 Chrome 의 SQL 편집기에 채우기만 하고 화면을 남긴다
CHROME_DEBUG_PORT=<CHROME_DEBUG_PORT> python3 "$CLAUDE_PROJECT_DIR/.claude/tools/run_prod_sql.py" <out-dir>/prod-core.sql <YOUR_DB_PROJECT_REF> --dry
```

Claude는 SQL이 무엇을 하는지, 기존 테이블 · 함수를 바꾸는지, 되돌릴 때 쓸 파일이 무엇인지 설명합니다. 사람이 「적용해」라고 승인하면 그때만 실행합니다.

```bash
CHROME_DEBUG_PORT=<CHROME_DEBUG_PORT> python3 "$CLAUDE_PROJECT_DIR/.claude/tools/run_prod_sql.py" <out-dir>/prod-core.sql <YOUR_DB_PROJECT_REF> --approved
```

승인은 그 파일을 한 번 실행하는 데만 유효합니다. 같은 파일을 다시 돌리거나 다른 파일을 돌리려면 다시 승인을 받습니다. Claude는 운영 DB 비밀번호나 서비스 키를 쓰지 않습니다.
사람이 로그인해 둔 Chrome에 자기 탭을 하나 열어 실행하고, 그 탭만 닫습니다.

### 되돌리기

```text
방금 배포 되돌려
```

Git으로 되돌립니다. GitOps 저장소의 이미지 · 설정 커밋이나 게이트웨이 라우트 커밋을 revert합니다. `kubectl set image`는 Argo CD가 Git 값으로 되돌리므로 해결책이 아닙니다.
SQL은 되돌리는 파일을 따로 만들어 같은 승인 절차로 전달합니다. 코드를 되돌려도 이미 적용된 스키마와 마이그레이션 기록은 남습니다.

## ② 화면

### prodcheck 출력

`prodcheck.sh`는 읽기만 합니다. 아무것도 푸시하거나 재시작하지 않습니다. 세 단계를 차례로 기다립니다.

```
run <실행 번호>                  ← 그 커밋의 배포 워크플로 실행을 찾음
run exit 0                       ← 그 실행이 성공으로 끝남
gitops: …                        ← GitOps 매니페스트의 이미지 태그에 그 sha 가 들어감(Argo CD 가 적용)
bundle has: 새 버튼 이름          ← 운영 페이지의 JS 번들에서 이번 변경에만 있는 문자열을 찾음
```

`bundle has:`까지 나와야 운영 화면이 새 버전입니다. 20분쯤 지나도 문자열을 찾지 못하면 `bundle check timed out`으로 끝납니다. 중간에 멈추면 멈춘 단계에서 원인을 찾습니다.

### SQL 빈 실행 화면

`--dry`는 SQL 편집기에 파일 내용을 채우기만 하고 실행하지 않은 화면을 SQL 파일 옆에 사진(`prod-sql-run.png`)으로 남깁니다. 사람은 그 화면과 설명을 보고 승인할지 정합니다.
DB 콘솔이 새 테이블에 「RLS 없이 만든다」 같은 경고를 띄우면 그대로 실행하지 않습니다. 주변 테이블과 같은 접근 정책을 SQL에 넣었는지 확인합니다.

## ③ 만들어진 것 읽기

### 운영 SQL 파일

- 저장소의 마이그레이션 폴더에 번호를 붙인 파일로만 만듭니다. 대화창에 붙여 넣은 문장은 실행하지 않습니다.
- 새 파일에는 이미 적용된 파일 **뒤에** 정렬되는 번호를 붙입니다. 앞에 끼워 넣으면 증분 적용에서 누락됩니다.
- 여러 번 돌려도 결과가 같게 씁니다(`create … if not exists` 등).
- **기존 테이블 · 함수를 바꾸는 문장**(`alter table <공용 테이블>`, `create or replace function`, 트리거)은 따로 짚어 보고합니다. 같은 DB를 쓰는 다른 제품도 영향을 받기 때문입니다.
- 되돌리는 SQL을 따로 만들어 둡니다.

### record.md의 운영 반영 메모

검수 요청 전에 record.md 「## 범위 밖 · 남은 것」이나 별도 줄에, 이 change가 운영에서 무엇을 바꾸는지 적혀 있어야 합니다. 예를 들면 「운영 SQL `server/sql/031_trash.sql`(새 테이블 하나, 되돌리기 `031_trash_down.sql`)」 같은 줄입니다.
PO는 이 줄을 보고 Accept와 운영 반영 승인을 함께 판단합니다. 운영 반영을 켰다면 같은 내용을 change 폴더의 `deploy.json`에 적습니다. 대시보드 Accept 창에서 그 목록을 보여 줍니다(7장 ④).

## 확인 문제

1. 운영 반영을 켜지 않은 작업 공간에서 PO가 Accept를 눌렀습니다. 이 change의 운영 SQL을 Claude가 바로 실행하나요?
2. 어제 승인받은 SQL 파일을 오늘 다른 운영 DB에도 돌려야 합니다. 다시 승인을 받아야 하나요?
3. 운영이 이상해서 되돌리려 합니다. `kubectl set image`로 이전 이미지를 올리면 되나요?

<details><summary>정답</summary>

1. 아닙니다. 운영 반영이 꺼져 있으면 수집기는 병합과 archive까지만 합니다. 운영 SQL은 Accept와 별개로, 빈 실행 화면을 보여 주고 채팅에서 승인을 받은 뒤에 실행합니다. 운영 반영을 켰다면 그 change의 `deploy.json`에 적힌 SQL을 수집기가 병합 전에 실행합니다. 이때는 Accept가 곧 승인입니다.
2. 받아야 합니다. 승인은 그 파일을 한 번 실행하는 데만 유효합니다.
3. 안 됩니다. Argo CD가 Git 값으로 되돌립니다. GitOps 저장소의 이미지 · 설정 커밋을 revert합니다.

</details>

이전: [10장. 영상](10-videos.md) · 다음: [12장. 메모리 · 훅 · 도구](12-memory-hooks-tools.md)
