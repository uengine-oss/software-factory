---
name: approval-asks-queue
description: 사람 승인이 필요한 일은 채팅 끝에 적어 두지 말고 승인 요청(ask.sh — 시트 「승인 요청」 탭 · 대시보드 알림)으로, 답만 하면 되는 질문 · 단순 작업은 질문 큐(qa.sh)로 올린다(소프트웨어 공장 v1.8)
metadata:
  type: feedback
---
승인이 필요한 일이 생기면 곧바로 `bash .claude/tools/change/ask.sh new --title … --kind … [--change <key>] --body-file …`(본문 네 줄: 무엇을 · 왜 · 영향 · 되돌리는 법)로 올리고, 채팅에도 번호(`A-MMDD-NN`)와 한 줄을 적는다. 질문 · 단순 작업은 change 를 만들지 않고 `qa.sh new` → `start` → `answer` 로 하나씩 닫는다.

**사람이 정한 규칙:** 「승인 요청 사항이 생기면 곧바로 시트의 특정 탭에 쌓고, 답했는지 표시하고, 대시보드에서 알림이 오게 해서 내가 확인하고 승인이나 의견을 줄 수 있게」 · 「접수할 때 잘 분류해서(질문 · 단순 작업 · change) 시트에도 그렇게 관리」.

**Why:** 채팅 끝에 「답을 기다리는 것 다섯 가지」로 적어 두면 휴대폰에서 놓치기 쉽고, 무엇에 답했는지도 남지 않는다. 사람은 대시보드에서 답한다([[merge-on-review]] 와 같은 결).

**How to apply:**
- 승인 요청 대상: 회사 사이트 push · 운영 SQL · PR 병합 · 비공개 저장소 만들기 · 지우기 · 공개 범위 · 사업 결정([[human-approval-gates]]). Accept 로 덮이는 일(운영 반영을 켠 작업 공간의 deploy.json 항목)은 올리지 않는다([[accept-means-deploy]]).
- 감시에 `answer` 가 오면: 승인이면 그 일을 한 뒤 `ask.sh done <번호> --result "<한 일 · 커밋 · 주소>"`(못 하면 `fail`), 거절 · 의견이면 따른다. 채팅으로 답이 오면 `ask.sh answer <번호> --decision … --by chat` 으로 같은 기록을 남긴다. 「모두 승인」 같은 묶음 답도 그대로 처리한다.
- `qa-followup` 은 `qa.sh new --kind 질문 --follow <번호>`, `qa-reclass` 는 change 를 만든 뒤 `qa.sh to-change`. 절차는 스킬 `change-board`.
