"""대시보드 화면 그대로(약속 v1.33 voice-front-dashboard-parity) — dashboard/ 의 화면 코드를 AI CTO 안에서 이 맥 자료로 연다.

AI CTO 는 보드 그리기를 따로 갖고 있어(옛 web/boardview.js) 대시보드에 생긴 것(영상 썸네일 · 진행 계획 · 기다림 · 물음 답 · 가치 통계 · 아키텍처)이
하나도 따라오지 않았다. 이제 두 번째 그리기를 두지 않는다: `/dash/` 가 dashboard/ 의 파일을 **그대로** 내주고, 데이터 출처 자리(<!--CB:SOURCE-->)에
dashboard/local.js 만 붙인다. 대시보드를 고치면 AI CTO 도 함께 바뀐다.

- 파일은 아래 이름만(FILES) — 경로를 받지 않는다. 시트 출처(sheets.js) · 서비스 워커는 내주지 않는다: 구글 로그인도, 구글로 나가는 것도 없다.
- 페이지 정책(CSP): 스크립트 · 접속은 이 앱뿐, 바깥에서 받는 것은 카드의 그림뿐(유튜브 썸네일 · 드라이브에 올려 둔 화면 사진 — 대시보드와 같은 주소, 이 앱의 주소는 보내지 않음)과
  TV 모드가 소리 없이 트는 유튜브 재생기 틀뿐(이 앱의 다른 화면이 이미 쓰는 youtube-nocookie. 다른 출처의 틀이라 이 페이지를 읽지 못한다). 이 앱만 끼울 수 있다(frame-ancestors 'self').
  접속 키는 이 페이지에 오지 않는다 — 읽기 · 보내기는 바깥 화면(web/dashframe.js)이 대신 부른다(local.js 의 __cbHost).
- 자료: 수집기 snapshot.json 그대로(시트와 같은 원천 — 비공개 저장소의 활동 가리기 · 메일 빼기는 수집기가 이미 한 것) + mask() 한 번 더.
  바뀐 칸만 보낸다(칸마다 지문 — 1분마다 2MB 를 다시 보내지 않게).
- 접속마다 다르게: 외부 접속에는 작업 트리 경로를 빼고, 이름 붙은 현장 키에는 통계 · 검수자 · 가치 · 조사 · 아키텍처를 뺀다.
  아키텍처 자료(비공개 코드의 이름 · 설명)는 이 맥 화면에서만(codegraph.py 와 같은 규칙).
- 보내기는 여기 없다 — POST /api/board/action(boardactions.py) 하나. 여기서는 그 접속이 보낼 수 있는 종류와 까닭만 알린다.
"""
from __future__ import annotations

import asyncio
import gzip
import hashlib
import json
import os
from pathlib import Path

from fastapi import Request
from fastapi.responses import JSONResponse, Response

from . import atlasread, collector_path  # noqa: F401
from .board import Board, mask
from .boardactions import HARD_REMOTE_WHY, KIND_KO, KINDS, REMOTE_OFF, REMOTE_OPENABLE, allowed_kinds, extra_of, find_exact, is_local, result_status
from .tunnel import person_of
from changeboard import config as cb_config, localevents, prompts  # noqa: E402

DASH_DIR = Path(__file__).resolve().parents[2] / "dashboard"
FILES = {"app.js": "text/javascript", "atlas.js": "text/javascript", "values.js": "text/javascript", "constitution.js": "text/javascript", "impact.js": "text/javascript", "prompts.js": "text/javascript", "specs.js": "text/javascript", "local.js": "text/javascript",
         "atlas.css": "text/css", "values.css": "text/css", "constitution.css": "text/css", "impact.css": "text/css", "prompts.css": "text/css", "specs.css": "text/css"}
FILES.update({"effort.js": "text/javascript", "effort.css": "text/css"})  # (v1.43) 예상 시간
FILES.update({"pics.js": "text/javascript", "pics.css": "text/css"})  # 그림 크게 보기
FILES.update({"specgraph.js": "text/javascript", "specgraph.css": "text/css"})  # (v1.45) 스펙의 관계 그림 — 열 때만 받음
FILES.update({"journal.js": "text/javascript", "journal.css": "text/css", "tv.js": "text/javascript", "tv.css": "text/css"})  # 저널 · TV 모드
FILES.update({"talk.js": "text/javascript", "talk.css": "text/css"})  # 저널의 반응 · 의견(여기서는 보기만)
SOURCE_SLOT = "<!--CB:SOURCE-->"
CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https://i.ytimg.com https://drive.google.com https://*.googleusercontent.com; "
       "font-src 'self' data:; connect-src 'self'; frame-src https://www.youtube-nocookie.com; base-uri 'none'; form-action 'none'; frame-ancestors 'self'")
