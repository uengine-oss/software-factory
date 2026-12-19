# 7장. 검수 → Accept → 병합

> Claude의 일은 병합이 아니라 「검수 대기」에 올리는 데서 끝납니다. PR이 있는 저장소는 `gh pr ready`로, PR이 없는 change는 `review-request.sh`로 올립니다. PO가 대시보드에서 Accept를 누르면 수집기가 archive와 병합을 합니다. 버림 · 보류 · 피드백도 같은 화면에서 처리하고, 채팅에서 「병합해」라고 하면 그때 Claude가 병합합니다. 운영 반영을 켜 두면(선택) Accept 한 번으로 그 change의 운영 SQL · 사이트 올리기 · 배포까지 승인합니다.

시험이 통과하자마자 병합하면 사람이 결과를 보고 판단할 틈이 없습니다. 그래서 끝난 일은 「검수 대기」에 두고, 사람이 결과(데모 · 문서)를 본 뒤 판단합니다.

## ① 말로 시키기

### 구현을 마친 뒤 Claude가 하는 일

사람은 아무 말도 하지 않아도 됩니다. Claude는 `change-board` 스킬 4절에 따라 다음을 진행합니다.

1. 작업 트리 안에서만 구현합니다(`notes-app-add-dark-mode-toggle`, 브랜치 `feat/add-dark-mode-toggle`). 기능 작업이면 8장의 아홉 칸을 따릅니다.
2. 시험을 돌리고, 통과한 명령과 결과를 record.md에 적습니다.
3. 스펙 델타를 실제 구현에 맞춰 씁니다. 아키텍처가 바뀌었으면 design.md도 씁니다. tasks.md는 한 일의 체크 목록으로 남깁니다.
4. record.md에 한 일 · 시험 · 영상 링크 · 범위 밖 · 남은 것을 적습니다.
5. **병합 전 독립 검토.** 새 문맥에서 시작하는 검토 에이전트에게 결론 없이 diff와 스펙 절만 줍니다. 지적 사항을 수정한 뒤에는 같은 검토자에게 고친 커밋만 보여 확인 검토를 받고, 「깨끗함」이 나올 때까지 되풀이합니다. 지적 사항을 수정할 때마다 그 사례를 재현하는 시험을 더합니다.
6. 작업 트리에서 커밋합니다. 원격 저장소가 있으면 브랜치를 푸시하고 PR을 초안으로 엽니다(`gh pr create --draft`).
7. 검수 요청을 하고 사람에게 「검수 대기에 올렸어요 — 대시보드에서 Accept(또는 피드백 · 거절)」라고 보고합니다.

7에서 Claude가 이렇게 부릅니다.

```bash
# PR 이 없는 저장소(원격 없음 · 코드 없는 change)
bash .claude/tools/change/review-request.sh ~/work/notes-app-add-dark-mode-toggle/openspec/changes/add-dark-mode-toggle
git add -A && git commit -m "add-dark-mode-toggle: 검수 요청"

# PR 이 있는 저장소 — 초안 해제가 곧 검수 요청, archive 미리 보기를 위해 review-request.sh 도 돌린다
gh pr ready <번호>
bash .claude/tools/change/review-request.sh <작업 트리>/openspec/changes/add-dark-mode-toggle
```

`review-request.sh`는 줄을 쓰기 전에 그 저장소 `openspec/`의 **임시 사본**에서 `openspec archive <이름> --yes`를 미리 돌려 봅니다. 실제 파일은 건드리지 않습니다.
스펙 델타 형식이 잘못되어 archive가 멈추면 종료 코드 2로 끝나고 「고칠 곳」을 출력합니다. 이때 검수 요청 줄은 쓰지 않습니다. Claude는 고칠 곳을 고친 뒤 다시 부릅니다.

### 채팅에서 「병합해」

대시보드 대신 채팅으로 승인할 수도 있습니다.

```text
add-dark-mode-toggle 병합해
```

Claude가 이렇게 합니다.

```bash
# 그 change 의 브랜치(작업 트리)에서
openspec archive add-dark-mode-toggle -y
git add -A && git commit -m "archive: add-dark-mode-toggle"
# 기본 브랜치(main) 체크아웃에서
git merge --no-ff feat/add-dark-mode-toggle -m "Merge feat/add-dark-mode-toggle — 채팅 승인"
# PR 이 있는 저장소라면 위 병합 대신: gh pr merge <번호> --merge
```

권한 검사가 병합을 막으면 Claude는 명령을 나누거나 우회하지 않고, 사람에게 권한을 더하거나 직접 실행해 달라고 요청합니다.

### 충돌 — 「병합 실패」

