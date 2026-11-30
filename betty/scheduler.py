"""The reminder job: closes expired invites, starts settle-up texts and sends follow-ups.

Run it every minute, either inside the web server (BETTY_RUN_SCHEDULER=1) or from cron:
    python -m betty.scheduler
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from . import db
from .conversation import Betty

log = logging.getLogger("betty.scheduler")


def run_due(betty: Betty, now: datetime) -> int:
    """Handle everything that is due at `now`. Returns how many bets were touched."""
    touched = 0
    for bet in betty.store.bets_with_status(db.PROPOSED):
        if bet.deadline_at <= now:
            betty.expire(bet, now)
            touched += 1
    for bet in betty.store.bets_with_status(db.LOCKED):
        if bet.resolve_at <= now:
            betty.start_settling(bet, now)
            touched += 1
    for bet in betty.store.bets_with_status(db.SETTLING):
        if bet.next_reminder_at and bet.next_reminder_at <= now:
            betty.follow_up(bet, now)
            touched += 1
    return touched


def main() -> None:
    from .app import build_betty
    from .config import Config

    logging.basicConfig(level=logging.INFO)
    betty = build_betty(Config.from_env())
    count = run_due(betty, datetime.now(timezone.utc))
    log.info("Reminder job done: %d bet(s) updated", count)


if __name__ == "__main__":
    main()
