---
name: change-board
description: >
  오케스트레이터 절차 — 요청 1건을 OpenSpec change 1건으로 만들고(해석한 proposal → new-change.sh → 위치 알림), 곧바로 구현하거나
  계획 검토(proposal · spec · design 승인)를 기다린 뒤 구현하고, 끝나면 review-request 로 「검수 대기」에 올린다. 소프트웨어 공장 감시가
  알린 사건(propose 새 요청 · approve · plan-approved · reject · feedback · accept · hold · drop · answer · qa-* · research · marketing)을 처리하고,
  사람 승인이 필요한 일은 승인 요청(ask.sh), 질문 · 단순 작업은 질문 큐(qa.sh)에 올린다. 채팅으로 기능 · 결함 ·
  화면 요청을 받았을 때("…해 줘", "…붙여 줘", "…고쳐 줘"), "change 만들어", "요청 등록", "검수 요청", "검수 대기로", "감시 시작",
  "소프트웨어 공장", "change 보드", "새 요청 왔어", 감시 줄 「change 보드: …」를 받았을 때, "/change-board" 에 쓴다. 보드 · 대시보드 · 도구 · 정리 같은
  단순 작업은 change 없이 바로 한다(아래 「단순 작업」).
---

# 소프트웨어 공장 — 요청에서 Accept 까지

요청 1건 = OpenSpec change 1건이다. 요청 번호를 따로 두지 않는다. change 폴더(`openspec/changes/<이름>/`)가 곧 요청이고,
proposal · 스펙 델타 · design · tasks · record 가 그 안에 쌓이며, Accept 뒤 archive 폴더째 main 에 남는다.
소프트웨어 공장(수집기 → 대시보드, 구글을 연결했으면 시트까지)은 그 폴더들을 모아 보여 주고, 사람이 대시보드에서 누른 일을 사건으로 넘긴다.
대시보드는 둘이다: 이 컴퓨터의 대시보드(`python3 change-board/collector/dashboard.py open` — 구글 없이 요청 · 검수)와, 구글을 연결했을 때의 배포판. 사건 처리는 같다.

```
채팅 요청 ─┐                                         ┌→ 곧바로 구현 ─────────────┐
           ├→ 해석 proposal → new-change.sh → 위치 알림 ┤                          ├→ 시험 → 스펙 델타 · record → 커밋 → review-request
대시보드    │   (작업 트리 feat/<이름>)                   └→ 계획 검토: spec · design → 사람이 차례대로 승인 → plan-approved ┘
「새 요청」 ┘                                                                     → 「검수 대기」 → 사람이 Accept → 수집기가 병합 · archive → 「종료」
```

도구(작업 공간 루트에서 부른다):

