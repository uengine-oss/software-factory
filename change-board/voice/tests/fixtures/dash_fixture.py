"""대시보드 예시 자료로 임시 장부를 만든다 — 스냅숏 · 승인 요청 장부 · 질문 장부 · 문서. 진짜 장부는 건드리지 않는다.

대시보드 시험이 쓰는 예시(dashboard/tools/example.mjs)를 그대로 옮긴다: 승인 요청은 시트 줄 꼴이라 수집기 장부(asks.json) 꼴로 되돌린 뒤,
스냅숏에는 수집기의 queues.public 으로 다시 싣는다 — 운영과 같은 길.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _ledger_ask(r: dict) -> dict:
    from changeboard import questions, queues, roles

    back = lambda d, v: next((k for k, ko in d.items() if ko == v), v)  # noqa: E731
    d = json.loads(r.get("물음 자료") or "{}")
    a = {"id": r["번호"], "at": r["올린 때"], "from": r["올린 쪽"], "change": r["change"], "kind": back(queues.ASK_KIND_KO, r["종류"]), "title": r["제목"],
         "body": r["내용"], "role": back(roles.ROLE_KO, r.get("답할 역할") or "PO") or "po", "answer": r["답"], "answeredAt": r["답한 때"] or None,
         "answeredBy": r["답한 사람"], "answerText": r["답 글"], "handled": r["처리"], "result": r["처리 결과"], "handledAt": r["처리한 때"] or None}
    if d:
        a.update({"origin": "question", "postedAt": r["올린 때"], "offeredAt": r["올린 때"], "choices": d.get("choices") or [], "reversible": not d.get("hard"),
                  "touches": [k for k, ko in questions.TOUCHES.items() if ko in (d.get("touches") or [])]})
        a.update({k: d[k] for k in ("effect", "doc", "picks", "wait", "changed") if d.get(k)})
        if d.get("auto"):
            a.update({"via": "auto", "waitedMin": d["auto"]["waitedMin"]})
    return a


def _ledger_qa(r: dict) -> dict:
    return {"id": r["번호"], "at": r["받은 때"], "source": r["받은 곳"], "class": r["분류"], "text": r["요청"], "interpret": r["해석"], "status": r["상태"],
            "answer": r["답"], "answeredAt": r["답한 때"] or None, "follow": r["이어진 번호"], "ackAt": r["확인한 때"] or None,
            "change": r.get("change") or "", "ask": r.get("승인 요청") or ""}


def write_dash_state(state: Path, root: Path, now_ms: int | None = None) -> tuple[Path, dict]:
    """장부 폴더 state 를 만들고 (repos.json 경로, 스냅숏)을 돌려준다. root = 지어낸 저장소를 둘 임시 폴더."""
    import voicefront.collector_path  # noqa: F401
    from changeboard import queues

    now_ms = now_ms or int(time.time() * 1000)
    ex = json.loads(subprocess.run(["node", str(HERE / "dash_example.mjs"), str(now_ms)], check=True, capture_output=True, text=True).stdout)
    snap = ex["snapshot"]
    asks = {"version": 1, "items": {r["번호"]: _ledger_ask(r) for r in snap["asks"]}}
    qa = {"version": 1, "items": {r["번호"]: _ledger_qa(r) for r in snap["qa"]}}
    snap["asks"], snap["qa"] = queues.public(queues.ASKS, asks), queues.public(queues.QA, qa)
    state.mkdir(parents=True, exist_ok=True)
    put = lambda name, d: (state / name).write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")  # noqa: E731
    put("snapshot.json", snap), put("asks.json", asks), put("qa.json", qa), put("events.json", {"version": 1, "processed": {}})
    repos = []
    for short in sorted({c["key"].split("/")[0] for c in snap["changes"]}):
        repos.append({"short": short, "repo": None, "paths": [str(root / short)]})
        (root / short / "openspec" / "changes").mkdir(parents=True, exist_ok=True)
    for key, docs in ex["docs"].items():
        short, name = key.split("/", 1)
        base = root / short / "openspec" / "changes" / name
        for d in docs:
            kind, _, sub = d["doc"].partition(":")
            p = base / ("specs/%s/spec.md" % sub if kind == "spec" else "research/%s" % sub if kind == "research" else kind + ".md")
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(d["body"], encoding="utf-8")
    path = root / "repos.json"
    path.write_text(json.dumps({"repos": repos}, ensure_ascii=False), encoding="utf-8")
    return path, snap


COLLECT = """
import json, sys
sys.path.insert(0, sys.argv[1])
from changeboard import config, events, localevents, queues
snap_p = config.SNAPSHOT_FILE
snap = json.load(open(snap_p))
lines = [e for e in localevents.read() if e["kind"] == "answer"]
proc = events.Processor([], snap["changes"], log=lambda m: None)
proc.run([], local=lines)
proc.save()
snap["asks"] = queues.public(queues.ASKS, json.load(open(sys.argv[2] + "/asks.json")))
json.dump(snap, open(snap_p, "w"), ensure_ascii=False)
done = json.load(open(config.events_file()))["processed"]
print(json.dumps([done.get(localevents.fp_of(e), {}).get("result") for e in lines], ensure_ascii=False))
"""


def collect(state: Path) -> list:
    """수집기 한 회차 가운데 물음 답만 — 진짜 처리기(events.Processor)로 처리하고 승인 요청을 스냅숏에 다시 싣는다. 답마다의 결과를 돌려준다."""
    env = {**os.environ, "CHANGEBOARD_STATE_DIR": str(state)}
    r = subprocess.run([sys.executable, "-c", COLLECT, str(HERE.parents[2] / "collector"), str(state)], check=True, env=env, capture_output=True, text=True)
    return json.loads(r.stdout)
