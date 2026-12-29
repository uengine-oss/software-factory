#!/usr/bin/env python3
"""(change 보드 v1.30) 영향 판정 — 한 change 의 방향이 바뀔 때 아직 끝나지 않은 다른 change 가운데 멈추거나 알려야 할 것을 모델이 고른다.

  impact.py --key <바뀐 change> --text-file <새 요청 · 피드백 · 달라진 설계 글> [--apply] [--again]
        → 표준 출력에 JSON 한 덩이: {"status":"ok","what":"무엇이 바뀌나","impacts":[{"key","effect":"wait|notify","until","confidence","why","id"?,"recorded"?,"note"?}],
                                    "candidates":N,"cost":달러,"cached":참|거짓,"runDir":…}
        --apply 면 기다림 기록(waits.json)에 적는다 — 카드에 「대기 중」이 보이고 Accept 가 막힌다. 안 주면 보기만.
        같은 물음(같은 글 · 같은 재료)은 6시간 안에는 다시 묻지 않고 앞 답을 쓴다(--again 이면 다시 물음).

뜻은 모델이 판단한다 — 이 도구는 낱말 · 정규식 · 파일 겹침으로 정하지 않는다(겹친 파일은 재료로 보여 줄 뿐). 구조로만 하는 것:
- 후보: 끝나지 않은 change(접수 ~ 병합 실패) 가운데 proposal 이 있는 것. 고객 비공개 저장소(repos.json customer_private)의 change 는 제 저장소 안에서만 서로 본다.
- 확신이 문턱(0.7) 아래인 wait · 이미 검수 대기인 change 의 wait · 서로 기다리는 고리가 되는 wait 는 notify 로 낮춘다(note 에 까닭).
재료(change 마다): 제목 · 단계 · 요청 · What Changes · design 앞부분 · 지금 계획 · 바뀐 파일 이름 · 바뀐 change 와 겹치는 파일 · 바뀐 change 의 폴더를 품고 있는지 ·
바뀐 change 를 이름으로 가리킨 문서 줄.
모델 부르기 · 회차 폴더는 same-issue.py 와 같은 자리(collector/changeboard/judge.py): IMPACT_CLAUDE · IMPACT_MODEL(기본 opus) · IMPACT_TIMEOUT ·
IMPACT_NOW · IMPACT_RUNS_DIR(기본 ~/.cache/change-board/impact-runs). 종료 코드: 0 됨 · 1 판단 못 함 · 2 인자.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "collector"))
from changeboard import config, gitlocal, issues, judge, textutil, waits, walls as rooms  # noqa: E402
from changeboard.sheet import load_json, save_json  # noqa: E402

SYSTEM = "당신은 소프트웨어 작업들 사이의 의존을 판정한다. 도구 없이, 주어진 재료만 읽고, 요청한 JSON 하나로만 답한다."
ASK = judge.Asker("IMPACT", "impact-runs", extra=["--system-prompt", SYSTEM])
THRESHOLD = 0.7
TIMEOUT = 600
CACHE_SEC = 6 * 3600
RUNS_KEEP_SEC = 30 * 86400
RUN_RE = re.compile(r"\d{8}-\d{6}-impact")
TEXT_MAX = 4000
FILES_MAX = 30
CITES_MAX = 6
SKIP_STAGES = waits.ENDED


def excerpt(text, limit):
    """문서 → 표시를 걷고 빈칸을 줄인 앞부분."""
    return issues.one_line(textutil.mask(re.sub(r"[#*`>|]", "", text or "")), limit)


class Materials:
    def __init__(self, snap_changes, repos):
        self.changes = {c["key"]: c for c in snap_changes}
        self.repos = {r["short"]: r for r in repos}
        self.docs, _ = issues.load_docs(repos)
        self._files = {}

    def files(self, key):
        """그 change 가지에서 바뀐 파일(미커밋 포함 · openspec 아래 뺌)."""
        if key not in self._files:
            c, out = self.changes[key], set()
            wt = (c.get("where") or {}).get("worktree")
            repo = self.repos.get(key.split("/")[0]) or {}
            if wt and os.path.isdir(wt):
                try:
                    ref = gitlocal.base_ref(wt, bool(repo.get("repo")))[0] or "HEAD"
                    out.update(gitlocal.git(["diff", "--name-only", "%s...HEAD" % ref], wt).splitlines())
                    out.update(x[3:] for x in gitlocal.git(["status", "--porcelain"], wt).splitlines())
                except gitlocal.GitError:
                    pass
            self._files[key] = {f.strip('"') for f in out if f and not f.startswith("openspec/")}
        return self._files[key]

    def cites(self, key, name):
        """그 change 의 문서에서 바뀐 change 를 이름으로 가리킨 줄(범위 밖이라고 적은 줄도 그대로 — 뜻은 모델이 읽는다)."""
        out = []
        for d in self.docs._dirs(key)[:1]:
            for fn in sorted(os.listdir(d)) if os.path.isdir(d) else []:
                if fn.endswith(".md") and fn != "record.md":         # 기록은 오늘 있었던 일이라 뺀다
                    out += ["%s: %s" % (fn, excerpt(x, 220)) for x in self.docs.read(key, fn).splitlines() if name in x]
        return out[:CITES_MAX]

    def card(self, key, subject=None):
        """모델에게 보일 한 change. subject = 바뀐 change(겹침을 함께 적는다) — 없으면 바뀐 change 자신이라 더 길게."""
        c, big = self.changes[key], 1 if subject else 3
        plan = ((c.get("progress") or {}).get("plan") or {}).get("now") or {}
        files = sorted(self.files(key))
        d = {"key": key, "title": issues.one_line(c.get("title") or key, 160), "stage": c["stage"], "request": self.docs.request(key, 250 * big),
             "whatChanges": excerpt(textutil.section(self.docs.read(key, "proposal.md"), "What Changes"), 600 * big),
             "design": excerpt(self.docs.read(key, "design.md"), 900 * big), "plan": issues.one_line(plan.get("text"), 200),
             "files": files[:FILES_MAX * big] + (["… 외 %d개" % (len(files) - FILES_MAX * big)] if len(files) > FILES_MAX * big else [])}
        if subject:
            both = sorted(self.files(key) & self.files(subject))
            d["sameFiles"] = both[:FILES_MAX] if len(both) <= FILES_MAX else both[:FILES_MAX] + ["… 모두 %d개" % len(both)]
            d["cites"] = self.cites(key, subject.split("/", 1)[1])
            wt = (c.get("where") or {}).get("worktree")
            own = (self.changes[subject].get("where") or {}).get("worktree")
            d["hasSubjectBranch"] = bool(wt and wt != own and os.path.isdir(os.path.join(wt, "openspec", "changes", subject.split("/", 1)[1])))
        return {k: v for k, v in d.items() if v}


def prompt_of(m, key, text, cands):
    return """한 change(소프트웨어 작업 한 건)의 방향이 바뀝니다. 지금 함께 진행 중인 다른 change 가운데 영향을 받는 것을 고르세요.

