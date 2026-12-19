---
name: skill-routing-progressive-disclosure
description: 사람 말을 해석하는 기능은 스킬 라우터(이름·설명 → 본문 → references 3단계)나 구조화 필드로 만든다 — 형식 규칙만 허용 목록에, 커밋 전 검사 위반 0
metadata:
  type: feedback
---
사람 말 · 에이전트 답 · 알림 제목 · 오류 문구의 **뜻**을 코드(정규식 · 키워드 · 사전 · includes)로 정하지 않는다. 모델이 스킬 이름 · 설명을 읽고 스킬을 고른다(1단계) → 고른 스킬 본문을 읽는다(2단계) → 필요하면 references 를 읽는다(3단계). 또는 구조화 필드(intent · reply · choices · 오류 코드)로 받는다.

**Why:** 원래 회사에서 「곧바로 실행해 봐」 같은 말을 정규식으로 처리한 것을 보고 전면 금지 지시가 내려졌고, 전수 검사에서 수백 곳이 발견되었다. 스킬 모듈을 쓰면 사이트 · 업무 하나를 폴더 하나로 더하고 뺄 수 있다.

**How to apply:**
- 새 행동은 `skills/actions/<name>/SKILL.md` + 인자 스키마로, 업종 지식은 `skills/packs/<pack>/` 처럼 폴더로 더한다.
- 코드에 남겨도 되는 것은 형식 해석뿐이다(확장자 · 도구 이름 · 오류 코드 · 숫자 · 날짜 · URL · 우리 출력 계약). 허용 목록 파일에 이유와 함께 적는다.
- 커밋 전 자연어 규칙 검사(`<YOUR_NL_RULES_CHECK>`)의 위반 건수는 0 이어야 한다.
- 녹화 · 시험 문장은 평가 세트나 스킬 설명에 쓰지 않는다(평가 세트는 기능 명세만 보고 만든다).
- 관련: [[no-regex-hardcode-use-skills]] · [[decision-log-practice]]
