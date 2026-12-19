# -*- coding: utf-8 -*-
"""온톨로지 제품의 MCP 클라이언트 (build / search 두 엔드포인트).

원본 회사에서는 온톨로지 스튜디오 에 붙여 썼다. 주소는 환경 변수로 준다.
  ONTOLOGY_BUILD_MCP_URL   예: http://127.0.0.1:<port>/mcp/.../build/
  ONTOLOGY_SEARCH_MCP_URL  예: http://127.0.0.1:<port>/mcp
"""
import json, os, urllib.request

def _env(name):
    v = os.environ.get(name)
    if not v:
        raise SystemExit(f"환경 변수 {name} 를 설정하세요 (온톨로지 제품의 MCP 주소).")
    return v

BUILD  = os.environ.get("ONTOLOGY_BUILD_MCP_URL")
SEARCH = os.environ.get("ONTOLOGY_SEARCH_MCP_URL")

class MCP:
    def __init__(self, url=None, timeout=300):
        self.url, self.timeout, self.sid = url or _env("ONTOLOGY_BUILD_MCP_URL"), timeout, None
        self._init()
    def _post(self, payload, extra=None):
        h = {"Content-Type":"application/json","Accept":"application/json, text/event-stream"}
        if self.sid: h["mcp-session-id"] = self.sid
        if extra: h.update(extra)
        r = urllib.request.urlopen(urllib.request.Request(self.url, json.dumps(payload).encode(), h),
                                   timeout=self.timeout)
        self.sid = r.headers.get("mcp-session-id") or self.sid
        out = r.read().decode(); data = None
        for line in out.splitlines():
            if line.startswith("data: "): data = json.loads(line[6:])
        return data if data is not None else (json.loads(out) if out.strip() else None)
    def _init(self):
        self._post({"jsonrpc":"2.0","id":1,"method":"initialize",
                    "params":{"protocolVersion":"2024-11-05","capabilities":{},
                              "clientInfo":{"name":"rnd-demo","version":"1"}}})
        self._post({"jsonrpc":"2.0","method":"notifications/initialized"})
    def call(self, _tool, **args):
        d = self._post({"jsonrpc":"2.0","id":2,"method":"tools/call",
                        "params":{"name":_tool,"arguments":args}})
        if d and "error" in d: raise RuntimeError(f"{_tool}: {d['error']}")
        parts = [c.get("text","") for c in d.get("result",{}).get("content",[])]
        txt = "\n".join(parts)
        try: return json.loads(txt)
        except Exception: return txt
    def tools(self):
        d = self._post({"jsonrpc":"2.0","id":3,"method":"tools/list","params":{}})
        return [t["name"] for t in d["result"]["tools"]]
