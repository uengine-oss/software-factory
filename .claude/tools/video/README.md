# 영상 도구 (`.claude/tools/video`)

기능 데모 영상, 구현 설명 영상, 튜토리얼 장 영상을 만드는 도구 묶음이다. `feature-ship-studio`(6칸 영상), `tutorial-video-studio`(장 영상),
`product-shorts-studio` 가 이 도구를 쓴다. 회사마다 다른 값(목소리 · 키 · 포트 · 주소 · 폴더)은 코드에 없다. `.env` 와 `video.config.json` 에서 읽는다.

## 무엇이 있나

| 파일 | 하는 일 |
|---|---|
| `rec.mjs` | 녹화기. Playwright 로 실제 앱을 몰며 녹화하고 `mark()` 로 시각을 남긴다 → `<영상>/rec/<세션>.webm` · `rec/marks.json`. `session()` · `desktopSession()`(Electron) · `until()` · `q()`(Postgres, 선택) · `api()` |
| `edit.py` | 편집기. `sections.json`(나레이션) + `cut.json`(절마다 녹화 구간) → 자막을 입힌 mp4 · srt · 썸네일. `--estimate` 무료 무음 초안, `--frames` 절마다 가운데 프레임, `--narrate` 유료 나레이션 |
| `narrate.py` | ElevenLabs 나레이션(유료). 장면마다 캐시 — 글이 같으면 다시 만들지 않는다. edit.py · build.py 가 부른다 |
| `build.py` | 장 영상 엔진. 그림(`@title` · `@next` · `tut:` · `img:` · `cap:` · `demo:` · 슬라이드) + 나레이션 + 자막 → mp4. `--frames` 무료 미리 보기, `--upload` 업로드 목록 |
| `explain.py` | 구현 설명 영상. 아키텍처 그림 HTML → PNG(`--diagrams`), 그 뒤는 build.py 엔진을 그대로 쓴다 |
| `upload.py` | 영상 하나를 유튜브에 일부 공개로 올린다. 화면 조작은 `tutorial-video-studio/scripts/yt/upload.py` 의 것을 그대로 쓴다 |
| `merge-part.mjs` | 나눠 찍은 영상(`<영상>-p2` …)을 첫 부분의 시계로 합친다 |
| `config.mjs` · `videocfg.py` | 공용 설정(프로젝트 루트 · `.env` · `video.config.json` · 영상 폴더 · 글꼴). Node 판과 Python 판, 규칙이 같다 |
| `video.config.example.json` | 설정 견본. 복사해 `video.config.json` 으로 쓴다(커밋하지 않는다) |
| `examples/login.example.mjs` | 회사가 채우는 녹화 훅 견본: 로그인 · 데이터 초기화 · 앱 설정 |
| `examples/hello/` | 키 · 서버 없이 도는 예제 영상 한 편 |

## 설치 (처음 한 번)

```bash
cd "$CLAUDE_PROJECT_DIR/.claude/tools/video"
npm i                                   # playwright · pg — 녹화기는 이 폴더의 node_modules 만 쓴다(제품 서버의 것을 빌리지 않는다)
npx playwright install chromium         # 이 버전의 Chromium 이 아직 없을 때만
pip install pillow markdown playwright  # 편집기 · 장 영상 · 업로드
python3 -m playwright install chromium  # 슬라이드 · 다이어그램을 그릴 브라우저(없을 때만)
cp video.config.example.json video.config.json   # 회사 값으로 고친다
```

ffmpeg · ffprobe 도 있어야 한다(macOS: `brew install ffmpeg`). Python 3.9 이상, Node 20 이상.

녹화기 의존성을 이 폴더에 따로 둔 까닭: 영상 폴더가 어디에 있든(제품 저장소 안이든 밖이든) `rec.mjs` 를 import 하면 Playwright 는 `rec.mjs` 옆의
`node_modules` 에서 찾는다. 제품 서버의 `node_modules` 버전이 바뀌어도 녹화기는 영향을 받지 않는다.

