# 8장. 기능 묶음 — 아홉 칸

> 기능 작업은 코드만으로 끝나지 않습니다. 계획부터 기록까지 아홉 칸을 채우고 `ship_check.py`로 빈칸을 확인한 뒤 검수 요청을 합니다. 스펙 · 시험 카탈로그 · 결정 기록도 이 묶음에 들어갑니다. 고객 화면이나 운영 데이터가 바뀌지 않는 단순 작업은 change 없이 바로 합니다.

요청한 사람은 「쭉 다 해」라고 한 번만 말하고, 작업자가 중간에 묻지 않고 끝까지 마치기를 바랍니다. 칸 하나가 빠지면 기능은 있는데 아무도 모르는 상태가 됩니다.
그래서 Claude는 처음에 칸을 정하고, 마지막에 빈칸이 없는지 기계로 확인합니다. 절차는 스킬 `feature-ship-studio`에 있습니다.

## ① 말로 시키기

5장의 「notes-app 에 다크 모드 토글 붙여 줘」 한마디로 이 묶음 전체가 시작됩니다. 일부만 말해도 마찬가지입니다. 「구현하고 테스트까지」, 「영상도 찍어」, 「튜토리얼에 넣어」, 「끝까지 완주해」라고 해도 Claude는 아홉 칸을 모두 챙깁니다.
빼고 싶은 칸이 있으면 말로 요청합니다. 「영상은 빼」라고 하면 Claude가 영상을 만들지 않고, record.md에 그 까닭을 적습니다.

### 아홉 칸

| 칸 | 결과물 | 어디에(기본 모양) |
|---|---|---|
| 1 계획 | 기존 구현 대조, 범위, 시나리오 목록, 결정 | `docs/<feature>/plan.md` |
| 2 구현 | 코드 · SQL 이주 · 화면 | change 작업 트리(`<저장소>-<이름>`, 브랜치 `feat/<이름>`) |
| 3 시험 | 단위 + HTTP E2E(실제 DB · 실제 서버) | `server/test/*.test.js`, `*.e2e.mjs` |
| 4 회귀 | 판단 사례 JSON + Playwright 회귀 묶음 + 카탈로그 표 | `server/test/*-cases.json`, `e2e/tests/feature/*.spec.js`, `e2e/README.md` |
| 5 스펙 | change의 스펙 델타 + 증거 폴더 + 설계 노트 + 아키텍처가 바뀌면 ADR | `openspec/changes/<이름>/` · `openspec/specs/<capability>/e2e/` · `docs/<feature>/design.md` |
| 6 영상 | 구현 설명 · 데모 두 편, 유튜브 일부 공개 → record.md 「## 영상」 | 10장 |
| 7 튜토리얼 | 따라 하기 장 하나 | 사이트 `tools/<docs>/src/<chapter>.md` — 10장 |
| 8 제품 페이지 | 기능 카드 + 영상 갤러리 카드 + 영문판 그 페이지만 | 사이트 `contents/<product-page>.html` — 10장 |
| 9 기록 | CHANGELOG, 메모리, 마무리 보고 | `CHANGELOG.md` `[Unreleased]`, 메모리 폴더 |

경로는 Node 서버 + 웹 앱 + 정적 사이트 구성의 기본 형태입니다. 스택이 다르면 칸은 그대로 두고 경로만 바꿔 `ship.json`에 적습니다.

### Claude가 지키는 원칙

- **시나리오 하나가 네 가지 결과물이 됩니다.** 계획에 적은 시나리오 하나에서 E2E 단계 · 녹화 단계 · 스펙의 WHEN/THEN · 튜토리얼의 따라 하기가 모두 나옵니다. 그래서 시나리오는 처음부터 사람이 화면에서 따라 할 수 있는 말로 씁니다.
- **실제로 돌린 것만 보여 줍니다.** 영상은 실제 앱에서 시험을 돌릴 때 찍고, 수치 · ID는 그 실행에서 나온 값을 씁니다.
- **기존 구현을 먼저 찾습니다.** 제품에 이미 있는 알림 · 권한 · 스케줄 같은 구현 위에 기능을 더하고, 같은 것을 따로 만들지 않습니다.
- **사람에게만 묻습니다.** 로그인, 권한 때문에 막힌 배포, 공개 범위, 목소리 같은 취향만 묻습니다. 나머지는 합리적으로 정해 계획의 「결정」 칸과 proposal의 「확인할 것 · 위임 판단」에 적고 진행합니다.
- **진행이 보이게 합니다.** 구현을 시작할 때 tasks.md에 단계 계획을 쓰고 단계마다 체크합니다. 오래 걸리는 단계는 30분쯤마다 record.md 「## 한 일」에 지금 하는 일을 한 줄 덧붙입니다. 수집기가 작업 트리의 미커밋 파일까지 1분마다 읽으므로 커밋을 기다리지 않아도 됩니다.

### 결정 기록

