#!/usr/bin/env python3
"""그로스 해킹 실습 도구 — 병합된 기능을 홍보하고, 사용자 반응을 분석하고, 개선안의 승인을 받고, 개선 효과를 측정한다.

    python3 change-board/loop/loop.py due [--line | --json]           지금 할 실습 작업 확인(--line 은 작업이 있을 때만 한 줄로 표시)
    python3 change-board/loop/loop.py after-merge <key> [--skip]      병합된 기능의 홍보 글 작성 시작(--skip 은 홍보하지 않음)
    python3 change-board/loop/loop.py read [--app service] [--source practice]   사용자 반응 분석 보고서를 받아 저장
    python3 change-board/loop/loop.py check <개선안 번호>             개선안이 보고서의 근거와 맞는지 검사
    python3 change-board/loop/loop.py ask <개선안 번호>               검사를 통과한 개선안의 승인을 사람에게 요청
    python3 change-board/loop/loop.py accepted <개선안 번호> [--change <key>]    승인 여부 확인 후 승인된 개선안과 change(작업 카드) 연결
    python3 change-board/loop/loop.py compare <개선안 번호> [--since 날짜]       병합 후 같은 항목을 측정해 개선 효과 확인
    python3 change-board/loop/loop.py page [--open]                   결과 화면을 웹브라우저에서 볼 HTML 파일 하나로 저장
    python3 change-board/loop/loop.py status                          그로스 해킹 실습의 진행 상태 확인

- 이 도구는 모델을 부르지 않는다. 홍보 글과 개선안은 growth-loop 스킬을 읽은 에이전트가 쓴다.
- 사람이 승인 요청에서 승인하기 전에는 change 를 만들지 않는다. 답이 없으면 아무 일도 시작하지 않는다.
- 쓰는 곳은 <설치 폴더>/.change-board/loop 뿐이다. 진행 기록(ledger.jsonl)은 덧붙이기만 한다.
- 자료의 꼴은 templates/company/contracts 에 있다. 끝 코드: 0 됨 · 1 하지 않음(이유를 알림) · 2 인자가 틀림.
"""
import argparse
import contextlib
import datetime as dt
import glob
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import webbrowser

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.path.dirname(HERE)
ROOT = os.path.dirname(BOARD)
TEMPLATES = os.path.join(ROOT, "templates", "company")
sys.path[:0] = [os.path.join(BOARD, "collector"), os.path.join(TEMPLATES, "contracts")]
import check as contract  # noqa: E402  templates/company/contracts/check.py
from changeboard import config, filelock, queues  # noqa: E402
from changeboard.core import iso, to_epoch  # noqa: E402
from changeboard.sheet import load_json, save_json  # noqa: E402

HOME = os.path.join(ROOT, ".change-board", "loop")
PAGE = os.path.join(HOME, "result.html")
GROWTH = os.path.join(BOARD, "growth", "growth.mjs")
PRACTICE_HEAD = "(연습용 기록을 근거로 한 요청)"
SOURCE_KO = {"real": "실제 기록", "practice": "연습용 기록"}
DECIDED = ("higher", "lower", "no-clear-difference")     # 한 번 정하면 바꾸지 않는 판정
VERDICT_KO = {"unknown": "아직 모름", "higher": "목표 행동을 마친 비율이 더 높아요", "lower": "목표 행동을 마친 비율이 더 낮아요",
              "no-clear-difference": "차이를 확인하지 못했어요", "broken-split": "두 화면을 본 사람 수가 한쪽으로 치우쳐 결과를 판단하지 않았어요"}
# 지금 할 일의 이름 → 감시 줄에 쓰는 문장(몇 건 · 무엇). 이름은 growth-loop 스킬의 「감시 줄」 표와 같다.
DUE = {"홍보할 기능": "아직 홍보하지 않은 기능이 %d건 있어요(%s)",
       "멈춘 홍보 글": "작성을 시작한 홍보 글 %d건이 아직 검수 요청 전이에요(%s)",
       "끝낼 홍보 요청": "대시보드에서 받은 홍보 요청 중 마무리할 요청이 %d건 있어요(%s)",
       "답이 온 개선안": "승인 요청에 답이 온 개선안이 %d건 있어요(%s)",
       "구현할 개선안": "승인됐지만 아직 구현을 시작하지 않은 개선안이 %d건 있어요(%s)",
       "효과를 측정할 개선안": "병합이 끝나 효과를 측정할 개선안이 %d건 있어요(%s)"}
STATE_KO = {"draft": "쓰는 중", "asked": "답을 기다림", "accepted": "승인", "declined": "거절"}
LIFT, MIN_DAYS = 0.07, 7                                 # 시험 없이 견줄 때 알아보려는 차이 · 최소 날수
STALE_HOURS = 1                                          # 쓰기 시작하고 이만큼 지나도 글이 올라오지 않으면 다시 알림


class Stop(Exception):
    """하지 않는 이유 — 사람이 읽을 글."""


def today():
    return iso(time.time())[:10]


# ---------------------------------------------------------------- 학습용 회사 · 설정
def company():
    with open(os.path.join(TEMPLATES, "company.json"), encoding="utf-8") as f:
        return json.load(f)


def project(**want):
    """company.json 의 제품 하나 — project(short="sample-service") · project(id="site"). 없으면 None."""
    return next((p for p in company()["projects"] if all(p[k] == v for k, v in want.items())), None)


def folder(p):
    return os.path.join(ROOT, "company", p["dir"])


def registered():
    """보드에 올라 있는 학습용 저장소의 약칭."""
    try:
        on_board = {r["short"] for r in config.load_repos()}
    except (OSError, ValueError, KeyError):
        return set()
    return on_board & {p["short"] for p in company()["projects"]}


