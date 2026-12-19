# 12장. 메모리 · 훅 · 도구

> 사람이 정한 규칙은 메모리 파일 하나에 하나씩 담기고, `MEMORY.md` 색인에 연결됩니다. 팀이 함께 쓸 규칙은 씨앗(`.claude/memory/`)으로 커밋합니다. 훅은 SessionStart `load-env.sh` 하나뿐이고, change 도구는 `.claude/tools/change/`에, 공용 잠금은 `reclock.sh`에 있습니다.

## ① 말로 시키기

### 규칙 하나 기억시키기

```text
앞으로 시험 계정 이름은 지어낸 이름만 써. 기억해.
```

Claude는 자동 메모리 폴더에 파일을 하나 쓰고, `MEMORY.md`에 한 줄을 더합니다. 다음 회차부터는 말하지 않아도 이 규칙을 따릅니다.
틀린 기억은 말로 지웁니다. 「시험 계정 규칙 기억 지워」라고 하면 Claude가 그 파일과 색인 줄을 함께 지웁니다.

### 팀 씨앗으로 올리기

자동 메모리는 각자의 컴퓨터에만 쌓입니다. 팀 모두가 알아야 할 규칙은 씨앗으로 옮겨야 새로 온 사람에게도 전해집니다.

```text
시험 계정 이름 규칙을 팀 씨앗으로 올려 줘
```

Claude는 그 파일에 회사 고유의 사실(실제 사람 이름 · 내부 주소 · 키)이 없는지 확인한 뒤 `.claude/memory/`로 옮기고, 템플릿의 `MEMORY.md`에도 한 줄을 더합니다. 사람이 그 결과를 보고 커밋을 승인합니다.
동료들은 받아 온 뒤 「메모리 씨앗 다시 넣어 줘」라고 말하면 됩니다. 그러면 Claude가 `bash install/install.sh`를 부릅니다. 이미 있는 씨앗까지 새 내용으로 바꾸려면 `--force`를 붙입니다.

### 훅 점검

```text
훅 점검해 줘
```

Claude는 doctor의 「3. 자리표시자 · 메모리 · 훅」 절을 봅니다. 이 템플릿의 훅은 SessionStart의 `load-env.sh` 하나뿐입니다. 요청과 진행 상황은 수집기가 저장소의 change 폴더에서 읽어 시트에 씁니다.

### 공용 잠금

```text
Playwright 전체 회귀 돌려 줘
```

브라우저 · 녹화 · 공용 포트를 쓰는 긴 시험은 다른 세션과 겹치지 않게 잠금을 걸고 돌립니다. Claude가 이렇게 부릅니다.

```bash
bash "$CLAUDE_PROJECT_DIR/.claude/tools/reclock.sh" run full-e2e -- npx playwright test
```

잠금이 잡혀 있으면 풀릴 때까지 기다렸다가 돌리고, 자신이 건 잠금만 풉니다. 다른 세션의 잠금은 지우지 않습니다.

## ② 화면

- Claude Code 안에서 `/memory`를 입력하면 메모리 파일을 열어 볼 수 있습니다. 내용을 고칠 때도 대화로 시키는 것이 기본입니다.
- `/hooks`에서 지금 적용된 훅을 봅니다. `SessionStart` 하나가 보여야 합니다. `settings.json`을 바꾼 뒤에는 `/hooks`에서 검토하거나 Claude Code를 다시 열어야 바뀐 설정이 적용됩니다.
- doctor 출력:

```
== 3. 자리표시자 · 메모리 · 훅
[통과] 자리표시자 — 본문에 남은 <YOUR_…> 없음
[통과] 메모리 — 씨앗 N개 → ~/.claude/projects/…/memory
[통과] 훅 — SessionStart load-env.sh(.env 설정값 → Bash)

== 4. change 도구
[통과] change 도구 — new-change · review-request · watch · attach · transcribe
[통과] 스킬 — change-board · software-factory
```

## ③ 만들어진 것 읽기

### 메모리 파일 하나

메모리 파일 하나에는 규칙 하나가 담깁니다. 씨앗은 「사람이 정한 규칙」을 담는 형식으로 되어 있습니다.

