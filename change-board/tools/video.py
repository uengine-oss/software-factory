#!/usr/bin/env python3
"""change 보드 v1.10 — 영상 만들기 진행 줄(record.md 「## 영상 요청」).

  video.py start <record.md> [메모]     - 영상 · <시각> · 만드는 중 · <메모>   (에이전트를 띄울 때)
  video.py fail  <record.md> <까닭>     - 영상 · <시각> · 못 만듦 · <까닭>     (못 만들었을 때 — 대시보드에서 다시 요청 가능)
  video.py state <record.md>            지금 상태(JSON)

다 되면 따로 쓰지 않는다: 작업자가 「## 영상」 절에 유튜브 링크를 쓰면 수집기가 「있음 · N편」으로 바꾼다.
커밋하지 않는다(수집기의 요청 줄과 같이 작업 트리에만 — 작업자가 영상 커밋 때 함께 커밋).
"""
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "collector"))
from changeboard import textutil  # noqa: E402

KST = datetime.timezone(datetime.timedelta(hours=9))


def main(argv):
    if len(argv) < 2 or argv[0] not in ("start", "fail", "state"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    cmd, path = argv[0], argv[1]
    if not os.path.isfile(path) or not path.endswith("record.md"):
        print("record.md 경로가 아님: %s" % path, file=sys.stderr)
        return 2
    with open(path, encoding="utf-8") as f:
        body = f.read()
    if cmd == "state":
        print(json.dumps({"request": textutil.parse_video_request(body), "videos": textutil.find_videos(body)}, ensure_ascii=False))
        return 0
    note = " ".join(argv[2:]).strip()
    if cmd == "fail" and not note:
        print("못 만든 까닭을 적어 주세요", file=sys.stderr)
        return 2
    line = textutil.video_state_line(datetime.datetime.now(KST).isoformat(), "만드는 중" if cmd == "start" else "못 만듦", note)
    with open(path, "w", encoding="utf-8") as f:
        f.write(textutil.add_to_section(body, textutil.VIDEO_REQ_HEAD, line))
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
