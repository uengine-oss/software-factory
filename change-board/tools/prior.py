#!/usr/bin/env python3
"""(change 보드 v1.36) 기존 설계 조사 — 스펙과 설계를 쓰기 전에, 영향받는 요구사항을 만든 change 들의 「그때 설계」를 읽고 무엇을 이어 쓰고 넓히고 바꿀지 답한다.

  prior.py <change 폴더> [--dry]          조사해서 record.md 「## 기존 설계 조사」에 쓴다. 구현 전 확인(preflight.py)이 함께 부른다
  prior.py put <change 폴더>              조사 결과를 design.md 「## 기존 설계와의 관계」로 옮긴다(design.md 가 없으면 만든다). 이미 있으면 빠진 것만 더한다
  prior.py check <change 폴더>            검수를 요청해도 되는지 본다(고칠 것이 있으면 끝 코드 4). review-request.sh 가 부른다
  prior.py skip <change 폴더> "<까닭>"    조사하지 못했을 때 조사 없이 검토에 올린다(까닭이 카드에 보인다)
  prior.py trace <저장소> <스펙> [<요구사항>]  요구사항마다 더하고 고친 change 를 찍는다(모델을 부르지 않음)
끝 코드: 0 됨 · 1 조사하지 못함(까닭을 남긴다) · 2 인자 · 4 고칠 것 있음.

- 어느 요구사항이 어느 change 에서 왔는지는 파일과 git 에서 센다(collector/changeboard/prior.py). 모델에게는 그 표를 임시 폴더로 준다.
- 모델은 영향받는 요구사항을 고르고, 그것을 만든 change 의 design.md 를 직접 읽어 판단한다. 도구는 표에 있는 change 를 빠뜨리지 않았는지 본다 —
  빠진 것은 「조사하지 않음」으로 남겨 보인다.
- 같은 문제로 이어진 change(사슬 · 묶음)는 통계에서 세어 함께 준다. 고객 비공개 저장소의 글은 제 저장소 안에서만 읽는다.
환경: PRIOR_CLAUDE(시험용 가짜 명령) · PRIOR_MODEL(기본 opus) · PRIOR_TIMEOUT(기본 240초) · PRIOR_RUNS_DIR(기본 ~/.cache/change-board/prior-runs).
"""
import argparse
import datetime as dt
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "collector"))
from changeboard import config, constitution, issues, judge, preflight, prior, textutil  # noqa: E402
from changeboard.core import KST  # noqa: E402
from changeboard.walls import Walls  # noqa: E402

ASK = judge.Asker("PRIOR", "prior-runs")
TIMEOUT = 240
PROPOSAL_MAX = 12000
MAX_SPECS, MAX_CHAIN = 8, 10