```markdown
---
name: test-account-names
description: 시험 계정 · 시험 데이터의 사람 이름은 지어낸 것만 쓴다 — 공개 저장소 · 스크린숏에 실명이 남지 않게
metadata:
  type: feedback
---
시험 계정과 시험 데이터의 사람 이름은 지어낸 것만 쓴다.

**사람이 정한 규칙:** 「앞으로 시험 계정 이름은 지어낸 이름만 써」

**Why:** 시험 데이터와 화면 사진은 공개 저장소 · 영상에 그대로 남는다.

**How to apply:**
- 새 시험 계정을 만들 때 가나다 이름(예: 하윤 · 민서)을 쓴다. 관련 [[public-repo-no-live-vuln]]
```

읽을 때 확인할 점은 다음과 같습니다.

- **머리말**: `name`(파일 이름과 같음) · `description`(한 줄 요약 — Claude가 이것을 보고 필요한 파일을 엽니다) · `metadata.type`입니다.
- **「사람이 정한 규칙」**의 「」 안에는 사람이 실제로 한 말이 들어갑니다. 결정 기록과 같은 원칙입니다.
- **Why**가 있어야 비슷하지만 다른 상황에서 규칙을 기계적으로 적용하지 않고 판단할 수 있습니다.
- **How to apply**는 적용하는 법입니다. `[[다른 메모리]]`로 관련 규칙을 잇습니다.

| 종류(`type`) | 무엇 | 예 |
|---|---|---|
| `feedback` | 일하는 법 — 사람이 고쳐 준 규칙 | 영상은 일부 공개 · 알림 없이 |
| `project` | 프로젝트의 사실 — 위치 · 명령 · 주의할 점 | 기능별 작업 트리 위치, 다시 만드는 명령 |
| `user` | 사람 · 팀에 대한 정보 | 팀 프로필 |
| `reference` | 자료가 있는 곳 | 결정 기록 · 스펙 · 시트 위치 |

### MEMORY.md 색인

`MEMORY.md`는 색인입니다. 파일마다 한 줄(`- [제목](파일.md) — 한 줄 요약`)만 둡니다. Claude Code는 회차를 시작할 때 이 색인을 읽고, 필요한 파일을 그때그때 엽니다. 색인이 길면 앞부분만 읽히므로 짧게 유지합니다.

### 이 템플릿의 주요 씨앗

| 씨앗 | 담은 규칙 |
|---|---|
| `change-first-requests` | 요청 1건 = change 1건. 해석 proposal → `new-change.sh` → 위치 알림 → 「검토 후」가 없으면 곧바로 구현 |
| `change-review-roles` | proposal = PO · spec = 비즈니스(PO 또는 UI/UX) · design = 아키텍트, 승인 · 거절은 사람이 대시보드에서만 |
| `change-board-loop` | 회차를 시작하면 감시를 띄우고 수집기가 도는지 확인. 사람이 누른 일은 수집기를 거쳐서만 받음 |
| `merge-on-review` | 끝난 일은 병합하지 않고 「검수 대기」에. Accept → 수집기가 archive · 병합 |
| `merge-after-conflict-fix` | 「병합 실패」는 main만 합쳐 풀고 시험, 다시 검수받지 않음 |
| `accept-means-deploy` | 운영 반영을 켜면 Accept 한 번으로 `deploy.json`에 적은 운영 반영까지. 꺼져 있으면 운영 SQL · 사이트 · 배포를 채팅으로 승인받음 |
| `simple-work-no-ceremony` | 내부 도구 · 보드 · 정리는 change 없이. 「고객 화면이나 운영 데이터가 바뀌나?」 |
| `board-progress-updates` | tasks.md를 단계 계획으로 쓰고 단계마다 체크, record.md에 한 줄 |
| `tutorial-prompt-first-order` | 교재는 ① 말로 시키기 → ② 화면 → ③ 만들어진 것 읽기 |
| `feature-ship-bundle` · `explain-demo-videos-always` | 아홉 칸, 영상 두 편 |
| `human-approval-gates` | 운영 DB · 릴리스 태그 · 공개 범위 · 메일 발송 · 결제 · 삭제 · 유료 생성은 사람의 승인 |
| `team-profile` · `where-things-live` | (회사가 채움) 우리 팀의 결정권자 · 자율 수준 · 언어 · 목소리, 자료가 있는 곳 |

