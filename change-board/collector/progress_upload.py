#!/usr/bin/env python3
"""(v1.26) 작업 진행 사진 올리기 일꾼 — 수집기 회차(progress.start_uploads)가 새 세션으로 띄운다. 손으로 돌릴 일은 없다.

    python3 collector/progress_upload.py [<진행 폴더>]

잠금(<진행 폴더>/uploads.lock)을 잡고 일감 파일(uploads-job.json)의 change 를 차례로 attach.py 로 올린 뒤 장부(uploads.json)에
결과를 쓰고 일감 파일을 지운다. 다른 일꾼이 잠금을 잡고 있으면 아무것도 하지 않고 끝난다.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from changeboard import progress  # noqa: E402

if __name__ == "__main__":
    progress.upload_worker(sys.argv[1] if len(sys.argv) > 1 else None)
    sys.exit(0)