PROMPT = """너는 이 저장소에 들어온 요청 하나를 설계하기 **전에**, 이미 있는 설계를 조사하는 사람이다. 파일은 읽기만 한다(Read · Grep · Glob). 작업 폴더가 저장소의 맨 위다. 4분 안에 끝낸다.

## 요청(`{cdir}/proposal.md`)
{proposal}

## 있는 스펙({nspecs}개 — `openspec/specs/<이름>/spec.md`)
{specs}

## 표
`{tables}/<스펙 이름>.md` — 그 스펙의 요구사항마다 어느 change 가 더하고 고쳤는지, 그때 설계 문서가 어디 있는지. 파일에서 센 것이라 맞다.

## 같은 문제로 이어진 change
{chain}

## 할 일
1. 이 요청대로 만들면 **동작이 바뀌거나 그 위에 새 동작을 얹게 되는** 요구사항을 고른다({max_s}개까지, 가장 크게 닿는 것부터). 이름이 비슷할 뿐이면 고르지 않는다. 없으면 빈 목록.
2. 고른 스펙마다 표를 읽고, 그 요구사항을 만든 change 의 design.md 를 읽는다. 무엇을 정했고 무엇을 버렸고 왜 그랬는지를 찾는다. 위의 「같은 문제로 이어진 change」의 설계도 모두 읽는다.
3. 읽은 change 마다 하나로 답한다.
   - keep(이어 씀): 그때 만든 것 · 정한 규칙을 그대로 쓴다.
   - extend(넓힘): 그때 것을 바탕으로 더한다.
   - replace(바꿈): 그때 정한 것을 바꾼다. reason 에 **그때 그렇게 정한 까닭이 지금도 맞는지**와, 맞지 않게 된 것이 무엇인지를 쓴다. 아직 맞으면 그것도 쓴다.
   - unrelated(관련 없음): 같은 요구사항을 건드렸지만 이번 설계가 기댈 것이 없다.
   표에 change 가 없고 docs/ 의 설계 글이나 커밋만 적힌 요구사항도 있다. 글이 있으면 그 자리(docs/….md)를 change 자리에 적어 똑같이 답하고, 커밋뿐이면 답하지 않는다.
   표에 나온 change 를 빠뜨리지 않는다. 표에 없어도 정말 이어 쓸 설계를 찾았으면 더한다.
4. 같은 문제로 이어진 change 가 있으면 again 에 **앞서 고쳤는데 왜 다시 나타났는지**를 쓴다. 앞선 설계들이 무엇을 고쳤고 무엇을 남겼는지를 견준 답이어야 한다. 없거나 알 수 없으면 비운다.
5. summary — 한두 문장. 이번 설계가 무엇에서 출발해야 하는지.

글은 한국어 한두 문장씩, 앞뒤를 모르는 PO 가 읽는다. 함수 · 파일 이름보다 무엇이 어떻게 되는지를 쓴다. 고객 · 사람 이름, 메일, 비밀값은 쓰지 않는다. 읽지 않은 설계를 읽은 것처럼 쓰지 않는다.

## 답 — JSON 하나만
{{"summary": "…", "again": "…",
 "specs": [{{"spec": "스펙 이름", "item": "표에 적힌 요구사항 이름 그대로", "why": "이 요청이 어떻게 닿는지"}}],
 "prior": [{{"change": "change 이름", "verdict": "keep|extend|replace|unrelated", "section": "design.md 에서 근거가 있는 절 제목 그대로", "then": "그때 정한 것", "dropped": "그때 버린 안(없으면 빈칸)", "now": "이번에 어떻게 하는지", "reason": "그때 까닭이 지금도 맞는지(replace 면 반드시)"}}]}}
"""


def change_dir(path):
    cdir = os.path.realpath(os.path.expanduser(path))
    m = re.fullmatch(r"(.+)/openspec/changes/([^/]+)", cdir.replace(os.sep, "/"))
    return (cdir, m.group(1), m.group(2)) if m and m.group(2) != "archive" and os.path.isfile(os.path.join(cdir, "proposal.md")) else None


def docs_of(cdir):
    return {f: prior._read(os.path.join(cdir, f)) for f in ("proposal.md", "design.md", "record.md")}


def chain_of(key, proposal, snap, walls):
    """같은 문제로 이어진 change 들 → [(key, 제목)…] 가까운 것부터. 사슬(고치는 change)과 그 뿌리의 묶음. 관련만 있는 것은 넣지 않는다."""
    by = {e.get("key"): e for e in snap.get("stats") or [] if isinstance(e, dict)}
    me = by.get(key) or {}
    line = textutil.parse_same_issue(proposal)
    up = me.get("follows") or textutil.parse_follows(proposal)
    kind = me.get("followsKind") or (line[0] if line else None)
    if (not up or kind == "related") and not (me.get("issue") or {}).get("members"):
        return []
    up = up if kind != "related" else None
    root = me.get("root") or (by.get(up) or {}).get("root") or up or key
    keys = ([up] if up else []) + list((by.get(up) or {}).get("chain") or []) + [root] + list(reversed(((by.get(root) or {}).get("issue") or {}).get("members") or []))
    return [(k, (by.get(k) or {}).get("title") or "") for k in dict.fromkeys(keys) if k and k != key and walls.same_room(key, k)][:MAX_CHAIN]


def says(hist, cap, item):
    got = hist.commit(cap, item)
    return " · 커밋 " + got if got else ""


