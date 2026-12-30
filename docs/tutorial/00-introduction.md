# 0장. 소개 — 무엇을 옮겨 오나

> 요청 한 건은 OpenSpec change 한 건이 됩니다. 오케스트레이터(Claude Code 채팅 세션)가 change를 만들어 구현과 검수 요청까지 진행하고, 사람은 소프트웨어 공장에서 승인 · Accept만 누릅니다. 이 장에서는 옮겨 올 것들과 이 방식이 발전해 온 과정을 살펴봅니다.

가나소프트는 제품 `notes-app`을 만드는 가상의 회사입니다. AX 담당 가람은 이 템플릿으로 우리의 일하는 방식을 옮겨 오려고 합니다.
옮긴 뒤에는 가람이 채팅으로 요청하고, PO 하윤이 대시보드에서 결과를 검수하고 Accept를 누릅니다.
그 사이에 필요한 change 만들기 · 작업 트리 · 구현 · 시험 · 스펙 · 영상 · 검수 요청은 Claude가 맡습니다.

## 무엇을 옮기나

| 옮기는 것 | 무엇 | 어디 |
|---|---|---|
| 요청 1건 = change 1건 | 요청 번호를 따로 두지 않습니다. `openspec/changes/<이름>/` 폴더가 곧 요청입니다. 그 안에 proposal(원문 + 해석) · 스펙 델타 · design · tasks · record가 쌓이고, Accept 뒤에는 archive 폴더째 기본 브랜치에 남습니다 | 제품 저장소 |
| 오케스트레이터 | 채팅 세션 하나가 요청을 change로 만들고, 작업 트리에서 구현한 뒤 「검수 대기」에 올립니다. 병합은 하지 않습니다 | 스킬 `change-board` |
| 소프트웨어 공장 | 수집기가 1분마다 저장소의 change 폴더를 읽고 대시보드가 보여 줍니다. 혼자면 이 컴퓨터의 대시보드, 여럿이면 구글 시트를 연결한 대시보드를 씁니다. 사람이 대시보드에서 누른 것(승인 · Accept · 피드백)은 사건이 되어 오케스트레이터에게 전달됩니다 | `change-board/` |
| 스킬 | 설치(`software-factory`), 기능 묶음(`feature-ship-studio`), 녹화 검토(`screen-review-ship`), 튜토리얼 · 영상(`tutorial-video-studio`), 운영 반영(`service-deploy`), 작업 트리 정리(`worktree-cleanup`) 등 | `.claude/skills/` |
| 메모리 | 사람이 정한 규칙을 씨앗으로 담아 두고, 설치할 때 자동 메모리 폴더로 복사합니다 | `.claude/memory/` |
| 도구 | change 도구(`new-change.sh` · `review-request.sh` · `watch.sh` · `attach.py` · `transcribe.py`), 공용 잠금 `reclock.sh`, 운영 확인 `prodcheck.sh` 등 | `.claude/tools/` |

## 일하는 방식이 자라 온 단계

이 템플릿은 한 번에 설계된 것이 아니라 다섯 단계를 거쳐 발전했습니다. 튜토리얼도 이 흐름을 따릅니다.

1. **요청마다 창 하나.** 요청이 올 때마다 Claude Code 창을 하나씩 열었습니다. 창이 늘어나면 무엇이 어디까지 진행됐는지를 사람이 기억해야 했습니다.
2. **창 하나에 오케스트레이터 프롬프트.** 창 하나에 「너는 오케스트레이터야. 일은 서브에이전트에게 작업 트리에서 시키고, OpenSpec으로 스펙을 지켜」라고 말해 두었습니다. 한 창이 지휘하고, 실제 구현은 서브에이전트가 기능마다 작업 트리에서 맡았습니다.
3. **원천 상태를 비추는 시트.** 진행 상황을 구글 시트로 보았습니다. 이전 템플릿에서는 「작업 보드」(스킬 `work-board`, `board.py`)가 이 일을 했습니다. 훅이 채팅 요청을 원장에 적어 시트에 기록했고, 요청마다 임무 번호 `M-MMDD-NN`을 붙였습니다. 그런데 요청 · 원장 · 시트 · 저장소에 기준이 되는 정보가 흩어지면서 무엇이 최신인지 헷갈리는 일이 생겼습니다.
4. **대시보드.** 시트를 사람이 보기 좋게 보드 · 목록 · 자세히 보기로 보여 주고, 휴대폰에서도 열 수 있게 했습니다.
5. **change 모델(지금).** 요청이 곧 OpenSpec change입니다. 기준이 되는 정보는 저장소의 change 폴더 하나에만 있고, 시트와 대시보드는 그 정보를 보여 줄 뿐입니다. 사람이 누른 단추는 수집기가 처리합니다.

이 튜토리얼에서 옛 방식은 여기서만 다룹니다. 다음 장부터는 change 모델만 설명합니다.

## ① 말로 시키기

옮겨 온 뒤 사람이 채팅에서 하는 말은 대부분 아래 표현 중 하나입니다.