검수 대기 중에 main이 앞서 나가 PR과 충돌하면 카드는 「병합 실패」로 가고 「충돌 — main 합치기 필요」가 보입니다. Accept가 충돌로 멈추면 Claude는 감시 줄로 알게 됩니다. 그 전에 보드에서 먼저 봤다면 「충돌 풀어 줘」라고만 말하면 됩니다.
Claude는 PR 브랜치에 main을 merge해 충돌만 풉니다(리베이스 · force push 금지). 그다음 관련 시험을 돌리고 푸시합니다.
main만 합친 커밋은 검수한 내용을 바꾸지 않으므로 다시 검수받지 않습니다. 사람에게는 「다시 Accept 해 주세요」라고 한 줄만 알립니다. Accept는 새 사건으로 처음부터 다시 진행합니다.
충돌을 풀다가 PR 자체의 코드나 동작을 바꿔야 한다면 이 규칙에 해당하지 않으므로 채팅으로 묻습니다.

## ② 화면 — 카드의 단추

「검수 대기」 카드의 자세히 보기에는 단추 네 개가 있습니다.

| 단추 | 누가 | 하는 일 |
|---|---|---|
| 「Accept」(검수 통과 → 병합 · archive) | PO | 확인 창 「Accept — 검수 통과」 → 「Accept 보내기」. PR이 있으면 지금 PR 머리 커밋을 승인합니다 |
| 「피드백 보내기」 | 역할이 있는 누구나 | 글을 써서 보냅니다(⌘/Ctrl+Enter). record.md 「## 피드백」에 붙고 Claude가 반영합니다 |
| 「보류」 / 「보류 풀기」 | PO | 병합을 멈춰 둡니다. 보류 중에는 Accept를 받지 않고, 진행 중이던 Accept도 멈춥니다 |
| 「버림」 | PO | 확인 창 「버림 — 병합하지 않음」(까닭은 선택) → 「버림 보내기」. 수집기가 PR을 닫습니다. 브랜치와 작업 트리는 남습니다 |

- Accept 단추는 **「검수 대기」에서만** 열립니다. 다른 단계에서는 닫혀 있고, 「아직 작업 중이에요 — 작업자가 검수 요청을 하면 …」처럼 까닭이 보입니다.
- Accept · 보류 · 버림은 PO에게만 열립니다. 다른 사람에게는 「PO 만」이 보입니다.
- 진행 상황은 카드와 시트 「변경」 탭의 「사건 진행」 칸에 단계마다 보입니다(예: `accept: 진행 중 — CI 기다림`).

### Accept 뒤 수집기의 걸음

Accept는 1분마다 한 단계씩 진행되는 상태 기계입니다.

```
PR 이 있는 저장소:  확인 → archive 커밋 「archive: <이름>」 푸시 → CI 기다림(60분까지) → gh pr merge --merge --match-head-commit
원격 없는 저장소:   확인 → 작업 트리 브랜치에서 archive 커밋 → 로컬 main 에 git merge --no-ff
```

확인 단계에서는 PR이 열려 있는지 · 초안이 아닌지 · 충돌이 없는지 · CI가 성공했는지 · 검수한 머리 커밋과 같은지 · PR diff에 이 change가 들어 있는지를 봅니다. 하나라도 어긋나면 멈추고 다시 시도하지 않습니다. 문제를 고친 뒤 새 Accept로 처음부터 다시 시작합니다.

| 처리 결과 | 뜻 |
|---|---|
| `진행 중 — …` | 걸음을 진행하는 중(예: `진행 중 — CI 기다림`) |
| `병합됨 <sha> · archive <폴더>` | 끝. 다음 회차부터 카드는 「종료」 |
| `거절: 아직 검수 대기가 아님(구현 중)` | 검수 요청을 하지 않은 change. 아무것도 하지 않습니다 |
| `거절: 보류 중` | 「보류 풀기」 뒤에 다시 Accept합니다 |
| `실패: …` | 초안 · 충돌 · CI 실패 · CI 시간 초과 · 머리 커밋이 바뀜 · archive 검증 실패 등. Claude가 까닭을 고치고 「다시 Accept 해 주세요」라고 알립니다 |
| `작업 트리에 미커밋 — change 밖 N개` | 커밋하지 않은 파일이 남아 있음. Claude가 정리합니다 |

## ③ 만들어진 것 읽기

### review-request.sh 출력과 record.md

통과하면 이렇게 출력됩니다.

```
archive 미리 보기 통과 — openspec archive add-dark-mode-toggle --yes(임시 사본, 실제 파일은 그대로)
검수 요청 — - 검수 요청 · 2026-12-07 15:40 → …/openspec/changes/add-dark-mode-toggle/record.md
```

