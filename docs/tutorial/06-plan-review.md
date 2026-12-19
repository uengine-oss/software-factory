# 6장. 계획 검토 — 스펙 · 설계를 먼저

> 「스펙 · 설계 먼저 보고 진행해」라고 하거나 대시보드에서 「스펙 · 설계를 먼저 검토하고 구현」을 체크하면, Claude는 스펙 델타와 design(ADR)만 먼저 씁니다. 그다음 proposal(PO) → spec(비즈니스) → design(아키텍트)이 차례로 승인될 때까지 구현하지 않습니다. 거절할 때는 까닭을 꼭 적습니다.

계획 검토는 사람이 원할 때만 합니다. 그런 말이 없으면 5장처럼 곧바로 구현합니다.
문서는 한 번에 하나씩, 정해진 순서대로 승인합니다. 승인 · 거절은 사람이 대시보드에서만 합니다. Claude는 승인 줄을 쓰지 않고, 승인을 기다리는 동안 할 일이 없으면 기다린다고 알린 뒤 멈춥니다.

## ① 말로 시키기

```text
notes-app 에 휴지통 넣어 줘. 지운 메모를 30일 동안 되살릴 수 있게. 스펙 · 설계 먼저 보고 진행해.
```

Claude는 5장과 같은 순서로 change를 만들되 `--review-plan`을 붙입니다.

```bash
bash .claude/tools/change/new-change.sh --repo ~/work/notes-app --name add-trash-bin --title "지운 메모 휴지통(30일)" \
  --request-file /tmp/req-add-trash-bin.txt --proposal-file /tmp/proposal-add-trash-bin.md --review-plan
```

그다음에는 구현하지 않고 계획 문서만 씁니다.

1. 작업 트리의 change 폴더에 스펙 델타(`specs/<capability>/spec.md`)와 `design.md`(ADR — Mermaid 클래스 · 시퀀스 그림)를 씁니다.
2. `openspec validate add-trash-bin`이 통과하는지 확인하고, 문서를 작업 트리에 커밋합니다.
3. 사람에게 알리고 멈춥니다. 「대시보드에서 proposal(PO) → spec(비즈니스) → design(아키텍트) 차례로 승인해 주세요」.
4. 감시에 `plan-approved`가 오면 구현을 시작합니다(7장으로). `reject`가 오면 거절 사유에 맞게 그 문서를 고칩니다.

승인을 기다리는 동안 「휴지통 보관 기간은 14일로 바꿔」처럼 채팅으로 말해도 됩니다. Claude는 문서를 고쳐 커밋하고, 다시 승인을 기다립니다.

### 계획 검토가 아닌 change의 proposal 승인

5장처럼 곧바로 구현하는 change도 「접수」 · 「proposal 검토」 단계에서 PO가 proposal을 승인할 수 있습니다. 그러면 감시에 `plan-approved` 줄(「proposal 승인 — 구현 시작」)이 오고, 아직 시작하지 않은 일이면 Claude가 구현을 시작합니다.
이미 「구현 중」 이후라면 승인만 기록됩니다. spec · design을 쓴 change라면 그 문서들도 같은 차례로 승인할 수 있지만, Accept를 막지는 않습니다. 검수 대기 카드에 「spec · design 승인 전」처럼 안내만 표시됩니다.

## ② 화면 — 「문서 승인」

카드와 자세히 보기에 문서 승인 줄이 보입니다.

```
proposal ✓ PO → spec ✕ 비즈니스 → design ○ 아키텍트
```

✓는 승인, …는 처리 중, ✕는 거절됨, ○는 아직 승인되지 않았다는 뜻입니다. 보드에서는 카드가 승인되지 않은 첫 문서의 열에 놓입니다(「접수」 · 「proposal 검토」 · 「spec 검토」 · 「design 검토」). 요약 칸 「승인 기다림」은 이 네 열을 합친 수입니다.

자세히 보기의 「문서 승인」에는 문서마다 「승인」 · 「거절」 단추가 있습니다.

