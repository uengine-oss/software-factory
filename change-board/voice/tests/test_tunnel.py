"""외부 접속(ngrok) 관리자 — 가짜 ngrok 으로 켜기 · 끄기 · 시간 초과 · 키 교체 · say 포트 미노출 · 남은 ngrok 정리."""
import asyncio
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from voicefront import tunnel as tunnel_mod
from voicefront.app import Front, create_app
from voicefront.tunnel import REMOTE_WHO, Tunnel, TunnelSettings, _ngrok_env, _pid_alive

FAKE = Path(__file__).parent / "fixtures" / "fake_ngrok.py"


@pytest.fixture
def fake_ngrok(tmp_path, monkeypatch):
    """가짜 ngrok 실행 파일(이름에 ngrok — 남은 것 정리가 명령줄을 확인한다)과 인자 기록 파일."""
    wrapper = tmp_path / "bin" / "fake-ngrok"
    wrapper.parent.mkdir()
    wrapper.write_text(f"#!/bin/sh\nexec {sys.executable} {FAKE} \"$@\"\n")
    wrapper.chmod(0o755)
    rec = tmp_path / "ngrok-args.jsonl"
    monkeypatch.setenv("FAKE_NGROK_ARGS", str(rec))
    monkeypatch.setenv("FAKE_NGROK_MODE", "ok")
    return wrapper, rec


def settings(bin_path, **kw) -> TunnelSettings:
    base = dict(ngrok_bin=str(bin_path), idle_secs=60, tick=0.05, start_timeout=5, ready_timeout=5)
    base.update(kw)
    return TunnelSettings(**base)


def make(cfg, bin_path, **kw):
    front = Front(cfg)
    front.tunnel.settings = settings(bin_path, **kw)
    app = create_app(front)
    return front, app


def local_client(app, host="127.0.0.1"):
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=(host, 50000)), base_url="http://127.0.0.1:7860")


def records(rec: Path) -> list[dict]:
    return [json.loads(x) for x in rec.read_text().splitlines()] if rec.exists() else []


async def wait_dead(pid: int, secs: float = 5) -> bool:
    for _ in range(int(secs / 0.05)):
        if not _pid_alive(pid):
            return True
        try:
            os.waitpid(pid, os.WNOHANG)
        except ChildProcessError:
            pass
        await asyncio.sleep(0.05)
    return not _pid_alive(pid)


async def test_open_exposes_only_remote_listener_and_close_stops_everything(cfg, fake_ngrok):
    wrapper, rec = fake_ngrok
    front, app = make(cfg, wrapper)
    t = front.tunnel
    async with local_client(app) as lc:
        r = await lc.get("/api/tunnel", headers={"X-Voice-Key": "k-test"})
        assert r.status_code == 200 and r.json()["state"] == "closed" and r.json()["can_open"] is True
        r = await lc.post("/api/tunnel/open", headers={"X-Voice-Key": "k-test"})
        st = r.json()
    assert st["state"] == "open", st
    key = st["link"].split("#k=", 1)[1]
    assert key and key != "k-test" and st["link"].startswith(st["url"])
    assert st["qr"].startswith("data:image/svg+xml") and st["remaining"] > 50
    # 내보낸 것은 외부 전용 서버 포트 하나 — say 큐 · 로컬 화면 포트가 아님
    args = records(rec)[0]["args"]
    assert args[:2] == ["http", f"http://127.0.0.1:{t.remote_port}"] and "--inspect=false" in args
    joined = " ".join(args)
    assert f":{cfg.say_port}" not in joined and f":{cfg.port}" not in joined
    assert t.remote_port not in (cfg.port, cfg.say_port)
    # ngrok 에는 앞단 비밀값을 물려주지 않는다
    assert "VOICE_ACCESS_KEY" not in records(rec)[0]["env"] and "OPENAI_API_KEY" not in records(rec)[0]["env"]
    pid = t.ngrok_pid
    pid_file = json.loads(t.pid_file.read_text())
    assert pid_file["ngrok_pid"] == pid and "url" not in pid_file and key not in t.pid_file.read_text()

    async with httpx.AsyncClient(base_url=st["url"]) as rc:
        assert (await rc.get("/")).status_code == 200  # 페이지
        w = await rc.get("/api/whoami", headers={"X-Voice-Key": key})
        assert w.status_code == 200 and w.json()["who"] == REMOTE_WHO
        assert (await rc.get("/api/whoami", headers={"X-Voice-Key": "k-test"})).status_code == 401  # 로컬 키는 밖에서 안 됨
        assert (await rc.post("/api/tunnel/open", headers={"X-Voice-Key": key})).status_code == 403  # 켜기는 밖에서 안 됨
        assert (await rc.post("/say", json={"text": "밖에서 지어낸 알림"})).status_code in (404, 405)  # say 큐 없음
        s = (await rc.get("/api/tunnel", headers={"X-Voice-Key": key})).json()
        assert s["remote"] is True and s["state"] == "open" and "link" not in s and "url" not in s and "qr" not in s
    async with local_client(app) as lc:
        assert (await lc.get("/api/whoami", headers={"X-Voice-Key": key})).status_code == 401  # 외부 키는 로컬에서 안 됨

        r = await lc.post("/api/tunnel/close", headers={"X-Voice-Key": "k-test"})
        assert r.json()["state"] == "closed" and r.json()["closed_reason"] == "manual"
    assert await wait_dead(pid)
    assert not t.pid_file.exists()
    with pytest.raises(httpx.ConnectError):
        async with httpx.AsyncClient(base_url=st["url"]) as rc:
            await rc.get("/api/health")


