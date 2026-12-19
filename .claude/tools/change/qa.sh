#!/bin/bash
# change 보드 v1.8 — 질문 · 단순 작업(Q-MMDD-NN): OpenSpec change 없이 답만 하는 요청을 시트 「질문」 탭에 남긴다.
# 몸통은 change-board/tools/qa.py(수집기 queuecli) — 상태는 상태 폴더의 qa.json. 사람이 대시보드에서 「확인」 · 「다시 묻기」 ·
# 「change 로 바꾸기」를 누르면 inbox.jsonl 에 qa-ack · qa-followup · qa-reclass 줄이 온다. 도움말: qa.sh -h
# 설정(작업 공간 .env 의 CHANGEBOARD_*)은 같은 폴더의 _env.sh 가 읽는다.
source "$(dirname "${BASH_SOURCE[0]}")/_env.sh"
python3 "$CHANGE_WS_ROOT/change-board/tools/qa.py" "$@"
