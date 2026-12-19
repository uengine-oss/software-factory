# concept_deck_kit — 개념 설명 덱 재사용 조각

`references/concept-deck.md` 의 구조를 그대로 돌리는 최소 세트.
`concepts_a.py` / `concepts_b.py` / `narration.py` 만 도메인에 맞게 새로 쓰면 된다.

| 파일 | 용도 |
|---|---|
| `darkkit.py` | 다크 테마 SVG 헬퍼 — `band` 계층밴드 · `box` · `node` · `chip` · `callout` · `flow`(흐르는 점선) · `agent_token`(경로 이동 토큰) · `slide()`. `A(frm,to)` 가 `data-from`/`data-to` 를 찍는다. |
| `build_web.py` | 슬라이드 → 단일 `deck.html`. 2부(제안서 도해 PNG)는 base64 로 내장하므로 파일 하나로 배포된다. `CONCEPTS`, `REPORT`, `DIA` 만 고친다. |
| `tts.py` | `narration.py` 의 `NARR` → `audio/<id>_<n>.mp3`. 텍스트 해시를 `audio/manifest.json` 에 남겨 **변경된 세그먼트만** 다시 만든다. |
| `build_video.py` | 장 단위 Playwright 녹화 → 장별 오디오 트랙 합성 → concat. `video/raw/<id>.webm` 이 있으면 재녹화를 건너뛴다. |
| `shot.py` | 검수용 캡처. `python3 shot.py` 전 개념면 마지막 단계 / `python3 shot.py c4:3` 특정 면·단계. |

## 새 덱을 시작할 때

```bash
cp -r concept_deck_kit <과제>/deck/web && cd <과제>/deck/web
# concepts_a.py / concepts_b.py / narration.py 작성
# build_web.py 의 CONCEPTS · REPORT · DIA · 제목 수정
# 최종 영상 파일명은 환경 변수 DECK_VIDEO_NAME (기본 아키텍처_개념설명.mp4)
# tts.py 는 OPENAI_ENV_FILE(OPENAI_API_KEY 가 든 .env, 기본 ./.env) 을 읽는다
python3 build_web.py && python3 shot.py    # ← 먼저 눈으로 확인
python3 tts.py && python3 build_video.py
```

**`tts.py` 를 돌리기 전에 반드시 `shot.py` 로 전 장을 눈으로 확인한다.**
슬라이드를 고치면 녹화를 다시 해야 하고, 녹화는 실시간(음성 길이만큼) 걸린다.

## 매번 걸리는 것

- `box(label, sub=None)` 은 라벨을 상자 **한가운데** 놓는다 → 목록 카드는 `R()`+`T()` 로 직접
- 단계 전환은 반투명 오버레이 말고 **배경색 + 그리드 다시 그리기**, 본문 영역보다 좌우로 넓게
- `frm` 만 주고 `to` 를 빼면 끝까지 남아 다음 단계와 **두 겹으로 겹친다**
- 가로 배열 상자는 간격을 **계산해서** 균등하게 (안 그러면 사이 화살표가 보이다 만다)
- TTS 대본은 읽는 대로 — `MCP`→엠씨피, `SQL`→에스큐엘, `TB_09`→티비 공구
- `NARR` 세그먼트 수와 `slide(..., stages)` 가 어긋나면 영상에서 음성이 밀린다.
  합성 전에 `deck.meta` 와 `NARR` 길이를 대조하는 확인을 한 번 돌린다.
