"""공장 MCP(stdio) — 음성 앞단 안의 도구와 같은 것을 다른 MCP 클라이언트(측정 틀 · 다른 앞단 · 점검)에 내보낸다.

  voice/bin/factory-mcp        (= .venv/bin/python -m voicefront.mcp_server)

- 읽기 12개(상태 · 목록 · 자세히 · 승인 · 사건 · 에이전트 · 찾기 · 문서 · 끝난 것 · 조사 · 가치 · 기다림) + ask_orchestrator + readback · delegate. delegate 는 앞단처럼 「되읽기 뒤 사람 말」을 직접 들을 수 없으므로
  user_reply(되읽기에 사람이 한 답, 받아쓴 그대로)를 꼭 받는다.
- 누가: "mcp:" + VOICE_MCP_WHO(기본 "mcp:mcp"). user_reply 는 부르는 쪽이 채우므로 사람의 확인이 보장되지 않는다 —
  오케스트레이터는 「누가」가 mcp: 로 시작하는 줄을 사람의 요청으로 보지 않는다.
- 비밀값 · .env 는 어떤 도구도 돌려주지 않는다(경로 인자 없음).
"""
from __future__ import annotations

import asyncio
import os

from mcp.server.mcpserver import MCPServer

from . import config as config_mod, wsenv
from .board import Board
from .inbox import VoiceInbox
from .prompts import BACKEND_INSTRUCTIONS
from .tools import TOOL_SPECS, FactoryTools, Session

MCP_WHO_PREFIX = "mcp:"


def build_server(cfg=None, who: str | None = None) -> tuple[MCPServer, FactoryTools]:
    if cfg is None:
        wsenv.apply()
        cfg = config_mod.load("fake")
    # 「누가」 앞에 mcp: 를 붙인다 — 사람의 음성 확인이 구조로 보장되지 않는 줄이라 오케스트레이터가 PO 요청으로 보지 않게.
    session = Session(MCP_WHO_PREFIX + (who or os.environ.get("VOICE_MCP_WHO") or "mcp"))
    tools = FactoryTools(Board(cfg.state_dir, repos_file=cfg.repos_file), VoiceInbox(cfg.voice_inbox), session, reply_wait_secs=0)
    mcp = MCPServer(name="factory", instructions=BACKEND_INSTRUCTIONS)

    @mcp.tool(name="status", description=TOOL_SPECS["status"]["description"])
    async def status() -> dict:
        return await tools.call("status")

    @mcp.tool(name="list_changes", description=TOOL_SPECS["list_changes"]["description"])
    async def list_changes(stage: str = "", repo: str = "", limit: int = 15) -> dict:
        return await tools.call("list_changes", {"stage": stage, "repo": repo, "limit": limit})

    @mcp.tool(name="change_detail", description=TOOL_SPECS["change_detail"]["description"])
    async def change_detail(key: str) -> dict:
        return await tools.call("change_detail", {"key": key})

    @mcp.tool(name="asks", description=TOOL_SPECS["asks"]["description"])
    async def asks(include_done: bool = False) -> dict:
        return await tools.call("asks", {"include_done": include_done})

    @mcp.tool(name="values", description=TOOL_SPECS["values"]["description"])
    async def values() -> dict:
        return await tools.call("values")

    @mcp.tool(name="waits", description=TOOL_SPECS["waits"]["description"])
    async def waits() -> dict:
        return await tools.call("waits")

    @mcp.tool(name="recent_events", description=TOOL_SPECS["recent_events"]["description"])
    async def recent_events(limit: int = 15) -> dict:
        return await tools.call("recent_events", {"limit": limit})

    @mcp.tool(name="running_agents", description=TOOL_SPECS["running_agents"]["description"])
    async def running_agents() -> dict:
        return await tools.call("running_agents")

    @mcp.tool(name="search_changes", description=TOOL_SPECS["search_changes"]["description"])
    async def search_changes(query: str, include_closed: bool = True, limit: int = 10) -> dict:
        return await tools.call("search_changes", {"query": query, "include_closed": include_closed, "limit": limit})

    @mcp.tool(name="change_doc", description=TOOL_SPECS["change_doc"]["description"])
    async def change_doc(key: str, doc: str = "design", section: str = "") -> dict:
        return await tools.call("change_doc", {"key": key, "doc": doc, "section": section})

    @mcp.tool(name="recent_done", description=TOOL_SPECS["recent_done"]["description"])
    async def recent_done(days: int = 14, limit: int = 20) -> dict:
        return await tools.call("recent_done", {"days": days, "limit": limit})

    @mcp.tool(name="research_items", description=TOOL_SPECS["research_items"]["description"])
    async def research_items(limit: int = 10) -> dict:
        return await tools.call("research_items", {"limit": limit})

    @mcp.tool(name="ask_orchestrator", description=TOOL_SPECS["ask_orchestrator"]["description"])
    async def ask_orchestrator(question: str, heard: str = "") -> dict:
        return await tools.call("ask_orchestrator", {"question": question, "heard": heard})

    @mcp.tool(name="readback", description=TOOL_SPECS["readback"]["description"])
    async def readback(text: str, heard: str, added: str = "", cancel: bool = False) -> dict:
        return await tools.call("readback", {"text": text, "heard": heard, "added": added, "cancel": cancel})

    @mcp.tool(name="delegate", description=TOOL_SPECS["delegate"]["description"]
              + " (MCP) user_reply = 되읽기에 사람이 한 답을 받아쓴 그대로 — 비면 맡기지 않는다.")
    async def delegate(token: str, user_reply: str, text: str = "") -> dict:
        return await tools.delegate(token, text, user_reply)

    return mcp, tools


def main() -> None:
    mcp, _ = build_server(config_mod.load("fake"))
    asyncio.run(mcp.run_stdio_async())


if __name__ == "__main__":
    main()
