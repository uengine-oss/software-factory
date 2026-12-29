#!/usr/bin/env python3
"""(change 보드 v1.15) 같은 이슈 장부(follows.json)를 손으로 고친다 — 이미 만든 change · archive 된 change 처럼 proposal 을 고칠 수 없을 때.

  python3 tools/set-follows.py --list                        장부 · proposal 의 고치는 change · 이슈 묶음(뿌리)을 목록으로
  python3 tools/set-follows.py <key> <고치는 key> --kind same-problem|same-request|related --why "<한 줄 까닭>" [--by <이름>]
                                                             <key> 가 <고치는 key> 와 같은 이슈라고 적는다(source orchestrator)
  python3 tools/set-follows.py --clear <key>                 장부에서 그 줄을 지운다(모델 판정 · 조사 채택 줄도)

kind: same-problem(같은 증상 · 결함이 다시 — 고친 것이 안 됐거나 되돌아감) · same-request(같은 것을 다시 요청 · 같은 요청을 고쳐 다시 냄)
→ 재작업으로 센다. related(같은 영역의 새 요구) → 기록만. 「같은 이슈인지」는 사람 · 모델이 정한다(tools/same-issue.py) — 이 도구는 꼴만 본다.
차례: proposal 「## 요청」의 `- 고치는 change:` 줄이 이 장부보다 앞선다. 사슬이 돌게 되는 줄 · 꼴이 틀린 key 는 거절(종료 코드 2),
장부 파일이 깨졌으면 덮어쓰지 않는다(종료 코드 1). 파일: CHANGEBOARD_STATE_DIR(기본 <상태 폴더>)의 follows.json.
다음 수집 회차(1분 안)에 보드 · 시트 「통계」에 보인다.
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "collector"))

from changeboard import issues, people  # noqa: E402
from changeboard.core import iso  # noqa: E402


def show():
    led = issues.load_follows(log=lambda m: print(m, file=sys.stderr))
    pl = people.load_ledger()
    ents = people.all_entries(pl, follows=led)
    by = {e["key"]: e for e in ents}
    rows = []
    for e in ents:
        if e.get("follows"):
            src = e.get("followsFrom") or ""
            rows.append((e["key"], e["follows"], issues.KIND_KO.get(e.get("followsKind")) or "후속 change", src, e.get("followsWhy") or "",
                         "" if e.get("root") or e.get("related") or e["follows"] in by else "(고치는 change 가 통계에 없음)"))
    for k, v in sorted(led.items()):
        if k not in by:
            rows.append((k, v["follows"], issues.KIND_KO.get(v["kind"]), v["source"] + "(통계에 아직 없음)", v.get("why") or "", ""))
    for r in sorted(rows):
        print("%-48s → %-44s %-8s %-12s %s %s" % r)
    roots = [e for e in ents if e.get("issue")]
    print()
    print("이슈 묶음 %d개(뿌리 · 뒤에 온 change · 묶음 재작업 · 난제)" % len(roots))
    for e in sorted(roots, key=lambda x: -x["issue"]["rework"]):
        i = e["issue"]
        print("  %s — 뒤에 온 %d(%s) · 재작업 %d%s" % (e["key"], len(i["members"]), ", ".join(i["members"]), i["rework"],
                                                 (" · 난제: " + " / ".join(i["hard"])) if i["hard"] else ""))
    print("장부 %d줄 — %s" % (len(led), issues.follows_file()))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="set-follows.py", description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split("\n\n", 1)[1])
    ap.add_argument("key", nargs="?")
    ap.add_argument("follows", nargs="?")
    ap.add_argument("--kind")
    ap.add_argument("--why", default="")
    ap.add_argument("--by", default="오케스트레이터")
    ap.add_argument("--clear", metavar="KEY")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args(argv)
    if a.list or (not a.key and not a.clear):
        return show()
    try:
        if a.clear:
            if a.key:
                ap.error("--clear 는 key 하나만")
            gone = issues.update(lambda d: d.pop(a.clear, None))
            print(("지움: %s" % a.clear) if gone is not None else ("장부에 줄이 없음: %s" % a.clear))
            return 0
        if not a.follows:
            ap.error("<key> <고치는 key> 둘이 필요")
        for k in (a.key, a.follows):
            if not issues.KEY_RE.match(k):
                print("꼴이 틀린 key: %s — <저장소 약칭>/<change 이름>" % k, file=sys.stderr)
                return 2
        if a.key == a.follows:
            print("자기 자신을 고칠 수 없음: %s" % a.key, file=sys.stderr)
            return 2
        kind = issues.kind_of(a.kind)
        if not kind:
            print("--kind 는 same-problem · same-request · related 가운데 하나", file=sys.stderr)
            return 2
        why = issues.one_line(a.why)
        if not why:
            print("--why 에 까닭 한 줄이 필요", file=sys.stderr)
            return 2
        pl = (people.load_ledger().get("changes") or {})

        def put(data):
            led = {k: v for k, v in ((k, issues._clean(k, v)) for k, v in data.items()) if v}
            if kind in issues.REWORK_KINDS:
                def parent_of(k):
                    if k == a.key:
                        return a.follows
                    p = (pl.get(k) or {}).get("follows")
                    if p:
                        return p
                    v = led.get(k)
                    return v["follows"] if v and v["kind"] in issues.REWORK_KINDS else None
                if issues.would_cycle(a.key, a.follows, parent_of):
                    return "cycle"
            data[a.key] = issues.entry(a.follows, kind, why, issues.one_line(a.by, 40), iso(time.time()), "orchestrator")
            return "ok"
        res = issues.update(put)
    except issues.BrokenLedger as e:
        print(str(e), file=sys.stderr)
        return 1
    if res == "cycle":
        print("사슬이 돌게 됨: %s → %s … → %s — 거절" % (a.key, a.follows, a.key), file=sys.stderr)
        return 2
    prop = (pl.get(a.key) or {}).get("follows")
    print("%s → %s · %s · %s" % (a.key, a.follows, issues.KIND_KO[kind], why))
    if prop and prop != a.follows:
        print("주의: proposal 에 「- 고치는 change: %s」 줄이 있어 그 줄이 이긴다(장부 줄은 kind · 까닭만 쓰이지 않음)" % prop, file=sys.stderr)
    for k in (a.key, a.follows):
        if k not in pl:
            print("참고: %s 는 아직 통계(people.json)에 없음 — 수집기가 보면 그때 셈" % k, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
