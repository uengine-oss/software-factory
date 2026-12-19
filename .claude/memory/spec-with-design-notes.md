---
name: spec-with-design-notes
description: 스펙을 남길 때 해당 기능의 설계 노트(docs/<feature>/design.md 날짜 절)도 같은 PR로 git에 남긴다 — change 폴더의 문서는 보드가 바로 보여 주고, 폴더 밖 설계 노트는 record.md 에 경로를 적는다
metadata:
  type: feedback
---
PR마다 스펙(`openspec/specs/<capability>/spec.md`)과 함께 해당 기능의 설계 노트 `docs/<feature>/design.md`에 날짜 절을 덧붙인다(파일이 없으면 만든다). 날짜 절에는 무엇을 왜 바꿨는지(요청자의 말), 구성 요소와 흐름(모듈 · 데이터), 선택한 안과 제외한 안(결정 번호 D-MMDD-NN), 시험 ID를 적는다. 설계 규모가 크면 `openspec/changes/<이름>/design.md`에 쓴다.

**Why:** 요청자와 검수자는 대시보드에서 git 원문을 따라가며 무엇을 어떻게 만들었는지 확인하려 한다. 결정 기록만으로는 구조가 보이지 않는다. **사람이 정한 규칙:** 「오픈스펙에 스펙 남길때 아키텍처 plan 같은곳도 같이 남고 있나? 그것들도 깃 링크가 있어야」. 확인해 보니 설계 문서가 있는 기능은 일부뿐이었다.

**How to apply:**
- `feature-ship-studio` 칸 5와 `screen-review-ship` 칸 5에서 스펙과 같은 PR에 넣는다(견본은 `feature-ship-studio/references/design-and-adr.md`).
- 소프트웨어 공장 대시보드는 그 change 폴더의 proposal · 스펙 델타 · design · tasks · record 를 「문서」 탭에 그대로 보여 준다. change 폴더 밖의 설계 노트는 record.md 에 경로를 적어 두어 검토자가 찾아가게 한다.
- 아키텍처가 바뀐 PR이면 [[adr-at-implementation]]도 함께 쓴다. 관련 [[feature-ship-bundle]] [[change-first-requests]]
