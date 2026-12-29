"""(v1.35) 구현 전 확인 — record.md 「## 구현 전 확인」 절의 꼴(쓰기 · 읽기)과 카드에 실을 것. 판정은 tools/preflight.py 가 모델에게 묻는다.

절의 꼴(기계가 읽는 줄 — 글은 늘 마지막 칸):
  - 결과 · 2026-12-27 15:20 · 문제 없음 | 알릴 것 N | 물을 것 N | 확인하지 못함 · 요약
  - 가정 · A1 · 글                  (되돌리기 어려운 것은 「가정(되돌리기 어려움)」)
  - 모르는 것 · 물음 → 이렇게 하고 시작함: 글
  - 찾은 것 · 충돌 | 원칙에 어긋남 | 바꾸는 약속 | 겹치는 일 | 이미 있음 · 어디 · 까닭
  - 물음 · 2026-12-27 15:21 · 올린 것의 열쇠, …
새 change 에는 new-change.sh 가 「- 아직 하지 않음」 한 줄을 써 둔다. 이 줄이 남아 있으면 검수 요청이 거절된다(절이 없는 옛 change 는 통과).
"""
import json
import os

from . import textutil

HEAD = textutil.PREFLIGHT_HEAD
PENDING = "- 아직 하지 않음"
ST_OK, ST_NOTE, ST_ASK, ST_FAILED, ST_PENDING = "문제 없음", "알릴 것", "물을 것", "확인하지 못함", "아직"
KINDS = (("conflict", "충돌"), ("principle", "원칙에 어긋남"), ("changes", "바꾸는 약속"), ("overlap", "겹치는 일"), ("exists", "이미 있음"))
KIND_KO = dict(KINDS)
STARTS = " → 이렇게 하고 시작함: "
HARD = "가정(되돌리기 어려움)"
SEP = " · "
COL = "구현 전 확인"                     # 「변경」 탭의 칸
TEXT_MAX = 240


def flat(s, limit=TEXT_MAX):
    s = " ".join(textutil.mask(str(s or "")).split())
    return s if len(s) <= limit else s[:limit - 1] + "…"


def about(s):
    return flat(s, 120).replace(SEP, ", ")


def render(res):
    """확인 결과 → 절의 줄들."""
    out = [SEP.join(["- 결과", res["at"], res["state"], flat(res.get("summary")) or "-"])]
    for x in res.get("assumptions") or []:
        out.append(SEP.join(["- " + (HARD if x.get("hard") else "가정"), x["id"], flat(x["text"])]))
    for x in res.get("clarify") or []:
        out.append("- 모르는 것" + SEP + flat(x["q"]) + STARTS + flat(x["start"]))
    for x in res.get("findings") or []:
        out.append(SEP.join(["- 찾은 것", KIND_KO[x["kind"]], about(x["about"]), flat(x["why"])]))
    for x in res.get("asked") or []:
        out.append(SEP.join(["- 물음", x["at"], x["id"], flat(x["q"])]))
    return out


def put(record, lines, name="", head=HEAD):
    """record.md 글(없으면 None)의 절을 새 줄로 갈아 끼운 글. 절이 없으면 첫 「## 」 절 앞(없으면 끝)에 만든다 — 머리글을 이 절 안으로 삼키지 않는다."""
    text = record or "# 기록 — %s\n" % name
    all_ = text.rstrip("\n").split("\n")
    span = textutil._section_span(all_, head)
    if span:
        front, tail = all_[:span[0]], all_[span[1]:]
    else:
        i = next((i for i, x in enumerate(all_) if x.startswith("## ")), len(all_))
        front, tail = all_[:i], all_[i:]
        while front and not front[-1].strip():
            front.pop()
        front += [""] * bool(front)
    return "\n".join(front + [head, ""] + lines + ([""] if tail else []) + tail) + "\n"


def save(path, lines, name="", head=HEAD):
    """절을 갈아 끼워 쓴다. 수집기가 같은 파일에 피드백 줄을 붙일 수 있어, 바꿔 넣기 직전에 달라졌으면 다시 읽어 만든다."""
    def read():
        try:
            with open(path, encoding="utf-8") as f:
                return f.read()
        except OSError:
            return None
    tmp = "%s.%d.tmp" % (path, os.getpid())
    try:
        for _ in range(20):
            old = read()
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(put(old, lines, name, head))
            if read() == old:
                break
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def parse(record):
    """→ {"state", "at", "summary", "assumptions", "clarify", "findings", "asked"} · 절이 없으면 None."""
    if not record:
        return None
    lines = record.splitlines()
    span = textutil._section_span(lines, HEAD)
    if not span:
        return None
    out = {"state": ST_PENDING, "at": "", "summary": "", "assumptions": [], "clarify": [], "findings": [], "asked": []}
    ko = {v: k for k, v in KINDS}
    for line in lines[span[0] + 1:span[1]]:
        p = line.strip().split(SEP)
        if p[0] == "- 결과" and len(p) >= 4:
            out.update(at=p[1], state=p[2], summary="" if p[3] == "-" else SEP.join(p[3:]))
        elif p[0] in ("- 가정", "- " + HARD) and len(p) >= 3:
            out["assumptions"].append({"id": p[1], "text": SEP.join(p[2:]), "hard": p[0] != "- 가정"})
        elif p[0] == "- 모르는 것" and STARTS in line:
            q, start = SEP.join(p[1:]).split(STARTS, 1)
            out["clarify"].append({"q": q, "start": start})
        elif p[0] == "- 찾은 것" and len(p) >= 4 and p[1] in ko:
            out["findings"].append({"kind": ko[p[1]], "about": p[2], "why": SEP.join(p[3:])})
        elif p[0] == "- 물음" and len(p) >= 4:
            out["asked"].append({"at": p[1], "id": p[2], "q": SEP.join(p[3:])})
    return out


def card(docs):
    """change 문서 → 카드 · 자세히에 실을 것(없으면 None). 스펙이 쓰였으면 가정과 모르는 것은 스펙의 것이 이긴다(from: "spec")."""
    from . import specmerge
    docs = docs or {}
    got = parse(docs.get("record.md"))
    ass, qs = [], []
    for cap, text in sorted((docs.get("specs") or {}).items()):
        if text and specmerge.is_story(text):
            try:
                a, q = specmerge.assumptions(text)
            except specmerge.SpecError:
                continue
            ass += [{"id": x["id"], "text": flat(x["text"], 400), "hard": False, "spec": cap} for x in a]
            qs += [{"q": flat(x, 400), "start": "", "spec": cap} for x in q]
    if not got and not ass and not qs:
        return None
    got = got or {"state": "", "at": "", "summary": "", "assumptions": [], "clarify": [], "findings": [], "asked": []}
    got["from"] = "spec" if ass or qs else "check"
    if ass or qs:
        got["assumptions"], got["clarify"] = ass, qs
    return got


def line(c):
    """카드 한 줄 — 「문제 없음 · 가정 3 · 모르는 것 1」."""
    if not c:
        return ""
    n = [("가정", len(c["assumptions"])), ("모르는 것", len(c["clarify"]))]
    return SEP.join([x for x in [c["state"]] if x] + ["%s %d" % (k, v) for k, v in n if v])


def cell(c):
    """「구현 전 확인」 칸 — 첫 줄은 사람이 읽는 한 줄, 다음 줄은 화면이 읽는 JSON."""
    return "%s\n%s" % (line(c), json.dumps(c, ensure_ascii=False, separators=(",", ":"))) if c else ""