record.md 끝에는 이 절이 생깁니다. 줄은 항상 하나이며, 다시 실행하면 새 시각으로 바뀝니다.

```markdown
## 검수 요청

- 검수 요청 · 2026-12-07 15:40
```

PR이 없는 change는 이 줄이 있어야 「검수 대기」가 됩니다. record.md가 있다는 것만으로는 안 됩니다(작업하는 동안에도 record.md를 쓰기 때문입니다).
피드백을 받아 다시 고치기 시작하면 Claude가 `review-request.sh <change 폴더> --clear`로 줄을 지웁니다. 그러면 카드는 「구현 중」으로 돌아가고, 고친 뒤 다시 검수 요청을 합니다.

실패하면 이렇게 출력됩니다(종료 코드 2).

```
검수 요청 거절 — archive 미리 보기 실패(openspec 이 멈춤 — 종료 코드 0)
  openspec archive add-dark-mode-toggle --yes 를 openspec/ 임시 사본에서 돌렸다. 실제 파일은 그대로다.
  스펙: theme-toggle
  ✗ … Requirement must contain SHALL or MUST keyword
  고칠 곳:
    - 이 change 의 delta openspec/changes/add-dark-mode-toggle/specs/theme-toggle/spec.md
  고친 뒤 다시 부른다. 검수 요청 줄은 쓰지 않았다.
```

### Accept가 끝난 뒤 저장소

```
openspec/
├── specs/theme-toggle/spec.md                              스펙 델타가 합쳐진 본 스펙
└── changes/archive/2026-12-07-add-dark-mode-toggle/        change 폴더 전체(proposal · specs · design · tasks · record)
```

main의 기록에는 커밋 「archive: add-dark-mode-toggle」과 병합 커밋이 보입니다. 이 change는 보드의 「종료」 열에 30일 동안 남습니다.

### 버린 change의 뒷정리

버림 뒤에도 작업 트리와 브랜치는 남습니다. 나중에 되살릴 수 있도록 하기 위해서입니다. 정리하려면 「버린 작업 트리 정리해 줘」라고 말합니다.
`worktree-cleanup` 스킬은 삭제해도 내용이 손실되지 않는 트리만 지웁니다. `--force` 없이 `git worktree remove`, `git branch -d`를 씁니다. 바뀐 파일이나 올리지 않은 커밋이 있는 트리, 이틀 안에 바뀐 트리는 건드리지 않습니다.

## ④ 운영 반영(선택) — Accept가 곧 운영 반영 승인

처음 설치한 작업 공간에서는 운영 반영이 **꺼져 있습니다**. 이때 Accept는 위의 병합 · archive만 하고, 운영 SQL · 사이트 올리기 · 배포는 11장의 절차대로 채팅에서 승인받습니다.
운영 반영을 켜 두면 Accept 한 번으로 그 change의 운영 반영까지 승인합니다. 수집기가 병합 전에 운영 SQL을 돌리고, 병합 뒤에 배포 PR · 사이트 올리기 · 배포 확인을 진행합니다.

### 말로 켜기

```text
운영 반영 켜 줘. 운영 SQL 은 notes 저장소의 DB 에 돌리고, 사이트는 ~/work/ganasoft.github.io 에 올려.
```

`software-factory` 12단계가 진행됩니다. 사람은 무엇을 내보낼지 정하고, 운영 SQL을 쓴다면 DB 콘솔에 로그인한 Chrome을 원격 디버깅 포트(`.env`의 `CHROME_DEBUG_PORT`)로 띄워 둡니다.
Claude는 `install/deploy.example.json`을 설정 폴더의 `deploy.json`으로 복사한 뒤 사용하는 칸만 채우고, doctor의 「운영 반영」 줄이 [통과]인지 확인합니다. 끄려면 그 파일을 지웁니다.

### 작업자가 하는 일 — change 폴더의 deploy.json

운영에 반영할 내용이 있는 change라면 Claude가 검수 요청 전에 change 폴더에 `deploy.json`을 씁니다. 모든 칸은 선택 사항입니다.

```json
{"prod_sql": [{"file": "server/sql/031_trash.sql", "verify": "server/sql/verify/031_trash.sql"}],
 "homepage": [{"branch": "publish/trash-tutorial"}],
 "deploy_check": {"workflow": "notes-build-and-deploy", "url": "https://<YOUR_PROD_URL>/", "bundle_text": "휴지통"}}
```

