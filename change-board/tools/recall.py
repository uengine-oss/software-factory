#!/usr/bin/env python3
"""(change 보드 · design-recall) 까닭 기록 — 「왜 이렇게 만들었나」를 근거 자리와 함께 찾고, 작업이 끝날 때 시도와 까닭을 저장소의 docs/recall/<이름>/ 에 남긴다.

  recall.py why "<질문>" [--change <약칭/이름>] [--about <파일[:줄] | 스펙[#FR-001]>] [--md]   기록에서 찾는다(모델을 부르지 않음)
  recall.py take <change 폴더>… [--no-draw] [--force]   보고 · 물음을 옮기고 작업 대화에서 시도와 까닭을 뽑는다(모델을 부름 — 한 change 에 0.1달러 안팎)
  recall.py check <change 폴더>                          남긴 기록의 꼴과 인용을 확인한다(대화 기록이 남아 있으면 원문과 견줌). 고칠 것이 있으면 끝 코드 4
  recall.py status                                       기록이 있는 change 의 수
끝 코드: 0 됨 · 1 못 함(까닭을 찍는다) · 2 인자 · 3 찾은 기록 없음 · 4 고칠 것 있음.

- 대상은 repos.json 에 "recall": true 인 저장소뿐이다. 고객 비공개 저장소(customer_private)는 켜 두어도 읽지도 뽑지도 않는다.
- openspec/changes 아래에는 쓰지 않는다. 끝난 change 의 폴더가 main 과 달라지면 보드가 그 change 를 다시 작업 중으로 읽는다.
- 작업 대화는 읽기만 한다. 도구가 추리고 가린 조각만 모델에 보인다(collector/changeboard/recall_talk.py).
환경: RECALL_CLAUDE(시험용 가짜 명령) · RECALL_MODEL(기본 sonnet) · RECALL_HOME(색인 자리) · RECALL_REF(읽을 가지 — 기본 main) · RECALL_TALK_DIR(대화 기록 자리).
"""
import argparse
import concurrent.futures as cf
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "collector"))
from changeboard import config, judge, progress_event as pe, recall, recall_index, recall_talk  # noqa: E402
from changeboard.core import iso  # noqa: E402

ASK = judge.Asker("RECALL", "recall-runs", model="sonnet")
CHUNK, TIMEOUT, LIMIT = 45000, 420, 24


def die(msg, code=2):
    print("recall: " + msg, file=sys.stderr)
    return code


def locate(folder):
    """change 폴더 → (저장소 뿌리, 이름). 끝난 것이면 날짜를 뗀 이름."""
    folder = os.path.abspath(folder)
    if not os.path.isfile(os.path.join(folder, "proposal.md")):
        return None, None
    m = re.match(r"\d{4}-\d\d-\d\d-(.+)$", os.path.basename(folder)) if os.path.basename(os.path.dirname(folder)) == "archive" else None
    return folder.split(os.sep + "openspec" + os.sep)[0], m.group(1) if m else os.path.basename(folder)


