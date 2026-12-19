# Step 5 — Connect

> "Connect the sub-domains into a loosely-coupled architecture which fulfills end-to-end business use-cases."

## 이 단계의 한 줄 요약 (초심자용)
**서브도메인끼리 어떤 메시지·이벤트·요청이 오가는지 한 비즈니스 흐름을 따라가며 그려봅니다.** 이걸로 "우리가 나눈 도메인이 실제 일을 해낼 수 있는지" 검증합니다. 못 그리면 분해가 잘못된 신호입니다.

## 누가 참여하나 (Actors)
**구분: 사회기술적 정렬 단계 (Sociotechnical) — 전략과 전술의 다리**

| 역할 | 책임 |
|------|------|
| **Lead**: 아키텍트 / Solution Architect | 통신 패턴(Event/Command/Query) 결정 |
| **Lead**: Tech Lead | 구현 부담·기술적 한계 코멘트 |
| Support: 시니어 개발자 (각 컨텍스트 후보 owner) | 자기 컨텍스트의 입출력 협상 |
| Support: 도메인 전문가 | 비즈니스 케이스 검증 |
| 선택: 플랫폼/인프라 엔지니어 | 메시지 브로커·API 게이트웨이 결정 시 |

**비즈니스 리더는 빠져도 됨**: 여기부터는 기술적 결정의 비중이 커집니다. PO 는 케이스 검증에만 참여하면 충분합니다.

**작은 팀이면**: 아키텍트 모자 쓴 시니어 + 도메인 전문가가 화면 보면서 시퀀스 다이어그램 그린다.

## 목적
- Step 3 에서 나눈 서브도메인들이 **실제 비즈니스 케이스를 처리할 수 있는지** 검증.
- 컨텍스트 간의 **메시지·이벤트·요청** 형태 결정 (event-driven vs request-driven).
- 커플링 위험을 조기에 발견 (한 도메인이 너무 많은 도메인을 알아야 한다 등).
- Step 7 에서 각 컨텍스트의 입출력을 명확히 적을 재료를 준비.

## 산출물
`.ddd/05-message-flow.md` — 템플릿: [assets/templates/05-message-flow.md](../assets/templates/05-message-flow.md)

핵심 비즈니스 케이스 1~3개에 대해 **Domain Message Flow** 다이어그램을 만듭니다.

## 진행 방식

### 1) 비즈니스 케이스 선정
사용자에게:
> "Step 2 에서 본 이벤트 흐름 중에서 *가장 중요한* 비즈니스 케이스 1~3개를 골라주세요. 예: '신규 가입부터 첫 주문 완료까지'."

### 2) 케이스마다 메시지 흐름 그리기
선택한 케이스에 대해, 시간 순으로:
- 누가(어떤 컨텍스트가) 시작했나?
- 어떤 메시지/이벤트/요청을 보냈나?
- 누가(어떤 컨텍스트가) 받아서 어떻게 처리했나?
- 그 결과 어떤 새 메시지가 또 나갔나?

다이어그램은 mermaid sequenceDiagram 으로 표현합니다.

### 3) 메시지 종류 분류
각 메시지를 분류:
- **Event** (도메인 이벤트, 과거형, 발신자가 누가 듣는지 모름)
  - 예: `OrderConfirmed` → 결제 컨텍스트가 들음, 배송 컨텍스트도 들음
- **Command** (명령, 명령형, 특정 대상)
  - 예: `ChargePayment` → 결제 컨텍스트에게 직접 지시
- **Query** (조회, 동기 응답 필요)
  - 예: `GetCustomerCredit` → 회원 컨텍스트에 조회

이 분류가 나중에 통신 패턴(메시지 큐 / REST / RPC) 결정에 직결됩니다.

### 4) 커플링 점검
- 한 컨텍스트가 5개 이상의 다른 컨텍스트와 직접 통신 → **신호등 노란불**. 중개자가 필요할 수도.
- 동기 호출 체인이 길다 (A→B→C→D 가 동시에 응답을 기다린다) → **위험**. 어딘가 비동기화 필요.
- 양방향 동기 의존 → **금지**. 분해를 다시 봐야 한다.

## 산출물 형식 예시

```markdown
## Domain Message Flow

### Case 1: 신규 가입 → 첫 주문 완료

```mermaid
sequenceDiagram
    participant U as User
    participant M as Membership
    participant C as Catalog
    participant O as Ordering
    participant P as Payment
    participant F as Fulfillment

    U->>M: SignUp (Command)
    M-->>U: MemberRegistered (Event)
    M-->>O: MemberActivated (Event)
    U->>C: BrowseProducts (Query)
    U->>O: PlaceOrder (Command)
    O->>C: GetProductDetails (Query)
    O->>P: ChargePayment (Command)
    P-->>O: PaymentConfirmed (Event)
    O-->>F: OrderConfirmed (Event)
    F-->>O: ShipmentStarted (Event)
