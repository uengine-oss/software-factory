# Step 4 — Strategize

> "Strategically map out your sub-domains to identify core domains: the parts of the domain which have the greatest potential for business differentiation."

## 이 단계의 한 줄 요약 (초심자용)
**모든 서브도메인이 똑같이 중요한 게 아닙니다. "우리만의 진짜 차별점" 인 도메인 (Core) 과 "있어야 하지만 평범한" 도메인 (Supporting) 과 "그냥 외부 솔루션 쓰면 되는" 도메인 (Generic) 으로 나눕니다.** 그래야 어디에 시간/사람을 쏟을지가 명확해집니다.

## 누가 참여하나 (Actors)
**구분: 전략적 설계 단계 (Strategic Design) — 가장 *경영진* 색채가 강한 단계**

| 역할 | 책임 |
|------|------|
| **Lead**: 비즈니스 의사결정자 (CTO / CPO / Head of Product / 사업 책임자) | "어디에 우리 자원을 쓸 것인가" 결정권 |
| **Lead**: 아키텍트 | 분류 후보 제시 + 외부 솔루션 시장 조사 |
| Support: Product Owner | 로드맵 우선순위 반영 |
| Support: 도메인 전문가 | "차별점이라는데 진짜냐" 검증 |
| 선택: 재무·구매 담당 | Generic 외부 솔루션 비용/계약 |

**왜 경영진이 필요한가**: Core/Supporting/Generic 분류는 *돈과 사람 배분* 결정입니다. "이건 Core 라서 시니어 2명 풀타임" 같은 약속이 따라야 의미가 있습니다. 그 권한 없는 사람들만 모여 분류해봐야 며칠 뒤 우선순위가 뒤집힙니다.

**작은 팀이면**: 창업자가 lead. CTO 가 따로 있으면 둘이 같이.

**개발자만 모여서 하면 안 되는 이유**: 개발자는 "어려운 거 = 중요한 거" 라고 생각하기 쉽지만, *비즈니스 차별점* 은 어려운 거랑 다릅니다. 평범한 CRUD 도 Core 일 수 있고, 화려한 ML 도 Generic 일 수 있습니다.

## 목적
- Core / Supporting / Generic 분류로 **투자 우선순위** 를 정한다.
- Generic 영역은 외부 솔루션·SaaS 로 빨리 해결하고, Core 에 인력·시간을 집중한다.
- Step 7(Define) 에서 어느 컨텍스트에 시간을 쏟을지 결정하는 근거가 된다.

## 산출물
`.ddd/04-core-domain-chart.md` — 템플릿: [assets/templates/04-core-domain-chart.md](../assets/templates/04-core-domain-chart.md)

## 3가지 분류 (사용자에게 풀어서 설명)

| 분류 | 설명 | 예시 |
|------|------|------|
| **Core** | 비즈니스의 차별화가 일어나는 곳. 경쟁사가 못 따라하는 영역. 직접 만들어야 한다. | 넷플릭스의 추천 알고리즘, 우버의 매칭 엔진 |
| **Supporting** | 비즈니스에 꼭 필요하지만 우리만의 차별점은 아닌 곳. 직접 만들지만 화려할 필요는 없다. | 회원 관리, 주문 이력 |
| **Generic** | 어디서나 비슷한 일을 하는 곳. 외부 솔루션·라이브러리·SaaS로 해결 가능. | 결제 (PG), 이메일 발송, 인증 (Auth0) |

## 진행 방식

### 1) Step 3 의 서브도메인 목록 가져오기
`.ddd/03-subdomain-map.md` 를 읽어서 서브도메인 리스트를 본다.

### 2) 사용자에게 분류 질문
각 서브도메인에 대해:
> "[서브도메인 이름] 은 우리가 *경쟁자보다 잘해서 차별화* 되는 곳인가요, 아니면 *있어야 하지만 평범한* 곳, 아니면 *외부 솔루션 사면 그만* 인 곳인가요?"

답이 모호하면:
- **차별점 질문**: "이 도메인을 우리 회사가 직접 만들 때와 외부 SaaS 살 때의 차이를 고객이 *느낄까요?*"
  - 느낀다 → Core
  - 안 느낀다 → Supporting 또는 Generic
- **시장 성숙도 질문**: "이 문제를 푸는 잘 알려진 외부 솔루션이 이미 있나요?"
  - 있고 충분히 좋다 → Generic
  - 있지만 우리가 더 잘할 수 있다 → Supporting 또는 Core
  - 없거나 부족하다 → Supporting/Core (구분은 차별점 질문으로)

