# Team Topology

> Step 6 산출물. 컨텍스트 ↔ 팀 매핑 + 팀 간 상호작용.

## 팀 ↔ 컨텍스트 매핑

| 팀 | 유형 | 책임 컨텍스트 | 인원 | 인지 부하 |
|----|------|--------------|------|----------|
| (예) Order Team | Stream-aligned | Ordering, Cart | 4 | 적정 |
| (예) Recommendation Team | Complicated Subsystem | RecommendationEngine | 3 | 높음 (수용 가능) |
| (예) Platform Team | Platform | 내부 K8s, Observability | 5 | 적정 |
| (예) DDD Coach | Enabling | (전팀) | 1 시간제 | - |
|  |  |  |  |  |

## 상호작용 다이어그램

```mermaid
graph LR
    Order -->|X-as-a-Service| PaymentSaaS
    Order -->|Collaboration| Fulfillment
    Member -->|X-as-a-Service| Order
    Recommendation -->|X-as-a-Service| Order
    Platform -.->|X-as-a-Service| Order
    Platform -.->|X-as-a-Service| Member
    DDDCoach -.->|Facilitating| Order
```

## 인지 부하 점검

| 팀 | 현재 평가 | 조치 |
|----|----------|------|
| (예) Order Team | 컨텍스트 2개·서비스 4개 — 한계 근접 | 1명 보강 또는 Cart 분리 |
|  |  |  |

## 향후 시그널 (팀이 커지면 이렇게 변한다)
<!-- 1팀이 1팀 이상으로 커질 때 어느 컨텍스트가 먼저 분리될지 -->
- 
- 
