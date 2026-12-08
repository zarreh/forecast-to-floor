"""Agent endpoint: runs the Floor Analyst on the newest user message and streams AG-UI events."""

from __future__ import annotations

import re
import uuid
from collections.abc import AsyncIterator, Sequence
from typing import Any

from ag_ui.core import Context, RunAgentInput, TextInputContent, UserMessage
from ag_ui.encoder import EventEncoder
from ag_ui_langgraph import LangGraphAgent
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from langchain_core.runnables import RunnableConfig

from forecast_to_floor.agent.graph import PAGE_CONTEXT_KEY
from forecast_to_floor.api.ratelimit import client_ip
from forecast_to_floor.settings import get_settings

router = APIRouter(prefix="/api")

#: Limits on the dashboard context a client may attach (a hint for the model, not trusted input).
MAX_CONTEXT_ITEMS = 4
MAX_CONTEXT_ITEM_CHARS = 200
MAX_CONTEXT_CHARS = 600
_CONTROL = re.compile(r"[\x00-\x1f\x7f]+")


def page_context(context: Sequence[Context] | None) -> str | None:
    """One clean line describing what the user is viewing, from the AG-UI ``context`` items.

    Control characters are collapsed to spaces and every part is length-capped, so a client can't
    smuggle a long or multi-line instruction block into the system prompt.
    """
    parts: list[str] = []
    for item in list(context or [])[:MAX_CONTEXT_ITEMS]:
        value = " ".join(_CONTROL.sub(" ", str(item.value)).split())[:MAX_CONTEXT_ITEM_CHARS]
        if value:
            parts.append(value)
    line = "; ".join(parts)[:MAX_CONTEXT_CHARS].strip()
    return line or None


def _question_text(question: UserMessage) -> str:
    content = question.content
    if isinstance(content, str):
        return content
    if not all(isinstance(part, TextInputContent) for part in content):
        raise HTTPException(422, "Send text only.")
    return " ".join(part.text for part in content if isinstance(part, TextInputContent))


@router.post("/agent")
async def run_agent(body: RunAgentInput, request: Request) -> StreamingResponse:
    """Stream one answer. Only the newest user message is used; history lives server-side in
    the thread checkpoint, so a client cannot inject prior turns, tools or state. The AG-UI
    ``context`` (what the dashboard shows) is reduced to one capped line for this run only."""
    question = next((m for m in reversed(body.messages) if isinstance(m, UserMessage)), None)
    if question is None:
        raise HTTPException(422, "Send a user message.")
    text = _question_text(question).strip()
    max_chars = get_settings().agent_max_question_chars
    if not text or len(text) > max_chars:
        raise HTTPException(422, f"Questions must be 1-{max_chars} characters.")
    request.app.state.agent_limiter.check(client_ip(request))

    running: set[str] = request.app.state.running
    if body.thread_id in running:
        raise HTTPException(409, "This conversation is still answering; wait for it to finish.")

    graph = request.app.state.graph
    configurable: dict[str, Any] = {"thread_id": body.thread_id}
    if ctx := page_context(body.context):
        configurable[PAGE_CONTEXT_KEY] = ctx
    config: RunnableConfig = {"configurable": configurable, "recursion_limit": 40}
    stored = {m.id for m in (await graph.aget_state(config)).values.get("messages", [])}
    msg_id = question.id if question.id not in stored else str(uuid.uuid4())
    clean = body.model_copy(
        update={
            "messages": [UserMessage(id=msg_id, role="user", content=text)],
            "state": {},
            "tools": [],
            "context": [],
            "forwarded_props": {},
            "resume": None,
        }
    )
    agent = LangGraphAgent(name="floor_analyst", graph=graph, config=config, emit_raw_events=False)
    encoder = EventEncoder(accept=request.headers.get("accept", "text/event-stream"))
    running.add(body.thread_id)

    async def events() -> AsyncIterator[str]:
        try:
            async for event in agent.run(clean):
                yield encoder.encode(event)
        finally:
            running.discard(body.thread_id)

    return StreamingResponse(events(), media_type=encoder.get_content_type())


@router.get("/threads/{thread_id}")
async def thread_messages(thread_id: str, request: Request) -> list[dict[str, Any]]:
    """Messages of a thread (to restore a conversation after a page reload)."""
    graph = request.app.state.graph
    state = await graph.aget_state({"configurable": {"thread_id": thread_id}})
    out = []
    for m in state.values.get("messages", []):
        item: dict[str, Any] = {"id": m.id, "role": m.type, "content": m.content}
        if m.type == "ai" and getattr(m, "tool_calls", None):
            item["tool_calls"] = [
                {"id": c["id"], "name": c["name"], "args": c["args"]} for c in m.tool_calls
            ]
        if m.type == "tool":
            item["tool_call_id"] = m.tool_call_id
            item["name"] = m.name
        out.append(item)
    return out