## 설정 — 무엇을 어디서 읽나

프로젝트 루트는 `$CLAUDE_PROJECT_DIR`, 없으면 이 폴더에서 위로 올라가 `.claude/` 를 가진 첫 폴더다. 값은 프로세스 환경변수가 먼저이고, 없으면
`<루트>/.env` 에서 읽는다. 비었거나 `<자리표시자>` 인 값은 없는 것으로 본다. 키 · 비밀번호는 출력하지 않는다.

| 값 | 어디서 | 누가 쓰나 |
|---|---|---|
| `ELEVENLABS_API_KEY` | `.env` | narrate.py(유료 단계에서만) |
| `ELEVENLABS_VOICE_ID`, `ELEVENLABS_VOICE_ID_EN`(영어, 없으면 앞의 것) | `.env` | narrate.py · edit.py · build.py · explain.py |
| `EDIT_VOICE` | 명령줄(이번만 다른 목소리) | 위와 같음 |
| `CHROME_DEBUG_PORT` | `.env` 또는 `--port` | upload.py(업로드 전용 Chrome) |
| `WEB_URL` · `API_URL` · `REC_LANG` · `REC_KEEP` | 명령줄(없으면 설정 `rec.web_url` · `rec.api_url` · `lang`) | rec.mjs |
| `VIDEO_PG_URL`(비밀번호 없이) · `VIDEO_PG_PASSWORD` | `.env` | rec.mjs 의 `q()`(쓸 때만) |
| `VIDEO_TEST_PASSWORD` | `.env` | 회사 로그인 훅(견본) |
| `VIDEO_FONT` | `.env`(선택) | 자막 · 카드 글꼴 |
| `VIDEO_DIR` · `EXPLAIN_DIR` · `CHAPTERS_DIR` · `VIDEO_CONFIG` · `VIDEO_ENV_FILE` | 명령줄(선택) | 폴더 · 설정 파일을 이번만 바꿀 때 |

`video.config.json`(모든 항목 선택, 상대 경로는 프로젝트 루트 기준 — 견본에 설명):

- `product` · `lang`(기본 `ko`) · `rates`(추정 나레이션 속도, 한국어 8.5자/초 — 목소리마다 한 번 재서 고친다) · `font`
- `videos_dir`(데모 영상 폴더들, 기본 `demo/product`) · `explain_dir`(기본 `demo/explain`) · `chapters_dir`(기본 `demo/chapters`)
- `narration.model` · `narration.settings` — ElevenLabs 모델과 목소리 설정
- `rec.web_url` · `rec.api_url` · `rec.timezone` · `rec.caption_top`(캡션 알약 높이, 상단 막대 아래로)
- `youtube.channel`(UC…) · `youtube.product_playlist` · `youtube.product_url` · `youtube.desc_footer`(유튜브 설명 끝에 붙일 제품 · 튜토리얼 주소)
- `chapters.*` — 장 영상의 튜토리얼 원문 · 그림 폴더(`src` · `tut_images` · `images` · `extra` · `demo_root`), 장 순서(`order_file`),
  주소(`docs_url` · `links`), 재생목록 이름, 제목 형식, 로고 · 색

## 영상 한 편 = 폴더 하나 (데모 영상)

`<videos_dir>/<slug>/`:

```
record.mjs     실제 앱을 몰며 녹화(rec.mjs) → rec/<세션>.webm + rec/marks.json
sections.json  나레이션 [{"id": "ask", "text": "…", "sub": "top"?}, …] — 소리 나는 대로, 한 절에 1~3문장
cut.json       절마다 녹화 구간 {"sections": {"ask": [[세션, 시작, 끝(, 초 | "hold")]]}, "say": {"읽는 말": "자막 글자"},
               "thumb": "<마크>", "thumb_video": "<세션>", "blur": {…}, "fit": {…}, "nocrop": {…}, "audio": […]}
upload.json    {"title": "…(100자 이하, < > 없이)", "desc": "…", "playlist": null}
youtube.json   업로드 결과 {"<slug>": {id, len, title, visibility}} — upload.py 가 쓴다
NOTES.md       무엇을 돌렸나, 만든 ID · 수치 · 시각, 다시 만드는 명령, 겪은 것
```