def auto_write(value=None):
    """글 자동 작성이 켜져 있나. 기본은 꺼짐. 값을 주면 바꾼다(install/company.py auto)."""
    path = os.path.join(HOME, "settings.json")
    if value is not None:
        save_json(path, {"autoWrite": bool(value)})
    return (load_json(path, {}) or {}).get("autoWrite") is True


# ---------------------------------------------------------------- 장부 — 덧붙이기만 한다
def ledger():
    try:
        with open(os.path.join(HOME, "ledger.jsonl"), encoding="utf-8") as f:
            return [json.loads(x) for x in f if x.strip()]
    except OSError:
        return []


def lines(kind, ref=None, source=None):
    return [r for r in ledger() if r["kind"] == kind and ref in (None, r["ref"]) and source in (None, r["source"])]


def note(kind, ref, source=None, data=None, cycle=None):
    """장부에 한 줄. 새 병합은, 지금 바퀴에서 이미 반응을 읽었으면 다음 바퀴를 연다."""
    rows = ledger()
    now = cycle or max([r["cycle"] for r in rows] or [1])
    if kind == "merged" and any(r["cycle"] == now and r["kind"] in ("reported", "proposed", "accepted") for r in rows):
        now += 1
    row = {"v": "loop-ledger/1", "at": iso(time.time()), "cycle": now, "kind": kind, "ref": ref, "source": source, "data": data}
    wrong = contract.check(row)
    if wrong:
        raise Stop("진행 기록을 저장할 수 없는 형식이에요: " + " / ".join(wrong))
    with open(os.path.join(HOME, "ledger.jsonl"), "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row


# ---------------------------------------------------------------- 보드가 아는 것(읽기만)
def board():
    """→ {key: {"stage", "title", "end": merged · dropped · None, "at"}} — 수집기가 남긴 사건과 스냅숏에서."""
    out = {}
    try:
        with open(config.inbox_file(), encoding="utf-8") as f:
            for text in f:
                with contextlib.suppress(ValueError, AttributeError):
                    d = json.loads(text)
                    merged = d.get("kind") == "accept" and str(d.get("result") or "").startswith(("병합됨", "archive 됨"))
                    dropped = d.get("kind") in ("drop", "reject") and d.get("status") == "버림"
                    if merged or dropped:
                        out[d["key"]] = {"stage": None, "title": "", "end": "merged" if merged else "dropped", "at": d.get("at")}
    except OSError:
        pass
    for c in (load_json(config.SNAPSHOT_FILE, {}) or {}).get("changes") or []:
        e = out.setdefault(c["key"], {"end": None, "at": None})
        e.update(stage=c.get("stage"), title=c.get("title") or "")
        if not e["end"] and e["stage"] in ("종료", "버림"):          # 채팅으로 병합해 사건 줄이 없는 것
            e.update(end="merged" if e["stage"] == "종료" else "dropped", at=c.get("archivedAt") or c.get("updatedAt"))
    return out


def promo_key(key):
    """기능 change 의 알릴 글을 올리는 웹사이트 change — sample-service/rest-days → sample-site/promo-rest-days."""
    return "%s/promo-%s" % (project(id=company()["loop"]["site"])["short"], key.partition("/")[2])


def sync():
    """보드가 이미 아는 일을 장부에 옮긴다: 글이 검수로 올라옴 · 게시됨 · 게시하지 않음 · 승인했지만 그만둠."""
    now = board()
    for row in lines("merged"):
        ref = promo_key(row["ref"])
        have, seen = {r["kind"] for r in ledger() if r["ref"] == ref}, now.get(ref) or {}
        if "promo-published" in have:
            continue
        if "promo-drafted" not in have and (seen.get("end") == "merged" or seen.get("stage") in ("검수 대기", "병합 실패")):
            note("promo-drafted", ref, cycle=row["cycle"])
        if seen.get("end") == "merged":                                # 버린 뒤 다시 시켜 게시한 것도
            note("promo-published", ref, cycle=row["cycle"])
        elif seen.get("end") and "promo-declined" not in have:
            note("promo-declined", ref, cycle=row["cycle"])
    for p in proposals():
        if p["change"] and (now.get(p["change"]) or {}).get("end") == "dropped" and not lines("declined", p["change"]):
            note("declined", p["change"], p["source"])


# ---------------------------------------------------------------- 지금 할 일
def due():
    """→ [{"what", "ref", "title"}]. 보드에서 뺀 회사의 일은 묻지 않는다."""
    shorts, now, out = registered(), board(), []
    if not shorts:
        return out
    done = {r["ref"]: r for r in lines("merged")}
    qa = queues.load(queues.QA)
    add = lambda what, ref, title: out.append({"what": what, "ref": ref, "title": title or ref})  # noqa: E731
    for key, e in now.items():
        p = project(short=key.partition("/")[0])
        if e["end"] != "merged" or not p or not p["promote"] or p["short"] not in shorts:
            continue
        if (queues.marketing_of(qa, key) or {}).get("status") == queues.QS_SKIPPED:      # PO 가 대시보드에서 「홍보 안 함」을 고른 것
            continue
        if key not in done:
            add("홍보할 기능", key, e["title"])
        elif not any(r["ref"] == promo_key(key) for r in ledger()) and time.time() - to_epoch(done[key]["at"]) > STALE_HOURS * 3600:
            add("멈춘 홍보 글", key, e["title"])
    for key in done:                                                   # 「마케팅 · 홍보」 단추로 시킨 글이 게시됐거나 버려졌는데 질문 큐는 아직 열려 있음
        q, end = queues.marketing_of(qa, key), now.get(promo_key(key)) or {}
        if q and q.get("status") in queues.QA_OPEN and end.get("end") and (to_epoch(end["at"]) or 0) >= (to_epoch(q.get("at")) or 0):
            add("끝낼 홍보 요청", key, "%s · %s" % (q["id"], "홍보 글이 게시됐어요. 요청에 처리 결과를 남겨요" if end["end"] == "merged" else "홍보 글을 버렸어요. 요청을 못 함으로 마무리해요"))
    asks = queues.load(queues.ASKS)["items"]
    for p in proposals():
        if p["state"] == "asked" and (asks.get(p["ask"]) or {}).get("answer") not in (None, queues.WAIT):
            add("답이 온 개선안", p["id"], p["title"])
        elif p["state"] == "accepted" and not p["change"]:
            add("구현할 개선안", p["id"], p["title"])
        elif p["state"] == "accepted" and (now.get(p["change"]) or {}).get("end") == "merged" and time_to_compare(p):
            add("효과를 측정할 개선안", p["id"], p["title"])
    return out


def time_to_compare(p):
    """아직 재지 않았거나, 지난번에 모자라다고 한 날수가 지났나."""
    last = (lines("compared", p["change"]) or [None])[-1]
    if not last:
        return True
    d = last["data"]
    return d["verdict"] == "unknown" and d["need"] is not None and time.time() >= to_epoch(last["at"]) + max(1, d["need"]["days"]) * 86400


def show_due(as_line=False, as_json=False):
    items = due()
    if as_json:
        print(json.dumps({"auto": auto_write(), "due": items}, ensure_ascii=False))
    elif as_line and items:
        kinds = list(dict.fromkeys(x["what"] for x in items))
        said = [DUE[k] % (sum(x["what"] == k for x in items), ", ".join(x["ref"] for x in items if x["what"] == k)) for k in kinds]
        if {"홍보할 기능", "멈춘 홍보 글"} & set(kinds):
            said.append("홍보 글 자동 작성은 켜져 있어요" if auto_write() else "홍보 글 자동 작성은 꺼져 있어 요청할 때만 초안을 써요")
        print("루프: " + ". ".join(said) + ".")
    elif not as_line:
        print("\n".join("%s · %s · %s" % (x["what"], x["ref"], x["title"]) for x in items) if items else "지금 진행할 실습 작업은 없어요.")


# ---------------------------------------------------------------- ① 병합 → 알릴 글
def after_merge(key, skip=False):
    p, e = project(short=key.partition("/")[0]), board().get(key) or {}
    if not p or not p["promote"]:
        raise Stop("%s 는 홍보 대상 제품의 저장소에 속한 change 가 아니에요" % key)
    if e.get("end") != "merged":
        raise Stop("%s 는 아직 병합되지 않았어요" % key)
    first, ref = not lines("merged", key), promo_key(key)
    if first:
        note("merged", key)
    if skip:
        if any(r["ref"] == ref for r in ledger()):
            raise Stop("이미 홍보 글을 올렸거나 홍보 여부를 정한 기능이에요: " + ref)
        note("promo-declined", ref)
        print("홍보하지 않기로 기록했어요: " + key)
        return
    name = key.partition("/")[2]
    print("홍보할 기능: %s (%s)" % (e.get("title") or name, key) if first else "이미 홍보 글 작성을 시작한 기능이에요: %s" % key)
    print("  홍보 글을 올릴 change  %s" % ref)
    print("  홈페이지 홍보 글을 작성할 폴더   %s" % folder(project(id=company()["loop"]["site"])))
    print("  홍보 근거를 적을 파일  promo/%s.json" % name)
    for d in sorted(glob.glob(os.path.join(folder(p), "openspec", "changes", "archive", "*-" + name))):
        print("  기능 구현 내용을 확인할 폴더      %s" % d)


# ---------------------------------------------------------------- ② 반응 읽기
def growth(*args):
    """반응 모으기 도구를 부른다 → 그 도구가 낸 JSON."""
    node = shutil.which("node")
    if not node:
        raise Stop("학습용 회사를 켤 때 쓴 Node 가 필요해요")
    r = subprocess.run([node, GROWTH] + [str(a) for a in args], capture_output=True, encoding="utf-8", errors="replace", timeout=300)
    try:
        if not r.returncode:
            return json.loads(r.stdout)
    except ValueError:
        pass
    raise Stop("방문 기록 수집 도구의 %s 실행 결과를 받지 못했어요. %s" % (args[0], (r.stderr or r.stdout).strip()[-400:]))


def report_path(rid, full=False):
    return os.path.join(HOME, "reports", rid + (".full.json" if full else ".json"))


def report(rid, full=False):
    return load_json(report_path(rid, True), None) if full and os.path.isfile(report_path(rid, True)) else load_json(report_path(rid), None)


def get_report(app, source, since=None):
    """growth-report/1 하나를 받는다. 초안이 가리키는 번호라서 앞의 보고서와 겹치면 다음 분의 번호를 쓴다."""
    r = growth("report", "--app", app, "--source", source, "--full", *(["--since", since] if since else []))
    wrong = contract.check(r)
    if wrong or r["app"] != app or r["source"] != source:
        raise Stop("보고서가 정해진 형식이나 요청한 분석 대상과 맞지 않아요: " + (" / ".join(wrong[:3]) or "요청한 제품 %s · 기록 종류 %s 와 일치하지 않아요" % (app, source)))
    at = dt.datetime.strptime(r["id"][2:15], "%Y%m%dT%H%M")
    while os.path.exists(report_path(r["id"])):
        at += dt.timedelta(minutes=1)
        r["id"] = "g-%s-%s-%s" % (at.strftime("%Y%m%dT%H%M"), app, source)
    return r


def save_report(r):
    """지도의 칸을 모두 담은 것은 화면이, 많은 칸 다섯만 담은 것은 에이전트가 읽는다."""
    save_json(report_path(r["id"], True), r)
    small = json.loads(json.dumps(r))
    for m in (m for page in small["pages"] for m in page["maps"]):
        m.pop("spots", None)
        for k in ("moves", "clicks"):
            m[k] = sorted(m[k], key=lambda c: -c[2])[:5]
    for k in ("path", "journey"):                                          # 그림에만 쓴다. 개선안의 근거는 findings 뿐이다
        small.pop(k, None)
    save_json(report_path(r["id"]), small)


def settle(r):
    """시험마다 약속과 판정을 한 번만 적는다 → 사람에게 알릴 글.

    - 처음 읽을 때의 약속(목표 · 사람 수 · 날수 · 시작한 날)과 다르면 그 시험은 보고서에서 뺀다.
    - 이미 정한 시험이면, 기록이 더 모였어도 그때의 결과로 바꿔 넣는다.
    """
    said = []
    for e in list(r["experiments"]):
        ref = e["id"]
        found = [f for f in r["findings"] if f["kind"] == "experiment" and f["ref"] == ref]
        promise = {k: e[k] for k in ("goal", "perVariant", "minDays", "startedOn")}
        started, decided = lines("started", ref, r["source"]), lines("decided", ref, r["source"])
        if not started:
            note("started", ref, r["source"], promise)
        elif started[0]["data"] != promise:
            r["experiments"].remove(e)
            r["findings"] = [f for f in r["findings"] if f not in found]
            said.append("두 화면의 효과를 비교하는 「%s」 시험은 시작 후 조건이 바뀌어 분석에서 제외했어요. growth.plan.json 에서 새 이름으로 다시 시작해 주세요." % e["label"])
            continue
        if decided:
            d = decided[0]["data"]
            then = report(d["report"]) or {"experiments": [], "findings": []}
            old = next((x for x in then["experiments"] if x["id"] == ref), {})
            e.update({k: v for k, v in old.items() if k != "state"})        # 결과는 그때의 것, 진행 중인지 끝냈는지는 지금의 것
            for f in found:
                old = next((x for x in then["findings"] if x["kind"] == "experiment" and x["ref"] == ref), {"text": "처음 확정한 시험 결과예요."})
                f.update({k: v for k, v in old.items() if k != "id"}, verdict=d["verdict"], numbers=d["numbers"], need=None)
            said.append("두 화면의 효과를 비교하는 「%s」 시험은 결과를 이미 확정했어요(%s). 당시 결과를 그대로 보여 줘요." % (e["label"], decided[0]["at"][:10]))
    return said


def read(app, source):
    r = get_report(app, source)
    said = settle(r)
    save_report(r)
    note("reported", r["id"], source)
    for f in r["findings"]:
        if f["kind"] == "experiment" and f["verdict"] in DECIDED and not lines("decided", f["ref"], source):
            note("decided", f["ref"], source, {"report": r["id"], "verdict": f["verdict"], "numbers": f["numbers"]})
    print("%s · %s ~ %s · %d명" % (SOURCE_KO[source], r["period"]["from"], r["period"]["to"], r["visitors"]))
    for f in r["findings"]:
        print("  %s %s%s" % (f["id"], f["text"], "".join(" " + c for c in f["caution"])))
    for x in said:
        print("  ! " + x)
    print("사용자 반응 분석 보고서     %s" % report_path(r["id"]))
    print("다음 개선안을 작성할 파일  %s" % proposal_path(next_id()))
    return r


# ---------------------------------------------------------------- ③ 초안 → 검사 → 사람
def proposal_path(pid):
    return os.path.join(HOME, "proposals", pid + ".json")


def proposals():
    found = [load_json(p, None) for p in sorted(glob.glob(os.path.join(HOME, "proposals", "P-*.json")))]
    return [p for p in found if p and not contract.check(p)]


def proposal(pid):
    p = load_json(proposal_path(pid), None) if re.fullmatch(r"P-\d{4}-\d{2}", pid) else None
    if not isinstance(p, dict) or p.get("id") != pid:
        raise Stop("개선안을 읽지 못했어요: " + (proposal_path(pid) if pid.startswith("P-") else pid + ". 개선안 번호는 P-MMDD-NN 형식이에요"))
    return p


def next_id():
    day = "P-%s-" % today()[5:].replace("-", "")
    used = [int(os.path.basename(p)[7:9]) for p in glob.glob(os.path.join(HOME, "proposals", day + "??.json"))]
    return "%s%02d" % (day, max(used or [0]) + 1)


def spots(r, goal):
    """보고서에서 다시 잴 수 있는 자리 → [(자리 이름, 본 사람, 마친 사람)]. 시험이면 지금 화면(A)의 수도 그 화면의 자리다."""
    done = {s["id"]: s["visitors"] for s in r["funnel"] if s["step"] == "goal"}
    out = [("page:" + e["page"], e["variants"][0]["seen"], e["variants"][0]["done"]) for e in r["experiments"] if e["goal"] == goal]
    out += [("page:" + p["id"], p["visitors"], min(done[goal], p["visitors"])) for p in r["pages"] if goal in done]
    if goal == r["primaryGoal"]:
        for name in dict.fromkeys(c["id"] for c in r["channels"]):       # 글마다 따로 세지 않고 온 곳마다 합친다 — 글을 더 쓰면 글 번호가 달라진다
            rows = [c for c in r["channels"] if c["id"] == name]
            out.append(("channel:" + name, sum(c["visitors"] for c in rows), sum(c["done"] for c in rows)))
    return out


def spot_of(r, goal, before):
    return next((name for name, seen, done in spots(r, goal) if (seen, done) == (before["seen"], before["done"])), None)


def problems(p):
    """초안을 사람에게 올리면 안 되는 이유들. 꼴 · 근거 번호 · 숫자 · 연습용 표시 · 적용의 근거 · 다시 잴 값."""
    wrong = contract.check(p)
    if wrong:
        return wrong
    for rid in dict.fromkeys([e["report"] for e in p["evidence"]] + [p["measure"]["before"]["report"]]):
        r = report(rid)
        if not r:
            wrong.append("보고서를 찾을 수 없어요: " + rid)
            continue
        wrong += contract.proposal_problems(dict(p, evidence=[e for e in p["evidence"] if e["report"] == rid]), r)
    before, where = p["measure"]["before"], project(short=p["repo"])
    r = report(before["report"])
    if r and not spot_of(r, p["measure"]["goal"], before):
        wrong.append("measure.before: 방문자 %d명 · 목표 행동을 마친 사람 %d명과 일치하는 항목이 보고서에 없어요. 두 화면 비교 시험의 기존 화면(A), 제품 화면, 방문 경로 중 하나의 숫자를 그대로 적어 주세요. 같은 방문 경로의 홍보 글은 합산해요" % (before["seen"], before["done"]))
    if p["request"].startswith(PRACTICE_HEAD) != (p["source"] == "practice"):
        wrong.append("request: 연습용 기록에 근거한 요청에만 첫머리에 「%s」을 붙여 주세요" % PRACTICE_HEAD)
    if not where:
        wrong.append("repo: 학습용 회사의 저장소가 아니에요")
    elif p["kind"] == "promotion" and (where["id"] != company()["loop"]["site"] or not p["promotion"]):
        wrong.append("promotion: 웹사이트 저장소를 지정하고 홍보 대상과 내용을 적어 주세요")
    if (p["measure"]["how"] == "experiment") != bool(p["measure"]["experiment"]):
        wrong.append("measure: 두 화면을 비교하는 시험으로 효과를 측정할 때만 시험 이름을 적어 주세요")
    return list(dict.fromkeys(wrong))


def must_pass(p):
    wrong = problems(p)
    if wrong:
        raise Stop("%s 승인 요청을 보낼 수 없어요. 다음 내용을 고쳐 주세요.\n  - %s" % (p["id"] if isinstance(p.get("id"), str) else "개선안", "\n  - ".join(wrong)))


def facts(p):
    """근거 항목의 글 — 보고서에 적힌 그대로."""
    return [next(f["text"] for f in report(e["report"])["findings"] if f["id"] == e["finding"]) for e in p["evidence"]]


def ask_body(p):
    m, where = p["measure"], project(short=p["repo"])
    how = "방문자를 절반씩 나눠 서로 다른 화면을 보여 주고 결과를 비교해요(시험 이름 %s)." % m["experiment"] if m["how"] == "experiment" else "개선 전과 후의 결과를 비교해요. 그사이 다른 이유로 결과가 달라졌을 수도 있어요."
    out = ["- 무엇을: 아래 개선안을 %s의 새 요청으로 등록해요." % where["title"],
           "- 왜: " + p["why"],
           "- 영향(어디가 바뀌나): 승인하면 아래 요청 내용 그대로 작업 카드를 만들어요. 구현 결과는 검수할 때 다시 확인해요. 답하지 않으면 작업을 시작하지 않아요.",
           "- 되돌리는 법: 거절하면 작업을 시작하지 않아요. 승인한 뒤에도 작업 카드를 반려하거나 버릴 수 있어요.",
           "", "**요청**", ""] + ["> " + x for x in p["request"].splitlines()]
    if p["promotion"]:
        out += ["", "**홍보 대상** " + p["promotion"]["audience"], "", "**홍보할 내용** " + p["promotion"]["message"]]
    out += ["", "**근거** (%s · %s)" % (SOURCE_KO[p["source"]], ", ".join(dict.fromkeys(e["report"] for e in p["evidence"]))), ""] + ["- " + x for x in facts(p)]
    out += ["", "**이 기록으로 알 수 없는 것**", ""] + ["- " + x for x in p["unknowns"]]
    return "\n".join(out + ["", "**개선 효과 측정 방법** " + how, ""])


def ask(pid):
    p = proposal(pid)
    must_pass(p)
    if p["state"] != "draft":
        raise Stop("이미 승인을 요청한 개선안이에요: %s %s" % (pid, p["ask"] or ""))
    with tempfile.TemporaryDirectory() as tmp:
        body = os.path.join(tmp, "ask.md")
        with open(body, "w", encoding="utf-8") as f:
            f.write(ask_body(p))
        # 고를 안 · 추천 · 「되돌릴 수 있음」 표시를 붙이지 않는다. 그 표시가 있는 물음만 답 없이 진행되므로, 이것은 사람이 답할 때까지 기다린다.
        number = ask_tool("new", "--kind", "decide", "--from", "그로스 해킹 실습", "--body-file", body,
                          "--title", "개선안 승인 요청%s · %s" % ("(연습용 기록)" if p["source"] == "practice" else "", p["title"]))
    p.update(state="asked", ask=number)
    save_json(proposal_path(pid), p)
    note("proposed", pid, p["source"])
    print("개선안 %s 의 승인을 요청했어요(승인 요청 %s). 사람이 답할 때까지 기다려요." % (pid, number))


def ask_tool(*args):
    r = subprocess.run([sys.executable, os.path.join(BOARD, "tools", "ask.py")] + list(args), capture_output=True, encoding="utf-8", errors="replace", timeout=60)
    if r.returncode:
        raise Stop("승인 요청을 처리하지 못했어요: " + (r.stderr or r.stdout).strip()[-400:])
    return r.stdout.strip()


def accepted(pid, change=None):
    """승인 요청의 답을 읽는다. 승인이면 초안의 글로 change 를 만들게 하고, 만든 change 를 잇는다."""
    p = proposal(pid)
    if p["state"] not in ("asked", "accepted"):
        raise Stop("개선안 %s 의 승인 여부를 확인할 수 없어요(현재 상태: %s)" % (pid, p["state"]))
    a = queues.load(queues.ASKS)["items"].get(p["ask"]) or {}
    if p["state"] == "asked":
        if a.get("answer") == queues.CANCELLED:
            save_json(proposal_path(pid), dict(p, state="draft", ask=None))
            raise Stop("승인 요청 %s 가 취소됐어요. 개선안을 다시 작성 중인 상태로 바꿨어요." % p["ask"])
        if a.get("answer") not in queues.DECISION_KO:
            raise Stop("승인 요청 %s 에 아직 답이 없어요. 사람이 승인 여부를 정할 때까지 작업을 시작하지 않아요." % p["ask"])
        if a["answer"] != "승인" or a.get("via") not in ("dashboard", "chat"):
            save_json(proposal_path(pid), dict(p, state="declined"))
            note("declined", pid, p["source"])
            finish_ask(p, "change 를 만들지 않았어요")
            print("승인 요청의 답은 %s 예요. 작업을 시작하지 않아요.%s" % (a["answer"], " 남긴 의견: %s\n수정해서 진행하려면 새 번호로 개선안을 작성해 주세요." % a["answerText"] if a.get("answerText") else ""))
            return
        p["state"] = "accepted"
        save_json(proposal_path(pid), p)
        note("accepted", pid, p["source"])
    if not change:
        if p["change"]:
            print("이미 개선안과 연결된 change: " + p["change"])
            return
        path = os.path.join(HOME, "requests", pid + ".txt")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(p["request"] + "\n")
        print("개선안이 승인됐어요. 요청 원문은 그대로 쓰고, 구현 계획(proposal 본문)을 작성한 뒤 실행해 주세요.\n")
        print("bash .claude/tools/change/new-change.sh --repo %s --name <영문-이름> \\\n  --title %s \\\n  --request-file %s --proposal-file <해석.md> \\\n  --source %s --po-request"
              % tuple(shlex.quote(x) for x in (folder(project(short=p["repo"])), p["title"], path, "사용자 반응 분석 · 개선안 %s · 근거 보고서 %s" % (pid, p["evidence"][0]["report"]))))
        print("\nchange 를 만든 뒤 개선안과 연결해 주세요: python3 change-board/loop/loop.py accepted %s --change %s/<영문-이름>" % (pid, p["repo"]))
        return
    if not re.fullmatch(re.escape(p["repo"]) + r"/[a-z0-9-]+", change) or p["change"] not in (None, change):
        raise Stop("개선안과 연결할 수 없는 change 예요: %s%s" % (change, ". 이미 연결된 change: " + p["change"] if p["change"] else ". %s/<이름> 형식이어야 해요" % p["repo"]))
    if p["change"] != change:
        save_json(proposal_path(pid), dict(p, change=change))
        finish_ask(p, "개선안으로 change 를 만들었어요: " + change)
    print("개선안과 change 를 연결했어요: %s → %s. 병합되면 compare 로 개선 효과를 측정해요." % (pid, change))


def finish_ask(p, result):
    with contextlib.suppress(Stop):              # 이미 처리 결과를 적은 요청이면 그대로 둔다
        ask_tool("done", p["ask"], "--result", result)


# ---------------------------------------------------------------- ④ 병합된 뒤 다시 재기
def compare(pid, since=None):
    p = proposal(pid)
    end = board().get(p["change"] or "") or {}
    if p["state"] != "accepted" or end.get("end") != "merged":
        raise Stop("개선안 %s 로 만든 change 가 아직 병합되지 않았어요" % pid)
    last = (lines("compared", p["change"]) or [None])[-1]
    if last and last["data"]["verdict"] in DECIDED:
        raise Stop("개선 효과를 이미 판단했어요(%s): %s" % (last["at"][:10], VERDICT_KO[last["data"]["verdict"]]))
    m = p["measure"]
    app = project(id=report(m["before"]["report"])["app"])
    d = by_experiment(p, app) if m["how"] == "experiment" else before_after(p, app, since or (day_after(end["at"]) if p["source"] == "real" else None))
    if not last or last["data"] != d:
        note("compared", p["change"], p["source"], d)
    print("%s · %s" % (p["title"], VERDICT_KO[d["verdict"]]))
    print("  방문자 중 목표 행동을 마친 사람: 개선 전 %d명 중 %d명 · 개선 후 %d명 중 %d명(%s)" % (d["before"]["seen"], d["before"]["done"], d["after"]["seen"], d["after"]["done"], SOURCE_KO[p["source"]]))
    if d["verdict"] == "unknown":
        print("  " + ("개선 효과를 판단하려면 방문 기록 %d명분과 관찰 기간 %d일이 더 필요해요." % (d["need"]["perVariant"], d["need"]["days"]) if d["need"] else "판단에 필요한 기록이 모이기 전에 시험을 끝내서 개선 효과를 알 수 없어요." if d["how"] == "experiment" else "개선 전 방문 기록이 부족해서 더 기다려도 개선 효과를 비교할 수 없어요."))
    if d["how"] == "before-after":
        print("  서로 다른 시기를 비교한 결과예요. 제품 개선 외에 계절이나 홍보의 영향으로 결과가 달라졌을 수도 있어요.")


def day_after(at):
    """바꾼 날에는 앞 화면을 본 사람이 섞여 있다. 실제 기록은 그다음 날부터 센다."""
    return (dt.date.fromisoformat(str(at)[:10]) + dt.timedelta(days=1)).isoformat()


def by_experiment(p, app):
    """나눠 보인 시험의 두 안. 판정은 read 가 한 번만 정한다."""
    r = read(app["id"], p["source"])
    f = next((f for f in r["findings"] if f["kind"] == "experiment" and f["ref"] == p["measure"]["experiment"]), None)
    if not f:
        raise Stop("「%s」 시험이 보고서에 없어요. growth.plan.json 에서 해당 이름으로 두 화면을 비교하는 시험을 시작했는지 확인해 주세요." % p["measure"]["experiment"])
    n = f["numbers"]
    return {"proposal": p["id"], "how": "experiment", "verdict": f["verdict"], "numbers": n, "need": f["need"],
            "before": {"report": r["id"], "seen": n["aSeen"], "done": n["aDone"]}, "after": {"report": r["id"], "seen": n["bSeen"], "done": n["bDone"]}}


def before_after(p, app, since):
    """시험 없이 바꾼 것 — 초안에 적어 둔 앞의 값과, 바꾼 뒤 같은 자리의 값."""
    m, before = p["measure"], p["measure"]["before"]
    old = report(before["report"])
    if since and since > today():
        raise Stop("개선 내용을 적용한 다음 날(%s)부터 효과를 측정해요. 그때 다시 실행해 주세요." % since)
    r = get_report(app["id"], p["source"], since)
    spot = spot_of(old, m["goal"], before)
    seen, done = next(((s, d) for name, s, d in reversed(spots(r, m["goal"])) if name == spot), (0, 0))
    if p["source"] == "practice" and not since and all(r[k] == old[k] for k in ("period", "visitors", "channels")):
        raise Stop("연습용 기록이 개선 전과 같아요. 연습용 기록을 지우고 새로 만든 뒤 개선 효과를 측정해 주세요(growth.mjs wipe · practice).")
    settle(r)
    save_report(r)
    same = [e["perVariant"] for e in old["experiments"] if e["goal"] == m["goal"]]
    rate = min(0.9, max(0.01, before["done"] / max(1, before["seen"])))
    need = same[0] if same else growth("need", "--baseline", "%.4f" % rate, "--lift", LIFT)["perVariant"]
    j = growth("judge", "--before", "%d,%d" % (before["seen"], before["done"]), "--after", "%d,%d" % (seen, done),
               "--need", need, "--days", r["period"]["days"], "--min-days", MIN_DAYS)
    return {"proposal": p["id"], "how": "before-after", "verdict": j["verdict"], "numbers": j["numbers"], "need": j["need"],
            "before": before, "after": {"report": r["id"], "seen": seen, "done": done}}


# ---------------------------------------------------------------- ⑤ 결과 화면 · 상태
def steps(r, mine):
    """그로스 해킹 한 바퀴의 다섯 칸. state: done 됨 · you 사람이 정할 차례 · wait 아직."""
    rows, now = ledger(), board()
    cycle = max([x["cycle"] for x in rows if x["ref"] == r["id"]] or [1])
    merged = [x["ref"] for x in rows if x["cycle"] == cycle and x["kind"] == "merged"]
    promo = {x["ref"]: x["kind"] for x in rows if x["cycle"] == cycle and x["kind"].startswith("promo-")}       # 뒤의 줄이 지금 상태
    out = [("기능 만들기", "done", (now.get(merged[-1]) or {}).get("title") or merged[-1]) if merged else ("기능 만들기", "wait", "아직 만든 기능이 없어요")]
    shown, drafted = [k for k, v in promo.items() if v == "promo-published"], [k for k, v in promo.items() if v == "promo-drafted"]
    if drafted:
        out.append(("홍보", "you", "게시 여부를 정할 홍보 글 %d건" % len(drafted)))
    elif shown:
        out.append(("홍보", "done", " · ".join(x for k in shown for x in posts(k)) + " 게시했어요"))
    else:
        out.append(("홍보", "done", "홍보하지 않기로 했어요") if promo else ("홍보", "wait", "홍보 글을 쓸 차례예요" if merged else "아직 홍보할 기능이 없어요"))
    short = any(f["verdict"] == "unknown" and f["need"] for f in r["findings"] if f["kind"] == "experiment")
    out.append(("사용자 반응 분석", "wait" if short or not r["visitors"] else "done", "분석한 기록: %d일 · %s명" % (r["period"]["days"], format(r["visitors"], ","))))
    n = {s: sum(p["state"] == s for p in mine) for s in ("asked", "accepted", "draft")}
    out.append(("개선안 승인", "you", "승인 요청 %d건" % n["asked"]) if n["asked"] else ("개선안 승인", "done", "승인 %d건" % n["accepted"]) if n["accepted"]
               else ("개선안 승인", "wait", "작성 중인 개선안 %d건" % n["draft"] if n["draft"] else "아직 개선안이 없어요"))
    c = [x["data"] for x in rows if x["kind"] == "compared" and x["source"] == r["source"]][-1:]
    out.append(("개선 효과 측정", "wait", "아직 효과를 측정하지 않았어요") if not c else ("개선 효과 측정", "done", "측정했어요") if c[0]["verdict"] != "unknown"
               else ("개선 효과 측정", "wait", "기록이 더 필요해요" if c[0]["need"] else "기록이 부족해 비교할 수 없어요"))
    return [dict(zip(("name", "state", "text"), x)) for x in out]


def posts(ref):
    """게시한 글 묶음에 무엇이 몇 편 들었나(웹사이트 저장소의 promo/<기능>.json)."""
    site = folder(project(id=company()["loop"]["site"]))
    d = load_json(os.path.join(site, "promo", ref.partition("/promo-")[2] + ".json"), {}) or {}
    kinds = [x["kind"] for x in d.get("items") or []]
    return ["%s %d편" % (ko, kinds.count(k)) for k, ko in (("news", "변경 소식"), ("blog", "블로그 글"), ("product", "제품 소개"), ("shorts-script", "쇼츠 대본")) if k in kinds] or ["홍보 글 1건"]


def screens(r):
    """히트맵의 바탕이 될 제품 화면 {화면 이름: HTML}. 그 보고서로 처음 그릴 때 켜져 있는 제품에서 읽어 간직한다.

    꺼져 있으면 같은 제품의 앞선 것을 쓴다. 그것도 없으면 그림 없이 목록만 보인다.
    """
    path = report_path(r["id"])[:-len(".json")] + ".screens.json"
    if not os.path.isfile(path):
        with contextlib.suppress(Stop, subprocess.SubprocessError):
            found = growth("screens", "--app", r["app"], "--url", "http://127.0.0.1:%d" % project(id=r["app"])["port"])
            if found["pages"]:
                save_json(path, found["pages"])
    kept = sorted(glob.glob(os.path.join(HOME, "reports", "g-*-%s-*.screens.json" % r["app"])), key=os.path.getmtime)
    return load_json(path if os.path.isfile(path) else kept[-1] if kept else path, {}) or {}


def draw():
    """결과 화면을 지금 상태로 쓰고 그 자리를 돌려준다."""
    read_ones = lines("reported")
    r = report(read_ones[-1]["ref"], full=True) if read_ones else None
    if not r:
        raise Stop("아직 읽은 결과가 없어요 — 먼저 read 를 부르세요")
    short, title = {p["id"]: (p["short"], p["title"]) for p in company()["projects"]}[r["app"]]
    mine = [p for p in proposals() if not problems(p) and report(p["measure"]["before"]["report"])["app"] == r["app"] and p["source"] == r["source"]
            and (p["state"] in ("draft", "asked") or any(e["report"] == r["id"] for e in p["evidence"]))]
    names, again = {p["id"]: p["title"] for p in proposals()}, {}
    for x in lines("compared", source=r["source"]):
        again[x["ref"]] = dict(x["data"], title=names.get(x["data"]["proposal"], x["ref"]))
    data = {"title": title + " 사용자 반응 분석 결과", "made": iso(time.time())[:16].replace("T", " "), "report": r, "screens": screens(r), "steps": steps(r, mine),
            "proposals": [dict(p, facts=facts(p)) for p in mine], "compare": list(again.values()),
            "decided": {x["ref"]: x["at"][:10] for x in lines("decided", source=r["source"])}}
    with open(os.path.join(HERE, "page.html"), encoding="utf-8") as f:
        html = f.read().replace("/*LOOP_DATA*/", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c"), 1)
    with open(PAGE, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)
    return PAGE


def page(show=False):
    path = draw()
    print("결과 화면: " + path)
    if show:
        webbrowser.open("file://" + path)


def status():
    on = registered()
    if not on:
        print("학습용 회사가 꺼져 있어요. 켜는 방법 확인: bash install/setup.sh company")
        return
    rows, found = ledger(), lines("reported")
    print("학습용 회사: %s" % " · ".join(sorted(on)))
    print("홍보 글 자동 작성: %s" % ("켜짐" if auto_write() else "꺼짐(요청할 때만 작성)"))
    print("그로스 해킹 실습: %d번째 · 진행 기록 %d줄" % (max([r["cycle"] for r in rows] or [1]), len(rows)))
    print("최근 사용자 반응 분석 보고서: %s" % (found[-1]["ref"] if found else "아직 없음"))
    for p in proposals():
        print("  %s %s · %s%s" % (p["id"], STATE_KO[p["state"]], p["title"], "".join(" · " + x for x in (p["ask"], p["change"]) if x)))
    show_due()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("due")
    c.add_argument("--line", action="store_true")
    c.add_argument("--json", action="store_true")
    c = sub.add_parser("after-merge")
    c.add_argument("key")
    c.add_argument("--skip", action="store_true")
    c = sub.add_parser("read")
    c.add_argument("--app", default="service", choices=company()["loop"]["measured"])
    c.add_argument("--source", default="real", choices=sorted(SOURCE_KO))
    for name in ("check", "ask", "accepted", "compare"):
        c = sub.add_parser(name)
        c.add_argument("id")
        if name == "accepted":
            c.add_argument("--change")
        if name == "compare":
            c.add_argument("--since", type=lambda v: dt.date.fromisoformat(v).isoformat())
    c = sub.add_parser("page")
    c.add_argument("--open", action="store_true")
    sub.add_parser("status")
    a = ap.parse_args(argv)
    os.makedirs(HOME, mode=0o700, exist_ok=True)
    try:
        with filelock.held(os.path.join(HOME, ".lock")):          # 감시와 에이전트가 함께 불러도 같은 일을 두 번 적지 않게
            sync()
            if a.cmd == "due":
                show_due(a.line, a.json)
            elif a.cmd == "after-merge":
                after_merge(a.key, a.skip)
            elif a.cmd == "read":
                read(a.app, a.source)
            elif a.cmd == "check":
                must_pass(proposal(a.id))
                print("개선안 %s: 내용이 보고서의 근거와 맞아 검사를 통과했어요." % a.id)
            elif a.cmd == "ask":
                ask(a.id)
            elif a.cmd == "accepted":
                accepted(a.id, a.change)
            elif a.cmd == "compare":
                compare(a.id, a.since)
            elif a.cmd == "page":
                page(a.open)
            else:
                status()
            if a.cmd in ("read", "ask", "accepted", "compare") and os.path.exists(PAGE):          # 열어 본 화면이 앞 단계에 머물지 않게
                try:
                    draw()
                except Stop:                                                                     # 할 일은 이미 끝났다
                    pass
    except Stop as e:
        print(str(e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
