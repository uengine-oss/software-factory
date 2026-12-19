#!/bin/bash
# 말한 시각마다 화면 한 장. frames_at.sh <녹화 파일> <작업 폴더> 4 10 20 38 …
set -euo pipefail
F="$1"; W="$2"; shift 2; mkdir -p "$W/t"
for t in "$@"; do ffmpeg -v error -y -ss "$t" -i "$F" -frames:v 1 -vf scale=1200:-1 -q:v 4 "$W/t/t$(printf %03d "$t").jpg"; done
ls "$W/t"
