import json
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from langchain.agents import create_agent
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from forecast_to_floor.api import routes_agent
from forecast_to_floor.api.ratelimit import RateLimiter
from forecast_to_floor.api.sessions import COOKIE, session_hash, thread_key

THREAD = "0f3b5c1e-7a2d-4c6b-9e8f-1a2b3c4d5e6f"


def _app() -> FastAPI:
    replies = iter([AIMessage(f"answer {i}") for i in range(10)])
    app = FastAPI()
    app.include_router(routes_agent.router)
    app.state.graph = create_agent(
        GenericFakeChatModel(messages=replies), tools=[], checkpointer=InMemorySaver()
    )
    app.state.running = set()
    app.state.agent_limiter = RateLimiter(100, 1000, 10_000)
    return app


def _ask(client: TestClient, question: str, thread: str = THREAD) -> list[dict[str, Any]]:
    body = {
        "threadId": thread,
        "runId": "r1",
        "state": {},
        "messages": [{"id": f"m-{question}", "role": "user", "content": question}],
        "tools": [],
        "context": [],
        "forwardedProps": {},
    }
    r = client.post("/api/agent", json=body, headers={"Accept": "text/event-stream"})
    assert r.status_code == 200, r.text
    return [json.loads(line[5:]) for line in r.text.splitlines() if line.startswith("data:")]


def test_thread_key_hashes_the_session_and_checks_the_id() -> None:
    assert thread_key("s" * 32, THREAD) == f"{session_hash('s' * 32)}:{THREAD}"
    assert thread_key("s" * 32, THREAD) != thread_key("t" * 32, THREAD)
    assert "s" * 32 not in thread_key("s" * 32, THREAD)
    with pytest.raises(Exception, match="Malformed"):
        thread_key("s" * 32, "../../etc")


def test_a_thread_is_only_readable_by_the_browser_that_wrote_it() -> None:
    app = _app()
    alice, bob = TestClient(app), TestClient(app)

    events = _ask(alice, "How many warehouses?")
    assert alice.cookies.get(COOKIE)
    # The browser sees its own thread id in the stream, not the server's key.
    started = next(e for e in events if e["type"] == "RUN_STARTED")
    assert started["threadId"] == THREAD

    mine = alice.get(f"/api/threads/{THREAD}").json()
    assert [m["role"] for m in mine] == ["human", "ai"]
    # Same thread id from another browser: a new session, and nothing in it.
    assert bob.get(f"/api/threads/{THREAD}").json() == []
    assert bob.cookies.get(COOKIE) and bob.cookies.get(COOKIE) != alice.cookies.get(COOKIE)
    # Bob writing to "the same" thread id doesn't touch Alice's.
    _ask(bob, "Hello?")
    assert len(alice.get(f"/api/threads/{THREAD}").json()) == 2
    assert len(bob.get(f"/api/threads/{THREAD}").json()) == 2


def test_session_cookie_flags_and_malformed_ids() -> None:
    client = TestClient(_app())
    r = client.get(f"/api/threads/{THREAD}")
    cookie = r.headers["set-cookie"]
    assert f"{COOKIE}=" in cookie and "HttpOnly" in cookie and "Path=/api" in cookie
    assert "SameSite=lax" in cookie and "Max-Age=86400" in cookie
    assert client.get("/api/threads/not%20an%20id").status_code == 422
