"""화면 위의 판서(aicto-sees-open-picture) — 왼편 무대와 옆 보드에 띄운 것(보드 · 카드 · 문서 · 구조 그림 · 그림 보기) 위에 그린 것을 읽는다.

- 화면(web/marks.js)이 보내는 것: 무엇이 떠 있나(target), 그 안에 보이는 요소의 자리(items), 다른 출처라 담지 못한 그림의 자리(holes), 그 순간의 모습(jpg), 획.
- 여기서 하는 일: 꼴 확인 · 획과 겹친 요소 찾기(자리로만 센다 — 뜻은 엔진이 본다) · 자리 이름 · 가릴 곳 · 다시 만든 녹화의 장면들.
- 장면 · 묶음 · 맡기기 첨부는 영상 검토의 것을 그대로 쓴다(review.py).
좌표는 모두 판서한 칸 기준 비율(왼쪽 위 0,0 · 오른쪽 아래 1,1)이다.
"""
from __future__ import annotations

import io
import math
from pathlib import Path
from typing import Any, Iterator

from .screenctx import ATLAS_KO

TARGETS = ("board", "card", "doc", "picture", "diagram", "brief")
ITEMS = {"card": "카드", "pic": "그림", "col": "칸", "node": "상자", "head": "제목", "button": "단추", "text": "글"}
MAX_ITEMS, MAX_HOLES = 400, 24
NEAR = 0.03  # 화살표 끝 · 글자가 요소를 조금 빗나가도 그것을 가리킨 것으로 본다(높이 기준)
SHUT_NAME = "비공개 카드"
FPS, CLIP_MAX, CLIP_W = 8, 180.0, 1280


def _s(x: Any, n: int) -> str:
    return " ".join(str(x if isinstance(x, (str, int)) else "").split())[:n]


def _f(x: Any) -> float | None:
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None


def _box(d: dict) -> dict | None:
    v = [_f(d.get(k)) for k in ("x", "y", "w", "h")]
    if any(a is None for a in v) or v[2] <= 0 or v[3] <= 0:
        return None
    x, y = min(1.0, max(0.0, v[0])), min(1.0, max(0.0, v[1]))
    w, h = min(1.0, v[0] + v[2]) - x, min(1.0, v[1] + v[3]) - y
    return {"x": round(x, 4), "y": round(y, 4), "w": round(w, 4), "h": round(h, 4)} if w > 0 and h > 0 else None


def clean_target(raw: Any) -> dict:
    d = raw if isinstance(raw, dict) else {}
    out = {"kind": d.get("kind") if d.get("kind") in TARGETS else "board"}
    for k, n in (("change", 160), ("title", 120), ("doc", 40), ("section", 80), ("view", 40), ("repo", 60), ("pic", 100)):
        if v := _s(d.get(k), n):
            out[k] = v
    for k in ("i", "n"):
        if isinstance(d.get(k), int) and not isinstance(d.get(k), bool) and 0 <= d[k] < 1000:
            out[k] = d[k]
    return out


def clean_items(raw: Any) -> list[dict]:
    out = []
    for d in (raw if isinstance(raw, list) else [])[:MAX_ITEMS]:
        b = _box(d) if isinstance(d, dict) and d.get("k") in ITEMS else None
        if b:
            out.append({"k": d["k"], "n": _s(d.get("n"), 80), "c": _s(d.get("c"), 160), "id": _s(d.get("id"), 100), **b})
    return out


def clean_lines(raw: Any) -> list[dict]:
    """화면에 적힌 글의 줄들 — 비공개 제목이 든 줄을 가리는 데만 쓰고 남기지 않는다."""
    out = []
    for d in (raw if isinstance(raw, list) else [])[:1500]:
        b = _box(d) if isinstance(d, dict) else None
        if b and (n := _s(d.get("n"), 300)):
            out.append({"k": "text", "n": n, "c": "", "id": "", **b})
    return out


def clean_holes(raw: Any) -> list[dict]:
    out = []
    for d in (raw if isinstance(raw, list) else [])[:MAX_HOLES]:
        full = {k: _f(d.get(k)) for k in ("x", "y", "w", "h")} if isinstance(d, dict) else {}
        seen = _box(d["v"]) if full and isinstance(d.get("v"), dict) else None  # 스크롤에 잘리지 않고 보이는 만큼
        if seen and None not in full.values() and 0 < full["w"] < 8 and 0 < full["h"] < 8 and abs(full["x"]) < 8 and abs(full["y"]) < 8:
            out.append({"id": _s(d.get("id"), 100), "fit": d.get("fit") if d.get("fit") in ("cover", "contain") else "fill", **full, "v": seen})
    return out


