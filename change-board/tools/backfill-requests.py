#!/usr/bin/env python3
"""(v1.20) 한 번 돌리는 되살리기 — 이미 채팅 · 음성으로 만든 change 들을 요청 장부(requests.json)에 넣는다(시트 「요청」 탭에 보이게).

  python3 tools/backfill-requests.py                         오늘(한국 시각) 만든 change 가운데 채팅 · 음성 요청 — 넣을 것만 보임(바꾸지 않음)
  python3 tools/backfill-requests.py --date 2026-12-19       그날 만든 것
  python3 tools/backfill-requests.py --since 2026-12-15      그날부터 오늘까지
  python3 tools/backfill-requests.py --date 2026-12-19 --apply
                                                             장부에 넣는다(다음 수집 회차 — 1분 안 — 에 「요청」 탭에 보인다)
  --via 채팅,음성(기본) · --via 채팅,음성,대시보드,그 밖     받은 곳 갈래(대시보드 = 지문 없이 만든 것 — 끝난 change 피드백의 후속 change 등)
  --snapshot <snapshot.json>                                  (시험) 다른 스냅숏

장부는 손으로 고치지 않는다 — 이 도구도 `collect.py add-request` 와 같은 셈(reqledger.plan)으로 넣는다. 대상은 수집기의 마지막 스냅숏
「changes」(열린 change + 30일 안에 끝난 change) 가운데 그날 만든 것이다. proposal.md 는 작업 트리 → main 의 archive 폴더 →
main 의 change 폴더 차례로 찾아 「## 요청」 의 받은 곳(`--source` 가 쓴 줄 — `채팅` · `음성 · V-MMDD-NN`)으로 고른다.
대시보드 새 요청(지문으로 이미 이은 것)과 이미 장부에 있는 key 는 건너뛴다(여러 번 돌려도 같다). 음성 「질문」 줄은 change 가 아니므로 대상이 아니다
(질문을 change 로 만든 것은 그 change 의 받은 곳이 음성이라 요청으로 넣는다).
"""
import argparse
import datetime as dt
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "collector"))

from changeboard import config, reqledger, textutil  # noqa: E402
from changeboard.core import to_epoch  # noqa: E402
from changeboard.events import ActionsLock  # noqa: E402
from changeboard.sheet import load_json, save_json  # noqa: E402

KST = dt.timezone(dt.timedelta(hours=9))


def kst_date(v):
    e = to_epoch(v)
    if e is None:
        return None
    if isinstance(v, str) and len(v) == 10:
        return v
    return dt.datetime.fromtimestamp(e, KST).strftime("%Y-%m-%d")


def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def _git_show(repo_path, rev_path):
    try:
        p = subprocess.run(["git", "-C", repo_path, "show", rev_path], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           text=True, timeout=config.GIT_TIMEOUT)
        return p.stdout if p.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def find_proposal(c, repos):
    """스냅숏 change 하나 → (proposal 글, 어디서) 또는 (None, None)."""
    name = c.get("name") or c["key"].split("/", 1)[1]
    wt = (c.get("where") or {}).get("worktree")
    if wt:
        t = _read(os.path.join(wt, "openspec", "changes", name, "proposal.md"))
        if t:
            return t, "작업 트리"
    repo = repos.get(c.get("repoShort") or c["key"].split("/", 1)[0])
    branch = (c.get("where") or {}).get("branch")
    for base in (repo or {}).get("paths") or []:
        if c.get("archivePath"):
            t = _read(os.path.join(base, c["archivePath"], "proposal.md"))
            if t:
                return t, "main archive"
        t = _read(os.path.join(base, "openspec", "changes", name, "proposal.md"))
        if t:
            return t, "main 체크아웃"
        # 체크아웃에 없으면 git 기록에서(가져오기는 하지 않음 — 이 맥에 있는 원격 가지 · 로컬 가지 그대로)
        revs = []
        if c.get("archivePath"):
            revs += ["%s:%s/proposal.md" % (r, c["archivePath"]) for r in ("origin/main", "main")]
        if branch:
            revs += ["%s:openspec/changes/%s/proposal.md" % (r, name) for r in ("origin/" + branch, branch)]
        for rev in revs:
            t = _git_show(base, rev)
            if t:
                return t, "git " + rev.split(":", 1)[0]
    return None, None