만들어지는 것: `rec/`(원본 녹화), `ed/`(편집 조각), `narration/`(나레이션 캐시), `out/<slug>-<ko|en>.mp4 · .srt · .jpg · timeline.json`, `frames/`.
조각 · 마크 · 자막 위치의 자세한 규칙은 `edit.py` 맨 위 설명에 있다.

## 순서

```bash
V="$CLAUDE_PROJECT_DIR/.claude/tools/video"
# 1. 녹화(긴 녹화 · 같은 기기의 다른 녹화와 겹치면 잠금: .claude/tools/reclock.sh run <slug> -- …)
REC_LANG=ko WEB_URL=http://localhost:5173 API_URL=http://localhost:3000/api node <videos_dir>/<slug>/record.mjs
# 2. 무료 무음 초안 → out/<slug>-ko.mp4 + timeline.json
python3 "$V/edit.py" <slug> --estimate --ko
# 3. 절마다 가운데 프레임 → <slug>/frames/<절>.png — 직접 열어 본다(빈 화면 · 잘린 결과 · 자막이 가린 것 · 개인정보)
python3 "$V/edit.py" <slug> --frames --ko
# 4. 유료 나레이션 + 최종본(무엇을 · 얼마에 만들지 먼저 보이고 사람이 승인한 뒤, 주 세션이 돌린다)
python3 "$V/edit.py" <slug> --narrate --ko
python3 "$V/edit.py" <slug> --ko               # cut.json 만 고쳤을 때: 나레이션 캐시로 다시
# 5. 유튜브 일부 공개(업로드 전용 Chrome 에 사람이 로그인해 둔 뒤)
python3 "$V/upload.py" <slug> --ko
# 6. 올린 ID 가 실제로 열리는지
python3 "$CLAUDE_PROJECT_DIR/.claude/skills/tutorial-video-studio/scripts/check_youtube_ids.py" <videos_dir>/<slug>/youtube.json
```

공개로 바꾸는 것은 사람이 「공개」라고 할 때만, 구독자 알림을 끈 채로 한다(`tutorial-video-studio/scripts/yt/visibility.py --results <youtube.json>`).

## 녹화기 쓰는 법 (`rec.mjs`)

```js
import { session, sleep, until, done } from '../../../.claude/tools/video/rec.mjs'   // 영상 폴더가 <루트>/demo/product/<slug>/ 일 때
// 영상 폴더가 다른 저장소에 있으면: const { session, … } = await import(`${process.env.CLAUDE_PROJECT_DIR}/.claude/tools/video/rec.mjs`)
import { login, reset, init } from '../hooks.mjs'            // examples/login.example.mjs 를 복사해 회사 앱에 맞춘 것

const who = { email: 'test-my-video-a@example.com', name: '정하윤' }   // 영상마다 따로 만든 시험 계정, 지어낸 이름
const a = await session('my-video', { who, login, reset, init })
await a.page.goto(a.WEB + '/')
a.mark('start')
await a.page.getByPlaceholder('…').fill('…'); a.mark('q1.typed')
await until(async () => (await a.page.locator('.card').count()) > 0, 120000, 'card'); a.mark('q1.card')
await a.close(); await done()
```

- `session(slug, 옵션)`: `slug` 는 영상 이름(`<videos_dir>/<slug>`)이나 영상 폴더 경로. 옵션 `name`(세션 이름, 기본 `main`) · `who` · `reset` ·
  `login` · `storageState` · `init` · `viewport`(기본 1280×720) · `dpr` · `touch` · `args` · `media` · `ua` · `channel`.
