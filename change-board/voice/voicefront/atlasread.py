"""아키텍처 자료 읽기 도구(등급 0) — 대시보드 「아키텍처」가 쓰는 것과 같은 자료(collector/atlas.py 가 만든 core · erd · notes · specs)를 말로 답하게 돌려준다.

2026-12-27 오전: 테이블 목록과 설명이 이미 아키텍처 화면에 있는데 AI CTO 는 읽는 도구가 없어 「모른다」고 했다. 자료를 새로 만들지 않고 있는 것을 읽는다.
- 비공개 코드의 이름 · 설명이라 이 맥 화면의 접속에서만(tools.FactoryTools.local). 가림(mask)을 거친다.
- 설명의 출처를 가른다 — SQL · README · 코드에 적힌 글(written)과 AI 가 코드를 읽고 쓴 글(ai). 고르는 차례는 dashboard/atlas.js 의 tableSays · dirSays 와 같다.
- query 는 글자 대조뿐이다. 뜻으로 찾는 일은 이름 목록을 받은 엔진이 한다.
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from .board import mask

LOCAL_ONLY_SAY = "아키텍처 자료는 이 맥 화면에서만 볼 수 있어요."
TEXT_LIMIT = 6000  # 엔진에 주는 글
MAX_ITEMS = 40
WHATS = ("tables", "components", "specs")
KO = {"tables": "테이블", "components": "구성 요소", "specs": "스펙"}
AI_NOTE = "AI 가 코드와 스펙을 읽고 쓴 설명"

SPECS: dict[str, dict[str, Any]] = {
    "architecture": {
        "description": "저장소의 아키텍처 자료 읽기 — what=tables(테이블 목록 · 설명 · 열 · 참조) · components(구성 요소와 역할) · specs(스펙 목록 · 요지). 「어떤 테이블들이 있어?」 「○○ 테이블은 뭐 하는 거야?」 「이 저장소는 무엇으로 이루어졌어?」에 모른다고 하기 전에 쓴다. query 없이 부르면 이름 목록, query(낱말)로 부르면 설명까지, name(정확한 이름)으로 부르면 하나를 자세히. 낱말로 못 찾으면 이름 목록을 받아 네가 뜻으로 고른다. 설명마다 source 가 written(코드 · SQL · README 에 적힌 글)인지 ai(AI 가 코드를 읽고 쓴 글)인지 있다 — ai 면 그렇다고 짧게 밝힌다. 목록은 화면에 뜨니 말로는 두세 문장만. 부르기 전후에 앞말을 하지 않는다.",
        "properties": {
            "repo": {"type": "string", "description": "저장소 약칭(예: notes · board · shop · web). 모르면 비운다 — 고를 수 있는 것을 돌려준다"},
            "what": {"type": "string", "enum": list(WHATS), "description": "tables · components · specs"},
            "query": {"type": "string", "description": "(선택) 찾을 낱말"},
            "name": {"type": "string", "description": "(선택) 자세히 볼 테이블 · 구성 요소 · 스펙의 이름"},
        },
        "required": ["what"],
    },
}
NAMES = tuple(SPECS)


def root() -> Path:
    from .dash import atlas_out

    return atlas_out()


def load(repo: str, name: str) -> Any:
    """자료 하나 — 실제로 있는 이름만 연다(목록과 견줌). 없으면 None. dash.py 의 /api/dash/atlas 도 이것으로 읽는다."""
    base = root()
    try:
        if not base.is_dir() or repo.startswith(".") or repo not in os.listdir(base) or name + ".json" not in os.listdir(base / repo):
            return None
        return json.loads((base / repo / (name + ".json")).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def known(repo: str) -> bool:
    return repo in repos()


def repos() -> list[str]:
    try:
        return sorted(p.name for p in root().iterdir() if p.is_dir() and not p.name.startswith("."))
    except OSError:
        return []


def _written(text: Any, where: str) -> dict | None:
    return {"text": str(text), "source": "written", "where": where} if text else None


def _ai(n: Any) -> dict | None:
    return {"text": str(n["d"]), "source": "ai", "where": AI_NOTE} if isinstance(n, dict) and n.get("d") else None


FROM_KO = {"comment": "SQL 설명", "note": "SQL 주석", "file": "SQL 파일 머리글"}


def _tables(repo: str) -> list[dict]:
    erd, notes = load(repo, "erd") or {}, load(repo, "notes") or {}
    out = []
    for i, st in enumerate(erd.get("sets") or []):
        for t in st.get("tables") or []:
            n = (notes.get("t") or {}).get(f"{i}:{t['id']}") or {}
            w = _written(t.get("desc"), FROM_KO.get(t.get("from") or "", "SQL 설명"))
            says = (w if t.get("from") != "file" else None) or _ai(n) or w
            out.append({"id": t["id"], "name": t["id"].removeprefix("public."), "says": says, "at": f"{t.get('file')}:{t.get('line')}", "raw": t, "cols": n.get("c") or {}, "set": st.get("dir")})
    return out


def _components(repo: str) -> list[dict]:
    core, notes = load(repo, "core") or {}, load(repo, "notes") or {}
    about, d = core.get("about") or {}, notes.get("d") or {}
    out = []
    for m in core.get("modules") or []:
        p = m["path"]
        says = (None if m.get("direct") else _written(about.get(p), "README")) or _ai(d.get(p + ("/*" if m.get("direct") else "")))
        out.append({"id": p, "name": p, "says": says, "at": f"파일 {m.get('n')}개", "raw": m})
    return out


def _specs(repo: str) -> list[dict]:
    return [{"id": s["id"], "name": s["id"], "says": _written(" — ".join(x for x in (s.get("t"), s.get("d")) if x), "스펙 문서"), "at": s.get("p"), "raw": s}
            for s in (load(repo, "specs") or {}).get("specs") or []]


READERS = {"tables": _tables, "components": _components, "specs": _specs}


def _row(it: dict, full: bool = True) -> dict:
    s = it["says"]
    return {"name": it["name"], **({"says": s["text"][:300], "source": s["source"]} if s else {"says": "", "source": "none"}), **({"at": it["at"]} if full else {})}


def _detail(it: dict, what: str, repo: str) -> tuple[dict, str]:
    s = it["says"]
    out = {"name": it["name"], "at": it["at"], "says": s["text"] if s else "", "source": s["source"] if s else "none"}
    md = [f"### {it['name']}", "", (s["text"] + f" _({s['where']})_") if s else "적힌 설명이 없어요.", "", f"`{it['at']}`"]
    if what == "tables":
        t = it["raw"]
        cols, rows = [], ["", "| 열 | 형 | 설명 | 출처 |", "|---|---|---|---|"]
        for c in t.get("cols") or []:
            cs = _written(c.get("desc"), "SQL") or _ai(it["cols"].get(c["name"]))
            cols.append({"name": c["name"], "type": c.get("type"), **({"says": cs["text"][:120], "source": cs["source"]} if cs else {})})
            rows.append(f"| `{c['name']}` | {c.get('type') or ''} | {(cs['text'] if cs else '').replace('|', '/')} | {'' if not cs else 'AI' if cs['source'] == 'ai' else '적힌 글'} |")
        out.update(columns=cols, primary_key=t.get("pk"), references=t.get("fks"))
        core = load(repo, "core") or {}
        files = core.get("files") or []
        used = sorted({files[i][0] for tid, i, *_ in core.get("tableUse") or [] if tid == it["id"] and i < len(files)})
        out["used_in"] = used[:12]
        md += rows + (["", "쓰는 곳: " + " · ".join(f"`{u}`" for u in used[:12])] if used else [])
    elif what == "specs":
        body = (load(repo, str(it["raw"].get("f") or "")) or {}).get("body") or ""
        out["text"] = body[:TEXT_LIMIT]
        md += ["", body[:30_000]]
    else:
        core = load(repo, "core") or {}
        files = [f[0] for f in core.get("files") or [] if f[0].startswith(it["id"] + "/")]
        out["files"] = files[:30]
        md += ["", *(f"- `{f}`" for f in files[:60])]
    return out, "\n".join(md)


def call(args: dict) -> dict:
    have = repos()
    repo, what = str(args.get("repo") or "").strip().lower(), str(args.get("what") or "").strip()
    if what not in READERS:
        return {"ok": False, "summary": f"what 은 {' · '.join(WHATS)} 가운데 하나예요."}
    if not have:
        return {"ok": False, "summary": "아키텍처 자료가 아직 만들어지지 않았어요."}
    if repo not in have:
        return {"ok": False, "repos": have, "summary": f"어느 저장소인지 골라 주세요 — {' · '.join(have)}."}
    items = READERS[what](repo)
    core_path = root() / repo / "core.json"
    try:
        built = datetime.fromtimestamp(core_path.stat().st_mtime).strftime("%m-%d %H:%M")
    except OSError:
        built = ""
    head = f"아키텍처 · {repo} · {KO[what]}"
    basis = {"repo": repo, "what": what, "built_at": built, "commit": str((load(repo, "core") or {}).get("commit") or "")[:10]}
    if not items:
        return {"ok": False, **basis, "summary": f"{repo} 에는 {KO[what]} 자료가 없어요."}
    name, query = str(args.get("name") or "").strip().lower(), str(args.get("query") or "").strip().lower()
    note = "source 가 ai 인 설명은 AI 가 코드를 읽고 쓴 것이라고 짧게 밝힌다. 목록 · 표는 화면에 떴으니 말로는 핵심만 두세 문장."
    if name:
        hits = [it for it in items if name in (it["id"].lower(), it["name"].lower())] or [it for it in items if name in it["id"].lower()]
        if len(hits) == 1:
            d, md = _detail(hits[0], what, repo)
            return mask({"ok": True, **basis, "item": d, "summary": f"{d['name']} — {d['says'] or '적힌 설명이 없어요'}", "note": note,
                         "source_label": f"{head} · {d['name']}({built} 판" + (" · AI 가 쓴 설명 포함" if d["source"] == "ai" or any(c.get("source") == "ai" for c in d.get("columns") or []) else "") + ")",
                         "screen": {"title": f"{head} · {d['name']}", "md": md, "ref": {"view": "아키텍처", "repo": repo, "doc": KO[what], "section": d["name"]}}})
        query = query or name
    total = len(items)
    if query:
        words = query.split()
        scored = [(sum(w in f"{it['id']} {(it['says'] or {}).get('text', '')}".lower() for w in words), it) for it in items]
        best = max((n for n, _ in scored), default=0)
        items = [it for n, it in scored if n and n == best]
        if not items:
            return mask({"ok": False, **basis, "total": total, "names": [it["name"] for it in READERS[what](repo)][:300],
                         "summary": f"「{query[:40]}」이 글자로 들어간 {KO[what]}가 없어요.", "note": "names 에서 뜻이 맞는 것을 골라 name 으로 다시 부른다. 못 찾았다고 말하기 전에 해 본다."})
    out = {"ok": True, **basis, "total": total, "found": len(items), "summary": f"{repo} 의 {KO[what]} {total}개" + (f" 가운데 {len(items)}개를 찾았어요." if query else "예요."), "note": note}
    if query or total <= MAX_ITEMS:
        out["items"] = [_row(it) for it in items[:MAX_ITEMS]]
        while len(json.dumps(out["items"], ensure_ascii=False)) > TEXT_LIMIT and len(out["items"]) > 1:
            out["items"].pop()
    else:
        out["names"] = [it["name"] for it in items]
        out["note"] += " 설명은 query 나 name 으로 다시 부르면 나온다."
    rows = [f"| `{it['name']}` | {((it['says'] or {}).get('text') or '').replace('|', '/')[:200]} | {'' if not it['says'] else 'AI' if it['says']['source'] == 'ai' else '적힌 글'} |" for it in items[:300]]
    ai = any((it["says"] or {}).get("source") == "ai" for it in items)
    out["source_label"] = f"{head}({built} 판" + (" · AI 가 쓴 설명 포함" if ai else "") + ")"
    out["screen"] = {"title": head + (f" · {query[:30]}" if query else ""), "md": "\n".join([f"### {out['summary']}", "", "| 이름 | 설명 | 출처 |", "|---|---|---|", *rows]),
                     "ref": {"view": "아키텍처", "repo": repo, "doc": KO[what], "section": query[:30]}}
    return mask(out)
