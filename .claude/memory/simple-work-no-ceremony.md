---
name: simple-work-no-ceremony
description: 단순 작업(소프트웨어 공장 · 대시보드 · 수집기 · 내 도구 · 스킬 스크립트 · 작업 트리와 디스크 정리)은 change · 작업 트리 · 영상 없이 그 자리에서 고치고 시험 · 커밋 · 짧은 보고. 가르는 질문은 「고객 화면이나 운영 데이터가 바뀌나?」
metadata:
  type: feedback
---
고객이 보는 화면이나 운영 데이터가 바뀌지 않는 내부 일은 절차 없이 바로 한다.

**사람이 정한 규칙:** 「그런 단순작업은 워크트리와 영상 안만들어도 돼. 대시보드 등의 수정사항을 오픈스펙까지 만들필요없어」

**Why:** 내부 도구에 change · 작업 트리 · 설명 영상까지 붙이면 일보다 절차가 무겁다.

**How to apply:**
- **대상**: 소프트웨어 공장(collector · dashboard · CONTRACT), `.claude/tools/*` 와 스킬 스크립트, 작업 트리 · 디스크 정리, 대시보드 다시 빌드.
- **하는 법**: new-change.sh 를 쓰지 않는다. 그 체크아웃에서 바로 고치고, 시험을 돌리고, 커밋한 뒤 채팅에 짧게 보고한다. 영상 · 튜토리얼 · 결정 기록은 만들지 않는다.
- **이미 change 로 시작했으면**: 코드 · 시험만 마치고 합친다. 합칠 때 change 를 archive 해서 보드에 「구현 중」으로 남지 않게 한다.
- **여전히 change 인 것**: 고객이 보는 제품 기능([[change-first-requests]] · [[explain-demo-videos-always]]), 운영 반영(운영 SQL · 사이트 · 배포 — [[human-approval-gates]]).
- 헷갈리면 「고객 화면이나 운영 데이터가 바뀌나?」. 바뀌면 change 다.
