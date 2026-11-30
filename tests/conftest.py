from datetime import datetime, timedelta, timezone

import pytest

from betty.conversation import Betty
from betty.db import Store
from betty.sms import FakeSender

ALEX = "+12125550101"
SAM = "+12125550102"
JO = "+12125550103"


class Clock:
    def __init__(self):
        # Monday Nov 30 2026, 3:00 PM in New York
        self.now = datetime(2026, 11, 30, 20, 0, tzinfo=timezone.utc)

    def advance(self, **kwargs):
        self.now += timedelta(**kwargs)


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def sender():
    return FakeSender()


@pytest.fixture
def betty(sender):
    store = Store(":memory:")
    yield Betty(store, sender, "America/New_York")
    store.close()


@pytest.fixture
def text(betty, clock, sender):
    """text(phone, body) sends a text to Betty and returns the replies to that phone."""

    def _text(phone, body):
        start = len(sender.sent)
        betty.handle(phone, body, clock.now)
        return [m.body for m in sender.sent[start:] if m.to == phone]

    return _text
