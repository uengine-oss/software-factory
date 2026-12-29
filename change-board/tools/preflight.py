#!/usr/bin/env python3
"""(change 보드 v1.36) 구현 전 확인 — 구현을 시작하기 전에 한 번, 이 요청이 이미 있는 것 · 다른 약속 · 원칙 · 진행 중인 일과 어떻게 만나는지 보고
무엇을 가정하고 시작하는지를 카드에 올린다. 기본 갈래(곧바로 구현)에서도 돌린다.

  preflight.py <change 폴더> [--no-ask] [--no-impact] [--no-prior] [--no-effort] [--dry]
        → record.md 「## 구현 전 확인」 절을 (다시) 쓰고, 표준 출력에 결과를 찍는다.
        --no-ask     물을 것이 있어도 승인 요청에 올리지 않는다(보기만)
        --no-impact  진행 중인 다른 change 에 주는 영향(impact.py --apply)을 함께 보지 않는다
        --no-prior   기존 설계 조사(prior.py — 영향받는 스펙을 만든 change 들의 그때 설계)를 함께 돌리지 않는다
        --no-effort  예상 시간 · 모델과 생각 깊이 추천(effort.py guess)을 함께 돌리지 않는다
        --dry        모델에게 보낼 글만 찍는다
끝 코드: 0 이어서 구현 · 3 PO 가 정할 것이 있음(그 부분만 기다리고 나머지는 이어서) · 1 확인하지 못함(까닭을 남기고 이어서 구현) · 2 인자.

- 뜻은 모델이 판단한다. 저장소를 읽는 도구(Read · Grep · Glob)만 주고, 스펙 · 컨스티튜션 · 코드를 직접 찾아보게 한다.
- 도구가 구조로만 하는 것: 가리킨 스펙 폴더 · 원칙 번호가 정말 있는지, 초안 원칙은 알리기만, 묻는 것은 충돌 · 확정한 원칙에 어긋남 · 되돌리기 어려운 가정뿐.
- 겹치는 일은 이미 있는 영향 판정(tools/impact.py)의 답을 그대로 쓴다 — 기다려야 하는 change 는 「대기 중」으로 적힌다.
- 한도는 4분(PREFLIGHT_TIMEOUT 초). 넘으면 확인하지 못한 것으로 남기고 구현을 붙잡지 않는다.
환경: PREFLIGHT_CLAUDE(시험용 가짜 명령) · PREFLIGHT_MODEL(기본 opus) · PREFLIGHT_TIMEOUT · PREFLIGHT_RUNS_DIR(기본 ~/.cache/change-board/preflight-runs).
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "collector"))
from changeboard import config, constitution, gitlocal, issues, judge, preflight as pf, prior, textutil  # noqa: E402
from changeboard.core import KST  # noqa: E402
from changeboard.sheet import load_json  # noqa: E402

ASK = judge.Asker("PREFLIGHT", "preflight-runs")
TIMEOUT = 240
IMPACT_LIMIT = 270        # 영향 판정까지 더해도 구현이 5분 넘게 기다리지 않게(둘은 함께 돈다)
MAX_ASSUME, MAX_CLARIFY, MAX_FIND = 7, 3, 8
PROPOSAL_MAX = 12000

PROMPT = """너는 이 저장소에 들어온 요청 하나를 **구현하기 전에** 빠르게 확인하는 검토자다. 아직 아무것도 만들지 않았다. 파일은 읽기만 한다(Read · Grep · Glob).
작업 폴더가 저장소의 맨 위다. 4분 안에 끝나야 한다 — 관련 있어 보이는 스펙과 코드만 골라 읽고, 넓게 훑지 않는다.

## 요청(`{cdir}/proposal.md`)
{proposal}

## 있는 스펙({nspecs}개 — `openspec/specs/<이름>/spec.md`)
{specs}

## 이 저장소의 컨스티튜션(모든 변경이 지키는 원칙)
{principles}

## 할 일
1. 찾은 것(findings) — 요청과 정말 만나는 것만. 없으면 빈 목록.
   - exists: 요청한 것이 이미 있다. about 은 스펙 이름(없으면 코드 경로), why 에 그 스펙의 어느 항목인지.
   - changes: 요청이 **바꾸라고 한** 기존 약속. 충돌이 아니다. about 은 스펙 이름, why 에 어떤 약속이 어떻게 바뀌는지.
   - conflict: 요청이 말하지 않았는데 깨지는 약속, 또는 함께 지킬 수 없는 두 약속. 사람이 정해야만 풀리는 것만. about 은 스펙 이름.
   - principle: 요청대로 만들면 컨스티튜션의 원칙에 어긋난다. about 은 원칙 번호. 지키면서 만들 수 있으면 넣지 않는다.
   conflict 와 principle 에는 options 를 둘이나 셋(이름 · 장점 · 단점, 추천 하나). 요청대로 하는 안과 약속을 지키는 안이 함께 있어야 한다.
