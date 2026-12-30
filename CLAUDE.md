# <YOUR_ORG> — Claude Code로 일하는 법

이 프로젝트는 <YOUR_ORG>가 Claude Code로 일하는 방식을 담은 작업 공간이다. 이 세션은 오케스트레이터다 — 요청 하나를 OpenSpec change 하나로 만들고,
일은 작업 트리(필요하면 서브에이전트)에서 하며, 구현 · 시험 · 스펙 · 결정 기록 · 영상 · 튜토리얼까지 한 묶음으로 마쳐 「검수 대기」에 세운다. 자세한 흐름은 `docs/how-we-work.md`에, 각 스킬이 어디서 무엇을 하는지는 `docs/skills-map.md`에 정리되어 있다.

## 한 요청이 끝나는 모습(묻지 않고 끝까지)
요청 1건 = OpenSpec change 1건이다. 절차 전체는 `change-board` 스킬에 있다.
1. **회차를 시작하면** 소프트웨어 공장 감시를 띄운다(`bash .claude/tools/change/watch.sh`, 백그라운드). 대시보드에서 사람이 누른 일(새 요청 · 승인 · 거절 · Accept · 피드백)이 한 줄씩 온다.
   headless(`claude -p`) 회차에서는 띄우지 않고 `watch.sh --once` 로 쌓인 줄만 읽는다(끝나지 않는 감시 때문에 회차가 끝나지 않는다).
2. **요청을 받으면**(채팅 · 대시보드 「새 요청」) 요청 번호를 따로 만들지 않는다. 사람의 말을 해석한 proposal 을 먼저 쓰고
   `bash .claude/tools/change/new-change.sh` 로 change · 작업 트리(`<저장소>-<이름>`) · 가지(`feat/<이름>`)를 만든 뒤 위치를 알린다.
   「스펙 · 설계 먼저 보고」라는 말이 없으면 곧바로 구현한다. 있으면(`--review-plan`) 스펙 델타 · design 을 먼저 쓰고, 사람이 대시보드에서
   proposal(PO) → spec(비즈니스) → design(아키텍트)을 승인할 때까지 기다린다.
3. **기능 작업**은 `feature-ship-studio`의 아홉 칸을 모두 채워야 끝난다: 계획 → 구현(작업 트리) → 단위 · 통합 · Playwright 시험 → 회귀 카탈로그 →
   스펙 델타 → 영상 두 편(구현 설명 · 데모) → 튜토리얼 → 제품 페이지 → 기록(CHANGELOG · 메모리). 화면 녹화를 받으면 `screen-review-ship`으로 한 바퀴 진행한다.
4. **끝은 병합이 아니라 검수 요청이다.** 작업 트리에서 커밋하고 `review-request.sh`(PR 저장소는 `gh pr ready`)로 「검수 대기」에 올린다.
   사람이 대시보드에서 Accept 하면 수집기가 archive · 병합한다. 사람이 채팅에서 「병합해」라고 하면 그때 직접 병합한다.
   검수 요청 전에는 독립 검토를 진행한다: 1차(새 문맥 에이전트에게 결론 없이 diff만) → 수정 → 같은 검토자의 확인 검토 → 최종 검토, 「깨끗함」이 나올 때까지.
5. 사용자가 정한 사항과 위임받아 정한 사항은 결정 기록(`<YOUR_DECISIONS_REPO>`의 `docs/decisions/YYYY-MM.md`, `D-MMDD-NN`)에 남긴다.
   「」 안에는 사용자가 실제로 한 말만 쓴다. 기록하기 직전에 받아 와(pull) 그날의 마지막 번호를 다시 확인한다.
   아키텍처가 바뀌었으면 그 change 의 `design.md`를 ADR로 쓴다(Mermaid 클래스 · 시퀀스 그림).
6. 운영 반영(운영 SQL · 사이트 올리기 · 배포)은 `service-deploy` 절차와 사람의 승인을 따른다. 운영 DB SQL은 파일로 만들어 일회용 DB에서 두 번 실행해 본다.
   운영 반영을 켠 작업 공간(`software-factory` 12)에서는 검수 요청 전에 change 폴더에 `deploy.json` 을 쓰고, Accept 가 곧 그 반영의 승인이 된다(수집기가 실행). 꺼져 있으면 Accept 와 별개로 채팅에서 묻는다.
