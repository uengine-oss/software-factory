---
name: essence-user-story
description: Essence 커널 기반의 사용자 스토리 작성 프랙티스. "사용자 스토리", "유저 스토리", "user story", "요구사항 정의", "인수 조건", "acceptance criteria", "/essence-user-story", "/essence:user-story", "스토리 체크리스트", "Requirements 알파", "Stakeholders 알파" 등의 표현이 있을 때 트리거. Requirements 알파와 Stakeholders 알파의 상태를 체크리스트 기반으로 추적하고 .essence/essence-board.md를 자동으로 업데이트합니다.
---

# Essence User Story Practice

OMG Essence 커널의 **Requirements** 알파와 **Stakeholders** 알파를 사용자 스토리 작성 프랙티스를 통해 체계적으로 추적하는 skill입니다.

이 skill의 핵심 책임:
1. 현재 작업 디렉토리의 `.essence/practices/user-story.md` 체크리스트를 생성하거나 불러온다.
2. 사용자와 함께 각 체크리스트 항목을 검토하고 완료 여부를 업데이트한다.
3. 체크 완료 시 어떤 Essence 알파 상태가 전진했는지 알려준다.
4. `/essence-board` skill을 안내하여 보드를 갱신할 수 있도록 유도한다.

---

## Essence 알파 매핑

이 프랙티스는 아래 2개 알파의 상태를 진전시킵니다:

| 알파 | 전진 가능한 상태 |
|------|----------------|
| **Stakeholders** | Recognized → Represented → In Agreement |
| **Requirements** | Conceived → Bounded → Coherent → Acceptable |

---

## 진입 패턴

### A. 처음 시작 (`/essence-user-story`, "사용자 스토리 체크리스트")

1. `.essence/practices/user-story.md` 파일이 있는지 확인한다.
2. 없으면 [references/checklist-definition.md](references/checklist-definition.md) 를 읽어 체크리스트 파일을 생성한다.
3. 현재 체크 상태를 요약해서 사용자에게 보여준다.
4. 미완료 항목부터 함께 검토한다.

### B. 항목 업데이트 ("인수 조건 완료했어", "스토리 도출 완료")

1. `.essence/practices/user-story.md` 를 읽어 현재 상태를 파악한다.
2. 사용자 발언에 해당하는 체크리스트 항목을 업데이트한다.
3. 해당 항목이 어떤 알파 상태 전진을 의미하는지 알려준다.
4. 알파 상태가 변경되면 "이제 `/essence-board` 를 실행해 보드를 갱신하세요" 라고 안내한다.

### C. 상태 조회 ("어디까지 완료됐어?", "진행 상황 알려줘")

1. `.essence/practices/user-story.md` 를 읽어 체크 현황을 요약한다.
2. 각 알파(Requirements, Stakeholders)의 현재 달성 상태를 명시한다.

---

## 진행 루프

### Step 1: 파일 상태 점검
`.essence/practices/user-story.md` 파일이 있으면 Read로 읽는다. 없으면 아래 템플릿으로 생성한다.

```markdown
# 사용자 스토리 프랙티스 체크리스트
<!-- practice: user-story -->

## Stakeholders 알파

### 상태: Recognized
- [ ] 시스템에 영향을 받는 모든 이해관계자 그룹이 식별되었다
- [ ] 이해관계자 그룹 목록에 대해 팀 내 합의가 이루어졌다

### 상태: Represented
- [ ] 이해관계자 그룹별 대표자(또는 연락 창구)가 지정되었다
- [ ] 이해관계자 참여를 위한 커뮤니케이션 채널이 마련되었다

### 상태: In Agreement
- [ ] 핵심 이해관계자가 완성된 사용자 스토리 목록에 동의했다
- [ ] 스토리 우선순위에 대해 이해관계자와 합의가 이루어졌다

## Requirements 알파

### 상태: Conceived
- [ ] 새로운 시스템을 만들 필요성이 이해관계자들 사이에서 합의되었다
- [ ] 시스템이 해결해야 할 핵심 문제가 정의되었다

### 상태: Bounded
- [ ] 모든 핵심 기능이 사용자 스토리("As a... I want... So that...") 형태로 도출되었다
- [ ] 시스템의 범위(In Scope / Out of Scope)가 명확히 정의되었다
- [ ] 스토리 목록이 이해관계자에게 공개되어 검토 가능한 상태다

### 상태: Coherent
- [ ] 스토리들이 서로 충돌 없이 일관성 있는 전체를 이룬다
- [ ] 스토리 간 의존 관계와 우선순위가 정리되었다

### 상태: Acceptable
- [ ] 각 스토리에 인수 조건(Acceptance Criteria)이 구체적으로 명시되었다
- [ ] 이해관계자가 인수 조건을 검토하고 수락했다
- [ ] 완성된 요구사항으로 개발을 시작할 준비가 되었음에 팀이 동의했다
```

### Step 2: 현재 상태 요약 제시
체크 현황을 파악해 아래 형식으로 제시한다:

```
📋 사용자 스토리 프랙티스 현황
━━━━━━━━━━━━━━━━━━━━━━━━━━
Stakeholders: Recognized ✅ → Represented ✅ → In Agreement ⬜
Requirements: Conceived ✅ → Bounded ⬜ → Coherent ⬜ → Acceptable ⬜

미완료 항목 3개가 남아 있습니다.
```

### Step 3: 미완료 항목 함께 검토
미완료 항목을 하나씩(또는 상태 단위로 묶어서) 사용자에게 물어본다:
- "스토리들이 서로 충돌 없이 연결되나요? (Coherent 조건)"
- 사용자가 "완료됐어" 또는 "아직"이라고 답하면 체크박스를 업데이트한다.

### Step 4: 알파 상태 전진 알림
어떤 상태의 모든 체크박스가 완료되면:
```
🎉 Requirements 알파가 "Bounded" 상태로 전진했습니다!
다음 목표: Coherent 상태 (스토리 일관성 검증)
```

### Step 5: 보드 갱신 안내
체크 변경이 있으면 항상 마지막에 안내한다:
```
💡 `/essence-board` 를 실행하면 에센스 보드가 최신 상태로 갱신됩니다.
```

---

## 파일 저장 규칙

- 체크리스트: `.essence/practices/user-story.md` (현재 작업 디렉토리 기준)
- `.essence/` 폴더가 없으면 자동 생성한다.
- 기존 파일이 있으면 덮어쓰지 않고 체크박스 상태만 업데이트한다.

---

## 절대 하지 말 것

- 사용자 확인 없이 체크박스를 완료(`[x]`)로 표시하지 않는다.
- 상위 상태(예: Acceptable)의 체크박스를 하위 상태(Conceived) 완료 전에 체크하지 않는다.
- 인수 조건 없이 스토리가 "완료"라고 판단하지 않는다.
