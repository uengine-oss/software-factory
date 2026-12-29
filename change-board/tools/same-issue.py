#!/usr/bin/env python3
"""(change 보드 v1.15) 같은 이슈 판정 — 들어온 요청 · 지난 change 가 결국 예전 change 와 같은 문제인지 모델이 판단한다.

  same-issue.py --request-file <글> [--title "…"] [--repo notes] [--days 180] [--key <이미 만든 change key>]
        새 요청(오케스트레이터가 new-change.sh 전에 부름) → 표준 출력에 JSON 한 덩이:
        {"status":"ok","follows":{"key","kind","confidence","why"}|null,"newChangeArgs":[…],"matches":[…],"candidates":N,…}
        follows = 가장 확신 높은 same-problem · same-request(confidence ≥ 0.7) — new-change.sh 에 newChangeArgs 를 그대로 붙인다.
        --key 를 주면 이미 만든 change 를 판정한다(그 change 와 그보다 늦게 만든 change 는 후보에서 뺌 — 결과는 set-follows.py 로 적는다).
  same-issue.py --scan [--since 2026-11-01] [--until …] [--repo notes] [--apply] [--out <파일>]
        지난 change 를 이슈 묶음으로 나눈다(모델 한 번 — 많으면 저장소마다). 기본은 보기만(마크다운 표 + JSON 파일),
        --apply 면 같은 이슈 장부(follows.json)에 적는다(source judge — proposal 줄 · 오케스트레이터 줄은 건드리지 않음).

「같은 이슈」는 모델이 판단한다 — 이 도구는 낱말 · 정규식 · 유사도로 정하지 않는다. 후보는 구조로만 거른다(만든 때 · 저장소).
kind: same-problem(같은 증상 · 결함이 다시 — 고친 것이 안 됐거나 되돌아감) · same-request(같은 것을 다시 요청 · 같은 요청을 고쳐 다시 냄)
→ 재작업. related(같은 영역의 새 요구) → 재작업이 아님(기록만).
후보: 통계 장부(people.json — 보드에서 빠진 것도 365일)의 change 가운데 최근 N일(기본 180) — key · 제목 · 유형 · 단계 · 만든 때 · 끝난 때 ·
요청 앞 400자(스냅숏 request > 작업 트리 · 주 체크아웃 · archive 폴더의 proposal 「## 요청」 > 「## Why」 > 버린 change 흔적).
헤드리스 Claude: `claude -p --model <SAME_ISSUE_MODEL, 기본 opus> --restricted --tools "" --permission-mode dontAsk --strict-mcp-config
--no-session-persistence --output-format json`(도구 없음 · 프롬프트는 표준 입력 · 비밀값이 든 환경 변수는 넘기지 않음).
회차 폴더(프롬프트 · 답): ~/.cache/change-board/same-issue-runs/<시각>-<종류>/(SAME_ISSUE_RUNS_DIR 로 바꿈).
시험: SAME_ISSUE_CLAUDE(가짜 명령 — 셸 낱말로 나눔) · SAME_ISSUE_TIMEOUT(초) · SAME_ISSUE_NOW(초) · CHANGEBOARD_STATE_DIR.
종료 코드: 0 됨 · 1 판단 못 함(모델 실패 · 시간 초과 · JSON 깨짐) · 2 인자.
"""
import argparse
import datetime as dt
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "collector"))
from changeboard import config, issues, judge, people, textutil, walls  # noqa: E402
from changeboard.core import iso, to_epoch  # noqa: E402

KST = dt.timezone(dt.timedelta(hours=9))
ASK = judge.Asker("SAME_ISSUE", "same-issue-runs")       # 모델 부르기 · 회차 폴더 — 영향 판정(tools/impact.py)과 함께 쓴다
MODEL = ASK.model
THRESHOLD = 0.7
DAYS = 180
REQUEST_CHARS = 400
SCAN_MAX = 160               # 한 번에 넘기는 후보 수 — 넘으면 저장소마다 나눠 부름
NEW_TIMEOUT = 600
SCAN_TIMEOUT = 1800
UNSURE = "판단 못 함"


def kst_text(t):
    return dt.datetime.fromtimestamp(t, KST).strftime("%Y-%m-%d %H:%M") if t else ""


def fail(msg, rd=None, code=1):
    print(json.dumps({"status": UNSURE, "error": msg, "runDir": rd}, ensure_ascii=False))
    print("같은 이슈: %s — %s" % (UNSURE, msg), file=sys.stderr)
    return code


# ---- 후보 -------------------------------------------------------------------------------------------

