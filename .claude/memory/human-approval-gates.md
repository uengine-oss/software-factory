---
name: human-approval-gates
description: 사람이 승인해야 하는 일 — 운영 DB 변경·릴리스 태그·공개 범위·실제 메일 발송·결제·삭제·유료 생성. 권한 검사기가 막으면 우회하지 말고 한 줄로 묻는다
metadata:
  type: feedback
---
「끝까지 해」라는 지시가 있어도 다음 일은 사람이 승인한 뒤에만 한다: 운영 DB SQL 실행, 데스크톱 · 앱 릴리스 태그, 영상 · 페이지 공개 범위, 실제 메일 발송, 결제와 유료 생성, 되돌릴 수 없는 삭제, 키 교체와 git 기록 재작성. 그 밖의 일(구현 · 시험 · 스펙 · 영상 · 일부 공개 업로드)은 묻지 않고 끝까지 한다. 병합은 사람의 검수(대시보드 Accept 또는 채팅 「병합해」) 뒤다([[merge-on-review]]).

**Why:** 원래 회사는 「묻지 말고 끝까지」를 원했지만, 되돌릴 수 없거나 돈 · 외부 공개가 걸린 일은 따로 정해 두었다. 대시보드로 들어온 요청이어도 이 목록의 승인은 채팅에서 받는다. 대시보드의 문서 승인 · Accept 는 병합까지만 뜻한다. 예외는 운영 반영을 켠 작업 공간에서 그 change 의 deploy.json 에 적혀 Accept 전에 보인 운영 SQL · 사이트 · 배포 PR 이다 — Accept 가 그 승인이고 수집기가 한다([[accept-means-deploy]]).

**How to apply:**
- 운영 DB 변경은 SQL 파일로만 만들어 두고, 실행은 승인 뒤에 한다(`.claude/tools/run_prod_sql.py` — 운영 반영을 켰으면 Accept 를 받은 수집기가 부른다).
- 묻는 곳은 승인 요청 큐다(`ask.sh new` — 대시보드 「승인 요청」에 알림, [[approval-asks-queue]]). 채팅에도 번호와 한 줄을 적는다.
- 자동 권한 검사기가 막으면 우회하지 않는다. 무엇을 왜 하려는지 한 줄로 묻는다.
- 설계 질문(Q1…)과 공용 서비스에 영향을 주는 변경은 결정 대기로 올리고, 결정 전에는 병합하지 않는다([[decision-log-practice]]).
- 관련: [[paid-generation-confirm-first]] · [[video-upload-unlisted-silent]] · [[change-review-roles]]
