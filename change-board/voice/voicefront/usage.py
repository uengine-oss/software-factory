"""토큰 사용량 → 추정 비용(USD) — 화면 비용 칩 · 날짜별 합계.

- 단가 · 계산은 측정 틀과 같은 것을 쓴다 — `bench/prices.json`(한 곳 · 출처 · 확인 날짜) · `bench/cost.py`(response_cost). 두 번 만들지 않는다.
- 응답마다(response.done usage) · 받아쓰기마다(transcription usage) 한 줄을 `<VOICE_LOG_DIR>/usage-YYYY-MM.jsonl` 에 숫자만 남긴다
  (글 · 받아쓴 말 없음, 0600). 앞단을 다시 띄워도 그 달 파일을 읽어 「오늘 · 이번 달」을 잇는다.
- 받아쓰기 usage 가 초(duration)가 아니면 그 말의 말 감지 시작 → 끝 길이(seconds_est)로 분당 단가를 셈한다.
- 모두 추정이다 — 실제 청구와 다를 수 있다(캐시 · 반올림 · 단가 변경). 환율은 박지 않는다(원화 병기 없음).
- 방식별(dictation.py — 음성 입력 · 실시간 대화)로 나눠 센다: 줄마다 mode 칸(이 칸이 없는 앞 줄은 실시간 대화). 음성 입력의 로컬
  받아쓰기는 kind=local-stt · 0원(횟수 · 초만).
"""
from __future__ import annotations

import importlib.util
import json
import os
import time
from datetime import datetime
from pathlib import Path

BENCH = Path(__file__).resolve().parents[1] / "bench"