- `prod_sql`: 두 번 돌려도 결과가 같은 SQL 파일과 결과가 틀리면 `raise exception`으로 실패하는 확인 질의입니다. 일회용 DB에서 먼저 두 번 돌려 봅니다(11장).
- `homepage`: 회사 사이트 저장소의 가지입니다. `{"branch": …}`만 받습니다.
- `k8s_prs`(위 예에는 없음): 함께 병합할 배포 매니페스트 PR(`owner/repo#번호`)입니다. `deploy_check`: 병합 커밋의 배포 실행이 성공했는지, 운영 페이지에 새 글이 보이는지 확인합니다.

`review-request.sh`는 archive 미리 보기보다 먼저 이 파일을 봅니다. 형식이 맞는지, 파일이 저장소에 있는지, 두 번 돌려도 되는 SQL인지, 확인 질의에 `raise exception`이 있는지 확인합니다.
통과하면 「deploy.json 미리 보기 통과 — Accept 하면 운영에 나가는 것: …」을 한 줄로 출력합니다. 어긋나면 종료 코드 2로 끝나고 검수 요청 줄을 쓰지 않습니다.

### 화면 — Accept 창

- 카드에 「운영 반영 N」이 붙습니다. 자세히 보기의 「Accept 하면 운영에 나가는 것」에서 항목마다 종류 · 대상 · 병합 전/뒤 · 상태를 봅니다.
- Accept 단추 아래 글이 「검수 통과 → 병합 · 운영 반영 N가지」로 바뀌고, 확인 창 제목은 「Accept — 검수 통과 · 운영 반영」이 됩니다. 나갈 것을 빨간 경고로 다시 보여 주며, 수집기는 따로 묻지 않습니다.

### 처리 결과

| 처리 결과 | 뜻 |
|---|---|
| `진행 중 — 병합 전 반영 차례(운영 SQL 031_trash.sql)` | 병합하기 전에 운영 SQL을 돌릴 차례 |
| `병합됨 <sha> · archive <폴더> · 반영됨 — 운영 SQL 031_trash.sql · 홈페이지 <sha>(가지 1) · 배포 성공 · 번들 확인` | 모두 끝남 |
| `실패: 반영 준비 — 설정 없음(<설정 폴더>/deploy.json)` | 운영 반영이 꺼진 작업 공간에서 deploy.json이 있는 change를 Accept했습니다. 아무것도 바꾸지 않았습니다. 운영 반영을 켜거나, deploy.json을 빼고 11장의 절차대로 진행합니다 |
| `실패: 운영 SQL <파일> — …` | 병합 전에 멈춤(코드는 병합하지 않음). 고친 뒤 다시 Accept하면 이미 적용한 SQL은 건너뜁니다 |
| `… · 코드는 병합됨 <sha>` | 병합 뒤에 멈춤. 코드는 이미 main에 있으므로 남은 항목은 사람이 마무리합니다(다시 Accept하지 않음) |

deploy.json이 없는 change의 Accept는 운영 반영을 켰든 껐든 위 ②의 절차대로 진행합니다.

## 확인 문제

1. 구현 중인 change에 PO가 Accept를 눌렀습니다. 어떻게 되나요?
2. `review-request.sh`가 종료 코드 2로 끝났습니다. record.md에는 무엇이 남았나요?
3. 검수 대기 중에 main과 충돌이 났습니다. Claude가 충돌을 풀면 다시 검수를 받아야 하나요?
4. 운영 반영을 켜지 않은 작업 공간에서 change 폴더에 deploy.json이 있는 change를 Accept했습니다. 어떻게 되나요?

<details><summary>정답</summary>

1. 처리 결과에 `거절: 아직 검수 대기가 아님(구현 중)`이 적히고 아무것도 일어나지 않습니다. Accept는 「검수 대기」에서만 받으며, 대시보드도 그 단계가 아니면 단추를 닫아 둡니다.
2. 아무것도 남지 않습니다. 미리 보기가 실패하면 검수 요청 줄을 쓰지 않습니다. Claude가 출력된 「고칠 곳」(대개 스펙 델타)을 고치고 다시 부릅니다.
3. main만 합쳐 충돌을 풀었다면 다시 검수받지 않습니다. 시험을 돌리고 푸시한 뒤 「다시 Accept 해 주세요」라고 알립니다. 충돌을 풀면서 PR 자체의 동작이 바뀌어야 한다면 채팅으로 묻습니다.
4. 확인 단계에서 `실패: 반영 준비 — 설정 없음(<설정 폴더>/deploy.json)`으로 멈춥니다. archive도 병합도 하지 않습니다. 운영 반영을 켠 뒤 다시 Accept하거나, deploy.json을 빼고 다시 검수 요청한 뒤 운영 반영은 11장의 절차대로 채팅에서 승인받습니다.

</details>

이전: [6장. 계획 검토](06-plan-review.md) · 다음: [8장. 기능 묶음](08-feature-bundle.md)
