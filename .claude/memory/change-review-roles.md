---
name: change-review-roles
description: change 문서마다 검토 역할 — proposal=PO · spec=비즈니스(PO 또는 UI/UX) · design=아키텍트. 역할은 소프트웨어 공장 시트 「역할」 탭에 계정으로, 승인 · 거절은 사람이 대시보드에서만
metadata:
  type: project
---
문서마다 책임이 다르다. proposal(무엇을 왜)은 PO 가, spec(밖에서 보이는 동작)은 비즈니스 쪽(PO 또는 UI/UX 담당)이, design(구조 · ADR)은 아키텍트가 승인한다.
Accept · 보류 · 버림은 PO 만 누른다.

**사람이 정한 규칙:** 「proposal 은 po 가 검수하고, spec 은 po, uiux 담당자 즉 비즈니스 그룹이 검증하고, design 은 아키텍트 그룹이 검증하는 역할이다. 역할 데이터베이스는 시트에 이메일 주소로 등록한다. 기본 (사용자 계정) 는 모든 역할에 등록된다.」

**Why:** 요청 → 계획 → 구현으로 가는 문서마다 확인할 눈이 다르다. 한 사람이 다 보면 놓치는 것이 생긴다.

**How to apply:**
- 역할 원장은 소프트웨어 공장 시트 「역할」 탭이다. 설치할 때 `owners.json` 의 계정이 세 역할 모두로 한 번 채워지고, 그 뒤로는 사람이 탭에서 고친다(스킬 `software-factory` 6).
- 「계획 검토」로 만든 change 는 proposal → spec → design 차례로 세 승인이 다 모여야(감시 줄 `plan-approved`) 구현을 시작한다. 체크하지 않은 change 는 승인 표시를 보여 주기만 하고 막지 않는다.
- 승인 · 거절 줄은 내가 쓰지 않는다. record.md 「## 승인」 절은 수집기가 대시보드 사건을 받아 쓴다.
- 거절(spec · design)이 오면 까닭대로 그 문서를 고치고 다시 승인을 기다린다. proposal 거절은 버림이다.
- 저장소 · 기록 · 영상에는 메일 주소를 쓰지 않는다(이름이나 계정 앞부분). 관련 [[change-first-requests]] [[merge-on-review]]