async def test_reopen_rotates_key_and_old_key_fails(cfg, fake_ngrok):
    wrapper, _ = fake_ngrok
    front, app = make(cfg, wrapper)
    first = await front.tunnel.open()
    k1 = first["link"].split("#k=")[1]
    await front.tunnel.close()
    second = await front.tunnel.open()
    k2 = second["link"].split("#k=")[1]
    assert k1 != k2
    async with httpx.AsyncClient(base_url=second["url"]) as rc:
        assert (await rc.get("/api/whoami", headers={"X-Voice-Key": k1})).status_code == 401
        assert (await rc.get("/api/whoami", headers={"X-Voice-Key": k2})).status_code == 200
    # 이미 열려 있으면 다시 열어도 같은 키(새로 만들지 않음)
    again = await front.tunnel.open()
    assert again["link"] == second["link"]
    await front.tunnel.close()
    assert front.tunnel.key is None


async def test_open_only_from_this_mac(cfg, fake_ngrok):
    wrapper, _ = fake_ngrok
    _, app = make(cfg, wrapper)
    k = {"X-Voice-Key": "k-test"}
    async with local_client(app) as lc:
        for extra in ({"X-Forwarded-For": "203.0.113.5"}, {"Tailscale-User-Login": "me@example.invalid"}, {"Forwarded": "for=1.2.3.4"}):
            r = await lc.post("/api/tunnel/open", headers={**k, **extra})
            assert r.status_code == 403, extra
        assert (await lc.post("/api/tunnel/open")).status_code == 401  # 키 없이
    async with local_client(app, host="192.168.0.20") as other:
        assert (await other.post("/api/tunnel/open", headers=k)).status_code == 403


async def test_idle_timeout_closes_and_activity_extends(cfg, fake_ngrok):
    wrapper, _ = fake_ngrok
    front, _app = make(cfg, wrapper, idle_secs=0.6)
    st = await front.tunnel.open()
    key = st["link"].split("#k=")[1]
    pid = front.tunnel.ngrok_pid
    async with httpx.AsyncClient(base_url=st["url"]) as rc:
        for _ in range(4):  # 0.8초 동안 0.2초마다 요청 — 그동안은 닫히지 않는다
            await asyncio.sleep(0.2)
            assert (await rc.get("/api/whoami", headers={"X-Voice-Key": key})).status_code == 200
        assert front.tunnel.state == "open"
        # 상태 읽기(화면이 10초마다 부름)는 일로 세지 않는다 — 열어 둔 탭이 터널을 붙잡지 않음
        for _ in range(8):
            await asyncio.sleep(0.1)
            if front.tunnel.state != "open":
                break
            await rc.get("/api/tunnel", headers={"X-Voice-Key": key})
            # (board-embed) 늘 보이는 칸반의 저절로 다시 읽기(X-Voice-Auto: 1)도 일로 세지 않는다
            await rc.get("/api/board?view=kanban", headers={"X-Voice-Key": key, "X-Voice-Auto": "1"})
            # (weekly-briefing) 띄워 둔 주간 보고가 저절로 알리는 본 자리도
            await rc.post("/api/briefing/seen", headers={"X-Voice-Key": key, "X-Voice-Auto": "1"}, json={"edition": "2026-01-01", "scene": "", "level": "sum", "beat": 0})
    for _ in range(40):
        if front.tunnel.state == "closed":
            break
        await asyncio.sleep(0.05)
    assert front.tunnel.state == "closed" and front.tunnel.closed_reason == "idle"
    assert await wait_dead(pid)


