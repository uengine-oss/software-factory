"""시험용 목소리 서버 — 실제 서버(voicefront/persona_tts.py)와 같은 약속(POST /say 글 → 24kHz s16le 모노)으로, 만들어 낸 소리 한 줄을 글 길이만큼 낸다.
모델 없음. mode 를 바꿔 느림 · 도중 멈춤 · 끊김을 흉내 낸다."""
import http.server
import math
import struct
import tempfile
import threading
import time
import wave
from pathlib import Path

RATE = 24000
CPS = 7.0  # 초당 글자


def _tone() -> Path:
    """말소리 대신 쓰는 6초짜리 소리 — 음절처럼 커졌다 작아지는 낮은 음(사람 목소리 녹음을 저장소에 두지 않는다)."""
    p = Path(tempfile.gettempdir()) / "voice-stub-tone-24k.wav"
    if not p.exists():
        n = RATE * 6
        pcm = b"".join(struct.pack("<h", int(9000 * (0.25 + 0.75 * abs(math.sin(math.pi * 3.5 * i / RATE))) * (
            0.7 * math.sin(2 * math.pi * 180 * i / RATE) + 0.3 * math.sin(2 * math.pi * 540 * i / RATE)))) for i in range(n))
        tmp = p.with_suffix(f".{threading.get_ident()}.tmp")
        with wave.open(str(tmp), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(pcm)
        tmp.replace(p)
    return p


WAV = _tone()


class VoiceStub:
    def __init__(self, port: int = 0, first: float = 0.05, speed: float = 8.0, wav: Path = WAV):
        self.mode = "ok"  # ok · slow(첫 소리가 안 나옴) · stall(도중 멈춤) · cut(도중 끊김) · error(500)
        self.after = 0  # 이만큼 문장을 낸 뒤부터 mode 대로
        self.first, self.speed = first, speed
        self.said: list[str] = []
        self.warmed = 0  # 미리 깨우기(X-Warm) — said 에 넣지 않는다
        self.warm_secs = 0.0  # 깨우는 데 걸리는 시간(오래 쉰 서버)
        self.aborted: list[str] = []
        with wave.open(str(wav)) as w:
            assert w.getframerate() == RATE
            self.pcm = w.readframes(w.getnframes())
        stub = self

        class H(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"ok")

            def do_POST(self):
                text = self.rfile.read(int(self.headers.get("content-length", 0))).decode()
                if self.headers.get("X-Warm"):
                    stub.warmed += 1
                    time.sleep(stub.warm_secs)
                    self.send_response(200)
                    self.send_header("Content-Length", "480")
                    self.end_headers()
                    self.wfile.write(bytes(480))
                    return
                stub.said.append(text)
                mode = stub.mode if len(stub.said) > stub.after else "ok"
                if mode == "error":
                    self.send_response(500)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Transfer-Encoding", "chunked")  # 도중에 죽으면 받는 쪽이 「끝」과 가릴 수 있게
                self.end_headers()
                if mode == "slow":
                    time.sleep(30)
                    return
                time.sleep(1.1 if mode == "busy" else stub.first)
                n = int(max(0.5, len(text) / CPS) * RATE) * 2
                pcm = (stub.pcm * (n // len(stub.pcm) + 1))[:n]
                step = RATE * 2 * 4 // 10
                try:
                    for i in range(0, n, step):
                        if mode in ("stall", "cut") and i >= n // 2:
                            if mode == "stall":
                                time.sleep(30)
                            self.close_connection = True
                            return
                        part = pcm[i:i + step]
                        self.wfile.write(b"%x\r\n%s\r\n" % (len(part), part))
                        self.wfile.flush()
                        time.sleep(0.4 / (0.2 if mode == "busy" else stub.speed))
                    self.wfile.write(b"0\r\n\r\n")
                except OSError:
                    stub.aborted.append(text)

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", port), H)
        self.server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


if __name__ == "__main__":
    import sys

    s = VoiceStub(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
    print(s.url, flush=True)
    while True:
        time.sleep(60)
