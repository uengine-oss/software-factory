# Step 6 — Organise

> "Organise autonomous teams that are optimised for fast flow and aligned with context boundaries."

## 이 단계의 한 줄 요약 (초심자용)
**우리가 나눈 컨텍스트들을 어떤 팀이 책임질지 정합니다.** 한 팀이 너무 많은 컨텍스트를 떠안으면 병목, 한 컨텍스트를 여러 팀이 나눠 가지면 충돌. Team Topologies 의 4가지 팀 유형을 빌려 정리합니다.

## 누가 참여하나 (Actors)
**구분: 사회기술적 정렬 단계 (Sociotechnical) — *조직 의사결정* 권한이 필요한 단계**

| 역할 | 책임 |
|------|------|
| **Lead**: Engineering Manager / VPE / CTO | 팀 신설·분리·인원 배치 *결정권* |
| **Lead**: 아키텍트 | 컨텍스트 ↔ 팀 매핑안 제안 |
| Support: Team Lead 들 | 자기 팀 인지부하 현실 코멘트 |
| Support: People / HR (큰 조직) | 채용·이동·역할 협의 |
| Support: Product Owner | 로드맵과의 정합성 |

**왜 EM/VPE 가 lead 인가**: 이 단계 결과물은 "X 팀에 2명 더 보낸다", "Y 컨텍스트는 새 팀이 만든다" 같은 *인사 결정* 을 함의합니다. 아키텍트나 PO 가 혼자 결정해봐야 실행이 안 됩니다.

**1~3명 팀이면**: 이 단계 사실상 생략. 단, "팀이 6명 넘어가는 시점에 어느 컨텍스트가 먼저 분리될지" 만 메모.

**큰 조직이면**: 이 단계의 결정은 분기·반기 단위 OKR/예산에 묶입니다. 시간을 충분히 잡고 진행.

## 왜 중요한가 (콘웨이 법칙)
> "조직 구조는 그것이 만드는 시스템 구조와 닮는다."

아무리 깔끔하게 컨텍스트를 나눠도, 팀 경계가 그것과 어긋나면 시간이 지나면서 코드 경계도 흐려집니다. 그래서 컨텍스트 ↔ 팀 매핑은 아키텍처의 일부입니다.

## 목적
- 각 컨텍스트의 owner 팀을 결정.
- 팀 간 상호작용 패턴(협업/X-as-a-Service/Facilitating)을 정의.
- 인지 부하 (cognitive load) 가 큰 팀을 식별해 재배치.

## 산출물
`.ddd/06-team-topology.md` — 템플릿: [assets/templates/06-team-topology.md](../assets/templates/06-team-topology.md)

## Team Topologies 4가지 팀 유형 (초심자용 풀이)

| 유형 | 한 줄 설명 | 예시 |
|------|-----------|------|
| **Stream-aligned** | 비즈니스 흐름 하나를 끝까지 책임지는 팀 | "주문 팀", "결제 팀" |
| **Enabling** | 다른 팀의 역량 끌어올리는 팀 (코칭/표준화) | "DDD 코칭 팀", "Cloud Enablement 팀" |
| **Complicated Subsystem** | 깊은 전문성이 필요한 부분을 떼어 맡는 팀 | "추천 알고리즘 팀", "암호화 팀" |
| **Platform** | 다른 팀이 쓰는 내부 플랫폼·도구 제공 팀 | "내부 K8s 플랫폼", "사내 인증 플랫폼" |

## 상호작용 모드 3가지

| 모드 | 의미 | 언제 |
|------|------|------|
| **Collaboration** | 두 팀이 한 동안 같이 일함 | 새 컨텍스트 만들 때, 경계 모호할 때 |
| **X-as-a-Service** | 한 팀이 API/서비스로 제공, 다른 팀은 사용자 | 안정된 컨텍스트 간 일반 관계 |
| **Facilitating** | 한 팀이 다른 팀을 도와주고 빠짐 | Enabling 팀의 일반 모드 |

## 진행 방식

### 1) Step 3 의 서브도메인 + Step 4 의 분류 가져오기
`.ddd/03-subdomain-map.md` + `.ddd/04-core-domain-chart.md` 를 읽는다.

### 2) 현재 팀 구성 묻기
사용자에게:
> "현재 (또는 계획 중인) 팀이 몇 개이고, 각 팀의 인원·전문성·이미 책임지는 영역은 어떻게 되나요?"

### 3) 매핑 안 만들기
각 서브도메인/컨텍스트에 owner 팀을 매핑. 규칙:
- **Core 도메인** → Stream-aligned 팀, 최고 인력
- **Generic 도메인** → 가능하면 외부 서비스 사용 (전담 팀 안 만들기)
- **복잡한 전문 영역 (예: 추천 알고리즘)** → Complicated Subsystem 팀
- 한 팀이 컨텍스트 **3개 이상** 책임지면 → 인지 부하 점검

