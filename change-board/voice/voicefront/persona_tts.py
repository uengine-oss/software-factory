"""가상 직원 목소리 서버 — 앞단과 따로 뜨는 작은 프로세스(Qwen3-TTS 목소리 복제 · 이 맥 GPU · 0원). 띄우기: bin/persona-voice

  POST /say   본문 = 읽을 글(UTF-8) → 24kHz s16le 모노를 만들어지는 대로(조각 전송 — 도중에 죽으면 받는 쪽이 「끝」과 가린다)
  GET /health 살아 있음(소리를 만드는 중에도 바로 답함)

- 127.0.0.1 에만 연다. 기준 녹음(사람 목소리 · 사내용)은 저장소에 없다 — VOICE_PERSONA_REF 로 자리를 받는다(같은 이름의 .txt 가 받아쓴 글).
- 모델은 받아 둔 것만 쓴다(새로 받지 않음 — HF_HUB_OFFLINE). 한 번에 한 문장씩 만들고, 받는 쪽이 끊으면 바로 멈춘다(소리 0.08초마다 봄) —
  맥이 바쁘면 소리 조각 하나에 2초가 넘게 걸려, 버린 문장을 계속 만들면 다음 문장이 그만큼 늦는다.
- 깨우기(X-Warm)는 방금까지 만들고 있었으면 만들지 않고 답한다.
- 모델을 올린 줄(스레드)에서만 소리를 만든다(MLX 는 다른 줄에서 부르면 실패한다).
"""
from __future__ import annotations

import os
import queue
import select
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable, Iterator

RATE = 24000
PORT = 7862
MODEL = "mlx-community/Qwen3-TTS-12Hz-1.7B-Base-bf16"
STEP = 0.4  # 초 — 이만큼 만들어질 때마다 내보낸다(첫 소리 0.25~0.29초)
MAX_TEXT = 4000
AWAKE = 120.0  # 초 — 이 안에 소리를 만들었으면 깨울 것이 없다

Say = Callable[[str, Callable[[], bool]], Iterator[bytes]]  # (글, 받는 쪽이 떠났나) → 소리 조각


class Gone(Exception):
    """받는 쪽이 끊어 만들기를 그만둠."""


