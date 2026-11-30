"""Privacy policy and terms pages, which carriers check during A2P 10DLC review."""
from __future__ import annotations

from html import escape

_STYLE = (
    "body{font-family:system-ui,sans-serif;max-width:680px;margin:40px auto;padding:0 16px;"
    "line-height:1.55;color:#1d1d1f}h1{font-size:1.6em}h2{font-size:1.15em;margin-top:1.6em}"
)


def _page(title: str, body: str) -> str:
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>{escape(title)}</title><style>{_STYLE}</style></head><body>"
        f"<h1>{escape(title)}</h1>{body}</body></html>"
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