async def test_turning_the_page_of_the_report_is_activity(cfg, fake_ngrok):
    """(weekly-briefing) 사람이 넘긴 본 자리는 일이다. 저절로 가는 머리글은 본 자리와 읽기에만 통한다."""
    wrapper, _ = fake_ngrok
    front, _app = make(cfg, wrapper, idle_secs=0.6)
    st = await front.tunnel.open()
    H = {"X-Voice-Key": st["link"].split("#k=")[1]}
    seen = []
    front.tunnel.touch, touch = lambda: seen.append(1), front.tunnel.touch
    async with httpx.AsyncClient(base_url=st["url"]) as rc:
        spot = {"edition": "2026-01-01", "scene": "", "level": "sum", "beat": 0}
        await rc.post("/api/briefing/seen", headers={**H, "X-Voice-Auto": "1"}, json=spot)
        assert seen == []
        await rc.post("/api/briefing/seen", headers=H, json=spot)
        assert len(seen) == 1
        await rc.post("/api/briefing/say", headers={**H, "X-Voice-Auto": "1"}, json={"text": ""})
        assert len(seen) == 2
    front.tunnel.touch = touch
    await front.tunnel.close()


async def test_remote_session_counts_as_activity_and_is_stopped_on_close(cfg, fake_ngrok):
    wrapper, _ = fake_ngrok
    front, _app = make(cfg, wrapper, idle_secs=0.3)

    class Rt:
        who, alive, stopped = REMOTE_WHO, True, False

        async def stop(self):
            self.stopped, self.alive = True, False

    rt = Rt()
    front.runtime = rt
    await front.tunnel.open()
    await asyncio.sleep(0.8)  # 외부 세션이 살아 있는 동안은 「일 있음」
    assert front.tunnel.state == "open"
    await front.tunnel.close()
    assert rt.stopped and front.runtime is None  # WebRTC 소리는 터널을 거치지 않으므로 세션을 끊는다

    local_rt = Rt()
    local_rt.who = "access-key"
    front.runtime = local_rt
    await front.tunnel.open()
    await front.tunnel.close()
    assert not local_rt.stopped and front.runtime is local_rt  # 이 맥의 세션은 그대로


async def test_ngrok_errors_are_reported_and_nothing_is_left(cfg, fake_ngrok, monkeypatch):
    wrapper, rec = fake_ngrok
    front, _app = make(cfg, wrapper)
    monkeypatch.setenv("FAKE_NGROK_MODE", "error108")
    st = await front.tunnel.open()
    assert st["state"] == "closed" and "ERR_NGROK_108" in st["error"] and "동시에" in st["error"]
    assert front.tunnel.remote_port is None and front.tunnel.ngrok_pid is None
    pid = records(rec)[-1]["pid"]
    assert await wait_dead(pid)

    monkeypatch.setenv("FAKE_NGROK_MODE", "hang")
    front.tunnel.settings.start_timeout = 0.6
    st = await front.tunnel.open()
    assert st["state"] == "closed" and "시간 초과" in st["error"]
    assert await wait_dead(records(rec)[-1]["pid"])

    front.tunnel.settings.ngrok_bin = str(Path(wrapper).parent / "없는-ngrok")
    st = await front.tunnel.open()
    assert st["state"] == "closed" and "설치" in st["error"]
    assert front.tunnel.status(local=True)["can_open"] is False


async def test_ngrok_exit_closes_tunnel(cfg, fake_ngrok, monkeypatch):
    wrapper, _ = fake_ngrok
    front, _app = make(cfg, wrapper)
    monkeypatch.setenv("FAKE_NGROK_MODE", "die")
    monkeypatch.setenv("FAKE_NGROK_DIE_AFTER", "0.4")
    st = await front.tunnel.open()
    assert st["state"] == "open"
    for _ in range(60):
        if front.tunnel.state == "closed":
            break
        await asyncio.sleep(0.05)
    assert front.tunnel.state == "closed" and front.tunnel.closed_reason == "ngrok-exited"


