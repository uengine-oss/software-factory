#!/usr/bin/env python3
"""업로드 Chrome 의 굳은 탭 찾기 — connect_over_cdp 가 시간 초과로 끝날 때.

    python3 probe_targets.py [포트]     # 기본: 환경변수 CHROME_DEBUG_PORT

탭마다 웹소켓으로 1+1 을 계산시켜 답이 없는 탭(HANG)을 보여 준다. 그 탭의 웹소켓에 Page.reload 를 보낸 뒤 다시 올린다.
탭을 닫지는 않는다(다른 세션의 탭일 수 있다). websockets 패키지가 필요하다.
"""
import asyncio
import json
import os
import sys
import urllib.request

import websockets

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _port import debug_port  # noqa: E402

PORT = debug_port(sys.argv[1] if len(sys.argv) > 1 else None)


async def probe(t):
    try:
        async with websockets.connect(t["webSocketDebuggerUrl"], max_size=None, open_timeout=5) as ws:
            await ws.send(json.dumps({"id": 1, "method": "Runtime.evaluate", "params": {"expression": "1+1"}}))
            await asyncio.wait_for(ws.recv(), 5)
            return "ok"
    except Exception as e:  # noqa: BLE001
        return "HANG " + type(e).__name__


async def main():
    d = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list", timeout=10))
    rs = await asyncio.gather(*[probe(t) for t in d])
    for t, r in zip(d, rs):
        if r != "ok":
            print(r, t["type"], t["id"][:8], t["url"][:80])
    print("done", len(d))


asyncio.run(main())
