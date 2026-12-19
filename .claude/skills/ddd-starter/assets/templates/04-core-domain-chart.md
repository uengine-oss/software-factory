# Core Domain Chart

> Step 4 산출물. 서브도메인을 Core / Supporting / Generic 으로 분류한 결과.

## 분류 결과

| 서브도메인 | 분류 | 근거 (왜 이렇게 분류했나) |
|-----------|------|-------------------------|
| (예) 추천 엔진 | **Core** | 체류 시간 결정 요인, 경쟁사 차별점 |
| (예) 주문 | Supporting | 필수지만 평범한 e-commerce 로직 |
| (예) 결제 | Generic | PG + 결제 SaaS 검토 (Toss/Stripe) |
|  |  |  |
|  |  |  |

## 시각화

```mermaid
quadrantChart
    title Core Domain Chart
    x-axis "Low Differentiation" --> "High Differentiation"
    y-axis "Low Importance" --> "High Importance"
    quadrant-1 Core
    quadrant-2 Strategic Supporting
    quadrant-3 Generic
    quadrant-4 Tactical Supporting
    "추천 엔진": [0.9, 0.95]
    "주문": [0.4, 0.7]
    "결제": [0.2, 0.6]
```

## 의사결정

### Core 집중 투자
<!-- 누가, 어느 정도 인력으로, 무엇을 만드나 -->
- 

### Supporting 적정 투자
<!-- 내부 개발하되 화려하지 않게 -->
- 

### Generic 외부화
<!-- 후보 SaaS / 라이브러리 -->
| 도메인 | 후보 솔루션 | 결정 시기 |
|--------|------------|----------|
|  |  |  |
|  |  |  |
