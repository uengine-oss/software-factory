import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from voicefront.app import Front, create_app, create_say_app
from voicefront.tunnel import TunnelError


@pytest.fixture
def local(cfg):
    cfg.local_only=True
    cfg.access_key=""
    return Front(cfg)


def browser(front, ip="127.0.0.1"):
    return TestClient(create_app(front), base_url="http://127.0.0.1:7860",
                      client=(ip,5555), headers={"X-Voice-Local":"1"})


def test_local(local):
    client=browser(local)
    assert client.get("/api/whoami").json()["localOnly"]
    assert client.get("/api/history").status_code==200
    assert client.post("/api/tunnel/open").status_code==403
    assert client.post("/api/tunnel/person-key").status_code==403
    assert browser(local,"192.0.2.3").get("/api/whoami").status_code==403
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/ws",headers={"origin":"https://example.org"}):
            pass


@pytest.mark.parametrize("headers",[
    {"host":"other.example:7860"}, {"origin":"http://localhost:9000"},
    {"x-forwarded-for":"127.0.0.1"}, {"tailscale-user-login":"someone"},
    {"sec-fetch-site":"cross-site"}, {"x-forwarded-proto":"https"},
])
def test_reject_external(local,headers):
    assert browser(local).get("/api/whoami",headers=headers).status_code==403


async def test_no_tunnel(local):
    with pytest.raises(TunnelError):
        await local.tunnel.open()


def test_say(local):
    c=TestClient(create_say_app(local),base_url="http://127.0.0.1:7861",client=("127.0.0.1",5555))
    assert c.get("/health").status_code==200
    assert c.post("/say",json={"text":"test"},headers={"origin":"https://example.org"}).status_code==403


def test_codex_only(local):
    local.cfg.codex_only=True
    local.modes.set("access-key","realtime")
    c=browser(local)
    assert c.get("/api/mode").json()["modes"]==["dictation"]
    assert c.get("/api/mode").json()["mode"]=="dictation"
    assert c.post("/api/mode",json={"mode":"realtime"}).status_code==403
    assert c.post("/api/dictation/send",json={"text":"연결 시험"}).status_code==200
    assert "연결 시험" in local.cfg.voice_inbox.read_text()


def test_site_mention_is_not_a_permission(local,monkeypatch):
    import json
    from voicefront import site_mentions
    local.cfg.codex_only=True
    items=[dict(customerName="가상정밀",siteName="1공장",siteId="ST-1000")]
    monkeypatch.setattr(site_mentions,"candidates",lambda cfg,who,text:items)
    c=browser(local)
    assert c.post("/api/dictation/send",json={"text":"가상정밀 1공장 OS는?"}).status_code==200
    items.append(dict(items[0],siteId="ST-1001",siteName="2공장"))
    assert c.post("/api/dictation/send",json={"text":"가상정밀 환경은?"}).status_code==200
    a,b=map(json.loads,local.cfg.voice_inbox.read_text().splitlines())
    assert a["siteId"]=="ST-1000" and b["siteCandidates"]==items and "siteId" not in b


def test_direct_inbox_with_optional_realtime(local):
    local.cfg.codex_direct = True
    c = browser(local)
    assert c.get("/api/whoami").json()["directInbox"]
    assert c.get("/api/mode").json()["modes"] == ["dictation", "realtime"]
    assert c.post("/api/mode", json={"mode":"realtime"}).json()["mode"] == "realtime"
    assert c.post("/api/mode", json={"mode":"dictation"}).json()["codexOnly"]
    assert c.post("/api/dictation/send", json={"text":"직접 전달"}).status_code == 200
    assert "직접 전달" in local.cfg.voice_inbox.read_text()
    assert c.post("/api/tunnel/open").status_code == 403
