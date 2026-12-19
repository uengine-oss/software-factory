# 영상: 시험을 돌리며 찍는다

도구는 이 프로젝트의 `.claude/tools/video/` 에 있다(`rec.mjs` 녹화기, `edit.py` 편집기, `upload.py`, README.md 에 형식 · 설정 · 설치 전체).
영상 폴더는 `video.config.json` 의 `videos_dir`(기본 제품 저장소 `demo/product/`)에 둔다. 영상 하나는 폴더 하나다.

```
<slug>/record.mjs     실제 앱을 몰고 녹화 → <slug>/rec/<session>.webm + rec/marks.json
<slug>/sections.json  나레이션 [{"id": "ask", "text": "…", "sub": "top"?}, …]
<slug>/cut.json       절마다 녹화 구간 {"sections": {"ask": [[session, from, to(, seconds)]]}, "say": {"소리": "글자"}, "thumb": "<mark>", "thumb_video": "<session>", "blur": {…}}
<slug>/upload.json    {"title": "…(100자 이하)", "desc": "…", "playlist": null}
<slug>/NOTES.md       무엇을 돌렸나, 만든 ID·수치·시각, 다시 만들기, 겪은 것
```

## 녹화 서버

- 기능 워크트리의 서버·Vite 를 **녹화 전용 포트**로 띄운다. 시험용 서버와 같은 포트를 써도 되지만, 녹화 중에는 다른 시험을 그 서버에 돌리지 않는다.
- 모델은 실제 모델(gpt-4.1-mini 등)을 쓴다. 답이 화면에 보이기 때문이다. 퍼센트처럼 특정 수치가 보여야 하면 그 단계만 mock 으로 시드한다.
- 녹화 도중 Vite 프런트를 다시 빌드하거나 서버를 재시작하지 않는다. 공용 개발 서버(에이전트 서버 등)가 필요한 일이면 사본을 녹화 전용 포트로 띄운다.

## record.mjs 골격

```js
import { session, q, sleep, until, done } from '../../../.claude/tools/video/rec.mjs'   // <루트>/demo/product/<slug>/record.mjs 기준
import { login, reset } from '../hooks.mjs'   // 회사 로그인 · 초기화 훅(.claude/tools/video/examples/login.example.mjs 를 본떠)
const SLUG = '<slug>'

// 0. 초기화: 이번 영상이 만든 것만 지운다(멱등). 데모 테넌트 전체 리셋 금지.
await q(`delete from policy_decisions where tenant_id='<데모 테넌트>' and subject like '[demo] %'`)

// 1. 사람마다 세션. 대기가 길면 그 전에 페이지부터 연다(빈 about:blank 는 프레임이 안 쌓인다)
const a = await session(SLUG, { name: 'member', who: { email: 'test-<slug>-member@<YOUR_DOMAIN>', name: '윤서아' }, login, reset })
await a.page.goto(a.WEB + '/')
a.mark('start')

// 2. 시나리오 단계 = E2E 단계. 단계마다 mark, 기다림은 until(조건, ms, 설명)
await a.page.getByPlaceholder(/무엇이든/).fill('…'); a.mark('q1.typed')
await a.page.keyboard.press('Enter')
await until(async () => (await a.page.locator('.policy-card').count()) > 0, 120000, 'policy card'); a.mark('q1.card')

// 3. 녹화 중에도 단언한다. 기대한 화면이 아니면 throw 해서 그 판을 버린다
// 4. 정리
await a.close(); await done()
```

- 실행: `REC_LANG=ko WEB_URL=http://localhost:519x API_URL=http://localhost:879x/api node <slug>/record.mjs`.
  긴 실행은 `run_in_background` 로 돌리고, `rec/marks.json` 의 마지막 마크로 진행을 본다.
- 여러 사람이 나오면(신청자·승인자) 세션을 여럿 열고, 마크는 한 시계를 쓴다. 편집기가 `<session>:open` 으로 맞춘다.
- `s.cap(text, ms)` 캡션 알약은 짧은 단계 제목에만 쓴다. 채팅 입력이 보이는 절에서는 `"sub": "top"` 으로 자막을 위로 올리고 알약은 쓰지 않는다.
- 시험 계정은 영상마다 따로 만든다(`test-<slug>-*@<YOUR_DOMAIN>`, 이름은 지어낸 것). 데모 팀원을 쓸 때는 끝나고 그 영상이 만든 행만 지운다.
- 화면에 키, 토큰, 실제 사람의 개인정보가 나오면 `cut.json` `blur` 로 가린다(CSS px, 1280x720 기준).
- 휴대폰 세션(`viewport: {width: 390, height: 844}`)은 `cut.json` 에 `"fit": {"phone": "#2A3440"}` 를 둔다. 없으면 편집기가 16:9 로 늘려 글자가 크고 흐려진다. 휴대폰 절의 자막은 아래(기본)에 둔다.

## 튜토리얼·제품 페이지용 그림

자막 없는 원본 녹화에서 마크 시점을 뽑는다. 페이지는 1.5배 프레임의 왼쪽 위 2/3 에 있으므로 그 부분을 자른다(1280×720).