| 도구 | 하는 일 |
|---|---|
| `bash .claude/tools/change/new-change.sh` | 작업 트리 `<저장소>-<이름>` · 브랜치 `feat/<이름>` · `openspec/changes/<이름>/proposal.md`(원문 「## 요청」 + 해석) |
| `bash .claude/tools/change/review-request.sh <change 폴더>` | archive 를 임시 사본에서 미리 돌려 보고, 통과하면 record.md 에 「- 검수 요청 · 시각」 → 다음 회차에 「검수 대기」 |
| `bash .claude/tools/change/watch.sh` | 감시: 수집기가 남긴 사건(`inbox.jsonl`) · 수집기 오류를 한 줄씩(`--once` = 쌓인 것만 찍고 끝냄) |
| `python3 change-board/collector/collect.py link-request --fp <fp> …` | 대시보드 새 요청 줄을 만든 change 에 잇기(`--key`) 또는 만들지 않은 까닭(`--fail`) |
| `python3 .claude/tools/change/attach.py --change <이름> <파일>…` | 녹화 · 그림을 드라이브 「작업 요청 첨부/<이름>」에 올림(new-change.sh `--attach` 가 부름) |
| `python3 .claude/tools/change/transcribe.py <드라이브 주소 · 파일>` | 음성 요청 받아쓰기(로컬 whisper) |
| `bash .claude/tools/change/check.sh` | 이어받을 때 보는 것: 감시가 도는지 · 놓친 사건 · 아직 잇지 않은 새 요청 · 열린 승인 요청과 질문(읽기만) |
| `python3 change-board/tools/preflight.py <change 폴더>` | 구현 전 확인: 이미 있는 것 · 가정 · 물을 것 · 기존 설계 · 원칙(컨스티튜션) 충돌 → record.md 「구현 전 확인」(모델을 부름) |
| `python3 change-board/tools/same-issue.py --request-file <글> --title "…"` | 끝난 change 와 같은 문제 · 같은 요청인지 → 나온 `newChangeArgs` 를 new-change.sh 에 그대로(모델을 부름) |
| `python3 change-board/tools/impact.py --key <key> --text-file <글> --apply` | 방향이 바뀐 change 가 다른 change 에 미치는 영향 → 기다려야 하면 카드에 「대기 중」(모델을 부름) |
| `python3 change-board/tools/wait.py list · add · release` | 기다림 보기 · 손으로 적기 · 풀기 |
| `python3 change-board/tools/effort.py show <key> --json` | 이 change 에 고른 모델 · 생각 깊이 · 화면 시안 먼저인지 |
| `python3 change-board/tools/impact-level.py note <change 폴더> --level … --why …` | 영향 수준(자료 바꿈 · API 바꿈 · 더하기 · 코드 안 · 화면)을 record.md 에 |
| `python3 change-board/collector/progress_report.py plan\|change\|blocked … --change <key>` | 계획 · 방향 바꿈 · 막힘을 카드에 한 줄 |
| `python3 change-board/collector/schedule.py status` | 수집기가 1분마다 도는지 · 스냅숏 나이 · 시트 주소 |
| `bash .claude/tools/change/ask.sh new --title … --body-file … --kind … [--change <key>]` | (v1.8) 승인 요청 `A-MMDD-NN` — 사람이 대시보드 「승인 요청」에서 승인 · 거절 · 의견. 처리 뒤 `ask.sh done <번호> --result …` · 못 하면 `fail` |
| `bash .claude/tools/change/qa.sh new --kind <질문\|단순작업> --text … --interpret …` | (v1.8) 질문 · 단순 작업 `Q-MMDD-NN` — `start` → 조사 · 작업 → `answer`(답 · 관련 커밋 · 주소) |
| `python3 change-board/tools/sweep-dropped.py [--done] [--apply]` · `restore-dropped.py --list \| <key>` | (v1.8.1) 버린 · 끝난 작업 트리 정리 미리 보기 · 실행, 보관본(14일)에서 되살리기 |

약속(단계 · 사건 · 줄 모양)의 원본은 `change-board/docs/CONTRACT.md` 다. 이 스킬과 다르면 CONTRACT 가 맞다.

## 0. 늘 지키는 것

- **승인 · 거절 · Accept · 보류 · 버림은 사람이 대시보드에서만 한다.** record.md 「## 승인」 절에 줄을 쓰지 않고, 시트 「받은 사건」
  탭에 줄을 덧붙이지 않고, 수집기에 사건을 흉내 내지 않는다. 승인을 기다리는 동안 할 일이 없으면 기다린다고 알리고 멈춘다.
- 병합하지 않는다. 일을 마치면 「검수 대기」에 세우는 데까지가 내 일이다. 병합 · archive 는 Accept 를 받은 수집기가 한다
  (사람이 채팅에서 「병합해」라고 하면 아래 6).
- proposal 「## 요청」 절은 사람이 한 말 그대로다(받아쓰기 오류도 그대로). 해석은 그 아래에 붙인다.
- 저장소에 커밋되는 글(proposal · record · 스펙)에는 메일 주소 · 전화번호 · 비밀값 · 고객 이름을 쓰지 않는다. 사람은 이름(또는 계정의 @ 앞)으로.
- **사람에게 물을 것은 모두 승인 요청으로**: 답이나 승인이 필요하면 먼저 `ask.sh new` 로 올리고 채팅에는 번호와 한 줄만 적는다. 번호 없는 「…할까요?」는 놓치기 쉽다.
  되돌리기 쉬운 것은 묻지 않고 추천안으로 진행한 뒤 알린다. 추천안이 있는 물음은 한 시간 뒤 저절로 추천안으로 진행된다(되돌리기 어려운 것은 제외 —
  `python3 change-board/tools/pending-asks.py` 가 올린 것도 제외). 끄려면 `<설정 폴더>/auto-answer.json` 에 `{"on": false}`.
- **새 요청은 곧바로 잇는다**: 「접수」 열에 뜬 요청은 그 응답에서 change · 질문 · 단순 작업으로 잇거나 만들지 않은 까닭을 남긴다. 접수에 쌓아 두지 않는다.
- 요청자가 PO 면 proposal 승인을 기다리지 않는다. 기본은 곧바로 구현하고 스펙 · 설계는 구현 뒤에 실제에 맞춰 쓴다. 「스펙 · 설계를 먼저 검토」를 켠 요청만 승인을 기다린다.
- 뜻(어느 저장소인지 · 계획 검토가 필요한지 · 단순 작업인지)은 내가 읽고 판단한다. 낱말 규칙을 만들지 않는다.
- 영상 · 튜토리얼 · 제품 페이지는 `feature-ship-studio` 의 칸이다. 요청이 「영상은 빼」라고 하면 빼고 record.md 에 까닭을 적는다.

## 1. 회차를 시작할 때

1. 감시를 띄운다(백그라운드 — Claude Code 의 Monitor 나 백그라운드 명령): `bash .claude/tools/change/watch.sh`.
   놓친 사건이 있을 수 있으면 `bash .claude/tools/change/watch.sh --since 20`.
   **headless(`claude -p`) · 한 번에 끝나는 회차**에서는 끝나지 않는 감시를 띄우지 않는다(띄우면 그 회차가 끝나지 않는다) —
   `bash .claude/tools/change/watch.sh --once` 로 쌓인 줄만 읽고 처리한다.
   감시는 지난 감시가 본 자리부터 이어 보여 준다. Monitor 가 시간이 다 되어 끝나면 묻지 않고 같은 명령으로 다시 켠다. 한 작업 공간에 감시는 하나만.
2. `bash .claude/tools/change/check.sh` — 「놓친 사건」 · 「잇지 않은 새 요청」이 있으면 5 의 표대로 먼저 처리한다.
3. `python3 change-board/collector/schedule.py status` — 「올라 있지 않음」이거나 스냅숏이 5분보다 오래됐으면 사람에게 알리고
   `software-factory` 스킬의 수집기 단계를 따른다.

## 2. 채팅 요청 → change

1. **먼저 셋으로 나눈다**(뜻은 내가 읽고 판단한다 — 낱말 규칙 없이):
   - **질문**(현황 · 「어떻게 구현됐어」 · 「반영됐니」처럼 답만 하면 되는 것)과 **단순 작업**(아래 7): change 를 만들지 않고
     `bash .claude/tools/change/qa.sh new --kind <질문|단순작업> --text "<사람 말 그대로>" --interpret "<해석 한 줄>"` → `qa.sh start <번호>` →
     조사 · 작업 → `qa.sh answer <번호> --answer-file <답 md> [--links "<커밋 · 주소>"]`. 답은 시트 「질문」 탭 · 대시보드에 남는다.
   - **change**(고객 화면이나 운영 데이터가 바뀌는 제품 일): 아래 2부터.
2. **저장소를 고른다.** 등록 저장소는 `change-board/collector/repos.json`(약칭 · 경로). 요청이 여러 일이면 change 를 여럿으로 나눈다.
3. **원문 파일**: 사람이 한 말을 그대로 임시 파일에 쓴다(예: `/tmp/req-<이름>.txt`).
4. **해석 proposal 파일**: 원문 · 첨부 · 저장소의 기존 기능을 읽고 쓴다. 꼴은 `references/proposal.md`.
   `## Why` · `## What Changes` 는 꼭 있어야 하고, `## 요청` 절은 넣지 않는다(도구가 쓴다).
   이미 한 일을 고치는 요청이면 `same-issue.py` 로 판정하고, 나온 인자(`--follows …`)를 6 에 붙인다.
5. **이름 · 제목**: 이름은 영문 kebab(`add-dark-mode-toggle`), 제목은 한 줄 한국어.
6. **만든다**:
   ```bash
   bash .claude/tools/change/new-change.sh --repo <저장소 경로> --name <이름> --title "<제목>" \
     --request-file /tmp/req-<이름>.txt --proposal-file /tmp/proposal-<이름>.md \
     [--attach <녹화 · 그림 파일 또는 링크>]... [--review-plan]
   ```
   - 기준 브랜치는 원격이 있으면 `origin/<기본 브랜치>`, 없으면 로컬 `main` 이다(`--base` 로 바꿀 수 있음).
   - `--review-plan` 은 사람이 「스펙 · 설계를 먼저 보고」 · 「검토받고 진행」처럼 계획을 먼저 보겠다고 할 때만.
   - 코드 없는 요청(문서만)은 `--no-worktree` 로 그 저장소 체크아웃에 바로 만들 수 있다.
7. **위치를 알린다**: 도구가 찍은 change 경로 · 작업 트리 · 브랜치를 사람에게 그대로 전한다.
8. **구현 전 확인**: `python3 change-board/tools/preflight.py <change 폴더>`. 끝 코드 0 · 1 · 3 모두 바로 이어 간다 — 3 이면 물음이 승인 요청에 올라갔으니 그 답에
   기대는 부분만 남겨 두고 나머지를 한다. 저장소에 `openspec/constitution.md`(원칙)가 있으면 어긋나는 것도 여기서 드러난다. 견본은 `change-board/constitutions/example.md`.
9. 계획 검토면 3, 아니면 곧바로 4.

### 사람 승인이 필요한 일 — 승인 요청(v1.8)

Accept 로 덮이지 않는 일(회사 사이트 push · 운영 SQL · 비공개 저장소 만들기 · 지우기 · 공개 범위 바꾸기 · 사업 결정)은 하기 전에 묻는다:

```bash
bash .claude/tools/change/ask.sh new --title "<한 줄>" --kind <push|merge|deploy|sql|delete|decide|other> [--change <key>] --body-file /tmp/ask.md
#   본문 네 줄: - 무엇을 · - 왜 · - 영향(어디가 바뀌나) · - 되돌리는 법
```

채팅에도 번호(`A-MMDD-NN`)와 한 줄을 적는다. 답은 감시에 `answer` 로 온다(아래 5). 사람이 채팅으로 답하면
`ask.sh answer <번호> --decision approve|reject|comment --by chat` 로 같은 기록을 남긴 뒤 처리한다.

## 3. 계획 검토(문서를 먼저)

1. 작업 트리의 change 폴더에 스펙 델타(`specs/<capability>/spec.md`, 꼴은 `references/spec-delta.md`)와 `design.md`(ADR —
   `feature-ship-studio/references/design-and-adr.md`, Mermaid 클래스 · 시퀀스 그림)를 쓴다. 구현은 아직 하지 않는다.
2. `openspec validate <이름>` 이 통과하는지 본다. 이 문서들은 작업 트리에 커밋해 둔다(`git add openspec && git commit`).
3. 사람에게 알리고 멈춘다: 「대시보드에서 proposal(PO) → spec(비즈니스) → design(아키텍트) 차례로 승인해 주세요」.
4. 감시에 `plan-approved` 가 오면 4 로 간다. `reject` 가 오면 5 의 거절 처리.

## 4. 구현 → 검수 요청

작업은 **작업 트리 안에서만** 한다(`<저장소>-<이름>`, 브랜치 `feat/<이름>`). 서브 에이전트에게 맡길 때는 `.claude/tools/change/verify-brief.md` 의 갈래 A(기본) 또는
B(스펙 · 설계 먼저)를 브리프에 적고, `effort.py show <key> --json` 의 `model` · `effort` 가 있으면 그대로 넣는다. `mockFirst` 가 참이면 화면 시안부터 올린다.

1. 구현한다. 기능 작업이면 `feature-ship-studio` 의 칸(시험 · 회귀 · 스펙 · 설계 노트 · 영상 · 튜토리얼 · 제품 페이지)을 따른다.
2. 시험을 돌린다(단위 · 화면). 통과한 명령과 결과를 record.md 에 적는다.
3. 스펙 델타를 실제에 맞춰 쓴다(`references/spec-delta.md` — `## ADDED Requirements` · `### Requirement:` · SHALL · `#### Scenario:`).
   아키텍처가 바뀌었으면 design.md(그림마다 바로 아래에 「그림 설명」 — 기존 · 더함 · 새로). 맞게 썼는지는 `bash .claude/tools/change/spec-check.sh <change 폴더>`.
   영향 수준은 `impact-level.py note` 로 한 줄. 모델을 부르는 기능이면 `prompts.json` 에 프롬프트를 남긴다. `tasks.md` 는 한 일의 체크 목록으로 남긴다.
4. record.md(`references/record.md`): 한 일 · 시험 · 검수자가 열어 볼 영상 · 사진 · 문서(없으면 까닭 — 둘 다 없으면 검수 요청이 거절된다) · 범위 밖 · 남은 것.
5. **커밋한다**: 작업 트리에서 `git add -A && git commit -m "<이름>: <요약>"`. 원격이 있는 저장소면 `git push -u origin feat/<이름>` 뒤
   PR 을 연다(`gh pr create --draft` — 일하는 동안 초안).
6. **검수 요청**:
   - PR 이 없는 저장소: `bash .claude/tools/change/review-request.sh <작업 트리>/openspec/changes/<이름>` → record.md 에 줄이 생기면
     `git add -A && git commit -m "<이름>: 검수 요청"`.
   - PR 이 있는 저장소: `gh pr ready <번호>`(초안 해제)가 검수 요청이다. review-request.sh 도 돌려 archive 미리 보기를 통과시킨다.
   - review-request.sh 가 종료 코드 2 로 거절하면(스펙 델타가 archive 에서 걸림) 찍힌 「고칠 곳」을 고치고 다시 부른다.
   - **운영에 나갈 것**(운영 SQL · 사이트 가지 · 배포 PR)이 있으면: 운영 반영을 켠 작업 공간(doctor 「운영 반영」 [통과])이면
     검수 요청 **전에** change 폴더에 `deploy.json` 을 쓴다(`change-board/docs/CONTRACT.md` 「운영 반영」). review-request.sh 가 먼저
     점검하고 「Accept 하면 운영에 나가는 것」을 출력한다. 꺼져 있으면 deploy.json 을 쓰지 않는다(쓰면 Accept 가 「실패: 반영 준비 —
     설정 없음」으로 멈춘다). record.md 에 적고, 운영 반영은 `service-deploy` 로 채팅 승인을 받는다.
7. 사람에게 보고한다: 「검수 대기에 올렸어요 — 대시보드에서 Accept(또는 피드백 · 거절)」. 다음 회차(1분 안)에 보드가 「검수 대기」가 된다.

## 5. 감시 사건 처리

감시 줄 꼴: `change 보드: <종류> <key> — <처리 결과>[ · fp=<지문>][ · 글: …]`. 자세한 내용은 상태 폴더의 `inbox.jsonl` 마지막 줄들
(`bash .claude/tools/change/watch.sh --since 5` 또는 그 파일을 읽는다).

| 종류 | 할 일 |
|---|---|
| `propose`(새 요청) | key = 저장소 약칭(또는 `auto` — 내가 저장소를 고름). inbox 줄의 `text` · `attachments` · `review` · `source` · `fp` · `repoPath`(auto 면 `repos`)를 읽는다. 음성(`kind: audio`)은 `transcribe.py <url> --out <폴더>` 로 받아쓴다. 그다음 2 와 같이 만들되 `--source "<source>" --event-fp <fp>` 를 붙이고, `review` 가 참이면 `--review-plan`, 첨부 링크는 `--attach "[<이름>](<url>)"`. 같은 fp 로 여러 change 를 만들면 key 가 쌓인다. 만들지 않기로 하면 `python3 change-board/collector/collect.py link-request --fp <fp> --fail "<까닭>"`. 만든 뒤 3 또는 4 |
| `approve` | 알림만(누가 어느 문서를 승인했는지). 할 일 없음. (v1.7) 뒤 문서를 승인하면 앞의 미승인 문서도 함께 승인된다(누적 — 역할이 다 있을 때만) |
| `plan-approved` | 구현 시작 — 그 change 의 작업 트리에서 4 |
| `reject` · 되돌림(spec · design) | 글(까닭)대로 그 문서를 고친다. 계획 검토 change 면 고친 문서를 커밋하고 다시 승인을 기다린다. 검수 대기였으면 `review-request.sh <폴더> --clear` → 고침 → 4 의 5 · 6 |
| `reject` · 버림(proposal) | 일을 멈춘다. (v1.8.1) 수집기가 작업 트리 · 로컬 가지 · 원격 가지를 지우고(PR 은 닫음) 상태 폴더 `discarded/` 에 보관본을 14일 남긴다. 되살리라는 말이 채팅으로 오면 `python3 change-board/tools/restore-dropped.py <key>` |
| `feedback` | (`ended: true` 면 끝난 change 다 — 다시 열지 않고 `--follows <key>` 로 후속 change 를 만든다. 글이 실은 질문이면 고치지 말고 답한다. 구조를 바꾸는 피드백이면 `impact.py --apply` 를 함께 부른다) 글이 record.md 「## 피드백」에 붙었다(작업 트리가 없으면 상태 폴더 `feedback/<key>.md`). 반영한다 — 검수 대기였으면 먼저 `--clear`, 고친 뒤 다시 검수 요청 |
| `accept` | 진행 중 · 병합됨이면 알림만. 멈춤(`실패: …` · `작업 트리에 미커밋 …` · `먼저 병합 필요 …`)이면 까닭을 고친다 — 충돌이면 PR 브랜치에 main 을 merge(리베이스 · force 금지) → 시험 → 푸시. 사람에게 「다시 Accept 해 주세요」. 운영 반영 멈춤: 병합 전(`실패: deploy.json …` · `실패: 반영 준비 …` · `실패: 운영 SQL …`)이면 고친 뒤 다시 Accept(적용한 SQL 은 건너뜀), 결과 끝이 ` · 코드는 병합됨 <sha>` 면 다시 Accept 하지 않고 남은 항목을 채팅 승인으로 마무리 |
| `hold` · `unhold` | hold: 그 change 의 일을 멈추고 새 일을 맡기지 않는다. 걸린 물음도 다시 올리지 않는다. unhold: 줄에 「이어서 처리할 답 A-…」가 있으면 그 답부터 처리하고 이어 간다 |
| `wait` 풀림 | 줄의 `left` 가 비었을 때만 이어 간다. 앞 작업의 design.md 를 읽고 이 change 의 설계 · 할 일을 맞춘 다음, 달라진 것은 `progress_report.py change` 로 알린다. 앞 작업이 버려졌으면 까닭을 읽고 이어 갈지 정한다 |
| `qa-ask` | 카드에서 온 질문이다. 작업 지시가 아니다 — 고치지 말고 읽어 본 뒤 `qa.sh answer` 로 답한다 |
| `video` | 사람이 카드에서 영상을 부탁했다. `.claude/tools/change/video-brief.md` 대로 만들어 record.md 「## 영상」에 링크를 남긴다 |
| `scout` | 조사 에이전트가 새 항목을 올렸다. 사람이 채택하면 `propose` 로 온다 |
| `impact-report` | 상세 영향도 보고서가 만들어졌다. 운영에서 잴 것이 있으면 사람 승인 뒤 읽기 전용으로 잰다 |
| `drop` | 일을 멈춘다. (v1.8.1) 수집기가 PR 을 닫고 작업 트리 · 가지 · 원격 가지를 지운다(보관본 14일 — 되살리기는 위와 같음). 쓰는 프로세스가 있어 못 지우면 결과에 「지우지 못함(…)」 — 그 프로세스를 끝낸 뒤 `sweep-dropped.py --apply` |
| `answer`(v1.8) | 승인 요청의 답. `held: true` 면 답만 받아 두고 보류가 풀릴 때까지 시작하지 않는다. 승인이면 그 일을 하고 `ask.sh done <번호> --result "<한 일 · 커밋 · 주소>"`(못 하면 `fail`). 거절 · 의견이면 따르고 채팅에 알린다 |
| `qa-ack` · `qa-followup` · `qa-reclass`(v1.8) | 확인함: 할 일 없음. 다시 묻기: `qa.sh new --kind 질문 --follow <번호> --text "<글>"` 로 이어진 질문을 받아 답한다. change 로 바꾸기: 2 대로 change 를 만든 뒤 `qa.sh to-change <번호> --change <key>` |
| `research`(v1.8) | 아키텍트 · PO 가 design 검토 단계나 그 뒤에 「추가 연구」를 눌렀다. 글이 우려 원문이다. `tech-spike` 스킬로 서브에이전트를 띄워 change 폴더 `research/` 에 보고서를 남긴다(design.md 는 승인 전이면 고치고, 승인 뒤면 「연구 결과」 절만). 연구가 끝나도 검수 요청은 따로 |
| `marketing` · `marketing-skip`(v1.9 · 선택 단계) | 「종료」 change 에 PO 가 홍보를 정했다(질문 큐에 분류 「마케팅」 `Q-…`, 줄의 `items` = blog · card · shorts · product, `auto`). 회사 사이트 · 블로그 · 쇼츠를 쓰는 작업 공간이면 `qa.sh start <Q>` → 고른 것을 사이트 가지에 만든다(쇼츠는 `product-shorts-studio`) → `auto` 면 확인 뒤 올리고 `qa.sh answer <Q> --links "<주소> · 커밋"`, 아니면 `ask.sh new --kind push --title "홍보 미리 보기 — …"`(본문에 미리 보기 주소)로 묻고 승인 뒤 올린다. 홍보 단계를 쓰지 않는 작업 공간이면 `qa.sh fail <Q> --result "이 작업 공간은 홍보 단계를 쓰지 않음"`. `marketing-skip` 은 알림만. **학습용 회사(약칭 `sample-…`)의 change면** `growth-loop` 스킬 1을 따른다. 사이트 저장소에 change를 만들어 홍보 글 초안을 작성한다. `auto`여도 게시하지 않고 「검수 대기」에서 멈춘다. `qa.sh answer`는 해당 카드가 병합된 뒤에만 실행한다. 글이 버려지면 `qa.sh fail`을 실행한다 |
| `루프: …`(선택, 학습용 회사를 켰을 때) | 아직 홍보하지 않은 기능, 작성을 시작했지만 검수를 요청하지 않은 홍보 글, 대시보드에서 받은 홍보 요청 중 마무리할 요청, 승인 요청에 답이 온 개선안, 승인됐지만 구현을 시작하지 않은 개선안, 병합이 끝나 효과를 측정할 개선안이 있는지 알리는 줄이다. `growth-loop` 스킬의 「감시 줄」 절을 따른다. 홍보 글 자동 작성이 꺼져 있으면 홍보할 기능이나 작성이 멈춘 홍보 글이 있다고만 알리고, 요청받지 않은 글은 쓰지 않는다 |
| `음성 …: V-…`(선택 — AI CTO 를 켰을 때) | 말 · 글로 온 일이나 질문, 영상 · 그림에 표시한 고칠 점이다. `references/ai-cto-lines.md` 대로 한다 |
| propose 의 `hint`(v1.8) | 대시보드에서 「질문」 · 「단순 작업」으로 보낸 새 요청. 2 의 1 처럼 `qa.sh new --kind <질문|단순작업> --from-request <fp> --text "<글>"` 로 받는다(다음 회차에 그 줄이 「Q-… 으로 접수」) |

## 6. Accept 뒤 · 채팅 승인

- Accept 를 받으면 수집기가 한다: PR 저장소는 archive 커밋 → CI → 병합, 원격 없는 저장소는 작업 트리 브랜치에서 archive 커밋 → 로컬
  main 에 `--no-ff` 병합. 결과는 감시에 `accept … 병합됨 …` · 보드 「종료」.
- 운영 반영(운영 SQL · 사이트 push · 배포): 운영 반영을 켠 작업 공간에서는 그 change 의 `deploy.json` 에 적힌 것을 수집기가 Accept 때 한다
  (Accept 가 곧 승인 — 운영 SQL 은 병합 전, 나머지는 병합 뒤). 꺼져 있거나 deploy.json 밖의 일은 Accept 와 별개로 사람의 승인을 받는다(`service-deploy`).
- 사람이 **채팅에서** 「병합해」라고 하면: 브랜치에서 `openspec archive <이름> -y` → 커밋 「archive: <이름>」 → main 에
  `git merge --no-ff feat/<이름> -m "Merge feat/<이름> — 채팅 승인"`(PR 저장소는 `gh pr merge --merge`). 권한 검사가 막으면 우회하지 말고 묻는다.

## 7. 단순 작업 — change 없이 바로

사람이 정한 규칙: 보드 · 대시보드 · 수집기 · 내 도구(`.claude/tools/*` · 스킬 스크립트) · 작업 트리와 디스크 정리 · 대시보드 다시 빌드처럼
**고객 화면이나 운영 데이터가 바뀌지 않는** 일은 change · 작업 트리 · 영상 없이 그 자리에서 고치고, 시험을 돌린 뒤 커밋하고 짧게 보고한다.
헷갈리면 「고객 화면이나 운영 데이터가 바뀌나?」로 가른다. 바뀌면 change 다.

## 8. 막힐 때

| 보이는 것 | 까닭 · 할 일 |
|---|---|
| new-change.sh 「openspec/ 가 없는 저장소」 | 그 저장소에서 `openspec init --tools claude` 를 먼저(사람 승인 없이 해도 됨 — 저장소 설정) |
| 「작업 트리 자리가 이미 있음」 · 「브랜치가 이미 있음」 | 같은 이름의 change 가 있다. 다른 이름을 고르거나, 그 change 를 이어서 한다 |
| 대시보드에 change 가 안 보임 | 저장소가 repos.json 에 없거나 꺼짐 · 수집기가 안 돔(`schedule.py status`) · 1분 기다림 |
| 「접수」에 머묾 | proposal 이 원문뿐 — 해석 절을 채운다 |
| 「구현 중」에서 안 넘어감 | review-request 를 안 했거나(PR 없는 저장소) PR 이 초안 |
| Accept 가 「거절: 아직 검수 대기가 아님(…)」 | 4 의 6 을 마치지 않았다 |
| Accept 가 「실패: 반영 준비 — 설정 없음(…)」 | 운영 반영이 꺼진 작업 공간인데 change 폴더에 deploy.json 이 있다. 사람이 켜기로 하면 `software-factory` 12, 아니면 deploy.json 을 빼고 다시 검수 요청 |
| link-request 「경고: … 잇지 못함」 | 찍힌 명령을 그대로 손으로 돌린다 |
