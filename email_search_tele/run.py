# run.py
import os
import logging
from typing import Optional

from dotenv import load_dotenv
load_dotenv()

from langchain_core.messages import HumanMessage
from mcp_tools import load_tools
from graph import build_graph
import asyncio as _asyncio

logger = logging.getLogger("run")


async def run_agent(
    user_input: str,
    thread_id: Optional[str] = None,
    max_steps: Optional[int] = None,
    default_recipient: Optional[str] = None,
) -> str:
    max_steps = max_steps or int(os.getenv("AGENT_MAX_STEPS", "8"))

    tools = await load_tools()
    graph = build_graph(tools)

    enriched = user_input
    if default_recipient and default_recipient.lower() not in user_input.lower():
        enriched = (
            f"{user_input}\n\n"
            f"(If the user didn't specify a recipient email, use: {default_recipient})"
        )

    initial = {
        "messages": [HumanMessage(content=enriched)],
        "user_query": user_input,
        "step": 0,
        "max_steps": max_steps,
        "final_answer": None,
    }
    config = {
        "configurable": {"thread_id": thread_id or "default"},
        "recursion_limit": 50,
    }

    try:
        final_state = await _asyncio.wait_for(
            graph.ainvoke(initial, config=config),
            timeout=180,     # fail loudly after 3 minutes
        )
    except _asyncio.TimeoutError:
        logger.error("graph.ainvoke timed out after 180s")
        return "❌ Agent timed out after 180s (API slow or stuck). Try again."
    except Exception as e:
        logger.exception("graph.ainvoke failed")
        return f"❌ Agent error: {e}"

    return final_state.get("final_answer") or "[no result]"
