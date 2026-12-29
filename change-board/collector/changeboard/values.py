"""(v1.32) 비즈니스 가치(BV) — change 마다의 점수 장부(<STATE_DIR>/values.json) · 「가치」 탭 · 자동 채점 깨우기.

BV = 지연 비용 = 사용자/비즈니스 가치 + 시간 중요도 + 리스크 감소 · 기회 창출. 항목마다 피보나치 1~21 하나. 구현 비용이 0 에 가까워 작업 크기로 나누지 않는다.
- AI 의 점수(ai)와 PO 의 점수(po)를 다른 자리에 둔다 — 쓰는 점수는 PO 것이 먼저라, AI 가 몇 번을 다시 매겨도 PO 점수를 덮을 길이 없다.
- 매기는 일은 tools/value-score.py(모델). 수집기 회차는 여기서 채점할 것이 있으면 그것을 따로 띄우기만 하고 기다리지 않는다. 못 매기면 간격을 늘려
  TRIES 번까지만 다시 한다.
- 장부는 change 가 보드(30일) · 사람 통계(365일)에서 빠져도 남는다 — 누적 가치가 시간이 지났다고 줄지 않게. 그래서 단계 · 끝난 때 · 참여자도 여기 비춰 둔다.
- 참여자 배분은 people_weights 한 곳에서 정한다.
- (v1.34) 재작업 · 오류 수정은 새 기능의 약 절반이다. 모델은 「새 일이라면 몇 점」(ai.full)과 「고치는 일인지 · 새로 더한 몫 · 예외」(ai.rework)만 말하고, 절반으로
  낮추는 셈은 settle 한 곳이 한다 — 앞 작업의 점수나 이음이 나중에 바뀌어도 모델을 다시 부르지 않고 맞는다.
고치는 곳은 모두 values.lock 을 잡고 읽어 고친 뒤 임시 파일로 바꿔 넣는다. 깨진 파일은 덮어쓰지 않는다(Broken).
"""
import contextlib
import functools
import itertools
import json
import math
import os
import re
import subprocess
import sys

from . import config, filelock, issues, people, textutil
from .core import iso, to_epoch

FIB = (1, 2, 3, 5, 8, 13, 21)
ITEMS = (("user", "사용자 · 비즈니스 가치"), ("time", "시간 중요도"), ("risk", "리스크 감소 · 기회 창출"))
KEYS = tuple(k for k, _ in ITEMS)
AI, PO = "AI 채점", "PO 확정"
DROPPED, DONE = "버림", "종료"
TRIES = 5                                    # 한 change 를 저절로 매겨 보는 횟수
WAITS = (600, 1800, 7200, 28800)             # 못 매긴 뒤 다음 시도까지(초)
REFS_MAX, WHY_MAX, LOG_MAX, GIST_MAX = 3, 90, 20, 140
TAB = "가치"
HEADER = ["key", "저장소", "제목", "단계", "유형", "만든 때", "끝난 때"] + [n for _, n in ITEMS] + [
    "BV", "정한 쪽", "정한 사람", "정한 때", "AI 점수", "근거", "참고한 change", "참여자", "이력", "상태", "재작업"]
KIND = "value"
BAD_SCORES = "거절: 점수는 user · time · risk 세 항목 모두 1 · 2 · 3 · 5 · 8 · 13 · 21 가운데 하나"
SCORE_RE = re.compile(r"user=(\d{1,3}) time=(\d{1,3}) risk=(\d{1,3})")
_WORKERS = []                                # 띄운 채점기(기다리지 않음)


class Broken(Exception):
    pass


# ---- 장부 --------------------------------------------------------------------------------------------

def path():
    return os.path.join(config.STATE_DIR, "values.json")


def load():
    """{"version", "values": {key: 항목}}. 없으면 빈 것, 깨졌으면 Broken."""
    try:
        with open(path(), encoding="utf-8") as f:
            d = json.load(f)
    except FileNotFoundError:
        d = {}
    except (OSError, ValueError) as e:
        raise Broken("values.json 을 읽지 못함 — 손으로 고치거나 옮긴 뒤 다시(%s)" % str(e)[:120])
    if not isinstance(d, dict) or not isinstance(d.get("values", {}), dict) or not all(isinstance(v, dict) for v in d.get("values", {}).values()):
        raise Broken("values.json 꼴이 틀림 — 손으로 고치거나 옮긴 뒤 다시")
    d.setdefault("version", 1)
    d.setdefault("values", {})
    return d


