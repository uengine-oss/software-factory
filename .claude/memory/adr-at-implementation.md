---
name: adr-at-implementation
description: 구현한 아키텍처 결정은 같은 PR의 OpenSpec 변경에 design.md로 기록(openspec/adr 파일 아님) — Mermaid 클래스 · 시퀀스 그림 필수, 작업을 수행하는 곳이 바뀌면 배포 그림 추가, 병합할 때 archive로 보관
metadata:
  type: feedback
---
아키텍처 결정 기록(ADR)은 OpenSpec 변경의 설계 문서다. 상태를 저장하는 곳, 작업을 수행하는 곳(서버 · 파드 · 내 PC), 권한 경계, 외부 서비스, 모델 선택과 실패 시 동작, 여러 사용자 · 여러 대일 때의 동작 가운데 하나라도 바뀐 PR에는 **같은 PR에** OpenSpec 변경 `openspec/changes/<이름>/`(proposal · 스펙 델타 · **design.md** · tasks)을 만들고, 그 `design.md`를 ADR로 쓴다. 병합하는 PR에서 변경을 보관하면 `openspec/changes/archive/YYYY-MM-DD-<이름>/`에 남는다(스펙을 main 스펙에 직접 반영한 브랜치는 archive 폴더를 바로 쓴다). `openspec/adr/README.md`에는 목록 표(날짜 · 제목 · 상태 · 링크)만 둔다. 문구 · 화면 배치 · 시험만 바뀐 PR에는 작성하지 않는다.

**Why:** 스펙에는 외부에 보장하는 동작을, 설계 노트(`docs/<feature>/design.md`)에는 날짜별 변경 사항을 적는다. 이 때문에 「왜 이 구조인가(고르지 않은 안, 여러 대일 때)」가 한곳에 남지 않았다. **사람이 정한 규칙:** 「내용중에 ADR 내용들도 openspec 포맷으로 구현된 아키텍처를 구현시에 작성하여 시트에 얀결하고 대시보드에 반영」, 그 뒤 「그런데 ADR 에 적어도 클래스 다이어그램, 시퀀드 다이어그램 정도는 들어가저야 하지 않겠나? 필요시 디플로이 다이어그램도. mermaid 로.」 · 「근디 ADR 이 docs 밑에 들가는기 맞나? openspec 에 대응되는 문서 포맷이 없나? 아키텍처 설계 문서」 — 그래서 별도의 ADR 파일 대신 OpenSpec 변경의 design.md를 쓰게 되었다.

**How to apply:**
- 형식은 OpenSpec 스키마를 포크해 정한다: `openspec schema fork spec-driven spec-driven-adr`를 실행한 뒤 design의 템플릿과 지시만 바꾸고, `openspec/config.yaml`에 `schema: spec-driven-adr`를 적는다. 키트의 견본은 `templates/openspec-schema/spec-driven-adr/`(schema.yaml + templates/design.md)에 있다.
- design.md 절 구성: ADR 머리말(상태 · 결정 기록 D-MMDD-NN · 스펙 · 설계 노트 · PR) → Context → Goals / Non-Goals → Decisions(결정마다 「고르지 않은 안」과 측정이나 사례를 근거로 든 이유) → 그림 → 여러 사용자 · 여러 대일 때 → Risks / Trade-offs → 결과.
- 그림은 Mermaid로 넣는다: ```mermaid classDiagram```(모듈 · 테이블 · 서비스에 `<<module>>` `<<table>>` `<<service>>` 표시)과 ```mermaid sequenceDiagram```(실패하거나 다른 경로로 진행하는 경우를 `alt` · `opt`로 표시)은 반드시 넣는다. 작업을 수행하는 곳(서비스 · 파드 · 작업자 · 외부 의존 · 환경 설정)이 바뀌면 배포 그림(flowchart, 파드 · 서비스 · 외부 시스템마다 subgraph)을 넣고, 바뀌지 않았으면 「배포 변화 없음」을 한 줄로 쓴다. `node .claude/tools/check_mermaid.mjs --png <폴더> <design.md>`(Mermaid 11을 헤드리스 Chromium에서 실제로 그려 PNG로 저장)로 확인하고, PNG를 직접 본다.
- 결정을 바꿀 때는 기존 design.md를 고쳐 쓰지 않는다. 새 변경을 만들고 기존 문서의 상태만 「대체됨 → 새 변경의 design.md」로 바꾼다.
- 요청이 곧 change 이므로([[change-first-requests]]) ADR 은 그 change 의 `design.md` 다. 소프트웨어 공장 대시보드 「문서」 탭이 그대로 보여 주고, 계획 검토 change 면 아키텍트가 거기서 승인한다([[change-review-roles]]).
- 공개 저장소라면 실제 이름 · 이메일을 쓰지 않고 [[public-repo-no-live-vuln]]을 지킨다. 한국어는 [[korean-polish-codex]]로 다듬는다. 관련 [[spec-with-design-notes]] [[decision-log-practice]]
