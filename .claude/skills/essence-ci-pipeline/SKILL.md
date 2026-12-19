---
name: essence-ci-pipeline
description: Essence 커널 기반의 CI 파이프라인 구축 프랙티스. "CI 파이프라인", "지속적 통합", "continuous integration", "CI/CD", "자동 빌드", "자동 테스트", "빌드 파이프라인", "/essence-ci-pipeline", "/essence:ci-pipeline", "Way of Working 알파", "Software System 알파", "시스템 테스트 완료" 등의 표현이 있을 때 트리거. Software System 알파와 Way of Working 알파의 상태를 체크리스트 기반으로 추적하고 .essence/essence-board.md를 자동으로 업데이트합니다.
---

# Essence CI Pipeline Practice

OMG Essence 커널의 **Software System** 알파와 **Way of Working** 알파를 CI 파이프라인 구축 프랙티스를 통해 체계적으로 추적하는 skill입니다.

이 skill의 핵심 책임:
1. 현재 작업 디렉토리의 `.essence/practices/ci-pipeline.md` 체크리스트를 생성하거나 불러온다.
2. 사용자와 함께 각 체크리스트 항목을 검토하고 완료 여부를 업데이트한다.
3. 체크 완료 시 어떤 Essence 알파 상태가 전진했는지 알려준다.
4. 실제 CI 파이프라인 설정을 도와주는 구체적인 가이드를 제공한다.
5. `/essence-board` skill을 안내하여 보드를 갱신할 수 있도록 유도한다.

---

## Essence 알파 매핑

이 프랙티스는 아래 2개 알파의 상태를 진전시킵니다:

| 알파 | 전진 가능한 상태 |
|------|----------------|
| **Way of Working** | Principles Established → Foundation Established → In Use → In Place |
| **Software System** | Architecture Selected → Demonstrable → Usable → Ready |

---

## 진입 패턴

### A. 처음 시작 (`/essence-ci-pipeline`, "CI 파이프라인 체크리스트")

1. `.essence/practices/ci-pipeline.md` 파일이 있는지 확인한다.
2. 없으면 [references/checklist-definition.md](references/checklist-definition.md) 를 읽어 체크리스트 파일을 생성한다.
3. 현재 체크 상태를 요약해서 사용자에게 보여준다.
4. 미완료 항목부터 함께 검토한다.

### B. 실제 CI 설정 도움 요청 ("GitHub Actions 설정해줘", "CI 설정 방법 알려줘")

1. `.essence/practices/ci-pipeline.md` 를 읽어 현재 상태를 파악한다.
2. [references/checklist-definition.md](references/checklist-definition.md) 에서 해당 항목의 구현 가이드를 참조한다.
3. 현재 프로젝트의 언어/프레임워크에 맞는 CI 설정 예시를 제공한다.
4. 설정 완료 후 체크박스를 업데이트할지 사용자에게 묻는다.

### C. 항목 완료 보고 ("빌드 자동화 완료됐어", "테스트 CI 연동했어")

1. `.essence/practices/ci-pipeline.md` 를 읽어 현재 상태를 파악한다.
2. 사용자 발언에 해당하는 체크리스트 항목을 확인하고 업데이트한다.
3. 해당 항목이 어떤 알파 상태 전진을 의미하는지 알려준다.

### D. 상태 조회 ("어디까지 완료됐어?", "CI 진행 상황")

1. `.essence/practices/ci-pipeline.md` 를 읽어 체크 현황을 요약한다.
2. 각 알파(Software System, Way of Working)의 현재 달성 상태를 명시한다.

---

## 진행 루프

### Step 1: 파일 상태 점검
`.essence/practices/ci-pipeline.md` 파일이 있으면 Read로 읽는다. 없으면 아래 템플릿으로 생성한다.

