# DDD Starter — Claude Code Skill

> Domain-Driven Design 8단계 모델링 프로세스를 Claude Code와 함께 단계별로 진행하는 skill.
> [ddd-crew/ddd-starter-modelling-process](https://github.com/ddd-crew/ddd-starter-modelling-process) 의 흐름을 따릅니다.

---

## 이 skill은 무엇인가

DDD를 책으로만 본 팀, 또는 모놀리스를 마이크로서비스로 분해하려는 팀이 **EventStorming → 서브도메인 분해 → Core 식별 → 메시지 흐름 설계 → 팀 토폴로지 → Bounded Context Canvas → Aggregate Design** 까지 8단계를 *한 단계씩 산출물을 만들며* 따라갈 수 있게 안내합니다.

각 단계의 산출물은 사용자 작업 디렉토리의 `.ddd/` 폴더에 마크다운(+ mermaid 다이어그램)으로 저장되어 나중에 사람의 손으로도 편집·발전시킬 수 있습니다.

**핵심 특징**:
- DDD 초심자도 따라갈 수 있도록 용어를 풀어서 설명 + 예시 제공
- 사용자 컨텍스트(팀 규모, 경험, 기존 산출물)에 따라 단계별 *풀/축약/건너뛰기* 자동 분기
- 산출물은 마크다운이라 IDE/GitHub에서 그대로 시각화

---

## 설치

이 템플릿에는 프로젝트 안 `.claude/skills/ddd-starter/`에 이 스킬이 이미 들어 있으므로 따로 설치할 필요가 없습니다.
Claude Code는 프로젝트의 `.claude/skills/<skill-name>/SKILL.md`를 자동으로 인식합니다.

### 설치 확인

Claude Code를 재시작하거나 새 세션을 연 다음 아래와 같이 호출합니다.

```
/ddd-starter
```

인테이크 질문 4개가 뜨면 성공입니다.

### 디렉토리 구조

```
.claude/skills/ddd-starter/
├── README.md                        # 이 문서
├── SKILL.md                         # skill manifest (Claude Code가 읽음)
├── references/                      # 단계별 디테일 가이드
│   ├── 00-orientation.md
│   ├── 01-understand.md
│   └── ... (02~08)
└── assets/
    └── templates/                   # 산출물 템플릿
        ├── 01-business-context.md
        └── ... (02~08)
```

**중요**: `SKILL.md`, `references/`, `assets/` 가 모두 `.claude/skills/ddd-starter/` 안에 있어야 합니다. 별도 폴더로 묶지 마세요.

---

## 빠른 시작

Claude Code 세션에서 다음 중 하나로 호출:

```
/ddd-starter
```

또는 자연어로 트리거 (자동 인식):

```
DDD로 우리 서비스 설계 도와줘
```

```
이벤트스토밍 하자
```

```
Bounded Context Canvas 만들어줘
```

호출하면 **4개 인테이크 질문**:

1. **프로젝트 유형**: Greenfield / Brownfield / 특정 기능만 / 학습 목적
2. **DDD 경험**: 처음 / 들어봤다 / 해봤다 / 익숙하다
3. **팀 규모**: 1~3명 / 4~10명 / 2~5팀 / 6팀+
4. **기존 산출물**: BMC, EventStorming, Context Map 등 (multi-select)

답변에 따라 **사용자 프로파일** + **합의된 진행 계획**(`.ddd/00-plan.md`)이 만들어집니다.

---

## 8단계 개요

| # | 이름 | 산출물 | 필수 여부 |
|---|------|--------|----------|
| 1 | Understand — 비즈니스 컨텍스트 정렬 | `01-business-context.md` | 권장 |
| 2 | Discover — EventStorming | `02-event-storm.md` | **생략 불가** |
| 3 | Decompose — 서브도메인 분해 | `03-subdomain-map.md` | **필수** |
| 4 | Strategize — Core/Supporting/Generic 분류 | `04-core-domain-chart.md` | 권장 |
| 5 | Connect — Domain Message Flow | `05-message-flow.md` | **멀티 컨텍스트면 필수** |
| 6 | Organise — 팀 토폴로지 | `06-team-topology.md` | 팀 규모 따라 |
| 7 | Define — Bounded Context Canvas | `07-bounded-contexts/*.md` | **필수** |
| 8 | Code — Aggregate Design + 구현 | `08-aggregates/*.md` (+코드) | 구현 단계 |

> 한 단계가 끝나면 자동으로 **요약 + 다음 단계 제안**. 사용자 동의 후 다음으로 진행.

---

## 워크스루 예시 — 배달 플랫폼

이 skill을 사용해 **3-sided 배달 플랫폼 (주문자/점주/라이더)** 을 모델링한 실제 예시입니다. 같은 흐름을 따라가시면 자기 도메인에도 적용할 수 있습니다.

### 입력 (인테이크)

- 프로젝트: Greenfield 신규 설계
- DDD 경험: 처음
- 팀 규모: 4~10명 한 팀
- 기존 산출물: 없음
- → **프로파일**: 초심자 모드, Step 6 축약

### Step 1 — Understand

3개 묶음으로 질문 (비즈니스 본질 / 사용자 / 목표·가설):

**답변 요약**:
- 한 줄 가치: "주문자는 음식을 쉽게 주문, 점주는 메뉴를 쉽게 관리, 라이더는 배달을 쉽게 처리"
- 수익: 각 액터로부터 수수료
- 1순위 사용자: **점주**, 매일 하는 일: **메뉴 등록**
- 목표: 3개월 → 점주 50개·일 주문 100건 / 1년 → MAU 1만·라이더 100·점주 100
- 가설: ① 점주 친화적 메뉴 관리 ② 라이더 정산 투명성

**산출물**: 1페이지 Business Context.

### Step 2 — Discover (EventStorming)

도메인의 사건들을 **과거형으로 시간순** 펼침. 텍스트 기반 Big Picture EventStorm.

**결과**: 4페이즈(입점·주문·배달·정산) + cross-cutting 프로모션 / **이벤트 40개** / **Pivotal 5개** (가게 승인 ⭐, 영업 시작 ⭐, 주문 확정 ⭐, 배달 시작 ⭐, 배달 완료 ⭐) / **Hotspot 3개** (주문 거절 정책, 라이더 배차 방식, 정산 주기).

> ⚠️ **이 단계 생략 불가**. "도메인 잘 안다" 라고 해도 짧게라도 진행.

### Step 3 — Decompose

Pivotal Event를 경계로 이벤트들을 의미 있는 묶음으로 묶고 이름 붙임.

**결과**: 9개 서브도메인 + cross-cutting 1개

| 서브도메인 | 책임 |
|-----------|------|
| 가게 (Store) | 점주 입점·승인·영업 상태 |
| **메뉴 (Menu)** ⭐ | 메뉴 등록·수정·품절 (점주 매일 핵심) |
| 탐색 (Discovery) | 위치 기반 검색 |
| 주문 (Ordering) | 장바구니·접수·확정·거절 |
| 결제 (Payment) | PG 연동 |
| 프로모션 (Promotion) | 쿠폰·할인 |
| 배달 (Delivery) | 라이더 매칭·픽업·완료 |
| 정산 (Settlement) | 점주·라이더 정산 |
| 리뷰 (Review) | 주문자 리뷰 |
| 알림 (Notification) | cross-cutting 푸시 |

### Step 4 — Strategize

각 도메인을 Core / Supporting / Generic 분류. *"우리가 직접 만들 때와 외부 SaaS 살 때 고객이 차이를 느끼나?"*

**결과**:
- 🔴 **Core 2개**: 메뉴, 정산 (Step 1 가설에서 직접 도출)
- 🟡 Supporting 6개: 가게, 탐색, 주문, 프로모션, 배달, 리뷰
- ⚪ Generic 2개: 결제 → Toss/PortOne, 알림 → FCM

### Step 5 — Connect (Domain Message Flow)

핵심 케이스 3개에 대해 메시지 흐름 (sequenceDiagram):

1. 점주 입점 → 메뉴 등록 (Core "메뉴" 검증)
2. 주문자 주문 → 배달 완료 (end-to-end)
3. 배달 완료 → 정산 입금 (Core "정산" 검증)

**메시지 3분류**: Event (pub/sub) / Command (특정 대상) / Query (동기 조회). **Pivotal 5개를 모두 broadcast Event로 처리** 해 컨텍스트 디커플링.

**커플링 점검**: 한 컨텍스트가 5개+ 와 통신하면 ⚠️ 노란불, 양방향 동기 의존은 🚫 금지, 동기 호출 깊이 ≥ 3 이면 비동기화.

### Step 6 — Organise (축약 모드)

4~10명 한 팀이라 *역할 분담 + 향후 분기 시그널* 만 정리.

**예시**: Senior A → Core 메뉴 / Senior B → Core 정산 / Mid 2명에게 Supporting 분담 / Tech Lead → Generic 외부 솔루션 결정. **향후 분기**: 10명+ → Core 분리 → 주문/배달 분리 → 배차 차별점화 시 Complicated Subsystem 분리.

### Step 7 — Define (Bounded Context Canvas)

각 컨텍스트의 책임 한 페이지 명문화. Core 부터 작성.

**Core 2개 BCC 발견**:
- **Menu**: 용어 충돌 명시 — `Price` 가 Menu(정가) / Ordering(확정가) / Settlement(매출 단가) 로 다름
- **Settlement**: 핵심 정책 — *SettlementItem은 immutable, 환불은 역분개(Adjustment) 로만*

### Step 8 — Code (Aggregate Design)

**Aggregate** = 한 트랜잭션 안에서 함께 변해야 하는 객체 묶음.

**예시**:
- **MenuItem**: 상태 Draft → Published → SoldOut/Hidden → Archived. Invariant 7개.
- **SettlementRun**: `(주체ID, 주기)` 단위로 쪼개기 → 점주 1명 = 1 Run. immutable Item + Adjustment 보정 패턴.

**(선택) 코드 스켈레톤**: 언어/프레임워크 지정 시 실제 코드까지 생성. 예: "Java Spring Boot + Kafka 기반" → Maven 프로젝트 골격.

---

## 산출물 구조

전체 산출물은 사용자 작업 디렉토리의 `.ddd/` 폴더에 저장됩니다 (speckit의 `.specify/` 패턴):

```
.ddd/
├── 00-plan.md                          # 인테이크 결과 + 합의된 단계 목록
├── 01-business-context.md
├── 02-event-storm.md
├── 03-subdomain-map.md
├── 04-core-domain-chart.md
├── 05-message-flow.md
├── 06-team-topology.md
├── 07-bounded-contexts/
│   ├── <context-a>.md
│   └── <context-b>.md
└── 08-aggregates/
    ├── <aggregate-a>.md
    └── <aggregate-b>.md
```

모든 산출물은 **마크다운 + mermaid** 라 IDE/GitHub에서 그대로 다이어그램까지 시각화됩니다. 사람이 직접 편집해도 OK.

---

## 초심자 vs 숙련자 모드

인테이크의 DDD 경험 답변에 따라 자동 분기:

| 항목 | 초심자 모드 | 숙련자 모드 |
|------|------------|------------|
| 용어 설명 | 처음 등장 시 30자 정의 병기 | 생략 |
| 예시 | 단계마다 1개 제공 | 요청 시만 |
| 산출물 작성 | Claude 초안 → 사용자 수정 | 빠르게 핵심만 |
| 단계 끝 요약 | "이번에 배운 개념" 2~3줄 | 생략 |

기본은 **초심자 모드**. "DDD 익숙해, 용어 설명 빼" 라고 명시해야 숙련자 모드 전환.

---

## 팁과 주의사항

### 잘 사용하는 방법
- 세션을 한 번에 다 끝내지 마세요. 각 단계 사이에 도메인 전문가·동료와 검토.
- 산출물을 손으로 직접 편집해도 OK. 다음 세션에서 "이어서 하자" 하면 마지막 산출물부터 재개.
- Hotspot은 일단 기록만 하고 미뤄도 됨. Step 7~8에서 결정해도 OK.
- Core가 1~3개로 적은 게 정상. "다 중요해" = "다 평범해" 와 같음.

### 피해야 할 패턴
- 8단계를 한꺼번에 진행하지 않기 — 한 단계씩 검토 후 다음.
- 임의 건너뛰기 금지 — 건너뛰려면 [references/00-orientation.md](references/00-orientation.md) 규칙 충족 + 사용자 동의.
- placeholder만 남기지 않기. 산출물은 실제 내용으로 채워야 함.
- 기존 산출물 덮어쓰기 주의 — 이미 있으면 "덮어쓸까요, 추가할까요?" 확인.

### 비선형성
이 프로세스는 선형이 아닙니다. 새 이벤트 발견 / 가설 변경 / 컨텍스트 추가 시 해당 단계로 돌아가서 갱신.
**2회차 권장**: MVP 한 달 운영 후 Step 2~3부터 짧게 재돌입.

---

## 자주 묻는 질문

**Q. 컨텍스트가 1개로 작아도 Step 5 가 필요한가요?**
A. 정말 1개로 끝날지 한 번 더 확인. 90% 의 경우 1년 안에 2~3개로 갈라집니다.

**Q. 코드 스켈레톤은 어떤 언어 지원되나요?**
A. Java/Kotlin (Spring + Axon 등), TypeScript (NestJS), Python, C# (.NET), Go 등. 명시 요청 시 생성.

**Q. 컨텍스트가 10개 넘으면?**
A. Step 7 에서 Core 2~3개부터 BCC 작성, 나머지는 다음 회차로 미루는 *점진 모드* 권장.

**Q. 기존 EventStorming 결과(Miro/사진)가 있으면?**
A. 인테이크에서 해당 항목 선택 → *import 모드* 진입. 파일을 붙여달라고 요청 후 템플릿 형식으로 정리.

**Q. 학습 목적으로 가볍게 돌리고 싶어요.**
A. 인테이크에서 "학습 목적" 선택. 대부분 단계가 *축약 모드* 로 단축. Step 8은 Aggregate 1개만.

**Q. 설치했는데 `/ddd-starter` 가 인식 안 됩니다.**
A.
1. 경로 확인: `ls "$CLAUDE_PROJECT_DIR/.claude/skills/ddd-starter/SKILL.md"` 가 있어야 함
2. SKILL.md 안 frontmatter의 `name`, `description` 확인
3. Claude Code 재시작 또는 새 세션 열기

---

## 업데이트 · 제거

이 스킬은 프로젝트 저장소의 일부입니다. 수정한 내용은 저장소에 커밋하고, 쓰지 않으려면 `.claude/skills/ddd-starter/` 폴더를 지웁니다.
사용자 작업 디렉토리의 `.ddd/` 산출물에는 영향이 없습니다.

---

## 출처

이 skill은 [ddd-crew/ddd-starter-modelling-process](https://github.com/ddd-crew/ddd-starter-modelling-process) (CC BY-SA 4.0) 의 흐름을 따릅니다. 원 저자 Nick Tune 와 DDD Crew 의 작업물에서 영감을 받았습니다.
`assets/templates/` 의 Bounded Context Canvas · Aggregate Design Canvas 처럼 DDD Crew 자료를 옮기거나 고친 부분은 원 저작물과 같은 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) 을 따릅니다.

각 단계의 디테일은 [references/](references/) 에, 산출물 템플릿은 [assets/templates/](assets/templates/) 에 있습니다.
