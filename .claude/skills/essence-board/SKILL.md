---
name: essence-board
description: Essence 커널의 7개 알파 상태를 Mermaid 보드로 시각화하고 갱신합니다. "에센스 보드", "essence board", "알파 상태", "alpha board", "보드 보기", "진행 상황 보드", "에센스 현황", "/essence-board", "/essence:board", "프로젝트 대시보드" 등의 표현이 있을 때 트리거. .essence/practices/ 폴더의 체크리스트를 읽어 7개 알파(Opportunity, Stakeholders, Requirements, Software System, Work, Team, Way of Working)의 현재 상태를 Gantt 차트로 표시하고 .essence/essence-board.md를 생성/업데이트합니다.
---

# Essence Board

OMG Essence 커널의 **7개 알파** 상태를 통합 대시보드로 시각화하는 skill입니다.

이 skill의 핵심 책임:
1. `.essence/practices/` 폴더의 모든 체크리스트 파일을 읽어 알파 상태를 계산한다.
2. 7개 알파의 현재 상태를 Mermaid Gantt 차트로 렌더링한다.
3. `.essence/essence-board.md` 파일을 생성하거나 업데이트한다.
4. 다음으로 집중해야 할 알파와 액션을 제안한다.

---

## Essence 7개 알파와 상태 목록

[references/alpha-states.md](references/alpha-states.md) 에 각 알파의 전체 상태 목록과 판단 기준이 있습니다.

| 알파 | 상태 진행 순서 |
|------|--------------|
| **Opportunity** | Identified → Solution Needed → Value Established → Viable → Addressed → Benefit Accrued |
| **Stakeholders** | Recognized → Represented → Involved → In Agreement → Satisfied for Deployment → Satisfied in Use |
| **Requirements** | Conceived → Bounded → Coherent → Acceptable → Addressed → Fulfilled |
| **Software System** | Architecture Selected → Demonstrable → Usable → Ready → Operational → Retired |
| **Work** | Initiated → Prepared → Started → Under Control → Concluded → Closed |
| **Team** | Seeded → Formed → Collaborating → Performing → Adjourned |
| **Way of Working** | Principles Established → Foundation Established → In Use → In Place → Working Well → Retired |

---

## 진입 패턴

### A. 보드 갱신 및 조회 (`/essence-board`, "에센스 보드 보여줘")

→ 아래 **5단계 루프** 전체를 수행한다.

### B. 특정 알파 상태만 확인 ("Requirements 알파 현재 상태가 뭐야?")

1. `.essence/practices/user-story.md` 를 읽어 Requirements 관련 체크 항목만 계산한다.
2. 해당 알파의 현재 상태와 다음 달성 조건을 알려준다.
3. 보드 전체 갱신은 생략하고 간결하게 답한다.

### C. 수동 알파 상태 업데이트 ("Opportunity 알파를 Viable로 설정해줘")

1. 어떤 실천 사항(Practice)을 통해 그 상태에 도달했는지 사용자에게 짧게 묻는다.
2. `.essence/practices/manual-updates.md` 에 사용자 입력 내용을 기록한다.
3. 보드를 갱신한다.

---

## 5단계 진행 루프

### Step 1: 체크리스트 파일 수집
`.essence/practices/` 디렉토리 안의 모든 `.md` 파일을 읽는다:
- `user-story.md` → Stakeholders, Requirements 알파 데이터
- `ci-pipeline.md` → Way of Working, Software System 알파 데이터
- `manual-updates.md` → 수동으로 기록된 알파 상태 (있으면)

`.essence/` 폴더 자체가 없으면:
```
⚠️ .essence/ 폴더가 없습니다. 프랙티스 스킬을 먼저 실행하세요:
  - /essence-user-story  (Requirements, Stakeholders 추적)
  - /essence-ci-pipeline (Software System, Way of Working 추적)
```

### Step 2: 알파 상태 계산
각 파일을 파싱해 알파별 현재 상태를 계산한다.

**파싱 규칙:**
- `### 상태: <STATE_NAME>` 섹션 아래의 `- [x]` 항목 수를 센다.
- 해당 섹션의 모든 항목이 `[x]` 이면 그 상태가 완료됨.
- 완료된 가장 높은 상태가 현재 알파 상태.
- 프랙티스 파일이 없는 알파는 상태를 "Unknown"으로 처리.

**예시 계산:**
```
user-story.md 파싱:
  Stakeholders/Recognized: [x][x] → 완료
  Stakeholders/Represented: [x][ ] → 미완료 (1/2)
  → Stakeholders 현재 상태: Recognized

  Requirements/Conceived: [x][x] → 완료
  Requirements/Bounded: [x][x][x] → 완료
  Requirements/Coherent: [ ][ ] → 미완료
  → Requirements 현재 상태: Bounded
```

### Step 3: Mermaid 보드 생성
계산된 상태를 기반으로 Mermaid Gantt 차트를 생성한다.

**상태별 Mermaid 마커:**
- 완료된 상태: `:done,`
- 현재 진행 중 상태 (다음 미완료): `:active,`
- 미래 상태: (마커 없음)
- 추적 데이터 없음: `:crit,` (회색 처리)

