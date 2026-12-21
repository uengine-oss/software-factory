"""끝난 change 의 요청 첨부 폴더를 드라이브 휴지통으로(2026-12-08 사용자 결정 — 「끝난 change 기준 자동 정리」 · 30일 ·
「기존 방식을 유지」: 폴더는 지금처럼 change 마다 하나, 날짜 폴더는 만들지 않음).

요청 첨부(채팅 · 녹화로 받은 요청의 녹화 · 그림)는 ~/.claude/tools/change/attach.py 가 작업 보드의 드라이브 연결(drive.file)로
「작업 요청 첨부/<change 이름> · <제목>」 폴더(appProperties wb=change, change=<이름>)에 올린다. 그 연결로 만든 것만 보이므로
지우기도 같은 연결로 한다 — tools/attach-prune.py(작업 보드의 sheet.py 를 불러 씀). 수집기는 하루 한 번(한국 시각 04시 뒤 첫
회차) 그 도구를 --apply 로 부른다(cycle).

휴지통으로 보내는 것: 그 이름의 change 가 모두 끝났고(「종료」 · 「버림」) 끝난 때와 폴더에 마지막으로 파일이 들어온 때 중
늦은 쪽에서 30일이 지난 폴더. 영구 삭제는 하지 않는다(드라이브 휴지통이 30일 동안 되살릴 수 있게 둔다).
남기는 것: 진행 중인 change 의 폴더(오래됐어도) · 이름이 맞는 change 가 없는 폴더(모르는 것) · 작업 보드 임무(M-…) · 접수 대기
폴더 · 대시보드가 올린 「change 보드 첨부」(대시보드 앱의 연결로 올라가 이 연결에는 보이지 않음).
"""
import datetime as dt
import json
import os
import subprocess
import sys

from . import config
from .core import KST, iso, to_epoch

DAYS = 30            # 끝난 뒤 며칠 지나면 휴지통으로(사용자 결정 2026-12-08)
RUN_HOUR = 4         # 하루 한 번 — 한국 시각 이 시 뒤 첫 회차
KEEP_LOG = 200       # 상태 파일에 남기는 휴지통 기록 수
END, DROP = "종료", "버림"
DAY = 86400
TOOL = os.path.join(os.path.dirname(config.COLLECTOR_DIR), "tools", "attach-prune.py")


def state_file():
    return os.path.join(config.STATE_DIR, "attach_prune.json")


def wb_dir():
    """작업 보드 스크립트(드라이브 연결) — 없으면 이 맥에서는 첨부 정리를 하지 않는다(시험의 임시 HOME 도)."""
    return os.path.join(config.HOME, ".claude", "skills", "work-board", "scripts")


def end_time(c):
    """change 가 끝난 때(epoch). 「종료」 = 병합한 때(없으면 마지막 바뀜 · archive 날짜), 「버림」 = 버린 기록 · PR 닫힘 · 마지막 바뀜 중 늦은 것."""
    pr = c.get("pr") or {}
    if c.get("stage") == END:
        t = to_epoch(pr.get("mergedAt")) if pr.get("state") == "MERGED" else None
        return t or to_epoch(c.get("updatedAt")) or to_epoch(c.get("archivedAt")) or 0
    dropped = c.get("dropped") if isinstance(c.get("dropped"), dict) else {}
    return max([to_epoch(x) or 0 for x in (dropped.get("at"), pr.get("closedAt"), c.get("updatedAt"))] or [0])