@contextlib.contextmanager
def editing():
    """잠금 → 읽기 → (고침) → 바뀌었으면 저장. 안에서 예외가 나면 저장하지 않는다."""
    from .sheet import save_json
    with filelock.held(os.path.join(config.STATE_DIR, "values.lock")):
        data = load()
        before = json.dumps(data, sort_keys=True)
        yield data
        if json.dumps(data, sort_keys=True) != before:
            save_json(path(), data)


# ---- 점수 --------------------------------------------------------------------------------------------

def check(scores):
    """세 항목이 모두 피보나치 값이면 그대로 {"user", "time", "risk"}, 아니면 None(1.0 · "3" · 참 같은 것도 받지 않는다)."""
    if not isinstance(scores, dict):
        return None
    v = [scores.get(k) for k in KEYS]
    return dict(zip(KEYS, v)) if all(type(x) is int and x in FIB for x in v) else None


def parse(text):
    """받은 사건 글 `user=8 time=3 risk=5`(약속한 꼴) → 점수 또는 None."""
    m = SCORE_RE.fullmatch((text or "").strip())
    return check(dict(zip(KEYS, map(int, m.groups())))) if m else None


def bv(scores):
    return sum(scores[k] for k in KEYS)


def current(e):
    """쓰는 점수 → (점수, 정한 쪽). PO 가 정한 것이 먼저. 없으면 (None, None)."""
    for side, name in (("po", PO), ("ai", AI)):
        if e.get(side):
            return e[side]["scores"], name
    return None, None


def seen(e):
    """채점 모델에게 보이는 점수 → (점수, 정한 쪽). AI 것은 재작업이라 낮추기 전 점수다 — 모델이 견주는 눈금을 하나로 둔다."""
    s, side = current(e)
    return (e["ai"].get("full") or s if side == AI else s), side


def _log(e, side, who, scores, now, old):
    e.setdefault("log", []).append({"at": iso(now), "side": side, "who": who, "from": old, "to": scores})
    del e["log"][:-LOG_MAX]


def set_po(data, key, scores, who, now):
    """PO 가 정함 → 바뀌었는지(이미 PO 가 정한 같은 점수면 False)."""
    e = data["values"].setdefault(key, {})
    if (e.get("po") or {}).get("scores") == scores:
        return False
    _log(e, PO, who, scores, now, current(e)[0])
    e["po"] = {"scores": scores, "who": who, "at": iso(now)}
    return True


def set_ai(data, key, scores, why, refs, now, pool=0, gist="", rework=None):
    """AI 가 매김. scores = 새 일이라고 보고 매긴 점수, rework = 고치는 일인지의 판단(아래 꼴, None 이면 아직 판단하지 않음).
    PO 가 정한 점수가 있으면 비교 자료로만 남고 쓰는 점수 · 이력은 그대로다."""
    e = data["values"].setdefault(key, {})
    old = (e.get("ai") or {}).get("scores")
    e["ai"] = {"scores": old, "full": scores, "at": iso(now), "why": why, "refs": refs, "pool": pool}
    if rework is not None:
        e["ai"]["rework"] = rework
    e["gist"] = gist
    for k in ("tries", "next", "error"):
        e.pop(k, None)
    settle(data, now, fresh=key)


def set_rework(data, key, rework, now):
    """이미 매긴 AI 점수에 고치는 일인지의 판단만 더한다(새 일이라면의 점수는 그대로)."""
    ai = data["values"][key]["ai"]
    ai.setdefault("full", ai["scores"])
    ai["rework"] = rework
    settle(data, now)


# ---- (v1.34) 재작업 · 오류 수정은 약 절반 ---------------------------------------------------------------------
# rework = {"is": 고치는 일인가, "why": 까닭, "new": 새로 더한 몫의 점수 또는 None, "newWhy", "urgent": 낮추지 않는 까닭 또는 ""}

@functools.lru_cache(maxsize=4096)
def fit(vec, cap, top=(21, 21, 21)):
    """세 항목의 목표(소수) → 눈금(1~21) 셋. 합이 목표의 90% 이상(위로는 반올림까지, cap 은 넘지 않음, 항목마다 top 까지)인 것 가운데 항목 비율이 가장 비슷한 것.
    합만 맞추면 8 · 8 · 8 의 절반이 2 · 5 · 5 처럼 한 항목만 푹 꺼진다. 그런 것이 없으면 합이 가장 가까운 것."""
    want = sum(vec)
    shape = [max(v, 0.5) for v in vec]
    best = min((t for t in itertools.product(FIB, repeat=3) if sum(t) <= max(3, cap) and all(a <= b for a, b in zip(t, top))),
               key=lambda t: (0 if -max(0.5, want * 0.1) <= round(sum(t) - want, 3) <= 0.5 else round(abs(sum(t) - want), 3), round(sum(math.log(a / b) ** 2 for a, b in zip(t, shape)), 6), -sum(t), t))
    return dict(zip(KEYS, best))


