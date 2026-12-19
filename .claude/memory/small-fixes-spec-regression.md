---
name: small-fixes-spec-regression
description: 작고 사소한 결함도 고칠 때마다 스펙 시나리오와 회귀 시험(카탈로그 ID F-XX-NN)을 같은 PR 에 남긴다
metadata:
  type: feedback
---
결함 하나를 고칠 때마다 크기와 상관없이 세 가지를 같은 change 에 넣는다. ① 그 change 의 스펙 델타(`openspec/changes/<이름>/specs/<capability>/spec.md` — Accept 뒤 archive 가 `openspec/specs/` 에 합친다)에 관찰할 수 있는 Requirement/Scenario(한국어 WHEN/THEN) ② Playwright 회귀 시험 `F-XX-NN`(판단 로직이면 단위 시험도) ③ `e2e/README.md` 「테스트 카탈로그」에 절 하나.

**사람이 정한 규칙:** 작은 화면 결함 보고가 연달아 들어온 날 — 「이런 간단하고 사소한 오류들 이제 많아질 거니 spec 을 정리하여 회귀테스트에 잘 넣어서 관리해」.

**Why:** 한 번 고친 것이 다시 깨지지 않으려면 스펙과 회귀 묶음에 포함되어 있어야 한다.

**How to apply:**
- 병렬 에이전트 브리프에도 이 세 가지를 넣는다.
- 회귀 시험에서 다른 스펙의 스크린숏까지 다시 찍었다면 커밋 전에 이번 작업에 해당하는 것만 남긴다([[worktree-parallel-agents]]).
- 관련: [[feature-ship-bundle]] · [[screen-recording-review-loop]]
