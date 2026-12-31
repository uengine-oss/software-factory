#!/usr/bin/env python3
"""그림 미리보기 일꾼 — 수집기 회차(previews.cycle)가 새 세션으로 띄운다. 손으로 돌릴 일은 없다.

    python3 collector/preview_upload.py [<진행 폴더>]

일감(previews-job.json)대로 시트 「미리보기」 탭을 맞춘다. 다른 일꾼이 하는 중이면 아무것도 하지 않고 끝난다.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from changeboard import previews  # noqa: E402

if __name__ == "__main__":
    if len(sys.argv) > 1:
        os.environ["CHANGEBOARD_PROGRESS_DIR"] = sys.argv[1]
    previews.work()