HEADERS = {"Content-Security-Policy": CSP, "Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff", "Cache-Control": "no-cache"}
PERSON_OFF = ("stats", "reviewers", "values", "scout", "atlas", "constitutions")  # 현장 키(CS · 영업)에 주지 않는 칸
PERSON_OFF += ("effort", "effortFit", "talk")
SKIP = ("links", "releases")  # 화면이 쓰지 않는 칸
ME = {"email": localevents.LOCAL_WHO, "name": "PO · AI CTO 화면"}
READ_ONLY = "이 접속은 보기만 할 수 있어요"
NOT_HERE = "이 일은 대시보드에서 해 주세요 — AI CTO 화면에서는 " + " · ".join(KIND_KO[k] for k in KINDS) + "만 보낼 수 있어요."


def atlas_out() -> Path:
    """아키텍처 자료 폴더 — collector/atlas.py 의 CACHE/out 과 같은 자리."""
    return Path(os.environ.get("CHANGEBOARD_ATLAS_HOME") or os.path.join(cb_config.HOME, ".cache", "change-board", "atlas")) / "out"


def view_of(snap: dict, local: bool, person: bool) -> dict:
    """이 접속에 보일 스냅숏 칸. 화면의 셈이 대시보드와 같도록 값은 고치지 않는다(빼기만)."""
    out = {k: v for k, v in snap.items() if k not in SKIP}
    if person:
        for k in PERSON_OFF:
            if k in out:
                out[k] = []
    if not local:
        out["changes"] = [{**c, "where": {k: v for k, v in (c.get("where") or {}).items() if k != "worktree"}} for c in out.get("changes") or [] if isinstance(c, dict)]
        out.pop("host", None)
        if out.get("atlas"):
            out["atlas"] = []
    return out


def event_rows(state_dir: Path) -> list[list]:
    """이 맥에서 보낸 사건 — 시트 「받은 사건」과 같은 7칸(처리 시각 · 결과는 수집기 events.json 에서)."""
    try:
        with (state_dir / "events.json").open(encoding="utf-8") as f:
            done = (json.load(f) or {}).get("processed") or {}
    except (OSError, ValueError):
        done = {}
    rows = []
    for e in localevents.read(state_dir=str(state_dir)):
        rec = done.get(localevents.fp_of(e)) or {}
        res = str(rec.get("result") or "")
        rows.append(localevents.row_of(e)[:5] + [str(rec.get("at") or "") if rec and result_status(res, True) != "progress" else "", res])
    return rows


def kinds_of(local: bool, extra: list[str]) -> tuple[list[str], dict[str, str]]:
    """(보낼 수 있는 종류, 막힌 종류의 까닭) — boardactions.allowed_kinds 그대로."""
    ok = allowed_kinds(local, extra)
    why = {"*": READ_ONLY if REMOTE_OFF in extra else NOT_HERE}
    if not local:
        why["hard"] = HARD_REMOTE_WHY + "."
        for k in KINDS:
            if k not in ok:
                why[k] = (READ_ONLY if REMOTE_OFF in extra else
                          "외부 접속에서는 보낼 수 없어요 — 이 맥 화면에서 눌러 주세요" if k in REMOTE_OPENABLE else NOT_HERE)
    return sorted(ok), why


class Reader:
    """스냅숏 한 벌을 접속 갈래(이 맥 · 외부 · 현장 키)마다 한 번만 만든다(수집기가 새로 쓸 때까지)."""

    def __init__(self, state_dir: Path):
        self.path = Path(state_dir) / "snapshot.json"
        self.cache: dict[tuple, tuple] = {}

    def parts(self, local: bool, person: bool) -> dict[str, tuple[str, str]]:
        st = self.path.stat()
        sig, who = (st.st_mtime_ns, st.st_size, st.st_ino), (local, person)
        hit = self.cache.get(who)
        if not hit or hit[0] != sig:
            with self.path.open(encoding="utf-8") as f:
                snap = json.load(f)
            texts = {k: json.dumps(mask(v), ensure_ascii=False, separators=(",", ":")) for k, v in view_of(snap, local, person).items()}
            hit = self.cache[who] = (sig, {k: (hashlib.sha256(t.encode()).hexdigest()[:16], t) for k, t in texts.items()})
        return hit[1]


def _json(text: str, request: Request, local: bool) -> Response:
    if not local:  # 자료 · 사건 줄 · 문서에 적힌 경로에서도 이 맥의 사용자 이름이 나가지 않게
        text = text.replace(cb_config.HOME, "~")
    raw = text.encode()
    head = {"Cache-Control": "no-store", "Vary": "Accept-Encoding"}
    if not local and len(raw) > 2048 and "gzip" in request.headers.get("accept-encoding", ""):  # 이 맥 안에서는 줄이는 시간이 더 든다
        raw, head["Content-Encoding"] = gzip.compress(raw, 5), "gzip"
    return Response(raw, media_type="application/json", headers=head)