def tables(hist, caps, d):
    """요구사항 → change 표를 임시 폴더에(모델이 읽는다). 저장소에는 아무것도 남기지 않는다."""
    os.makedirs(d, exist_ok=True)

    def one(cap):
        rows = ["# %s — 요구사항마다 더하고 고친 change(오래된 것부터)" % cap, ""]
        names = []
        for item, x in hist.main(cap).items():
            got = hist.trace(cap, item, git=True)
            names += got
            rows.append("- %s ← %s%s" % (x["title"], ", ".join(got) or "(change 기록 없음)", "" if got and not got[0].startswith("docs/") else says(hist, cap, item)))
        rows += ["", "## 그때 설계"] + ["- %s: %s" % (n, hist.doc(n) or "(문서 없음)") for n in dict.fromkeys(names)]
        judge.save(d, cap + ".md", "\n".join(rows) + "\n")
    with ThreadPoolExecutor(max_workers=8) as ex:
        list(ex.map(one, caps))


def headings(text):
    return [re.sub(r"^#+\s*", "", x).strip() for x in (text or "").splitlines() if re.match(r"#{1,4} ", x)]


def item_key(hist, cap, said):
    """모델이 쓴 요구사항 이름 → 본 스펙의 열쇠. 모르면 None."""
    norm = lambda s: " ".join(str(s or "").replace("### Requirement:", "").split()).strip(" -「」`")
    said, main = norm(said), hist.main(cap)
    return next((k for k, x in main.items() if said in (norm(k), norm(x["title"]))), None) or \
        next((k for k in main if re.fullmatch(r"US\d+|[A-Z]{2}-\d+", k) and re.match(re.escape(k) + r"\b", said)), None)


def clean(res, hist, short, chain, read):
    """모델의 답 → 약속한 꼴. 없는 스펙 · 요구사항 · change 는 버리고, 답하지 않은 것은 「조사하지 않음」으로 남긴다."""
    bad, specs, need = [], [], []
    for x in (res.get("specs") or [])[:MAX_SPECS * 2]:
        x = x if isinstance(x, dict) else {}
        cap = str(x.get("spec") or "").strip()
        k = item_key(hist, cap, x.get("item")) if re.fullmatch(r"[\w.-]+", cap) and hist.main(cap) else None
        if not k or not prior.flat(x.get("why")):
            bad.append("없는 요구사항: %s %s" % (cap, prior.flat(x.get("item"), 80)))
            continue
        if len(specs) < MAX_SPECS:
            specs.append({"spec": cap, "item": hist.main(cap)[k]["title"], "why": prior.flat(x["why"])})
            need += hist.trace(cap, k, git=True)
    ckeys = [k for k, _ in chain]
    want = list(dict.fromkeys(ckeys + ["%s/%s" % (short, n) for n in reversed(need)]))
    got = {}
    for x in res.get("prior") or []:
        x = x if isinstance(x, dict) else {}
        name = str(x.get("change") or "").strip().strip("`")
        key = "%s/%s" % (short, name) if name.startswith("docs/") else name if "/" in name else next((k for k in want if k.split("/", 1)[1] == name), "%s/%s" % (short, name))
        path, text = read(key)
        if x.get("verdict") not in prior.KO or x["verdict"] == "missed" or not path or (key not in want and (x["verdict"] == "unrelated" or not key.startswith(short + "/"))):
            bad.append("없는 change 이거나 꼴이 틀림: %s" % prior.flat(name, 80))
            continue
        own = key.split("/", 1)[0] == short
        y = {"verdict": x["verdict"], "repo": "" if own else key.split("/", 1)[0], "path": path, "name": key.split("/", 1)[1], "section": ""}
        sec = " ".join(re.sub(r"^#+\s*", "", str(x.get("section") or "")).split())
        if sec and sec in [" ".join(h.split()) for h in headings(text)]:
            y["section"] = sec
        y.update({k: prior.flat(x.get(k), prior.TEXT_MAX) for k, _ in prior.PARTS if prior.flat(x.get(k))})
        got.setdefault(key, y)
    for key in want:
        if key not in got:
            path, _ = read(key)
            got[key] = {"verdict": "missed", "repo": "" if key.split("/", 1)[0] == short else key.split("/", 1)[0], "path": path or "openspec/changes/" + key.split("/", 1)[1],
                        "name": key.split("/", 1)[1], "section": ""}
    order = [k for k, _ in prior.VERDICTS]
    out = {"summary": prior.flat(res.get("summary"), 500), "again": prior.flat(res.get("again"), 500) if chain else "", "specs": specs,
           "prior": sorted(got.values(), key=lambda x: order.index(x["verdict"]))}
    return out, bad


