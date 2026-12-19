# Step 8 — Code

> "Implement domain models aligned with discovered domains."

## 이 단계의 한 줄 요약 (초심자용)
**바운디드 컨텍스트 안의 핵심 모델을 코드로 옮길 수 있는 형태로 설계합니다.** 핵심은 **Aggregate** (한 트랜잭션 안에서 같이 변해야 하는 객체 묶음) 설계입니다. Aggregate Design Canvas 라는 표준 양식을 씁니다.

## 누가 참여하나 (Actors)
**구분: 전술적 설계·구현 단계 (Tactical Design / Implementation) — 개발팀의 영역**

| 역할 | 책임 |
|------|------|
| **Lead**: 개발자 (전 레벨, 해당 컨텍스트 owner 팀) | Aggregate 설계 + 코드 작성 |
| **Lead**: Tech Lead | 패턴·일관성 가이드, 리뷰 |
| 필수 검증자: 도메인 전문가 | "이 Invariant 가 실제 규칙과 맞나?" 검증 |
| Support: QA / Tester | 상태 전이·예외 경로 테스트 케이스 |
| Support: 아키텍트 | Aggregate 간 경계 검토 (필요 시) |
| 선택: SRE / 운영 | Throughput·일관성 모델 결정 시 |

**도메인 전문가가 다시 필요한 이유**: Aggregate 의 *Invariants* (규칙) 은 실제 비즈니스 규칙입니다. 개발자가 "라인 수량 ≥ 1" 같은 걸 마음대로 정하면 안 되고, "재고가 0 이면 어떻게 되나" 같은 질문에 답할 사람이 필요합니다. 도메인 전문가가 1차로 검증, 나중에 코드 데모로 2차 검증.

**작은 팀이면**: 개발자 + 도메인 전문가(또는 PO) 가 페어로 ADC 작성.

**Step 7 와 8 의 사람이 같아야 하는 이유**: BCC(7) 를 만든 사람이 ADC(8) 도 만들어야 합니다. 다른 팀이 받아 만들면 BCC 의 *함의* 가 손실됩니다. 만약 외주/팀 이관이 필요하면, BCC + ADC 까지 같이 만들어서 함께 넘깁니다.

## 핵심 개념 (초심자용)

| 용어 | 풀이 |
|------|------|
| **Aggregate** | 함께 일관성을 유지해야 하는 객체 묶음. 한 트랜잭션 = 한 Aggregate 수정. 예: Order + OrderLine. |
| **Aggregate Root** | Aggregate 의 대표. 외부에서는 Root 만 직접 만진다. |
| **Entity** | 정체성(ID)을 가진 도메인 객체. |
| **Value Object** | ID 없이 값으로만 식별되는 객체. 예: Money(KRW, 10000). |
| **Domain Event** | 도메인에서 일어난 사실. 과거형. 예: OrderConfirmed. |
| **Invariant** | 항상 참이어야 하는 규칙. 예: "주문 라인 수량은 1 이상". |

## 목적
- Step 7 의 BCC 를 코드 구조로 변환.
- Aggregate 경계를 명시 (어디까지 한 트랜잭션에 들어가나).
- 도메인 이벤트·명령·정책을 코드 인터페이스 후보로 정리.

## 산출물
Aggregate 마다 1개 파일:
`.ddd/08-aggregates/<aggregate-name>.md` — 템플릿: [assets/templates/08-aggregate-design-canvas.md](../assets/templates/08-aggregate-design-canvas.md)

(선택) 실제 코드 스켈레톤: 사용자가 요청 시.

## Aggregate Design Canvas 구조

1. **Name** — Aggregate 이름 (단수 명사, e.g., `Order`)
2. **Description** — 한 줄 책임
3. **State Transitions** — 상태 변화 다이어그램 (e.g., Pending → Confirmed → ...)
4. **Enforced Invariants** — 이 Aggregate 가 항상 보장하는 규칙들
5. **Corrective Policies** — 규칙 위반 시 보정 정책 (e.g., 재고 부족 시 자동 환불)
6. **Handled Commands** — 받아 처리하는 명령들
7. **Created Events** — 만들어내는 도메인 이벤트들
8. **Throughput** — 예상 처리량 (concurrent writes, scale 결정)

## 진행 방식

### 1) Aggregate 후보 식별
Step 7 의 BCC 의 Ubiquitous Language 를 보고 *명사들* 을 추출. 그중에서:
- **정체성이 있고** (ID 필요)
- **상태가 변하며**
- **불변식을 가진** 것들이 Aggregate 후보.

값 객체와 구분: Money, Address 같은 것은 Aggregate 아님 (Value Object).

### 2) Aggregate 경계 결정 (CRITICAL)
경계를 결정하는 두 질문:
- **함께 변해야 하는가?** Yes → 한 Aggregate
- **한 트랜잭션에서 일관성이 필요한가?** Yes → 한 Aggregate

작게 유지하기를 권장: 큰 Aggregate 는 동시성 충돌·메모리 부담·로딩 비용 증가.

**예시 — Order Aggregate**:
- Order (Root) + OrderLine + ShippingAddress (값 객체) → 한 Aggregate ✅
- Order + Customer 는 다른 Aggregate (Customer 는 별도 lifecycle).
- Order + Payment 는 다른 Aggregate, 다른 컨텍스트일 가능성도.

### 3) 사용자에게 채울 질문

**State Transitions**
> "[Aggregate 이름] 의 가능한 상태들과 전이를 적어주세요. 예: Pending → Confirmed → Shipped → Closed."

