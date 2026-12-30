#!/usr/bin/env python3
"""change 보드 수집기 — 한 번 돈다(launchd 가 1분마다 부름).

  python3 collector/collect.py              모으기 → <상태 폴더>/snapshot.json → (바뀌었으면) 새 시트
  python3 collector/collect.py --no-sheet   시트에 쓰지 않음
  python3 collector/collect.py --gh-now     GitHub 5분 주기를 무시하고 지금 읽음
  python3 collector/collect.py --print      모은 change 목록을 화면에
  python3 collector/collect.py --dry-run    「받은 사건」을 어떻게 처리할지만 보임(읽기만 — 시트 · 저장소 · PR 은 그대로)
  python3 collector/collect.py --dry-run --simulate accept <약칭>/<이름> [글]
                                            그 사건이 왔다고 치고 할 일을 보임(누가 검사는 건너뜀)

  python3 collector/collect.py link-request --fp <지문> --key <저장소 약칭>/<change 이름> [--key <key2>]…
  python3 collector/collect.py link-request --fp <지문> --key <key1>,<key2>
  python3 collector/collect.py link-request --fp <지문> --fail "<까닭>"
  python3 collector/collect.py link-request --fp <지문> --key <key> --add
                                            (v1.3) 대시보드 새 요청(inbox 의 propose 줄 fp)을 만든 change 에 잇는다 —
                                            다음 회차에 그 줄의 처리 결과가 「change 만듦 — <key>」(또는 「실패: <까닭>」)로 바뀐다.
                                            (v1.4) 한 요청을 change 여럿으로 나눴으면 --key 를 되풀이하거나 쉼표로 —
                                            「change 만듦 — <key1> · <key2>」. 저장소 미정(auto) 요청도 같은 명령.
                                            --add 는 이미 이은 key 뒤에 덧붙임(new-change.sh --event-fp 가 씀 — 하나씩 만들며 이을 때).
                                            상태 파일은 CHANGEBOARD_STATE_DIR(기본 <작업 공간>/.change-board/state)의 requests.json.

  python3 collector/collect.py add-request --proposal <proposal.md> --key <약칭>/<이름> [--key …] [--requester <이름>] [--id <번호>]
                                            [--origin new-change|backfill] [--dry-run]
                                            (v1.20) 채팅 · 음성 요청(--event-fp 없이 만든 change)을 같은 requests.json 에 번호 열쇠로 남긴다 —
                                            원문 · 받은 때 · 받은 곳은 그 proposal 「## 요청」에서 읽고(음성은 받은 곳의 V-번호, 채팅은
                                            C-MMDD-NN — 같은 날 같은 글이면 같은 번호에 key 를 덧붙임), 다음 회차에 시트 「요청」 탭에 보인다.
                                            new-change.sh 가 change 를 만든 뒤 부른다. 이미 다른 요청에 이은 key 는 건너뜀(종료 코드 0).

  python3 collector/collect.py stats [--json]
                                            (v1.13) 마지막 스냅숏의 사람 · 유형 · 재작업 · 검수자 평가 · 영상 통계를 화면에(읽기만 —
                                            시트 · 저장소 · 상태 파일을 바꾸지 않음). --json 은 스냅숏의 stats · reviewers 그대로.

  python3 collector/collect.py throughput [--repo <약칭>] [--json] [--live]
                                            (v1.21) 처리 현황 — 일별(최근 14일) · 주별(최근 8주) 구현 끝 · 재검수 · 검수 · 버림 ·
                                            홍보 게시 · 홍보 안 함 · 검수된 것의 유형별(읽기만). --live 는 스냅숏 대신 지금 장부로 바로.

  「받은 사건」 처리(accept · drop · hold · unhold · feedback · propose(v1.4 key auto = 저장소 미정) · approve)는 시트를 쓰는 보통 회차(launchd)에서만 한다.
  --no-sheet 수동 실행은 PR · 저장소를 건드리지 않는다.
"""
import argparse
import os
import sys
import warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from changeboard import config  # noqa: E402
from changeboard.runner import Log, run_once  # noqa: E402


