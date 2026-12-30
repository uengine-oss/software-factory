"""(v1.29) 아키텍처 — 저장소마다 지도(구성 요소 그래프) · ERD · 스펙 목록의 현황, 「갱신 요청」, 시트에 싣기.

나누어 맡는다:
  · 수집기(1분 회차)는 두 가지만 한다 — 「갱신 요청」(받은 사건 `atlas-refresh`)을 atlas.json 에 적고 만드는 작업을 깨우기, 그리고
    atlas.json 을 작은 현황 탭 「아키텍처」로 비추기. 저장소를 읽거나 그래프를 만들지 않으므로 느린 그래프가 회차를 늦추지 않는다.
  · 만드는 작업(collector/atlas.py — 따로 도는 주기 작업)이 저장소를 읽어 자료를 만들고, 저장소마다 탭 「아키텍처 <약칭>」에 싣는다.

자리: 자료는 대시보드의 다른 자료와 같은 구글 시트 안(회사 도메인에만 공유)이다. 드라이브 파일 · 홈페이지 · 공개 저장소에는 쓰지 않는다.
자료 탭의 한 줄 = 자료 조각 하나: 이름 · 판(내용 지문) · 차례(i/n) · 내용(gzip → base64, 칸 하나에 45000자까지).
이름과 판이 줄마다 있어, 쓰는 도중에 읽어도 조각이 섞이지 않는다(대시보드가 판이 같은 조각만 잇는다).

상태 파일 atlas.json(잠금 atlas.lock — 짧게만 잡는다):
  {"repos": {약칭: {"gh", "head", "behind", "checkedAt", "parts": {map|erd|specs: {"at", "commit", "seconds", "bytes", …, "error", "errorAt"}},
                    "running": {"at", "pid"} | null, "published": {"at", "hash", "bytes", "error"}, "tryAfter",
                    "notes": {"at", "commit", "calls", "failed", "seconds", "in", "out", "cost", "total", "left", "tables", "parts", "error", "tryAfter"}}},
   "requests": [{"repo", "at", "by"}]}
"""
import base64
import contextlib
import gzip
import hashlib
import json
import os
import subprocess
import tempfile

from . import config, filelock
from .core import iso

TAB = "아키텍처"
LABEL = config.LABEL + ".atlas"
KIND = "atlas-refresh"
KINDS = (KIND,)
PARTS = (("map", "구성 요소 지도"), ("erd", "ERD"), ("specs", "스펙 문서"))
PART_KO = dict(PARTS)
HEADER = ["저장소", "자료", "상태", "마지막 갱신", "바탕 커밋", "걸린 초", "요약", "실패 까닭", "실패한 때", "지금 커밋", "앞선 커밋", "확인한 때", "GitHub", "자료 탭"]
CELL = 45000
BATCH_CHARS = 1_500_000        # 한 번에 쓰는 글자 수(시트 API 가 권하는 2MB 아래)
DATA_HEADER = ["이름", "판", "차례", "내용"]
ST_NONE, ST_FRESH, ST_STALE, ST_RUN, ST_ASKED, ST_FAIL = "아직 없음", "최신", "뒤처짐", "만드는 중", "요청됨", "실패"
RUN_MAX_SEC = 2 * 3600          # 「만드는 중」이 이보다 오래면 죽은 것으로 본다


def path():
    return os.path.join(config.STATE_DIR, "atlas.json")


def lock_path():
    return os.path.join(config.STATE_DIR, "atlas.lock")


def run_lock_path():
    return os.path.join(config.STATE_DIR, "atlas-run.lock")


def data_tab(short):
    return "%s %s" % (TAB, short)


@contextlib.contextmanager
def locked():
    config.ensure_dirs()
    with filelock.held(lock_path()):
        yield