일하다가 사람이 정한 것(「그대로 구현」, 「빼자」)이나 판단을 맡긴 것(「네 의견대로」)은 그 일을 마칠 때 결정 기록에 남깁니다.

```text
검색은 치면 바로 줄어들고, 지우면 다 돌아오게 해. 대기 시간은 네가 정해.
```

Claude는 이 말을 `<YOUR_DECISIONS_REPO>`의 `docs/decisions/YYYY-MM.md`에 한 항목으로 적습니다(③에서 읽는 법). 쓰기 직전에는 받아 와서(pull) 그날의 마지막 번호를 다시 확인합니다. 여러 세션이 같은 날 같은 파일에 쓰기 때문입니다.

### 작은 결함도 스펙과 회귀로

「목록이 비었을 때 문구가 잘려」 같은 작은 결함도 크기와 상관없이 같은 change에 세 가지를 넣습니다. ① 스펙 델타에 관찰할 수 있는 Requirement/Scenario, ② Playwright 회귀 시험 `F-XX-NN`(판단 로직이면 단위 시험도), ③ `e2e/README.md` 「테스트 카탈로그」에 절 하나입니다. 한 번 고친 것이 다시 깨지지 않게 하기 위해서입니다.

### 단순 작업 — change 없이 바로

```text
대시보드 요약 칸 글씨 좀 키워 줘
```

소프트웨어 공장 · 대시보드 · 수집기 · 내 도구(`.claude/tools/*` · 스킬 스크립트) · 작업 트리와 디스크 정리 · 대시보드 다시 빌드처럼 **고객 화면이나 운영 데이터가 바뀌지 않는 일**은 change · 작업 트리 · 영상 없이 그 자리에서 고칩니다. 시험을 돌리고 커밋한 뒤 짧게 보고합니다.
헷갈리면 「고객 화면이나 운영 데이터가 바뀌나?」로 판단합니다. 바뀌면 change입니다. 이 판단은 Claude가 요청의 뜻을 읽고 합니다. 낱말 규칙으로 구분하지 않습니다.

## ② 화면

### ship_check 출력

마지막에 Claude가 이렇게 부릅니다.

```bash
python3 .claude/skills/feature-ship-studio/scripts/ship_check.py docs/dark-mode/ship.json
```

칸마다 한 줄씩, `✅`(됨) · `◐`(일부) · `✗`(없음) · `—`(일부러 뺌)으로 나옵니다. 끝 줄은 합계입니다.

```
✅ plan                 …/notes-app-add-dark-mode-toggle/docs/dark-mode/plan.md
✅ tests                3개 파일
✅ regression           …
✅ spec                 …
✅ videos               …
✅ tutorial             …
—  tutorial:english     skip: 영문판은 다음 영문 동기화 때
✗  product_page         넣을 영상 ID 가 없음
✅ changelog            [Unreleased] 에 있음
✅ memory               feature-dark-mode.md

10칸 · ✗ 1 · ◐ 0
```

✗가 남으면 Claude가 그 칸을 채우거나, 채우지 못하는 까닭을 보고할 때 적습니다. 「영상은 나중에」처럼 미루지 않습니다. 빈칸이 없으면 7장의 검수 요청으로 넘어갑니다.

### 대시보드에서 보는 진행

카드의 「진행」 칸은 tasks.md의 체크 수 / 전체 수입니다(예: `5/8`). 자세히 보기 「문서」에서는 proposal · 스펙 델타 · design · tasks · record를 그대로 읽을 수 있습니다. change 폴더 밖의 문서(설계 노트 등)는 record.md에 경로가 적혀 있습니다.

## ③ 만들어진 것 읽기

### ship.json

```json
{
  "feature": "dark-mode",
  "repo": "<YOUR_WORKSPACE>/notes-app-add-dark-mode-toggle",
  "branch": "feat/add-dark-mode-toggle",
  "plan": "docs/dark-mode/plan.md",
  "tests": {"unit": ["server/test/theme.test.js"], "e2e": ["server/test/theme.e2e.mjs"]},
  "regression": {"cases": "server/test/theme-cases.json", "playwright": "e2e/tests/feature/theme.spec.js",
                 "catalog": "e2e/README.md", "catalog_heading": "다크 모드"},
  "videos": [{"slug": "dark-mode-ko", "demo": "<YOUR_WORKSPACE>/notes-app/demo/product", "youtube": "<영상 ID>"}],
  "tutorial": {"chapter": "dark-mode", "part": "화면", "english": {"skip": "영문판은 다음 영문 동기화 때"}},
  "product_page": {"file": "contents/<product-page>.html", "video_ids": ["<영상 ID>"]},
  "changelog": "CHANGELOG.md",
  "memory": "<자동 메모리 폴더>/feature-dark-mode.md"
}
```

아직 정하지 않은 칸은 지우지 않고 비워 둡니다. 빈칸도 ✗로 보고됩니다. 일부러 하지 않는 칸은 `{"skip": "이유"}`로 적습니다. 전체 형식은 `.claude/skills/feature-ship-studio/references/ship-manifest.md`에 있습니다.
읽을 때는 skip의 이유가 사람이 받아들일 만한지 봅니다.