- 앱마다 다른 것은 훅으로 넘긴다. `login` 은 녹화하지 않는 별도 창에서 돌고, 그 창의 쿠키 · localStorage 를 녹화 창이 이어받는다.
  `reset` 은 녹화 전에 이번 영상이 만든 데이터만 지운다(멱등 — 몇 번이고 다시 찍을 수 있게). `init` 은 녹화 창의 모든 페이지에 먼저 도는 스크립트다.
- 한 영상에 여러 사람: 세션을 여럿 연다(`name: 'member'`, `name: 'approver'`). 마크는 시계 하나를 같이 쓰고, 편집기가 `<세션>:open` 으로 맞춘다.
- `s.cap(text, ms)`: 짧은 단계 제목을 캡션 알약으로. 채팅 입력처럼 화면 아래가 주인공인 절은 `"sub": "top"` 으로 자막을 올리고 알약은 쓰지 않는다.
- `s.mark(name)`: 화면에서 중요한 일이 일어날 때마다. 기다림은 고정 sleep 대신 `until(조건, ms, 설명)`.
- 녹화 중에도 단언한다. 기대한 화면이 아니면 throw 해서 그 판을 버린다.
- 휴대폰: `viewport: {width: 390, height: 844}, touch: true` 와 cut.json `"fit": {"phone": "#2A3440"}`.
- 데스크톱 앱(Electron): `desktopSession(slug, { launch: { executablePath, args, env, cwd } })`, cut.json `"nocrop": {"desk": true}`.
- 긴 녹화가 멈췄으면 `REC_KEEP=1` 로 이어 찍는다. 아예 나눠 찍을 때는 뒷부분을 `<slug>-p2` 에 찍고 `node merge-part.mjs <slug> p2`.
- 화면에 키 · 토큰 · 실제 사람의 개인정보가 나오면 cut.json `blur` 로 가린다(1280×720 페이지 기준 CSS px).

## 구현 설명 영상 (`explain.py`)

`<explain_dir>/` 에 `diagrams/<slug>-*.html`(1920×1080 그림 원본) · `scripts/<slug>.json`(대본)을 둔다.

```bash
python3 "$V/explain.py" --diagrams <slug>   # 그림 HTML → extra/<slug>-*.png
python3 "$V/explain.py" --stats <slug>      # 장면 · 글자 수 · 추정 길이(3분 안팎 ≈ 1,300~1,700자)
python3 "$V/explain.py" --frames <slug>     # preview/<slug>/sNN-k.png — 직접 열어 본다(넘침 0, 빈 그림 0)
python3 "$V/explain.py" <slug>              # 유료 나레이션 + 영상 → out/00-<slug>.mp4
python3 "$V/upload.py" --explain <slug>     # 일부 공개 → <explain_dir>/out/youtube.json
```

## 튜토리얼 장 영상 (`build.py`)

`<chapters_dir>/scripts/<slug>.json` 에 대본을, `chapters.order_file`(기본 `<chapters_dir>/chapters.json`, `[["index", "시작하기"], …]`)에 장 순서를 둔다.
제목 · 요약은 대본의 `title` · `lead`, 없으면 튜토리얼 원문(`chapters.src/<slug>.md` 의 `# 제목` · `> 요약`)에서 읽는다.

```bash
python3 "$V/build.py" --stats               # 장마다 길이
python3 "$V/build.py" --needs               # 아직 없는 그림
python3 "$V/build.py" --frames <slug>       # 무료 미리 보기
python3 "$V/build.py" --narrate all         # 나레이션만 먼저(유료)
python3 "$V/build.py" <slug> … | all        # 영상
python3 "$V/build.py" --upload              # out/videos.json → yt/upload.py --manifest out/videos.json
# 영문판은 모두 --en (scripts-en/ · narration-en/ · out-en/)
```

