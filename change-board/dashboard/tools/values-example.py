#!/usr/bin/env python3
"""(v1.32) 대시보드 시험 · 화면 사진용 「가치」 — 지어낸 점수(stdin JSON)를 수집기 values.py 의 장부 함수로 그대로 줄로 만든다.
시험(tools/values.test.mjs)이 수집기의 칸 모양을 직접 받아 본다(따로 흉내 낸 예시가 아님). 참여자 몫도 values.people_weights 가 정한다.
  stdin  {"changes": [스냅숏 change…], "stats": [사람 통계 항목…], "acts": [{"key", "at"(epoch 초), "ai": {scores, why, refs, rework} | "po": {scores, who} | "failed": 글 | "wait": true}…(시간순)]}
  stdout {"header": 「가치」 머리글, "rows": 2행부터, "values": 스냅숏 values}
상태 파일 · 시트는 읽지도 쓰지도 않는다."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "collector"))

from changeboard import values as V  # noqa: E402

d = json.load(sys.stdin)
tri = lambda s: dict(zip(V.KEYS, s))  # noqa: E731
data = {"values": {}}
for a in d["acts"]:
    if a.get("ai"):
        refs = [{"key": r[0], "scores": tri(r[1]), "side": V.PO if r[2] == "PO" else V.AI, "why": r[3]} for r in a["ai"].get("refs") or []]
        V.set_ai(data, a["key"], tri(a["ai"]["scores"]), dict(zip(V.KEYS, a["ai"]["why"])), refs, a["at"], rework=dict({"is": False, "why": "", "new": None, "newWhy": "", "urgent": ""}, **a["ai"].get("rework") or {}))
    elif a.get("po"):
        V.set_po(data, a["key"], tri(a["po"]["scores"]), a["po"]["who"], a["at"])
    elif a.get("failed"):
        for _ in range(V.TRIES):
            V.set_failed(data, a["key"], a["failed"], a["at"])
    else:
        data["values"].setdefault(a["key"], {})
V.step(data, [], d["stats"])
V.settle(data, d["acts"][-1]["at"])
rows = V.rows(data)
json.dump({"header": V.HEADER, "rows": rows, "values": V.public(rows)}, sys.stdout, ensure_ascii=False)
