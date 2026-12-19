---
name: merge-on-review
description: 끝난 일은 병합하지 않고 「검수 대기」에 세운다 — PR(초안 해제) 또는 review-request.sh. 사람이 대시보드에서 Accept 하면 수집기가 archive · 병합, 「버림」이면 PR 만 닫고 작업 트리는 남긴다. 채팅에서 「병합해」라고 하면 그때 직접
metadata:
  type: feedback
---
구현 · 시험 · 기록을 마쳐도 병합하지 않는다. 「검수 대기」에 올리는 데까지가 Claude 의 일이고, 병합 여부는 사람이 결과(데모 · 문서)를 보고 고른다.

**사람이 정한 규칙:** 「이러한 병합전 상태도 하나의 상태로 시트화 하고 검수시에 그냥 검수하면 병합이 벌어져야 하고, 검수시에 "drop?? …" - 이 작업 병합하지 않고 버림 - 이면 병합하지 않고 위치만 남겨둠 (worktree 정리 필요한 상태가 됨)」

**Why:** 시험이 통과하면 바로 병합(= 배포)하던 방식에서는 사람이 결과를 보고 고를 틈이 없었다. 사람은 고른 것만 운영에 내고 싶어 한다.

**How to apply:**
- PR 저장소: 일하는 동안 PR 은 초안, 끝나면 `gh pr ready`. 원격 없는 저장소 · 코드 없는 change: `bash .claude/tools/change/review-request.sh <change 폴더>` → record.md 에 「- 검수 요청 · <시각>」 → 커밋. 다음 회차(1분)에 보드가 「검수 대기」가 된다.
- review-request.sh 는 archive 를 임시 사본에서 미리 돌려 본다. 종료 코드 2 면 찍힌 「고칠 곳」(대개 스펙 델타 형식)을 고치고 다시 부른다.
- Accept 는 「검수 대기」에서만 받는다. Accept → 수집기가 archive 커밋 → (PR 이면 CI 뒤) 병합, 원격 없는 저장소는 로컬 main 에 `--no-ff`.
- 버림 → 수집기가 PR 을 닫고 가지 · 작업 트리는 남긴다. 정리는 `worktree-cleanup`.
- 사람이 **채팅에서** 「병합해」라고 하면 그 change 의 브랜치에서 `openspec archive <이름> -y` 커밋 → 병합. 권한 검사가 막으면 우회하지 않고 묻는다.
- 병합 전에 독립 검토 회차를 마친다([[review-rounds-before-merge]]). 충돌은 [[merge-after-conflict-fix]]. 운영 반영은 [[accept-means-deploy]].