def _cost_module():
    spec = importlib.util.spec_from_file_location("voice_bench_cost", BENCH / "cost.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


COST = _cost_module()
TOKEN_KEYS = COST.KEYS
MODES = ("dictation", "realtime")  # dictation.MODES 와 같음(순환 가져오기를 피해 여기 둠)
LOCAL_STT = "local-stt"
READ = "picture-read"  # 띄운 그림에 적힌 글을 이미지 입력 모델이 읽음 — 대화 모델과 단가가 다르다
LOCAL_TTS = "local-tts"  # 가상 직원 목소리 — 이 맥에서 만든 소리(0원, 초만)


def _blank() -> dict:
    return {"today_usd": 0.0, "month_usd": 0.0, "today_stt": 0, "today_stt_secs": 0.0, "today_tts_secs": 0.0}


class UsageMeter:
    """세션 하나의 사용량 · 비용과, 이 맥의 오늘 · 이번 달 합계(파일)."""

    def __init__(self, voice_dir: Path, model: str, transcribe_model: str = "", retranscribe_model: str = "",
                 now=None, clock=time.monotonic, mode: str = "realtime"):
        self.dir = Path(voice_dir)
        self.model = model
        self.mode = mode if mode in MODES else "realtime"
        self.transcribe_model = transcribe_model
        self.retranscribe_model = retranscribe_model
        self._now = now or (lambda: datetime.now().astimezone())
        self._clock = clock
        self.t0 = clock()
        self.prices = COST.load_prices()
        self.rates = self.prices.get("realtime_per_1m_tokens", {}).get(model)
        self.per_min = self.prices.get("transcribe_per_minute", {})
        self.tokens = {k: 0 for k in TOKEN_KEYS}
        self.responses = 0
        self.transcribe_secs = 0.0
        self.session_usd = 0.0
        self.image_usd = 0.0  # 그 가운데 대화에 그림을 넣은 몫(띄운 그림 · 영상 검토 장면)
        self.read_usd, self.reads = 0.0, 0  # 그 가운데 이미지 입력 모델이 그림에 적힌 글을 읽은 값 · 횟수(pictureeye.py)
        self.local_stt = 0  # 이번 대화의 로컬 받아쓰기(음성 입력) 횟수 · 초 — 0원
        self.local_stt_secs = 0.0
        self.local_tts_secs = 0.0  # 이번 대화에서 이 맥이 만든 소리(가상 직원 목소리) — 0원
        self.by_mode = {m: _blank() for m in MODES}
        self.today_usd, self.month_usd = self._load_totals()
        self._day = f"{self._now():%Y-%m-%d}"
        self._prune()

    @property
    def priced(self) -> bool:
        return self.rates is not None

    def _path(self) -> Path:
        return self.dir / f"usage-{self._now():%Y-%m}.jsonl"

    def _load_totals(self) -> tuple[float, float]:
        today = f"{self._now():%Y-%m-%d}"
        t = m = 0.0
        try:
            lines = self._path().read_text(encoding="utf-8").splitlines()
        except OSError:
            return 0.0, 0.0
        for ln in lines:
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            usd = float(r.get("usd") or 0)
            m += usd
            bm = self.by_mode[r.get("mode") if r.get("mode") in MODES else "realtime"]
            bm["month_usd"] += usd
            if r.get("day") == today:
                t += usd
                bm["today_usd"] += usd
                if r.get("kind") == LOCAL_STT:
                    bm["today_stt"] += 1
                    bm["today_stt_secs"] += float(r.get("seconds") or 0)
                elif r.get("kind") == LOCAL_TTS:
                    bm["today_tts_secs"] += float(r.get("seconds") or 0)
        for bm in self.by_mode.values():
            bm["today_usd"], bm["month_usd"] = round(bm["today_usd"], 6), round(bm["month_usd"], 6)
        return round(t, 6), round(m, 6)

    def _prune(self, keep_months: int = 13) -> None:
        """달 파일은 13달만 둔다(숫자만이라 작음 — 「이번 달」과 지난해 같은 달 대조까지)."""
        now = self._now()
        cutoff = (now.year * 12 + now.month) - keep_months
        for f in self.dir.glob("usage-*.jsonl"):
            try:
                y, m = f.stem.split("-")[1:3]
                if int(y) * 12 + int(m) <= cutoff:
                    f.unlink()
            except (ValueError, OSError):
                continue

    def _roll(self) -> None:
        """띄워 둔 채 날 · 달이 바뀌면 오늘(· 이번 달)을 0 부터 — 이번 대화는 그대로 센다."""
        day = f"{self._now():%Y-%m-%d}"
        if day != self._day:
            if day[:7] != self._day[:7]:
                self.month_usd = 0.0
                for bm in self.by_mode.values():
                    bm["month_usd"] = 0.0
            self.today_usd = 0.0
            for bm in self.by_mode.values():
                bm.update({"today_usd": 0.0, "today_stt": 0, "today_stt_secs": 0.0, "today_tts_secs": 0.0})
            self._day = day

    def row_cost(self, row: dict) -> float:
        kind = row.get("kind", "response")
        if kind in (LOCAL_STT, LOCAL_TTS):  # 이 맥에서 받아씀 · 소리를 만듦 — 0원
            return 0.0
        if kind in ("response", READ):
            rates = self.rates if kind == "response" else self.prices.get("responses_per_1m_tokens", {}).get(row.get("model"))
            if not rates:
                return 0.0
            t = {k: int(row.get(k) or 0) for k in TOKEN_KEYS}
            return round(sum(COST.response_cost(t, rates).values()), 6)
        secs = float(row.get("seconds") or row.get("seconds_est") or 0)
        model = row.get("model") or (self.retranscribe_model if kind == "retranscribe" else self.transcribe_model)
        return round(secs / 60.0 * float(self.per_min.get(model, 0.0)), 6)

    def add(self, row: dict) -> float:
        """사용량 한 줄 → 이 줄의 비용(USD). 세션 · 오늘 · 이번 달에 더하고 달 파일에 숫자만 한 줄."""
        kind = row.get("kind", "response")
        mode = row.get("mode") if row.get("mode") in MODES else self.mode
        self._roll()
        usd = self.row_cost(row)
        secs = float(row.get("seconds") or row.get("seconds_est") or 0)
        bm = self.by_mode[mode]
        if kind == "response":
            self.responses += 1
            for k in TOKEN_KEYS:
                self.tokens[k] += int(row.get(k) or 0)
            if self.rates and row.get("in_image"):
                parts = COST.response_cost({k: int(row.get(k) or 0) for k in TOKEN_KEYS}, self.rates)
                self.image_usd = round(self.image_usd + parts["image_in"] + parts["image_cached_in"], 6)
        elif kind == READ:
            self.reads += 1
            self.read_usd = round(self.read_usd + usd, 6)
        elif kind == LOCAL_STT:
            self.local_stt += 1
            self.local_stt_secs += secs
            bm["today_stt"] += 1
            bm["today_stt_secs"] += secs
        elif kind == LOCAL_TTS:
            self.local_tts_secs += secs
            bm["today_tts_secs"] += secs
        else:
            self.transcribe_secs += secs
        self.session_usd = round(self.session_usd + usd, 6)
        self.today_usd = round(self.today_usd + usd, 6)
        self.month_usd = round(self.month_usd + usd, 6)
        bm["today_usd"] = round(bm["today_usd"] + usd, 6)
        bm["month_usd"] = round(bm["month_usd"] + usd, 6)
        line = {"at": self._now().isoformat(timespec="seconds"), "day": f"{self._now():%Y-%m-%d}", "kind": kind, "mode": mode,
                "model": row.get("model") or (self.model if kind == "response" else self.transcribe_model), "usd": usd}
        line.update({k: int(row.get(k) or 0) for k in TOKEN_KEYS if row.get(k)})
        if kind not in ("response", READ):
            line["seconds"] = round(float(row.get("seconds") or row.get("seconds_est") or 0), 2)
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            with os.fdopen(os.open(self._path(), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600), "a", encoding="utf-8") as f:
                f.write(json.dumps(line, ensure_ascii=False) + "\n")
        except OSError:
            pass
        return usd

    def minutes(self) -> float:
        return max(0.0, (self._clock() - self.t0) / 60.0)

    def snapshot(self) -> dict:
        """화면 비용 칩 · 자세히 보기 — 추정(실제 청구와 다를 수 있음)."""
        self._roll()
        mins = self.minutes()
        t = self.tokens
        return {
            "type": "usage", "estimate": True, "model": self.model, "priced": self.priced,
            "session_usd": self.session_usd, "today_usd": self.today_usd, "month_usd": self.month_usd,
            "minutes": round(mins, 2),
            "per_minute_usd": round(self.session_usd / mins, 4) if mins > 0.05 else None,
            "per_10min_usd": round(self.session_usd / mins * 10, 3) if mins > 0.05 else None,
            "tokens": {"audio_in": t["in_audio"], "audio_out": t["out_audio"], "text_in": t["in_text"], "text_out": t["out_text"],
                       "image_in": t["in_image"], "cached_in": t["in_cached_text"] + t["in_cached_audio"] + t["in_cached_image"]},
            "image_usd": self.image_usd, "read_usd": self.read_usd, "reads": self.reads,
            "responses": self.responses, "transcribe_min": round(self.transcribe_secs / 60.0, 2),
            "price_checked": self.prices.get("checked"), "price_source": self.prices.get("source"),
            "currency": self.prices.get("currency", "USD"),
            # 방식별(음성 입력 · 실시간 대화) — 오늘 · 이번 달 추정 비용과 오늘 로컬 받아쓰기 횟수 · 초(0원)
            "mode": self.mode,
            "local_stt": {"session": self.local_stt, "session_secs": round(self.local_stt_secs, 1), "usd": 0.0},
            "local_tts": {"session_secs": round(self.local_tts_secs, 1), "usd": 0.0},
            "by_mode": {m: {"today_usd": v["today_usd"], "month_usd": v["month_usd"], "today_stt": v["today_stt"],
                            "today_stt_secs": round(v["today_stt_secs"], 1), "today_tts_secs": round(v["today_tts_secs"], 1)} for m, v in self.by_mode.items()},
        }