def candidates(snapshot, repos, dates, vias):
    out, skipped = [], []
    for c in snapshot.get("changes") or []:
        if kst_date(c.get("createdAt")) not in dates:
            continue
        prop, where = find_proposal(c, repos)
        if not prop:
            skipped.append((c["key"], "proposal 을 찾지 못함"))
            continue
        p = reqledger.parse(prop)
        if p is None:
            skipped.append((c["key"], "「## 요청」 · 받은 때 줄 없음"))
            continue
        if p["via"] not in vias:
            skipped.append((c["key"], "받은 곳 %s" % (p["source"] or "-")))
            continue
        out.append((p["sentAt"], c["key"], prop, p, where))
    out.sort(key=lambda x: (to_epoch(x[0]) or 0, x[1]))
    return out, skipped


def main(argv=None):
    ap = argparse.ArgumentParser(description="채팅 · 음성으로 만든 change 를 요청 장부에 되살려 넣기(한 번)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--date", help="그날(YYYY-MM-DD, 한국 시각) 만든 change — 기본 오늘")
    g.add_argument("--since", help="그날부터 오늘까지")
    ap.add_argument("--via", default="채팅,음성", help="받은 곳 갈래(쉼표) — 기본 채팅,음성")
    ap.add_argument("--apply", action="store_true", help="장부에 넣는다(없으면 보이기만)")
    ap.add_argument("--snapshot", help="(시험) 스냅숏 경로")
    ap.add_argument("--repos", help="(시험) repos.json 경로")
    a = ap.parse_args(argv)
    today = dt.datetime.now(KST).date()
    if a.since:
        d0 = dt.date.fromisoformat(a.since)
        dates = {(d0 + dt.timedelta(days=i)).isoformat() for i in range((today - d0).days + 1)}
    else:
        dates = {a.date or today.isoformat()}
    vias = {v.strip() for v in a.via.split(",") if v.strip()}
    bad = vias - set(textutil.VIAS)
    if bad:
        print("모르는 갈래: %s (고를 수 있는 것: %s)" % (", ".join(sorted(bad)), " · ".join(textutil.VIAS)), file=sys.stderr)
        return 2
    snap = load_json(a.snapshot or config.SNAPSHOT_FILE, None) or {}
    if not snap.get("changes"):
        print("스냅숏이 없거나 비었음: %s" % (a.snapshot or config.SNAPSHOT_FILE), file=sys.stderr)
        return 3
    repos = {r["short"]: r for r in config.load_repos(a.repos)}
    found, skipped = candidates(snap, repos, dates, vias)
    print("대상 날짜 %s · 받은 곳 %s · 스냅숏 %s" % (", ".join(sorted(dates)), "·".join(sorted(vias)), snap.get("generatedAt")))
    n_add = 0
    with ActionsLock():
        data = load_json(config.requests_file(), {}) or {}
        data.setdefault("version", 1)
        reqs = data.setdefault("requests", {})
        for sent, key, prop, p, where in found:
            code, msg, rid, item = reqledger.plan(reqs, prop, [key], origin="backfill")
            if code:
                print("  %-52s 건너뜀 — %s" % (key, msg))
                continue
            if item is not None:
                reqs[rid] = item
                n_add += 1
            print("  %-52s %-22s %s  (%s)" % (key, p["source"] or "-", msg, where))
        if a.apply and n_add:
            save_json(config.requests_file(), data)
    for key, why in skipped:
        if not why.startswith("받은 곳"):
            print("  %-52s 건너뜀 — %s" % (key, why))
    print("넣을 것 %d · 받은 곳이 다른 change %d · %s" % (n_add, sum(1 for _, w in skipped if w.startswith("받은 곳")),
                                                   ("장부에 넣음 — " + config.requests_file()) if a.apply and n_add
                                                   else "바꾸지 않음(--apply 로 넣음)" if n_add else "넣을 것 없음"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