# ---- 무엇 위에 그렸나 ------------------------------------------------------------------------------------
def _holds(it: dict, x: float, y: float) -> bool:
    return it["x"] <= x <= it["x"] + it["w"] and it["y"] <= y <= it["y"] + it["h"]


def _area(it: dict) -> float:
    return it["w"] * it["h"]


def _at(items: list[dict], x: float, y: float, aspect: float, near: float = 0.0) -> dict | None:
    """그 점을 품는 가장 작은 것. 없으면 near 안에서 가장 가까운 것."""
    inside = [it for it in items if _holds(it, x, y)]
    small = min(inside, key=_area, default=None)
    if near and (small is None or small["k"] in ("card", "col")):  # 카드 빈 곳을 가리켰어도 바로 옆 글이면 그 글
        def far(it):
            dx = max(it["x"] - x, 0, x - it["x"] - it["w"]) * aspect
            return math.hypot(dx, max(it["y"] - y, 0, y - it["y"] - it["h"]))
        close = min((it for it in items if it["k"] not in ("card", "col") and (small is None or _within(it, small))), key=far, default=None) if small else min(items, key=far, default=None)
        if close is not None and far(close) <= near:
            return close
    return small


def _within(a: dict, b: dict) -> bool:
    """a 가 b 안에 있다(가운데로 봄)."""
    return a is not b and _holds(b, a["x"] + a["w"] / 2, a["y"] + a["h"] / 2) and _area(a) <= _area(b)


def _ringed(items: list[dict], x0: float, y0: float, x1: float, y1: float, aspect: float) -> list[dict]:
    """동그라미 안에 든 것 가운데 가장 바깥 것들. 하나도 온전히 들지 않았으면 가운데를 품는 것, 그것도 없으면 가장 많이 든 것."""
    got, most = [], (0.15, None)
    for it in items:
        w = max(0.0, min(x1, it["x"] + it["w"]) - max(x0, it["x"]))
        h = max(0.0, min(y1, it["y"] + it["h"]) - max(y0, it["y"]))
        if w * h >= (0.85 if it["k"] == "col" else 0.6) * _area(it):
            got.append(it)
        most = max(most, (w * h / _area(it), it), key=lambda r: r[0])
    top = [it for it in got if not any(_within(it, o) for o in got)]
    if top:
        return sorted(top, key=lambda it: -_area(it))[:4]
    one = _at(items, (x0 + x1) / 2, (y0 + y1) / 2, aspect) or most[1]
    return [one] if one else []