**Invariants**
> "이 Aggregate 가 *항상* 보장해야 할 규칙은? (위반되면 무효인 상태)"
> 예: "Order 의 totalAmount = sum(line.price * line.qty)", "Confirmed Order 는 라인 추가 불가".

**Commands / Events**
Step 7 의 Inbound/Outbound 를 보고 이 Aggregate 와 관련된 것을 매핑.

**Throughput**
> "예상 동시 쓰기 빈도는? (낮음 / 중간 / 높음) 높으면 Aggregate 를 더 쪼개거나 이벤트 소싱 고려."

### 4) 코드 스켈레톤 생성 (선택)
사용자가 원하면 언어/프레임워크에 맞게 코드 스켈레톤 생성:
- Java/Kotlin (Spring + Axon 등)
- TypeScript (NestJS, 순수)
- Python (DDD-style class)
- C# (.NET)
- Go (struct + method)

생성할 때 BCC + ADC 의 정보를 그대로 매핑:
- Ubiquitous Language → 클래스/속성 이름
- Invariants → 생성자/메서드 안의 검증
- Commands → public method
- Events → 발행할 이벤트 클래스

## 산출물 형식 예시

````markdown
# Aggregate Design Canvas — Order

## Description
한 명의 회원이 한 번에 결제하기로 한 상품 묶음. 접수~종료 라이프사이클 보유.

## State Transitions
```mermaid
stateDiagram-v2
    [*] --> Pending: PlaceOrder
    Pending --> Confirmed: ConfirmOrder (after payment)
    Pending --> Canceled: CancelOrder
    Confirmed --> Shipped: MarkShipped
    Shipped --> Delivered: MarkDelivered
    Delivered --> Closed: CloseOrder
    Confirmed --> Canceled: CancelOrder (with refund)
```

## Enforced Invariants
- totalAmount = Σ(line.price × line.qty)
- 라인 수 ≥ 1
- 같은 productId 는 한 라인에만 (수량으로 합침)
- Confirmed 이후 라인 변경 불가
- Canceled 는 Closed 가 아닌 상태에서만 가능

## Corrective Policies
- 재고 부족 → 주문 거절 (정책: reject) 또는 대기 (정책: backorder) — 컨텍스트 설정값
- 결제 실패 60초 → 자동 Canceled

## Handled Commands
- PlaceOrder (factory)
- AddOrderLine
- RemoveOrderLine
- ConfirmOrder
- CancelOrder
- MarkShipped
- MarkDelivered
- CloseOrder

## Created Events
- OrderPlaced
- OrderLineAdded / Removed
- OrderConfirmed
- OrderCanceled
- OrderShipped
- OrderDelivered
- OrderClosed

## Throughput
- 피크 100 orders/sec, 충돌 발생 가능성 낮음 (Order 별 ID 기준 동시성).
- 라인 변경은 사용자 1명만 — 동시성 거의 없음.
````

## 모드 분기
- **풀 모드**: Core 컨텍스트의 Aggregate 들 + Supporting 의 핵심 Aggregate. 코드는 별도 요청.
- **1-aggregate-only 모드** (학습): Core 의 가장 중요한 Aggregate 하나만.
- **코드 생성 모드**: 사용자가 명시적으로 요청 시. 언어/프레임워크 확인 후 진행.

## 다음 단계로 가기 전 체크리스트 (또는 마무리 체크리스트)
- [ ] 각 Aggregate 의 책임이 한 문장에 들어간다
- [ ] State Transitions 가 그려졌다
- [ ] 최소 2개 이상의 Invariant 가 적혔다
- [ ] Commands/Events 가 BCC 와 일치한다
- [ ] Aggregate 가 너무 크지 않다 (한 번 로드해도 부담 없는 크기)
- [ ] (코드 생성한 경우) 코드의 클래스/메서드 명이 Ubiquitous Language 와 정확히 일치한다

## 8단계 종료 후 처리

마지막 단계가 끝나면 사용자에게 다음을 안내:

```markdown
## DDD Modelling 1차 완료

생성된 산출물:
- .ddd/00-plan.md
- .ddd/01-business-context.md
- .ddd/02-event-storm.md
- .ddd/03-subdomain-map.md
- .ddd/04-core-domain-chart.md (있으면)
- .ddd/05-message-flow.md (있으면)
- .ddd/06-team-topology.md (있으면)
- .ddd/07-bounded-contexts/*.md
- .ddd/08-aggregates/*.md

## 다음에 할 일 (사용자 상황에 맞춰)
1. **이 프로세스는 한 번에 끝이 아닙니다.** 새 이벤트가 발견되거나, 팀이 바뀌거나, 비즈니스 가설이 깨지면 해당 단계로 되돌아옵니다.
2. **2회차 추천**: 한 달 운영 후 다시 Step 2~3 부터 짧게 돌리면 발견 못한 컨텍스트가 드러납니다.
3. **잘 모를 때**: ddd-crew/ddd-starter-modelling-process 의 References 섹션 참고.

## 재방문 시 누가 들어와야 하나
어느 단계로 되돌아가든 *그 단계의 액터* 가 필요합니다:
- Step 2 재방문 (새 이벤트 발견) → 도메인 전문가 + 개발자 다시 한 자리
- Step 4 재방문 (전략 변경) → 경영진 다시 호출
- Step 6 재방문 (팀 변동) → EM/VPE
- Step 7 재방문 (컨텍스트 책임 변경) → 해당 컨텍스트 owner 팀

특정 단계만 살짝 갱신할 거면, *그 단계의 액터만* 짧게 모이면 됩니다. 전체 팀을 모을 필요 없습니다.
```

비선형성 강조: 사용자가 어느 단계 결과든 다시 보고 싶다고 하면 그 reference 로 돌아가서 갱신합니다.