def parse_day(s, end=False):
    try:
        d = dt.datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=KST)
    except ValueError:
        raise SystemExit("날짜는 YYYY-MM-DD: %s" % s)
    return (d + dt.timedelta(days=1)).timestamp() - 1 if end else d.timestamp()


def candidates(since, until=None, repo=None, exclude=None):
    """→ (후보 목록, 통계 항목 {key: e}). 통계 장부의 change(이름 맞추기 · 같은 이슈 장부까지 적용) 가운데 만든 때가 범위 안인 것.
    exclude = 판정하는 change 자신(그 change 와 그보다 늦게 만든 change 는 뺀다)."""
    led = people.load_ledger()
    follows = issues.load_follows()
    ents = {e["key"]: e for e in people.all_entries(led, follows=follows)}
    docs, _snap = issues.load_docs()
    mix = walls.Walls(config.load_repos())                    # (v1.30) 고객 비공개 저장소의 글은 다른 저장소 판정에 넣지 않는다
    if exclude:
        cut = to_epoch((ents.get(exclude) or {}).get("createdAt"))
        until = min(until, cut - 1) if (until and cut) else (cut - 1 if cut else until)
    out = []
    for key, e in sorted(ents.items(), key=lambda kv: (to_epoch(kv[1].get("createdAt")) or 0, kv[0])):
        t = to_epoch(e.get("createdAt")) or to_epoch(e.get("firstResultAt")) or to_epoch(e.get("endedAt"))
        if t is not None and (t < since or (until and t > until)):
            continue
        if repo and key.split("/")[0] != repo:
            continue
        if exclude and key == exclude:
            continue
        if not mix.same_room(key, exclude or repo):
            continue
        c = {"key": key, "title": issues.one_line(e.get("title") or key, 160), "type": e.get("type") or "", "stage": e.get("stage") or "",
             "createdAt": kst_text(to_epoch(e.get("createdAt"))), "endedAt": kst_text(to_epoch(e.get("endedAt"))),
             "request": docs.request(key, REQUEST_CHARS)}
        if e.get("follows") and e.get("followsKind") != "related":
            c["follows"] = e["follows"]
        out.append(c)
    return out, ents


# ---- 모델에게 물을 글 ----------------------------------------------------------------------------------

RULES = """## 판단 기준(뜻으로 본다 — 낱말이 겹친다고 같은 이슈가 아니다)
- same-problem: 같은 증상 · 결함이 다시 나타났다(고친 것이 안 됐거나 되돌아감 · 같은 원인의 같은 불편).
- same-request: 같은 것을 다시 요청했다(이미 요청했거나 만든 것을 다시 · 같은 요청을 고쳐 다시 냄 · 버린 요청을 다시 냄).
- related: 같은 화면 · 기능 영역의 새 요구다(같은 문제가 아님 — 재작업이 아니다).
- 위 셋이 아니면 넣지 않는다. 확신(confidence)은 0~1 — 글만으로 확실하면 0.9 이상, 그럴듯하지만 글이 모자라면 0.5~0.7.
- why 는 한국어 한 줄(무엇이 같은지 — 증상 · 요청 내용으로). 개인 연락처 · 비밀값은 쓰지 않는다."""


def new_prompt(req, title, repo, cands, days):
    return """당신은 change 보드(요청 1건 = OpenSpec change 1건) 오케스트레이터를 돕는 판정자입니다.
새로 들어온 요청이 지난 change 와 「같은 이슈」인지 판단합니다. 같은 이슈로 다시 온 요청은 재작업으로 셉니다.

%(rules)s

## 새 요청
- 제목: %(title)s
- 저장소: %(repo)s
- 글:
%(req)s

## 지난 change(최근 %(days)d일 · %(n)d개 — key · 제목 · 유형 · 단계 · 만든 때 · 끝난 때 · 요청 앞부분 · 이미 고치는 change)
%(cands)s

## 답
아래 꼴의 JSON 하나만(설명 없이). key 는 위 목록에 있는 것만. 같은 이슈가 없으면 빈 목록:
{"matches": [{"key": "<지난 change key>", "kind": "same-problem|same-request|related", "confidence": 0.0, "why": "한국어 한 줄"}]}
""" % {"rules": RULES, "title": title or "(없음)", "repo": repo or "(정하지 않음)", "req": req, "days": days, "n": len(cands),
       "cands": json.dumps(cands, ensure_ascii=False, indent=0)}


