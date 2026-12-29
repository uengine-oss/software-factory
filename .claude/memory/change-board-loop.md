---
name: change-board-loop
description: 회차(세션)를 시작하면 소프트웨어 공장 감시(watch.sh)를 띄우고 수집기가 도는지 본다 — 감시 줄(propose · plan-approved · reject · feedback · accept …)이 오면 스킬 change-board 5절대로 처리. 사람이 대시보드에서 누른 일은 수집기를 거쳐서만 받는다
metadata:
  type: feedback
---
소프트웨어 공장은 「수집기(1분마다) → 대시보드」다. 대시보드는 이 컴퓨터의 것(`dashboard.py open`)과, 구글 시트를 연결했을 때의 배포판이 있다. 사람이 대시보드에서 누른 일(새 요청 · 문서 승인 · 거절 · Accept · 피드백 · 보류 · 버림)은
시트 「받은 사건」 한 줄이 되고, 수집기가 처리한 뒤 상태 폴더의 `inbox.jsonl` 에 한 줄을 남긴다. 오케스트레이터(채팅 세션)는 감시로 그 줄을 받는다.

**사람이 정한 규칙:** 요청과 진행은 채팅 밖(시트 · 휴대폰)에서도 한곳에서 보이게 한다 — 처음 말은 「칸반보드처럼 구성하여 … 작업마다 훅에 의해 동작하도록」이었고, 지금은 change 폴더를 모아 비추는 보드가 그 자리다.

**Why:** 사람은 채팅을 열어 두지 않고 대시보드에서 누른다. 감시가 없으면 「새 요청」 · 「plan-approved」가 다음 대화까지 묻힌다.

**How to apply:**
- 회차를 시작하면 `bash .claude/tools/change/watch.sh` 를 백그라운드로 띄운다(놓쳤을 가능성이 있으면 `--since 20`). headless(`claude -p`) 회차에서는 `watch.sh --once` 만 — 끝나지 않는 감시를 띄우면 회차가 끝나지 않는다. `python3 change-board/collector/schedule.py status` 로 스냅숏이 5분 이내의 것인지 확인한다 — 아니면 사람에게 알리고 스킬 `software-factory` 7.
- 감시 줄마다 할 일은 스킬 `change-board` 5절. 「change 수집기: …」 오류 줄은 원인을 보고, 내부 도구 문제면 바로 고친다([[simple-work-no-ceremony]]).
- 승인 · 거절 · Accept 는 사람만 한다. 시트 「받은 사건」에 줄을 쓰거나 record.md 「## 승인」을 쓰지 않는다([[change-review-roles]]).
- 시트 · 보드에 보이는 글(proposal · record)에는 메일 주소 · 전화번호 · 고객 이름을 쓰지 않는다. 관련 [[change-first-requests]] [[merge-on-review]] [[board-progress-updates]]