2. 가정(assumptions) — 요청에 없어서 **네가 이렇게 여기고 시작할** 것. PO 가 읽고 「그게 아니다」라고 말할 수 있을 만큼 구체적으로({max_a}개까지, 틀리면 결과가 가장 달라지는 것부터).
   범위 · 대상 · 기본값 · 보관 기간 · 권한 · 옛 자료 · 화면이 보일 자리 · 실패했을 때를 스스로 물어본다. 요청에 이미 있는 말, 뻔한 말, 구현 방법은 적지 않는다.
   hard 는 **그 가정대로 하는 것 자체가** 나중에 고칠 수 없는 일을 일으킬 때만 true(자료를 지움 · 돈이 나감 · 밖으로 내보냄). 지우지 않고 둔다 · 먼저 목록만 보인다처럼
   안전한 쪽을 고른 가정은 false 다. 안전한 쪽으로 시작할 수 있으면 그렇게 가정하고 false 로 둔다. hard 면 options 와 effect(고르면 일어나는 일 한 문장)도.
3. 모르는 것(clarify) — 가정하기도 어려운 물음({max_c}개까지, 없으면 빈 목록). q 는 물음, start 는 답이 올 때까지 어떻게 하고 시작하는지.
4. 이미 PO 에게 물은 것:
{asked}
   conflict · principle 이나 hard 인 가정이 이 가운데 하나와 **같은 것을 묻는 것이면** asked 에 그 번호를 쓴다(말이 달라도 정할 것이 같으면 같은 물음이다). 다른 것이면 비운다.
5. summary — 한 문장. 이 일을 시작해도 되는지와 가장 중요한 까닭.

글은 한국어 한두 문장씩, 앞뒤를 모르는 PO 가 읽는다. 파일 · 함수 이름보다 무엇이 어떻게 되는지를 쓴다. 고객 · 사람 이름, 메일, 비밀값은 쓰지 않는다.
읽어 보지 않은 것을 있다고 쓰지 않는다.

## 답 — JSON 하나만
{{"summary": "…", "findings": [{{"kind": "exists|changes|conflict|principle", "about": "…", "why": "…", "asked": "", "options": [{{"name": "…", "pros": "…", "cons": "…", "recommended": true}}]}}],
 "assumptions": [{{"text": "…", "hard": false, "asked": "", "effect": "", "options": []}}], "clarify": [{{"q": "…", "start": "…"}}]}}
