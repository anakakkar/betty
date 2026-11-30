"""Sending texts. TwilioSender sends real SMS; the others are for local use and tests."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Protocol

log = logging.getLogger("betty.sms")


@dataclass(frozen=True)
class Outgoing:
    to: str
    body: str


class Sender(Protocol):
    def send(self, to: str, body: str) -> None: ...


class TwilioSender:
    def __init__(self, account_sid: str, auth_token: str, from_number: str):
        from twilio.rest import Client

        self.client = Client(account_sid, auth_token)
        self.from_number = from_number

    def send(self, to: str, body: str) -> None:
        # A failed send (an unverified number on a trial account, a carrier block...) is
        # logged, not raised, so one bad recipient never breaks a reply to someone else.
        try:
            message = self.client.messages.create(to=to, from_=self.from_number, body=body)
            log.info("Sent SMS %s to %s", message.sid, to)
        except Exception as exc:
            log.error("Could not send SMS to %s: %s", to, exc)


class ConsoleSender:
    """Prints texts instead of sending them. Used when no Twilio credentials are set."""

    def send(self, to: str, body: str) -> None:
        log.info("SMS to %s: %s", to, body)
        print(f"--> {to}: {body}")


@dataclass
class FakeSender:
    """Records texts so tests can check them."""

    sent: list[Outgoing] = field(default_factory=list)

    def send(self, to: str, body: str) -> None:
        self.sent.append(Outgoing(to, body))

    def to(self, phone: str) -> list[str]:
        return [m.body for m in self.sent if m.to == phone]

    def clear(self) -> None:
        self.sent.clear()
