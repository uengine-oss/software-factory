# 영상 브리프 — 기능마다 「구현 설명」 + 「데모」 두 편

팀 규칙: 스펙이나 구현을 마치면, 어떻게 구현했는지 아키텍처 그림과 함께 설명하는 영상과 데모 과정을 보여 주는 영상을 묻지 않고 남긴다.
영상 일은 기능마다 서브에이전트에게 아래 브리프로 맡긴다(토큰을 구현 · 검토와 나누어 잰다). `<…>` 를 채워서 준다.

**본보기(같은 모양으로 만들 것)** — 처음 한 편을 잘 만들어 본보기로 정해 두고 그 경로를 적는다:
- 구현 설명: `<YOUR_WORKSPACE>/<YOUR_PRODUCT_REPO>/demo/explain/`(설정 `explain_dir`)
  - 도구 `$CLAUDE_PROJECT_DIR/.claude/tools/video/explain.py`(고치지 말 것 — 사용법은 그 폴더의 README.md)
  - `diagrams/<본보기>-arch.html` · `-flow.html`(그림 원본 HTML, 1920×1080, 회사 글꼴, 밝은 회색 바탕 · 흰 카드 · 강조색 하나, 새로 만든 것 「새로 만듦」 · 고친 것 「고침」 꼬리표)
  - `scripts/<본보기>.json`(장면 13개 안팎: @title → 문제 슬라이드 → 원인 → 구성도 → 구성도 확대 → 흐름 → 새로 정한 것 · 설계와 달라진 것 표 → 저장되는 모양 → 실제 화면(시험 사진 잘라 확대) → 시험 표 → 맺음)
  - 결과 `out/<본보기>.mp4`(3분 안팎)
- 데모: `<YOUR_WORKSPACE>/<YOUR_PRODUCT_REPO>/demo/product/<본보기>-demo/`
  - `record.mjs`: 작업 트리의 E2E 도구로 자기 스택을 띄우고, 필요한 대역 서버를 함께 띄운 뒤 `.claude/tools/video/rec.mjs` 의 session 으로 녹화하고 마크를 남긴다.
  - `sections.json` · `cut.json` · `upload.json` · NOTES.md

## 명령
```bash
V="$CLAUDE_PROJECT_DIR/.claude/tools/video"
python3 "$V/explain.py" --diagrams <slug>     # diagrams/<slug>-*.html → extra/<slug>-*.png
python3 "$V/explain.py" --stats <slug>        # 글자 수 · 길이(8.5자/초, 3분 안팎 ≈ 1,300~1,700자)
python3 "$V/explain.py" --frames <slug>       # preview/<slug>/sNN-k.png — 직접 열어 본다(넘침 0, 빈 그림 0)
cd <YOUR_WORKSPACE>/<YOUR_PRODUCT_REPO>/demo/product
$CLAUDE_PROJECT_DIR/.claude/tools/reclock.sh run <slug> -- env REC_LANG=ko node <slug>/record.mjs
python3 "$V/edit.py" <slug> --estimate --ko   # 무음 초안 → out/<slug>-ko.mp4 + timeline.json
python3 "$V/edit.py" <slug> --frames --ko     # 절 가운데 프레임 → <slug>/frames/ — 직접 본다
```

## 지킬 것
- **유료 나레이션(`explain.py <slug>` 렌더 · `edit.py --narrate`)과 유튜브 업로드는 하지 않는다.** 주 세션이 한다. `--frames` · `--estimate` 까지.
- **나레이션 글:**
  - 소리 나는 대로 쓴다: 제품 이름 · 영어 낱말을 한글 소리로(예: 디프에이전트, 영 점 칠).
  - 자막은 `say` 매핑으로 되돌린다.
  - 한 장면 1~3문장, 쉬운 말. 독자는 임원 · 현업이다.
  - 사람 · 회사는 지어낸 것만 쓴다(가나정밀 · 윤가람 · 정하윤).
  - 녹화 속 실명 · 단체 이름 · 이메일을 넣지 않는다.
- **구현 설명 영상에 꼭 들어갈 것:**
  1. 무엇이 문제였나(녹화의 상황, 실제 사진 대신 슬라이드)
  2. 원인
  3. 구성도 — 바뀐 파일 · 서비스와 흐름
  4. 흐름 또는 판단 순서
  5. **새로 정한 것 · 설계와 달라진 것 · 독립 검토에서 고친 것**(표)
  6. 데이터나 저장 모양(필요하면)
  7. 실제 화면 — 시험이 찍은 사진을 잘라 확대
  8. 시험 결과와 시험하지 않은 것
  9. 맺음
- **데모는 실제로 돌린 것만.** 대역(가짜 외부 서비스 · 가짜 에이전트 서버 등)을 쓰면 나레이션 첫 절과 upload.json 설명에 그렇게 말한다. 판정 모델이 필요하면 회사 LLM 게이트웨이를 쓴다. 키는 제품 서버 `.env` 의 게이트웨이 주소 · 키 · 모델 변수를 읽기만 하고 출력하지 않는다.
- **녹화 화면 설정:**
  - PC 1280×720(rec.mjs 가 1.5배로 찍음).
  - 데모 계정은 `test-rt-<slug>-a@<YOUR_DOMAIN>`, 끝나면 그 계정의 행을 지운다.
  - 자막이 결과를 가리는 절은 `"sub"` 를 빼서 아래로 보낸다.
- **공용 자원:**
  - 공용 개발 서버 재시작 금지, 공용 서버 코드 import 금지, 업로드 전용 Chrome(`<CHROME_DEBUG_PORT>`) 쓰지 않음.
  - 공용 잠금(`$CLAUDE_PROJECT_DIR/.claude/tools/reclock.sh`)으로 녹화한다. 포트는 리드가 정해 준 것만 쓴다: 서버 <port> · Vite <vport> · 대역 <port2> · <port3>.
- **커밋하지 않는다.** 리드가 한다.

## 보고
1. 만든 파일(설명 · 데모 폴더)
2. 장면 수 · 글자 수 · 추정 길이
3. 무음 초안 경로와 직접 본 프레임에서 확인한 것
4. 대역을 쓴 곳과 그 이유
5. 업로드용 제목 · 설명(upload.json)
