"""토큰 사용량 · 비용 잣대 — OpenAI Realtime response.done 의 usage 를 차례마다 남기고, 단가(bench/prices.json)로 분당 · 10분당 비용을 낸다."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bench"))
import cost as cost_mod  # noqa: E402

from voicefront.config import Config  # noqa: E402

USAGE = {"total_tokens": 1650, "input_tokens": 1500, "output_tokens": 150,
         "input_token_details": {"text_tokens": 1200, "audio_tokens": 300, "cached_tokens": 1000,
                                 "cached_tokens_details": {"text_tokens": 900, "audio_tokens": 100}},
         "output_token_details": {"text_tokens": 30, "audio_tokens": 120}}


def test_response_done_usage_is_logged_without_text(state, tmp_path):
    from voicefront import realtime_engine

    llm = realtime_engine.build(Config(state_dir=state, voice_dir=tmp_path / "v", engine="openai-realtime"), "sk-test", [])
    llm._on_server_message(json.dumps({"type": "response.done", "response": {
        "id": "r1", "status": "completed", "output_modalities": ["audio"], "usage": USAGE,
        "output": [{"type": "message", "content": [{"transcript": "비밀 같은 대답 본문"}]}]}}))
    u = llm.usage_log[-1]
    assert u["kind"] == "response" and u["modalities"] == ["audio"]
    assert (u["in_text"], u["in_audio"], u["in_cached_text"], u["in_cached_audio"], u["out_text"], u["out_audio"]) == (1200, 300, 900, 100, 30, 120)
    ev = [e for e in llm.events if e.get("type") == "response.done"][-1]
    assert ev["usage"]["out_audio"] == 120 and "본문" not in json.dumps(ev, ensure_ascii=False)
    # 받아쓰기 usage(초)
    llm._on_server_message(json.dumps({"type": "conversation.item.input_audio_transcription.completed", "item_id": "i1",
                                       "transcript": "응", "usage": {"type": "duration", "seconds": 1.5}}))
    assert llm.usage_log[-1] == {**llm.usage_log[-1], "kind": "transcribe", "seconds": 1.5, "model": "gpt-realtime-whisper"}


def test_prices_file_has_source_date_and_the_default_model():
    p = cost_mod.load_prices()
    assert p["source"].startswith("https://") and p["checked"] == "2026-12-19"
    r = p["realtime_per_1m_tokens"]["gpt-realtime-2.1"]
    assert (r["audio_in"], r["audio_out"], r["audio_cached_in"], r["text_in"], r["text_cached_in"], r["text_out"]) == (32.0, 64.0, 0.40, 4.0, 0.40, 24.0)


def test_estimate_splits_cached_input_and_projects_per_10_minutes():
    rows = [{"kind": "response", "in_text": 1200, "in_audio": 300, "in_cached_text": 900, "in_cached_audio": 100,
             "out_text": 30, "out_audio": 120}]
    c = cost_mod.estimate(rows, "gpt-realtime-2.1", minutes=0.5, transcribe_model="gpt-realtime-whisper", speech_secs=30)
    p = c["parts"]
    assert p["text_in"] == pytest.approx(300 * 4 / 1e6) and p["text_cached_in"] == pytest.approx(900 * 0.4 / 1e6)
    assert p["audio_in"] == pytest.approx(200 * 32 / 1e6) and p["audio_cached_in"] == pytest.approx(100 * 0.4 / 1e6)
    assert p["text_out"] == pytest.approx(30 * 24 / 1e6) and p["audio_out"] == pytest.approx(120 * 64 / 1e6)
    assert p["transcribe"] == pytest.approx(0.5 * 0.017)  # usage 초가 없으면 흘린 사람 말 30초
    assert c["per_10min_usd"] == pytest.approx(c["total_usd"] * 20, rel=1e-3)
    assert 0 < c["audio_out_share"] < 1


def test_text_output_branch_drops_audio_output_cost():
    """같은 대답을 marin(소리 출력)과 로컬 복제 목소리 갈래(글 출력)로 — 출력 소리 몫이 빠진다."""
    marin = [{"kind": "response", "in_text": 1000, "in_audio": 200, "out_text": 25, "out_audio": 125}]
    clone = [{"kind": "response", "in_text": 1000, "in_audio": 200, "out_text": 25, "out_audio": 0}]
    a = cost_mod.estimate(marin, "gpt-realtime-2.1", 1.0)
    b = cost_mod.estimate(clone, "gpt-realtime-2.1", 1.0)
    assert b["parts"]["audio_out"] == 0 and b["total_usd"] < a["total_usd"]
    assert a["total_usd"] - b["total_usd"] == pytest.approx(125 * 64 / 1e6)


def test_unknown_model_and_summary_lines():
    import run_ab

    c = cost_mod.estimate([{"kind": "response", "out_text": 10}], "no-such-model", 1.0)
    assert "단가가 없음" in c["note"]
    assert run_ab.cost_lines(None)[0].startswith("- 토큰 · 비용: 해당 없음")
    c = cost_mod.estimate([{"kind": "response", "in_text": 100, "out_audio": 50}], "gpt-realtime-2.1", 2.0)
    text = "\n".join(run_ab.cost_lines(c))
    assert "분당 $" in text and "10분당 $" in text and "출력 소리 50" in text