def scan_prompt(cands, since_txt):
    return """당신은 change 보드(요청 1건 = OpenSpec change 1건)의 판정자입니다. 지난 change 들을 「이슈 묶음」으로 나눕니다.
같은 이슈가 여러 change 로 다시 들어온 것을 찾아 재작업률을 바르게 세려는 것입니다.

%(rules)s

## 묶음 만들기
- 묶음 = 같은 이슈인 change 들. root(뿌리) = 묶음에서 가장 먼저 만든 change, members = 뒤에 온 change(각각 kind · confidence · why).
- 혼자인 change 는 쓰지 않는다. related 만 있는 것도 members 에 넣을 수 있다(kind related — 재작업으로 세지 않음).
- 한 change 는 한 묶음에만. members 는 root 보다 늦게 만든 것만. 「follows」가 있는 change 는 이미 그 key 를 고친다고 적힌 것이다(참고).

## 지난 change(%(since)s 부터 · %(n)d개 — key · 제목 · 유형 · 단계 · 만든 때 · 끝난 때 · 요청 앞부분 · 이미 고치는 change)
%(cands)s

## 답
아래 꼴의 JSON 하나만(설명 없이). key 는 위 목록에 있는 것만:
{"groups": [{"root": "<key>", "summary": "묶음 한 줄 요약(한국어)", "members": [{"key": "<key>", "kind": "same-problem|same-request|related", "confidence": 0.0, "why": "한국어 한 줄"}]}]}
""" % {"rules": RULES, "since": since_txt, "n": len(cands), "cands": json.dumps(cands, ensure_ascii=False, indent=0)}


def clean_match(m, known):
    """모델이 낸 판정 하나 → (다듬은 것, None) 또는 (None, 까닭). 모양만 본다."""
    if not isinstance(m, dict):
        return None, "꼴이 틀림"
    key = str(m.get("key") or "").strip()
    if key not in known:
        return None, "목록에 없는 key(%s)" % issues.one_line(key, 60)
    kind = issues.kind_of(m.get("kind"))
    if not kind:
        return None, "모르는 kind(%s)" % issues.one_line(m.get("kind"), 30)
    try:
        conf = max(0.0, min(1.0, float(m.get("confidence"))))
    except (TypeError, ValueError):
        return None, "confidence 가 숫자가 아님"
    why = issues.one_line(textutil.mask(str(m.get("why") or "")))
    return {"key": key, "kind": kind, "confidence": round(conf, 3), "why": why}, None


# ---- 새 요청 ----------------------------------------------------------------------------------------

def run_new(a):
    t = ASK.now()
    try:
        with open(os.path.expanduser(a.request_file), encoding="utf-8", errors="replace") as f:
            req = f.read()
    except OSError as e:
        print("요청 글 파일을 읽지 못함: %s(%s)" % (a.request_file, type(e).__name__), file=sys.stderr)
        return 2
    req = textutil.mask(req.strip())[:6000]
    if not req and not a.title:
        print("요청 글이 비었음", file=sys.stderr)
        return 2
    cands, _ = candidates(t - a.days * 86400, repo=a.repo, exclude=a.key)
    rd = ASK.run_dir("new", t)
    if not cands:
        out = {"status": "ok", "follows": None, "newChangeArgs": [], "matches": [], "candidates": 0, "runDir": rd,
               "note": "후보가 없음(최근 %d일%s)" % (a.days, " · " + a.repo if a.repo else "")}
        judge.save(rd, "result.json", out)
        print(json.dumps(out, ensure_ascii=False))
        return 0
    prompt = new_prompt(req, issues.one_line(a.title, 200), a.repo, cands, a.days)
    judge.save(rd, "prompt.md", prompt)
    ok, text, meta = ASK.ask(prompt, rd, NEW_TIMEOUT)
    judge.save(rd, "answer.json", {"ok": ok, "meta": meta, "answer": (text or "")[:40000]})
    if not ok:
        return fail(meta.get("error") or "모델 실패", rd)
    res = judge.json_from(text)
    if res is None or not isinstance(res.get("matches"), list):
        return fail("답에 matches JSON 이 없음", rd)
    known = {c["key"] for c in cands}
    matches, dropped = [], []
    for m in res["matches"]:
        c, why = clean_match(m, known)
        if c:
            matches.append(c)
        else:
            dropped.append(why)
    matches.sort(key=lambda m: -m["confidence"])
    pick = next((m for m in matches if m["kind"] in issues.REWORK_KINDS and m["confidence"] >= a.threshold), None)
    args = ["--follows", pick["key"], "--follows-kind", pick["kind"], "--follows-why", pick["why"]] if pick else []
    out = {"status": "ok", "follows": pick, "newChangeArgs": args, "matches": matches, "dropped": dropped, "candidates": len(cands),
           "threshold": a.threshold, "model": MODEL, "runDir": rd, "cost": meta.get("total_cost_usd")}
    judge.save(rd, "result.json", out)
    print(json.dumps(out, ensure_ascii=False))
    if pick:
        print("같은 이슈: %s · %s · %.2f — %s" % (pick["key"], issues.KIND_KO[pick["kind"]], pick["confidence"], pick["why"]), file=sys.stderr)
    else:
        print("같은 이슈 없음(문턱 %.2f) — 판정 %d개" % (a.threshold, len(matches)), file=sys.stderr)
    return 0