def origin(vals, e):
    """이 일이 고치는 원래 change — 이음(chain: 바로 앞 → 뿌리)에서 가장 뿌리에 가까운, 버리지 않았고 점수가 있는 것. 없으면 None."""
    for k in reversed(e.get("chain") or []):
        o = vals.get(k) or {}
        if o.get("stage") != DROPPED and (o.get("po") or o.get("ai")):
            return k
    return None


def reworked(e):
    """이 줄이 재작업 · 오류 수정인가 — 이음이 있으면 그것으로, 없으면 모델의 판단."""
    return bool(e.get("chain") or ((e.get("ai") or {}).get("rework") or {}).get("is"))


def lowered(e, base=None, left=None):
    """AI 점수 하나를 낮춘다. base = 원래 change 의 BV(없으면 이 일 자신의 절반), left = 원래 점수에서 아직 재작업으로 쓰지 않은 만큼.
    새로 더한 몫은 온전히 더하고, 낮추기 전 점수를 넘지 않는다. 항목의 비율은 이 일의 것(근거 글이 그 비율을 설명하므로)."""
    full = e["ai"]["full"]
    new = e["ai"]["rework"].get("new") or dict.fromkeys(KEYS, 0)
    old = [max(full[k] - new[k], 0) for k in KEYS]
    if not any(old):
        old = [full[k] for k in KEYS]
    goal = sum(old) / 2 if base is None else min(base / 2, max(left, 0))
    cap = bv(full) if base is None else min(bv(full), max(left, 0) + bv(new))
    return fit(tuple(round(o * goal / sum(old) + new[k], 4) for o, k in zip(old, KEYS)), cap, tuple(full[k] for k in KEYS))


def fixing(e, scores=None):
    """이 일의 점수 가운데 고치는 몫(새로 더한 몫을 뺀 것)."""
    s, new = e["po"]["scores"] if e.get("po") else scores or e["ai"]["scores"], e["ai"]["rework"].get("new")
    return max(0, bv(s) - (bv(new) if new else 0))


def settle(data, now, fresh=None):
    """AI 점수를 규칙에 맞춘다(모델을 부르지 않는다) → 바뀐 key 들. 판단(ai.rework)이 있는 줄만 건드리고 PO 점수는 손대지 않는다. fresh = 방금 매긴 key.
    같은 원래 change 를 고치는 일이 여럿이면 저마다 원래 점수의 절반이되, 모두 더해 원래 점수를 넘지 않게 만든 순으로 나눈다(다 썼으면 가장 낮은 1 · 1 · 1)."""
    vals, changed, bases, spent = data["values"], [], {}, {}
    roots = {k: origin(vals, e) for k, e in vals.items() if e.get("ai") and ("rework" in e["ai"] or k == fresh)}
    for k in sorted(roots, key=lambda x: (roots[x] is not None, vals[x].get("createdAt") or "", x)):       # 원래 change 가 될 수 있는 것부터
        e, root = vals[k], roots[k]
        ai, was = e["ai"], current(e)[0]
        j = ai.get("rework") or {}
        ai.pop("from", None)
        if not j or not reworked(e):
            scores = ai["full"]
        elif not root:
            scores = ai["full"] if j.get("urgent") else lowered(e)
        else:
            r = vals[root]
            if root not in spent:             # 원래 change 자신이 오류 수정이라 낮춰졌으면 그 낮추기 전 값이 기준이고, 제가 받은 몫부터 나눠 쓴 것으로 친다 — 절반의 절반이 되지 않게
                low = not r.get("po") and "rework" in r["ai"] and r["ai"]["scores"] != r["ai"]["full"]
                bases[root] = bv(r["ai"]["full"] if low else current(r)[0])
                spent[root] = fixing(r) if low else 0
            base, used = bases[root], spent[root]
            scores = ai["full"] if j.get("urgent") else lowered(e, base, base - used)
            ai["from"] = {"key": root, "bv": base, "spent": used}
            if e.get("stage") != DROPPED and not j.get("urgent"):       # 예외는 원래 값을 나눠 쓰지 않는다
                spent[root] = used + fixing(e, scores)
        if ai["scores"] != scores:
            if not e.get("po"):
                _log(e, AI, "AI", scores, now, was)
            ai["scores"] = scores
            changed.append(k)
    return changed


