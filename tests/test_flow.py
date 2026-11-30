from datetime import timedelta

from betty import db
from betty.scheduler import run_due

from .conftest import ALEX, JO, SAM


def make_bet(text, sender, deadline="Saturday 9pm", resolve="Sunday 8pm", stakes="loser buys dinner"):
    text(ALEX, "bet Sam that the Jets win Sunday")
    if "name" in (sender.to(ALEX)[-1]):
        text(ALEX, "Alex")
    text(ALEX, "Sam 212-555-0102")
    text(ALEX, stakes)
    text(ALEX, deadline)
    text(ALEX, resolve)
    return text(ALEX, "YES")


def test_full_setup_asks_each_piece_in_order(text):
    assert "what's your name" in text(ALEX, "bet Sam that the Jets win Sunday")[0].lower()
    reply = text(ALEX, "Alex")[0]
    assert reply.startswith("Betty: Nice to meet you, Alex!") and "Who are you betting" in reply
    assert "stakes" in text(ALEX, "Sam (212) 555-0102")[0]
    assert "Sam to accept" in text(ALEX, "has to plan a date")[0]
    assert "When will you know" in text(ALEX, "Saturday 9pm")[0]
    summary = text(ALEX, "Sunday 8pm")[0]
    assert "Bet: the Jets win Sunday. You vs Sam. Stakes: has to plan a date." in summary
    assert "Sat Dec 5, 9:00 PM" in summary and "Sun Dec 6, 8:00 PM" in summary


def test_invite_accept_and_both_get_confirmation(betty, text, sender):
    replies = make_bet(text, sender)
    assert "Sent! Bet #1" in replies[0]
    invite = sender.to(SAM)[-1]
    assert invite.startswith(
        "Betty: Alex invited you to a friendly challenge: the Jets win Sunday. "
        "Stakes: loser buys dinner. Reply YES to join"
    )
    assert invite.endswith("Msg & data rates may apply. Reply STOP to opt out.")

    assert "You're on!" in text(SAM, "yes")[0]
    assert "Sam accepted bet #1" in sender.to(ALEX)[-1]
    assert betty.store.get_bet(1).status == db.LOCKED


def test_decline(betty, text, sender):
    make_bet(text, sender)
    text(SAM, "No")
    assert betty.store.get_bet(1).status == db.DECLINED
    assert "Sam passed on bet #1" in sender.to(ALEX)[-1]


def test_unanswered_invite_expires_at_deadline(betty, text, sender, clock):
    make_bet(text, sender)
    clock.advance(days=6)  # past Saturday 9pm
    run_due(betty, clock.now)
    assert betty.store.get_bet(1).status == db.EXPIRED
    assert "didn't accept bet #1" in sender.to(ALEX)[-1]
    assert "don't have any bets" in text(SAM, "YES")[0]


def test_settle_up_reminders_until_paid(betty, text, sender, clock):
    make_bet(text, sender)
    text(SAM, "YES")
    bet = betty.store.get_bet(1)

    clock.now = bet.resolve_at - timedelta(minutes=1)
    assert run_due(betty, clock.now) == 0

    clock.now = bet.resolve_at
    run_due(betty, clock.now)
    assert betty.store.get_bet(1).status == db.SETTLING
    for phone in (ALEX, SAM):
        assert sender.to(phone)[-1].startswith("Betty: Time to settle up! Bet #1")
        assert "Stakes: loser buys dinner. Settle up, then reply PAID." in sender.to(phone)[-1]

    clock.advance(days=2)
    run_due(betty, clock.now)
    assert "Reminder: bet #1" in sender.to(ALEX)[-1]
    assert "last reminder" not in sender.to(ALEX)[-1]

    clock.advance(days=5)
    run_due(betty, clock.now)
    assert "This is my last reminder." in sender.to(SAM)[-1]

    sender.clear()
    clock.advance(days=30)
    assert run_due(betty, clock.now) == 0
    assert sender.sent == []

    assert "settled" in text(SAM, "PAID")[0]
    assert "Sam marked bet #1" in sender.to(ALEX)[-1]
    assert betty.store.get_bet(1).status == db.SETTLED