```

### 메시지 인벤토리

| 메시지 | 종류 | 발신 | 수신 | 비고 |
|--------|------|------|------|------|
| MemberRegistered | Event | Membership | (broadcast) | 인증·마케팅 등 다수 구독 가능 |
| ChargePayment | Command | Ordering | Payment | 동기 |
| PaymentConfirmed | Event | Payment | Ordering | 비동기 OK |
| OrderConfirmed | Event | Ordering | Fulfillment | 비동기 |
| GetProductDetails | Query | Ordering | Catalog | 동기, 캐시 가능 |

### 커플링 우려
- Ordering 이 Catalog/Payment/Fulfillment 3개와 통신 — 허용 범위.
- Payment 가 *동기* 응답 — 외부 PG 호출이라 어쩔 수 없음. 타임아웃/재시도 설계 필요.
```

## 통신 패턴 의사결정 가이드 (사용자에게 알려주기)

| 상황 | 권장 패턴 |
|------|----------|
| 발신자가 누가 들을지 모르고, 즉시 응답이 필요 없다 | **Event (pub/sub)** |
| 특정 컨텍스트에게 작업을 시키고 싶다 | **Command** |
| 즉시 값이 필요하고 신선해야 한다 | **Query (sync)** |
| 즉시 값이 필요하지만 약간 stale OK | **Query (sync) + Cache** 또는 **Event 로 로컬 복제** |

## 모드 분기
- **풀 모드**: 핵심 케이스 2~3개에 대해 메시지 흐름 + 인벤토리 + 커플링 점검.
- **건너뛰기 모드**: 컨텍스트가 사실상 1개일 때. 단, *정말 1개인지* 한 번 더 확인하고 넘긴다.

## 다음 단계로 가기 전 체크리스트
- [ ] 최소 1개 비즈니스 케이스의 메시지 흐름이 다이어그램으로 그려졌다
- [ ] 각 메시지가 Event/Command/Query 중 하나로 분류됐다
- [ ] 양방향 동기 의존이 없다 (있다면 분해를 재검토)
- [ ] 동기 호출 체인 깊이가 3 이하이거나, 깊은 곳에 비동기화 메모가 있다
- [ ] 사용자가 "이 흐름으로 실제 케이스가 처리된다" 라고 동의했다

## 다음 단계 연결 — 누가 이어받나

**Step 5 → Step 6 는 *기술 결정자에서 조직 결정자로* 의 전환입니다.** Step 6 결과는 인사·예산 결정을 함의하므로 권한 있는 사람이 들어와야 합니다.

### Step 6 (필수) 진입 시 멘트
> "도메인 간 통신이 그림으로 잡혔습니다. 이제 Step 6 — **Organise** 로 갑니다. 어떤 팀이 어떤 컨텍스트를 들고 갈지 정하는 단계입니다. 컨텍스트 경계와 팀 경계가 어긋나면 콘웨이 법칙대로 시스템이 다시 뒤섞입니다.
>
> **여기서 *조직 의사결정자* 가 합류해야 합니다.**
> - 👥 **반드시 새로 들어와야 함**: **Engineering Manager / VPE / CTO** — 팀 신설·분리·인원 배치 *결정권자*. 없으면 미팅이 무의미합니다.
> - 👥 **계속 함께**: 아키텍트 (매핑안 제안)
> - 👥 **새로 합류**: Team Lead 들 (자기 팀 인지부하 코멘트)
> - 👥 **빠져도 됨**: 시니어 개발자 (단, owner 후보면 짧게 출석)
> - 선택: People / HR (큰 조직, 채용·이동 협의 시)
>
> EM/VPE 일정부터 잡으세요. 분기 OKR 시즌과 겹치면 일정 잡기 어려울 수 있습니다."

### Step 6 건너뛸 때 (1~3명 1팀 프로젝트)
> "1팀 프로젝트라 Step 6 — Organise 는 짧은 메모만 남기고 (또는 건너뛰고) Step 7 — **Define** 으로 갑니다.
>
> **참여자**: 컨텍스트마다 *그 컨텍스트를 책임질* Tech Lead + 시니어 개발자 + 도메인 전문가(검증). 작은 팀이면 같은 사람이 모자만 바꿔 씁니다."