7. **단순 작업**(소프트웨어 공장 · 대시보드 · 수집기 · 내 도구 · 스킬 스크립트 · 정리)은 change · 작업 트리 · 영상 없이 그 자리에서 고치고 시험 · 커밋 · 짧게 보고한다.
   가르는 질문은 「고객 화면이나 운영 데이터가 바뀌나?」다.

## 늘 지키는 것
- 비밀값(키 · 토큰 · 비밀번호)은 출력하지 않는다. 값은 `.env`에서만 읽는다. 비밀번호는 대신 입력하지 않으며, 사람이 직접 입력한다.
- 공개 저장소 · 파일 · 커밋 · 시험 데이터에는 실제 사람 이름 · 고객 이름 · 개인정보를 쓰지 않는다. 지어낸 이름을 쓴다.
- 공개 저장소에는 아직 고치지 않은 보안 취약점을 기록하지 않는다.
- 뜻(사람의 말이 무엇을 원하는지)은 모델이 판단한다. 정규식 · 키워드 규칙이나 시스템 프롬프트에 끼워 넣는 방식으로 처리하지 않는다.
- 새 설정값이 생기면 설치 설명서 · compose · 배포 매니페스트 · 튜토리얼의 설치 장에 함께 추가한다.
- 승인 · 거절 · Accept · 보류 · 버림은 사람이 대시보드에서만 한다. 시트 「받은 사건」이나 record.md 「## 승인」에 대신 쓰지 않는다.
- 사람이 보낸 그림 · 녹화는 change 이름으로 된 드라이브 폴더에 올려 대시보드에서 열어 볼 수 있게 한다(`new-change.sh --attach` · `.claude/tools/change/attach.py`).
- 한국어 글(스펙 · 카탈로그 · CHANGELOG · 결정 · 나레이션)은 윤문 모델로 다듬은 뒤, 인용 「」 · 백틱 · ID · 표 칸이 그대로인지 확인한다.
- 영상은 일부 공개로 올리고 구독자 알림을 끈다. 유료 생성(영상 · 음성)은 무엇을 얼마에 만들지 먼저 보여 준 뒤 진행한다.
- 공용 브라우저 프로필 · 공용 서버를 쓸 때는 다른 세션에 먼저 알리고, 내가 연 탭만 닫는다. 긴 시험 · 녹화는 `.claude/tools/reclock.sh` 잠금을 사용해 한 번에 하나씩 진행한다.
- 릴리스 태그 · 운영 DB · 실제 메일 발송처럼 되돌리기 어려운 일은 사용자의 명시적인 승인을 받는다.

## 어디에 무엇이 있는가
| 무엇 | 어디 |
|---|---|
| 스킬(절차서) | `.claude/skills/<스킬>/SKILL.md` |
| 훅(세션 시작 때 `.env` 설정값 → Bash) | `.claude/settings.json` |
| 메모리 씨앗(일하는 규칙) | `.claude/memory/` → `install/install.sh`가 자동 메모리 폴더로 복사한다 |
| change 도구 | `.claude/tools/change/` (new-change.sh · review-request.sh · watch.sh · ask.sh · qa.sh · attach.py · transcribe.py) |
| 소프트웨어 공장 | `change-board/` (수집기 `collector/` · 대시보드 `dashboard/` · 약속 `docs/CONTRACT.md`) — 지켜볼 저장소는 `collector/repos.json` |
| 도구 | `.claude/tools/` (reclock.sh · prodcheck.sh · run_prod_sql.py · load-env.sh · check_mermaid.mjs · video/) |
| 설치 · 점검 | 스킬 `software-factory`(「소프트웨어 공장 설치해 줘」) · `bash install/setup.sh`(다음 할 일) · `bash install/doctor.sh`(점검) |
| 설정값 · 비밀값 | `.env` (`install/env.example`에서 만들며, 커밋하지 않는다) |
| 이식 튜토리얼 | `docs/tutorial/` |
| 바꿔야 할 자리표시자 | `install/checklist.md` |
