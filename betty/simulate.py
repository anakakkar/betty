"""Try Betty in the terminal without Twilio.

    python -m betty.simulate

Type `alex: bet Sam that the Jets win` to text as Alex. Commands:
    /tick         run the reminder job now
    /skip 3d      move the clock forward (m, h or d) and run the reminder job
    /quit
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from .conversation import Betty
from .db import Store
from .scheduler import run_due
from .sms import FakeSender

PEOPLE = {"alex": "+12125550101", "sam": "+12125550102", "jo": "+12125550103"}
NAMES = {v: k.title() for k, v in PEOPLE.items()}


def main() -> None:
    sender = FakeSender()
    betty = Betty(Store(":memory:"), sender, "America/New_York")
    now = datetime.now(timezone.utc)
    print(__doc__)
    print("People: " + ", ".join(f"{k} = {v}" for k, v in PEOPLE.items()))

    def flush() -> None:
        for msg in sender.sent:
            print(f"  Betty -> {NAMES.get(msg.to, msg.to)}: {msg.body}")
        sender.clear()

    while True:
        try:
            line = input(f"[{now.astimezone().strftime('%a %b %d %I:%M %p')}] > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not line:
            continue
        if line == "/quit":
            break
        if line == "/tick":
            run_due(betty, now)
        elif m := re.match(r"/skip\s+(\d+)\s*([mhd])", line):
            unit = {"m": "minutes", "h": "hours", "d": "days"}[m.group(2)]
            now += timedelta(**{unit: int(m.group(1))})
            run_due(betty, now)
        elif ":" in line and line.split(":", 1)[0].lower() in PEOPLE:
            who, body = line.split(":", 1)
            betty.handle(PEOPLE[who.lower()], body.strip(), now)
        else:
            print("  Start with a name, like  alex: bet")
        flush()


if __name__ == "__main__":
    main()
