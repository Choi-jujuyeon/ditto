"""Durable reservations shared by the two opt-in public AI previews."""

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert

from core.config import Settings
from core.isolation import demo_scope
from db.models import AuditLog
from db.session import session_scope


def reserve(settings: Settings, per_request: int) -> int:
    # Keep the counter in the primary schema so resetting a demo cannot refill it.
    # The bounded secondary pool also lets a busy/unavailable DB fail closed.
    with demo_scope(False), session_scope(telemetry=True) as db:
        day = db.scalar(text("SELECT (CURRENT_TIMESTAMP AT TIME ZONE 'UTC')::date"))
        key = f"public_ai_budget_{day}"
        db.execute(insert(AuditLog).values(
            id=key, action="PUBLIC_AI_BUDGET", entity="public_demo",
            detail={"calls": 0, "reservedTokens": 0},
        ).on_conflict_do_nothing(index_elements=[AuditLog.id]))
        row = db.get_one(AuditLog, key, with_for_update=True)
        calls, tokens = row.detail["calls"], row.detail["reservedTokens"]
        amount = min(per_request, settings.demo_ai_daily_tokens - tokens)
        # Each preview uses an input count request followed by at most one generation.
        if calls + 2 > settings.demo_ai_daily_calls or amount < 17:
            return 0
        row.detail = {"calls": calls + 2, "reservedTokens": tokens + amount}
        return amount