async def test_remote_close_button(cfg, fake_ngrok):
    wrapper, _ = fake_ngrok
    front, _app = make(cfg, wrapper)
    st = await front.tunnel.open()
    key = st["link"].split("#k=")[1]
    async with httpx.AsyncClient(base_url=st["url"]) as rc:
        r = await rc.post("/api/tunnel/close", headers={"X-Voice-Key": key})
        assert r.status_code == 200 and r.json()["state"] == "closing"
    for _ in range(100):
        if front.tunnel.state == "closed":
            break
        await asyncio.sleep(0.05)
    assert front.tunnel.state == "closed" and front.tunnel.closed_reason == "remote"


def test_reap_orphan_kills_only_our_leftover(cfg, fake_ngrok, tmp_path):
    wrapper, _ = fake_ngrok
    t = Tunnel(cfg, settings=settings(wrapper))
    ours = subprocess.Popen([str(wrapper), "http", "http://127.0.0.1:65001"], stdout=subprocess.DEVNULL, env={**os.environ, "FAKE_NGROK_MODE": "hang"})
    other = subprocess.Popen([str(wrapper), "http", "http://127.0.0.1:65002"], stdout=subprocess.DEVNULL, env={**os.environ, "FAKE_NGROK_MODE": "hang"})
    dead = subprocess.Popen(["true"])
    dead.wait()
    try:
        time.sleep(0.3)
        t.pid_file.parent.mkdir(parents=True, exist_ok=True)
        t.pid_file.write_text(json.dumps({"front_pid": dead.pid, "ngrok_pid": ours.pid, "remote_port": 65001}))
        assert t.reap_orphan() == "killed"
        assert ours.wait(timeout=5) is not None
        assert other.poll() is None  # 다른 세션의 ngrok 은 그대로
        assert not t.pid_file.exists()
        # pid 가 다른 프로세스로 다시 쓰인 경우(명령줄의 포트가 다름) — 건드리지 않는다
        t.pid_file.write_text(json.dumps({"front_pid": dead.pid, "ngrok_pid": other.pid, "remote_port": 65001}))
        assert t.reap_orphan() == "not-ours"
        assert other.poll() is None
        # 기록을 남긴 앞단이 아직 살아 있으면 그 앞단 것
        t.pid_file.write_text(json.dumps({"front_pid": other.pid, "ngrok_pid": other.pid, "remote_port": 65002}))
        assert t.reap_orphan() is None and other.poll() is None
    finally:
        for p in (ours, other):
            if p.poll() is None:
                p.kill()
                p.wait()


def test_remote_delegate_setting(cfg, monkeypatch):
    t = Tunnel(cfg, settings=TunnelSettings(ngrok_bin="x"))
    assert t.tools_kw(REMOTE_WHO) is None  # 기본은 외부에서도 맡기기 허용
    t.settings.allow_delegate = False
    assert t.tools_kw(REMOTE_WHO) == {"allow_delegate": False}
    assert t.tools_kw("access-key") is None
    monkeypatch.setenv("VOICE_REMOTE_ALLOW_DELEGATE", "0")
    monkeypatch.setenv("VOICE_TUNNEL_IDLE_MINUTES", "5")
    monkeypatch.setenv("VOICE_STUN_URLS", "")
    s = TunnelSettings.from_env()
    assert s.allow_delegate is False and s.idle_secs == 300 and s.stun_urls == [] and s.ice_servers == []
    monkeypatch.delenv("VOICE_REMOTE_ALLOW_DELEGATE")
    monkeypatch.delenv("VOICE_STUN_URLS")
    s = TunnelSettings.from_env()
    assert s.allow_delegate is True and s.ice_servers == [{"urls": "stun:stun.l.google.com:19302"}]


async def test_delegate_refused_when_remote_delegate_off(cfg):
    from voicefront.board import Board
    from voicefront.inbox import VoiceInbox
    from voicefront.tools import FactoryTools, Session

    tools = FactoryTools(Board(cfg.state_dir, repos_file=cfg.repos_file), VoiceInbox(cfg.voice_inbox), Session(REMOTE_WHO),
                         allow_delegate=False, reply_wait_secs=0)
    rb = await tools.call("readback", {"text": "밀스톤 영상 다시 찍기", "heard": "밀스톤 영상 다시 찍어"})
    assert rb["ok"] is False and "외부 접속" in rb["say"] and "token" not in rb
    d = await tools.call("delegate", {"token": "rb-x", "user_reply": "응"})
    assert d["ok"] is False and d["receipt"] is None and d["code"] == "remote-off"
    assert not cfg.voice_inbox.exists()
    # 읽기는 그대로
    assert (await tools.call("status", {}))["ok"] is True