def link_main(argv):
    """(v1.3) link-request — 시트 · 저장소는 건드리지 않고 이 맥의 requests.json 에만 쓴다."""
    from changeboard import events
    ap = argparse.ArgumentParser(prog="collect.py link-request", description="새 요청(propose) 줄을 만든 change 에 잇기")
    ap.add_argument("--fp", required=True, help="inbox.jsonl 의 propose 줄 fp(행 지문)")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--key", action="append",
                   help="만든 change 의 key(<저장소 약칭>/<change 이름>) — 여럿이면 되풀이하거나 쉼표로(v1.4)")
    g.add_argument("--fail", help="만들지 않은 까닭(처리 결과가 「실패: <까닭>」)")
    ap.add_argument("--add", action="store_true",
                    help="(v1.4) 이미 이은 key 뒤에 덧붙임(덮어쓰지 않음) — 한 요청에서 change 를 하나씩 만들며 이을 때")
    a = ap.parse_args(argv)
    if a.add and not a.key:
        ap.error("--add 는 --key 와만")
    code, msg = events.link_request(a.fp, key=a.key, fail=a.fail, add=a.add)
    print(msg, file=sys.stderr if code else sys.stdout)
    return code


def add_request_main(argv):
    """(v1.20) add-request — 채팅 · 음성 요청을 요청 장부(requests.json)에. 시트 · 저장소는 건드리지 않는다."""
    from changeboard import reqledger
    ap = argparse.ArgumentParser(prog="collect.py add-request", description="채팅 · 음성 요청을 요청 장부에 남기기(시트 「요청」 탭)")
    ap.add_argument("--proposal", required=True, help="만든 change 의 proposal.md(「## 요청」 의 원문 · 받은 때 · 받은 곳을 읽음)")
    ap.add_argument("--key", action="append", required=True, help="만든 change 의 key(<저장소 약칭>/<change 이름>) — 여럿이면 되풀이하거나 쉼표로")
    ap.add_argument("--requester", help="요청자 이름(없으면 채팅 · PO 요청은 PO)")
    ap.add_argument("--id", help="요청 번호(C-MMDD-NN 등) — 앞서 남긴 요청에 key 를 덧붙일 때")
    ap.add_argument("--origin", default="new-change", choices=reqledger.ORIGINS, help="누가 넣었나(기록만)")
    ap.add_argument("--dry-run", action="store_true", help="넣지 않고 무엇을 넣을지만")
    a = ap.parse_args(argv)
    try:
        with open(a.proposal, encoding="utf-8") as f:
            proposal = f.read()
    except OSError as e:
        print("proposal 을 읽지 못함: %s" % e, file=sys.stderr)
        return 2
    code, msg, _ = reqledger.add(proposal, a.key, requester=a.requester, rid=a.id, origin=a.origin, dry_run=a.dry_run)
    print(msg, file=sys.stderr if code else sys.stdout)
    return code


def stats_main(argv):
    """(v1.13) stats — 마지막 스냅숏(snapshot.json)의 통계를 읽어 보이기만 한다."""
    import json
    from changeboard import people
    from changeboard.sheet import load_json
    ap = argparse.ArgumentParser(prog="collect.py stats", description="사람 · 유형 · 재작업 · 검수자 평가 · 영상 통계(읽기만)")
    ap.add_argument("--json", action="store_true", help="스냅숏의 stats · reviewers 를 JSON 그대로")
    a = ap.parse_args(argv)
    snap = load_json(config.SNAPSHOT_FILE, None) or {}
    if "stats" not in snap:
        print("스냅숏에 통계가 없음 — 수집기 v0.13(약속 1.13) 이 한 번 돈 뒤에 다시", file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps({"generatedAt": snap.get("generatedAt"), "stats": snap["stats"], "reviewers": snap.get("reviewers") or []},
                         ensure_ascii=False, indent=1))
        return 0
    print("스냅숏 %s · change %d건(보드에서 빠진 것 포함)" % (snap.get("generatedAt"), len(snap["stats"])))
    print(people.summary(snap["stats"], snap.get("reviewers") or []))
    return 0


