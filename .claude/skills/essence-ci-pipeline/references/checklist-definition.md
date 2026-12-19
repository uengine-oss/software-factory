# CI 파이프라인 체크리스트 정의

이 파일은 `/essence-ci-pipeline` skill이 `.essence/practices/ci-pipeline.md` 를 생성할 때 참조하는 상세 정의와 구현 가이드입니다.

---

## Way of Working 알파 체크리스트 항목 설명

### Principles Established (원칙 수립)
개발 방식의 원칙과 자동화 철학이 합의된 상태.

| 체크 항목 | 완료 판단 기준 | 구현 방법 |
|-----------|--------------|----------|
| 개발 원칙과 코딩 표준이 문서화되었다 | CONTRIBUTING.md, 위키 등에 문서가 있음 | README나 docs/에 가이드 작성 |
| CI/CD를 포함한 자동화 철학에 팀이 합의했다 | "모든 커밋은 CI를 통과해야 한다" 같은 합의가 있음 | 팀 회의 또는 GitHub PR 정책 설정 |

### Foundation Established (기반 구축)
CI 도구와 빌드 환경이 준비된 상태.

| 체크 항목 | 완료 판단 기준 | 구현 방법 |
|-----------|--------------|----------|
| CI 도구가 선정되었다 | GitHub Actions / GitLab CI / Jenkins 중 하나 결정 | 팀 투표 또는 인프라 제약 고려 |
| 빌드 도구와 의존성 관리 방식이 결정되었다 | Maven/Gradle/npm/pip 등 결정됨 | 프로젝트 타입에 맞춰 선택 |
| 기본 파이프라인 설정 파일이 작성되었다 | `.github/workflows/ci.yml` 등 파일이 존재함 | 아래 예시 참조 |

**GitHub Actions 기본 예시 (Java/Maven):**
```yaml
# .github/workflows/ci.yml
name: CI
on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main]
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          java-version: '17'
          distribution: 'temurin'
      - run: mvn verify
```

**GitHub Actions 기본 예시 (Node.js):**
```yaml
# .github/workflows/ci.yml
name: CI
on: [push, pull_request]
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: '20'
      - run: npm ci
      - run: npm test
```

### In Use (사용 중)
CI 파이프라인이 실제 개발 흐름에서 실행되는 상태.

| 체크 항목 | 완료 판단 기준 | 확인 방법 |
|-----------|--------------|----------|
| 코드가 커밋/PR될 때마다 CI가 자동으로 실행된다 | GitHub Actions 탭에서 워크플로 실행 내역이 있음 | Actions 탭 확인 |
| 빌드 결과가 팀에게 즉시 통보된다 | PR에 CI 상태 배지가 표시되거나 Slack 알림이 있음 | PR 상태 확인 |

### In Place (정착 완료)
CI가 팀 전체의 개발 문화로 정착된 상태.

| 체크 항목 | 완료 판단 기준 | 확인 방법 |
|-----------|--------------|----------|
| 팀 전체가 CI를 사용하며 실패한 빌드를 즉시 수정한다 | 빌드 실패 시 24시간 이내 수정 관행이 있음 | 최근 실패 이력 확인 |
| CI를 통과하지 않은 코드는 메인 브랜치에 병합되지 않는다 | Branch Protection Rules 설정됨 | GitHub Settings > Branches |
| 파이프라인이 일상적인 개발 흐름에 완전히 정착됨 | 팀원 모두가 CI 없이는 불안해할 정도 | 팀 피드백 |

---

## Software System 알파 체크리스트 항목 설명

### Architecture Selected (아키텍처 선정)
주요 기술 결정이 완료된 상태.

| 체크 항목 | 완료 판단 기준 | 구현 방법 |
|-----------|--------------|----------|
| 주요 기술 리스크를 해결하는 아키텍처가 선정되었다 | 모노리스/마이크로서비스, DB 선택 등 결정됨 | ADR(Architecture Decision Record) 작성 |
| 아키텍처 결정 기록이 존재하거나 팀이 합의했다 | 문서 또는 구두 합의가 있음 | docs/adr/ 폴더에 마크다운으로 기록 |

### Demonstrable (시연 가능)
핵심 아키텍처가 동작하는 코드로 증명된 상태.

| 체크 항목 | 완료 판단 기준 | 확인 방법 |
|-----------|--------------|----------|
| 아키텍처의 핵심 특성이 동작하는 데모로 증명되었다 | PoC 또는 skeleton 앱이 실행됨 | 직접 실행해서 확인 |
| CI에서 빌드가 성공적으로 완료된다 | Actions 탭에 녹색 체크가 있음 | CI 로그 확인 |

### Usable (사용 가능)
주요 기능이 동작하고 테스트로 검증된 상태.

| 체크 항목 | 완료 판단 기준 | 구현 방법 |
|-----------|--------------|----------|
| CI에서 단위 테스트와 통합 테스트가 자동으로 실행된다 | CI 로그에 테스트 실행 결과가 있음 | `mvn test` / `npm test` 를 CI에 포함 |
| 시스템이 주요 사용 시나리오를 실제로 보여줄 수 있다 | 핵심 기능이 E2E로 동작함 | 데모 환경에서 확인 |
| 결함이 빌드를 즉시 실패시키도록 구성되었다 | 테스트 실패 시 CI 전체가 실패함 | exit code 확인 |

### Ready (배포 준비 완료)
프로덕션 배포를 위한 모든 검증이 완료된 상태.

| 체크 항목 | 완료 판단 기준 | 구현 방법 |
|-----------|--------------|----------|
| 시스템이 인수 테스트를 통과했다 | QA/이해관계자가 수락 테스트를 완료함 | 테스트 리포트 확인 |
| CI에서 정적 분석/아키텍처 테스트가 실행된다 | SonarQube, ArchUnit 등이 파이프라인에 포함됨 | CI 단계 확인 |
| 프로덕션 환경에 올릴 수 있는 상태다 | 스테이징 배포 성공 또는 릴리즈 준비 완료 | 배포 스크립트 확인 |

---

## 알파 상태 전진 조건 (AND 조건)

각 상태의 **모든** 체크 항목이 완료되어야 해당 상태로 전진합니다.

```
Way of Working:
  Principles Established (2/2) → Foundation Established (3/3) → In Use (2/2) → In Place (3/3)

Software System:
  Architecture Selected (2/2) → Demonstrable (2/2) → Usable (3/3) → Ready (3/3)
```

---

## 다음 프랙티스 연결

- **CI 파이프라인 완료 후**: Software System:Ready에 도달하면 배포(Operational) 단계
- **관련 스킬**: `/essence-user-story` — 요구사항이 정의되어 있어야 테스트 기준이 나옴
- **보드 갱신**: `/essence-board` — 현재 알파 상태를 Mermaid 차트로 시각화