"""


def spec_list(repo):
    """있는 스펙 — 이름과 제목 한 줄."""
    d, out = os.path.join(repo, "openspec", "specs"), []
    for cap in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        try:
            with open(os.path.join(d, cap, "spec.md"), encoding="utf-8") as f:
                heads = [x.lstrip("# ").strip() for x in f if x.startswith(("### Requirement:", "### User Story"))]
        except OSError:
            continue
        out.append((cap, heads))
    return out


def options_of(raw, kind):
    """모델이 준 안을 약속한 꼴로. 쓸 수 없으면 기본 두 안."""
    got = []
    for o in raw if isinstance(raw, list) else []:
        if isinstance(o, dict) and str(o.get("name") or "").strip():
            got.append({"name": pf.flat(o["name"], 110), "pros": pf.flat(o.get("pros"), 230), "cons": pf.flat(o.get("cons"), 230), "recommended": o.get("recommended") is True})
    got = got[:4]
    if len(got) < 2:
        keep = {"conflict": "지금 약속을 지키고 요청을 좁힌다", "principle": "원칙을 지키는 방법으로 만든다", "assume": "그렇게 하지 않고 먼저 답을 기다린다"}[kind]
        got = [{"name": keep, "pros": "지금 되는 것이 그대로다", "cons": "요청의 일부가 빠질 수 있다", "recommended": True},
               {"name": "요청대로 한다", "pros": "요청한 그대로 된다", "cons": "약속이 바뀌고 까닭을 적어야 한다", "recommended": False}]
    seen = False
    for o in got:                      # 추천은 하나까지
        o["recommended"], seen = o["recommended"] and not seen, seen or o["recommended"]
    return got


def clean(res, specs, con, asked):
    """모델의 답 → 약속한 꼴. 없는 스펙 · 없는 원칙을 가리킨 것은 버린다."""
    rules = {p["id"]: p for p in (con or {}).get("principles") or []}
    known = {x["id"] for x in asked}
    was = lambda x: x.get("asked") if x.get("asked") in known else ""      # 모르는 번호면 새 물음으로 본다(빠뜨리느니 한 번 더 묻는다)
    names, out, bad = {c for c, _ in specs}, {"findings": [], "assumptions": [], "clarify": [], "asks": []}, []
    for x in (res.get("findings") or [])[:MAX_FIND]:
        x = x if isinstance(x, dict) else {}
        kind, about, why = x.get("kind"), pf.about(x.get("about")), pf.flat(x.get("why"))
        if kind not in ("exists", "changes", "conflict", "principle") or not about or not why:
            bad.append("꼴이 틀림: %s" % about)
            continue
        if kind == "principle":
            m = re.search(r"[A-Z]\d+", about)
            p = rules.get(m.group(0)) if m else None
            if not p:
                bad.append("없는 원칙: %s" % about)
                continue
            about = "%s %s%s" % (p["id"], p["name"], "" if p["confirmed"] else "(초안)")
            gate = p["confirmed"]
        else:
            if kind in ("changes", "conflict") and not any(n in names for n in re.findall(r"[\w.-]+", about)):
                bad.append("없는 스펙: %s" % about)
                continue
            gate = kind == "conflict"
        out["findings"].append({"kind": kind, "about": about, "why": why})
        if gate:
            out["asks"].append({"asked": was(x), "q": pf.flat("%s — %s" % (about, why), 195), "options": options_of(x.get("options"), kind), "hard": False})
    order = [k for k, _ in pf.KINDS]
    out["findings"].sort(key=lambda f: order.index(f["kind"]))
    for i, x in enumerate((res.get("assumptions") or [])[:MAX_ASSUME], 1):
        x = x if isinstance(x, dict) else {"text": x}
        text = pf.flat(x.get("text"))
        if not text:
            continue
        hard = x.get("hard") is True
        out["assumptions"].append({"id": "A%d" % i, "text": text, "hard": hard})
        if hard:
            out["asks"].append({"asked": was(x), "q": pf.flat("이렇게 여기고 시작해도 되나요 — " + text, 195), "options": options_of(x.get("options"), "assume"), "hard": True,
                                "effect": pf.flat(x.get("effect") or "나중에 되돌리기 어려운 일이 이 가정대로 일어나요", 390)})
    for x in (res.get("clarify") or [])[:MAX_CLARIFY]:
        x = x if isinstance(x, dict) else {}
        q, start = pf.flat(x.get("q")), pf.flat(x.get("start"))
        if q and start:
            out["clarify"].append({"q": q, "start": start})
    out["summary"] = pf.flat(res.get("summary"))
    return out, bad


def impact(key, proposal, out):
    """영향 판정(impact.py --apply) → out["impacts"] 또는 out["impactNote"]. 방금 만든 change 는 보드에 뜰 때까지 조금 기다린다."""
    t0 = time.time()
    t_end = t0 + 80
    while time.time() < t_end and key not in {c["key"] for c in (load_json(config.SNAPSHOT_FILE, {}) or {}).get("changes") or []}:
        time.sleep(3)
    with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False) as f:
        f.write(proposal)
    try:
        env = dict(os.environ)
        env.setdefault("IMPACT_TIMEOUT", "180")
        r = subprocess.run([sys.executable, os.path.join(HERE, "impact.py"), "--key", key, "--text-file", f.name, "--apply"],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=max(30, IMPACT_LIMIT - (time.time() - t0)), env=env)
        got = json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {}
        if r.returncode or got.get("status") != "ok":
            out["impactNote"] = got.get("error") or issues.one_line(r.stderr, 160) or "영향 판정이 답하지 않음"
        else:
            out["impacts"], out["impactCost"] = got["impacts"], got.get("cost")
    except (subprocess.TimeoutExpired, ValueError, OSError) as e:
        out["impactNote"] = "영향을 보지 못함(%s)" % type(e).__name__
    finally:
        os.unlink(f.name)


def prior_design(cdir, out):
    """기존 설계 조사(prior.py) — 함께 돌고 제 절(record.md 「## 기존 설계 조사」)은 스스로 쓴다. 못 해도 구현 전 확인은 이어진다."""
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, "prior.py"), cdir], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           text=True, timeout=IMPACT_LIMIT)
        out["prior"] = r.stdout.strip() or issues.one_line(r.stderr, 300)
        m = re.search(r"^기존 설계 조사 .*비용 \$([\d.]+)", r.stdout, re.M)
        out["priorCost"] = float(m.group(1)) if m else 0
    except (subprocess.TimeoutExpired, OSError) as e:
        out["prior"] = "기존 설계를 조사하지 못함(%s) — tools/prior.py 로 다시" % type(e).__name__