| 말 | Claude가 하는 일 | 장 |
|---|---|---|
| 「소프트웨어 공장 설치해 줘」 · 「소프트웨어 공장 실행해」(「초기 설정 해 줘」도 같음) | 설치돼 있으면 수집기 · 감시 · 대시보드를 다시 띄우고, 아니면 `software-factory`의 단계 0~11을 진행합니다(운영 반영을 켜는 12단계는 선택). 사람 몫은 무엇을 어디서 누르는지 안내하고 기다립니다 | 2 · 4 |
| 「소프트웨어 공장 감시 시작해」 | `watch.sh`를 백그라운드로 띄우고 수집기가 도는지 확인합니다 | 5 |
| 「notes-app 에 다크 모드 토글 붙여 줘」 | 해석한 proposal을 쓰고 → `new-change.sh` → 위치 알림 → 곧바로 구현 → 검수 요청 | 5 · 7 |
| 「notes-app 에 휴지통 넣어 줘. 스펙 · 설계 먼저 보고 진행해」 | 계획 검토 change를 만들고 스펙 델타 · design을 먼저 쓴 뒤 승인을 기다립니다 | 6 |
| 「병합해」 | 채팅 승인으로 archive → 병합 | 7 |
| 녹화 파일 경로 하나 | `screen-review-ship` 한 바퀴를 돕니다(녹화 한 편 = change 하나) | 9 |

## ② 화면

대시보드의 보드는 change 하나를 카드 하나로 보여 주고, 열 개의 단계 열로 나누어 배치합니다.

```
접수 → proposal 검토 → spec 검토 → design 검토 → 구현 중 → 검수 대기 → 병합 실패 → 스펙 반영 대기 → 종료 → 버림
```

사람이 누르는 단추는 다음과 같습니다.

- 상단의 「새 요청」: 채팅 대신 대시보드에서 요청을 보냅니다(5장).
- 카드의 「문서 승인」 줄: 문서마다 「승인」 · 「거절」을 누릅니다(6장).
- 카드의 「Accept」 · 「피드백 보내기」 · 「보류」 · 「버림」: 검수 결과를 처리합니다(7장).

흐름 전체는 다음과 같습니다.

```
채팅 요청 ─┐                                            ┌→ 곧바로 구현 ───────────────────────┐
           ├→ 해석 proposal → new-change.sh → 위치 알림 ┤                                      ├→ 시험 → 스펙 델타 · record → 커밋 → 검수 요청
대시보드    │   (작업 트리 · 브랜치 feat/<이름>)          └→ 계획 검토: spec · design → 차례대로 승인 ┘
「새 요청」 ┘                                                     → 「검수 대기」 → 사람이 Accept → 수집기가 병합 · archive → 「종료」
```

## ③ 만들어진 것 읽기

설치가 끝난 작업 공간은 다음과 같은 모습입니다.

```
~/work/
├── ganasoft-ax/                    이 작업 공간(Claude Code를 여기서 엽니다)
│   ├── CLAUDE.md                   늘 지키는 규칙
│   ├── .claude/
│   │   ├── settings.json           SessionStart 훅 하나 · 권한
│   │   ├── skills/                 change-board · software-factory · feature-ship-studio · …
│   │   ├── memory/                 메모리 씨앗
│   │   └── tools/                  change/ · reclock.sh · prodcheck.sh · …
│   ├── change-board/               collector/ · dashboard/ · docs/CONTRACT.md
│   ├── install/                    setup.sh · install.sh · doctor.sh · envset.py · checklist.md · …
│   └── docs/                       how-we-work.md · skills-map.md · tutorial/
├── notes-app/                      제품 저장소(기본 체크아웃 — 여기서 직접 커밋하지 않음)
└── notes-app-add-dark-mode-toggle/ change마다 생기는 작업 트리(브랜치 feat/add-dark-mode-toggle)
```

작업 트리 안의 change 폴더는 다음과 같습니다. 각 파일은 5~7장에서 하나씩 읽습니다.

```
openspec/changes/add-dark-mode-toggle/
├── proposal.md                  ## 요청(원문 그대로) + 해석(의도 · Why · What Changes · 범위 밖 · 확인할 것)
├── specs/theme-toggle/spec.md   스펙 델타(## ADDED Requirements …)
├── design.md                    ADR(아키텍처가 바뀔 때)
├── tasks.md                     단계 계획과 체크(보드 「진행」 칸)
└── record.md                    한 일 · 시험 · 영상 · 승인 · 검수 요청
```

Accept 뒤에는 이 폴더가 `openspec/changes/archive/<날짜>-add-dark-mode-toggle/`로 옮겨지고, 스펙 델타는 본 스펙 `openspec/specs/theme-toggle/spec.md`에 합쳐집니다.

이 튜토리얼의 등장인물은 다음과 같습니다(모두 가상의 이름입니다).

| 이름 | 역할 | 계정 |
|---|---|---|
| 가람 | AX 담당 — Claude Code로 일합니다 | `garam@example.com` |
| 하윤 | PO(프로덕트 오너) — proposal 승인 · Accept · 보류 · 버림 | `po@example.com` |
| 민서 | UI/UX 담당 — spec 승인(비즈니스 그룹) | `uiux@example.com` |
| 도현 | 아키텍트 — design 승인 | `architect@example.com` |

## 확인 문제

1. change 모델에서 요청 번호는 어디에 있나요?
2. 승인과 Accept는 누가 어디서 하나요?
3. 「자라 온 단계」 2에서 오케스트레이터 프롬프트는 무엇을 바꿨나요?

<details><summary>정답</summary>

1. 따로 없습니다. change 이름(`openspec/changes/<이름>/` 폴더)이 곧 요청입니다. 보드에서는 `<저장소 약칭>/<이름>`(예: `notes/add-dark-mode-toggle`)으로 보입니다.
2. 사람이 대시보드에서 합니다. Claude는 승인 줄을 쓰거나 사건을 흉내 내지 않고, 병합도 하지 않습니다. 일을 마치고 「검수 대기」에 올리는 데까지가 Claude의 몫입니다.
3. 요청마다 창을 여는 대신 창 하나가 지휘하고, 실제 구현은 서브에이전트가 작업 트리에서 맡게 했습니다. 스펙은 OpenSpec으로 지킵니다.

</details>

다음: [1장. 준비물](01-prerequisites.md)
