"""로컬 whisper(openai-whisper)로 받아쓰기. 키·네트워크가 필요 없다(처음 한 번 모델을 내려받는다).

    python3 transcribe.py audio.wav transcript.txt [model]

환경 변수:
  WHISPER_LANG   받아쓸 언어(기본 ko)
  WHISPER_MODEL  모델 이름(기본 medium — base · small · medium · large). 셋째 인자가 있으면 그것이 먼저다.
모델은 ~/.cache/whisper 에 저장된다. 4분 녹음이 M 시리즈 맥에서 1분 안쪽.
설치: pip install openai-whisper (ffmpeg 필요)
"""
import os
import sys

import whisper

src, out = sys.argv[1], sys.argv[2]
model = whisper.load_model(sys.argv[3] if len(sys.argv) > 3 else os.environ.get("WHISPER_MODEL", "medium"))
r = model.transcribe(src, language=os.environ.get("WHISPER_LANG", "ko"), fp16=False, verbose=False)
with open(out, "w", encoding="utf-8") as f:
    for s in r["segments"]:
        f.write(f"{s['start']:6.1f}-{s['end']:6.1f} {s['text'].strip()}\n")
print(f"segments={len(r['segments'])} → {out}")
