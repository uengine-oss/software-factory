"""이 컴퓨터의 대시보드(collector/dashboard.py)가 읽는 자료 — 구글을 연결하지 않아도 같은 화면을 보고 누를 수 있게.

- 스냅숏(snapshot.json)은 수집기가 쓴 그대로. 자세히 보기의 문서 본문은 시트 「문서」 탭과 같은 줄을 `<상태 폴더>/docs/` 에 change 마다 한 파일로 둔다.
- 보낸 것은 localevents(로컬 사건 길) 하나로만 들어간다. 여기서는 그 줄과 처리 결과를 시트 「받은 사건」과 같은 7칸으로 돌려준다.
"""
import hashlib
import json
import os

from . import config, events, localevents
from .sheet import load_json, save_json


def google_linked():
    """구글 토큰이 있나(값은 보지 않는다)."""
    return any(os.path.isfile(os.path.join(d, "token.json")) for d in (config.CONFIG_DIR, config.SOURCE_CRED_DIR))


def docs_dir():
    return os.path.join(config.STATE_DIR, "docs")


def _file(key):
    return os.path.join(docs_dir(), hashlib.sha256(key.encode("utf-8")).hexdigest()[:20] + ".json")


def save_docs(docs_by_key):
    """바뀐 change 만 쓰고, 보드에서 빠진 change 의 파일은 지운다. → 쓴 수."""
    os.makedirs(docs_dir(), mode=0o700, exist_ok=True)
    keep, n = set(), 0
    for key, rows in docs_by_key.items():
        p, new = _file(key), {"key": key, "rows": [list(r[1:3]) for r in rows]}
        keep.add(os.path.basename(p))
        if load_json(p, None) != new:
            save_json(p, new)
            n += 1
    for f in os.listdir(docs_dir()):
        if f.endswith(".json") and f not in keep:
            os.unlink(os.path.join(docs_dir(), f))
    return n


def docs(key):
    """[{"doc", "body"}] — 시트 「문서」와 같은 줄."""
    d = load_json(_file(key), {})
    return [{"doc": x[0], "body": x[1]} for x in d.get("rows") or []] if isinstance(d, dict) and d.get("key") == key else []


def event_rows(now=None):
    """이 컴퓨터에서 보낸 줄 — 시트 「받은 사건」과 같은 7칸(아직 처리하지 않았으면 뒤 두 칸이 비어 있다)."""
    done = (load_json(config.events_file(), {}) or {}).get("processed") or {}
    linked = (load_json(config.requests_file(), {}) or {}).get("requests") or {}
    out = []
    for e in localevents.read(now):
        fp = localevents.fp_of(e)
        rec = done.get(fp)
        row = localevents.row_of(e)
        if rec:
            row[5] = str(rec.get("at") or "")
            row[6] = str((events.linked_result(rec, linked.get(fp)) if rec.get("kind") in events.LINKABLE else rec.get("result")) or "")
        out.append(row)
    return out


def view():
    """화면 한 번 읽기에 필요한 것. 스냅숏이 없으면(수집기가 아직 돌지 않음) snapshot 이 None."""
    who = localevents.LOCAL_WHO
    from .roles import LocalGate
    me = LocalGate(who).people[who]
    try:
        repos = [{"short": r["short"], "repo": r["repo"] or ""} for r in config.load_repos()]
    except (OSError, ValueError, KeyError):
        repos = []
    return {"snapshot": load_json(config.SNAPSHOT_FILE, None), "events": event_rows(), "repos": repos, "kinds": list(localevents.LOCAL_KINDS),
            "me": {"email": who, "name": me["name"]}, "roles": {who: me}, "sheet": bool(load_json(config.SHEET_FILE, None))}


def atlas_doc(repo, name):
    """아키텍처 자료 하나 — 등록한 저장소와 실제로 있는 파일 이름만."""
    root = os.path.join(os.environ.get("CHANGEBOARD_ATLAS_HOME") or os.path.join(config.STATE_DIR, "atlas"), "out")
    d = os.path.join(root, repo)
    if repo not in (os.listdir(root) if os.path.isdir(root) else []) or name + ".json" not in (os.listdir(d) if os.path.isdir(d) else []):
        return None
    return load_json(os.path.join(d, name + ".json"), None)
