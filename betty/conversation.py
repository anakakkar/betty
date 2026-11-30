"""Betty's text conversations: setting up a bet, accepting it, and settling up."""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Optional

from . import db
from .db import Bet, Store
from .parsing import (
    DEFAULT_DEADLINE_TIME,
    DEFAULT_RESOLVE_TIME,
    format_when,
    normalize_phone,
    parse_when,
)
from .sms import Sender

# Twilio and US carriers treat these as opt-out / opt-in keywords and answer them on their own.
# (CANCEL is one of them, which is why Betty uses DROP to call off a bet.)
OPT_OUT_WORDS = {"STOP", "STOPALL", "UNSUBSCRIBE", "CANCEL", "END", "QUIT", "OPTOUT", "REVOKE"}
OPT_IN_WORDS = {"START", "UNSTOP"}

HELP_TEXT = (
    "Betty helps friends track friendly challenges and reminds them to settle up. "
    "Text BET to start one, BETS to see yours, PAID once you've settled, DROP to call one off "
    "before it's accepted. Msg & data rates may apply. Reply STOP to opt out."
)

OPT_IN_TEXT = (
    "You're subscribed. Text BET to start a friendly challenge. "
    "Msg & data rates may apply. Reply HELP for help, STOP to opt out."
)

# Every text starts with this, so people always know who is texting them.
PREFIX = "Betty: "

_NUMBER = re.compile(r"#?\s*(\d+)\s*$")
_BET_START = re.compile(r"^\s*(new\s+)?bet\b[\s:,-]*", re.IGNORECASE)

# Draft steps, in order
STEP_NAME = "name"
STEP_DESCRIPTION = "description"
STEP_FRIEND = "friend"
STEP_STAKES = "stakes"
STEP_DEADLINE = "deadline"
STEP_RESOLVE = "resolve"
STEP_CONFIRM = "confirm"

# After the resolution date, remind again this many days later, then stop.
FOLLOW_UP_DAYS = (2, 7)


