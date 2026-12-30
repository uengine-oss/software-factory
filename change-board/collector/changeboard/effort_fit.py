"""(v1.43) 예상 식 — 로그 시간의 정규화 선형 회귀(표준 라이브러리만). 자료 한 줄 = 끝난 change 하나:
{"key", "min": 일한 분, "at": 맡긴 때(초), "end": 구현 끝(초), "x": {요인: 값}}. 요인은 시작할 때 알 수 있는 것만 넣는다(모으는 곳은 effort.known).

식 하나 = {"kind": "ridge"|"median", "names": [요인…], "w": [절편, 가중치…], "mid": 중앙값의 로그, "band": [아래, 위](로그 오차), "n", "upto": 배운 마지막 일의 구현 끝, "test": {…}}.
맞혀 보기(backtest)는 언제나 그 일을 맡긴 때보다 먼저 끝난 일만으로 식을 만들어 그 일을 맞힌다 — 뒤의 일을 미리 보지 않는다.
"""
import math

LAMBDA = 3.0          # 가중치를 0 쪽으로 당기는 세기. 맞혀 본 결과를 보고 고르지 않고 하나로 정해 둔다
FEW = 30              # 이보다 적으면 식을 만들지 않는다
GROUP = 12            # 켜고 끄는 요인은 켜진 일 · 꺼진 일이 저마다 이만큼 있어야 센다
BAND = (0.15, 0.85)   # 예상 범위 = 맞혀 본 오차의 이 사이(열 번에 일곱 번)


def quantile(vals, p):
    v = sorted(vals)
    if not v:
        return 0.0
    i = p * (len(v) - 1)
    a = int(i)
    return v[a] + (v[min(a + 1, len(v) - 1)] - v[a]) * (i - a)


def median(vals):
    return quantile(vals, 0.5)


def names_of(rows):
    """이 자료로 셀 수 있는 요인 — 값이 여러 단계인 것(size)은 그대로, 켜고 끄는 것은 양쪽이 GROUP 이상일 때만."""
    out = []
    for n in sorted({k for r in rows for k in r["x"]}):
        v = [r["x"].get(n, 0) for r in rows]
        if set(v) <= {0, 1}:
            if min(sum(v), len(v) - sum(v)) >= GROUP:
                out.append(n)
        elif len(set(v)) > 1:
            out.append(n)
    return out


def solve(a, b):
    """a·w = b(대칭 · 양의 값) — 가우스 소거."""
    n = len(b)
    m = [list(r) + [b[i]] for i, r in enumerate(a)]
    for i in range(n):
        k = max(range(i, n), key=lambda r: abs(m[r][i]))
        m[i], m[k] = m[k], m[i]
        if abs(m[i][i]) < 1e-12:
            continue
        for r in range(n):
            if r != i and m[r][i]:
                q = m[r][i] / m[i][i]
                m[r] = [x - q * y for x, y in zip(m[r], m[i])]
    return [m[i][n] / m[i][i] if abs(m[i][i]) >= 1e-12 else 0.0 for i in range(n)]


def weights(rows, names):
    xs = [[1.0] + [float(r["x"].get(n, 0)) for n in names] for r in rows]
    y = [math.log(r["min"]) for r in rows]
    p = len(names) + 1
    a = [[sum(x[i] * x[j] for x in xs) + (LAMBDA if i == j and i else 0.0) for j in range(p)] for i in range(p)]
    return solve(a, [sum(x[i] * t for x, t in zip(xs, y)) for i in range(p)])


def predict(f, x):
    """요인 → 예상 시간의 로그."""
    if f["kind"] == "median":
        return f["mid"]
    return f["w"][0] + sum(w * float(x.get(n, 0)) for n, w in zip(f["names"], f["w"][1:]))


def raw_fit(rows, kind="ridge"):
    f = {"kind": kind, "names": [], "w": [], "mid": median([math.log(r["min"]) for r in rows])}
    if kind == "ridge":
        f["names"] = names_of(rows)
        f["w"] = weights(rows, f["names"])
    return f


