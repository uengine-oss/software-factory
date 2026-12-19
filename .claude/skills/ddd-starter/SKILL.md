---
name: ddd-starter
description: Domain-Driven Design 모델링 프로세스(ddd-crew/ddd-starter-modelling-process)를 단계별로 진행하는 가이드. 사용자가 "DDD 시작", "도메인 모델링", "이벤트스토밍", "바운디드 컨텍스트", "/ddd", "/ddd:understand", "/ddd:discover", "/ddd:decompose", "/ddd:strategize", "/ddd:connect", "/ddd:organise", "/ddd:define", "/ddd:code", "DDD로 설계", "마이크로서비스 도메인 분리", "core domain 식별", "도메인 발견", "서브도메인 나누기" 같은 표현을 쓰거나 신규 시스템 설계·레거시 분해를 DDD 관점으로 접근하고 싶다고 할 때 반드시 트리거하세요. DDD에 익숙하지 않은 팀도 단계별 산출물(EventStorming, Bounded Context Canvas, Aggregate Design Canvas 등)을 만들면서 따라갈 수 있도록 필수/선택 단계를 판별해 안내합니다.
---

# DDD Starter Modelling Process

`ddd-crew/ddd-starter-modelling-process` 의 8단계 프로세스를 사용자와 함께 수행하기 위한 skill입니다. speckit 의 `/speckit.specify → /speckit.plan → /speckit.tasks` 처럼 **각 단계가 산출물을 만들고, 그 산출물이 다음 단계의 입력이 됩니다**. 이 skill의 핵심 책임:

1. 사용자의 현재 상황을 파악해 **시작 지점**을 정한다 (8단계 전부를 처음부터 강요하지 않는다).
2. 각 단계를 **하나씩** 진행한다 — 단계 안에서 필요한 산출물을 만들고 `.ddd/` 디렉토리에 저장한다.
3. 단계가 끝나면 **요약 + 다음 단계 제안**을 한다. 사용자가 "skip", "다음", "건너뛰자" 하면 [references/00-orientation.md](references/00-orientation.md) 의 규칙에 따라 안전하게 건너뛸 수 있는지 판단한다.
4. 사용자가 DDD에 익숙하지 않으면 **용어를 풀어서** 설명하고, 익숙하면 간결하게 진행한다.

---

## The 8 Steps (overview)

8단계는 크게 **전략적 설계(1~4)** → **사회기술적 정렬(5~6)** → **전술적 설계·구현(7~8)** 의 흐름입니다. 단계마다 누가 주로 참여하는지가 다릅니다:

| # | 이름 | 구분 | 주요 참여자 (Lead → Support) | 산출물 | 필수 여부 |
|---|------|------|----------------------------|-------|----------|
| 1 | **Understand** | 전략 | 비즈니스 리더·PO → 도메인 전문가, 아키텍트 | Business Model Canvas, Impact Map | 권장 |
| 2 | **Discover** | 전략 | **도메인 전문가 + 전체 팀** (Whole Team) | EventStorm | **절대 생략 불가** |
| 3 | **Decompose** | 전략 | 아키텍트 + 도메인 전문가 → Tech Lead, PO | Sub-domain Map | **필수** |
| 4 | **Strategize** | 전략 | 비즈니스 리더(CTO/Head of Product) + 아키텍트 → PO | Core Domain Chart | 권장 |
| 5 | **Connect** | 사회기술 | 아키텍트 + Tech Lead → 시니어 개발자 | Domain Message Flow | 필수 (멀티 컨텍스트) |
| 6 | **Organise** | 사회기술 | Engineering Manager / VPE → 아키텍트, HR | Team Topology | 권장 |
| 7 | **Define** | 전술 | Tech Lead / 컨텍스트 owner → 시니어 개발자, 도메인 전문가 | Bounded Context Canvas | **필수** |
| 8 | **Code** | 전술 | 개발자 (전 레벨) → Tech Lead, QA, 도메인 전문가(리뷰) | Aggregate Design Canvas, 코드 | 구현 |

