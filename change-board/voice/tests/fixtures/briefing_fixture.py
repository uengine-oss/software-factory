"""주간 보고 시험 · 시안 · 시연 자료 — 지어낸 노트 앱(dash_fixture 의 장부) 위에 가치 점수 · 차례 · 큐카드를 만든다. 진짜 보고 폴더는 건드리지 않는다.

큐카드 넷: 공유 링크(요약 · 자세히 · 어떻게, 영상) · 빠른 찾기(영상 두 대목) · 휴지통(검수 대기, 영상) · 비공개 저장소의 금고 앱(비공개). 그림 붙여 넣기는 아직 큐카드가 없다.
영상은 유튜브 대신 play_page 가 그린다(지어낸 화면을 시간대로 보이는 재생기 — 진짜 재생기와 같은 postMessage 약속). 목소리는 persona_stub.py 의 가짜 서버.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

KST = "+09:00"
INK, SUB, LINE, BLUE = "#1d1d1f", "#6b7280", "#e5e7eb", "#2563eb"


def _t(x, y, s, size=22, fill=INK, w=400, anchor="start"):
    s = s.replace("&", "&amp;").replace("<", "&lt;")
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{w}" text-anchor="{anchor}">{s}</text>'


def _r(x, y, w, h, fill="#fff", rx=12, stroke="none"):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}"/>'


def screen(kind: str) -> str:
    """지어낸 노트 앱 화면 한 장(1280×720 SVG)."""
    notes = ["여름 여행 준비", "독서 모임 9월", "주방 고치기 견적", "아침 운동 기록", "회의 메모"]
    out = [_r(0, 0, 1280, 720, "#ffffff", 0), _r(0, 0, 300, 720, "#f5f6f8", 0), _t(32, 56, "노트", 28, INK, 700)]
    for i, n in enumerate(notes):
        if i == 0:
            out.append(_r(16, 88 + i * 62, 268, 52, "#ffffff", 12))
        out.append(_t(36, 121 + i * 62, n, 20, INK, 600 if i == 0 else 400))
    out += [_t(348, 84, "여름 여행 준비", 38, INK, 700), _t(348, 122, "하윤 · 어제 고침", 18, SUB)]
    for i, line in enumerate(["숙소는 바닷가 쪽으로 두 곳을 견주기로 했다.", "짐은 한 사람에 가방 하나씩.", "비가 오면 둘째 날 일정을 박물관으로 바꾼다."]):
        out.append(_t(348, 190 + i * 46, line, 23))
    if kind == "share":
        out += [_r(620, 250, 560, 300, "#ffffff", 20, "#d1d5db"), _t(652, 306, "공유 링크 만들기", 26, INK, 700), _r(652, 334, 496, 56, "#f3f4f6", 12), _t(672, 370, "notes.example/s/7fd2", 21, SUB),
                _t(652, 436, "링크를 가진 사람은 읽기만 할 수 있어요", 19, SUB), _r(1012, 468, 136, 54, BLUE, 27), _t(1080, 502, "링크 복사", 20, "#fff", 650, "middle")]
    elif kind == "share2":
        out += [_r(620, 230, 560, 340, "#ffffff", 20, "#d1d5db"), _t(652, 286, "링크를 연 사람", 26, INK, 700)]
        for i, (a, b) in enumerate([("서준", "오늘 오전"), ("이름 없는 방문", "어제"), ("하윤", "어제")]):
            out += [_t(652, 346 + i * 62, a, 22), _t(1148, 346 + i * 62, b, 19, SUB, 400, "end"), _r(652, 366 + i * 62, 496, 1, LINE, 0)]
        out += [_t(652, 542, "링크 끄기", 20, "#dc2626", 600)]
    elif kind == "search":
        out += [_r(260, 120, 760, 420, "#ffffff", 22, "#d1d5db"), _t(300, 182, "여행", 28, INK, 600), _r(300, 206, 680, 1, LINE, 0)]
        for i, (a, b) in enumerate([("여름 여행 준비", "숙소는 바닷가 쪽으로"), ("독서 모임 9월", "여행기를 한 권 읽기로"), ("회의 메모", "출장 여행 경비 정리")]):
            if i == 0:
                out.append(_r(284, 224, 712, 84, "#eff6ff", 14))
            out += [_t(304, 260 + i * 92, a, 23, INK, 650), _t(304, 290 + i * 92, b, 18, SUB)]
    elif kind == "trash":
        out += [_r(348, 160, 884, 420, "#ffffff", 18, "#d1d5db"), _t(380, 214, "휴지통", 28, INK, 700), _t(380, 248, "지운 노트는 30일 동안 되살릴 수 있어요", 19, SUB)]
        for i, (a, b) in enumerate([("장보기 목록", "28일 남음"), ("옛 주소록", "21일 남음"), ("발표 초안", "6일 남음")]):
            out += [_t(380, 314 + i * 76, a, 23), _t(900, 314 + i * 76, b, 19, SUB), _r(1076, 284 + i * 76, 124, 46, "#eff6ff", 23), _t(1138, 314 + i * 76, "되살리기", 18, BLUE, 650, "middle")]
    else:
        out += [_r(348, 330, 520, 290, "#dbeafe", 18), _t(608, 484, "그림", 30, BLUE, 700, "middle")]
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720" width="1280" height="720" font-family="Pretendard Variable, Pretendard, Apple SD Gothic Neo, sans-serif">' + "".join(out) + "</svg>")


# 지어낸 영상 — id → [(시작 초, 화면)]. 유튜브로 가는 부탁을 시험 · 녹화가 가로채 이것으로 답한다(route_videos)
FILMS = {"shareDemo01": [(0, "note"), (6, "share"), (24, "share2")], "shareHow002": [(0, "share")], "searchDemo1": [(0, "note"), (5, "search")], "trashDemo01": [(0, "note"), (4, "trash")]}
PLAYER = """<!doctype html><meta charset="utf-8"><body style="margin:0;background:#fff;overflow:hidden"><div id="v" style="height:100vh"></div><script>
const film = %s, q = new URLSearchParams(location.search); let t = Number(q.get('start') || 0), st = -1, origin = null, ready = false, was = -1;
const send = (d) => origin && parent.postMessage(JSON.stringify(Object.assign({id: 1, channel: 'widget'}, d)), origin);
const info = () => send({event: 'infoDelivery', info: {currentTime: t, playerState: st, playbackRate: 1}});
const draw = () => { let i = 0; film.forEach((f, n) => { if (t >= f[0]) i = n; }); if (i !== was) { was = i; v.innerHTML = film[i][1]; v.firstChild.style.cssText = 'width:100%%;height:100%%;display:block'; } };
addEventListener('message', (e) => { let d; try { d = JSON.parse(e.data); } catch { return; }
  if (d.event === 'listening') { origin = e.origin; if (!ready) { ready = true; send({event: 'initialDelivery', info: {currentTime: t, playerState: st}}); send({event: 'onReady', info: null}); } }
  if (d.event === 'command') { if (d.func === 'pauseVideo') st = 2; if (d.func === 'playVideo') st = 1; if (d.func === 'seekTo') t = d.args[0]; draw(); info(); } });
