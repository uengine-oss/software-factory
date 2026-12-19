# OpenSpec 스펙 반영

규칙의 원본은 스펙 저장소(`<YOUR_SPEC_REPO>`)의 `openspec/config.yaml` 이다. 없으면 `openspec init` 뒤 아래 요점을 `context:` · `rules.specs` 에 적어 둔다. 쓰기 전에 `context:` 와 `rules.specs` 를 다시 읽는다. 요점은 다음과 같다.

- **모두 한국어로 쓴다.** 원문으로 두는 것은 `### Requirement:` / `#### Scenario:` 접두어, API 경로, HTTP method, 필드명, 이벤트명, enum 값, 설정 키, 환경변수,
  SQL 키워드, 테스트 ID 뿐이다. SHALL/MUST 는 한국어 문장 안에서만 쓴다.
- **구현 요약이 아니라 외부에 보장하는 계약을 쓴다.** 함수명, 클래스명, 모듈 경로, 라인 번호는 쓰지 않는다.
- **폴더명**은 `<microservice>_<feature>`(lowercase kebab)로 짓는다. 화면에서 시작한 변경도 연결된 백엔드 서비스 이름을 쓴다. `ui`, `page`, `component`, `frontend` 를 이름에 넣지 않는다.
- **spec.md 하나가 E2E 묶음 하나**가 되게 범위를 잡는다. E2E 산출물은 `openspec/specs/<id>/e2e/` 에, DOCX 매뉴얼은 `…/docs/` 에 둔다.

## 어디서 쓰나

```bash
S=<YOUR_WORKSPACE>/<YOUR_SPEC_REPO>; B=<스펙 기준 브랜치>        # 보통 origin/main
git -C $S fetch origin
git -C $S worktree add <scratch>/spec-wt -b docs/<feature>-spec $B
# 쓰고 → 커밋 → git -C <scratch>/spec-wt push -u origin docs/<feature>-spec    (기능 브랜치만, force 금지)
```

다른 작업 브랜치가 걸려 있는 로컬 checkout 에서는 커밋하지 않는다.
형식 본보기는 스펙 저장소에 이미 있는 스펙 가운데 E2E 증거까지 갖춘 것 하나를 골라 정해 둔다(`openspec/specs/<본보기>/`).
스펙 저장소에 OpenSpec 스킬(`openspec-propose` · `openspec-apply-change` · `openspec-sync-specs` 등)이 설치돼 있으면 큰 변경은 그 절차를 쓴다.

## spec.md 견본

```markdown
# 에이전트 행위 가드레일

## Purpose

AI 비서가 사람 대신 메일 발송·결제·구매 승인·출시 같은 일을 할 때, 회사가 정한 정책이 그 행위를 자동 실행·실행 후 기록·사전 승인·차단
가운데 하나로 판단하고, 그 판단과 결과를 원장에 남긴다. 사람은 승인이 필요한 일만 보고, 나머지는 기록으로 감사한다.

## Requirements

### Requirement: 행위 판단은 가장 엄격한 정책을 따른다

시스템은 한 행위에 여러 정책이 걸리면 가장 엄격한 결정(차단 > 사전 승인 > 실행 후 기록 > 자동 실행)을 따라야 한다(SHALL).
판단 결과에는 걸린 정책의 `id`·`category`·`decision` 과 승인자 역할을 함께 돌려준다.

#### Scenario: 외부 메일에 개인정보가 3건 들어 있음

- **WHEN** 사용자가 외부 주소로 개인정보 3건이 들어 있는 메일 발송을 요청한다
- **THEN** 메일은 발송되지 않고 `require_approval` 판단과 승인자 역할 "개인정보 책임자" 가 기록된다
- **AND** 그 역할의 담당자에게만 승인 카드가 보인다

#### Scenario: 개인정보 50건 이상은 어디로든 막음

- **WHEN** 사용자가 개인정보 50건 이상이 들어 있는 메일을 보내려 한다
- **THEN** 판단은 `deny` 이고 승인 요청도 만들어지지 않는다
```

- Requirement 마다 Scenario 를 하나 이상 둔다. 경계값 사례(회귀 JSON)를 Scenario 로 옮긴다. 대표적인 것만 옮기고, 나머지는 e2e README 표에서 사례 파일을 가리킨다.
- 오류 계약도 Scenario 로 쓴다. 예: 403·404·409·429 와 사용자에게 보이는 문구.
- 측정값(지연, 비용)은 `## 성능·비용 제약` 같은 짧은 절에 적는다. 측정 스크립트 이름은 e2e README 에 둔다.

## e2e/README.md 견본

```markdown
# E2E — <service>_<feature>

<한 문단: 무엇을 실제로 확인하는가, 어떤 환경에서>

```bash
cd <YOUR_WORKSPACE>/<YOUR_PRODUCT_REPO>-<feature>/server && node --test test/<x>.test.js test/<x>-regression.test.js
node test/<x>.e2e.mjs        # 서버 :879x 가 떠 있어야 함 (API_URL)
```

실행 환경: 로컬 DB(Docker) + 서버 소스 실행(:879x) + <그 밖의 서비스>.

## 시나리오 ↔ 증거 (`results/`)

| 스펙 시나리오 | 시험 | 증거 |
|---|---|---|
| 외부 메일에 개인정보가 3건 들어 있음 | `agentic-cases.json` "외부 메일 + 개인정보 3건", E2E 2단계 | `results/regression.txt`, 영상 `XXXXXXXXXXX` 0:42 |
```

- 시험 출력은 `tee results/<name>.txt` 로 남긴다. 화면 증거는 녹화 프레임 PNG(`results/NN-<장면>.png`)로 둔다. 개인정보와 키가 보이는 프레임은 넣지 않는다.

## 변경 묶음 (설계가 클 때)

`openspec/changes/<service>-<feature>/` 에 `proposal.md`(목적·사용자 가치·영향 범위는 서비스/화면/API 수준), `design.md`, `tasks.md`(체크리스트)를 둔다.
Capabilities 에는 위 스펙 ID 를 쓴다. 제품 저장소 CHANGELOG 에서는 "설계 `<YOUR_SPEC_REPO>` `openspec/changes/<service>-<feature>`" 로 가리킨다.