# ---- 훑기 ------------------------------------------------------------------------------------------

def clean_groups(res, cands, threshold):
    """모델이 낸 묶음 → (묶음 목록, 메모). 한 change 는 한 묶음에만, members 는 뿌리보다 늦게 만든 것만(모양만 본다)."""
    by = {c["key"]: c for c in cands}
    created = lambda k: by[k]["createdAt"] or ""      # noqa: E731
    used, groups, notes = set(), [], []
    for g in res.get("groups") or []:
        if not isinstance(g, dict):
            notes.append("꼴이 틀린 묶음")
            continue
        root = str(g.get("root") or "").strip()
        if root not in by:
            notes.append("목록에 없는 뿌리(%s)" % issues.one_line(root, 60))
            continue
        if root in used:
            notes.append("뿌리가 다른 묶음에 이미 있음(%s)" % root)
            continue
        ms = []
        for m in g.get("members") or []:
            c, why = clean_match(m, by)
            if not c:
                notes.append("%s: %s" % (root, why))
                continue
            if c["key"] == root or c["key"] in used or any(x["key"] == c["key"] for x in ms):
                notes.append("%s: 겹친 change(%s)" % (root, c["key"]))
                continue
            if created(c["key"]) and created(root) and created(c["key"]) < created(root):
                notes.append("%s: 뿌리보다 먼저 만든 change(%s) — 뺌" % (root, c["key"]))
                continue
            c["apply"] = c["confidence"] >= threshold
            ms.append(c)
        if not ms:
            continue
        ms.sort(key=lambda m: (created(m["key"]), m["key"]))
        used.add(root)
        used.update(m["key"] for m in ms)
        groups.append({"root": root, "title": by[root]["title"], "summary": issues.one_line(textutil.mask(str(g.get("summary") or ""))),
                       "members": [dict(m, title=by[m["key"]]["title"], stage=by[m["key"]]["stage"]) for m in ms]})
    groups.sort(key=lambda g: (-len(g["members"]), created(g["root"])))
    return groups, notes


def md_table(groups, cands, since_txt):
    esc = lambda s: str(s or "").replace("|", "\\|")   # noqa: E731
    lines = ["# 같은 이슈 묶음(%s 부터 · change %d개 · 묶음 %d개)" % (since_txt, len(cands), len(groups)), "",
             "| 묶음(뿌리) | 뒤에 온 change | kind | 확신 | 까닭 |", "|---|---|---|---|---|"]
    for g in groups:
        for i, m in enumerate(g["members"]):
            head = "**%s**<br>%s" % (esc(g["root"]), esc(g["title"])) if i == 0 else "″"
            lines.append("| %s | %s<br>%s | %s | %.2f%s | %s |" % (head, esc(m["key"]), esc(m["title"]), issues.KIND_KO[m["kind"]], m["confidence"],
                                                                 "" if m["apply"] else "(문턱 아래)", esc(m["why"])))
    if not groups:
        lines.append("| (없음) | | | | |")
    return "\n".join(lines)


