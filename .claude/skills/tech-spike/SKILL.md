---
name: tech-spike
description: 설계(design.md)가 마음에 들지 않거나 기술적으로 「정말 되나?」라는 의문이 들 때, 검토자의 우려를 검증 가능한 질문 · 가설 · 판정 기준으로 바꾸고, 서로 독립적인 외부 조사(웹 검색 · 타 제품과 오픈소스 · Gemini 딥리서치 · codex 반대 의견)를 병렬로 진행해 의견을 조율한 뒤, 현재 시스템과 무관한 아주 작은 프로토타입(git 작업 트리 밖 스파이크 루트 TECH_SPIKE_ROOT의 독립 git)으로 우려의 핵심을 구현해 보고 다른 제품 · 오픈소스와 같은 조건에서 벤치마크해 「가능 / 조건부 가능 / 불가」 결론과 설계 반영 제안을 change 폴더 research/에 남기는 소규모 R&D 과정이다. "기술 검증", "스파이크", "프로토타입으로 먼저 확인", "추가 리서치", "딥리서치", "설계가 마음에 안 들어", "이게 가능한지 먼저", "벤치마크", "성능 비교해 봐", "/tech-spike", 대시보드 「research」 사건(design 검토 단계나 그 뒤)에 쓴다. 기능 구현 자체에는 feature-ship-studio를 쓰고, 단순 자료 조사 보고서만 필요하면 anthropic-skills:deep-research를 쓴다.
---

# 기술 검증(tech-spike)

까다로운 기술 목표를 제품에 넣기 전에 **밖에서 먼저 확인**한다. 우려 → 질문 → 독립 조사 여러 갈래 → 의견 조율 → 아주 작은 프로토타입 → 벤치 → 결론 · 설계 반영. 제품 저장소는 건드리지 않는다.

```
S=.claude/skills/tech-spike/scripts       # 작업 공간 루트에서
R=.claude/skills/tech-spike/references    # report-template.md · bench-guide.md
```

## 설정(작업 공간 `.env` — 세션 훅이 Bash에 넘긴다)

| 이름 | 뜻 | 비우면 |
| --- | --- | --- |
| `TECH_SPIKE_ROOT` | 스파이크 저장소를 만들 루트(예: `<YOUR_WORKSPACE>/spikes`). **어떤 git 작업 트리 안에도 있으면 안 된다** — 안이면 `new_spike.sh`가 거절한다(4). `~`로 시작해도 된다 | `~/spikes` |
| `CHROME_DEBUG_PORT` | Gemini 웹 방식이 쓸 공용 Chrome의 원격 디버깅 포트(`<CHROME_DEBUG_PORT>`). 사람이 그 Chrome에 Google 계정으로 로그인해 둔다 | 웹 방식을 쓰지 않는다(3) |
| `GEMINI_AUTHUSER` | 그 Chrome에서 사람이 로그인해 둔 계정 번호(`gemini.google.com/u/<번호>/`) | `0` |
| `TECH_SPIKE_FORBIDDEN_PORTS` | 건드리면 안 되는 Chrome 포트(쉼표로 나눔 — 다른 일이 쓰는 Chrome 등) | 없음 |
| `GEMINI_API_KEY` | 있으면 Gemini API의 Deep Research 에이전트를 쓴다(유료 · 비밀값 — 스크립트가 `.env`에서 직접 읽는다) | 웹 방식 |
| `TECH_SPIKE_CODEX_MODEL` | codex 의견 갈래의 모델(`<YOUR_POLISH_MODEL>`) | 스크립트 기본값(회사 모델과 다르면 꼭 적는다) |

## 입력