def set_failed(data, key, error, now, again=True):
    """못 매김 한 번. 채점기는 묻기 전에 먼저 한 번으로 적어 두고(도중에 죽어도 쉬는 시간과 다섯 번 상한이 듣게), 안 되면 again=False 로 까닭만 바꾼다."""
    e = data["values"].setdefault(key, {})
    n = e["tries"] = e.get("tries", 0) + (1 if again else 0)
    e["error"] = issues.one_line(textutil.mask(error), 120)
    e["next"] = iso(now + WAITS[min(max(n, 1), len(WAITS)) - 1])


def due(data, now):
    """저절로 채점할 key — 진행 중에 한 번이라도 본 change(auto) 가운데 AI 점수가 없고, 다시 해 볼 때가 된 것(만든 순)."""
    out = [(e.get("createdAt") or "", k) for k, e in data["values"].items()
           if e.get("auto") and not e.get("ai") and e.get("tries", 0) < TRIES and (to_epoch(e.get("next")) or 0) <= now]
    return [k for _, k in sorted(out)]


# ---- 참여자 배분 — 방식을 바꾸는 곳은 여기 하나 --------------------------------------------------------------

NOT_WORK = {"마케팅", "홍보 안 함"}          # 끝난 뒤의 홍보 — 만든 가치의 몫이 아니다
NOT_PEOPLE = {people.UNKNOWN, people.CHAT, people.VOICE, people.NOBODY, "오케스트레이터", "조사 에이전트", "수집기", "AI", ""}


def people_weights(entry):
    """사람 통계 항목(people.change_entry) → {이름: 몫}. 지금은 요청 · 승인 · 검수 · 피드백 · 연구로 손댄 사람마다 1 — 역할이 여럿이어도 한 번.
    한 사람의 가치 = BV × 몫 ÷ 몫의 합(대시보드가 나눔). 비면 「참여자 모름」. 역할마다 다르게 하려면 여기의 1 을 바꾼다.
    요청자는 「대시보드」로 온 것만 사람 이름이다(채팅 · 음성 · 그 밖은 받은 곳의 이름)."""
    names = [a.get("name") for a in entry.get("acts") or [] if a.get("role") != people.REGISTRANT and a.get("act") not in NOT_WORK]
    if entry.get("via") == "대시보드":
        names.append(entry.get("requester"))
    return {n: 1 for n in sorted({people.clean_name(x) for x in names} - NOT_PEOPLE)}


# ---- 수집기 회차 ---------------------------------------------------------------------------------------

def meta(entry):
    """사람 통계 항목에서 장부에 비춰 둘 것."""
    return {"repo": entry.get("repoShort") or entry["key"].split("/")[0], "title": issues.one_line(entry.get("title") or entry["key"], 160), "stage": entry.get("stage"),
            "type": entry.get("type"), "createdAt": entry.get("createdAt"), "endedAt": entry.get("endedAt"), "people": people_weights(entry),
            "chain": entry.get("chain") or []}


def metas(stats, vals):
    """meta 를 모두 → {key: …}. 통계는 365일이 지난 change 를 버리므로, 고치는 change 가 통계에 없고 장부에만 있으면 거기서 이음을 이어 붙인다 —
    오래되어 빠진 것 때문에 낮춘 점수가 되돌아가지 않게. 사람이 이음을 풀면(follows 가 비거나 「관련」) 이어 붙이지 않는다."""
    by, out = {e["key"]: e for e in stats}, {}
    for k, e in by.items():
        m = out[k] = meta(e)
        chain = m["chain"] = list(m["chain"])
        last = by.get(chain[-1]) if chain else e
        p = last.get("follows") if last and last.get("followsKind") != "related" else None
        if p and p not in by and p in vals:
            chain += [x for x in [p] + (vals[p].get("chain") or []) if x != k and x not in chain]
    return out


def step(data, changes, stats):
    """단계 · 끝난 때 · 참여자를 맞추고, 새로 채점할 change 의 자리를 만든다. 이미 끝난 것은 만들지 않는다(그건 value-score.py --all)."""
    vals = data["values"]
    for c in changes:
        if (c.get("docs") or {}).get("proposal") and c.get("stage") not in (DROPPED, DONE):
            vals.setdefault(c["key"], {})["auto"] = True
    for k, m in metas(stats, vals).items():
        if k in vals:
            vals[k].update(m)
    for k in [k for k, e in vals.items() if e.get("stage") == DROPPED and not current(e)[0]]:
        del vals[k]


