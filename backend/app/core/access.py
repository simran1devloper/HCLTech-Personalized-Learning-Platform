"""Account state behind a signed token: disabled, deleted and revoked accounts are rejected on every request.

Results are cached per process for a few seconds so ordinary requests do not each cost a query. A change made through the admin API takes
effect at once in the process that made it, and within ``CACHE_TTL_S`` in any other process."""
from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update

from app.core.exceptions import AppError
from app.infrastructure.database import tables as T
from app.infrastructure.database.session import get_database

CACHE_TTL_S = 10.0
SEEN_EVERY = timedelta(hours=1)
_lock = threading.Lock()
_cache: dict[str, tuple[float, tuple[str, int] | None]] = {}


class Unauthorized(AppError):
    status_code, code = 401, "unauthorized"


def invalidate(user_id: str | None = None) -> None:
    with _lock:
        if user_id is None:
            _cache.clear()
        else:
            _cache.pop(user_id, None)


def _load(user_id: str) -> tuple[str, int] | None:
    """(status, token_version), ('deleted', 0) for a deleted account, or None when this database holds no such account."""
    u, d = T.users, T.catalogue_deletions
    now = datetime.now(timezone.utc)
    with get_database().begin() as c:
        r = c.execute(select(u.c.status, u.c.token_version, u.c.last_seen_at).where(u.c.id == user_id)).first()
        if r is None:
            gone = c.execute(select(d.c.item_key).where(d.c.kind == "user", d.c.item_key == user_id)).first()
            return ("deleted", 0) if gone else None
        if r.status == "active" and (r.last_seen_at is None or now - r.last_seen_at > SEEN_EVERY):
            c.execute(update(u).where(u.c.id == user_id).values(last_seen_at=now))
    return r.status, int(r.token_version)


def ensure_account(payload: dict) -> str:
    """The user id of an already signature-checked token, if that account may still use it."""
    user_id = str(payload.get("sub") or "")
    if not user_id or payload.get("typ") == "quiz":      # a quiz token is not a sign-in
        raise Unauthorized("invalid token payload")
    now = time.monotonic()
    with _lock:
        hit = _cache.get(user_id)
    if hit and now - hit[0] < CACHE_TTL_S:
        state = hit[1]
    else:
        state = _load(user_id)
        with _lock:
            if len(_cache) > 10_000:
                _cache.clear()
            _cache[user_id] = (now, state)
    # None: the account lives elsewhere (legacy DB_BACKEND=supabase), so there is nothing to check here
    if state is not None and (state[0] != "active" or int(payload.get("ver", 0)) != state[1]):
        raise Unauthorized("this sign-in is no longer valid")
    return user_id
