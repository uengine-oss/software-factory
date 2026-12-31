"""아키텍처 지도 자료(atlas/build.mjs 가 만드는 꼴)의 작은 예시 — 지어낸 노트 앱. 단위 시험 · 화면 시험 · 시연이 함께 쓴다."""
import json
from pathlib import Path


def write_atlas(home: Path, repo: str = "notes") -> Path:
    d = Path(home) / "out" / repo
    d.mkdir(parents=True, exist_ok=True)

    def w(name, data):
        (d / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def t(name, line, desc="", cols=(), **kw):
        return {"id": f"public.{name}", "name": name, "file": "sql/schema.sql", "line": line, "desc": desc, **({"from": "comment"} if desc else {}),
                "cols": [dict(zip(("name", "type", "desc"), c)) for c in cols], "pk": ["id"], "fks": [], **kw}

    w("core", {"commit": "abcdef1234567", "files": [["server/sync.js", 1, 2, "", 0]],
               "modules": [{"path": "server", "direct": False, "n": 3}, {"path": "src", "direct": False, "n": 9}],
               "about": {"server": "노트를 받아 저장하는 서버(README)"}, "tableUse": [["public.notes", 0, 3]]})
    w("erd", {"sets": [{"dir": "sql", "tables": [
        t("notes", 3, "노트 본문", [("id", "uuid"), ("title", "text", "제목"), ("deleted_at", "timestamptz", "지운 때")]),
        t("sync_queue", 21, "", [("id", "uuid"), ("note_id", "uuid"), ("body", "jsonb")]),
        t("share_links", 40)]}]})
    w("notes", {"t": {"0:public.sync_queue": {"d": "연결이 끊긴 동안 쓴 글을 순서대로 쌓아 둔다"}, "0:public.notes": {"d": "안 쓰임", "c": {"id": {"d": "노트 번호"}}}},
                "d": {"src": {"d": "노트 편집 화면"}}})
    w("specs", {"specs": [{"id": "sync", "p": "openspec/specs/sync/spec.md", "t": "동기화", "d": "끊긴 동안 쓴 글을 다시 보낸다", "f": "spec-1"}]})
    w("spec-1", {"path": "openspec/specs/sync/spec.md", "body": "# 동기화\n\n끊긴 동안 쓴 글은 다시 연결되면 보낸다."})
    return d