| 문서 | 누가 승인 · 거절하나 | 거절하면 |
|---|---|---|
| proposal | PO(`po`) | **버림** — 열린 PR을 닫고 「버림」 열로 갑니다. 브랜치와 작업 트리는 남습니다 |
| spec | 비즈니스 그룹(`po` 또는 `uiux`, 한 사람이면 됨) | **작업자에게 되돌림** — 까닭이 Claude에게 전해지고, 고친 뒤 다시 승인을 기다립니다 |
| design | 아키텍트(`architect`) | **작업자에게 되돌림** |

- **차례인 문서만 열립니다.** 차례가 아닌 문서는 두 단추가 비활성화되어 있고 「차례가 아니에요 — <앞 문서> 승인 뒤에 열려요」가 보입니다.
- 단추는 그 문서의 역할이 있는 사람에게만 보입니다. 이미 승인된 문서나 끝난 change(종료 · 버림)에는 단추가 없습니다.
- **거절 창**에서는 까닭 칸(「까닭(꼭 적어 주세요 — 작업자에게 그대로 전해져요)」)을 비우면 「거절 보내기」가 비활성화됩니다. proposal 거절 창에는 빨간 경고 「버림으로 가요(PR 닫기)」가 함께 나옵니다.
- 거절된 문서 줄에는 「거절됨 · 까닭: 「…」 · 누가 · 언제 — 작업자가 고치는 중」이 보이고, 고치면 「고침 <때>, 다시 승인 기다림」으로 바뀝니다.

세 문서가 모두 승인되면 「받은 사건」의 처리 결과 끝에 「계획 승인 끝 — 구현 시작」이 붙습니다. 다음 회차부터 카드는 「구현 중」으로 갑니다.

## ③ 만들어진 것 읽기

### proposal의 계획 검토 표시 줄

`--review-plan`이면 proposal 「## 요청」의 「받은 때」 줄 바로 아래에 이 줄이 글자 그대로 들어갑니다. 수집기는 이 줄로 계획 검토 change를 알아봅니다.

```
- 받은 때: 2026-12-07 11:02 · 받은 곳: 채팅
- 계획 검토: 먼저(스펙 · 설계 승인 뒤 구현)
```

### 스펙 델타 — `specs/<capability>/spec.md`

```markdown
## ADDED Requirements

### Requirement: 지운 메모는 휴지통에 30일 동안 남는다
앱은 지운 메모를 바로 없애지 않고 휴지통에 30일 동안 보여야 한다(SHALL). 사용자는 그 기간 안에 메모를 되살릴 수 있어야 한다(SHALL).

#### Scenario: 지운 메모를 되살린다
- **WHEN** 사용자가 메모를 지운 뒤 휴지통에서 「되살리기」를 누르면
- **THEN** 메모가 원래 목록에 다시 보인다

#### Scenario: 30일이 지나면 사라진다
- **WHEN** 지운 지 30일이 지나면
- **THEN** 그 메모는 휴지통에서도 보이지 않는다
```

읽을 때 확인할 점은 다음과 같습니다.

- 절은 `## ADDED Requirements` · `## MODIFIED Requirements`(본 스펙의 같은 이름 요구사항을 통째로 다시 씀) · `## REMOVED Requirements` · `## RENAMED Requirements` 넷입니다. 처음 생기는 capability는 ADDED만 씁니다.
- 요구사항마다 본문에 SHALL 또는 MUST가 한 번 이상, `#### Scenario:`가 하나 이상 있습니다(머리는 `####` 네 개).
- **관찰할 수 있는 말로만 씁니다.** 함수 이름 · 파일 경로 · 줄 번호 대신, 사용자가 보는 입력 · 출력 · 상태 · 오류로 씁니다. 「`TrashService.purge()`가 30일 지난 행을 지운다」는 좋은 요구사항이 아닙니다.
- capability 이름은 영문 kebab(`trash-bin`)입니다.

Accept 때 수집기가 `openspec archive <이름> --yes`로 이 델타를 본 스펙(`openspec/specs/trash-bin/spec.md`)에 합칩니다. 그래서 형식이 잘못되면 검수 요청 단계에서 미리 확인됩니다(7장).

### design.md — ADR

