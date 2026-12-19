# Big Picture EventStorm

> Step 2 산출물. 도메인에서 일어나는 사건들을 시간 순으로 펼친 결과.

## 스코프
<!-- 어떤 비즈니스 흐름까지 다뤘는지. 예: "신규 가입부터 배송 완료까지" -->


## 이벤트 흐름 (시간 순)

기호:
- 👤 Actor / User action
- 🟧 Domain Event (과거형)
- ⭐ Pivotal Event (도메인 분기점)
- 🔥 Hotspot (의견 갈리거나 모호한 영역)
- 🟪 External system event

```
1. 👤 (예) 고객이 가입 폼을 제출했다
2. 🟧 회원이 등록됐다
3. 🟧 이메일 인증 토큰이 발급됐다
4. 👤 회원이 이메일 인증을 완료했다
5. ⭐ 회원이 활성화됐다
6. 🟧 ...
7. 🔥 (예) 카트가 비워졌다 — 자동 만료 vs 수동, 정책 미정
8. ...
```

## Pivotal Events
<!-- 도메인 색깔이 바뀌는 지점. 보통 2~4개. 서브도메인 경계 후보. -->
- 
- 
- 

## Hotspots (해결 미룬 모호점)
| # | 내용 | 우선순위 |
|---|------|----------|
| 1 |  | 즉시/나중 |
| 2 |  |  |

## External Systems
<!-- 우리 시스템 밖에서 오는 사건들. PG사, 외부 인증, 외부 알림 등. -->
- 
- 

## 시각화 (선택)

```mermaid
sequenceDiagram
    participant U as User
    participant Sys as System
    U->>Sys: ...
```