### 3) Core Domain Chart 그리기
2축 차트로 시각화:
- X축: **Model Maturity / Business Differentiation** (낮음→높음)
- Y축: **Strategic Importance** (낮음→높음)

각 서브도메인을 점으로 배치. 우상단에 가까울수록 Core, 좌하단에 가까울수록 Generic.

### 4) 의사결정 도출
사용자와 함께 정리:
- **Core 도메인** → 우리 팀 최고 인력이 직접 모델링
- **Supporting** → 내부 개발, 단 화려하지 않게
- **Generic** → 외부 솔루션 후보 리스트 만들기

## 산출물 형식 예시

```markdown
## Core Domain Chart

### 분류 결과

| 서브도메인 | 분류 | 근거 |
|-----------|------|------|
| 추천 엔진 | **Core** | 사용자 체류 시간 결정 요인, 경쟁사 차별점 |
| 주문 | Supporting | 필수지만 평범한 e-commerce 로직 |
| 결제 | Generic | PG사 + 결제 전용 SaaS 검토 |
| 회원 | Supporting | 필수지만 차별점 아님 |
| 인증 | Generic | Auth0 / Cognito 검토 |

### 시각화 (mermaid quadrantChart)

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
    "회원": [0.3, 0.5]
    "결제": [0.2, 0.6]
    "인증": [0.15, 0.4]
```

### 의사결정
- **Core 집중 투자**: 추천 엔진 (시니어 2명 풀타임)
- **Supporting 적정 투자**: 주문, 회원
- **Generic 외부화 검토**: 결제 (Toss Payments), 인증 (Auth0)
```

## 모드 분기
- **풀 모드**: 모든 서브도메인 분류 + 차트.
- **축약 모드** (단일 도메인 / 작은 팀): "이 시스템에서 *진짜 차별점* 인 한 가지는?" 만 묻고 Core 1개 식별 + 나머지는 묶어서 "그 외" 처리.
- **건너뛰기 모드**: 학습/PoC. 다음 단계로.

## 다음 단계로 가기 전 체크리스트
- [ ] 모든 서브도메인이 Core/Supporting/Generic 중 하나로 분류됐다
- [ ] Core 가 *전부* 거나 *없거나* 가 아니다 (모두 Core 는 의심, 모두 Generic 도 의심)
- [ ] Generic 분류된 도메인에 대해 외부 솔루션 후보가 적어도 1개 메모됐다
- [ ] 사용자가 "어디에 사람·시간을 쏟을지" 결정하는 데 도움이 됐다고 동의했다

## 다음 단계 연결 — 누가 이어받나

**Step 4 → Step 5 는 전략에서 사회기술적 영역으로 넘어가는 다리입니다.** 경영진은 일단 빠지고, 기술적 의사결정 비중이 커집니다.

### Step 5 (필수) 진입 시 멘트
> "투자 우선순위가 명확해졌습니다. 이제 Step 5 — **Connect** 로 갑니다. 서브도메인끼리 어떤 메시지·이벤트가 오가는지 그려서, 우리가 만든 분해가 *실제로 동작하는지* 확인합니다.
>
> **여기서 사람이 다시 바뀝니다**. 경영진 역할은 끝났고, 기술 결정자들 시간입니다.
> - 👥 **남고 늘어남**: 아키텍트, Tech Lead, **각 컨텍스트 후보 owner 가 될 시니어 개발자** (새로 합류)
> - 👥 **빠짐**: CTO/CPO 등 경영진 (Step 6 에서 다시 합류해야 할 수도)
> - 검증자로 호출: 도메인 전문가, PO (필요 시)
> - 선택: 플랫폼/인프라 엔지니어 (메시지 브로커·API GW 결정 시)
>
> 시퀀스 다이어그램 그릴 화면 공유하면서 1~2시간 잡으시면 됩니다."

### 컨텍스트 1개라서 Step 5 건너뛸 때
> "도메인이 사실상 1개라서 Step 5 (Connect) 는 건너뜁니다.
> - 팀이 작으면 → Step 7 — **Define** 으로 직행. Tech Lead + 도메인 전문가 + 시니어 개발자 모이면 됩니다.
> - 팀이 크면 → Step 6 — **Organise** 로 가서 EM/VPE 가 팀 매핑부터 합니다."
