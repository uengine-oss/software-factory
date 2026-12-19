# Step 7 — Define

> "Define the roles and responsibilities of each bounded context."

## 이 단계의 한 줄 요약 (초심자용)
**각 바운디드 컨텍스트가 정확히 무엇을 책임지고, 무엇을 입력받고, 무엇을 내보내는지 한 페이지에 정의합니다.** Bounded Context Canvas 라는 표준 양식을 씁니다.

## 누가 참여하나 (Actors)
**구분: 전술적 설계 단계 (Tactical Design) — 컨텍스트별 owner 팀이 *자율적으로* 진행**

여기부터는 단일 회의가 아니라 **컨텍스트마다 따로 회의** 입니다. 컨텍스트 A 를 책임지는 팀과 컨텍스트 B 를 책임지는 팀이 각자 자기 BCC 를 작성합니다.

| 역할 | 책임 |
|------|------|
| **Lead**: 해당 컨텍스트의 Tech Lead / Owner Architect | BCC 초안 작성 + 결정 책임 |
| **Lead**: 시니어 개발자 (해당 컨텍스트) | 구현 관점 채움 |
| **필수 검증자**: 도메인 전문가 | Ubiquitous Language·Business Decisions 가 실제와 맞는지 |
| Support: Product Owner | Inbound/Outbound 의 비즈니스 의미 검증 |
| Support: 인접 컨텍스트의 Tech Lead | Inbound/Outbound 협상 (계약 협상) |

**컨텍스트 간 협상**: 한 컨텍스트의 Outbound 는 다른 컨텍스트의 Inbound 입니다. 두 owner 팀이 *서로* 만나서 메시지 형식을 합의해야 합니다. 한쪽이 일방적으로 결정하면 나중에 깨집니다.

**작은 팀이면**: 같은 사람들이 모자만 바꿔 씁니다. "지금부터 30분은 Ordering 컨텍스트 BCC 작성", "그 다음 30분은 Payment 컨텍스트".

## 바운디드 컨텍스트란? (초심자용 정의)
**같은 도메인 용어가 같은 의미로 통하는 경계.** 예: "주문" 컨텍스트 안에서 '고객' 은 "주문을 한 사람" 이지만, "회원" 컨텍스트 안에서 '고객' 은 "프로필 보유자" 일 수 있다. 같은 단어가 컨텍스트마다 다른 의미를 가질 수 있고, 그 의미가 일관되는 범위가 바운디드 컨텍스트.

## 목적
- 각 컨텍스트의 **책임·입력·출력·정책** 을 명문화.
- 팀 간 인터페이스 협상의 *공식 문서* 가 된다.
- Step 8 (Code) 의 입력. 도메인 모델·테이블·API 가 여기서 도출된다.

## 산출물
컨텍스트마다 1개 파일:
`.ddd/07-bounded-contexts/<context-name>.md` — 템플릿: [assets/templates/07-bounded-context-canvas.md](../assets/templates/07-bounded-context-canvas.md)

## Bounded Context Canvas 구조

Nick Tune 의 표준 BCC 를 따릅니다:

1. **Name** — 컨텍스트 이름 (도메인 용어)
2. **Purpose** — 한 문장 책임
3. **Strategic Classification** — Core / Supporting / Generic (Step 4 결과)
4. **Domain Roles** — 이 컨텍스트가 도메인에서 맡는 역할 (e.g., specification, gateway, analysis, audit)
5. **Inbound Communication** — 들어오는 메시지 (collaborators + message type)
6. **Outbound Communication** — 나가는 메시지
7. **Ubiquitous Language** — 이 컨텍스트의 핵심 용어집
8. **Business Decisions** — 이 컨텍스트가 자율적으로 내리는 비즈니스 결정들 (rule)
9. **Assumptions** — 이 컨텍스트가 의존하는 가정들

## 진행 방식

### 1) 작성 순서 정하기
컨텍스트 목록을 사용자와 본다. 작성 순서:
1. **Core 컨텍스트 먼저** (Step 4 의 분류 활용)
2. 그 다음 Supporting
3. Generic 은 마지막 (혹은 외부 SaaS 라서 BCC 안 만들 수도)

컨텍스트가 5개 넘으면 사용자에게:
> "컨텍스트가 N개네요. 한 번에 다 만들면 산만해질 수 있어요. 가장 중요한 [Core 컨텍스트 이름] 부터 시작하고, 나머지는 어떻게 할까요? (a) 지금 다 같이 / (b) 핵심 2~3개만 지금, 나머지 다음 회차로 / (c) 사용자 선택"

### 2) 각 컨텍스트 인터뷰
컨텍스트 하나를 잡고 다음 질문을 순서대로:

**Purpose**
> "이 컨텍스트의 책임을 한 문장으로 말한다면? '___ 를 책임진다' 형식으로."

**Inbound**
> "이 컨텍스트에 들어오는 메시지/요청은 어디서 오나요? Step 5 의 흐름 참고하세요."

**Outbound**
> "이 컨텍스트가 내보내는 이벤트/요청은 무엇이고, 누구에게 가나요?"

**Ubiquitous Language**
> "이 컨텍스트 안에서 *반드시 한 가지 의미로 쓰여야 하는* 핵심 용어 5~10개를 골라주세요. 각 용어의 정의도 한 줄씩."