def repo_of(root, repos):
    """작업 트리가 등록 저장소의 것인지 — 같은 git 저장소(공통 .git)인지로 본다."""
    def common(p):
        r = subprocess.run(["git", "-C", p, "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, encoding="utf-8", errors="replace")
        return os.path.realpath(r.stdout.strip()) if r.returncode == 0 else None
    mine = common(root)
    return next((r for r in repos if mine and any(os.path.isdir(p) and common(p) == mine for p in r["paths"])), None)


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def known(root, folder):
    """항목이 가리킬 수 있는 것 — 저장소의 파일 경로와 이 change 의 요구 번호."""
    r = subprocess.run(["git", "-C", root, "-c", "core.quotepath=off", "ls-files"], capture_output=True, encoding="utf-8", errors="replace")
    out = set(r.stdout.split("\n")) - {""}
    sdir = os.path.join(folder, "specs")
    for cap in os.listdir(sdir) if os.path.isdir(sdir) else []:
        try:
            with open(os.path.join(sdir, cap, "spec.md"), encoding="utf-8") as f:
                out |= set(re.findall(r"\b(?:FR|SC|EC|US)-?\d+\b", f.read()))
        except OSError:
            continue
    return out


def draw(name, pieces, about):
    """조각들 → (받은 줄, 버린 까닭, 비용, 오류)."""
    raw, usd, sizes = [], 0, recall.chunks(pieces, CHUNK)
    for i, lines in enumerate(sizes):
        ok, text, meta = ASK.ask(recall.PROMPT.format(name=name, limit=max(8, LIMIT // len(sizes)), pieces="\n".join(lines)), "/", TIMEOUT)
        usd += meta.get("total_cost_usd") or 0
        got = judge.json_from(text) if ok else None
        if got is None:
            return [], [], usd, meta.get("error") or "답을 읽지 못함"
        for x in got.get("items") or []:
            if isinstance(x, dict):                       # 묶음마다 번호가 새로 시작하므로 앞말을 붙인다
                x["id"], x["after"] = "%d.%s" % (i, x.get("id")), ["%d.%s" % (i, a) for a in x.get("after") or []]
                raw.append(x)
    rows, dropped = recall.accept(raw, pieces, about)
    return rows, dropped, usd, ""


def take(folder, a, repos, keys):
    root, name = locate(folder)
    if not root:
        return 2, "change 폴더가 아님: %s" % folder
    repo = repo_of(root, repos)
    if not repo or repo["customer_private"] or not repo["recall"]:
        return 1, "%s — 까닭 기록을 남기는 저장소가 아님(repos.json 의 recall)" % name
    with recall.lock(root, name):
        return take_one(folder, root, name, repo, a, repos, keys)


def take_one(folder, root, name, repo, a, repos, keys):
    key, now, private = "%s/%s" % (repo["short"], name), time.time(), recall_talk.private_words(repos)
    asks = read_json(os.path.join(config.STATE_DIR, "asks.json")).get("items") or {}
    rows = recall.merge_said(recall.load(os.path.join(recall.place(root, name), recall.SAID)), recall.said(key, os.path.join(pe.progress_dir(os.environ), pe.file_name(key)), asks, private))
    recall.save(root, name, recall.SAID, rows)
    note = "%s · 보고와 물음 %d" % (key, len(rows))
    if a.no_draw:
        return 0, note
    owners = read_json(a.owners) if a.owners else None
    files = (owners.get(key) or []) if owners is not None else recall_talk.of_change(key, keys, repos, os.environ.get("RECALL_TALK_DIR"))
    pieces = [dict(p, talk=recall_talk.ref(f)) for f in files for p in recall_talk.pieces(f, private)]
    pieces.sort(key=lambda p: p["at"] or 0)
    meta = read_json(os.path.join(recall.place(root, name), recall.META))
    talk = {recall_talk.ref(f): sum(1 for p in pieces if p["talk"] == recall_talk.ref(f)) for f in files}
    if not pieces:
        if not meta.get("talk"):                          # 전에 뽑은 것이 있으면 대화가 지워졌어도 그대로 둔다
            recall.save(root, name, recall.META, {"at": iso(now), "talk": {}, "note": "남아 있는 작업 대화 없음"})
        return 0, note + " · 남아 있는 작업 대화 없음"
    gone = {t: n for t, n in (meta.get("talk") or {}).items() if t not in talk}   # 전에 읽었지만 지금은 없는 대화 — 거기서 뽑은 것은 남긴다
    if meta.get("talk") == dict(gone, **talk) and not a.force:
        return 0, note + " · 대화가 그대로라 다시 뽑지 않음"
    got, dropped, usd, err = draw(name, pieces, known(root, folder))
    if err:
        return 1, note + " · 뽑지 못함(%s) · $%.2f" % (err, usd)
    rows = recall.merge_drawn(recall.load(os.path.join(recall.place(root, name), recall.DRAWN)), got, talk)
    recall.save(root, name, recall.DRAWN, rows)
    recall.save(root, name, recall.META, {"at": iso(now), "talk": dict(gone, **talk), "model": ASK.model, "kept": len(got), "dropped": len(dropped), "usd": round(usd, 3)})
    return 0, note + " · 조각 %d → 받음 %d · 버림 %d · $%.2f" % (len(pieces), len(got), len(dropped), usd)


def check(folder):
    """→ 고칠 것 목록. 대화 기록이 지워졌으면 그 인용은 확인하지 않은 채로 둔다."""
    (root, name), out = locate(folder), []
    if not root:
        return ["change 폴더가 아님: %s" % folder]
    d = recall.place(root, name)
    drawn, files = recall.load(os.path.join(d, recall.DRAWN)), {}
    if not os.path.exists(os.path.join(d, recall.META)):
        return ["까닭 기록이 없음 — tools/recall.py take <change 폴더>"]
    for p in recall_talk.effort_time.transcripts(os.environ.get("RECALL_TALK_DIR")):
        files[recall_talk.ref(p)] = p
    cache = {}
    for r in drawn:
        if r["kind"] not in recall.KINDS or not r.get("quote") or not r.get("src"):
            out.append("%s: 꼴이 틀림" % r.get("id"))
            continue
        for q, s in ((r["quote"], r["src"]), (r.get("why_quote"), r.get("why_src"))):
            talk, _, line = (s or "").rpartition(":")
            if not q or talk not in files:
                continue
            if talk not in cache:
                cache[talk] = recall_talk.pieces(files[talk])
            if not any(p["line"] == int(line) and recall.flat(q).rstrip("…") in recall.flat(p["text"]) for p in cache[talk]):
                out.append("%s: 인용이 %s 에 없음" % (r["id"], s))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="recall.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("why")
    w.add_argument("question")
    w.add_argument("--change")
    w.add_argument("--about")
    w.add_argument("--md", action="store_true")
    t = sub.add_parser("take")
    t.add_argument("folders", nargs="+")
    t.add_argument("--no-draw", action="store_true")
    t.add_argument("--force", action="store_true")
    t.add_argument("--owners", help="{key: [대화 기록 경로]} JSON — 여러 change 를 한꺼번에 뽑을 때 대화를 다시 찾지 않게")
    t.add_argument("--jobs", type=int, default=4)
    c = sub.add_parser("check")
    c.add_argument("folder")
    sub.add_parser("status")
    a = ap.parse_args(argv)
    repos = config.load_repos()
    if a.cmd == "take":
        keys, worst = set(read_json(os.path.join(config.STATE_DIR, "effort.json")).get("changes") or {}), 0
        with cf.ThreadPoolExecutor(max(1, a.jobs)) as ex:
            for code, msg in ex.map(lambda f: take(f.rstrip("/"), a, repos, keys), a.folders):
                print(msg, file=sys.stderr if code else sys.stdout, flush=True)
                worst = max(worst, code)
        return worst
    if a.cmd == "check":
        repo = repo_of(locate(a.folder.rstrip("/"))[0] or a.folder, repos)
        if repo and not repo["recall"]:
            print("까닭 기록을 남기지 않는 저장소")
            return 0
        bad = check(a.folder.rstrip("/"))
        print("\n".join(bad) or "까닭 기록 확인함")
        return 4 if bad else 0
    ix = recall_index.Index(repos)
    if a.cmd == "status":
        print(json.dumps(ix.status(), ensure_ascii=False))
        return 0
    got = ix.why(a.question, a.change or "", a.about or "")
    print(recall_index.to_md(got) if a.md else json.dumps(got, ensure_ascii=False))
    return 0 if got["ok"] else 3


if __name__ == "__main__":
    sys.exit(main())
