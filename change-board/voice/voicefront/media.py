"""영상 보여 주기 · 관련 주소 열기 — 장부에서 찾은 것만.

열 수 있는 주소는 둘뿐이다(엔진이 지어낸 주소 · 문서 글에 섞인 지시가 아무 주소를 열게 하는 것을 막는다).
  1) 장부 · change 문서에서 나온 주소 — PR · 영상(유튜브 ID) · record.md 의 링크
  2) 이 대화(세션)의 도구 결과 · 오케스트레이터 알림에 실제로 나온 주소(FactoryTools.seen_urls)
주소는 http · https 만, 2,000자까지. 영상 ID 는 유튜브 ID 꼴(영문 · 숫자 · - _)만 받는다.
주소를 찾는 것은 글자 꼴(URL · 유튜브 링크 문법)을 읽는 것이지 뜻을 판단하는 규칙이 아니다.
"""
from __future__ import annotations

import re
from typing import Any

# 유튜브 링크 읽기 · 영상 이름표(데모 · 설명)는 수집기의 것을 그대로 쓴다(두 번째 구현 없음 — spec-check B1-2 · B1-3)
from . import collector_path  # noqa: F401
from changeboard.textutil import _YT as COLLECTOR_YT, _last_kind  # noqa: E402

URL_RE = re.compile(r"https?://[^\s<>\"'`)\]}|」』]+")
YT_ID = re.compile(r"^[A-Za-z0-9_-]{2,32}$")  # 장부 id 의 글자 꼴만 확인(iframe 주소에 넣기 전 — 시험 장부의 짧은 id 도 받음)
MAX_URL = 2000
KINDS = {"demo": "데모", "explain": "설명"}


def clean_url(u: str) -> str | None:
    """열어도 되는 꼴의 주소만(http · https · 길이 · 보이지 않는 글자 없음). 끝에 붙은 문장부호는 뗀다."""
    u = str(u or "").strip().rstrip(".,;:!?。、")
    if not u or len(u) > MAX_URL or any(ord(ch) < 33 for ch in u):
        return None
    if not re.match(r"^https?://[^/\s]+", u, re.I):
        return None
    return u


def urls_in(obj: Any, limit: int = 400) -> list[str]:
    """도구 결과(사전 · 목록 · 글) 안의 주소들(차례대로 · 겹침 없이)."""
    out: list[str] = []

    def walk(x: Any) -> None:
        if len(out) >= limit:
            return
        if isinstance(x, str):
            for m in URL_RE.finditer(x):
                u = clean_url(m.group(0))
                if u and u not in out:
                    out.append(u)
        elif isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, (list, tuple)):
            for v in x:
                walk(v)

    walk(obj)
    return out


def youtube_id(v: Any) -> str | None:
    """장부의 영상 한 편 → 유튜브 ID. 수집기가 record.md 에서 뽑은 `id` 를 믿고(글자 꼴만 확인), 없으면 링크를 수집기 규칙으로 읽는다."""
    if isinstance(v, dict):
        vid = str(v.get("id") or "")
        if YT_ID.match(vid):
            return vid
        v = v.get("url") or ""
    m = COLLECTOR_YT.search(str(v or ""))
    return m.group(1) if m else None


def watch_url(vid: str) -> str:
    return f"https://www.youtube.com/watch?v={vid}"


def _label_kind(label: str) -> str:
    """수집기가 정한 이름표 말(「데모」 · 「설명」 — textutil._KIND_WORDS) → kind."""
    return {"데모": "demo", "설명": "explain"}.get(_last_kind(label or "") or "", "")


def videos_of(change: dict) -> list[dict]:
    """change(스냅숏 한 줄)의 영상들 → [{id, label, kind, url}] (지금 판만 — 수집기가 이전 판을 이미 뺌)."""
    out = []
    for v in change.get("videos") or []:
        vid = youtube_id(v)
        if not vid:
            continue
        label = str(v.get("label") or "") if isinstance(v, dict) else ""
        out.append({"id": vid, "label": label, "kind": _label_kind(label), "url": watch_url(vid)})
    return out


def pick(cands: list[dict], index: int | None) -> tuple[dict | None, list[dict]]:
    """후보에서 하나 — index(1부터)가 있으면 그것, 하나뿐이면 그것, 아니면 (None, 후보들)."""
    if index and 1 <= int(index) <= len(cands):
        return cands[int(index) - 1], cands
    if len(cands) == 1:
        return cands[0], cands
    return None, cands


def links_of(change: dict, record: str | None) -> list[dict]:
    """change 의 열 수 있는 주소들 — PR · 영상 · record.md 의 링크 → [{url, which, label}]."""
    out: list[dict] = []
    seen: set[str] = set()

    def add(url: str | None, which: str, label: str) -> None:
        u = clean_url(url or "")
        if u and u not in seen:
            seen.add(u)
            out.append({"url": u, "which": which, "label": label})

    pr = change.get("pr") if isinstance(change.get("pr"), dict) else None
    if pr:
        add(pr.get("url"), "pr", f"PR #{pr.get('number')}" if pr.get("number") else "PR")
    for v in videos_of(change):
        add(v["url"], v["kind"] or "video", f"영상 · {v['label'] or v['id']}")
    for line in (record or "").splitlines():
        for m in re.finditer(r"\[([^\]]{1,80})\]\((https?://[^)\s]+)\)", line):
            add(m.group(2), "link", m.group(1))
        for u in urls_in(line):
            add(u, "link", line.strip()[:60])
    return out