def install(app, front) -> None:
    reader = Reader(front.cfg.state_dir)

    @app.get("/dash/")
    async def page():
        html = (DASH_DIR / "index.html").read_text(encoding="utf-8")
        return Response(html.replace(SOURCE_SLOT, '<script src="local.js"></script>'), media_type="text/html; charset=utf-8", headers=HEADERS)

    @app.get("/dash/{name}")
    async def asset(name: str):
        if name not in FILES:
            return Response("없는 파일이에요.", status_code=404, media_type="text/plain; charset=utf-8", headers=HEADERS)
        return Response((DASH_DIR / name).read_bytes(), media_type=FILES[name] + "; charset=utf-8", headers=HEADERS)

    @app.get("/api/dash/read")
    async def read(request: Request):
        """스냅숏 — ?have=<칸>:<지문>,… 이면 바뀐 칸만. 사건 줄 · 보낼 수 있는 종류는 늘 함께."""
        who = front.identify(request)
        local, person = is_local(request), bool(person_of(who))
        have = dict(x.partition(":")[::2] for x in (request.query_params.get("have") or "").split(",") if x)
        try:
            parts = await asyncio.to_thread(reader.parts, local, person)
        except (OSError, ValueError):
            return JSONResponse({"ok": False, "summary": "보드 스냅숏을 읽지 못했어요 — 수집기가 돌고 있는지 확인해 주세요."}, status_code=503)
        kinds, why = kinds_of(local, extra_of(front, who))
        rows = [] if person else mask(await asyncio.to_thread(event_rows, front.cfg.state_dir))
        head = {"ok": True, "hashes": {k: h for k, (h, _t) in parts.items()}, "events": rows, "kinds": kinds, "why": why, "me": ME,
                "roles": {ME["email"]: {"name": ME["name"], "roles": ["po"]}}}
        body = ",".join(json.dumps(k) + ":" + t for k, (h, t) in parts.items() if have.get(k) != h)
        return _json(json.dumps(head, ensure_ascii=False)[:-1] + ',"parts":{' + body + "}}", request, local)

    @app.get("/api/dash/docs")
    async def docs(request: Request):
        front.identify(request)
        c = await asyncio.to_thread(find_exact, front.cfg.state_dir, request.query_params.get("key") or "")
        if c is None:
            return JSONResponse({"ok": False, "summary": "보드에 없는 change 예요."}, status_code=404)
        rows = await asyncio.to_thread(Board(front.cfg.state_dir, repos_file=front.cfg.repos_file).docs.rows, c)
        if is_local(request):  # (v1.39) 프롬프트 전문은 코드라 아키텍처 자료처럼 이 맥 화면에서만
            rows = rows + mask([{"doc": d, "body": body} for d, body in await asyncio.to_thread(prompts.saved, c.get("key"), str(front.cfg.state_dir))])
        return _json(json.dumps({"ok": True, "docs": rows}, ensure_ascii=False), request, is_local(request))

    @app.get("/api/dash/atlas")
    async def atlas(request: Request):
        """아키텍처 자료 하나 — 실제로 있는 이름만(목록과 견줌). 비공개 코드라 이 맥 화면에서만."""
        front.identify(request)
        if not is_local(request):
            return JSONResponse({"ok": False, "summary": "아키텍처 자료는 이 맥 화면에서만 볼 수 있어요."}, status_code=403)
        repo, name = request.query_params.get("repo") or "", request.query_params.get("name") or ""

        def load() -> str | None:
            data = atlasread.load(repo, name)  # AI CTO 의 architecture 도구와 같은 읽기
            return None if data is None else json.dumps(mask(data), ensure_ascii=False, separators=(",", ":"))

        try:
            text = await asyncio.to_thread(load)
        except (OSError, ValueError):
            text = None
        if text is None:
            maybe = name in ("notes", "rel", "scopes")  # 없을 수 있는 자료 — 화면은 null 로 받는다(dashboard/sheets.js 와 같게)
            gone = not (atlas_out() / repo / (name + ".json")).is_file() if atlasread.known(repo) and name.replace("-", "").isalnum() else True
            return JSONResponse({"ok": maybe and gone, "data": None, "absent": gone, "summary": "이 자료가 아직 없어요." if gone else "자료를 읽지 못했어요."}, status_code=200 if maybe and gone else 404)
        return _json('{"ok":true,"data":' + text + "}", request, True)