### 훅 — `.claude/settings.json`

```json
"hooks": {
  "SessionStart": [
    {"hooks": [{"type": "command", "command": "bash \"$CLAUDE_PROJECT_DIR/.claude/tools/load-env.sh\" 2>/dev/null || true", "timeout": 10}]}
  ]
}
```

`load-env.sh`는 회차를 시작할 때 `.env`의 **설정값**을 그 회차의 모든 Bash 명령에 넘깁니다. 그래서 `prodcheck.sh`처럼 `PROD_URL`을 쓰는 도구가 값을 그대로 씁니다.
이름에 KEY · TOKEN · SECRET · PASSWORD · PASS가 들어간 비밀값, 빈 값, 아직 자리표시자인 값은 넘기지 않습니다. 비밀값은 그 값을 쓰는 도구가 `.env`에서 직접 읽습니다. 이 훅은 아무것도 출력하지 않습니다.

### 도구 — `.claude/tools/`

| 도구 | 하는 일 |
|---|---|
| `change/new-change.sh` | change · 작업 트리 · 브랜치를 한 번에 만듦(5장) |
| `change/review-request.sh` | archive 미리 보기 뒤 record.md에 검수 요청 줄(7장) |
| `change/watch.sh` | 감시 — 수집기가 남긴 사건과 수집기 오류를 한 줄씩(`--since N`으로 놓친 줄 다시 보기, `--once`는 쌓인 줄만 찍고 끝냄 — headless 회차용) |
| `change/attach.py` | 그림 · 녹화를 드라이브 「작업 요청 첨부/<이름> · <제목>」에 올림(9장) |
| `change/transcribe.py` | 음성 요청 받아쓰기(로컬 whisper) |
| `reclock.sh` | 긴 시험 · 녹화를 한 번에 하나씩 돌리는 공용 잠금 |
| `prodcheck.sh` · `run_prod_sql.py` | 운영 번들 확인, 승인받은 SQL 실행(11장) |
| `check_mermaid.mjs` | ADR의 Mermaid 그림을 그려 확인(6장) |
| `load-env.sh` | SessionStart 훅이 부르는 `.env` 설정값 넘기기 |
| `video/` | 녹화기 · 편집기 · 설명 영상 · 업로드(10장) |

`watch.sh`가 출력하는 줄은 두 가지 형식입니다.

```
감시: <상태 폴더> (inbox.jsonl · collector.log)
소프트웨어 공장: accept notes/add-dark-mode-toggle — 병합됨 1a2b3c4 · archive openspec/changes/archive/2026-12-07-add-dark-mode-toggle
change 수집기: <오류 줄>
```

`change 보드:` 줄은 사람이 대시보드에서 누른 일을 수집기가 처리한 결과이고, `change 수집기:` 줄은 수집기 로그의 오류입니다. Claude는 `change 보드:` 줄을 받으면 스킬 `change-board` 5절의 표대로 처리합니다.

## 확인 문제

1. 메모리에 「Why」를 꼭 적는 까닭은 무엇인가요?
2. 내 컴퓨터에서 Claude가 배운 규칙을 동료도 따르게 하려면 무엇이라고 말하나요?
3. 운영 키를 `.env`에 넣었습니다. SessionStart 훅이 그 키를 모든 Bash 명령에 넘기나요?

<details><summary>정답</summary>

1. 까닭을 알아야 비슷하지만 다른 상황에서 규칙을 기계적으로 적용하지 않고 판단할 수 있기 때문입니다.
2. 「이 규칙을 팀 씨앗으로 올려 줘」라고 말합니다. Claude가 회사 고유의 사실이 없는지 확인해 `.claude/memory/`로 옮기고, 사람이 커밋을 승인하면 동료는 받아 온 뒤 씨앗을 다시 넣습니다.
3. 넘기지 않습니다. 이름에 KEY · TOKEN · SECRET · PASSWORD · PASS가 들어간 값은 건너뜁니다. 그 키를 사용하는 도구가 `.env`에서 직접 읽습니다.

</details>

이전: [11장. 운영 반영](11-deploy.md) · 다음: [13장. 점검표 · 문제 해결](13-checklist-troubleshooting.md)
