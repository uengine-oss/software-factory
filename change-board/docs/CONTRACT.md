# 수집기 ↔ 시트 ↔ 대시보드 약속(v1.47)

> 이 문서는 원본 보드의 약속을 템플릿용으로 옮긴 것이다(회사 · 저장소 이름은 지어낸 예). 원본과 다시 맞추는 법은
> `docs/maintainers/sync-from-source.md`. 판 표시 (v1.1) ~ (v1.47) 와 날짜는 그 규칙이 생긴 차례를 보이려고 남겼다.
> 구글을 연결하지 않으면 시트에 쓰고 읽는 부분만 빠진다. 단계 · 사건 · 처리 결과는 같고, 화면은 「이 컴퓨터의 대시보드」가 수집기 자료를 바로 읽는다.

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
| 검수 대기 | 열린 PR(초안 아님), 또는 (v1.3) PR 없는 change 의 record.md 에 검수 요청 줄 — 아래 「검수 요청」. **Accept 는 이 단계에서만 받는다**. (2026-12-30) 여기서 피드백을 받으면 다시 검수를 요청할 때까지 「구현 중」 — 아래 「검수 대기에서 받은 피드백」 |
| 병합 실패 | 열린 PR 이 충돌(mergeable=CONFLICTING) 또는 필수 CI 실패. (2026-12-18) 기준 가지(main)에서도 같은 이름으로 실패하는 검사(원래 깨진 검사)만 실패면 CI 실패로 치지 않는다 — 아래 「원래 깨진 검사」 |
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
- (2026-12-18) 원래 깨진 검사: CI 가 FAILURE 인 열린 PR 은 실패한 검사를 기준 가지(PR 의 base, 보통 main)의 최근 커밋 결과와 견준다. 실패한 검사가 **모두** 기준 가지에서도 같은 이름으로 실패하면(이 PR 탓이 아님) 그 검사를 빼고 본 상태(SUCCESS · PENDING)를 CI 로 쓴다 — 보드 단계와 accept 가 같은 기준.
  - 검사 이름 = (워크플로 이름, 검사 이름) — 다른 워크플로의 같은 job 이름은 다른 검사. StatusContext 는 context.
  - 기준 가지 쪽 결과 = 그 검사의 결과가 난 가장 새 커밋(최근 `CI_BASE_LOOKBACK` = 10개 안)의 것. 진행 중 · 취소 · 조치 필요 · 낡음은 결과로 치지 않고 더 옛 커밋을 본다. 실패 = FAILURE · TIMED_OUT · STARTUP_FAILURE(StatusContext 는 FAILURE · ERROR).
  - PR 에서만 새로 실패한 검사가 하나라도 있으면(일부만 겹쳐도) · 필수 검사(isRequired — GitHub 이 병합을 받지 않음)가 실패하면 · 기준 가지 쪽을 모르면(읽기 실패 · 그 검사 기록 없음 · 검사가 100개 넘음) 지금처럼 FAILURE.
  - 읽기: 목록을 새로 읽는 회차(5분)에 CI 실패 PR 이 있을 때만 질의 하나(`# cb:cifail` — 기준 가지 최근 커밋들의 검사 + PR head 커밋의 검사). accept 는 걸음마다 CI 가 FAILURE 일 때 같은 질의.
  - 스냅숏 `pr.ciSkipped`(뺀 검사 이름) · `pr.ciBase`(기준 가지) · 시트 「CI」 칸 `SUCCESS · main 에서도 깨진 검사 2개 건너뜀`(대시보드는 ` · ` 앞 낱말로 상태를 읽고 뒤는 알림 글로 보인다 — 뒤 글에 실패 · FAIL 낱말을 넣지 않는다).
- (v1.3) 위 순서로 「작업 중」 · 「검수 대기」가 나온 change 가운데, 문서를 읽는 곳(작업 트리 > PR 브랜치 > main)의 proposal.md 에 계획 검토 표시 줄이 있고 record.md 「## 승인」 절에 proposal · spec · design 승인이 다 있지 않은 것은 「계획 검토」. 병합 실패 · 스펙 반영 대기 · 종료 · 버림은 그대로. (v1.5) 「계획 검토」는 세 단계로 나뉜다 — 아래 v1.5 차례 3.
- (v1.5) 위 1~6 으로 단계를 낸 뒤 차례대로 덧씌운다(`collector/changeboard/core.py` `decide_stage`):
  1. 「종료」 · 「스펙 반영 대기」는 그대로(끝난 일 — 거절 뒤 되살려 병합한 경우도).
  2. proposal 이 거절됐으면(record.md 「## 승인」의 proposal 거절 줄이 있고 그 뒤 proposal 승인이 없음) 「버림」 — 거절한 때부터 30일 보임. 열린 PR 이 아직 닫히기 전이어도.
  3. 「버림」(닫힌 PR) · 「병합 실패」는 그대로.
  4. 계획 검토 change 가 세 승인을 다 받지 못했으면 **승인 안 된 첫 문서**(proposal → spec → design)의 검토 단계 — proposal 이면 proposal 이 요청뿐일 때 「접수」, 썼으면 「proposal 검토」. 열린 PR · 검수 요청 줄 · 구현 흔적이 있어도(v1.3 「계획 검토」와 같은 뜻). 차례를 어겨 들어온 옛 승인 줄(예: proposal 없이 design 만)이 있어도 앞 문서부터.
  5. 계획 검토가 아닌 change 가 1~6 에서 「구현 중」이고 proposal 승인이 없고 **구현 흔적도 없으면** 「접수」(요청뿐) · 「proposal 검토」(proposal 을 씀). 흔적이 있으면 「구현 중」 그대로(이주 — 아래 「문서 검토 · 거절」).
  6. spec · design 거절이 걸려 있고(그 문서가 다시 승인되기 전) 1~6 의 단계가 「검수 대기」면 「구현 중」 — 거절을 남겨 둔 채 Accept 가 눌리지 않게. 다시 승인되면 풀린다.
  7. (2026-12-30) 검수 대기에서 받은 피드백이 걸려 있고 여기까지의 단계가 「검수 대기」 · 「병합 실패」면 「구현 중」. 다시 검수를 요청하면 풀린다(`collector/changeboard/returns.py` `apply` — 아래 「검수 대기에서 받은 피드백」).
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
    "where": {"worktree": "/Users/…/notes-app-open-doc-request-is-task", "branch": "feat/…", "dirty": 0, "dirtyAll": 0, "ahead": 0, "lastCommit": {"at": "…", "subject": "…"}},   // (v1.27) lastCommit = 기준 가지에 없는 마지막 커밋(없으면 칸 없음)
    "pr": {"number": 222, "url": "…", "state": "OPEN|MERGED|CLOSED", "draft": false, "mergeable": "MERGEABLE", "ci": "SUCCESS|FAILURE|PENDING|null", "mergedAt": null, "head": "PR 마지막 커밋 sha(v1.2)", "ciSkipped": ["(2026-12-18) 원래 깨진 검사를 뺐을 때만 — 그 검사 이름"], "ciBase": "main"},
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
    "cleanup": {"state": "removed", "text": "지움 · 보관본 14일", "at": "…", "backup": "<상태 폴더>/discarded/notes-x-20261207-101500", "removed": ["작업 트리", "가지", "원격 가지"], "why": null},
    "type": "결함 수정", "typeFrom": "시트|proposal|types.json", "requester": "채팅", "rework": 1,
    "waits": [{"id": "W-1226-01", "mode": "wait|notify", "on": "notes/앞-change", "until": "design|merge", "at": "…", "why": "까닭", "stuck": "dropped|gone|null"}],
    "waitedBy": ["notes/기다리는-change"]
  }],
  "stats": [{"key": "notes/x", "repo": "…", "repoShort": "notes", "title": "…", "stage": "종료", "type": "결함 수정", "typeFrom": "proposal",
             "requester": "민서", "via": "대시보드|채팅|그 밖", "follows": null, "createdAt": "…", "firstResultAt": "…", "endedAt": "…",
             "followsKind": "same-problem|same-request|related|null", "followsWhy": "…", "followsFrom": "proposal|judge|orchestrator|scout|null",
             "root": "(v1.15 — 같은 이슈로 뒤에 온 change 만) 뿌리 key", "chain": ["부모 key", "…", "뿌리 key"],
             "issue": {"members": ["뒤에 온 key"], "rework": 3, "kinds": {"same-problem": 1}, "open": ["…"], "recur": ["…"], "hard": ["끝나지 않은 change 있음"], "lastAt": "…"},
             "related": {"key": "…", "why": "…", "from": "judge"},
             "rounds": [{"at": "…", "kind": "검수 중|Accept 뒤|후속 change", "by": ["민서"], "ref": null,
                         "same": "(v1.15 후속 change) same-problem|same-request", "why": "까닭", "via": "거쳐 온 key", "root": "(→ 뿌리 줄만) 뿌리 key"}],
             "acts": [{"role": "등록|PO|비즈니스|아키텍트|피드백", "name": "민서", "act": "요청|proposal 승인|spec 승인|design 승인|… 거절|Accept|버림|마케팅|홍보 안 함|연구|피드백|이슈", "at": "…"}],
             "approvals": [{"role": "PO", "name": "하윤", "at": "…", "what": "Accept"}], "rejects": [{"role": "비즈니스", "name": "민서", "at": "…", "caught": true}],
             "video": {"now": 2, "old": 1, "req": null, "marketing": "안 함", "files": "지움|남김|null"}}],
  "reviewers": [{"name": "하윤", "role": "PO|비즈니스|아키텍트", "approvals": 14, "escaped": 2, "caught": 3, "watching": 6, "held": 0.857, "catchRate": 0.6,
                 "score": 0.6, "last": "…", "unknown": false}],
  "asks": [{"번호": "A-1207-01", "올린 때": "…", "…": "「승인 요청」 탭의 칸 이름 → 값"}],
  "qa": [{"번호": "Q-1207-01", "받은 때": "…", "…": "「질문」 탭의 칸 이름 → 값"}],
  "scout": [{"번호": "R-1209-01", "찾은 때": "…", "…": "(v1.14) 「조사」 탭의 칸 이름 → 값"}],
  "requests": [{"번호": "V-1219-04", "받은 때": "…", "받은 곳": "음성 · V-1219-04", "…": "(v1.20) 「요청」 탭의 칸 이름 → 값"}],
  "throughput": {"tz": "+09:00", "weekStart": "월", "days": 14, "weeks": 8, "today": "2026-12-19",
                 "since": {"board": "보드가 사건을 받기 시작한 때(ISO)", "history": "단계 기록이 시작된 때(ISO)"},
                 "periods": [{"unit": "일|주", "label": "12-19(토)|12-14 ~ 12-20", "from": "2026-12-19", "to": "2026-12-19",
                              "cover": "|일부|비었음|재검수 모름|재검수 일부", "coverText": "「처리 현황」 「기록」 칸 글",
                              "counts": {"구현 끝": 20, "재검수": 9, "검수": 10, "버림": 2, "홍보 게시": 0, "홍보 안 함": 10},
                              "types": {"기능 추가": 2, "개선": 2, "결함 수정": 5, "운영": 1, "문서 · 영상": 0, "조사": 0, "유형 없음": 0}, "n": 51}],
                 "events": [{"at": "…", "day": "2026-12-19", "week": "2026-12-14", "kind": "구현 끝|재검수|검수|버림|홍보 게시|홍보 안 함",
                             "key": "notes/x", "repoShort": "notes", "type": "결함 수정|null"}]}
}
```
- (v1.35) `preflight` = 구현 전 확인(없으면 `null`), 맨 바깥 `constitutions` = 「컨스티튜션」 탭의 줄마다 칸 이름 → 값 — 아래 「스펙 양식 · 구현 전 확인 · 컨스티튜션」.
- (v1.36) `prior` = 기존 설계(없으면 `null`) — 아래 「기존 설계」.
- (v1.38) `impactLevel` = 영향 수준(끝났고 적은 수준도 보고서도 없으면 `null`) — 아래 「영향 수준」.
- (v1.39) `prompts` = 프롬프트(없으면 `null`) — 아래 「프롬프트」.
- (2026-12-30 · 약속 판은 그대로) `results` = 검수 결과물 — 아래 「검수 결과물」. 없는 스냅숏은 「모름」이다(「결과물 없음」이 아니다).
- (2026-12-30 · 약속 판은 그대로) `news` = 저널에 실을 소식 `{"items":[{"at","kind":"사진|결과물|단계","ref"|"stage","group"?,"name"?}]}` 새것부터, 닫힌 저장소는 `{"private":true,"items":[]}`, 읽지 못했으면 `null` — 아래 「저널」.
- (v1.32) 맨 바깥 `values` = 「가치」 탭의 줄마다 칸 이름 → 값(보드에서 빠진 change 포함) — 아래 「비즈니스 가치」.
- (v1.30) `waits` = 이 change 의 열린 기다림 · 영향 알림(없으면 `[]`), `waitedBy` = 이 change 를 기다리는(`mode` 가 `wait` 인 것만) key 들 — 아래 「기다림」.
- (v1.1) `where.dirty` = 그 change 폴더 안 미커밋 파일 수, `where.dirtyAll` = 그 작업 트리 전체 미커밋 항목 수(`git status --porcelain` 줄 수), `where.ahead` = 어느 원격에도 없는 커밋 수(원격 없는 저장소는 `main..HEAD`). 작업 트리가 없으면 `worktree` · `dirty` · `dirtyAll` · `ahead` 는 null, `branch` 는 PR 브랜치.
- (v1.1) `sources` = 그 change 를 찾은 곳(작업 트리 · PR 브랜치 · main). 문서 내용은 이 순서의 첫 곳에서 읽는다.
- (v1.1) `createdAt` = proposal 「받은 때: YYYY-MM-DD HH:MM」 → `.openspec.yaml` `created`(날짜만) → PR 만든 때 순. 시각은 모두 `+09:00` 이 붙은 ISO 8601(날짜만 아는 것은 `YYYY-MM-DD`).
- (v1.1) `title` = proposal 첫 `# 제목` → (없으면) 그 change 의 PR 제목 → 「## Why」 첫 문장(80자까지) → change 이름. 표준 OpenSpec proposal 은 `# 제목` 없이 `## Why` 로 시작하는 일이 많다.
  (v1.2) PR 제목은 그 PR 이 이 change 하나만 가질 때만 쓴다 — PR diff 가 change 여럿을 건드리거나, 같은 저장소에서 같은 PR 제목을 쓰게 될 change 가 둘 이상이면(예: 여럿을 한꺼번에 archive 한 PR) 「## Why」 첫 문장(없으면 이름).
- (v1.2) `archivePath` = 「종료」 change 의 main archive 폴더(`openspec/changes/archive/<날짜>-<이름>`, main 에서 못 찾으면 병합된 PR 이 옮긴 폴더), 그 밖은 null.
- (2026-12-30) `returned` = 검수 대기에서 받은 피드백으로 「구현 중」이 된 change 면 `{"at": 걸린 피드백 가운데 가장 늦은 것을 보낸 때, "from": 되돌리기 전 단계}`, 아니면 null. `reviewRequest` = record.md 검수 요청 줄의 값(없으면 null).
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
- (v1.8) `asks` · `qa` = 「승인 요청」 · 「질문」 탭과 같은 줄(같은 순서)을 칸 이름 → 값으로(미리 보기용) — 아래 「승인 요청」 · 「질문」. (v1.14) `scout` = 「조사」 탭과 같은 줄 — 아래 「조사」. (v1.16) 그 줄에 「심각도」 · 「위반」이 더해진다 — 아래 「아키텍처 점검」. (v1.20) `requests` = 「요청」 탭과 같은 줄 — 아래 「요청 장부」.
- (v1.8.1) `cleanup` = 작업 트리 정리 표시(없으면 null) — 아래 「버림 · 끝난 작업 트리 지우기」. `state` = `removed`(버려서 지움) · `kept`(버렸지만 아직 지우지 못함 — `text` 가 `정리 남음(<까닭>)`, 2026-12-19 전 수집기는 `지우지 못함(<까닭>)` · 단계는 「버림」 · 회차마다 다시 지워 봄) · `pruned`(끝난 작업 트리를 정리함), `text` = 카드 · 「정리」 칸에 그대로 보이는 글(`지움 · 보관본 14일` · `작업 트리 정리됨 · 보관본 14일` · 보관본이 14일 지나 지워졌으면 `… · 보관본 지남`), `backup` = 보관본 폴더, `removed` = 지운 것(`작업 트리` · `가지` · `원격 가지`). 작업 트리가 사라져 수집에 안 나오는 버린 change 는 흔적으로 만든 카드다(`sources` = `["dropped"]`, `where.worktree` null, 문서 행은 지울 때 읽어 둔 것).
- (v1.13) `type` · `typeFrom` · `requester` · `rework` · 스냅숏 맨 위 `stats` · `reviewers` — 아래 「사람 · 유형 · 재작업 · 영상 통계」. `stats` 는 보드에서 빠진 change 도(365일) 담는다.
- (v1.26) `progress` = 작업 진행(구현 에이전트의 도구 호출을 훅이 남긴 기록의 요약 — 없으면 null) — 아래 「작업 진행」.
- (v1.21) `throughput` = 일별(최근 14일) · 주별(최근 8주) 처리 현황 — 아래 「처리 현황」. `counts.재검수` 는 단계 기록 전 기간이면 null(모름). `events` 는 창 안의 사건(대시보드가 거를 때 다시 센다).
- (v1.15) `stats[]` 의 `followsKind` · `followsWhy` · `followsFrom` · `root` · `chain` · `issue` · `related` 와 `rounds[]` 의 `same` · `why` · `via` · `root` — 아래 「같은 이슈」. `rework`(change) = 세는 회차 수(`root` 가 붙은 「→ 뿌리」 줄은 빼고).
- (v1.6) `deploy` = Accept 하면 운영에 나가는 것(아래 「운영 반영」) — `{"items": [항목…], "error": null}` · deploy.json 꼴이 틀리면 `{"items": [], "error": "까닭"}` · 나갈 것이 없으면 null. 항목 = `{"kind": "sql|homepage|dashboard|k8s|check", "target", "phase": "pre|post", "state": "todo|run|done|skip|fail", "note"}`(운영 SQL 에 확인 질의가 있으면 `"verify"`). Accept 가 진행 중이거나 끝난(7일) change 는 그 action 이 고정한 목록과 걸음마다의 상태 · 메모, 그 밖은 지금 deploy.json 에서 만든 「할 일」 목록. (v1.6) `action.step` 에 `pre`(병합 전 반영) · `post`(병합 뒤 반영)가 더해진다.

## 새 구글 시트(「change 보드」 — 옛 「작업 요청 · 진행」 시트와 다른 새 파일)
- 탭 「변경」: 한 행 = change 하나. 칸(순서 고정): key · 저장소 · 이름 · 제목 · 단계 · 만든 때 · 바뀐 때 · 작업 트리 · 브랜치 · 미커밋 · 안 올린 커밋 · PR · PR 상태 · CI · 문서(proposal/design/specs/tasks/record 요약 글) · 진행(tasks) · 영상(ID 들, 줄바꿈) · 요청(앞 2000자) · (v1.1 뒤에 덧붙임) 미커밋(작업 트리 전체) · archive 된 때 · (v1.2 뒤에 덧붙임) PR head · 보류 · 사건 진행 · archive 폴더 · (v1.3 뒤에 덧붙임) 계획 검토 · 승인 · (v1.5 뒤에 덧붙임) 거절 · (v1.6 뒤에 덧붙임) 반영 · (v1.8 뒤에 덧붙임) 연구 · (v1.8.1 뒤에 덧붙임) 정리 · (v1.10 뒤에 덧붙임) 영상 만들기 · (v1.13 뒤에 덧붙임) 유형 · 요청자 · 재작업 · (v1.26 뒤에 덧붙임) 작업 진행 · (v1.30 뒤에 덧붙임) 기다림.
- 탭 「문서」: key · 문서(proposal | design | spec:<capability> | tasks | record | (v1.8) research:<research/ 아래 상대 경로>) · 본문(마크다운, 칸 하나에 45000자까지 — 넘치면 자르고 「…(잘림)」).
- 탭 「받은 사건」(2단계 — 대시보드가 덧붙임, 수집기가 처리 표시): 시각 · 누가(로그인 Google 계정) · key · 종류(accept | feedback | hold | unhold | drop | (v1.3) propose | approve | (v1.5) reject | (v1.8) answer | qa-ack | qa-followup | qa-reclass | research | (v1.9) marketing | marketing-skip | (v1.40) request-drop — key 는 `row:<행 번호>` | (v1.43) effort | (v1.47) opinion-send | opinion-lane — key 는 의견 번호 `O-MMDD-NN`) · 글 · 처리(수집기가 채움: 시각 · 결과). (v1.1) 처리는 두 칸 — 「처리 시각」 · 「처리 결과」. 대시보드는 A~E 만 덧붙인다. (v1.3) propose 줄의 key 는 change key 가 아니라 저장소 약칭이다. (v1.4) 또는 `auto`(저장소 미정 — 아래 「저장소 미정」).
- 탭 「정보」: 마지막 수집 시각 · 수집한 맥 · 수집기 판 · change 수.
- (v1.8) 탭 「승인 요청」 · 「질문」(수집기만 씀 · 보호 — 칸은 아래 「승인 요청」 · 「질문」). 비었어도 만든다(대시보드는 탭이 있는지로 종 · 칸을 켠다). 두 탭은 그 둘이 바뀔 때만 따로 쓴다(「변경」 · 「문서」를 다시 쓰지 않음 — 시트 상태 파일의 따로 지문 `queuesHash`).
- (v1.3) 탭 「역할」(사람이 고치는 유일한 탭 — 아래 「역할 · 문서 승인」): 이메일 · 이름(선택) · po · uiux · architect · (v1.23) sales · (v1.24) cs(체크박스).
- (v1.13) 탭 「통계」(수집기만 씀 · 보호): change 마다 한 줄 — key · 저장소 · 제목 · 단계 · 유형 · 유형 출처 · 요청자 · 받은 곳 · 만든 때 · 처음 결과 · 끝난 때 · 재작업 · 사람 · 영상 · 고치는 change · (v1.15 뒤에 덧붙임) 같은 이슈. 「변경」과 달리 보드에서 빠진(30일 지난) change 도 365일 남는다(수집기 people.json). 행 순서 = 만든 때 늦은 것부터. 「같은 이슈」 칸 꼴은 아래 「같은 이슈」.
- (v1.13) 탭 「검수자 평가」(수집기만 씀 · 보호): 검수자 · 역할 · 승인 · 놓침 · 잡아냄 · 지켜보는 중 · 유지율 · 잡아낸 비율 · 점수(하한) · 마지막 검수. 2행부터 한 줄씩, 빈 줄 하나 뒤에 「읽는 법」 줄들(대시보드는 첫 빈 「검수자」에서 멈춤). 「통계」 · 「검수자 평가」는 그 둘이 바뀔 때만 따로 쓴다(따로 지문 `peopleHash`).
- (v1.20) 탭 「요청」(수집기만 씀 · 보호 — 칸은 아래 「요청 장부」): 대시보드 · 채팅 · 음성으로 받은 요청과 그 요청으로 만든 change. 비었어도 만들고, 「승인 요청」 · 「질문」 · 「조사」와 같은 따로 지문(`queuesHash`)으로 바뀔 때만 쓴다. 장부를 읽지 못한 회차에는 그 탭을 건드리지 않는다.
- (v1.23) 탭 「영업 받은 사건」(영업 담당 · 영업 에이전트가 덧붙임 — 칸은 「받은 사건」과 같다: 시각 · 누가 · key · 종류 · 글 · 처리 시각 · 처리 결과). 수집기는 이 탭의 줄을 **영업 권한으로만** 처리한다(아래 「영업 연결」). 옛 판(v1.22 이하) 시트는 수집기가 탭과 머리글을 한 번 더한다.
- (v1.23) 탭 「연결」(수집기만 씀 · 보호 — 칸은 아래 「영업 연결」): 영업 비서의 이슈 ID 와 change 를 잇는 거울. 「승인 요청」 · 「질문」 · 「조사」 · 「요청」과 같은 따로 지문(`queuesHash`)으로 바뀔 때만 쓴다. 대시보드는 아직 읽지 않는다(영업 비서 폴러가 읽는다).
- (v1.21) 탭 「처리 현황」(수집기만 씀 · 보호): 구분(일 | 주) · 기간 · 시작 · 끝 · 기록 · 구현 끝 · 재검수 · 검수 · 버림 · 홍보 게시 · 홍보 안 함 · 기능 추가 · 개선 · 결함 수정 · 운영 · 문서 · 영상 · 조사 · 유형 없음 · 사건. 2행부터 일 14줄(최근이 위) · 주 8줄, 빈 줄 하나 뒤 「읽는 법」(대시보드는 첫 빈 「구분」에서 멈춤). 「통계」 · 「검수자 평가」와 같은 지문(`peopleHash`)으로 바뀔 때만 쓴다. 처리 현황을 못 낸 회차에는 이 탭을 건드리지 않는다. 「통계」 탭은 change 마다 한 줄(칸이 여러 줄이라 행이 높다)이라 같은 표를 옆 탭에 둔다 — 아래 「처리 현황」.
- (2026-12-30 · 판은 그대로) 숨긴 탭 「미리보기」(수집기의 일꾼만 씀 · 주인만 고치게 보호): `파일`(드라이브 파일 ID) · `key` · `그림`(JPEG 를 base64 로, 49,000자까지). 한 줄이 그림 하나이고 줄의 차례에는 뜻이 없으며 중간에 빈 줄이 있을 수 있다. 읽는 쪽은 A 열에서 자리를 찾아 그 줄만 읽고, 읽은 줄의 `파일` 이 다르면 자리부터 다시 읽는다. 1분 읽기에 넣지 않는다. 탭이 없거나 줄이 없으면 드라이브 그림만 쓴다. 담는 범위와 비우는 때는 스펙 `picture-viewer` FR-010.
- (v1.29) 탭 「아키텍처」(수집기만 씀 · 보호)와 숨긴 자료 탭 「아키텍처 <약칭>」(만드는 작업만 씀 · 보호) — 아래 「아키텍처」. 앞의 것은 「조사」와 같은 따로 지문(`queuesHash`)으로 바뀔 때만 쓰고, 뒤의 것은 수집기가 읽지도 쓰지도 않는다.
- (v1.14) 탭 「조사」(수집기만 씀 · 보호 — 칸은 아래 「조사」). 비었어도 만들고, 「승인 요청」 · 「질문」과 같은 따로 지문(`queuesHash`)으로 바뀔 때만 쓴다. 큐 파일을 읽지 못한 회차에는 그 탭을 건드리지 않는다. (v1.15) 끝에 「같은 이슈」 칸(난제 조사면 묶음의 뿌리 key)을 덧붙인다. (v1.16) 그 뒤에 「심각도」 · 「위반」 칸(아키텍처 점검)을 덧붙인다.

### 칸 값 형식(v1.1)
- 모든 탭 1행은 머리글(위 칸 이름 그대로), 2행부터 값. 값은 RAW 로 쓴다(시트가 날짜로 바꾸지 않음 — 시각은 글자).
- 「변경」
  - 저장소 = `owner/repo`(원격 없으면 약칭). 만든 때 · 바뀐 때 · archive 된 때 = 스냅숏과 같은 ISO 글.
  - 작업 트리 = 홈을 `~` 로 줄인 경로(없으면 빈칸). 미커밋 · 안 올린 커밋 · 미커밋(작업 트리 전체) = 숫자(작업 트리 없으면 빈칸).
  - PR = PR 주소(없으면 빈칸). PR 상태 = `OPEN` · `MERGED` · `CLOSED` 에, 초안이면 ` · 초안`, 충돌이면 ` · 충돌` 을 붙임(예: `OPEN · 충돌`). CI = `SUCCESS` · `FAILURE` · `PENDING` 또는 빈칸.
  - 문서 = 있는 것만 ` · ` 로 이음(예: `proposal · design · specs(room-rules, turn-plan) · tasks · record`). 진행 = `체크/전체`(예: `20/23`, 없으면 빈칸).
  - 영상 = 줄마다 `유튜브ID 라벨`(라벨이 없으면 ID 만). 라벨은 record · proposal 의 그 링크 **바로 앞**(같은 줄 앞 링크 뒤부터, 괄호 안 제외)에서 가장 가까운 「데모」 · 「설명」, 표 줄은 첫 칸 — 「구현 설명: 링크 … 데모 화면 …」은 설명(12-08).
  - (12-08) **다시 찍어 밀려난 영상은 넣지 않는다**: 링크 앞 글(괄호 안 제외)이나 그 줄이 속한 제목에 `이전 버전` · `이전 판` · `이전 영상` · `예전` 이 있으면 이전 판. 같은 ID 가 한 곳에서라도 지금 판이면 지금 판. 「영상 만들기」 칸의 `있음 · N편` 도 지금 판만 센다. 대시보드 「출처 · 산출물 → 영상(기록)」은 record.md 를 직접 읽어 이전 판을 뒤에 `이전 버전 · 데모|설명` 으로 보인다.
  - (v1.3) 계획 검토 = `planReview` 가 참이면 `먼저`, 아니면 빈칸. 승인 = 문서마다 한 줄 `<문서> · <시각> · <그룹> · <이름>`(proposal · spec · design 순, 없는 문서는 줄이 없음).
  - (v1.5) 거절 = 걸려 있는 거절(`rejections`)을 문서마다 한 줄 `<문서> · <시각> · <그룹> · <이름> · 까닭: <까닭>`, 고쳤으면 `까닭:` 앞에 `고침 <fixedAt> · `(proposal · spec · design 순, 없으면 빈칸). 예 `spec · 2026-12-06T10:02:00+09:00 · 비즈니스 · 민서 · 고침 2026-12-06T11:20:00+09:00 · 까닭: 예외 흐름이 빠졌어요`. 까닭은 늘 맨 뒤라 ` · ` 가 들어 있어도 된다.
  - (v1.13) 유형 = `type`(결함 수정 · 기능 추가 · 개선 · 운영 · 문서 · 영상 · 조사 가운데 하나, 없으면 빈칸). **시트 주인이 이 칸을 고를 수 있다**(「변경」에서 사람이 고치는 유일한 칸) — 수집기가 지난번 그 행에 쓴 값과 다르면 사람이 고른 것으로 보고 그 값이 이긴다(빈칸으로 지우면 다시 자동). 요청자 = `requester`(이름 — 메일 주소 아님). 재작업 = `rework`(재작업 횟수, 숫자).
  - (v1.8.1) 정리 = `cleanup.text`(예 `지움 · 보관본 14일` · `정리 남음(쓰는 프로세스: node(123, cwd))`(2026-12-19 전 `지우지 못함(…)` — 대시보드는 둘 다 정리 남음으로 읽음) · `작업 트리 정리됨 · 보관본 14일` · `지움 · 보관본 지남`, 없으면 빈칸). 수집기 `sheet.cleanup_text` · 대시보드 `parseCleanup`.
  - (v1.8) 연구 = `research` 를 `<상태> · <시각>[ · <이름>]`(예 `조건부 가능 · 2026-12-05 18:40 · crdt-merge` · `요청됨 · 2026-12-05 20:30`, 없으면 빈칸). 수집기 `textutil.research_text` · 대시보드 `parseResearch`.
  - (v1.6) 반영 = `deploy` 항목마다 한 줄 `<종류> · <대상> · <병합 전|병합 뒤> · <상태>[ · <메모>]` — 종류 `운영 SQL` · `홈페이지` · `대시보드` · `k8s PR` · `배포 확인`, 상태 `할 일` · `하는 중` · `끝` · `건너뜀` · `실패`, 운영 SQL 의 대상은 `<파일>(확인 <확인 질의 파일>)`(대상 안의 ` · ` 는 빈칸으로), 메모는 한 줄 200자까지(늘 맨 뒤라 ` · ` 가 들어 있어도 된다). 꼴이 틀리면 한 줄 `꼴 틀림 · <까닭>`, 나갈 것이 없으면 빈칸. 예 `운영 SQL · server/sql/078_x.sql(확인 server/sql/verify/078_x.sql) · 병합 전 · 끝 · 적용 · 확인 끝`. 수집기 `collector/changeboard/deployplan.py` `deploy_text` · 대시보드 `parseDeploy` · 예시 `dashboard/tools/example.mjs` `deployText` 가 이 꼴을 따른다.
  - (v1.2) PR head = `pr.head`(40자, 없으면 빈칸). 보류 = 보류 중이면 보류 사건의 시각, 아니면 빈칸. 사건 진행 = `action` 이 있으면 `accept: <result>`(예: `accept: 진행 중 — CI 기다림`, `accept: 병합됨 1a2b3c4 · archive openspec/changes/archive/2026-12-05-x`), 없으면 빈칸. (2026-12-30) 스냅숏 `returned` 가 있으면 그 대신 `feedback: 피드백 받아 고치는 중 · <ISO 시각>` — 읽는 쪽은 앞말 `feedback` 과 마지막 ` · ` 뒤의 시각만 쓴다. 새 열이 없어 약속 판은 그대로다. archive 폴더 = `archivePath`(없으면 빈칸).
  - (v1.26) 작업 진행 = `progress` 를 줄마다 정해진 앞말로(없으면 빈칸) — 아래 「작업 진행」의 「칸 꼴」. 수집기 `progress.progress_text` · 대시보드 `parseProgress`. 「진행」 칸(tasks 체크/전체)과 다른 칸이다.
  - (v1.35) 구현 전 확인 = 첫 줄은 사람이 읽는 글(`물을 것 1 · 가정 4 · 모르는 것 1`), 다음 줄은 화면이 읽는 JSON 하나(`state` · `at` · `summary` · `assumptions` · `clarify` · `findings`). 없으면 빈칸. 수집기 `preflight.cell` · 대시보드 `CB_CONSTITUTION.parseCheck`.
  - (v1.36) 기존 설계 = 첫 줄은 사람이 읽는 글(`앞선 설계 3 · 바꿈 1`), 다음 줄은 화면이 읽는 JSON 하나(아래 「기존 설계」). 없으면 빈칸. 수집기 `prior.cell` · 대시보드 `CB_CONSTITUTION.parsePrior`.
  - (v1.38) 영향 수준 = 첫 줄은 사람이 읽는 글(`자료 바꿈 +API · 예상과 다름 · 보고서 있음`), 다음 줄은 화면이 읽는 JSON 하나(아래 「영향 수준」). 끝났고 적은 수준도 보고서도 없으면 빈칸. 수집기 `impactlevel.cell` · 대시보드 `CB_IMPACT.parse`.
  - (v1.39) 프롬프트 = 첫 줄은 사람이 읽는 글(`프롬프트 4 · 새로 2 · 바꿈 1`), 다음 줄은 화면이 읽는 JSON 하나(아래 「프롬프트」). `prompts.json` 이 없으면 빈칸. 수집기 `prompts.cell` · 대시보드 `CB_PROMPTS.parse`.
  - (2026-12-30) 결과물 = 첫 줄은 사람이 읽는 글(`영상 2 · 사진 2 · 이전 버전 4` · `결과물 없음`), 다음 줄은 화면이 읽는 JSON 하나(`results` 에 이 행의 `key` 를 더한 것). 수집기 `results.cell` · 대시보드 `parseResults`. 「영상 만들기」 열의 `있음 · N편` 은 드라이브 영상도 센다. 「영상」 열은 유튜브만 그대로다.
  - (2026-12-30) 소식(맨 끝 열) = 첫 줄 `<key> · 소식 N` 또는 `<key> · 비공개`, 다음 줄부터 소식 하나씩(아래 「저널」). 수집기 `journal.cell` · 대시보드 `CB_JOURNAL.parse`.
  - (v1.30) 기다림 = `waits` 를 줄마다 `<대기|알림> · <번호> · <앞 key> · <design|merge> · <시각> · <-|dropped|gone> · 까닭: <까닭>`(까닭은 늘 맨 뒤라 ` · ` 가 들어 있어도 된다, 없으면 빈칸). 수집기 `waits.cell` · 대시보드 `parseWaits`. `waitedBy` 는 칸이 없다 — 대시보드가 다른 줄에서 센다.
  - 행 순서 = 스냅숏 `changes` 순서.
- 「문서」: 행 순서 = key 순, 한 key 안에서 proposal · design · spec:<capability>(이름 순) · tasks · record · (v1.8) research:<경로>(보고서 `research:<YYYYMMDD>-<이름>.md` 먼저, 근거 `research:<YYYYMMDD>-<이름>/<파일>.md` 는 그 뒤).
- 「정보」: A 칸 항목 · B 칸 값. 항목: 마지막 수집 시각(바뀐 게 없어도 10분마다 갱신 — 대시보드의 「작업 PC 가 조용함」 판단용) · 마지막 반영 시각(변경 · 문서 탭을 마지막으로 쓴 때) · 수집한 맥 · 수집기 판 · change 수 · 단계별 수(`작업 중 3 · 검수 대기 5` 모양 — (v1.5) 흐름 순서로 `proposal 검토 1 · 구현 중 28 · 검수 대기 1`) · 약속 판(`1.9`) · (v1.3) 등록 저장소(repos.json 에서 켠 저장소를 그 순서대로 `약칭=owner/repo`, 원격 없는 저장소는 `약칭` 만, ` · ` 로 이음 — 예: `notes=example-org/notes-app · board · shop=example-org/web-app`. 대시보드 「새 요청」의 저장소 고르기가 읽는다. 바뀐 것은 다음 심장 박동(10분)까지 늦을 수 있다).
- 시트 ID: 이 맥의 `<설정 폴더>/sheet.json` 의 `spreadsheetId`(대시보드 빌드 인자로 넘김). (2026-12-05) 시트는 example.com 도메인에 **보기**로 공유됐고 쓰기는 소유자(사용자)만 — 그래서 「받은 사건」 줄은 소유자가 쓴 것이다.
- 시트는 수집기만 쓴다(「받은 사건」 탭의 덧붙이기만 대시보드). 사람이 칸을 고치지 않는다(보호). (v1.3) 예외 하나: 「역할」 탭은 시트 주인이 손으로 고친다(보호 = 주인만) — 수집기는 처음 한 번 채운 뒤 읽기만 한다. (v1.13) 예외 둘: 「변경」의 「유형」 칸은 시트 주인이 고를 수 있다(아래 「사람 · 유형 · 재작업 · 영상 통계」).

## 받은 사건(v1.2 — 2단계)
대시보드가 「받은 사건」 탭에 A~E(시각 · 누가 · key · 종류 · 글)를 한 줄 덧붙이면, 수집기가 다음 회차(1분 안)에 처리하고 F · G(처리 시각 · 처리 결과)를 채운다. 수집기는 A~E 를 고치지 않고 줄을 지우지 않는다.
- 시각 = `+09:00` ISO 글. 누가 = 로그인한 Google 계정. key = 「변경」 탭의 key(propose 는 저장소 약칭, (v1.4) 또는 `auto`). 종류 = `accept` · `feedback` · `hold` · `unhold` · `drop` · (v1.3) `propose` · `approve` · (v1.5) `reject` · (v1.8) `answer`(key = 승인 요청 번호 `A-MMDD-NN`) · `qa-ack` · `qa-followup` · `qa-reclass`(key = 질문 번호 `Q-MMDD-NN`) · `research`(key = change) · (v1.9) `marketing` · `marketing-skip`(key = change) · (v1.10) `video`(key = change) · (v1.25) `qa-ask`(key = change — change 카드의 「질문하기」) · (v1.38) `impact-report`(key = change — 「상세 영향도 보고서 만들기」, 글 없음) · (v1.14) `scout-request`(key = `new`) · `scout-deepen` · `scout-adopt` · `scout-drop`(key = 조사 번호 `R-MMDD-NN`)(그 밖은 「모르는 종류」).
- 글:
  - accept: 검수한 PR 머리를 `head=<sha>` 낱말(16진 7~40자)로 넣는다(「변경」의 PR head 칸 값). 있으면 수집기가 지금 PR 머리와 견주어 다르면 멈춘다. 그 밖의 글은 읽지 않는다. (v1.3) 그 change 의 지금 단계가 「검수 대기」가 아니면 받지 않는다(아래 표 `거절: 아직 검수 대기가 아님(…)`). (v1.11) 「병합 실패」(열린 PR 의 충돌 · CI 실패)에서도 받는다 — 아래 「병합 실패에서 Accept」. (v1.41) 검수 대기에서 보류한 change 는 보류를 먼저 풀고 이어서 받는다 — 아래 「판단 보류」.
  - feedback: 피드백 글(여러 줄 가능). (v1.41) 검수 대기에서는 화면이 이 사건을 「반려」라 부른다 — 사건 · 처리는 같고 `reject`(문서 거절) · `drop`(버림)과 다르다. (v1.19) 끝난(종료 · 버림) change 에도 받는다 — 아래 「끝난 change 의 피드백」. (v1.47) 첫 줄에 `lane=spec` 이나 `lane=arch` 를 실을 수 있다. **보낸 사람이 그 갈래를 정하는 사람일 때만 피드백이고, 아니면 의견이다** — 아래 「저널의 반응 · 의견」. hold: 보류 까닭(없어도 됨). unhold · drop: 없어도 됨.
  - (v1.25) qa-ask: 질문 글(필수, 20000자까지). 작업 지시가 아니다 — 아래 「질문」의 「change 카드의 질문하기」.
  - (v1.3) propose: 아래 「새 요청」의 글 꼴. approve: 첫 줄 `doc=proposal` · `doc=spec` · `doc=design` 가운데 하나(그 밖의 줄은 읽지 않는다).
  - (v1.5) reject: 첫 줄은 approve 와 같은 `doc=<문서>`, 둘째 줄부터 거절 까닭(여러 줄 가능 — **비면 받지 않는다**). 예 `doc=spec\n예외 흐름이 빠졌어요.\n오류 표시도 넣어 주세요`.
  - (v1.30) unwait: 첫 줄 `wait=W-MMDD-NN`(그 change 의 기다림 번호 하나). 그 밖의 줄은 읽지 않는다. PO 만.
  - (v1.40) request-drop: change 가 되기 전의 새 요청 버리기. 대상(C)은 `row:<「받은 사건」 행 번호>`(머리글이 1행), 글 첫 줄 `at=<그 propose 줄 A칸의 글자 그대로>`, 둘째 줄부터 까닭(없어도 됨). 행 번호와 시각이 모두 맞아야 한다 — 줄이 밀려도 다른 요청을 버리지 않게. PO 만.
  - (v1.32) value: `user=8 time=3 risk=5` 한 줄(셋 다, 저마다 1 · 2 · 3 · 5 · 8 · 13 · 21 가운데 하나). key 는 끝났거나 보드에서 빠진 change 여도 된다. PO 만.
  - (v1.43) effort: `model=opus effort=high ui=on` 한 줄(셋 가운데 하나 이상, 저마다 한 번). model = haiku · sonnet · opus · fable · ai, effort = low · medium · high · xhigh · max · ai, ui = auto · on · off. `ai` · `auto` 는 고른 것을 지운다. PO 만, 끝난 change 는 받지 않는다. 새 요청(propose)의 첫 줄에도 같은 낱말을 `review=…` 뒤에 붙일 수 있다(누구나).
- 누가 검사: (v1.3) 「역할」 탭에 사람이 한 명이라도 있으면 종류마다 필요한 역할(아래 「역할 · 문서 승인」) — 없으면 `거절: 역할 없음(<필요한 역할>)`. 「역할」 탭이 비었거나 읽지 못하면 예전대로 `<설정 폴더>/owners.json`(`{"owners": ["계정", …]}`, 이 맥에만 — 출력 · 커밋하지 않음)이 있고 비어 있지 않으면 「누가」가 그 안에 있어야 한다(대소문자 무시). 아니면 「거절: 허용되지 않은 계정」. 파일이 없거나 비면 검사를 건너뛴다.
- 한 줄은 한 번만 처리한다: 행 지문 = (시각 · 누가 · key · 종류 · 글) + 같은 내용의 몇 번째 줄인지. 처리 시각이 이미 찬 줄은 건너뛴다. 위에서 아래 순서로.
- 처리 결과(G 칸) 글:

| 종류 | 결과 |
|---|---|
| accept | 받자마자 `진행 중 — 확인` → 걸음마다 `진행 중 — …`(`archive 커밋 1a2b3c4 푸시 · CI 기다림` 등)로 고쳐 쓴다 → 끝: `병합됨 <짧은 sha> · archive <폴더>`(코드 없는 change 는 `archive 됨 <짧은 sha> · <폴더>` — 원격 없는 저장소 · `direct_archive` 저장소만) |
| accept(멈춤) | `먼저 병합 필요: <owner/repo> <짧은 sha>`(서브모듈 포인터) · `실패: PR #N 에 다른 change 도 있음(<key>, …) — 한 PR 의 여러 change 는 채팅으로` · `실패: 코드 없는 change 는 채팅으로 — 이 저장소는 main 에 바로 올리지 않음`(원격 있는 저장소의 PR 없는 change, `direct_archive` 아님 — v1.2 보충 2026-12-06) · `실패: PR #N 의 diff 에 이 change 가 없음` · `작업 트리에 미커밋 — change 밖 N개` · `실패: <까닭>`(초안 · 충돌 · CI 실패 · CI 시간 초과(60분) · head 가 바뀜 · 푸시 거절 · 병합 실패 …) · `거절: 보류 중` · `이미 진행 중` · (v1.3) `거절: 아직 검수 대기가 아님(<지금 단계>)`(예 `(작업 중)` · `(계획 검토)`, (v1.5) `(구현 중)` · `(proposal 검토)` — 상태 기계를 만들지 않고 inbox 에도 쓰지 않음) |
| drop | `버림 — PR 닫음` · `버림 — PR 이 이미 닫힘` · `버림 — 닫을 PR 없음` · `실패: 이미 병합됨`. (v1.8.1) 버림이면 뒤에 지우기 결과: ` · 지움(작업 트리 · 가지 · 원격 가지) · 보관본 14일`(지운 것만 — 원격 없는 저장소 · 원격 가지가 없으면 `지움(작업 트리 · 가지)`) · ` · 정리 남음(<까닭>)`(까닭은 앞 둘까지 `; ` 로 — 2026-12-19 전 `지우지 못함(<까닭>)`. 지우지 못해도 버림은 그대로이고 수집기가 다시 지워 봄 · 지우기 처리가 고장 나면 `정리 남음(처리 오류 <예외 이름>)`) · ` · 지울 작업 트리 없음`(main 에만 있는 change 등) · ` · 이미 지움`(흔적 카드를 다시 버림). 예 `버림 — PR 닫음 · 지움(작업 트리 · 가지 · 원격 가지) · 보관본 14일` · `버림 — 닫을 PR 없음 · 정리 남음(쓰는 프로세스: node(4242, cwd))`. dry-run 은 `… · 지울 것: 작업 트리 · 가지 · 원격 가지(dry-run: 하지 않음)` |
| hold · unhold | `보류함` · `이미 보류 중` · `보류 풀림` · `보류 중이 아님` |
| feedback | `피드백 받음 — record.md 에 덧붙임` · `피드백 받음 — 따로 둠(작업 트리 · record.md 없음)` · (v1.19) `피드백 받음 — 끝난 change(<종료\|버림>) · 후속 change 로 이어 감`(그 회차 단계가 종료 · 버림 — `feedback/<key>.md` 에 두고 inbox 줄에 `ended`) · (v1.41) 보류도 풀었으면 뒤에 ` · 보류 풀림` · (2026-12-30) 그 뒤에, 검수 대기에서 「구현 중」으로 옮겼으면 ` · 구현 중으로 돌아감`, Accept 가 진행 중이면 ` · Accept 진행 중이라 단계는 그대로` |
| accept(2026-12-30 피드백 뒤) | `거절: 피드백 받은 뒤 검수 요청 없음 — 작업자가 다시 검수를 요청한 뒤 Accept 다시 누르기`(피드백과 같은 회차에 온 것도) |
| propose(v1.3) | 받자마자 `접수 — change 로 만드는 중`(inbox 한 줄) · (v1.4) key 가 `auto` 면 `접수 — 저장소 배분 대기` → 오케스트레이터가 이으면 다음 회차에 `change 만듦 — <key>`(v1.4 여럿이면 `change 만듦 — <key1> · <key2>`) 또는 `실패: <까닭>`(link-request --fail) · `모르는 저장소`(key 가 repos.json 에서 켠 약칭도 `auto` 도 아님) · (v1.4) `실패: 요청 내용이 없음`(글도 첨부도 없음 — v1.3 은 `실패: 요청 글이 없음`) |
| approve(v1.3) | `승인 — <문서>(<그룹>)`(record.md 「## 승인」에 한 줄, inbox 한 줄 — 예 `승인 — design(아키텍트)`) · 계획 검토 change 의 마지막 승인이면 뒤에 ` · 계획 승인 끝 — 구현 시작`(inbox 에 plan-approved 한 줄 더) · (v1.5) 계획 검토가 아닌 change 가 「접수」 · 「proposal 검토」에서 proposal 승인을 받으면 뒤에 ` · 구현 시작`(inbox 에 plan-approved 한 줄 더 — result `proposal 승인 — 구현 시작`) · `이미 승인됨 — <문서>(<그룹>)` · `실패: 아직 없는 문서 — <문서>` · `실패: 문서 낱말이 없음(doc=proposal · spec · design)` · `실패: 모르는 change` · `실패: 작업 트리가 없음 — 채팅으로` · (v1.5 · v1.6 만) `거절: 아직 차례가 아님 — <앞 문서> 승인 뒤`(예 `— proposal 승인 뒤`) · `거절: 이미 끝난 change(종료|버림)` · (v1.7 누적 승인 — 아래 「누적 승인」) 앞 문서가 함께 승인되면 `승인 — <문서>(<그룹>)` 뒤에 ` · 앞 문서 <문서>[ · <문서>] 함께`(예 `승인 — design(아키텍트) · 앞 문서 proposal · spec 함께 · 계획 승인 끝 — 구현 시작` · `승인 — spec(비즈니스) · 앞 문서 proposal 함께 · 구현 시작`) · `거절: 앞 문서 <문서>(<그룹>)[ · <문서>(<그룹>)] 승인이 먼저 — 그 역할이 없음`(예 `거절: 앞 문서 proposal(PO) 승인이 먼저 — 그 역할이 없음`) · 앞 문서가 없으면 `실패: 아직 없는 문서 — <앞 문서>`(예 `— spec`) |
| reject(v1.5) | spec · design: `거절 — <문서>(<그룹>) · 작업자에게 되돌림`(예 `거절 — spec(비즈니스) · 작업자에게 되돌림`) · proposal: `거절 — proposal(PO) · <drop 결과>`(`버림 — PR 닫음` · `버림 — PR 이 이미 닫힘` · `버림 — 닫을 PR 없음`, (v1.8.1) 그 뒤 drop 과 같은 지우기 결과 — 예 `거절 — proposal(PO) · 버림 — PR 닫음 · 지움(작업 트리 · 가지 · 원격 가지) · 보관본 14일`) · `실패: 까닭이 없음 — 거절은 까닭을 적어야 함` · `거절: 이미 승인됨 — <문서>(<그룹>)` · `거절: 아직 차례가 아님 — <앞 문서> 승인 뒤` · `거절: 이미 끝난 change(종료|버림)` · `거절: 이 단계에서는 거절하지 않음(스펙 반영 대기)` · drop 의 `실패: 이미 병합됨` · approve 와 같은 `실패: …`(문서 낱말 · 모르는 change · 없는 문서 · 작업 트리 없음 — proposal 거절은 열린 PR 이 있으면 작업 트리가 없어도 PR 을 닫는다) |
| accept(2026-12-18 원래 깨진 검사) | 기준 가지에서도 같은 이름으로 실패하는 검사만 실패한 PR 은 막지 않고 이어 간다(위 「원래 깨진 검사」). 끝 결과 뒤에 ` · CI: <기준 가지> 에서도 실패하는 검사 N개(<이름>, …)는 이 PR 탓이 아니라 건너뜀`(이름은 셋까지 · 넘으면 ` 외 N`) — 예 `병합됨 1a2b3c4 · archive openspec/changes/archive/2026-12-18-x · CI: main 에서도 실패하는 검사 2개(IaC · Dockerfile / Kubernetes, SCA · npm dependencies)는 이 PR 탓이 아니라 건너뜀`. PR 에서만 새로 실패한 검사 · 필수 검사 · 기준 가지를 모름이면 지금처럼 `진행 중 — 검수 끝 · CI 실패 — 고치기 기다림 — 풀리면 이어서 병합`(이미 그 글로 기다리던 Accept 도 다음 회차에 같은 기준으로 풀림) |
| accept(v1.11 병합 실패) | `진행 중 — 검수 끝 · 충돌 — main 합치기 기다림 — 풀리면 이어서 병합` · `진행 중 — 검수 끝 · CI 실패 — 고치기 기다림 — 풀리면 이어서 병합` · `진행 중 — 병합 실패가 풀림(<짧은 sha>) · 확인부터 다시` · 멈춤: `실패: 검수 뒤 main 합치기 말고 커밋 N개가 더해짐(<sha> · …) — 다시 검수` · `실패: 병합 실패가 3일 동안 풀리지 않음 — 다시 Accept` |
| accept(v1.6 운영 반영) | 아래 「운영 반영」의 걸음 글 — `진행 중 — 병합 전 반영 차례(<항목>)` · `진행 중 — <끝난 걸음> · 병합할 차례` · `진행 중 — <병합 결과> · 병합 뒤 반영 차례(<항목>)` · 끝: `<병합 결과> · 반영됨 — <요약>` · 멈춤: `실패: deploy.json — <까닭>` · `실패: 반영 준비 — <까닭>` · `실패: 운영 SQL <파일> — <까닭>` · `병합 실패 — 홈페이지 충돌(<가지>)` · `실패: k8s PR <PR> — <까닭>` · `실패: 배포 실행 …` · 병합 뒤에 멈추면 끝에 ` · 코드는 병합됨 <짧은 sha>` · (2026-12-25) `실패: 배포 실행 <결론>(<실행 주소>) · 코드는 병합됨 …` 으로 멈춘 것은 그 실행을 다시 돌려 성공하면 다시 열려 `진행 중 — <병합 결과> · 배포 성공(다시 실행 · <MM-DD HH:MM>) · 다음 <항목>` · 끝 `<병합 결과> · 반영됨 — … · 배포 성공(다시 실행 · <MM-DD HH:MM>)` — 아래 「운영 반영」 「배포 실행 다시 보기」 |
| answer(v1.8) | `<승인|거절|의견> — <제목>` · `거절: 이미 답함(<답> · <MM-DD HH:MM>)` · `거절: 취소된 요청(<때>)` · `실패: 답 낱말이 없음(decision=approve · reject · comment)` · `실패: 의견 글이 없음` · `실패: 모르는 번호` · `거절: 역할 없음(<답할 역할>)` — 아래 「승인 요청」 |
| answer(v1.31 고르기) | `고름 — <제목>` · `자동 진행 멈춤 — 답을 기다림`(wait) · `거절: 자동으로 진행하지 않는 요청`(wait) · `거절: 결정 N개에 하나씩 골라야 함` · `거절: 없는 안을 고름` · `거절: 글로 답한다고 한 결정의 글이 없음` · (change) `바꿈 — <제목> · <피드백 처리 결과>` · `이미 같은 안으로 진행함(자동)` · `거절: 자동으로 정한 것만 바꿀 수 있음` — 아래 「물음과 자동 진행」 |
| qa-ack · qa-followup · qa-reclass(v1.8) | `확인함 — <요청 첫 줄>` · `다시 묻기 받음 — 작업자가 이어진 질문으로 받음` · `change 로 바꾸기 받음 — 작업자가 change 로 만듦` · `거절: 아직 답하지 않음(<상태>)` · `거절: 이미 확인함(<때>)` · `거절: 이미 change 로 옮김(<key>)` · `실패: 다시 물을 글이 없음` · `실패: 모르는 번호` — 아래 「질문」 |
| qa-ask(v1.25) | `질문 접수 — Q-… · 오케스트레이터가 답함(작업 지시 아님)` · `실패: 모르는 change` · `실패: 질문 글이 없음` · `실패: 질문이 너무 김(N자 — 20000자까지)` · `거절: 역할 없음(…)` — 아래 「질문」 |
| research(v1.8) | `연구 요청 받음 — 작업자가 조사해 research/ 에 보고서를 남김` · `거절: 이 단계에서는 연구 요청을 받지 않음(<단계>) — design 검토부터 끝나기 전까지` · `실패: 우려 · 질문 글이 없음` · `실패: 작업 트리가 없음 — 채팅으로` · `실패: 모르는 change` · `거절: 역할 없음(architect 또는 po)` — 아래 「추가 연구 · 기술 검증」 |
| marketing · marketing-skip(v1.9) | `홍보 요청 받음 — <Q-번호> · <다 되면 홈페이지에 바로 올림|올리기 전에 미리 보기로 승인 요청>` · `홍보 안 함 — <Q-번호>` · `거절: 종료된 change 만(지금 <단계>)` · `거절: 운영 반영이 끝나지 않음(<accept 처리 결과 | 남은 항목 N개>)` · `거절: 이미 정함 — <Q-번호>(<요청됨|만드는 중|홈페이지 반영됨|안 함>)` · `실패: 고른 것이 없음(items=blog · card · tutorial · shorts · product)` · `실패: 모르는 항목(<낱말>)` · `실패: 모르는 change` · `거절: 역할 없음(po)` — 아래 「마케팅 · 홍보」 |
| video(v1.10) | `영상 만들기 받음 — 작업자가 시험 화면을 찍고 데모 · 구현 설명 영상을 만들어 「## 영상」에 채움` · `거절: 이 단계에서는 영상 만들기를 받지 않음(<단계>) — 구현 중부터 끝나기 전까지` · `거절: 영상이 이미 있음(N편)` · `거절: 이미 영상 만들기 <요청됨|만드는 중>(<시각>)` · `실패: 작업 트리가 없음 — 채팅으로` · `실패: 모르는 change` · `거절: 역할 없음(…)` — 아래 「영상 만들기」 |
| impact-report(v1.38) | `보고서 만들기 시작함 — 보통 1~3분` · `거절: 이미 요청됨(<요청됨|만드는 중> · <시각>) — 한 번만 만듦` · `거절: 이미 만든 보고서가 있음(<시각>) — 그 뒤 바뀐 것이 없어 다시 만들지 않음` · `거절: 보고서 글을 시트에 싣지 않는 저장소라 만들지 않음` · `실패: 끝난 change 라 보고서를 만들지 않음` · `실패: 이 맥에 작업 트리가 없어 만들지 못함` · `실패: 보고서 도구를 띄우지 못함(…)` · `실패: 모르는 change` · `거절: 역할 없음(…)` — 아래 「영향 수준」 |
| scout-request · scout-deepen · scout-adopt · scout-drop(v1.14) | `조사 요청 받음 — R-MMDD-NN · <조사 에이전트를 바로 깨움\|매시 정각 확인 때 조사함(깨우지 못함)>` · `추가 조사 받음 — <조사 에이전트를 바로 깨움\|…>` · `채택(<새 기능\|데모 · 예제>) — 새 요청으로 넘김(저장소 배분 대기)` → 이으면 다음 회차에 `change 만듦 — <key>`(질문으로 받으면 `<질문\|단순 작업> Q-… 으로 접수`, 거절은 `실패: <까닭>`) · `버림 — <까닭 이름>` · `실패: 요청 내용이 없음` · `실패: 조사 요청의 key 는 new` · `실패: 모르는 번호` · `거절: 이미 추가 조사 중(<MM-DD HH:MM>)` · `거절: 이미 <채택\|change 만듦\|버림\|…>` · `실패: 모르는 채택 갈래(as=change · demo)` · `실패: 까닭 낱말이 없음(reason=known · irrelevant · low · dup · other)` · `거절: 역할 없음(po)` — 아래 「조사」 |
| atlas-refresh(v1.29) | `갱신 요청 받음 — <약칭> · 바로 시작함` · `갱신 요청 받음 — <약칭> · 다음 정기 확인 때 시작함(만드는 작업을 깨우지 못함)` · `이미 요청됨 — <약칭> · 곧 다시 만듦` · `모르는 저장소` · `거절: 역할 없음(…)` — 아래 「아키텍처」 |
| unwait(v1.30) | `기다림 풀음 — <앞 key>` · `영향 알림 확인함 — <앞 key>`(`알림` 갈래) · `이미 풀림 — <앞 key>` · `실패: 모르는 기다림 번호(wait=W-MMDD-NN)` · `실패: waits.json …`(깨진 기록) · `거절: 역할 없음(po)` — 아래 「기다림」 |
| request-drop(v1.40) | `요청 버림 — <YYYY-MM-DD HH:MM> · <이름>[ · <까닭>]` · `이미 버린 요청` · `거절: 이미 change 가 된 요청(<key>)` · `거절: 이미 질문이 된 요청(Q-…)` · `실패: 모르는 요청`(행이 없음 · propose 가 아님 · 시각이 다름 · 아직 처리 전) · `거절: 역할 없음(po)`. 버린 propose 줄의 처리 결과도 같은 `요청 버림 — …` 으로 바뀐다 |
| value(v1.32) | `BV <합>(PO 확정) — <앞 user,time,risk 또는 「점수 없음」> → <뒤>` · `그대로 — 이미 BV <합>(PO 확정)` · `거절: 점수는 user · time · risk 세 항목 모두 1 · 2 · 3 · 5 · 8 · 13 · 21 가운데 하나` · `실패: 모르는 change` · `실패: values.json …`(깨진 기록) · `거절: 역할 없음(po)` — 아래 「비즈니스 가치」 |
| effort(v1.43) | `정함 — <남은 고른 값 또는 「AI 추천」>` · `그대로 — 이미 …` · `거절: model=… 가운데서 골라 주세요` · `거절: 끝난 change` · `실패: 모르는 change` · `실패: effort.json …`(깨진 파일은 그대로 둠) |
| accept(v1.30 기다림) | `거절: 대기 중 — <앞 key> 의 <설계 승인|병합>을 기다림 · <까닭>` · 기록이 깨졌으면 `거절: 기다림 기록을 읽지 못해 병합하지 않음 — 작업자가 고친 뒤 다시` |
| propose(v1.8) | 오케스트레이터가 질문 · 단순 작업으로 받으면(`qa.py new --from-request`) 다음 회차에 `<질문|단순 작업> Q-MMDD-NN 으로 접수` |
| 공통 | `모르는 종류` · `모르는 key` · `거절: 허용되지 않은 계정`(owners.json 검사) · (v1.3) `거절: 역할 없음(<역할> 또는 …)`(「역할」 탭 검사) |

- accept 는 상태 기계로 1분 회차마다 한 걸음 간다: 확인(PR 열림 · 초안 아님 · MERGEABLE · CI 성공 또는 검사 없음 · head 같음 · 서브모듈 포인터 커밋이 그 서브모듈의 추적 브랜치(.gitmodules `branch`, 없으면 기본 브랜치)에 들어 있음 · PR 자신의 diff 에 이 change 가 있고 다른 change 를 들여오지 않음 — main 에 이미 있는 change 를 archive 로 옮기기만 하는 것은 괜찮음) → archive(그 저장소 OpenSpec CLI, 커밋 「archive: <이름>」, 보통 푸시) → 새 head 의 CI 기다림(60분까지) → `gh pr merge --merge --match-head-commit`. 원격 없는 저장소는 로컬 archive 커밋 → main 에 `git merge --no-ff`. 코드 없는 change(main 에만, PR 없음)는 원격 없는 저장소면 main 체크아웃에서 archive 커밋, 원격 있는 저장소면 `direct_archive` 일 때만 origin/main 의 임시 작업 트리에서 archive 커밋 → main 에 보통 푸시(그 밖은 확인에서 `실패: 코드 없는 change 는 채팅으로 — …`, archive 걸음 직전에도 다시 본다). 실패하면 멈추고 다시 시도하지 않는다(새 accept 사건이 다시 시작).
- (2026-12-07 보충) archive 걸음에서 openspec 이 검증에 걸려 멈추면 종료 코드가 0 이어도 멈춘다(출력의 줄 머리 「Aborted」 · 「Validation errors」 — `collector/changeboard/actions.py` `OPENSPEC_ABORT_MARKS`): `실패: archive 검증 — <스펙>: <✗ 줄>`(예 `실패: archive 검증 — chat-artifacts: Requirement must contain SHALL or MUST keyword` · 스펙을 모르면 오류만 · ✗ 줄이 여럿이면 ` · ` · 160자까지). 신호가 없는데 change 폴더가 남으면 예전처럼 `실패: archive 뒤에도 change 폴더가 남음`.
- 보류 중인 change 의 accept 는 「거절: 보류 중」((v1.41) 검수 대기에서 보류한 것은 빼고 — 다음 줄). 진행 중인 accept 는 hold · drop 이 오면 멈춘다(`실패: 보류로 멈춤` · `실패: 버림으로 멈춤`).
- (v1.41 · 2026-12-29 넓힘) **판단 보류** = 단계 「검수 대기」 또는 「구현 중」 + 보류(`hold`). 새 단계 값이 아니라 화면이 따로 두는 열이다 — 시트 · 스냅숏 · 통계 · 머문 시간의 단계는 그대로. 다른 단계의 보류는 제 열에 「보류」로 남는다. 시트 꼴은 바뀌지 않아 약속 판은 1.41 그대로다.
  - 구현 중의 hold · unhold 를 화면은 「멈춤」 · 「재생」이라 부른다. 사건 이름과 결과 글은 같다. 구현 중에서 온 것은 Accept 를 받지 않는다(`거절: 보류 중`).
  - **걸린 승인 요청 감추기**: 보류한 change(단계를 가리지 않음)에 걸려 답이 「기다림」인 요청을 대시보드가 목록 · 개수 · 종 · 카드 표시 · 알림에서 뺀다. 「걸림」 = 요청의 change 칸 또는 그 요청이 걸린 질문(Q-)의 change. 장부 · 시트의 답 · 처리 칸은 고치지 않고, 저장하는 표시도 없다(보류 칸에서 이끌어 냄). 풀리면 아직 기다리는 것만 다시 보인다. 「승인 요청」 탭의 change 칸은 비어 있으면 걸린 질문의 change 로 채워 싣는다.
  - **자동 진행**: 보류가 풀린 때(`holds.json` 의 `released: {key: 시각}` — 7일 뒤 지움)부터 새로 센다. 물음의 `clockAt` 에 적고 멈춰 있던 시간은 0 으로 되돌린다. 한 회차 안에 보류와 재생이 함께 와도 같다.
  - **보류 중에 온 답**은 그대로 받아 적고, inbox `answer` 줄에 `"held": true` 를 싣는다(재생할 때까지 이어 가지 않는다는 뜻).
  - inbox 줄 `hold` · `unhold`(`key` · `stage` · `title` · `by` · `worktree`): unhold 에는 `answered`(답을 받았고 아직 처리하지 않은 요청 번호 — 결과 글에도 ` — 이어서 처리할 답 A-…`) · `waiting`(다시 보이는 번호). Accept · 반려가 보류를 풀 때는 `answered` 가 있을 때만 unhold 줄을 함께 쓴다.
  - 도구: `ask.sh list --open` 은 감춘 요청 뒤에 「(보류 중 — 재생하면 …)」을 붙이고, 보류한 change 에 `ask.sh new` 하면 표준 오류로 알린다. 질문 동기화(`pending-asks.py`)는 장부를 보므로 감춘 요청을 이미 있는 것으로 안다.
  - accept: 다른 거절 까닭(이미 진행 중 · 기다림 …)이 없으면 보류를 풀고 이어서 확인 → archive → 병합으로 간다. 거절되면 보류는 남는다. 보류보다 먼저 보낸 accept(A 칸 시각이 보류보다 이름)는 풀지 않고 `거절: 보류 중`. 다른 단계(구현 중 · 병합 실패 …)의 보류도 `거절: 보류 중`. 풀고 시작한 accept 도 뒤에 온 hold 가 멈춘다.
  - feedback(반려): 검수 대기에서 보류보다 늦게 PO 가 보냈으면 보류를 풀고 결과 뒤에 ` · 보류 풀림` 을 붙인다. PO 가 아니면 피드백만 받고 보류는 둔다(보류 풀기는 PO 의 일).
- (v1.3) accept 를 받는 차례: 보류 → 이미 진행 중 → (v1.30) 기다림 → **단계** — 그 회차에 수집기가 계산한 단계가 「검수 대기」가 아니면 `거절: 아직 검수 대기가 아님(<지금 단계>)` 만 적고 끝(git · GitHub · openspec 를 부르지 않음, dry-run 도 같은 결과). (2026-12-30) 피드백으로 「구현 중」에 돌아가 있는 change 면 그 글 대신 `거절: 피드백 받은 뒤 검수 요청 없음 — 작업자가 다시 검수를 요청한 뒤 Accept 다시 누르기`(PR 이 있어도 같다 — 아래 「검수 대기에서 받은 피드백」). 보드에 없는 key 는 예전대로 확인에서 `실패: 보드에 없는 change`.
- 수집기의 이 맥 파일(`<상태 폴더>/` — 시험 · 다른 상태 폴더는 `CHANGEBOARD_STATE_DIR`): `events.json`(처리한 행 지문 · 결과 · (2026-12-30) 맨 위 `returned` — 아래 「검수 대기에서 받은 피드백」 · (v1.13) 누가(`by` — 「역할」 탭 이름, 없으면 계정 @ 앞 · 메일 주소 아님) · 보낸 때(`sentAt` — A 칸) · 맞은 역할(`role`). v1.12 까지 처리한 줄은 시트 줄로 채운다) · `actions.json`(accept 상태) · `holds.json`(보류 `holds` · 풀린 때 `released`) · `inbox.jsonl`(오케스트레이터 알림, 한 줄 = `{"at","kind","key","status","result",…}` — accept 진행 · 병합 · 멈춤, drop, feedback, (2026-12-29) hold · unhold, (v1.3) propose · approve · plan-approved, (v1.5) reject — (v1.19) 끝난 change 의 feedback 줄에 `ended` · `stage` 등, 아래 「끝난 change 의 피드백」) · `feedback/<key>.md`(작업 트리가 없을 때 · (v1.19) 끝난 change 의 피드백) · (v1.3) `requests.json`(새 요청 줄 → 만든 change 잇기 — (v1.4) key 여럿 · (v1.20) 채팅 · 음성 요청은 번호 열쇠로 같은 파일에 — 아래 「요청 장부」) · (v1.6) `prod_sql.json`(운영 SQL 장부 — `<저장소>:<파일>` 마다 sha256 · 적용 시각 · 확인 여부, 적용하자마자 씀) · `deploy/`(수집기 전용 홈페이지 작업 트리 `deploy/homepage` · 운영 SQL 을 돌린 사본과 화면 사진 `deploy/<key>/<항목>-<시각>/`) · (v1.8) `asks.json` · `qa.json`(승인 요청 · 질문 — 도구 ask.py · qa.py 와 수집기가 `queues.lock` 을 잡고 임시 파일에 쓴 뒤 바꿔 넣음, 0600 · 수집기는 ActionsLock 다음에만 잡고 도구는 겹쳐 잡지 않음) · inbox 줄 종류에 (v1.8) answer · qa-ack · qa-followup · qa-reclass · research, propose 줄에 `hint` · (v1.9) marketing · marketing-skip, answer 줄에 `qa`(걸린 질문 큐 항목). (v1.14) `scout.json`(조사 큐 · 장부 · 회차 · Gemini 사용 · (2026-12-20) 하루 조사를 건너뛴 날 `dailySkip` — 잠금 `scout.lock`) · 조사 회차 폴더(`~/.cache/change-board/scout-runs/<시각>-<종류>/` — 프롬프트 · 후보 · 보고) · `scout-run.lock` · `scout.out`(조사 job 출력), inbox 줄 종류에 (v1.14) scout · scout-request · scout-deepen · scout-drop, propose 줄에 `scout` · `scoutAs` · (v1.8.1) `discarded/<저장소>-<이름>-<YYYYmmdd-HHMMSS>/`(보관본 14일 — 0700) · `dropped.json`(버린 change 흔적 30일) · `cleanup.json`(끝난 작업 트리 정리 — 지운 것 30일 · 미룬 횟수 · 되살려 고정한 경로) — 아래 「버림 · 끝난 작업 트리 지우기」 · (v1.15) `follows.json`(같은 이슈 장부 — 잠금 `follows.lock`, 0600) · 같은 이슈 판정 회차 폴더(`~/.cache/change-board/same-issue-runs/<시각>-<new|scan>/` — 프롬프트 · 답 · 결과) · `scout.json` 의 `issues`(난제 조사 장부) — 아래 「같은 이슈」.

## 이 컴퓨터의 대시보드
`collector/dashboard.py` 가 구글 없이 같은 화면을 이 컴퓨터(127.0.0.1)에서만 내준다. `dashboard/` 의 정해진 파일을 그대로 내주고, 데이터 출처 자리 `<!--CB:SOURCE-->` 에 `dashboard/localhost.js` 만 붙인다. 배포판 · 미리 보기판에는 localhost.js 가 없다.
- 출처(`window.CB_SOURCE`)가 대시보드에 주는 것: `read` · `docs` · `atlasDoc` · `send` · `me` · `access` 와, 선택으로 `local` · `alone`(다른 화면에 끼우지 않은 혼자 연 화면 — 방문 기록 · 보기 기억을 씀) · `kindWhy(kind)`(보낼 수 없으면 까닭) · `hardWhy()` · `idle()` · `onOpen` · `onClose` · `onData`. `upload` 가 없으면 파일 · 음성 칸을 감춘다.
- 자료: 수집기의 `snapshot.json`, 문서 본문은 `<상태 폴더>/docs/`(시트 「문서」 탭과 같은 줄 — 구글을 연결하지 않아도 회차마다 바뀐 change 만 씀), 아키텍처는 `atlas/out/`.
- 들어오는 길: 명령줄이 0600 파일(`<상태 폴더>/dashboard.json`)의 열쇠로 한 번 쓰는 입장권(10분)을 받아 브라우저를 연다 → 쿠키(HttpOnly · SameSite=Strict). 주소(Host)가 이 컴퓨터가 아니면 거절하고, 보내기는 쿠키 · 출처(Origin) · 전용 머리글 · JSON 을 모두 확인한다.
- 판이 바뀌면 `open` 이 옛 서버를 끄고 새로 띄운다. 처음 여는 포트는 4310(`CHANGEBOARD_DASH_PORT`), 쓰는 중이면 다음 빈 번호.

## 로컬 사건 길(v1.22)
이 컴퓨터의 대시보드에서 누른 것은 **이 컴퓨터의 파일**로 간다. 시트 「받은 사건」 탭과 열(시각 · 누가 · key · 종류 · 글)이 같고 **같은 처리기**가 처리한다.
- 파일: `<상태 폴더>/local-events.jsonl`(쓰기 0600 · 덧붙이기만 · 한 줄 = JSON `{"id","at","who","key","kind","text"}`). 쓰는 곳은 `changeboard/localevents.append` 하나. `id` = 줄마다 다른 12자리 16진, `at` = `+09:00` ISO.
- 받는 종류(LOCAL_KINDS): change 에 거는 것 — accept · feedback · hold · unhold · drop · video · qa-ask · approve · reject · research · unwait · value · effort · impact-report · marketing · marketing-skip, 그 밖 — propose(key = 저장소 약칭 또는 `auto`) · answer(승인 요청 번호) · qa-ack · qa-followup · qa-reclass(질문 번호). 나머지는 「거절: 로컬 사건으로는 받지 않는 종류」.
- 처리: 수집기가 회차마다(1분) 시트 줄 뒤에 이어 같은 `events.Processor` 로 처리한다. 시트가 없거나 못 읽어도 이 길은 처리한다.
- 지문 · 중복: 줄의 지문은 `local:<id>`(시트 줄의 내용 지문과 섞이지 않음). 한 번 처리한 줄은 다시 처리하지 않는다.
- 누가: 이 컴퓨터의 주인. 줄의 `who` 는 파일에 무엇이 적혀 있든 `owner@this-computer.local`(LOCAL_WHO)로 읽고, PO · UI/UX · 아키텍트 역할을 모두 가진 것으로 본다. **지문이 `local:` 인 줄만** 그렇다(시트 줄이 같은 이름을 써도 예외 없음). 보이는 이름은 `CHANGEBOARD_LOCAL_NAME`, 비면 「이 컴퓨터」.
- 결과: 처리 시각 · 결과는 `events.json` 의 `processed["local:<id>"]`(`local: true`, `row: null`)에 남고 대시보드가 그 줄에 보인다. accept 의 진행은 `actions.json` 그대로.
- 오래된 줄(14일)은 읽지 않고 걷어 낸다.

## AI CTO 안의 대시보드 화면(v1.33 · 2026-12-26)
AI CTO(음성 앞단)는 보드를 따로 그리지 않는다. `/dash/` 가 `dashboard/` 의 `index.html` · `app.js` · `values.*` · `atlas.*` · `journal.*` 등(정해진 이름만)을 그대로 내주고, 데이터 출처 자리 `<!--CB:SOURCE-->` 에 `dashboard/local.js` 만 붙인다(`voice/voicefront/dash.py`). 배포판에는 local.js 가 없다.
- 출처(`window.CB_SOURCE`)가 대시보드에 주는 것: `read` · `docs` · `atlasDoc` · `send` · `me` · `access` 와, 선택으로 `local` · `kindWhy(kind)`(보낼 수 없으면 까닭) · `hardWhy()` · `idle()` · `onOpen` · `onClose` · `onData`. 대시보드를 고칠 때 이 이름을 바꾸면 local.js 도 함께 고친다(`voice/tests/test_dash.py` · `voice/tests/e2e/dash_flow.py` 가 지킨다).
- 접속 키는 바깥 화면에만 있다. 끼운 화면은 `parent.__cbHost` 로 읽고 보내며, 앞단은 `window.__cbEmbed`(show · mark · pick …)로 보기를 바꾸고 요소를 짚는다.
- 자료는 수집기 `snapshot.json` 이다. 외부 접속에는 작업 트리 경로 · 아키텍처를, 이름 붙은 현장 키에는 가치 · 통계 · 검수자 · 조사까지 뺀다.

### AI CTO 보드 화면의 결정 단추
AI CTO(음성 앞단 `voice/`)의 보드 자세히 보기에도 Accept · 피드백 · 보류 · 보류 풀기 · 버림 · 영상 만들기 단추가 있다. 그 화면은 대시보드의 구글 로그인 · 시트 쓰기를 쓸 수 없으므로 **이 맥 파일**로 사건을 낸다. 시트 「받은 사건」 탭과 열(시각 · 누가 · key · 종류 · 글)이 같고 **같은 처리기**가 처리한다.
- 파일: `<상태 폴더>/local-events.jsonl`(쓰기 0600 · 덧붙이기만 · 한 줄 = JSON `{"id","at","who","key","kind","text"}`). 쓰는 곳은 음성 앞단(`voicefront/boardactions.py` → `changeboard/localevents.append`) 하나. `id` = 줄마다 다른 12자리 16진, `at` = `+09:00` ISO.
- 이 화면이 내는 종류: `accept` · `feedback` · `hold` · `unhold` · `drop` · `video` · (v1.25) `qa-ask` · (v1.33) `answer` 여덟(`boardactions.KINDS`). `answer` 의 key 는 승인 요청 번호, 글은 시트와 같은 꼴(「물음과 자동 진행」)이고 PO 에게 온 물음만 받는다 — 답한 사람 「PO · AI CTO 화면」. 그 밖(문서 승인 · 거절 · 새 요청 …)은 대시보드에서 한다.
- 처리: 수집기가 회차마다(1분) 시트 줄 뒤에 이어 같은 `events.Processor` 로 처리한다 — 종류 · key 확인 · 단계 확인 · 결과 글 · `events.json` 기록 · inbox 줄 · record.md 피드백 · accept 상태 기계가 시트 줄과 같다. 시트를 못 읽어도(`rows=None`) 이 길은 처리한다.
- 지문 · 중복: 줄의 지문은 `local:<id>`(시트 줄의 내용 지문과 섞이지 않음). 한 번 처리한 줄은 다시 처리하지 않는다. 같은 글을 같은 초에 두 번 눌러도 `id` 가 달라 둘 다 처리된다.
- 누가 · 받는 종류: 파일과 처리기는 위 「이 컴퓨터의 대시보드」와 같다(`who` 는 LOCAL_WHO). AI CTO 화면은 그 가운데 아래 여덟 종류의 단추만 낸다.
- 결과: 시트 F · G 칸은 없다(이 줄은 시트에 없다). 처리 시각 · 결과는 `events.json` 의 `processed["local:<id>"]`(`local: true`, `row: null`)에 남고, 음성 앞단이 읽어 카드에 보인다. accept 의 진행은 기존 `actions.json` 그대로. 대시보드 타임라인에는 나오지 않는다(그 효과 — 보류 · 단계 · 영상 요청 — 는 스냅숏 칸으로 보임).
- accept 글: 시트와 같이 `head=<sha>`(검수한 PR 머리). 음성 앞단이 **지금 스냅숏의 PR 머리**를 서버에서 싣는다(화면이 보낸 값은 쓰지 않음) — 검수 뒤 머리가 바뀌면 수집기가 멈춘다.
- 정리: `at` 이 14일(KEEP_DAYS) 지난 줄 · 깨진 줄은 읽지 않고 회차 끝에 파일에서 걷어 낸다(오래 묵은 Accept 가 뒤늦게 돌지 않게).
- 권한(음성 앞단 — 수집기는 모름): 이 맥(127.0.0.1) 화면은 모든 단추. 외부 접속(ngrok 접속 키 · tailnet 머리글)은 Accept · 버림을 까닭과 함께 잠그고 서버도 거부한다(기본) — `VOICE_REMOTE_ACTIONS=accept,drop` 으로 열 수 있다. 피드백 · 보류 · 보류 풀기 · 영상 만들기는 외부에서도 된다. (v1.33) `answer` 도 외부에서 기본으로 거부하고 목록에 `answer` 를 더하면 열린다. 되돌리기 어려운 물음은 그래도 이 맥 화면에서만이고, 확인을 거친 표시(`confirmed`)가 없으면 앞단이 거절한다.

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
  - `new-change.sh --event-fp <fp>` 가 change 를 만든 뒤 이것을 부른다. collect.py 는 `--board <collect.py>` > 환경 변수 `CHANGEBOARD_COLLECT` > (맥만) launchd 수집기 plist(`local.changeboard.collector`)의 ProgramArguments 끝 순으로 찾고(리눅스 · Windows 에는 plist 가 없으므로 `CHANGEBOARD_COLLECT` 를 준다 — software-factory 사본은 `.claude/tools/change/_env.sh` 가 작업 공간의 collect.py 를 기본값으로 둔다, 2026-12-19), 약칭은 그 collect.py 옆 repos.json(`CHANGEBOARD_REPOS`)에서 `--repo` 와 같은 저장소(같은 경로 또는 같은 git 공통 폴더)로 찾는다. 잇지 못해도 change 만들기는 성공으로 끝내고 경고와 손으로 할 명령을 찍는다.
- (v1.40) **요청 버리기**: 수집기는 그 요청의 지문을 `requests.json` 에 `"dropped": {by, reason, event}` 로 적고 inbox 에 한 줄(`kind: "request-drop"`, `key`: 저장소 약칭 또는 `auto`, `fp`: 버린 요청의 지문, `row`, `by`, `reason`, `status: "버림"`)을 남긴다. 저장소 · PR · 작업 트리 · 가지는 건드리지 않는다(change 가 아직 없음 — change 의 버림과 다른 길). 버린 지문은 그 뒤 `link-request` 로 이을 수 없고(종료 코드 3), 「잇지 않은 새 요청」에도 나오지 않는다. 옛 수집기에 가면 `모르는 종류` 로 닫힌다.
- (v1.40) **새 요청 카드**: 대시보드는 change 가 되기 전의 요청을 「접수」 열의 카드로 보인다. 스냅숏이 아니라 「받은 사건」에서 바로 만든다(1분마다 이미 읽는 탭): propose 줄 가운데 처리 결과가 아직 없거나 `접수 — …` 인 것, `change 만듦 — <key>` 인데 그 key 가 하나도 「변경」에 없는 것과 실패 · 거절 · `모르는 저장소` 는 처리된 지 하루 동안. key 가 하나라도 「변경」에 있으면 요청 카드를 빼고 change 카드만 보인다. `질문 Q-… 으로 접수` 는 보이지 않는다(「질문 · 단순 작업」 칸). `요청 버림 — …` 은 버린 때부터 30일 동안 「버림」 열에.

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
- 역할: `po`(프로덕트 오너) · `uiux`(UI/UX 담당) · `architect`(아키텍트) · (v1.23) `sales`(영업 담당 — 새 요청 · 피드백만, 아래 「영업 연결」) · (v1.24) `cs`(현장 · CS 담당 — 영업 탭의 새 요청 · 피드백만, 대시보드 「현장 · CS」 메뉴의 쓰기 역할). 그룹: 비즈니스 그룹 = po + uiux, 아키텍트 그룹 = architect.
- 「역할」 탭(역할 데이터베이스): 1행 머리글 `이메일 · 이름(선택) · po — 프로덕트 오너 · uiux — UI/UX 담당 · architect — 아키텍트 · sales — 영업 담당 · cs — 현장 · CS 담당`, 2행부터 한 사람 한 줄. A 이메일(Google 계정, 대소문자 무시) · B 이름(선택 — 승인 줄 · 화면에 메일 주소 대신 보임, 비면 계정의 @ 앞) · C~G 체크박스(체크 = 그 역할, 여러 개 가능 — (v1.23) F = sales, (v1.24) G = cs, 더 옛 시트는 수집기가 F · G 머리글 · 체크박스를 한 번씩 더한다). 체크박스를 쓰는 까닭: 사람이 낱말을 치다 틀릴 일이 없고(po/uiux/architect 오타), 시트가 참 · 거짓만 받게 막는다(데이터 확인).
  - 수집기: 탭이 없으면 머리글과 함께 만들고(체크박스 데이터 확인 C2:E · 보호 = 시트 주인만 고침) **처음 한 번만** `owners.json` 의 계정마다 세 역할을 모두 체크한 줄을 넣는다(이미 사람이 넣은 줄이 있으면 넣지 않음). 그 뒤로는 읽기만 하고(값 그대로 — `UNFORMATTED_VALUE`, 체크 = 참) 고친 것을 덮지 않는다. 이메일 칸에 @ 가 없거나 역할이 하나도 없는 줄은 건너뛴다. 같은 이메일이 두 줄이면 역할을 합친다.
  - 탭이 비었거나(사람 0명) 읽지 못하면 누가 검사는 owners.json 으로 돌아간다(owners 안이면 모든 역할).
- 사건 종류마다 필요한 역할: accept · drop · hold · unhold · (v1.30) unwait · (v1.32) value · (v1.43) effort · (v1.40) request-drop → po. propose → 아무 역할. feedback → 아무 역할((v1.47) 바꿈: 스펙은 po, 아키텍처는 architect 의 것만 피드백으로 처리하고 나머지는 의견으로 받는다). (v1.47) opinion-send · opinion-lane → 아무 역할(의견마다 그 갈래를 정하는 역할인지 처리기가 본다). approve → 그 문서의 역할: proposal → po, spec → 비즈니스 그룹(po 또는 uiux — 한 사람이면 됨), design → architect. (v1.5) reject 도 approve 와 같은 역할(그 문서를 승인할 수 있는 사람이 거절할 수 있다). (v1.8) answer → 그 승인 요청의 답할 역할(기본 po). qa-ack · qa-followup · qa-reclass → 아무 역할. research → architect 또는 po. (v1.9) marketing · marketing-skip → po(Accept 와 같음). 거절 글: `거절: 역할 없음(po)` · `거절: 역할 없음(po 또는 uiux)` · `거절: 역할 없음(architect)` · 역할이 하나도 없는 사람은 `거절: 역할 없음(po 또는 uiux 또는 architect)`.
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

## PO 요청 · 곧바로 구현이 기본(v1.18 · 2026-12-11)
사용자 원문(요지): 「PO에 해당하는 사람이 올린 내용은 기본적으로 프로포즐에서 승인이 필요 없어」 · 「디폴트 값은 스펙 MD와 디자인 MD를 만들지 않고 곧바로 implementation … 구현을 한 후에 … 역으로」 · 「체크된 경우에 한해서 스펙과 md 가 PO와 아키텍트에 의해서 검수가 되어야만 그 다음 임플레멘테이션으로」.
- 수집기는 propose inbox 줄에 `po`(요청자가 「역할」 탭의 PO 인지 — 탭이 비어 owners 검사로 돌면 owners 가 모든 역할)를 적는다.
- `new-change.sh --event-fp` 는 그 줄의 `po` 가 참이면(또는 `--po-request`) proposal.md 「받은 때」 줄 아래에 글자 그대로 `- 요청자 역할: PO(proposal 승인 없이 곧바로 구현)`(textutil.PO_REQUEST_LINE)를 쓴다.
- 수집기는 이 줄이 있는 change 를 읽을 때 proposal 을 자동 승인으로 채운다(`approvals.proposal = {at, group: "PO", by: "PO 요청(승인 생략)", auto: true}` — record.md 에는 쓰지 않음 · 사람 통계에 세지 않음). 그래서 단계 규칙 4 를 건너뛰어 곧바로 「구현 중」, 계획 검토 change 는 spec 차례부터.
  - (2026-12-29) PO 요청 줄은 `- 요청자 역할: PO` 칸의 값으로 알아본다(괄호 안 설명은 달라도 됨). 받은 곳이 채팅인 change 도 proposal 을 자동 승인으로 채운다(`by: "채팅 요청(승인 생략)"`).
- 계획 검토(스펙 · 설계 먼저)는 요청 때 체크한 change(표시 줄)만이다. spec-check 는 더는 표시 줄을 스스로 넣지 않는다(`--hold` 일 때만). 기본 change 는 구현 → 스펙 델타 · design 을 실제에 맞춰 씀 → spec-check(멈추지 않음) → 검수 요청 → Accept 때 archive 로 메인 스펙에 반영.

## 끝난 change 의 피드백(v1.19 · 2026-12-19 — 후속 change 로 이어 감)
요청 원문(PO): 「공장 ㅡ 종료상태가 되어도 피드백은 줄 수 있음」. 반영한 뒤 써 보다가 찾은 고칠 점을 그 change 에 이어서 보낸다. 끝난 change 를 다시 열지는 않는다(되살리기는 범위 밖).
- **대시보드**: 시트 약속 판이 1.19 이상이면 종료 · 버림 change 의 자세히 보기에도 「검수 · 피드백」 칸을 늘 보인다.
  - 단추는 「피드백 보내기」 하나다. Accept · 보류 · 버림은 지금처럼 숨긴다.
  - 단추 위 안내: 「끝난 change(<단계>) — 피드백을 보내면 이 change 를 고치는 후속 change(재작업)로 이어 가요. 이 change 를 다시 열지는 않아요.」 글 칸 안내 글은 「… 끝난 change 라 이 글로 후속 change(재작업)를 만들어요.」
  - 보내는 줄은 진행 중 change 와 같다(종류 `feedback` · 글 그대로).
  - 역할 검사도 같다. 역할이 없는 사람 · 시트에 쓸 수 없는 사람 · 미리 보기는 보기만 한다.
  - 약속 판이 1.19 보다 낮은 시트(옛 수집기)면 예전처럼 끝난 change 에 단추를 그리지 않는다. 지난 사건이 있으면 그 목록만 보인다.
- **수집기**: 그 회차 단계가 종료 · 버림인 change 의 feedback 은 `<상태 폴더>/feedback/<key>.md`(key 의 `/` 는 `__`)의 「## 피드백」에 `- <시각> — <첫 줄>`(둘째 줄부터 들여씀)로 덧붙인다. 작업 트리 · record.md 가 남아 있어도 거기에는 쓰지 않는다. 남은 작업 트리에 쓰면 세 가지가 어긋난다.
  - 버림(닫힌 PR) change 는 change 폴더 파일 시각이 PR 닫힌 때보다 늦어져 단계가 「구현 중」 · 「검수 대기」로 되살아난다(단계 규칙 — 작업 트리가 PR 닫힌 뒤 바뀌었으면 버림이 아님).
  - 끝난 작업 트리에 미커밋이 남아 worktree-cleanup(미커밋이 있으면 지우지 않음)이 그 트리를 건너뛴다.
  - 그 글을 읽을 작업자가 없다.
- 결과: `피드백 받음 — 끝난 change(<종료|버림>) · 후속 change 로 이어 감`.
- inbox 줄: `{"kind": "feedback", "key", "status": "받음", "result", "text", "path"(feedback 파일), "ended": true, "stage": "종료"|"버림", "title", "archivePath"(종료 — 아는 것만), "by"(「역할」 탭 이름, 없으면 계정 @ 앞 — 메일 주소 아님), "source": "대시보드 · <by>"((v1.23) 「영업 받은 사건」 탭의 줄이면 "영업 · <by>"), "fp"(그 받은 사건 줄의 행 지문), "po"(보낸 사람이 PO 인지 — propose 줄의 `po` 와 같은 셈, (v1.23) 「영업 받은 사건」 탭의 줄은 PO 가 써도 거짓), "role"(맞은 역할 — 「역할」 탭이 있을 때)}`. 값이 없는 칸은 싣지 않는다. 진행 중 change 의 feedback 줄은 예전 그대로다(`ended` 없음). events.json 의 그 줄 기록에도 `ended: true` 를 남긴다.
- 보드에 없는 key(그 회차에 읽지 못한 저장소 · 이미 보드에서 빠진 change)는 끝났는지 알 수 없다. 그래서 예전대로 `따로 둠` 으로 받고 `ended` 를 싣지 않는다.
- **오케스트레이터**(software-factory 스킬 4장): `ended` 줄을 받으면 그 change 를 다시 열지 않는다. 피드백 글로 같은 이슈를 판정하고, `new-change.sh --follows <key>`(판정의 `--follows-kind` · `--follows-why`, `--source` 는 줄의 `source`, `po` 가 참이면 `--po-request`)로 후속 change 를 만들어 기본 갈래(곧바로 구현)로 맡긴다. 갈래 · proposal 승인은 대시보드 새 요청(propose)과 같다 — PO 의 피드백이면 proposal 승인을 건너뛰고, 다른 역할의 피드백이면 보드가 PO 의 proposal 승인 차례를 둔다(v1.18 「PO 요청 · 곧바로 구현이 기본」). 버림 change 의 피드백도 같은 길로 간다(되살리고 싶다는 뜻일 수 있어 후속 change 로).
- **사람 통계**: `ended` 피드백은 보낸 사람의 「이슈」로 센다. 「Accept 뒤」 재작업 회차로는 세지 않는다. 재작업은 그 피드백으로 만든 후속 change(`- 고치는 change: <key>`) 하나로 센다(한 재작업을 두 번 세지 않게). 후속 change 를 만들지 않고 답만 했으면 재작업이 아니다(옛 정의 그대로).
- **호환**: 1.18 대시보드는 끝난 change 에 단추가 없어 이 줄을 보내지 않는다. 1.19 대시보드는 시트 약속 판이 1.19 보다 낮으면 단추를 숨긴다. 그래서 배포 순서는 상관없다.

## 요청 장부(v1.20 · 2026-12-19 — 채팅 · 음성 요청도 「요청」 탭에)
사용자 원문(음성 V-1219-04, 받아쓴 말): 「요청한 사항들이 지금 실제 요청에 반영되고 있지 않은 것 같은데, 구글 시트에 보니까 요청 내용에 지금 들어오지 않네, 내가 쭉 이야기했던 사항들」.
그때까지 시트에서 요청을 볼 곳은 「받은 사건」의 propose 줄(대시보드 새 요청)뿐이었다. 채팅(오케스트레이터) · 음성(음성 앞단)으로 맡긴 요청은 change 로 바로 만들어져 「변경」 탭에만 보였다.
**2026-12-18 결정 「음성 줄은 보드(시트 「받은 사건」 · 대시보드 · 통계)에 비추지 않는다」를 이 판에서 바꾼다** — 음성으로 맡긴 요청도 change 를 만들면 「요청」 탭 · 대시보드 「요청」 칸 · 통계(받은 곳 「음성」)에 보인다. 음성 줄을 「받은 사건」 종류로 넣지는 않는다(받은 사건은 그대로 대시보드 사건만). 설계: `openspec/changes/chat-voice-requests-ledger/design.md`.

- **장부는 하나**: 이 맥의 `requests.json`(v1.3 link-request 장부)에 열쇠가 두 갈래다. 새 장부 파일을 만들지 않는다. 장부는 사람이 손으로 고치지 않고 도구(`collect.py link-request` · `collect.py add-request` · `tools/backfill-requests.py`)로만 쓴다(잠금은 모두 actions.lock).
  - 지문(40자 16진) — 대시보드 새 요청(「받은 사건」 propose 줄) · 조사 채택(scout-adopt)을 만든 change 에 이은 것. 예전 그대로.
  - 번호 — `--event-fp` 없이 만든 change 의 요청: `{"id", "via", "source", "sentAt", "by", "po", "text", "textHash", "key", "keys", "at", "from": "new-change"|"backfill"}`.
    - 번호 꼴: 음성 = 받은 곳의 접수 번호 그대로(`V-MMDD-NN` — 음성 앞단만 매기고 장부는 스스로 매기지 않음), 채팅 = `C-MMDD-NN`, 지문 없는 대시보드(끝난 change 피드백의 후속 change 등) = `D-MMDD-NN`, 그 밖(접수 번호 없는 음성 · 조사 포함) = `E-MMDD-NN`(MMDD = 받은 때의 한국 날짜, NN = 그날 그 머리 글자의 다음 순번).
    - 같은 요청에 key 쌓기: 같은 접수 번호(음성), 또는 같은 날 · 같은 갈래 · 같은 요청 글(공백을 접은 글의 sha1 앞 16자 `textHash`)이면 같은 번호에 key 를 덧붙인다. 요청 글을 change 마다 다르게 나눠 썼으면 `--id <번호>` 로 앞 번호에 잇는다.
    - 한 change 는 요청 하나에서 왔다: 이미 다른 요청(지문 · 번호)에 이은 key 는 건너뛴다(종료 코드 0 · 「이미 다른 요청에 있음: <key>(<번호 또는 지문 앞 8자>…)」). 모든 key 가 이미 있으면 「이미 있음」 — 여러 번 불러도 장부는 같다.
  - 원문 · 받은 때 · 받은 곳은 그 change 의 proposal.md 「## 요청」에서 읽는다(뜻은 읽지 않음): 인용 블록(`> …` — 겹친 인용 표시도 뗌)이 원문, `- 받은 때: <YYYY-MM-DD HH:MM> · 받은 곳: <곳>` 줄이 받은 때 · 받은 곳, PO 요청 줄이 `po`. 원문은 2000자까지(넘으면 자르고 `…`), 메일 · 전화 · 비밀값 꼴은 가린다.
  - 요청자(`by`): `--requester <이름>`(「역할」 탭 이름 — 메일 주소면 new-change.sh 가 거절) > 채팅이거나 PO 요청 줄이 있으면 `PO`(이 맥의 PO 가 직접 맡긴 것 — v1.17 · v1.18 과 같은 뜻) > 지문 없는 대시보드면 받은 곳의 이름 > 빈칸(예: `mcp:` 로 들어와 PO 요청이 아닌 음성 줄). 이 칸은 「누가」이고 「어느 경로」는 받은 곳 칸이다 — 사람 통계의 요청자(채팅 → 「채팅」, 음성 → 「음성」)는 예전처럼 경로 단위로 센다.
- **`collect.py add-request --proposal <proposal.md> --key <약칭>/<이름> [--key …] [--requester <이름>] [--id <번호>] [--origin new-change|backfill] [--dry-run]`**: 위대로 한 줄(또는 덧붙임). 종료 코드 0 넣음 · 덧붙임 · 이미 있음, 2 꼴 틀림(key · 「## 요청」 · 받은 때 줄 · 번호 꼴 · proposal 을 못 읽음). 시트 · 저장소는 건드리지 않는다 — 다음 회차(1분 안)에 「요청」 탭에 보인다.
- **`new-change.sh`**(공용 도구 — 들일 패치 `tools/change-tools/new-change.sh.requests-ledger.patch`): `--event-fp` 가 없으면 change 를 만든 뒤 `add-request --proposal <그 proposal.md> --key <약칭>/<이름>` 을 부른다. collect.py · 약칭은 `--event-fp` 와 같은 방법(`--board` > `CHANGEBOARD_COLLECT` > launchd plist · repos.json 에서 같은 저장소)으로 찾는다. 새 인자 `--requester <이름>` · `--request-id <번호>` · `--no-ledger`(요청이 아닌 change). 그 collect.py 가 `add-request` 를 모르면(v1.19 까지) 건너뛰고 손으로 할 명령을 찍는다. 등록 저장소가 아니면 남기지 않는다. 실패해도 change 만들기는 성공(경고만). `--event-fp` 가 있으면 예전처럼 link-request 만(번호 열쇠를 만들지 않음).
- **음성 「질문」**(음성 앞단 voice-inbox 의 `kind: "question"`)은 요청이 아니다 — change 를 만들지 않으므로 new-change.sh 를 거치지 않고 이 장부에 들어오지 않는다(답은 음성 · 「질문」 탭). 오케스트레이터가 질문을 change 로 만들기로 하면 그때는 new-change.sh 를 거치므로 요청으로 남는다(받은 곳은 그 접수 번호). 채팅 질문(`qa.py new --source 채팅`)도 「질문」 탭에만.
- **되살리기(한 번)** `tools/backfill-requests.py [--date YYYY-MM-DD | --since YYYY-MM-DD] [--via 채팅,음성] [--apply]`: 수집기의 마지막 스냅숏 「changes」(열린 change + 30일 안에 끝난 change) 가운데 그날 만든 것의 proposal.md(작업 트리 → main 체크아웃의 archive · change 폴더 → 이 맥에 있는 `origin/main` · 가지의 git 기록 — 가져오기는 하지 않음)를 읽어, 받은 곳이 고른 갈래(기본 채팅 · 음성)인 것을 `add-request` 와 같은 셈(`origin` = backfill)으로 넣는다. `--apply` 가 없으면 넣을 것만 보인다. 이미 장부에 있는 key 는 건너뛰므로 여러 번 돌려도 같다. proposal 을 찾지 못한 change 는 까닭과 함께 찍는다.
- **탭 「요청」 칸**: 번호 · 받은 때 · 받은 곳 · 요청자 · 요청 · change · 결과.
  - 줄 = 지문 장부의 대시보드 새 요청(events.json 의 propose · scout-adopt 처리 기록 — scout-adopt 는 새 요청을 낸 것만) + 번호 장부의 줄. 받은 때(대시보드는 A 칸 `sentAt`)가 365일 안인 것만, 받은 때 늦은 것부터.
  - 번호 = 번호 장부의 번호(대시보드 줄은 빈칸). 받은 때 = ISO(+09:00).
  - 받은 곳 = `대시보드` · `채팅` · `음성 · V-MMDD-NN` · `조사 · R-MMDD-NN`(조사 채택) · 그 밖은 받은 곳 글 그대로(예 `화면 녹화(채팅 방)`). 지문 없는 대시보드 줄도 `대시보드`.
  - 요청자 = 대시보드 줄은 inbox propose 줄 source 의 이름(「역할」 탭 이름으로 맞춤 — 메일 주소 아님), 번호 줄은 `by`(「역할」 탭 이름으로 맞춤, `PO` 는 그대로).
  - 요청 = 원문(대시보드 줄은 inbox propose 줄의 글 — 메일 · 전화 가림, 2000자까지. 글 없이 첨부만 보낸 요청은 `(글 없음 — 첨부 음성 1 · 파일 2)`).
  - change = 이은 key(줄마다 하나). 결과 = 「받은 사건」 처리 결과 칸과 같은 글(`change 만듦 — <key> · <key>` · `접수 — change 로 만드는 중` · `접수 — 저장소 배분 대기` · `질문 Q-… 으로 접수` · `실패: …` · `거절: …`), 번호 줄은 `change 만듦 — <key들>`.
  - 사람 통계와 같은 받은 곳 갈래(`textutil.source_via`) — 대시보드 · 채팅 · 음성 · 조사 · 그 밖.
- **대시보드**: 위 「대시보드」의 (v1.20) 항목(「요청」 칸).
- **호환**: 번호 열쇠는 옛 수집기(v1.19 까지)가 읽지 않는다 — 처리 결과 · 사람 통계 · 조사 채택이 모두 지문으로 찾기 때문이다. 그래서 장부에 먼저 넣어도(되살리기) 옛 수집기가 틀리지 않는다. 1.19 대시보드는 「요청」 탭을 읽지 않고, 1.20 대시보드는 시트 약속 판이 1.20 보다 낮거나 탭이 없으면 칸을 숨긴다 — 배포 순서는 상관없다. 공용 new-change.sh 는 수집기를 올린 뒤에 패치하면 바로 쓰고, 먼저 패치해도 경고만 남긴다.

## 계획 검토(v1.3)
- 표시 줄(글자 그대로, 앞뒤 빈칸만 무시): `- 계획 검토: 먼저(스펙 · 설계 승인 뒤 구현)` — `new-change.sh --review-plan` 이 proposal.md 「## 요청」 절의 `- 받은 때: …` 줄 바로 아래에 쓴다. 수집기(`collector/changeboard/textutil.py` `PLAN_REVIEW_LINE`)와 new-change.sh(`PLAN_REVIEW_LINE`)가 이 글자를 따르고, `collector/tests/test_newchange.py` 가 둘을 견준다.
- 끝나는 때: 위 「역할 · 문서 승인」의 세 승인(proposal by PO · spec by 비즈니스 · design by 아키텍트)이 record.md 「## 승인」에 모이면. 그 전까지 「계획 검토」(작업 중 · 검수 대기 대신). (v1.5) 「계획 검토」 대신 승인 안 된 첫 문서의 단계(「접수」 · 「proposal 검토」 · 「spec 검토」 · 「design 검토」), 끝나면 「구현 중」.
  - (설계 메모) 승인만 있는 record.md 는 「기록」으로 치지 않는다(단계 규칙 3 · 6 보충) — 계획 단계에서 승인 줄 때문에 record.md 가 생겨도 「검수 대기」로 바뀌지 않게.
  - (v1.3 초안의 plan-ok — 계획 하나를 통째로 승인하던 종류 — 은 문서마다 승인하는 approve 로 바뀌었다. plan-ok 줄은 「모르는 종류」.)
- 계획을 고쳐 달라는 말은 approve 가 아니라 feedback 으로 보낸다(그대로 「계획 검토」에 남음). (v1.5) 또는 그 문서를 거절(reject — 까닭 필수)한다 — 그 문서의 검토 단계에 남고 작업자에게 까닭이 간다.

## 검수 요청(v1.3 보충 · 2026-12-06)
Accept 는 「검수 대기」에서만 받는다. 「검수 대기」를 아는 법은 저장소마다 다르다.
- PR 이 있는 change: PR 이 열려 있고 초안이 아님(단계 규칙 2 — 예전 그대로). 이 줄과 상관없다. (2026-12-30) 단, 피드백으로 「구현 중」이 된 뒤에는 PR 이 있어도 이 줄을 새로 써야 돌아온다.
- PR 이 없는 change(원격 없는 저장소 — 이 보드 저장소 등 — 와 원격 있는 저장소의 코드 없는 change): record.md 에 아래 줄이 있을 때만. record.md 가 있다는 것만으로는 아니다(작업 중에도 쓴다).
  - 줄(글자 그대로, 앞뒤 빈칸만 무시): `- 검수 요청 · <YYYY-MM-DD HH:MM>` — 앞 글자 `- 검수 요청 · ` 로 견주고 뒤에 글이 있어야 한다. 코드 울타리(```) 안의 줄은 보지 않는다(설명에 예로 적은 줄). 여러 줄이면 마지막.
  - 쓰는 이: 일을 마친 오케스트레이터. `.claude/tools/change/review-request.sh <change 폴더> [--at "YYYY-MM-DD HH:MM"]` 가 record.md 끝에 `## 검수 요청` 절과 이 줄을 쓴다(있던 줄 · 절은 지우고 새로 — 줄은 늘 하나, record.md 가 없으면 `# 기록 — <이름>` 머리와 함께 만듦). 커밋하지 않는다 — 작업 커밋에 넣거나, 원격 없는 저장소의 Accept 가 change 폴더 안 미커밋 파일을 archive 커밋에 함께 넣는다.
  - (2026-12-07 보충) review-request.sh 는 줄을 쓰기 전에 그 저장소 `openspec/` 의 임시 사본에서 `openspec archive <이름> --yes` 를 미리 돌린다. 멈춤 신호(위와 같은 글자)가 나오거나 change 폴더가 남으면 스펙 이름 · ✗ 줄 · 고칠 곳을 stderr 에 찍고 종료 코드 2 — 줄을 쓰지 않는다. 실제 파일은 바꾸지 않는다. openspec CLI 가 없으면 알리고 예전처럼 쓴다. `--clear` 는 미리 보지 않는다.
  - (v1.6) change 폴더에 `deploy.json` 이 있으면 review-request.sh 가 archive 미리 보기보다 먼저 본다(아래 「운영 반영」): 꼴(수집기 `parse_deploy` 와 같은 규칙 · 같은 까닭 글) · 운영 SQL 파일과 확인 질의 파일이 저장소에 있는지 · 결과 표시 낱말(`DEPLOY_SQL_MARKS` = 수집기 `deploys.SQL_MARKS`)이 없는지 · 운영 SQL 이 두 번 돌려도 되는 꼴인지(도구 꼴만 — `create … if not exists` · `create or replace` · `drop … if exists` · `add column if not exists` · `insert … on conflict`(또는 `where not exists`) · 이름 있는 제약은 먼저 `drop constraint if exists`, do 블록 · 함수 본문 안은 보지 않음) · 확인 질의가 `raise exception` 을 가지고 바꾸는 문장이 없는지. 실패하면 까닭을 stderr 에 찍고 종료 코드 2 — 줄을 쓰지 않는다. 통과하면 「Accept 하면 운영에 나가는 것」을 한 줄로 찍는다. git 에 아직 없는 파일 · 확인 질의 없는 운영 SQL 은 알리기만 한다. 이 맥 설정이 있는지는 보지 않는다(설정은 Accept 때 수집기가 본다). `collector/tests/test_deploy_precheck.py` 가 수집기와 견준다.
  - 다시 일을 시작하면(피드백을 받아 고칠 때 등) `review-request.sh <change 폴더> --clear` 로 지운다 → 다음 회차에 「작업 중」((v1.5) 「구현 중」). (2026-12-30) 검수 대기에서 피드백을 받은 것이면 저절로 「구현 중」이 되므로 지우지 않아도 된다.
  - 수집기(`collector/changeboard/textutil.py` `REVIEW_REQUEST_PREFIX` · `review_requested`)와 review-request.sh(`REVIEW_REQUEST_PREFIX`)가 이 글자를 따르고, `collector/tests/test_newchange.py` 가 둘을 견준다.
- 계획 검토가 끝나지 않은 change 는 이 줄이 있어도 「계획 검토」(위 절이 먼저). (v1.5) 문서 차례의 검토 단계. spec · design 거절이 걸린 change 도 이 줄이 있어도 「구현 중」.

## 검수 대기에서 받은 피드백(2026-12-30 — 「구현 중」으로 돌아감)
「검수 대기」 change 가 피드백(시트 · 로컬 사건 · 음성 검토 · 자동으로 정한 답 「바꾸기」와 `ask.py change`)을 받으면 그 회차에 「구현 중」이 되고, **다시 검수를 요청해야** 「검수 대기」로 돌아온다. PR 이 있든 없든 같다.
- 기록: `events.json` 맨 위 `returned` = `{"<key>": [{"at": 보낸 때, "got": 처리한 때, "request": 그때의 검수 요청 줄 값(없으면 ""), "by", "fp"[, "undone": {"at", "by"}]}]}`. 고치는 쪽은 `ActionsLock` 을 잡는다. record.md 의 검수 요청 줄은 지우지 않는다.
- 풀림: 적어 둔 값보다 늦은 검수 요청 줄(값이 없었으면 처리한 분과 같거나 늦은 줄). 커밋 · CI 통과 · `--clear` · 문서를 못 읽음 · 옛 사본의 이른 줄로는 풀리지 않는다. 줄이 분까지만 적히므로 앞 요청과 같은 분에 다시 요청하면 풀리지 않는다 — 1분 뒤 다시 요청한다.
- 적지 않는 것: 구현 중 · 검토 · 병합 실패 · 끝난 단계에서 받은 피드백, Accept 가 진행 중일 때의 피드백, 「질문하기」. 이 기록이 없는 옛 피드백은 단계를 바꾸지 않는다.
- 지움: 풀렸거나 change 가 끝나면 그 회차에 지운다. 꼴이 깨진 기록은 읽을 때 버린다(회차는 멈추지 않는다). `events.json` 을 통째로 잃으면 돌아가 있던 카드가 검수 대기로 보인다 — `review-request.sh --clear <change 폴더>` 로 거두거나 피드백을 다시 보낸다.
- 오케스트레이터: inbox 의 feedback 줄에 `returned: true` 가 있으면 고친 뒤 PR 이 있는 change 도 `review-request.sh <change 폴더>` 를 부른다. `voice/bin/review-feedback` 의 결과 JSON 에도 `returned` 가 있다.
- 질문이었으면: `python3 tools/feedback-undo.py <약칭>/<이름> [--pick N] [--by <누구>]`. 그 피드백만 취소하고, 다른 것이 없으면 원래 검수 요청 시각 그대로 「검수 대기」로 돌아온다. 인자 없이 부르면 걸린 피드백 목록. 끝 코드 0 · 1(걸린 것이 없음) · 2(인자 · 골라야 함).
- 작업 진행: 돌아가 있는 동안 `stale` 은 마지막 움직임과 피드백을 보낸 때 가운데 늦은 쪽부터 세고, `now` · `plan` 은 피드백 뒤의 것만이다.
- 단계 기록: 돌아가 있는 줄에는 넷째 값 `"피드백"` 이 붙고, 통계는 그 줄을 「검수 대기」로 읽는다(돌아간 것만으로 재작업 · 재검수가 늘지 않게).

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
  - `prod_sql`: 저장소 뿌리 기준 상대 경로의 `.sql`(`..` · 절대 경로 · 빈칸 안 됨). **두 번 돌려도 되는 SQL** 만(수집기는 장부로 같은 내용을 다시 돌리지 않지만, 장부를 잃거나 파일을 고치면 다시 돈다). `verify` 는 읽기만 하는 확인 질의 — 틀리면 do 블록에서 `raise exception` 으로 실패해야 한다(select 만으로는 늘 성공). 두 파일 모두 결과 표시 낱말(`Success` · `No rows returned` · `ERROR` · `error:` · `Failed`)을 쓰지 않는다 — 주석 · 글자에도(운영 SQL 도구 출력에서 결과를 가릴 수 없음).
  - `homepage`: 홈페이지 저장소의 가지(main · master · HEAD 는 안 됨). `k8s_prs`: `owner/repo#번호`(이 맥 설정의 허용 목록 안 — 기본 `example-org/app-k8s`). `deploy_check`: 병합 커밋의 배포 실행(GitHub Actions 워크플로 이름)이 성공했는지, `url` · `bundle_text` 가 있으면 운영 페이지(와 그 페이지가 싣는 JS)에 그 글이 있는지까지. 원격 없는 저장소에는 쓰지 않는다. 항목은 모두 20개까지.
  - 대시보드: repos.json 저장소 항목의 `"dashboard": "<폴더>"`(지금은 보드 저장소의 `dashboard`) — 그 폴더를 바꾼 change 는 deploy.json 이 없어도 대시보드 반영이 저절로 붙는다(홈페이지 `<dashboard.dir>/` 에 빌드해 올림).
- 이 맥 설정 `<설정 폴더>/deploy.json`(커밋하지 않음): `{"prod_sql": {"<저장소 약칭>": {"project_ref": "…"}}, "sql_runner": "~/.claude/tools/notes/run_prod_sql.py", "sql_python": "/usr/bin/python3", "cdp": "http://127.0.0.1:9400", "homepage": {"repo": "<홈페이지 메인 체크아웃>", "worktree": "(기본 <상태 폴더>/deploy/homepage)", "remote": "origin", "branch": "main"}, "dashboard": {"client_id": "…apps.googleusercontent.com", "domain": "example.com", "base": "/factory/", "dir": "factory", "legacy_dirs": ["change-board"], "sheet_id": "(기본 sheet.json)"}, "k8s_repos": ["example-org/app-k8s"]}`. 필요한 칸이 없으면 그 항목이 있는 Accept 만 `실패: 반영 준비 — …` 로 멈춘다(아무것도 바꾸기 전).
  - (2026-12-20 dashboard-factory-url) 대시보드 주소는 `https://www.example.com/factory/`(「소프트웨어 공장」). `dashboard` 의 `base` · `dir` 기본값이 `/factory/` · `factory` 다(이 맥 설정에 옛 값 `/change-board/` · `change-board` 가 적혀 있으면 새 값으로 바꾼다). 옛 주소 `/change-board/` 는 `legacy_dirs`(기본 `["change-board"]`)에 든 폴더로, 배포 때마다 비우고(아이콘만 남김) **넘김 페이지**(`index.html` — 쿼리 · `#` 를 붙여 `/factory/` 로 `location.replace` + meta refresh + 링크) · **마지막 `sw.js`**(설치되면 스스로 등록을 풀고 옛 `change-board-` 캐시를 지우고 열린 창을 새 주소로 넘김) · `manifest.webmanifest` 만 쓴다. 새 판 서비스 워커의 캐시 접두사는 `software-factory-`(같은 출처에서 옛 워커가 `change-board-` 캐시를 지우므로 겹치지 않게). 저장소 이름 · 로컬 · 장부 경로(`<상태 폴더>`)는 그대로. Accept 전 확인: ① 이 맥 `deploy.json` 의 `dashboard.base` · `dir` 을 새 값으로(옛 값이 남으면 넘김이 건너뛰어짐) ② Google OAuth 클라이언트를 redirect 방식(iOS 홈 화면 앱)으로 쓰면 「승인된 리디렉션 URI」에 `https://www.example.com/factory/` 추가(팝업 방식은 출처가 같아 변화 없음). `legacy_dirs` 는 폴더 이름 하나만 받는다.
- 차례(1분 회차마다 한 걸음 — accept 상태 기계에 `pre` · `post` 걸음이 더해짐):
  1. 확인 걸음 끝에 deploy.json 을 읽어 항목을 고정하고(그 뒤 deploy.json 이 바뀌어도 이 Accept 는 고정한 목록대로) 읽기만으로 미리 본다 — 이 맥 설정 · 운영 SQL 파일 · 홈페이지 가지 · 대시보드 빌드 도구 · k8s PR(허용 목록 · 닫히지 않음). 틀리면 `실패: deploy.json — <까닭>` · `실패: 반영 준비 — <까닭>`.
  2. **병합 전**(병합 바로 앞): 운영 SQL(파일마다 적용 → 확인 질의, cdp Chrome 의 DB 콘솔 SQL 편집기 — `run_prod_sql.py`) → (대시보드를 바꾼 change 면) 홈페이지 가지 + 대시보드 push. 보드 자신을 고치는 change 는 대시보드를 main 병합보다 먼저 올린다. 하나라도 실패하면 **병합하지 않고** 멈춘다.
     - (2026-12-30 dashboard-publish-merged-main) 대시보드는 가지가 아니라 **지금 main 과 그 change 를 합친 결과**로 만든다. 합쳐지지 않으면 `실패: 충돌 — …` 로 멈추고 올리지 않는다. 게시 → 병합은 한 번에 change 하나씩이고, 뒤의 것은 `진행 중 — 앞선 대시보드 반영이 끝나기를 기다림(<key>)`. 병합 바로 앞에서 게시된 판이 아직 「지금 main + 이 change」인지 보고 아니면 다시 게시한다.
     - **맞추기**: 회차 끝에 반영 중인 Accept 가 없고 게시된 판이 병합된 main 과 다르면 main 으로 한 번 게시한다(홈페이지 커밋 「change 보드 대시보드 — main(<sha7>)」). Accept 없이 main 에 들어간 것 · 병합 앞에서 멈춘 것 · 손으로 올린 옛 판이 여기에 든다. 견주는 것은 장부 `dashboard.json`(상태 폴더)의 git tree 둘이라, 같으면 빌드도 네트워크도 없다. 실패는 기록만 하고 10분(`config.DASHBOARD_RETRY_SEC`) 뒤나 main · 홈페이지가 바뀐 뒤에 다시 한다.
     - `dashboard/` 의 빌드 도구는 그 폴더 밖의 파일을 읽지 않는다(폴더만 꺼내 만든다).
  3. 병합(또는 원격 없는 저장소의 main 합치기 · 코드 없는 change 의 archive) — 예전과 같다.
  4. **병합 뒤**: 홈페이지 가지 push(대시보드가 없을 때) → 배포 확인(병합 sha 의 실행이 15분 안에 보이고 60분 안에 성공 · 번들 글) → k8s PR(초안이면 `gh pr ready` → CI · 병합 가능 기다림 → `gh pr merge --merge --match-head-commit`). (v1.18 · 2026-12-12) k8s PR 은 배포 확인 **뒤** — 병합 커밋의 배포 워크플로가 k8s 저장소에 이미지 태그를 push 하는 사이 k8s PR 을 병합하면 그 push 가 「rejected — fetch first」로 실패했다. 배포 확인이 없으면 병합 바로 뒤.
  - 홈페이지 push: 수집기 전용 작업 트리(홈페이지 메인 체크아웃이 아님 — 다른 사람의 미커밋 작업을 건드리지 않음)에서 원격 main 을 받아 가지마다 `merge --no-ff` → (대시보드면 빌드 · 커밋 「change 보드 대시보드 — <key>(<sha7>)」) → `git push <원격> HEAD:refs/heads/main`(강제 아님). 충돌이면 `merge --abort` 하고 `병합 실패 — 홈페이지 충돌(<가지>)`.
  - 운영 SQL 장부(`prod_sql.json`): 적용하자마자 sha256 을 적어, 같은 내용은 다시 돌리지 않는다(`건너뜀 · 이미 적용함 <때>`) — 회차가 끊겨 다시 와도 두 번 돌지 않는다. 결과는 도구 출력의 고정 표시로만 판단한다(`[Success]` · `[No rows returned]` 만 성공, 편집기에 들어간 글자 수가 파일과 다르면 실패, 9400 가 없거나 로그인 화면이면 실패).
- 걸음 글(「받은 사건」 처리 결과 · 사건 진행 칸): `진행 중 — 병합 전 반영 차례(운영 SQL 078_x.sql)` → `진행 중 — 운영 SQL 078_x.sql 적용 · 확인 끝 · 병합할 차례` → (병합) → `진행 중 — 병합됨 1a2b3c4 · archive … · 병합 뒤 반영 차례(k8s PR #16)` → `진행 중 — 병합됨 … · k8s PR #16 병합 기다림(CI)` → 끝 `병합됨 1a2b3c4 · archive … · 반영됨 — 운영 SQL 078_x.sql · k8s PR #16 · 홈페이지 5b7856e(가지 1) · 배포 성공 · 번들 확인`. 멈춤은 위 표 「accept(v1.6 운영 반영)」. **병합 뒤에 멈추면** 결과 끝에 ` · 코드는 병합됨 <짧은 sha>` — 코드는 이미 main 에 있으니 남은 항목은 사람이 마무리한다(다시 Accept 하지 않음 — 아래 「배포 실행 다시 보기」 하나만 예외). 병합 전에 멈추면 고친 뒤 다시 Accept 한다(이미 적용한 운영 SQL 은 장부로 건너뜀).
- (2026-12-25 deploy-recheck) **배포 실행 다시 보기**: 병합 뒤 배포 확인이 **실행 결론**(`failure` · `cancelled` · `timed_out` … — success 말고)으로 멈춘 accept(`실패: 배포 실행 <결론>(<실행 주소>) · 코드는 병합됨 …`)는 사람이 그 실행을 다시 돌릴 수 있다(`gh run rerun <번호> [--failed]` — 실행 번호는 그대로, 시도만 늘어남). 12-25 notes/process-board-first-workitem-view 는 Actions 「Checkout GitOps repository」의 일시적인 `API rate limit exceeded` 로 failure 가 났고, 다시 돌려 성공했는데도 보드가 실패로 남았다.
  - 수집기는 멈춘 때(`stepAt`)부터 24시간(`config.DEPLOY_RECHECK_SEC`) 동안 **그 실행 하나**를 5분(`config.DEPLOY_RECHECK_EVERY_SEC` = GitHub 읽기 주기 · 읽기 실패도 이 간격)에 한 번 `gh api repos/<저장소>/actions/runs/<번호>`(마지막 시도) 로 읽는다 — 그런 항목마다 회차당 많아야 한 번. 실행 번호는 항목의 `runId`(12-25~ `gh run list` 의 `databaseId`), 없는 옛 기록은 기록한 실행 주소 `https://github.com/<그 저장소>/actions/runs/<번호>`. 답의 `head_sha` 가 병합 sha 가 아니면 아무것도 바꾸지 않는다.
  - 마지막 시도가 **성공으로 끝남** → 그 배포 확인 항목을 이어 가게 하고 accept 를 `post` 걸음으로 다시 열어 같은 회차에 한 걸음 민다: 항목 `끝 · 배포 성공(다시 실행 · <그 시도가 끝난 때 MM-DD HH:MM>)`(번들 글이 있으면 평소처럼 번들 확인 · 기다림 · 10분 넘으면 `실패: 운영 번들에 …`), 남은 항목(k8s PR — 배포 확인 뒤)은 평소 관문 그대로 이어 가고, 끝 결과 `<병합 결과> · 반영됨 — … · 배포 성공(다시 실행 · <MM-DD HH:MM>)`(「받은 사건」 결과 칸 · 사건 진행 칸 · 스냅숏 `action` · `deploy`). inbox 에 accept 한 줄(끝이면 「병합」, 남은 항목이 있으면 「진행」) — 그 뒤는 평소 걸음과 같다.
  - **다시 실행 중**(마지막 시도가 끝나지 않음) → 멈춤 그대로, 그 항목 메모만 `배포 다시 실행 중(<N>번째 시도 · <실행 주소>)`(상태 `실패`). **다시 실패** → 멈춤 그대로, 메모 `실패: 배포 실행 <결론>(<실행 주소>)`. 둘 다 inbox 에 쓰지 않는다. 읽기 오류는 로그만(읽기 오류 수로 세지 않음).
  - 다시 보지 않는 것: 배포 실행이 보이지 않음 · 실행 시간 초과(60분) · 운영 번들 없음 · 병합 전 멈춤(운영 SQL · 홈페이지 충돌 …) · 그 밖의 모든 멈춤 · 보류 중인 change · 멈춘 지 24시간 지난 것. 다른 관문은 그대로다. 실행을 새로 만든 경우(새 커밋 · 손으로 workflow_dispatch — 실행 번호가 다름)는 보지 않는다.
- 시트 「변경」의 「반영」 칸 · 스냅숏 `deploy` 는 위 「칸 값 형식」 · 「스냅숏 JSON」.
- dry-run(`--dry-run`)은 반영 걸음도 읽기만 하고(운영 SQL 도구를 부르지 않음 — `--dry` 도 아님) 바꾸는 일 앞에서 멈춘다.

## 승인 요청(v1.8 · 2026-12-07 — 작업자가 하기 전에 묻기)
작업자(오케스트레이터)가 push · 병합 · 배포 · 운영 SQL · 지우기 · 결정처럼 사람의 승인이 필요한 일을 하기 전에 묻고, 사람은 대시보드(또는 채팅)에서 답한다. 수집기는 답을 전하기만 하고 일은 작업자가 한다.

- 도구 `tools/ask.py`(설치: `.claude/tools/change/ask.sh` → `python3 <보드>/tools/ask.py "$@"`). 종료 코드 0 됨 · 2 인자 틀림 · 3 상태가 맞지 않음 · 모르는 번호 · 4 비밀값 꼴.
  - `ask.py new --title "<한 줄>" (--body "<마크다운>" | --body-file <파일>) [--kind push|merge|deploy|sql|delete|decide|other] [--change <저장소 약칭>/<이름>] [--role PO|UI/UX|아키텍트] [--from <올린 쪽>]` → 번호 `A-MMDD-NN`(한국 시각 그날 순번)을 출력. 본문 견본(네 줄): `- 무엇을: …` · `- 왜: …` · `- 영향(어디가 바뀌나): …` · `- 되돌리는 법: …`. 답할 역할 기본 PO, 올린 쪽 기본 「오케스트레이터」(역할 이름 — 계정 이름은 쓰지 않음).
  - `ask.py list [--open]` · `ask.py answer <번호> --decision 승인|거절|의견 [--text …] --by chat`(사람이 채팅으로 답했을 때 — 대시보드 답과 같은 기록 · inbox 줄, 답한 사람 「채팅」) · `ask.py done <번호> --result "…"` · `ask.py fail <번호> --result "…"`(답을 받아 처리한 뒤 한 번) · `ask.py cancel <번호> --reason "…"`(답 기다림일 때만).
  - 비밀값 · 토큰 · 메일 주소 · 전화번호 꼴이 제목 · 본문 · 글에 보이면 받지 않는다(종료 코드 4, `거절: <꼴> 꼴이 보임 — 받지 않음(값을 빼고 다시)`).
  - 쓰고 나면 수집기를 깨운다: 주기 실행 방법에 맞는 명령(`changeboard/scheduler.kick_cmd`, 2026-12-19) — 맥 `launchctl kickstart gui/<uid>/local.changeboard.collector`(`-k` 없이 — 도는 회차는 끊지 않음) · 리눅스 systemd 타이머 `systemctl --user start --no-block <라벨>.service` · Windows `schtasks /Run /TN <라벨>` · crontab 은 깨우지 않음. 실패하거나 깨우지 않아도 1분 안에 저절로 돎. 시험은 `CHANGEBOARD_NO_KICK=1`.
- 탭 「승인 요청」 칸: 번호 · 올린 때 · 올린 쪽 · change · 종류(push · 병합 · 배포 · 운영 SQL · 지우기 · 결정 · 기타) · 제목 · 내용 · 답함(예 · 아니오) · 답(기다림 · 승인 · 거절 · 의견 · 취소) · 답한 때 · 답한 사람(`<역할> · <표시 이름>` — 승인 줄과 같은 방식, 채팅이면 `채팅`) · 답 글 · 처리(대기 · 처리함 · 못 함, 답 전 `—`) · 처리 결과 · 처리한 때 · 답할 역할(PO · UI/UX · 아키텍트). 줄 순서: 답 기다림(새것 먼저) → 나머지(새것 먼저).
- 받은 사건 `answer`: key = 번호, 글 첫 줄은 약속 낱말 `decision=approve` · `decision=reject` · `decision=comment`, 그 아래 줄은 답 글(뜻은 읽지 않고 그대로 전함 · 의견은 글 필수). 수집기는 번호가 있는지 · 아직 기다림인지 · 보낸 사람이 그 요청의 답할 역할인지만 본다. 먼저 온 답 하나만 받는다(대시보드 · 채팅 어느 쪽이든) — 늦은 답은 `거절: 이미 답함(<답> · <때>)`.
  - 받으면 asks.json 의 답 · 답한 때 · 답한 사람 · 답 글을 채우고 inbox `{"at","kind":"answer","key":"A-…","status":"승인","result":"승인 — <제목>","decision":"승인","text":"<답 글>","title","change","askKind","by":"PO · 하윤","via":"dashboard","role":"po","path":"<record.md 또는 null>"}`(채팅 답은 `"via":"chat"` · `"by":"채팅"`). change 가 걸려 있고 작업 트리가 있으면 그 record.md 「## 승인 요청」 절에 `- <답한 때> · <번호> · <답> · <답한 사람> · <제목> · 글: <답 글 첫 줄(가림)>`(커밋하지 않음). 「## 승인」 절 · 그 파싱은 그대로다.
- 대시보드
  - 머리에 종: 답 기다리는 승인 요청 + 질문의 읽지 않은 새 답 수 배지, 문서 제목 앞 `(N)`. 머리 아래 칸 고르기 「변경 · 질문 · 단순 작업 N · 승인 요청 N」(`?space=asks|qa`).
  - 승인 요청 칸: 카드(번호 · 종류 · 답 기다림 · 답할 역할 · 올린 때 · 걸린 change 링크 · 본문 마크다운) · 「승인」 · 「거절」 · 「의견 보내기」(확인 창 — 의견은 글 필수, 승인 · 거절은 덧붙일 말 선택) → `answer` 한 줄 → 「처리 중 — 수집기가 1분 안에 작업자에게 전해요」(받은 사건으로 정해 다시 읽어도 남음). 「답한 것」(접힘): 답 · 답한 사람 · 답 글 · 처리(처리 대기 · 처리함 · 못 함) · 처리 결과, 취소는 「작업자가 취소했어요」. 단추는 「받은 사건」 쓰기 권한과 그 요청의 답할 역할이 있는 사람에게만 — 아니면 까닭. 미리 보기는 보내지 않는다. 걸린 change 의 자세히 보기에도 같은 카드.
  - 알림: 두 탭만 20초마다 따로 읽는다(1분 전체 읽기와 별개 — 보이는 탭, 또는 「알림 켜기」를 켠 숨은 탭). 이 브라우저가 처음 보는 승인 요청 · 새 답이면 토스트(「보기」 → 그 카드). 「알림 켜기」는 브라우저 알림 권한을 묻고, 켠 동안 같은 것을 시스템 알림으로도 한 번씩 — 탭이 열려 있을 때만(서비스 워커 · 푸시 서버 없음). 막혔으면 「알림 막힘」.

### 질문 동기화(2026-12-29 — 채팅에만 남은 질문을 탭으로)
도구 `tools/pending-asks.py`. 오케스트레이터의 감시가 10분마다 불러, 그 세션의 대화 기록에서 사용자 답을 기다리는데 탭에 없는 질문을 헤드리스 Claude(도구 없음)가 고르고 `ask.py new` 와 같은 길로 올린다. 시트의 칸은 바뀌지 않는다.
- 올린 쪽은 「질문 동기화」. 「되돌릴 수 있음」 표시가 없어 자동 진행(아래)의 대상이 아니다(`autoNo` 는 안이 있는 결정이면 `unmarked`). 보안 질문은 비공개로 올린다.
- 사용자의 글은 기록의 `origin.kind = "human"` 과 묻기 도구의 답만. 하위 에이전트 보고 · 작업 알림은 답으로 세지 않는다. 다른 세션의 기록은 읽지 않는다.
- 코드가 보는 것은 꼴뿐이다: 근거 구절이 그 글에 있는지 · 종류 · change 와 Q 번호가 장부에 있는지 · 확신 0.7 이상. 끝난 change 에는 걸지 않는다(걸면 수집기가 곧바로 닫는다). 한 번에 5건까지.
- 상태 `pending-asks.json`(본 자리 · 올린 것 · 올리지 못한 것과 까닭 7일). 실패하면 본 자리를 옮기지 않고, 3번 잇달아 실패하면 한 번 알린다. 모델에 물은 대화 글은 파일로 남기지 않는다.

### 물음과 자동 진행(v1.31 · 2026-12-26 — 작업자의 「물을 것」을 여기서 답한다)
설계: `openspec/changes/question-answer-in-asks/design.md`. 코드: `changeboard/questions.py`.
- **올리기**: `progress_report.py question "<정할 것>" [--why …]` 이 진행 파일의 줄과 함께 승인 요청 하나를 만든다(줄의 `ask` = 번호). `ask.py new` 도 같은 인자를 받는다: `--option '이름 | 장점 | 단점'`(여러 번) · `--recommend N` · `--choices 파일.json`(`[{"q","options":[{"name","pros","cons","recommended"}]}]`, 결정 8개 · 안 2~5개) · `--body-file` · `--doc 파일#절` · `--reversible` | `--irreversible` · `--touches public|money|customer` · `--effect "<고르면 일어나는 일>"`(되돌리기 어려운 물음이면 필수). `question` 은 더해서 `--kind`(기본 decide) · `--role` · `--ask <이미 올린 번호>`.
  - 같은 change · 같은 제목으로 기다리는 것이 있으면 그 번호. 번호 없는 옛 보고는 수집기가 글로 답하는 요청으로 올린다(그 뒤에 손으로 올린 「결정」 요청이 있으면 그것에 잇는다).
- **칸**(「승인 요청」 맨 끝에 덧붙임): 고른 것 · 자동 진행(둘 다 사람이 읽는 글) · 물음 자료(JSON — 대시보드 `parseAskData`). `{"v":1,"choices":[…],"picks":[1,2,0],"effect","doc":{"path","section","text"},"hard":true,"touches":["외부 공개"],"due":"<ISO>","autoNo":"old|hard|kind|none|unmarked|held|off|paused","wait":{"at","by","lost"(보낸 답을 처리하지 못함)},"auto":{"waitedMin"},"changed":[{"at","by","picks","text"}]}` — 없는 것은 뺀다. 안을 더하지 않은 1.31 전의 요청은 세 칸이 빈칸이고 예전처럼 승인 · 거절 · 의견이다. (2026-12-30) 비공개로 올린 물음은 `"private":true` 를 싣는다. 안이 없는 물음이면 `{"v":1,"private":true}` 뿐이고, 화면은 이것만 있으면 자료가 없는 것으로 본다. 저널에서 뺄 때만 쓴다.
- **답**(받은 사건 `answer`): `decision=choose` + 둘째 줄 `picks=1,2,0`(결정마다 · 1부터 · 0 = 글로 답함) + 덧붙일 말 → 답 「고름」. `decision=wait` → 자동 진행만 멈춤(답은 계속 받음). `decision=change` + `picks=…` → 자동으로 정한 것만, 그 change 의 feedback 으로 넘기고 이력에 덧붙임. 역할 검사는 셋 다 그 요청의 답할 역할.
  - 채팅: `ask.py answer <번호> --decision 고름 (--pick N … | --recommended) --by chat` · `ask.py hold <번호>` · `ask.py change <번호> --pick N … [--text …]`.
  - inbox `answer` 줄에 `picks` 와 `text`(고른 것을 풀어 쓴 줄)가 더해진다.
- **자동 진행**: 자격 = 1.31 로 올린 물음 · 종류 「결정」 · 모든 결정에 추천안 · `--reversible` · 닿는 것 없음 · 멈추지 않음. 마감 = 올린 때(보류했다가 재생했으면 재생한 때) + 설정(기본 60분), 화면에 비친 지 10분은 지나야(비친 때 `postedAt` 은 「승인 요청」 탭 쓰기가 끝난 뒤에만 적는다). 구현 중이 아니거나, 보류거나, 앞 작업을 기다려 멈춘(v1.30 `wait`) change 면 시계가 멈추고 그 시간은 세지 않는다. 끝난 change 의 물음은 「취소」로 닫는다. 사건을 모두 처리한 회차에만 본다(시트를 못 읽었으면 하지 않음). 답한 사람 「자동 · 추천안」, inbox `"via":"auto"` · `"waitedMin"` · `"notice":"A-…#auto"`(재시작해도 한 줄).
  - 설정 `<설정 폴더>/auto-answer.json` `{"on": true, "minutes": 60}`. 없으면 켜짐 · 60분, 꼴이 틀리면 하지 않는다. 다음 회차부터 듣는다.
- **대시보드**: 카드 · 목록 행 아래 「답하기 · 16:32 에 추천안으로 — …」, 자세히의 「답할 것」(탭 줄 위의 한 줄이 가리킨다 — 아래 「자세히 보기의 탭」), 승인 요청 칸의 「자동으로 정한 것」과 「바꾸기」. 카드의 「물을 것」은 답이 오면 「답함 … 이어서 진행해요」.
- **이 컴퓨터의 대시보드**: 같은 카드로 답하고 답은 로컬 사건 길의 `answer` 로 간다.
- **AI CTO**(v1.33): 같은 카드로 답하고 답은 로컬 사건 길의 `answer` 로 간다. 말로는 답하지 않는다(화면에서 누름).
- **호환**: 옛 대시보드는 새 칸을 읽지 않고 새 답 「고름」을 글 그대로 보인다. 옛 수집기의 시트에는 세 칸이 없어 새 대시보드가 새 답을 보내지 않는다.

## 질문(v1.8 · 2026-12-07 — OpenSpec 없이 답만 하는 요청)
현황 조사 · 구현 설명 · 반영 확인 같은 질문과, 보드 · 도구 · 정리 같은 단순 작업은 change 를 만들지 않고 「질문」 탭으로 간다. **분류는 오케스트레이터(모델)가 한다** — 수집기 · 대시보드는 글의 뜻을 판단하지 않는다(사람이 「새 요청」에서 고른 종류는 힌트로 전할 뿐).

- 도구 `tools/qa.py`(설치: `.claude/tools/change/qa.sh` → `python3 <보드>/tools/qa.py "$@"`, 종료 코드 · 비밀값 거절 · 수집기 깨우기는 ask.py 와 같음).
  - `qa.py new --kind 질문|단순작업 (--text-file <파일> | --text "…") [--interpret "<해석 한 줄>"] [--from-request <inbox propose 줄의 fp>] [--source 대시보드|채팅] [--follow <앞 질문 번호>]` → `Q-MMDD-NN`. `--from-request` 면 그 새 요청 줄의 처리 결과가 다음 회차에 `<질문|단순 작업> Q-… 으로 접수`(대시보드 접수 대기에 그 질문으로 가는 단추).
  - (v1.9) `qa.py new --kind 마케팅 --change <key> --text …`(채팅으로 받은 홍보 요청 — 그 change 에 정한 것이 있으면 종료 코드 3) · `qa.py fail <번호> --result "까닭"`(접수 · 답하는 중 → 못 함, 어느 분류든) · `ask.py new … --qa <Q-번호>`(승인 요청을 그 항목에 건다 — change 는 그 항목에서 이어받고, 접수면 답하는 중으로).
  - `qa.py start <번호>`(접수 → 답하는 중) · `qa.py answer <번호> (--answer-file <파일> | --answer "…") [--links "<관련 — 커밋 · 주소>"]`(답함) · `qa.py to-change <번호> --change <key>`(실제로는 기능 요청이었을 때 — change 로 옮김) · `qa.py list [--open]`.
- 탭 「질문」 칸: 번호 · 받은 때 · 받은 곳(대시보드 · 채팅) · 분류(질문 · 단순 작업 · (v1.9) 마케팅) · 요청 · 해석 · 상태(접수 · 답하는 중 · 답함 · 확인함 · change 로 옮김 · (v1.9) 안 함 · 못 함) · 답함 · 답(마크다운 — 못 함 · 안 함이면 까닭) · 답한 때 · 관련(`change <key>` · 링크) · 이어진 번호 · 확인한 때 · (v1.9 뒤에 덧붙임) change(마케팅이면 홍보할 change, 옮겼으면 옮긴 change) · 승인 요청(걸린 승인 요청 번호 — `ask.py new --qa`). 줄 순서: 답 기다림(접수 · 답하는 중 — 새것 먼저) → 나머지(새것 먼저).
- 「새 요청」 종류(약속 1.8 시트에서만): 「알아서 · 질문 · 작업」 → propose 글 첫 줄에 낱말 `hint=question` · `hint=task`(예 `review=none hint=question` — 질문 · 작업이면 「계획 먼저」는 닫힘). inbox propose 줄에 `"hint": "question"|"task"`(없으면 빠짐). 오케스트레이터가 내용을 보고 질문 · 단순 작업이면 `qa.py new --from-request`, 기능이면 예전대로 change.
- 받은 사건 `qa-ack`(글 없음) · `qa-followup`(글 = 이어 물을 것, 필수) · `qa-reclass`(글 선택): key = 질문 번호. 수집기는 번호 · 상태만 본다 — 확인함은 답함일 때만(그 자리에서 qa.json 상태 「확인함」 · 확인한 때), 다시 묻기는 답함 · 확인함일 때, change 로 옮긴 것은 모두 거절. inbox `{"at","kind":"qa-ack|qa-followup|qa-reclass","key":"Q-…","status":"확인함|다시 묻기|change 로","result","text","cls":"질문","request":"<요청 첫 줄>","by":"<표시 이름>","sentAt"}`. 다시 묻기는 오케스트레이터가 `qa.py new --follow <앞 번호>` 로, change 로 바꾸기는 change 를 만든 뒤 `qa.py to-change`.
- 대시보드 「질문 · 단순 작업」 칸: 카드(번호 · 분류 · 상태 · 「새 답」 · 받은 곳 · 이어진 번호 · 요청 · 작업자 해석) · 답(마크다운, 읽지 않은 새 답은 펼쳐서 · 관련 링크) · 「확인함」(답함) · 「다시 묻기」(답함 · 확인함, 확인 창 글 필수) · 「change 로 바꾸기」. 진행 중(접수 · 답하는 중) 먼저, 그다음 답이 온 것, 「끝난 것(확인함 · change 로 옮김)」은 접힘. 칸을 보면 새 답을 읽은 것으로 친다(종에서 빠짐). 알림은 승인 요청과 같다.

### 단순 작업 카드(2026-12-29 — 보드와 목록에)
분류 「단순 작업」은 보드와 목록에 카드로도 보인다. 시트의 칸 · 저장하는 값은 바뀌지 않고, 열은 화면이 상태에서 끌어낸다.
- 접수 → 「접수」 · 답하는 중 → 「구현 중」 · 답함 · 못 함 → 확인할 때까지 「검수 대기」 · 확인함 → 「종료」(30일). 다시 요청해 새 번호가 이어받은 것(`이어진 번호`)도 「종료」. change 로 옮긴 것은 그 change 카드만 보인다. 질문 · 마케팅은 보드에 나오지 않는다.
- 카드: Q- 번호 · 「단순 작업」 · 상태 · 걸린 승인 요청의 종. 누르면 자세히(`?open=Q-…`). 「검수 대기」에서는 카드에서 바로 「확인함」(`qa-ack`) · 「다시 요청」(`qa-followup`). Accept · 반려는 없다.
- 화면 이름만 다르다: 답하는 중 = 「작업 중」, 답함 = 「다 됨」, 다시 묻기 = 「다시 요청」.
- 열 개수 · 목록 칩에는 세고, 요약 칸 · 통계 등 change 수에는 넣지 않는다. 유형 · 영향 수준 · 요청자로 거르는 동안은 숨긴다.
- 새 요청이 단순 작업으로 이어질 때 카드는 늘 한 장이다: 이어진 결과(`단순 작업 Q-… 으로 접수`)를 읽기 전에는 요청 카드만(대시보드에서 온 3분 안의 항목), 그 항목을 읽기 전에는 요청 카드가 「단순 작업으로」로 남는다.
- 수집기: 못 한 단순 작업도 `qa-ack` · `qa-followup` 을 받는다. 다른 분류의 「못 함」은 예전처럼 거절한다.
- 「질문 · 단순 작업」 칸은 「진행 중」(새것부터) 아래 「확인할 것」.

### change 카드의 질문하기(v1.25 · 2026-12-20)
PO 가 카드에서 진행 상황을 물으려고 「피드백 보내기」를 쓰면 재작업으로 record.md 에 붙을 뿐 답이 돌아오지 않았다. 카드마다 피드백과 **따로** 「질문하기」를 둔다 — 질문인지 피드백인지는 사람이 단추로 고르고 글의 뜻은 읽지 않는다.
- 받은 사건 `qa-ask`(key = change, 글 = 질문 — 필수). 단계는 가리지 않고(종료 · 버림 포함) 역할은 공장 안 아무 역할. 수집기: 질문 큐에 분류 「질문」 · 받은 곳 「대시보드」 · `change` 칸 = key 인 항목(`queues.new_qa`) → 시트 「질문」 줄(`관련` = `change <key>` · `change` 칸) + inbox `{"at","kind":"qa-ask","key","status":"받음","result","qa":"Q-…","text","title","stage","by","sentAt","row","via":"dashboard"}`. **record.md · 보류 · 작업자는 건드리지 않는다**(재작업 · 보류가 아님).
- 오케스트레이터: `qa.sh start <Q>` → 그 change 의 상태를 **읽기만** 해 → `qa.sh answer <Q> --answer-file …`(못 답하면 `qa.sh fail`). `qa.py new --kind 질문 --change <key>`(채팅에서 change 에 건 질문 — 단순 작업은 못 검) · `--follow` 는 앞 질문의 change 를 이어 받는다. 승인 요청이 필요하면 `ask.py new --qa <Q>`(change 를 그 항목에서 이어받음).
- 로컬 사건 길(v1.22 `LOCAL_KINDS`)도 `qa-ask` 를 받는다(inbox `via: "chat-local"`).
- 대시보드(약속 판 1.25 이상 · 질문 탭 있음): 자세히 「검수 · 피드백」 칸의 「질문하기」(글 필수 확인 창) · 그 아래 이 change 의 질문 카드(답 기다림 먼저 → 답은 펼침 · 「새 답」) — 「질문 · 단순 작업」 칸의 카드와 같고, 거기에는 「질문한 change」 링크가 더해진다. 자세히를 열어 답을 보면 읽은 것으로 친다. 1.23 이하 시트는 칸 없음.
- 칸반 카드 · 목록 행: 승인 요청 종과 같은 자리에 「❓ 답 기다림」(접수 · 답하는 중 · 보냈는데 아직 못 받은 것) · 「💬 답 옴」(답이 왔고 이 브라우저가 아직 안 읽음 — 자세히를 열거나 질문 칸을 보면 사라짐). 누르면 그 change 자세히.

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
- **안전 확인** — worktree-cleanup 스킬 wtclean.py 와 같은 규칙(그 파일은 가져오지 않고 같은 규칙을 discard.py 에 둔다. 그 스킬 config.json 의 keep · link_roots · skip_dirs 등은 있으면 읽기만). 하나라도 걸리면 지우지 않고(보관본도 지움) `정리 남음(<까닭>)` — 아래 「정리 남음」.
  - 주 체크아웃: `.git` 이 폴더 · 등록 저장소 경로 · worktree 목록의 첫 항목 · `.git` 이 `<공통 git 폴더>/worktrees/` 를 가리키지 않음.
  - 잠긴 작업 트리 · 얕은 경로(홈을 품음) · keep 목록.
  - 쓰는 프로세스: `lsof` cwd · 열린 파일, `ps` 명령줄, docker bind 마운트. lsof 가 실패하면 모름 = 지우지 않음.
  - 빌려 주는 링크: 다른 작업 트리 · 홈(깊이 3) 아래 심볼릭 링크가 이 안을 가리킴(node_modules 는 바로 아래 링크만).
  - 안에 다른 작업 트리 · 저장소: 등록 저장소의 작업 트리 · 채워진 서브모듈 · 추적 안 된 폴더 안의 `.git`.
  - 기본 가지: main · master · develop · dev · 저장소 기본 가지.
  - (버림만) 가지 이름이 change 이름과 다름 · 다른 change(종료 · 버림이 아닌 것)가 같은 작업 트리나 가지(열린 PR 가지 포함)를 씀.
- **흔적** `dropped.json` — `{key: {key, title, kind: drop|reject|sweep, at, reason(가림 · 300자), state: removed|kept|none|restored, text, backup, removed, card(지울 때의 카드), docs(문서 행), tryAt(마지막으로 지워 본 때 — 2026-12-19), tries(정리 남음을 다시 본 횟수 — 2026-12-19)}}`.
  - 수집 바로 뒤에: 작업 트리가 사라져 수집에 안 나오는 change 는 이 카드로 「버림」에 30일(`cleanup.text` = `지움 · 보관본 14일`). 지우지 못한 change 는 단계를 「버림」으로 덮고 `정리 남음(…)`.
  - 지운 버림(`removed` · `none`): 버린 뒤(10분 넘어) 다시 나타나 일한 change(PR 다시 열기 · 작업 트리를 새로 만듦) · 종료 · 스펙 반영 대기 · 되살린 것은 덮지 않는다.
  - (2026-12-19) **정리 남음(`kept`)은 버림 결정이 굳는다** — 남은 작업 트리가 버린 뒤에 바뀌어도(버린 줄 모르는 구현 에이전트의 커밋 · 서버가 쓰는 파일) 「버림」으로 덮는다. 풀리는 것은 되살리기 도구(`restored`) · 사람이 다시 연 PR(`pr.state` OPEN) · 종료 · 스펙 반영 대기뿐. 정리 남음인데 수집에 안 나오면(누가 작업 트리를 손으로 지움 · change 폴더가 사라짐) 흔적 카드로 「버림」에 30일(작업 트리가 남아 있으면 `정리 남음(…)` 표시도 그대로, 없으면 표시 없음). 지우기 처리가 고장 나도(예외) 흔적을 `정리 남음(처리 오류 <예외 이름>)` 으로 남겨 단계를 굳힌다.
- **정리 남음 — 다시 지우기(2026-12-19)**: 수집기 회차 뒤(받은 사건 처리 다음 · 끝난 작업 트리 정리 앞)에 흔적이 `kept` 이고 그 회차에 「버림」이며 작업 트리가 남은 change 를 다시 본다. 다시 본 지(`tryAt` — 처음 버림 포함) 5분 안이면 건너뛴다(lsof 가 몇 초 걸림).
  - 안전 확인에 아직 걸리면 흔적의 `text` · `why`(지금 까닭) · `tryAt` · `tries`(횟수)만 고친다 — 보관본을 만들지 않는다. 4번째에 수집기 로그 `경고: 버림 정리를 4번 미룸 — <작업 트리> (<key> · <까닭>)` 한 줄, 그 뒤 288번마다(하루쯤) 한 줄.
  - 걸림이 풀렸으면 처음 버림과 같은 길(보관본 14일 → 안전 확인 → 작업 트리 → 로컬 가지 → 원격 가지 → 흔적). 흔적의 버린 때(`at` — 30일 셈) · 종류 · 까닭은 처음 그대로이고, 보관본의 14일은 지운 때부터. 로그 `버림 정리(다시) <key>: 지움(…) · 보관본 14일 · 보관본 <폴더>`. 그 회차 카드는 `지움 · 보관본 14일`, 다음 회차부터 흔적 카드.
  - 되살린 것 · PR 을 다시 연 것 · 종료 · 스펙 반영 대기는 다시 지우지 않는다. `sweep-dropped.py --apply` 도 같은 흔적 규칙(앞 흔적이 정리 남음이면 버린 때 · 종류 · 까닭을 그대로)을 쓴다.
  - 정리 남음 change 에 drop · proposal 거절이 한 번 더 오면 곧바로 다시 지워 보되 처음 버린 때 · 종류 · 까닭은 그대로다. 정리 남음 흔적은 작업 트리가 남아 있는 동안 30일이 지나도 지우지 않는다(지우면 다시 「구현 중」으로 돌아감) — 작업 트리가 없어진 뒤에야 30일 규칙.
  - 시트를 쓰지 않는 수동 실행(`collect.py --no-sheet`) · dry-run 에서는 다시 지우지 않는다.
- **끝난 작업 트리는 저장소마다 최근 5개만** — repos.json 맨 위나 저장소 항목의 `keep_done_worktrees`(기본 5).
  - 수집기 회차마다(받은 사건 처리 뒤 — 그 회차에 끝난 Accept 도 actions.json 으로 셈) 저장소마다 「종료」 change 의 작업 트리를 센다: **지금 가지가 종료 change 이름과 맞는 작업 트리**(`<이름>` · `…/<이름>`)와 **끝난 Accept 가 병합한 가지의 작업 트리**. 병합(PR `mergedAt`, 없으면 `updatedAt` · archive 날짜) 시각이 늦은 순으로 5개를 남기고 6번째부터 오래된 것을 지운다. 보드가 모르는 작업 트리는 대상이 아니다.
  - 커밋 안 한 변경 · 추적 안 된 파일 · 최근 바뀜이 있어도 지운다(보관본에 들어감). 원격 가지는 이름이 맞는 우리 change 가지일 때만 지운다.
  - 빼는 것(개수에도 안 셈): 다른(진행 중) change 가 쓰는 작업 트리 · 가지, 진행 중인 Accept 의 가지, `tools/restore-dropped.py` 로 되살린 경로(cleanup.json `pins`), 잠긴 작업 트리, keep 목록, 기본 가지.
  - **미룸**(지우지 않고 다음에 다시, 개수에서 빼지 않음 — 그다음 오래된 것을 대신 지우지 않는다): 쓰는 프로세스 · 빌려 주는 링크 · 안에 다른 작업 트리 · 저장소 · 주 체크아웃(그 밖의 안전 확인에 걸려도 미룸). 미룬 것만 남으면 5분마다 다시 본다(둘러보기에 몇 초 걸림). 3번 넘게 미뤄지면 수집기 로그에 `경고: 끝난 작업 트리 정리를 N번 미룸 — <경로> (<key> · <까닭>)` 한 줄(그 뒤 하루에 한 번쯤).
  - 지우면 수집기 로그 `끝난 작업 트리 정리: <경로> (<key>) · 지움(…) · 보관본 14일 · 보관본 <폴더>`, 그 「종료」 카드에 `cleanup.text` = `작업 트리 정리됨 · 보관본 14일`(30일). 문서 · 기록은 main 의 archive 폴더에 있으니 자세히 보기는 그대로.
- **도구**(보드 저장소 `tools/` — `--apply` · 되살리기는 수집기 회차 잠금을 잡고 한다)
  - `sweep-dropped.py` — 이미 「버림」인 change 가운데 작업 트리가 남은 것: `key · 작업 트리 · 크기 · 안전 확인 결과`(기본은 목록만). `--apply` 면 위와 같은 길(종류 `sweep`). `--done` 이면 끝난 작업 트리: 저장소마다 `끝난 작업 트리 N곳(남길 수 5) · 지울 것 N(크기) · 미룰 것 N(크기) · 뺀 것 N` 과 한 줄씩. `--done --apply` 는 회차와 같은 정리를 지금 한 번.
  - `restore-dropped.py <key|보관본 폴더>` — bundle 로 가지를 되살리고(없으면 `git branch <가지> <HEAD>`) `git worktree add` → 패치(`git apply --binary`) → 추적 안 된 파일(바깥을 가리키는 항목 · 이미 있는 파일은 풀지 않음). 원격 가지는 되살리지 않는다. 흔적은 `restored`, 그 경로는 끝난 작업 트리 정리에서 뺀다. (2026-12-19) 보관본이 없고 흔적이 정리 남음(`kept` — 작업 트리 · 가지가 그대로)이면 흔적만 `restored` 로 풀고 그 작업 트리를 끝난 작업 트리 정리에서 뺀다(다음 회차부터 단계는 작업 트리 · PR 에서 다시 읽음). `--list` 는 보관본 목록, `--dry-run` 은 할 일만.
- **대시보드**(「정보」 약속 판 1.8.1 이상 — 모르면 새 문구):
  - 「버림」 확인 창 · proposal 「거절」 확인 창에 빨간 경고 「이 change 의 작업 트리 · 로컬 가지 · 원격 가지를 지워요. PR 은 닫아요. 이 맥에 14일 동안 보관본이 남아요(그 뒤 자동으로 지움).」 · 보내기 단추 「버리고 지우기」.
  - 카드 · 자세히 보기에 `cleanup.text`(「지움 · 보관본 14일」 · 「작업 트리 정리됨 · 보관본 14일」 · 「정리 남음(…)」). (2026-12-19) 정리 남음은 카드 배지 「정리 남음」(노랑 — 기다리는 중), 자세히 보기에 까닭과 「쓰는 프로세스가 끝나면 수집기가 5분마다 다시 지워 봐요」, 되살리는 명령은 없음. 「정리」 칸이 옛 글 `지우지 못함(…)` 이어도 정리 남음으로 읽는다.
  - 약속 판이 1.8.1 보다 낮은 시트(옛 수집기 — PR 만 닫음)에서는 예전 문구(「버림 보내기」 · 「거절 보내기」 · 「브랜치 · 작업 트리는 남아요」). 「정리」 칸이 없는 시트는 표시 없음.
- **요청 첨부 폴더**: `.claude/tools/change/attach.py` 가 이 작업 공간의 구글 연결로 「작업 요청 첨부/<change 이름> · <제목>」 폴더에 올린다. 저절로 지우지 않는다 — 필요 없으면 드라이브에서 사람이 지운다.

## 마케팅 · 홍보(v1.9 · 2026-12-07 — Accept 반영이 끝난 뒤 홍보를 정한다)
Accept 가 병합하고 deploy.json 의 홈페이지 가지(튜토리얼 · 제품 페이지)까지 반영하면 change 는 「종료」다. 블로그 글 · 메인 카드 · 쇼츠 같은 홍보는 그 뒤에 PO 가 대시보드에서 정한다(옛 작업 보드의 「검수 후 마케팅」을 잇는다).

> **(선택 단계)** 홍보 항목(블로그 · 메인 카드 · 쇼츠 · 제품 페이지)은 원본 회사의 홈페이지 구성을 따른 것이다. 회사 사이트 · 블로그 · 쇼츠를 쓰지 않는 작업 공간이면 이 단추를 쓰지 않거나(「홍보 안 함」), 받은 홍보 요청에 「이 작업 공간은 홍보 단계를 쓰지 않음」으로 `qa.sh fail` 한다. 항목 이름은 약속 낱말이라 바꾸려면 수집기 `queues.MK_ITEMS` · `events` 와 대시보드를 함께 고친다.

- **줄을 보이는 change**: 단계 「종료」 · 약속 1.9 시트 · Accept 반영이 끝남(accept 처리 결과가 진행 중 · 멈춤 · 실패가 아니고, 반영 항목에 하는 중 · 실패가 없음 — accept 기록이 없는 종료(7일 지남 · 채팅으로 병합)는 끝난 것으로). 이미 정한 것이 있으면 반영과 상관없이 그 상태를 보인다.
- **받은 사건 `marketing`**(PO): key = change, 글 첫 줄 = 약속 낱말 `items=<blog,card,tutorial,shorts,product 가운데 하나 이상> auto=on|off`(auto 가 없으면 켬), 그 아래 줄 = 강조할 점 · 대상 독자(선택 · 뜻은 읽지 않음 · 시트에는 가려서). 항목: `blog` 블로그 글(한 · 영) · `card` 메인 페이지 최근 소식 카드 · `tutorial` 튜토리얼 반영(v1.12 — 그 기능을 다루는 튜토리얼 장의 따라 하기 · 화면 그림 · 장 영상) · `shorts` 쇼츠 영상(세로) · `product` 제품 페이지 강조(이미 반영한 튜토리얼 · 제품 페이지 말고 추가로).
  - **auto 의 뜻**: `on` = 작업자가 다 만들고 확인한 뒤 홈페이지에 바로 올린다(홈페이지 반영 자동화). `off` = 다 만든 뒤 미리 보기 주소와 함께 승인 요청(`ask.py new --kind push --qa <Q-번호>`)으로 묻고, 승인 답(inbox answer, `qa` 칸)을 받은 뒤 올린다.
- **받은 사건 `marketing-skip`**(PO): key = change, 글 = 까닭(선택).
- **수집기가 보는 것**(차례): 역할(po) → change 가 이번 회차에 있는지 → 「종료」인지 → 반영이 끝났는지(actions.json 의 accept 상태가 있으면 `done` 이고 반영 항목이 모두 끝 · 건너뜀) → (marketing) 고른 것 → 그 change 에 이미 정한 것이 있는지(질문 큐의 마지막 마케팅 항목 — 못 함이면 다시 받는다).
- **상태 = 질문 큐 항목 하나**(새 탭 · 새 파일 없음 — 작업 트리가 지워져도 남는다): 분류 「마케팅」, 「change」 칸 = 그 change, 받은 곳 대시보드, 요청 = `홍보 · <key> — <제목>` · `- 할 것: …` · `- 홈페이지: …` · `- 강조할 점 · 대상 독자: …`.
  - 상태 전이: marketing → **접수**(요청됨) → `qa.py start` **답하는 중**(만드는 중) → (auto off) `ask.py new --qa` 로 승인 요청을 걸면 그 요청이 답 기다림인 동안 **미리 보기** → `qa.py answer --links "<올린 주소> …"` **답함**(홈페이지 반영됨 — 대시보드가 「관련」의 주소를 링크로) → (사람) 확인함. 실패는 `qa.py fail --result "까닭"` **못 함**(대시보드에서 다시 요청할 수 있음). marketing-skip → 그 자리에서 **안 함**(답 = 까닭).
  - 마케팅 항목은 확인함만 받는다(qa-followup · qa-reclass 는 `거절: 마케팅 항목은 확인함만 받음`, `qa.py to-change` 도 거절).
- **inbox**:
  - `{"at","kind":"marketing","key","status":"받음","result","qa":"Q-…","items":["blog","card"],"itemsKo":["블로그 글(한 · 영)",…],"text":"<강조할 점>","auto":true,"title","archivePath","pr":"<PR 주소>","by":"<표시 이름>","sentAt","row"}`
  - `{"at","kind":"marketing-skip","key","status":"안 함","result","qa","text":"<까닭>","by","sentAt"}`(할 일 없음 — 알림만)
- **오케스트레이터가 marketing 을 받으면**: `qa.sh start <Q>` → 고른 것을 홈페이지 가지에 만든다(블로그 · 메인 카드 · 튜토리얼 장 · 쇼츠 · 제품 페이지 — 홈페이지 블로그 · 튜토리얼 · 쇼츠 스킬) → auto 면 확인 뒤 올리고 `qa.sh answer <Q> --answer-file … --links "<주소> · 커밋 …"`, auto 가 아니면 `ask.sh new --kind push --qa <Q> --title "홍보 미리 보기 — …" --body-file …`(본문에 미리 보기 주소) → answer 승인이면 올리고 `ask.sh done <A>` · `qa.sh answer <Q>`, 거절 · 의견이면 고쳐 다시 묻거나 `qa.sh fail <Q>`. 못 하면 `qa.sh fail <Q> --result "까닭"`.
- **대시보드**
  - 보드 「종료」 카드: 정할 수 있는 사람(PO · 쓰기 권한)에게는 카드 아래 줄 「홍보할까요?」 + 「마케팅 · 홍보 진행」 · 「홍보 안 함」(카드는 단추라 그 안에 두지 않는다), 정한 뒤에는 카드 배지 「홍보 처리 중 · 홍보 요청됨 · 홍보 만드는 중 · 홍보 미리 보기 · 홈페이지 반영됨 · 홍보 안 함 · 홍보 못 함」(못 함이면 줄이 다시 나온다), 정할 수 없는 사람에게는 「홍보 정하기 전」. 목록 보기 카드에도 같은 배지.
  - 자세히 보기 「마케팅 · 홍보」: 상태 줄 · 질문 번호(누르면 질문 칸) · 요청 글 · (미리 보기) 걸린 승인 요청 번호(같은 서랍 위 「승인 요청」 카드에서 답함) · (반영됨 · 못 함 · 안 함) 작업자 답 · 까닭 · 링크 · 단추나 닫힌 까닭(미리 보기 · 반영 중 · 쓰기 권한 · PO 아님) · 받지 않은 사건의 까닭.
  - 「진행」 확인 창: 할 것 고르기(블로그 · 메인 카드 기본 켬, 튜토리얼 반영은 Accept 때 홈페이지 반영 항목이 없던 change 면 켬 · 있었으면 끔(「이미 반영했어요 — 장을 더 고치거나 영상을 바꿀 때만」) — 약속 1.12 시트에서만 보임, 쇼츠 · 제품 페이지 강조 기본 끔 — 하나도 없으면 보내기 닫힘) · 「다 되면 홈페이지에 바로 올리기」(기본 켬 — 끄면 승인 요청으로 묻는다는 설명) · 강조할 점 · 대상 독자(선택). 「홍보 안 함」 확인 창: 까닭(선택).
  - 질문 칸: 분류 「마케팅」은 다른 색 배지, 「홍보할 change」 링크, 단추는 「확인함」만. 안 함 · 못 함은 「끝난 것」에.
  - 약속 판이 1.9 보다 낮으면(옛 수집기) 줄 · 배지 · 칸을 모두 숨긴다. 미리 보기판에는 보내는 단추가 없다.

## 그로스 해킹 실습 도구의 동작 조건(2027-01-02, 학습용 회사를 켰을 때만 사용하는 선택 기능)

이 도구는 병합된 기능을 홍보하고, 기록 수집에 동의한 방문자의 반응을 분석하며, 근거가 붙은 개선안을 사람에게 제출하는 데 쓴다.

시트의 탭·열·사건을 추가하지 않으므로 약속 문서의 버전은 그대로다. 자료 형식의 원본은 `templates/company/contracts/`에 있다. 이 절에서는 도구와 대시보드가 연동되는 부분만 설명한다.

- **켜고 끄기**: `install/setup.sh company on`을 실행하면 저장소 셋(`sample-server` · `sample-service` · `sample-site`)이 `repos.json`에 등록된다. 이 저장소가 하나도 등록되어 있지 않으면 아래 기능은 아무 작업도 하지 않는다. `company off`는 해당 등록 행만 빼며, 폴더·진행 기록·방문 기록은 남긴다. 실행 후에는 남은 방문 기록과 이를 지우는 명령을 안내한다.
- **도구와 저장 위치**: `change-board/loop/loop.py`는 모델을 호출하지 않고 외부로 아무것도 보내지 않는다. 파일은 `<작업 공간>/.change-board/loop/`에만 쓴다. `ledger.jsonl`에는 발생한 일을 덧붙이기만 한다. `reports/`에는 읽은 보고서를 보관하며 내용을 바꾸지 않는다. `proposals/`에는 개선안을, `settings.json`에는 홍보 글 자동 작성 설정을, `result.html`에는 결과 화면을 저장한다. 홍보 글 자동 작성은 기본으로 꺼져 있다.
- **병합 확인**: inbox의 `accept` 행 중 처리 결과가 「병합됨」이나 「archive 됨」인 행과, 대시보드 상태를 저장한 스냅숏의 「종료」 상태로 병합 여부를 확인한다. `company.json`에서 `promote`로 지정한 저장소만 확인한다. 웹사이트의 병합은 새 홍보 작업을 시작하지 않는다. 같은 key는 한 번만 처리한다.
- **감시 메시지**: `watch.sh`가 10분마다 `loop.py due --line`을 실행하고, 결과가 달라졌을 때만 메시지를 출력한다. 메시지 형식은 `루프: <할 일을 말하는 문장>. …[ 홍보 글 자동 작성은 켜져|꺼져 있어요.]`이다. 할 일의 건수와 해당 key 또는 개선안 번호를 문장으로 안내한다. `loop.py due`는 `홍보할 기능`, `멈춘 홍보 글`, `끝낼 홍보 요청`, `답이 온 개선안`, `구현할 개선안`, `효과를 측정할 개선안`이라는 여섯 이름으로 할 일을 한 줄씩 보여 준다. `due --line`은 이름을 풀어 쓴 문장 하나로 보여 준다. `멈춘 홍보 글`에는 쓰기 시작한 뒤 한 시간 넘게 change가 없는 글이 나온다. `끝낼 홍보 요청`에는 단추로 요청한 글이 게시되거나 버려졌는데도 질문 큐가 열려 있는 요청이 나온다.
- **홍보 글**: 사이트 저장소에 `sample-site/promo-<기능>`이라는 change로 만든다. 「검수 대기」 → Accept → 병합 순서로 진행하며, 병합되면 게시된 것이다. 「반려」되면 글을 고쳐 다시 검수를 받는다. 글을 버리면 게시하지 않고 진행 기록에 `promo-declined`를 남긴다. 학습용 회사에서 「마케팅 · 홍보」 단추로 요청한 글도 이 절차를 따르며, `auto=on`이어도 「검수 대기」에서 멈춘다. 질문 큐는 글이 병합될 때까지 「답하는 중」 상태로 두어 아직 만드는 중임을 나타낸다. 병합되면 `qa.py answer`로 「홈페이지 반영됨」을 알리고, 버리면 `qa.py fail`로 「못 함」을 알리며 요청을 끝낸다. 「홍보 안 함」을 고른 기능은 `홍보할 기능`에 나오지 않는다. 다른 저장소의 홍보 방식과 `auto`의 기본값은 그대로다.
- **개선안 검사**: 개선안 번호는 `P-MMDD-NN` 형식이다. `loop.py check`는 개선안의 형식, 근거 보고서의 번호와 숫자, 연습용 표시, 적용 근거(`higher`만 허용), 개선 효과를 측정할 값을 보고서와 대조한다. 하나라도 맞지 않으면 개선안을 제출하지 않는다.
- **승인 요청**: `loop.py ask`는 `kind: decide`, 올린 쪽 `그로스 해킹 실습`으로 승인 요청을 제출한다. 안·추천·「되돌릴 수 있음」 표시가 없으므로 「물음과 자동 진행」의 대상이 아니다. 답이 없으면 아무 작업도 시작하지 않으며, 자동으로 작성된 답은 승인으로 인정하지 않는다.
- **승인한 개선안을 change로 만들기**: 사람의 답이 「승인」일 때만 `loop.py accepted`가 요청 글과 `new-change.sh` 명령을 출력한다. 요청 원문은 개선안의 `request`를 그대로 쓴다. 「받은 곳」은 `사용자 반응 분석 · 개선안 <번호> · 근거 보고서 <번호>`로 표시한다. 이 승인이 곧 제품 책임자(PO)의 요청이므로 `--po-request`를 붙인다.
- **시험 결과는 한 번만 판정하기**: 시험을 처음 읽을 때 목표·필요한 수·날수·시작한 날을 `started`로 기록한다. 필요한 수를 모두 채운 뒤 처음 나온 판정은 `decided`로 기록한다. 이후 이 조건이 달라지면 해당 시험은 읽지 않는다. 기록이 더 모여도 이미 내린 판정은 바꾸지 않는다.
- **개선 효과 측정**: 개선안을 구현한 change가 병합되면 `loop.py compare`가 같은 항목을 다시 측정해 개선 효과를 비교한다. 실제 방문 기록은 병합한 다음 날부터 센다. 필요한 수가 모자라면 `unknown`과 더 필요한 수를 기록한다. 정해진 날수가 지나면 `효과를 측정할 개선안`으로 다시 안내한다.

## 영상 만들기(v1.10 · 2026-12-08 — 영상이 없는 change 에 단추)
- 사용자 12-08: 영상 칸은 시트에도 대시보드에도 있어야 하고, 영상이 없으면 단추를 눌러 만들어 그 자리에 채운다.
- 「변경」 탭 끝에 칸 「영상 만들기」(v1.10 뒤에 덧붙임): `있음 · N편`(「영상」 칸에 유튜브 링크가 있음) · `없음` · `<요청됨|만드는 중|못 만듦> · <시각>[ · <메모>]`. 스냅숏 change 에 `videoReq` = `{"state", "at", "note", "requests"}` | null.
- 사건 `video`(역할이 있는 사람 누구나 — 피드백과 같이): key = change key, 글 = 덧붙일 말(선택 — 비어도 됨, 첨부 꼴은 propose 와 같음). 받는 단계 = 구현 중 · 검수 대기 · 병합 실패 · 스펙 반영 대기. 영상이 이미 있거나 요청됨 · 만드는 중이면 거절, 못 만듦이면 다시 받는다.
- 수집기: 작업 트리의 그 change record.md 「## 영상 요청」 절에 `- 영상 요청 · <YYYY-MM-DD HH:MM> · <역할> · <글 첫 줄|(글 없음)>`(커밋하지 않음 · 가림) + inbox 한 줄(`kind: video` · key · text · role · by · stage · path · worktree · branch · pr).
- 작업자(오케스트레이터): `tools/video.py start <record.md> [메모]` → `- 영상 · <시각> · 만드는 중 · <메모>` · 에이전트가 시험 화면 사진 + 데모 · 구현 설명 영상(`.claude/tools/change/video-brief.md`) → 「## 영상」 절에 유튜브 링크를 쓰고 커밋 · push → 다음 회차 「있음 · N편」 · 썸네일. 못 하면 `tools/video.py fail <record.md> <까닭>` → `- 영상 · <시각> · 못 만듦 · <까닭>`(대시보드에서 「영상 다시 만들기」).
- 「## 영상 요청」 절만 있는 record.md 는 작업 기록 · 구현 흔적이 아니다(단계가 바뀌지 않게 — 「## 연구」와 같음).
- 대시보드: 자세히 보기 「영상」 — 영상이 있으면 썸네일, 없으면(받는 단계 · 약속 1.10 시트) 상태 줄 + 「영상 만들기」 단추 → 확인 창(덧붙일 말 선택) → video 줄. 처리 중 · 만드는 중에는 단추를 닫는다. 카드 배지 `▶ <요청됨|만드는 중|못 만듦>`(못 만듦은 빨강). 약속 1.9 이하 시트(옛 수집기)는 칸을 숨긴다.

## 병합 실패에서 Accept(v1.11 · 2026-12-08 — 검수 끝은 검수 대기로 되돌아가지 않는다)
- 사용자 12-08(녹화): 병합이 한 번 실패한 건을 채팅으로 다시 병합하게 했는데 「다시 검수 대기로 넘어갔어 … 검수는 아까 완료했었거든 … 이쪽으로 다시 넘어가면 안 될 것 같은데」.
- accept 는 「검수 대기」와 **「병합 실패」(열린 PR)** 에서 받는다. 병합 실패인데 열린 PR 이 없으면 예전대로 `거절: 아직 검수 대기가 아님(병합 실패)`.
- 상태 기계 걸음 `blocked`(v1.11): 확인 · CI 걸음에서 PR 이 충돌하거나 필수 CI 가 실패하면 예전처럼 멈추지 않고(`실패: 충돌` · `실패: CI 실패` 대신) `blocked` 로 간다. 검수가 통한 head(`head=` 낱말, 없으면 그때의 PR head · archive 커밋 뒤면 그 커밋)를 `reviewedHead` 로 남긴다. inbox 에 `status: 병합 실패` 한 줄 — 오케스트레이터가 PR 가지에 main 을 합친다(memory merge-after-conflict-fix).
- 매 회차: 충돌 · CI 실패 · 계산 중 · CI 기다림이면 그대로 기다림. 풀리면 `reviewedHead` 뒤로 더해진 **가지만의 커밋**(REST `compare/<main>...<head>` 의 커밋에서 검수한 head 의 것을 뺀 것)이 모두 부모 둘(main 합치기)인지 본다 — 그렇면 검수가 통한 head 를 새 head 로 바꿔 `check` 부터 다시(다시 검수하지 않음), 아니면 `실패: 검수 뒤 main 합치기 말고 커밋 N개가 더해짐(…) — 다시 검수`. 3일(`BLOCKED_WAIT_SEC`) 넘게 안 풀리면 `실패: 병합 실패가 3일 동안 풀리지 않음 — 다시 Accept`.
- 이미 시작한 운영 반영(병합 전 SQL 등)은 다시 확인할 때 새로 고정하지 않는다(같은 SQL 을 두 번 돌리지 않게). 임시 작업 트리는 `blocked` 로 갈 때 지우고 확인에서 다시 만든다.
- 보드 · 시트: `blocked` 동안 그 change 의 단계는 PR 이 깨끗해 보여도 **「병합 실패」**(검수 대기로 되돌아가지 않음), 사건 진행 칸은 위 글. 풀려서 확인부터 다시 가면 보통 Accept 와 같다(검수 대기 + 진행 중 배지).
- 대시보드(약속 1.11 시트에서만): 「병합 실패」 카드의 Accept 를 연다(열린 PR · head 를 알 때). 확인 창: 「지금은 병합 실패(충돌 · CI 실패)라 바로 병합하지 않고 기다려요 — … 다시 검수하지 않고 이어서 병합해요」. 약속 1.10 이하 시트는 예전처럼 닫는다.

## 사람 · 유형 · 재작업 · 영상 통계(v1.13 · 2026-12-09 — 옛 작업 보드 대시보드의 성과 패널을 change 모델로)
사용자 12-09: 「PO는 스펙을 관리하고 … 아키텍트는 디자인을 관리하고 검수하고 … 각 사이클에 인간이 하는 일은 주로 검수 … 재작업률도 중요하고 그 성과를 보여주는 대시보드」 · 「단순 버그 패치도 있고 … 그런 거는 영상을 바로 지워도 된단 말이야 … 그런 것들이 개수가 몇 개씩인지 통계도」. 설계: `openspec/changes/people-stats/design.md`.
사람 말의 뜻은 읽지 않는다 — 수집기는 모두 기계 꼴(약속한 줄 · 사건 기록 · 커밋 시각)로 센다. 계산: `collector/changeboard/people.py`.

- **유형**(change 마다 하나): `결함 수정` · `기능 추가` · `개선` · `운영` · `문서 · 영상` · `조사`(옛 작업 보드와 같은 낱말 · 순서 — `people.TYPES`). 정하는 곳(앞이 이김):
  1. 시트 「변경」 「유형」 칸에서 시트 주인이 고른 값(`typeFrom` = `시트`). 수집기는 회차마다 key 칸과 「유형」 칸만 읽어(`values:batchGet`) 지난번 쓴 값(`sheet_state.json` `typesWritten`)과 다르면 사람이 고른 것으로 `typeOverrides` 에 남긴다. 모르는 글은 무시, 빈칸으로 지우면 자동으로 돌아간다. 시트를 쓰지 않는 회차(`--no-sheet`)는 남겨 둔 값을 그대로 쓴다.
  2. proposal.md 「## 요청」의 `- 유형: <유형>`(`proposal`) — `new-change.sh --type <유형>` 이 「받은 때」 줄(과 계획 검토 줄) 아래에 쓴다. 오케스트레이터(모델)가 요청을 읽고 정한다.
  3. 이 맥의 `types.json` `{key: 유형}`(`types.json`) — v1.13 전에 만든 change 의 유형을 모델이 proposal 을 읽고 판단해 적은 것. 도구 `tools/set-type.py`(목록 · `<key> <유형>` · `<key> --clear` · `--types`, 모르는 유형 · 꼴이 틀린 key 는 종료 코드 2). 「문서」 · 「영상」만 써도 「문서 · 영상」, 가운뎃점 모양은 가리지 않는다.
- **사람 · 역할**(`stats[].acts` · 「통계」 「사람」 칸 — 한 줄 `<역할> · <이름> · <일> · <시각>`):
  - 등록 — 요청자: 대시보드 새 요청(requests.json 으로 이은 propose 줄)을 보낸 사람 > proposal 「받은 곳」(`채팅` → 「채팅」, `대시보드 · <이름>` → 그 이름, (v1.20) `음성 · V-…` → 「음성」, 그 밖은 적힌 글) > 「알 수 없음」. `via` = 대시보드 · 채팅 · (v1.20) 음성 · 그 밖. (v1.20 전에는 음성 요청이 접수 번호마다 다른 요청자 「음성 V-…」 · 갈래 「그 밖」으로 셌다.)
  - PO — proposal 승인 · 거절(record.md 「## 승인」), Accept(끝난 것 — events.json 의 accept 가 `병합됨` · `archive 됨` 으로 끝남, 끝난 때는 inbox 의 병합 줄), 버림, 마케팅 · 홍보 안 함. 채팅 승인 병합(기본 가지의 `(채팅 승인 …)` 표시가 있는 archive · Merge 커밋 — 예 `openspec: archive <이름> (채팅 승인 2026-12-09)`)은 이름 「채팅」. 기록 없이 병합 · archive 된 change 는 「알 수 없음」의 Accept.
  - 비즈니스 — spec 승인 · 거절. 아키텍트 — design 승인 · 거절 · 연구(연구 요청은 맞은 역할 — 아키텍트 또는 PO).
  - 피드백 — 피드백을 보낸 사람(events.json · record.md 「## 피드백」의 `- <ISO 시각> — …` 줄 — 사건이 없는 줄은 「알 수 없음」). 검수 중이거나 Accept 뒤에 낸 것은 일 이름이 `이슈`.
  - 이름: 「역할」 탭 이름(계정 @ 앞으로 남은 옛 줄도 그 사람 이름으로 맞춤 — 새로 지어내지 않음). 메일 주소는 쓰지 않는다.
- **재작업**(`stats[].rounds` · 「통계」 「재작업」 칸 — 한 줄 `<시각> · <갈래> · <누가(「 / 」로)|기록 없음>[ · <후속 key>]`, `rework` = 줄 수 — (v1.15) 후속 change 줄은 그 뒤에 `[ · 같은 문제 다시|같은 요청 다시][ · 거쳐 <key>][ · → 뿌리 <key>][ · 까닭: <까닭>]`, 「→ 뿌리」 줄은 세지 않음 — 아래 「같은 이슈」). 옛 보드의 「재작업 = 피드백 · 이슈를 읽고 결과에 일을 더 하기로 한 때만(답만 한 것은 세지 않음)」을 change 모델로:
  - `검수 중`: 결과가 나온 뒤(검수 요청 줄 · 단계 기록의 검수 대기 · 병합 실패) 온 피드백 다음에 **일이 더해짐** — 그 change 폴더(`openspec/changes/<이름>` · archive 폴더)를 바꾼 커밋(병합 · archive 커밋 빼고, Accept 전), 또는 단계 기록에서 검수 요청을 거두고 「구현 중」으로 돌아감 · 검수 요청 줄이 더 늦은 시각으로 바뀜(「다시 검수」). 같은 「일이 더해진 때」로 이어지는 피드백은 한 회차(누가 = 보낸 사람들). 피드백 없이 검수 요청을 거두고 구현 중으로 돌아간 것도 한 회차(누가 = 기록 없음). 답만 하고 끝나면 세지 않는다.
  - `Accept 뒤`: Accept 로 끝난 change 에 온 피드백(누가 = 보낸 사람). (v1.19) 단계가 종료 · 버림일 때 온 피드백(events.json `ended`)은 빼고 이슈로만 본다 — 그 피드백으로 만든 후속 change 가 재작업이다(위 「끝난 change 의 피드백」).
  - `후속 change`: 새 change 의 proposal 에 `- 고치는 change: <key>`(`new-change.sh --follows <key>`) — 그 key 의 재작업(때 = 새 change 의 만든 때, 누가 = 새 change 의 요청자). 이 줄이 없으면 세지 않는다. (v1.15) 줄이 없어도 같은 이슈 장부(`follows.json` — 모델 판정 · 오케스트레이터)에 same-problem · same-request 로 적혀 있으면 센다. 사슬이면 뿌리에 모은다 — 아래 「같은 이슈」.
  - 결과가 처음 나온 때(`firstResultAt`) = 단계 기록 · 검수 요청 줄 · 끝난 Accept · PR 병합 가운데 가장 이른 것(날짜만 아는 archive 는 그날 끝). 재작업률 = 재작업 1번 이상 ÷ 결과가 나온 change. (v1.15) **뿌리 기준**: 같은 이슈로 뒤에 온 change 는 분모(결과가 나온 change)에서 빼고 뿌리 하나로 센다 — 재작업률 = 재작업이 1번 이상인 이슈 ÷ 결과가 나온 이슈(이슈 = 뿌리 + 뒤에 온 change, 혼자인 change 는 그 하나). 이슈의 결과가 나온 때 = 묶음 안에서 가장 이른 `firstResultAt`. 같은 이슈를 여러 change 로 냈을 때 재작업률이 낮아 보이지 않게 하려는 것이다.
  - 단계 기록 `stages.json`(이 맥): 회차마다 change 의 (단계, 검수 요청 줄 시각)이 바뀌면 한 줄(change 마다 200줄 · 120일 안 보이면 지움). (2026-12-30) 피드백으로 돌아가 있는 줄은 넷째 값 `"피드백"` 을 더한다. v1.13 전의 change 는 이 기록이 없어 검수 요청 줄 · 커밋 시각으로만 본다.
- **검수자 평가**(역할별 — `reviewers` · 「검수자 평가」 탭, 거르기와 상관없이 지금까지의 모든 기록 · 옛 보드 board.py `reviewer_stats` 와 같은 셈):
  - 줄 = (사람, 역할) — PO · 비즈니스 · 아키텍트. 승인: PO = proposal 승인 · Accept, 비즈니스 = spec 승인, 아키텍트 = design 승인. 같은 change · 같은 회차(그 승인 전까지의 재작업 수)의 승인은 한 번(가장 이른 때).
  - 놓침: 그 승인 뒤 14일 안에 그 change 의 다음 재작업이 옴 — 그 재작업을 낸 사람이 그 사람이면 놓침 아님. 지켜보는 중: 14일이 안 됐고 다음 재작업이 아직 없음(승인 수에 들어 있음).
  - 잡아냄: 그 사람이 낸 재작업(이슈 · 후속 change 요청)마다 하나(줄 = 그 사람의 「역할」 탭 첫 역할 — PO → 비즈니스 → 아키텍트, 모르면 PO) + 그 사람의 spec · design 거절 뒤 그 문서가 고쳐지거나(`fixedAt`) 다시 승인됨(그 문서의 역할 줄).
  - 유지율 = (승인 − 놓침) ÷ 승인 · 잡아낸 비율 = 잡아냄 ÷ (잡아냄 + 놓침) · 점수(하한) = 유지율의 윌슨 하한(95%, z = 1.96 — 승인 10 · 놓침 2 → 49%, 승인 2 · 놓침 0 → 34%, 승인 10 · 놓침 0 → 72%) · 마지막 검수. 「알 수 없음」은 비율 · 점수를 내지 않고 맨 뒤.
  - 시트 값: 비율 · 점수는 0~1 숫자(소수 넷째 자리), 없으면 빈칸. 마지막 검수는 ISO 글.
- **영상 통계**(`stats[].video` · 「통계」 「영상」 칸 — `<N>편 · 이전 <M> · 요청 <없음|요청됨|만드는 중|못 만듦> · 마케팅 <안 정함|요청됨|만드는 중|홈페이지 반영됨|안 함|못 함> · 제작 파일 <지움|남김|모름>`):
  - 편수 = record.md · proposal 의 지금 판 영상, 이전 = 다시 찍어 밀려난 판(위 「영상」 칸 규칙). 요청 = 「## 영상 요청」의 상태. 마케팅 = 질문 큐의 그 change 마지막 마케팅 항목.
  - 제작 파일: record.md 의 `- 제작 파일 삭제 · <YYYY-MM-DD HH:MM>[ · <메모>]` → 지움, `- 제작 파일 남김 · <시각>[ · <까닭>]` → 남김(마지막 줄 · 코드 울타리 밖), 없으면 모름. 영상 브리프 8번(`.claude/tools/change/video-brief.md`)이 지운 뒤 이 줄을 쓴다(제안 패치 `tools/change-tools/video-brief.md.patch`). 결함 수정처럼 홍보하지 않는 change 의 영상은 보고 확인만 하고 제작 파일을 바로 지운다.
- **ledger** `people.json`(이 맥): 회차마다 보이는 change 의 통계 항목을 고쳐 쓰고, 보드에서 빠진 change 는 마지막 항목을 그대로 365일 둔다(검수자 평가 · 「통계」 탭이 30일보다 긴 기록을 본다). 후속 change 재작업과 이름 맞추기는 모아 셀 때 한다.
- **보기만**: `python3 collector/collect.py stats [--json]` — 마지막 스냅숏의 유형별 · 재작업률 · 역할별 검수자 평가 · 영상 통계(시트 · 저장소 · 상태 파일을 바꾸지 않음).
- **실패해도 보드는 돈다**: 이 계산이 회차에서 실패하면 로그 `사람 통계 실패: …` 만 남기고 type · requester · rework 는 null, 시트 두 탭은 그대로 둔다.
- **호환**: 「변경」 끝 세 칸 · 두 탭은 덧붙인 것이라 v1.12 대시보드는 무시한다. v1.13 대시보드는 「정보」 약속 판이 1.13 보다 낮거나 「통계」 탭이 없으면 통계 보기 · 유형 · 요청자 거르기 · 카드 배지를 숨긴다 — 배포 순서는 상관없다.

## 처리 현황(v1.21 · 2026-12-19 — 일별 · 주별로 몇 개를 끝냈나)
사용자 12-19: 「통계에 일별, 주별 처리현황 - 그러니까 구현을 몇개했고, 검수를 몇개했고, 기능개선이 몇개, 오류수정이 몇개.. 홍보를 몇개..」. 설계: `openspec/changes/stats-daily-weekly/design.md`. 계산: `collector/changeboard/throughput.py`.
새 장부를 만들지 않는다 — 이미 있는 장부에서 사건의 때를 읽는다(사람 말의 뜻은 읽지 않음). 한국 시각, 주는 월요일부터. 일별 = 오늘 포함 최근 14일, 주별 = 이번 주 포함 최근 8주.

- **칸**(change 하나가 같은 칸에 두 번 들어가지 않는다 — 재검수만 회차마다):
  - `구현 끝` — 처음 검수를 요청한 때 = `stats[].firstResultAt`(처음 결과가 나온 때 — 검수 요청 줄 · 단계 기록의 검수 대기 · 끝난 Accept · PR 병합 가운데 이른 것). 검수 요청 없이 병합된 옛 change 는 그 병합 · archive 때.
  - `재검수` — 그 뒤에 다시 한 검수 요청(단계 기록 `stages.json`): 검수 요청 줄 시각이 새 값으로 바뀜(그 줄의 시각), 또는 구현 중 · 검토 단계에서 검수 대기로 다시 들어감(그 회차 시각). 줄을 쓴 몇 분 뒤 PR 초안이 풀려 검수 대기로 들어가는 것은 같은 요청이다(줄로 센 요청이 아직 검수 단계에 들어가지 않았으면 그 들어감은 세지 않음). 병합 실패 ↔ 검수 대기 · 끝난 단계에서 되돌아옴은 요청이 아니다. 처음 결과에서 10분 안 · Accept 뒤의 요청은 빼고, 피드백 · 재작업 · 병합 실패를 고친 뒤의 다시 요청을 모두 센다.
  - `검수` — Accept 해서 병합 · archive 까지 된 때: 이름 있는 Accept(대시보드 · 채팅 승인 커밋) > 단계 기록에서 끝난 단계(스펙 반영 대기 · 종료)로 넘어간 회차(그 change 의 기록 첫 줄이 아닌 것) > 끝난 때(종료 — PR 병합 시각 · archive 날짜) > 이름 없는 Accept(기록 첫 줄보다 이를 때만 — 「바뀐 때」는 작업 트리가 바뀔 때마다 움직인다) > 기록 첫 줄.
  - `버림` — 단계가 버림인 change 의 끝난 때(대시보드 버림 · proposal 거절 · 병합 없이 닫힌 PR).
  - `홍보 게시` · `홍보 안 함` — 질문 큐(qa.json)의 분류 「마케팅」 항목(change 마다 마지막 것): 답함 · 확인함(홈페이지 반영됨)이면 홍보 게시(답한 때), 안 함이면 홍보 안 함(답한 때 · 없으면 받은 때). 요청됨 · 만드는 중 · 못 함은 세지 않는다.
  - 유형 칸(`기능 추가` · `개선` · `결함 수정` · `운영` · `문서 · 영상` · `조사` · `유형 없음`) — 그 기간 `검수` 칸의 change 를 유형(위 「사람 · 유형 · 재작업 · 영상 통계」의 유형)으로 나눈 것. 합은 `검수` 와 같다.
- **기록**(그 기간의 장부가 얼마나 있나 — 「기록」 칸 앞 낱말 · 스냅숏 `cover`):
  - 빈칸 — 다 셈.
  - `일부` — 보드가 사건을 받기 시작한 때(events.json 의 가장 이른 사건) 전이 걸친 기간. 지금 장부(ledger 365일)로 되살린 것만 센다 — 그때 보드에 남아 있던 change 만 들어 있다.
  - `비었음` — 보드 전 기간인데 되살린 사건도 없음(0 이 아니라 모름).
  - `재검수 모름` · `재검수 일부` — 단계 기록(stages.json — 재검수를 아는 곳, v1.13 · 2026-12-09 부터)이 시작되기 전이거나 걸친 기간. `재검수 모름`(과 `일부` · `비었음`)의 재검수는 빈칸(스냅숏 null).
- **사건** 칸: 그 기간에 센 것 한 줄씩 `<칸> · <key> · <ISO 시각> · <유형 | 유형 없음>`(칸 순 · 시각 순). 유형이 끝이라 「문서 · 영상」의 가운뎃점도 되읽힌다. 대시보드는 이 줄로 저장소 · 유형 · 요청자 거르기를 다시 센다(주 줄에 일 줄의 사건이 다시 나오므로 (칸 · key · 시각)이 같으면 하나).
- **보기만**: `python3 collector/collect.py throughput [--repo <약칭>] [--json] [--live]` — 마지막 스냅숏(또는 `--live` 면 지금 장부 people.json · stages.json · qa.json · events.json)으로 센 일별 · 주별 표(시트 · 저장소 · 상태 파일을 바꾸지 않음).
- **실패해도**: 이 계산이 회차에서 실패하면 로그 `처리 현황 실패: …` 만 남기고 스냅숏 `throughput` 을 빼며 「처리 현황」 탭은 지난번 그대로 둔다(「통계」 · 「검수자 평가」는 그대로 씀).
- **호환**: 새 탭이라 옛 대시보드는 읽지 않는다. 새 대시보드는 「처리 현황」 탭(미리 보기판은 스냅숏 `throughput`)이 없으면 칸을 숨긴다 — 약속 판을 보지 않으므로 배포 순서는 상관없다.

## 같은 이슈(v1.15 · 2026-12-09 — 같은 문제로 다시 온 요청을 재작업으로)
사용자 12-09: 「대시보드에서 재작업률 산정할때는 들어오는 이슈가 결국은 같은 문제인지 오케스트레이터가 파악해야 한다. 하나의 이슈에서 피드백 여러번으로 빠꾸되는것을 넘어 알고보면 같은 이슈로 제기되는 요청들이 많다.」 · 「재작업률이 높으면서 해결되지 않는 이슈들은 새벽 5시 "조사" 프로세스가 돌때 같이 조사할 필요가 있다.」
v1.13 까지는 오케스트레이터가 우연히 알아챘을 때만 `--follows` 를 달았다. v1.15 는 요청을 받을 때마다 모델이 판정하고, 지난 change 도 훑어 이슈 묶음으로 나눈다.

- **판정은 모델이 한다** — `tools/same-issue.py`(헤드리스 Claude, `SAME_ISSUE_MODEL` 기본 opus · `--restricted --tools ""`(도구 없음) · `--permission-mode dontAsk` · `--strict-mcp-config` · `--no-session-persistence` · `--output-format json`, 비밀값이 든 환경 변수는 넘기지 않음). 낱말 · 정규식 · 유사도 문턱으로 같은 이슈를 정하지 않는다. 수집기 · 도구는 기계 꼴(약속한 줄 · 장부 · 날짜 · 단계)만 읽는다.
  - 후보: 통계 장부(people.json — 보드에서 빠진 것도 365일)의 change 가운데 최근 N일(기본 180 — 만든 때 기준, 모든 저장소)에 만든 것. 거르기는 구조로만(`--days` · `--since` · `--until` · `--repo`). 항목 = key · 제목 · 유형 · 단계 · 만든 때 · 끝난 때 · 요청 앞 400자(+ 이미 고치는 change).
  - 요청 글을 읽는 곳(앞의 것부터): 스냅숏 `request`(「## 요청」 — 인용 `> ` 와 도구가 쓴 기계 줄은 뗌) > 작업 트리 · 등록 저장소 주 체크아웃의 `openspec/changes/<이름>/proposal.md` · archive 폴더(`archivePath` · `archive/<날짜>-<이름>`) > 기본 가지 git 객체(`git cat-file` — 주 체크아웃이 뒤처졌을 때) > 버린 change 흔적(dropped.json 문서 행). 「## 요청」이 없는 옛 proposal 은 「## Why」를, 그것도 없으면 앞부분을 읽는다.
  - 모델 답: `{"matches":[{"key","kind","confidence","why"}]}`(새 요청) · `{"groups":[{"root","summary","members":[{"key","kind","confidence","why"}]}]}`(훑기). kind = `same-problem`(같은 증상 · 결함이 다시 — 고친 것이 안 됐거나 되돌아감) · `same-request`(같은 것을 다시 요청 · 같은 요청을 고쳐 다시 냄) → **재작업**, `related`(같은 영역의 새 요구) → 재작업이 아님(기록만). why = 한국어 한 줄. 목록에 없는 key · 모르는 kind · 숫자가 아닌 confidence 는 버린다(모양만 본다).
  - 새 요청: `same-issue.py --request-file <글> [--title "…"] [--repo <약칭>] [--key <이미 만든 change>]` → 표준 출력 JSON `{"status":"ok","follows":{"key","kind","confidence","why"}|null,"newChangeArgs":[…],"matches":[…],"dropped":[…],"candidates":N,"runDir"}`. follows = 확신이 가장 높은 same-problem · same-request 가운데 confidence ≥ 0.7(`--threshold`)인 것 하나 — related 는 확신이 높아도 고르지 않는다. `newChangeArgs` = `["--follows", <key>, "--follows-kind", <kind>, "--follows-why", <까닭>]`(없으면 빈 목록). `--key` 는 이미 만든 change 를 판정할 때 쓴다 — 그 change 와 그보다 늦게 만든 change 는 후보에서 뺀다.
  - 훑기: `same-issue.py --scan [--since YYYY-MM-DD] [--until …] [--repo …] [--apply] [--out <파일>]` — 모델을 한 번 불러(후보가 160개를 넘으면 저장소마다 나눠 부름) 지난 change 를 이슈 묶음으로 나눈다. 한 change 는 한 묶음에만 넣고, members 는 뿌리보다 늦게 만든 것만 넣는다(아니면 뺀다 — 메모). 기본은 **보기만**(마크다운 표 + JSON 파일), `--apply` 면 장부에 쓴다(source judge — 문턱 아래 · proposal 에 고치는 change 줄이 있는 change · 오케스트레이터 · 조사 채택 줄은 건드리지 않음, judge 줄은 고쳐 씀).
  - 실패하면(모델 실패 · 시간 초과 — 새 요청 600초 · 훑기 1800초, `SAME_ISSUE_TIMEOUT` · 답에 JSON 이 없음) 표준 출력에 `{"status":"판단 못 함","error"}` 를 내보내고 종료 코드 1로 끝난다. 인자가 틀리면 2. 회차 폴더(프롬프트 · 답 · 결과): 상태 폴더가 ~/.claude 아래면 `~/.cache/change-board/same-issue-runs/<시각>-<new|scan>/`(조사 회차와 같은 까닭), 아니면 `<상태 폴더>/same-issue-runs/`(`SAME_ISSUE_RUNS_DIR` 로 바꿈). 시험: `SAME_ISSUE_CLAUDE`(가짜 명령) · `SAME_ISSUE_NOW`.
- **장부 `follows.json`**(이 맥 상태 폴더 · 잠금 `follows.lock` · 임시 파일에 쓴 뒤 바꿔 넣음 · 0600): `{key: {"follows","kind","why","by","at","source"(judge|orchestrator|scout)[,"confidence"]}}`. 꼴이 틀린 줄(key · follows 꼴 · 모르는 kind · 자기 자신)은 건너뛴다. 파일이 깨졌으면 수집기는 로그(`같은 이슈 장부 읽기 실패(무시함): …`)만 남기고 없는 것으로 센다(proposal 줄은 그대로 셈). 도구는 깨진 장부를 덮어쓰지 않는다(종료 코드 1).
  - 손으로 고치기 `tools/set-follows.py`: `<key> <고치는 key> --kind same-problem|same-request|related --why "<한 줄>" [--by <이름>]`(source orchestrator) · `--clear <key>` · `--list`(장부 · proposal 의 고치는 change · 이슈 묶음). 사슬이 돌게 되는 줄 · 꼴이 틀린 key · 까닭 없음은 거절(종료 코드 2). 대시보드는 보기만 한다 — 장부는 이 도구(오케스트레이터)로 거두고, 시트는 지금처럼 수집기만 쓴다.
  - **정하는 차례**: proposal 「## 요청」의 `- 고치는 change: <key>` 줄 > 장부. kind · 까닭은 proposal 의 `- 같은 이슈: <같은 문제 다시|같은 요청 다시>[ · <까닭>]` 줄(`new-change.sh --follows-kind · --follows-why`) > 같은 key 를 가리키는 장부 줄 > 없음(v1.13 의 「후속 change」 그대로 — 재작업으로 셈). 장부의 `related` 가 proposal 줄을 재작업에서 빼는 것은 오케스트레이터가 단 줄(source orchestrator)일 때만이다 — 모델 판정(judge)은 proposal 의 고치는 change 줄을 뒤집지 못한다(archive 된 change 에 잘못 단 줄은 `set-follows.py <key> <같은 key> --kind related --why "…"` 로 뺀다). archive 된 change 는 proposal 을 고칠 수 없으므로 장부로 단다. `stats[].followsFrom` = proposal · judge · orchestrator · scout.
- **사슬 → 뿌리**: A ← B ← C(B 가 A 를, C 가 B 를 고침)면 C 의 재작업(후속 change)도 **뿌리 A** 에 붙인다(`via` = B — 줄 꼴 ` · 거쳐 B`). C 의 직접 부모 B 의 재작업 줄에도 같은 회차를 ` · → 뿌리 A` 로 보이기만 한다(`root` = A — `rework` · 재작업률 · 검수자 평가에서 세지 않음). 뒤에 온 change 마다 `root` · `chain`(부모부터 뿌리까지)이 붙고, 뿌리에는 `issue` 가 붙는다. 고치는 change 가 통계에 없으면(365일 지남 · 틀린 key) 세지 않는다. 사슬이 돌면 그 고리에서 가장 먼저 만든 change 의 고치는 줄을 끊어 뿌리로 둔다(`followsNote`). related 는 사슬을 만들지 않는다(`related` 에만 남음).
- **이슈 묶음** = 뿌리 + 같은 이슈(same-problem · same-request · kind 없는 고치는 change)로 뒤에 온 change 1개 이상. `issue` = `{"members"(만든 때 순), "rework"(묶음 재작업 = 묶음 안 모든 change 의 세는 회차 — 뿌리의 후속 change 포함), "kinds", "open"(끝나지 않은 change — 단계가 종료 · 스펙 반영 대기 · 버림이 아님), "recur"(끝난 change 뒤 30일 안에 온 change), "hard", "lastAt"}`.
- **재작업률(뿌리 기준)** = 재작업이 1번 이상인 이슈 ÷ 결과가 나온 이슈. 뒤에 온 change 는 분모에서 빼고 뿌리 하나로 센다(묶음이 있으면 뿌리에 후속 change 회차가 있으므로 늘 재작업 있음). 이슈의 결과가 나온 때 · 주별 재작업률의 주 = 묶음 안에서 가장 이른 처음 결과. 유형은 뿌리의 유형. `collect.py stats` · 대시보드 「통계」가 이 정의를 쓴다.
- **해결되지 않은 난제** = 이슈 묶음 가운데 아래 셋 중 하나에 해당하는 것(모두 구조로만 판단 — `issue.hard` 에 까닭):
  1. `끝나지 않은 change 있음` — 묶음에 단계가 종료 · 스펙 반영 대기 · 버림이 아닌 change 가 있다.
  2. `끝난 뒤 30일 안에 다시 옴` — 묶음의 어떤 change 가 종료된 뒤(`endedAt`) 30일 안에 같은 이슈의 change 가 만들어졌다.
  3. `묶음 재작업 N회` — 묶음 재작업이 2회 이상이다.
  혼자인 change(묶음이 아님)는 난제가 아니다 — 재작업이 많으면 지금처럼 하루 조사의 재작업 입력(상위 5개)으로 간다.
- **「통계」 「같은 이슈」 칸**: 뒤에 온 change `<뿌리 key> · <같은 문제 다시|같은 요청 다시|후속 change>[ · 거쳐 <부모 key>][ · 까닭: <까닭>]` · 뿌리 `뿌리 · 뒤에 온 change <N> · 묶음 재작업 <M>[ · 난제: <까닭>[ / <까닭>…]]` · 관련만 `관련 · <key>[ · 까닭: <까닭>]` · 그 밖 빈칸. 까닭은 늘 맨 뒤에 오므로 ` · ` 가 들어 있어도 된다. 수집기 `issues.issue_text` · 대시보드 `parseSame`.
- **오케스트레이터 절차**:
  1. 요청을 받으면(채팅 · 대시보드 새 요청 · 조사 채택) change 를 만들기 **전에** `python3 <change-board>/tools/same-issue.py --request-file <요청 글> --title "<제목>"` 을 부른다. `follows` 가 있으면 `new-change.sh … $(newChangeArgs)` — 즉 `--follows <key> --follows-kind <kind> --follows-why "<까닭>"` 를 붙인다(공용 도구 패치 `tools/change-tools/new-change.sh.same-issue.patch`). 「판단 못 함」(종료 코드 1)이면 `--follows` 없이 만들고, 나중에 훑기로 잡는다. 조사 채택(propose 줄에 `follows`)이면 그 값을 그대로 쓴다.
  2. 이미 만든 change(만든 뒤 같은 이슈임을 알았거나 archive 됨)는 `same-issue.py --request-file <proposal> --key <key>` 로 판정해 `set-follows.py <key> <고치는 key> --kind … --why "…"` 로 단다.
  3. 훑기는 한 주에 한 번(또는 재작업률을 볼 때) `same-issue.py --scan --since <지난 훑기 날>` 로 보기만 한 뒤, 표를 보고 맞으면 `--apply` 를 쓴다. 사람이 틀렸다고 하면 `set-follows.py --clear <key>` 를 쓴다(다시 훑어도 judge 줄만 고쳐 쓰므로, 영구히 빼려면 `--kind related` 로 적어 둔다).
- **호환**: 「통계」 끝 칸 · 「조사」 끝 칸은 덧붙인 것이라 옛 대시보드는 무시한다(옛 대시보드는 재작업 줄에 덧붙인 낱말을 후속 key 뒤에 그대로 보인다). v1.15 대시보드는 「정보」 약속 판이 1.15 보다 낮으면 묶음 · 자세히 보기 「같은 이슈」 · 조사 카드 묶음 단추를 숨기고 재작업률은 예전대로 센다. new-change.sh 의 `- 같은 이슈:` 줄은 옛 수집기가 읽지 않으므로(고치는 change 줄은 그대로 셈) 배포 순서는 상관없다.

## 조사(v1.14 · 2026-12-09 — 매일 도는 시장 · 기술 조사 에이전트)
사용자 12-09: 하루 한 번 인터넷 · SNS 로 우리 기능의 UI/UX 개선점, 재작업이 많은 기능을 다른 제품은 어떻게 푸는지(Gemini Deep Research), 에이전틱 AI 영역의 새 제품 · 뉴스, 기술 동향을 조사한다. 이미 본 것은 빼고 새로 나온 것만 시트에 쌓는다. 사람이 「추가 조사」를 고르면 블로그 형식 보고를 쓰고, 좋은 아이디어는 채택해 새 기능(change)이나 데모로 넘긴다. 같은 날 덧붙인 요구: 사람이 자료(음성 · 영상 · 문서 · 링크)를 주면 주기를 기다리지 않고 곧장 조사한다. 보고에는 우리 제품 라인업과의 관계와 「추가 개발 없이 데모로 보일 수 있는가」를 넣는다. 홈페이지 블로그 게시는 하지 않는다 — 보고는 블로그 초안이고, 게시는 마케팅 · 홍보 흐름(사람 승인)을 따른다.

- **큐 「조사」(R-MMDD-NN — 한국 시각 그날 순번)**: 이 맥 파일 `<상태 폴더>/scout.json`(잠금 `scout.lock`, 임시 파일에 쓴 뒤 바꿔 넣음, 0600). 수집기는 회차마다 시트 「조사」 탭과 스냅숏 `scout` 으로 비춘다. 코드: `collector/changeboard/scout.py`(큐 · 장부 · 받은 사건) · `tools/scout/run.py`(조사 에이전트 한 회차) · `tools/scout/gemini_research.py` · `tools/scout/install.sh`.
  - 항목: 번호 · 찾은 때 · 갈래 · 제목 · 요약(3~5줄) · 쓸모(`fix` 결함 해결 · `improve` 개선 · `feature` 새 기능 + 한 줄 까닭) · 관련 기능(노트 앱 capability 이름) · 출처 · 상태 · 보고(블로그 형식 마크다운) · 보고한 때 · 채택 뒤 change key · 처리 기록. 곧장 조사는 받은 입력(경로 · 이름 · 주소)도 남긴다.
  - 갈래: `rework` 재작업 해법 · `uiux` UI/UX · `product` 신제품 · `news` 뉴스 · `tech` 기술 · `request` 요청(사람이 곧장 넣은 것 — 대시보드 「조사 요청」 · `run.py --now`).
  - 상태: 새로 → (추가 조사) 추가 조사 중 → 보고 있음 → (채택) 채택 → change 만듦 / (버림) 버림. 조사 요청은 처음부터 추가 조사 중이다.
- **탭 「조사」 칸**: 번호 · 찾은 때 · 갈래 · 제목 · 요약 · 쓸모(`<결함 해결|개선|새 기능> — <한 줄 까닭>`) · 관련 기능(` · ` 로 이음) · 출처(한 줄에 하나 `<제목> <주소>` — 주소는 마지막 낱말. 주소 없는 줄은 글만, 예 `입력 파일 · 회의.m4a(~/Downloads/회의.m4a)`) · 상태 · 보고(45000자까지 — 넘치면 `…(잘림)`) · 보고한 때 · change(` · ` 로 이음) · 처리(줄마다 하나, 오래된 것부터) · (v1.15) 같은 이슈(난제 조사 항목이면 그 묶음의 뿌리 key — 항목 `issue`, 아니면 빈칸).
  - 처리 줄: `찾음 · <YYYY-MM-DD HH:MM> · 조사 에이전트(<오늘 갈래>)` · `조사 요청 · <시각> · <이름> · 대시보드|채팅[ · 입력 <이름>]` · `추가 조사 요청 · <시각> · <이름>[ · <글 첫 줄>]` · `보고 · <시각> · 조사 에이전트[ · Gemini …][ · codex 로 다듬음]` · `보고 못 씀 · <시각> · <까닭>` · `장부에 같은 것 · <번호> — <까닭>` · `채택 · <시각> · <이름> · <새 기능|데모 · 예제>[ · <메모>]`(갈래는 이름 바로 뒤 — 「데모 · 예제」 안에 ` · ` 가 있다) · `change 만듦 · <시각> · <key>[ · <key>]` · `<질문|단순 작업> Q-… 으로 접수 · <시각>` · `change 못 만듦 · <시각> · <까닭>` · `버림 · <시각> · <이름> · 까닭: <까닭 이름>[ — <메모>]`.
  - 줄 순서: 보고 있음 → 새로 → 추가 조사 중 → 채택 → change 만듦 → 버림(각각 새것 먼저). change 만듦 · 버림은 닫힌 때부터 30일 보이고(장부에는 남음), 그 밖은 늘 보인다.
- **본 것 장부(중복 빼기)**: `scout.json` 의 `seen` — 항목마다 정규화한 주소(스킴 · 호스트 소문자, `www.` · 조각 · `utm_*` 같은 추적 인자 · 끝 `/` 를 뗌) · 깃허브 저장소 이름(`owner/repo`) · 제품 이름 · 요약 지문(빈칸을 줄인 글의 sha1 앞 16자) · 상태(`item` 큐에 있음 · `dropped` 버림과 까닭 · `dup` 모델이 같은 것으로 봄 · `skipped` 같은 주소). 5000줄까지.
  - **「같은 것인지」는 모델이 판단한다**: 조사 에이전트에게 장부(최근 250줄)를 주고, 같은 제품 · 같은 발표 · 같은 저장소 · 다른 곳에 옮긴 같은 글이면 후보에 넣지 말고 `seenAgain` 에 한 줄로 적게 한다. 버린 것은 그 까닭을 보고 다시 제안하지 않는다. 곧장 조사도 같은 장부를 보고 `dupOf` 를 적는다(사람이 준 것이라 항목은 남기고 처리 줄에 「장부에 같은 것」).
  - 수집기 · run.py 는 뜻을 읽지 않는다 — 주소 · 저장소 · 요약 지문이 **글자 그대로** 같은 것만 빼고(`같은 주소`), 그 밖은 모델 판단을 따른다.
- **받은 사건**
  - `scout-request`(역할 누구나): key = `new`, 글 = 새 요청과 같은 꼴(요청 글 · 빈 줄 · `첨부:` · `- [kind=audio|file|link mime=… dur=…] <이름> <주소>` 줄 — 첫 줄 `review=…` 낱말은 없음). 글도 첨부도 없으면 `실패: 요청 내용이 없음`. 받으면 수집기가 항목(갈래 요청 · 상태 추가 조사 중 · 첨부는 출처로)을 바로 만들고 **조사 job 을 깨운다**(`launchctl kickstart gui/<uid>/local.changeboard.scout`, `-k` 없이 — 도는 회차는 그대로. 시험은 `CHANGEBOARD_NO_KICK=1`). inbox `{"kind":"scout-request","key":"R-…","status":"추가 조사 중","result","title","text","attachments","by","sentAt"}`(알림만 — 일은 조사 job 이 한다).
  - `scout-deepen`(누구나): key = 번호, 글 = 더 알고 싶은 것(선택). 새로 · 보고 있음에서만 — 추가 조사 중이면 `거절: 이미 추가 조사 중(<MM-DD HH:MM>)`, 닫힌 것은 `거절: 이미 <상태>`. 상태를 추가 조사 중으로 두고 조사 job 을 깨운다. inbox `scout-deepen`(알림만).
  - `scout-adopt`(PO): key = 번호, 글 첫 줄 = `as=change`(채택 · 새 기능 — 없으면 이것) · `as=demo`(채택 · 데모 · 예제), 그 아래 메모(선택). 새로 · 추가 조사 중 · 보고 있음에서만. 수집기는 그 항목을 글로 하는 **새 요청(propose · key `auto`)** 을 inbox 에 대신 남긴다 — `{"kind":"propose","key":"auto","status":"received","result":"접수 — 저장소 배분 대기","fp":"<이 받은 사건 줄의 지문>","source":"조사 · R-… · <이름>","review":false,"text":"<글>","attachments":[출처 링크],"repo":null,"repoPath":null,"repos":[…],"scout":"R-…","scoutAs":"change|demo"}`. 글 머리는 `새 기능 — <제목>` 또는 **`데모 · 예제 만들기 — <제목>`**(데모면 「지금 있는 기능만으로 따라 할 수 있는 데모 · 예제 — 홈페이지 게시는 마케팅 · 홍보 흐름」 두 줄이 붙음), 그 아래 `(조사 R-… 채택 — …)` · 요약 · 쓸모 · 관련 기능 · 덧붙인 말 · 조사 보고(블로그 초안, 12000자까지). 오케스트레이터는 보통 새 요청처럼 `new-change.sh … --event-fp <fp>`(→ `collect.py link-request --fp <fp> --key <key> --add`)로 change 를 만들고, 질문 · 단순 작업이면 `qa.py new --from-request <fp>`. `link-request` · `--from-request` 는 이 줄(종류 scout-adopt)의 지문도 받는다. 이으면 다음 회차에 받은 사건 결과가 `change 만듦 — <key>` 로, 항목은 change 만듦(change 칸에 key)으로 바뀐다.
  - `scout-drop`(PO): key = 번호, 글 첫 줄 = `reason=known`(이미 알고 있음) · `irrelevant`(우리 제품과 상관없음) · `low`(가치가 낮음) · `dup`(다른 항목과 같음) · `other`(기타) 가운데 하나(필수), 그 아래 메모(선택). 장부에 까닭과 함께 남아 다시 제안하지 않는다. inbox `scout-drop`(알림만).
  - 받은 사건 결과 글은 위 「받은 사건」 표. dry-run(`collect.py --dry-run --simulate scout-adopt R-… as=demo`)은 할 일만 찍는다.
- **조사 에이전트 `tools/scout/run.py`**(launchd `local.changeboard.scout` — `StartCalendarInterval` 매시 0분, `run.py tick`):
  - **(2026-12-20 · V-1220-04) 하루 조사 빈도 — 밀린 조사가 쌓이면 주 1회**: PO 「소프트웨어 공장 대시보드의 연구 조사 스케줄이 매일 새벽 5시인 설정을, 일정량이 쌓이면 주 1회로 줄이도록」.
    - **밀린 조사** = `scout.json` 항목 가운데 상태가 열린 것(새로 · 추가 조사 중 · 보고 있음 — 대시보드 「조사」 칸의 「열린 것」과 같은 상태)이고 갈래가 아키텍처(`arch`)가 아닌 것의 수. 채택 · change 만듦 · 버림은 처리한 것이라 세지 않는다. 아키텍처 위반은 점검이 따로 쌓고 하루 조사를 줄여도 줄지 않아 세지 않는다(대시보드 「열린 것」 수에서 「아키텍처」 칩 수를 뺀 값). 뜻은 읽지 않고 상태 · 갈래 글자만 센다(`scout.backlog`).
    - **빈도**(`scout.daily_plan`): 밀린 조사가 `backlogMax` 보다 적으면 **매일**(예전 그대로). `backlogMax` 이상이면 **주 1회** — 정한 요일(`weeklyDay`)의 05시대 회차에 한 번, 그 요일 05시에 맥이 꺼져 있었으면 그 뒤 첫 05시대 회차에. 정한 요일부터 다음 정한 요일 전까지 이미 끝낸 하루 조사(`runs` 의 `daily` — 손으로 돌린 `run.py daily` 포함)가 있으면 그 주기는 건너뛴다(실패한 회차는 세지 않아 다음 05시대 회차에 다시 해 본다 — 같은 날은 예전처럼 다시 돌지 않음). 사람이 처리해 기준 아래로 줄면 다음 05시대 회차부터 다시 매일이다.
    - **설정**: 이 맥의 `<설정 폴더>/scout.json` 의 `"daily"` — `backlogMax`(밀린 조사 기준 · 기본 **15** · `0` 이면 줄이지 않고 늘 매일) · `weeklyDay`(주 1회일 때 도는 요일 · `mon`~`sun` · `월`~`일` · `0`~`6`(월=0) · 기본 **`mon`**). 예: `{"daily": {"backlogMax": 15, "weeklyDay": "mon"}}`. 없으면 기본값이다. 고친 설정은 다음 회차부터 따른다(plist · 다시 설치 필요 없음).
    - **줄이는 것은 하루 조사(Sonnet 회차 + 그날의 Gemini Deep Research — 난제 포함)뿐이다.** 추가 조사 · 조사 요청(매 회차) · 곧장 조사(`--now`) · 손으로 돌린 `run.py daily` · 아키텍처 점검(같은 05시대 회차지만 따로 정함 — 하루 · 주간 그대로)은 줄이지 않는다.
    - **보이는 곳**: 건너뛴 날은 그날 처음 한 번만 수집기 로그에 `조사: 하루 조사 건너뜀 — 주 1회(<요일>) — 밀린 조사 N개, 기준 M개 이상 · 다음 <YYYY-MM-DD>(<요일>) 05:00` 한 줄(같은 05시대에 다시 깨어도 더 쓰지 않음 — `scout.json` `dailySkip` = `{"day","backlog","max","next"}`). inbox · watch 의 `scout` 줄은 예전 그대로(건너뜀은 남기지 않음). `run.py status` 에 `하루 조사: <매일|주 1회(<요일>)> — 밀린 조사 N개, 기준 M개 <아래|이상> · 다음 …` 과 상태별 수 · 세지 않은 아키텍처 수 · 마지막으로 건너뛴 날. 대시보드 「조사」 칸 머리 글에 「처리하지 않은 조사가 많이 쌓이면 주 1회로 줄여요」(지금 빈도 · 수는 시트 · 스냅숏에 없음 — 약속 판은 그대로).
  - **하루 조사**: 한국 시각 **05시대 첫 회차**에서 한 번(맥이 꺼져 있었거나 그 시각에 자고 있다 깨어 늦게 돌면 그날은 건너뜀 — 밀린 조사가 쌓였으면 위 「하루 조사 빈도」대로 주 1회). 입력 묶음 = 우리 제품 라인업 · 노트 앱 capability 목록(`notes-app/openspec/specs/*/spec.md` 첫 제목) · 재작업이 많은 change 상위 5개(스냅숏 `stats` 의 재작업 회차 `rounds` 수 · 갈래 · 유형 — 위 「사람 · 유형 · 재작업 · 영상 통계」, 보드에서 빠진 것도. (v1.15) **이슈(뿌리) 기준** — 같은 이슈로 뒤에 온 change 는 따로 세우지 않고 뿌리에 모은 수(뿌리의 회차 + 묶음 안 change 의 회차, 「→ 뿌리」 줄 빼고)로, 신호 글 끝에 ` · 같은 이슈로 다시 옴 N`. `stats` 가 없는 옛 스냅숏이면 스냅숏 + 이 맥의 받은 사건 기록: 피드백 · 거절 · 다시 검수(Accept 두 번 이상) · 연구 · 병합 실패로 대신) · 장부 요약 · **오늘 갈래**(재작업 해법 → UI/UX → 신제품 · 뉴스 → 기술 · 오픈소스를 날마다 돌림 — 그 갈래는 깊게 2~3개, 나머지는 가볍게 0~1개씩). 새 항목은 **하루 최대 5개**.
  - **헤드리스 Claude**: `claude -p --model sonnet --restricted --tools WebSearch,WebFetch,Write --allowedTools WebSearch WebFetch Write --permission-mode dontAsk --strict-mcp-config --no-session-persistence --output-format json`, 프롬프트는 표준 입력, 작업 폴더는 그 회차 폴더 `~/.cache/change-board/scout-runs/<YYYYmmdd-HHMMSS>-<종류>/`(상태 폴더가 ~/.claude 아래일 때 — Claude Code 가 ~/.claude 를 보호해 헤드리스 Write 가 거절되므로 · `SCOUT_RUNS_DIR` 로 바꿈)(`--restricted` 가 파일 도구를 이 폴더 안으로 묶는다 — 셸 · MCP · 훅 · 사용자 설정 없음 · git push 없음). 환경 변수는 PATH · HOME · USER · LOGNAME · LANG · TMPDIR · SHELL · TERM 만 넘긴다(토큰 · 키가 든 변수와 파일을 넘기지 않음). 결과는 `candidates.json`(없으면 마지막 답의 JSON) — run.py 가 꼴(갈래 · 제목 · 요약 · 출처 링크 1개 이상 · capability 이름은 목록에 있는 것만)을 보고, 비밀값 · 메일 · 전화 꼴은 가린다.
  - **추가 조사 · 조사 요청**: 매 회차(하루 조사 뒤) 추가 조사 중 항목을 오래된 것부터 2개까지. 블로그 형식 보고 `report.md` 의 절(이 이름 · 이 순서): 한 줄 요약 · 무엇인가 · 어떻게 동작하나 · 다른 제품은 어떻게 하나 · **우리 제품 라인업과의 관계**(`<설정 폴더>/products.md` 에 적은 제품 가운데 어느 제품의 어느 기능) · **추가 개발 없이 데모로 보일 수 있는가**(지금 기능만으로 따라 할 수 있는 예제 · 데모 시나리오) · **개발이 필요하면 무엇을**(결함 해결 · 개선 · 새 기능 · capability · 크기 S/M/L) · 위험 · 출처. `meta.json` 으로 출처를 보태고, 갈래 요청이면 제목 · 요약 · 쓸모 · 관련 기능 · `dupOf` 도 채운다. 한국어는 codex astra(`codex exec -m gpt-6-astra -s read-only --ephemeral -o …`)로 다듬는다 — 링크가 하나라도 빠지거나 60% 아래로 짧아지면 원문. 끝나면 보고 있음. 모델이 도는 동안에는 큐 잠금을 잡지 않는다(그 사이 버리면 보고만 붙고 상태는 버림 그대로).
  - **곧장 조사(채팅)**: `run.py --now --input <파일 | URL> [--note "<사람 말>"]` — 음성 · 영상(m4a · mp3 · wav · webm · mp4 · mov …, 드라이브 주소 포함)은 `.claude/tools/change/transcribe.py` 로 받아쓰고, 글 · md · html · json · pdf(pdftotext) · docx 는 읽고, 웹 주소는 모델이 가져온다. 항목 하나(갈래 요청)를 만들고 같은 회차에 보고까지(보고 있음). 대시보드 조사 요청의 첨부도 같은 길(음성 첨부는 받아쓰기, 드라이브 문서는 대시보드 앱 연결로 올라가 이 맥 토큰으로 못 읽을 수 있음 — 그때는 출처로만).
  - (v1.15) **해결되지 않은 난제가 먼저**: 하루 조사 때 스냅숏 `stats` 의 난제 묶음(위 「같은 이슈」 — 묶음 재작업 많은 것 · 최근 것부터) 가운데 `scout.json` `issues` 장부(`{뿌리 key: {"at","day","rework"(그때 묶음 재작업),"gemini"(결과),"item","items"}}`)에 없거나, 그 뒤 묶음 재작업이 늘었거나, 지난번 Gemini 가 끝나지 못했고(로그인 · 한도 · 실패) 오늘 아직 해 보지 않은 것 하나를 고른다. 그날 Deep Research 는 **갈래와 상관없이 그 난제**로 한다(갈래가 재작업 해법인 날을 기다리지 않음 — 하루 1건 · 업로드 잠금 · 9400 Chrome 내 탭 규칙은 그대로). 같은 묶음은 새 재작업이 오지 않으면 다시 하지 않는다.
    - 질문 틀(뜻을 읽지 않고 채움 — 6000자까지): 「이 문제(묶음 요약 — 처음 요청 · 다시 온 change 수 · 묶음 재작업 · 난제인 까닭 / 되풀이된 증상 — 묶음 안 change 마다 kind · 까닭 · 요청 앞부분 / 우리가 해 본 해법과 왜 안 됐는지 — change 마다 바꾼 것(「## What Changes」 앞부분) · 받은 피드백(inbox · record.md 「## 피드백」) · 다시 온 까닭)를 다른 제품 · 오픈소스 · 연구는 어떻게 푸는가 — 표로, 우리에게 맞는 해법 3가지」. 회차 폴더에 `hard.json`(묶음 재료).
    - 하루 조사 프롬프트에 「오늘의 난제」 절을 덧붙이고, 모델은 후보와 따로 결과 JSON 의 `hard` 하나(제목 · 요약 · 쓸모 · 출처)를 낸다. run.py 가 **난제 조사 항목**을 만든다 — 갈래 재작업 해법 · `issue` = 뿌리 key · 하루 5개와 따로 · 처리 줄 `찾음 · <시각> · 조사 에이전트(난제 · 같은 이슈 <뿌리>)`. Gemini 보고가 있으면 그 보고를 붙여 「보고 있음」(처리 줄 `보고 · <시각> · Gemini Deep Research(난제)`), 없으면 「새로」. 모델의 `hard` 도 Gemini 보고도 없으면 만들지 않는다. 지난번에 만든 그 묶음의 항목이 아직 열려 있고 보고가 없으면 새로 만들지 않고 그 항목에 보고 · 출처를 붙인다. 회차 기록 메모 끝에 ` · 난제 <뿌리> → R-…`.
    - 난제 조사 항목의 추가 조사도 같은 질문 틀로 Gemini 를 쓴다(그날 한도가 남았을 때).
    - 채택(`as=change`)하면 새 요청(inbox propose 줄)에 `follows`(뿌리 key) · `followsKind: same-problem` · `followsWhy: 조사 R-… 채택 — 같은 이슈 묶음의 난제 해법` 을 싣고, 글에 「## 같은 이슈」 절(`--follows <뿌리> --follows-kind same-problem` 으로 이으라는 말)을 붙인다. 오케스트레이터가 그대로 `new-change.sh --follows …` 로 만들면 proposal 에 `- 고치는 change: <뿌리 key>` 가 달려 그 change 도 사슬에 든다. 이어지면(「change 만듦」) 수집기가 같은 이슈 장부에도 `{새 key: 뿌리, same-problem, source scout}` 를 적는다(proposal 줄이 있으면 그 줄이 이김 · 이미 장부에 줄이 있는 change 는 건드리지 않음 · 처리 줄 `같은 이슈 · <시각> · <key> → 뿌리 <뿌리>`). 데모 채택(`as=demo`)은 잇지 않는다.
  - **Gemini Deep Research(하루 1건)**: (v1.15) 난제가 없는 날은 예전대로 — 하루 조사의 갈래가 재작업 해법인 날(상위 재작업 기능으로 질문 틀을 채움)과 재작업 해법 항목의 추가 조사에서만, 그날 한도가 남았을 때. `gemini_research.py` — 9400 Chrome 에 **내 탭 하나**(`/json/new` → 끝나면 `/json/close`), 업로드 잠금(`~/.claude/tools/notes/upload.lock` — reclock.sh `RECLOCK_LOCK=upload` 와 같은 폴더 · 내 표지만 지움, 20분까지 기다림), 계정 `https://gemini.google.com/u/<N>/app`(N = `<설정 폴더>/scout.json` `gemini.authuser`, 없으면 1 — 2026-12-09 확인: u/1 = po 계정 · 입력창 있음 · Deep Research 는 「업로드 및 도구」 메뉴 안), `gemini.account` 가 있으면 화면 계정의 @ 앞이 같을 때만. **로그인 · 계정 선택 화면이면 아무것도 누르지 않고 실패(`login`)**, 한도 글이 보이면 그날 건너뜀(`quota`), 연구 계획의 「연구 시작」 → 끝날 때까지 30분. 장부 `scout.json` `gemini` = `{"day","used","last"}`(시작했거나 시간 초과면 1건으로 셈).
  - **남기는 것**: 회차마다 `scout.json` `runs`(120개) · 수집기 로그 `조사: <하루 조사|추가 조사|곧장 조사> <끝|보고 있음|실패> — <요약>` · inbox `{"at","kind":"scout","key":"daily|R-…","status","result","items":[번호…],"gemini"}` · 수집기 깨우기. 회차 잠금 `scout-run.lock`(tick 은 앞 회차가 돌면 건너뜀 — 종료 코드 3, `--now` 는 2시간까지 기다림).
  - 그 밖: `run.py daily [--focus …] [--only] [--max N] [--no-gemini] [--no-queue --out <파일>]` · `run.py deepen [--id R-…]` · `run.py status`(항목 수 · 하루 조사 빈도 · 회차 · Gemini) · `run.py plist`. 시험은 `SCOUT_CLAUDE_CMD` · `SCOUT_GEMINI_CMD` · `SCOUT_CODEX_CMD` · `SCOUT_TRANSCRIBE_CMD` · `SCOUT_LITE_SPECS` · `SCOUT_NOW` · `SCOUT_POLISH=0` 으로 가짜를 끼운다.
- **설치**(오케스트레이터가 main 병합 뒤, 사용자 승인으로): main 체크아웃에서 `bash tools/scout/install.sh`(plist 를 `~/Library/LaunchAgents/local.changeboard.scout.plist` 에 쓰고 bootstrap) · `--print`(보기만) · `--remove`. 로그 `<상태 폴더>/scout.out`.
- **대시보드**(약속 1.14 시트이고 「조사」 탭(미리 보기는 스냅숏 `scout`)이 있을 때만 — 1.13 이하 시트에서는 칸 · 단추를 모두 숨김):
  - 칸 「조사」(`?space=scout`, 질문 · 승인 요청 다음): 수 = 새로 + 보고 있음, 이 브라우저가 아직 안 본 항목 · 보고가 있으면 빨갛게(본 것은 localStorage `change-board-scout-seen` — 칸을 보면 읽은 것으로, 그 방문 동안은 「새로 옴」 · 「새 보고」 배지가 남음). 1분 읽기로만 새로 읽는다(20초 큐 읽기에는 없음).
  - 거르기: 갈래(전체 · 재작업 해법 · UI/UX · 신제품 · 뉴스 · 기술 · 요청) · 상태(열린 것 = 새로 · 추가 조사 중 · 보고 있음(기본) · 채택 · change 만듦 · 버림 · 전체).
  - 카드: 번호 · 갈래 · 상태(처리 중이면 「처리 중」) · 배지 · 찾은 때 · 제목 · 요약 · 쓸모 · 관련 기능 · 출처 링크 · 보고(접힘 — 새 보고면 펼침, 마크다운) · change 링크(보드에 있으면 그 change 자세히 보기) · 채택 갈래 배지(마지막 채택 처리 줄에서) · 처리 기록(접힘).
  - 단추: 「추가 조사」(새로 · 보고 있음 · 역할 누구나 — 확인 창, 더 알고 싶은 것 선택) · 「채택 · 새 기능」 · 「채택 · 데모 · 예제」(열린 것 · PO — 확인 창, 메모 선택) · 「버림」(열린 것 · PO — 까닭 다섯 가운데 하나를 골라야 보냄, 메모 선택). PO 가 아니면 「추가 조사」와 까닭 글만. 미리 보기 · 쓰기 권한 없음 · 역할 없음은 다른 큐와 같은 까닭 글. 보낸 뒤 「처리 중 · … — 수집기가 1분 안에 받아요」, 받지 않았으면 그 결과.
  - 「조사 요청」(칸 머리 — 역할 누구나): 새 요청 서랍을 조사 요청으로 연다(연구 요청과 같은 길 — 저장소 · 종류 · 녹음 · 계획 먼저는 숨김, 글 · 드라이브 파일 · 링크, 하나는 있어야 보냄, 쓰던 새 요청은 닫을 때 돌려놓음) → `scout-request` 한 줄 → 토스트 「「조사 요청」 보냈어요 — 수집기가 1분 안에 받아 조사 에이전트를 바로 깨워요.」. 단추 아래 마지막 조사 요청의 처리 중 · 결과(24시간, 결과 글의 R-번호를 누르면 그 카드로).

## 아키텍처 점검(v1.16 · 2026-12-10 — 새벽 5시 조사에 규칙 위반 점검 추가)
사용자 12-10: 「컨스티튜션에 위배될 법한 … 아키텍처의 표준이 어떻게 돼 있는지 현황 조사를 먼저 하고, 오케스트레이터가 오전 5시에 조사 작업을 할 때 마케팅만이 아니라 리팩토링과 관련해서 — 지금 구현되고 있는 것들에서 위배된 것들이 어떤 게 있는지, 또 전체적인 관점에서 … 워닝을 주고 조사할 수 있도록 … 레포트 주고 … 주기적으로」. 핵심 우려는 노트 앱의 비즈니스 로직이 프런트(JS) · Node 서버 · Supabase SQL 함수에 흩어져 있다는 점이다(클라이언트마다 버전이 다르고, 트랜잭션과 진실의 원천은 서버에 있어야 함). 이번 판은 **점검 틀**을 마련한다. 규칙 내용은 사람이 고친다.

- **규칙 파일**(change 보드 저장소 `scout/arch-rules/<약칭>.md` — 사람이 수정, 저장소마다 하나. 현재는 `notes.md`): 규칙마다 `### <번호> <제목>` 제목(번호 = 대문자 하나 + 숫자) 아래에 「뜻」 · 「위반 판단 기준」 · 「괜찮은 것」과 `- 기본 심각도: 높음|중간|낮음` 줄을 둔다. 제목과 심각도 줄만 형식으로 읽고, 나머지는 모델이 읽는다. 위반 기록이 번호를 참조하므로 번호는 바꾸지 않는다(삭제한 규칙의 번호는 비워 두고, 새 규칙에는 새 번호를 붙인다). `notes.md`는 현황 보고서(`~/reports/notes-architecture-audit-2026-12-10/report.md` — 비공개, 저장소 밖) 5장 (가) 「노트 앱 로직 배치 헌법 초안 — 10조」를 C1~C10으로 옮긴 것이다(진실의 원천은 서버 · 화면이 보낸 값은 사실이 아님 · 한 동작 = 한 API = 한 트랜잭션 · 정확성에 필요한 상태는 공유 저장소 · 무거운 일은 작업자 · DB에는 무결성과 권한만 · 한 규칙은 한 곳 · Classic과의 소유 경계 · 설치된 클라이언트는 얇게, 버전은 계약으로 · DB 변경은 파이프라인으로). 조마다 붙은 「위반 판단 기준」이 점검 기준이다. 여기에 헌법에 없는 spec-check 「사용자가 정한 원칙」 셋을 U1~U3으로 더했다(뜻은 모델이 정함 — 정규식 금지 · 공개 저장소에 비밀 · 실명 · 운영 보안 빈틈 금지 · 설정 값과 설계 기록은 문서에). 심각도 판단은 보고서 3.0을 따른다.
- **점검 대상**: 등록 저장소(repos.json) 중 규칙 파일이 있는 저장소다. 이 맥의 설정 `<설정 폴더>/scout.json`에서 `"arch"`로 변경한다. 설정 항목은 `repos`(약칭 목록 · 없으면 규칙 파일이 있는 저장소 모두) · `weeklyDay`(`mon`~`sun` · 기본 `mon`) · `reportsDir`(주간 보고 폴더 · 기본 `~/reports/arch-weekly`) · `fetch`(점검 전 `git fetch origin` · 기본 참) · `model`(기본 `opus`) · `dailyMax`(하루 새 항목 상한 · 기본 10) · `weeklyMax`(주간 위반 상한 · 기본 40) · `on`(거짓이면 끔)이다.
- **코드 사본**: 기본 가지(`origin/HEAD` → `origin/main` …, 원격이 없으면 로컬 `main`)의 head에서 코드 파일만 꺼내 회차 폴더 `repo/`에 둔다. 확장자(js · mjs · ts · vue · sql · py · kt · java · go · sh · html · yaml …), 폴더(node_modules · dist · e2e · tests · docs · openspec(config.yaml은 포함) · .claude 등은 제외), 크기(300KB 초과는 제외)만 보고 고른다. `.env*`는 넣지 않는다. `git cat-file --batch`로 꺼내므로 해당 저장소의 작업 트리 · 인덱스 · 가지 · 작업 트리 목록은 건드리지 않는다. 회차가 끝나면 `repo/`를 지우고 프롬프트 · 답 · diff · 규칙 사본만 남긴다.
- **헤드리스 Claude(읽기 전용)**: `claude -p --model opus --restricted --tools Read,Grep,Glob --allowedTools Read Grep Glob --permission-mode dontAsk --strict-mcp-config --no-session-persistence --output-format json`. 작업 폴더는 회차 폴더(`~/.cache/change-board/scout-runs/<시각>-arch[-weekly]-<약칭>/`)이며, 쓰기 도구는 없다. 결과는 마지막 답에 담긴 JSON `{"findings": [{"rule","kind":"violation|suspect","severity":"high|medium|low","file","line","anchor","title","why","fix","security","known": "V-NN"}], (주간) "resolved": [V 번호], "overview", "notes"}`이다. 수집기와 run.py는 **형식만** 확인한다. 규칙 번호가 규칙 파일에 있는지, 파일이 사본에 있는지, 줄 번호가 파일 범위 안인지(밖이면 줄 번호를 버림), 심각도 표현이 맞는지(한국어 높음 · 중간 · 낮음도 허용, 알 수 없으면 규칙의 기본 심각도)만 확인한다. 비밀값 · 메일 · 전화 형식은 가린다. 위반 여부와 같은 위반인지는 모델이 판단한다.
- **위반 번호 · 같은 위반**: 위반은 저장소마다 `V-01`부터 번호를 받고, 장부 열쇠(지문)는 `<약칭>/V-NN`이다. 새 위반에는 장부(기준선 포함)의 가장 큰 번호 다음 번호를 붙인다(노트 앱는 V-41부터 — 보고서의 번호를 이어 쓴다). 같은 위반인지는 ① 모델이 프롬프트의 「이미 아는 위반」을 보고 `known`에 붙인 번호(`V-12` · `notes/V-12` 형식, 장부에 있을 때만), ② 문자열 일치(`identity` = `sha1(<약칭>|<규칙>|<파일>|<앵커 소문자>)` 앞 12자 — 줄 번호는 제외) 순서로 확인한다. 사라졌던(`gone`) 위반이 다시 나오면 같은 번호로 올린다(「다시 나타남」). 같은 위반 묶음은 저장소 · 규칙 · 파일이 같고 앵커만 다른 위반이다.
- **기준선**(change 보드 저장소 `scout/arch-baseline/<약칭>.json` — 사람이 수정. 노트 앱는 현황 보고서 3.1의 위반 40건 V-01~V-40 · 높음 12 · 중간 20 · 낮음 8): `{"repo","date","commit": 보고서가 본 커밋,"source": 보고서 경로,"violations": [{"vid","rule","severity","file","line","anchor","title","also": [같은 위반의 다른 자리],"security"}]}`. 해당 저장소의 첫 점검(또는 파일에 새 번호를 추가한 뒤의 점검)에서 장부에 없는 번호만 `state: baseline`(이미 아는 위반 — 항목으로 올리지 않음)으로 넣는다. 처음 넣을 때 장부에 마지막 점검 커밋이 없으면 기준선 `commit`으로 두고(첫 하루 점검은 보고서가 본 커밋 이후부터), 주간 기준도 기준선으로 둔다(`weekly` = 그 날짜의 주 · 건수 · 번호 · `baseline: true` — 그 주에는 주간 점검을 다시 하지 않고, 다음 주 주간 보고는 기준선과 비교한다). 회차 메모에 `기준선 N건을 장부에 넣음(…)`을 남긴다. `--dry`는 읽은 사본에만 넣는다.
- **보안 성격의 위반**: 기준선의 `security: true`(노트 앱는 V-12 · V-31 · V-39)와 모델이 `security: true`로 낸 위반은 **위치와 성격만** 남긴다. 제목에는 성격을 한 줄로 적고(기준선은 `보안 — …`) 까닭 · 고칠 방향은 버린다. 항목 요약은 `보안 성격 — 위치와 성격만 적어요(우회 · 재현 방법은 적지 않음).`로 두고, 「위반」 칸에는 ` · 보안`, 주간 보고 표에는 `(보안)`과 고칠 방향 `—`를 넣는다. 이미 아는 보안 위반은 모델이 새 제목 · 까닭을 내도 장부에 기록된 성격을 유지한다(장부 · 시트 · 보고서 · inbox 어디에도 우회 방법이 남지 않음). 채택한 새 요청 글에는 「우회 · 재현 방법은 이 글 · proposal · PR · 스펙에 적지 않아요」 한 줄을 붙인다.
- **장부** `scout.json`의 `arch` — 조사 큐와 같은 파일과 잠금을 쓴다.
  - `repos.<약칭>` = `{"commit": 마지막으로 본 기본 가지 커밋, "ref", "at", "day", "weekly": {"week": "2026-W51", "day", "at", "commit", "report": 보고서 경로, "item": 요약 항목 번호, "counts": {"high","medium","low"}, "fps": [이번 주 장부 열쇠][, "baseline": true]}, "baseline": {"at","date","source","commit","count"}}`.
  - `fps.<약칭>/V-NN` = `{"repo","vid","rule","ruleTitle","file","anchor","group","hash"(identity),"line","severity","title","sensitive","also","first","last","seen","state","item","items","changes","commit","from"}`. `state`: `baseline`(기준선 — 이미 아는 위반) · `open`(조사 칸에 있음) · `adopted`(채택) · `made`(change로 수정 중) · `dropped`(버림 — 까닭) · `report`(보고서에만 기록 — 주간의 중간 · 낮음, 하루 상한을 넘은 것) · `gone`(사라짐).
- **하루 점검**(tick 05시대 — 저장소마다 그날 한 번): 장부의 `commit`부터 기본 가지 head까지 점검한다. 장부가 없거나 해당 커밋이 head의 조상이 아니면 하루 전부터 본다(기준선이 있으면 처음에는 기준선 커밋 이후부터). 새 커밋이 없거나 코드 파일이 바뀌지 않았으면 모델을 부르지 않고 장부만 갱신한다. 프롬프트에는 규칙 원문 · 이번 범위의 커밋 목록(코드 파일만) · 바뀐 코드 파일(A · M · D) · diff(앞 12만 자, 전체는 `input/diff.patch`) · 이미 아는 위반 모두(기준선 포함 · 바뀐 파일의 위반부터 · 150줄까지)를 넣는다. 할 일은 「이번 diff 가 새로 넣거나 바꾼 코드의 위반만 — 옛 위반은 주간이 봄, 아는 위반과 같은 문제(다른 자리에 하나 더 생긴 것 포함)는 그 번호로 묶고 **새로 생긴 위반만** 센다」이다. 장부에 없는 위반은 다음 번호로, `gone`이던 위반은 같은 번호로 새 항목을 만든다(하루 `dailyMax`까지, 넘으면 `report`). 이미 아는 위반(기준선 포함)은 `last` · `seen` · 줄만 갱신한다. 실패하면 장부 커밋을 갱신하지 않는다(다음 날 이어서 점검).
- **들어온 커밋 · PR**: 위반 줄에 `git blame -L <줄>,<줄> <head>`를 실행해 나온 커밋을 적는다(줄이 없으면 해당 파일을 마지막으로 바꾼 커밋). PR은 해당 커밋 제목의 `(#N)`에서 찾거나, 이후의 `Merge pull request #N` 병합(`git log --merges --ancestry-path`, 오래된 순) 중 해당 커밋이 첫 부모(병합 전 기본 가지)에 아직 없던 첫 병합에서 찾는다. git 메시지 형식과 조상 관계만 본다.
- **주간 점검**(정한 요일 — 기본 월요일 — 05시대 회차, 그 요일에 맥이 꺼져 있었으면 그 주의 다음 05시 회차, 주(월~일 · 한국 시각)에 한 번): 저장소 전체가 규칙을 지키는지 살핀다. 이미 아는 위반 목록을 주고 하나씩 다시 확인하게 한다(남아 있으면 `known`, 고쳐졌으면 `resolved`).
  - 사라진 위반은 모델이 `resolved`에 적었거나 형식으로 사라졌음을 확인할 수 있는 위반이다(코드 파일인데 사본에 없음 · 식별자 형식의 앵커가 해당 파일의 글에 없음). 이미 아는 위반이 답에 없고 형식으로도 사라졌는지 확인할 수 없으면 「다시 확인 못 함」으로 둔다(상태 유지).
  - 보고서 `<reportsDir>/<약칭>-<YYYY-MM-DD>.md`(저장소 밖 · 커밋하지 않음): 머리(저장소 · 기본 가지 @ 커밋 · 규칙 파일과 그 지문 · 지난 점검) · 「한눈에」(심각도별 이번 주 · 지난주 · 증감, 새로 나옴 · 그대로 · 사라짐 · 다시 확인 못 함) · 「전체 소견」(모델이 쓰고 codex astra로 다듬음) · 「규칙별」 · 「새로 나온 위반」 · 「그대로인 위반」(번호 · 심각도 · 규칙 · 위치 · 내용 · 고칠 방향 · 커밋 · PR · 조사 번호) · 「사라진 위반」 · 「다시 확인하지 못한 아는 위반」 · 「읽는 법」을 담는다. 해당 폴더에 쓸 수 없으면 회차 폴더에 쓰고 메모를 남긴다.
  - 조사 항목: 새로 나온 「높음」만 항목으로 만든다(출처에 보고서 경로 한 줄). 중간 · 낮음은 보고서와 장부(`report`)에만 남긴다. 회차마다 **요약 항목** 하나를 만든다. 갈래는 아키텍처, 상태는 「보고 있음」, 제목은 `주간 아키텍처 점검 — <약칭> <날짜>`로 둔다. 보고에는 보고서 본문을, 출처에는 보고서 경로와 점검한 커밋을 넣고 심각도 칸은 비운다. 지난주 요약 항목이 아직 열려 있으면 「버림」(`까닭: 기타 — 다음 주 점검 R-… 로 대신함`, 버린 사람 「조사 에이전트」)으로 닫는다.
- **조사 큐(갈래 `arch` · 시트 글 「아키텍처」)**: 항목의 `arch` = `{"repo","rule","ruleTitle","severity","kind","file","line","anchor","why","fix","commit","commitSubject","pr","fp","vid","group"[,"sensitive"],"mode": "daily|weekly"[,"report"]}`(요약 항목은 `{"weekly": true,"repo","counts","report","commit"}`). 제목은 모델이 쓴 한 줄, 요약은 까닭 + `고칠 방향: …`, 쓸모는 `개선 — 규칙 <번호> <제목> — <위반|의심>(<심각도>)`, 출처는 `커밋 <7자리> — <제목> <커밋 주소>` · `PR #N <주소>`로 둔다(원격이 없는 저장소는 글만). 처리 줄은 `찾음 · <시각> · 아키텍처 점검(<하루|주간> · <약칭>[ · 다시 나타남])`이다. 아키텍처 항목은 본 것 장부(`seen`)에 넣지 않는다. 웹 조사의 중복 제거와 섞이지 않게 하기 위해서다.
  - 탭 「조사」 끝에 칸 둘을 추가한다: **「심각도」**(`높음|중간|낮음`, 아키텍처가 아니거나 요약 항목이면 빈칸) · **「위반」**(`V-NN · 규칙 <번호> · <위반|의심>[ · 보안] · <파일>[:<줄>][ · 커밋 <7자리>][ · PR #N]`, 요약 항목은 `주간 점검 · <약칭> · 높음 n · 중간 m · 낮음 k`).
  - **추가 조사는 받지 않는다**(`scout-deepen` → `거절: 아키텍처 항목은 추가 조사 없이 채택 · 버림(주간 점검 보고가 전체를 봐요)`).
  - **채택**은 `as=change`만 받는다(`as=demo` → `거절: 아키텍처 항목은 채택 · 개선(as=change)만`). inbox의 새 요청 줄은 `{"kind":"propose","key":"<위반의 저장소 약칭 — 등록돼 있지 않으면 auto>","status":"received","result":"접수 — change 로 만드는 중"(auto 면 「저장소 배분 대기」),"type":"개선","repo","repoPath","scout":"R-…","scoutAs":"change","arch":"<지문>", …}`이다. 받은 사건의 결과는 `채택(개선) — 새 요청으로 넘김(저장소 <약칭>)`이다. 글 제목은 `개선(리팩토링) — <제목>`으로 둔다. 그 아래에 「위반」(규칙 · 심각도 · 위치 · 들어온 커밋 · PR) · 「까닭」 · 「고칠 방향」 · 「규칙 <번호> 원문」 · 「덧붙인 말」 · 「유형」(`--type 개선` — 동작은 그대로 두고 로직의 위치만 옮김) · (요약 항목이면) 「주간 점검 보고」 경로를 둔다. 지문 장부의 상태는 `adopted`가 된다.
  - **같은 위반 → follows**: 같은 지문이나 같은 위반 묶음(저장소 · 규칙 · 파일)을 앞서 고친 change가 있는지 지문 장부의 `changes`에서 찾는다. 같은 지문을 우선 찾고, 그중 가장 최근에 만든 것을 고른다. 해당 change가 있으면 새 요청에 `follows` · `followsKind: same-problem` · `followsWhy: 같은 위반(V-NN · 규칙 <번호> · <파일>) 다시 — 앞서 <key> 로 고침`을 넣는다. 글에는 「같은 위반」 절(`--follows <key> --follows-kind same-problem`)을 붙인다. 처리 줄은 `채택 · <시각> · <이름> · 개선[ · <메모>][ · 같은 위반 → <key>]`이다. change로 이어지면(「change 만듦」) 지문 장부의 상태를 `state: made`로 바꾸고 `changes`에 key를 추가한다. follows가 있으면 같은 이슈 장부(follows.json — source scout)에도 적는다. 처리 줄은 `같은 이슈 · <시각> · <key> → 앞서 고친 change <key>`이다. 이렇게 같은 위반이 되풀이되면 v1.15 재작업으로 센다.
  - **버림**: 지문 장부에 `state: dropped`와 까닭을 남긴다. 같은 지문은 다시 올리지 않는다(주간 보고에는 「버림」으로 표시).
- **경고**: 새 「높음」 항목이 생기면 inbox에 `{"at","kind":"arch-warn","key":"<약칭>","status":"높음 N","result":"아키텍처 경고 — <약칭> 높음 N건 새로(<하루|주간> 점검): R-… 규칙 … · <파일>:<줄> · … — 대시보드 「조사」 칸 아키텍처에서 채택 · 버림","items":[번호…][,"report"]}` 한 줄을 남긴다. 오케스트레이터 watch(`.claude/tools/change/watch.sh` — 수정하지 않음)가 이를 `change 보드: arch-warn <약칭> — 아키텍처 경고 — …`로 보여 준다. 회차마다 조사 회차 줄(`{"kind":"scout","key":"arch-<약칭>|arch-weekly-<약칭>","status","result","items"}`)과 수집기 로그 `조사: 아키텍처 점검(<하루|주간>) <끝|실패> — <약칭> — <요약>`도 남긴다. `scout.json`의 `runs`에도 기록한다(mode는 `arch` · `arch-weekly`, focus는 약칭).
- **run.py**: `run.py arch [--repo notes] [--weekly] [--since-days N] [--dry] [--out <파일>]` — 한 번 실행한다. `--dry`는 큐 · 장부 · 잠금 · 로그 · inbox에 아무것도 쓰지 않고 결과 표만 화면에 보여 준다(가져오기도 하지 않으며, 주간 보고서는 회차 폴더에 씀). `run.py status`는 저장소별 마지막 하루 · 주간 점검과 지문 상태별 수를 보여 준다. 시험 환경 변수: `SCOUT_ARCH=0`(tick에서 끔) · `SCOUT_DAILY=0`(tick에서 웹 조사를 끔) · `SCOUT_ARCH_RULES` · `SCOUT_ARCH_REPORTS` · `SCOUT_ARCH_WEEKDAY` · `SCOUT_ARCH_FETCH=0` · `SCOUT_ARCH_MODEL` · `SCOUT_ARCH_REPOS` · `CHANGEBOARD_REPOS`.
- **대시보드**(「정보」 약속 판 1.16 이상일 때):
  - 「조사」 칸의 갈래 필터에 「아키텍처」 칩을 둔다(약속 1.15 이하 시트에는 없음 — 데이터에 해당 갈래가 있을 때만 다른 알 수 없는 갈래처럼 표시).
  - 카드에는 **심각도 배지**(높음 빨강 · 중간 노랑 · 낮음 테두리)와 「위반」 줄(`위반 V-41 · 규칙 C1 · 위반 · src/…:88 · 커밋 … · PR #41`)을 보여 준다. 요약 항목에는 「점검」 줄을 보여 주고 배지는 두지 않는다. 열린 「높음」 카드 왼쪽에는 빨간 선을 둔다.
  - 단추는 「채택 · 개선」 · 「버림」만 둔다(추가 조사 · 데모 채택 없음). 확인 창에는 「이 위반을 고치는 개선(리팩토링) change 요청으로 넘겨요 — 저장소는 위반이 있는 곳, 유형은 「개선」 … 같은 위반을 앞서 고친 change 가 있으면 그 change 에 이어져요」라고 쓴다. 보내는 줄은 `scout-adopt` · `as=change`이며, 그 아래에 메모를 둔다. 채택한 뒤에는 채택 갈래 배지 「개선」을 보여 준다.
  - 통계 첫 줄(`#stSum`) 끝에 **「아키텍처 경고 N(높음 n)」** 칸을 둔다. N은 열린(새로 · 보고 있음) 아키텍처 위반 수이며, 요약 항목은 세지 않는다. 높음이 있으면 빨간 테두리를 두른다. 누르면 「조사」 칸에서 열린 아키텍처 항목만 걸러 보여 준다. 필터(기간 · 요청자 …)와는 상관없다. 위반이 없으면 0이며, 칩을 누르면 「아직 아키텍처 위반이 없어요 — …」를 보여 준다.

### 오케스트레이터 — 아키텍처 점검 다루기
- **규칙 고치기**: change 보드 저장소의 `scout/arch-rules/<약칭>.md`를 고친다(보통 change로). 형식(`### <번호> <제목>` · `- 기본 심각도:`)을 지키고 번호는 바꾸지 않는다. 고친 규칙은 다음 05시 회차부터 적용한다. 새 저장소를 점검하려면 `<약칭>.md`를 하나 더 만든다(repos.json에 등록된 약칭). 고친 뒤 `python3 tools/scout/run.py arch --repo <약칭> --since-days 3 --dry`로 결과 표를 먼저 본다(아무것도 쓰지 않음). 기준선(`scout/arch-baseline/<약칭>.json`)도 같은 방식으로 고친다. 번호를 추가하면 다음 점검에서 장부에 없는 번호만 넣고, 이미 넣은 번호는 장부(`scout.json` `arch.fps`)를 따른다. 보안 성격이면 `security: true`와 성격만 적은 제목(`보안 — …`)을 둔다.
- **경고를 받으면**(watch의 `arch-warn` 줄): 항목 번호와 위치를 확인해 사용자에게 알린다. 채택 · 버림은 PO가 대시보드에서 고른다. 오케스트레이터는 대신 고르지 않는다. 보안 성격(「위반」 칸의 ` · 보안`)이면 위치와 성격만 전하고, 우회 방법은 채팅 · PR · 스펙 · 결정 기록에 쓰지 않는다.
- **채택을 받으면**(inbox의 `propose` 줄에 `scout` · `type: 개선`): 일반 새 요청처럼 `new-change.sh <저장소> … --type 개선 --event-fp <fp>`로 change를 만든다. 줄에 `follows`가 있으면 `--follows <key> --follows-kind same-problem --follows-why "<followsWhy>"`를 붙인다. 리팩토링 change는 동작을 바꾸지 않는다. 옮기기 전후에 같은 시험을 실행해 동작이 같은지 확인하고, 결과를 record.md에 남긴다.
- **주간 보고 읽기**(월요일 아침): 「조사」 칸의 `주간 아키텍처 점검 — <약칭> <날짜>` 요약 항목(보고 = 보고서 본문)이나 `~/reports/arch-weekly/<약칭>-<날짜>.md`를 연다. 「한눈에」의 증감 · 「전체 소견」 · 「새로 나온 위반」을 사용자에게 몇 줄로 전한다. 「다시 확인 못 함」이 늘면 규칙이나 앵커가 불명확하다는 뜻이므로 규칙 파일을 손볼지 묻는다.

## 작업 진행(v1.26 · 2026-12-25 — 훅이 모은 구현 진척)
요청(C-1225-03): 「매우 오래 걸리는 작업은 진척을 전혀 살펴볼 수 없다 — 훅을 걸어 진행 상태 중 주요 이미지나 기타 로그를 모아 구글 시트에 반영 · 가능한 에이전트가 아닌 단순 훅이나 반복 스크립트로」. 설계: `openspec/changes/archive/2026-12-25-agent-progress-hook/design.md`. **모델(LLM)은 이 길 어디에도 없다** — 뜻을 읽지 않고 도구 이름 · 경로 · 끝 코드 · 정해진 낱말만 센다.
- **훅**(`collector/progress_hook.py` → `changeboard/progress_event.py`, 표준 라이브러리만): Claude Code 전역 설정의 `PostToolUse` · `PostToolUseFailure`(matcher `*` · `async: true` · timeout 5초 — 끝 코드가 0 이 아닌 Bash 는 PostToolUseFailure 로만 온다, 실측). 표준 입력의 훅 JSON 에서 대상 파일(`tool_input.file_path` · `notebook_path` · `path`) > Bash 명령 앞의 `cd <곳>` · `git -C <곳>` > `cwd` 차례로 자리를 정하고(v1.31 — `cwd` 는 세션이 그 작업 트리에서 켜졌을 때(`CLAUDE_PROJECT_DIR`)나 명령에 그 작업 트리 경로만 적혀 있을 때만 믿는다. 서브 에이전트의 `cwd` 는 부모 세션이 머물던 폴더일 수 있다. 같은 명령 안의 글자 대입 변수는 풀고, 풀 수 없으면 남기지 않는다. 고객 비공개 저장소의 경로가 적힌 명령은 다른 change 에 남기지 않는다), 그 자리가 **목록(index.json)에 있는 작업 트리 안일 때만** 한 줄을 덧붙인다. 밖이면 아무것도 쓰지 않는다. 늘 끝 코드 0 · 출력 없음(고장 나도).
  - 목록 `<상태 폴더>/progress/index.json`(수집기가 회차마다 — 작업 트리가 바뀔 때만 다시 씀): `{"version":1,"worktrees":[{"path","real"?,"changes":[{"key","file","dir":"openspec/changes/<이름>"}],"tests"?,"private"?}],"private"?:["<고객 비공개 저장소 경로>"]}`. 등록 저장소(repos.json)의 열린 change 가운데 작업 트리가 있는 것(수집기의 `where.worktree` 그대로 — 따로 찾지 않음). 종료 · 버림 · main/master 작업 트리 · 수집기 임시 작업 트리는 뺀다. 한 작업 트리에 change 가 여럿이면 바꾼 파일이 `openspec/changes/<이름>/` 아래인 change, 아니면 첫 change(가지 끝 이름이 change 이름과 같은 것 먼저 · 그다음 바뀐 때 늦은 것).
  - 기록 `<상태 폴더>/progress/<약칭>__<이름>.jsonl`, 한 줄 = `{"t":"<+09:00 ISO>","ts":<epoch 초>,"tool","fail"?,"what"?,"media"?,"bg"?,"int"?,"exit"?,"test"?,"texit"?,"push"?,"commit"?,"agent"?,"aid"?,"desc"?,"todo"?,"items"?,"plan"?}`(훅이 비동기라 줄 차례가 조금 섞일 수 있다 — 수집기는 `ts` 로 다시 늘어놓는다).
    - `what`: 고침 · 씀 · 읽음 = 작업 트리 기준 상대 경로. Bash = **명령 첫 낱말만**(`env` · `time` · `timeout N` · `rtk`(rtk proxy) 같은 감싸는 말은 건너뜀 · 이름 꼴이 아니면 `명령`). 명령 전체 · 인자 · 파일 내용 · 출력은 남기지 않는다. 그 밖 도구는 이름만.
    - `media`: 대상 경로의 확장자가 png · jpg · jpeg · webp · gif · mp4 · mov 이면 참(경로는 `what`). 파일 도구(Read · Edit · Write …)의 대상만 본다 — Bash 가 만든 그림(Playwright 사진 등)은 에이전트가 그 그림을 Read 로 열어 봤을 때 잡힌다.
    - `exit`: PostToolUseFailure 의 `error` 첫 줄 `Exit code N` 의 N(PostToolUse 로 온 Bash 는 0 — 끝 코드 칸이 없다). `int` = 중단(`is_interrupt`), `bg` = 배경 실행(끝 코드 모름).
    - `test`: 명령 조각(`;` `&&` `|` 로 나눔) 가운데 시험 꼴이 있으면 그 꼴 이름 — 알려진 꼴 `node --test` · `pytest` · `python3 -m pytest` · `npx playwright test`(`install` · `screenshot` 은 시험 아님) · `python3 -m unittest`, 뒤에 `--version` · `-V` · `--help` · `-h` · `--list` · `--collect-only` · `--co` · `--list-tests` 가 있으면 시험 아님 + repos.json 그 저장소의 `"tests"`(낱말 앞부분이 같으면). `python` · `python3.x` 는 `python3` 로, 작업 트리 안 절대 경로는 상대로 맞춘 뒤 본다.
    - `texit`: 그 **시험 조각의** 끝 코드 — `exit` 는 Bash 호출 전체의 것이라 셸 규칙으로 알 수 있을 때만 적는다. 여러 줄 명령(역슬래시 + 줄바꿈 · 연산자 뒤 줄바꿈)도 셸처럼 이어 읽는다. 시험 앞: `||` 가 있으면 없음 · `&&`(시험 앞에 `set -o pipefail` 이면 `|` 도, `set -e` 면 `;` · 줄바꿈도)가 있으면 `exit` 0 일 때만 봄(맨 앞의 `cd <있는 폴더>` · `set …` 조각은 뺌). 시험 뒤: 시험이 마지막 조각이고 뒤에 `|` · `&` · here-document 가 없으면 `exit` 그대로 · `&&` 로만(pipefail 이면 `|` 도) 이어졌고 `exit` 가 0 이면 0. 그 밖(`시험 | tail -3` · `시험; echo` · `시험 || true` · `시험 && 다음` 이나 `설치 && 시험` 이 0 이 아님 · `확인 || 시험` · `$( 시험 )` 안)은 없음.
    - `commit`: `git commit` 이 끝난 뒤 그 작업 트리 reflog 의 마지막 줄이 10분 안의 `commit…: <제목>` 이면 제목만((v1.27) `desc` 와 같이 가린 뒤 120자). `push`: `git push` 면 참(어디로 · 무엇을은 남기지 않음).
    - (v1.27) `desc`: Bash · Agent(Task) · Monitor 입력의 `description`, `todo`: 할 일 목록(`todos`)의 `in_progress` 첫 항목. 한 줄 · 120자. **자르기 전에** `textutil.mask` + 이름 붙은 값(`password=…`) · `Bearer …` · 섞인 긴 덩어리 · 32자 넘는 16진수를 가리고 홈 아래 경로는 끝 이름만(`progress_event.short_text`). 옛 줄에는 없다 — 읽는 쪽은 없어도 된다.
    - (v1.28) `items`: 할 일 목록(TodoWrite)의 모든 항목 `[[0 기다림 · 1 하는 중 · 2 마침, "글"], …]`(80개 · 80자), `plan`: 계획 모드(ExitPlanMode)를 끝낸 계획의 첫 줄(160자). `desc` 와 같은 가림.
    - (v1.28) 도구 호출이 아닌 줄 둘: `{"tool":"report","kind":"plan|change|blocked|question|tried","text","why"?,"ask"?,"end"?}`((v1.31) `ask` = 물음의 승인 요청 번호 · (design-recall) `tried` = 될지 몰라 해 본 것, `end` = `됨|안 됨|모름`(tried 에만 꼭). 카드와 계획에는 보이지 않고 까닭 기록으로 옮겨진다. 옛 수집기는 모르는 갈래를 세지 않는다) — 에이전트가 `python3 collector/progress_report.py <갈래> "<글>" [--why "<까닭>"] [--change <key>]` 로 남긴 보고(가린 뒤 160자 · `change` · `blocked` 는 까닭 필수 · 못 남기면 끝 코드 2). `{"tool":"doc","base"?,"what"?,"items"?,"sig"?}` — 수집기가 tasks.md 항목 · design.md 가 앞서 본 것과 달라졌을 때 적은 줄(움직임으로 세지 않음).
    - `agent` · `aid`: 서브 에이전트의 도구 호출이면 페이로드의 `agent_type` · `agent_id`(본 세션은 없음).
  - 크기: 파일이 200KB 를 넘으면 2000줄 넘는지 보고 뒤 1500줄만 남긴다((v1.28) 첫 움직임과 오래된 계획 줄 100개는 더 남김 · flock 로 덧붙이기 · 줄이기를 막음).
  - 설치 · 제거: `python3 collector/progress_install.py install|uninstall|status [--settings <파일>] [--python <파이썬>] [--dry-run]` — 표지 `changeboard-progress-hook` 가 든 항목만 더하고 바꾸고 뺀다(다른 훅은 그대로 · 몇 번을 해도 같음 · 고치기 전에 `<파일>.bak-progress-hook-<시각>`). 명령은 셸 한 줄 — 훅 파일이나 파이썬이 없으면 입력만 비우고 0.
- **수집기**(1분 회차 안 — 새 launchd 없음, `progress.cycle`): 목록을 쓰고 → (시트를 쓰는 회차만) 사진 올리기 → change 마다 기록을 읽어 `progress` 를 붙인다. 보드에서 빠진 change 의 기록은 14일 뒤 지운다.
  - `progress` = `{"lastAt","lastTool","events","now":{"at","text","agent"}|null,"commit":{"at","subject"}|null,"tasks":{"done","total"}|null,"plan":{…}|null,"recent":[{"at","text","agent"}…최근 8개],"test":{"at","cmd","exit","state","ok"}|null(`exit` = 기록의 `texit`, 없으면 null),"media":{"count","images","uploaded","latest","folder"},"thumb":{"id","name","at"}|null,"stale","staleMin","uploadError"?:{"at","why"}}` — 기록이 없으면 null, 다만 (v1.27) 구현 중 change 는 `lastAt` null · `events` 0 으로 `commit` · `tasks` 와 (v1.28) `plan.left`, 계획 문서가 바뀌었으면 그 차례만 담는다.
  - (v1.27) `now` = 가장 늦은 `todo` · `desc`(마지막 움직임보다 10분 넘게 묵었으면 그 뒤에 한 일). `commit` = 기준 가지에 없는 그 작업 트리의 마지막 커밋(`where.lastCommit` 의 제목을 80자까지 · 병합 커밋 빼고). `recent` 는 설명 글 · 커밋 · 시험 · push 가 없는 잇단 명령을 `설명 없는 명령 N번(cat 5 · sed 4 · grep 2 …)` 한 줄로, 같은 글이 잇달면 `×N` 으로 묶는다.
  - (v1.28) `plan` = `{"state":"said|missing|early"|null,"since":<첫 움직임>,"now":<줄>|null,"last":<줄>|null,"left":{"from":"할 일 목록|tasks.md","done","total","next"}|null,"history":[<줄>… 이른 것부터],"dropped"}`, 줄 = `{"at","kind":"plan|change|blocked|question|list|doc","text","why","ask"?}`. `now` = 가장 늦은 plan(없으면 change), `last` = 그 뒤의 가장 늦은 change · blocked · question(없으면 그 뒤 저절로 잡은 것) — 새 plan 이 막힘을 내린다. `missing` = 구현 중인데 첫 움직임에서 20분(`CHANGEBOARD_PROGRESS_PLAN_MIN`)이 지나도 plan · change 보고가 없음. 갈래는 인자 · 부른 도구 · 파일로만(글을 읽어 정하지 않음). 보고 12개(지금 계획은 늘 넣음) · 저절로 잡은 것 8개까지.
  - `recent[].text`(사람이 읽는 짧은 글 — 설명 글이 있으면 그 글(시험이면 뒤에 ` · 시험 통과`), 없으면 정해진 낱말로): `고침 <경로>` · `씀 <경로>` · `사진 봄 <경로>` · `영상 봄 <경로>` · `커밋 「<제목>」` · `시험 <꼴>[ · <통과|실패(끝 코드 N)>]` · `실행 <첫 낱말>[ · <배경 실행|중단>]` · 뒤에 ` · push` · `서브 에이전트 <종류>`. 그 밖 도구(Read · Grep · Glob · TodoWrite …)는 `desc` · `todo` 글이 없으면 세기만 하고 보이지 않는다.
  - 시험 상태는 `texit` 로만: 0 → 「통과」(`ok` 참) · 그 밖의 수 → 「실패(끝 코드 N)」 · 없음 → 「끝 코드 모름」. 중단 · 배경 실행이 먼저. 호출 전체의 `exit` 로 시험을 통과로 보지 않는다.
  - `stale` = 단계가 「구현 중」이고 마지막 움직임에서 30분(`CHANGEBOARD_PROGRESS_STALE_MIN`)이 지남 — **멈춘 듯**. 다른 단계에서는 늘 거짓. (2026-12-30) 피드백으로 돌아가 있으면 피드백을 보낸 때부터도 30분이 지나야 한다.
  - 사진 올리기: change 마다 **10분에 한 번**, 새로 생기거나 바뀐(크기 · 고친 때) 그림(png · jpg · jpeg · webp · gif — 영상은 세기만)을 최근 것부터 **4장씩**, change 마다 모두 **40장까지**, 한 회차에 **change 3개까지**, 한 장 8MB 까지 · 작업 트리 밖으로 가는 링크는 뺀다. `.claude/tools/change/attach.py --change <이름> --title <제목> <파일…>`(그 change 의 드라이브 첨부 폴더 · example.com 만 · MD5 로 겹침 없음, 3분 제한)로 올리고 마지막 줄 JSON 의 파일 주소에서 id 를 읽는다. 올린 사진 가운데 에이전트가 가장 늦게 만지거나 본 한 장이 `thumb`. 장부 `progress/uploads.json`. 실패하면(끝 코드가 0 이 아님 · 답이 JSON 이 아님 · 끝 코드 0 인데 답에 이번 사진이 하나도 없음 — 「올린 파일 없음」) `uploadError`(끝 코드 · 오류 마지막 줄 또는 까닭) 그리고 10분 뒤 다시. attach.py 가 없거나 `CHANGEBOARD_ATTACH=off` 면 올리지 않는다(세기만).
    - **회차는 기다리지 않는다**: 회차는 `progress/uploads.lock` 을 기다리지 않고 잠깐 잡아 일감 `progress/uploads-job.json`(`{"at","script","jobs":[{"key","name","title","items":[{"rel","path","sig","ts"}]}]}`)을 쓰고 정한 change 의 10분 시계를 돌린 뒤, 일꾼 `collector/progress_upload.py <진행 폴더>` 를 새 세션으로 띄우고 곧바로 다음 일로 간다. 일꾼은 그 잠금을 잡은 채 attach.py 를 차례로 부르고 change 마다 장부를 고쳐 쓴 뒤 일감 파일을 지운다(출력 `progress/uploads.log`). 잠금을 못 잡은 회차(일꾼이 도는 중)는 새 일감을 만들지 않는다. 일감이 남았는데 잠금이 비었으면 15분 안의 것은 일꾼만 다시 띄우고, 넘은 것은 버리고 다시 정한다. 끝난 change 의 장부 항목 정리도 그 잠금을 기다리지 않고 잡았을 때만. 결과는 다음 회차 요약에 나온다.
    - 사진 속 글자는 가리지 않는다 — 시험 화면에 고객 자료가 찍힐 수 있으면 `CHANGEBOARD_ATTACH=off`. 이 값은 수집기 **전체**에 걸리고(저장소마다가 아님), 주기 실행 환경에 있어야 들으므로 값을 준 채 `schedule.py install` 을 다시 한다.
- **칸 꼴**(「변경」 「작업 진행」 — 마지막 움직임만 시각으로 담아 1분마다 칸이 바뀌지 않게, 「N분 전」은 대시보드가 센다. 가림 `textutil.mask` 를 거친다):
  ```
  마지막 움직임 2026-12-25 14:02[ · 멈춘 듯(30분 넘게 움직임 없음)]      ← 훅 기록이 없는 구현 중 change 는 「진행 기록 없음」
  지금 하는 일 2026-12-25 14:02 · [general-purpose] 카드 글이 두 줄로 보이는지 시험
  계획 보고 없음 · 첫 움직임 2026-12-25 11:40      ← (v1.28) 보고가 있으면 아래 두 줄 · 20분이 안 됐으면 「계획 보고 전」
  계획 2026-12-25 11:52 · <무엇을 어떤 차례로>          ← 계획 없이 방향 바꿈만 왔으면 「방향 바꿈 …」
  그 뒤 2026-12-25 13:20 · 방향 바꿈 · <달라진 것>
  까닭 <글>                                          ← 바로 앞 계획 줄의 까닭
  물음 번호 A-1226-05                                ← (v1.31) 바로 앞 「물을 것」 줄의 승인 요청
  남은 할 일 tasks.md 3/8 · <다음 것> · <그다음> 외 3개
  마지막 커밋 2026-12-25 13:58 · <제목>
  체크 3/8
  시험 npx playwright test · 통과 · 2026-12-25 14:01
  사진 · 영상 6 · 드라이브에 올림 4
  드라이브 https://drive.google.com/drive/folders/<id>
  썸네일 <파일 id> · <상대 경로>
  올리기 실패 2026-12-25 13:50 · <까닭>
  - 14:02 커밋 「<제목>」
  - 14:01 [general-purpose] 시험 npx playwright test · 통과
  계획이 바뀌어 온 차례[ · 앞의 2개 줄임]
  * 2026-12-25 11:52 · 계획 · <글>
  * 2026-12-25 13:20 · 방향 바꿈 · <글>
  까닭 <글>
  ```
  첫 줄만 반드시, 나머지는 있을 때만. 최근 일 줄의 때는 마지막 움직임과 같은 날이면 `HH:MM`, 아니면 `MM-DD HH:MM`.
- **대시보드**: (v1.28) 구현 중 카드 · 목록의 「지금」 글 위에 `계획 …`(없으면 노란 「계획 보고 없음 N시간 전부터 일하는 중」, 뒤의 방향 바꿈이 더 늦은 보고에 밀렸으면 `계획 (그 뒤 방향 N번 바꿈) …`)과 `방향 바꿈 · 막힘 · 물을 것 N분 전 … — 까닭`, 자세히 「작업 진행」의 맨 위에 계획과 바뀌어 온 차례(가장 새 보고 하나는 「최근 진행 내용」에도). (v1.27) 구현 중이거나 30분 안에 움직인 카드에 글을 두 줄까지 바로 보인다 — 「지금 …」(멈춘 듯이면 「멈추기 전 …」) → 「마지막 커밋 …」 → 「최근 …」 → 마지막 움직임이 없을 때만 「진행 기록 없음」. 카드(종료 · 버림 빼고)에 「진행」 줄 — `진행 N분 전`(시간이 가면 그 자리에서 바뀜) · 멈춘 듯이면 빨강 「멈춘 듯」 · 마지막 시험 배지는 결과를 알 때만(「시험 통과」 초록 · 「시험 실패 N」 빨강 — 모르면 자세히에만 회색) · 「사진 · 영상 N」(`media.count` — 열어 본 사진과 영상 수). 영상이 없는 카드는 진행 사진 썸네일(`https://drive.google.com/thumbnail?id=<id>&sz=w640` — 회사 계정으로 로그인한 브라우저에서만 보임, 못 받으면 「못 불러왔어요. 눌러 보세요」 글, 누르면 화면 안의 그림 크게 보기 — 첨부 폴더와 원본은 그 안의 단추로) — 영상 썸네일이 먼저. 목록 보기에 「마지막 움직임 N분 전」(「멈춘 듯 · …」). 자세히 보기 「작업 진행」 칸: 지금 하는 일 · 마지막 움직임 · 마지막 커밋 · 할 일 체크 · 마지막 시험 · 사진 · 영상 수와 「첨부 폴더 열기」 · 사진 올리기 실패 · 진행 사진 · 최근 일(서브 에이전트 배지). 드라이브가 아닌 주소 · 이상한 파일 id 는 그리지 않는다.
- **넣지 않는 것**: 비밀값 · `.env` · 명령 전체 · 파일 내용 · 홈 절대 경로(작업 트리 기준 상대 경로만) · 메일 주소 · 전화번호. 최근 일 글 · 올리기 실패 까닭은 스냅숏에 넣을 때도 가린다(`textutil.mask`).
- **운영체제**: 훅 명령이 POSIX 셸이라 맥 · 리눅스만 설치한다(Windows 는 설치 도구가 거절 — 끝 코드 2, `progress` 는 구현 중이 아니면 null · 구현 중이면 마지막 커밋이나 「진행 기록 없음」).
- **호환**: 「작업 진행」은 「변경」 맨 뒤에 덧붙인 칸이라 옛 대시보드는 무시한다. 새 대시보드는 칸이 없으면(옛 수집기) 진행 줄 · 칸을 보이지 않는다(머리글 이름으로 찾음 — 약속 판을 보지 않음). 훅을 설치하지 않은 맥은 기록이 없으므로 구현 중 change 만 「진행 기록 없음」이다. (v1.27) 새 줄(지금 하는 일 · 마지막 커밋 · 체크)은 앞말이 달라 옛 대시보드가 건너뛰고, 새 대시보드는 새 줄이 없는 옛 칸도 읽는다. (v1.28) 계획 줄도 같다.

## 아키텍처(v1.29 · 2026-12-26 — 저장소마다 구성 요소 지도 · ERD · 스펙 문서)
PO 12-26: 공장이 다루는 저장소의 스펙을 열어 보고, 구성 요소 그래프를 온톨로지 탐색기처럼 따라가고, DB 설계를 ERD 로 보고, 자료마다 갱신한 때를 보며 언제든 갱신을 요청한다. 「아키텍처 점검」(v1.16, 내부 이름 `arch`)과 다른 것이다 — 내부 이름은 `atlas`.

- **만드는 작업** `collector/atlas.py`(launchd `local.changeboard.atlas`, 600초마다 `tick`, 낮은 우선순위): 1분 수집기와 따로 돈다. 저장소마다 기본 가지를 `git archive` 로 꺼내(작업 트리는 그대로) `tools/code-graph` 의 `atlas` 로 자료를 만들고 자료 탭에 싣는다. 다시 만드는 때: 갱신 요청(바로) · 아직 없음 · 기본 가지가 움직였고 마지막 갱신에서 한 시간(`CHANGEBOARD_ATLAS_MIN_SEC`) · 실패 뒤 6시간. 겹치면 나중 것이 바로 끝난다(`atlas-run.lock`). `.env` · 키 · 자격 증명 파일은 꺼내지 않고 DB 에 접속하지 않는다.
- **이 맥 파일**: 상태 `<상태 폴더>/atlas.json`(0600 · 잠금 `atlas.lock`), 자료 `~/.cache/change-board/atlas/out/<약칭>/*.json`(폴더 0700).
- **탭 「아키텍처」 칸**(저장소마다 세 줄 — 구성 요소 지도 · ERD · 스펙 문서): 저장소 · 자료 · 상태 · 마지막 갱신 · 바탕 커밋 · 걸린 초 · 요약 · 실패 까닭 · 실패한 때 · 지금 커밋 · 앞선 커밋 · 확인한 때(한 시간 단위로 내림) · GitHub · 자료 탭. 스냅숏 `atlas` 에 같은 줄.
- **탭 「아키텍처 <약칭>」 칸**: 이름 · 판 · 차례(`i/n`) · 내용. 자료 하나(JSON)를 gzip → base64 로 45,000자씩 나눈다. 이름은 `core`(폴더 · 파일 · 연결) · `symbols`(함수) · `erd` · `specs`(목록) · `spec-…`(본문 묶음) · `notes`(AI 설명 — 없을 수 있음). 읽는 쪽은 판이 같은 조각만 잇고, 모자라면 잠시 뒤 다시 읽는다(세 번). `core` 와 `symbols` 는 바탕 커밋도 같아야 한다. 만드는 작업은 한 시간마다(갱신 요청을 처리한 회차는 바로) 탭이 있는지 · 보호가 시트 주인만으로 돼 있는지 보고, 없어졌으면 다시 싣고 풀렸으면 다시 건다. `repos.json` 에 `"atlas": false` 인 저장소는 만들지 않는다 — 이미 실린 탭은 남으므로 사람이 지운다.
- **볼 수 있는 사람**: 시트와 같다(회사 도메인). 공개 홈페이지에는 화면 코드만 간다. GitHub 에서 비공개인 저장소의 구조와 스펙 글도 회사 안에서는 보인다.
- **받은 사건 `atlas-refresh`**(공장 안 역할 누구나): key = 저장소 약칭, 글은 읽지 않음. 상태 파일에 요청을 적고 작업을 깨운다(`launchctl kickstart`). inbox 줄은 없다. 로컬 사건 길로는 받지 않는다.
- **설명**: `erd` 의 테이블 · 열에 `desc` 와 온 곳 `from`(`comment` SQL COMMENT · `note` SQL 주석 · `file` 파일 머리 주석) · 자리 `at`([파일, 줄]), 값 목록 `vals` 와 `by`(`check` · `enum`), 숫자 범위 `range`. 적힌 것이 없는 것만 헤드리스 Claude(도구 없음 · Sonnet)가 근거 줄을 읽고 써서 `notes` 에 둔다: `p`(경로) · `t`(「묶음:테이블」 → `d` 설명 · `e` 근거 [경로 번호, 줄] · `c` 열마다 `d` · `k` 종류 · `v` [값, 뜻, 경로 번호, 줄] · `e`) · `d` 폴더 · `f` 파일 · `s` 함수(`l` = 줄, 다르면 옛 설명) · `r` 저장소 · `left` 남은 수 · `commit`. 근거 없는 답은 버린다. 읽힌 글이 같으면 다시 묻지 않고, 한 회차에 저장소마다 `CHANGEBOARD_ATLAS_CALLS`(60)번까지. 근거 줄과 답은 이 맥의 `atlas/ctx` · `atlas/desc`(0600)에만. 현황의 요약에 「AI 설명 N」 또는 「설명 쓰는 중(남은 것 N)」. `CHANGEBOARD_ATLAS_ABOUT=0` 이면 묻지 않는다.
- **대시보드**(`dashboard/atlas.js` · `atlas.css`): 탭 「아키텍처」가 있을 때만 칸이 보인다. 자료 탭은 칸을 볼 때만 읽는다. 주소 `ar`(저장소) · `ad`(보기 — `map` · `erd`) · `an`(자리).
- **스펙에서 코드까지(v1.42)**: 자료 탭에 이름 둘을 더한다. 없을 수 있고, 옛 화면은 읽지 않는다. 칸과 「자료」 세 줄은 그대로다.
  - `trace` — 적힌 사실만(그래프 도구). `code` [경로, 이름, 줄, 종류(`f` 함수 · `m` 메서드 · `c` 클래스 · `t` 시험 제목 · 빈 글 = 파일), 시험인지] · `changes` [이름, 날짜, 상태, 바꾼 요구 수, [[코드 번호, 그 change 가 쓴 줄 수, 이름이 적힌 줄]…], 모두 몇 곳, [스펙 번호…], 폴더] · `specs` {`p` 경로, `ch` 바꾼 change, `reqs` [열쇠, 이름, 첫 줄, 끝 줄, [[시나리오, 줄]…], [change 번호…]]} · `links` [스펙, 요구, 시나리오(없으면 -1), 코드, 알게 된 길(0 번호가 적힘 · 1 그 시험이 부름 · 2 요구 글에 이름이 적힘), 근거] · `rules` [change, 원칙, 지킴 · 어긋남, 근거, 까닭].
  - `groups` — 모델이 정한 것. `groups` [번호, 이름, 하는 일, 정한 쪽(`model` · `person`), 같은 이름의 업무가 있는 저장소] · `specs` 경로 → [묶음 번호, 정한 쪽] · `rules` 경로 → [[원칙, 까닭]…] · `code` · `tests` 경로 → 요구 → [[경로, 이름, 줄, 까닭]…] · `asked` 물었으나 고르지 못한 요구 · `left` 남은 수.
  - 묶음의 원본은 이 맥의 `<상태 폴더>/spec-map/<약칭>.json`(0600)이다. `by` 가 `person` 인 묶음과 스펙은 모델에 다시 묻지 않고 지우지 않는다. 고치는 사건은 아직 없다.
  - 모델은 도구 없는 헤드리스 Claude 다. 묶음 · 원칙은 Sonnet, 코드 · 시험은 Haiku(`CHANGEBOARD_ATLAS_TRACE_MODEL`). 한 회차에 저장소마다 코드 · 시험을 `CHANGEBOARD_ATLAS_TRACE_CALLS`(12)번까지 묻고 나머지는 다음 회차에 잇는다. 후보와 읽힌 글은 `atlas/ask`(0600)에만 둔다. `CHANGEBOARD_ATLAS_ABOUT=0` 이면 묻지 않는다.
  - 현황 「스펙 문서」의 요약에 「업무 N」 · 「AI 추정 대기 · 요구 N개」이 붙는다. 화면은 이 글이나 마지막 갱신이 바뀌면 `groups` 를 다시 읽는다. 상태 파일 `atlas.json` 의 저장소마다 `trace`(만든 결과) · `tree`(물은 수 · 비용 · 남은 수)가 더해진다.
  - 「스펙」 칸(`dashboard/specs.js` · `specs.css`)의 주소는 `space=specs` · `sr`(저장소) · `sn`(자리 — `g:` 묶음 · `e:` 스펙 · `b:` 원문 · `q:` 스펙#요구 · `n:` 찾지 못한 요구). 옛 주소 `space=atlas&ad=specs&an=e:…` 도 받는다.
- **스펙의 이음을 그림으로(v1.45)**: 자료 탭에 이름 둘을 더한다. 둘 다 없을 수 있고, 없으면 화면은 기다리지 않고 나머지만 그린다. 옛 화면은 읽지 않는다.
  - `rel` — 스펙끼리 · 스펙과 테이블의 이음(그래프 도구 `relate.py`, 모델을 부르지 않음). `v` · `repo` · `commit` · `specs` 경로 · `pairs` [스펙, 스펙, 세기, 까닭…] · `tables` [스펙, 테이블, 길(0 스펙 글에 적힘 · 1 이어진 코드에 적힘), 경로, 줄] · `uses` [경로, 함수, 테이블, 줄]. 까닭은 `["n", 방향, 줄]`(글에 이름) · `["i", 방향, 줄, 번호]`(글에 번호) · `["c", 수, [이름…]]`(같은 코드) · `["t", 수, [테이블…]]` · `["g", 수, [change…]]`(함께 바뀜). 방향 0 은 앞 스펙의 글, 1 은 뒤 스펙의 글이다.
  - `scopes` — 시험을 고른 결과. change 이름 → `changed` [경로…] · `tests` [{`test`, `file`, `why`, `also` [글…]}…](도구가 `file` 을 적지 않았으면 `module` · `path`) · `selected` · `all` · `widened` · `unmatched` [{`file`, `why`, `tests`}…]. 화면은 이 결과를 그리기만 하고 시험 범위를 셈하지 않는다.
  - `scopes` 를 채우는 길: 고르는 도구(`affected-tests`)의 답 `affected-tests/1`(칸의 뜻은 `board/affected-test-selection` 이 병합되면 생기는 스펙 `affected-tests` 의 「Key Entities」) 을 그대로 `~/.cache/change-board/atlas/scopes/<약칭>/<change 이름>.json` 에 두면 다음 회차(10분 안)가 꼴을 확인하고 메일 · 전화 · 비밀값을 가린 뒤 싣는다. 바뀐 파일 · 시험 · 지나간 길 · `widened` · `unmatched` 어디에든 절대 경로나 `..` 가 있는 것, 도구가 실패했다고 적은 것(`ok` 거짓), 꼴의 이름이 다른 것(`format` 이 없으면 견주지 않음), 위의 칸만 남겨도 200KB 를 넘는 것은 까닭을 기록에 남기고 버리고, 새것부터 30개까지만 싣는다.
  - 스펙과 시험의 이음을 읽는 길: `code-graph spec-tests --trace <out>/trace.json [--file 시험 파일] [--spec 스펙]`, 또는 `code_graph.relate.spec_tests()`. 적힌 근거만 나온다.
  - 주소 `sn=m:<스펙 경로>` 가 관계 그림이고, `so` 에 가운데 것 · 감춘 것 · 펼친 차례를 적는다(1,500자까지. 넘으면 앞의 것만). 그림을 그리는 `specgraph.js` · `specgraph.css` 는 처음 열 때만 받고, 미리 담아 두는 목록에 없다.
- **호환**: 옛 대시보드는 새 탭을 읽지 않는다. 새 대시보드는 옛 시트(탭 없음)에서 칸을 숨긴다.

## 기다림(v1.30 · 2026-12-26 — 앞 change 가 정해질 때까지 멈춤)
한 change 의 방향이 바뀌면(새 요청 · 구조를 바꾸는 피드백) 다른 열린 change 가 헛일을 하게 된다. 그 영향을 모델이 판정하고, 멈춘 까닭과 풀리는 조건을 한 곳에 적는다. 사람이 누른 「보류」(`holds.json`)와는 따로다.

- **기록** `<상태 폴더>/waits.json` 하나: `{"version": 1, "waits": {"W-MMDD-NN": 줄}, "outbox": [보낼 inbox 줄…]}`. 줄 = `id` · `mode`(`wait` 멈추고 기다림 | `notify` 알리기만 — Accept 를 막지 않음) · `change` · `on`(앞 change) · `until`(`design` 앞 change 의 설계 승인 | `merge` 병합) · `why` · `what`(무엇이 바뀌나) · `by` · `at` · `base`(적을 때 이미 있던 설계 승인) · `stuck` · 닫히면 `closedAt` · `closedBy` · `closedWhy`. 쓰는 곳은 수집기와 도구 둘뿐이고 모두 `waits.json.lock` 을 잡은 채 읽어 고친 뒤 임시 파일로 바꿔 넣는다. 깨진 파일은 덮어쓰지 않는다. 닫힌 줄은 30일 뒤 지운다.
- **거절**: 자기 자신 · 끝난 change · 까닭 없음 · 이미 검수 대기 · 병합 실패인 change 를 멈추기(알리기만 됨) · 돌고 돌아 서로 기다리는 고리 · 보드가 모르는 change · 고객 비공개 저장소와 다른 저장소를 한 기록에 두기. 같은 두 change 사이에는 열린 줄이 하나다(다시 적으면 그 줄을 고침, 멈춤을 알림으로 낮추지 않음).
- **풀림**(수집기 회차마다, 받은 사건을 처리하기 **앞**에 한 번): 앞 change 가 병합됨(「스펙 반영 대기」 · 「종료」) → 풀림. `design` 이면 `base` 와 다른 새 설계 승인이 와도 풀림 — 보드는 이미 승인한 설계를 다시 승인하지 않으므로, 전에 승인된 설계가 바뀌는 경우와 채팅에서 승인한 경우는 `wait.py release --on <앞 key> --until design` 으로 푼다. 앞 change 가 「버림」이거나 한 시간 넘게 보드에 없으면 **풀지 않고** 한 번 알린다(`stuck`). 기다리던 change 가 끝나면 조용히 닫는다. `notify` 는 앞 change 가 끝나면 조용히 닫는다.
- **알림** = `inbox.jsonl` 한 줄 `{"at","kind":"wait","key":<기다리던 change>,"status":"풀림|앞 작업 버려짐|앞 작업을 찾지 못함","result","text":"바뀐 것: … · 앞 작업의 지금 계획: …","wait","notice":"W-…#N","on","until","left":[아직 기다리는 앞 change],"path"?,"by"?}`. 기록과 함께 `outbox` 에 먼저 저장하고 보낸 뒤 지운다. 도중에 꺼져도 잃지 않고, 이미 inbox 에 있는 `notice` 는 다시 보내지 않는다. `left` 가 비지 않았으면 아직 이어 가지 않는다.
- **판정 도구** `python3 tools/impact.py --key <방향이 바뀐 change> --text-file <글> [--apply]` — 열린 change 의 제목 · 단계 · 요청 · 할 일 · 설계 앞부분 · 지금 계획 · 바뀐 파일을 모델이 읽고 「영향 없음 / 알리기만 / 멈추고 기다림」과 까닭을 JSON 으로 낸다. `--apply` 라야 적는다. 확신 0.7 미만 · 검수 대기 · 고리는 알리기만으로 낮춘다. `--apply` 면 줄마다 `recorded`(적었는지)와 `id` 가 있고, 적지 못한 멈춤은 `notify` 로 낸다. 물은 글과 답은 회차 폴더에 30일 둔다. 모델 호출은 같은 이슈 판정(`tools/same-issue.py`)과 같은 `collector/changeboard/judge.py`. 같은 물음은 6시간 안에 다시 묻지 않는다. 환경 변수(모두 없어도 됨): `IMPACT_MODEL`(기본 `opus`) · `IMPACT_TIMEOUT`(모델 답을 기다리는 초, 기본 600) · `IMPACT_RUNS_DIR`(회차 기록 폴더, 기본 `~/.cache/change-board/impact-runs`) · `IMPACT_CLAUDE`(부를 claude 실행 파일 — 시험용 가짜를 넣는 자리) · `IMPACT_NOW`(지금 시각을 박음 — 시험용).
- **손으로** `python3 tools/wait.py list | add | notify | release` — 끝 코드 0 됨 · 1 깨진 기록 · 2 거절.
- **고객 비공개 저장소**: `repos.json` 의 `"customer_private": true` 저장소는 자기 저장소 안에서만 견준다 — 다른 저장소의 판정 재료 · 후보 · 기록 · 카드에 그 글이 들어가지 않고 거꾸로도 같다. 같은 이슈 판정에도 같은 벽이 선다.
- **대시보드**: 카드 바로 아래 한 줄 「대기 중 — <앞 작업 제목>의 <설계 승인|병합>을 기다림」(누르면 앞 작업 자세히), 앞 작업 카드 아래 「이 작업을 기다리는 것 N개」. 자세히의 「기다림」 칸에 까닭 · 시작 시각 · 앞 작업 링크 · 「지금 풀기」(PO, `unwait` 사건). 멈추지 않는 알림과 앞 작업의 기다리는 change 목록은 접어 둔 「다른 작업과의 관계」에. 기다리는 동안 「멈춘 듯」과 「계획 보고 없음」은 보이지 않는다. Accept 는 까닭을 보이고 닫힌다. 새 기다림은 종 알림(토스트)으로 까닭과 함께 알린다. 시트 약속 판이 1.30 보다 낮으면 풀기 단추가 없고, 「기다림」 칸이 없는 시트에서는 아무것도 보이지 않는다.
- **호환**: 새 칸은 맨 끝이라 옛 대시보드는 읽지 않는다. 옛 수집기에 `unwait` 이 가면 `모르는 종류` 로 닫힌다. `inbox.jsonl` 을 읽는 다른 도구는 모르는 `kind` 를 지나친다.

## 비즈니스 가치(v1.32 · 2026-12-26 — change 마다의 BV 와 누적 가치)
BV = 지연 비용 = 사용자 · 비즈니스 가치(`user`) + 시간 중요도(`time`) + 리스크 감소 · 기회 창출(`risk`). 항목마다 1 · 2 · 3 · 5 · 8 · 13 · 21 하나. 구현 비용이 0 에 가까워 작업 크기로 나누지 않는다.

- **기록** `<상태 폴더>/values.json`: `{"version": 1, "values": {"<key>": 줄}}`, 고치는 쪽은 모두 `values.lock` 을 잡는다. 줄 = `ai`(`scores` · `at` · `why` · `refs` · `pool` 참고한 점수 수 · (v1.34) `full` 낮추기 전 점수 · `rework` 판단 · `from` 원래 change) · (v1.34) `chain` 고치는 이음(바로 앞 → 뿌리) · `po`(`scores` · `who` · `at`) · `log`(때 · 쪽 · 누가 · 앞 · 뒤 — 마지막 20번) · 비춰 둔 것(`repo` · `title` · `stage` · `type` · `createdAt` · `endedAt` · `people` 몫) · `auto` · `gist` · `tries` · `next` · `error`. 쓰는 점수는 `po` 가 있으면 `po`, 없으면 `ai` — AI 는 `po` 칸에 쓰지 않는다. change 가 보드 · 사람 통계에서 빠져도 줄은 남는다. 깨진 파일은 덮어쓰지 않고 그 회차의 탭도 그대로 둔다.
- **탭 「가치」**(수집기만 씀): key · 저장소 · 제목 · 단계 · 유형 · 만든 때 · 끝난 때 · 사용자 · 비즈니스 가치 · 시간 중요도 · 리스크 감소 · 기회 창출 · BV · 정한 쪽(`AI 채점` | `PO 확정`) · 정한 사람 · 정한 때 · AI 점수 · 근거 · 참고한 change · 참여자 · 이력 · 상태 · (v1.34) 재작업.
  - AI 점수 = `8,3,5`(user,time,risk). 근거 = 줄마다 `<user|time|risk> · <까닭>`. 참고한 change = 줄마다 `<key> · 13,8,5 · <PO|AI> · <까닭>`. 참여자 = 줄마다 `<이름> · <몫>`(비면 「참여자 모름」). 이력 = 줄마다 `<때> · <쪽> · <누가> · <앞|-> → <뒤>`. 상태 = 빈칸 | `채점 기다림` | `채점 못 함 · <까닭>`.
- **재작업 · 오류 수정은 약 절반**(v1.34 · 2026-12-27 PO 「이미 기존에 있던 것에 대한 오류 수정인 경우에는 … 반 정도만」): 모델은 고치는 일이라도 새 일로 보고 세 항목을 매기고(`ai.full`), 따로 판단을 낸다 — `ai.rework` = `{"is", "why", "new"(새로 더한 기능의 세 점수 | null), "newWhy", "urgent"(낮추지 않는 까닭 | "")}`. 낮추는 셈은 `values.settle` 한 곳이 하고 수집기 회차마다 맞춘다(모델을 부르지 않음).
  - 고치는 일인지: 같은 이슈의 이음(통계 `chain` — related 는 아님)이 있으면 그것, 없으면 모델의 `is`. 낱말 · 유형 칸으로 가르지 않는다.
  - 이음은 `chain` 을 비추되, 고치는 change 가 365일이 지나 통계에서 빠졌으면 장부에 남은 이음을 이어 붙인다(점수가 되돌아가지 않게). 원래 change 가 있으면(이음에서 가장 뿌리에 가까운, 버리지 않고 점수가 있는 것) 고치는 몫 = 원래 값 ÷ 2. 원래 값은 그 change 가 쓰는 점수이고, 그것도 AI 가 낮춘 오류 수정이면 낮추기 전 점수다. 같은 원래 change 를 고치는 몫을 만든 순으로 모두 더해 원래 값까지만 준다(낮춘 원래 change 가 받은 몫도 셈). 다 썼으면 눈금의 가장 낮은 3(1 · 1 · 1).
  - 원래 change 가 없으면 (`full` − `new`) ÷ 2. 어느 쪽이든 `new` 는 온전히 더하고, `full` 보다 높아지지 않는다. `urgent` 가 있으면 `full` 그대로.
  - 세 항목은 `full` 의 비율대로 나눈 뒤, 합이 목표의 90% 이상(위로는 반올림까지)이면서 비율이 가장 비슷한 1 · 2 · 3 · 5 · 8 · 13 · 21 셋으로 맞춘다(`values.fit`).
  - 판단이 없는 줄(v1.34 전에 매긴 것)은 그대로 둔다. `po` 는 어떤 때도 바꾸지 않는다.
  - 「재작업」 칸 = 줄마다 `고침 · <원래 key> · <원래 값> · <앞선 고침들이 쓴 만큼>`(원래 change 가 없으면 `고침 · 옛 기능`) · `낮추기 전 · 8,8,5` · `새 몫 · 3,1,2 · <까닭>` · `예외 · <까닭>` · `까닭 · <까닭>`. 고치는 일이 아니거나 판단이 없으면 빈칸. 「변경」 · 「통계」 탭의 「재작업」(횟수)과는 다른 칸이다.
- **저절로 매기기**(모델 비용이 들어 기본은 꺼짐 — `.env` 의 `CHANGEBOARD_VALUE_AUTO=on` 일 때만): 회차마다 진행 중에 본 change(proposal 있음) 가운데 AI 점수가 없고 다시 해 볼 때가 된 것이 있으면 `tools/value-score.py --auto` 를 새 세션으로 띄우고 기다리지 않는다(`value-score.lock` 으로 하나만). 못 매기면 10분 · 30분 · 2시간 · 8시간 뒤, 다섯 번까지 — 묻기 전에 먼저 적으므로 도중에 죽어도 곧바로 다시 부르지 않는다. systemd 유닛은 `KillMode=process`(전에 설치한 곳은 `schedule.py install` 을 다시 해야 채점기가 회차 뒤에도 남는다).
- **물음**: 고정 기준 예시 여섯 + 이미 매겨진 점수 100개까지(PO 확정 먼저 60개까지, AI 점수는 BV 가 고르게) + 채점할 change 열 개까지. 참고했다는 change 는 준 목록에 있는 것만 남기고 점수는 장부 것을 쓴다. (v1.34) 목록과 「참고」 칸의 AI 점수는 모델이 본 낮추기 전 것이고, 원래 change 가 있으면 그 제목 · 요지 · 점수를 `fixes` 로 함께 준다(같은 방의 것만). 모델 부르기 · 회차 폴더는 `judge.py`(`VALUE_MODEL` 기본 `opus` · `VALUE_TIMEOUT` 기본 420초 · `VALUE_RUNS_DIR` 기본 `~/.cache/change-board/value-runs`, 30일 뒤 지움 — 주기 실행에는 `CHANGEBOARD_*` 만 옮겨지므로 이 셋은 손으로 돌릴 때만 듣고, 저절로 매길 때는 기본값이다). `customer_private` 저장소는 자기 안에서만 묻는다.
- **한 번에 매기기**: `python3 tools/value-score.py --all [--limit N] [--dry-run]` — 끝난 것까지, 멈춰도 이어서. `--status` · `--keys a/b,c/d`. (v1.34) `--rework [--limit N] [--dry-run]` — 이미 매긴 것에 재작업 판단만 더해(한 번에 25건) 낮추고 앞 · 뒤 표를 낸다. 이어서 할 수 있다. 끝 코드 0 됨 · 1 못 매긴 것 있음 · 2 인자 · 3 다른 채점이 도는 중.
- **통계**: 창출한 가치 = 단계 「종료」의 BV(끝난 때에) · 예정 가치 = 진행 중의 BV · 버림은 세지 않음. 참여자별 = BV × 몫 ÷ 몫의 합, 반올림은 보일 때만. 몫은 `values.people_weights` 한 곳(요청 · 승인 · 검수 · 피드백 · 연구로 손댄 사람마다 1, 끝난 뒤의 마케팅 · 홍보 안 함은 빼고).
- **대시보드**: `values.js` · `values.css`. 카드 「BV N · AI 확인 전|PO 확정」((v1.34) AI = 황색 점선 · PO = 녹색, 글자도 함께), 자세히 「비즈니스 가치」(근거 · (v1.34) 재작업이라 낮춘 까닭 · 비슷한 지난 작업 · 고치기 · 이력), 통계 맨 앞 「가치 창출」. 탭이 없으면 모두 숨기고, 약속 판이 1.32 보다 낮으면 고치기만 닫는다. 모르는 칸 값 · 피보나치가 아닌 점수의 줄은 점수 없음으로 본다.
- **호환**: 옛 대시보드는 새 탭을 읽지 않는다. 옛 수집기에 `value` 가 가면 `모르는 종류` 로 닫힌다.

## 예상 시간 · 모델과 생각 깊이(v1.43)

- **장부** `<상태 폴더>/effort.json`(잠금 `effort.lock`): `{"version": 1, "changes": {"<key>": 줄}, "asked": {"<요청 지문>": 고른 것}, "formula": 식, "trials": [견준 기록]}`. 줄 = `facts`(요인) · `advice`(AI 추천 `model` · `effort` · `why`) · `pick`(사람이 고른 것 · `by` · `at`) · `picks`(이력 20개) · `estimate`(`lo` · `mid` · `hi` 분, `basis` ridge | median | few, `n`, `no`, 또는 `none` 까닭) · `was`(앞의 예상) · `similar` · `actual`(`min` 일한 분 · `wait` 기다린 분 · `model` · `effort` · `ok` 참 또는 믿지 않는 까닭) · `mock`(`ask` 승인 요청 번호 · `pics` = `[{id, name, path?, sig?}]` — `path` · `sig` 는 올린 때의 파일 자리와 크기 · 때로, 이 맥의 원본을 다시 찾는 데만 쓰고 시트에는 싣지 않는다. 없는 옛 줄도 읽는다) · (v1.44) `run`(구현 중에만: `spans` 움직인 구간 · `stops` 끝난 멈춤 구간 · `hold` 지금 보류가 걸린 때 · `show` 화면에 내준 값). 깨진 파일은 덮어쓰지 않고 그 회차의 두 탭만 건너뛴다.
- **맡길 값** = 고른 것 → 추천 → 도구의 기본값. 읽는 명령은 `tools/effort.py show <key> --json`(`model` · `effort` · `from` · `mockFirst` · `estimate`). inbox 의 propose 줄에는 고른 `model` · `effort` · `ui` 만 실린다(고르지 않은 칸은 없음).
- **실제 시간**: 그 change 를 맡은 에이전트들의 대화 기록에서 처음 맡긴 때 → 구현 끝까지의 합(겹치면 한 번). 밖에서 온 말 앞의 빈 때는 기다린 시간, 30분 넘게 빈 때는 멈춘 것으로 뺀다.
- **식**: 로그 시간의 정규화 회귀. 앞서 끝난 일만으로 맞혀 보아 가운데 값보다 덜 틀릴 때만 쓰고, 다시 맞춘 식은 새 일에서 지금 식보다 덜 틀릴 때만 바꾼다. 30건부터 만든다.
- **시안 먼저**: `ui=on`, 또는 화면이 바뀌고 예상 가운데 값이 기준을 넘음. 기준은 60분, `CHANGEBOARD_MOCK_MIN` 으로 바꾼다.
- **저절로**(기본은 꺼짐 — `.env` 의 `CHANGEBOARD_EFFORT_AUTO=on` 일 때만): 회차가 구현이 끝났고 아직 재지 않은 일을 보면 `tools/effort.py auto` 를 띄우고 기다리지 않는다. 시험 · 문제 찾기용 환경 변수는 `tools/effort.py` 머리글에 있다.
- **탭 「예상 시간」**: key · 저장소 · 제목 · 단계 · 고름 · 추천 · 쓴 것 · 예상 · 비슷한 일 · 실제 · 요인 · 시안 · 상태 · (v1.44) 일한 시간. **탭 「예상 식」**: 구분 · 이름 · 값 · 둘째 값 · 셋째 값(구분 = 카드 · 식 · 요인 · 뺀 요인 · 견줌 · 맞힘). 한 칸 안의 구분은 「 · 」, 뒤가 비면 구분점도 없다. 「실제」는 `분 · 기다린 분 · 믿지 않는 까닭`, 재지 못했으면 `? ·  · 까닭` 이다. 수집기만 쓴다. 스냅숏 `effort` · `effortFit` 은 같은 줄이다.
- **일한 시간(v1.44)**: 구현 중인 일의 남은 시간을 화면이 세는 값. 빈칸 = 시작을 모름, `가는 중 · <시각>` = 멈춘 적 없이 달렸다면 시작했을 때(지금 − 이 시각 = 일한 시간), `멈춤 · <일한 초> · <보류|답|앞 작업|조용> · <멈춘 때>`, `끝` = 첫 구현이 끝남. 가는 동안에는 값이 바뀌지 않는다. 움직인 때는 작업 진행 기록에서, 멈춘 구간은 그 change 의 기다리는 승인 요청 · 보류 · 앞 작업 기다림에서 가져와 겹치면 한 번만 뺀다. 30분 넘게 움직임이 없으면 `조용`. 화면의 걸린 시간 = 일한 시간, 남은 시간 = 예상 가운데 값 − 일한 시간, 넘기면 그만큼을 링의 붉은 띠로 그린다(한 바퀴까지). 화면은 마지막 수집에서 15분이 지나면 셈을 멈춘다. 원천을 하나라도 못 읽은 회차는 앞 값을 그대로 둔다.
- **비공개 저장소**: 비슷한 일은 같은 저장소 안에서만 고르고, 함께 쓰는 식의 재료와 「맞힘」 줄에 넣지 않는다. repos.json `"atlas": false` 저장소는 추천과 비슷한 일의 까닭 글을 「까닭은 시트에 싣지 않음」으로 바꿔 싣는다.
- **호환**: 옛 대시보드는 새 탭을 읽지 않는다. 두 탭이 없거나 약속 판이 1.43 보다 낮으면 화면은 고르기와 예상을 숨기고 요청을 옛 꼴로 보낸다. 옛 수집기에 `effort` 가 가면 `모르는 종류` 로 닫힌다. (v1.44) 「일한 시간」 열이 없으면 새 화면은 카드에 「예상 약 N분」만 보이고, 옛 화면은 모르는 열을 읽지 않는다.

## 음성 접수함 줄(v1.37 · 2026-12-27)
`<상태 폴더>/voice-inbox.jsonl` — 음성 앞단이 덧붙이기만 하고(0600), 공용 감시가 읽어 오케스트레이터에게 보인다. 한 줄 = JSON 하나.

- 늘 있는 칸: `at` · `who` · `text`(받은 쪽이 정리해 되읽은 글, 앞에 `[맥락 <key>] ` 가 붙을 수 있음) · `heard`(받아쓴 말을 이은 글) · `id`(`V-MMDD-NN`) · `fp`.
- `kind`: 없음 = 맡긴 일(확인받음) · `question` = 묻기(`raw: true` 면 음성 입력의 원문) · (v1.37) `discussion` = 논의 기록 · (v1.37) `discussion-removed` = 기록을 지움. 뒤의 둘은 요청도 질문도 아니다.
- (v1.37) 맡기기 · 묻기에 있을 때만 뒤에 붙는 칸:
  - `said` = `[{at: "HH:MM:SS", text, cut?, dropped?}]` — 그 요청을 이룬 사람의 말 전부. 앞단의 받아쓰기 기록에서 시각순. 정리한 글과 다르면 이것이 우선이다. `dropped: true` 는 그 말로 만든 되읽기를 사람이 그만두게 한 것이라 요구로 치지 않는다(확인받은 `text` 가 그 일을 다시 시키면 `text` 를 따른다).
  - `saidCut` = `{turns, chars}` — 6,000자를 넘어 앞에서 뺀 마디와 글자 수.
  - `confirm` = 되읽기 뒤에 한 말(확인 답). `added` = 받은 쪽이 덧붙인 것(사람의 말이 아님).
  - `screen` = `{change?, doc?, section?, diagram?, view?, repo?, label}` — 그때 화면에 떠 있던 것. `prev` = 바로 앞에 넘긴 번호.
  - `pictures` = `[{name, change, kind, at, of, id?, url?}]` — 그 말을 할 때 「그림 보기」로 크게 띄워 둔 그림(aicto-sees-open-picture). 본 차례이고 같은 그림은 한 번, 많으면 뒤의 열둘. `kind` 는 「화면 시안」 같은 이름, `at`/`of` 는 몇 번째 / 몇 장, `url` 은 드라이브 원본. 가린 그림이면 `name` 이 「비공개 그림」 · 「확인되지 않은 그림」이고 `id` · `url` 이 없다. `said` 의 마디에는 그때의 그림 이름과 번호가 `pic` · `picId` 로, `screen` 에는 `picture`(보일 이름)와 `pic`(위와 같은 꼴)이 붙는다. `text` 머리의 `[맥락 <key>]` 는 판서를 함께 넘기면(`review`) 처음 표시한 곳의 change 이고, 아니면 마지막 말을 할 때 떠 있던 그림의 change, 그때 그림이 없었으면 고른 카드다. AI CTO 가 그림을 보았는지와는 상관없다(음성 입력 · 밖에서 접속한 화면의 줄에도 붙는다).
  - `review` = `{bundle, change, changes?, video, label, moments: [{id, t, at, link, heard, composite, clip, clip_ready, ink, kind, change, changes?, target?, on?, onOf?}]}` — 판서하며 짚은 장면들. `kind: "video"`(없으면 video) 는 데모 영상의 한 장면이고 `at` 은 `1:23`, `link` 는 시점 링크다. `kind: "stage"`(aicto-sees-open-picture) 는 왼편에 띄운 것 위의 판서이고 `at` 은 자리 이름(「보드 칸반」 · 「카드 「…」 design」), `link` · `video` 는 빈 글, `target` = `{kind: board | card | doc | picture | diagram | brief(주간 보고의 장면), change?, title?, doc?, section?, view?, repo?, pic?, i?, n?}`, `on` = 표시한 요소의 이름들, `onOf` = 같은 차례로 그것이 어느 change 의 것인지(빈 글은 어느 카드의 것도 아님, `?` 는 어느 작업의 것인지 모르는 카드). 비공개 물음은 제목 대신 `비공개 물음 <번호>` 로, 가린 그림은 `비공개 그림`(공개해도 되는지 모르면 `확인되지 않은 그림`)으로 적고 번호와 주소를 싣지 않는다. 한 장면에서 여러 change 의 카드에 표시했으면 그 장면의 `change` 는 빈 글이고 `changes` 에 모두 있다. 다른 change 의 기록에 옮길 때는 `onOf` 가 다른 이름을 적지 않는다(`review-feedback` 이 그렇게 한다). 표시한 change 가 둘 이상이면 `changes` 에 모두 있고 `change` 는 그 첫째다. 장면마다의 change 는 `moments[].change` 와 `moments[].changes` 를 본다. `composite` · `clip` 은 이 맥의 파일이고 30일 뒤 지워진다. 음성 입력 줄(`raw`)에도 붙는다.
  - `voice/bin/review-feedback <번호>` 는 `review` 가 없어도 `pictures` 가 있으면 그 change 의 피드백으로 넣는다. `--change` 는 그림과 표시한 곳을 합쳐 여러 change 의 것일 때(그 change 의 장면과 그림만 적고, 다른 change 의 이름과 주소는 적지 않는다. 되읽은 글과 받아쓴 말에 글자 그대로 든 이름은 「다른 작업」으로 바꾼다. 달리 부른 말은 옮기는 사람이 읽어 확인한다), `--take` 는 음성 입력 줄(`raw`)일 때.
  - `hush: true`(weekly-briefing) = 고객 비공개 장면이나 그 물음의 답을 보며 한 말. 답은 반드시 `voice/bin/say --ref <그 번호>` 로 보낸다. 앞단은 이 번호로 그 물음과 답을 실시간 대화(외부 엔진)에 넣지 않으므로, 번호 없이 답하면 가려지지 않는다.
- `want`(묻기에 있을 때만): `diagram` = 그림 요청(글 앞에 「[그림 요청]」) · (design-recall) `why` = 기록에 없는 까닭을 물음(글 앞에 「[까닭 질문]」). `why` 의 답에는 `voice/bin/say --basis "<근거 자리>"` 를 붙인다. 없으면 앞단이 기억에서 온 답이라고 밝히게 한다. 모르는 값이면 보통 질문으로 읽는다.
- (v1.37) `discussion` = `{change, title, file, turns, from, to, docs, diagrams}` — `file` 은 이 맥의 마크다운(30일 뒤 지움). 오케스트레이터가 이름과 보안 내용을 확인해 그 change 의 record.md 「## 아키텍처 논의」에 넣는다. 지운 줄은 `{ref, change}`.
- 모든 글은 가림(`mask`)을 거친다. 이름은 가리지 못하므로 공개 저장소에 옮기기 전에 사람이나 오케스트레이터가 읽는다.
- **호환**: 새 칸이 없는 줄은 전과 같게 읽는다. 감시는 `tools/change-tools/watch.sh.voice-said.patch` 를 대야 새 칸과 종류를 보인다.

## 스펙 양식 · 구현 전 확인 · 컨스티튜션(v1.35 · 2026-12-27)

### 스펙 양식
- 저장소가 정한다(`openspec/config.yaml` 의 `schema`). 이름이 `-stories` 로 끝나면 Spec Kit 의 spec.md 꼴이다: User Scenarios & Testing(이야기마다 우선순위 · 까닭 · 따로 확인하는 방법 · Given/When/Then) → Edge Cases → Functional Requirements → Key Entities → Success Criteria → Assumptions, 모르는 것은 `[NEEDS CLARIFICATION: 물음 — 지금은 이렇게 함]`. 절 이름은 영어 원문, 내용은 한국어. 대시보드가 절 이름 옆에 한국어 풀이를 붙인다.
- 항목에는 번호가 있다: `US1` · `EC-001` · `FR-001` · `SC-001` · `AS-001`. 있는 스펙을 고치는 change 는 건드리는 항목만 쓰고 `[ADDED]` · `[MODIFIED]` · `[REMOVED]` 를 붙인다.
- 꼴을 가르는 것은 문서의 큰 절 이름뿐이다(`specmerge.is_story`). 한 저장소에 두 꼴이 섞여 있어도 된다. 옛 꼴은 그대로 열리고 합쳐진다.
- 표시는 번호 바로 뒤, 굵은 글씨 밖에 쓴다: `- **FR-001** [ADDED]: …` · `- **EC-001 무엇이라면?** [ADDED] …` · `### User Story 1 - 제목 (Priority: P1) [ADDED]`. 다른 자리에 쓰면 자리가 틀렸다고 알린다.
- 두 꼴이 섞인 본 스펙은 옛 요구사항을 글자 그대로 Requirements 끝에 두고 그 앞에 `### 옛 양식의 요구사항` 과 안내 한 줄(`> …`)을 하나 둔다. 도구가 쓸 때마다 만들므로 손으로 쓰거나 고치지 않는다. 견본: `collector/tests/fixtures/spec-mixed-merged.md`.
- **합치기**: `tools/spec.py archive <이름> --root <저장소>` — 델타나 본 스펙이 새 꼴이면 이 도구가, 옛 꼴끼리면 openspec CLI 가 합친다. 새 번호가 겹치면 나중 것을 다음 번호로 옮기고 문서 안의 가리킴도 옮긴다. 바꾸려던 항목이 그 사이 달라졌으면(지문) 합치지 않고 멈춘다. 사본에서 합친 뒤 마지막에 바꿔 넣으므로, 멈추거나 도중에 꺼져도 아무 파일도 바뀌지 않는다. 멈출 때는 `Aborted. No files were changed.` 를 찍는다. 수집기의 Accept 와 `review-request.sh` 의 미리 보기가 같은 도구를 쓴다. 공용 도구(`review-request.sh` · `spec-check.py`)는 이 보드의 도구를 환경 변수 `CHANGEBOARD_ROOT` 에서, 없으면 수집기 launchd 가 가리키는 체크아웃에서 찾는다. `spec.py kit <change 폴더>` 는 새 꼴 스펙의 이름을 찍는다.

### 구현 전 확인
- `tools/preflight.py <change 폴더>` — 구현을 시작하기 전에 한 번. 모델이 저장소를 읽고(Read · Grep · Glob) 이미 있는 기능 · 바뀌는 약속 · 부딪히는 약속 · 컨스티튜션에 어긋나는 것 · 가정 · 모르는 것을 답한다. 겹치는 일은 `tools/impact.py --apply` 의 답을 그대로 쓴다. 환경: `PREFLIGHT_TIMEOUT`(기본 240초, 영향 판정까지 5분 안) · `PREFLIGHT_MODEL`(기본 opus) · `PREFLIGHT_RUNS_DIR`(기본 `~/.cache/change-board/preflight-runs`, 물음과 답 보관). 끝 코드 0 이어서 · 3 물을 것 있음(그 부분만 기다림) · 1 확인하지 못함 · 2 인자.
- 결과는 record.md 의 한 절. 도구가 갈아 끼우고 사람은 고치지 않는다:
  ```
  ## 구현 전 확인

  - 결과 · 2026-12-27 10:00 · 물을 것 1 · <한 줄>
  - 가정 · A1 · <글>
  - 가정(되돌리기 어려움) · A2 · <글>
  - 모르는 것 · <물음> → 이렇게 하고 시작함: <글>
  - 찾은 것 · <충돌|원칙에 어긋남|바꾸는 약속|겹치는 일|이미 있음> · <무엇> · <까닭>
  - 물음 · 2026-12-27 10:00 · Q1 · <승인 요청에 올린 글>
  ```
  결과 = `문제 없음` · `알릴 것 N` · `물을 것 N` · `확인하지 못함`. 아직이면 `- 아직 하지 않음` 한 줄(`new-change.sh` 가 둔다). `review-request.sh` 는 이 줄이 남아 있으면 끝 코드 4 로 거절한다. 절이 없는 change 는 그대로 받는다.
- 이 절은 「구현 흔적」이 아니다. 단계는 바뀌지 않는다.
- 물음은 부딪히는 약속 · 확정한 원칙에 어긋남 · 되돌리기 어려운 가정뿐이고, 승인 요청(위 「물음과 자동 진행」)으로 올린다. 다시 확인할 때는 앞서 올린 것(Q1 …)을 모델에게 보여 주고, 모델이 같은 물음이라고 답한 것만 다시 올리지 않는다. 답을 기다리는 동안 나머지는 이어 한다.
- 카드와 자세히의 가정: 스펙이 새 꼴이면 스펙의 Assumptions · 모르는 것, 아니면 이 절의 것. 「아니에요」 · 「답하기」는 피드백 글 칸을 `가정 A1 「…」 — 그게 아니라 ` · `물음 「…」 — ` 로 미리 채워 연다(보내는 길은 있던 feedback).

### 기존 설계(v1.36 · 2026-12-27)
- `tools/prior.py <change 폴더>` — 영향받는 요구사항을 만든 change 의 그때 설계를 읽고 이어 씀 · 넓힘 · 바꿈 · 관련 없음을 답한다. `preflight.py` 가 함께 돌린다(`--no-prior` 면 뺀다). `put` 은 결과를 design.md 로 옮기고, `check` 는 검수 요청 전에 보고(끝 코드 4 = 고칠 것), `skip "<까닭>"` 은 조사 없이 올리며, `trace <저장소> <스펙> [<요구사항>]` 은 모델 없이 출처를 찍는다. 환경: `PRIOR_TIMEOUT`(기본 240초) · `PRIOR_MODEL`(기본 opus) · `PRIOR_RUNS_DIR`(기본 `~/.cache/change-board/prior-runs`).
- **출처를 세는 차례**: 본 스펙 항목 끝의 `<!-- 온 곳: a, b -->`(합치는 도구가 넣음, 손으로 쓰지 않음) → 보관된 change 의 스펙 델타 → 그 줄을 더한 커밋의 change 폴더 → `docs/` 의 설계 글 → 커밋의 날짜와 제목. 색인 파일은 없다.
- 결과는 record.md 「## 기존 설계 조사」, 설계는 design.md 「## 기존 설계와의 관계」. 꼴이 같고 design 이 이긴다:
  ```
  - 결과 · 2026-12-27 15:20 · 앞선 설계 3 · <요약>
  - 왜 다시 나타났나 · <글>
  - 스펙 · <스펙> · <요구사항> → 영향: <글>
  - **바꿈** · `openspec/changes/archive/<날짜-이름>/design.md` 「<절>」 · 그때: <글> → 버린 안: <글> → 이번: <글> → 그때 까닭: <글>
  ```
  결과 = `앞선 설계 N` · `앞선 설계 없음` · `조사하지 못함` · `조사 없이 진행`. 아직이면 구현 전 확인 절의 `- 아직 하지 않음` 이 그 표시다.
- **관문**: 「스펙 · 설계 먼저」 change 는 proposal 이 승인돼도 조사가 끝날 때까지 `접수` 에 머문다. 그동안 온 spec · design 승인(proposal 과 한꺼번에 하는 것 포함)은 `실패: 기존 설계 조사가 끝나지 않음 — 끝나면 검토에 올라옵니다`. 곧바로 구현하는 change 는 단계가 바뀌지 않고, 앞선 설계가 나왔는데 design.md 에 그 절이 없거나 바꿈에 그때 까닭이 없으면 `review-request.sh` 가 끝 코드 4 로 거절한다. 이 표시가 없는(전에 만든) change 는 둘 다 지나간다.
- 스냅숏 `prior` = `{state, at, summary, again, specs:[…], prior:[{verdict, repo, path, name, key, date, section, then, dropped, now, reason}], more, origins:{<스펙>:{<요구사항>:[change…]}}, from, hold}`. `hold` = 이 조사를 기다리느라 spec · design 승인을 받지 않음(「스펙 · 설계 먼저」 change 만). 글은 모두 가림을 거친다. `verdict` = `replace` · `extend` · `keep` · `missed` · `unrelated` · 빈 글(조사 전, 고치는 요구사항에서 센 것). `from` = `design` · `record` · `specs`. 앞선 change 는 열둘까지 글을 싣고, 그 뒤는 이름과 판단만(예순까지, 나머지 수는 `more`).
- 「문서」 탭 문서 이름 `prior:<change 이름>` = 보드에 없는 앞선 change 의 그때 설계 사본(가림을 거치고 20,000자까지). 같은 저장소의 것만 싣고, `"atlas": false` 저장소는 싣지 않는다(저장소의 자리만 보임). 대시보드는 문서 탭으로 보이지 않고 「앞선 설계와 이어진 작업」 절에서 펼친다.
- 조사를 기다리는 change(proposal 은 승인됨)는 「승인 기다림」 수에 넣지 않는다.
- 이어 간 change 는 적지 않는다. 대시보드가 다른 change 의 `prior` 에서 거꾸로 센다.
- **호환**: 옛 대시보드는 새 칸을 읽지 않는다. `prior:` 문서는 옛 화면에서 문서 탭으로 보일 수 있다.

### 영향 수준(v1.38 · 2026-12-27)
- **수준은 만든 에이전트가 적는다.** record.md 「## 영향 수준」 절의 줄 `- <예상|실제|사람이 고침> · <YYYY-MM-DD HH:MM> · <자료 바꿈|API 바꿈|더하기|코드 안|화면>[ +API] · <까닭>`. ` +API` 는 「자료 바꿈」에만. 같은 갈래가 여럿이면 맨 아래 줄, 지금 수준 = 사람이 고침 > 실제 > 예상. 세 갈래의 이름으로 시작하는데 이 꼴이 아니면 꼴이 틀린 줄로 보고 짐작하지 않는다. 그 밖의 줄은 보지 않는다(다른 도구가 파일 끝에 붙이는 `- 검증 · …`). 쓸 것이 없으면 「판정 없음」. **수준을 정하려고 모델을 부르지 않는다.**
- `tools/impact-level.py` — `note`(줄 쓰기: `--level data|api|add|code|ui [--with-api] --why "…" [--expected | --by <누가>]`) · `show` · `gate`(검수 요청 전, 끝 코드 4 = 거절) · `report`(상세 보고서 — 모델을 부른다, 있으면 `--again` 일 때만 다시) · `edit`(보고서 글을 사람이 고침) · `measure-sql` · `measure-load`(걸리는 시간을 예상하려고 모델을 한 번 짧게 부른다, `--no-estimate` 면 안 부름) · `measure-put`(운영의 양). 환경: `LEVEL_MODEL`(기본 sonnet) · `LEVEL_TIMEOUT`(기본 480초) · `LEVEL_RUNS_DIR`(기본 `~/.cache/change-board/level-runs`) · `LEVEL_GRAPH`(시험용).
- **수준 값**: `data` 자료 바꿈 · `api` API 바꿈 · `add` 더하기 · `code` 코드 안 · `ui` 화면 · 빈 글(판정 없음). 큰 것부터 이 차례. `also` = `["api"]` 는 `data` 이면서 API 도 걸린 것.
- **이 맥에만 두는 것**: `STATE_DIR/impact-level/<약칭>__<이름>.json`(커밋 안 함) — `report` · `request{state,at,ts,by,note}` · `edits{항목:{text,at}}`(항목 = `report` 의 여덟 가지 · `callers`, 다시 만들어도 남음) · `measures` · `estimate` · `plan` · `facts`(검수를 요청할 때 읽어 둔 바뀐 SQL). 읽고 고쳐 쓰는 동안 같은 이름의 `.lock`, 보고서를 만드는 동안 `.run` 을 잡는다.
- 스냅숏 · 칸 = `{level, also, phase, expected, actual, diff, at, summary(까닭), human:{level,was,why,at}|null, state(판정 없음|빈 글), why, facts:[적은 수준보다 큰 것], report, reportAt, reportLevel, stale, request:{state,at,note}|null, gaps, measured, closed}`. `stale` = 보고서를 만든 뒤 커밋된 변경의 더하고 뺀 줄이 달라짐(main 을 합치기만 한 것은 아님). `gaps` = 만든 보고서에서 빈 항목(막지 않음).
- **코드와 다름**(`facts`): 모델 없이 읽은 것 — 테이블 · 칸을 없애거나 바꾸는 SQL, 쌓인 행을 고치는 `update` · `delete` · `merge` · `truncate` 는 `data`, 더하기만 하는 SQL 과 `deploy.json` 의 `prod_sql` 은 `add` 를 뜻한다. 적은 수준보다 크면 함께 보일 뿐 수준을 바꾸거나 막지 않는다.
- **사건 `impact-report`**(공장 안 역할 po · uiux · architect): 요청됨 → 도구를 뒤에서 띄움 → 만드는 중 → 보고서 또는 못 만듦. 요청됨 · 만드는 중이거나, 보고서가 있고 `stale` 이 아니면 거절. 40분이 지나도 끝나지 않으면 못 만듦으로 본다. 보고서에 잴 테이블이 있으면 inbox 에 `kind: impact-report` 한 줄 — 오케스트레이터가 운영의 양을 잰다.
- 「문서」 탭 문서 이름 `impact-level`(보고서가 있을 때만) = 사람이 읽는 글 뒤에 ```` ```json ```` 한 덩이: 위의 칸 + `{v:2, reportAlso, reportSummary, items:[{level,kind,name,what,before,after,moves,evidence:[{file,quote}]}], tables:[{name,file,op,rows:[{op,what,before,after}]}], report:{migration,time,lock,rollback,irreversible,order,coexist,fix}, callers:{rows:[{repo,where,name,needs,why}],searched,notSearched}|null, touch, edited:[사람이 고친 항목], measures:[{target,rows,affected,bytes,perDay,callsPerDay,at,how,note}], estimate:{text,at}|null, unknown}`. 45,000자를 넘으면 근거와 뒤쪽 항목을 줄이고 `unknown` 에 적는다. `"atlas": false` 저장소는 싣지 않고 요청도 받지 않는다(`report` = false · `closed` = true).
- **관문**: `review-request.sh` 가 `gate` 를 부른다. openspec/ 밖을 바꾼 change 에 실제나 사람이 고친 줄이 없거나, 꼴이 틀린 줄이 있거나, 마지막 피드백보다 앞서 적은 줄이면 적는 명령을 알리고 끝 코드 4. 보고서는 보지 않는다. Accept 는 막지 않는다.
- **운영의 양**: 만들어지는 SQL 은 `set local transaction_read_only = on` 과 5초 한도로 시작하고 결과는 한 줄(`IL1` = 행 수 어림 · 크기 · 늘어난 행, `IL2` = 닿는 행)이다. 번호가 그 change 의 `plan` 에 있고 `END` 로 끝난 것만 받는다. 도구는 운영에 접속하지 않는다.
- **호환**: 옛 대시보드는 새 칸을 읽지 않는다. `impact-level` 문서는 옛 화면에서 문서 탭으로 보일 수 있다. 새 대시보드는 칸이 없으면 신호 · 거르기 · 정렬을, 시트의 약속 판이 1.38 보다 앞이면 요청 단추를 보이지 않는다.

### 프롬프트(v1.39 · 2026-12-28)
모델을 부르는 기능을 만들거나 고친 change 는 change 폴더에 `prompts.json` 하나를 둔다. **모델을 쓰는 change 인지는 이 파일이 있는지로만 안다.** 전문은 적지 않고 수집기가 코드에서 읽는다.
```
{"about": "…", "features": [{"name": "목표 정하기", "note": "…", "steps": [
  {"id": "draft", "name": "목표 정리", "kind": "call|person|code", "after": ["confirm"], "when": "이때만", "retry": "다시 부르는 때",
   "model": "빠른 앞단 모델", "maxTokens": 14000, "temperature": 0, "called": {"path": "server/lib/x.js", "name": "draft"},
   "prompts": [{"path": "skills/x/prompts/draft.md"}, {"path": "server/lib/x.js", "name": "ASK", "role": "영어", "seen": "<맞춰 본 때의 지문>"}],
   "in": [{"what": "메시지", "limit": "24개까지"}], "out": {"what": "목표", "schema": {"path": "…", "name": "…"} 또는 글},
   "change": "프롬프트 글 말고 달라진 것", "trace": "호출 기록의 gen_ai.prompt.name"}]}]}
```
- `kind` 기본은 `call`. `after` 가 같은 단계 둘은 나란히(`when` 이 있으면 그 가운데 하나). 자리(`path`)는 저장소 맨 위에서의 경로이고 `name` 은 그 파일 안의 상수 · 함수 이름(없으면 파일 통째). 호출 수는 적지 않는다(적힌 `call` 에서 센다).
- **도구**: `tools/prompts.py new <change 폴더> [--add <경로>[#<이름>]]` 이 뼈대를 만들고 바꾼 프롬프트를 채운다. `check` 는 빈 자리 · 코드에 없는 것 · 기록에 빠진 것 · 읽지 못한 것 · 맞춰 본 뒤 바뀐 것 · 맞춰 봤다는 표시(`seen`)가 없는 것을 찍는다(끝 코드 4 = 알릴 것, `--seen` = 지금 것에 맞춰 봤다고 남김). `show` 는 글로 보인다. 모델을 부르지 않는다. 바꾼 프롬프트는 저장소가 정한 자리(`repos.json` 의 `"prompts": ["skills/*/prompts/*.md"]`)와 앞선 기록에 적힌 자리에서만 찾는다.
- **검수 요청**: `review-request.sh` 가 `check` 를 돌려 결과를 「알림:」으로 찍는다. 거절하지 않는다.
- **새로 · 바꿈 · 그대로**는 적지 않고 견준다. 일하는 동안은 작업 트리와 갈라진 커밋, 끝난 change 는 archive 폴더가 생긴 커밋과 change 폴더가 main 에 처음 생기기 바로 앞. 그래서 뒤에 다른 change 가 프롬프트를 고쳐도 옛 카드의 글은 그대로다. git 이 실패했거나 파일이 5MB 를 넘으면 `unread`(읽지 못함)로 두고 「코드에 없음」이나 「새로」로 세지 않는다. 실패는 캐시하지 않아 다음 회차에 다시 읽는다.
- **실제로 부른 기록**: 같은 폴더의 `prompt-run.json` = notes-app `docs/model-call-trace/format.md` 의 `model-trace/1` 문서 하나. `run.source` 가 `test` · `eval` 인 것(지어낸 자료)만 싣는다. 모르는 칸은 지나가고, 본문이 없는 기록은 값과 흐름만 보인다. 400,000자를 넘으면 본문을 뺀다. 20MB 를 넘으면 싣지 않고 까닭을 보인다.
- **이 기능 전에 끝난 change** 는 보드의 `collector/prompts/<약칭>/<이름>.json`(부른 기록은 `<이름>.run.json`)에 같은 꼴로 채운다. 폴더는 환경 변수 `CHANGEBOARD_PROMPTS_DIR`(기본값 `<collector 폴더>/prompts`)로 바꾼다. archive 폴더는 고치지 않는다. change 폴더의 것이 있으면 그것이 이긴다.
- 스냅숏 `prompts` = `{n, new, changed, gone, lacks, extra, run, mark}`(0 과 거짓은 뺌 · `lacks` = 기록에서 비었거나 틀린 곳의 수, 카드에 「확인 필요」 · `mark` = 「문서」 줄 모두의 지문 — 코드의 프롬프트만 바뀌면 `updatedAt` 은 그대로라, 화면은 이것까지 같을 때만 읽어 둔 문서를 다시 쓴다) · 고객 비공개 저장소는 `{n, private: true, names: […], lacks}` · 「버림」이면 `null` · 기록을 읽지 못하거나 읽다가 오류가 나면 `{n: 0, bad}`.
- 「문서」 탭 이름: `prompts` = 흐름 JSON(`{about, extra, commit, features, texts: [{id, path, name, state, line, kind, size, cut}], runWhy, lacks: [글]}`), `prompt:<번호>` = 전문, `prompt-diff:<번호>` = 달라진 줄(앞 글자 공백 · `-` · `+` · `@`), `prompt-run` = `{trace, light}`. 45,000자를 넘는 글은 자르지 않고 `<이름>+2` · `<이름>+3` 줄로 잇는다. 프롬프트 하나(전문 · 달라진 줄 각각)가 120,000자를 넘으면 앞부분만 싣고 `cut` 으로 알려 화면이 잘렸다고 보인다(찾기와 견주기는 자르지 않은 글로 한다). 대시보드는 문서 탭으로 보이지 않고 「프롬프트와 호출 흐름」에서 자세히를 열 때만 읽는다.
- **나가지 않는 것**: `"customer_private": true` 와 `"atlas": false` 저장소는 호출의 수와 이름만(코드를 읽지 않는다). git 이 무시하는 파일과 저장소 밖을 가리키는 링크는 읽지 않는다. 모든 글은 가림을 거친다. 이 컴퓨터의 대시보드는 `<상태 폴더>/docs/` 에서 전문을 읽는다.
- **호환**: 옛 대시보드는 새 칸을 읽지 않는다. `prompt…` 문서는 옛 화면에서 문서 탭으로 보일 수 있다. 칸이 없는 옛 시트에서는 아무것도 보이지 않는다.

### 검수 결과물(2026-12-30)
PO 가 검수 대기 카드에서 결과를 찾지 못한 데서 나왔다. 검수자가 열어 볼 것을 record.md 에 적게 하고, 적은 것을 카드와 자세히 보기의 「결과」 탭에 보인다(자리는 「자세히 보기의 탭」). **새 열은 맨 끝에 덧붙이기만 하므로 약속 판은 그대로다.** 읽기는 `collector/changeboard/results.py` 하나이고 수집기와 관문(`tools/results.py`)이 함께 쓴다.

- **적는 곳**: record.md 의 이름이 `영상` · `결과물` · `결과` 인 `##` 절(괄호나 ` — ` 뒤의 덧붙임은 있어도 된다). 다른 절과 코드 울타리 안의 링크는 결과물이 아니다. 유튜브 링크만은 어느 절에 있든 예전처럼 보인다.
  ```md
  - 데모: <유튜브나 드라이브 주소> · 이전 버전: <앞 회차 주소>
  - 고친 것 · <피드백을 받고 달라진 것>
  - 사진 · <무엇인지>: <드라이브 주소>
  - 문서 · <무엇인지>: <드라이브 주소, 또는 `research/<보고서>.md`>
  - 결과물 없음 · <까닭>
  ```
- **세는 것**: 유튜브, 드라이브 파일 · 폴더, 구글 문서 · 시트 · 슬라이드, 이 change 의 `research/<보고서>.md`. PR 주소 · 시험 기록 · 저절로 올라간 진행 사진은 세지 않는다. 한 change 에 24개, 고친 것 6개까지.
- **종류**: 링크 글이나 앞 글에 있는 파일 확장자 → 약속한 줄 머리(`데모` · `사진 ·` · `문서 ·`) → 링크에 가장 가까운 낱말(데모 · 영상 · 사진 · 그림 · 보고서 …) → 「영상」 절이면 영상 → `file`.
- **이전 버전**: 링크 앞이나 제목의 한 조각이 `이전 버전` · `이전 판` · `이전 영상` · `예전` · `첫 회차` · `지난 회차` · `지난 판` · `옛판` 으로 시작해 이름처럼 끝나면(`이전 버전:` · `첫 회차 사진 ·`) 그 줄 끝까지, 또는 그 제목 아래가 이전 것. 「지난 회차와 견준 사진」은 새것이다. 같은 파일이 한 곳에서라도 지금 것이면 지금 것. `### 재작업 …` 아래의 것은 맨 앞으로 온다.
- **고친 내용**: `- 고친 것 · …` 줄. `### 재작업 — <제목>` 아래면 앞에 제목을 붙이고, 그 제목 아래 고친 것 줄이 없으면 제목만 쓴다.
- **없는 까닭**: `결과물 없음` · `영상 없음` · `만들지 않음` · `만들지 않았다` · `없음 — ` 로 시작하는 줄의 뒷글. 까닭이 비었거나 `<까닭>` 그대로면 없는 것으로 본다. PO 승인은 받지 않는다. 까닭이 카드에 보이는 것으로 갈음한다.
- **`results`** = `{"items": [{"kind": "video|image|doc|folder|file", "src": "yt|drive|folder|document|presentation|spreadsheets|report", "id", "name", "old"?: true}], "fixed": ["고친 것"…], "none": "까닭" | ""}`. 새것이 먼저다. 메일 · 전화 · 비밀값 꼴은 가린다. 읽다 틀리면 그 change 만 `null` 이고 회차는 이어진다.
- **관문**: `review-request.sh` 가 `tools/results.py check` 를 부른다. 지금 볼 결과물도 까닭도 없으면(이전 버전만 있는 것 포함) 적는 법과 옮겨 적을 줄을 보이고 끝 코드 4. 피드백 뒤에 새 결과물이 없거나 고친 것을 적지 않았으면 알리기만 한다. 이미 검수 대기인 change 는 그대로이고, 다시 요청할 때부터 본다. 드라이브 파일이 열리는지는 보지 않는다.
- **섞여 도는 동안**: 옛 화면은 모르는 열을 지나친다. 새 화면은 열이 없으면 유튜브만으로 예전처럼 그리고 「결과물 없음」이라 하지 않는다. 옛 수집기로 되돌리면 열의 옛 값이 다른 행에 남을 수 있어, JSON 의 `key` 가 그 행과 다르면 화면이 버린다.
- **보는 사람**: 링크만 보이고 파일을 옮기거나 공유 범위를 바꾸지 않는다. 그림은 보는 사람의 구글 로그인으로 드라이브에서 바로 받는다. 비공개 저장소의 record.md 도 이미 「문서」 탭에 실리므로 보는 사람이 늘지 않는다. 영업이 보는 「연결」 탭에는 드라이브 링크를 싣지 않는다.

### 저널(2026-12-30)
보드 왼쪽에 늘 떠 있는 「저널」 패널의 자료다. **새 열은 맨 끝에 덧붙이기만 하므로 약속 판은 그대로다.** 새 탭은 없다. 답 · 승인 요청 · 방향 바꿈 · 막힘은 화면이 있던 탭과 칸에서 읽고, 때를 알 수 없던 것만 「소식」 열에 싣는다.
- **칸**(「변경」 「소식」 · 수집기 `collector/changeboard/journal.py`):
  ```
  <key> · 소식 3
  2026-12-30T13:20:00+09:00 · 사진 · <드라이브 id>[:<묶음의 첫 사진 id>] · 새 화면.png
  2026-12-30T12:10:00+09:00 · 결과물 · 영상:drive:<id> · 데모
  2026-12-30T11:00:00+09:00 · 단계 · 검수 대기
  ```
  결과물의 자리는 `<영상|문서|폴더|파일>:<yt|drive|folder|…>:<id>`, 단계는 `검수 대기` · `반영됨` · `병합 실패` · `버림` · `proposal 검토` · `spec 검토` · `design 검토` 뿐이다. 이름은 가린 뒤 60자까지. 14일 안의 것만, change 마다 사진 12 · 결과물 8 · 단계 8.
- **때**: 사진 = 올린 때(`progress/uploads.json`) · 단계 = 단계 기록(`stages.json`), 검수 대기는 검수 요청 줄의 시각 · 결과물 = 수집기가 처음 본 때. 처음 보는 change 에 이미 있던 결과물과 단계 기록의 첫 줄은 때를 모르는 것이라 싣지 않는다.
- **기록** `<상태 폴더>/journal.json`: `{"version":1,"changes":{"<key>":{"seen":"<날짜>","results":{"<곳>:<id>":<epoch 초>|null},"groups"?:{"<사진 id>":"<묶음의 첫 사진 id>"}}}}`(`null` = 때 모름 · 묶음은 앞 사진과 한 시간 안). 120일 보이지 않은 change 는 지운다. 지워져도 다음 회차에 다시 만들어진다. 그때까지의 결과물 글이 빠지고, 첫 사진이 이미 빠진 묶음은 글 번호가 새로 정해진다. 있는데 읽지 못하면 덮어쓰지 않고 그 회차에만 결과물을 싣지 않는다.
- **싣지 않는 것**: 고객 비공개 저장소와 등록되지 않은 저장소는 `<key> · 비공개` 한 줄뿐이다. 화면은 그 change 에 걸린 승인 요청 · 질문과 비공개 물음도 뺀다. 칸이 비었거나 첫 줄의 key 가 그 행과 다르거나, 걸린 change 를 보드에서 찾을 수 없을 때도 같다. 걸린 change 가 아예 없는 물음 · 질문은 싣는다. 카드 · 승인 요청 칸 · 질문 칸은 전과 같다.
- **글 번호**(바뀌지 않음 — 다른 기록이 가리킨다): `p:<key>:<묶음의 첫 사진 id>` · `r:<key>:<곳>:<파일 id>` · `s:<key>:<단계>:<epoch 밀리초>` · `n:<key>:<change|blocked>:<분까지의 epoch 밀리초>:<글의 지문>` · `a:<물음 번호>`(답해도 같음) · `q:<질문 번호>:<답한 때>`. 화면의 `data-journal`. 자세한 규칙은 `dashboard-journal-panel` 의 design.md 2.9.
- **대시보드**: `journal.js` · `journal.css`. 브라우저의 `localStorage` `change-board-journal` = `{"fold","seen":[본 글의 표시 — 지금 있는 글은 모두, 빠진 글은 최근 1000]}`. 폭 1100px 이상은 고정 열, 좁으면 옆에서 나오는 패널. AI CTO 에서는 접힌 채 시작하고 편 것을 남기지 않는다. 저널의 새 진행 사진은 숨긴 탭 「미리보기」의 마지막 차례로 담긴다(change 마다 네 장).
- **TV 모드**: `tv.js` · `tv.css` 가 위 글을 일마다 하나로 모아 차례로 보인다. 시트에 더하는 것은 없다. 브라우저의 `localStorage` `change-board-tv` 에 방송한 글의 표시만 둔다(지워지면 처음부터 다시 나옴). AI CTO 에서 물은 것이 작업 채팅으로 가면 `voice-inbox.jsonl` 줄에 `"tv": true` 가 붙고, 글은 `[맥락 <key>] [저널 TV] <질문>` 이다.
- **섞여 도는 동안**: 옛 화면은 모르는 열을 지나친다. 새 화면은 「소식」 열이 하나도 채워지지 않았으면 저널을 보이지 않는다. 그래서 「운영 반영」의 차례대로 대시보드가 먼저 나가도 된다.

### 저널의 반응 · 의견(v1.47)
저널 글마다 좋아요 · 싫어요와 짧은 의견을 남긴다. **반응과 의견만으로는 어떤 일도 시작되거나 바뀌지 않는다.** 스펙은 PO, 아키텍처는 아키텍트가 보내야 공식 피드백이 된다. 코드: `changeboard/opinions.py`(장부 · 규칙) · `seats.py`(쓰는 자리) · `tools/opinion-answer.py`(AI 답) · `dashboard/talk.js`. 설계: `openspec/changes/journal-votes-opinions/design.md`.

- **바꾼 약속**(v1.46 까지 → v1.47)
  - 카드의 `feedback`: 역할이 있으면 누구 것이나 피드백 → 그 갈래를 정하는 사람의 것만 피드백, 나머지는 의견. 검수 대기에서 UI/UX 가 보낸 반려도 의견이라 카드가 「구현 중」으로 돌아가지 않는다.
  - 영업 탭의 `feedback`: 바로 피드백 → 언제나 의견.
  - 역할 없는 사람: 아무것도 보낼 수 없음 → 반응과 의견은 남길 수 있음(아래 자리에서만. 「받은 사건」의 줄은 지금처럼 거절).
  - change 가 끝나면 남은 물음을 취소함 → 의견에서 온 승인 요청은 취소하지 않음.
  - 그대로인 것: 채팅과 음성으로 온 PO 의 피드백(`feedback.py` · 로컬 사건 길), AI CTO 의 피드백, 이미 처리한 줄. 갈래가 없는 옛 화면의 줄은 보낸 사람이 정하는 갈래의 말로 본다.
- **누가 정하나**: 스펙 → po, 아키텍처 → architect. 「역할」 탭에 architect 가 한 사람도 없으면 아키텍처도 po. 역할을 읽지 못한 회차에는 없다고 보지 않는다. 역할이 여럿이면 그 갈래를 모두 정한다.
- **갈래의 차례**: 넘긴 것 → 쓴 사람이 고른 것 → AI 의 추천.
- **켜기**: `sheet.json` 의 `"journal_opinions": true` 일 때만 아래 두 탭을 만든다(기본 꺼짐 · 참 · 거짓 값만). `python3 tools/journal-opinions.py on|off|status`. 끄면 마지막으로 한 번 받은 뒤 두 탭을 지우고 장부는 남긴다. 카드의 의견은 켜지 않아도 받는다. 사람들이 쓰려면 `domain_edit` 도 켜져 있어야 한다.
- **장부** `<상태 폴더>/opinions.json`(잠금 `opinions.lock`, 승인 요청 잠금을 먼저): `{"version":1,"items":{"O-MMDD-NN":의견},"posts":{"<글 번호>":{"key","at","r":{"<계정 @ 앞>":{"do","name","at","cid"}}}},"refused":{},"cids":{},"spent":{"<날짜>":{"calls","usd"}}}`. 의견 = `text` · `u` · `name` · `at` · `key` · `post` · `src`(journal · card · sales) · `pick` · `ai` · `hand` · `reply` · `same` · `ask` · `state` · `need` · `end`. 메일 · 전화 · 비밀값은 적기 전에 가린다.
- **탭 「저널 의견 쓰기」**(회사 사람이 쓰는 자리): A 열 2~200행은 자리 신청(자기 메일). B 열부터 한 사람에 한 열이고 1행이 그 사람의 메일, 2~51행이 쓰는 칸이다. 열마다 편집자는 그 사람과 시트 주인뿐이다. **누가 썼는지는 열로 안다.** 회차마다 보호를 확인하고, 달라진 열은 고친 뒤 다음 회차에 읽는다. 받은 칸은 비운다.
  - 칸 하나 = `{"v":1,"id":"c…","at","post":"<글 번호>","do":"up|down|none|say","text"?,"lane"?:"spec|arch"}`. 그 밖의 `do` 는 받지 않는다. 같은 `id` 는 한 번만 받는다. 의견은 1,000자, 한 사람이 하루 20개까지다.
  - 의견은 change 에 걸린 글에만, 반응은 모든 글에 남긴다. 고객 비공개 저장소의 글에는 둘 다 받지 않는다.
- **탭 「저널 의견」**(수집기만 씀): 종류(`반응` · `의견` · `받지 않음` — 번호는 보낸 표시, 자리 300개가 다 찼으면 `자리`. 자리는 하나씩 비우지 않는다. `tools/journal-opinions.py off` 뒤 `on` 이면 모두 비우고 새로 신청받는다) · 번호 · 글 · change · 누가 · 때 · 내용 · 갈래 · AI 답 · 상태 · 누가 정하나 · 자료(JSON). 상태 = `AI 가 읽는 중`(new) · `승인 기다림`(ask) · `보내기 전`(own) · `공식 피드백으로 보냄`(sent) · `거절`(no). 메일 주소는 싣지 않는다. 스냅숏에는 `talk` 로 싣는다.
- **받은 사건**
  - `opinion-send`(key = change): 첫 줄 `opinions=O-…,O-…`, 그 아래 작업자가 고칠 내용(필수). 모두 그 change 의 것이고 보낸 사람이 모두의 갈래를 정할 때만 피드백 하나로 만든다. 하나라도 아니면 아무것도 보내지 않는다.
  - `opinion-lane`(key = 의견 번호): `lane=spec` · `lane=arch`. 지금 그 의견을 정하는 사람만. 기다리던 승인 요청에서 빠지고 새로 정할 사람에게 다시 올라간다.
  - 결과 글: `의견으로 받음 — O-… · AI 가 읽는 중` → `… · PO 승인을 기다림(A-…)` → `공식 피드백으로 보냄 — O-… · <이름>` 또는 `거절 — O-… · <이름> · 까닭: …`(의견이 나아가면 같은 줄의 결과가 바뀐다) · `공식 피드백으로 보냄 — 의견 N개 · <피드백 처리 결과>` · `<갈래> 의견으로 넘김` · `그대로 — 이미 … 의견` · `거절: <갈래> 의견은 … 만 보낼 수 있음(O-…)` · `거절: 이미 보낸 의견(O-…)` · `거절: 갈래가 아직 정해지지 않음(O-…)` · `실패: 의견 번호가 없음` · `실패: 작업자에게 시킬 내용이 없음` · `실패: 모르는 의견(O-…)`.
- **승인 요청**(`origin: "opinion"`, 답할 역할은 갈래를 정하는 역할): 물음 자료 = `{"v":1,"opinions":[{"id","by","at","text","reply"}]}`. 답은 `decision=approve` + 둘째 줄 `seen=O-…,O-…`(화면에서 본 의견) + 덧붙일 말, 또는 `decision=reject` + 둘째 줄 `seen=…` + 까닭(필수, `seen=` 이 없으면 요청에 담긴 의견 모두를 거절). 본 적 없는 의견은 새 요청으로 다시 올라간다. **저절로 진행되지도 닫히지도 않는다.** `ask.py` 로는 답하거나 취소하지 못한다. 같은 change · 같은 갈래 · 같은 뜻(AI 가 정함)의 의견은 기다리는 요청 하나에 모은다.
- **공식 피드백의 글**: 권한자의 말이 먼저고, 그 아래 「바탕이 된 의견」에 번호 · 남긴 사람 · 때 · 원문이 인용으로 붙는다. 그 뒤는 지금의 `feedback` 과 같다. 사람 통계는 이것만 피드백으로 센다.
- **AI 답**: 도구 없이 그 change 의 문서와 의견만 읽는다. 하루 한도 `<설정 폴더>/opinions.json` `{"calls": 40, "usd": 3}`(환경 변수 `CHANGEBOARD_OPINION_CALLS` · `_USD`, 끄기 `CHANGEBOARD_OPINION_AUTO=off`). 모델은 `OPINION_MODEL`(기본 sonnet), 한 번에 기다리는 시간은 `OPINION_TIMEOUT`(기본 240초)이다. 답하지 못하거나 한도를 넘으면 답 없이 승인 요청을 올린다. 갈래도 모르면 po 에게 간다.
- **대시보드**: 방금 남긴 것은 `localStorage` `change-board-journal-out` 에 두고 시트에 실릴 때까지 먼저 보인다. AI CTO 에서는 보기만 하고, 이름 붙은 현장 키에는 `talk` 를 내주지 않는다.
- **섞여 도는 동안**: 약속 판이 1.47 보다 낮으면 새 화면은 갈래를 묻지 않고 예전처럼 보낸다. 「저널 의견」 탭이 없으면 저널에 단추가 없다. 옛 화면은 새 탭을 읽지 않고, 의견에서 온 승인 요청을 승인하면 `seen=` 이 없어 `거절: 화면을 새로 고친 뒤 …` 가 된다.

### 컨스티튜션
- 저장소마다 `openspec/constitution.md` 하나. 머리에 `- **버전**` · `- **확정한 날**`(날짜가 아니면 초안) · `- **고친 날**` · 선택 `- **바탕**: <약칭>`(그 저장소의 원칙을 앞에 이어받음). `## 원칙` 아래 `### P1. 이름` 과 규칙 · 까닭 · 확인 · 출처. 끝에 `## 고친 이력` 표.
- 읽는 차례: 저장소 기본 가지 → 작업 트리 → 이 보드의 `constitutions/<약칭>.md`(저장소에 넣기 전의 초안). 기본 가지에 있으면 작업 트리에서 고친 것은 병합될 때까지 쓰지 않는다.
- **초안은 알리기만** 한다. 확정한 원칙에 design.md 의 까닭 없이 어긋나면 `spec-check` 가 통과시키지 않는다. 원칙마다 「지킴 · 어긋남 · 해당 없음」 한 줄이 verify.md 에 남고, 하나라도 빠지면 검증이 실패한다. 파일이 없는 저장소는 이 판정 없이 지나간다.
- 저장소에 넣기: 그 저장소에 change 를 만들고 `tools/constitution.py install <약칭> --into <작업 트리> --confirmed <날짜> [--stories]`. 기본 가지에는 쓰지 않고 커밋하지 않는다. `--stories` 는 지금 쓰는 schema 를 `<이름>-stories` 로 복사해 스펙 양식만 바꾼다(옛 schema 는 진행 중인 change 를 위해 남긴다).
- **탭 「컨스티튜션」**(수집기만 씀): 저장소 · 상태(`확정` · `초안` · `없음` · `읽지 못함`) · 버전 · 확정한 날 · 고친 날 · 바탕 · 둔 곳(`저장소` · `보드 초안`) · 소개 · 원칙(JSON `[{id,name,rule,why,check,source}]` — 이어받은 것은 싣지 않음) · 고친 이력(JSON `[{version,date,what,why}]`) · 꼴 문제. `"atlas": false` 저장소는 넣지 않는다. git 을 읽지 못한 저장소는 앞 회차의 줄을 그대로 둔다.
- 대시보드: 「컨스티튜션」 칸(`constitution.js` · 주소 `cr=<약칭>`). 원칙의 「의견 보내기」는 새 요청 창을 저장소와 `컨스티튜션(<약칭>) P1 「이름」에 대한 의견: ` 으로 채워 연다(있던 propose).
- **호환**: 옛 대시보드는 새 칸 · 탭을 읽지 않는다. 탭이 없거나 원칙이 하나도 없으면 칸이 보이지 않는다.

## 대시보드
- 새 정적 파일(dashboard/). 옛 대시보드(~/.claude/skills/work-board/dashboard/)의 화면 · 말투 · 보드 · 목록 보기 · 자세히 보기 모양을 이어받되 파일은 새로.
- (v1.27) 판 번호: 빌드가 껍데기 지문 12자를 `CB_CONFIG.build` · `app.js?v=` · `sheets.js?v=` · 옆 파일 `version.json` 에 넣는다. 열린 화면은 5분마다(그리고 탭을 숨길 때 · 다시 볼 때) `version.json` 을 견주어 다르면 「새로 고침」 띠, 숨은 탭이고 쓰던 것이 없으면 스스로 새로 고침(같은 판으로 10분에 한 번).
- 로그인: Google Identity Services(example.com 도메인), 보는 사람 권한으로 Sheets API 읽기. 클라이언트 ID 는 빌드 인자.
  - (2026-12-12 Q-1212-02) 로그인 이어 가기: 토큰(Google 이 주는 한 시간짜리 access token · 끝나는 때 · 범위 · 누구)은 localStorage `cb-auth`, 마지막 계정 메일은 `cb-hint` — 새 탭 · 다시 열기 · 새로 고침은 토큰이 살아 있는 동안 로그인 문 없이. 토큰이 끝나면 `cb-hint` 로 조용히 다시 받고(`requestAccessToken({prompt: 'none', login_hint})`), 브라우저가 누르지 않은 팝업을 막거나(`popup_failed_to_open` — 사이트 팝업을 허용하면 저절로) Google 이 다시 물어야 할 때만 「계속하기」(같은 계정, 계정 고르기 없이). 열어 둔 탭은 끝나기 10분 전부터 사람이 누를 때 그 누름으로 새로 받는다(실패하면 5분 쉼). refresh token · 비밀값은 브라우저에 두지 않는다. 로그아웃은 토큰을 돌려주고 둘 다 지운다. 아이폰 홈 화면 앱(갔다 오기 방식)은 조용히 받지 않는다 — 그 방식은 OAuth 클라이언트의 「승인된 리디렉션 URI」에 이 페이지 주소가 있어야 한다.
  - (2026-12-19 V-1219-03) 시트 권한 없음: Sheets API 가 403(공유받지 않음) · 404(없는 시트 — 권한이 없을 때도 이렇게 답할 수 있음)로 답하면 빨간 띠 · 빈 보드 대신 안내 「이 대시보드를 보려면 change 보드 시트를 볼 권한이 필요해요」(로그인한 계정 · Google 이 답한 까닭 · 할 일 세 단계)와 「권한 요청」 · 「다시 읽기」 · 「다른 계정으로 로그인」을 보인다(보드 · 거르기 · 요약 · 칸 고르기는 숨김). 「권한 요청」 = `https://docs.google.com/spreadsheets/d/<시트 ID>/edit?authuser=<로그인한 계정>` 을 새 탭으로 — 권한 없는 계정에게 Google 이 보이는 공식 「액세스 요청」 화면에서 요청을 보내면 Google 이 시트 주인에게 메일로 알린다. 대시보드는 권한을 주거나 공유를 바꾸지 않고 시트에 쓰지 않는다(읽기 권한이 없으면 「받은 사건」에도 쓸 수 없다). 1분 읽기는 그대로 돌아 주인이 공유하면 저절로 보드로 돌아온다. 설계: `openspec/changes/dashboard-sheet-access-request/design.md`.
- 읽는 것: 「변경」 · 「문서」 · 「정보」 · 「받은 사건」. 자세히 보기에서 문서를 마크다운으로 그리고 Mermaid 그림을 그린다. 영상은 썸네일.
- (v1.3) 「새 요청」(머리의 단추 → 서랍): 저장소(「정보」 등록 저장소, 없으면 「변경」에 보이는 저장소) · 요청 글 · 「스펙 · 설계를 먼저 검토하고 구현」 체크(기본 끔) · 첨부(서랍이 열려 있는 동안 어디에 끌어다 놓기 · 파일 고르기 · 링크 붙여 넣기). 보내기 = 「받은 사건」에 propose 한 줄(A~E). 시트 쓰기 권한은 누를 때 묻는다(기존 단추와 같음, 「소유자만」).
  - 파일은 보내는 사람의 구글 드라이브에 올린다: 범위 `drive.file`(이 앱이 만든 파일만)을 누를 때 함께 묻고(쓰기 권한과 한 번의 동의), 내 드라이브의 「change 보드 첨부」 폴더(없으면 만듦)에 이어 올리기(resumable)로 올린 뒤 파일마다 `{type: domain, role: reader, domain: <회사 도메인>, allowFileDiscovery: false}` 권한을 준다(회사 계정이면 주소로 열 수 있고 찾기에는 안 나옴). 첨부 줄의 주소는 `https://drive.google.com/file/d/<ID>/view`. 드라이브가 막히면(API 꺼짐 · 허락 안 함 · 팝업 막힘) 까닭을 그대로 보이고, 파일 없이(링크를 붙여) 보낼 수 있다 — 글 보내기는 막지 않는다.
- (v1.4) 「새 요청」 서랍 보충:
  - 저장소: 맨 위 「알아서 정하기 — 작업자가 내용을 보고 정해요」가 기본(key `auto`), 등록 저장소는 그대로 고를 수 있다. 보낸 뒤에는 다시 「알아서 정하기」로.
  - 음성: 「녹음」 → 「멈추기」 → 들어 보기(`<audio>`) · 「다시 녹음」(새 녹음을 멈출 때까지 앞 녹음을 둠) · 「지우기」, 지난 시간 표시. `getUserMedia({audio})` 와 `MediaRecorder` — 형식은 `audio/webm;codecs=opus` 먼저, 안 되면 `audio/mp4`(Safari · iOS, 파일은 `.m4a`), 그다음 `audio/webm` · `audio/ogg`. 파일 이름 `음성 요청 YYYY-MM-DD HH-MM.<webm|m4a|ogg>`(녹음을 시작한 때). 길이는 10분까지 — 9분부터 남은 시간을 알리고 10분에 스스로 멈춘다. 마이크 권한을 막았으면(NotAllowedError) · 마이크가 없으면(NotFoundError) · 다른 앱이 쓰면(NotReadableError) · 브라우저가 녹음을 못 하면 까닭과 할 일을 그대로 보인다. 녹음 중에 서랍을 닫으면 멈추고 녹음은 둔다. 보내지 않은 녹음이 있으면 창을 닫을 때 묻는다.
  - 보내기: 글 · 음성 · 파일 · 링크 가운데 하나만 있어도 열린다 — 넷 다 비었거나 녹음 중이면 닫힌다(까닭을 보임). 음성은 파일 첨부와 같은 길로 드라이브에 올린다(`drive.file` · 「change 보드 첨부」 · 회사 읽기 · 찾기 안 됨). 음성을 못 올리면 까닭을 그대로 보이고(「드라이브에 올리지 못했어요 — …」) 녹음을 그대로 둔다 — 다시 보내면 다시 올린다. 음성 · 파일을 빼고 보낼 수 있는 단추는 남는 것(글 · 링크 · 올라간 파일)이 있을 때만 — 올리지 못한 음성만 있는 요청은 보내지 않는다.
- (v1.40) 새 요청 카드: 위 「새 요청 카드」 규칙으로 보드 · 목록의 「접수」(버린 것은 「버림」) 열에 change 카드와 함께 보이고 열 개수 · 목록 칩에 센다(위쪽 「열린 change」 셈에는 넣지 않음). 카드에는 저장소(`auto` 는 「저장소 미정」) · 요청 글 · 상태 · 보낸 사람 · 때 · 음성 길이 · 첨부 수, 자세히에는 요청 글 전체와 첨부 · 음성의 드라이브 링크(페이지 안에서 재생하지 않음). 단추는 「버리기」 하나(PO · 확인 창 · 까닭은 선택) — Accept · 피드백 · 승인 · 보류 · 질문하기는 없다. 시트 약속 판이 1.40 미만이면 「버리기」를 숨긴다. 유형 · 영향 수준으로 거르는 동안은 요청 카드를 숨긴다(change 가 되어야 정해짐). 접수를 기다리는 동안과 버리는 동안 「처리 중 테두리」가 흐른다.
- (v1.3) 역할: 「역할」 탭을 값 그대로(`UNFORMATTED_VALUE`) 읽어 로그인한 사람의 역할을 안다(탭이 비었거나 못 읽으면 시트에 쓸 수 있는 사람 = 모든 역할, owners.json 검사와 같은 뜻). 카드 · 자세히 보기에 문서 승인 표시(`proposal ✓ PO · spec ○ 비즈니스 · design ○ 아키텍트` — 승인은 누가 · 언제, 받은 사건에서 처리 중인 approve 는 「처리 중」). 문서마다 「승인」 단추는 그 문서의 역할이 있는 사람에게만(확인 창 뒤 approve 한 줄). Accept · 보류 · 버림은 po 에게만 — 아니면 단추를 닫고 「PO 만」 까닭을 보인다. (v1.3 보충) Accept 단추는 「검수 대기」에서만 열린다 — 다른 단계면 닫고 짧은 까닭(예 「아직 작업 중이에요 — 작업자가 검수 요청을 하면 …」 · 「계획 검토 중이에요 — 문서는 위 「문서 승인」에서 …」). 문서마다 「승인」은 단계와 상관없이(종료 · 버림 빼고) 그 문서가 있으면 열려 있다 — 이른 단계에서 「proposal 을 받아들임」은 Accept 가 아니라 proposal 승인. 「새 요청」 · 피드백은 역할이 있는 누구나. 계획 검토가 아닌 검수 대기 카드에 빠진 승인은 「spec · design 승인 전」처럼(막지 않음).
- (v1.41) 검수 대기 카드의 Accept · 반려: 「검수 대기」 · 「판단 보류」 열의 카드 아래 줄(종료 카드의 홍보 줄과 같은 자리)에 「Accept」 · 「반려」. 눌러도 자세히는 열리지 않는다. Accept 는 자세히의 Accept 와 같은 닫힘 조건 · 까닭 · 확인 창을 거친다. 반려는 글이 필수인 창 → feedback 한 줄이고, 쓰던 글은 자세히의 글 칸과 한 벌이라 취소하거나 보내지 못해도 남는다. PO 가 아니면 「반려」만, 역할이나 쓰기 권한이 없으면 줄이 없다. 보낸 Accept · 반려를 처리하는 동안은 줄을 거둔다. 자세히의 단추 이름도 검수 대기에서는 「반려」, 다른 단계에서는 「피드백 보내기」.
  - 자세히의 「보류」를 누르면 카드가 곧바로 「판단 보류」 열로 가고, 「보류 풀기」를 누르면 「검수 대기」로 돌아온다. 다른 단계에서 보류한 카드는 제 열에 「보류」 표시로 남는다. 요약 칸 · 목록 칩의 「검수 대기」 셈에서 판단 보류는 뺀다.
  - 시트 약속 판이 1.41 미만이면(옛 수집기) 판단 보류 카드의 Accept 를 닫고 「보류 중이에요 — 먼저 보류를 풀어 주세요」를 보인다. 열 · 반려 · 보류 풀기는 그대로다.
- (v1.5) 문서 검토 · 거절(위 「문서 검토 · 거절」):
  - 보드 열은 (v1.41) 열한 개(흐름 순서 접수 → proposal 검토 → spec 검토 → design 검토 → 구현 중 → 검수 대기 → 판단 보류 → 병합 실패 → 스펙 반영 대기 → 종료 → 버림). 넓은 화면에서도 다 들어가지 않으면 보드만 가로로 스크롤한다(빈 열은 좁게, 끝난 열은 조금 좁게). 휴대폰에서는 각 열을 화면 폭으로 표시하고 가로로 스크롤한다. 페이지 자체는 옆으로 넘치지 않는다.
  - (2026-12-10) 보드 모양 「가로 · 세로」(보드 보기에서만 — 「보드 · 목록」 옆): 세로는 같은 열을 한 줄씩 위에서 아래로(줄 머리 이름 · 건수 · 설명, 빈 단계는 「없음」 한 줄). 고른 값은 이 기기(localStorage `change-board-layout`)에 남고, 세로면 주소에 `?layout=rows`(주소가 기억보다 먼저). 시트 · 수집기와 상관없는 화면 설정이다.
  - 요약 칸: 「열린 change」(종료 · 버림 뺀 수 — 아래 줄 「구현 중 N · 종료 N · 버림 N」) · **「승인 기다림」**(접수 + 세 검토 단계, (v1.36) 앞선 설계 조사만 기다리는 것은 빼고 — 아래 줄 「접수 N · proposal N · spec N · design N · 조사 중 N」, 누르면 그 단계들의 목록) · 「검수 대기」((v1.41) 판단 보류는 빼고 아래 줄에 「판단 보류 N 따로」) · 「병합 실패」 · 「미커밋 있음」 · 「오늘 바뀐 것」.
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

- (2026-12-28) 처리 중 테두리: 아래 때에 그 카드(칸반 · 목록 · 자세히 · 승인 요청 · 질문 · 조사) 테두리에 점선이 흐른다. 원천은 화면의 보내는 중과 「받은 사건」 · 「사건 진행」뿐(새 칸 · 저장 없음). 승인 요청 · 질문에 보낸 것은 이어진 change 카드에도.
  - 흐름: 보내는 중 · 처리 결과가 빈 사건(보낸 지 15분까지) · accept 가 `진행 중 — …`.
  - 멈춤: 처리 결과가 옴(끝 · 실패 · 거절) · 전송 실패 · `진행 중 — 검수 끝 · 충돌 — …` / `진행 중 — 검수 끝 · CI 실패 — …`(사람이 풀 기다림 — 이 머리글은 고정) · 마지막 수집이 15분 넘게 지남. 진행의 상한(CI 60분 등)은 수집기가 정한다.
  - 움직임 줄이기 설정이면 움직이지 않는 점선. 화면 낭독기에는 「보내는 중 · 접수를 기다리는 중 · 처리하는 중」.
- (v1.13) 통계 보기(위 「사람 · 유형 · 재작업 · 영상 통계」 — 「정보」 약속 판 1.13 이상이고 「통계」 탭이 있을 때만):
  - 보기 고르기 「보드 · 목록 · 통계」(주소 `?view=stats` · 이 브라우저에 기억). 거르기: 기간(전체 · 이번 달 · 최근 4주 — 만든 때 기준, 통계 보기에서만) · 요청자 · 유형(보드 · 목록에도 걸림) · 저장소 · 찾기. 「필터 풀기」가 모두 푼다.
  - 「유형별」: 유형별 건수(재작업 없음 파랑 · 있음 주황) · 유형별 재작업률(재작업 1번 이상 ÷ 결과가 나온 change, 높은 순) — 막대를 누르면 그 유형만(다시 누르면 풀림).
  - 「재작업」: 재작업이 많은 change(회수 · 제목 · key · 요청자 · 갈래별 수 · 지금 단계 — 보드에 있으면 누르면 자세히 보기) · 주별 재작업률(결과가 처음 나온 주 — 월~일, 넓은 화면 8주 · 좁은 화면 5주).
  - 「사람」: 요청자별 change(재작업 나눔 — 누르면 그 요청자만) · 역할별 검수 · 승인(사람 · 역할마다 손댄 change 수, 많은 일 두 가지) · 피드백 · 이슈를 낸 사람.
  - 「영상」: 유형별 표(change · 영상 있음 · 없음 · 이전 판 · 못 만듦 · 마케팅 함 · 제작 파일 지움 · 모름, 끝에 모두)와 제작 파일 규칙 한 줄.
  - 「검수자 평가」: 읽는 법 · 예 · 표(역할마다 한 줄, 점수 막대 · 「알 수 없음」 흐리게) — 거르기와 상관없음. 휴대폰에서는 표만 카드 안에서 옆으로 민다.
  - 끝에 「읽는 법」(재작업 세 갈래 · 재작업률 · 이슈 · 유형 정하는 차례 · 영상 규칙).
  - 카드 · 목록 카드에 유형 배지 · 재작업 배지 `↺ N`, 자세히 보기에 유형(어디서 정했는지) · 요청자 · 재작업 회차(때 · 갈래 · 누가).
  - 약속 판이 1.13 보다 낮은 시트(옛 수집기)나 「통계」 탭이 없는 시트에서는 모두 숨기고 `?view=stats` 는 보드로 연다.
  - (v1.21) 맨 위 「처리 현황」 카드(위 「처리 현황」 — 「처리 현황」 탭이 있을 때만): 오늘 · 이번 주 한 줄씩(구현 끝 · 재검수 · 검수 · 버림 · 홍보 게시 · 홍보 안 함), 일별(최근 14일) · 주별(최근 8주) 막대(구현 끝 파랑 · 검수 주황 한 쌍 — 마지막 칸 끝에만 숫자, 「일부」 · 「기록 없음」 기간은 회색 바탕, 가리키거나 칸에 초점이 오면 그 기간의 여섯 숫자, 누르면 그 기간의 모든 처리 목록), 일별 표 · 주별 표(최근이 위 — 처리 여섯 칸 · 검수된 것의 유형 칸(유형 없음은 있을 때만) · 합계, 기록 배지 「일부」 · 「기록 없음」 · 「재검수 모름」 · 「재검수 일부」, 재검수 모름은 「—」). 숫자를 누르면 표 바로 아래에 그 기간 · 그 칸의 change 목록(시각 · 칸 · key(보드에 있으면 누르면 자세히 보기) · 제목 · 유형) — 다시 누르거나 ×로 닫음. 저장소 · 유형 · 요청자 거르기를 따르고(사건 줄로 다시 셈) 기간 · 찾기는 따르지 않는다. 휴대폰에서는 표만 카드 안에서 옆으로 밀고 기간 칸은 남는다. 끝에 세는 법 · 기록 한 단락.

- (v1.15) 같은 이슈(위 「같은 이슈」 — 「정보」 약속 판 1.15 이상이고 「통계」 탭이 있을 때만):
  - 통계 「재작업」 아래 「같은 이슈 묶음」: 머리에 「같은 이슈 재요청 N건 · 묶음 M개」. 뿌리마다 접힌 줄 하나 — 「N번 다시」 · 뿌리 제목 · key · 갈래별 수(같은 문제 다시 → 같은 요청 다시 → 후속 change) · 묶음 재작업 · 첫 까닭 · 「난제」 배지(풍선 도움말에 까닭) · 「조사 N건(최근: R-…)」. 누르면 펼친다: 뿌리 · 뒤에 온 change(만든 때 순 — 갈래 · key(보드에 있으면 누르면 자세히 보기) · 제목 · 단계 · 만든 때 · 거쳐 · 재작업 수 · 까닭) · 난제 설명 · 그 묶음의 조사 항목(누르면 「조사」 칸의 그 카드). 뿌리나 뒤에 온 change 가 거르기(기간 · 요청자 · 유형 · 저장소 · 찾기)에 들면 보인다. 순서는 뒤에 온 change 많은 것 → 묶음 재작업 많은 것.
  - 재작업률(요약 칸 · 유형별 · 주별)은 뿌리 기준 — 뒤에 온 change 는 분모에서 빼고, 이슈의 결과가 나온 때는 묶음에서 가장 이른 처음 결과. 요약 칸은 「결과가 나온 이슈 N」 · 「재작업률 X% (N개 중 K)」 · 「같은 이슈 재요청 N건」. 「재작업이 많은 change」는 뒤에 온 change 를 따로 세우지 않고 뿌리에 모은 수(묶음 재작업)로, 줄 끝에 「같은 이슈 N」.
  - 자세히 보기: 뒤에 온 change 는 「같은 이슈」 줄에 「이 change 는 <뿌리 key> 와 같은 이슈 — <같은 문제 다시|같은 요청 다시|후속 change>: <까닭>[ (거쳐 <key>)]」와 「묶음 보기」(통계에서 그 묶음을 펼침). 뿌리는 「같은 이슈로 다시 온 요청 N — 묶음 재작업 M회」 · 「난제」 · 뒤에 온 change key들 · 「묶음 보기」. 관련만 있으면 「관련 change」 줄에 「<key> 와 같은 영역의 새 요구(재작업 아님) — <까닭>」. 재작업 회차 줄은 갈래 · 거쳐 · 「→ 뿌리」(흐리게 — 세지 않음) · 까닭까지.
  - 「조사」 카드: 「같은 이슈」 칸이 있으면 「같은 이슈 난제 묶음 <뿌리> — 채택하면 그 change 도 이 묶음에 들어가요」, 뿌리 단추를 누르면 통계 「같은 이슈 묶음」에서 그 묶음을 펼친다.
  - 「읽는 법」: 재작업률(뿌리 기준과 그 까닭) · 같은 이슈(두 갈래 · 사슬과 「→ 뿌리」 · 관련은 세지 않음) · 난제(세 조건 · 새벽 5시 Deep Research).
  - 약속 판이 1.15 보다 낮은 시트에서는 묶음 · 자세히 보기 「같은 이슈」 · 조사 카드 묶음 단추를 숨기고 재작업률은 예전대로(change 마다) 센다.

- (v1.16) 아키텍처 점검 — 위 「아키텍처 점검」의 「대시보드」 항목(「조사」 칸 「아키텍처」 칩 · 심각도 배지 · 위반 줄 · 「채택 · 개선」 · 통계 「아키텍처 경고 N(높음 n)」).

- (v1.20) 「요청」 칸(위 「요청 장부」 — 「정보」 약속 판 1.20 이상이고 「요청」 탭이 있을 때만):
  - 칸 고르기 「변경 · 요청 · 질문 · 단순 작업 · 승인 요청 · 조사」(`?space=requests`). 칸 머리 수 = 아직 change 를 만들지 않은 접수 중 요청 수(없으면 숫자 없음). 「요청」 탭은 1분 읽기(`read()`)에 함께 읽는다(20초 읽기에는 넣지 않음).
  - 머리: 「요청 N」 · 「대시보드 「새 요청」 · 채팅 · 음성으로 맡긴 요청과 그 요청으로 만든 change — 작업자가 change 를 만들면 저절로 남아요(시트 「요청」 탭)」. 받은 곳 칩: 전체 · 대시보드 · 채팅 · 음성 · 조사 · 그 밖(있는 것만, 같은 것을 다시 누르면 풀림).
  - 카드(수집기 줄 순서 그대로 — 받은 때 늦은 것부터, 60개씩 「더 보기」): 받은 곳 배지(대시보드 파랑 · 채팅 보라 · 음성 주황 · 조사 노랑 · 그 밖은 받은 곳 글) · 접수 번호(V- · R-) · 요청 번호(C- · D- · E-) · 받은 때(N분 전 — 풍선 도움말에 시각) · 요청자 · 요청 글(280자 넘으면 접고 「전체 보기」 · 「접기」) · 만든 change(key 마다 단계 — 보드에 있으면 누르면 자세히 보기, 없으면 「보드에 없음」) 또는 결과(「접수 — change 만드는 중」 · 「질문 · 단순 작업」 + 그 질문으로 가는 단추 · 「만들지 않음」 + 결과 글).
  - 보내는 단추는 없다(새 요청은 머리의 「새 요청」). 미리 보기판은 스냅숏 `requests` 로 같은 칸을 보인다.
  - 약속 판이 1.20 보다 낮은 시트 · 「요청」 탭이 없는 시트에서는 칸을 숨기고 `?space=requests` 는 「변경」으로 연다.

### 자세히 보기의 탭(2026-12-30 — 첫 탭은 「결과」, 새 칸은 맞는 탭에 더한다)
PO 가 카드를 열었을 때 결과보다 가정 · 영향 수준 · 가치 점수가 먼저 보인 데서 나왔다. 기능마다 칸을 하나씩 위에 더한 결과였다. **그래서 카드를 탭으로 나누고, 모든 단계에서 「결과」를 먼저 연다. 탭 줄 위에는 아무것도 더하지 않는다.** 탭과 그 안의 칸은 `dashboard/app.js` 의 `TABS` 한 곳에만 있고 `dashboard/tools/detail-order.test.mjs` 가 지킨다. AI CTO 의 보드와 목록 보기의 펼친 카드도 같다. 시트의 열과 약속 판은 그대로다.

| 자리 | 그 안에(이 차례로) |
|---|---|
| 탭 줄 위 | 단계 · `BV 21` · 영향 수준 표시 한 줄, 그 아래 사람이 할 일 한 줄씩 |
| **결과**(늘 먼저 열림) | 결과물(고친 것 · 보고서의 결론이나 영상 · 사진 · 문서 · PR · 이전 버전) → 끝난 change 의 반영 결과 → 답할 것 → 지금 일을 멈추게 한 기다림 → Accept 하면 운영에 나가는 것 → 검수 · 피드백 → 마케팅 → 영상 만들기 |
| proposal | (승인할 차례면) 문서 승인 → 요청 → 앞선 설계와 이어진 작업 → 문서 |
| design | (승인할 차례면) 문서 승인 → 문서 |
| spec | (승인할 차례면) 문서 승인 → 가정 · 모르는 것 · 구현 전 확인 → 문서(여럿이면 고르는 줄) |
| 중간 결과 | 진행 사진 → 계획 · 방향 바꿈 → 지금 하는 일 · 시험 · 커밋 → 접힌 명령 기록 → 예상 시간 · 모델 |
| 연구 보고서 · tasks · record | 문서마다 탭 하나 |
| 더 보기 | 문서 승인(승인할 차례가 아닐 때) · 정한 것 · 다른 작업과의 관계 · 추가 연구 · 프롬프트 · 출처 · 정보 |

- **있는 것만**: 문서가 없으면 그 탭도 없다. spec 문서가 아직 없어도 가정이 있으면 spec 탭이 있다. 결과가 없으면 「아직 결과가 없어요」와 지금 하는 일 한 줄이다.
- **조사 결과**: 이 change 의 연구 보고서가 결과물이면 결론의 첫머리를 「결과」 탭에 글로 보이고 전체 보고서로 잇는다. 글은 시트 「문서」의 `research:` 행에서 읽는다. **보고서는 결론을 이 꼴로 적는다**: 첫 `## ` 앞에 `결론: …`(굵게 · 인용 · 목록이어도 됨)이나 `**결론**` 으로 시작하는 줄, 또는 `## 결론` 절(`## 0. 결론` 처럼 번호가 붙거나 뒤에 말이 이어져도 됨). 화면은 이 꼴만 결론으로 읽고, 없으면 보고서의 첫 글을 보인다.
- **머리의 작은 표시**: 비즈니스 가치는 숫자만, 영향 수준은 표시 하나만 보인다. 예상과 다르거나 코드와 다르면 표시 옆에 「!」가 붙는다. 누르면 바로 아래에 근거가 펴지고, 비슷한 지난 작업은 그 안에서 한 번 더 편다.
- **사람이 할 일**: 문서 승인 · 답할 것 N건 · 대기 중 · 막힘 · Accept 후 멈춤 · 병합 실패 · 검수할 차례(또는 판단 보류). 누르면 그 탭을 열고 그 자리로 간다. 탭 안에만 두지 않는다. 끝난 change 에는 없다.
- **여는 자리**: 카드를 열면 늘 「결과」다. 카드의 「답하기」는 답하는 칸에서, 「이 작업을 기다리는 것」은 「더 보기」의 그 칸에서, 보고서 단추는 보고서 탭에서, 가정 의견은 피드백 칸에서 열린다. AI CTO 가 칸을 짚으면 그 탭을 연다(`reveal`).
- **접는 칸**: 접힌 줄에 짧은 값이 있다(`FOLDS` 의 `brief`). 편 칸은 종류마다 그 브라우저에 남는다(`localStorage` `change-board-folds`, 편 것만). 저절로 편 문서 승인, 띠나 AI CTO 의 짚기로 편 칸, 고른 탭은 남기지 않는다.
- **1분 읽기**: 다시 그려도 고른 탭 · 편 칸 · 읽던 자리가 그대로이고, 글을 쓰는 중이면 다시 그리지 않는다(목록에서 펼친 카드는 다 쓴 뒤의 다음 읽기에).
- **새 칸을 더할 때**: `PARTS`(펴 둠)나 `FOLDS`(접음)에 적고 `TABS` 의 맞는 탭에 이름을 넣는다. 탭 줄 위나 「결과」의 앞쪽에 두려면 PO 가 정하고 이 표와 시험을 함께 고친다. 칸은 `<section class="d-part" data-part>`, 탭은 `[data-tab]` · `[data-panel]`, 제목은 `.sec-title[data-sec]` 이다(AI CTO 가 이 이름으로 짚는다).

## 영업 연결(v1.23 · 2026-12-20 — 영업 비서의 고객 이슈 ↔ change)
요청: PO 음성 V-1220-05 「영업 대시보드 통합작업에 대해서 "다" 안으로 구현시작」. 조사 `sales-dev-process-integration-proposal` 의 (다) 중간안 앞 세 단계 중 이 약속이 다루는 부분이다 — 영업 비서(`example-org/sales-assistant`)와 공장은 따로 두고, **ID · 「개발로 보내기」 줄 · 「연결」 탭**으로 잇는다. 각자 자기 장부만 쓰고(영업 시트는 영업 비서, 공장 시트는 수집기) 상대 쪽 거울을 읽는다. 시트를 합치지 않는다.

### ID
고객 `CU-0001` · 영업기회 `OP-0001` · 이슈 `IS-0001`(대문자 두 글자 + `-` + 숫자 4자리 이상). 영업 시트(원천)가 매긴다. 공장은 **꼴이 정확히 맞는지만** 본다(`textutil.CUSTOMER_ID_RE` · `OPPORTUNITY_ID_RE` · `ISSUE_ID_RE`) — 이름 글자로 묶지 않는다. **git(proposal · record) · 공장 시트 · inbox 에는 ID 만 있고 고객 이름 · 연락처 · 금액은 없다.**

### 역할 `sales`
- 「역할」 탭 F 열 체크. 할 수 있는 것은 **「영업 받은 사건」 탭의 `propose` · `feedback` 둘뿐**이다(`roles.SALES_KIND_ROLES`). 그 밖의 종류는 영업 탭에서 `거절: 영업 탭은 propose · feedback 만 받음`, 공장 「받은 사건」 탭에서는 `거절: 역할 없음(…)`(필요한 역할 글은 공장 안 역할만 — `po` · `po 또는 uiux 또는 architect` 등). 역할이 sales 하나뿐인 사람이 어떤 줄이든 보내면 member 검사는 지나고(역할이 있음) 종류 검사에서 걸린다.
- (v1.23) **영업 담당 · 에이전트는 「영업 받은 사건」 탭만 편집한다. 공장 「받은 사건」 탭 편집자는 공장 안 역할(po · uiux · architect)을 가진 사람과 주인뿐이다**(`domain_edit` 의 보호가 탭마다 다르다 — 「영업 받은 사건」 편집자 = 주인 + 「역할」 탭 모든 사람). 공장 「받은 사건」 탭에 쓴 sales 줄은 종류와 상관없이 `거절: 역할 없음(…)`(공장 안 역할만).
- (v1.47) 바꿈: 영업 탭의 `feedback` 은 피드백이 아니라 **의견**이 된다. 모든 change 에 받는 것은 그대로지만, 권한자가 승인하기 전에는 record.md · inbox · 단계가 바뀌지 않는다. `propose` 는 그대로다.
- (v1.23) **「영업 받은 사건」 탭은 영업 권한으로만 처리한다**: 종류는 propose · feedback 만 받고, 그 밖은 「누가」에 PO 를 써도 `거절: 영업 탭은 propose · feedback 만 받음`. 이 탭의 propose · feedback 은 PO 가 써도 `po` 거짓(proposal 승인을 건너뛰지 않음). 줄 지문은 탭 이름이 섞여 다른 탭의 같은 줄과 따로다. inbox 줄에는 `"tab": "영업"`.
- 영업 담당의 propose 는 `po` 거짓 — **proposal 승인이 필요하다**(v1.18 규칙 그대로, 새 규칙 없음). PO 가 대시보드에서 proposal 을 승인하면 구현이 시작된다.
- 영업 비서가 대신 쓰는 줄의 「누가」(B 칸)는 **질문한 영업 담당의 메일**이다(수집기가 그 메일의 역할을 검사). 에이전트 계정은 「역할」 탭에 sales 로 있어 「영업 받은 사건」을 덧붙일 수 있어야 한다(`domain_edit` 규칙). 「누가」 칸을 남의 계정으로 적을 수 있는 위험은 **이 탭 안에 가둔다** — 어느 계정을 적어도 propose · feedback 밖은 거절이라 accept · 승인으로 번지지 않는다(PO 결정 2026-12-20, 보기 (다)).
- 대시보드는 「영업 받은 사건」 탭을 읽지 않는다. 대시보드는 아직 sales 를 읽지 않는다(`!A2:E`) — sales 만 가진 사람은 대시보드 단추를 쓰지 않고 영업 비서로 보낸다.

### propose 의 `연결:` 묶음
propose 글(위 「새 요청」 꼴) 끝에 붙는 기계 꼴 묶음이다. 첨부 묶음 앞(영업 비서가 쓰는 자리)에도 뒤에도 올 수 있다.
```
review=none

<요청 글 — 고객 이름 · 연락처 없이>

연결:
- 고객=CU-0007 이슈=IS-0123 영업기회=OP-0031 유형=개발
```
- 묶음 머리 `연결:` 줄 앞은 빈 줄(또는 맨 앞), 뒤는 모두 `- ` 항목. 아니면 글의 일부. 항목은 `낱말=값` 공백으로 이은 것: `고객` · `이슈` · `영업기회`(ID 꼴이 맞는 것만 — 틀린 것은 버림) · `유형`(`개발` · `조사` · `데모`, 모르거나 없으면 `개발` — **사람이 단추로 고르는 값이고 수집기는 뜻을 읽지 않는다**). 고객 · 이슈 둘 다 유효하지 않으면 link 는 없고 묶음은 뗀다.
- 수집기: inbox propose 줄에 `link`(`{"customer","issue","opportunity","kind"}` — 있는 것만)와 `source` = `영업 · <「역할」 탭 이름>`(메일 주소 아님)을 더한다. `po` 는 역할 탭 그대로(영업 담당은 거짓).
- 오케스트레이터: `new-change.sh --event-fp <fp>` 가 inbox 줄의 link 로 proposal 에 연결 줄을 쓴다(`--link "고객=CU-… 영업기회=OP-… 이슈=IS-…"` 로 직접도 가능 — 공용 도구 패치 `tools/change-tools/new-change.sh.sales-link.patch`).
- 제안 · 데모 종류(`유형=데모`): 이 약속 판에서는 줄만 받고 개발 요청과 같이 change 가 된다. 리드 제안 · 데모를 따로 다루려면 그 작업 공간의 스킬로 잇는다.

### proposal 연결 줄 — 연결의 원천
`proposal.md` 「## 요청」 절에 한 줄(`textutil.LINK_PREFIX` · `link_line` · `parse_link`, new-change.sh 와 글자 그대로 같아야 한다 — test_newchange 가 견줌):
```
- 고객: CU-0007 · 영업기회: OP-0031 · 이슈: IS-0123
```
영업기회는 없을 수 있다. 고객 · 이슈 둘 중 하나는 있어야 하고, 고객이 없고 이슈만 있으면 `- 고객: - · 이슈: IS-…`. 시트가 다 지워져도 이 줄에서 「연결」 탭이 다시 만들어진다. 스냅숏 change 에 `link`(`{"customer","opportunity","issue"}` 또는 null)가 실린다.

### 탭 「연결」(수집기만 씀 · 보호)
머리글(칸 순서 고정, 영업 폴러는 머리글 이름으로 읽음): `이슈 ID · 고객 ID · 영업기회 ID · key · 제목 · 단계 · 상태 · 반영 시각 · 영상 · 바뀐 때`. 연결 줄이 있는 change 마다 한 줄(한 이슈가 여러 change 면 줄 여럿 — 바뀐 때 늦은 것부터).
- 상태: 단계 `종료` → `반영됨`(Accept → 병합 · archive · 운영 반영 끝) · 단계 `버림` → `버림` · 그 밖 → `진행 중`. 반영 시각 = `반영됨`일 때 archive 된 때(없으면 바뀐 때), 아니면 빈칸.
- 제목은 수집기가 가린 change 제목(이름 없음). 영상 = 영상 ID 들(줄바꿈).
- 스냅숏 `links`: 같은 줄들의 JSON(`issue` · `customer` · `opportunity` · `key` · `title` · `stage` · `state` · `doneAt` · `videos` · `updatedAt`).
- 공장 시트는 수집기만 쓴다 — 영업 비서는 「영업 받은 사건」에 propose 한 줄을 덧붙이는 것 말고는 **읽기만** 한다.

### 반영 알림(영업 쪽 — sales-assistant `tools/link.py sync`)
영업 폴러가 몇 분마다 「연결」 탭을 읽는다. 같은 (이슈 ID · key)는 한 번만, 영업 「질문」 탭의 `[반영] IS-… · <key>` 줄로 가린다.
- 진행 중이면 이슈의 「change」 · 「개발 상태」(개발 요청됨 → 개발 중)만 맞춘다.
- `반영됨`이면 영업 시트에 `[반영] IS-0123 · notes/fix-x · 2026-12-20 13:05 · <제목>` 줄(질문자 「공장 연결」, 상태 완료, 답변 = **고객 안내 초안**), 「지원이력」 한 줄, 이슈 상태 「반영됨」 · 개발 상태 「반영됨」. **초안까지만 — 고객에게 보내는 것은 사람이다**(영업 키트의 「밖으로 나가는 일은 초안까지」).
- 약속 판이 1.23 보다 낮아 「연결」 탭 머리글이 약속과 다르면 영업 폴러는 멈춘다(오류 로그 · 다음 회차에 다시).
- 요청이 받아지지 않았을 때: 영업 폴러는 「영업 받은 사건」에서 자기 propose 줄(`연결:` 묶음의 `이슈=IS-…` 낱말)의 처리 결과(G)가 `거절` · `실패` · `모르는` 으로 시작하면 이슈 개발 상태를 「요청 실패」로 고치고 `[개발 요청 실패] IS-… · <결과>` 줄을 한 번 쓴다. 「요청 실패」는 다시 보낼 수 있다.
- 버림: 「연결」 탭 줄의 상태가 `버림`이면(proposal 거절 · change 버림) 폴러는 이슈 개발 상태를 「버려짐」으로 고치고 `[개발 안 함] IS-… · <key>` 줄을 (이슈 · key)마다 한 번 쓴다. 이슈는 닫지 않으며 다시 보낼 수 있다.
- (PO 결정 2026-12-20) 영업 탭의 feedback 은 연결 줄이 없는 change 를 포함해 모든 change 에 받는다. 「누가」는 「역할」 탭에 sales 를 포함한 아무 역할로 있어야 하고(영업 담당 메일 · 에이전트 계정 모두 등록), 없으면 `거절: 역할 없음(「역할」 탭에 sales 등을 등록해야 함)`.
