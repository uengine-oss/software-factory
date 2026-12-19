---
name: feature-ship-bundle
description: 기능 하나는 구현·시험·회귀·스펙·영상·튜토리얼·제품 페이지·변경 기록·메모리까지 한 묶음으로 끝낸다 — 스킬 feature-ship-studio
metadata:
  type: feedback
---
기능 요청은 코드만 수정하는 것으로 끝내지 않는다. 아홉 칸을 한 번에 채운다: ① 구현 ② 단위·E2E 시험 ③ 회귀(판단 사례 JSON · Playwright 카탈로그) ④ 스펙(한국어 Requirement/Scenario + 증거, 같은 PR의 설계 노트 · 필요하면 ADR) ⑤ 구현 설명·데모 영상 ⑥ 튜토리얼 장 ⑦ 제품 소개 페이지(영문판 포함) ⑧ CHANGELOG ⑨ 메모리.

**Why:** 원래 회사에서는 "작업과 함께 영상 찍는 거 알지?"처럼 영상·문서 반영을 매번 따로 요청해야 했다. 요청한 사람은 「쭉 다 해」라고 한 번만 말하고, 빠진 칸 없이 끝까지 마치기를 바란다. 칸 하나가 빠지면 기능은 있지만 아무도 모르는 상태가 된다.

**How to apply:**
- 시작할 때 기능마다 `ship.json` 으로 칸을 정하고, 끝내기 전에 `feature-ship-studio` 스킬의 빈칸 검사(`scripts/ship_check.py`)로 확인한다.
- 영상은 시나리오 시험을 통과한 직후, 같은 서버로 찍는다([[explain-demo-videos-always]]).
- 튜토리얼과 제품 페이지는 영상 ID 가 나온 뒤 한 커밋으로 묶는다([[product-page-with-tutorial]]).
- 채우지 못한 칸은 보고서에 이유와 함께 적는다. 「영상은 나중에」로 미루지 않는다.
- 시작 전에는 [[reuse-what-exists-first]]를 보고, 결함 수정이면 [[small-fixes-spec-regression]] 도 함께 본다.
- 새 설정값(환경 변수 · 기본값 · 한도)이 생기면 설치 설명서 · 튜토리얼 설정 표에 같은 묶음으로 넣는다([[settings-to-manuals]]). 병합 전 검토는 [[review-rounds-before-merge]]를 따른다.
