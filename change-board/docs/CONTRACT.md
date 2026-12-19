# 수집기 ↔ 시트 ↔ 대시보드 약속(v1.9)

> 이 문서는 원본 보드의 약속을 템플릿용으로 옮긴 것이다(회사 · 저장소 이름은 지어낸 예). 원본과 다시 맞추는 법은
> `docs/maintainers/sync-from-source.md`. 판 표시 (v1.1) ~ (v1.9) 와 날짜는 그 규칙이 생긴 차례를 보이려고 남겼다.

수집기(collector/)가 만들고, 새 구글 시트에 쓰고, 대시보드(dashboard/)가 읽는다. 바꿀 때는 이 문서를 먼저 고친다.

## 열린 change 의 뜻
- 등록된 저장소(collector/repos.json)의 `git worktree list` 각 작업 트리 + 원격의 열린 PR 브랜치 + main 에서, `openspec/changes/<이름>/`(archive 아래 제외)가 있는 것.
- 같은 change 가 여러 곳(작업 트리 · PR 브랜치 · main)에 있으면 하나로 합친다. 우선순위: 작업 트리(미커밋 포함 · 가장 새것) > PR 브랜치 > main.
- 병합 · archive 가 끝나면 「종료」로 30일 남았다가 빠진다(archive 폴더 `changes/archive/<날짜>-<이름>/` 로 확인).

## 키
- `key` = `<저장소 약칭>/<change 이름>` (예: `app/add-trash-bin`). 약칭은 repos.json 의 `short`.

## 단계(stage, 수집기가 계산)
(v1.5) 단계는 열 개다. 흐름 순서(보드 열 · 「정보」 단계별 수의 순서):