그림 종류와 대본 형식은 `build.py` 맨 위 설명에 있다. 제품에만 있는 그림(질의 콘솔 화면을 찍어 입력칸 · 결과를 확대하는 것 같은)이 필요하면
`picture()` 에 한 갈래를 더한다.

## 사람이 해야 하는 것

- **유튜브 로그인**: 업로드 전용 Chrome 프로필로 한 번(`bash .claude/skills/tutorial-video-studio/scripts/yt/chrome.sh <프로필 폴더>`, 포트는
  `CHROME_DEBUG_PORT`). 프로필 폴더는 git 에 넣지 않는다. 다른 세션도 쓰는 Chrome 이면 먼저 알리고, 내가 연 탭만 닫는다.
- **유료 나레이션 승인**: `--narrate` · `explain.py <slug>` · `build.py <slug>` 는 ElevenLabs 요금이 든다. 몇 편 · 몇 자인지 먼저 보이고
  승인을 받는다(narrate.py 가 시작할 때 「새로 만들 장면 N개 · M자」를 찍는다). 같은 글은 캐시를 다시 써서 돈이 들지 않는다.
- **공개 전환**: 사람이 「공개」라고 할 때만.

## 예제 돌려 보기 (키 · 서버 없이)

```bash
cd "$CLAUDE_PROJECT_DIR/.claude/tools/video"
node examples/hello/record.mjs          # examples/hello/page.html 을 file:// 로 열어 녹화 → examples/hello/rec/
python3 edit.py hello --estimate --ko   # → examples/hello/out/hello-ko.mp4 (무음 초안, 약 19초)
python3 edit.py hello --frames --ko     # → examples/hello/frames/{intro,add,done}.png
```

`intro.png` 에 입력하기 전 빈 화면이, `add.png` 에 목록 한 줄과 「남은 일 1개」가 보이면 녹화와 마크가 맞는 것이다.

## 글꼴

자막 · 카드 글꼴은 `font`(설정) 또는 `VIDEO_FONT` → Pretendard(macOS 설치본) → Apple SD Gothic Neo → `fc-match` 가 고른 한국어 글꼴 →
흔한 리눅스 · 윈도 한국어 글꼴(Noto Sans CJK, 나눔고딕, 맑은 고딕) 순서로 찾는다. 하나도 없으면 Pillow 기본 글꼴을 쓰는데 한글이 네모로 나온다 —
경고가 뜨면 한국어 글꼴 파일 경로를 `font` 에 적는다. 슬라이드 · 캡션 알약은 브라우저가 그리므로 시스템의 한국어 글꼴을 쓴다.

## 겪은 함정

| 증상 | 원인 | 처방 |
|---|---|---|
| 영상 시작이 마크보다 몇 초 늦고 모든 장면이 어긋남 | 가만히 있는 페이지는 프레임이 없고, 영상은 첫 프레임에서 시작한다. transform 으로 움직이는 점은 headless Chromium 이 프레임을 보내지 않았다 | rec.mjs 의 점이 background-color 를 바꾼다(이미 들어 있음). `--frames` 로 첫 절을 꼭 본다 |
| 시작 대기가 영상에 없음 | `about:blank` 도 프레임이 안 쌓인다 | 기다리기 전에 페이지부터 연다 |
| 기다리던 이벤트가 덜 와서 시간 초과, webm 이 안 닫힘 | 실제 모델 · 실제 이벤트는 개수가 매번 다르다 | `ffmpeg -i x.webm -c copy y.webm` 로 다시 감싸고, 프레임을 보고 마크를 손으로 넣는다. 다음 판부터는 「1건 이상」으로 기다린다 |
| 결과가 자막에 가림 | 결과 카드가 화면 아래 | 그 절에 `"sub": "top"` |
| 업로드가 비공개 초안으로 남음 | 제목 · 설명의 `<` `>` | upload.py 가 미리 거절한다 |
| 휴대폰 화면이 늘어나 흐림 | 세로 세션을 16:9 로 늘림 | cut.json `"fit"` |
