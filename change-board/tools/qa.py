#!/usr/bin/env python3
"""(change 보드 v1.8) 질문 · 단순 작업(Q-MMDD-NN) — OpenSpec 없이 답만 하는 요청. 도움말: qa.py -h

오케스트레이터가 작업 공간의 .claude/tools/change/qa.sh 로 부른다(그 셸은 이 파일을 python3 로 부르기만 한다).
상태는 CHANGEBOARD_STATE_DIR(기본 <작업 공간>/.change-board/state)의 qa.json — 수집기가 회차마다 시트로 비춘다.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "collector"))
from changeboard.queuecli import qa_main  # noqa: E402

if __name__ == "__main__":
    sys.exit(qa_main())
