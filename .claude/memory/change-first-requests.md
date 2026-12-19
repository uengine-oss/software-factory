---
name: change-first-requests
description: 채팅 요청 1건 = OpenSpec change 1건 — 해석한 proposal 을 먼저 쓰고 new-change.sh 로 change · 작업 트리 · 가지를 만든 뒤 위치를 알리고, 「계획 검토 후」라는 말이 없으면 곧바로 구현한다. 끝은 병합이 아니라 검수 요청
metadata:
  type: feedback
---
요청을 받으면(채팅이든 대시보드 「새 요청」이든) 요청 번호를 따로 만들지 않고 OpenSpec change 하나를 만든다. change 폴더(`openspec/changes/<이름>/`)가 곧 요청이다.

**사람이 정한 규칙:** 「내 요청 내용을 openspec 의 change 에 저장하고 생성된 해당 change 의 위치도 알려준다」 · 「spec 과 design 을 내가 검토한 후 진행하라.. 라는 말이 없다면 그냥 곧바로 구현」 · 「원문만 넣지 말고 의도를 해석해 맥락을 보강해서 proposal 에」.

**Why:** 요청 · 원장 · 시트 · 대시보드에 진실이 흩어지면 무엇이 최신인지 모른다. change 하나에 요청 원문 · 해석 · 스펙 델타 · 설계 · 한 일 기록이 모이고, Accept 뒤 archive 폴더째 기본 가지에 남는다.

**How to apply:**
- 먼저 해석 proposal 을 쓴다(`## 해석한 의도` · `## Why` · `## What Changes` · `## 범위 밖` · `## 확인할 것 · 위임 판단`). 원문 「## 요청」은 도구가 글자 그대로 넣는다.
- `bash .claude/tools/change/new-change.sh --repo <저장소> --name <kebab> --title "<한 줄>" --request-file <원문> --proposal-file <해석> [--attach <녹화 · 그림>] [--review-plan]`
  → 작업 트리 `<저장소>-<이름>` · 가지 `feat/<이름>`. 찍힌 change 경로 · 작업 트리 · 가지를 사람에게 그대로 알린다.
- 「검토 후」라고 했을 때만 `--review-plan` 으로 spec · design 을 먼저 쓰고 승인을 기다린다([[change-review-roles]]). 아니면 곧바로 구현하고, 스펙 델타 · design.md 는 구현 뒤 실제에 맞춰 쓴다.
- 구현은 평소 방식(기능 묶음 — [[feature-ship-bundle]])대로 하고, OpenSpec 은 **산출물 형식**(proposal · 스펙 델타 · design · tasks · record)만 따른다.
- 일을 마치면 병합하지 않고 검수 요청을 한다([[merge-on-review]]).
- 공개 저장소의 change 에도 해석을 다 쓰되, 고객 이름 · 메일 · 전화 · 비밀값 · 고치기 전의 보안 빈틈은 쓰지 않는다([[public-repo-no-live-vuln]]).
- 예외: 내부 도구 · 정리 같은 단순 작업은 change 없이 바로 한다([[simple-work-no-ceremony]]). 절차 전체는 스킬 `change-board`.
