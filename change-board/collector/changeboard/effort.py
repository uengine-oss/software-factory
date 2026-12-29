"""(v1.43) 예상 시간 · 모델과 생각 깊이 — change 마다의 장부(<STATE_DIR>/effort.json), 예상 식, 「예상 시간」 · 「예상 식」 탭.

장부의 칸(change 하나): facts 시작할 때 알 수 있는 것(모델이 요청을 읽고 정함) · actual 실제로 일한 시간(effort_time — 대화 기록의 시각) ·
advice AI 추천 · pick 사람이 고른 것 · estimate 그때 낸 예상 · mock 화면 시안 ·
run (v1.44) 구현 중에 지금까지 일한 시간(effort_live — 작업 진행 기록의 시각). 서로 다른 자리라 AI 가 사람이 고른 것을 덮지 않는다.

- 예상에 쓰는 것은 시작할 때 아는 것뿐이다. 끝난 뒤에야 아는 것(바뀐 줄 수 · 커밋 수 · 영상 편 수)은 넣지 않는다.
- 식은 로그 시간의 정규화 선형 회귀 하나. 앞선 일로 맞추고 뒤따른 일을 맞혀 보아(backtest) 중앙값보다 덜 틀릴 때만 쓴다. 다시 맞춘 식도 지금 식보다 덜 틀릴 때만 바꾼다.
- 고객 비공개 저장소의 일은 제 저장소 안에서만 쓴다(walls) — 함께 쓰는 식을 배우는 자료에도 넣지 않는다.
고치는 곳은 모두 effort.lock 을 잡고 읽어 고친 뒤 바꿔 넣는다. 깨진 파일은 덮어쓰지 않는다(Broken).
"""
import contextlib
import json
import math
import os
import re
import subprocess
import sys

from . import config, effort_fit as fitting, effort_live, filelock, issues, queues, textutil, waits, walls
from .core import iso, to_epoch

# 에이전트를 띄우는 도구(Agent)가 받는 값 그대로. 도구가 바뀌면 여기만 고친다.
MODELS = ("haiku", "sonnet", "opus", "fable")
EFFORTS = ("low", "medium", "high", "xhigh", "max")
HAND_ONLY = {"model": ("fable",), "effort": ("max",)}      # 비용이 커 사람이 고를 때만 — 추천에 나오면 버린다
UI = ("auto", "on", "off")
LIMIT_MIN = 60                                               # 예상(가운데)이 이보다 길고 화면이 있으면 시안 먼저(분) — CHANGEBOARD_MOCK_MIN


class Broken(Exception):
    pass


def path():
    return os.path.join(config.STATE_DIR, "effort.json")


def load():
    try:
        with open(path(), encoding="utf-8") as f:
            d = json.load(f)
    except FileNotFoundError:
        d = {}
    except (OSError, ValueError) as e:
        raise Broken("effort.json 을 읽지 못함 — 손으로 고치거나 옮긴 뒤 다시(%s)" % str(e)[:120])
    if not isinstance(d, dict) or not isinstance(d.get("changes", {}), dict):
        raise Broken("effort.json 꼴이 틀림 — 손으로 고치거나 옮긴 뒤 다시")
    d.setdefault("version", 1)
    d.setdefault("changes", {})
    return d


@contextlib.contextmanager
def editing():
    from .sheet import save_json
    with filelock.held(os.path.join(config.STATE_DIR, "effort.lock")):
        data = load()
        before = json.dumps(data, sort_keys=True)
        yield data
        if json.dumps(data, sort_keys=True) != before:
            save_json(path(), data)


# ---- 고르기 ------------------------------------------------------------------------------------------

KIND = "effort"                    # 받은 사건의 종류 — 글은 `model=opus effort=high ui=on`(하나 이상)
AI_WORD = "ai"                     # 이 값이면 고른 것을 지우고 AI 추천으로 돌아간다
TOKENS = {"model": MODELS + (AI_WORD,), "effort": EFFORTS + (AI_WORD,), "ui": UI}
BAD_PICK = "거절: model=%s · effort=%s · ui=%s 가운데서 골라 주세요" % ("|".join(MODELS + (AI_WORD,)), "|".join(EFFORTS + (AI_WORD,)), "|".join(UI))
WHY_MAX = 120


