# Aggregate Design Canvas — <Aggregate Name>

> Step 8 산출물. 한 Aggregate 의 상태·불변식·명령·이벤트·처리량을 한 페이지에 정의.

## Description
<!-- 한 줄 책임. "이 Aggregate 는 ___ 를 표현한다." -->


## State Transitions

```mermaid
stateDiagram-v2
    [*] --> Initial: Create
    Initial --> Active: Activate
    Active --> Closed: Close
    Closed --> [*]
```

## Enforced Invariants
<!-- 이 Aggregate 가 항상 보장하는 규칙. 위반되면 무효 상태. -->
1. 
2. 
3. 

## Corrective Policies
<!-- 규칙 위반·이상 상황 시 보정 정책. (자동 환불, 자동 취소, 재시도 등) -->
- 
- 

## Handled Commands
<!-- 받아 처리하는 명령. 보통 1:1 메서드. -->
- Command1
- Command2
- ...

## Created Events
<!-- 만들어내는 도메인 이벤트. -->
- Event1
- Event2
- ...

## Throughput
- 예상 동시 쓰기: (낮음 / 중간 / 높음)
- 피크 부하: ___ ops/sec
- 동시성 충돌 가능성: 
- 영구성 전략: (RDB / Event Sourcing / Document)

## 외부 의존
<!-- 이 Aggregate 가 동작하려면 어떤 외부 컨텍스트·서비스가 필요한가 -->
- 

## 코드 매핑 노트
<!-- 클래스/메서드/이벤트 이름 매핑. Ubiquitous Language 그대로 사용. -->
- Aggregate Root class: 
- Value Objects: 
- Event class names: 
