"""AI CTO 의 코드 · 스펙 그래프 도구(등급 0 읽기) — `tools/code-graph` 의 명령줄을 부른다.

code_graph_find · code_graph_query · code_graph_gaps. 코드 · 스펙 · 그래프를 바꾸지 않고, 가려진(비밀값 · 메일 · 전화) 결과만 돌려주며,
찾지 못하면 지어내지 않고 「그래프에서 찾지 못했어요」라고 한다. 판정 모델은 환경 변수 `PRO_LLM_*`(회사 게이트웨이 기본 모델)가 있으면
쓰고(.env 를 읽지 않는다), 없으면 후보 카드를 그대로 돌려줘 AI CTO 가 직접 고른다. 표준 라이브러리만 쓴다.
"""
from __future__ import annotations

import asyncio
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

TOOL_DIR = Path(__file__).resolve().parents[2] / "tools" / "code-graph"
LAUNCHER = Path(os.environ.get("CODE_GRAPH_BIN") or TOOL_DIR / "bin" / "code-graph")
TIMEOUT_SECS = int(os.environ.get("CODE_GRAPH_TIMEOUT_S") or 90)  # 처음 부르면 상주 프로세스가 그래프를 읽느라 길다
REMOTE_OFF_SAY = "외부 접속에서는 코드 그래프를 꺼 두었어요. 이 맥에서 물어봐 주세요."
NOT_FOUND_SAY = "그래프에서 찾지 못했어요."

SPECS: dict[str, dict[str, Any]] = {
    "code_graph_find": {
        "description": "코드 · 스펙 지식 그래프에서 노드 찾기 — 「이 기능 코드가 어디 있어?」 「○○ 하는 스펙이 뭐야?」 「알림이 두 번 가던 그 문제」처럼 코드 · 구조 · 어느 스펙이 다루나를 물으면 장부 도구보다 먼저 쓴다. 이름 · 붙여 넣은 코드 줄 · 정황 말을 모두 받는다. 결과의 candidates(종류 · 저장소 · 파일:줄 · 이어진 스펙/change/시험/테이블과 근거 · 신뢰도)로 답하고, 파일:줄과 스펙 이름을 함께 말한다. 가장 맞는 것이 둘 이상이면 하나를 짐작하지 말고 되묻는다. 결과가 none 이면 지어내지 말고 「그래프에서 찾지 못했어요」라고 한다. 표 · 그림은 화면에 뜨니 말로는 두세 문장.",
        "properties": {
            "query": {"type": "string", "description": "사람이 한 말 그대로(이름 · 코드 조각 · 정황)"},
            "context": {"type": "string", "description": "(선택) 사람이 지금 고른 change(저장소/이름) 또는 저장소 약칭 — 같은 이름이 여럿일 때 가르는 데 쓴다"},
        },
        "required": ["query"],
    },
    "code_graph_query": {
        "description": "그래프의 노드 하나를 중심으로 관계 묻기 — 의존(deps · callers) · 이 코드의 스펙(specs) · 이 요구를 구현한 코드와 시험(code) · 테이블을 쓰는 곳(users · tables · fk) · 다른 프로젝트와의 연결(cross). node 는 code_graph_find 가 준 id 나 파일 · 함수 · 테이블 · change 이름. 여러 곳에 있다고 나오면 후보를 보고 사람에게 고르게 한다. 근거 · 신뢰도와 함께 답한다.",
        "properties": {
            "node": {"type": "string", "description": "노드 id · 이름 · 파일:줄"},
            "rel": {"type": "string", "description": "(선택) specs · code · deps · callers · tables · users · fk · cross 중 쉼표로(비우면 종류별 기본)"},
            "repo": {"type": "string", "description": "(선택) 저장소 약칭"},
        },
        "required": ["node"],
    },
    "code_graph_gaps": {
        "description": "코드 ↔ 스펙 ↔ 시험 갭 후보 — 「코드 근거를 찾지 못한 요구」 · 「시험 근거를 찾지 못한 요구」 · 「스펙 근거를 찾지 못한 코드 파일」의 수와 앞 목록. 빠졌다고 단정하지 말고 「근거를 찾지 못했다」고 말한다.",
        "properties": {
            "repo": {"type": "string", "description": "(선택) 저장소 약칭"},
            "capability": {"type": "string", "description": "(선택) 스펙(capability) 이름"},
        },
        "required": [],
    },
}
NAMES = tuple(SPECS)