- **change 폴더**: `…/openspec/changes/<이름>`(작업 트리). archive된 change는 받지 않는다 — 새 change를 사용한다.
- **우려 글**: 검토자가 적은 글을 그대로 사용한다. 채팅 · 대시보드 「research」 사건의 글 · design 거절 까닭(record.md 「## 승인」의 거절 줄) 중 어느 것이든 가능하다.
- **첨부**(있으면): 그림 · 녹화 · 링크. brief.md에 링크만 적는다.
- 대시보드 「research」 사건: 보드 v1.8이 inbox에 넣는 줄을 받는다. key로 change 폴더를 찾고, 글을 우려 원문으로 쓴다. 줄의 형식은 보드 v1.8 규약을 따른다. 그전에는 채팅으로 받는다.

## 한도(시간 · 비용)

| 항목 | 상한 |
| --- | --- |
| 한 바퀴 전체(사람 개입 없이) | 3시간. 넘으면 결론은 「중단」으로 적고 그때까지 받은 결과를 남긴다 |
| 웹 검색 · 제품과 오픈소스 갈래 | 각 30분 · 45분 |
| Gemini 딥리서치 | 30분(`--timeout-min 30`) — 웹 방식은 비용이 들지 않는다. API 방식은 한 번에 약 $1~3(미리 보기 요금 기준 예상). Max 에이전트($3~7)는 사람이 요청할 때만 |
| codex(`<YOUR_POLISH_MODEL>`) | 1차 · 2차 각 15분(`--timeout 900`) |
| 프로토타입 + 벤치 | 90분 · 데이터 10GB 미만 · spikes 폴더 밖에 쓰지 않음 |
| 그 밖의 비용 | 유료 SaaS 가입 · 클라우드 자원 생성 금지 → 공개 수치 인용 |

## 멈출 때(우회하지 말고 멈춰서 보고)

- 우려를 판정 가능한 질문으로 바꿀 수 없을 때(무엇을 「된다」고 할지 모호한 경우): 검토자에게 할 질문 1~3개를 적고 멈춘다.
- 프로토타입에 제품 저장소 코드 · 운영 데이터 · 비밀값 · 유료 계정 · 사람의 로그인이 필요할 때.
- 공용 Chrome(`<CHROME_DEBUG_PORT>`)의 Gemini 로그인이 풀렸을 때(종료 코드 4): 로그인하지 않는다. Gemini 갈래만 「못 함」으로 두고 나머지는 계속한다.
- 라이선스가 벤치 공개를 막는 제품(DeWitt 조항 등): 직접 측정하지 않고 공개 수치만 쓴다.
- 결론이 「설계 전제가 틀림」처럼 변경 범위가 클 때: design.md에는 제안만 적고 결정은 사람에게 넘긴다.

## 절차

### 0. 읽기 · 자리 만들기

1. proposal.md · design.md · record.md(승인 · 거절 줄)를 읽는다. 우려 원문을 임시 파일 `concern.md`에 그대로 저장한다.
2. 1단계의 질문을 `q.md`에 쓴 뒤 작업 공간을 만든다.

```bash
$S/new_spike.sh <change 폴더> <짧은 이름(kebab)> --questions q.md --concern concern.md
```

생성 항목: 스파이크 저장소 `$TECH_SPIKE_ROOT/<change>-<이름>/`(git init · 첫 커밋 · 원격 없음 · README에 우려와 질문) · `research/<YYYYMMDD>-<이름>.md`(보고서 서식) · `research/<YYYYMMDD>-<이름>/brief.md`(모든 갈래에 동일하게 전달할 글) · record.md 「## 연구」 줄을 넣을 자리. design.md 승인 여부도 알려 준다. 스파이크 루트가 git 작업 트리 안에 있으면 거절한다(종료 코드 4).

### 1. 질문 · 가설 · 판정 기준

- 우려 하나를 질문 1~3개로 바꾼다. 질문마다 가설 · 「가능」으로 볼 조건 · 「불가」로 볼 조건 · 측정 방법(지표 · 데이터 크기 · 기기)을 적는다. 예: 「1백만 건 첫 색인이 M 시리즈 노트북에서 10분 안이면 가능, 30분을 넘으면 불가」.
- 우려 글의 뜻은 모델이 읽고 판단한다. 정규식 · 낱말 규칙으로 분류하지 않는다.
- brief.md의 「설계 발췌」 자리를 채운다. 이 글은 외부(Gemini · codex · 웹 검색)로 전달된다. 따라서 고객 이름 · 제품 내부 이름 · 비밀값 · 메일 · 운영 보안 취약점은 빼거나 중립적인 말로 바꾼다.

### 2. 독립 조사(병렬 · 서로의 결론을 보지 않게)

한 메시지에서 함께 실행한다. 갈래마다 **brief.md 하나만** 준다. 다른 갈래의 결과 파일 경로는 알려 주지 않는다.

| 갈래 | 어떻게 | 결과 |
| --- | --- | --- |
| 웹 검색 | Agent(general-purpose, model opus) — 논문 · 블로그 · 공식 문서, 사실마다 출처 링크와 날짜 | `research/<날짜>-<이름>/web.md` |
| 제품 · 오픈소스 | Agent(general-purpose, model opus) — 같은 문제를 해결하는 방식 · 라이선스 · 성숙도(최근 릴리스 · 별 · 기여자) · 공개 성능 수치 · 로컬에서 실행할 수 있는지 | `…/oss.md` |
| Gemini 딥리서치 | `python3 $S/gemini_deep_research.py --question-file …/brief.md --out …/gemini.md --debug-dir /tmp/…`(Bash 백그라운드) | `…/gemini.md` |
| codex 1차 | `$S/codex_opinion.sh …/brief.md …/codex.md`(Bash 백그라운드) | `…/codex.md` |
| Claude 깊은 조사(선택) | Skill `anthropic-skills:deep-research` — 질문이 넓을 때만 | `…/claude.md` |

- brief.md에 채우지 않은 항목(‹채움…›)이 남아 있으면 Gemini · codex 스크립트가 받지 않는다(종료 코드 2).
- 하위 에이전트는 답을 글로 반환한다. 그 답을 그대로 web.md · oss.md에 옮긴다.
- Gemini 웹 방식으로 보낸 질문은 사람이 로그인해 둔 계정(`GEMINI_AUTHUSER`)의 Gemini 대화 기록에 남는다. 보고서 머리의 「참조」가 그 대화 주소다.
- 수치는 늘 출처와 함께 적고, 「공개 수치 · 직접 잰 값 아님」을 표시한다.
- Gemini가 0이 아닌 코드로 끝나면 보고서에 「못 함 — 코드 · 까닭」을 적고 다음으로 넘어간다. 6(시간 초과)이면 기록된 대화 주소를 `--resume-url`에 지정해 한 번만 이어서 받는다.
- Gemini 보고서의 「직접 측정」은 **Gemini의 샌드박스에서 잰 값**이다. 우리 기기에서 측정한 값이 아니므로 공개 수치처럼 다룬다. 보고서에서는 링크 없는 소스로 보인다.

### 3. 의견 조율

1. 보고서 3절 표에 질문별로 각 갈래의 결론을 정리한다. 일치하는 부분, 엇갈리는 부분과 그 이유(조건 다름 · 근거가 오래됨 · 추측)를 적는다.
2. 2차 codex 교차 검토: brief.md에 갈래별 결론 표를 붙인 맥락 파일로 `$S/codex_opinion.sh ctx2.md …/codex2.md`를 실행해 반론을 받는다. 바뀐 판단만 적는다.
3. 신뢰하는 순서: 직접 측정한 값 > 조건이 같은 재현 가능한 공개 벤치 > 공식 문서 > 의견. 엇갈리는 판단을 프로토타입으로 확인할 수 있으면 4 · 5단계의 측정 항목으로 넘긴다.

### 4. 아주 작은 프로토타입

- 스파이크 저장소 안에서만 만든다. 우려의 핵심 한두 가지만 최소 코드로 구현한다. 언어 · 라이브러리는 문제에 맞게 고른다.
- 제품 저장소의 코드를 가져오거나 import하지 않는다. 필요하면 최소한의 코드로 다시 작성한다.
- 단계마다 커밋한다. 원격은 만들지 않는다. 큰 데이터(`data/`)는 커밋하지 않고 생성 스크립트만 커밋한다.

### 5. 벤치마크(`$R/bench-guide.md`)

- 프로토타입과 로컬에서 실행할 수 있는 오픈소스를 **같은 기기 · 데이터 · 질의 · 설정**으로 측정한다. 준비 실행 후 반복 측정해 중앙값과 p95를 낸다. `bench/env.sh`의 기기 정보를 결과 머리에 붙인다.
- SaaS는 공개 수치를 인용하고 「공개 수치 · 직접 잰 값 아님」과 해당 측정 조건을 적는다.
- 원본 측정값은 `results/`에 두고 요약 표는 스크립트로 만든다. 커밋한 뒤 그 커밋을 보고서 5절에 적는다.

### 6. 결론 · 설계 반영 · 닫기

1. 보고서(`$R/report-template.md` 형식)를 채운다. 판정은 **가능 / 조건부 가능(조건) / 불가** 가운데 하나다. 바꿀 결정 · 새로운 위험 · 아직 확인하지 못한 사항을 덧붙인다.
2. design.md(`new_spike.sh`가 알려 준 상태 — record.md 「## 승인」의 design 승인 줄로 판단):
   - **승인 전**: 「## 연구 반영(<날짜>)」 절을 추가하고 결론에 맞게 해당 결정을 고친다. 고친 내용은 보고서 7절에 전 → 후로 요약한다.
   - **승인됨**: 승인된 본문은 고치지 않는다. 「## 연구 결과(<날짜>) — 다시 승인이 필요할 수 있음」 절만 추가한다(결론 · 변경을 제안하는 결정 · 보고서 경로).
3. 한국어 다듬기: 보고서와 design.md에 추가한 절은 codex(`<YOUR_POLISH_MODEL>`)로 다듬는다(memory 「korean-polish-codex」). 다듬은 뒤 수치 · 링크 · 표 행 수 · 코드가 그대로인지 대조한다.
4. 닫기: `$S/finish_spike.sh <change 폴더> <이름> <가능|조건부 가능|불가|중단>`. 보고서에 채우지 않은 항목이 남았거나 결론 줄이 다르면 거절한다(4). 스파이크 저장소에 커밋하지 않은 변경이 있어도 거절한다(4). 통과하면 record.md 줄을 `- 연구 · <시각> · <이름> · <결론> · research/<날짜>-<이름>.md`로 바꾼다.
5. 커밋: research/ · design.md · record.md는 change 작업 트리에서 해당 change의 기존 절차에 따라 함께 커밋한다. 푸시 · PR도 change 절차를 따른다. 검수 요청(`review-request.sh`)은 이 스킬에서 수행하지 않는다 — 연구는 change가 끝났다는 뜻이 아니다.
6. 보고: 결론 한 줄 · 보고서 경로 · 바꾼 결정 · 새로운 위험 · 아직 확인하지 못한 사항 · design을 다시 승인받아야 하는지 · 소요 시간과 비용을 보고한다.

## 산출물

```
<change 폴더>/
  research/<YYYYMMDD>-<이름>.md          보고서(change 와 함께 archive · 보드 문서 탭은 보드 v1.8)
  research/<YYYYMMDD>-<이름>/            brief.md · web.md · oss.md · gemini.md(+ .log) · codex.md · codex2.md · (claude.md)
  record.md                              「## 연구」 - 연구 · <시각> · <이름> · <결론> · <보고서>
  design.md                              「## 연구 반영(날짜)」 또는 「## 연구 결과(날짜) — 다시 승인이 필요할 수 있음」
$TECH_SPIKE_ROOT/<change>-<이름>/          독립 git(원격 없음): README · proto/ · bench/ · results/ · data/(커밋 안 함)
```

## 스크립트

| 스크립트 | 하는 일 | 종료 코드 |
| --- | --- | --- |
| `new_spike.sh <change> <이름> [--questions q.md] [--concern c.md] [--date YYYYMMDD] [--at "…"]` | 스파이크 저장소 · 보고서 서식 · brief.md · record 줄을 넣을 자리 · design 상태 | 0 · 2 인자 · 3 이미 있음 · 4 루트가 git 안 |
| `gemini_deep_research.py --question-file <md> --out <md> [--mode auto\|api\|web] [--timeout-min 30] [--authuser <번호>] [--port <포트>] [--resume-url <주소>] [--debug-dir <폴더>] [--env-file <.env>]` | API 키(환경 · 작업 공간 `.env`의 `GEMINI_API_KEY`)가 있으면 Interactions API의 Deep Research 에이전트, 없으면 공용 Chrome(`CHROME_DEBUG_PORT`)의 gemini.google.com(`/u/<GEMINI_AUTHUSER>/` — 사람이 로그인해 둔 계정)에서 내 탭 하나로 Deep Research를 실행해 보고서 · 각주 [n] · 사용한 소스 · 사용하지 않은 소스를 마크다운으로 받는다. 설정은 환경 변수 > 작업 공간 `.env` 순으로 읽는다 | 0 · 2 인자(`TECH_SPIKE_FORBIDDEN_PORTS`의 포트 포함) · 3 사용 가능한 방식 없음(키도 `CHROME_DEBUG_PORT`도 없음 · Chrome에 닿지 않음) · 4 로그인 필요 · 5 화면이 예상과 다름 · 6 시간 초과(그때까지 받은 내용을 기록) · 7 API 오류 |
| `codex_opinion.sh <맥락 md> <출력 md> [--cd <폴더>] [--timeout 900] [--model …] [--effort high]` | `codex exec -m <YOUR_POLISH_MODEL> -s read-only --skip-git-repo-check … < /dev/null`(모델 = `--model` > `TECH_SPIKE_CODEX_MODEL`)로 독립 의견(한 줄 판정 · 반대 의견 · 위험 · 대안 · 실험 제안 · 확신이 낮은 부분) | 0 · 2 인자 · 3 codex 없음 · 4 실패 · 5 시간 초과 |
| `finish_spike.sh <change> <이름> <결론> [--date …] [--at …]` | 보고서 작성이 완료됐는지와 스파이크 커밋 상태를 확인해 record 줄을 결론으로 바꾼다 | 0 · 2 · 3 없음 · 4 미작성 항목 있음 / 커밋 안 함 |
| `spike_record.py` | 위 셋이 쓰는 기계 처리용 텍스트 관리(design 승인 상태 · 「## 연구」 절 · 서식 채우기 · 보고서 검사) | — |

Gemini 웹 방식의 준수 사항: `/json/new`로 연 **내 탭 하나만** 쓰고 성공하든 실패하든 `/json/close/<그 id>`로 그 탭만 닫는다. `/json/list`로 다른 탭을 보지 않고, Chrome을 다시 실행하지 않는다. 포트는 `CHROME_DEBUG_PORT`에서 읽고, 없으면 웹 방식을 쓰지 않는다(3). `TECH_SPIKE_FORBIDDEN_PORTS`에 든 포트는 거절한다(2). 로그인은 하지 않는다. 화면 요소 이름은 스크립트 상단 `LABELS`에 모여 있다. 화면이 바뀌어 종료 코드 5가 나면 `--debug-dir`의 화면 요약(태그 · 단추 이름)을 보고 그 목록만 고친다.

## 지킬 것

- 공용 Chrome(`<CHROME_DEBUG_PORT>`)은 내 탭 하나만 쓰고 끝나면 그 탭만 닫는다. Chrome을 다시 실행하지 않는다. `TECH_SPIKE_FORBIDDEN_PORTS`의 포트는 건드리지 않는다. 비밀번호를 넣거나 로그인하지 않는다.
- 비밀값 · 토큰 · `.env` 값을 출력하거나 brief · 보고서에 넣지 않는다(Gemini 스크립트는 「키 있음」만 출력한다).
- 공개 저장소의 change면 research/도 공개된다. 고객 이름 · 메일 · 전화 · 운영 보안 취약점은 가리거나 중립적인 말로 적는다.
- 영상과 OpenSpec change는 만들지 않는다(내부 도구). 제품 저장소의 코드는 고치지 않는다(design.md · record.md · research/만).
- 막히면 우회하지 말고 멈춰서 보고한다.

## 시험

```bash
python3 -m unittest discover -s .claude/skills/tech-spike/tests -v
```

가짜 Chrome(HTTP `/json/*` + 탭 대역) · 가짜 Gemini API · 가짜 codex로 인자와 파일 형식을 확인한다(25개). 진짜 Chrome · codex · 네트워크와 작업 공간의 `.env`는 쓰지 않는다. `test_new_spike_creates_all`은 작업 공간의 change-board 수집기(`change-board/collector`)가 있으면, 「## 연구」 절을 추가한 뒤에도 수집기가 승인 줄을 동일하게 읽는지 함께 확인한다.

## 알게 된 것(웹 방식 · codex를 실제로 돌려 보고)

- Deep Research는 입력창의 「업로드 및 도구 → 도구 더보기」 아래에 있다.
- 질문을 보내면 연구 계획 카드가 먼저 뜨고 「연구 시작」을 눌러야 시작된다. 이 카드도 마크다운이다. 그래서 시작할 때의 글을 기준선으로 삼고, 그보다 긴 새 글이 나와야 완료된 것으로 본다.
- 완료 신호는 「공유 및 내보내기」 단추다.
- 본문 각주 `[n]`은 「보고서에서 사용된 소스」의 n번이다. 링크 없는 소스는 Gemini가 샌드박스에서 실행한 코드다.
- 시간 초과로 끊겨도 `--resume-url`로 같은 대화를 열면 몇 초 안에 이어서 받는다.
- codex는 `< /dev/null`이 있어도 로그에 「Reading additional input from stdin」을 출력하지만 멈추지 않는다.
