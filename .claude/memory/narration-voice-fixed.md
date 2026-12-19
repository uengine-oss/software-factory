---
name: narration-voice-fixed
description: 나레이션 목소리는 언어마다 하나로 고정한다 — 한국어 `<YOUR_VOICE_ID>`, 영어 `<YOUR_EN_VOICE_ID>`, 다른 프로젝트와 함께 쓰는 .env 는 건드리지 않는다
metadata:
  type: feedback
---
ElevenLabs 나레이션은 회사가 고른 목소리 하나로 고정한다. 한국어는 `<YOUR_VOICE_ID>`(.env 의 `ELEVENLABS_VOICE_ID`), 영어 영상은 따로 정한 `<YOUR_EN_VOICE_ID>` 를 쓴다. 영상마다 목소리를 새로 고르지 않는다.

**Why:** 원래 회사에서는 결정권자가 샘플을 듣고 한국어 목소리 하나를 지정했고, 영문판은 따로 들어 보고 다른 목소리를 골랐다. 목소리가 편마다 바뀌면 한 회사의 시리즈로 들리지 않는다.

**How to apply:**
- 새 영상의 나레이션 스크립트에 목소리 ID 를 상수(또는 `--voice-id`)로 넣는다.
- 영어 나레이션이면 먼저 해당 제품의 영어 목소리가 정해졌는지 확인한다. 정해지지 않았다면 샘플 두세 개를 들려주고 고르게 한다.
- 다른 프로젝트와 함께 쓰는 공용 .env 의 값은 바꾸지 않는다. 관련: [[explain-demo-videos-always]] · [[demo-video-resolution]]