def effort_guess(cdir, out):
    """(v1.43) 예상 시간 · 모델과 생각 깊이 추천(effort.py guess) — 함께 돌고 record.md 「## 예상과 모델」은 스스로 쓴다. 못 해도 구현 전 확인은 이어진다."""
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, "effort.py"), "guess", cdir], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           text=True, timeout=IMPACT_LIMIT)
        out["effort"] = r.stdout.strip() or issues.one_line(r.stderr, 300)
    except (subprocess.TimeoutExpired, OSError) as e:
        out["effort"] = "예상 시간을 내지 못함(%s) — tools/effort.py guess 로 다시" % type(e).__name__


def close_prior(rec, name, at, why):
    """조사가 아무것도 남기지 못하고 끝났으면(죽음 · 시간 초과 · 빼고 돌림) 그 사실을 남긴다 — 「아직」 줄이 사라져 관문이 저절로 열리지 않게."""
    got = prior.survey({"record.md": prior._read(rec)})
    if not got or got["state"] == prior.ST_PENDING:
        lines = prior.render({"at": at, "state": prior.ST_FAILED, "summary": why})
        pf.save(rec, lines, name, head=prior.HEAD)
        return True
    return False


def post(asks, repo, key):
    """물을 것 → 승인 요청(progress_report.py question). 되돌리기 어려운 것은 하나씩, 나머지는 한 물음으로. → 올린 것들."""
    done, soft = [], [a for a in asks if not a["hard"]]
    for group, hard in [(soft, False)] * bool(soft) + [([a], True) for a in asks if a["hard"]]:
        with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as f:
            json.dump([{"q": a["q"], "options": a["options"]} for a in group[:8]], f, ensure_ascii=False)
        text = "구현 전 확인: %s" % (group[0]["q"] if len(group) == 1 else "부딪치는 것 %d가지를 어떻게 할지" % len(group))
        args = [sys.executable, os.path.join(ROOT, "collector", "progress_report.py"), "question", text[:158], "--why", "만들기 전에 정하면 다시 만들지 않아요",
                "--choices", f.name, "--change", key] + (["--irreversible", "--effect", group[0]["effect"]] if hard else ["--reversible"])
        r = subprocess.run(args, cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        os.unlink(f.name)
        print(r.stdout.strip())
        if r.returncode == 0:
            done += group
    return done


def main(argv=None):
    ap = argparse.ArgumentParser(prog="preflight.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("change")
    ap.add_argument("--no-ask", action="store_true")
    ap.add_argument("--no-impact", action="store_true")
    ap.add_argument("--no-prior", action="store_true")
    ap.add_argument("--no-effort", action="store_true")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args(argv)
    cdir = os.path.realpath(os.path.expanduser(a.change))
    m = re.fullmatch(r"(.+)/openspec/changes/([^/]+)", cdir.replace(os.sep, "/"))
    if not m or m.group(2) == "archive" or not os.path.isfile(os.path.join(cdir, "proposal.md")):
        print("proposal.md 가 있는 openspec/changes/<이름> 폴더가 아님: %s" % cdir, file=sys.stderr)
        return 2
    repo, name = m.groups()
    with open(os.path.join(cdir, "proposal.md"), encoding="utf-8") as f:
        proposal = textutil.mask(f.read())[:PROPOSAL_MAX]
    repos = config.load_repos()
    short = constitution.short_for(repo, repos)
    key = "%s/%s" % (short, name)
    con, unread = None, ""
    try:
        con = constitution.load(short, repos, worktree=repo) if short else None
    except gitlocal.GitError:
        unread = "컨스티튜션을 읽지 못해 원칙은 보지 않음"      # 없는 것으로 보이지 않게 요약에 남긴다
    rec = os.path.join(cdir, "record.md")
    old = open(rec, encoding="utf-8").read() if os.path.isfile(rec) else None
    before = pf.parse(old)
    asked = (before or {}).get("asked") or []
    specs = spec_list(repo)
    prompt = PROMPT.format(cdir=os.path.relpath(cdir, repo), proposal=proposal, nspecs=len(specs),
                           specs="\n".join("- %s: %s" % (c, issues.one_line(" / ".join(h), 260)) for c, h in specs) or "(아직 없음)",
                           principles=constitution.for_prompt(con) or ("(%s — principle 은 쓰지 않는다)" % unread if unread else "(이 저장소에는 아직 컨스티튜션이 없다 — principle 은 쓰지 않는다)"), max_a=MAX_ASSUME, max_c=MAX_CLARIFY,
                           asked="\n".join("   - %s: %s" % (x["id"], x["q"]) for x in asked) or "   (없음)")
    if a.dry:
        print(prompt)
        return 0
    t0, side = ASK.now(), {}
    ths = [threading.Thread(target=impact, args=(key, proposal, side))] * bool(short and not a.no_impact) + \
          [threading.Thread(target=prior_design, args=(cdir, side))] * (not a.no_prior) + \
          [threading.Thread(target=effort_guess, args=(cdir, side))] * (not a.no_effort)
    for th in ths:
        th.start()
    rd = ASK.run_dir("preflight-" + name[:40], t0)
    judge.prune(ASK.runs_root(), t0, r"preflight-[\w.-]+")
    judge.save(rd, "prompt.md", prompt)
    ok, answer, meta = ASK.ask(prompt, repo, TIMEOUT, tools=("Read", "Grep", "Glob"))
    judge.save(rd, "answer.json", {"ok": ok, "meta": meta, "answer": answer[:40000]})
    for th in ths:
        th.join()
    res = judge.json_from(answer) if ok else None
    at = dt.datetime.fromtimestamp(ASK.now(), KST).strftime("%Y-%m-%d %H:%M")
    if res is None:
        out = {"summary": meta.get("error") or "답을 읽지 못함", "findings": [], "assumptions": [], "clarify": [], "asks": []}
        bad = []
    else:
        out, bad = clean(res, specs, con, asked)
        out["summary"] = " · ".join(x for x in (out["summary"], unread) if x)
    for i in side.get("impacts") or []:
        out["findings"].append({"kind": "overlap", "about": i["key"], "why": "%s — %s" % ("그 일이 이 일을 기다림" if i["effect"] == "wait" else "알아 둘 것", i["why"])})
    new = [x for x in out["asks"] if not x["asked"]]
    posted = post(new, repo, key) if new and short and not a.no_ask else []
    n_ask, n_note = len(out["asks"]), len(out["findings"])
    state = pf.ST_FAILED if res is None else "%s %d" % (pf.ST_ASK, n_ask) if n_ask else "%s %d" % (pf.ST_NOTE, n_note) if n_note else pf.ST_OK
    out.update(at=at, state=state, asked=asked + [{"at": at, "id": "Q%d" % (len(asked) + i), "q": x["q"]} for i, x in enumerate(posted, 1)])
    if res is None and (before or {}).get("state") not in (None, pf.ST_PENDING, pf.ST_FAILED):
        print("다시 확인하지 못함(%s) — %s 의 결과를 그대로 둠" % (out["summary"], before["at"]))      # 이미 보인 가정과 물음을 빈 결과로 덮지 않는다
    else:
        pf.save(rec, pf.render(out), name)
    if not a.no_prior or prior.holding({"record.md": old}):
        why = issues.one_line(side.get("prior") or "", 200) or "조사가 끝나지 않음"
        if close_prior(rec, name, at, "조사를 빼고 확인함" if a.no_prior else why):
            print("기존 설계를 조사하지 못함 — 다시: tools/prior.py %s" % a.change)
    judge.save(rd, "result.json", dict(out, dropped=bad, impact=side))
    print("\n".join(pf.render(out)))
    left = [x["q"] for x in new if x not in posted]
    for x in left:
        print("아직 올리지 못한 물음: %s — progress_report.py question 으로 올리세요" % x)
    if side.get("prior"):
        print("\n" + side["prior"])
    if side.get("effort"):
        print("\n" + side["effort"])
    if side.get("impactNote"):
        print("영향 판정: %s" % side["impactNote"])
    print("걸린 시간 %.0f초 · 비용 $%.2f%s · %s" % (time.time() - t0 if not ASK.env("NOW") else 0, (meta.get("total_cost_usd") or 0) + (side.get("impactCost") or 0) + (side.get("priorCost") or 0),
                                              (" · 버린 답 %d" % len(bad)) if bad else "", rd))
    return 1 if res is None else 3 if n_ask else 0


if __name__ == "__main__":
    sys.exit(main())
