"""Public opt-in, privacy policy and terms pages, which carriers check during A2P 10DLC review."""
from __future__ import annotations

from html import escape

from .conversation import HELP_TEXT, OPT_IN_TEXT, PREFIX

DEFAULT_NUMBER = "+15736523889"

_STYLE = (
    "body{font-family:system-ui,sans-serif;max-width:680px;margin:40px auto;padding:0 16px;"
    "line-height:1.55;color:#1d1d1f}h1{font-size:1.6em}h2{font-size:1.15em;margin-top:1.6em}"
    "footer{margin-top:3em;padding-top:1em;border-top:1px solid #ddd;font-size:.9em;color:#555}"
    "footer a{margin-right:1em}"
)

_FOOTER = (
    "<footer><a href='/opt-in'>How to sign up</a><a href='/privacy'>Privacy policy</a>"
    "<a href='/terms'>Terms of service</a></footer>"
)


def _page(title: str, body: str, extra_style: str = "") -> str:
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>{escape(title)}</title><style>{_STYLE}{extra_style}</style></head><body>"
        f"<h1>{escape(title)}</h1>{body}{_FOOTER}</body></html>"
    )


def _contact(email: str) -> str:
    if email:
        safe = escape(email)
        return f"text HELP to Betty or email <a href='mailto:{safe}'>{safe}</a>"
    return "text HELP to Betty"


def privacy_page(contact_email: str = "") -> str:
    return _page(
        "Betty privacy policy",
        f"""
<p>Betty is a small, personal text-message service that helps friends keep track of friendly
challenges and reminds them to settle up. This page explains what Betty stores and why.</p>
<h2>What Betty collects</h2>
<ul>
<li>Your mobile phone number, when you text Betty or a friend invites you.</li>
<li>The name you give Betty, or the name a friend entered for you.</li>
<li>The details of each challenge: what it is, the stakes, the dates, and your replies.</li>
</ul>
<h2>How it is used</h2>
<p>Only to run the service: to send invitations, confirmations and settle-up reminders, and to
answer your texts. Betty sends no marketing or promotional messages.</p>
<h2>Sharing</h2>
<p>Betty does not sell or rent your information. No mobile information will be shared with third
parties or affiliates for marketing or promotional purposes. Text messages are delivered through
Twilio, which processes your number and messages only to deliver them. Text messaging originator
opt-in data and consent will not be shared with any third parties.</p>
<h2>Opting out and deleting your data</h2>
<p>Reply STOP at any time and Betty will stop texting you. To have your information deleted,
{_contact(contact_email)}.</p>
""",
    )


def terms_page(contact_email: str = "") -> str:
    return _page(
        "Betty terms of service",
        f"""
<p>Betty is a free, personal text-message service for keeping track of friendly challenges
between friends and reminding them to settle up.</p>
<h2>How it works</h2>
<p>You text Betty to set up a challenge with a friend. Betty sends your friend one invitation;
they receive further messages only if they reply YES. On the agreed date Betty reminds you both
to settle up, and sends up to two follow-up reminders until one of you replies PAID.</p>
<h2>No money handled</h2>
<p>Betty never takes payments, holds money, sets odds or decides who won. Any stakes are informal
and agreed between friends. Betty must not be used for gambling.</p>
<h2>Messages</h2>
<p>Message frequency varies with how many challenges you take part in. Message and data rates may
apply. Reply HELP for help and STOP to opt out at any time. Carriers are not liable for delayed or
undelivered messages.</p>
<h2>Eligibility</h2>
<p>You must be at least 18 years old to use Betty.</p>
<h2>Contact</h2>
<p>For questions, {_contact(contact_email)}.</p>
""",
    )


_CHAT_STYLE = (
    ".phone{max-width:380px;margin:16px 0 8px;padding:14px 12px;border:1px solid #d2d2d7;"
    "border-radius:22px;background:#f5f5f7}"
    ".phone .who{text-align:center;font-size:.8em;color:#6e6e73;margin:0 0 10px}"
    ".msg{max-width:82%;margin:6px 0;padding:8px 12px;border-radius:18px;font-size:.92em;"
    "line-height:1.4;overflow-wrap:anywhere}"
    ".in{background:#e5e5ea;color:#1d1d1f;border-bottom-left-radius:4px}"
    ".out{background:#0a7cff;color:#fff;margin-left:auto;border-bottom-right-radius:4px}"
    ".gap{text-align:center;font-size:.78em;color:#6e6e73;margin:10px 0}"
    ".number{font-size:1.25em;font-weight:600}"
    "table{border-collapse:collapse;width:100%;font-size:.92em}"
    "th,td{border:1px solid #d2d2d7;padding:8px;text-align:left;vertical-align:top}"
    "th{background:#f5f5f7}"
    ".note{background:#fff8e1;border:1px solid #f0d98c;border-radius:8px;padding:10px 14px}"
)


def format_number(number: str) -> str:
    """+15736523889 -> (573) 652-3889"""
    digits = "".join(c for c in number if c.isdigit())
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    if len(digits) != 10:
        return number
    return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"


def _chat(who: str, messages: list[tuple[str, str]]) -> str:
    """A mock phone screen. Each message is ("in"|"out"|"gap", text); "in" is from Betty."""
    rows = []
    for kind, text in messages:
        if kind == "gap":
            rows.append(f"<div class='gap'>{escape(text)}</div>")
        else:
            rows.append(f"<div class='msg {kind}'>{escape(text)}</div>")
    return f"<div class='phone' role='img' aria-label='{escape(who)}'><p class='who'>{escape(who)}</p>{''.join(rows)}</div>"