def survey(cdir, repo, name, dry=False):
    """→ (끝 코드, 비용). record.md 의 절을 쓴다."""
    docs = docs_of(cdir)
    proposal = textutil.mask(docs["proposal.md"] or "")[:PROPOSAL_MAX]
    repos = config.load_repos()
    short = constitution.short_for(repo, repos) or os.path.basename(repo)
    key = "%s/%s" % (short, name)
    lib, snap = issues.load_docs(repos)
    walls = Walls(repos)
    hist = prior.History(repo)
    hist.dates.pop(name, None)
    chain = chain_of(key, docs["proposal.md"], snap, walls)
    t0 = ASK.now()
    rd = ASK.run_dir("prior-" + name[:40], t0)
    judge.prune(ASK.runs_root(), t0, r"prior-[\w.-]+")
    cache = {}

    def read(k):
        """change → (문서 자리, 글). 이 작업 트리에 없으면 다른 작업 트리 · 기본 가지에서 읽는다(비공개 저장소의 벽을 지킨다)."""
        if k not in cache:
            s, n = k.split("/", 1)
            p = hist.doc(n) if s == short else None
            text = prior._read(os.path.join(repo, p)) if p else None
            if not p and re.fullmatch(r"[\w.-]+", n) and walls.same_room(key, k):
                f = next((f for f in ("design.md", "record.md", "proposal.md") if lib.read(k, f)), None)
                if f:
                    p, text = "openspec/changes/%s/%s" % (n, f), lib.read(k, f)
            cache[k] = (p, text)
        return cache[k]

    caps = [c for c in prior._ls(os.path.join(repo, "openspec", "specs")) if hist.main(c)]
    tdir = os.path.join(rd, "tables")
    tables(hist, caps, tdir)
    rows = []
    for k, title in chain:
        p, text = read(k)
        if p and not os.path.isfile(os.path.join(repo, p)):
            os.makedirs(os.path.join(rd, "designs"), exist_ok=True)
            judge.save(os.path.join(rd, "designs"), k.replace("/", "--") + ".md", textutil.mask(text))
            p = os.path.join(rd, "designs", k.replace("/", "--") + ".md")
        rows.append("- %s: %s — `%s`" % (k, prior.flat(textutil.mask(title), 120), p or "(문서 없음)"))
    prompt = PROMPT.format(cdir=os.path.relpath(cdir, repo), proposal=proposal, nspecs=len(caps), max_s=MAX_SPECS, tables=tdir, chain="\n".join(rows) or "(없음)",
                           specs="\n".join("- %s: %s" % (c, issues.one_line(" / ".join(x["title"] for x in hist.main(c).values()), 260)) for c in caps) or "(아직 없음)")
    judge.save(rd, "prompt.md", prompt)
    if dry:
        print(prompt)
        return 0, 0
    at = dt.datetime.fromtimestamp(t0, KST).strftime("%Y-%m-%d %H:%M")
    started, meta, bad = time.time(), {}, []
    if not caps and not chain:
        out = {"summary": "이 저장소에는 아직 스펙이 없다.", "again": "", "specs": [], "prior": []}
    else:
        ASK.extra = ["--add-dir", rd]
        ok, answer, meta = ASK.ask(prompt, repo, TIMEOUT, tools=("Read", "Grep", "Glob"))
        judge.save(rd, "answer.json", {"ok": ok, "meta": meta, "answer": answer[:60000]})
        res = judge.json_from(answer) if ok else None
        out = None
        if res is not None:
            out, bad = clean(res, hist, short, chain, read)
    rec, before = os.path.join(cdir, "record.md"), prior.survey(docs)
    if out is None:
        why = meta.get("error") or "답을 읽지 못함"
        if before and before["state"] not in (prior.ST_PENDING, prior.ST_FAILED):
            print("다시 조사하지 못함(%s) — %s 의 결과를 그대로 둠" % (why, before["at"]))
            return 1, meta.get("total_cost_usd") or 0
        out = {"state": prior.ST_FAILED, "summary": why, "again": "", "specs": [], "prior": [
            {"verdict": "missed", "repo": "" if k.split("/", 1)[0] == short else k.split("/", 1)[0], "path": read(k)[0] or "openspec/changes/" + k.split("/", 1)[1],
             "name": k.split("/", 1)[1], "section": ""} for k, _ in chain]}
    else:
        n = len(prior.related(out))
        out["state"] = "%s %d" % (prior.ST_FOUND, n) if n else prior.ST_NONE
    out["at"] = at
    lines = prior.render(out)
    preflight.save(rec, lines, name, head=prior.HEAD)
    judge.save(rd, "result.json", dict(out, dropped=bad))
    cost = meta.get("total_cost_usd") or 0
    print("\n".join(lines))
    print("기존 설계 조사 %.0f초 · 비용 $%.2f%s · %s" % (time.time() - started, cost, (" · 버린 답 %d" % len(bad)) if bad else "", rd))
    if prior.related(out):
        print("설계를 쓸 때: python3 %s put %s — 이 결과를 design.md 「%s」로 옮기고, 실제로 만든 것에 맞게 고친다" % (os.path.abspath(__file__), cdir, prior.DESIGN_HEAD[3:]))
    return (1 if out["state"] == prior.ST_FAILED else 0), cost


