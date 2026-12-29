#!/usr/bin/env python3
"""(v1.43) 대시보드 시험 · 화면 시안용 「예상 시간」 · 「예상 식」 — 지어낸 지난 일을 수집기 effort.py 의 함수로 그대로 배우고 줄로 만든다(따로 흉내 낸 예시가 아님).
  stdin  {"now": 초, "stats": [사람 통계 항목…], "changes": {key: {facts, advice, pick, similar, actual, mock}}, "few": 참이면 지난 일을 넣지 않음}
  stdout {"effort": {"header", "rows", "list"}, "fit": {…}}
상태 파일 · 시트는 읽지도 쓰지도 않는다."""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "collector"))
from changeboard import effort as E, walls  # noqa: E402
from changeboard.core import iso  # noqa: E402

d = json.load(sys.stdin)
now, rnd = d["now"], random.Random(7)
data, wall = {"version": 1, "changes": {}}, walls.Walls([])
stats = {s["key"]: s for s in d["stats"]}
WORDS = ["표 정렬 기억하기", "알림 묶어 보기", "첨부 미리 보기 빠르게", "태그 색 고르기", "공유 글 만료", "빈 폴더 안내", "검색 결과 강조", "초대 메일 문구", "저장 충돌 알림", "달력 보기"]
for i in range(0 if d.get("few") else 90):
    size = rnd.choice([1, 2, 3, 3, 3, 4, 4, 5])
    f = dict({k: rnd.random() < p for k, p in (("ui", .7), ("browser", .7), ("app", .2), ("data", .35), ("outside", .4), ("unknown", .25), ("docs", .03))}, size=size, langs=[rnd.choice(["javascript", "python"])])
    m = math.exp(math.log(38) + .36 * (size - 2) + .28 * f["browser"] + .16 * f["outside"] + rnd.gauss(0, .42))
    end = now - (90 - i) * 8 * 3600
    data["changes"]["notes/past-%02d" % i] = {"title": "%s %d" % (WORDS[i % 10], i // 10 + 1), "stage": "종료", "type": rnd.choice(["기능 추가", "개선", "결함 수정"]), "facts": f,
                                              "actual": {"min": round(m, 1), "wait": round(rnd.random() * 200), "start": iso(end - m * 60), "end": iso(end), "model": "claude-opus-5-5", "effort": "high", "ok": True}}
for k, e in d["changes"].items():
    s = stats.get(k) or {}
    data["changes"][k] = dict({"title": s.get("title") or k, "stage": s.get("stage"), "type": s.get("type")}, **e)
E.refit(data, wall, now)
if data.get("formula"):
    data["trials"] = [{"n": 9, "old": .47, "new": .44, "at": iso(now - 86400 * 2), "kept": False}, {"n": 8, "old": .43, "new": .46, "at": iso(now - 86400), "kept": True}]
for k, e in d["changes"].items():
    if e.get("facts"):
        data["changes"][k]["estimate"] = E.estimate(data, k, wall, now)
        by = data["changes"]
        data["changes"][k]["similar"] = [dict(x, title=by[x["key"]]["title"], min=by[x["key"]]["actual"]["min"]) for x in e.get("similar") or [] if x["key"] in by]
rows, fit = E.rows(data), E.fit_rows(data)
json.dump({"effort": {"header": E.HEADER, "rows": rows, "list": E.public(rows, E.HEADER)}, "fit": {"header": E.FIT_HEADER, "rows": fit, "list": E.public(fit, E.FIT_HEADER)}}, sys.stdout, ensure_ascii=False)
