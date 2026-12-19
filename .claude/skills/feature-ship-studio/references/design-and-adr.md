# 설계 노트와 ADR — 스펙과 같은 PR에

칸 5(스펙)에서 스펙과 함께 남기는 두 가지 문서다. 세 문서는 기록하는 내용이 다르다.

| 문서 | 위치 | 기록 내용 | 작성 시점 |
|---|---|---|---|
| 스펙 | `openspec/specs/<capability>/spec.md` | 시스템이 외부에 보장하는 동작(SHALL · WHEN/THEN) | 동작이 바뀐 PR마다 |
| 설계 노트 | `docs/<feature>/design.md` | 날짜별 변경 내용과 이유 · 구성 요소와 흐름 · 선택한 안과 제외한 안 · 시험 ID | 기능 PR마다 날짜 절 하나 |
| ADR | OpenSpec 변경의 `openspec/changes/<이름>/design.md` → 병합할 때 `openspec/changes/archive/YYYY-MM-DD-<이름>/design.md` | 구조에 관한 결정 하나, 선택하지 않은 안, Mermaid 그림(클래스 · 시퀀스, 작업을 수행하는 곳이 바뀌면 배포), 여러 대일 때의 동작 | 아키텍처가 바뀐 PR에만 |

change 보드(`change-board/`)는 change 폴더의 proposal · specs · design · tasks · record 를 대시보드 「문서」에 그대로 보여 준다.
change 폴더 밖의 설계 노트는 record.md 에 경로를 적어 두면 검토자가 찾아간다.

## 설계 노트 — 날짜 절 견본

```markdown
## YYYY-MM-DD — <바꾼 것 한 줄> (PR #NNN, change <이름>)

- 무엇을 왜: 요청한 사람의 말 「…」(녹화 · 메시지 시각). 관찰한 문제.
- 구성 요소와 흐름: 바뀐 모듈 · 데이터, 그 사이의 흐름(필요하면 그림 원본 경로).
- 고른 것과 버린 것: <고른 안> — 까닭. 버린 안 — 까닭(측정 · 사례). 결정 기록 D-MMDD-NN.
- 시험: 단위 XX-U-NN · 통합 XX-I-NN · 화면 F-XX-NN, 카탈로그 §NN.
```

파일 맨 위에는 해당 기능을 설명하는 두세 줄을 적고, 그 아래에는 최신 날짜 절이 위로 오도록 쌓는다. 설계 규모가 크면 구현 전에
`openspec/changes/<이름>/design.md`를 먼저 쓴다.

## ADR — 언제 쓰나

다음 가운데 하나라도 바뀌었으면 쓴다.

- 상태를 어디에 두는가(메모리 · 데이터베이스 · 저장소 · 캐시), 누가 소유하는가
- 어느 서비스 · 파드 · 기기(서버 · 내 PC)가 작업을 수행하는가, 그 사이에 무엇이 오가는가
- 권한과 보안의 경계(누구의 계정으로 · 어디까지 · 무엇을 묻는가)
- 외부 서비스 · 모델을 선택하는 방법, 실패 시 동작
- 여러 사용자 · 여러 대일 때의 동작(상한 · 대기열 · 임대 · 장애 · 규모가 늘고 줄 때)

문구 수정, 화면 배치 변경, 시험 추가만 한 PR에는 작성하지 않는다.

## ADR — 어디에 쓰나

ADR은 별도의 파일이 아니라 OpenSpec 변경의 설계 문서다. 같은 PR에서 `openspec/changes/<이름>/`(proposal · 스펙 델타 · design.md · tasks)을
만들고 그 `design.md`를 ADR로 쓴다. 변경 이름에는 날짜를 붙이지 않는다 — 병합하는 PR에서 `openspec archive <이름>`으로 보관하면
`openspec/changes/archive/YYYY-MM-DD-<이름>/`이 되므로 여러 브랜치에서 동시에 작성해도 겹치지 않는다(스펙을 main 스펙에 직접 반영했으면 archive 폴더를 바로 쓴다).
`openspec/adr/README.md`에는 목록 표(날짜 · 제목 · 상태 · 링크)만 두고, 변경을 보관하는 PR에서 한 줄을 추가한다.
결정을 바꿀 때는 기존 design.md를 고쳐 쓰지 않는다. 새 변경을 만들고 기존 문서의 상태만 「대체됨 → 새 변경의 design.md」로 바꾼다.

형식은 OpenSpec 스키마로 고정한다. `openspec schema fork spec-driven spec-driven-adr`로 포크한 뒤 design의 템플릿과 지시만 바꾸고,
`openspec/config.yaml` 첫 줄에 `schema: spec-driven-adr`를 적는다. 키트의 `templates/openspec-schema/spec-driven-adr/`를
`openspec/schemas/spec-driven-adr/`로 복사해도 된다. `openspec schema validate spec-driven-adr`로 검증하고, `openspec instructions design`으로 지시를 확인한다.