setTimeout(() => { if (q.get('autoplay') === '1') st = 1; info(); }, 150); draw(); window.__t = () => [t, st];
setInterval(() => { if (st === 1) { t += 0.2; if (t > 60) st = 0; draw(); info(); } }, 200);
</script>"""


def play_page(video: str) -> str:
    return PLAYER % json.dumps([(at, screen(kind)) for at, kind in FILMS.get(video, [(0, "note")])], ensure_ascii=False)


def route_videos(ctx, log: list | None = None) -> None:
    """유튜브 재생기 · 대표 그림을 지어낸 화면으로(Playwright 문맥이나 페이지)."""
    def embed(r):
        vid = r.request.url.split("/embed/")[1].split("?")[0]
        if log is not None:
            log.append(r.request.url)
        r.fulfill(status=200, content_type="text/html; charset=utf-8", body=play_page(vid))
    ctx.route("**/www.youtube-nocookie.com/embed/**", embed)
    ctx.route("**/i.ytimg.com/vi/**", lambda r: r.fulfill(status=200, content_type="image/svg+xml", body=screen(FILMS.get(r.request.url.split("/vi/")[1].split("/")[0], [(0, "note")])[-1][1])))


SHARE_DIAGRAM = """flowchart LR
  U[노트 화면] --> S[공유 링크 만들기]
  S --> T[(링크 테이블)]
  V[받은 사람] --> R[읽기 전용 화면]
  R --> T
  R --> L[(연 기록)]
  U --> L"""

CARDS = {
    "notes/share-links": {
        "title": "링크 하나로 노트를 보여 주기", "line": "가입하지 않은 사람에게도 노트를 읽기 전용으로 보여 줄 수 있습니다",
        "sum": {"shows": [("shareDemo01", 6, 14, "공유 링크를 만드는 화면"), ("shareDemo01", 24, 32, "링크를 연 사람을 보는 화면")],
                "points": ["노트마다 읽기 전용 링크를 만듭니다", "누가 언제 열었는지 보입니다", "한 번 눌러 링크를 끕니다"],
                "beats": [("노트를 다른 사람에게 보여 주려면 지금까지는 상대도 가입해야 했습니다.", 0, []),
                          ("이제 노트에서 링크 하나를 만들어 보내면, 받은 사람은 가입하지 않고도 바로 읽을 수 있습니다.", 0, ["point:0"]),
                          ("링크를 누가 언제 열었는지도 노트 화면에서 볼 수 있습니다.", 1, ["point:1"]),
                          ("더 보여 주고 싶지 않으면 한 번 눌러 링크를 끄면 됩니다.", 1, ["point:2"])]},
        "detail": {"shows": [("shareDemo01", 14, 22, "받은 사람에게 보이는 화면")], "points": ["링크를 가진 사람은 고칠 수 없습니다", "끈 링크를 열면 까닭을 보여 줍니다"],
                   "beats": [("링크로 들어온 사람은 글을 고칠 수 없고, 댓글 단추도 보이지 않습니다.", 0, ["point:0"]), ("이미 끈 링크를 열면 빈 화면 대신 링크가 꺼졌다고 알려 줍니다.", 0, ["point:1"])]},
        "how": {"diagram": {"src": SHARE_DIAGRAM, "title": "공유 링크가 움직이는 길"}, "shows": [], "points": [],
                "beats": [("노트 화면에서 링크를 만들면 링크 테이블에 한 줄이 생깁니다.", None, ["U", "S", "T", "U-->S", "S-->T"]),
                          ("받은 사람은 읽기 전용 화면으로 들어오고, 이 화면은 링크 테이블을 보고 열어도 되는지 확인합니다.", None, ["V", "R", "V-->R", "R-->T"]),
                          ("열 때마다 기록을 한 줄 남겨서, 노트 화면에서 누가 열었는지 보여 줍니다.", None, ["R", "L", "R-->L", "U-->L"])]},
        "sources": [("제안서", "proposal"), ("설계", "design"), ("데모 영상", "video")]},
    "notes/quick-search": {
        "title": "어디서나 바로 찾기", "line": "어느 화면에서든 글쇠 하나로 모든 노트를 찾습니다",
        "sum": {"shows": [("searchDemo1", 5, 13, "빠른 찾기 창")], "points": ["제목과 본문을 함께 찾습니다", "가까운 노트부터 보입니다"],
                "beats": [("노트가 많아지면 목록을 내려가며 찾는 데 시간이 걸렸습니다.", 0, []), ("이제 어느 화면에서든 찾기 창을 열어 제목과 본문을 함께 찾습니다.", 0, ["point:0"]), ("방금 본 노트와 가까운 결과가 위에 나옵니다.", 0, ["point:1"])]},
        "sources": [("제안서", "proposal"), ("기록", "record")]},
    "notes/add-trash-bin": {
        "title": "지운 노트 되살리기", "line": "잘못 지운 노트를 30일 안에 되돌립니다",
        "sum": {"shows": [("trashDemo01", 4, 12, "휴지통 화면")], "points": ["지운 노트가 휴지통에 30일 남습니다", "되살리면 있던 폴더로 돌아갑니다"],
                "beats": [("실수로 지운 노트는 되돌릴 길이 없었습니다.", 0, []), ("이제 지운 노트가 휴지통에 30일 동안 남아 있습니다.", 0, ["point:0"]), ("되살리기를 누르면 원래 있던 폴더로 돌아갑니다.", 0, ["point:1"])]},
        "sources": [("제안서", "proposal"), ("데모 영상", "video")]},
}
SECRET = {"title": "금고 앱 잠금 풀기", "line": "비공개 고객 이야기 — 밖에 나가면 안 되는 글",
          "sum": {"shows": [("vaultFilm01", 0, 6, "금고 화면")], "points": ["비공개 항목"], "beats": [("금고 앱의 잠금을 지문으로 풉니다.", 0, ["point:0"])]},
          "how": {"diagram": {"src": "flowchart LR\n  K[금고 열쇠함] --> P[고객 지문 판독기]\n", "title": "금고가 열리는 길"}, "shows": [], "points": [], "beats": [("지문이 맞으면 금고 열쇠함이 열립니다.", None, ["K", "P", "K-->P"])]}, "sources": [("제안서", "proposal")]}
OPENING = [("지난 7일 동안 한 일을 가치가 큰 것부터 보여 드리겠습니다.", None, []), ("이번에는 노트를 남에게 보여 주고, 빨리 찾고, 되살리는 일이 컸습니다.", None, ["toc:0"])]
REST = [("그 밖에 화면을 다듬고 끊긴 동기화를 고쳤습니다.", None, ["group:0"])]
CLOSING = [("여기까지입니다. 더 보고 싶은 일이 있으면 말씀해 주세요.", None, [])]
BVS = {"notes/share-links": (13, 5, 8), "notes/quick-search": (8, 5, 5), "notes/add-trash-bin": (8, 3, 5), "notes/image-paste": (5, 3, 3), "notes/word-count": (2, 1, 1), "notes/sync-retry": (3, 3, 3),
       "book/welcome-kit": (3, 2, 1), "book/search-index": (2, 2, 1), "notes/dark-theme-tokens": (2, 1, 1), "vault/unlock": (5, 3, 4)}


def say_of(cap: str) -> str:
    """자막 → 읽을 글(숫자를 읽는 대로)."""
    return cap.replace("30일", "삼십 일").replace("7일", "칠 일")


def write_briefing(state: Path, root: Path, snap: dict, repos: Path, *, now: float | None = None) -> dict:
    """장부에 점수 · 비공개 저장소를 더하고, 차례와 큐카드를 쓴다 → 스냅숏. 쓰는 동안만 수집기의 장부 자리를 state 로 바꾼다 —
    수집기 설정은 처음 읽힐 때 굳으므로, 바꾸지 않으면 진짜 보고 폴더에 쓴다(2026-12-30 에 한 번 그랬다)."""
    import voicefront.collector_path  # noqa: F401
    from changeboard import config

    was, config.STATE_DIR = config.STATE_DIR, str(state)
    try:
        return _write(state, root, snap, repos, now)
    finally:
        config.STATE_DIR = was


def _write(state: Path, root: Path, snap: dict, repos: Path, now: float | None) -> dict:
    from changeboard import briefing as store
    from changeboard.core import iso

    now = now or time.time()
    base = state / "briefing"
    by = {c["key"]: c for c in snap["changes"]}
    by["notes/add-trash-bin"]["reviewRequest"] = iso(now - 7200)
    snap["changes"].append({"key": "vault/unlock", "repo": None, "repoShort": "vault", "name": "unlock", "title": "금고 앱 비공개 고객 요청", "stage": "종료", "archivedAt": iso(now - 3600), "createdAt": iso(now - 90000),
                            "updatedAt": iso(now - 3600), "videos": [], "docs": {}, "results": {"items": []}, "request": "비공개", "where": {}, "type": "기능 추가", "waits": [], "waitedBy": []})
    by["notes/share-links"]["videos"] = [{"id": "shareDemo01", "label": "데모"}, {"id": "shareHow002", "label": "설명"}]
    by["notes/quick-search"]["videos"] = [{"id": "searchDemo1", "label": "데모"}]
    by["notes/add-trash-bin"]["videos"] = [{"id": "trashDemo01", "label": "데모"}]
    vals = {k: {"ai": {"scores": dict(zip(("user", "time", "risk"), v)), "why": {"user": "노트에 그림을 바로 붙일 수 있어 사진을 따로 올리지 않아도 된다."}}, "endedAt": iso(now - 5000)} for k, v in BVS.items()}
    (state / "values.json").write_text(json.dumps({"version": 1, "values": vals}, ensure_ascii=False), encoding="utf-8")
    (state / "snapshot.json").write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
    d = json.loads(repos.read_text(encoding="utf-8"))
    d["repos"].append({"short": "vault", "repo": None, "paths": [str(root / "vault")], "customer_private": True})
    repos.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")

    def cue(key: str, p: dict, private: bool = False) -> None:
        levels = {}
        for name in ("sum", "detail", "how"):
            lv = p.get(name)
            if lv:
                levels[name] = {"beats": [{"id": f"{name[0]}{i + 1}", "cap": cap, "say": say_of(cap), "show": show, "focus": focus, "core": i < 3} for i, (cap, show, focus) in enumerate(lv["beats"])],
                                "shows": [{"kind": "yt", "video": v, "from": a, "to": b, "alt": alt} for v, a, b, alt in lv.get("shows") or []], "points": lv.get("points") or [], "diagram": lv.get("diagram")}
        store.save_card({"v": 1, "key": key, "fp": hashlib.sha256(key.encode()).hexdigest()[:12], "madeAt": iso(now - 1800), "title": p["title"], "line": p.get("line", ""), "levels": levels,
                         "sources": [{"label": a, "kind": b} for a, b in p.get("sources") or []]}, private, now)

    for k, p in CARDS.items():
        cue(k, p)
    cue("vault/unlock", SECRET, private=True)
    for key, title, beats in (("_open", "지난 7일 보고", OPENING), ("_rest", "그 밖에 한 일", REST), ("_close", "마칩니다", CLOSING)):
        cue(key, {"title": title, "sum": {"beats": beats}})
    store.write_json(str(base / "editions" / (time.strftime("%Y-%m-%d", time.localtime(now - 86400)) + ".json")), store.parts(snap["changes"], vals, now, shorts={"vault"}))     # 어제의 보고
    known = [k for k in BVS if k != "vault/unlock"] + ["notes/export-pdf", "notes/search-index-rebuild", "notes/attachment-size-limit"]
    store.write_json(str(base / "plan.json"), {"v": 1, "at": iso(now), "known": known, "big": [{"key": k} for k in ("notes/share-links", "notes/quick-search", "notes/add-trash-bin", "notes/image-paste")], "fold": {},
                                               "rest": [{"name": "화면 다듬기", "items": [{"key": "notes/dark-theme-tokens", "line": "어두운 화면에서 글자가 더 또렷하게 보입니다"}, {"key": "notes/word-count", "line": "쓰는 동안 글자 수를 보여 줍니다"}]},
                                                        {"name": "고친 것", "items": [{"key": "notes/sync-retry", "line": "끊긴 동기화를 저절로 다시 시도합니다"}, {"key": "book/search-index", "line": "안내서 찾기에서 빠지던 쪽을 채웠습니다"}]},
                                                        {"name": "글과 영상", "items": [{"key": "book/welcome-kit", "line": "새 직원이 첫날 볼 꾸러미를 만들었습니다"}]}]})
    store.write_json(str(base / "private" / "plan.json"), {"v": 1, "at": iso(now), "known": ["vault/unlock"], "big": [{"key": "vault/unlock"}], "fold": {}, "rest": []})
    return snap
