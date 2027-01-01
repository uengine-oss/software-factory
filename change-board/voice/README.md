# AI CTO — 말이나 글로 묻고, 영상 · 그림에 표시해 고칠 점을 보내는 화면

소프트웨어 공장 옆에 켜 두는 선택 기능이다. 켜지 않아도 공장의 나머지 기능은 전과 같다.

- 「어제 끝난 게 뭐야?」, 「이 설계 왜 이렇게 했어?」처럼 물으면 장부와 문서에서 찾아 답하고, 그림이 있으면 크게 띄워 짚어 준다.
- 데모 영상을 멈추거나, 띄워 둔 그림 · 카드 · 문서 위에 동그라미 · 화살표 · 글자로 표시하고 고칠 점을 말하면 그 change의 재작업으로 넘어간다.
- 질문에 화면 사진을 붙이고, 그 위에 표시해서 보낼 수 있다.
- 일을 맡기면 작업하는 Claude에게 한 줄로 넘어가고, 받았다는 답과 결과가 이 화면으로 돌아온다.

처음 쓰는 법은 [튜토리얼 14장](../../docs/tutorial/14-ai-cto.md)에 있다. 이 문서에서는 설정과 구조를 설명한다.

```bash
python3 install/ai_cto.py on        # 켜기(처음이면 uv 가 필요하고 약 1GB 를 받는다)
python3 install/ai_cto.py stt       # 말로 쓰기 — 로컬 받아쓰기 모델(약 1.6GB · 애플 실리콘 맥)
python3 install/ai_cto.py status    # 확인    · 끄기: off · 다시 열기: open
```

## 기본값 — 이 컴퓨터 안에서만

| | 기본 | 바꾸면 |
|---|---|---|
| 열리는 곳 | 이 컴퓨터(127.0.0.1)만. 접속 키 없음 | 「밖에서 쓰기」 |
| 음성 엔진 | 없음(`none`) — 돈이 들지 않는다 | 실시간 대화 |
| 말 받아쓰기 | 이 컴퓨터의 Whisper 모델 | — |
| 표시한 그림 · 녹화 | 이 컴퓨터의 상태 폴더 | `VOICE_REVIEW_DRIVE=1`이면 구글 드라이브에도 |
| 데모 영상의 장면 사진 | 받지 않음(표시와 시점만) | `VOICE_REVIEW_CHANNELS`에 우리 채널 |

기본 설정에서도 브라우저가 바깥에서 받는 것이 있다. 카드에 유튜브 영상이 있으면 작은 그림(`i.ytimg.com`)을, 영상을 틀면 유튜브 재생기를 받는다. 작업 채팅과 이어질 때는 마이크를 다루는 스크립트를 `c.daily.co`에서 받는다(함께 쓰는 연결 라이브러리의 동작이다). 새 설치에서 요청 주소를 확인했을 때 그 밖의 주소는 글꼴 등 유튜브 재생기가 부르는 것뿐이었다.

답은 작업하는 Claude 세션이 한다. 그 세션과 감시(`.claude/tools/change/watch.sh`)가 켜져 있어야 답이 온다. 이때의 사용량은 평소 Claude 사용량에 포함된다.

## 설정

설정은 작업 공간의 `.env`에 있는 `VOICE_*` 줄에서 바꾼다. 바꾼 뒤 `ai_cto.py off` · `on`을 차례로 실행한다. 환경 변수가 `.env`보다 우선한다.

| 이름 | 기본 | 뜻 |
|---|---|---|
| `VOICE_PORT` | 7860부터 사용하지 않는 포트 | 화면 포트. 다음 번호의 포트는 답을 받는 데 쓴다 |
| `VOICE_ENGINE` | `none` | `openai-realtime` · `gemini-live` · `gpt-live`는 유료다. 키는 `OPENAI_API_KEY` · `GEMINI_API_KEY` |
| `VOICE_DEFAULT_MODE` | `dictation` | 열 때의 방식. `realtime`이면 실시간 대화 |
| `VOICE_DICTATION_STT` | `whisper-turbo` | 로컬 받아쓰기 모델 |
| `VOICE_REVIEW_CHANNELS` | 비움 | 장면 사진을 받아도 되는 유튜브 채널 ID(`UC…`, 여러 개는 쉼표로 구분). `yt-dlp`와 `ffmpeg`가 있어야 한다. 우리 회사가 올린 영상의 채널만 적고, 적기 전에 유튜브 약관을 회사에서 확인한다 |
| `VOICE_REVIEW_DRIVE` | `0` | `1`이면 표시한 장면을 드라이브에도 올린다는 안내로 바뀐다 |
| `VOICE_HISTORY_HOURS` | `12` | 이 시간만큼 지나면 새 대화로 시작한다. `0`이면 남기지 않는다 |
| `VOICE_LOG_DAYS` | `30` | 대화 기록과 표시한 장면을 보관하는 일수. 피드백으로 넣은 그림은 따로 남는다 |
| `VOICE_LOCAL_ONLY` | `1` | 이 컴퓨터에서만. `0`이면 `VOICE_ACCESS_KEY`가 꼭 있어야 켜진다 |
| `VOICE_REMOTE_ACTIONS` | 비움 | 밖에서 접속했을 때도 열어 둘 단추(`accept,drop`) |
| `VOICE_PERSONA_TTS_URL` | 비움 | 답을 읽어 줄 로컬 목소리 서버(아래) |

