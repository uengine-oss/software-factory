"""공장 MCP(stdio) — 같은 도구를 MCP 로. bin/factory-mcp 를 하위 프로세스로 띄워 부른다."""
import json
import os
from pathlib import Path

from mcp import Client, StdioServerParameters

BIN = Path(__file__).resolve().parents[1] / "bin" / "factory-mcp"


def payload(res):
    if getattr(res, "structured_content", None):
        sc = res.structured_content
        return sc.get("result", sc) if isinstance(sc, dict) else sc
    return json.loads(res.content[0].text)


async def test_stdio_tools(state):
    env = {**os.environ, "CHANGEBOARD_STATE_DIR": str(state), "VOICE_MCP_WHO": "mcp-test"}
    async with Client(StdioServerParameters(command=str(BIN), env=env)) as c:
        names = sorted(t.name for t in (await c.list_tools()).tools)
        assert names == sorted(["status", "list_changes", "change_detail", "asks", "recent_events",
                                "running_agents", "search_changes", "change_doc", "recent_done", "research_items",
                                "values", "waits", "ask_orchestrator", "readback", "delegate"])
        st = payload(await c.call_tool("status", {}))
        assert st["open"] == 6
        rb = payload(await c.call_tool("readback", {"text": "영상 다시 찍기", "heard": "영상 다시 찍어"}))
        no = payload(await c.call_tool("delegate", {"token": rb["token"], "user_reply": ""}))
        assert no["ok"] is False
        ok = payload(await c.call_tool("delegate", {"token": rb["token"], "user_reply": "응"}))
        assert ok["ok"] is True and ok["receipt"] == ok["say"].split("접수 ")[1].rstrip(".")
    [line] = [json.loads(x) for x in (state / "voice-inbox.jsonl").read_text().splitlines()]
    assert line["who"] == "mcp:mcp-test" and line["id"] == ok["receipt"]  # 사람 확인이 보장되지 않는 줄 표시
