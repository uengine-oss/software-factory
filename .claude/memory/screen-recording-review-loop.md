---
name: screen-recording-review-loop
description: 화면 녹화 파일 경로만 넘어오면 묻지 않고 한 바퀴를 마친다 — 받아쓰기·지적 목록·수정·시험·스펙·결정 기록·튜토리얼·배포·결과 보고서, 스킬 screen-review-ship
metadata:
  type: feedback
---
화면 녹화(.mov/.mp4) 파일을 넘기는 것은 "말로 지적한 것을 고쳐서 끝까지 반영하고 보고해"라는 지시다. 중간 확인 질문 없이 `screen-review-ship` 스킬 절차대로 한 바퀴를 마친다.

**Why:** 원래 회사에서는 검토하는 사람이 화면을 녹화하며 말로 지적했고, 매번 같은 전체 과정을 기대했다 — 「녹화만 넘기기만 하면 바로 곧바로 개선」, 「의사결정 회의록에 남기는 것까지」. 중간 확인 질문은 원하지 않았다.

**How to apply:**
- 받아쓰기는 로컬 whisper(키 불필요)로 하고, 발언 시점의 화면 사진을 붙여 지적 목록(시각 · 화면 · 발언 · 해석 · 고칠 곳)을 만든다.
- 그다음은 [[feature-ship-bundle]] 의 칸 + [[decision-log-practice]] + [[explain-demo-videos-always]]를 따른다.
- 녹화 한 편은 change 하나다(지적이 여러 기능에 걸치면 기능마다). 녹화 파일은 `new-change.sh --attach` 로 change 이름의 드라이브 폴더에 올려 동료도 열어 볼 수 있게 한다([[change-first-requests]] [[upload-media-to-drive-by-issue]]). 스펙과 같은 PR에 설계 노트를 넣고, 아키텍처가 바뀌었으면 ADR도 쓴다([[spec-with-design-notes]] [[adr-at-implementation]]).
- 수정한 결함은 크기와 관계없이 스펙 시나리오 · 회귀 시험 · 카탈로그 절로 남기고([[small-fixes-spec-regression]]), 병합 전 검토는 지적 사항이 없을 때까지 반복한다([[review-rounds-before-merge]]).
- 끝은 「검수 대기」다 — 병합은 사람이 대시보드에서 Accept 하거나 채팅에서 「병합해」라고 할 때([[merge-on-review]]). 권한 검사기가 막으면 우회하지 않고 한 줄로 묻는다. 운영 DB 변경은 파일로만 만든다([[human-approval-gates]]).
- 이전 회차에서 막힌 일(보류 PR · 배포 · 영상 업로드)도 같은 바퀴에서 다시 시도하고 보고서에 적는다.
