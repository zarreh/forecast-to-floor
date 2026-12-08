"""Retention for the analyst's conversations: threads untouched for N days are deleted.

A thread's last activity is its newest checkpoint's timestamp. Deletion goes through the
checkpointer's own ``delete_thread``, so checkpoints, blobs and writes all go.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

log = logging.getLogger(__name__)

STALE_SQL = """
    SELECT thread_id FROM checkpoints
    GROUP BY thread_id
    HAVING max((checkpoint->>'ts')::timestamptz) < now() - make_interval(days => %s)
"""


def stale_threads(conn: Any, days: int) -> list[str]:
    """Thread ids with no checkpoint in the last ``days`` days (a sync psycopg connection whose
    search path holds the checkpoint tables)."""
    return [row[0] for row in conn.execute(STALE_SQL, (days,)).fetchall()]


async def astale_threads(conn: Any, days: int) -> list[str]:
    cur = await conn.execute(STALE_SQL, (days,))
    return [row[0] for row in await cur.fetchall()]


async def prune_threads(saver: Any, days: int) -> int:
    """Delete the stale threads of an ``AsyncPostgresSaver``; returns how many went."""
    async with saver.conn.connection() as conn:
        stale = await astale_threads(conn, days)
    for thread_id in stale:
        await saver.adelete_thread(thread_id)
    return len(stale)


async def prune_forever(
    saver: Any, days: int, every_s: float = 3600, log: logging.Logger = log
) -> None:
    """Prune now and then every ``every_s`` seconds, until cancelled. Failures are logged, never
    fatal: a missed prune only means a thread lives an hour longer."""
    while True:
        try:
            n = await prune_threads(saver, days)
            if n:
                log.info("Deleted %d conversation(s) idle for more than %d day(s)", n, days)
        except Exception:
            log.warning("Pruning conversations failed", exc_info=True)
        await asyncio.sleep(every_s)