def token(word):
    """약속한 낱말 하나 → (칸, 값) 또는 None. 새 요청 첫 줄과 effort 사건이 함께 쓴다."""
    k, eq, v = (word or "").partition("=")
    return (k, v) if eq and v in TOKENS.get(k, ()) else None


def parse_pick(text):
    """`model=… effort=… ui=…` → {칸: 값} 또는 None(모르는 낱말이 하나라도 있으면 받지 않는다)."""
    got = [token(w) for w in (text or "").split()]
    return dict(got) if got and all(got) and len({k for k, _ in got}) == len(got) else None


def set_pick(data, key, pick, who, now):
    """사람이 고른 것을 얹는다 → 바뀌었는지. ai · auto 는 고른 것을 지운다."""
    e = data["changes"].setdefault(key, {})
    old = {k: v for k, v in (e.get("pick") or {}).items() if k in TOKENS}
    new = {k: v for k, v in dict(old, **pick).items() if v not in (AI_WORD, "auto")}
    if new == old:
        return False
    e.setdefault("picks", []).append({"at": iso(now), "by": who, "from": old, "to": new})
    del e["picks"][:-20]
    e["pick"] = dict(new, by=who, at=iso(now))
    return True


def repick(data, key, pick, who, wall, now):
    """고른 것을 얹고, 요인을 이미 읽었으면 그 모델로 예상을 다시 낸다 → 바뀌었는지."""
    if not set_pick(data, key, pick, who, now):
        return False
    if data["changes"][key].get("facts"):
        reestimate(data, key, wall, now)
    return True


def reestimate(data, key, wall, now):
    """예상을 다시 낸다 — 앞의 것은 was 에 남긴다. 구현이 끝났으면 카드에 보였던 그대로 둔다(예상 없이 끝난 일도 — 끝난 뒤의 값으로 맞았는지 세지 않게)."""
    e = data["changes"][key]
    old = e.get("estimate") or {}
    if e.get("actual") or e.get("resultAt"):
        e.setdefault("estimate", {"none": "구현이 끝나 예상을 내지 않음", "at": iso(now)})
        return
    e["estimate"] = estimate(data, key, wall, now)
    if old.get("mid") and old["mid"] != e["estimate"].get("mid"):
        e.setdefault("was", []).append(old)


def ask_pick(data, fp, pick, who, now):
    """새 요청에서 고른 것 — 아직 change 가 없으니 요청 지문에 달아 둔다. change 로 이어지면 land 가 옮긴다."""
    data.setdefault("asked", {})[fp] = {"pick": pick, "by": who, "at": iso(now)}


def land(data, requests, now, wall):
    """요청에서 고른 것을 그 요청으로 만든 change 로 옮긴다(requests.json 의 이음). 사람이 카드에서 이미 고쳤으면 그대로 둔다."""
    for fp in list(data.get("asked") or {}):
        r, a = (requests or {}).get(fp) or {}, data["asked"][fp]
        for key in r.get("keys") or ([r["key"]] if r.get("key") else []):
            if key not in a.setdefault("landed", []):
                if not (data["changes"].get(key) or {}).get("picks"):
                    repick(data, key, a["pick"], a["by"], wall, to_epoch(a["at"]) or now)
                a["landed"].append(key)
        if now - (to_epoch(a["at"]) or now) > 60 * 86400:
            del data["asked"][fp]


def clean_advice(raw):
    """모델의 추천 → {"model", "effort", "why"} 또는 None. 도구가 받지 않는 값 · 사람만 고르는 값은 받지 않는다."""
    if not isinstance(raw, dict) or raw.get("model") not in MODELS or raw.get("effort") not in EFFORTS:
        return None
    if raw["model"] in HAND_ONLY["model"] or raw["effort"] in HAND_ONLY["effort"]:
        return None
    return {"model": raw["model"], "effort": raw["effort"], "why": say(raw.get("why"))}


def say(v, limit=WHY_MAX):
    return issues.one_line(textutil.mask(str(v or "")), limit).replace(" · ", ", ")


def chosen(e):
    """맡길 때 쓸 값 → {"model", "effort", "from": {"model": 사람|추천|기본, …}}. 기본 = 비워 둠(도구의 기본값)."""
    pick, adv, out = e.get("pick") or {}, e.get("advice") or {}, {"from": {}}
    for k in ("model", "effort"):
        out[k] = pick.get(k) or adv.get(k)
        out["from"][k] = "사람" if pick.get(k) else "추천" if adv.get(k) else "기본"
    return out