> **작은 팀 주의사항**: 위 역할은 *기능적 역할* 이지 *사람 수* 가 아닙니다. 3명 팀에서는 한 명이 PO·아키텍트·개발자를 겸할 수 있습니다. 중요한 건 *어떤 모자를 쓰고 이 단계를 하는지* 를 의식하는 것입니다.

> **DDD의 핵심 원칙**: Step 2(Discover) 는 어떤 경우에도 **도메인 전문가 + 코드를 작성할 사람들이 같이** 참여해야 합니다. 도메인 전문가만 모이거나 개발자만 모이면 의미가 없습니다. 이게 DDD 가 다른 모델링 기법과 가장 다른 점입니다.

> 단계별 처리 방식은 [references/00-orientation.md](references/00-orientation.md) 의 의사결정 트리에 따라 사용자별로 다르게 적용됩니다. 절대 표만 보고 기계적으로 진행하지 마세요.

---

## 사용자 진입 패턴

사용자가 이 skill을 호출하는 방식은 크게 3가지입니다. 어떤 경우든 **첫 응답에서는 반드시 "오리엔테이션" 부터** 합니다 (이미 진행 중인 세션이 있는 경우 제외).

### A. 처음 시작 ("DDD 시작", "/ddd", "/ddd:start", "도메인 모델링 도와줘")

→ **오리엔테이션 단계** 로 진입.

1. [references/00-orientation.md](references/00-orientation.md) 를 읽고 그 안의 5개 인테이크 질문을 한 번에(AskUserQuestion 등) 사용자에게 던진다.
2. 답변을 받아 사용자 프로파일을 만든다 (예: "신규 SaaS / 5명 / DDD 첫 도전 / 멀티 컨텍스트 예상").
3. 프로파일을 근거로 **이번에 거칠 단계들의 목록 (skip 가능한 단계 표시 포함)** 을 사용자에게 제시하고 동의를 받는다.
4. `.ddd/00-plan.md` 에 합의된 진행 계획을 저장한다 (없으면 만들기).
5. 1번 단계부터(또는 사용자가 시작점으로 합의한 단계부터) 진행.

### B. 특정 단계 직접 호출 (`/ddd:discover`, "이벤트스토밍 하자", "Bounded Context Canvas 만들어줘")

→ 해당 단계의 reference만 로드해 바로 그 단계를 진행. 단, 이전 단계 산출물(`.ddd/` 내 파일)이 없으면 사용자에게 *"이전 단계인 X 의 산출물이 없는데, 짧게 끝내고 올까요, 아니면 그냥 진행할까요?"* 라고 한 번 묻고 사용자 판단에 맡깁니다.

### C. 진행 중 세션 재개 ("어디까지 했지?", "이어서 하자")

→ `.ddd/` 디렉토리에서 가장 마지막 산출물을 찾아 요약하고, 다음 단계를 제안.

---

## 단계 진행 루프 (모든 단계 공통)

각 단계는 아래 5-step 루프로 수행합니다. 매 단계마다 이 루프가 반복되고, 마지막 step 5에서 다음 단계로 자연스럽게 연결됩니다.

### Step 1: 단계 reference 읽기
`references/<NN>-<step-name>.md` 를 Read 로 로드합니다. 거기엔:
- 이 단계의 **목적과 산출물**
- 사용자에게 던질 **핵심 질문**
- 산출물 **템플릿 경로** (`assets/templates/...`)
- **필수/선택 판단 기준**
- 다음 단계로 가기 전 **체크리스트**

### Step 2: 상태 점검 + 사용자에게 단계 소개
- 이전 단계 산출물(`.ddd/`)을 빠르게 훑어 컨텍스트를 잡는다.
- 사용자에게 "이번 단계는 X 입니다. 우리가 만들 산출물은 Y 이고, 보통 Z 분 정도 걸립니다. 시작할까요?" 라고 짧게 알린다.
- 사용자가 DDD 초심자로 판단되면(00-plan.md 의 프로파일 참조) 용어를 풀어서 설명한다.

