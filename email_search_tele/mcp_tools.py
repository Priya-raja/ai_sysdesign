# mcp_tools.py  — loads MCP servers from ./servers/ as LangChain tools
import sys
from pathlib import Path
from langchain_mcp_adapters.client import MultiServerMCPClient

ROOT = Path(__file__).parent.resolve()
SERVERS = ROOT / "servers"
PY_EXEC = sys.executable


def _server_config(script: str) -> dict:
    return {
        "command": PY_EXEC,
        "args": [str(SERVERS / script)],
        "transport": "stdio",
        "env": {"PYTHONUNBUFFERED": "1"},
    }


async def load_tools():
    client = MultiServerMCPClient(
        {
            "search": _server_config("mcp_server_search.py"),
            "google": _server_config("mcp_server_google.py"),
        }
    )
    tools = await client.get_tools()
    allowed = {"search", "fetch_content", "create_and_publish_sheet", "send_email"}
    picked = [t for t in tools if t.name in allowed]
    print(f"[mcp_tools] loaded {len(picked)} tools: {[t.name for t in picked]}")
    return picked