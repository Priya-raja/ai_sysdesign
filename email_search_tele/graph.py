# graph.py
import os
import logging
from typing import List

from langchain_core.messages import SystemMessage, HumanMessage

from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode
from langchain_openai import ChatOpenAI

from state import AgentState

logger = logging.getLogger("graph")

SYSTEM_PROMPT = """You are a precise tool-using agent.

TOOLS AVAILABLE:
  - search(query, max_results): DuckDuckGo web search -> list of results
  - fetch_content(url): fetch a webpage -> readable text
  - create_and_publish_sheet(title, values, make_public=true):
        create a Google Sheet, write rows, share via link.
        `values` MUST be a list of rows (list of lists). Each cell is a string.
        The FIRST row should be a header row.
        If content is long, split into multiple rows of <= 5000 chars.
        Returns {"spreadsheet_id": ..., "spreadsheet_url": ...}
  - send_email(to, subject, body_text):
        send an email via Gmail. Returns {"id": ...} on success.
  - If the user names a specific year or "current", only use a page that
     explicitly matches that year. Verify by checking the fetched text.      

WORKFLOW for "find X and email me / send it to Y":
  1. Call search(query=<what the user asked for>).
  2. Choose the most authoritative result (prefer official sites, Wikipedia,
     or the current year's page) and call fetch_content(url=...).
  3. Parse the data out of the returned text and build a compact table
     with a header row, e.g. ["Position","Driver","Team","Points"].
  4. Call create_and_publish_sheet(title=..., values=<table>, make_public=true).
  5. Call send_email(to=<user's address>, subject=..., body_text=<greeting + sheet URL>).
  6. Only after send_email succeeds, respond with:
        FINAL_ANSWER: <one-line summary including the sheet URL>

RULES:
  - Use ONLY the four tool names above. Never invent tools.
  - Never put pipe characters (|) inside string arguments.
  - If a tool returns {"status": "error"} or obvious failure, do NOT repeat the
    same call. Adapt the input or return FINAL_ANSWER describing the failure.
  - Do NOT stop after creating the sheet — emailing is part of the task.
  - Never fabricate URLs or IDs; quote only what the tool returned.
"""


def build_graph(tools: List):
    llm = ChatOpenAI(
    model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
    temperature=0,
    api_key=os.getenv("OPENAI_API_KEY"),
)
    llm_with_tools = llm.bind_tools(tools)

    async def planner(state: AgentState) -> dict:
        msgs = [SystemMessage(content=SYSTEM_PROMPT)] + list(state["messages"])

        if state["step"] >= state["max_steps"]:
            msgs.append(HumanMessage(
                content="Step limit reached. Return FINAL_ANSWER now with what you have."
            ))
            resp = await llm.ainvoke(msgs)
        else:
            resp = await llm_with_tools.ainvoke(msgs)

        final_answer = None
        if isinstance(resp.content, str):
            content = resp.content.strip()
            if content.startswith("FINAL_ANSWER:"):
                final_answer = content[len("FINAL_ANSWER:"):].strip()

        return {
            "messages": [resp],
            "step": state["step"] + 1,
            "final_answer": final_answer or state.get("final_answer"),
        }

    def should_continue(state: AgentState) -> str:
        if state.get("final_answer"):
            return "finalize"
        last = state["messages"][-1]
        if not getattr(last, "tool_calls", None):
            return "finalize"
        return "tools"

    def finalize(state: AgentState) -> dict:
        if state.get("final_answer"):
            return {"final_answer": state["final_answer"]}
        last = state["messages"][-1]
        content = last.content if isinstance(last.content, str) else str(last.content)
        return {"final_answer": content.strip() or "[no result]"}

    g = StateGraph(AgentState)
    g.add_node("planner", planner)
    g.add_node("tools", ToolNode(tools))
    g.add_node("finalize", finalize)

    g.add_edge(START, "planner")
    g.add_conditional_edges(
        "planner", should_continue, {"tools": "tools", "finalize": "finalize"}
    )
    g.add_edge("tools", "planner")
    g.add_edge("finalize", END)

    return g.compile()