**Business Decisions**
> "이 컨텍스트가 *다른 곳에 묻지 않고* 자율적으로 결정하는 비즈니스 규칙은? (예: '주문 컨텍스트는 재고 부족 시 자동으로 대기열에 넣는다')"

**Assumptions**
> "이 컨텍스트가 잘 동작하려면 어떤 가정이 참이어야 하나요? (예: '회원 컨텍스트는 항상 신선한 회원 등급을 제공한다')"

### 3) 검증 질문
작성된 BCC 를 보고:
- 책임이 한 문장에 들어가나? (안 들어가면 컨텍스트가 너무 크다)
- Inbound/Outbound 가 Step 5 의 메시지 흐름과 일치하나?
- Ubiquitous Language 의 용어가 *다른 컨텍스트와 같은 단어이면서 다른 의미* 인 것이 있다면 명시했나?

## 산출물 형식 예시

````markdown
# Bounded Context Canvas — Ordering

## Purpose
주문의 접수, 확정, 변경, 취소를 책임진다.

## Strategic Classification
Supporting (e-commerce 표준 로직, 그러나 비즈니스 운영의 중추)

## Domain Roles
- Specification (주문 조건 검증)
- Audit (주문 이력 보관)

## Inbound Communication
| From | Message | Type |
|------|---------|------|
| User (UI) | PlaceOrder | Command |
| Membership | MemberDeactivated | Event |
| Catalog | PriceChanged | Event |

## Outbound Communication
| To | Message | Type |
|----|---------|------|
| Payment | ChargePayment | Command |
| Fulfillment | OrderConfirmed | Event |
| Analytics (broadcast) | OrderPlaced, OrderCanceled | Event |

## Ubiquitous Language
- **Order**: 한 명의 회원이 한 번에 결제하기로 한 상품들의 묶음
- **Order Line**: 주문 내 상품 한 줄 (상품·수량·당시 가격)
- **Order Status**: Pending → Confirmed → Shipped → Delivered → Closed
- **Order Cancellation**: 확정 전(자유) vs 확정 후(환불 흐름 동반)
- ⚠️ "Customer" 는 여기서 "주문을 한 사람" 의 의미. Membership 컨텍스트의 "회원" 과 다름.

## Business Decisions
- 재고 부족 시 주문 거절 vs 대기: **재고 컨텍스트의 reserve 결과** 에 따라 결정 (자율).
- 주문 변경은 확정 전까지만 허용.
- 부분 취소는 라인 단위로 가능.

## Assumptions
- Catalog 가 OrderPlaced 시점의 가격을 *신선하게* 제공한다.
- Payment 가 ChargePayment 에 대해 60초 안에 응답한다 (실패면 자동 재시도).
````

## 모드 분기
- **풀 모드**: 식별된 모든 컨텍스트에 BCC.
- **점진 모드** (컨텍스트 5개 초과): Core + 핵심 2~3개만 지금, 나머지는 다음 회차.
- **단일 컨텍스트 모드**: 1개 컨텍스트만 있어도 BCC 작성 권장 (책임 명문화 효과).

## 다음 단계로 가기 전 체크리스트
- [ ] 진행하기로 한 컨텍스트들의 BCC 가 모두 작성됐다
- [ ] 각 BCC 의 Inbound/Outbound 가 Step 5 의 메시지 흐름과 일치한다
- [ ] 각 컨텍스트의 Ubiquitous Language 가 적어도 5개 용어를 포함한다
- [ ] *같은 단어가 다른 컨텍스트에서 다른 뜻* 인 경우가 있다면 명시됐다
- [ ] Business Decisions 가 채워졌다 (모두 "다른 컨텍스트가 결정함" 이면 의심 신호 — 책임 빈약)

## 다음 단계 연결 — 누가 이어받나

**Step 7 → Step 8 는 *같은 팀이 그대로* 이어받습니다.** 이 경계에서 사람을 바꾸면 BCC 의 함의가 손실됩니다.

### 멘트 예시
> "각 컨텍스트의 책임이 명문화됐습니다. 이제 마지막 Step 8 — **Code** 로 갑니다. Core 컨텍스트부터 Aggregate Design Canvas 를 만들고, 도메인 모델(엔티티·값 객체·이벤트) 을 코드로 옮길 준비를 합니다.
>
> **참여자는 거의 동일합니다 — 단, 권한이 이동합니다.**
> - 👥 **Lead 가 됨**: **개발자 전 레벨** (BCC 작성자 본인 + 팀원). 코드를 직접 짤 사람이 ADC 도 작성합니다.
> - 👥 **계속**: Tech Lead (패턴·리뷰), 도메인 전문가 (Invariants 검증)
> - 👥 **새로 합류**: QA / Tester (상태 전이·예외 케이스 설계)
> - 선택: 아키텍트 (Aggregate 경계 검토), SRE/운영 (Throughput·일관성 모델 결정 시)
>
> ⚠️ **인수인계 금지 구간**: BCC 작성한 사람이 ADC 도 만들고 코드도 짭니다. 외주·이관 시에는 ADC 까지 같이 만들어서 함께 넘기세요.
>
> 코드 생성까지 원하시는지, 모델 설계(ADC)까지만 원하시는지 정해주세요."