### 밖에서 쓰기

`.env`에 `VOICE_LOCAL_ONLY=0`과 `VOICE_ACCESS_KEY=<길고 짐작하기 어려운 값>`을 넣고 다시 켜면, 화면의 「외부 접속」에서 ngrok 주소를 잠깐 열 수 있다(`ngrok` 설치와 로그인은 사람이 한다).
열 때마다 새 키를 만들고, 30분 동안 쓰지 않으면 닫힌다. 밖에서는 일을 맡기는 기능이 꺼져 있다. 화면 사진을 질문에 붙이는 것은 이 컴퓨터 안에서만 된다.

### 목소리로 읽어 주기

`bin/persona-voice`는 Qwen3-TTS로 이 컴퓨터에서 소리를 만드는 작은 서버다(애플 실리콘 맥). 목소리는 들어 있지 않다. **본인에게 허락받은** 녹음(wav)과 같은 이름의 `.txt`(받아쓴 글)를 준비해
`VOICE_PERSONA_REF=<녹음.wav> bin/persona-voice`로 켜고, `.env`에 `VOICE_PERSONA_TTS_URL=http://127.0.0.1:7862`를 넣는다. 얼굴 화면은 이 버전에 들어 있지 않다.

## 구조

```
브라우저(web/)  ──  앞단(voicefront/, 127.0.0.1)  ──  장부 · 문서(change-board 의 상태 폴더 · 저장소, 읽기만)
                          │  맡긴 일 · 질문 · 표시한 장면 → voice-inbox.jsonl → watch.sh → 작업하는 Claude
                          └  답 ← bin/say · bin/review-feedback(그 change 의 record.md 「## 피드백」)
```

| 위치 | 내용 |
|---|---|
| `web/` | 화면. `review.js` · `marks.js` · `attachmark.js`가 표시를 담당하고, `web/vendor/`는 묶어 넣은 라이브러리(`web-src/`에서 만든다) |
| `voicefront/` | 앞단. `review.py`(영상 장면) · `marks.py`(화면 위의 표시) · `question_media.py`(붙인 그림) · `wsenv.py`(설정 읽기) |
| `bin/` | 작업하는 Claude가 쓰는 도구: `say` · `review-feedback` · `question-media` · `change-doc` · `factory-tool` · `recall` · `code-graph` |
| 상태 폴더 `voice/` | 대화 기록 · 표시한 장면 · 실행 위치(`run.json`) · `front.log`. 커밋하지 않는다 |

받는 쪽 절차는 `.claude/skills/change-board/references/ai-cto-lines.md`, 자료의 형식은 `../docs/CONTRACT.md` 「AI CTO」다.

## 시험

```bash
cd change-board/voice && uv sync --frozen
.venv/bin/python -m pytest -q                                  # 가짜 엔진 — 키 · 네트워크 없음. 영상을 만드는 시험은 ffmpeg 가 없으면 건너뛴다
.venv/bin/playwright install chromium
.venv/bin/python tests/e2e/marks_flow.py /tmp/marks            # 화면 시험(실제 브라우저)
```

## 확인한 환경

애플 실리콘 맥에서 화면까지 확인했다. 리눅스는 자동 시험(가짜 엔진으로 도는 단위 시험, 켜기와 끄기)만 통과했고 화면은 사람이 확인하지 않았다. 아직 Windows에서는 쓸 수 없다(켜려고 하면 그렇게 알려 준다). 로컬 받아쓰기와 목소리는 애플 실리콘 맥에서만 된다.

표시한 장면의 녹화(`clip.mp4`)와 데모 영상의 장면 사진은 `ffmpeg`가 있을 때만 만든다. 없으면 「클립 못 만듦」으로 보이고, 표시한 그림과 글은 그대로 넘어간다.