## 판단 기준(뜻으로 본다 — 낱말이나 파일이 겹친다고 영향이 있는 것이 아니다)
- wait(멈추고 기다림): 그 change 의 남은 일이, 이번에 바뀌는 것(데이터 구조 · 약속 · 공용 모듈 · 화면 규칙) 위에 서 있다. 지금 계속하면 만든 것을 다시 만들게 된다.
- notify(알리기만): 영향은 있지만 하던 일을 계속해도 된다(나중에 조금 맞추면 됨 · 알고만 있으면 됨).
- 영향이 없으면 넣지 않는다. 같은 화면 · 같은 저장소라는 까닭만으로 넣지 않는다.
- until: design = 새 설계가 정해지면 그에 맞춰 함께 이어 갈 수 있음 · merge = 설계만으로는 안 되고 바뀐 코드가 기본 가지에 있어야 이어 갈 수 있음. 설계로 충분하면 design.
- confidence 는 0~1. why 는 한국어 한 줄 — 그 change 의 무엇이 이번에 바뀌는 무엇에 기대는지. 사람 · 고객 이름, 연락처, 비밀값은 쓰지 않는다.
- hasSubjectBranch 는 그 작업 트리가 바뀌는 change 의 가지를 이미 품고 있다는 사실, sameFiles 는 둘 다 고친 파일,
  cites 는 그 change 의 문서가 바뀌는 change 를 이름으로 가리킨 줄이다(기댄다는 줄도, 제 몫이 아니라는 줄도 있다). 모두 참고다.