def put(cdir, name):
    got = prior.survey(docs_of(cdir))
    if not got or got["state"] == prior.ST_PENDING:
        print("아직 조사하지 않음 — 먼저 prior.py %s" % cdir, file=sys.stderr)
        return 4
    p = os.path.join(cdir, "design.md")
    text = prior._read(p) or "# 설계 — %s\n" % name
    have = prior.parse(text, prior.DESIGN_HEAD)
    if have and have["prior"]:                       # 사람이 고친 것은 그대로 두고 빠진 것만 절 끝에 더한다
        names = {x["name"] for x in have["prior"]}
        for x in prior.related(got):
            if x["name"] not in names:
                text = textutil.add_to_section(text, prior.DESIGN_HEAD, prior.line_of(x))
    else:
        text = prior.put(text, prior.render(dict(got, prior=prior.related(got))), prior.DESIGN_HEAD)
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(p + ".tmp", p)                          # 도중에 꺼져도 사람이 고친 설계가 잘리지 않게
    print(p)
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv.pop(0) if argv and argv[0] in ("put", "check", "skip", "trace") else "survey"
    ap = argparse.ArgumentParser(prog="prior.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target")
    ap.add_argument("rest", nargs="*")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args(argv)
    if cmd == "trace":
        hist = prior.History(os.path.realpath(a.target))
        if not a.rest or not hist.main(a.rest[0]):
            print("그 스펙이 없음", file=sys.stderr)
            return 2
        for item, x in hist.main(a.rest[0]).items():
            if len(a.rest) < 2 or item == item_key(hist, a.rest[0], a.rest[1]):
                got = hist.trace(a.rest[0], item, git=True)
                print("%s ← %s%s" % (x["title"], ", ".join(got) or "(change 기록 없음)", "" if got and not got[0].startswith("docs/") else says(hist, a.rest[0], item)))
        return 0
    got = change_dir(a.target)
    if not got:
        print("proposal.md 가 있는 openspec/changes/<이름> 폴더가 아님: %s" % a.target, file=sys.stderr)
        return 2
    cdir, repo, name = got
    if cmd == "check":
        bad = prior.problems(docs_of(cdir))
        for x in bad:
            print("고칠 것 · 기존 설계 — %s" % x)
        return 4 if bad else 0
    if cmd == "put":
        return put(cdir, name)
    if cmd == "skip":
        why = prior.flat(" ".join(a.rest))
        if not why:
            print("까닭을 적는다: prior.py skip <change 폴더> \"<까닭>\"", file=sys.stderr)
            return 2
        got = prior.survey(docs_of(cdir))
        if prior.related(got) and got["state"].startswith(prior.ST_FOUND):
            print("이미 조사해 앞선 설계 %d개가 나왔다 — 지우지 않는다. design.md 에 관계를 적는다(prior.py put)" % len(prior.related(got)), file=sys.stderr)
            return 2
        at = dt.datetime.fromtimestamp(ASK.now(), KST).strftime("%Y-%m-%d %H:%M")
        preflight.save(os.path.join(cdir, "record.md"), prior.render({"at": at, "state": prior.ST_SKIP, "summary": why}), name, head=prior.HEAD)
        return 0
    return survey(cdir, repo, name, dry=a.dry)[0]


if __name__ == "__main__":
    sys.exit(main())
