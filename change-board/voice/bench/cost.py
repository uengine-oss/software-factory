"""토큰 사용량 → 비용(USD). 단가는 bench/prices.json 한 곳에서만 읽는다(코드에 박지 않음).

usage 줄(voicefront/realtime_engine.usage_row · pictureeye.usage_of — in_written_text 는 캐시에 써 넣은 입력, Responses 만): in_text · in_audio · in_image · in_cached_text · in_cached_audio · in_cached_image · out_text · out_audio
(응답마다 kind=response), 받아쓰기는 kind=transcribe(seconds 또는 토큰).
"""
from __future__ import annotations

import json
from pathlib import Path

PRICES = Path(__file__).resolve().parent / "prices.json"
KEYS = ("in_text", "in_audio", "in_image", "in_cached_text", "in_cached_audio", "in_cached_image", "in_written_text", "out_text", "out_audio")


def load_prices(path: Path | None = None) -> dict:
    return json.loads(Path(path or PRICES).read_text(encoding="utf-8"))


def totals(rows: list[dict]) -> dict:
    t = {k: 0 for k in KEYS}
    t["responses"] = 0
    for r in rows:
        if r.get("kind", "response") != "response":
            continue
        t["responses"] += 1
        for k in KEYS:
            t[k] += int(r.get(k) or 0)
    return t


def response_cost(t: dict, p: dict) -> dict:
    """응답 하나의 비용 — 캐시된 입력은 캐시 단가, 캐시에 써 넣은 입력은 쓰기 단가, 나머지는 보통 단가. 소리 단가가 없는 모델은 소리를 쓰지 않는다."""
    m = 1_000_000
    written = t.get("in_written_text", 0)
    text_in = max(0, t["in_text"] - t["in_cached_text"] - written)
    audio_in = max(0, t["in_audio"] - t["in_cached_audio"])
    image, image_cached = t.get("in_image", 0), t.get("in_cached_image", 0)
    parts = {
        "text_in": text_in * p["text_in"] / m,
        "text_cache_write": written * p.get("text_cache_write", p["text_in"]) / m,
        "text_cached_in": t["in_cached_text"] * p["text_cached_in"] / m,
        "audio_in": audio_in * p.get("audio_in", 0) / m,
        "audio_cached_in": t["in_cached_audio"] * p.get("audio_cached_in", 0) / m,
        # 그림 단가가 따로 없는 모델은 글 단가로
        "image_in": max(0, image - image_cached) * p.get("image_in", p["text_in"]) / m,
        "image_cached_in": image_cached * p.get("image_cached_in", p["text_cached_in"]) / m,
        "text_out": t["out_text"] * p["text_out"] / m,
        "audio_out": t["out_audio"] * p.get("audio_out", 0) / m,
    }
    return {k: round(v, 6) for k, v in parts.items()}


def estimate(rows: list[dict], model: str, minutes: float, transcribe_model: str = "", speech_secs: float = 0.0,
             retranscribe_secs: float = 0.0, retranscribe_model: str = "", prices: dict | None = None) -> dict:
    """세션 합계 · 비용 · 분당 · 10분당. minutes = 대화 시간(세션을 연 때부터 닫은 때까지의 합)."""
    prices = prices or load_prices()
    rt = prices.get("realtime_per_1m_tokens", {})
    tr = prices.get("transcribe_per_minute", {})
    t = totals(rows)
    out: dict = {"model": model, "tokens": t, "price_source": prices.get("source"), "price_checked": prices.get("checked")}
    if model not in rt:
        out["note"] = f"prices.json 에 {model} 단가가 없음"
        return out
    parts = response_cost(t, rt[model])
    # 실시간 받아쓰기: usage 가 초면 그 합, 없거나 토큰이면 사람 소리 초
    tsecs = sum(float(r.get("seconds") or 0) for r in rows if r.get("kind") == "transcribe")
    if not tsecs:
        tsecs = speech_secs
    parts["transcribe"] = round(tsecs / 60.0 * tr.get(transcribe_model, 0.0), 6) if transcribe_model else 0.0
    parts["retranscribe"] = round(retranscribe_secs / 60.0 * tr.get(retranscribe_model, 0.0), 6) if retranscribe_model else 0.0
    total = round(sum(parts.values()), 6)
    out.update({"parts": parts, "total_usd": total, "minutes": round(minutes, 2),
                "per_minute_usd": round(total / minutes, 4) if minutes > 0 else None,
                "per_10min_usd": round(total / minutes * 10, 3) if minutes > 0 else None,
                "audio_out_share": round(parts["audio_out"] / total, 3) if total > 0 else None,
                "transcribe_secs": round(tsecs, 1)})
    return out