def test_paid_before_due(text, sender):
    make_bet(text, sender)
    text(SAM, "YES")
    assert "None of your bets are due yet" in text(ALEX, "PAID")[0]


def test_two_invites_need_a_number(betty, text, sender):
    make_bet(text, sender)
    text(JO, "bet that it snows by Friday")
    text(JO, "Jo")
    text(JO, "212 555 0102")
    text(JO, "$5")
    text(JO, "Thursday 5pm")
    text(JO, "Friday 6pm")
    text(JO, "YES")
    assert "Jo invited you" in sender.to(SAM)[-1] and "Reply STOP to opt out" in sender.to(SAM)[-1]

    assert "Which bet?" in text(SAM, "YES")[0]
    text(SAM, "YES 2")
    assert betty.store.get_bet(2).status == db.LOCKED
    assert betty.store.get_bet(1).status == db.PROPOSED
    text(SAM, "yes")  # now only one left
    assert betty.store.get_bet(1).status == db.LOCKED


def test_validation(text, sender):
    text(ALEX, "bet")
    text(ALEX, "Alex")
    assert "What's the bet" in sender.to(ALEX)[-1]
    text(ALEX, "it rains tomorrow")
    assert "phone number" in text(ALEX, "Sam")[0]
    assert "can't bet yourself" in text(ALEX, "212-555-0101")[0]
    text(ALEX, "Sam 2125550102")
    text(ALEX, "$1000000")  # any stakes are fine
    assert "didn't get that date" in text(ALEX, "whenever")[0]
    text(ALEX, "Friday 9pm")
    assert "has to be after betting closes" in text(ALEX, "Thursday 9pm")[0]
    assert "Reply YES" in text(ALEX, "Friday 10pm")[0]


def test_date_without_time_gets_default_times(text, sender):
    text(ALEX, "bet the Knicks win")
    text(ALEX, "Alex")
    text(ALEX, "Sam 2125550102")
    text(ALEX, "loser buys coffee")
    text(ALEX, "Dec 10")
    summary = text(ALEX, "Dec 12")[0]
    assert "Thu Dec 10, 11:59 PM" in summary
    assert "Sat Dec 12, 6:00 PM" in summary


def test_drop_draft_and_drop_bet(betty, text, sender):
    text(ALEX, "bet")
    assert "scrapped" in text(ALEX, "drop")[0]
    make_bet(text, sender)
    assert "Called off bet #1" in text(ALEX, "DROP")[0]
    assert betty.store.get_bet(1).status == db.CANCELLED
    assert "only call off a bet you started" in text(SAM, "DROP")[0]


def test_bets_list(text, sender):
    make_bet(text, sender)
    assert "reply YES 1 or NO 1" in text(SAM, "BETS")[0]
    assert "waiting for Sam to accept" in text(ALEX, "bets")[0]
    assert "no open bets" in text(JO, "BETS")[0]


def test_stop_silences_texts(betty, text, sender, clock):
    make_bet(text, sender)
    text(SAM, "YES")
    assert text(SAM, "STOP") == []
    sender.clear()
    clock.now = betty.store.get_bet(1).resolve_at
    run_due(betty, clock.now)
    assert sender.to(SAM) == [] and sender.to(ALEX) != []
    assert "You're subscribed" in text(SAM, "START")[0]


def test_unknown_text_gets_help(text):
    assert "Text BET to start" in text(JO, "hello?")[0]


def test_friend_who_never_answered_gets_no_more_texts(betty, text, sender, clock):
    make_bet(text, sender)
    assert len(sender.to(SAM)) == 1  # just the invitation
    text(ALEX, "DROP")
    make_bet(text, sender)
    clock.advance(days=6)
    run_due(betty, clock.now)
    assert len(sender.to(SAM)) == 2  # one invitation per bet, nothing else
    assert "didn't accept bet #2" in sender.to(ALEX)[-1]


def test_every_text_starts_with_betty(text, sender):
    make_bet(text, sender)
    text(SAM, "YES")
    assert sender.sent and all(m.body.startswith("Betty: ") for m in sender.sent)