## 바뀌는 change
%s

### 이번에 들어온 글(새 요청 · 피드백 · 달라진 설계)
%s

## 함께 진행 중인 change %d개
%s

## 답 — 아래 꼴의 JSON 하나만. key 는 위 목록에 있는 것만. 영향이 없으면 impacts 는 빈 목록:
{"what": "무엇이 어떻게 바뀌는지 한국어 한 줄", "impacts": [{"key": "<key>", "effect": "wait|notify", "until": "design|merge", "confidence": 0.0, "why": "한국어 한 줄"}]}
""" % (json.dumps(m.card(key), ensure_ascii=False), text, len(cands), "\n".join(json.dumps(m.card(k, key), ensure_ascii=False) for k in cands))


def clean(res, cands, changes, threshold):
    """모델의 답 → (영향 목록, 버린 까닭). 꼴만 보고, 멈출 수 없는 wait 는 notify 로 낮춘다."""
    out, bad = [], []
    for x in res["impacts"]:
        x = x if isinstance(x, dict) else {}
        key, effect = str(x.get("key") or "").strip(), x.get("effect")
        try:
            conf = round(max(0.0, min(1.0, float(x.get("confidence")))), 3)
        except (TypeError, ValueError):
            conf = None
        why = issues.one_line(textutil.mask(str(x.get("why") or "")))
        if key not in cands or key in [i["key"] for i in out] or effect not in waits.MODES or conf is None or not why:
            bad.append("꼴이 틀림: %s" % issues.one_line(key, 60))
            continue
        i = {"key": key, "effect": effect, "until": x.get("until") if x.get("until") in waits.UNTILS else "merge", "confidence": conf, "why": why}
        if effect == "wait" and conf < threshold:
            i.update(effect="notify", note="확신이 문턱(%.2f) 아래 — 알리기만" % threshold)
        elif effect == "wait" and changes[key]["stage"] in waits.REVIEWED:
            i.update(effect="notify", note="이미 %s — 되돌리지 않고 알리기만" % changes[key]["stage"])
        out.append(i)
    return sorted(out, key=lambda i: (i["effect"] != "wait", -i["confidence"])), bad


def apply(out, key, now):
    """영향 → 기다림 기록. 스냅숏을 다시 읽는다(모델이 답하는 1~2분 사이에 단계가 바뀌었을 수 있다)."""
    changes = {c["key"]: c for c in (load_json(config.SNAPSHOT_FILE, {}) or {}).get("changes") or []}
    with waits.editing() as data:
        for i in out["impacts"]:
            i["recorded"] = False
            for mode in (i["effect"], "notify"):
                try:
                    w, _ = waits.add(data, changes[i["key"]], changes[key], i["until"], i["why"], "영향 판정", now, mode=mode, what=out["what"],
                                     confidence=i["confidence"])
                    i.update(id=w["id"], effect=w["mode"], recorded=True)
                    if waits.needs_release(w):
                        i["note"] = waits.RELEASE_NOTE % w["on"]
                    break
                except KeyError:
                    i["note"] = "그 사이 보드에서 빠짐 — 적지 않음"
                    break
                except waits.Refused as e:
                    i["note"] = "%s" % e
            if not i["recorded"]:
                i["effect"] = "notify"                  # 적지 못한 멈춤을 「멈춤」으로 내지 않는다


def prune(root, now):
    """30일 지난 회차 폴더(물은 글 · 답)를 지운다 — 이 도구가 만든 이름만."""
    for n in os.listdir(root):
        d = os.path.join(root, n)
        if RUN_RE.fullmatch(n) and not os.path.islink(d) and now - os.path.getmtime(d) > RUNS_KEEP_SEC:
            shutil.rmtree(d, ignore_errors=True)


def done(out, a, t):
    if a.apply and out["impacts"]:
        apply(out, a.key, t)
    out["applied"] = bool(a.apply)
    print(json.dumps(out, ensure_ascii=False))
    for i in out["impacts"]:
        print("%s %s · %.2f — %s%s" % ("멈춤" if i["effect"] == "wait" else "알림", i["key"], i["confidence"], i["why"], (" (%s)" % i["note"]) if i.get("note") else ""),
              file=sys.stderr)
    if not out["impacts"]:
        print("영향받는 change 없음(후보 %d개)" % out["candidates"], file=sys.stderr)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="impact.py", description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split("\n\n", 1)[1])
    ap.add_argument("--key", required=True, help="방향이 바뀐 change(새 요청이면 방금 만든 change)")
    ap.add_argument("--text-file", required=True, help="새 요청 · 피드백 · 달라진 설계 글")
    ap.add_argument("--apply", action="store_true", help="기다림 기록에 적는다(기본은 보기만)")
    ap.add_argument("--again", action="store_true", help="앞 답이 있어도 다시 묻는다")
    ap.add_argument("--threshold", type=float, default=THRESHOLD)
    a = ap.parse_args(argv)
    t = ASK.now()
    try:
        with open(os.path.expanduser(a.text_file), encoding="utf-8", errors="replace") as f:
            text = textutil.mask(f.read().strip())[:TEXT_MAX]
    except OSError as e:
        print("글 파일을 읽지 못함: %s" % e, file=sys.stderr)
        return 2
    repos = config.load_repos()
    changes = (load_json(config.SNAPSHOT_FILE, {}) or {}).get("changes") or []
    m = Materials(changes, repos)
    if a.key not in m.changes or not text:
        print("글이 비었거나 보드가 모르는 change: %s (방금 만들었으면 1분 뒤 다시)" % a.key, file=sys.stderr)
        return 2
    walls = rooms.Walls(repos)
    cands = sorted(k for k, c in m.changes.items() if k != a.key and c["stage"] not in SKIP_STAGES and (c.get("docs") or {}).get("proposal")
                   and walls.same_room(k, a.key))
    if not cands:
        return done({"status": "ok", "what": "", "impacts": [], "candidates": 0, "cost": 0, "cached": False}, a, t)
    prompt = prompt_of(m, a.key, text, cands)
    cache = os.path.join(ASK.runs_root(), "answers.json")
    sig = hashlib.sha1((ASK.model + prompt).encode("utf-8")).hexdigest()
    old = {k: v for k, v in (load_json(cache, {}) or {}).items() if t - v["ts"] < CACHE_SEC}
    if sig in old and not a.again:
        res, cost, cached, rd = old[sig]["res"], 0, True, old[sig]["runDir"]
    else:
        rd, cached = ASK.run_dir("impact", t), False
        prune(ASK.runs_root(), t)
        judge.save(rd, "prompt.md", prompt)
        ok, answer, meta = ASK.ask(prompt, rd, TIMEOUT)
        judge.save(rd, "answer.json", {"ok": ok, "meta": meta, "answer": answer[:40000]})
        res, cost = judge.json_from(answer) if ok else None, meta.get("total_cost_usd")
        if not res or not isinstance(res.get("impacts"), list):
            err = meta.get("error") or "답에 impacts JSON 이 없음"
            print(json.dumps({"status": "판단 못 함", "error": err, "runDir": rd, "cost": cost}, ensure_ascii=False))
            print("영향: 판단 못 함 — %s" % err, file=sys.stderr)
            return 1
        save_json(cache, dict(old, **{sig: {"ts": t, "res": res, "runDir": rd}}))
    impacts, bad = clean(res, cands, m.changes, a.threshold)
    out = {"status": "ok", "key": a.key, "what": issues.one_line(textutil.mask(str(res.get("what") or "")), 300), "impacts": impacts, "dropped": bad,
           "candidates": len(cands), "promptChars": len(prompt), "cost": cost, "cached": cached, "model": ASK.model, "runDir": rd}
    if not cached:
        judge.save(rd, "result.json", out)
    try:
        return done(out, a, t)
    except waits.Broken as e:
        print(str(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