상태를 두는 곳 · 작업을 하는 곳 · 권한 경계 · 외부 서비스 · 모델 선택과 실패 · 사용자가 여럿이거나 기기가 여러 대일 때의 동작 가운데 하나라도 바뀌면 `design.md`를 ADR로 씁니다. 문구 · 화면 배치 · 시험만 바뀐 change에는 쓰지 않습니다.
견본과 규칙은 `.claude/skills/feature-ship-studio/references/design-and-adr.md`에 있고, 다음 내용을 확인합니다.

- 결정과 선택하지 않은 안, 그 까닭
- Mermaid **클래스 그림과 시퀀스 그림**(반드시 포함). 작업을 하는 곳이 바뀌면 배포 그림을 넣고, 바뀌지 않았으면 「배포 변화 없음」이라고 씁니다
- 결정을 바꿀 때는 새 change를 만들고, 기존 design.md는 상태만 「대체됨」으로 바꿉니다

대시보드 「문서」에서 Mermaid 그림이 그려진 상태로 읽을 수 있습니다. Claude는 그림을 `.claude/tools/check_mermaid.mjs`로 그려 보고 확인한 뒤에 올립니다.

ADR 형식을 OpenSpec 스키마로 고정하려면 「우리 스펙 저장소에 ADR 스키마 넣어 줘」라고 말합니다. Claude가 템플릿의 `templates/openspec-schema/spec-driven-adr`를 그 저장소의 `openspec/schemas/`로 복사하고, `openspec/config.yaml`에 `schema: spec-driven-adr`를 적은 뒤 `openspec schema validate spec-driven-adr`로 확인합니다.

### record.md 「## 승인」

승인 · 거절 줄은 수집기가 작업 트리의 record.md에 씁니다(커밋하지 않음). Claude는 이 절을 쓰지도 지우지도 않습니다.

```markdown
## 승인

- 2026-12-07T11:20:00+09:00 · proposal · PO · 하윤
- 2026-12-07T11:31:00+09:00 · spec · 거절 · 비즈니스 · 민서 · 까닭: 되살릴 때 원래 폴더가 없으면 어디로 가는지 빠졌어요
- 2026-12-07T13:05:00+09:00 · spec · 비즈니스 · 민서
- 2026-12-07T13:40:00+09:00 · design · 아키텍트 · 도현
```

- 승인 줄: `- <시각> · <문서> · <그룹(PO · 비즈니스 · 아키텍트)> · <이름>`
- 거절 줄: `- <시각> · <문서> · 거절 · <그룹> · <이름> · 까닭: <까닭>`. 까닭은 한 줄로(줄바꿈은 ` / `) 늘 맨 뒤에 둡니다.
- 이름은 「역할」 탭의 이름이고, 없으면 계정의 @ 앞부분입니다. 메일 주소는 쓰지 않습니다.
- 위 예에서 spec 거절은 다시 승인되면서 풀렸습니다. 거절 줄은 기록으로 남습니다.

## 확인 문제

1. design이 먼저 준비됐습니다. 아키텍트 도현이 proposal보다 먼저 design을 승인할 수 있나요?
2. 민서가 spec을 거절하면서 까닭을 비워 두었습니다. 어떻게 되나요?
3. proposal 거절과 spec 거절은 결과가 어떻게 다른가요?

<details><summary>정답</summary>

1. 없습니다. 현재 차례인 문서만 승인할 수 있습니다. 지금 차례는 proposal이므로 design 단추는 닫혀 있고 「차례가 아니에요 — proposal 승인 뒤에 열려요」가 보입니다. proposal과 spec이 차례로 승인된 뒤에야 design이 열립니다.
2. 「거절 보내기」가 비활성화되어 보낼 수 없습니다. 거절은 까닭을 꼭 적어야 합니다.
3. proposal 거절은 버림입니다. 열린 PR이 닫히고 카드가 「버림」으로 갑니다. spec · design 거절은 작업자에게 되돌림입니다. Claude가 거절 사유에 맞게 문서를 고치고, 그 문서는 다시 승인을 기다립니다.

</details>

이전: [5장. 요청 → change](05-request-to-change.md) · 다음: [7장. 검수 → Accept → 병합](07-review-accept-merge.md)
