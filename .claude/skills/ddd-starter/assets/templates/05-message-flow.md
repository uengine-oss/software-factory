# Domain Message Flow

> Step 5 산출물. 서브도메인 간 메시지/이벤트/요청 흐름.

## 다룬 비즈니스 케이스
- [ ] (예) 신규 가입 → 첫 주문 완료
- [ ] 
- [ ] 

## Case 1: <케이스 이름>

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
    U->>O: PlaceOrder (Command)
    O->>C: GetProductDetails (Query)
    O->>P: ChargePayment (Command)
    P-->>O: PaymentConfirmed (Event)
    O-->>F: OrderConfirmed (Event)
```

### Case 1 메시지 인벤토리
| 메시지 | 종류 | 발신 | 수신 | 비고 |
|--------|------|------|------|------|
| MemberRegistered | Event | Membership | (broadcast) |  |
| ChargePayment | Command | Ordering | Payment | 동기 |
| PaymentConfirmed | Event | Payment | Ordering |  |
| OrderConfirmed | Event | Ordering | Fulfillment | 비동기 |

## 커플링 우려 / 결정

| 항목 | 평가 | 조치 |
|------|------|------|
| (예) 동기 호출 깊이 | A→B→C 3단 | C 를 비동기로 — Event 로 변경 검토 |
| (예) 양방향 동기 의존 | 없음 ✅ | - |
| (예) 한 컨텍스트가 5+ 와 통신 | 없음 ✅ | - |

## 통신 패턴 의사결정

| 메시지 | 패턴 | 이유 |
|--------|------|------|
| OrderConfirmed | Event (pub/sub) | 듣는 컨텍스트 변할 수 있음, 즉시 응답 불필요 |
| ChargePayment | Command + 동기 | PG 응답 받아야 다음 진행 |
| GetProductDetails | Query + 캐시 | 가격은 약간 stale OK, 부하 줄이기 |
