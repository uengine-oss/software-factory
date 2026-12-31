"""페이지 · 신호 서버 — 접속 키 + tailnet 신원으로 사람을 가린다."""
from fastapi.testclient import TestClient

from voicefront.app import Front, create_app


def client(cfg):
    return TestClient(create_app(Front(cfg)))


def test_key_is_required(cfg):
    c = client(cfg)
    assert c.get("/api/health").json() == {"ok": True}
    assert c.get("/api/whoami").status_code == 401
    assert c.get("/api/whoami", headers={"X-Voice-Key": "wrong"}).status_code == 401
    r = c.get("/api/whoami", headers={"X-Voice-Key": "k-test"})
    assert r.status_code == 200 and r.json()["who"] == "access-key" and r.json()["engine"] == "fake"
    assert "k-test" not in r.text
    assert c.post("/api/offer", json={"sdp": "x", "type": "offer"}).status_code == 401
    assert c.patch("/api/offer", json={"pc_id": "x", "candidates": []}).status_code == 401


def test_no_key_configured_refuses(cfg):
    cfg.access_key = ""
    assert client(cfg).get("/api/whoami", headers={"X-Voice-Key": ""}).status_code == 503


def test_tailnet_login_allow_list(cfg):
    cfg.allowed_logins = ["owner@example.invalid"]
    c = client(cfg)
    k = {"X-Voice-Key": "k-test"}
    assert c.get("/api/whoami", headers=k).status_code == 403
    assert c.get("/api/whoami", headers={**k, "Tailscale-User-Login": "other@example.invalid"}).status_code == 403
    r = c.get("/api/whoami", headers={**k, "Tailscale-User-Login": "Owner@Example.invalid"})
    assert r.status_code == 200 and r.json()["who"] == "owner@example.invalid"


def test_login_recorded_without_allow_list(cfg):
    r = client(cfg).get("/api/whoami", headers={"X-Voice-Key": "k-test", "Tailscale-User-Login": "me@example.invalid"})
    assert r.json()["who"] == "me@example.invalid"


def test_page_is_served(cfg):
    c = client(cfg)
    r = c.get("/")
    assert r.status_code == 200 and "<title>AI CTO 와 대화하기</title>" in r.text
    assert c.get("/manifest.webmanifest").status_code == 200
    assert c.get("/vendor/pipecat.js").status_code == 200


async def test_new_connection_closes_previous_session(cfg, monkeypatch):
    """한 번에 한 세션 — 새 연결이 오면 앞 세션을 닫는다(가짜 전송으로)."""
    import asyncio

    from pipecat.processors.frame_processor import FrameProcessor

    import voicefront.app as appmod

    class Pass(FrameProcessor):
        async def process_frame(self, frame, direction):
            await super().process_frame(frame, direction)
            await self.push_frame(frame, direction)

    class FakeTransport:
        def __init__(self, connection, params):
            self._i, self._o = Pass(), Pass()

        def input(self):
            return self._i

        def output(self):
            return self._o

        def event_handler(self, name):
            return lambda fn: fn

    monkeypatch.setattr(appmod, "SmallWebRTCTransport", FakeTransport)
    front = Front(cfg)
    await front.open_session(object(), "first@example.invalid")
    first = front.runtime
    for _ in range(50):
        if first.alive:
            break
        await asyncio.sleep(0.02)
    await front.open_session(object(), "second@example.invalid")
    second = front.runtime
    assert second is not first and second.who == "second@example.invalid"
    assert first.alive is False
    for _ in range(50):
        if second.alive:
            break
        await asyncio.sleep(0.02)
    assert await front.say({"id": "S-1", "text": "알림", "ref": "", "urgent": True}) == "session"
    await second.stop()
    assert await front.say({"id": "S-2", "text": "끊긴 뒤", "ref": "", "urgent": False}) == "queued"