def limit_min():
    """시안을 먼저 볼 기준(분) — 환경 변수 CHANGEBOARD_MOCK_MIN 이 있으면 그것."""
    v = os.environ.get("CHANGEBOARD_MOCK_MIN") or ""
    return int(v) if v.isdigit() and int(v) > 0 else LIMIT_MIN


def mock_first(e):
    """화면 시안을 먼저 만들지 → (예/아니오, 까닭)."""
    ui, est = (e.get("pick") or {}).get("ui"), e.get("estimate") or {}
    if ui == "on":
        return True, "요청한 사람이 화면부터 보기로 함"
    if ui == "off":
        return False, "요청한 사람이 바로 끝까지 만들기로 함"
    if not (e.get("facts") or {}).get("ui"):
        return False, "화면이 바뀌지 않는 일"
    if not est.get("mid"):
        return False, "예상 시간을 아직 모름"
    if est["mid"] <= limit_min():
        return False, "예상(가운데) %s — 기준 %s 이하" % (ko_min(est["mid"]), ko_min(limit_min()))
    return True, "예상(가운데) %s — 기준 %s 넘음" % (ko_min(est["mid"]), ko_min(limit_min()))


def ko_min(m):
    m = int(round(m))
    return "%d분" % m if m < 60 else "%d시간%s" % (m // 60, " %d분" % (m % 60) if m % 60 else "")


def tidy(m):
    """보이는 예상은 5분(1시간 넘으면 10분) 단위 — 분 단위로 안다는 듯 보이지 않게."""
    step = 5 if m < 60 else 10
    return max(5, int(round(m / step)) * step)


# ---- 요인 — 시작할 때 아는 것만 ------------------------------------------------------------------------------

FLAGS = (("ui", "화면이 바뀜"), ("browser", "브라우저 시험"), ("app", "앱(데스크톱 · 휴대폰)"), ("data", "저장하는 꼴이 바뀜"),
         ("outside", "바깥 서비스를 이음"), ("unknown", "원인 · 가능 여부부터 알아봐야 함"), ("docs", "글 · 영상이 주된 결과물"))
LANG = "lang:"


def clean_facts(raw):
    """모델이 요청을 읽고 정한 것 → 약속한 꼴 또는 None."""
    if not isinstance(raw, dict) or type(raw.get("size")) is not int or not 1 <= raw["size"] <= 5 or any(type(raw.get(k)) is not bool for k, _ in FLAGS):
        return None
    langs = [str(x).strip().lower() for x in raw.get("langs") or [] if isinstance(x, str)] if isinstance(raw.get("langs"), list) else []
    return dict({"size": raw["size"], "langs": [x for x in langs if re.fullmatch(r"[a-z0-9+#.-]{1,20}", x)][:3]}, **{k: raw[k] for k, _ in FLAGS})


def known(key, e, model=None, effort=None):
    """식에 넣는 요인. model · effort 는 맡길 때 정하는 값이다 — 지난 일은 그때 쓰인 값, 새 일은 고른(추천된) 값."""
    f = e["facts"]
    x = {"size": f["size"], "repo:" + key.split("/")[0]: 1}
    x.update({k: 1 for k, _ in FLAGS if f.get(k)})
    x.update({LANG + n: 1 for n in f.get("langs") or []})
    if e.get("type"):
        x["type:" + e["type"]] = 1
    if model:
        x["model:" + model] = 1
    if effort:
        x["effort:" + effort] = 1
    return x


def label(name):
    head, _, tail = name.partition(":")
    if name == "size":
        return "일의 크기(한 단계마다)"
    if not tail:
        return dict(FLAGS).get(name, name)
    return {"repo": "저장소 ", "type": "유형 ", "model": "모델 ", "effort": "생각 깊이 ", "lang": "언어 "}.get(head, "") + tail


def trusted(e):
    """식을 배우는 데 쓸 수 있는 지난 일인가."""
    a = e.get("actual") or {}
    return bool(a.get("min") and a.get("ok") is True and e.get("facts"))


def row_of(key, e):
    a = e["actual"]
    return {"key": key, "min": a["min"], "at": to_epoch(a["start"]), "end": to_epoch(a["end"]), "x": known(key, e, a.get("model"), a.get("effort"))}


def lessons(data, wall):
    """함께 쓰는 식이 배우는 줄 — 고객 비공개 저장소의 일은 뺀다."""
    return [row_of(k, e) for k, e in sorted(data["changes"].items()) if trusted(e) and k.split("/")[0] not in wall.private]


def tangled(rows):
    """생각 깊이가 모델과 늘 같이 바뀌었으면 True — 어느 쪽 때문인지 가를 수 없어 깊이는 식에서 뺀다. 한 모델 안에 두 깊이가 GROUP 건씩 있어야 센다."""
    n = {}
    for r in rows:
        m = [k for k in r["x"] if k.startswith("model:")]
        d = [k for k in r["x"] if k.startswith("effort:")]
        if m and d:
            n[(m[0], d[0])] = n.get((m[0], d[0]), 0) + 1
    by = {}
    for (m, _), c in n.items():
        by[m] = by.get(m, 0) + (c >= fitting.GROUP)
    return not any(c >= 2 for c in by.values())


def without(rows, head):
    return [dict(r, x={k: v for k, v in r["x"].items() if not k.startswith(head)}) for r in rows]


def learn(rows):
    """식 하나 — 언어를 넣은 것과 뺀 것을 둘 다 맞혀 보고 덜 틀리는 쪽. 뺀 요인은 left 에 까닭과 함께 남긴다."""
    left = []
    if tangled(rows):
        rows, left = without(rows, "effort:"), ["생각 깊이 — 지금까지 모델과 늘 같이 바뀌어, 어느 쪽 때문에 빨라졌는지 가를 수 없음"]
    full, plain = fitting.fit(rows), fitting.fit(without(rows, LANG))
    if not full:
        return None
    a, b = full["test"]["ridge"], plain["test"]["ridge"]
    f = full
    if a is None or b is None or b <= a:
        f = plain
        left.append("언어 — 넣어 보니 맞히는 데 보탬이 되지 않음(오차 %s → %s)" % (times(b), times(a)) if a is not None and b is not None else "언어 — 견줄 자료가 모자람")
    left.append("영상 — 거의 모든 일에 두 편이 기본이라 차이를 셀 수 없음")
    f["left"] = left
    return f


def times(err):
    """로그 오차 → 「1.58배」."""
    return "%.2f배" % math.exp(err)


def refit(data, wall, now, force=False):
    """식을 다시 맞춘다 → 한 줄 결과. 지금 식이 있으면 그 뒤의 새 일을 둘이 맞혀 보아 새 식이 덜 틀릴 때만 바꾼다."""
    rows, old = lessons(data, wall), data.get("formula")
    if old and not force:
        ok, got = fitting.challenge(old, rows)
        if got is None:
            return "새로 끝난 일이 모자라 견주지 않음 — 지금 식 그대로"
        if not ok:
            data.setdefault("trials", []).append(dict(got, at=iso(now), kept=True))
            del data["trials"][:-20]
            return "새 식이 더 틀림(%s ≥ %s · %d건) — 지금 식 그대로" % (times(got["new"]), times(got["old"]), got["n"])
        data.setdefault("trials", []).append(dict(got, at=iso(now), kept=False))
        del data["trials"][:-20]
    f = learn(rows)
    if not f:
        return "믿을 만한 지난 일이 %d건뿐(%d건부터 식을 만듦)" % (len(rows), fitting.FEW)
    f["at"], f["no"] = iso(now), (old or {}).get("no", 0) + 1
    tests = fitting.backtest(without(rows, LANG) if not any(n.startswith(LANG) for n in f["names"]) else rows)
    f["points"] = [[t["key"], round(math.exp(t[f["kind"]]), 1), round(math.exp(t["real"]), 1)] for t in tests]
    data["formula"] = f
    return "%d판 — %s · %d건 · 맞혀 본 오차 %s(중앙값만 쓰면 %s)" % (f["no"], "회귀" if f["kind"] == "ridge" else "중앙값", f["n"], times(f["test"][f["kind"]]), times(f["test"]["median"]))


def model_name(data, alias):
    """opus → 가장 최근에 실제로 쓰인 그 계열의 모델 이름(식은 실제 이름으로 배운다)."""
    got = [(e["actual"]["end"], e["actual"]["model"]) for e in data["changes"].values() if (e.get("actual") or {}).get("model") and alias and alias in e["actual"]["model"]]
    return max(got)[1] if got else None


ENOUGH_OWN = 5


def estimate(data, key, wall, now):
    """예상 하나 → 장부의 꼴({"mid", "lo", "hi", "basis", …}) 또는 {"none": 까닭}. 식이 없고 자료가 적으면 중앙값과 가운데 절반 이상(20~80%)의 범위."""
    e, f = data["changes"].get(key) or {}, data.get("formula")
    if not e.get("facts"):
        return {"none": "요청에서 볼 것을 아직 읽지 못함", "at": iso(now)}
    use = chosen(e)
    if f:
        mid = fitting.predict(f, known(key, e, model_name(data, use["model"]) if use["model"] else None, use["effort"]))
        lo, hi = mid + f["band"][0], mid + f["band"][1]
        return {"mid": tidy(math.exp(mid)), "lo": tidy(math.exp(lo)), "hi": tidy(math.exp(hi)), "raw": round(math.exp(mid), 1), "basis": f["kind"], "no": f["no"], "n": f["n"], "at": iso(now)}
    own = [math.log(q["actual"]["min"]) for k, q in data["changes"].items() if trusted(q) and k != key and wall.same_room(k, key)]
    if len(own) < ENOUGH_OWN:
        return {"none": "견줄 지난 일이 %d건뿐" % len(own), "at": iso(now)}
    q = [math.exp(fitting.quantile(own, p)) for p in (0.2, 0.5, 0.8)]
    return {"mid": tidy(q[1]), "lo": tidy(q[0]), "hi": tidy(q[2]), "raw": round(q[1], 1), "basis": "few", "n": len(own), "at": iso(now)}


def pool(data, key, wall, size=60):
    """비슷한 지난 일을 고를 후보 — 같은 방의 믿을 만한 일을 같은 저장소 · 최근 것부터."""
    got = [(k.split("/")[0] == key.split("/")[0], e["actual"]["end"], k, e) for k, e in data["changes"].items() if trusted(e) and k != key and wall.same_room(k, key)]
    return [(k, e) for _, _, k, e in sorted(got, key=lambda x: x[:3], reverse=True)[:size]]


def clean_similar(raw, cands):
    """모델이 고른 비슷한 일 — 준 후보에 있는 것만, 걸린 시간은 장부의 것."""
    by, out = dict(cands), []
    for r in raw if isinstance(raw, list) else []:
        k = r.get("key") if isinstance(r, dict) else None
        if k in by and k not in [x["key"] for x in out] and len(out) < 4:
            out.append({"key": k, "min": by[k]["actual"]["min"], "title": by[k].get("title") or k, "why": say(r.get("why"))})
    return out


# ---- 탭 ---------------------------------------------------------------------------------------------

TAB, TAB_FIT = "예상 시간", "예상 식"
HEADER = ["key", "저장소", "제목", "단계", "고름", "추천", "쓴 것", "예상", "비슷한 일", "실제", "요인", "시안", "상태", "일한 시간"]
FIT_HEADER = ["구분", "이름", "값", "둘째 값", "셋째 값"]
SEP = " · "
BASIS = {"ridge": "식", "median": "중앙값", "few": "적음"}


def words(d):
    return " ".join("%s=%s" % (k, d[k]) for k in ("model", "effort", "ui") if d.get(k))


def joined(xs):
    """뒤에 빈 것이 있으면 뺀다 — 구분점만 남은 글을 화면이 숫자로 잘못 읽지 않게."""
    xs = list(xs)
    while xs and xs[-1] == "":
        xs.pop()
    return SEP.join(xs)


def row(key, e):
    p, a, u, est, act = e.get("pick") or {}, e.get("advice") or {}, e.get("actual") or {}, e.get("estimate") or {}, e.get("actual") or {}
    first, why = mock_first(e)
    m = e.get("mock") or {}
    return [key, key.split("/")[0], e.get("title") or key, e.get("stage") or "",
            SEP.join([words(p), p["by"], p["at"]]) if words(p) else "",
            joined([words(a), a.get("why") or ""]) if a else "",
            SEP.join(x for x in (u.get("model"), u.get("effort")) if x),
            SEP.join([str(est["lo"]), str(est["mid"]), str(est["hi"]), BASIS[est["basis"]], str(est["n"]), est["at"]]) if est.get("mid") else "",
            "\n".join(SEP.join([s["key"], str(int(round(s["min"]))), s["title"].replace(SEP, ", "), s["why"]]) for s in e.get("similar") or []),
            joined([str(int(round(act["min"]))), str(int(round(act.get("wait") or 0))), "" if act.get("ok") is True else act.get("ok") or "?"]) if act.get("min") else joined(["?", "", act["ok"]]) if act.get("ok") else "",
            facts_text(e.get("facts")),
            "\n".join([joined(["먼저" if first else "없이", why, m.get("ask") or ""])] + ["%s %s" % (x["id"], x["name"]) for x in m.get("pics") or []]) if e.get("facts") or p.get("ui") else "",
            (e.get("error") or est["none"]) if est.get("none") else "", effort_live.cell(e)]


def facts_text(f):
    if not f:
        return ""
    return " ".join(["size=%d" % f["size"]] + [k for k, _ in FLAGS if f.get(k)] + [LANG + x for x in f.get("langs") or []])


NOT_SENT = "까닭은 시트에 싣지 않음"


def quiet(e):
    """글을 회사 시트에 싣지 않기로 한 저장소(repos.json "atlas": false) — 모델이 요청을 읽고 쓴 까닭을 뺀다. 수와 고른 값은 그대로."""
    out = dict(e, similar=[dict(s, why=NOT_SENT) for s in e.get("similar") or []])
    if e.get("advice"):
        out["advice"] = dict(e["advice"], why=NOT_SENT)
    return out


def rows(data, hush=()):
    return [row(k, quiet(e) if k.split("/")[0] in hush else e) for k, e in sorted(data["changes"].items())]


def fit_rows(data):
    """식 한 벌 → 「예상 식」 탭. 요인 · 맞혀 본 것 · 뺀 요인 · 바꾼 기록 · 카드에 보였던 예상이 맞았는지."""
    f, out = data.get("formula"), []
    shown = [(e["estimate"], e["actual"]) for e in data["changes"].values() if (e.get("estimate") or {}).get("mid") and (e.get("actual") or {}).get("ok") is True]
    out.append(["카드", "보였던 예상", len(shown), sum(1 for s, a in shown if s["lo"] <= a["min"] <= s["hi"]), ""])
    if not f:
        return out
    t = f["test"]
    out += [["식", "종류", BASIS[f["kind"]], f["no"], f["at"]], ["식", "배운 일", f["n"], "", ""],
            ["식", "오차", num(t[f["kind"]]), num(t["median"]), t["n"]], ["식", "범위 안", num(t["covered"]), num(math.exp(f["band"][0])), num(math.exp(f["band"][1]))]]
    for n, w in sorted(zip(f["names"], f["w"][1:]), key=lambda x: -abs(x[1])):
        out.append(["요인", label(n), num(math.exp(w)), num(f["drop"].get(n)), n])
    out += [["뺀 요인", x, "", "", ""] for x in f.get("left") or []]
    out += [["견줌", x["at"], num(x["old"]), num(x["new"]), "그대로" if x["kept"] else "바꿈"] for x in reversed(data.get("trials") or [])]
    out += [["맞힘", k, p, r, ""] for k, p, r in f.get("points") or []]
    return out


def num(v):
    return "" if v is None else round(v, 4)


def public(rs, header):
    return [dict(zip(header, r)) for r in rs]


# ---- 수집기 회차 -----------------------------------------------------------------------------------------

_WORKERS = []


def run_lock():
    return os.path.join(config.STATE_DIR, "effort-run.lock")


def step(data, stats, requests, now, wall):
    """단계 · 제목 · 유형 · 때를 사람 통계에서 비추고, 새 요청에서 고른 것을 옮긴다."""
    for s in stats:
        if s["key"] in data["changes"] or s.get("firstResultAt"):
            data["changes"].setdefault(s["key"], {}).update(
                title=issues.one_line(s.get("title") or s["key"], 120), stage=s.get("stage"), type=s.get("type"), createdAt=s.get("createdAt"), resultAt=s.get("firstResultAt"))
    land(data, requests, now, wall)


def due(data):
    """잴 때가 된 change — 구현 끝이 있는데 아직 재지 않은 것(버린 것 빼고)과, 재기만 하고 요인을 읽기 전에 멈춘 것(세 번까지)."""
    def left(e):
        a = e.get("actual")
        return e.get("stage") != "버림" and (not a or a.get("ok") is True and not e.get("facts") and e.get("learnTries", 0) < 3)
    return [k for k, e in sorted(data["changes"].items()) if e.get("resultAt") and left(e)]


WORKING = "구현 중"


def strict(path, what, keys):
    """멈춤의 원천 하나를 읽는다. 파일이 없을 때만 빈 것이고, 깨졌으면 Broken — 빈 것으로 보면 풀린 줄 알고 시계가 다시 간다."""
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        raise waits.Broken("%s 기록을 읽지 못함(%s)" % (what, str(e)[:120]))
    if not isinstance(d, dict) or not all(isinstance(d.get(k) or {}, dict) for k in keys):
        raise waits.Broken("%s 기록의 꼴이 틀림" % what)
    return d


def running(data, stages, events, asks, now, qa=None):
    """(v1.44) 구현 중인 일마다 지금까지 일한 시간을 잇는다. 첫 구현이 끝난 일은 더 세지 않고 지운다."""
    from .progress import DOC, file_name
    strict(config.qa_file(), "질문", ("items",))
    asks = [dict(a, change=queues.ask_change(a, qa)) for a in asks]                            # 질문(Q-)으로만 걸린 요청도 카드에 보이는 그 change 의 것
    strict(config.asks_file(), "승인 요청", ("items",))                                       # queues.load 는 깨진 파일도 빈 것으로 준다
    holds, waited = strict(config.holds_file(), "보류", ("holds", "released")), list(waits.load()["waits"].values())
    for key, e in data["changes"].items():
        if e.get("resultAt") or e.get("actual"):
            e.pop("run", None)
        elif stages.get(key) == WORKING:
            stamps = [x["ts"] for x in events.get(key) or () if x["tool"] != DOC]      # 수집기가 적은 문서 줄은 에이전트의 움직임이 아니다
            if not stamps and os.path.exists(os.path.join(config.progress_dir(), file_name(key))):
                continue                                                               # 진행 파일이 있는데 읽지 못함 — 이 일은 앞 회차 값 그대로
            effort_live.step(e.setdefault("run", {}), key, stamps, asks, holds, waited, now)


def cycle(stats, now, log=None, repos=(), stages=None, events=None, asks=None, qa=None):
    """→ {탭: 줄}. 잴 것이 있으면 재는 일을 따로 띄운다(기다리지 않음). stages {key: 단계} · events 진행 줄 · asks 승인 요청 — 못 읽은 것이 있으면(None) 일한 시간은 앞 회차 값 그대로."""
    from .sheet import load_json
    with editing() as data:
        step(data, stats, (load_json(config.requests_file(), {}) or {}).get("requests"), now, walls.Walls(repos))
        if None not in (stages, events, asks):
            try:
                running(data, stages, events, asks, now, qa)
            except waits.Broken as e:
                if log:
                    log("일한 시간을 잇지 못함 — 앞 회차 값 그대로: %s" % e)
    if due(data) and os.environ.get("CHANGEBOARD_EFFORT_AUTO") == "on":
        wake(log)
    return {TAB: rows(data, {r["short"] for r in repos if not r.get("atlas", True)}), TAB_FIT: fit_rows(data)}


def wake(log=None):
    try:
        with filelock.held(run_lock(), blocking=False):
            pass
    except OSError:
        return
    script = os.path.join(os.path.dirname(config.COLLECTOR_DIR), "tools", "effort.py")
    kw = {"creationflags": 0x00000008 | 0x00000200} if os.name == "nt" else {"start_new_session": True}
    with open(os.path.join(config.STATE_DIR, "effort-run.out"), "wb") as lf:
        _WORKERS.append(subprocess.Popen([sys.executable, script, "auto"], stdin=subprocess.DEVNULL, stdout=lf, stderr=lf, close_fds=True, **kw))
    if log:
        log("걸린 시간 재기 시작(뒤에서)")