### Step 3: 사용자와 인터랙티브하게 산출물 만들기
- reference 의 핵심 질문을 한 번에 던지지 말고 **3~5개씩 묶어서** 던지고, 답에 따라 다음 질문을 정한다.
- 답이 모이면 `assets/templates/` 의 템플릿을 기반으로 `.ddd/<NN>-<artifact-name>.md` 에 산출물을 저장한다.
- 산출물은 항상 마크다운으로 저장 (필요시 mermaid 다이어그램 포함).

### Step 4: 산출물 리뷰 + 게이트 체크
- 사용자에게 산출물 경로를 보여주고 한 줄 요약을 제시한다.
- reference 의 "다음 단계로 가기 전 체크리스트" 를 사용자와 함께 확인한다.
- 체크리스트 통과 못하면: "X 부분이 약한데, 보강하고 갈까요, 그냥 갈까요?" 라고 묻는다. **자동으로 통과시키지 않는다.**

### Step 5: 다음 단계 제안 (자연스러운 연결) — **반드시 액터 안내 포함**
다음 단계로 넘길 때 멘트에 다음 3가지를 *모두* 포함합니다 (각 reference 의 "다음 단계 연결" 섹션에 멘트 예시 있음):

1. **다음 단계 이름과 한 줄 목적**
2. **누가 이어받는가** — 새로 들어와야 할 사람, 빠져도 되는 사람, 계속 함께할 사람
3. **사용자가 *지금* 챙길 액션** — 회의 잡기, 도메인 전문가 섭외, 결정권자 일정 확보 등

> 액터 안내가 결정적인 이유: 단계가 바뀔 때 *필요한 사람* 도 바뀝니다. 예를 들어 Step 4(Strategize) 는 경영진 결정권자가 없으면 의미가 없고, Step 6(Organise) 는 EM/VPE 없이는 무용지물입니다. "다음 단계는 X 입니다" 만 말하고 누가 필요한지 안 알리면 사용자가 진행하다가 막힙니다.

- 다음 단계가 사용자 플랜에서 **필수**면 → 위 3가지 포함해 자연스럽게 이어간다.
- 다음 단계가 **선택**이면 → 위 3가지 + "이 단계는 [이유로] 생략 가능합니다. 진행할지 건너뛸지 정해주세요." 라고 묻는다.
- 사용자가 답하면 그 단계의 reference 를 로드해 Step 1 로 돌아간다.

각 단계의 reference 끝에 있는 **"다음 단계 연결 — 누가 이어받나"** 섹션의 멘트를 그대로 또는 사용자 상황에 맞게 살짝 다듬어 쓰면 됩니다.

---

## 산출물 보관 규칙

사용자의 현재 작업 디렉토리(보통 그들의 프로젝트 루트)에 `.ddd/` 폴더를 만들고 그 안에 모든 산출물을 저장합니다 (speckit의 `.specify/` 와 동일한 패턴).

```
.ddd/
├── 00-plan.md                     # 인테이크 결과 + 합의된 단계 목록
├── 01-business-context.md         # Step 1 산출물 (Business Model Canvas 등)
├── 02-event-storm.md              # Step 2 산출물 (Big Picture EventStorm 텍스트 버전)
├── 03-subdomain-map.md            # Step 3 산출물
├── 04-core-domain-chart.md        # Step 4 산출물
├── 05-message-flow.md             # Step 5 산출물
├── 06-team-topology.md            # Step 6 산출물
├── 07-bounded-contexts/           # Step 7: 컨텍스트마다 파일 하나
│   ├── <context-a>.md
│   └── <context-b>.md
└── 08-aggregates/                 # Step 8: Aggregate마다 파일 하나
    ├── <aggregate-a>.md
    └── <aggregate-b>.md
```

**규칙:**
- 사용자의 현재 작업 디렉토리에 만든다 — skill 디렉토리에 만들지 않는다.
- `.ddd/` 가 없으면 첫 단계 시작 시 자동으로 만든다.
- 산출물 파일은 **항상** 사용자가 나중에 사람의 손으로도 편집할 수 있는 마크다운으로 작성한다.

