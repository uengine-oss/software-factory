#!/usr/bin/env python3
"""(v1.21) 대시보드 시험 · 화면 사진용 「처리 현황」 — 지어낸 장부(stdin JSON)를 수집기 throughput.py 로 그대로 센다.
시험(tools/test.mjs)이 수집기의 스냅숏 모양 · 시트 줄 모양을 직접 받아 화면이 같은 숫자를 내는지 본다(따로 흉내 낸 예시가 아님).
  stdin  {"entries": [ledger 항목…], "hist": stages.json 꼴, "qa": qa.json 꼴, "evs": [받은 사건 처리 기록…], "now": epoch 초}
  stdout {"throughput": 스냅숏 throughput, "header": 「처리 현황」 머리글, "rows": 「처리 현황」 2행부터}
상태 파일 · 시트는 읽지도 쓰지도 않는다."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "collector"))

from changeboard import throughput as TP  # noqa: E402

d = json.load(sys.stdin)
tp = TP.build(d["entries"], d.get("hist") or {}, d.get("qa") or {}, d.get("evs") or [], d["now"])
json.dump({"throughput": tp, "header": TP.HEADER, "rows": TP.rows(tp)}, sys.stdout, ensure_ascii=False)
