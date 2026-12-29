# note-trash Specification

## Purpose

지운 노트를 되찾는 곳이다.

## User Scenarios & Testing

### User Story 1 - 지운 노트를 찾아 되살린다 (Priority: P1) <!-- 온 곳: find -->

노트를 지운 사람이 이름으로 찾아 처음 자리로 되살린다.

**Why this priority**: 되살리지 못하면 휴지통이 쓸모없다.

**Independent Test**: 노트 하나를 지우고 이름으로 찾아 되살린다.

**Acceptance Scenarios**:

1. **Given** 지운 노트가 있다, **When** 이름으로 찾아 되살린다, **Then** 처음 공책에 있다.

### Edge Cases

- **EC-001 처음 공책이 없어졌다면?** 기본 공책으로 되살리고 알린다. <!-- 온 곳: find -->

## Requirements

### Functional Requirements

- **FR-001**: 이름과 본문으로 찾을 수 있어야 한다. <!-- 온 곳: find, body -->

### 옛 양식의 요구사항

> 양식을 바꾸기 전에 쓴 요구사항이다. 위에 적은 것과 똑같이 지금도 지켜야 한다.

### Requirement: 지운 노트는 휴지통에 남는다
시스템은 「지운 노트는 휴지통에 남는다」 를 지켜야 한다(SHALL). FR-001 이라는 글자도 그대로 둔다.

#### Scenario: 보통
- **WHEN** 상황 0
- **THEN** 결과 0

#### Scenario: 연결이 끊김
- **GIVEN** 연결이 없다
- **WHEN** 상황 0
- **THEN** 다시 연결되면 결과 0

### Requirement: 휴지통은 지운 차례로 보인다
시스템은 「휴지통은 지운 차례로 보인다」 를 지켜야 한다(SHALL). FR-001 이라는 글자도 그대로 둔다.

| 칸 | 뜻 |
| --- | --- |
| 지운 때 | 분까지 |

#### Scenario: 보통
- **WHEN** 상황 1
- **THEN** 결과 1

#### Scenario: 연결이 끊김
- **GIVEN** 연결이 없다
- **WHEN** 상황 1
- **THEN** 다시 연결되면 결과 1

### Requirement: 공책을 지우면 노트도 함께 간다
시스템은 「공책을 지우면 노트도 함께 간다」 를 지켜야 한다(SHALL). FR-001 이라는 글자도 그대로 둔다.

#### Scenario: 보통
- **WHEN** 상황 3
- **THEN** 결과 3

#### Scenario: 연결이 끊김
- **GIVEN** 연결이 없다
- **WHEN** 상황 3
- **THEN** 다시 연결되면 결과 3

### Requirement: 30일이 지나면 스스로 지운다
시스템은 「30일이 지나면 스스로 지운다」 를 지켜야 한다(SHALL). FR-001 이라는 글자도 그대로 둔다.

```
### Requirement: 울타리 안의 글
## Assumptions
```

#### Scenario: 보통
- **WHEN** 상황 4
- **THEN** 결과 4

#### Scenario: 연결이 끊김
- **GIVEN** 연결이 없다
- **WHEN** 상황 4
- **THEN** 다시 연결되면 결과 4

### Requirement: 읽기만 하는 사람은 지울 수 없다
시스템은 「읽기만 하는 사람은 지울 수 없다」 를 지켜야 한다(SHALL). FR-001 이라는 글자도 그대로 둔다.

#### Scenario: 보통
- **WHEN** 상황 5
- **THEN** 결과 5

#### Scenario: 연결이 끊김
- **GIVEN** 연결이 없다
- **WHEN** 상황 5
- **THEN** 다시 연결되면 결과 5

---

### Requirement: 휴지통을 비운다
시스템은 비우기 전에 한 번 물어야 한다(SHALL).

#### Scenario: 비우기
- **WHEN** 「비우기」 를 누른다
- **THEN** 몇 개를 지우는지 묻는다

### Requirement: 지운 기록을 남긴다
시스템은 「지운 기록을 남긴다」 를 지켜야 한다(SHALL). FR-001 이라는 글자도 그대로 둔다.

#### Scenario: 보통
- **WHEN** 상황 7
- **THEN** 결과 7

#### Scenario: 연결이 끊김
- **GIVEN** 연결이 없다
- **WHEN** 상황 7
- **THEN** 다시 연결되면 결과 7

### Requirement: 휴지통의 크기를 보인다
시스템은 휴지통이 쓰는 크기를 보여야 한다(SHALL).

#### Scenario: 크기
- **WHEN** 휴지통을 연다
- **THEN** 크기가 보인다

## Success Criteria

### Measurable Outcomes

- **SC-001**: 되살리지 못한 노트가 0건이다. <!-- 온 곳: find -->

## Assumptions

- **AS-001**: 본문은 찾지 않는다. <!-- 온 곳: find -->
