"""시험용 목소리 서버 — 가상 직원 목소리 서버(voice/bin/persona-voice)와 같은 약속: POST /say 글 → 24kHz s16le 모노, GET /health. 소리는 아주 작은 떨림이다(길이만 글자 수대로).

delay 초 뒤에 첫 소리(바쁜 맥 흉내), broken 이면 소리를 반쯤 주다 끊고, up=False 면 503. said 에 읽은 글이 차례로 남는다."""
from __future__ import annotations

import math
import struct
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

RATE = 24000


def pcm(secs: float) -> bytes:
    return b"".join(struct.pack("<h", int(200 * math.sin(i * 0.06))) for i in range(int(RATE * secs)))


class PersonaStub:
    def __init__(self, cps: float = 14.0):
        self.cps, self.delay, self.broken, self.up, self.said = cps, 0.0, False, True, []
        stub = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def _end(self, code, body=b""):
                self.send_response(code)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                self._end(200 if stub.up and self.path == "/health" else 503)

            def do_POST(self):
                text = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8")
                if not stub.up:
                    return self._end(503)
                stub.said.append(text)
                time.sleep(stub.delay)
                b = pcm(max(0.6, len(text.replace(" ", "")) / stub.cps))
                if stub.broken:
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(b)))
                    self.end_headers()
                    self.wfile.write(b[:len(b) // 2])
                    self.wfile.flush()
                    self.connection.shutdown(2)
                    return None
                return self._end(200, b)

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.srv.daemon_threads = True
        self.url = "http://127.0.0.1:%d" % self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()
