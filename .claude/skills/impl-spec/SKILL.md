---
name: impl-spec
description: 구현 완료된 코드베이스를 분석하여 아키텍처 다이어그램(Mermaid 클래스·시퀀스), API 레퍼런스, 데이터 흐름, 파일 구조를 포함한 개발자용 구현 명세 MD 파일을 생성합니다. "구현 문서 만들어", "아키텍처 문서", "기술 스펙 MD", "클래스 다이어그램 그려줘", "시퀀스 다이어그램", "연동 문서", "INTEGRATION.md", "/impl-spec", "구현 결과 문서화", "API 명세서" 등의 표현이 있을 때 트리거. 코드를 읽고 Mermaid 다이어그램을 포함한 마크다운 명세서를 {프로젝트루트}/INTEGRATION.md (또는 지정된 파일명)에 생성합니다.
---

# Implementation Spec Skill

구현이 완료된 코드베이스를 분석하여 **개발자·운영자용 구현 명세 마크다운**을 자동으로 생성하는 skill입니다.
Mermaid 클래스 다이어그램·시퀀스 다이어그램을 포함하며, 코드에서 직접 추출한 사실 기반 문서를 작성합니다.

---

## 생성하는 문서 구조

```markdown
# {시스템명} — 아키텍처 및 구현 문서

## 1. 배경 및 목표        — Before/After 비교
## 2. 전체 아키텍처       — ASCII 또는 Mermaid flowchart
## 3. 클래스 다이어그램   — Mermaid classDiagram (컴포넌트별)
## 4. 시퀀스 다이어그램   — 주요 흐름마다 Mermaid sequenceDiagram
## 5. 신규 컴포넌트 상세  — 파일별 역할, 핵심 코드 인용
## 6. 기존 컴포넌트 연동  — 변경 사항만 기술
## 7. API 레퍼런스        — 엔드포인트 표 + 요청/응답 예시
## 8. 파일 구조           — 신규 추가 파일 트리 (★ 표시)
## 9. 설정 및 환경변수    — 변수 표
## 10. 실행 방법          — 단계별 커맨드
## 11. 트러블슈팅         — 알려진 이슈 + 해결 방법
## 변경 이력              — 날짜별 작업 요약
```

---

## 다이어그램 작성 가이드

### 클래스 다이어그램 (`classDiagram`)

각 핵심 모듈/클래스마다 작성한다. 파일을 읽어 실제 메서드·속성을 추출할 것.

```mermaid
classDiagram
    class MyService {
        -_client : HttpClient
        -_db     : StateDB
        +process(input: str) dict
        -_validate(data) bool
    }
    class HttpClient {
        +get(path, params) Response
        +post(path, data) Response
    }
    MyService --> HttpClient : uses
    MyService --> StateDB    : persists
```

**규칙**:
- private 멤버: `-` 접두사 (Python의 `_` 메서드, PHP의 `private`)
- public 메서드: `+` 접두사
- 관계: `-->` (사용), `..>` (간접/이벤트), `<|--` (상속)
- DB, 외부 서비스는 `<<database>>`, `<<external>>` 스테레오타입 표시

### 시퀀스 다이어그램 (`sequenceDiagram`)

주요 비즈니스 흐름마다 1개씩 작성한다. 코드의 함수 호출 순서를 그대로 반영할 것.

```mermaid
sequenceDiagram
    autonumber
    participant A as 서비스A
    participant B as 외부API
    participant DB as Database

    A  ->> B  : GET /resource (인증 헤더)
    B  -->> A : { data }

    loop 항목마다
        A ->> DB : INSERT (data)
    end

    alt 성공
        A -->> Client : 200 OK
    else 실패
        A -->> Client : 500 Error
    end
```

**규칙**:
- `autonumber` 항상 포함
- 참여자명은 한국어 별칭(as) 사용
- `loop`, `alt/else`, `opt` 블록으로 분기·반복 표현
- 비동기/백그라운드 작업은 `..>>` (점선 화살표)

---

## 코드 인용 규칙

핵심 로직은 반드시 실제 코드에서 인용한다. 요약이나 가상 코드 금지.

```markdown
**인증 로직** (`api/index.php:16-20`):
```php
$apiKey = getenv('SERVICE_API_KEY') ?: (defined('SERVICE_API_KEY') ? SERVICE_API_KEY : '');
if ($apiKey === '' || $requestKey !== $apiKey) {
    http_response_code(401); exit;
}
```
```

---

## 파일 구조 트리 규칙

신규 추가된 파일·디렉터리에는 `# ★ 신규 추가` 주석을 달아 변경 범위를 명확히 한다.

```
project/
├── existing/
│   └── file.py           # 기존 (변경 없음)
├── new-service/          # ★ 신규 추가 (전체)
│   ├── main.py           # 진입점
│   └── client.py         # API 클라이언트
└── existing-modified.py  # ★ 수정됨
```

---

## API 레퍼런스 테이블 형식

```markdown
#### `GET /api/resource`

**요청**:
| 파라미터 | 위치 | 필수 | 설명 |
|---------|------|-----|------|
| `id`    | path | ✅ | 리소스 ID |
| `since` | query | ❌ | ISO 8601 타임스탬프 |

**응답 예시**:
```json
{
  "id":   "RES_001",
  "name": "example",
  "modified_at": "2026-06-07T10:00:00+09:00"
}
```

---

## 트러블슈팅 작성 규칙

실제로 겪은 이슈만 기록한다. 가상의 문제 나열 금지.

```markdown
### {증상} (예: "401 Unauthorized 반환")

**원인**: 환경변수 미설정 / API 키 불일치
**확인 방법**:
```bash
docker exec {container} env | grep API_KEY
```
**해결**:
1. `docker/.env` 에서 키 설정 후 `docker compose restart`
2. 또는 소스 파일에 `api_key.php` 생성으로 즉시 적용 (재시작 불필요)
```

---

## 실행 절차

1. **코드 탐색**: 핵심 파일들을 Read 도구로 읽어 실제 구현 파악
2. **컴포넌트 목록 정리**: 신규 추가된 것과 수정된 것을 분리
3. **다이어그램 작성**: classDiagram → sequenceDiagram 순서로
4. **API 추출**: 라우터 파일에서 엔드포인트 목록 추출
5. **파일 트리 생성**: `find` 결과로 트리 구성, 신규 파일 ★ 표시
6. **MD 작성**: 위 구조에 따라 INTEGRATION.md (또는 지정 파일명) 생성
7. **검토**: 다이어그램이 실제 코드 흐름과 일치하는지 확인

---

## 출력 파일

기본: `{프로젝트루트}/INTEGRATION.md`

사용자가 다른 이름을 지정하면 해당 이름 사용.
이미 파일이 있으면 덮어쓰지 말고 사용자에게 확인.
