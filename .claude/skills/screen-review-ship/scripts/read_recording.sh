#!/bin/bash
# 화면 녹화(.mov/.mp4)를 읽는다: 길이·스트림 → 소리 → 받아쓰기(로컬 whisper) → 장면 사진.
#   read_recording.sh <녹화 파일> <작업 폴더>
# 결과: <작업 폴더>/transcript.txt(시각 붙은 말), frames/s_*.jpg(장면 바뀔 때), info.txt
set -euo pipefail
F="$1"; W="$2"; mkdir -p "$W/frames"
ffprobe -v error -show_entries format=duration:stream=index,codec_type,width,height,channels -of compact "$F" | tee "$W/info.txt"
if ffprobe -v error -select_streams a -show_entries stream=index -of csv=p=0 "$F" | grep -q .; then
  ffmpeg -v error -y -i "$F" -vn -ac 1 -ar 16000 "$W/audio.wav"
  python3 "$(dirname "$0")/transcribe.py" "$W/audio.wav" "$W/transcript.txt"
else
  echo "(소리 없음 — 화면만 본다)" > "$W/transcript.txt"
fi
# 장면이 바뀌는 곳. 화면 녹화는 변화가 작아 0.02 정도가 알맞다. 너무 적으면 frames_at.sh 로 말한 시각을 직접 뽑는다.
ffmpeg -v error -y -i "$F" -vf "select='gt(scene,0.02)',scale=1200:-1" -vsync vfr -q:v 4 "$W/frames/s_%03d.jpg" || true
ls "$W/frames" | wc -l | xargs echo "장면 사진:"