```markdown
# CI 파이프라인 프랙티스 체크리스트
<!-- practice: ci-pipeline -->

## Way of Working 알파

### 상태: Principles Established
- [ ] 개발 원칙과 코딩 표준이 문서화되었다 (예: 코드 리뷰 가이드, 브랜치 전략)
- [ ] CI/CD를 포함한 자동화 철학에 팀이 합의했다

### 상태: Foundation Established
- [ ] CI 도구(GitHub Actions, Jenkins, GitLab CI 등)가 선정되었다
- [ ] 빌드 도구와 의존성 관리 방식이 결정되었다
- [ ] 기본 파이프라인 설정 파일이 작성되었다

### 상태: In Use
- [ ] 코드가 커밋/PR될 때마다 CI 파이프라인이 자동으로 실행된다
- [ ] 빌드 결과(성공/실패)가 팀에게 즉시 통보된다

### 상태: In Place
- [ ] 팀 전체가 CI 파이프라인을 사용하며 실패한 빌드를 즉시 수정한다
- [ ] CI를 통과하지 않은 코드는 메인 브랜치에 병합되지 않는다
- [ ] 파이프라인이 팀의 일상적인 개발 흐름에 완전히 정착되었다

## Software System 알파

### 상태: Architecture Selected
- [ ] 주요 기술 리스크를 해결하는 아키텍처가 선정되었다
- [ ] 아키텍처 결정 기록(ADR)이 존재하거나 팀이 구두로 합의했다

### 상태: Demonstrable
- [ ] 아키텍처의 핵심 특성이 동작하는 데모로 증명되었다
- [ ] CI에서 빌드가 성공적으로 완료된다

### 상태: Usable
- [ ] CI에서 단위 테스트와 통합 테스트가 자동으로 실행된다
- [ ] 시스템이 주요 사용 시나리오를 실제로 동작하여 보여줄 수 있다
- [ ] 결함이 빌드를 즉시 실패시키도록 구성되었다

### 상태: Ready
- [ ] 시스템이 인수 테스트(Acceptance Test)를 통과했다
- [ ] CI에서 아키텍처 검증(정적 분석, 아키텍처 테스트)이 실행된다
- [ ] 배포 준비가 완료되어 프로덕션 환경에 올릴 수 있는 상태다
```

### Step 2: 현재 상태 요약 제시
체크 현황을 파악해 아래 형식으로 제시한다:

```
🔧 CI 파이프라인 프랙티스 현황
━━━━━━━━━━━━━━━━━━━━━━━━━━
Way of Working: Principles Est. ✅ → Foundation Est. ✅ → In Use ⬜ → In Place ⬜
Software System: Arch. Selected ✅ → Demonstrable ✅ → Usable ⬜ → Ready ⬜

미완료 항목 5개가 남아 있습니다.
```

### Step 3: 구체적 실행 가이드 제공
미완료 항목을 단순히 체크 여부만 묻지 말고, 실제 구현을 도와준다:

- "GitHub Actions를 사용하신다면, `.github/workflows/ci.yml` 파일을 만들어 드릴까요?"
- "현재 프로젝트 언어가 무엇인가요? (Java/Node.js/Python 등) 맞춤 설정을 제공합니다."
- 프로젝트 루트에 CI 설정 파일이 있으면 현재 설정을 읽어 개선점을 제안한다.

### Step 4: 알파 상태 전진 알림
어떤 상태의 모든 체크박스가 완료되면:
```
🎉 Way of Working 알파가 "In Use" 상태로 전진했습니다!
다음 목표: In Place (팀 전체 정착)
```

### Step 5: 보드 갱신 안내
체크 변경이 있으면 항상 마지막에 안내한다:
```
💡 `/essence-board` 를 실행하면 에센스 보드가 최신 상태로 갱신됩니다.
```

---

## CI 설정 예시 제공 규칙

사용자가 CI 설정을 처음 구축하는 경우, 아래 기준으로 도움을 제공한다:

1. **프로젝트 언어 파악**: `package.json`, `pom.xml`, `build.gradle`, `requirements.txt`, `Cargo.toml` 등을 확인한다.
2. **CI 플랫폼 파악**: `.github/`, `.gitlab-ci.yml`, `Jenkinsfile` 등을 확인한다.
3. **현재 테스트 유무 파악**: 테스트 파일이나 테스트 명령이 있는지 확인한다.
4. 파악된 정보로 실제 동작하는 CI 설정 파일을 제안한다.

---

## 파일 저장 규칙

- 체크리스트: `.essence/practices/ci-pipeline.md` (현재 작업 디렉토리 기준)
- `.essence/` 폴더가 없으면 자동 생성한다.
- 기존 파일이 있으면 덮어쓰지 않고 체크박스 상태만 업데이트한다.

---

## 절대 하지 말 것

- 사용자 확인 없이 체크박스를 완료(`[x]`)로 표시하지 않는다.
- CI 파이프라인이 실제로 동작한다는 증거 없이 "In Use" 상태로 표시하지 않는다.
- 테스트가 없는 프로젝트에 "Usable" 체크박스를 완료로 표시하지 않는다.
- 추상적인 설명만 하고 구체적인 설정 파일 예시 없이 끝내지 않는다.