def load(model_name: str, ref: Path, step: float) -> Say:
    """모델을 올리고 「글 → 소리 조각」 함수를 준다."""
    import mlx.core as mx
    import numpy as np
    from mlx_audio.tts.utils import load_model

    text = ref.with_suffix(".txt").read_text(encoding="utf-8").strip()
    model = load_model(model_name)
    tok, kept = model.speech_tokenizer, {}
    encode = tok.encode

    def encode_once(audio, *a, **kw):  # 기준 녹음은 늘 같다 — 한 번만 읽는다
        k = getattr(audio, "shape", None)
        if k not in kept:
            kept[k] = encode(audio, *a, **kw)
            mx.eval(kept[k])
        return kept[k]

    tok.encode = encode_once
    sample, left = model._sample_token, [lambda: False]

    def sample_or_stop(*a, **kw):  # 소리 한 칸(0.08초)마다 여러 번 불린다 — 받는 쪽이 떠났으면 조각이 차기를 기다리지 않고 그만둔다
        if left[0]():
            raise Gone
        return sample(*a, **kw)

    model._sample_token = sample_or_stop

    def say(line: str, gone: Callable[[], bool]) -> Iterator[bytes]:
        left[0] = gone
        for r in model.generate(text=line, ref_audio=str(ref), ref_text=text, lang_code="korean", stream=True,
                                streaming_interval=step, max_tokens=400):
            x = np.array(r.audio, dtype=np.float32).reshape(-1)
            yield (np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()

    return say


class Job:
    def __init__(self, text: str):
        self.text, self.out, self.gone, self.at = text, queue.Queue(maxsize=64), threading.Event(), time.monotonic()


class Speaker:
    """소리를 만드는 줄 하나 — 요청은 온 차례대로."""

    def __init__(self, make: Callable[[], Say]):
        self.jobs: queue.Queue[Job] = queue.Queue()
        self.ready, self.error = threading.Event(), None
        self.busy, self.last = False, 0.0  # 만드는 중 · 마지막으로 만든 때
        threading.Thread(target=self._run, args=(make,), daemon=True).start()

    def _run(self, make: Callable[[], Say]) -> None:
        try:
            say = make()
            for _ in say("네.", lambda: False):  # 첫 말이 늦지 않게 미리 한 번
                pass
        except Exception as e:
            self.error = e
            self.ready.set()
            return
        self.last = time.monotonic()
        self.ready.set()
        while True:
            job = self.jobs.get()
            self.busy = True
            t0, first, n, last = time.monotonic(), None, 0, b""
            g = None if job.gone.is_set() else say(job.text, job.gone.is_set)
            try:
                for pcm in g or ():
                    first = first or time.monotonic() - t0
                    n += len(pcm)
                    if not self._put(job, pcm):
                        break
            except Gone:
                pass
            except Exception as e:  # 이 문장만 실패 — 끝 표시 없이 끊어 받는 쪽이 알게 한다
                print(f"소리 만들기 실패: {type(e).__name__}: {e}", flush=True)
                last = None
            finally:
                if g is not None:
                    g.close()
            self._put(job, last)
            self.busy, self.last = False, time.monotonic()
            print(f"{'끊김 · ' if job.gone.is_set() else ''}줄 {t0 - job.at:.1f}초 · 첫 소리 {first or 0:.2f}초 · {n / 2 / RATE:.1f}초를 {time.monotonic() - t0:.1f}초에", flush=True)

    def awake(self) -> bool:
        return self.busy or time.monotonic() - self.last < AWAKE

    @staticmethod
    def _put(job: Job, item) -> bool:
        while not job.gone.is_set():
            try:
                job.out.put(item, timeout=0.5)
                return True
            except queue.Full:
                continue
        return False


def handler(speaker: Speaker):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        timeout = 30

        def log_message(self, *a):  # 읽는 글 · 주소를 기록에 남기지 않는다
            pass

        def _plain(self, code: int, body: bytes = b"") -> None:
            self.send_response(code)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self._plain(200, b"ok") if self.path == "/health" else self._plain(404)

        def _next(self, job: Job):
            """다음 조각 — 기다리는 동안 받는 쪽이 끊었는지 본다(앞단은 요청을 보낸 뒤 더 보내지 않으므로, 읽을 것이 생기면 끊은 것이다)."""
            while True:
                try:
                    return job.out.get(timeout=0.1)
                except queue.Empty:
                    if select.select([self.connection], [], [], 0)[0] and not self.connection.recv(1, socket.MSG_PEEK):
                        raise ConnectionAbortedError from None

        def do_POST(self):
            if self.headers.get("Origin"):  # 다른 웹 페이지가 몰래 시키지 못하게 — 앞단만 부른다
                self.close_connection = True
                return self._plain(403)
            size = int(self.headers.get("Content-Length") or 0)
            if self.path != "/say" or not 0 < size <= MAX_TEXT:
                self.close_connection = True
                return self._plain(400 if self.path == "/say" else 404)
            text = " ".join(self.rfile.read(size).decode("utf-8", "replace").split())
            if not text:
                return self._plain(400)
            if self.headers.get("X-Warm") and speaker.awake():
                return self._plain(200)
            job = Job(text)
            speaker.jobs.put(job)
            try:
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                while pcm := self._next(job):
                    self.wfile.write(b"%x\r\n%s\r\n" % (len(pcm), pcm))
                if pcm is None:  # 만들다 실패 — 끝 조각을 보내지 않고 끊는다
                    self.close_connection = True
                    return
                self.wfile.write(b"0\r\n\r\n")
            except OSError:
                self.close_connection = True
            finally:
                job.gone.set()

    return Handler


def serve(speaker: Speaker, port: int) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", port), handler(speaker))
    server.daemon_threads = True
    return server


def main() -> int:
    ref = Path(os.environ.get("VOICE_PERSONA_REF", "")).expanduser()
    if not os.environ.get("VOICE_PERSONA_REF") or not ref.is_file() or not ref.with_suffix(".txt").is_file():
        print("기준 녹음이 없습니다 — VOICE_PERSONA_REF 에 녹음(wav) 자리를 넣고, 같은 이름의 .txt 에 받아쓴 글을 두세요", file=sys.stderr)
        return 2
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    port = int(os.environ.get("VOICE_PERSONA_PORT") or PORT)
    model, step = os.environ.get("VOICE_PERSONA_TTS_MODEL") or MODEL, float(os.environ.get("VOICE_PERSONA_STEP") or STEP)
    speaker = Speaker(lambda: load(model, ref, step))
    speaker.ready.wait()
    if speaker.error is not None:
        print(f"모델을 올리지 못했습니다({model}): {speaker.error}", file=sys.stderr)
        return 1
    print(f"가상 직원 목소리 http://127.0.0.1:{port}  ·  앞단에는 VOICE_PERSONA_TTS_URL=http://127.0.0.1:{port}", flush=True)
    try:
        serve(speaker, port).serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