### 4) 상호작용 모드 결정
Step 5 의 메시지 흐름을 보면서 팀 간 관계 결정. 예:
- 주문 팀 ↔ 결제 팀: X-as-a-Service (결제는 API로 제공)
- 주문 팀 ↔ 배송 팀: Collaboration (지금 새로 만드는 중)
- 플랫폼 팀 ↔ 모든 팀: X-as-a-Service

### 5) 인지 부하 점검 (CRITICAL)
각 팀에게 "다음을 다 머리에 담을 수 있나?" 질문:
- 책임지는 코드 (몇 만 라인?)
- 책임지는 도메인 지식 (몇 개 서브도메인?)
- 책임지는 운영 (몇 개 서비스를 24/7 봐야 하나?)

너무 크면 **Platform 팀이 인프라 일부를 떼가거나 / Enabling 팀이 학습 비용 줄여주거나 / 컨텍스트를 더 쪼개거나** 해서 줄인다.

## 산출물 형식 예시

```markdown
## Team Topology

### 팀 ↔ 컨텍스트 매핑

| 팀 | 유형 | 책임 컨텍스트 | 인지 부하 |
|----|------|--------------|----------|
| Order Team | Stream-aligned | Ordering, Cart | 적정 |
| Member Team | Stream-aligned | Membership, Authentication(외부와 연계) | 적정 |
| Recommendation Team | Complicated Subsystem | RecommendationEngine | 높음 (수용 가능) |
| Platform Team | Platform | (내부 K8s, Observability) | 낮음 |
| DDD Coach (시간제) | Enabling | (전팀) | - |

### 팀 간 상호작용

```mermaid
graph LR
    Order -->|X-as-a-Service| Payment_SaaS
    Order -->|Collaboration| Fulfillment
    Member -->|X-as-a-Service| Order
    Recommendation -->|X-as-a-Service| Order
    Platform -.->|X-as-a-Service| Order
    Platform -.->|X-as-a-Service| Member
    DDD_Coach -.->|Facilitating| Order
    DDD_Coach -.->|Facilitating| Member
```

### 이슈/메모
- Order 팀 3명인데 Cart 도 같이 봐서 인지 부하 큼. 다음 분기 1명 보강 또는 Cart 분리 검토.
- Recommendation Team 은 ML 전문성 필요해서 Complicated Subsystem 으로 둠.
```

## 모드 분기
- **풀 모드**: 위 5단계.
- **축약 모드** (4~10명 한 팀): 팀 유형 분류는 의미 없음. 대신 "이 안에서 역할 분담" 만 정리. Backend lead / Domain expert / Tester 같은 역할 매핑.
- **건너뛰기 모드** (1~3명 한 팀): 짧은 메모만. "현재 1팀 N명이라 X 컨텍스트들을 다 들고 있음. 팀이 커지면 이 단계 다시 돌아오세요" 라고 향후 시그널 적어둔다.

## 다음 단계로 가기 전 체크리스트
- [ ] 모든 식별된 컨텍스트에 owner 팀이 매핑됐다 (없으면 "TBD" 라도 표시)
- [ ] 한 팀이 너무 많은 컨텍스트를 들고 있지 않다 (또는 그 인지 부하를 인지하고 있다)
- [ ] 팀 간 상호작용 모드가 적어도 핵심 관계에 대해 명시됐다
- [ ] Core 도메인의 owner 팀이 명확하다

## 다음 단계 연결 — 누가 이어받나

**Step 6 → Step 7 는 *조직 결정자에서 컨텍스트별 owner 팀으로* 의 전환입니다.** Step 6 까지가 한 회의실 안의 의사결정이었다면, Step 7 부터는 *컨텍스트마다 따로* 진행됩니다.

### 멘트 예시
> "팀 토폴로지 정리 완료. 이제 Step 7 — **Define** 으로 갑니다. 각 바운디드 컨텍스트의 책임·입출력·규칙·언어를 Bounded Context Canvas 한 페이지로 정의합니다. 컨텍스트가 여러 개라면 Core 부터 시작합니다.
>
> **여기부터는 회의가 *컨텍스트 단위로* 쪼개집니다.**
> - 👥 **빠짐**: EM/VPE/CTO (Step 6 에서 결정한 매핑이 입력)
> - 👥 **각 컨텍스트마다 Lead 가 됨**: 그 컨텍스트의 owner 팀의 **Tech Lead**
> - 👥 **컨텍스트 owner 팀의 시니어 개발자** (구현 관점)
> - 👥 **필수 검증자**: 도메인 전문가 (Ubiquitous Language·Business Decisions 검증)
> - 👥 **인접 컨텍스트 owner Tech Lead** — 컨텍스트 간 메시지 *계약 협상* 을 위해 짧게 합류
>
> 큰 조직이면 컨텍스트마다 1~2시간 짜리 세션을 *컨텍스트 owner 팀이 각자* 잡습니다. 한 큰 워크샵으로 하지 마세요 — 분산이 핵심입니다."
