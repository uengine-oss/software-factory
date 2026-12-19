#!/bin/bash
# change 보드 v1.8 — 승인 요청(A-MMDD-NN): 오케스트레이터가 하기 전에 사람에게 묻는다(운영 SQL · 홈페이지 push · 지우기 · 공개 범위 …).
# 몸통은 change-board/tools/ask.py(수집기 queuecli) — 상태는 상태 폴더의 asks.json, 수집기가 회차마다 시트 「승인 요청」 탭으로 비추고
# 사람이 대시보드에서 답하면 inbox.jsonl 에 answer 줄이 온다. 도움말: ask.sh -h · ask.sh new -h
# 설정(작업 공간 .env 의 CHANGEBOARD_*)은 같은 폴더의 _env.sh 가 읽는다.
source "$(dirname "${BASH_SOURCE[0]}")/_env.sh"
python3 "$CHANGE_WS_ROOT/change-board/tools/ask.py" "$@"