## 그림 — Mermaid

- 구조: `classDiagram`. 모듈 · 테이블 · 서비스를 클래스로 표현하고 `<<module>>` `<<table>>` `<<service>>` 스테레오타입을 붙인다. 중요한 함수와 필드, 관계를 그린다.
- 흐름: `sequenceDiagram`. 주 흐름과 함께 실패하거나 다른 경로로 진행하는 경우를 `alt` · `opt`로 그린다.
- 배포: 작업을 수행하는 곳(새 서비스 · 파드 · 작업자 · 외부 의존 · 환경 설정)이 바뀌면 `flowchart`로 파드 · 서비스 · 외부 시스템마다 `subgraph`를 하나씩 그린다. 바뀌지 않았으면 「배포 변화 없음」을 한 줄로 쓴다.
- 현재 코드에 있는 것만 그린다. 그림에는 모듈 · 함수 · 테이블 · 필드 이름을 써도 된다(스펙에는 여전히 쓰지 않는다).
- GitHub의 Mermaid(11)에서 그려져야 한다. `node .claude/tools/check_mermaid.mjs --png <폴더> <design.md>`로 각 그림을 실제로 그려 보고 PNG를 직접 확인한다. 글자가 겹치거나 그림이 너무 넓으면 나눠 그린다.

## ADR 견본(`templates/openspec-schema/spec-driven-adr/templates/design.md`)

````markdown
# ADR: <한 줄 결정>

- 상태: 제안 · YYYY-MM-DD <!-- 채택 · YYYY-MM-DD / 대체됨 → ../YYYY-MM-DD-<새 변경>/design.md / 폐기 -->
- 결정 기록: D-MMDD-NN
- 스펙: `openspec/specs/<능력>` 「<요구사항 제목>」
- 설계 노트: `docs/<기능>/design.md` (YYYY-MM-DD 절)
- PR: <YOUR_GITHUB_ORG>/<저장소>#NNN
- change: `openspec/changes/<이름>/`(보드 key `<저장소 약칭>/<이름>`)

## Context

<!-- 무엇이 있었나 — 관찰한 사실과 측정(운영 기록 · 재현) -->

## Goals / Non-Goals

**Goals:**
<!-- 이 설계가 이루려는 것 -->

**Non-Goals:**
<!-- 일부러 하지 않는 것 -->

## Decisions

### 1. <결정>

<!-- 결정과 까닭. 검토 대상(파일 · 모듈)은 최소한으로 -->

**고르지 않은 안:** <안> — <까닭(측정 · 사례)>.

## 그림

<!-- 지금 코드에 있는 것만 그린다. 그림에는 모듈 · 함수 · 테이블 · 필드 이름을 써도 된다. -->

### 구조

```mermaid
classDiagram
  class Example["lib/example.js"] {
    <<module>>
    +doWork(input) result
  }
  class ExampleRow["example_rows"] {
    <<table>>
    id uuid
    content jsonb
  }
  Example --> ExampleRow : 읽고 쓴다
```

### 흐름

```mermaid
sequenceDiagram
  participant P as 사람
  participant S as 앱 서버
  P->>S: 요청
  alt 성공
    S-->>P: 결과
  else 실패 · 다른 길
    S-->>P: 까닭과 할 일
  end
```

### 배포

<!-- 일하는 곳이 바뀌면(새 서비스 · 파드 · 작업자 · 외부 의존 · 환경 설정) 파드 · 서비스 · 외부 시스템마다 subgraph 하나로 그린다.
     바뀌지 않았으면 아래 그림을 지우고 「배포 변화 없음」 한 줄을 쓴다. -->

```mermaid
flowchart LR
  subgraph app["앱 서버 파드"]
    server["server"]
  end
  subgraph db["데이터베이스"]
    pg[("Postgres")]
  end
  server --> pg
```

## 여러 사용자 · 여러 대일 때

<!-- 상태를 두는 곳, 상한과 줄, 소유(임대), 파드 장애, 늘고 줄 때. 한 대로만 운영하는 부분은 그 사실과 늘릴 때 바뀌는 점 -->

## Risks / Trade-offs

<!-- [위험] → 줄이는 방법 -->

## 결과

<!-- 무엇이 달라졌고, 무엇을 지켜보는가(작업 기록 · 측정 · 시험 ID) -->
````

한국어로 쓰고 윤문 모델로 다듬는다. 공개 저장소라면 실제 사람 이름 · 이메일을 쓰지 않고, 아직 수정하지 않은 보안 취약점은 적지 않는다.
