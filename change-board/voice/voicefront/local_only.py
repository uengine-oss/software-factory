"""Direct loopback access for the single-user local launcher."""
from starlette.datastructures import Headers
from starlette.responses import PlainTextResponse

from .tunnel import PROXY_HEADERS


class LocalOnly:
    def __init__(self, app, port):
        self.app = app
        self.hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    def allowed(self, scope):
        h = Headers(scope=scope)
        host = h.get("host")
        if (scope.get("voice_remote") or not scope.get("client")
                or scope["client"][0] != "127.0.0.1"
                or host not in self.hosts or len(h.getlist("host")) != 1
                or any(k in PROXY_HEADERS or k.startswith(("x-forwarded-", "tailscale-", "cf-")) for k in h)):
            return False
        if any(origin != "http://" + host for origin in h.getlist("origin")):
            return False
        path = scope["path"]
        if path.startswith("/api/tunnel/"):
            return False
        if scope["type"] == "websocket" and "origin" not in h:
            return False
        if path.startswith("/api/") or path == "/say":
            if h.get("sec-fetch-site", "same-origin") != "same-origin":
                return False
            if scope["type"] == "http" and path.startswith("/api/") and path != "/api/health":
                return h.get("x-voice-local") == "1" or h.get("sec-fetch-site") == "same-origin"
        return True

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        if not self.allowed(scope):
            if scope["type"] == "websocket":
                return await send({"type": "websocket.close", "code": 4403})
            return await PlainTextResponse("이 맥에서만 사용할 수 있습니다.", 403)(scope, receive, send)
        scope["voice_local_verified"] = True

        async def protected(message):
            if message["type"] == "http.response.start":
                message.setdefault("headers", []).extend([
                    # 대시보드 화면(/dash/)만 이 앱이 자기 화면에 끼운다 — 다른 사이트는 여전히 못 끼움(dash.py)
                    (b"content-security-policy", b"frame-ancestors 'self'" if scope["path"].startswith("/dash/") else b"frame-ancestors 'none'"),
                    (b"cross-origin-resource-policy", b"same-origin"),
                ])
            await send(message)
        return await self.app(scope, receive, protected)
