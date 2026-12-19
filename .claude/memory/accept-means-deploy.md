---
name: accept-means-deploy
description: 운영 반영을 켠 작업 공간에서는 대시보드 Accept 가 곧 운영 반영 승인이다 — change 폴더 deploy.json 에 적은 운영 SQL · 사이트 · 배포 PR 을 수집기가 한다. 꺼져 있으면(처음 설치) Accept 는 병합까지만, 운영 반영은 채팅으로 묻는다
metadata:
  type: feedback
---
Accept 는 「이 결과를 운영에 낸다」는 뜻이다. 그래서 Accept 뒤 반영 일(PR 병합, 그 change 의 운영 SQL, 사이트 올리기, 배포 매니페스트 PR)은 사람의 Accept 를 받아 도는 **수집기**가 맡는다. Claude 가 스스로 권한을 넓히는 것이 아니다.

**사람이 정한 규칙:** 「수집기에서 검토 승인이 되면 바로 반영이 되어야함」

**Why:** Accept 를 받고도 운영 SQL · 사이트 · 대시보드가 채팅 승인을 기다리느라 반나절씩 늦게 들어간 일이 있었다. Claude 의 병합 명령은 권한 검사에 막히기도 했다.

**How to apply:**
- 운영 반영은 선택이다. 이 맥의 설정 `<설정 폴더>/deploy.json` 이 있으면 켜짐(doctor 「운영 반영」 줄), 없으면 꺼짐. 켜는 법은 `software-factory` 12, 약속은 `change-board/docs/CONTRACT.md` 「운영 반영」.
- **켜짐**: 운영에 나갈 것이 있는 change 는 검수 요청 전에 change 폴더에 `deploy.json`(prod_sql · homepage 가지 · k8s_prs · deploy_check)을 쓴다. `review-request.sh` 가 먼저 점검한다. Accept 를 받으면 수집기가 운영 SQL(병합 전) → 병합 → k8s PR · 사이트 · 배포 확인(병합 뒤) 순서로 진행한다. 병합 전에 멈추면 고친 뒤 다시 Accept(적용한 SQL 은 건너뜀), 「· 코드는 병합됨 <sha>」로 멈추면 남은 것을 채팅 승인으로 마무리한다.
- **꺼짐**: deploy.json 을 쓰지 않는다(쓰면 Accept 가 「실패: 반영 준비 — 설정 없음」으로 멈춘다). 운영 SQL · 사이트 push · 운영 배포는 Accept 와 별개로 채팅에서 한 줄로 묻는다([[human-approval-gates]]). Accept 만으로 Claude 가 직접 실행하지 않는다.
- 어느 쪽이든 검수 요청 전에 그 change 가 운영에서 무엇을 바꾸는지(SQL 파일 · 사이트 가지 · 배포 PR)를 record.md 에 적는다 — 검수자가 Accept 전에 본다.
- Accept 없이 Claude 가 직접 운영 SQL · 사이트 push 를 할 때(change 없이 고친 것)는 켜져 있어도 채팅에서 한 줄로 묻는다.
- 문서 승인(proposal · spec · design)은 사람이 대시보드에서 한다. 관련 [[merge-on-review]] [[change-first-requests]]