def opt_in_page(number: str = "", contact_email: str = "") -> str:
    number = number or DEFAULT_NUMBER
    pretty = escape(format_number(number))
    sms = escape("+" + "".join(c for c in number if c.isdigit()))
    help_reply = PREFIX + HELP_TEXT
    opt_in_reply = PREFIX + OPT_IN_TEXT
    stop_reply = PREFIX + "You're unsubscribed and won't get more messages. Reply START to resubscribe."
    invite = (
        PREFIX + "Alex invited you to a friendly challenge: the Jets win Sunday. Stakes: loser buys "
        "dinner. Reply YES to join (you'll get a settle-up reminder) or NO to pass by Sat Dec 5, "
        "9:00 PM. (Bet #1) Msg & data rates may apply. Reply STOP to opt out."
    )

    starter = _chat(
        "Alex's phone, texting Betty at " + format_number(number),
        [
            ("out", "BET"),
            ("in", PREFIX + "First, what's your name? I'll tell your friend who's betting them."),
            ("out", "Alex"),
            ("in", PREFIX + "Nice to meet you, Alex! What's the bet? For example: the Jets win on Sunday"),
            ("out", "the Jets win Sunday"),
            ("in", PREFIX + "Who are you betting? Send their name and number, like: Sam 555-123-4567"),
            ("out", "Sam 212-555-0102"),
            ("gap", "Betty asks for the stakes and two dates, then shows a summary"),
            ("in", PREFIX + "Bet: the Jets win Sunday. You vs Sam. Stakes: loser buys dinner. Sam has "
                   "until Sat Dec 5, 9:00 PM to accept. Settle up: Sun Dec 6, 8:00 PM. Reply YES to "
                   "send it to Sam, or NO to scrap it."),
            ("out", "YES"),
            ("in", PREFIX + "Sent! Bet #1 is waiting for Sam to accept. I'll let you know."),
        ],
    )
    start = _chat(
        "Anyone's phone, texting START to " + format_number(number),
        [("out", "START"), ("in", opt_in_reply)],
    )
    friend = _chat(
        "Sam's phone (the invited friend)",
        [
            ("in", invite),
            ("out", "YES"),
            ("in", PREFIX + "You're on! Bet #1 with Alex: the Jets win Sunday. Stakes: loser buys "
                   "dinner. I'll text you both on Sun Dec 6, 8:00 PM to settle up."),
            ("gap", "Sun Dec 6, 8:00 PM"),
            ("in", PREFIX + "Time to settle up! Bet #1 with Alex: the Jets win Sunday. Stakes: loser "
                   "buys dinner. Settle up, then reply PAID."),
        ],
    )
    keywords = _chat(
        "HELP and STOP",
        [("out", "HELP"), ("in", help_reply), ("out", "STOP"), ("in", stop_reply)],
    )

    body = f"""
<p>Betty is a free, personal text-message tool that helps friends keep track of friendly
challenges between them and reminds them to settle up. Betty never takes payments, holds money,
sets odds or decides who won. Any stakes are informal and agreed between the two friends.</p>

<p>Betty's number: <a class='number' href='sms:{sms}'>{pretty}</a></p>

<p class='note'>Betty only texts people who text it first, and friends who were named by someone
who texted it. Betty never sends marketing or promotional messages.</p>

<h2>1. You opt in by texting Betty</h2>
<p>To use Betty, you text <strong>BET</strong> (or <strong>START</strong>) to {pretty} from your own
phone. Betty replies only to people who text it. Betty asks a few questions to set up the
challenge, including your friend's name and phone number, and shows a summary. Nothing is sent to
your friend until you reply YES.</p>
{starter}
{start}

<h2>2. Your friend gets one invitation and must reply YES</h2>
<p>Betty sends the friend a single invitation. It names Betty and the person who invited them,
asks them to reply <strong>YES</strong> to join or <strong>NO</strong> to decline, says message and
data rates may apply, and explains that replying <strong>STOP</strong> opts out.</p>
<p><strong>If the friend does not reply YES, Betty sends them no further messages.</strong> If they
reply YES, they get a confirmation and, on the agreed date, a reminder to settle up (plus up to two
follow-up reminders until one of them replies PAID).</p>
{friend}

<h2>3. HELP and STOP work at any time</h2>
{keywords}
<table>
<tr><th>Type</th><th>Keywords</th><th>Reply</th></tr>
<tr><td>Opt-in</td><td>START, BET</td><td>{escape(opt_in_reply)}</td></tr>
<tr><td>Opt-out</td><td>STOP, STOPALL, UNSUBSCRIBE, CANCEL, END, QUIT</td><td>{escape(stop_reply)}</td></tr>
<tr><td>Help</td><td>HELP, INFO</td><td>{escape(help_reply)}</td></tr>
</table>

<h2>Message details</h2>
<ul>
<li>Message frequency varies with how many challenges you take part in.</li>
<li>Message and data rates may apply.</li>
<li>Reply HELP for help and STOP to opt out at any time.</li>
<li>Carriers are not liable for delayed or undelivered messages.</li>
<li>You must be at least 18 years old to use Betty.</li>
<li>Read the <a href='/privacy'>privacy policy</a> and <a href='/terms'>terms of service</a>.
No mobile information will be shared with third parties or affiliates for marketing or promotional
purposes.</li>
</ul>
<p>Questions? {_contact(contact_email)}.</p>
"""
    return _page("Sign up for Betty texts", body, _CHAT_STYLE)