def cycle(changes, stats, now, log=None):
    """(v1.34) 앞 작업의 점수 · 이음이 바뀌었으면 재작업 점수도 맞춘다(settle). → 「가치」 탭 줄. 채점할 것이 있으면 채점기를 따로 띄운다(기다리지 않음). 기록이 깨졌으면 Broken(탭은 건드리지 않게)."""
    with editing() as data:
        step(data, changes, stats)
        settle(data, now)
    if due(data, now) and os.environ.get("CHANGEBOARD_VALUE_AUTO") == "on":
        wake(log)
    return rows(data)


def run_lock():
    return os.path.join(config.STATE_DIR, "value-score.lock")


def wake(log=None):
    """채점기를 새 세션으로 띄운다(launchd 가 회차를 끝낼 때 함께 죽지 않게). 이미 돌고 있으면 두지 않는다."""
    try:
        with filelock.held(run_lock(), blocking=False):
            pass
    except OSError:
        return
    script = os.path.join(os.path.dirname(config.COLLECTOR_DIR), "tools", "value-score.py")
    kw = {"creationflags": 0x00000008 | 0x00000200} if os.name == "nt" else {"start_new_session": True}
    with open(os.path.join(config.STATE_DIR, "value-score.out"), "wb") as lf:       # 마지막 한 번 것만 남긴다
        _WORKERS.append(subprocess.Popen([sys.executable, script, "--auto"], stdin=subprocess.DEVNULL, stdout=lf, stderr=lf, close_fds=True, **kw))
    if log:
        log("가치 채점 시작(뒤에서)")


# ---- 「가치」 탭 -----------------------------------------------------------------------------------------

def csv(scores):
    return ",".join(str(scores[k]) for k in KEYS) if scores else ""


def rework_text(e):
    """「재작업」 칸 — 재작업 · 오류 수정으로 판단한 것만. 줄마다 `<이름> · <값>`(CONTRACT 「비즈니스 가치」)."""
    ai = e.get("ai") or {}
    j = ai.get("rework")
    if not j or not reworked(e):
        return ""
    f = ai.get("from")
    out = ["고침 · %s · %d · %d" % (f["key"], f["bv"], f["spent"]) if f else "고침 · 옛 기능", "낮추기 전 · " + csv(ai["full"])]
    if j.get("new"):
        out.append("새 몫 · %s · %s" % (csv(j["new"]), j.get("newWhy") or ""))
    if j.get("urgent"):
        out.append("예외 · " + j["urgent"])
    if not j.get("is"):                      # 이음이 모델의 판단보다 먼저 — 모델의 까닭은 「새 일인 까닭」이라 여기 맞지 않는다
        out.append("까닭 · 앞 작업을 고치는 change 로 이어져 있음")
    elif j.get("why"):
        out.append("까닭 · " + j["why"])
    return "\n".join(out)


def row(key, e):
    s, side = current(e)
    ai, po = e.get("ai") or {}, e.get("po") or {}
    state = "" if ai or s else "채점 못 함 · %s" % (e.get("error") or "?") if e.get("tries", 0) >= TRIES else "채점 기다림"
    return [key, e.get("repo") or key.split("/")[0], e.get("title") or key, e.get("stage") or "", e.get("type") or "", e.get("createdAt") or "", e.get("endedAt") or ""] + [
        s[k] if s else "" for k in KEYS] + [
        bv(s) if s else "", side or "", po.get("who") or ("AI" if s else ""), (po or ai).get("at") or "", csv(ai.get("scores")),
        "\n".join("%s · %s" % (k, ai["why"][k]) for k in KEYS if (ai.get("why") or {}).get(k)),
        "\n".join(" · ".join([r["key"], csv(r["scores"]), "PO" if r["side"] == PO else "AI", r["why"]]) for r in ai.get("refs") or []),
        "\n".join("%s · %s" % (n, w) for n, w in sorted((e.get("people") or {}).items())),
        "\n".join(" · ".join([x["at"], x["side"], x["who"], (csv(x["from"]) or "-") + " → " + csv(x["to"])]) for x in e.get("log") or []), state, rework_text(e)]


def rows(data):
    return [row(k, e) for k, e in sorted(data["values"].items())]


def public(rs):
    return [dict(zip(HEADER, r)) for r in rs]