def backtest(rows):
    """차례대로 맞혀 보기 → [{"key", "real", "ridge", "median"}…](모두 로그). 그 일을 맡긴 때보다 먼저 끝난 일이 FEW 이상일 때부터."""
    rows, out, memo = sorted(rows, key=lambda r: (r["end"], r["key"])), [], {}
    for r in rows:
        past = [q for q in rows if q["end"] < r["at"]]
        if len(past) < FEW:
            continue
        n = len(past)
        if n not in memo:
            memo[n] = raw_fit(past)
        f = memo[n]
        out.append({"key": r["key"], "real": math.log(r["min"]), "ridge": predict(f, r["x"]), "median": f["mid"]})
    return out


def error(pairs):
    """맞힌 것들의 (평균 | 로그 오차 |)."""
    return sum(abs(a - b) for a, b in pairs) / len(pairs) if pairs else None


def covered(tests, kind):
    """범위가 실제를 담은 비율 — 범위는 그 앞의 오차만으로 만든다."""
    hit = n = 0
    for i in range(FEW, len(tests)):
        res = [t["real"] - t[kind] for t in tests[:i]]
        lo, hi = quantile(res, BAND[0]), quantile(res, BAND[1])
        n += 1
        hit += lo <= tests[i]["real"] - tests[i][kind] <= hi
    return round(hit / n, 3) if n else None


def fit(rows):
    """지금 자료로 가장 덜 틀리는 식. 자료가 적으면 None. 회귀는 맞혀 본 결과가 중앙값보다 나을 때만."""
    if len(rows) < FEW:
        return None
    tests = backtest(rows)
    e = {k: error([(t["real"], t[k]) for t in tests]) for k in ("ridge", "median")}
    kind = "ridge" if e["ridge"] is not None and e["ridge"] < e["median"] else "median"
    f = raw_fit(rows, kind)
    res = [t["real"] - t[kind] for t in tests] or [math.log(r["min"]) - f["mid"] for r in rows]
    f["band"] = [round(quantile(res, p), 4) for p in BAND]
    f["n"], f["upto"] = len(rows), max(r["end"] for r in rows)
    f["test"] = {"n": len(tests), "ridge": e["ridge"], "median": e["median"], "covered": covered(tests, kind)}
    f["drop"] = drops(rows, f, e["ridge"]) if kind == "ridge" else {}
    return f


def drops(rows, f, base):
    """요인을 하나 빼고 다시 맞혀 보면 오차가 얼마나 느는가 — 양수면 그 요인이 도움이 된다."""
    out = {}
    for n in f["names"]:
        got = error([(t["real"], t["ridge"]) for t in backtest([dict(r, x={k: v for k, v in r["x"].items() if k != n}) for r in rows])])
        out[n] = round(got - base, 4)
    return out


def challenge(old, rows):
    """지금 식(old)이 배우지 않은 새 일로 견준다 → (바꿀지, {"n", "old", "new"}). 새 일의 앞 절반은 새 식이 배우고, 뒤 절반을 둘이 맞힌다."""
    fresh = sorted((r for r in rows if r["end"] > old["upto"]), key=lambda r: (r["end"], r["key"]))
    half = len(fresh) // 2
    exam = fresh[half:]
    seen = [r for r in rows if r["end"] <= old["upto"]] + fresh[:half]
    if len(exam) < 8 or len(seen) < FEW:
        return False, None
    new = raw_fit(seen, (fit_kind(seen)))
    got = {"n": len(exam), "old": error([(math.log(r["min"]), predict(old, r["x"])) for r in exam]), "new": error([(math.log(r["min"]), predict(new, r["x"])) for r in exam])}
    return got["new"] < got["old"], got


def fit_kind(rows):
    tests = backtest(rows)
    if not tests:
        return "median"
    return "ridge" if error([(t["real"], t["ridge"]) for t in tests]) < error([(t["real"], t["median"]) for t in tests]) else "median"