def throughput_main(argv):
    """(v1.21) throughput — 처리 현황(일별 · 주별)을 화면에. 읽기만(시트 · 저장소 · 상태 파일을 바꾸지 않음)."""
    import json
    import time
    from changeboard import issues, people, queues, throughput
    from changeboard.sheet import load_json
    ap = argparse.ArgumentParser(prog="collect.py throughput", description="처리 현황 — 일별 · 주별(읽기만)")
    ap.add_argument("--json", action="store_true", help="스냅숏의 throughput 그대로")
    ap.add_argument("--repo", help="이 저장소 약칭(notes · web · board …)의 사건만 다시 셈")
    ap.add_argument("--live", action="store_true",
                    help="스냅숏 대신 지금 장부(people.json · stages.json · qa.json · events.json)로 바로 셈(수집기가 아직 옛 판일 때)")
    a = ap.parse_args(argv)
    if a.live:
        ents = people.all_entries(people.load_ledger(), people.Names(), follows=issues.load_follows())
        evs = list(((load_json(config.events_file(), {}) or {}).get("processed") or {}).values())
        tp = throughput.build(ents, people.load_history(), queues.load(queues.QA), evs, time.time())
    else:
        tp = (load_json(config.SNAPSHOT_FILE, None) or {}).get("throughput")
        if not tp:
            print("스냅숏에 처리 현황이 없음 — 수집기 v0.21(약속 1.21) 이 한 번 돈 뒤에 다시(지금 장부로 바로 보려면 --live)", file=sys.stderr)
            return 1
    if a.json:
        print(json.dumps(tp, ensure_ascii=False, indent=1))
        return 0
    print(throughput.summary(tp, repo=a.repo))
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["link-request"]:
        return link_main(argv[1:])
    if argv[:1] == ["add-request"]:
        return add_request_main(argv[1:])
    if argv[:1] == ["stats"]:
        return stats_main(argv[1:])
    if argv[:1] == ["throughput"]:
        return throughput_main(argv[1:])
    ap = argparse.ArgumentParser(description="change 보드 수집기")
    ap.add_argument("--no-sheet", action="store_true")
    ap.add_argument("--gh-now", action="store_true")
    ap.add_argument("--print", action="store_true", dest="show")
    ap.add_argument("--repos", help="repos.json 경로")
    ap.add_argument("--dry-run", action="store_true", help="받은 사건을 어떻게 처리할지만 보임")
    ap.add_argument("--simulate", nargs="+", metavar=("종류", "KEY"),
                    help="--dry-run 과 함께: 종류 key [글] 사건 하나가 왔다고 치고 보임")
    a = ap.parse_args(argv)
    repos = config.load_repos(a.repos)
    if a.simulate and not a.dry_run:
        ap.error("--simulate 는 --dry-run 과 함께만")
    if a.dry_run:
        from changeboard import events
        sim = None
        if a.simulate:
            if len(a.simulate) < 2:
                ap.error("--simulate 종류 key [글]")
            sim = (a.simulate[0], a.simulate[1], " ".join(a.simulate[2:]))
        return events.dry_run(repos, simulate=sim)
    res = run_once(repos, use_sheet=not a.no_sheet, force_gh=a.gh_now, log=Log(echo=a.show))
    if res is None:
        return 0
    if a.show:
        for c in res["changes"]:
            pr = c.get("pr") or {}
            print("%-12s %-55s %s %s" % (c["stage"], c["key"], ("#%s" % pr["number"]) if pr.get("number") else "",
                                        ",".join(c.get("sources") or [])))
        print("총 %d건 · %.2f초 · 시트 %s" % (len(res["changes"]), res["took"], "연결됨(주소 숨김)" if res.get("sheetUrl") else "-"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
