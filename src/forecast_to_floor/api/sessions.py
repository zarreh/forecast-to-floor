"""Browser sessions for the analyst's conversations.

Each browser gets a random, HttpOnly session cookie. Its threads are stored under a hash of that
cookie plus the thread id the browser chose, so a thread id on its own opens nothing: another
browser asking for it reads an empty thread. There are no accounts; clearing cookies starts over.
The raw cookie never reaches the database, the logs or the traces, only its hash.
"""

from __future__ import annotations

import hashlib
import re
import secrets

from fastapi import HTTPException, Request, Response

from forecast_to_floor.settings import get_settings

COOKIE = "f2f_sid"
_SESSION = re.compile(r"^[A-Za-z0-9_-]{24,64}$")
_THREAD = re.compile(r"^[A-Za-z0-9-]{8,64}$")
#: Cookie lifetime when threads are kept forever (retention 0).
_FOREVER_DAYS = 365


def session_from(request: Request) -> str | None:
    """The request's session id, if it carries a well-formed one."""
    sid = request.cookies.get(COOKIE)
    return sid if sid and _SESSION.match(sid) else None


def new_session() -> str:
    return secrets.token_urlsafe(24)


def session_hash(sid: str) -> str:
    """A short, stable, one-way name for a session (used in thread keys and trace metadata)."""
    return hashlib.sha256(sid.encode()).hexdigest()[:24]


def thread_key(sid: str, thread_id: str) -> str:
    """Where a browser's thread lives in the checkpointer. Rejects malformed ids with 422."""
    if not _THREAD.match(thread_id):
        raise HTTPException(422, "Malformed thread id.")
    return f"{session_hash(sid)}:{thread_id}"


def remember(response: Response, sid: str) -> None:
    """Set (or refresh) the session cookie: it lives as long as the threads it unlocks."""
    s = get_settings()
    days = s.thread_retention_days if s.thread_retention_days > 0 else _FOREVER_DAYS
    response.set_cookie(
        COOKIE,
        sid,
        max_age=days * 86_400,
        httponly=True,
        samesite="lax",
        secure=s.cookie_secure,
        path="/api",
    )
