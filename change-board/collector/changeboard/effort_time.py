"""(v1.43) 실제로 일한 시간 — 에이전트가 남긴 대화 기록의 시각으로 잰다(글은 읽지 않고 시각 · 모델 이름 · 생각 깊이 · 경로의 change 이름만 본다).

일한 시간 = 그 change 를 맡은 에이전트들이 움직인 때를 겹치지 않게 합한 것(나란히 돈 하위 에이전트를 두 번 세지 않음).
  - 다음 줄이 다른 사람 · 오케스트레이터의 말이면 그 앞 빈 때는 기다린 것이다(답 · 검수 · 다시 맡기기). 넣지 않는다.
  - 다음 줄이 도구 결과 · 모델의 답 · 뒤에서 돌린 일의 알림이면 일한 것이다. 다만 GAP_MAX 를 넘는 빈 때(잠자기 · 사용량 한도)는 넣지 않는다.
구간은 「처음 맡긴 때 → 처음 검수 요청(구현 끝)」만. 검수 뒤의 재작업은 다른 일로 본다.
"""
import collections
import glob
import json
import os

from .core import to_epoch

GAP_MAX = 1800                    # 이보다 긴 빈 때는 멈춘 것(초)
JOIN = 60                         # 이보다 가까운 구간은 하나로
LEAD = 1800                       # change 를 만들기 전에 맡긴 것도 이만큼은 그 일로 본다
NOTICES = ("<task-notification>", "[SYSTEM NOTIFICATION")      # 도구가 만든 알림의 머리(약속한 꼴) — 사람의 말이 아니다


def transcripts(root=None):
    root = root or os.path.join(os.path.expanduser("~"), ".claude", "projects")
    return glob.glob(os.path.join(root, "*", "*", "subagents", "*.jsonl"))


def _text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        for x in content:
            if isinstance(x, dict) and x.get("type") == "text":
                return x.get("text") or ""
    return None


def _spoken(d):
    """이 줄이 (에이전트 밖에서 온) 말인가 — 도구 결과도 도구 알림도 아닌 user 줄."""
    if d.get("type") != "user" or d.get("isMeta"):
        return False
    c = (d.get("message") or {}).get("content")
    if isinstance(c, list) and any(isinstance(x, dict) and x.get("type") == "tool_result" for x in c):
        return False
    t = _text(c)
    return t is not None and not t.lstrip().startswith(NOTICES)


def read(path, names):
    """대화 기록 하나 → {"spans": [[시작, 끝]…], "models": {이름: 답 수}, "efforts": {…}, "hits": {change 이름: 경로에 나온 수}, "ask": 첫 말에 나온 이름들}.
    names(폴더 이름 → change key 들) — `openspec/changes/<이름>` 과 작업 트리 폴더 이름만 견준다."""
    spans, models, efforts, hits, ask = [], collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    prev, cur, asked, ended = None, None, False, False
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if not isinstance(d, dict):
                continue
            if d.get("type") == "attachment" and ended and (d.get("attachment") or {}).get("type") == "queued_command":
                spoken = not str(d["attachment"].get("prompt") or "").lstrip().startswith(NOTICES)      # 다 끝낸 뒤에 온 말 — 그 앞은 기다린 때
            elif d.get("type") in ("user", "assistant"):
                spoken = _spoken(d)
            else:
                continue
            t = to_epoch(d.get("timestamp"))
            if t is None:
                continue
            if cur is None or spoken or t - prev > GAP_MAX:
                if cur:
                    spans.append(cur)
                cur = [t, t]
            elif t > cur[1]:
                cur[1] = t
            prev = max(t, prev or 0)
            m = d.get("message") or {}
            ended = d["type"] == "assistant" and m.get("stop_reason") == "end_turn"
            if d["type"] == "assistant":
                if m.get("model") and not m["model"].startswith("<"):
                    models[m["model"]] += 1
                    if d.get("effort"):
                        efforts[d["effort"]] += 1
                for x in m.get("content") or []:
                    if isinstance(x, dict) and x.get("type") == "tool_use":
                        found(json.dumps(x.get("input"), ensure_ascii=False), names, hits)
            elif spoken and not asked:
                asked = True
                found(_text(m.get("content")) or "", names, ask)
    if cur:
        spans.append(cur)
    return {"spans": merge(spans), "models": dict(models), "efforts": dict(efforts), "hits": dict(hits), "ask": dict(ask)}


def found(text, names, into):
    """글 안의 경로 조각(「/」 사이)이 아는 폴더 이름이면 센다."""
    for part in text.replace("\\n", "/").replace("`", "/").replace(" ", "/").replace('"', "/").split("/"):
        key = names.get(part)
        if key:
            into[key] += 1


def folder_names(keys, repos):
    """change key 들 → {폴더 이름: key}. 폴더 이름 = change 이름(openspec/changes/<이름>) · 작업 트리(<저장소 폴더>-<이름>). 두 저장소가 같은 이름을 쓰면 이름만으로는 모른다."""
    base = {r["short"]: [os.path.basename(os.path.expanduser(p)) for p in r.get("paths") or []] for r in repos or []}
    out, twice = {}, set()
    for k in keys:
        short, _, name = k.partition("/")
        if name in out and out[name] != k:
            twice.add(name)
        out[name] = k
        for b in base.get(short, []):
            out["%s-%s" % (b, name)] = k
    for n in twice:
        del out[n]
    return out


def owner(got):
    """기록 하나가 어느 change 의 일인가 — 도구가 만진 경로의 6할 이상이 한 change 면 그것, 만진 것이 적으면 첫 말이 하나만 가리킬 때 그것. 아니면 None."""
    for c, least in ((got["hits"], 5), (got["ask"], 1)):
        if c:
            key = max(c, key=lambda k: (c[k], k))
            n = sum(c.values())
            if c[key] >= least and c[key] >= 0.6 * n:
                return key
            if n >= least:
                return None
    return None


def merge(spans, join=JOIN):
    out = []
    for a, b in sorted(map(list, spans)):
        if out and a <= out[-1][1] + join:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def clip(spans, lo, hi):
    return [[max(a, lo), min(b, hi)] for a, b in spans if min(b, hi) > max(a, lo)]


def minutes(spans):
    return round(sum(b - a for a, b in spans) / 60, 1)
