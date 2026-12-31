# code-graph — 코드 · 스펙 지식 그래프

코드(Graphify) × OpenSpec 스펙 × DB 테이블을 한 그래프로 잇고, 질문(이름 · 붙여 넣은 코드 · 정황 말)에서 노드를 찾는다.
오케스트레이터와 AI CTO 가 코드 · 구조 질문에 **근거(파일:줄 · 스펙 · change · 신뢰도)를 붙여** 답하게 하는 도구다.
설계: `openspec/changes/code-spec-knowledge-graph/design.md`(13장이 구현), 스펙: 같은 change 의 `specs/code-spec-graph/spec.md`.

그래프는 이 맥에만 있다(`~/.cache/change-board/code-graph/`, Windows `%LOCALAPPDATA%\change-board\code-graph`). 비공개 저장소도 읽지만 밖으로 올리지 않는다.
모델에는 이름 · 경로 · 짧은 조각(가림 뒤)만 간다.

## 설치
```bash
python3 tools/code-graph/install.py            # 가상 환경 + Graphify + 임베딩 모델 + 첫 그래프 + 한 시간마다 갱신
python3 tools/code-graph/install.py --no-dense # 임베딩 모델 없이(이름 · 코드 줄 · BM25 만)
```
저장소 목록은 `collector/repos.json`(또는 `--repos-file` · `CODE_GRAPH_REPOS`). 단계는 `--no-build` · `--no-schedule` 로 뺀다.

## 쓰기(JSON · `--md`)
```bash
code-graph find  "습관 저장하는 데가 어디야?" [--context notes/<change> | notes] [--diagram] [--md]
code-graph query <id | 파일[:줄] | 함수 | 테이블 | change> [--rel specs,code,deps,callers,tables,users,fk,cross,path --to X] [--md]
code-graph gaps  [--repo notes] [--cap <스펙>] [--limit 20 | --all] [--md]
code-graph build [--repo R ...] [--force] | update [--repo R] | status | stop | schedule install|uninstall|status
```
- `voice/bin/code-graph` 도 같다. `find` 는 판정 모델 없이 후보 카드를 돌려주고 고르는 것은 부른 쪽(오케스트레이터)이다. `--judge llm` 은 환경의 `PRO_LLM_BASE_URL` · `PRO_LLM_API_KEY` · `PRO_LLM_MODEL`(.env 를 읽지 않음).
- 종료 코드: 0 정상 · 1 오류 · 2 노드가 여럿(후보를 돌려줌) · 3 그래프 없음.
- 처음 질문은 상주 프로세스가 색인을 데우느라 15초쯤 걸리고 그 뒤는 0.4초 안팎이다(30분 쉬면 끝남, `CODE_GRAPH_IDLE_S`).
- 갱신: `update` 는 main 이 움직인 저장소만 다시 읽는다. 한 시간마다 스케줄러가 부르고, 병합 · archive 직후 보려면 손으로 부른다.

## 아키텍처 자료 내보내기
`atlas` 는 저장소 하나의 지도 · 함수 · ERD · 스펙 자료를 JSON 파일로 쓴다(그래프 저장소는 쓰지 않음). 보통은 `collector/atlas.py` 가 부른다. ERD 는 `pglast`(PostgreSQL 문법기)로 SQL 을 차례로 적용한 마지막 상태다. `ctx.json` 은 자료가 아니라, 적힌 설명이 없는 테이블 · 파일 · 함수마다 근거가 될 줄을 모은 것이다(`evidence.py` — 가림을 거침). 설명을 쓰는 쪽(`collector/changeboard/atlasnotes.py`)만 읽는다.

(v1.45) `atlas` 는 `rel.json`(스펙끼리 · 스펙과 테이블의 이음 — `relate.py`)도 쓴다. Graphify 의 그래프에는 스펙이 없어 스펙 글 · 요구의 이음 · 테이블 이름 · change 기록에서 만든다. `spec-tests` 는 `trace.json` 에서 시험마다 확인하는 스펙과 요구를 돌려준다(적힌 근거만).

## 시험
```bash
~/.cache/change-board/code-graph/venv/bin/python -m pytest tests -q        # 단위(가짜 저장소) + 이 저장소 통합
```

## 환경 변수
`CODE_GRAPH_HOME`(저장 위치) · `CODE_GRAPH_REPOS`(repos.json) · `CODE_GRAPH_PYTHON`(파이썬) · `CODE_GRAPH_VENV` · `CODE_GRAPH_IDLE_S`(상주 대기 1800초) ·
`CODE_GRAPH_TIMEOUT_S`(AI CTO 도구가 명령줄을 기다리는 시간, 기본 90초) · `CODE_GRAPH_BIN`(AI CTO 도구가 부를 명령줄 경로, 기본 `tools/code-graph/bin/code-graph`) · `CG_JUDGE_TIMEOUT_S`(판정 30초) · `PRO_LLM_BASE_URL` · `PRO_LLM_API_KEY` · `PRO_LLM_MODEL`(판정 모델, 선택).