```bash
ffmpeg -ss <mark − <session>:open> -i <slug>/rec/<session>.webm -frames:v 1 -vf "crop=iw*2/3:ih*2/3:0:0" shot.png
cwebp -q 82 shot.png -o img/<chapter>-<장면>.webp
```

## 편집

```bash
cd <YOUR_WORKSPACE>/<YOUR_PRODUCT_REPO>/demo/product
V="$CLAUDE_PROJECT_DIR/.claude/tools/video"
python3 "$V/edit.py" <slug> --estimate --ko    # 무음 초안(8.5자/초 추정) → out/<slug>-ko.mp4 + timeline.json
# 절마다 가운데 프레임을 PNG 로 뽑아 직접 본다 (jpg 는 실패한 적이 있다) — `python3 "$V/edit.py" <slug> --frames --ko` 가 같은 일을 한다
python3 - <<'EOF'
import json, subprocess
t = json.load(open('<slug>/out/timeline.json'))
for s in t['sections']:                        # {"section", "start", "length", "narration_dur", "pieces", …}
    mid = s['start'] + s['length'] / 2
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(mid), '-i', '<slug>/out/<slug>-ko.mp4', '-frames:v', '1', f"<slug>/frames/{s['section']}.png"])
EOF
python3 "$V/edit.py" <slug> --narrate --ko     # 유료 나레이션(ElevenLabs <YOUR_NARRATOR>, voice_id 는 환경변수 ELEVENLABS_VOICE_ID=<YOUR_VOICE_ID>) + 최종본
python3 "$V/edit.py" <slug> --ko               # 나레이션 캐시로 다시(cut.json 만 고쳤을 때)
```

- `mkdir -p <slug>/frames` 를 먼저 한다. timeline.json 의 `"estimate": true` 는 무음 초안이라는 뜻이다(업로드 스크립트가 거절한다).
- 나레이션은 소리 나는 대로 쓴다(엘엘엠, 피디피). 자막은 `say` 매핑으로 되돌린다. 흔한 낱말에 들어갈 짧은 말은 매핑하지 않는다.
- 한 절에 1~3문장. 영상 하나 2~4분(≈1,000~2,000자).
- 썸네일은 `thumb` 마크 프레임으로 만든다. 결과가 가장 잘 보이는 순간을 고른다.
- ElevenLabs 키(`ELEVENLABS_API_KEY`)는 프로젝트 루트 `.env` 에서만 읽는다(`narrate.py` 가 읽는다). 출력하지 않는다.
- 유료 생성(나레이션 · 영상)은 무엇을 · 얼마에 만들지 먼저 보이고 진행한다.

## 업로드

1. 업로드는 원격 디버깅 포트 `<CHROME_DEBUG_PORT>` 로 띄운 업로드 전용 Chrome 으로 한다(`tutorial-video-studio` 의 `scripts/yt/chrome.sh`).
   - 업로드용 크롬은 전용 프로필 하나를 따로 쓴다(유튜브 채널 `<YOUR_YOUTUBE_CHANNEL>` 에 로그인은 사람이 한다).
   - 공유 프로필을 쓰기 전에는 다른 세션에 알린다(`ListAgents` 로 확인하고 SendMessage 로 "지금부터 N분, 내 탭만"). 상대가 쓰는 중이면 끝났다는 알림을 기다린다.
   - 닫을 때는 내가 연 탭만 닫는다. 개인용 Chrome 프로필에는 붙지 않는다.
2. `python3 "$CLAUDE_PROJECT_DIR/.claude/tools/video/upload.py" <slug> --ko`(속은 `tutorial-video-studio` 의 `scripts/yt/upload.py`): 일부 공개, `upload.json` 의 제목·설명. 결과는 `<slug>/youtube.json`.
   이 스크립트는 무음 초안이거나 이미 올린 영상이면 거절한다. 그래서 중복 업로드를 막는 루프 안에서 써도 된다.
3. `python3 $CLAUDE_PROJECT_DIR/.claude/skills/tutorial-video-studio/scripts/check_youtube_ids.py <slug>/youtube.json` 로 ID 가 실제로 열리는지 본다.
4. 사본은 제품 저장소 `docs/demo/<slug>.mp4` 에 둔다. NOTES.md 에 유튜브 URL 을 적는다. 원본 녹화 정리는 `video-cleanup` 이 맡는다.
5. 공개 범위는 사람이 "공개"라고 할 때만 바꾼다(`tutorial-video-studio/scripts/yt/visibility.py`, 구독자 알림은 끈 채로).
6. 올린 영상은 change 의 `record.md` 에 「## 영상」 절에 `- 데모: https://youtu.be/<ID>` · `- 설명: https://youtu.be/<ID>` 줄로 적는다(보드 「영상」 칸).

## 겪은 함정 (원본 회사에서 요금 영상 4판, 정책 가드레일 영상 4편을 찍으며)

