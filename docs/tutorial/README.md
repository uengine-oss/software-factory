# 이식 튜토리얼 — 우리 회사로 change 모델 옮겨 오기

> 다른 회사가 이 템플릿으로 「요청 1건 = change 1건」 방식을 옮겨 오는 순서입니다. 모든 장은 ① 말로 시키기 → ② 화면 → ③ 만들어진 것 읽기 순서로 진행합니다.

예시 회사는 가상의 「가나소프트」이고, 제품 저장소는 `notes-app`입니다. 사람 이름과 계정(`po@example.com` 등)도 모두 가상의 정보입니다.
자리표시자 `<YOUR_…>`는 [`install/checklist.md`](../../install/checklist.md)에 있는 것과 같습니다. 이 튜토리얼 안의 자리표시자는 설명용이므로 `fill-placeholders.py`가 바꾸지 않습니다.

## 장 목록

| 장 | 파일 | 무엇을 |
|---|---|---|
| 0 | [소개](00-introduction.md) | 무엇을 옮기는지(요청 1건 = change 1건 · 오케스트레이터 · 소프트웨어 공장 · 스킬 · 메모리 · 도구)와 일하는 방식이 발전해 온 과정 |
| 1 | [준비물](01-prerequisites.md) | Claude Code · git · gh · Node 20+ · Python 3.9+ · openspec CLI · Google Cloud 프로젝트, 선택 도구, 운영체제별(macOS · Linux · Windows WSL2 · PowerShell) |
| 2 | [설치](02-install.md) | 「소프트웨어 공장 설치해 줘」 → 필수 8단계 안내(`setup.sh`) · 이 컴퓨터의 대시보드 · 첫 요청 연습 · 나중에 켤 것 · `doctor.sh` · 운영체제별 순서(Windows 는 [windows.md](../windows.md)) |
| 3 | [우리 회사에 맞추기](03-customize.md) | 자리표시자 · CLAUDE.md · 팀 프로필 · 윤문 모델 |
| 4 | [소프트웨어 공장](04-change-board.md) | 여럿이 함께 쓰기 — 구글 연결, 시트, 배포판 대시보드, 역할 탭, 1분마다 도는 수집기, 단계 열 10개 |
| 5 | [요청 → change](05-request-to-change.md) | 채팅 한마디 → 해석 proposal → `new-change.sh` → 위치 알림 → 곧바로 구현, 대시보드 「새 요청」 |
| 6 | [계획 검토](06-plan-review.md) | 「스펙 · 설계 먼저 보고 진행해」 → 스펙 델타 · design 먼저 → proposal · spec · design 차례 승인, 거절 |
| 7 | [검수 → Accept → 병합](07-review-accept-merge.md) | `review-request.sh` · Accept 상태 기계 · 버림 · 보류 · 피드백 · 충돌 · 채팅 「병합해」 |
| 8 | [기능 묶음](08-feature-bundle.md) | `feature-ship-studio` 아홉 칸 · `ship.json` · 스펙 · 시험 카탈로그 · 결정 기록 · 단순 작업 예외 |
| 9 | [녹화 검토](09-screen-review.md) | `screen-review-ship`, 녹화 한 편 = change 하나, `attach.py` |
| 10 | [영상](10-videos.md) | 구현 설명 · 데모 두 편, 일부 공개 · 알림 끔, record.md 「## 영상」, 튜토리얼 장 · 제품 페이지 |
| 11 | [운영 반영](11-deploy.md) | `service-deploy`, 운영 SQL 승인, Accept와 운영 반영의 관계(켜면 `deploy.json` · 7장 ④) |
| 12 | [메모리 · 훅 · 도구](12-memory-hooks-tools.md) | 메모리 씨앗 · `MEMORY.md` · SessionStart 훅 · `.claude/tools/change` · `reclock.sh` |
| 13 | [점검표 · 문제 해결](13-checklist-troubleshooting.md) | doctor 등급 읽기, 첫 주 점검표, 막혔을 때 보는 표 |
| 14 | [AI CTO](14-ai-cto.md) | (선택) 말이나 글로 묻기 · 데모 영상과 그림, 붙인 화면 위에 표시해 재작업으로 보내기 · 바깥으로 나가는 것과 비용 |
| 15 | [두잎상회에서 그로스 해킹 실습하기](15-company-loop.md) | (선택) 지어낸 회사의 제품 셋으로 기능 개발 → 홍보 → 사용자 반응 분석 → 개선안 적용 → 개선 효과 측정까지 실습 |

## 읽는 법

- **명령은 「Claude 가 이렇게 부른다」로 보여 줍니다.** 사람은 채팅으로 시키고, 결과와 화면을 봅니다. 사람이 터미널에서 직접 하는 일은 템플릿 받기 · `gh auth login` 같은 로그인 · `.env`에 비밀값 넣기뿐입니다.
- **파일은 직접 고치지 않습니다.** 고칠 것이 있으면 Claude에게 말하고, Claude가 고친 결과를 읽고 검토합니다. ③ 절은 「AI가 만든 것을 읽는 법」입니다.
- 장 끝의 확인 문제는 `<details>`를 펼쳐 정답을 확인합니다.

## 함께 보는 문서

| 문서 | 무엇 |
|---|---|
| [`CLAUDE.md`](../../CLAUDE.md) | 늘 지키는 규칙(회차마다 Claude가 읽음) |
| [`docs/how-we-work.md`](../how-we-work.md) | 일하는 흐름 전체 |
| [`docs/skills-map.md`](../skills-map.md) · [`docs/skills-index.md`](../skills-index.md) | 스킬이 어디서 무엇을 하는지 |
| [`.claude/skills/change-board/SKILL.md`](../../.claude/skills/change-board/SKILL.md) | 오케스트레이터 절차(요청에서 Accept까지) |
| [`.claude/skills/software-factory/SKILL.md`](../../.claude/skills/software-factory/SKILL.md) | 설치 절차(사람 몫 / Claude 몫) |
| [`change-board/README.md`](../../change-board/README.md) · [`change-board/docs/CONTRACT.md`](../../change-board/docs/CONTRACT.md) | 수집기 · 시트 · 대시보드 약속(단계 · 사건 · 역할 · Accept) |
| [`install/checklist.md`](../../install/checklist.md) | 바꿔야 할 자리표시자 |
| 공개 교재 [「일하는 방식」](https://www.uengine.org/docs/ai-dev-pipeline/) | 이 방식을 장별 영상과 함께 설명하는 교재 |
