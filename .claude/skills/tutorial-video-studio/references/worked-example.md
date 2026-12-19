# 본보기 — 데스크톱 앱 하나를 끝까지 (파일 배치 · 명령 · 실측 · 함정)

이 스킬을 처음부터 끝까지 적용한 결과에서 제품 이름만 빼고 옮겼다(원본 회사에서는 Electron 데스크톱 앱 하나에 적용했다).
결과물: 한국어 튜토리얼 24장 + 영상 22편(한국어 재생목록), 영문 튜토리얼 + 영어 모드 앱 + 영문 영상(영문 재생목록).
`<YOUR_PRODUCT>` 에 적용할 때는 아래 배치를 해당 제품 저장소로 옮기고, 제품 이름·경로·화면을 찍는 부분만 바꾼다.

## 저장소와 위치

| 무엇 | 위치 |
|---|---|
| 앱 (Electron) | `<YOUR_WORKSPACE>/<YOUR_PRODUCT_REPO>` (`<YOUR_GITHUB_ORG>/<YOUR_PRODUCT_REPO>`) |
| 홈페이지 | `<YOUR_WORKSPACE>/<홈페이지 저장소>` — 로컬 checkout 은 쓰지 않고 `origin/main` worktree 사용 |
| 튜토리얼 원문·빌드 | 홈페이지 `tools/<product>-docs/` — `src/*.md`, `src-en/*.md`, `build.py [en]`, `template(-en).html`, `docs.css/js`, `videos(-en).json`, `files-en/`, `issues.json` |
| 튜토리얼 결과 | 홈페이지 `docs/<product>/`, 영문 `en/docs/<product>/` (`https://<YOUR_DOMAIN>/docs/<product>/`) |
| 장별 영상 도구 | 엔진 `.claude/tools/video/build.py`(README.md 에 순서 안내), 대본 · 나레이션 · 결과는 앱 `demo/chapters/` |
| 시연 녹화 | 앱 `demo/<시연 이름>/record.js` 여러 개 (`DEMO_LANG=en` → `capture-en/`) |
| 영문 튜토리얼 그림 | 앱 `demo/tutorial-shots/capture.js` |
| 영어 모드 | 앱 `src/main/lang.js`, `src/renderer/i18n/{translate.js,ko-en.json}`(이 스킬의 `scripts/i18n/translate.js` 를 복사), `scripts/i18n-{extract.py,check.js,add.py}`, `i18n/GLOSSARY.md`, 영문 예제 데이터 `resources/sample/sample-en.sql` |
| 나레이션 | `.claude/tools/video/narrate.py` (키: 프로젝트 `.env` 의 `ELEVENLABS_API_KEY`, 목소리 `ELEVENLABS_VOICE_ID` = `<YOUR_VOICE_ID>`(<YOUR_NARRATOR>), 모델 `eleven_multilingual_v2`) |
| 유튜브 로그인 프로필 | 앱 `demo/chapters/capture/yt-profile` (gitignore), 원격 디버깅 `<CHROME_DEBUG_PORT>` — 다른 Chrome 이 쓰는 포트와 겹치지 않도록 설정 |
| 재생목록 | 한국어 `<YOUR_PLAYLIST_ID>`, 영문 `<YOUR_PLAYLIST_ID_EN>` (채널 `<YOUR_YOUTUBE_CHANNEL>`) — 만든 뒤 팀 메모리에 기록한다 |

## 명령 순서 (demo/chapters)

```bash
bash prepare.sh                                   # 튜토리얼 원문·그림 → capture/site (홈페이지 origin/main)
DEMO_USER_DATA=<새 폴더> node capture.js             # 제품 특유의 화면(본보기는 질의 화면) → capture/q   (CAPTURE_LANG=en → q-en)
DEMO_USER_DATA=<새 폴더> node capture_install.js     # 설치 장 화면 → capture/extra   (CAPTURE_LANG=en → extra-en)
V="$CLAUDE_PROJECT_DIR/.claude/tools/video"           # 장 영상 엔진(그 폴더의 README.md)
python3 "$V/build.py" --frames <slug>             # 그림만 확인 (없는 그림은 자리표시)
python3 "$V/build.py" --narrate all               # 나레이션만 미리
python3 "$V/build.py" <slug> … | all              # 영상 → out/<NN>-<slug>.mp4 · .srt · .json · .jpg
python3 "$V/build.py" --upload                    # 업로드 폴더(파일 이름 = 제목) · out/videos.json
python3 "$CLAUDE_PROJECT_DIR/.claude/skills/tutorial-video-studio/scripts/yt/upload.py" --manifest out/videos.json
python3 publish_site.py <worktree> <slug> …       # videos.json · 빌드 · 장마다 커밋·푸시
python3 "$CLAUDE_PROJECT_DIR/.claude/skills/tutorial-video-studio/scripts/yt/reorder.py" --playlist <ID> --order-regex '튜토리얼 (\d+)장'
# 영문판은 모두 --en (scripts-en/ · narration-en/ · out-en/ · videos-en.json)
```

녹화·캡처가 같은 기기에서 겹치면 `"$CLAUDE_PROJECT_DIR/.claude/tools/reclock.sh" run <이름> -- node capture.js` 처럼 잠금을 걸고 실행한다.

Chrome 띄우기(업로드용 전용 프로필):
```bash
export CHROME_DEBUG_PORT=<CHROME_DEBUG_PORT>
bash "$CLAUDE_PROJECT_DIR/.claude/skills/tutorial-video-studio/scripts/yt/chrome.sh" <앱>/demo/chapters/capture/yt-profile
```

## 실측

- 한국어 나레이션 8.5자/초, 영어 18자/초. 장당 2분 50초~4분.
- 제품 화면 48개 캡처에 약 2분, 영문 튜토리얼 그림 39장에 약 7.5분(에이전트 단계 포함).
- 렌더(나레이션 캐시 있음)는 장당 약 1분. 업로드는 장당 약 30초(+ YouTube 처리).

## 이번에 겪은 함정

- 7장 영상 ID 를 스크린샷에서 직접 옮기다 `I` 를 `l` 로 잘못 적음 → 튜토리얼에서 영상이 보이지 않음. ID 는 프로그램으로 읽고 oEmbed 로 확인한다(`scripts/check_youtube_ids.py`).
- 업로드 루프의 `ls out/*-build.json` 에 `actions-build` 도 포함됨 — 정확한 파일 이름을 사용한다.
- 첫 시험 영상을 먼저 업로드해 재생목록 맨 위에 7장이 놓임 → 수동 정렬 + 「맨 아래로 이동」으로 재정렬(`reorder.py`).
- 영문 예제 설명의 제목 구분자(` — `)·길이 제한(한국어 기준 28자)이 영어에서 제대로 작동하지 않음 → 데이터와 앱을 모두 수정함.
- 같은 한국어가 화면마다 다른 뜻으로 쓰임(「시스템 등록」 카드 = Systems, 추가 타일 = Register system) → 사전의 context(선택자) 항목으로 구분한다.
- 서명되지 않은 macOS 앱은 다운로드 시 「손상됨」으로 표시됨 — afterPack 에서 ad-hoc 서명(튜토리얼 설치 장에도 반영).