**생성되는 보드 형식:**
```markdown
# 📊 Essence Alpha Board

> 마지막 갱신: 2026-05-28

```mermaid
gantt
    title OMG Essence Alpha Progress
    dateFormat  X
    axisFormat  %s

    section Opportunity
    Identified            :done,    op1, 0, 1
    Solution Needed       :done,    op2, 1, 2
    Value Established     :active,  op3, 2, 3
    Viable                :         op4, 3, 4
    Addressed             :         op5, 4, 5
    Benefit Accrued       :         op6, 5, 6

    section Stakeholders
    Recognized            :done,    st1, 0, 1
    Represented           :active,  st2, 1, 2
    Involved              :         st3, 2, 3
    In Agreement          :         st4, 3, 4
    Satisfied for Deployment :      st5, 4, 5
    Satisfied in Use      :         st6, 5, 6

    section Requirements
    Conceived             :done,    rq1, 0, 1
    Bounded               :done,    rq2, 1, 2
    Coherent              :active,  rq3, 2, 3
    Acceptable            :         rq4, 3, 4
    Addressed             :         rq5, 4, 5
    Fulfilled             :         rq6, 5, 6

    section Software System
    Architecture Selected :done,    ss1, 0, 1
    Demonstrable          :done,    ss2, 1, 2
    Usable                :active,  ss3, 2, 3
    Ready                 :         ss4, 3, 4
    Operational           :         ss5, 4, 5
    Retired               :         ss6, 5, 6

    section Work
    Initiated             :done,    wk1, 0, 1
    Prepared              :active,  wk2, 1, 2
    Started               :         wk3, 2, 3
    Under Control         :         wk4, 3, 4
    Concluded             :         wk5, 4, 5
    Closed                :         wk6, 5, 6

    section Team
    Seeded                :done,    tm1, 0, 1
    Formed                :done,    tm2, 1, 2
    Collaborating         :active,  tm3, 2, 3
    Performing            :         tm4, 3, 4
    Adjourned             :         tm5, 4, 5

    section Way of Working
    Principles Established :done,   ww1, 0, 1
    Foundation Established :done,   ww2, 1, 2
    In Use                :active,  ww3, 2, 3
    In Place              :         ww4, 3, 4
    Working Well          :         ww5, 4, 5
    Retired               :         ww6, 5, 6
```

## 현재 상태 요약

| 알파 | 현재 상태 | 진행률 |
|------|----------|--------|
| Opportunity | Value Established | 3/6 |
| Stakeholders | Recognized | 1/6 |
| Requirements | Bounded | 2/6 |
| Software System | Usable | 3/6 |
| Work | Initiated | 1/6 |
| Team | Collaborating | 3/5 |
| Way of Working | In Use | 3/6 |

## 다음 액션 추천

1. **Stakeholders** (Recognized → Represented): 이해관계자별 대표자를 지정하세요.
   - `/essence-user-story` 실행 → Represented 체크리스트 완료
2. **Requirements** (Bounded → Coherent): 스토리 일관성 검증이 필요합니다.
   - `/essence-user-story` 실행 → Coherent 체크리스트 완료
3. **Work** (Initiated → Prepared): 작업 준비 상태를 업데이트하세요.
   - `/essence-board` → 수동 업데이트 옵션 사용
```

### Step 4: 파일 저장
`.essence/essence-board.md` 에 생성된 보드를 저장한다.
- 파일이 없으면 새로 만든다.
- 파일이 있으면 전체 내용을 최신 상태로 덮어쓴다 (날짜 포함).

### Step 5: 다음 액션 제안
보드 출력 후 가장 뒤처진 알파 2~3개를 골라 구체적인 다음 스텝을 제안한다:
- 어떤 프랙티스 스킬을 실행할지
- 어떤 체크리스트 항목을 완료해야 할지

---

## 수동 알파 업데이트 (`manual-updates.md`)

프랙티스 파일로 추적되지 않는 알파(Opportunity, Work, Team)는 수동으로 기록한다.

`.essence/practices/manual-updates.md` 템플릿:
```markdown
# 수동 알파 상태 업데이트
<!-- practice: manual -->

## Opportunity 알파

### 상태: Identified
- [x] 소프트웨어로 해결할 수 있는 기회가 식별되었다

### 상태: Solution Needed
- [ ] 소프트웨어 솔루션이 필요하다는 것이 확인되었다

### 상태: Value Established
- [ ] 기회를 성공적으로 해결했을 때의 가치가 확인되었다

## Work 알파

### 상태: Initiated
- [x] 작업이 시작되었다

### 상태: Prepared
- [ ] 작업 시작을 위한 모든 사전 조건이 충족되었다

## Team 알파

### 상태: Seeded
- [x] 팀의 미션이 명확하다

### 상태: Formed
- [ ] 팀이 충분한 인원으로 구성되었다
```

수동 업데이트 파일이 없으면, 사용자에게 "Opportunity, Work, Team 알파의 현재 상태를 알려주시면 수동으로 기록해 드립니다" 라고 묻는다.

---

## 파일 저장 규칙

- 메인 보드: `.essence/essence-board.md`
- 수동 업데이트: `.essence/practices/manual-updates.md`
- `.essence/` 폴더가 없으면 자동 생성한다.

---

## 절대 하지 말 것

- 체크리스트 데이터 없이 알파 상태를 임의로 추정하지 않는다.
- 하위 상태가 완료되지 않은 채 상위 상태를 완료로 표시하지 않는다.
- 보드를 생성하면서 프랙티스 체크리스트 파일을 수정하지 않는다 (읽기 전용으로 참조).
- 알파 상태를 "Unknown"으로 처리할 때 임의의 상태로 채우지 않는다.