class Betty:
    def __init__(self, store: Store, sender: Sender, tz_name: str):
        self.store = store
        self.sender = sender
        self.tz = tz_name

    # Sending

    def send(self, to: str, body: str) -> None:
        if self.store.is_opted_out(to):
            return
        if not body.startswith(PREFIX):
            body = PREFIX + body
        self.sender.send(to, body)

    def when(self, dt: datetime) -> str:
        return format_when(dt, self.tz)

    def name(self, phone: str) -> str:
        return self.store.display_name(phone)

    # Incoming texts

    def handle(self, phone: str, body: str, now: datetime) -> None:
        body = (body or "").strip()
        user = self.store.ensure_user(phone, now)
        words = body.split()
        command = words[0].upper().strip(".!") if words else ""

        if command in OPT_OUT_WORDS and len(words) == 1:
            self.store.set_opted_out(phone, True)
            self.store.delete_draft(phone)
            return  # the carrier / Twilio sends the opt-out confirmation
        if command in OPT_IN_WORDS and len(words) == 1:
            self.store.set_opted_out(phone, False)
            self.send(phone, OPT_IN_TEXT)
            return
        if user["opted_out"]:
            # Texting in again means they want to use Betty.
            self.store.set_opted_out(phone, False)

        if command in {"HELP", "INFO"} and len(words) == 1:
            self.send(phone, HELP_TEXT)
            return
        if command == "BETS" and len(words) == 1:
            self.list_bets(phone, now)
            return
        if command == "DROP":
            self.drop(phone, body, now)
            return
        if _BET_START.match(body):
            self.start_draft(phone, _BET_START.sub("", body, count=1), now)
            return

        draft = self.store.get_draft(phone)
        if draft:
            step, data = draft
            self.continue_draft(phone, step, data, body, now)
            return

        if command in {"YES", "Y", "NO", "N"}:
            self.answer_invite(phone, command.startswith("Y"), body, now)
            return
        if command == "PAID":
            self.mark_paid(phone, body, now)
            return

        self.send(phone, "Hi, I'm Betty! " + HELP_TEXT)

    # Setting up a bet

    def start_draft(self, phone: str, rest: str, now: datetime) -> None:
        restarting = self.store.get_draft(phone) is not None
        description = _clean_description(rest)
        data = {"description": description} if description else {}
        prefix = "Starting a new bet. " if restarting else ""
        self.advance(phone, data, now, prefix)

    def continue_draft(
        self, phone: str, step: str, data: dict, body: str, now: datetime
    ) -> None:
        if step == STEP_NAME:
            name = body.strip()[:40]
            if not name:
                self.send(phone, "What's your name?")
                return
            self.store.set_name(phone, name)
            self.advance(phone, data, now, f"Nice to meet you, {name}! ")

        elif step == STEP_DESCRIPTION:
            description = _clean_description(body)
            if not description:
                self.send(phone, "What's the bet? For example: the Jets win on Sunday")
                return
            data["description"] = description
            self.advance(phone, data, now)

        elif step == STEP_FRIEND:
            match = re.search(r"\+?[\d().\-\s]{10,}", body)
            friend = normalize_phone(match.group(0)) if match else None
            if not friend:
                self.send(
                    phone,
                    "I need their phone number, like: Sam 555-123-4567",
                )
                return
            if friend == phone:
                self.send(phone, "You can't bet yourself! Who's the friend? Send their number.")
                return
            friend_name = (body[: match.start()] + body[match.end():]).strip(" ,.-")[:40]
            self.store.ensure_user(friend, now)
            if friend_name and not self.store.get_user(friend)["name"]:
                self.store.set_name(friend, friend_name)
            data["friend"] = friend
            self.advance(phone, data, now)

        elif step == STEP_STAKES:
            stakes = body.strip()[:160]
            if not stakes:
                self.send(phone, "What are the stakes? Anything goes: loser buys dinner, has to plan a date...")
                return
            data["stakes"] = stakes
            self.advance(phone, data, now)

        elif step == STEP_DEADLINE:
            deadline = parse_when(body, now, self.tz, DEFAULT_DEADLINE_TIME)
            if not deadline:
                self.send(phone, "I didn't get that date. Try something like: Saturday 9pm, or Dec 15")
                return
            if deadline <= now:
                self.send(phone, "That's already passed. When should the betting close?")
                return
            data["deadline"] = db.to_db(deadline)
            self.advance(phone, data, now)

        elif step == STEP_RESOLVE:
            resolve = parse_when(body, now, self.tz, DEFAULT_RESOLVE_TIME)
            if not resolve:
                self.send(phone, "I didn't get that date. Try something like: Sunday 8pm, or Dec 20")
                return
            deadline = db.from_db(data["deadline"])
            if resolve < deadline:
                self.send(
                    phone,
                    f"The result date has to be after betting closes ({self.when(deadline)}). "
                    "When will you know who won?",
                )
                return
            data["resolve"] = db.to_db(resolve)
            self.advance(phone, data, now)

        elif step == STEP_CONFIRM:
            answer = body.strip().upper().strip(".!")
            if answer in {"YES", "Y"}:
                self.create_bet(phone, data, now)
            elif answer in {"NO", "N"}:
                self.store.delete_draft(phone)
                self.send(phone, "OK, scrapped it. Text BET to start over.")
            else:
                self.send(phone, "Reply YES to send the bet, or NO to scrap it.")

    def advance(self, phone: str, data: dict, now: datetime, prefix: str = "") -> None:
        """Save the draft and ask for the next missing piece."""
        if not self.store.get_user(phone)["name"]:
            step, question = STEP_NAME, "First, what's your name? I'll tell your friend who's betting them."
        elif "description" not in data:
            step, question = STEP_DESCRIPTION, "What's the bet? For example: the Jets win on Sunday"
        elif "friend" not in data:
            step, question = STEP_FRIEND, "Who are you betting? Send their name and number, like: Sam 555-123-4567"
        elif "stakes" not in data:
            step, question = STEP_STAKES, "What are the stakes? Anything goes: loser buys dinner, has to plan a date..."
        elif "deadline" not in data:
            friend = self.name(data["friend"])
            step, question = STEP_DEADLINE, f"When does betting close? That's the last chance for {friend} to accept. (Like: Saturday 9pm)"
        elif "resolve" not in data:
            step, question = STEP_RESOLVE, "When will you know who won? I'll remind you both to settle up then. (Like: Sunday 8pm)"
        else:
            step, question = STEP_CONFIRM, self.summary(phone, data)
        self.store.save_draft(phone, step, data, now)
        self.send(phone, prefix + question)

    def summary(self, phone: str, data: dict) -> str:
        friend = self.name(data["friend"])
        return (
            f"Bet: {data['description']}. You vs {friend}. Stakes: {data['stakes']}. "
            f"{friend} has until {self.when(db.from_db(data['deadline']))} to accept. "
            f"Settle up: {self.when(db.from_db(data['resolve']))}. "
            f"Reply YES to send it to {friend}, or NO to scrap it."
        )

    def create_bet(self, phone: str, data: dict, now: datetime) -> None:
        deadline = db.from_db(data["deadline"])
        if deadline <= now:
            self.store.save_draft(phone, STEP_DEADLINE, {k: v for k, v in data.items() if k not in ("deadline", "resolve")}, now)
            self.send(phone, "The betting deadline has passed while we were setting up. When should betting close?")
            return
        bet = self.store.create_bet(
            creator_phone=phone,
            opponent_phone=data["friend"],
            description=data["description"],
            stakes=data["stakes"],
            deadline_at=deadline,
            resolve_at=db.from_db(data["resolve"]),
            now=now,
        )
        self.store.delete_draft(phone)
        friend = self.name(bet.opponent_phone)
        self.send(
            phone,
            f"Sent! Bet #{bet.id} is waiting for {friend} to accept. I'll let you know.",
        )
        self.send_invite(bet, now)

    def send_invite(self, bet: Bet, now: datetime) -> None:
        # The friend never texted Betty, so this one invitation must say who it's from, ask
        # for consent, and explain opting out. Betty texts them again only if they reply.
        creator = self.name(bet.creator_phone)
        self.send(
            bet.opponent_phone,
            f"{creator} invited you to a friendly challenge: {bet.description}. "
            f"Stakes: {bet.stakes}. Reply YES to join (you'll get a settle-up reminder) or NO "
            f"to pass by {self.when(bet.deadline_at)}. (Bet #{bet.id}) "
            "Msg & data rates may apply. Reply STOP to opt out.",
        )

    # Accepting or passing

    def answer_invite(self, phone: str, accept: bool, body: str, now: datetime) -> None:
        pending = [b for b in self.store.bets_for(phone, (db.PROPOSED,)) if b.opponent_phone == phone]
        verb = "YES" if accept else "NO"
        bet = self.pick(phone, pending, body, verb, "waiting for your answer")
        if not bet:
            return
        if bet.deadline_at <= now:
            self.expire(bet, now)
            return
        creator = self.name(bet.creator_phone)
        friend = self.name(phone)
        if accept:
            self.store.update_bet(bet.id, now, status=db.LOCKED)
            settle = self.when(bet.resolve_at)
            self.send(
                phone,
                f"You're on! Bet #{bet.id} with {creator}: {bet.description}. Stakes: {bet.stakes}. "
                f"I'll text you both on {settle} to settle up.",
            )
            self.send(
                bet.creator_phone,
                f"{friend} accepted bet #{bet.id}: {bet.description}. Stakes: {bet.stakes}. "
                f"I'll text you both on {settle} to settle up.",
            )
        else:
            self.store.update_bet(bet.id, now, status=db.DECLINED)
            self.send(phone, f"Got it, you passed on bet #{bet.id}.")
            self.send(bet.creator_phone, f"{friend} passed on bet #{bet.id}: {bet.description}.")

    # Settling up

    def mark_paid(self, phone: str, body: str, now: datetime) -> None:
        settling = self.store.bets_for(phone, (db.SETTLING,))
        if not settling:
            locked = self.store.bets_for(phone, (db.LOCKED,))
            if locked:
                self.send(
                    phone,
                    "None of your bets are due yet. I'll text you when it's time to settle up. "
                    "Text BETS to see them.",
                )
            else:
                self.send(phone, "You don't have any bets to settle. Text BET to start one.")
            return
        bet = self.pick(phone, settling, body, "PAID", "waiting to be settled")
        if not bet:
            return
        self.store.update_bet(bet.id, now, status=db.SETTLED, next_reminder_at=None, settled_by=phone)
        other = bet.other_party(phone)
        self.send(phone, f"Bet #{bet.id} is settled. Thanks for playing fair!")
        self.send(
            other,
            f"{self.name(phone)} marked bet #{bet.id} ({bet.description}) as settled. All square!",
        )

    # Other commands

    def drop(self, phone: str, body: str, now: datetime) -> None:
        if self.store.get_draft(phone) and not _NUMBER.search(body):
            self.store.delete_draft(phone)
            self.send(phone, "OK, scrapped that bet. Text BET to start a new one.")
            return
        mine = [b for b in self.store.bets_for(phone, (db.PROPOSED,)) if b.creator_phone == phone]
        if not mine:
            self.send(
                phone,
                "You can only call off a bet you started that hasn't been accepted yet. "
                "Text BETS to see yours.",
            )
            return
        bet = self.pick(phone, mine, body, "DROP", "you can call off")
        if not bet:
            return
        self.store.update_bet(bet.id, now, status=db.CANCELLED)
        self.send(phone, f"Called off bet #{bet.id}.")
        # The friend never answered the invitation, so they get no further texts.

    def list_bets(self, phone: str, now: datetime) -> None:
        bets = self.store.bets_for(phone, db.OPEN_STATUSES)
        if not bets:
            self.send(phone, "You have no open bets. Text BET to start one.")
            return
        lines = []
        for bet in bets[:5]:
            other = self.name(bet.other_party(phone))
            if bet.status == db.PROPOSED and bet.opponent_phone == phone:
                state = f"reply YES {bet.id} or NO {bet.id} by {self.when(bet.deadline_at)}"
            elif bet.status == db.PROPOSED:
                state = f"waiting for {other} to accept"
            elif bet.status == db.LOCKED:
                state = f"on, settle up {self.when(bet.resolve_at)}"
            else:
                state = f"time to settle up, reply PAID {bet.id} when done"
            lines.append(f"#{bet.id} vs {other}: {bet.description} ({bet.stakes}), {state}")
        more = f"\n...and {len(bets) - 5} more" if len(bets) > 5 else ""
        self.send(phone, "Your bets:\n" + "\n".join(lines) + more)

    def pick(
        self, phone: str, bets: list[Bet], body: str, verb: str, what: str
    ) -> Optional[Bet]:
        """Choose which bet a reply like "YES" or "PAID 4" is about, or ask."""
        match = _NUMBER.search(body.strip()[len(verb):] if body.upper().startswith(verb) else body)
        if match:
            wanted = int(match.group(1))
            for bet in bets:
                if bet.id == wanted:
                    return bet
            numbers = ", ".join(f"#{b.id}" for b in bets) or "none"
            self.send(phone, f"Bet #{wanted} isn't one {what}. Yours: {numbers}.")
            return None
        if len(bets) == 1:
            return bets[0]
        if not bets:
            self.send(phone, f"You don't have any bets {what}. Text BETS to see yours.")
            return None
        options = "; ".join(f"#{b.id} {b.description}" for b in bets[:5])
        self.send(phone, f"Which bet? Reply {verb} with its number, like {verb} {bets[0].id}. {options}")
        return None

    # Timed events, called by the scheduler

    def expire(self, bet: Bet, now: datetime) -> None:
        self.store.update_bet(bet.id, now, status=db.EXPIRED)
        friend = self.name(bet.opponent_phone)
        self.send(
            bet.creator_phone,
            f"{friend} didn't accept bet #{bet.id} ({bet.description}) in time, so it's off.",
        )
        # The friend never answered the invitation, so they get no further texts.

    def start_settling(self, bet: Bet, now: datetime) -> None:
        self.store.update_bet(
            bet.id,
            now,
            status=db.SETTLING,
            reminders_sent=0,
            next_reminder_at=_after_days(bet.resolve_at, FOLLOW_UP_DAYS[0]),
        )
        for phone in (bet.creator_phone, bet.opponent_phone):
            other = self.name(bet.other_party(phone))
            self.send(
                phone,
                f"Time to settle up! Bet #{bet.id} with {other}: {bet.description}. "
                f"Stakes: {bet.stakes}. Settle up, then reply PAID.",
            )

    def follow_up(self, bet: Bet, now: datetime) -> None:
        sent = bet.reminders_sent + 1
        last = sent >= len(FOLLOW_UP_DAYS)
        next_at = None if last else _after_days(bet.resolve_at, FOLLOW_UP_DAYS[sent])
        self.store.update_bet(bet.id, now, reminders_sent=sent, next_reminder_at=next_at)
        tail = " This is my last reminder." if last else ""
        for phone in (bet.creator_phone, bet.opponent_phone):
            other = self.name(bet.other_party(phone))
            self.send(
                phone,
                f"Reminder: bet #{bet.id} with {other} ({bet.description}) isn't settled yet. "
                f"Stakes: {bet.stakes}. Reply PAID once it's done.{tail} Reply STOP to opt out.",
            )


def _after_days(dt: datetime, days: int) -> datetime:
    return dt + timedelta(days=days)


def _clean_description(text: str) -> str:
    """Tidy the bet text. "Sam that the Jets win" becomes "the Jets win"."""
    text = text.strip().rstrip(".!?").strip()
    words = text.split()
    for i, word in enumerate(words[:4]):
        if word.lower() == "that" and i > 0:
            text = " ".join(words[i + 1:])
            break
    return text[:160]
