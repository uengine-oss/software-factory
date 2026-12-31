#!/usr/bin/env python3
"""시험용 — 표준 입력 {key: [record.md 글, 보고서 이름들]} → {key: 수집기가 시트에 쓰는 「결과물」 칸}. 화면 시험이 수집기와 같은 값을 보게 한다."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "collector"))
from changeboard import results, textutil  # noqa: E402

out = {}
for key, (text, reports) in json.load(sys.stdin).items():
    docs = {"record.md": text, "research": {n: "보고서" for n in reports}}
    videos = textutil.find_videos(text, "")
    out[key] = {"cell": results.cell({"key": key, "videos": videos, "results": results.card(docs, videos)}), "videos": "\n".join((v["id"] + " " + v["label"]).strip() for v in videos if not v.get("old"))}
print(json.dumps(out, ensure_ascii=False))