def _render():
    p = TOOL_DIR / "code_graph" / "render.py"
    spec = importlib.util.spec_from_file_location("code_graph_render", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def _run(argv: list[str]) -> tuple[int, dict | None, str]:
    env = dict(os.environ)
    try:
        r = subprocess.run([sys.executable, str(LAUNCHER), *argv], capture_output=True, text=True, timeout=TIMEOUT_SECS, env=env)
    except subprocess.TimeoutExpired:
        return 124, None, "그래프를 읽는 중이에요. 잠시 뒤 다시 물어 주세요."
    except OSError as e:
        return 127, None, f"code-graph 를 실행하지 못했어요: {e}"
    try:
        return r.returncode, json.loads(r.stdout), r.stderr[-300:]
    except ValueError:
        return r.returncode, None, (r.stderr or r.stdout)[-300:]

def _compact(c: dict) -> dict:
    return {"rank": c.get("rank"), "kind": c.get("kind_ko") or c.get("kind"), "repo": c.get("repo"), "name": c.get("name"), "where": c.get("where"),
            "links": [{"kind": l.get("kind"), "name": l.get("name"), "rel": l.get("rel"), "confidence": l.get("confidence"), "evidence": l.get("evidence")}
                      for l in (c.get("links") or [])[:3]]}

def _shape(name: str, code: int, o: dict | None, err: str) -> dict:
    if o is None:
        return {"ok": False, "summary": err or "그래프를 쓸 수 없어요", "say": err or "그래프를 쓸 수 없어요"}
    if o.get("ok") is False and o.get("error") != "ambiguous":
        say = o.get("say") or o.get("message") or NOT_FOUND_SAY
        return {"ok": False, "error": o.get("error"), "summary": say, "say": say}
    R = _render()
    kind = {"code_graph_find": "find", "code_graph_query": "query", "code_graph_gaps": "gaps"}[name]
    o["_kind"] = kind
    md = R.to_md(o)
    o.pop("_kind", None)
    out: dict[str, Any] = {"ok": True, "snapshot": o.get("snapshot"),
                           "screen": {"title": {"find": "코드 · 스펙 그래프에서 찾기", "query": "코드 · 스펙 그래프 관계", "gaps": "코드 ↔ 스펙 ↔ 시험 갭(후보)"}[kind], "md": md}}
    if kind == "find":
        out["verdict"] = o.get("verdict")
        out["candidates"] = [_compact(c) for c in (o.get("candidates") or [])[:6]]
        d = o.get("decision")
        if d:
            out["decision"] = {k: d.get(k) for k in ("decision", "confidence", "question", "why") if d.get(k) is not None}
            if d.get("pick"):
                out["decision"]["pick"] = _compact(d["pick"])
            if d.get("options"):
                out["decision"]["options"] = [{"kind": x.get("kind"), "name": x.get("name"), "repo": x.get("repo")} for x in d["options"]]
        out["summary"] = o.get("say") or NOT_FOUND_SAY
        out["note"] = ("화면에 후보 표와 그림이 떴다. 말로는 가장 맞는 것의 파일:줄과 이어진 스펙을 두세 문장으로. 맞는 것이 없으면 「그래프에서 찾지 못했어요」."
                       if o.get("candidates") else "후보가 없다 — 지어내지 말고 「그래프에서 찾지 못했어요」라고 말한다.")
    elif kind == "query":
        if o.get("ok") is False:
            out.update(ok=True, ambiguous=[_compact({"name": c["name"], "kind": c["kind"], "repo": c["repo"], "where": c["where"]}) for c in o.get("candidates", [])])
            out["summary"] = "여러 곳에 있어요 — 어느 것인지 사람에게 되묻는다."
        else:
            out["summary"] = f"{o['node']['name']} 의 관계를 화면에 띄웠어요."
            out["rels"] = {k: ([{"kind": x.get("kind"), "name": x.get("name"), "where": x.get("where"), "confidence": x.get("confidence")} for x in v[:5]]
                               if isinstance(v, list) else v) for k, v in o.get("rels", {}).items()}
    else:
        out["summary"] = " / ".join(f"{rp}: {g.get('say') or g.get('error')}" for rp, g in o.get("gaps", {}).items())[:600]
        out["note"] = "갭은 후보다. 빠졌다고 단정하지 말고 근거를 찾지 못했다고 말한다."
    return out

async def call(name: str, args: dict, audit=None) -> dict:
    args = dict(args or {})
    if name == "code_graph_find":
        q = str(args.get("query") or "").strip()
        if not q:
            return {"ok": False, "summary": "찾을 말을 알려 주세요."}
        argv = ["find", q, "--diagram"]
        if args.get("context"):
            argv += ["--context", str(args["context"])]
        if os.environ.get("PRO_LLM_BASE_URL") and os.environ.get("PRO_LLM_API_KEY") and os.environ.get("PRO_LLM_MODEL"):
            argv += ["--judge", "llm"]
    elif name == "code_graph_query":
        node = str(args.get("node") or "").strip()
        if not node:
            return {"ok": False, "summary": "어느 노드인지 알려 주세요."}
        argv = ["query", node]
        if args.get("rel"):
            argv += ["--rel", str(args["rel"])]
        if args.get("repo"):
            argv += ["--repo", str(args["repo"])]
    else:
        argv = ["gaps"]
        if args.get("repo"):
            argv += ["--repo", str(args["repo"])]
        if args.get("capability"):
            argv += ["--cap", str(args["capability"])]
    code, o, err = await asyncio.to_thread(_run, argv)
    result = _shape(name, code, o, err)
    if audit:
        audit({"kind": "tool", "name": name, "args": {k: v for k, v in args.items() if k != "heard"}, "ok": result.get("ok")})
    return result