| stage | 조건 |
|---|---|
| 접수 | (v1.5) proposal 승인 전 · 구현 흔적 없음 · proposal 이 아직 요청뿐(「## 요청」 밖의 절이 비었거나 new-change.sh 의 자리 글뿐) — 아래 「문서 검토 · 거절」 |
| proposal 검토 | (v1.5) proposal 승인 전 · 구현 흔적 없음 · proposal 을 씀(PO 승인 기다림). 계획 검토 change 는 흔적이 있어도 proposal 승인 전이면 여기 |
| spec 검토 | (v1.5) 계획 검토 change · proposal 승인됨 · spec 승인 전(비즈니스 그룹 승인 기다림) |
| design 검토 | (v1.5) 계획 검토 change · spec 승인됨 · design 승인 전(아키텍트 승인 기다림) |
| 구현 중 | (v1.5 — v1.4 「작업 중」의 새 이름) 작업 트리에만 있음(PR 없음)이고 아직 검수 요청 전, 또는 PR 이 초안. 계획 검토가 아닌 change 는 proposal 승인 뒤 · 또는 승인 전이라도 구현 흔적이 있으면(이주) |
| 검수 대기 | 열린 PR(초안 아님), 또는 (v1.3) PR 없는 change 의 record.md 에 검수 요청 줄 — 아래 「검수 요청」. **Accept 는 이 단계에서만 받는다** |
| 병합 실패 | 열린 PR 이 충돌(mergeable=CONFLICTING) 또는 필수 CI 실패 |
| 스펙 반영 대기 | PR 병합됨 · change 가 아직 changes/ 에(archive 전) |
| 종료 | archive 됨(30일 동안만 보임) |
| 버림 | PR 이 병합 없이 닫힘, 또는 (v1.5) proposal 이 거절됨(30일 동안만 보임). (v1.8.1) 대시보드에서 버리면(drop · proposal 거절) 작업 트리 · 가지를 지우고, 카드는 흔적(`dropped.json`)으로 30일 남는다 — 아래 「버림 · 끝난 작업 트리 지우기」 |
코드 없는 change(PR 이 생길 일이 없는 것)와 원격 없는 저장소의 change 는 작업 트리 · main 에만 있고, (v1.3) record.md 에 검수 요청 줄(`- 검수 요청 · <시각>`)이 있으면 「검수 대기」로 본다(v1.2 까지는 record.md 가 있기만 하면 — 작업 중에도 record.md 를 써서 2026-12-06 반쯤 된 브랜치에 Accept 가 갔다).

v1.1 보충(수집기가 실제로 따르는 순서 — 위에서 먼저 걸리는 것):
1. main 의 `changes/archive/<날짜>-<이름>/` 이 있고 열린 PR 이 없으면 「종료」(`archivedAt` = 그 날짜, 30일 지나면 빠짐). 단, 작업 트리 · PR 쪽 change 의 `.openspec.yaml` `created` 가 archive 날짜보다 늦으면 같은 이름의 새 change 로 본다.
2. 열린 PR 이 그 change 폴더(`openspec/changes/<이름>/` 또는 `changes/archive/<날짜>-<이름>/`)를 건드리거나, change 를 가진 작업 트리의 브랜치가 열린 PR 의 브랜치면: 초안 → 「작업 중」, 충돌 · CI 실패 → 「병합 실패」, 아니면 「검수 대기」. 단 main 에 이미 있는 change 를 archive 로 옮기기만 하는 PR 이면 「스펙 반영 대기」.
3. main 의 `changes/<이름>/` 에 있음: 그 폴더를 마지막으로 바꾼 main 커밋에 병합된 PR 이 있으면 「스펙 반영 대기」, PR 이 없고 record.md 에 검수 요청 줄이 있으면 「검수 대기」(코드 없는 change — v1.3, 그 전에는 record.md 가 있으면), 둘 다 없으면 「스펙 반영 대기」(main 에 바로 올린 것).
4. 병합 없이 닫힌 PR(30일 안) — 그 뒤 작업 트리에서 더 고친 게 없으면 「버림」, 더 고쳤으면 「작업 중」((v1.5) 「구현 중」 — 이 목록의 「작업 중」은 모두 v1.5 에서 「구현 중」).
5. 병합된 PR 이 건드렸는데 main 의 changes/ 에도 archive 에도 없으면 「종료」(병합 시각부터 30일).
6. 작업 트리에만 있음: (v1.3) record.md 에 검수 요청 줄이 있으면 「검수 대기」, 없으면 「작업 중」(record.md 가 있어도).
- (v1.2) 규칙 2 의 「열린 PR 이 그 change 폴더를 건드림」 = 그 PR 자신의 diff(갈라진 곳 기준 바뀐 파일)에 그 폴더가 있음. 「작업 트리의 브랜치가 열린 PR 의 브랜치」로 잇는 것은 그 작업 트리가 그 폴더에 **미커밋 파일**을 가질 때만(올리기 전의 새 change). 브랜치가 main 을 병합해 들어온 남의 change 를 그 PR 에 붙이지 않는다. 한 PR 의 diff 가 change 여럿을 건드리면 그 change 들은 모두 그 PR 을 가진다.
- 작업 트리가 change 를 「가졌다」 = 그 작업 트리의 미커밋 파일이 그 폴더 안에 있거나, `<기본 브랜치>...HEAD` 차이에 그 폴더가 있음. main 에서 물려받은 사본만 있는 작업 트리는 그 change 의 자리로 치지 않는다. 여러 작업 트리가 가지면 change 폴더 파일이 가장 늦게 바뀐 곳.
- 원격 없는 저장소(repos.json `repo: null`)는 로컬 `main` 을 main 으로 보고 PR 은 없다.
- (v1.2 보충, 2026-12-06) repos.json `"direct_archive": true` = 코드 없는 change 의 accept 가 archive 커밋을 원격 main 에 바로 푸시해도 되는 저장소(기본 거짓 · `true` 만 참). main 푸시가 운영 배포를 부르는 저장소에는 켜지 않는다. 문서 · 설정만 모으는 저장소처럼 main 푸시가 배포와 상관없는 저장소에만 켠다.
- CI = PR 마지막 커밋의 상태 확인 합(statusCheckRollup): SUCCESS · FAILURE(ERROR 포함) · PENDING(EXPECTED 포함) · 없으면 null.
- (v1.3) 위 순서로 「작업 중」 · 「검수 대기」가 나온 change 가운데, 문서를 읽는 곳(작업 트리 > PR 브랜치 > main)의 proposal.md 에 계획 검토 표시 줄이 있고 record.md 「## 승인」 절에 proposal · spec · design 승인이 다 있지 않은 것은 「계획 검토」. 병합 실패 · 스펙 반영 대기 · 종료 · 버림은 그대로. (v1.5) 「계획 검토」는 세 단계로 나뉜다 — 아래 v1.5 차례 3.
- (v1.5) 위 1~6 으로 단계를 낸 뒤 차례대로 덧씌운다(`collector/changeboard/core.py` `decide_stage`):
  1. 「종료」 · 「스펙 반영 대기」는 그대로(끝난 일 — 거절 뒤 되살려 병합한 경우도).
  2. proposal 이 거절됐으면(record.md 「## 승인」의 proposal 거절 줄이 있고 그 뒤 proposal 승인이 없음) 「버림」 — 거절한 때부터 30일 보임. 열린 PR 이 아직 닫히기 전이어도.
  3. 「버림」(닫힌 PR) · 「병합 실패」는 그대로.
  4. 계획 검토 change 가 세 승인을 다 받지 못했으면 **승인 안 된 첫 문서**(proposal → spec → design)의 검토 단계 — proposal 이면 proposal 이 요청뿐일 때 「접수」, 썼으면 「proposal 검토」. 열린 PR · 검수 요청 줄 · 구현 흔적이 있어도(v1.3 「계획 검토」와 같은 뜻). 차례를 어겨 들어온 옛 승인 줄(예: proposal 없이 design 만)이 있어도 앞 문서부터.
  5. 계획 검토가 아닌 change 가 1~6 에서 「구현 중」이고 proposal 승인이 없고 **구현 흔적도 없으면** 「접수」(요청뿐) · 「proposal 검토」(proposal 을 씀). 흔적이 있으면 「구현 중」 그대로(이주 — 아래 「문서 검토 · 거절」).
  6. spec · design 거절이 걸려 있고(그 문서가 다시 승인되기 전) 1~6 의 단계가 「검수 대기」면 「구현 중」 — 거절을 남겨 둔 채 Accept 가 눌리지 않게. 다시 승인되면 풀린다.
- (v1.3) 스냅숏 `docs.record` · 「문서」의 기록은 「## 승인」 절(수집기가 쓰는 승인 줄)을 뺀 나머지에 글이 있을 때다. 단계(규칙 3 · 6)는 이것이 아니라 검수 요청 줄로 정한다.

## 스냅숏 JSON(collector 출력 · `<상태 폴더>/snapshot.json`)
```json
{
  "version": 1, "generatedAt": "2026-12-05T21:00:00+09:00", "host": "이 맥 이름",
  "changes": [{
    "key": "app/add-trash-bin", "repo": "example-org/notes-app", "repoShort": "app",
    "name": "add-trash-bin", "title": "proposal 첫 # 제목",
    "stage": "검수 대기", "createdAt": "…", "updatedAt": "… (파일 mtime · 커밋 · PR 갱신 가운데 가장 늦은 것)",
    "request": "proposal.md 「## 요청」 절 글(앞 2000자)",
    "where": {"worktree": "/Users/…/notes-app-add-trash-bin", "branch": "feat/…", "dirty": 0, "dirtyAll": 0, "ahead": 0},
    "pr": {"number": 222, "url": "…", "state": "OPEN|MERGED|CLOSED", "draft": false, "mergeable": "MERGEABLE", "ci": "SUCCESS|FAILURE|PENDING|null", "mergedAt": null, "head": "PR 마지막 커밋 sha(v1.2)"},
    "docs": {"proposal": true, "design": true, "specs": ["chat-room"], "tasks": [3, 5], "record": true},
    "videos": [{"id": "유튜브 ID", "label": "데모|설명|…"}],
    "archivedAt": null,
    "archivePath": null,
    "sources": ["worktree", "pr", "main"],
    "hold": null,
    "action": null,
    "planReview": false,
    "approvals": {"proposal": {"at": "…", "group": "PO", "by": "하윤"}},
    "rejections": {"spec": {"at": "…", "group": "비즈니스", "by": "민서", "reason": "예외 흐름이 빠졌어요", "fixedAt": null}},
    "deploy": {"items": [{"kind": "sql", "target": "server/sql/078_x.sql", "verify": "server/sql/verify/078_x.sql", "phase": "pre", "state": "todo", "note": ""}], "error": null},
    "research": {"state": "진행 중", "at": "2026-12-07 10:30", "name": "crdt-merge", "report": "research/20261207-crdt-merge.md", "requests": 1},
    "cleanup": {"state": "removed", "text": "지움 · 보관본 14일", "at": "…", "backup": "<상태 폴더>/discarded/app-x-20261207-101500", "removed": ["작업 트리", "가지", "원격 가지"], "why": null}
  }],
  "asks": [{"번호": "A-1207-01", "올린 때": "…", "…": "「승인 요청」 탭의 칸 이름 → 값"}],
  "qa": [{"번호": "Q-1207-01", "받은 때": "…", "…": "「질문」 탭의 칸 이름 → 값"}]
}
```
- (v1.1) `where.dirty` = 그 change 폴더 안 미커밋 파일 수, `where.dirtyAll` = 그 작업 트리 전체 미커밋 항목 수(`git status --porcelain` 줄 수), `where.ahead` = 어느 원격에도 없는 커밋 수(원격 없는 저장소는 `main..HEAD`). 작업 트리가 없으면 `worktree` · `dirty` · `dirtyAll` · `ahead` 는 null, `branch` 는 PR 브랜치.
- (v1.1) `sources` = 그 change 를 찾은 곳(작업 트리 · PR 브랜치 · main). 문서 내용은 이 순서의 첫 곳에서 읽는다.
- (v1.1) `createdAt` = proposal 「받은 때: YYYY-MM-DD HH:MM」 → `.openspec.yaml` `created`(날짜만) → PR 만든 때 순. 시각은 모두 `+09:00` 이 붙은 ISO 8601(날짜만 아는 것은 `YYYY-MM-DD`).
- (v1.1) `title` = proposal 첫 `# 제목` → (없으면) 그 change 의 PR 제목 → 「## Why」 첫 문장(80자까지) → change 이름. 표준 OpenSpec proposal 은 `# 제목` 없이 `## Why` 로 시작하는 일이 많다.
  (v1.2) PR 제목은 그 PR 이 이 change 하나만 가질 때만 쓴다 — PR diff 가 change 여럿을 건드리거나, 같은 저장소에서 같은 PR 제목을 쓰게 될 change 가 둘 이상이면(예: 여럿을 한꺼번에 archive 한 PR) 「## Why」 첫 문장(없으면 이름).
- (v1.2) `archivePath` = 「종료」 change 의 main archive 폴더(`openspec/changes/archive/<날짜>-<이름>`, main 에서 못 찾으면 병합된 PR 이 옮긴 폴더), 그 밖은 null.
- (v1.1) `changes` 순서 = 단계 순(병합 실패 · 검수 대기 · (v1.3) 계획 검토 · 작업 중 · 스펙 반영 대기 · 종료 · 버림) 뒤 `updatedAt` 늦은 것부터. (v1.5) 단계 순 = 병합 실패 · 검수 대기 · 접수 · proposal 검토 · spec 검토 · design 검토 · 구현 중 · 스펙 반영 대기 · 종료 · 버림(손이 먼저 가야 할 것부터 — 보드 열의 흐름 순서와 다르다).
- `tasks` = [체크된 수, 전체 수] 또는 null.
- `videos` 는 record.md · proposal.md 의 유튜브 링크(youtu.be/ID · youtube.com/watch?v=ID)에서.
- 비밀값 · 메일 주소 · 전화번호는 넣지 않는다(요청 글에서 가림).
- (v1.2) `pr.head` = 열린 · 닫힌 PR 의 마지막 커밋 sha(GitHub 목록에서, 5분까지 늦을 수 있음). main 기록에서만 찾은 PR 은 null.
- (v1.2) `hold` = 보류 중이면 `{"at": "보류 사건의 시각"}`, 아니면 null.
- (v1.3) `planReview` = proposal.md 에 계획 검토 표시 줄이 있는지. `approvals` = record.md 「## 승인」 절에서 읽은 문서별 승인(`proposal` · `spec` · `design` 가운데 있는 것만, 문서마다 첫 줄) — 아래 「역할 · 문서 승인」.
- (v1.5) `rejections` = 지금 걸려 있는 거절: record.md 「## 승인」 절의 거절 줄 가운데 **아직 승인되지 않은 문서**의 마지막 줄(문서마다 하나, 없으면 `{}`). `reason` = 거절 까닭(한 줄로 — 줄바꿈은 ` / `, 300자까지, 메일 · 전화 가림). `fixedAt` = 거절 뒤 그 문서 파일(proposal.md · design.md · specs/ 아래 가장 늦은 spec.md)이 고쳐진 때(파일 mtime, 거절 시각보다 늦을 때만 — 아니면 null). 「고친 뒤 다시 승인 기다림」 표시에 쓴다.
- (v1.2) `action` = 그 change 의 accept 처리 상태(없으면 null): `{"kind": "accept", "step": "check|archive|ci|merge|done|stopped", "result": "「받은 사건」 처리 결과와 같은 글", "at": "마지막으로 바뀐 때"}`. 끝난(done · stopped) 것은 7일 동안 남는다.
- (v1.8) `research` = 추가 연구 상태(아래 「추가 연구 · 기술 검증」) — record.md 「## 연구」 절의 마지막 약속 꼴 줄. `state` 는 `요청됨`(수집기의 요청 줄) · `진행 중` · `가능` · `조건부 가능` · `불가` · `중단`(tech-spike 의 연구 줄), `at` 은 그 줄의 시각(`YYYY-MM-DD HH:MM`), `name` · `report` 는 연구 줄의 이름 · 보고서 경로(요청 줄이면 빈 글), `requests` = 요청 줄 수. 절이 없거나 약속 꼴 줄이 없으면 null.
- (v1.8) `asks` · `qa` = 「승인 요청」 · 「질문」 탭과 같은 줄(같은 순서)을 칸 이름 → 값으로(미리 보기용) — 아래 「승인 요청」 · 「질문」.
- (v1.8.1) `cleanup` = 작업 트리 정리 표시(없으면 null) — 아래 「버림 · 끝난 작업 트리 지우기」. `state` = `removed`(버려서 지움) · `kept`(버렸지만 지우지 못함 — `text` 가 `지우지 못함(<까닭>)`) · `pruned`(끝난 작업 트리를 정리함), `text` = 카드 · 「정리」 칸에 그대로 보이는 글(`지움 · 보관본 14일` · `작업 트리 정리됨 · 보관본 14일` · 보관본이 14일 지나 지워졌으면 `… · 보관본 지남`), `backup` = 보관본 폴더, `removed` = 지운 것(`작업 트리` · `가지` · `원격 가지`). 작업 트리가 사라져 수집에 안 나오는 버린 change 는 흔적으로 만든 카드다(`sources` = `["dropped"]`, `where.worktree` null, 문서 행은 지울 때 읽어 둔 것).
- (v1.6) `deploy` = Accept 하면 운영에 나가는 것(아래 「운영 반영」) — `{"items": [항목…], "error": null}` · deploy.json 꼴이 틀리면 `{"items": [], "error": "까닭"}` · 나갈 것이 없으면 null. 항목 = `{"kind": "sql|homepage|dashboard|k8s|check", "target", "phase": "pre|post", "state": "todo|run|done|skip|fail", "note"}`(운영 SQL 에 확인 질의가 있으면 `"verify"`). Accept 가 진행 중이거나 끝난(7일) change 는 그 action 이 고정한 목록과 걸음마다의 상태 · 메모, 그 밖은 지금 deploy.json 에서 만든 「할 일」 목록. (v1.6) `action.step` 에 `pre`(병합 전 반영) · `post`(병합 뒤 반영)가 더해진다.

## 새 구글 시트(「change 보드」 — 옛 「작업 요청 · 진행」 시트와 다른 새 파일)
- 탭 「변경」: 한 행 = change 하나. 칸(순서 고정): key · 저장소 · 이름 · 제목 · 단계 · 만든 때 · 바뀐 때 · 작업 트리 · 브랜치 · 미커밋 · 안 올린 커밋 · PR · PR 상태 · CI · 문서(proposal/design/specs/tasks/record 요약 글) · 진행(tasks) · 영상(ID 들, 줄바꿈) · 요청(앞 2000자) · (v1.1 뒤에 덧붙임) 미커밋(작업 트리 전체) · archive 된 때 · (v1.2 뒤에 덧붙임) PR head · 보류 · 사건 진행 · archive 폴더 · (v1.3 뒤에 덧붙임) 계획 검토 · 승인 · (v1.5 뒤에 덧붙임) 거절 · (v1.6 뒤에 덧붙임) 반영 · (v1.8 뒤에 덧붙임) 연구 · (v1.8.1 뒤에 덧붙임) 정리.
- 탭 「문서」: key · 문서(proposal | design | spec:<capability> | tasks | record | (v1.8) research:<research/ 아래 상대 경로>) · 본문(마크다운, 칸 하나에 45000자까지 — 넘치면 자르고 「…(잘림)」).
- 탭 「받은 사건」(2단계 — 대시보드가 덧붙임, 수집기가 처리 표시): 시각 · 누가(로그인 Google 계정) · key · 종류(accept | feedback | hold | unhold | drop | (v1.3) propose | approve | (v1.5) reject | (v1.8) answer | qa-ack | qa-followup | qa-reclass | research | (v1.9) marketing | marketing-skip) · 글 · 처리(수집기가 채움: 시각 · 결과). (v1.1) 처리는 두 칸 — 「처리 시각」 · 「처리 결과」. 대시보드는 A~E 만 덧붙인다. (v1.3) propose 줄의 key 는 change key 가 아니라 저장소 약칭이다. (v1.4) 또는 `auto`(저장소 미정 — 아래 「저장소 미정」).
- 탭 「정보」: 마지막 수집 시각 · 수집한 맥 · 수집기 판 · change 수.
- (v1.8) 탭 「승인 요청」 · 「질문」(수집기만 씀 · 보호 — 칸은 아래 「승인 요청」 · 「질문」). 비었어도 만든다(대시보드는 탭이 있는지로 종 · 칸을 켠다). 두 탭은 그 둘이 바뀔 때만 따로 쓴다(「변경」 · 「문서」를 다시 쓰지 않음 — 시트 상태 파일의 따로 지문 `queuesHash`).
- (v1.3) 탭 「역할」(사람이 고치는 유일한 탭 — 아래 「역할 · 문서 승인」): 이메일 · 이름(선택) · po · uiux · architect(체크박스).

### 칸 값 형식(v1.1)
- 모든 탭 1행은 머리글(위 칸 이름 그대로), 2행부터 값. 값은 RAW 로 쓴다(시트가 날짜로 바꾸지 않음 — 시각은 글자).
- 「변경」
  - 저장소 = `owner/repo`(원격 없으면 약칭). 만든 때 · 바뀐 때 · archive 된 때 = 스냅숏과 같은 ISO 글.
  - 작업 트리 = 홈을 `~` 로 줄인 경로(없으면 빈칸). 미커밋 · 안 올린 커밋 · 미커밋(작업 트리 전체) = 숫자(작업 트리 없으면 빈칸).
  - PR = PR 주소(없으면 빈칸). PR 상태 = `OPEN` · `MERGED` · `CLOSED` 에, 초안이면 ` · 초안`, 충돌이면 ` · 충돌` 을 붙임(예: `OPEN · 충돌`). CI = `SUCCESS` · `FAILURE` · `PENDING` 또는 빈칸.
  - 문서 = 있는 것만 ` · ` 로 이음(예: `proposal · design · specs(room-rules, turn-plan) · tasks · record`). 진행 = `체크/전체`(예: `20/23`, 없으면 빈칸).
  - 영상 = 줄마다 `유튜브ID 라벨`(라벨이 없으면 ID 만). 라벨은 record · proposal 의 그 링크 줄에서 「데모」 · 「설명」 등.
  - (v1.3) 계획 검토 = `planReview` 가 참이면 `먼저`, 아니면 빈칸. 승인 = 문서마다 한 줄 `<문서> · <시각> · <그룹> · <이름>`(proposal · spec · design 순, 없는 문서는 줄이 없음).
  - (v1.5) 거절 = 걸려 있는 거절(`rejections`)을 문서마다 한 줄 `<문서> · <시각> · <그룹> · <이름> · 까닭: <까닭>`, 고쳤으면 `까닭:` 앞에 `고침 <fixedAt> · `(proposal · spec · design 순, 없으면 빈칸). 예 `spec · 2026-12-06T10:02:00+09:00 · 비즈니스 · 민서 · 고침 2026-12-06T11:20:00+09:00 · 까닭: 예외 흐름이 빠졌어요`. 까닭은 늘 맨 뒤라 ` · ` 가 들어 있어도 된다.
  - (v1.8.1) 정리 = `cleanup.text`(예 `지움 · 보관본 14일` · `지우지 못함(쓰는 프로세스: node(123, cwd))` · `작업 트리 정리됨 · 보관본 14일` · `지움 · 보관본 지남`, 없으면 빈칸). 수집기 `sheet.cleanup_text` · 대시보드 `parseCleanup`.
  - (v1.8) 연구 = `research` 를 `<상태> · <시각>[ · <이름>]`(예 `조건부 가능 · 2026-12-05 18:40 · crdt-merge` · `요청됨 · 2026-12-05 20:30`, 없으면 빈칸). 수집기 `textutil.research_text` · 대시보드 `parseResearch`.
  - (v1.6) 반영 = `deploy` 항목마다 한 줄 `<종류> · <대상> · <병합 전|병합 뒤> · <상태>[ · <메모>]` — 종류 `운영 SQL` · `홈페이지` · `대시보드` · `k8s PR` · `배포 확인`, 상태 `할 일` · `하는 중` · `끝` · `건너뜀` · `실패`, 운영 SQL 의 대상은 `<파일>(확인 <확인 질의 파일>)`(대상 안의 ` · ` 는 빈칸으로), 메모는 한 줄 200자까지(늘 맨 뒤라 ` · ` 가 들어 있어도 된다). 꼴이 틀리면 한 줄 `꼴 틀림 · <까닭>`, 나갈 것이 없으면 빈칸. 예 `운영 SQL · server/sql/078_x.sql(확인 server/sql/verify/078_x.sql) · 병합 전 · 끝 · 적용 · 확인 끝`. 수집기 `collector/changeboard/deployplan.py` `deploy_text` · 대시보드 `parseDeploy` · 예시 `dashboard/tools/example.mjs` `deployText` 가 이 꼴을 따른다.
  - (v1.2) PR head = `pr.head`(40자, 없으면 빈칸). 보류 = 보류 중이면 보류 사건의 시각, 아니면 빈칸. 사건 진행 = `action` 이 있으면 `accept: <result>`(예: `accept: 진행 중 — CI 기다림`, `accept: 병합됨 1a2b3c4 · archive openspec/changes/archive/2026-12-05-x`), 없으면 빈칸. archive 폴더 = `archivePath`(없으면 빈칸).
  - 행 순서 = 스냅숏 `changes` 순서.
- 「문서」: 행 순서 = key 순, 한 key 안에서 proposal · design · spec:<capability>(이름 순) · tasks · record · (v1.8) research:<경로>(보고서 `research:<YYYYMMDD>-<이름>.md` 먼저, 근거 `research:<YYYYMMDD>-<이름>/<파일>.md` 는 그 뒤).
- 「정보」: A 칸 항목 · B 칸 값. 항목: 마지막 수집 시각(바뀐 게 없어도 10분마다 갱신 — 대시보드의 「작업 PC 가 조용함」 판단용) · 마지막 반영 시각(변경 · 문서 탭을 마지막으로 쓴 때) · 수집한 맥 · 수집기 판 · change 수 · 단계별 수(`작업 중 3 · 검수 대기 5` 모양 — (v1.5) 흐름 순서로 `proposal 검토 1 · 구현 중 28 · 검수 대기 1`) · 약속 판(`1.9`) · (v1.3) 등록 저장소(repos.json 에서 켠 저장소를 그 순서대로 `약칭=owner/repo`, 원격 없는 저장소는 `약칭` 만, ` · ` 로 이음 — 예: `app=example-org/notes-app · docs · handbook=example-org/handbook`. 대시보드 「새 요청」의 저장소 고르기가 읽는다. 바뀐 것은 다음 심장 박동(10분)까지 늦을 수 있다).
- 시트 ID: 이 맥의 설정 폴더(`CHANGEBOARD_CONFIG_DIR`, 기본 `<작업 공간>/.change-board/config`)의 `sheet.json` 의 `spreadsheetId`(대시보드 빌드 인자로 넘김). 수집기가 첫 회차에 시트를 만든다(제목 `CHANGEBOARD_SHEET_TITLE`, 기본 「change 보드」). 처음에는 아무에게도 공유하지 않는다 — 회사 도메인에 보기로 열지 · 역할 사람에게 쓰기를 열지(`domain_edit`)는 시트 주인이 정한다.
- 시트는 수집기만 쓴다(「받은 사건」 탭의 덧붙이기만 대시보드). 사람이 칸을 고치지 않는다(보호). (v1.3) 예외 하나: 「역할」 탭은 시트 주인이 손으로 고친다(보호 = 주인만) — 수집기는 처음 한 번 채운 뒤 읽기만 한다.

## 받은 사건(v1.2 — 2단계)
대시보드가 「받은 사건」 탭에 A~E(시각 · 누가 · key · 종류 · 글)를 한 줄 덧붙이면, 수집기가 다음 회차(1분 안)에 처리하고 F · G(처리 시각 · 처리 결과)를 채운다. 수집기는 A~E 를 고치지 않고 줄을 지우지 않는다.
- 시각 = `+09:00` ISO 글. 누가 = 로그인한 Google 계정. key = 「변경」 탭의 key(propose 는 저장소 약칭, (v1.4) 또는 `auto`). 종류 = `accept` · `feedback` · `hold` · `unhold` · `drop` · (v1.3) `propose` · `approve` · (v1.5) `reject` · (v1.8) `answer`(key = 승인 요청 번호 `A-MMDD-NN`) · `qa-ack` · `qa-followup` · `qa-reclass`(key = 질문 번호 `Q-MMDD-NN`) · `research`(key = change) · (v1.9) `marketing` · `marketing-skip`(key = change)(그 밖은 「모르는 종류」).
- 글:
  - accept: 검수한 PR 머리를 `head=<sha>` 낱말(16진 7~40자)로 넣는다(「변경」의 PR head 칸 값). 있으면 수집기가 지금 PR 머리와 견주어 다르면 멈춘다. 그 밖의 글은 읽지 않는다. (v1.3) 그 change 의 지금 단계가 「검수 대기」가 아니면 받지 않는다(아래 표 `거절: 아직 검수 대기가 아님(…)`).
  - feedback: 피드백 글(여러 줄 가능). hold: 보류 까닭(없어도 됨). unhold · drop: 없어도 됨.
  - (v1.3) propose: 아래 「새 요청」의 글 꼴. approve: 첫 줄 `doc=proposal` · `doc=spec` · `doc=design` 가운데 하나(그 밖의 줄은 읽지 않는다).
  - (v1.5) reject: 첫 줄은 approve 와 같은 `doc=<문서>`, 둘째 줄부터 거절 까닭(여러 줄 가능 — **비면 받지 않는다**). 예 `doc=spec\n예외 흐름이 빠졌어요.\n오류 표시도 넣어 주세요`.
- 누가 검사: (v1.3) 「역할」 탭에 사람이 한 명이라도 있으면 종류마다 필요한 역할(아래 「역할 · 문서 승인」) — 없으면 `거절: 역할 없음(<필요한 역할>)`. 「역할」 탭이 비었거나 읽지 못하면 예전대로 `<설정 폴더>/owners.json`(`{"owners": ["계정", …]}`, 이 맥에만 — 출력 · 커밋하지 않음)이 있고 비어 있지 않으면 「누가」가 그 안에 있어야 한다(대소문자 무시). 아니면 「거절: 허용되지 않은 계정」. 파일이 없거나 비면 검사를 건너뛴다.
- 한 줄은 한 번만 처리한다: 행 지문 = (시각 · 누가 · key · 종류 · 글) + 같은 내용의 몇 번째 줄인지. 처리 시각이 이미 찬 줄은 건너뛴다. 위에서 아래 순서로.
- 처리 결과(G 칸) 글:

| 종류 | 결과 |
|---|---|
| accept | 받자마자 `진행 중 — 확인` → 걸음마다 `진행 중 — …`(`archive 커밋 1a2b3c4 푸시 · CI 기다림` 등)로 고쳐 쓴다 → 끝: `병합됨 <짧은 sha> · archive <폴더>`(코드 없는 change 는 `archive 됨 <짧은 sha> · <폴더>` — 원격 없는 저장소 · `direct_archive` 저장소만) |
| accept(멈춤) | `먼저 병합 필요: <owner/repo> <짧은 sha>`(서브모듈 포인터) · `실패: PR #N 에 다른 change 도 있음(<key>, …) — 한 PR 의 여러 change 는 채팅으로` · `실패: 코드 없는 change 는 채팅으로 — 이 저장소는 main 에 바로 올리지 않음`(원격 있는 저장소의 PR 없는 change, `direct_archive` 아님 — v1.2 보충 2026-12-06) · `실패: PR #N 의 diff 에 이 change 가 없음` · `작업 트리에 미커밋 — change 밖 N개` · `실패: <까닭>`(초안 · 충돌 · CI 실패 · CI 시간 초과(60분) · head 가 바뀜 · 푸시 거절 · 병합 실패 …) · `거절: 보류 중` · `이미 진행 중` · (v1.3) `거절: 아직 검수 대기가 아님(<지금 단계>)`(예 `(작업 중)` · `(계획 검토)`, (v1.5) `(구현 중)` · `(proposal 검토)` — 상태 기계를 만들지 않고 inbox 에도 쓰지 않음) |
| drop | `버림 — PR 닫음` · `버림 — PR 이 이미 닫힘` · `버림 — 닫을 PR 없음` · `실패: 이미 병합됨`. (v1.8.1) 버림이면 뒤에 지우기 결과: ` · 지움(작업 트리 · 가지 · 원격 가지) · 보관본 14일`(지운 것만 — 원격 없는 저장소 · 원격 가지가 없으면 `지움(작업 트리 · 가지)`) · ` · 지우지 못함(<까닭>)`(까닭은 앞 둘까지 `; ` 로) · ` · 지울 작업 트리 없음`(main 에만 있는 change 등) · ` · 이미 지움`(흔적 카드를 다시 버림). 예 `버림 — PR 닫음 · 지움(작업 트리 · 가지 · 원격 가지) · 보관본 14일` · `버림 — 닫을 PR 없음 · 지우지 못함(쓰는 프로세스: node(4242, cwd))`. dry-run 은 `… · 지울 것: 작업 트리 · 가지 · 원격 가지(dry-run: 하지 않음)` |
| hold · unhold | `보류함` · `이미 보류 중` · `보류 풀림` · `보류 중이 아님` |
| feedback | `피드백 받음 — record.md 에 덧붙임` · `피드백 받음 — 따로 둠(작업 트리 · record.md 없음)` |
| propose(v1.3) | 받자마자 `접수 — change 로 만드는 중`(inbox 한 줄) · (v1.4) key 가 `auto` 면 `접수 — 저장소 배분 대기` → 오케스트레이터가 이으면 다음 회차에 `change 만듦 — <key>`(v1.4 여럿이면 `change 만듦 — <key1> · <key2>`) 또는 `실패: <까닭>`(link-request --fail) · `모르는 저장소`(key 가 repos.json 에서 켠 약칭도 `auto` 도 아님) · (v1.4) `실패: 요청 내용이 없음`(글도 첨부도 없음 — v1.3 은 `실패: 요청 글이 없음`) |
| approve(v1.3) | `승인 — <문서>(<그룹>)`(record.md 「## 승인」에 한 줄, inbox 한 줄 — 예 `승인 — design(아키텍트)`) · 계획 검토 change 의 마지막 승인이면 뒤에 ` · 계획 승인 끝 — 구현 시작`(inbox 에 plan-approved 한 줄 더) · (v1.5) 계획 검토가 아닌 change 가 「접수」 · 「proposal 검토」에서 proposal 승인을 받으면 뒤에 ` · 구현 시작`(inbox 에 plan-approved 한 줄 더 — result `proposal 승인 — 구현 시작`) · `이미 승인됨 — <문서>(<그룹>)` · `실패: 아직 없는 문서 — <문서>` · `실패: 문서 낱말이 없음(doc=proposal · spec · design)` · `실패: 모르는 change` · `실패: 작업 트리가 없음 — 채팅으로` · (v1.5 · v1.6 만) `거절: 아직 차례가 아님 — <앞 문서> 승인 뒤`(예 `— proposal 승인 뒤`) · `거절: 이미 끝난 change(종료|버림)` · (v1.7 누적 승인 — 아래 「누적 승인」) 앞 문서가 함께 승인되면 `승인 — <문서>(<그룹>)` 뒤에 ` · 앞 문서 <문서>[ · <문서>] 함께`(예 `승인 — design(아키텍트) · 앞 문서 proposal · spec 함께 · 계획 승인 끝 — 구현 시작` · `승인 — spec(비즈니스) · 앞 문서 proposal 함께 · 구현 시작`) · `거절: 앞 문서 <문서>(<그룹>)[ · <문서>(<그룹>)] 승인이 먼저 — 그 역할이 없음`(예 `거절: 앞 문서 proposal(PO) 승인이 먼저 — 그 역할이 없음`) · 앞 문서가 없으면 `실패: 아직 없는 문서 — <앞 문서>`(예 `— spec`) |
| reject(v1.5) | spec · design: `거절 — <문서>(<그룹>) · 작업자에게 되돌림`(예 `거절 — spec(비즈니스) · 작업자에게 되돌림`) · proposal: `거절 — proposal(PO) · <drop 결과>`(`버림 — PR 닫음` · `버림 — PR 이 이미 닫힘` · `버림 — 닫을 PR 없음`, (v1.8.1) 그 뒤 drop 과 같은 지우기 결과 — 예 `거절 — proposal(PO) · 버림 — PR 닫음 · 지움(작업 트리 · 가지 · 원격 가지) · 보관본 14일`) · `실패: 까닭이 없음 — 거절은 까닭을 적어야 함` · `거절: 이미 승인됨 — <문서>(<그룹>)` · `거절: 아직 차례가 아님 — <앞 문서> 승인 뒤` · `거절: 이미 끝난 change(종료|버림)` · `거절: 이 단계에서는 거절하지 않음(스펙 반영 대기)` · drop 의 `실패: 이미 병합됨` · approve 와 같은 `실패: …`(문서 낱말 · 모르는 change · 없는 문서 · 작업 트리 없음 — proposal 거절은 열린 PR 이 있으면 작업 트리가 없어도 PR 을 닫는다) |
| accept(v1.6 운영 반영) | 아래 「운영 반영」의 걸음 글 — `진행 중 — 병합 전 반영 차례(<항목>)` · `진행 중 — <끝난 걸음> · 병합할 차례` · `진행 중 — <병합 결과> · 병합 뒤 반영 차례(<항목>)` · 끝: `<병합 결과> · 반영됨 — <요약>` · 멈춤: `실패: deploy.json — <까닭>` · `실패: 반영 준비 — <까닭>`(이 맥 설정이 없으면 `실패: 반영 준비 — 설정 없음(<설정 폴더>/deploy.json)`) · `실패: 운영 SQL <파일> — <까닭>` · `병합 실패 — 홈페이지 충돌(<가지>)` · `실패: k8s PR <PR> — <까닭>` · `실패: 배포 실행 …` · 병합 뒤에 멈추면 끝에 ` · 코드는 병합됨 <짧은 sha>` |
| answer(v1.8) | `<승인|거절|의견> — <제목>` · `거절: 이미 답함(<답> · <MM-DD HH:MM>)` · `거절: 취소된 요청(<때>)` · `실패: 답 낱말이 없음(decision=approve · reject · comment)` · `실패: 의견 글이 없음` · `실패: 모르는 번호` · `거절: 역할 없음(<답할 역할>)` — 아래 「승인 요청」 |
| qa-ack · qa-followup · qa-reclass(v1.8) | `확인함 — <요청 첫 줄>` · `다시 묻기 받음 — 작업자가 이어진 질문으로 받음` · `change 로 바꾸기 받음 — 작업자가 change 로 만듦` · `거절: 아직 답하지 않음(<상태>)` · `거절: 이미 확인함(<때>)` · `거절: 이미 change 로 옮김(<key>)` · `실패: 다시 물을 글이 없음` · `실패: 모르는 번호` — 아래 「질문」 |
| research(v1.8) | `연구 요청 받음 — 작업자가 조사해 research/ 에 보고서를 남김` · `거절: 이 단계에서는 연구 요청을 받지 않음(<단계>) — design 검토부터 끝나기 전까지` · `실패: 우려 · 질문 글이 없음` · `실패: 작업 트리가 없음 — 채팅으로` · `실패: 모르는 change` · `거절: 역할 없음(architect 또는 po)` — 아래 「추가 연구 · 기술 검증」 |
| marketing · marketing-skip(v1.9) | `홍보 요청 받음 — <Q-번호> · <다 되면 홈페이지에 바로 올림|올리기 전에 미리 보기로 승인 요청>` · `홍보 안 함 — <Q-번호>` · `거절: 종료된 change 만(지금 <단계>)` · `거절: 운영 반영이 끝나지 않음(<accept 처리 결과 | 남은 항목 N개>)` · `거절: 이미 정함 — <Q-번호>(<요청됨|만드는 중|홈페이지 반영됨|안 함>)` · `실패: 고른 것이 없음(items=blog · card · shorts · product)` · `실패: 모르는 항목(<낱말>)` · `실패: 모르는 change` · `거절: 역할 없음(po)` — 아래 「마케팅 · 홍보」 |
| propose(v1.8) | 오케스트레이터가 질문 · 단순 작업으로 받으면(`qa.py new --from-request`) 다음 회차에 `<질문|단순 작업> Q-MMDD-NN 으로 접수` |
| 공통 | `모르는 종류` · `모르는 key` · `거절: 허용되지 않은 계정`(owners.json 검사) · (v1.3) `거절: 역할 없음(<역할> 또는 …)`(「역할」 탭 검사) |

- accept 는 상태 기계로 1분 회차마다 한 걸음 간다: 확인(PR 열림 · 초안 아님 · MERGEABLE · CI 성공 또는 검사 없음 · head 같음 · 서브모듈 포인터 커밋이 그 서브모듈의 추적 브랜치(.gitmodules `branch`, 없으면 기본 브랜치)에 들어 있음 · PR 자신의 diff 에 이 change 가 있고 다른 change 를 들여오지 않음 — main 에 이미 있는 change 를 archive 로 옮기기만 하는 것은 괜찮음) → archive(그 저장소 OpenSpec CLI, 커밋 「archive: <이름>」, 보통 푸시) → 새 head 의 CI 기다림(60분까지) → `gh pr merge --merge --match-head-commit`. 원격 없는 저장소는 로컬 archive 커밋 → main 에 `git merge --no-ff`. 코드 없는 change(main 에만, PR 없음)는 원격 없는 저장소면 main 체크아웃에서 archive 커밋, 원격 있는 저장소면 `direct_archive` 일 때만 origin/main 의 임시 작업 트리에서 archive 커밋 → main 에 보통 푸시(그 밖은 확인에서 `실패: 코드 없는 change 는 채팅으로 — …`, archive 걸음 직전에도 다시 본다). 실패하면 멈추고 다시 시도하지 않는다(새 accept 사건이 다시 시작).
- (2026-12-07 보충) archive 걸음에서 openspec 이 검증에 걸려 멈추면 종료 코드가 0 이어도 멈춘다(출력의 줄 머리 「Aborted」 · 「Validation errors」 — `collector/changeboard/actions.py` `OPENSPEC_ABORT_MARKS`): `실패: archive 검증 — <스펙>: <✗ 줄>`(예 `실패: archive 검증 — chat-artifacts: Requirement must contain SHALL or MUST keyword` · 스펙을 모르면 오류만 · ✗ 줄이 여럿이면 ` · ` · 160자까지). 신호가 없는데 change 폴더가 남으면 예전처럼 `실패: archive 뒤에도 change 폴더가 남음`.
- 보류 중인 change 의 accept 는 「거절: 보류 중」. 진행 중인 accept 는 hold · drop 이 오면 멈춘다(`실패: 보류로 멈춤` · `실패: 버림으로 멈춤`).
- (v1.3) accept 를 받는 차례: 보류 → 이미 진행 중 → **단계** — 그 회차에 수집기가 계산한 단계가 「검수 대기」가 아니면 `거절: 아직 검수 대기가 아님(<지금 단계>)` 만 적고 끝(git · GitHub · openspec 를 부르지 않음, dry-run 도 같은 결과). 보드에 없는 key 는 예전대로 확인에서 `실패: 보드에 없는 change`.
- 수집기의 이 맥 파일(상태 폴더 `CHANGEBOARD_STATE_DIR`, 기본 `<작업 공간>/.change-board/state`): `events.json`(처리한 행 지문 · 결과) · `actions.json`(accept 상태) · `holds.json` · `inbox.jsonl`(오케스트레이터 알림, 한 줄 = `{"at","kind","key","status","result",…}` — accept 진행 · 병합 · 멈춤, drop, feedback, (v1.3) propose · approve · plan-approved, (v1.5) reject) · `feedback/<key>.md`(작업 트리가 없을 때의 피드백) · (v1.3) `requests.json`(새 요청 줄 → 만든 change 잇기 — (v1.4) key 여럿) · (v1.6) `prod_sql.json`(운영 SQL 장부 — `<저장소>:<파일>` 마다 sha256 · 적용 시각 · 확인 여부, 적용하자마자 씀) · `deploy/`(수집기 전용 홈페이지 작업 트리 `deploy/homepage` · 운영 SQL 을 돌린 사본과 화면 사진 `deploy/<key>/<항목>-<시각>/`) · (v1.8) `asks.json` · `qa.json`(승인 요청 · 질문 — 도구 ask.py · qa.py 와 수집기가 `queues.lock` 을 잡고 임시 파일에 쓴 뒤 바꿔 넣음, 0600 · 수집기는 ActionsLock 다음에만 잡고 도구는 겹쳐 잡지 않음) · inbox 줄 종류에 (v1.8) answer · qa-ack · qa-followup · qa-reclass · research, propose 줄에 `hint` · (v1.9) marketing · marketing-skip, answer 줄에 `qa`(걸린 질문 큐 항목). (v1.8.1) `discarded/<저장소>-<이름>-<YYYYmmdd-HHMMSS>/`(보관본 14일 — 0700) · `dropped.json`(버린 change 흔적 30일) · `cleanup.json`(끝난 작업 트리 정리 — 지운 것 30일 · 미룬 횟수 · 되살려 고정한 경로) — 아래 「버림 · 끝난 작업 트리 지우기」.

## 새 요청(v1.3 — 대시보드 「새 요청」 → change)
대시보드에서 새 요청(= 새 change 의 proposal)을 받는다. 수집기는 change 를 만들지 않는다 — 접수해 inbox 에 알리고, 오케스트레이터(채팅 세션)가 `new-change.sh` 로 만든 뒤 잇는다.
- 줄: 시각 · 누가 · key = 저장소 약칭(「정보」 등록 저장소의 하나, 예 `app`) 또는 (v1.4) `auto`(저장소 미정) · 종류 = `propose` · 글.
- 글 꼴(약속한 모양 — 수집기는 모양만 보고 글의 뜻은 읽지 않는다):
  ```
  review=plan            ← 첫 줄: 스펙 · 설계를 먼저 검토하면 review=plan, 곧바로 구현이면 review=none
                         ← 빈 줄
  <요청 글 — 여러 줄>     ← (v1.4) 없어도 됨(음성 · 파일 · 링크만 보낸 요청)
                         ← (첨부가 있을 때만) 빈 줄
  첨부:
  - [kind=<종류>] [mime=<형식>] [dur=<초>] <이름> <주소>
                         ← 한 줄에 하나. 주소 = http(s) 로 시작하는 마지막 낱말, 이름 = 그 앞(빈칸 있어도 됨)
  ```
  첫 줄이 두 낱말 가운데 하나가 아니면 review 거짓 · 글 전체가 요청 글. 끝의 `첨부:` 묶음은 앞에 빈 줄이 있고 항목이 모두 `- … <http(s) 주소>` 일 때만 첨부로 뗀다(아니면 요청 글의 일부). 이름이 없으면 「링크」((v1.4) 종류에 따라 「음성」 · 「파일」 · 「링크」).
  - (v1.4) 첨부 낱말: 이름 앞에 올 수 있는 `kind=` · `mime=` · `dur=` 낱말(순서 상관없음, 각각 한 번). `kind` = `audio`(대시보드에서 녹음한 음성) · `file`(올린 파일) · `link`(붙여 넣은 링크). `mime` = `종류/세부`(소문자로 읽음, 예 `audio/webm` · `audio/mp4`). `dur` = 녹음 길이(초, 0 이상 정수). 값이 이 꼴이 아니면 그 낱말만 버린다. `kind` 가 없는 항목(v1.3 줄 · 손으로 쓴 줄)은 주소가 `https://drive.google.com/file/d/…` 이면 `file`, 아니면 `link`. 그 밖의 `낱말=값` 은 이름의 일부다.
  - (v1.4) 대시보드가 쓰는 꼴: 음성 `- kind=audio mime=audio/webm dur=83 음성 요청 2026-12-06 13-05.webm https://drive.google.com/file/d/<ID>/view`, 파일 `- kind=file mime=application/pdf 화면 설계.pdf https://drive.google.com/file/d/<ID>/view`(형식을 모르면 mime 없음), 링크는 v1.3 그대로 `- <이름> <주소>`. 음성이 맨 앞, 다음 파일, 다음 링크. 음성만 보낸 요청의 글 전체:
    ```
    review=none

    첨부:
    - kind=audio mime=audio/webm dur=83 음성 요청 2026-12-06 13-05.webm https://drive.google.com/file/d/<ID>/view
    ```
- 수집기: 누가 검사(「역할」 탭의 아무 역할, 탭이 비면 owners.json) → key 가 repos.json 에서 켠 약칭이거나 (v1.4) `auto` 인지(아니면 `모르는 저장소` — 대소문자를 가린다, `AUTO` · `auto/x` 는 모름) → (v1.4) 요청 글도 첨부도 없으면 `실패: 요청 내용이 없음`(글이 없어도 첨부가 하나라도 있으면 받는다) → 처리 결과 `접수 — change 로 만드는 중`((v1.4) `auto` 면 `접수 — 저장소 배분 대기`)과 inbox 한 줄:
  ```json
  {"at": "처리 시각", "kind": "propose", "key": "app", "status": "received", "result": "접수 — change 로 만드는 중",
   "fp": "그 줄의 행 지문(40자 16진)", "who": "보낸 Google 계정", "source": "대시보드 · <「역할」 탭 이름, 없으면 계정의 @ 앞>",
   "review": true, "text": "요청 글(첫 줄 낱말 · 첨부 묶음을 뗀 것 — v1.4 빈 글일 수 있음)",
   "attachments": [{"name": "…", "url": "https://…", "kind": "file", "mime": "application/pdf"}],
   "sentAt": "그 줄의 시각", "row": 7, "repo": "owner/repo 또는 null", "repoPath": "repos.json 의 첫 로컬 경로(~ 풂)"}
  ```
  (v1.4) `attachments` 항목에는 늘 `kind`, 알면 `mime` · `seconds`(음성 길이).
- 오케스트레이터: inbox 의 propose 줄마다 `new-change.sh --repo <repoPath> --name <이름> --title "<제목>" --request-file <text 를 쓴 파일> --proposal-file <해석 · 맥락 md> --source "<source>" [--attach <url>]… [--review-plan(review 가 참일 때)] --event-fp <fp>`. source 는 이름(또는 계정의 @ 앞)만 쓴다 — proposal.md 는 저장소에 커밋되므로 메일 주소를 넣지 않는다. 만들지 않기로 하면 `collect.py link-request --fp <fp> --fail "<까닭>"`.
- 잇기: `python3 collector/collect.py link-request --fp <fp> --key <약칭>/<change 이름>`(또는 `--fail "<까닭>"`) — 이 맥의 `requests.json`(`{"version":1,"requests":{"<fp>":{"at","repo","key","keys"|"fail"}}}`)에만 쓴다(시트 · 저장소는 건드리지 않음, 잠금은 actions.lock). 그 지문의 propose 줄이 이 맥의 events.json 에 없으면 종료 코드 3, 모양이 틀리면 2. 다시 부르면 덮어쓴다. 다음 회차에 수집기가 그 줄의 처리 결과를 `change 만듦 — <key>` · `실패: <까닭>` 으로 고쳐 쓴다(처리 시각은 그대로).
  - (v1.4) key 여럿: `--key` 를 되풀이하거나(`--key app/a --key docs/b`) 쉼표로(`--key app/a,docs/b`) — 순서를 지키고 같은 key 는 한 번. 처리 결과는 `change 만듦 — app/a · docs/b`(` · ` 로 이음). key 마다 `<약칭>/<이름>` 꼴(빈칸 · `/` 둘 이상은 종료 코드 2). requests.json 항목은 `"keys": [...]` 와 v1.3 읽는 쪽을 위한 `"key"`(첫 key). v1.3 이 쓴 항목(`key` 하나)도 그대로 읽는다.
  - (v1.4) `--add`: 이미 이은 key 뒤에 덧붙인다(같은 key 는 한 번, 실패 기록이었으면 바꿈, 처음이면 그냥 이음). `--key` 와만 쓴다(`--fail` 과 함께면 종료 코드 2). new-change.sh `--event-fp` 가 이것을 써서 — 그 collect.py 가 `--add` 를 알 때만 — 같은 지문으로 change 를 하나씩 만들 때마다 key 가 쌓인다.
  - (v1.4) 만들지 않는 까닭 예: `--fail "요청 내용을 알아들을 수 없음 — 다시 녹음해 주세요"` → `실패: 요청 내용을 알아들을 수 없음 — 다시 녹음해 주세요`.
  - `new-change.sh --event-fp <fp>` 가 change 를 만든 뒤 이것을 부른다. collect.py 는 `--board <collect.py>` > 환경 변수 `CHANGEBOARD_COLLECT` > 이 작업 공간의 `change-board/collector/collect.py` > (맥만) launchd 수집기 plist(라벨 `CHANGEBOARD_LABEL`)의 ProgramArguments 끝 순으로 찾고, 약칭은 그 collect.py 옆 repos.json(`CHANGEBOARD_REPOS`)에서 `--repo` 와 같은 저장소(같은 경로 또는 같은 git 공통 폴더)로 찾는다. 잇지 못해도 change 만들기는 성공으로 끝내고 경고와 손으로 할 명령을 찍는다.
- 대시보드의 「접수 대기」는 스냅숏이 아니라 「받은 사건」에서 바로 만든다(1분마다 이미 읽는 탭): propose 줄 가운데 처리 결과가 아직 없거나 `접수 — …` 인 것, `change 만듦 — <key>` 인데 그 key 가 「변경」에 아직 없는 것(곧 보임 — (v1.4) key 여럿이면 하나라도 아직 없는 것), 실패 · 거절 · `모르는 저장소` 는 처리된 지 하루 동안. `change 만듦 — <key>` 이고 그 change 가((v1.4) 모두) 「변경」에 있으면 카드를 빼고 그 change 카드를 본다.

### proposal 은 원문 + 해석(2026-12-06)
proposal.md 는 요청 원문만 담지 않는다. 오케스트레이터가 원문 · 받아쓴 글 · 첨부(화면 캡처 · 녹화) · 저장소의 기존 기능을 읽고 해석한 글을 원문 아래에 붙여 만든다 — proposal 승인(PO)은 이 해석이 요청과 맞는지 보는 관문이다.
- 꼴: `## 요청`(원문 · 받은 때 · 첨부 — new-change.sh 가 씀, 글자 그대로) → `## 해석한 의도`(정말 바라는 것 3~6줄 · 받아쓰기 오류를 바로잡은 뜻 · 캡처가 가리키는 곳) → `## Why`(지금 무엇이 불편하고 왜 필요한가 · 관련 기존 기능) → `## What Changes`(바꿀 것 목록) → `## 범위 밖` → `## 확인할 것 · 위임 판단`(애매해서 정한 것과 까닭 · 사람에게 물을 것).
- `new-change.sh --proposal-file <md>` 가 그 본문을 원문 절 아래에 붙인다(`## Why` · `## What Changes` 가 없거나 `## 요청` 을 다시 넣으면 거절 — 종료 코드 2, 작업 트리를 만들기 전). 빠뜨리면 자리 글 「(오케스트레이터가 원문을 읽고 채운다 — 채우기 전까지 보드 단계는 「접수」)」와 경고 「proposal 보강 필요」 — 구현을 맡기기 전에 채운다.
- 원문은 고치지 않는다(받아쓰기 오류도 그대로). 해석은 원문을 대신하지 않고 그 아래에 붙는다. 수집기는 지금처럼 「## 요청」 절만 요청 글로 읽는다.

### 저장소 미정(v1.4 — key `auto`)
「새 요청」의 저장소는 고르지 않아도 된다(기본 「알아서 정하기」). 그러면 key 가 `auto` 인 propose 줄이 된다. 저장소가 정해질 때까지 그 「받은 사건」 줄과 드라이브 첨부가 요청의 원본이다 — 새 탭 · 임시 저장소를 두지 않는다.
- `auto` 는 약속 낱말이다: repos.json 에 약칭 `auto` 가 있어도 등록 저장소로 읽지 않는다(「정보」 등록 저장소에도 안 나옴).
- 수집기: 위 검사(누가 · 내용 있음)를 지나면 처리 결과 `접수 — 저장소 배분 대기` 와 inbox 한 줄 — 위 꼴에서 `"key": "auto"` · `"result": "접수 — 저장소 배분 대기"` · `"repo": null` · `"repoPath": null`, 그리고 고를 수 있는 등록 저장소 목록 `"repos": [{"short", "repo"(owner/repo 또는 null), "path"(첫 로컬 경로)}, …]`(repos.json 에서 켠 것, 그 순서). 예(음성만):
  ```json
  {"at":"2026-12-06T13:06:00+09:00","kind":"propose","key":"auto","status":"received","result":"접수 — 저장소 배분 대기",
   "fp":"<40자 16진>","who":"<보낸 계정>","source":"대시보드 · 민서","review":false,"text":"",
   "attachments":[{"name":"음성 요청 2026-12-06 13-05.webm","url":"https://drive.google.com/file/d/<ID>/view","kind":"audio","mime":"audio/webm","seconds":83}],
   "sentAt":"2026-12-06T13:05:00+09:00","row":12,"repo":null,"repoPath":null,
   "repos":[{"short":"app","repo":"example-org/notes-app","path":"/Users/…/notes-app"},{"short":"docs","repo":null,"path":"/Users/…/handbook"}]}
  ```
- 오케스트레이터(채팅 세션)가 하는 일 — 수집기는 글 · 음성의 뜻을 읽지 않는다:
  1. 음성(`kind: audio`)은 받아쓴다: `.claude/tools/change/transcribe.py <url> --out <폴더>` → 받아쓴 글(화면) · `<폴더>/transcript.txt` · 음성 파일. 드라이브에서 못 읽으면(종료 코드 3 — 수집기 토큰의 `drive.file` 범위로는 대시보드가 올린 파일이 안 보일 수 있다) Claude 의 Google Drive 커넥터(`download_file_content`)나 브라우저로 내려받아 `transcribe.py <로컬 파일>`. 받아쓴 글이 비었으면(종료 코드 6) 아래 실패로.
  2. 글 · 받아쓴 글 · 첨부를 보고 저장소(`repos` 가운데)를 정한다. 요청이 여러 일을 담았으면 change 여럿(같은 저장소 또는 여러 저장소)으로 나눌 수 있다.
  3. change 마다 `new-change.sh --repo <path> --name <이름> --title "<제목>" [--request-file <글>] [--transcript <transcript.txt>] --proposal-file <해석 · 맥락 md> --source "<source>" --attach "[<음성 이름>](<url>)" [--attach <다른 첨부>]… [--review-plan] --event-fp <fp>` — 같은 fp 로 여러 번 부르면 key 가 쌓인다(`link-request --add`). 또는 다 만든 뒤 한 번에 `collect.py link-request --fp <fp> --key <k1> --key <k2>`.
  4. 알아들을 수 없거나 만들지 않기로 하면 `collect.py link-request --fp <fp> --fail "<까닭>"`(예 `요청 내용을 알아들을 수 없음 — 다시 녹음해 주세요`).
- 대시보드: `auto` 줄 카드는 저장소 자리에 「저장소: 알아서(배분 중)」(이은 뒤 「저장소: 알아서」), 처리 중 글 「작업자가 내용을 보고(음성은 받아써서) 저장소를 정하는 중이에요」. 이은 뒤에는 만든 change key 들(「변경」에 보이는 것은 ✓ 와 함께 누르면 그 change 자세히 보기).

## 역할 · 문서 승인(v1.3)
- 역할: `po`(프로덕트 오너) · `uiux`(UI/UX 담당) · `architect`(아키텍트). 그룹: 비즈니스 그룹 = po + uiux, 아키텍트 그룹 = architect.
- 「역할」 탭(역할 데이터베이스): 1행 머리글 `이메일 · 이름(선택) · po — 프로덕트 오너 · uiux — UI/UX 담당 · architect — 아키텍트`, 2행부터 한 사람 한 줄. A 이메일(Google 계정, 대소문자 무시) · B 이름(선택 — 승인 줄 · 화면에 메일 주소 대신 보임, 비면 계정의 @ 앞) · C~E 체크박스(체크 = 그 역할, 여러 개 가능). 체크박스를 쓰는 까닭: 사람이 낱말을 치다 틀릴 일이 없고(po/uiux/architect 오타), 시트가 참 · 거짓만 받게 막는다(데이터 확인).
  - 수집기: 탭이 없으면 머리글과 함께 만들고(체크박스 데이터 확인 C2:E · 보호 = 시트 주인만 고침) **처음 한 번만** `owners.json` 의 계정마다 세 역할을 모두 체크한 줄을 넣는다(이미 사람이 넣은 줄이 있으면 넣지 않음). 그 뒤로는 읽기만 하고(값 그대로 — `UNFORMATTED_VALUE`, 체크 = 참) 고친 것을 덮지 않는다. 이메일 칸에 @ 가 없거나 역할이 하나도 없는 줄은 건너뛴다. 같은 이메일이 두 줄이면 역할을 합친다.
  - 탭이 비었거나(사람 0명) 읽지 못하면 누가 검사는 owners.json 으로 돌아간다(owners 안이면 모든 역할).
- 사건 종류마다 필요한 역할: accept · drop · hold · unhold → po. propose · feedback → 아무 역할. approve → 그 문서의 역할: proposal → po, spec → 비즈니스 그룹(po 또는 uiux — 한 사람이면 됨), design → architect. (v1.5) reject 도 approve 와 같은 역할(그 문서를 승인할 수 있는 사람이 거절할 수 있다). (v1.8) answer → 그 승인 요청의 답할 역할(기본 po). qa-ack · qa-followup · qa-reclass → 아무 역할. research → architect 또는 po. (v1.9) marketing · marketing-skip → po(Accept 와 같음). 거절 글: `거절: 역할 없음(po)` · `거절: 역할 없음(po 또는 uiux)` · `거절: 역할 없음(architect)` · 역할이 하나도 없는 사람은 `거절: 역할 없음(po 또는 uiux 또는 architect)`.
- approve 줄: key = change key, 글 첫 줄 = `doc=<문서>`. 수집기: 역할 확인 → 그 change 를 이번 회차에 모았는지(아니면 `실패: 모르는 change`) → 그 문서가 있는지(proposal.md · design.md · specs 하나 이상 — 없으면 `실패: 아직 없는 문서 — <문서>`) → 이미 승인됐으면 `이미 승인됨 — …` → 작업 트리의 그 change record.md(없으면 그 change 폴더에 새로 만듦, 작업 트리가 없으면 `실패: 작업 트리가 없음 — 채팅으로`) 「## 승인」 절 끝에 한 줄(절이 없으면 글 끝에 절을 만든다, 커밋하지 않음):
  ```
  ## 승인

  - 2026-12-06T10:01:00+09:00 · proposal · PO · 하윤
  - 2026-12-06T10:02:00+09:00 · spec · 비즈니스 · 민서
  - 2026-12-06T10:03:00+09:00 · design · 아키텍트 · 도현
  ```
  한 줄 = `- <시각(받은 사건 줄의 시각)> · <문서> · <그룹(PO · 비즈니스 · 아키텍트)> · <이름>`. 이름은 「역할」 탭의 이름, 없으면 계정의 @ 앞 — **메일 주소는 쓰지 않는다**(공개 저장소가 있다). 이름 안의 ` · ` 는 빈칸으로 바꾼다. 수집기는 이 절에서 이 꼴의 줄만 읽고, 문서마다 첫 줄을 쓴다. record.md 를 쓰는 사람(오케스트레이터)은 이 절을 지우지 않는다.
  - inbox: `{"at","kind":"approve","key","status":"승인","result":"승인 — design(아키텍트)","doc":"design","role":"architect"(맞은 역할 — spec 을 po 가 승인하면 "po"),"group":"아키텍트","who":"보낸 계정","by":"이름","path":"record.md 경로","worktree"}`.
- **(v1.7) 누적 승인**(2026-12-07 — 휴대폰 녹화 「그 다음 걸 승인하면 그 전 것도 승인한다는 개념」): 문서 X 의 approve 는 X 앞의 **아직 승인 안 된 문서들**(proposal → spec → design 순)도 같은 사람이 같은 때 승인한 것으로 함께 기록한다. 보내는 줄은 그대로 하나(`doc=<X>`).
  - 확인(approve): 누가 → 종류 · key → 문서 낱말 → X 의 역할 → change → 끝난 단계 → X 가 있는지 → X 가 이미 승인됐는지 → **앞 문서들이 있는지**(없으면 `실패: 아직 없는 문서 — <앞 문서>`, 첫 것) → **앞 문서마다 그 역할**(`DOC_ROLES` — 없는 것이 하나라도 있으면 `거절: 앞 문서 <문서>(<그룹>)[ · …] 승인이 먼저 — 그 역할이 없음`, 없는 것 모두) → 작업 트리의 record.md. 거절이면 **아무것도 쓰지 않는다**(record.md · inbox 모두).
  - record.md: 「## 승인」 절에 앞 문서부터 X 까지 차례로 한 줄씩(시각 = 받은 사건 줄의 시각, 이름 · 그룹 꼴은 위와 같음 — 네 마디 줄이라 v1.3~v1.6 수집기도 그대로 읽는다). 예 — 세 역할을 가진 지우가 아무것도 승인 안 된 계획 검토 change 의 design 을 승인:
    ```
    - 2026-12-07T09:30:00+09:00 · proposal · PO · 지우
    - 2026-12-07T09:30:00+09:00 · spec · 비즈니스 · 지우
    - 2026-12-07T09:30:00+09:00 · design · 아키텍트 · 지우
    ```
  - inbox: 문서마다 approve 줄 하나씩(앞 문서부터, 위 꼴 그대로 — `result` 는 그 문서의 `승인 — <문서>(<그룹>)`, `role` 은 그 문서에 맞은 역할). 함께 승인된 앞 문서의 줄에만 `"with": "<X>"`(승인을 부른 뒤 문서)가 붙는다. 세 승인이 모이면 그 뒤에 plan-approved 한 줄(아래 — 예전 그대로). 계획 검토가 아닌 change 의 「proposal 승인 → 구현 시작」도 proposal 이 함께 승인되면 같다.
  - 걸려 있던 앞 문서의 거절(spec 거절 뒤 고치는 중)은 그 문서가 함께 승인되면 풀린다(거절 줄은 기록으로 남음).
  - 거절(reject)은 바뀌지 않는다 — 차례인 문서 하나씩(아래 「문서 검토 · 거절」).
- 계획 검토 change(표시 줄이 있는 것)에 세 문서 승인이 모두 모이는 approve 에서: 처리 결과 뒤에 ` · 계획 승인 끝 — 구현 시작`, inbox 에 한 줄 더 `{"at","kind":"plan-approved","key","status":"구현 시작","result":"계획 승인 끝 — 구현 시작","approvals":{"proposal":{"at","group","by"},"spec":{…},"design":{…}},"path","worktree"}` — 오케스트레이터는 이것을 받아 구현을 시작한다. 다음 회차부터 단계는 보통 규칙(대개 「작업 중」).
- 계획 검토가 아닌 change: 승인은 어느 단계에서든 받아 적고 보이지만 아무것도 막지 않는다(po 의 Accept 도 그대로). 대시보드는 검수 대기 카드에 빠진 승인을 「spec · design 승인 전」처럼 살짝 알린다. (v1.5) 단, 승인 · 거절은 순서대로만(아래 「문서 검토 · 거절」 — (v1.7) 승인은 누적: 뒤 문서를 승인하면 앞 문서도 함께), proposal 승인은 「접수」 · 「proposal 검토」의 change 를 「구현 중」으로 보낸다.
- (v1.3) 도메인 편집 `domain_edit`: 시트를 회사 도메인(`CHANGEBOARD_DOMAIN`)에 보기로만 공유하면 주인만 「받은 사건」에 덧붙일 수 있다. 역할이 있는 다른 사람도 단추를 누를 수 있게 하려면 `<설정 폴더>/sheet.json` 에 `"domain_edit": true`(기본 꺼짐 · 참 · 거짓 값만, 도메인은 `"domain"` 으로 바꿀 수 있음). 켜져 있으면 수집기가 회차마다(바뀐 게 있을 때만 쓰고, 6시간마다 한 번은 다시 확인) 이 차례로 맞춘다:
  1. 「받은 사건」 밖의 탭(변경 · 문서 · 정보 · 역할)은 보호 편집자 = 시트 주인만(주인 계정은 드라이브 파일 정보에서 읽어 `sheet_state.json` 에 적어 둔다).
  2. 「받은 사건」 보호 편집자 = 주인 + 「역할」 탭의 모든 이메일 — 「역할」 탭이 바뀌면 다음 회차에 다시 맞춘다(빠진 사람은 편집자에서도 빠짐).
  3. 1 · 2 가 모두 된 뒤에만 파일에 도메인 권한을 둔다: `type=domain · domain=<회사 도메인> · role=writer · allowFileDiscovery=false`(이미 있으면 role 만 바꿈). **1 · 2 가 하나라도 실패하면 공유를 넓히지 않는다**(로그 「보호를 맞추지 못함 — 공유를 넓히지 않음」, 다음 회차에 다시).
  - 역할을 못 읽은 회차에는 아무것도 하지 않는다. 로그에는 메일 주소를 쓰지 않는다(곳 수 · 사람 수만).
  - 끄면: 이 수집기가 넓힌 적이 있을 때만 도메인 권한을 `reader` 로 되돌리고, 보호는 그대로 둔다.
  - 진짜 문지기는 수집기다: 회차마다 사건 줄의 B 칸(누가)을 「역할」 탭으로 다시 검사한다. 대시보드는 단추를 숨기기만 한다.
  - (남는 위험 — 받아들임) 「받은 사건」을 고칠 수 있는 역할 사람은 시트를 직접 열어 「누가」 칸에 다른 사람 계정을 적을 수 있다. 시트는 칸마다 누가 썼는지를 우리가 읽을 수 있게 주지 않는다. 지금은 회사 안 동료끼리의 신뢰와 시트 버전 기록으로 받아들인다. 나중에 막으려면 Apps Script 웹 앱 같은 쓰기 창구를 두어, 로그인한 계정을 창구가 직접 적게 한다.

## 계획 검토(v1.3)
- 표시 줄(글자 그대로, 앞뒤 빈칸만 무시): `- 계획 검토: 먼저(스펙 · 설계 승인 뒤 구현)` — `new-change.sh --review-plan` 이 proposal.md 「## 요청」 절의 `- 받은 때: …` 줄 바로 아래에 쓴다. 수집기(`collector/changeboard/textutil.py` `PLAN_REVIEW_LINE`)와 new-change.sh(`PLAN_REVIEW_LINE`)가 이 글자를 따르고, `collector/tests/test_newchange.py` 가 둘을 견준다.
- 끝나는 때: 위 「역할 · 문서 승인」의 세 승인(proposal by PO · spec by 비즈니스 · design by 아키텍트)이 record.md 「## 승인」에 모이면. 그 전까지 「계획 검토」(작업 중 · 검수 대기 대신). (v1.5) 「계획 검토」 대신 승인 안 된 첫 문서의 단계(「접수」 · 「proposal 검토」 · 「spec 검토」 · 「design 검토」), 끝나면 「구현 중」.
  - (설계 메모) 승인만 있는 record.md 는 「기록」으로 치지 않는다(단계 규칙 3 · 6 보충) — 계획 단계에서 승인 줄 때문에 record.md 가 생겨도 「검수 대기」로 바뀌지 않게.
  - (v1.3 초안의 plan-ok — 계획 하나를 통째로 승인하던 종류 — 은 문서마다 승인하는 approve 로 바뀌었다. plan-ok 줄은 「모르는 종류」.)
- 계획을 고쳐 달라는 말은 approve 가 아니라 feedback 으로 보낸다(그대로 「계획 검토」에 남음). (v1.5) 또는 그 문서를 거절(reject — 까닭 필수)한다 — 그 문서의 검토 단계에 남고 작업자에게 까닭이 간다.

## 검수 요청(v1.3 보충 · 2026-12-06)
Accept 는 「검수 대기」에서만 받는다. 「검수 대기」를 아는 법은 저장소마다 다르다.
- PR 이 있는 change: PR 이 열려 있고 초안이 아님(단계 규칙 2 — 예전 그대로). 이 줄과 상관없다.
- PR 이 없는 change(원격 없는 저장소 — 이 보드 저장소 등 — 와 원격 있는 저장소의 코드 없는 change): record.md 에 아래 줄이 있을 때만. record.md 가 있다는 것만으로는 아니다(작업 중에도 쓴다).
  - 줄(글자 그대로, 앞뒤 빈칸만 무시): `- 검수 요청 · <YYYY-MM-DD HH:MM>` — 앞 글자 `- 검수 요청 · ` 로 견주고 뒤에 글이 있어야 한다. 코드 울타리(```) 안의 줄은 보지 않는다(설명에 예로 적은 줄). 여러 줄이면 마지막.
  - 쓰는 이: 일을 마친 오케스트레이터. `.claude/tools/change/review-request.sh <change 폴더> [--at "YYYY-MM-DD HH:MM"]` 가 record.md 끝에 `## 검수 요청` 절과 이 줄을 쓴다(있던 줄 · 절은 지우고 새로 — 줄은 늘 하나, record.md 가 없으면 `# 기록 — <이름>` 머리와 함께 만듦). 커밋하지 않는다 — 작업 커밋에 넣거나, 원격 없는 저장소의 Accept 가 change 폴더 안 미커밋 파일을 archive 커밋에 함께 넣는다.
  - (2026-12-07 보충) review-request.sh 는 줄을 쓰기 전에 그 저장소 `openspec/` 의 임시 사본에서 `openspec archive <이름> --yes` 를 미리 돌린다. 멈춤 신호(위와 같은 글자)가 나오거나 change 폴더가 남으면 스펙 이름 · ✗ 줄 · 고칠 곳을 stderr 에 찍고 종료 코드 2 — 줄을 쓰지 않는다. 실제 파일은 바꾸지 않는다. openspec CLI 가 없으면 알리고 예전처럼 쓴다. `--clear` 는 미리 보지 않는다.
  - (v1.6) change 폴더에 `deploy.json` 이 있으면 review-request.sh 가 archive 미리 보기보다 먼저 본다(아래 「운영 반영」): 꼴(수집기 `parse_deploy` 와 같은 규칙 · 같은 까닭 글) · 운영 SQL 파일과 확인 질의 파일이 저장소에 있는지 · 결과 표시 낱말(`DEPLOY_SQL_MARKS` = 수집기 `deploys.SQL_MARKS`)이 없는지 · 운영 SQL 이 두 번 돌려도 되는 꼴인지(도구 꼴만 — `create … if not exists` · `create or replace` · `drop … if exists` · `add column if not exists` · `insert … on conflict`(또는 `where not exists`) · 이름 있는 제약은 먼저 `drop constraint if exists`, do 블록 · 함수 본문 안은 보지 않음) · 확인 질의가 `raise exception` 을 가지고 바꾸는 문장이 없는지. 실패하면 까닭을 stderr 에 찍고 종료 코드 2 — 줄을 쓰지 않는다. 통과하면 「Accept 하면 운영에 나가는 것」을 한 줄로 찍는다. git 에 아직 없는 파일 · 확인 질의 없는 운영 SQL 은 알리기만 한다. 이 맥 설정이 있는지는 보지 않는다(설정은 Accept 때 수집기가 본다). `collector/tests/test_deploy_precheck.py` 가 수집기와 견준다.
  - 다시 일을 시작하면(피드백을 받아 고칠 때 등) `review-request.sh <change 폴더> --clear` 로 지운다 → 다음 회차에 「작업 중」((v1.5) 「구현 중」).
  - 수집기(`collector/changeboard/textutil.py` `REVIEW_REQUEST_PREFIX` · `review_requested`)와 review-request.sh(`REVIEW_REQUEST_PREFIX`)가 이 글자를 따르고, `collector/tests/test_newchange.py` 가 둘을 견준다.
- 계획 검토가 끝나지 않은 change 는 이 줄이 있어도 「계획 검토」(위 절이 먼저). (v1.5) 문서 차례의 검토 단계. spec · design 거절이 걸린 change 도 이 줄이 있어도 「구현 중」.

## 문서 검토 · 거절(v1.5 · 2026-12-06)
화면 녹화에서 나온 지적(2026-12-06 20:12): 단계가 문서 검토 순서를 나타내고, 문서는 한 번에 하나씩 순서대로 승인하고, 까닭을 적어 거절할 수 있어야 한다.
- **순서.** proposal → spec → design. 승인 · 거절은 **차례인 문서**(아직 승인되지 않은 첫 문서 — `textutil.turn_of`)에 대해서만 받는다. 계획 검토가 아닌 change 도 같다(spec · design 을 쓴 경우). 차례가 아니면 `거절: 아직 차례가 아님 — <앞 문서> 승인 뒤`. 이미 승인된 문서는 다시 승인 · 거절하지 않는다. (v1.7) 승인은 차례 대신 누적(위 「누적 승인」 — 뒤 문서 승인이 앞 문서를 함께 승인), 거절은 그대로 차례인 문서만.
- **수집기가 확인하는 차례**(approve · reject 공통): 누가(계정) → 종류 · key → 문서 낱말 → (reject) 까닭이 있는지 → 역할 → 이번 회차에 모은 change 인지 → 끝난 단계(종료 · 버림 — `거절: 이미 끝난 change(…)`) → (reject) 「스펙 반영 대기」(병합됨 — 거절하지 않음) → 문서가 있는지 → 이미 승인됐는지 → 차례(v1.7 은 거절만 — 승인은 앞 문서가 있는지 → 앞 문서의 역할) → 작업 트리의 record.md.
- **거절 줄.** record.md 「## 승인」 절(승인 줄과 같은 절, 차례대로 덧붙임 · 커밋하지 않음):
  ```
  - 2026-12-06T10:02:00+09:00 · spec · 거절 · 비즈니스 · 민서 · 까닭: 예외 흐름이 빠졌어요. / 오류 표시도 넣어 주세요
  ```
  한 줄 = `- <시각> · <문서> · 거절 · <그룹> · <이름> · 까닭: <까닭>`. 까닭은 한 줄로 적고(줄바꿈 → ` / `, 300자까지, 메일 · 전화 가림), 늘 맨 뒤에 두므로 ` · ` 가 들어 있어도 된다. 이름 규칙은 승인 줄과 같다(메일 주소 금지). 네 칸짜리 승인 줄만 읽는 v1.3 · v1.4 수집기는 이 줄을 건너뛴다.
  - 걸려 있는 거절 = 승인되지 않은 문서의 마지막 거절 줄. 그 문서가 다시 승인되면 거절이 풀린다(거절 줄은 기록으로 남는다).
- **proposal 거절 = 버림.** 진행 중인 accept 를 멈추고(`실패: 버림으로 멈춤`), drop 과 같은 처리 흐름으로 열린 PR 을 닫고 거절 줄을 쓴다((v1.8.1) 그 뒤 drop 과 같이 작업 트리 · 가지 · 원격 가지를 지운다 — 거절 줄은 보관본에 남음). 단계는 다음 회차부터 「버림」(PR 이 없는 저장소도 거절 줄로 — 단계 v1.5 차례 2). inbox: `{"at","kind":"reject","key","status":"버림","result":"거절 — proposal(PO) · 버림 — PR 닫음 · 지움(작업 트리 · 가지 · 원격 가지) · 보관본 14일","doc":"proposal","role":"po","group":"PO","who","by","text":"까닭 원문","path","worktree"}`. 되살리기는 채팅으로(오케스트레이터가 (v1.8.1) `tools/restore-dropped.py <key>` 로 작업 트리를 되살린 뒤 거절 줄을 지우거나 승인 줄을 덧붙임).
- **spec · design 거절 = 작업자에게 되돌림.** 거절 줄과 inbox 한 줄 `{"kind":"reject","status":"되돌림","result":"거절 — spec(비즈니스) · 작업자에게 되돌림","doc":"spec","role":"uiux",…,"text":"까닭 원문"}`. 오케스트레이터는 그 까닭에 따라 그 문서를 고친다. 다시 그 문서를 검토할 차례(계획 검토 change 는 그 검토 단계에 남음, 아닌 change 는 「검수 대기」였으면 「구현 중」)이고, 고친 뒤 다시 승인을 받는다. 고친 것은 스냅숏 `rejections.<문서>.fixedAt` 으로 보인다(「고침 — 다시 승인 기다림」).
- **계획 검토가 아닌 change 의 proposal 승인.** 「접수」 · 「proposal 검토」에서 proposal 이 승인되면 처리 결과 `승인 — proposal(PO) · 구현 시작`, inbox 에 approve 줄과 plan-approved 줄(`"result":"proposal 승인 — 구현 시작"`, `approvals` 는 지금까지의 승인) — 오케스트레이터는 계획 검토 change 의 세 승인 끝과 같이 구현을 시작한다. 이미 「구현 중」 이후면 승인만 적는다.
- **「요청뿐」(접수).** proposal.md 에 「## 요청」 밖의 `## ` 절이 없거나, 각 절이 비었거나 괄호로 감싼 한 줄뿐(new-change.sh 가 `--proposal-file` 없이 쓰는 자리 글 `(오케스트레이터가 채운다 — …)`, 2026-12-06 전의 `(계획 단계에서 씀)`)이면 요청뿐이다. 오케스트레이터가 해석한 의도 · Why · What Changes 를 채우면 「proposal 검토」.
- **구현 흔적(이주 — 기존 change 를 「접수」로 몰지 않는 규칙).** 아래 가운데 하나라도 있으면 proposal 승인 전이어도 「구현 중」(계획 검토 change 는 빼고 — 차례 4):
  열린 PR(초안 포함) · 검수 요청 줄 · tasks.md 의 체크 하나 이상 · record.md 의 작업 기록(「## 승인」 · 「## 피드백」 · 「## 검수 요청」 절과 맨 위 `# ` 제목을 제외한 부분의 글) · 그 change 를 가진 작업 트리의 **openspec/ 밖을 바꾼 커밋**(기본 브랜치 `<base>..HEAD`, `-- . ':(exclude)openspec'`) · 그 작업 트리의 **openspec/ 밖 미커밋 항목**. 수집기가 git 을 읽지 못하면 흔적이 있다고 본다. proposal · spec 만 커밋한 change 는 아직 구현 전이다.
  - 대시보드는 승인 없이 「구현 중」인 카드에 「proposal 승인 전」을 붙인다(막지는 않음).
  - 2026-12-06 실제 등록 저장소에서 측정한 이주 결과(읽기 전용 — 임시 상태 폴더): v1.4 「작업 중」 28건 → 「구현 중」 28건(접수 0), 「계획 검토」 1건 → 「proposal 검토」 1건, 「검수 대기」 1 · 「스펙 반영 대기」 13 · 「종료」 34 는 그대로(21:28 다시 측정 — 흔적을 openspec 밖 커밋으로 좁힌 뒤에도 같음).
- **호환(옛 이름을 읽는 쪽).**
  - 시트 「변경」의 단계 값은 다음과 같이 바뀐다: 「작업 중」 → 「구현 중」, 「계획 검토」 → 「접수」 · 「proposal 검토」 · 「spec 검토」 · 「design 검토」. 「거절」 칸은 끝(AA)에 덧붙여 머리글 이름으로 읽는 v1.4 대시보드는 무시하고 넘어간다.
  - 대시보드 v1.5 는 v1.4 시트도 읽는다: 단계 별칭 「작업 중」 → 「구현 중」, 「계획 검토」 → 「승인」 칸으로 차례가 된 문서의 검토 단계. 「정보」 약속 판이 1.5 보다 낮으면 거절 단추를 닫고 「수집기가 v1.5 가 되면 거절할 수 있어요」를 보인다(옛 수집기는 reject 를 「모르는 종류」로 닫는다).
  - 대시보드 v1.4(옛 페이지 · 네트워크가 끊겼을 때 설치한 앱이 쓰는 껍데기 — 서비스 워커는 네트워크 먼저)는 새 단계를 「약속에 없는 단계」 열로 보여 준다. 그래서 **배포는 대시보드 먼저, 수집기 나중**.
  - 「받은 사건」의 옛 처리 결과(`거절: 아직 검수 대기가 아님(작업 중)` 등)는 고쳐 쓰지 않는다.
  - 교재(「일하는 방식」) 본문 · new-change.sh · review-request.sh 안내 글의 「작업 중」 · 「계획 검토」는 이 판에서 고치지 않는다(각 저장소의 change) — 뜻은 「구현 중」 · 문서 검토 단계.

## 운영 반영(v1.6 — Accept = 운영 반영 승인 · 선택)
사람이 Accept 를 누르면 수집기가 병합에 더해 운영에 내보내는 일까지 한다. 무엇을 내보낼지는 작업자가 change 폴더의 `deploy.json` 에 적는다(대시보드는 Accept 전에 그 목록을 보여 준다). 이 맥에만 있는 값(운영 DB 프로젝트 ref · 홈페이지 저장소 경로 · 대시보드 client_id · SQL 을 돌릴 Chrome 주소)은 이 맥 설정에 두고 저장소에 커밋하지 않는다. Accept 가 곧 승인이므로 수집기는 따로 묻지 않는다.

**처음에는 꺼져 있다.** 이 맥 설정(`<설정 폴더>/deploy.json` — `CHANGEBOARD_CONFIG_DIR`, 기본 `<작업 공간>/.change-board/config`)이 없으면 운영 반영은 꺼진 채로 있다. 이때 반영 항목이 있는 Accept(deploy.json 에 항목이 있거나 대시보드 폴더를 바꾼 change)만 확인 걸음 끝에서 `실패: 반영 준비 — 설정 없음(<설정 폴더>/deploy.json)` 으로 멈춘다. archive · 병합 전이라 아무것도 바꾸지 않는다. 항목이 없는 Accept 는 예전처럼 병합만 한다. 켜는 법은 스킬 `software-factory` 의 「운영 반영(선택)」과 튜토리얼 7장에 있다.

- `deploy.json`(change 폴더 — 수집기는 작업 트리 · PR head 의 그 파일을 읽는다. 칸은 모두 선택이고, 모르는 칸이 있으면 꼴 틀림):
  ```json
  {"prod_sql": [{"file": "server/sql/078_x.sql", "verify": "server/sql/verify/078_x.sql"}],
   "homepage": [{"branch": "publish/1207"}],
   "k8s_prs": ["example-org/app-k8s#16"],
   "deploy_check": {"workflow": "app-build-and-deploy", "url": "https://…/app/", "bundle_text": "새 글"}}
  ```
  - `prod_sql`: 저장소 뿌리 기준 상대 경로의 `.sql`(`..` · 절대 경로 · 빈칸 안 됨). **두 번 돌려도 되는 SQL** 만 쓴다. 수집기는 장부를 보고 같은 내용을 다시 돌리지 않지만, 장부를 잃거나 파일을 고치면 다시 돈다. `verify` 는 읽기만 하는 확인 질의다. 틀리면 do 블록에서 `raise exception` 으로 실패해야 한다(select 만으로는 늘 성공). 두 파일 모두 결과 표시 낱말(`Success` · `No rows returned` · `ERROR` · `error:` · `Failed`)을 주석 · 글자에도 쓰지 않는다(운영 SQL 도구 출력에서 결과를 가릴 수 없음). 운영 SQL 은 먼저 일회용 DB 에서 두 번 돌려 본다(스킬 `service-deploy`).
  - `homepage`: 홈페이지 저장소의 가지 — `{"branch": …}` 만 받는다(main · master · HEAD 는 안 됨). `k8s_prs`: `owner/repo#번호`. 이 맥 설정의 허용 목록 `k8s_repos` 안에 있어야 하고, 기본 목록은 비어 있어 k8s PR 항목은 반영 준비에서 멈춘다. `deploy_check`: 병합 커밋의 배포 실행(GitHub Actions 워크플로 이름)이 성공했는지 본다. `url` · `bundle_text` 가 있으면 운영 페이지(와 그 페이지가 싣는 JS)에 그 글이 있는지까지 본다. 원격 없는 저장소에는 쓰지 않는다. 항목은 모두 20개까지.
  - 대시보드: repos.json 저장소 항목의 `"dashboard": "<폴더>"`(이 템플릿이면 작업 공간 저장소의 `change-board/dashboard` — 기본은 없음). 그 폴더를 바꾼 change 는 deploy.json 이 없어도 대시보드 반영이 저절로 붙는다(홈페이지 `<dashboard.dir>/` 에 빌드해 올림).
- 이 맥 설정 `<설정 폴더>/deploy.json`(커밋하지 않음 — 모양은 `install/deploy.example.json`): `{"prod_sql": {"<저장소 약칭>": {"project_ref": "<YOUR_DB_PROJECT_REF>"}}, "sql_runner": "(기본 <작업 공간>/.claude/tools/run_prod_sql.py)", "sql_python": "(기본 수집기의 python — playwright 가 깔린 것)", "cdp": "http://127.0.0.1:<CHROME_DEBUG_PORT>", "homepage": {"repo": "<홈페이지 메인 체크아웃>", "worktree": "(기본 <상태 폴더>/deploy/homepage)", "remote": "origin", "branch": "main"}, "dashboard": {"client_id": "…apps.googleusercontent.com", "domain": "(기본 CHANGEBOARD_DOMAIN)", "base": "/change-board/", "dir": "change-board", "sheet_id": "(기본 sheet.json)"}, "k8s_repos": ["<owner>/<k8s 저장소>"]}`. 필요한 칸이 없으면 그 항목이 있는 Accept 만 `실패: 반영 준비 — …` 로 멈춘다(아무것도 바꾸기 전). 운영 SQL 에는 `project_ref` · 도구 파일 · `cdp` 가 모두 있어야 한다.
  - `cdp` 는 사람이 운영 DB 콘솔에 로그인해 둔 Chrome 의 원격 디버깅 주소다. 수집기는 그 포트를 `CHROME_DEBUG_PORT` 로 넘겨 `run_prod_sql.py <사본> <project_ref> --approved` 를 부른다. deploy.json 에 적혀 있고 Accept 전에 표시된 파일만 실행하며, 대시보드의 Accept 가 그 승인이다. 다른 DB 콘솔을 쓰면 도구의 주소 · 선택자만 바꾸고 출력 꼴(`title:` · `editor chars: N file chars: N` · `[Success]` … · `screenshot:`)은 지킨다.
- 차례(1분 회차마다 한 걸음 — accept 상태 기계에 `pre` · `post` 걸음이 더해짐):
  1. 확인 걸음 끝에 deploy.json 을 읽어 항목을 고정한다. 그 뒤 deploy.json 이 바뀌어도 이 Accept 는 고정한 목록대로 간다. 이어서 이 맥 설정 · 운영 SQL 파일 · 홈페이지 가지 · 대시보드 빌드 도구 · k8s PR(허용 목록 · 닫히지 않음)을 읽기만으로 미리 본다. 틀리면 `실패: deploy.json — <까닭>` · `실패: 반영 준비 — <까닭>`.
  2. **병합 전**(병합 바로 앞): 운영 SQL(파일마다 적용 → 확인 질의, cdp Chrome 의 DB 콘솔 SQL 편집기 — `run_prod_sql.py`) → (대시보드를 바꾼 change 면) 홈페이지 가지 + 대시보드 push. 보드 자신을 고치는 change 는 대시보드를 main 병합보다 먼저 올린다. 하나라도 실패하면 **병합하지 않고** 멈춘다.
  3. 병합(또는 원격 없는 저장소의 main 합치기 · 코드 없는 change 의 archive) — 예전과 같다.
  4. **병합 뒤**: k8s PR(초안이면 `gh pr ready` → CI · 병합 가능 기다림 → `gh pr merge --merge --match-head-commit`) → 홈페이지 가지 push(대시보드가 없을 때) → 배포 확인(병합 sha 의 실행이 15분 안에 보이고 60분 안에 성공 · 번들 글).
  - 홈페이지 push 는 수집기 전용 작업 트리에서 한다(홈페이지 메인 체크아웃이 아니므로 다른 사람의 미커밋 작업을 건드리지 않음). 원격 main 을 받아 가지마다 `merge --no-ff` → (대시보드면 빌드 · 커밋 「change 보드 대시보드 — <key>(<sha7>)」) → `git push <원격> HEAD:refs/heads/main`(강제 아님). 충돌이면 `merge --abort` 하고 `병합 실패 — 홈페이지 충돌(<가지>)`.
  - 운영 SQL 장부(`<상태 폴더>/prod_sql.json`): 적용하자마자 sha256 을 적어 같은 내용은 다시 돌리지 않는다(`건너뜀 · 이미 적용함 <때>`). 회차가 끊겨 다시 와도 두 번 돌지 않는다. 결과는 도구 출력의 고정 표시로만 판단한다. `[Success]` · `[No rows returned]` 만 성공이고, 편집기에 들어간 글자 수가 파일과 다르거나 cdp Chrome 이 없거나 로그인 화면이면 실패다.
- 걸음 글(「받은 사건」 처리 결과 · 사건 진행 칸): `진행 중 — 병합 전 반영 차례(운영 SQL 078_x.sql)` → `진행 중 — 운영 SQL 078_x.sql 적용 · 확인 끝 · 병합할 차례` → (병합) → `진행 중 — 병합됨 1a2b3c4 · archive … · 병합 뒤 반영 차례(k8s PR #16)` → `진행 중 — 병합됨 … · k8s PR #16 병합 기다림(CI)` → 끝 `병합됨 1a2b3c4 · archive … · 반영됨 — 운영 SQL 078_x.sql · k8s PR #16 · 홈페이지 5b7856e(가지 1) · 배포 성공 · 번들 확인`. 멈춤은 위 표 「accept(v1.6 운영 반영)」. **병합 뒤에 멈추면** 결과 끝에 ` · 코드는 병합됨 <짧은 sha>` 가 붙는다. 코드는 이미 main 에 있으니 남은 항목은 사람이 마무리한다(다시 Accept 하지 않음). 병합 전에 멈추면 고친 뒤 다시 Accept 한다(이미 적용한 운영 SQL 은 장부로 건너뜀).
- 시트 「변경」의 「반영」 칸 · 스냅숏 `deploy` 는 위 「칸 값 형식」 · 「스냅숏 JSON」.
- dry-run(`--dry-run`)은 반영 걸음도 읽기만 하고(운영 SQL 도구를 부르지 않음 — `--dry` 도 아님) 바꾸는 일 앞에서 멈춘다.

## 승인 요청(v1.8 · 2026-12-07 — 작업자가 하기 전에 묻기)
작업자(오케스트레이터)가 push · 병합 · 배포 · 운영 SQL · 지우기 · 결정처럼 사람의 승인이 필요한 일을 하기 전에 묻고, 사람은 대시보드(또는 채팅)에서 답한다. 수집기는 답을 전하기만 하고 일은 작업자가 한다.

- 도구 `tools/ask.py`(설치: `~/.claude/tools/change/ask.sh` → `python3 <보드>/tools/ask.py "$@"`). 종료 코드 0 됨 · 2 인자 틀림 · 3 상태가 맞지 않음 · 모르는 번호 · 4 비밀값 꼴.
  - `ask.py new --title "<한 줄>" (--body "<마크다운>" | --body-file <파일>) [--kind push|merge|deploy|sql|delete|decide|other] [--change <저장소 약칭>/<이름>] [--role PO|UI/UX|아키텍트] [--from <올린 쪽>]` → 번호 `A-MMDD-NN`(한국 시각 그날 순번)을 출력. 본문 견본(네 줄): `- 무엇을: …` · `- 왜: …` · `- 영향(어디가 바뀌나): …` · `- 되돌리는 법: …`. 답할 역할 기본 PO, 올린 쪽 기본 「오케스트레이터」(역할 이름 — 계정 이름은 쓰지 않음).
  - `ask.py list [--open]` · `ask.py answer <번호> --decision 승인|거절|의견 [--text …] --by chat`(사람이 채팅으로 답했을 때 — 대시보드 답과 같은 기록 · inbox 줄, 답한 사람 「채팅」) · `ask.py done <번호> --result "…"` · `ask.py fail <번호> --result "…"`(답을 받아 처리한 뒤 한 번) · `ask.py cancel <번호> --reason "…"`(답 기다림일 때만).
  - 비밀값 · 토큰 · 메일 주소 · 전화번호 꼴이 제목 · 본문 · 글에 보이면 받지 않는다(종료 코드 4, `거절: <꼴> 꼴이 보임 — 받지 않음(값을 빼고 다시)`).
  - 쓰고 나면 수집기를 깨운다: 주기 실행 방법에 맞는 명령(`changeboard/scheduler.kick_cmd`) — 맥 `launchctl kickstart gui/<uid>/<CHANGEBOARD_LABEL>`(`-k` 없이 — 도는 회차는 끊지 않음) · 리눅스 systemd 타이머 `systemctl --user start --no-block <라벨>.service` · Windows `schtasks /Run /TN <라벨>` · crontab 은 깨우지 않음. 실패하거나 깨우지 않아도 1분 안에 저절로 돎. 시험은 `CHANGEBOARD_NO_KICK=1`.
- 탭 「승인 요청」 칸: 번호 · 올린 때 · 올린 쪽 · change · 종류(push · 병합 · 배포 · 운영 SQL · 지우기 · 결정 · 기타) · 제목 · 내용 · 답함(예 · 아니오) · 답(기다림 · 승인 · 거절 · 의견 · 취소) · 답한 때 · 답한 사람(`<역할> · <표시 이름>` — 승인 줄과 같은 방식, 채팅이면 `채팅`) · 답 글 · 처리(대기 · 처리함 · 못 함, 답 전 `—`) · 처리 결과 · 처리한 때 · 답할 역할(PO · UI/UX · 아키텍트). 줄 순서: 답 기다림(새것 먼저) → 나머지(새것 먼저).
- 받은 사건 `answer`: key = 번호, 글 첫 줄은 약속 낱말 `decision=approve` · `decision=reject` · `decision=comment`, 그 아래 줄은 답 글(뜻은 읽지 않고 그대로 전함 · 의견은 글 필수). 수집기는 번호가 있는지 · 아직 기다림인지 · 보낸 사람이 그 요청의 답할 역할인지만 본다. 먼저 온 답 하나만 받는다(대시보드 · 채팅 어느 쪽이든) — 늦은 답은 `거절: 이미 답함(<답> · <때>)`.
  - 받으면 asks.json 의 답 · 답한 때 · 답한 사람 · 답 글을 채우고 inbox `{"at","kind":"answer","key":"A-…","status":"승인","result":"승인 — <제목>","decision":"승인","text":"<답 글>","title","change","askKind","by":"PO · 하윤","via":"dashboard","role":"po","path":"<record.md 또는 null>"}`(채팅 답은 `"via":"chat"` · `"by":"채팅"`). change 가 걸려 있고 작업 트리가 있으면 그 record.md 「## 승인 요청」 절에 `- <답한 때> · <번호> · <답> · <답한 사람> · <제목> · 글: <답 글 첫 줄(가림)>`(커밋하지 않음). 「## 승인」 절 · 그 파싱은 그대로다.
- 대시보드
  - 머리에 종: 답 기다리는 승인 요청 + 질문의 읽지 않은 새 답 수 배지, 문서 제목 앞 `(N)`. 머리 아래 칸 고르기 「변경 · 질문 · 단순 작업 N · 승인 요청 N」(`?space=asks|qa`).
  - 승인 요청 칸: 카드(번호 · 종류 · 답 기다림 · 답할 역할 · 올린 때 · 걸린 change 링크 · 본문 마크다운) · 「승인」 · 「거절」 · 「의견 보내기」(확인 창 — 의견은 글 필수, 승인 · 거절은 덧붙일 말 선택) → `answer` 한 줄 → 「처리 중 — 수집기가 1분 안에 작업자에게 전해요」(받은 사건으로 정해 다시 읽어도 남음). 「답한 것」(접힘): 답 · 답한 사람 · 답 글 · 처리(처리 대기 · 처리함 · 못 함) · 처리 결과, 취소는 「작업자가 취소했어요」. 단추는 「받은 사건」 쓰기 권한과 그 요청의 답할 역할이 있는 사람에게만 — 아니면 까닭. 미리 보기는 보내지 않는다. 걸린 change 의 자세히 보기에도 같은 카드.
  - 알림: 두 탭만 20초마다 따로 읽는다(1분 전체 읽기와 별개 — 보이는 탭, 또는 「알림 켜기」를 켠 숨은 탭). 이 브라우저가 처음 보는 승인 요청 · 새 답이면 토스트(「보기」 → 그 카드). 「알림 켜기」는 브라우저 알림 권한을 묻고, 켠 동안 같은 것을 시스템 알림으로도 한 번씩 — 탭이 열려 있을 때만(서비스 워커 · 푸시 서버 없음). 막혔으면 「알림 막힘」.

## 질문(v1.8 · 2026-12-07 — OpenSpec 없이 답만 하는 요청)
현황 조사 · 구현 설명 · 반영 확인 같은 질문과, 보드 · 도구 · 정리 같은 단순 작업은 change 를 만들지 않고 「질문」 탭으로 간다. **분류는 오케스트레이터(모델)가 한다** — 수집기 · 대시보드는 글의 뜻을 판단하지 않는다(사람이 「새 요청」에서 고른 종류는 힌트로 전할 뿐).

- 도구 `tools/qa.py`(설치: `~/.claude/tools/change/qa.sh` → `python3 <보드>/tools/qa.py "$@"`, 종료 코드 · 비밀값 거절 · 수집기 깨우기는 ask.py 와 같음).
  - `qa.py new --kind 질문|단순작업 (--text-file <파일> | --text "…") [--interpret "<해석 한 줄>"] [--from-request <inbox propose 줄의 fp>] [--source 대시보드|채팅] [--follow <앞 질문 번호>]` → `Q-MMDD-NN`. `--from-request` 면 그 새 요청 줄의 처리 결과가 다음 회차에 `<질문|단순 작업> Q-… 으로 접수`(대시보드 접수 대기에 그 질문으로 가는 단추).
  - (v1.9) `qa.py new --kind 마케팅 --change <key> --text …`(채팅으로 받은 홍보 요청 — 그 change 에 정한 것이 있으면 종료 코드 3) · `qa.py fail <번호> --result "까닭"`(접수 · 답하는 중 → 못 함, 어느 분류든) · `ask.py new … --qa <Q-번호>`(승인 요청을 그 항목에 건다 — change 는 그 항목에서 이어받고, 접수면 답하는 중으로).
  - `qa.py start <번호>`(접수 → 답하는 중) · `qa.py answer <번호> (--answer-file <파일> | --answer "…") [--links "<관련 — 커밋 · 주소>"]`(답함) · `qa.py to-change <번호> --change <key>`(실제로는 기능 요청이었을 때 — change 로 옮김) · `qa.py list [--open]`.
- 탭 「질문」 칸: 번호 · 받은 때 · 받은 곳(대시보드 · 채팅) · 분류(질문 · 단순 작업 · (v1.9) 마케팅) · 요청 · 해석 · 상태(접수 · 답하는 중 · 답함 · 확인함 · change 로 옮김 · (v1.9) 안 함 · 못 함) · 답함 · 답(마크다운 — 못 함 · 안 함이면 까닭) · 답한 때 · 관련(`change <key>` · 링크) · 이어진 번호 · 확인한 때 · (v1.9 뒤에 덧붙임) change(마케팅이면 홍보할 change, 옮겼으면 옮긴 change) · 승인 요청(걸린 승인 요청 번호 — `ask.py new --qa`). 줄 순서: 답 기다림(접수 · 답하는 중 — 새것 먼저) → 나머지(새것 먼저).
- 「새 요청」 종류(약속 1.8 시트에서만): 「알아서 · 질문 · 작업」 → propose 글 첫 줄에 낱말 `hint=question` · `hint=task`(예 `review=none hint=question` — 질문 · 작업이면 「계획 먼저」는 닫힘). inbox propose 줄에 `"hint": "question"|"task"`(없으면 빠짐). 오케스트레이터가 내용을 보고 질문 · 단순 작업이면 `qa.py new --from-request`, 기능이면 예전대로 change.
- 받은 사건 `qa-ack`(글 없음) · `qa-followup`(글 = 이어 물을 것, 필수) · `qa-reclass`(글 선택): key = 질문 번호. 수집기는 번호 · 상태만 본다 — 확인함은 답함일 때만(그 자리에서 qa.json 상태 「확인함」 · 확인한 때), 다시 묻기는 답함 · 확인함일 때, change 로 옮긴 것은 모두 거절. inbox `{"at","kind":"qa-ack|qa-followup|qa-reclass","key":"Q-…","status":"확인함|다시 묻기|change 로","result","text","cls":"질문","request":"<요청 첫 줄>","by":"<표시 이름>","sentAt"}`. 다시 묻기는 오케스트레이터가 `qa.py new --follow <앞 번호>` 로, change 로 바꾸기는 change 를 만든 뒤 `qa.py to-change`.
- 대시보드 「질문 · 단순 작업」 칸: 카드(번호 · 분류 · 상태 · 「새 답」 · 받은 곳 · 이어진 번호 · 요청 · 작업자 해석) · 답(마크다운, 읽지 않은 새 답은 펼쳐서 · 관련 링크) · 「확인함」(답함) · 「다시 묻기」(답함 · 확인함, 확인 창 글 필수) · 「change 로 바꾸기」. 답이 온 것 먼저, 그다음 답하는 중 · 접수, 「끝난 것(확인함 · change 로 옮김)」은 접힘. 칸을 보면 새 답을 읽은 것으로 친다(종에서 빠짐). 알림은 승인 요청과 같다.

## 추가 연구 · 기술 검증(v1.8 · 2026-12-07)
설계가 마음에 들지 않거나 「정말 되나?」 싶으면, design 검토부터 끝나기 전(design 검토 · 구현 중 · 검수 대기 · 병합 실패 · 스펙 반영 대기)까지 아키텍트 · PO 가 대시보드에서 연구를 요청한다. 작업자가 tech-spike 스킬로 조사 · 작은 프로토타입 · 벤치마크를 해 change 폴더 `research/` 에 보고서를 남긴다.

- 받은 사건 `research`: key = change, 글 = 우려 · 질문(필수 — 첨부는 새 요청과 같은 `첨부:` 꼴). 수집기는 단계 · 글 · 작업 트리를 보고 record.md 「## 연구」 절에 `- 연구 요청 · <YYYY-MM-DD HH:MM> · <역할(PO · 아키텍트)> · <글 첫 줄(가림 · 200자)>`(커밋하지 않음) + inbox `{"at","kind":"research","key","status":"받음","result","text":"<글>","attachments":[…],"role","by":"<표시 이름>","stage","path","worktree","sentAt","row"}`.
- tech-spike 의 줄(같은 절): `- 연구 · <YYYY-MM-DD HH:MM> · <이름> · <진행 중|가능|조건부 가능|불가|중단> · research/<YYYYMMDD>-<이름>.md`. 절의 마지막 약속 꼴 줄이 지금 상태다 — 요청 줄이면 「요청됨」, 연구 줄이면 그 상태(진행 중 = 하는 중, 그 밖은 끝). 「## 연구」 절은 「## 승인」 파싱 · 작업 기록 · 구현 흔적에 들어가지 않는다.
- 문서: change 폴더의 `research/*.md`(보고서)와 `research/<이름>/*.md`(근거 — brief · web · oss · gemini · codex …, 두 단까지 · `.md` 만 · 60개까지)를 작업 트리 · PR 브랜치 · main 어디서든 읽어 「문서」 탭에 `research:<상대 경로>` 로 싣는다.
- 대시보드
  - 카드 · 자세히 보기에 배지 「연구 요청됨」 · 「연구 진행 중」 · 「연구 끝: <가능|조건부 가능|불가|중단>」.
  - 자세히 보기 「추가 연구 · 기술 검증」(위 단계이거나 연구가 있을 때): 상태 줄 · 「추가 연구 · 기술 검증 요청」 단추(아키텍트 · PO · 쓰기 권한 · 약속 1.8 — 아니면 까닭) → 새 요청 서랍을 연구 요청으로 연다(저장소 · 종류 · 음성 · 계획 먼저는 숨김, 글 필수, 파일 · 링크는 새 요청과 같은 드라이브 첨부, 쓰던 새 요청 글은 닫을 때 돌려놓음) → `research` 한 줄 → 「처리 중」.
  - 문서 탭: 연구 하나에 탭 「연구 · <이름>」(design 다음 · 새것 먼저). 보고서 먼저, 근거는 아래 접어서(펼칠 때 그림). 보고서가 아직 없으면 「보고서는 아직 없어요 — 조사 중이에요」.

## 버림 · 끝난 작업 트리 지우기(v1.8.1 · 2026-12-07)
버린 change(proposal 은 시간이 지나도 다시 쓰지 않음)와 끝난 change 의 작업 트리가 디스크에 쌓이지 않게 지운다. 코드는 `collector/changeboard/discard.py` 하나(버림 · 끝난 작업 트리 · 도구가 같은 길).
- **버림(drop · proposal 거절)이 성공하면**: PR 닫기(그대로) → **보관본** → **안전 확인** → `git worktree remove --force` → `git worktree prune` → `git branch -D <가지>` → 원격 가지 `git push origin --delete <가지>` → **흔적**. 결과 글은 받은 사건 결과 · inbox 줄에 같게(위 drop · reject 표). dry-run(`collect.py --dry-run`)은 할 일만 찍는다.
  - 대상 = 스냅숏 `where.worktree` · `where.branch`(그 작업 트리의 지금 가지와 같아야 함). 작업 트리가 없으면(main 에만 · PR 에만) 지우지 않는다(`지울 작업 트리 없음`).
  - 원격 가지는 **우리 change 가지일 때만**: 가지 이름이 change 이름과 맞음(`<이름>` 또는 `…/<이름>`) · 기본 · 보호 가지 아님 · 다른 change 가 쓰지 않음. 원격에 그 가지가 없으면 건너뛴다. 원격은 되살리지 않는다(GitHub 은 PR 에서 되살릴 수 있음).
- **보관본** `<상태 폴더>/discarded/<저장소>-<이름>-<YYYYmmdd-HHMMSS>/`(0700):
  - `branch.bundle` — 기본 가지 · origin 기본 가지에 없는 커밋. 가지 끝이 기본 가지 안이면 bundle 없이 meta 의 `headInBase`(되살릴 때 `git branch <가지> <HEAD>`).
  - `changes.patch` — `git diff --binary HEAD`(커밋 안 한 변경, 없으면 파일 없음).
  - `untracked.txt` — 추적 안 된 파일 전부. `untracked.tar.gz` — 그 가운데 node_modules 같은 큰 폴더 · 영상 · 소리 · 20MB 넘는 파일 · 묶음 512MB 를 넘기는 것은 뺌. `excluded.txt` — 뺀 것과 까닭, .gitignore 로 무시된 항목 목록(보관하지 않음).
  - `meta.json` — key · keys · 종류(drop · reject · sweep · done) · 저장소 · 작업 트리 · 가지 · HEAD · PR 번호 · 보관한 때 · 지운 때 · 14일 뒤 · 지운 것 · 되살리는 명령(`python3 <보드>/tools/restore-dropped.py <폴더>`). 까닭 글 · 메일 · 비밀값은 쓰지 않는다.
  - 수집기 회차마다 14일 넘은 보관본을 지운다(로그 `보관본 지움(14일 지남): <폴더>`).
- **안전 확인** — worktree-cleanup 스킬 wtclean.py 와 같은 규칙(그 파일은 가져오지 않고 같은 규칙을 discard.py 에 둔다. 그 스킬 config.json 의 keep · link_roots · skip_dirs 등은 있으면 읽기만). 하나라도 걸리면 지우지 않고(보관본도 지움) `지우지 못함(<까닭>)`.
  - 주 체크아웃: `.git` 이 폴더 · 등록 저장소 경로 · worktree 목록의 첫 항목 · `.git` 이 `<공통 git 폴더>/worktrees/` 를 가리키지 않음.
  - 잠긴 작업 트리 · 얕은 경로(홈을 품음) · keep 목록.
  - 쓰는 프로세스: `lsof` cwd · 열린 파일, `ps` 명령줄, docker bind 마운트. lsof 가 실패하면 모름 = 지우지 않음.
  - 빌려 주는 링크: 다른 작업 트리 · 홈(깊이 3) 아래 심볼릭 링크가 이 안을 가리킴(node_modules 는 바로 아래 링크만).
  - 안에 다른 작업 트리 · 저장소: 등록 저장소의 작업 트리 · 채워진 서브모듈 · 추적 안 된 폴더 안의 `.git`.
  - 기본 가지: main · master · develop · dev · 저장소 기본 가지.
  - (버림만) 가지 이름이 change 이름과 다름 · 다른 change(종료 · 버림이 아닌 것)가 같은 작업 트리나 가지(열린 PR 가지 포함)를 씀.
- **흔적** `dropped.json` — `{key: {key, title, kind: drop|reject|sweep, at, reason(가림 · 300자), state: removed|kept|none|restored, text, backup, removed, card(지울 때의 카드), docs(문서 행)}}`.
  - 수집 바로 뒤에: 작업 트리가 사라져 수집에 안 나오는 change 는 이 카드로 「버림」에 30일(`cleanup.text` = `지움 · 보관본 14일`). 지우지 못한 change 는 단계를 「버림」으로 덮고 `지우지 못함(…)`.
  - 버린 뒤(10분 넘어) 다시 일한 change · 종료 · 스펙 반영 대기 · 되살린 것은 덮지 않는다.
- **끝난 작업 트리는 저장소마다 최근 5개만** — repos.json 맨 위나 저장소 항목의 `keep_done_worktrees`(기본 5).
  - 수집기 회차마다(받은 사건 처리 뒤 — 그 회차에 끝난 Accept 도 actions.json 으로 셈) 저장소마다 「종료」 change 의 작업 트리를 센다: **지금 가지가 종료 change 이름과 맞는 작업 트리**(`<이름>` · `…/<이름>`)와 **끝난 Accept 가 병합한 가지의 작업 트리**. 병합(PR `mergedAt`, 없으면 `updatedAt` · archive 날짜) 시각이 늦은 순으로 5개를 남기고 6번째부터 오래된 것을 지운다. 보드가 모르는 작업 트리는 대상이 아니다.
  - 커밋 안 한 변경 · 추적 안 된 파일 · 최근 바뀜이 있어도 지운다(보관본에 들어감). 원격 가지는 이름이 맞는 우리 change 가지일 때만 지운다.
  - 빼는 것(개수에도 안 셈): 다른(진행 중) change 가 쓰는 작업 트리 · 가지, 진행 중인 Accept 의 가지, `tools/restore-dropped.py` 로 되살린 경로(cleanup.json `pins`), 잠긴 작업 트리, keep 목록, 기본 가지.
  - **미룸**(지우지 않고 다음에 다시, 개수에서 빼지 않음 — 그다음 오래된 것을 대신 지우지 않는다): 쓰는 프로세스 · 빌려 주는 링크 · 안에 다른 작업 트리 · 저장소 · 주 체크아웃(그 밖의 안전 확인에 걸려도 미룸). 미룬 것만 남으면 5분마다 다시 본다(둘러보기에 몇 초 걸림). 3번 넘게 미뤄지면 수집기 로그에 `경고: 끝난 작업 트리 정리를 N번 미룸 — <경로> (<key> · <까닭>)` 한 줄(그 뒤 하루에 한 번쯤).
  - 지우면 수집기 로그 `끝난 작업 트리 정리: <경로> (<key>) · 지움(…) · 보관본 14일 · 보관본 <폴더>`, 그 「종료」 카드에 `cleanup.text` = `작업 트리 정리됨 · 보관본 14일`(30일). 문서 · 기록은 main 의 archive 폴더에 있으니 자세히 보기는 그대로.
- **도구**(보드 저장소 `tools/` — `--apply` · 되살리기는 수집기 회차 잠금을 잡고 한다)
  - `sweep-dropped.py` — 이미 「버림」인 change 가운데 작업 트리가 남은 것: `key · 작업 트리 · 크기 · 안전 확인 결과`(기본은 목록만). `--apply` 면 위와 같은 길(종류 `sweep`). `--done` 이면 끝난 작업 트리: 저장소마다 `끝난 작업 트리 N곳(남길 수 5) · 지울 것 N(크기) · 미룰 것 N(크기) · 뺀 것 N` 과 한 줄씩. `--done --apply` 는 회차와 같은 정리를 지금 한 번.
  - `restore-dropped.py <key|보관본 폴더>` — bundle 로 가지를 되살리고(없으면 `git branch <가지> <HEAD>`) `git worktree add` → 패치(`git apply --binary`) → 추적 안 된 파일(바깥을 가리키는 항목 · 이미 있는 파일은 풀지 않음). 원격 가지는 되살리지 않는다. 흔적은 `restored`, 그 경로는 끝난 작업 트리 정리에서 뺀다. `--list` 는 보관본 목록, `--dry-run` 은 할 일만.
- **대시보드**(「정보」 약속 판 1.8.1 이상 — 모르면 새 문구):
  - 「버림」 확인 창 · proposal 「거절」 확인 창에 빨간 경고 「이 change 의 작업 트리 · 로컬 가지 · 원격 가지를 지워요. PR 은 닫아요. 이 맥에 14일 동안 보관본이 남아요(그 뒤 자동으로 지움).」 · 보내기 단추 「버리고 지우기」.
  - 카드 · 자세히 보기에 `cleanup.text`(「지움 · 보관본 14일」 · 「작업 트리 정리됨 · 보관본 14일」 · 「지우지 못함(…)」).
  - 약속 판이 1.8.1 보다 낮은 시트(옛 수집기 — PR 만 닫음)에서는 예전 문구(「버림 보내기」 · 「거절 보내기」 · 「브랜치 · 작업 트리는 남아요」). 「정리」 칸이 없는 시트는 표시 없음.

## 마케팅 · 홍보(v1.9 · 2026-12-07 — Accept 반영이 끝난 뒤 홍보를 정한다)
Accept 가 병합하고 deploy.json 의 홈페이지 가지(튜토리얼 · 제품 페이지)까지 반영하면 change 는 「종료」다. 블로그 글 · 메인 카드 · 쇼츠 같은 홍보는 그 뒤에 PO 가 대시보드에서 정한다(옛 작업 보드의 「검수 후 마케팅」을 잇는다).

> **(선택 단계)** 홍보 항목(블로그 · 메인 카드 · 쇼츠 · 제품 페이지)은 원본 회사의 홈페이지 구성을 따른 것이다. 회사 사이트 · 블로그 · 쇼츠를 쓰지 않는 작업 공간이면 이 단추를 쓰지 않거나(「홍보 안 함」), 받은 홍보 요청에 「이 작업 공간은 홍보 단계를 쓰지 않음」으로 `qa.sh fail` 한다. 항목 이름은 약속 낱말이라 바꾸려면 수집기 `queues.MK_ITEMS` · `events` 와 대시보드를 함께 고친다.

- **줄을 보이는 change**: 단계 「종료」 · 약속 1.9 시트 · Accept 반영이 끝남(accept 처리 결과가 진행 중 · 멈춤 · 실패가 아니고, 반영 항목에 하는 중 · 실패가 없음 — accept 기록이 없는 종료(7일 지남 · 채팅으로 병합)는 끝난 것으로). 이미 정한 것이 있으면 반영과 상관없이 그 상태를 보인다.
- **받은 사건 `marketing`**(PO): key = change, 글 첫 줄 = 약속 낱말 `items=<blog,card,shorts,product 가운데 하나 이상> auto=on|off`(auto 가 없으면 켬), 그 아래 줄 = 강조할 점 · 대상 독자(선택 · 뜻은 읽지 않음 · 시트에는 가려서). 항목: `blog` 블로그 글(한 · 영) · `card` 메인 페이지 최근 소식 카드 · `shorts` 쇼츠 영상(세로) · `product` 제품 페이지 강조(이미 반영한 튜토리얼 · 제품 페이지 말고 추가로).
  - **auto 의 뜻**: `on` = 작업자가 다 만들고 확인한 뒤 홈페이지에 바로 올린다(홈페이지 반영 자동화). `off` = 다 만든 뒤 미리 보기 주소와 함께 승인 요청(`ask.py new --kind push --qa <Q-번호>`)으로 묻고, 승인 답(inbox answer, `qa` 칸)을 받은 뒤 올린다.
- **받은 사건 `marketing-skip`**(PO): key = change, 글 = 까닭(선택).
- **수집기가 보는 것**(차례): 역할(po) → change 가 이번 회차에 있는지 → 「종료」인지 → 반영이 끝났는지(actions.json 의 accept 상태가 있으면 `done` 이고 반영 항목이 모두 끝 · 건너뜀) → (marketing) 고른 것 → 그 change 에 이미 정한 것이 있는지(질문 큐의 마지막 마케팅 항목 — 못 함이면 다시 받는다).
- **상태 = 질문 큐 항목 하나**(새 탭 · 새 파일 없음 — 작업 트리가 지워져도 남는다): 분류 「마케팅」, 「change」 칸 = 그 change, 받은 곳 대시보드, 요청 = `홍보 · <key> — <제목>` · `- 할 것: …` · `- 홈페이지: …` · `- 강조할 점 · 대상 독자: …`.
  - 상태 전이: marketing → **접수**(요청됨) → `qa.py start` **답하는 중**(만드는 중) → (auto off) `ask.py new --qa` 로 승인 요청을 걸면 그 요청이 답 기다림인 동안 **미리 보기** → `qa.py answer --links "<올린 주소> …"` **답함**(홈페이지 반영됨 — 대시보드가 「관련」의 주소를 링크로) → (사람) 확인함. 실패는 `qa.py fail --result "까닭"` **못 함**(대시보드에서 다시 요청할 수 있음). marketing-skip → 그 자리에서 **안 함**(답 = 까닭).
  - 마케팅 항목은 확인함만 받는다(qa-followup · qa-reclass 는 `거절: 마케팅 항목은 확인함만 받음`, `qa.py to-change` 도 거절).
- **inbox**:
  - `{"at","kind":"marketing","key","status":"받음","result","qa":"Q-…","items":["blog","card"],"itemsKo":["블로그 글(한 · 영)",…],"text":"<강조할 점>","auto":true,"title","archivePath","pr":"<PR 주소>","by":"<표시 이름>","sentAt","row"}`
  - `{"at","kind":"marketing-skip","key","status":"안 함","result","qa","text":"<까닭>","by","sentAt"}`(할 일 없음 — 알림만)
- **오케스트레이터가 marketing 을 받으면**: `qa.sh start <Q>` → 고른 것을 회사 사이트 가지에 만든다(블로그 · 메인 카드 · 제품 페이지는 그 회사 사이트의 절차, 쇼츠는 `product-shorts-studio`) → auto 면 확인 뒤 올리고 `qa.sh answer <Q> --answer-file … --links "<주소> · 커밋 …"`, auto 가 아니면 `ask.sh new --kind push --qa <Q> --title "홍보 미리 보기 — …" --body-file …`(본문에 미리 보기 주소) → answer 승인이면 올리고 `ask.sh done <A>` · `qa.sh answer <Q>`, 거절 · 의견이면 고쳐 다시 묻거나 `qa.sh fail <Q>`. 못 하면 `qa.sh fail <Q> --result "까닭"`.
- **대시보드**
  - 보드 「종료」 카드: 정할 수 있는 사람(PO · 쓰기 권한)에게는 카드 아래 줄 「홍보할까요?」 + 「마케팅 · 홍보 진행」 · 「홍보 안 함」(카드는 단추라 그 안에 두지 않는다), 정한 뒤에는 카드 배지 「홍보 처리 중 · 홍보 요청됨 · 홍보 만드는 중 · 홍보 미리 보기 · 홈페이지 반영됨 · 홍보 안 함 · 홍보 못 함」(못 함이면 줄이 다시 나온다), 정할 수 없는 사람에게는 「홍보 정하기 전」. 목록 보기 카드에도 같은 배지.
  - 자세히 보기 「마케팅 · 홍보」: 상태 줄 · 질문 번호(누르면 질문 칸) · 요청 글 · (미리 보기) 걸린 승인 요청 번호(같은 서랍 위 「승인 요청」 카드에서 답함) · (반영됨 · 못 함 · 안 함) 작업자 답 · 까닭 · 링크 · 단추나 닫힌 까닭(미리 보기 · 반영 중 · 쓰기 권한 · PO 아님) · 받지 않은 사건의 까닭.
  - 「진행」 확인 창: 할 것 고르기(블로그 · 메인 카드 기본 켬, 쇼츠 · 제품 페이지 강조 기본 끔 — 하나도 없으면 보내기 닫힘) · 「다 되면 홈페이지에 바로 올리기」(기본 켬 — 끄면 승인 요청으로 묻는다는 설명) · 강조할 점 · 대상 독자(선택). 「홍보 안 함」 확인 창: 까닭(선택).
  - 질문 칸: 분류 「마케팅」은 다른 색 배지, 「홍보할 change」 링크, 단추는 「확인함」만. 안 함 · 못 함은 「끝난 것」에.
  - 약속 판이 1.9 보다 낮으면(옛 수집기) 줄 · 배지 · 칸을 모두 숨긴다. 미리 보기판에는 보내는 단추가 없다.

## 대시보드
- 새 정적 파일(dashboard/). 옛 작업 보드 대시보드의 화면 · 말투 · 보드 · 목록 보기 · 자세히 보기 모양을 이어받되 파일은 새로.
- 로그인: Google Identity Services(회사 도메인 — 빌드 인자 `--domain`, 비면 제한 없음), 보는 사람 권한으로 Sheets API 읽기. 클라이언트 ID 는 빌드 인자.
- 읽는 것: 「변경」 · 「문서」 · 「정보」 · 「받은 사건」. 자세히 보기에서 문서를 마크다운으로 그리고 Mermaid 그림을 그린다. 영상은 썸네일.
- (v1.3) 「새 요청」(머리의 단추 → 서랍): 저장소(「정보」 등록 저장소, 없으면 「변경」에 보이는 저장소) · 요청 글 · 「스펙 · 설계를 먼저 검토하고 구현」 체크(기본 끔) · 첨부(서랍이 열려 있는 동안 어디에 끌어다 놓기 · 파일 고르기 · 링크 붙여 넣기). 보내기 = 「받은 사건」에 propose 한 줄(A~E). 시트 쓰기 권한은 누를 때 묻는다(기존 단추와 같음, 「소유자만」).
  - 파일은 보내는 사람의 구글 드라이브에 올린다: 범위 `drive.file`(이 앱이 만든 파일만)을 누를 때 함께 묻고(쓰기 권한과 한 번의 동의), 내 드라이브의 「change 보드 첨부」 폴더(없으면 만듦)에 이어 올리기(resumable)로 올린 뒤 파일마다 `{type: domain, role: reader, domain: <회사 도메인>, allowFileDiscovery: false}` 권한을 준다(회사 계정이면 주소로 열 수 있고 찾기에는 안 나옴). 첨부 줄의 주소는 `https://drive.google.com/file/d/<ID>/view`. 드라이브가 막히면(API 꺼짐 · 허락 안 함 · 팝업 막힘) 까닭을 그대로 보이고, 파일 없이(링크를 붙여) 보낼 수 있다 — 글 보내기는 막지 않는다.
- (v1.4) 「새 요청」 서랍 보충:
  - 저장소: 맨 위 「알아서 정하기 — 작업자가 내용을 보고 정해요」가 기본(key `auto`), 등록 저장소는 그대로 고를 수 있다. 보낸 뒤에는 다시 「알아서 정하기」로.
  - 음성: 「녹음」 → 「멈추기」 → 들어 보기(`<audio>`) · 「다시 녹음」(새 녹음을 멈출 때까지 앞 녹음을 둠) · 「지우기」, 지난 시간 표시. `getUserMedia({audio})` 와 `MediaRecorder` — 형식은 `audio/webm;codecs=opus` 먼저, 안 되면 `audio/mp4`(Safari · iOS, 파일은 `.m4a`), 그다음 `audio/webm` · `audio/ogg`. 파일 이름 `음성 요청 YYYY-MM-DD HH-MM.<webm|m4a|ogg>`(녹음을 시작한 때). 길이는 10분까지 — 9분부터 남은 시간을 알리고 10분에 스스로 멈춘다. 마이크 권한을 막았으면(NotAllowedError) · 마이크가 없으면(NotFoundError) · 다른 앱이 쓰면(NotReadableError) · 브라우저가 녹음을 못 하면 까닭과 할 일을 그대로 보인다. 녹음 중에 서랍을 닫으면 멈추고 녹음은 둔다. 보내지 않은 녹음이 있으면 창을 닫을 때 묻는다.
  - 보내기: 글 · 음성 · 파일 · 링크 가운데 하나만 있어도 열린다 — 넷 다 비었거나 녹음 중이면 닫힌다(까닭을 보임). 음성은 파일 첨부와 같은 길로 드라이브에 올린다(`drive.file` · 「change 보드 첨부」 · 회사 읽기 · 찾기 안 됨). 음성을 못 올리면 까닭을 그대로 보이고(「드라이브에 올리지 못했어요 — …」) 녹음을 그대로 둔다 — 다시 보내면 다시 올린다. 음성 · 파일을 빼고 보낼 수 있는 단추는 남는 것(글 · 링크 · 올라간 파일)이 있을 때만 — 올리지 못한 음성만 있는 요청은 보내지 않는다.
- (v1.3) 「접수 대기」: 위 「새 요청」 끝의 규칙으로 「받은 사건」에서 만든 카드 줄(보드 · 목록 보기 위). (v1.3) 「계획 검토」 단계 열. (v1.4) 음성 첨부는 「🎙 <분:초>」 배지(드라이브 파일로 가는 링크 — 페이지 안에서 재생하지 않음), 글 없이 음성만 보낸 요청은 「(음성으로 보낸 요청 — 글 없음)」, `auto` 줄은 위 「저장소 미정」의 표시, `change 만듦 — …` 줄은 「change 만듦」(여럿이면 「change 만듦 N개」)과 key 들.
- (v1.3) 역할: 「역할」 탭을 값 그대로(`UNFORMATTED_VALUE`) 읽어 로그인한 사람의 역할을 안다(탭이 비었거나 못 읽으면 시트에 쓸 수 있는 사람 = 모든 역할, owners.json 검사와 같은 뜻). 카드 · 자세히 보기에 문서 승인 표시(`proposal ✓ PO · spec ○ 비즈니스 · design ○ 아키텍트` — 승인은 누가 · 언제, 받은 사건에서 처리 중인 approve 는 「처리 중」). 문서마다 「승인」 단추는 그 문서의 역할이 있는 사람에게만(확인 창 뒤 approve 한 줄). Accept · 보류 · 버림은 po 에게만 — 아니면 단추를 닫고 「PO 만」 까닭을 보인다. (v1.3 보충) Accept 단추는 「검수 대기」에서만 열린다 — 다른 단계면 닫고 짧은 까닭(예 「아직 작업 중이에요 — 작업자가 검수 요청을 하면 …」 · 「계획 검토 중이에요 — 문서는 위 「문서 승인」에서 …」). 문서마다 「승인」은 단계와 상관없이(종료 · 버림 빼고) 그 문서가 있으면 열려 있다 — 이른 단계에서 「proposal 을 받아들임」은 Accept 가 아니라 proposal 승인. 「새 요청」 · 피드백은 역할이 있는 누구나. 계획 검토가 아닌 검수 대기 카드에 빠진 승인은 「spec · design 승인 전」처럼(막지 않음).
- (v1.5) 문서 검토 · 거절(위 「문서 검토 · 거절」):
  - 보드 열은 열 개(흐름 순서 접수 → proposal 검토 → spec 검토 → design 검토 → 구현 중 → 검수 대기 → 병합 실패 → 스펙 반영 대기 → 종료 → 버림). 넓은 화면에서도 다 들어가지 않으면 보드만 가로로 스크롤한다(빈 열은 좁게, 끝난 열은 조금 좁게). 휴대폰에서는 각 열을 화면 폭으로 표시하고 가로로 스크롤한다. 페이지 자체는 옆으로 넘치지 않는다.
  - 요약 칸: 「열린 change」(종료 · 버림 뺀 수 — 아래 줄 「구현 중 N · 종료 N · 버림 N」) · **「승인 기다림」**(접수 + 세 검토 단계 — 아래 줄 「접수 N · proposal N · spec N · design N」, 누르면 그 단계들의 목록) · 「검수 대기」 · 「병합 실패」 · 「미커밋 있음」 · 「오늘 바뀐 것」.
  - 승인 줄은 차례를 화살표로 — `proposal ✓ PO → spec ✕ 비즈니스 → design ○ 아키텍트`(✓ 승인 · … 처리 중 · ✕ 거절됨 · ○ 아직). 차례가 아닌 문서는 「locked」(풍선 도움말 「차례가 아님(<앞 문서> 승인 뒤)」). (v1.7) 「later」(풍선 도움말 「승인 전 — 승인하면 앞 문서 … 도 함께 승인돼요」).
  - 「문서 승인」: 문서마다 「승인」 · 「거절」 단추(그 문서의 역할이 있는 사람에게만). **차례인 문서만** 열리고, 차례가 아닌 문서는 두 단추를 닫고 「차례가 아니에요 — <앞 문서> 승인 뒤에 열려요」를 보인다((v1.7) 승인은 아래 「누적 승인」 — 뒤 문서 「승인」도 열림, 거절만 차례). 이미 승인된 문서 · 끝난 change(종료 · 버림)는 단추가 없다.
  - 거절 창: 제목 「<문서> 거절 — 버림 | 작업자에게 되돌림」, 까닭 칸(「까닭(꼭 적어 주세요 — 작업자에게 그대로 전해져요)」) — 비었거나 빈칸뿐이면 「거절 보내기」를 닫고 「까닭을 적어야 보낼 수 있어요.」. proposal 거절은 빨간 경고 「버림으로 가요(PR 닫기) — [PR #N 을 닫고 ]이 change 는 「버림」 열로 가요. 브랜치 · 작업 트리는 남아요.」와 빨간 보내기 단추. (v1.8.1) 약속 판이 1.8.1 이상이면 경고는 「버림으로 가요 — 이 change 의 작업 트리 · 로컬 가지 · 원격 가지를 지워요. PR 은 닫아요. 이 맥에 14일 동안 보관본이 남아요(그 뒤 자동으로 지움).」, 단추는 「버리고 지우기」(아래 「버림 · 끝난 작업 트리 지우기」). 보내기 = 「받은 사건」에 `reject` 한 줄(글 `doc=<문서>` · 줄바꿈 · 까닭).
  - 거절된 문서: 「문서 승인」의 그 줄에 「거절됨 · 까닭: 「…」 · 누가 · 언제 — 작업자가 고치는 중」(고쳤으면 「— 고침 <때>, 다시 승인 기다림」). 다시 승인 · 거절할 수 있다. 카드에는 「<문서> 거절됨 — 고치는 중」(고쳤으면 「고침, 다시 승인 기다림」) 표시, proposal 거절로 버린 카드에는 「proposal 거절됨 · <까닭 앞부분>」.
  - 승인 기록 없이 「구현 중」 이후에 있는 change(이주 — 약속 v1.5 전에 만든 change)의 카드에는 「proposal 승인 전」(막지 않음). 문서 검토 단계 카드에는 표시하지 않는다(열 이름으로 알 수 있음).
  - Accept 의 닫힌 까닭에 단계를 그대로 쓴다: 「아직 접수 단계예요 — …」 · 「<단계> 중이에요 — 문서는 위 「문서 승인」에서 문서를 승인하고, …」((v1.8) 누적 승인 뒤로 「차례대로」를 뺌) · 「아직 구현 중이에요 — …」 · 「<문서> 이(가) 거절돼 작업자가 고치는 중이에요 — …」.
  - 「정보」 약속 판이 1.5 보다 낮으면(옛 수집기) 거절 단추를 닫고 「거절은 수집기가 약속 v1.5 가 된 뒤에 보낼 수 있어요(지금 시트의 약속 판 <판>).」. 옛 단계 이름은 위 「호환」대로 읽는다.
- (v1.6) 운영 반영(위 「운영 반영」):
  - 카드: 나갈 것이 있으면 「운영 반영 N」(풍선 도움말에 항목 — `운영 SQL 078_x.sql · k8s PR owner/repo#16 · 홈페이지 publish/1207 · 배포 확인 <워크플로>`), deploy.json 꼴이 틀리면 빨간 「반영 꼴 틀림」. 끝난 열(종료 · 버림) 카드에는 없다.
  - 자세히 보기 「Accept 하면 운영에 나가는 것」(검수 대기이거나 나갈 것이 있을 때): 차례대로 항목마다 종류 · 대상(전체 경로) · 「병합 전 | 병합 뒤」 · 상태(할 일 · 하는 중 · 끝 · 건너뜀 · 실패) · 메모. 머리 한 줄은 Accept 전 「Accept 가 곧 운영 반영 승인이에요 — …」, 진행 중 「수집기가 걸음마다 고쳐 써요(1분마다) …」, 실패 「멈췄어요 — <항목> 에서 실패했어요. 병합 전이라 코드는 병합하지 않았어요. 고친 뒤 다시 Accept 하면 이미 적용한 운영 SQL 은 건너뛰어요.」 · 「… 코드는 이미 병합됐어요 — 남은 항목은 손으로 마무리해야 해요.」, 끝 「모두 반영됐어요.」. 나갈 것이 없는 검수 대기 change 는 「운영에 따로 나가는 것은 없어요 — Accept 하면 병합 · archive 만 해요 …」.
  - Accept 단추 아래 글 「검수 통과 → 병합 · 운영 반영 N가지」, 확인 창 제목 「Accept — 검수 통과 · 운영 반영」 · 빨간 경고 「Accept 하면 운영에 나가요 — (병합 전) 운영 SQL 078_x.sql · k8s PR … · 홈페이지 … · 배포 확인 …. 따로 묻지 않아요.」 · 보내기 단추 「Accept · 운영 반영 보내기」. 보내는 줄은 예전과 같다(`accept` · `head=<sha>`).
  - deploy.json 꼴이 틀리면 Accept 를 닫고 까닭 「deploy.json 꼴이 틀려요(<까닭>) — 작업자가 고치면 열려요」(수집기도 병합 전에 `실패: deploy.json — …` 로 멈춘다).
  - 「반영」 칸이 없는 옛 시트(약속 1.5 이하)는 나갈 것이 없는 것으로 읽는다.
- (v1.7) 누적 승인(위 「누적 승인」):
  - 「정보」 약속 판이 1.7 이상이면(모르면 수집기에 맡김) 차례가 아닌 뒤 문서는 「later」 — 「승인」 단추는 **내가 그 문서와 앞의 미승인 문서 역할을 모두 가지면** 열리고, 단추 옆(상태 칸)에 「앞 문서 proposal · spec 도 함께 승인돼요」(단추 풍선 도움말도 같은 글). 「거절」은 닫는다(「거절은 차례인 문서만 — <차례 문서> 승인 뒤에 열려요」).
  - 닫는 까닭(상태 칸 · 풍선 도움말): 앞 문서의 역할이 없음 「앞 문서 proposal(PO) · spec(비즈니스) 승인이 먼저 — 그 역할이 없어요」 · 앞 문서가 없음 「앞 문서 spec 이 아직 없어요 — 작업자가 쓰면 열려요」 · 앞 문서를 처리 중(보낸 승인 · 거절) 「앞 문서 spec 처리를 기다려요 — 수집기가 1분 안에」. 그 문서 자신의 역할이 없으면 예전대로 「<역할> 만」과 「승인 전 — 지금 차례는 <차례 문서>」.
  - 확인 창: 제목 「design 승인 — 아키텍트 · 앞 문서 proposal · spec 함께」, 본문 「앞 문서 proposal(PO) · spec(비즈니스) 도 함께 승인돼요 — 수집기가 record.md 「## 승인」에 문서마다 같은 이름 · 시각으로 한 줄씩 남겨요 …」. 보내는 줄은 `approve` · `doc=<그 문서>` 하나. 보낸 뒤 알림 「「승인 — design · 앞 문서 proposal · spec 함께」 보냈어요 — …」.
  - 처리 중: 아직 처리되지 않은 approve 가 있으면 그 문서와 그 앞의 미승인 문서 모두 「처리 중 — 수집기가 1분 안에 적어요」(카드 승인 줄은 `…`).
  - 머리 글: 「… 차례예요. 뒤 문서를 승인하면 아직 승인 안 된 앞 문서도 함께 승인돼요(그 역할이 다 있을 때). … 거절해요(차례인 문서만) …」.
  - 호환: 약속 판이 1.7 보다 낮은 시트(v1.5 · v1.6 수집기 — 차례가 아닌 approve 를 `거절: 아직 차례가 아님` 으로 닫음)에서는 v1.5 그대로 차례인 문서만 열고 뒤 문서는 「locked」 · 「차례가 아니에요 — <앞 문서> 승인 뒤에 열려요」, 뒤 문서 approve 가 처리 중이어도 앞 문서를 처리 중으로 보이지 않는다. 그래서 배포 차례는 상관없다(대시보드가 먼저면 시트가 1.7 이 될 때까지 예전처럼, 수집기가 먼저면 옛 대시보드는 차례인 문서만 보냄).