def test_ngrok_env_drops_secrets(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-should-not-pass")
    monkeypatch.setenv("VOICE_ACCESS_KEY", "local-key")
    monkeypatch.setenv("NGROK_CONFIG", "/tmp/x.yml")
    env = _ngrok_env()
    assert "OPENAI_API_KEY" not in env and "VOICE_ACCESS_KEY" not in env and env["NGROK_CONFIG"] == "/tmp/x.yml"


def test_mask_urls():
    assert tunnel_mod.mask_urls("failed https://abc.ngrok-free.app/x and wss://y.example/z") == "failed <주소> and <주소>"


def test_ws_ticket_single_use_and_bound_to_listener(cfg):
    now = [100.0]
    t = Tunnel(cfg, settings=TunnelSettings(ngrok_bin="x"), clock=lambda: now[0])
    a = t.issue_ticket("access-key", remote=False)
    assert t.take_ticket(a, remote=False) == "access-key"
    assert t.take_ticket(a, remote=False) is None  # 한 번만
    b = t.issue_ticket("access-key", remote=False)
    assert t.take_ticket(b, remote=True) is None  # 로컬에서 받은 표를 밖에서 못 씀
    c = t.issue_ticket("access-key", remote=False)
    now[0] += 31
    assert t.take_ticket(c, remote=False) is None  # 30초 지남
    d = t.issue_ticket(REMOTE_WHO, remote=True)
    assert t.take_ticket(d, remote=True) is None  # 터널이 닫혀 있으면 외부 표는 안 됨


def test_ws_route_rejects_bad_ticket_and_origin(cfg):
    front = Front(cfg)
    c = TestClient(create_app(front))
    from starlette.websockets import WebSocketDisconnect

    with pytest.raises(WebSocketDisconnect) as e:
        with c.websocket_connect("/api/ws?t=nope", headers={"origin": "http://testserver"}):
            pass
    assert e.value.code == 4401
    r = c.post("/api/ws-ticket", headers={"X-Voice-Key": "k-test"})
    assert r.status_code == 200 and r.json()["ticket"]
    assert c.post("/api/ws-ticket", headers={"X-Voice-Key": "wrong"}).status_code == 401
    with pytest.raises(WebSocketDisconnect) as e:
        with c.websocket_connect(f"/api/ws?t={r.json()['ticket']}", headers={"origin": "https://evil.example"}):
            pass
    assert e.value.code == 4401


async def test_websocket_audio_session_with_fake_engine(cfg, monkeypatch):
    """WebSocket 소리 길 — 표로 붙으면 같은 VoiceRuntime 세션이 열리고(한 번에 한 세션), 끊으면 닫힌다."""
    import threading

    import uvicorn
    import websockets

    front = Front(cfg)
    app = create_app(front)
    import socket as _s

    sock = _s.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning", lifespan="off"))
    server.capture_signals = tunnel_mod._Listener.capture_signals.__get__(server)
    task = asyncio.create_task(server.serve(sockets=[sock]))
    try:
        for _ in range(100):
            if server.started:
                break
            await asyncio.sleep(0.02)
        async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}") as c:
            ticket = (await c.post("/api/ws-ticket", headers={"X-Voice-Key": "k-test"})).json()["ticket"]
        async with websockets.connect(f"ws://127.0.0.1:{port}/api/ws?t={ticket}", origin=f"http://127.0.0.1:{port}") as ws:
            for _ in range(100):
                if front.runtime is not None and front.runtime.alive:
                    break
                await asyncio.sleep(0.05)
            assert front.runtime is not None and front.runtime.alive and front.runtime.who == "access-key"
            rt = front.runtime
        for _ in range(100):
            if not rt.alive:
                break
            await asyncio.sleep(0.05)
        assert rt.alive is False
    finally:
        server.should_exit = True
        await asyncio.wait_for(task, timeout=10)


