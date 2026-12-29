#!/bin/bash
# 영상 만들기 진행 줄(만드는 중 · 못 만듦) — 몸통은 change-board/tools/video.py
source "$(dirname "${BASH_SOURCE[0]}")/_env.sh"
python3 "$CHANGEBOARD_ROOT/tools/video.py" "$@"