def plan(changes, folders, now, days=DAYS, newest=None):
    """folders(작업 요청 첨부 바로 아래 폴더 — {id, name, createdTime, appProperties}) →
    [{id, name, change, keys, status: trash|keep, why, end, last}]. newest = {폴더 id: 그 안 파일의 가장 늦은 때(epoch)} —
    없으면 폴더 만든 때만 본다(도구는 휴지통 후보만 안을 읽어 다시 부른다)."""
    newest = newest or {}
    by_name = {}
    for c in changes:
        by_name.setdefault(c.get("name"), []).append(c)
    out = []
    for f in folders:
        ap = f.get("appProperties") or {}
        name = ap.get("change")
        it = {"id": f.get("id"), "name": f.get("name") or "", "change": name, "keys": [], "status": "keep", "why": "",
              "end": None, "last": None}
        out.append(it)
        if ap.get("wb") != "change" or not name:
            it["why"] = "change 첨부 폴더가 아님"
            continue
        cs = by_name.get(name) or []
        it["keys"] = sorted(c.get("key") or "" for c in cs)
        if not cs:
            it["why"] = "이름이 맞는 change 가 없음"
            continue
        live = [c for c in cs if c.get("stage") not in (END, DROP)]
        if live:
            it["why"] = "진행 중(%s)" % " · ".join("%s %s" % (c.get("key"), c.get("stage")) for c in live)
            continue
        end = max(end_time(c) for c in cs)
        last = max(end, to_epoch(f.get("createdTime")) or 0, newest.get(f.get("id")) or 0)
        it["end"], it["last"] = iso(end) if end else None, iso(last) if last else None
        if not end:
            it["why"] = "끝난 때를 모름"
            continue
        age = int((now - last) // DAY)
        if now - last < days * DAY:
            it["why"] = "끝난 지 %d일 — %d일 뒤 휴지통" % (age, days - age)
            continue
        it["status"], it["why"] = "trash", "끝난 지 %d일" % age
    return out


def due(now, state):
    """오늘(한국 시각) 아직 안 돌았고 RUN_HOUR 시가 지났으면 True."""
    d = dt.datetime.fromtimestamp(now, KST)
    return d.hour >= RUN_HOUR and (state or {}).get("lastRun") != d.strftime("%Y-%m-%d")


def _load(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def cycle(now, log=None, run=None, days=DAYS):
    """수집기 회차 끝(스냅숏을 쓴 뒤): 하루 한 번 tools/attach-prune.py --apply. 고장 나도 회차는 잇는다(로그만).
    run(cmd) → (종료 코드, stdout, stderr) — 시험이 바꿔 끼운다. 작업 보드 연결이 없는 맥(시험의 임시 HOME)에서는 돌지 않는다."""
    log = log or (lambda *a: None)
    path = state_file()
    st = _load(path)
    if not due(now, st):
        return None
    st["lastRun"] = dt.datetime.fromtimestamp(now, KST).strftime("%Y-%m-%d")
    st["at"] = iso(now)
    if run is None and not os.path.isdir(wb_dir()):
        st["last"] = {"skipped": "작업 보드 드라이브 연결 없음"}
        _save(path, st)
        return st["last"]
    cmd = [sys.executable, TOOL, "--apply", "--json", "--days", str(days), "--now", str(int(now))]
    try:
        if run:
            rc, out, err = run(cmd)
        else:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
            rc, out, err = p.returncode, p.stdout, p.stderr
    except Exception as e:
        rc, out, err = -1, "", repr(e)
    res = None
    for line in reversed((out or "").strip().splitlines()):
        try:
            res = json.loads(line)
            break
        except ValueError:
            continue
    if rc != 0 or not isinstance(res, dict):
        msg = ((err or "").strip().splitlines() or ["종료 코드 %s" % rc])[-1][:300]
        log("첨부 정리 실패: %s" % msg)
        st["last"] = {"error": msg}
        _save(path, st)
        return st["last"]
    trashed = res.get("trashed") or []
    st["trashed"] = (st.get("trashed") or []) + [dict(x, at=iso(now)) for x in trashed]
    st["trashed"] = st["trashed"][-KEEP_LOG:]
    st["last"] = {"trashed": len(trashed), "kept": len(res.get("kept") or []), "failed": len(res.get("failed") or [])}
    if trashed or res.get("failed"):
        log("첨부 정리: 휴지통 %d(%s)%s" % (len(trashed), " · ".join(x.get("change") or x.get("name") for x in trashed[:10]),
                                         " · 실패 %d" % len(res["failed"]) if res.get("failed") else ""))
    _save(path, st)
    return st["last"]