@pytest.mark.parametrize("sig", ["TERM", "INT"])
def test_front_shutdown_closes_tunnel(cfg, fake_ngrok, tmp_path, sig):
    """앞단을 끄면(SIGTERM · Ctrl-C) 외부 접속도 닫는다 — uvicorn 이 다시 올린 신호로 곧바로 죽어 ngrok 이 남던 결함(12-19 실측)."""
    import signal as _signal
    import socket as _s
    import urllib.request

    wrapper, rec = fake_ngrok
    ports = []
    for _ in range(2):
        sk = _s.socket()
        sk.bind(("127.0.0.1", 0))
        ports.append(sk.getsockname()[1])
        sk.close()
    voice_dir = tmp_path / "voice-sd"
    env = {**os.environ, "CHANGEBOARD_STATE_DIR": str(cfg.state_dir), "VOICE_LOG_DIR": str(voice_dir), "VOICE_ACCESS_KEY": "k-sd", "VOICE_LOCAL_ONLY": "0",
           "VOICE_ENGINE": "fake", "VOICE_PORT": str(ports[0]), "VOICE_SAY_PORT": str(ports[1]), "VOICE_NGROK_BIN": str(wrapper)}
    bin_front = Path(__file__).resolve().parents[1] / "bin" / "voice-front"
    srv = subprocess.Popen([str(bin_front)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(150):
            try:
                _s.create_connection(("127.0.0.1", ports[0]), timeout=0.2).close()
                break
            except OSError:
                time.sleep(0.2)
        req = urllib.request.Request(f"http://127.0.0.1:{ports[0]}/api/tunnel/open", method="POST", headers={"X-Voice-Key": "k-sd"})
        st = json.loads(urllib.request.urlopen(req, timeout=20).read())
        assert st["state"] == "open"
        pid = records(rec)[-1]["pid"]
        assert (voice_dir / f"tunnel-{ports[0]}.json").exists()
        srv.send_signal(getattr(_signal, "SIG" + sig))
        assert srv.wait(20) == 0
        assert asyncio.run(wait_dead(pid)), "앞단을 껐는데 ngrok 이 남음"
        assert not (voice_dir / f"tunnel-{ports[0]}.json").exists()
    finally:
        if srv.poll() is None:
            srv.kill()


def test_cap_stun_wait_only_shortens_aioice_default():
    import aioice.ice as ice

    from voicefront.tunnel import cap_stun_wait

    fn = ice.Connection.get_component_candidates
    before = fn.__defaults__
    try:
        assert cap_stun_wait(2.0) is True
        assert fn.__defaults__[-1] == 2.0
    finally:
        fn.__defaults__ = before


async def test_double_open_while_opening_starts_one_ngrok(cfg, fake_ngrok):
    """여는 동안 또 누르면 앞 열기를 기다려 같은 주소 · 키 — ngrok 은 하나만."""
    wrapper, rec = fake_ngrok
    front, _app = make(cfg, wrapper)
    a, b = await asyncio.gather(front.tunnel.open(), front.tunnel.open())
    assert a["state"] == b["state"] == "open" and a["link"] == b["link"]
    assert len(records(rec)) == 1
    await front.tunnel.close()


async def test_unauthenticated_requests_do_not_keep_tunnel_open(cfg, fake_ngrok):
    """공개 주소만 아는 요청(키 없음 · 틀린 키 · 페이지 파일)은 「일」이 아니다 — 스캐너 · 봇이 터널을 열어 두지 못함."""
    wrapper, _ = fake_ngrok
    front, _app = make(cfg, wrapper, idle_secs=0.6)
    st = await front.tunnel.open()
    pid = front.tunnel.ngrok_pid
    async with httpx.AsyncClient(base_url=st["url"]) as rc:
        for _ in range(12):
            await asyncio.sleep(0.1)
            if front.tunnel.state != "open":
                break
            for req in (rc.get("/"), rc.get("/app.js"), rc.get("/api/whoami", headers={"X-Voice-Key": "wrong"}),
                        rc.get("/api/health"), rc.post("/api/ws-ticket")):
                try:
                    await req
                except httpx.HTTPError:
                    pass
    for _ in range(40):
        if front.tunnel.state == "closed":
            break
        await asyncio.sleep(0.05)
    assert front.tunnel.state == "closed" and front.tunnel.closed_reason == "idle"
    assert await wait_dead(pid)