def load():
    try:
        with open(path(), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    d = d if isinstance(d, dict) else {}
    for k, t in (("repos", dict), ("requests", list)):
        if not isinstance(d.get(k), t):
            d[k] = t()
    d["version"] = 1
    return d


def save(d):
    fd, tmp = tempfile.mkstemp(prefix=".atlas.json.", dir=config.STATE_DIR)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        os.chmod(tmp, 0o600)
        os.replace(tmp, path())
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


# ---- 갱신 요청(수집기) ------------------------------------------------------------------------------------

kick_runner = None      # 시험이 끼우는 가짜(launchctl 대신)


def kick(run=None):
    """만드는 작업을 바로 깨운다(도는 회차가 있으면 그대로 — 그 회차가 끝나기 전에 요청을 다시 본다). → 깨웠는지."""
    from . import scheduler
    run = run or kick_runner
    if run is None and os.environ.get("CHANGEBOARD_NO_KICK") == "1":
        return False
    cmd = scheduler.kick_cmd(LABEL)
    if cmd is None:
        return False
    try:
        r = (run or subprocess.run)(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=15)
    except Exception:
        return False
    return getattr(r, "returncode", 1) == 0


def on_event(proc, rec, key):
    """받은 사건 `atlas-refresh`(key = 저장소 약칭 — 역할 검사는 처리기가 이미 했다)."""
    if key not in proc.repos or not proc.repos[key].get("atlas", True):
        return proc._done(rec, "모르는 저장소")
    if proc.dry_run:
        return proc._done(rec, "갱신 요청 받음 — %s(dry-run: 하지 않음)" % key)
    with locked():
        d = load()
        old = next((r for r in d["requests"] if r["repo"] == key), None)
        if not old:
            d["requests"].append({"repo": key, "at": proc.now, "by": rec.get("by") or ""})
            save(d)
    if old:
        kick()
        return proc._done(rec, "이미 요청됨 — %s · 곧 다시 만듦" % key)
    return proc._done(rec, "갱신 요청 받음 — %s · %s" % (key, "바로 시작함" if kick() else "다음 정기 확인 때 시작함(만드는 작업을 깨우지 못함)"))


# ---- 현황 탭(수집기) --------------------------------------------------------------------------------------

def summary(part, p, notes=None, tree=None):
    n, tail = notes or {}, ""
    if n.get("at") and part != "specs":
        tail = " · 설명 쓰는 중(남은 것 %d)" % n["left"] if n.get("left") and not n.get("error") else " · AI 설명 %d" % n.get("tables" if part == "erd" else "parts", 0)
    if part == "map":
        return "파일 %d · 함수 %d%s" % (p.get("files", 0), p.get("symbols", 0), tail) if p.get("files") else "코드 없음"
    if part == "erd":
        k = p.get("sets", 0)
        return "테이블 %d · 관계 %d%s%s" % (p.get("tables", 0), p.get("relations", 0), " · SQL 묶음 %d" % k if k > 1 else "", tail) if k else "SQL 없음"
    if not p.get("specs"):
        return "스펙 없음"
    t = tree or {}          # (v1.42) 묶음 · 추정 — 자료보다 나중에 채워진다. 화면은 이 글이 바뀌면 groups 를 다시 읽는다
    tail = (" · 업무 %d" % t["groups"] if t.get("groups") else "") + (" · AI 추정 대기 · 요구 %d개" % t["reqs"] if t.get("reqs") and not t.get("error") else "")
    return "문서 %d%s" % (p["specs"], tail)


def state_of(r, p, asked, now):
    run = r.get("running")
    if run and now - run.get("at", 0) < RUN_MAX_SEC:
        return ST_RUN
    if asked:
        return ST_ASKED
    if p.get("error"):
        return ST_FAIL
    if not p.get("commit"):
        return ST_NONE
    return ST_STALE if r.get("head") and r["head"] != p["commit"] else ST_FRESH


def rows(repos, now, d=None):
    """「아키텍처」 탭 — 켠 저장소마다 자료 셋(지도 · ERD · 스펙)의 한 줄씩."""
    repos = [r for r in repos if r.get("atlas", True)]      # repos.json "atlas": false — 이 저장소는 만들지도 보이지도 않음
    d = d or load()
    asked = {q["repo"] for q in d["requests"]}
    out = []
    for repo in repos:
        s = repo["short"]
        r = d["repos"].get(s) or {}
        pub = r.get("published") or {}
        for part, ko in PARTS:
            p = (r.get("parts") or {}).get(part) or {}
            err = p.get("error") or (pub.get("error") and "시트에 싣지 못함: " + pub["error"]) or ""
            # 확인한 때는 한 시간 단위로만 — 10분마다 바뀌면 큐 탭을 모두 다시 쓰게 된다
            seen = r.get("checkedAt")
            out.append([s, ko, state_of(r, dict(p, error=err), s in asked, now), iso(p["at"]) if p.get("at") else "", p.get("commit") or "",
                        p.get("seconds", "") if p.get("at") else "", summary(part, p, r.get("notes"), r.get("tree")) if p.get("commit") else "", err,
                        iso(p["errorAt"]) if p.get("errorAt") else "", r.get("head") or "", r.get("behind") or "",
                        iso(seen - seen % 3600) if seen else "", repo.get("repo") or "", data_tab(s) if pub.get("hash") else ""])
    return out


def public(rs):
    return [dict(zip(HEADER, r)) for r in rs]


# ---- 자료 탭(만드는 작업) ---------------------------------------------------------------------------------

def pack(files):
    """{이름: 바이트} → 자료 탭의 줄. 같은 내용이면 늘 같은 줄(gzip 에 시각을 넣지 않음)."""
    out = []
    for name in sorted(files):
        blob = files[name]
        ver = hashlib.sha1(blob).hexdigest()[:12]
        text = base64.b64encode(gzip.compress(blob, 9, mtime=0)).decode("ascii")
        parts = [text[i:i + CELL] for i in range(0, len(text), CELL)] or [""]
        out += [[name, ver, "%d/%d" % (i + 1, len(parts)), t] for i, t in enumerate(parts)]
    return out


def unpack(rs, name):
    """대시보드가 하는 것과 같은 읽기(시험 · 확인용)."""
    by = {}
    for r in rs:
        if r and r[0] == name:
            by.setdefault(r[1], {})[r[2]] = r[3]
    for ver, got in by.items():
        n = int(next(iter(got)).split("/")[1])
        if len(got) == n:
            return gzip.decompress(base64.b64decode("".join(got["%d/%d" % (i + 1, n)] for i in range(n))))
    return None


def guard(client, sid, sh):
    """자료 탭의 보호 — 시트 주인만 고친다(도메인 사람이 편집자인 시트에서도). 이미 그렇게 돼 있으면 빈 목록."""
    from .sheet import PROTECT_DESC
    owner = (client.drive_owner(sid) or "").strip().lower()
    if "@" not in owner:
        raise RuntimeError("시트 주인을 알 수 없음")
    ed = {"users": [owner], "domainUsersCanEdit": False}
    prs = sh.get("protectedRanges") or []
    if not prs:
        return [{"addProtectedRange": {"protectedRange": {"range": {"sheetId": sh["properties"]["sheetId"]}, "description": PROTECT_DESC, "warningOnly": False, "editors": ed}}}]
    bad = lambda p: sorted(u.lower() for u in (p.get("editors") or {}).get("users") or []) != [owner] or (p.get("editors") or {}).get("domainUsersCanEdit") or p.get("warningOnly")
    return [{"updateProtectedRange": {"protectedRange": {"protectedRangeId": p["protectedRangeId"], "warningOnly": False, "editors": ed}, "fields": "warningOnly,editors"}} for p in prs if bad(p)]


def check_tabs(client, sid, shorts):
    """이미 실은 자료 탭이 그대로 있는지 — 보호가 풀렸으면 다시 걸고, 없어진 탭의 약칭을 돌려준다."""
    have = {s["properties"]["title"]: s for s in client.get_meta(sid).get("sheets", [])}
    reqs = [r for s in shorts if data_tab(s) in have for r in guard(client, sid, have[data_tab(s)])]
    if reqs:
        client.batch_update(sid, reqs)
    return [s for s in shorts if data_tab(s) not in have], len(reqs)


def publish(client, sid, short, files):
    """한 저장소의 자료를 그 탭에 통째로 쓴다(탭이 없으면 만들고 보호 · 숨김). → {"rows", "chars"}."""
    from .sheet import _q
    tab = data_tab(short)
    data = [DATA_HEADER] + pack(files)
    find = lambda: next((s for s in client.get_meta(sid).get("sheets", []) if s["properties"]["title"] == tab), None)
    sh = find()
    if sh is None:
        client.batch_update(sid, [{"addSheet": {"properties": {"title": tab, "hidden": True, "gridProperties": {"rowCount": max(len(data), 2), "columnCount": 4, "frozenRowCount": 1}}}}])
        sh = find()
    props = sh["properties"]
    reqs = guard(client, sid, sh)
    have = props["gridProperties"]["rowCount"]
    if have < len(data):
        reqs.append({"appendDimension": {"sheetId": props["sheetId"], "dimension": "ROWS", "length": len(data) - have}})
    if reqs:
        client.batch_update(sid, reqs)
    start, size, chunk = 0, 0, []
    def flush():
        if chunk:
            client.values_batch_update(sid, [("%s!A%d:D%d" % (_q(tab), start + 1, start + len(chunk)), list(chunk))])
    for row in data:
        n = sum(len(c) for c in row)
        if chunk and size + n > BATCH_CHARS:
            flush()
            start += len(chunk)
            chunk, size = [], 0
        chunk.append(row)
        size += n
    flush()
    if have > len(data):
        client.values_batch_clear(sid, ["%s!A%d:D%d" % (_q(tab), len(data) + 1, have)])
    return {"rows": len(data) - 1, "chars": sum(len(r[3]) for r in data[1:])}