| 증상 | 원인 | 처방 |
|---|---|---|
| 한도를 넘은 사람이 계속 답을 받음 | 답을 만드는 하위 에이전트가 자기 키로 불러 계량 밖 | 맡기기 전 서버가 한도 확인 + 하위 에이전트에 그 사람 키 전달. 영상이 기능 결함을 찾은 것이니 시험에도 넣는다 |
| 영상이 실제 시간보다 짧고 마크가 어긋남 | 가만히 있는 페이지는 Playwright 가 프레임을 안 씀 | rec.mjs 의 움직이는 2px 점(이미 들어 있음) |
| 시작 대기 1분이 영상에 없음 | about:blank 도 프레임이 안 쌓임 | 대기 전에 페이지를 연다 |
| 기다리던 이벤트가 덜 와서 시간 초과, webm 이 안 닫힘 | 실제 모델·실제 이벤트는 개수가 매번 다름 | `ffmpeg -i x.webm -c copy y.webm` 로 다시 감싸고, 프레임을 보고 마크를 손으로 넣는다(`["o.live", 307.0]`). 다음 판부터는 "1건 이상" 으로 기다린다 |
| 날짜가 하루 밀려 보임 | UTC 로 자르는 달을 KST 로 표시 | 화면 표시도 같은 기준(UTC)으로 |
| 같은 로그를 두 번 tail | 앞 판의 Monitor 가 살아 있음 | 새 판 전에 TaskStop |
| 녹화 도중 화면이 다시 로드됨 | 다른 에이전트가 같은 워크트리의 src 를 고쳐 Vite HMR 이 반영 | 녹화용 프런트는 `vite build --outDir <scratch>/rec-dist` 뒤 `VITE_API_TARGET=… vite preview --port 519x` 로 고정 |
| 홈 알림 칸에 엉뚱한 알림이 보임 | 다른 시나리오의 시험·녹화, 단위 시험이 남긴 알림(요청자에게 간 결과 알림까지) | 모든 시나리오의 `--reset` 을 녹화 전에 돌리고, 시험의 정리 코드는 양쪽(승인자·요청자) 알림을 다 지운다 |
| 로케이터가 엉뚱한 요소를 잡고 시간 초과 | 설정 시트 뒤에 깔린 채팅의 카드 줄도 같은 클래스(`.row`) | 구조로 좁힌다(`div.row:has(> button.li)`), 저절로 펼쳐진 줄은 다시 누르지 않는다 |
| 누르면 사라지는 줄을 나레이션이 설명함 | 「적용」 뒤 그 제안 줄이 목록에서 빠짐 | 누르기 전에 기다리는 마크를 둔다(`a.loosen` → 8초 → `a.click`) |
| 한 절의 끝이 빈 화면 | 구간 끝 마크가 페이지 이동 순간(`+2.5` 뒤 `goto`) | 구간 끝을 이동 전으로 당긴다 |
| 결과가 자막에 가림 | 결과 카드·목록이 화면 아래쪽 | 그 절에 `"sub": "top"` |
| 마지막 장면이 이전 상태 | 엔진이 인스턴스를 끝내기 전에 새로고침 | API 로 최종 상태(`COMPLETED` 등)를 기다린 뒤 마크 |
| 모델이 쓴 문장이 판마다 다름(추천 등) | 실제 모델 | 나레이션은 판에 따라 달라지는 내용을 단정하지 않게 쓴다 |
| 자막이 입력창 옆 버튼·카드 아래 알약을 가림 | 기본 자막이 화면 아래 | 화면 아래쪽이 주인공인 영상은 모든 절에 `"sub": "top"` |
| 바뀌는 문구(상태 알약)가 프레임에 빈칸으로 잡힘 | `<Transition mode="out-in">` 이 옛 문구를 지운 뒤 새 문구를 그림 | 옛 것은 즉시 빼고(`leave-active { display: none }`) 새 것만 들어오게 |
| 실제 모델이 막혀 녹화·측정이 안 됨(401 만료) | `.env` 의 LLM 키 만료 | 키 지문(`shasum`)만 비교해 살아 있는 키를 찾고, 없으면 회사 게이트웨이 모델로. 키 값은 출력하지 않는다 |
| 첫 구간 끝 프레임이 다음 화면(클릭 뒤) | 녹화 첫 몇 초는 영상 시간이 마크보다 약 1초 늦음 | 첫 구간 끝을 다음 클릭보다 1.5초 앞으로(예: `home+3.6`) |
| 페이지 본문이 녹화 도중 사라짐 | 화면이 Realtime UPDATE 알림 행을 그대로 써서 바뀌지 않은 긴 열(TOAST)이 빠짐 | 알림을 받으면 행을 다시 읽는다(제품 결함 — 시험에도 넣기) |
| 공용 DB 가 녹화 중 "recovery mode" | Docker VM 메모리가 한계에 가까움(컨테이너 메모리 합이 VM 의 90% 이상) | 녹화·측정용 컨테이너를 더 띄우지 않고, 쓴 것은 끝나면 내린다. 스크립트는 실패한 실행을 버리고 다시 하게 |