def hits(strokes: list[dict], items: list[dict], aspect: float = 1.6) -> list[list[dict]]:
    """획마다 겹친 요소들."""
    out = []
    for s in strokes:
        if s["tool"] == "circle":
            (ax, ay), (bx, by) = s["a"][:2], s["b"][:2]
            out.append(_ringed(items, min(ax, bx), min(ay, by), max(ax, bx), max(ay, by), aspect))
            continue
        if s["tool"] in ("arrow", "text"):
            p = s["b"] if s["tool"] == "arrow" else s["a"]
            one = _at(items, p[0], p[1], aspect, NEAR)
            out.append([one] if one else [])
            continue
        pts = [p[:2] for p in s["pts"]]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        size = math.hypot((x1 - x0) * aspect, y1 - y0)
        gap = math.hypot((pts[0][0] - pts[-1][0]) * aspect, pts[0][1] - pts[-1][1])
        if s["tool"] == "pen" and size > 0.04 and gap < 0.3 * size and min((x1 - x0) * aspect, y1 - y0) > 0.2 * size:  # 펜으로 두른 것
            out.append(_ringed(items, x0, y0, x1, y1, aspect))
            continue
        seen: dict[int, list] = {}
        for p in pts[::max(1, len(pts) // 60)]:
            it = _at(items, p[0], p[1], aspect)
            if it is not None:
                seen.setdefault(id(it), [0, it])[0] += 1
        out.append([it for _, it in sorted(seen.values(), key=lambda r: -r[0])[:3]])
    return out


def name_of(it: dict, items: list[dict]) -> str:
    """「카드 「…」」, 카드 안의 것이면 「카드 「…」의 그림 「…」」."""
    own = ITEMS[it["k"]] + (f" 「{it['n'][:50]}」" if it["n"] else "")
    if it["k"] in ("card", "col"):
        return own
    home = min((o for o in items if o["k"] == "card" and _within(it, o)), key=_area, default=None)
    return f"카드 「{home['n'][:50]}」의 {own}" if home else own


def place(t: dict) -> str:
    """자리의 짧은 이름 — 장면 카드 · 되읽기 머리."""
    title = f"「{t['title'][:50]}」" if t.get("title") else ""
    kind = t["kind"]
    if kind == "picture":
        return f"그림{title and ' ' + title}" + (f" {t.get('i', 0) + 1}/{t['n']}" if t.get("n", 1) > 1 else "")
    if kind == "brief":
        return f"주간 보고 {title}".strip() + (f" {t['view']}" if t.get("view") else "")
    if kind == "diagram":
        return f"구조 그림 {title}".strip()
    sec = f" 「{t['section'][:40]}」" if t.get("section") else ""
    if kind == "card":
        return f"카드 {title}".strip() + (f" {t['doc']}" if t.get("doc") else "")
    if kind == "doc":
        return " ".join(x for x in (t.get("repo") or f"카드 {title}" * bool(title), ATLAS_KO.get(t.get("doc", ""), t.get("doc", "")) or "문서") if x) + sec
    return "보드" if t.get("view") in (None, "보드") else f"보드 {t['view']}"


def changes_of(t: dict, found: list[list[dict]]) -> list[str]:
    """고칠 점이 갈 change — 열어 둔 것 하나, 없으면 판서가 겹친 것들의 change(그린 차례)."""
    return [t["change"]] if t.get("change") else list(dict.fromkeys(it["c"] for row in found for it in row if it["c"]))


def section_of(t: dict, items: list[dict], found: list[list[dict]]) -> str:
    """문서에서 표시한 곳의 절 — 첫 판서 바로 위(또는 그것)의 제목. 판서가 요소에 닿지 않았으면 화면이 알린 절."""
    first = next((row[0] for row in found if row), None)
    above = [it for it in items if it["k"] == "head" and first is not None and it["y"] <= first["y"] + 0.005]
    return max(above, key=lambda it: it["y"])["n"] if above else t.get("section", "")


# ---- 모습 · 가림 ----------------------------------------------------------------------------------------
def fill(base, holes: list[dict], pics: dict[str, bytes]):
    """다른 출처라 비어 있던 그림 자리를 채운다(object-fit 대로, 보이던 만큼만). 못 채운 곳은 회색."""
    from PIL import Image, ImageDraw

    W, H = base.size
    d = ImageDraw.Draw(base)
    for h in holes:
        vx, vy = round(h["v"]["x"] * W), round(h["v"]["y"] * H)
        vr, vb = round((h["v"]["x"] + h["v"]["w"]) * W), round((h["v"]["y"] + h["v"]["h"]) * H)
        if h["id"] not in pics:
            d.rectangle([vx, vy, vr, vb], fill=(200, 200, 204))
            continue
        im = Image.open(io.BytesIO(pics[h["id"]])).convert("RGB")
        x, y, w, t = h["x"] * W, h["y"] * H, h["w"] * W, h["h"] * H
        kx, ky = w / im.size[0], t / im.size[1]
        if h["fit"] != "fill":
            kx = ky = (max if h["fit"] == "cover" else min)(kx, ky)
        x, y = x + (w - im.size[0] * kx) / 2, y + (t - im.size[1] * ky) / 2  # 그림이 놓일 왼쪽 위
        a, b = max(vx, round(x)), max(vy, round(y))
        r, q = min(vr, round(x + im.size[0] * kx)), min(vb, round(y + im.size[1] * ky))
        if r > a and q > b:
            src = tuple(min(float(m), max(0.0, v)) for v, m in (((a - x) / kx, im.size[0]), ((b - y) / ky, im.size[1]), ((r - x) / kx, im.size[0]), ((q - y) / ky, im.size[1])))
            base.paste(im.resize((r - a, q - b), Image.LANCZOS, box=src), (a, b))
    return base


def picture(mdir: Path, covers: list[dict]):
    """그 순간의 모습 + 가림 + 판서 → PIL 그림."""
    from PIL import Image, ImageDraw

    ink = Image.open(mdir / "ink.png").convert("RGBA") if (mdir / "ink.png").exists() else None
    base = still(mdir, ink.size if ink else (CLIP_W, 720))
    W, H = base.size
    d = ImageDraw.Draw(base)
    for c in covers:
        d.rectangle([c["x"] * W, c["y"] * H, (c["x"] + c["w"]) * W, (c["y"] + c["h"]) * H], fill=(142, 142, 147))
    if ink is not None:
        base.paste(ink if ink.size == base.size else (ink := ink.resize(base.size, Image.LANCZOS)), (0, 0), ink)
    return base


def still(mdir: Path, size: tuple[int, int]):
    from PIL import Image

    p = mdir / "frame.jpg"
    return Image.open(p).convert("RGB") if p.exists() else Image.new("RGB", size, (24, 26, 34))


# ---- 녹화 다시 만들기 --------------------------------------------------------------------------------------
def _reveal(d, s: dict, k: float, W: int, H: int) -> None:
    """획 하나를 앞에서부터 k(0~1)만큼 드러낸다."""
    pad = max(6, int(s.get("w", 0.006) * W * 2.2))
    if s["tool"] == "text":
        x, y, t = s["a"][0] * W, s["a"][1] * H, s.get("size", 0.055) * H
        d.rectangle([x - 8, y - t * 0.4, x + len(s["text"]) * t * 1.2 + 16, y + t * 1.8], fill=255)
        return
    if s["tool"] == "circle":
        (ax, ay), (bx, by) = s["a"][:2], s["b"][:2]
        cx, cy, rx, ry = (ax + bx) / 2 * W, (ay + by) / 2 * H, abs(bx - ax) / 2 * W, abs(by - ay) / 2 * H
        pts = [(cx + rx * math.cos(a), cy + ry * math.sin(a)) for a in (-math.pi / 2 + 2 * math.pi * i / 48 for i in range(int(48 * k) + 1))]
    elif s["tool"] == "arrow":
        (ax, ay), (bx, by) = s["a"][:2], s["b"][:2]
        pts = [(ax * W, ay * H), ((ax + (bx - ax) * k) * W, (ay + (by - ay) * k) * H)]
        if k >= 1:  # 화살촉
            r = max(pad * 2, W * 0.03)
            d.ellipse([bx * W - r, by * H - r, bx * W + r, by * H + r], fill=255)
    else:
        pts = [(p[0] * W, p[1] * H) for p in s["pts"][:max(2, math.ceil(len(s["pts"]) * k))]]
    if len(pts) > 1:
        d.line(pts, fill=255, width=pad, joint="curve")
    for x, y in (pts[0], pts[-1]):
        d.ellipse([x - pad / 2, y - pad / 2, x + pad / 2, y + pad / 2], fill=255)


def secs_of(strokes: list[dict], voice: float) -> float:
    """클립 길이 — 말이 끝나고 마지막 획이 보일 때까지."""
    last = max((s["t"][1] for s in strokes if s.get("t")), default=0.0)
    return min(CLIP_MAX, max(3.0, voice + 0.3, last + 1.5))


def frames(mdir: Path, covers: list[dict], strokes: list[dict], total: float) -> Iterator[bytes]:
    """획을 그린 때에 맞춰 드러나는 화면 — JPEG 를 FPS 로. 바뀌지 않는 동안은 같은 바이트를 다시 준다."""
    from PIL import Image, ImageDraw

    full = picture(mdir, covers)
    k = min(1.0, CLIP_W / full.size[0], CLIP_W / full.size[1])
    W, H = max(2, int(full.size[0] * k) // 2 * 2), max(2, int(full.size[1] * k) // 2 * 2)
    full = full.resize((W, H), Image.LANCZOS)
    bare = still(mdir, full.size).resize((W, H), Image.LANCZOS)
    d = ImageDraw.Draw(bare)
    for c in covers:
        d.rectangle([c["x"] * W, c["y"] * H, (c["x"] + c["w"]) * W, (c["y"] + c["h"]) * H], fill=(142, 142, 147))
    last, jpg = None, b""
    for n in range(math.ceil(total * FPS)):
        now = n / FPS
        ks = []
        for s in strokes:
            a, b = s.get("t") or (0.0, 0.0)
            a = min(a, total - 1.0)
            b = min(max(b, a + 0.01), total - 0.6)
            ks.append(0.0 if now < a else 1.0 if now >= b else round((now - a) / (b - a), 2))
        if ks != last:
            last = ks
            if all(v >= 1 for v in ks):
                im = full
            else:
                m = Image.new("L", (W, H), 0)
                md = ImageDraw.Draw(m)
                for s, v in zip(strokes, ks):
                    if v > 0:
                        _reveal(md, s, v, W, H)
                im = Image.composite(full, bare, m)
            b = io.BytesIO()
            im.save(b, "JPEG", quality=88)
            jpg = b.getvalue()
        yield jpg