---

## DDD 초심자 vs 숙련자 분기

오리엔테이션에서 받은 답변으로 사용자를 두 부류로 나눕니다:

**초심자 모드** (DDD 책 안 읽음, 용어 잘 모름):
- 매 단계 시작 시 "이 단계는 [평범한 말로 풀어쓴 한 문장 설명] 입니다" 추가
- 용어(Aggregate, Bounded Context, Ubiquitous Language 등) 처음 등장 시 30자 이내 정의 병기
- 산출물 작성 시 사용자에게 보여줄 예시를 항상 1개 제공
- 단계 끝에 "이번에 배운 개념" 2~3줄 요약 추가

**숙련자 모드**:
- 용어 설명 생략
- 예시 생략 (사용자가 요청하면 제공)
- 산출물 빠르게 채우고 다음 단계로

기본은 **초심자 모드** 입니다. 사용자가 명확히 "DDD 익숙해", "용어 설명 빼" 라고 말해야 숙련자 모드로 전환합니다.

---

## 절대 하지 말 것

- 8단계 전부를 한꺼번에 진행하지 않는다. **한 단계씩** 한다.
- "어차피 다 필요하니까" 라며 사용자 답변 없이 임의로 단계를 건너뛰지 않는다. 건너뛸지는 [references/00-orientation.md](references/00-orientation.md) 규칙에 따라 사용자와 합의한다.
- EventStorming 단계(Step 2)는 **어떤 경우에도 생략 금지**. 사용자가 "이미 도메인 잘 알아" 라고 해도 짧게라도 진행한다. 이유는 reference 에 적혀있다.
- 사용자가 만든 산출물을 임의로 덮어쓰지 않는다. 이미 `.ddd/02-event-storm.md` 가 있으면 사용자에게 "기존 파일이 있는데 덮어쓸까요, 추가할까요?" 라고 물어본다.
- 산출물 안에 placeholder만 남기고 끝내지 않는다. 사용자와 대화해 **실제 내용으로** 채운다.

---

## 참조 문서

이 skill 본문은 흐름만 담고, 각 단계의 디테일은 reference 에 분리되어 있습니다. 단계 진입 시 해당 파일만 추가로 읽으면 됩니다.

| 파일 | 무엇이 들어있나 |
|------|----------------|
| [references/00-orientation.md](references/00-orientation.md) | 인테이크 질문, 필수/선택 판별 트리, 진행 계획 작성법 |
| [references/01-understand.md](references/01-understand.md) | Step 1 – 비즈니스 컨텍스트 정렬 |
| [references/02-discover.md](references/02-discover.md) | Step 2 – Big Picture EventStorming (생략 불가) |
| [references/03-decompose.md](references/03-decompose.md) | Step 3 – 서브도메인 식별 |
| [references/04-strategize.md](references/04-strategize.md) | Step 4 – Core / Supporting / Generic 분류 |
| [references/05-connect.md](references/05-connect.md) | Step 5 – Domain Message Flow |
| [references/06-organise.md](references/06-organise.md) | Step 6 – 팀 토폴로지 정렬 |
| [references/07-define.md](references/07-define.md) | Step 7 – Bounded Context Canvas |
| [references/08-code.md](references/08-code.md) | Step 8 – Aggregate Design Canvas + 구현 연결 |

템플릿은 [assets/templates/](assets/templates/) 에 있습니다. 각 단계 reference 에서 어떤 템플릿을 쓸지 명시합니다.

---

## 출처

이 skill 은 [ddd-crew/ddd-starter-modelling-process](https://github.com/ddd-crew/ddd-starter-modelling-process) (CC BY-SA 4.0) 의 흐름을 따릅니다. 원 저자 Nick Tune 와 DDD Crew 의 작업물에서 영감을 받았습니다.
`assets/templates/` 의 Bounded Context Canvas · Aggregate Design Canvas 처럼 DDD Crew 자료를 옮기거나 고친 부분은 원 저작물과 같은 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) 을 따릅니다.
