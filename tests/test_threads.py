import asyncio
import uuid

import pytest


@pytest.mark.db
def test_prune_deletes_only_threads_idle_past_retention() -> None:
    import psycopg
    from langchain.agents import create_agent
    from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
    from langchain_core.messages import AIMessage
    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
    from psycopg_pool import AsyncConnectionPool

    from forecast_to_floor.agent.threads import prune_threads, stale_threads
    from forecast_to_floor.settings import get_settings

    url = get_settings().database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    schema = f"test_threads_{uuid.uuid4().hex[:8]}"
    opts = f"-c search_path={schema}"

    async def run() -> tuple[list[str], int, list[str]]:
        kwargs = {"autocommit": True, "prepare_threshold": 0, "options": opts}
        async with AsyncConnectionPool(url, kwargs=kwargs, open=False) as pool:
            saver = AsyncPostgresSaver(pool)  # type: ignore[arg-type]
            await saver.setup()
            model = GenericFakeChatModel(messages=iter([AIMessage("a"), AIMessage("b")]))
            graph = create_agent(model, tools=[], checkpointer=saver)
            for thread in ("old", "new"):
                config = {"configurable": {"thread_id": thread}}
                await graph.ainvoke({"messages": [("user", "hi")]}, config)  # type: ignore[arg-type]
            async with pool.connection() as conn:
                await conn.execute(
                    "UPDATE checkpoints SET checkpoint = jsonb_set(checkpoint, '{ts}', "
                    "to_jsonb((now() - interval '3 days')::text)) WHERE thread_id = 'old'"
                )
            with psycopg.connect(url, autocommit=True, options=opts) as conn:
                stale = stale_threads(conn, 1)
            deleted = await prune_threads(saver, 1)
            async with pool.connection() as conn:
                cur = await conn.execute(
                    "SELECT DISTINCT thread_id FROM checkpoints "
                    "UNION SELECT thread_id FROM checkpoint_writes ORDER BY 1"
                )
                left = [r[0] for r in await cur.fetchall()]
        return stale, deleted, left

    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(f"CREATE SCHEMA {schema}")
    try:
        stale, deleted, left = asyncio.run(run())
        assert stale == ["old"] and deleted == 1 and left == ["new"]
    finally:
        with psycopg.connect(url, autocommit=True) as conn:
            conn.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