### 본 스펙과 증거 폴더

Accept 뒤 스펙 델타가 합쳐진 본 스펙(`openspec/specs/<capability>/spec.md`)은 `# 제목` · `## Purpose` · `## Requirements` 아래에 요구사항을 정리한 형태입니다. 같은 폴더의 `e2e/`에는 증거가 있습니다.

```markdown
## 시나리오 ↔ 증거 (`results/`)

| 스펙 시나리오 | 시험 | 증거 |
|---|---|---|
| 토글을 누르면 어두운 화면이 된다 | F-TH-01 | `results/feature.txt`, `results/01-toggle-390-dark.png` |
| 다시 열어도 유지된다 | F-TH-02 | `results/feature.txt` |
```

요구사항은 함수 이름이 아니라 관찰할 수 있는 동작으로 적습니다. 오류 계약(403 · 404 · 409와 사용자에게 보이는 문구)도 Scenario로 씁니다.

### 시험 카탈로그

제품 저장소 `e2e/README.md` 「테스트 카탈로그」에는 기능마다 절이 하나씩 있습니다.

```markdown
### 7. 다크 모드 (spec `theme-toggle`, 영상 `<영상 ID>`)

| 요구사항 | 시험 | 단계 | |
|---|---|---|---|
| 토글을 누르면 어두운 화면 | F-TH-01 | feature | ✅ |
| 다시 열어도 유지 | F-TH-02 | feature | ✅ |
| 시스템 설정을 따름 | — | — | ✗ |
```

✗ 줄은 숨기거나 지우지 않습니다. 아직 채우지 못한 부분이 보여야 다음에 채울 수 있습니다. 시험이 생기면 그 줄을 ✅로 바꿉니다. 「단계별 시험 수」 표도 함께 고칩니다.

### 결정 기록

```markdown
## 2026-12-07 — 목록 검색

결정한 사람: 하윤(PO) · 근거: 채팅 12-07 10:40 · 반영: change `add-list-search`

### D-1207-01 목록 검색은 이름 일부로 좁히고, 지우면 전체로 돌아간다
- **결정**: 「검색은 치면 바로 줄어들고, 지우면 다 돌아오게 해」
- **이유**: (요청에 이유 없음)
- **세부(위임 판단)**: 입력 뒤 300ms 기다렸다 찾는다. 목록이 1,000건 아래라 화면에서 거른다.
- **상태**: 반영(change `add-list-search`)
```

- 「」 안에는 **사람이 실제로 한 말만** 씁니다. 뜻을 풀어 쓴 문장은 「」 밖에 둡니다.
- Claude가 맡아 정한 것은 「세부(위임 판단)」에 적고, proposal 「## 확인할 것 · 위임 판단」에도 한 줄 남겨 PO가 승인할 때 보게 합니다.
- 결정을 뒤집으면 옛 항목을 지우지 않고 상태를 「뒤집음(→ D-…)」으로 바꾼 뒤 새 항목을 씁니다.
- 사람 이름은 결정한 사람만 적습니다(공개 저장소라면 역할로).
- 대시보드의 문서 승인 · 거절 기록(record.md 「## 승인」)은 수집기가 쓰므로 결정 기록에 옮겨 적지 않아도 됩니다.

### 설계 노트

스펙에는 외부에 보장하는 동작만 적습니다. 그래서 같은 change에 설계 노트 `docs/<feature>/design.md`의 날짜 절을 함께 넣습니다. 날짜 절에는 변경 내용과 이유 · 구성 요소와 흐름 · 선택한 안과 제외한 안(D 번호) · 시험 ID를 적습니다.
아키텍처가 바뀌었다면 change의 `design.md`를 ADR로 씁니다(6장).

## 확인 문제

1. 「`SearchService.filter()`가 소문자로 바꿔 비교한다」는 좋은 Requirement인가요?
2. Claude가 사람에게 묻지 않고 정한 대기 시간 300ms는 결정 기록의 어디에 적나요?
3. 「소프트웨어 공장 대시보드의 버튼 색 바꿔 줘」라는 요청에 Claude는 change를 만드나요?

<details><summary>정답</summary>

1. 아닙니다. 함수 이름과 내부 동작을 적었습니다. 「대소문자를 구분하지 않는다(SHALL)」처럼 관찰할 수 있는 동작으로 씁니다.
2. 「세부(위임 판단)」에 적습니다. 「결정」의 「」에는 사람이 실제로 한 말만 넣습니다. proposal 「## 확인할 것 · 위임 판단」에도 한 줄 남깁니다.
3. 만들지 않습니다. 대시보드는 내부 도구라 고객 화면이나 운영 데이터가 바뀌지 않습니다. 그 자리에서 고치고 시험 · 커밋한 뒤 짧게 보고합니다.

</details>

이전: [7장. 검수 → Accept → 병합](07-review-accept-merge.md) · 다음: [9장. 녹화 검토](09-screen-review.md)
