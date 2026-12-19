#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""녹화된 실행의 활동별 산출물과 도구 호출 이력을 DB 에서 그대로 뽑아 JSON 으로 남긴다.

SQL 은 원본 회사 업무 플랫폼의 todolist / events 테이블 기준 예시다.
<YOUR_PRODUCT> 의 실행 기록 테이블에 맞게 고쳐 쓴다.
DB 컨테이너 이름은 DEMO_DB_CONTAINER (기본 supabase-db).
"""
import json, subprocess, sys, os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
INST = (ROOT/"video"/"instance-id.txt").read_text().strip()

def psql(sql):
    return subprocess.run(["docker","exec",os.environ.get("DEMO_DB_CONTAINER","supabase-db"),"psql","-U","postgres","-d","postgres","-tAc",sql],
                          capture_output=True,text=True).stdout

acts = []
rows = psql(f"select activity_id||'\x1f'||status||'\x1f'||coalesce(output::text,'{{}}') "
            f"from todolist where proc_inst_id='{INST}' order by start_date;")
order = []
outputs = {}
for line in rows.splitlines():
    if "\x1f" not in line: continue
    a,st,o = line.split("\x1f",2)
    order.append(a); 
    try: d=json.loads(o)
    except Exception: d={}
    for k,v in list(d.items()):
        if isinstance(v,dict): d=v; break
    outputs[a]={"status":st,"fields":d}

tools = {}
tr = psql("select json_agg(x)::text from (select td.activity_id AS a, coalesce(e.data->>'tool','?') AS t, "
          "count(*) AS c from events e join todolist td on td.id::text=e.todo_id "
          f"where e.proc_inst_id='{INST}' and e.event_type='tool_usage_started' "
          "group by 1,2 order by 1,3 desc) x;")
for r in (json.loads(tr.strip()) if tr.strip() and tr.strip()!='' else []) or []:
    tools.setdefault(r["a"], []).append({"tool": r["t"], "count": int(r["c"])})

timing = {}
tm = psql("select json_agg(x)::text from (select td.activity_id AS a, "
          "extract(epoch from (max(e.timestamp)-min(e.timestamp)))::int AS s "
          f"from events e join todolist td on td.id::text=e.todo_id where e.proc_inst_id='{INST}' group by 1) x;")
for r in (json.loads(tm.strip()) if tm.strip() else []) or []:
    timing[r["a"]] = int(r["s"])

total_calls = sum(t["count"] for v in tools.values() for t in v if t["tool"].startswith("ontology"))
errs = psql(f"select count(*) from events where proc_inst_id='{INST}' and event_type='tool_usage_finished' "
            f"and data->>'tool' like 'ontology%' and data::text ilike '%\"error\"%';").strip()

doc = {"instance_id": INST, "activities": order, "outputs": outputs, "tools": tools,
       "timing_sec": timing, "ontology_tool_calls": total_calls, "tool_errors": int(errs or 0)}
(ROOT/"runs"/"process-run.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"instance {INST}")
print(f"활동 {len(order)} · 온톨로지 도구 호출 {total_calls} · 오류 {errs}")
for a in order:
    print(f"  {a:28s} {outputs[a]['status']:12s} {timing.get(a,0):4d}s  "
          f"{sum(t['count'] for t in tools.get(a,[]) if t['tool'].startswith('ontology')):3d} calls")