def run_scan(a):
    t = ASK.now()
    since = parse_day(a.since) if a.since else t - a.days * 86400
    until = parse_day(a.until, end=True) if a.until else None
    since_txt = a.since or kst_text(since)[:10]
    cands, ents = candidates(since, until, repo=a.repo)
    rd = ASK.run_dir("scan", t)
    if len(cands) < 2:
        print("후보가 %d개 — 묶을 것이 없음" % len(cands))
        return 0
    chunks = [cands]
    if len(cands) > SCAN_MAX:                                  # 많으면 저장소마다(그래도 많으면 앞에서부터 잘라) 나눠 부름
        by_repo = {}
        for c in cands:
            by_repo.setdefault(c["key"].split("/")[0], []).append(c)
        chunks = [v[i:i + SCAN_MAX] for v in by_repo.values() for i in range(0, len(v), SCAN_MAX) if len(v) > 1]
    groups, notes, metas = [], [], []
    for i, ch in enumerate(chunks):
        prompt = scan_prompt(ch, since_txt)
        judge.save(rd, "prompt-%d.md" % (i + 1), prompt)
        ok, text, meta = ASK.ask(prompt, rd, SCAN_TIMEOUT)
        judge.save(rd, "answer-%d.json" % (i + 1), {"ok": ok, "meta": meta, "answer": (text or "")[:80000]})
        metas.append(meta)
        if not ok:
            return fail(meta.get("error") or "모델 실패", rd)
        res = judge.json_from(text)
        if res is None or not isinstance(res.get("groups"), list):
            return fail("답에 groups JSON 이 없음", rd)
        g, n = clean_groups(res, ch, a.threshold)
        groups += g
        notes += n
    table = md_table(groups, cands, since_txt)
    out = {"status": "ok", "since": since_txt, "candidates": len(cands), "groups": groups, "notes": notes, "threshold": a.threshold,
           "model": MODEL, "calls": len(chunks), "cost": sum((m.get("total_cost_usd") or 0) for m in metas) or None, "runDir": rd,
           "at": iso(t)}
    if a.apply:
        out["applied"] = apply_groups(groups, ents, t)
    path = a.out or os.path.join(rd, "scan.json")
    judge.save(os.path.dirname(os.path.abspath(path)), os.path.basename(path), out)
    judge.save(rd, "scan.md", table)
    print(table)
    if notes:
        print("\n메모: " + " · ".join(notes))
    print("\nJSON: %s%s" % (path, (" · 장부에 씀 %d · 건너뜀 %d" % (len(out["applied"]["wrote"]), len(out["applied"]["skipped"]))) if a.apply else
                            " · 보기만(장부에 쓰려면 --apply)"))
    return 0


def apply_groups(groups, ents, t):
    """묶음 → 같은 이슈 장부(source judge). 문턱 아래 · proposal 줄이 있는 change · 오케스트레이터 · 조사 채택 줄은 건드리지 않는다."""
    wrote, skipped = [], []

    def put(data):
        for g in groups:
            for m in g["members"]:
                k = m["key"]
                cur = issues._clean(k, data.get(k)) if k in data else None
                if not m["apply"]:
                    skipped.append([k, "문턱 아래"])
                elif (ents.get(k) or {}).get("followsFrom") == "proposal":
                    skipped.append([k, "proposal 에 고치는 change 줄이 있음"])
                elif cur and cur["source"] != "judge":
                    skipped.append([k, "%s 가 단 줄이 있음" % cur["source"]])
                else:
                    data[k] = issues.entry(g["root"], m["kind"], m["why"], "same-issue.py", iso(t), "judge", m["confidence"])
                    wrote.append(k)
    issues.update(put)
    return {"wrote": wrote, "skipped": skipped}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="same-issue.py", description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split("\n\n", 1)[1])
    ap.add_argument("--request-file", help="새 요청 글 파일")
    ap.add_argument("--title", default="", help="새 요청 제목(선택)")
    ap.add_argument("--repo", help="후보를 이 저장소 약칭의 change 로만(구조 거르기)")
    ap.add_argument("--days", type=int, default=DAYS, help="후보 기간(만든 때 기준, 기본 180일)")
    ap.add_argument("--key", help="(새 요청) 이미 만든 change 를 판정할 때 그 key — 자신과 그보다 늦은 change 는 후보에서 뺀다")
    ap.add_argument("--scan", action="store_true", help="지난 change 를 이슈 묶음으로 나눈다")
    ap.add_argument("--since", help="(--scan) 이 날부터(YYYY-MM-DD, 기본 --days)")
    ap.add_argument("--until", help="(--scan) 이 날까지(YYYY-MM-DD)")
    ap.add_argument("--apply", action="store_true", help="(--scan) 같은 이슈 장부(follows.json)에 적는다")
    ap.add_argument("--out", help="(--scan) 결과 JSON 파일(기본 회차 폴더의 scan.json)")
    ap.add_argument("--threshold", type=float, default=THRESHOLD, help="확신 문턱(기본 0.7)")
    a = ap.parse_args(argv)
    if a.scan == bool(a.request_file):
        ap.error("--request-file <글> 또는 --scan 가운데 하나")
    if a.key and not issues.KEY_RE.match(a.key):
        ap.error("--key 는 <저장소 약칭>/<change 이름>")
    if a.days < 1:
        ap.error("--days 는 1 이상")
    if a.repo and a.repo not in {r["short"] for r in config.load_repos()}:
        ap.error("모르는 저장소 약칭: %s" % a.repo)
    try:
        return run_scan(a) if a.scan else run_new(a)
    except issues.BrokenLedger as e:
        print(str(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
