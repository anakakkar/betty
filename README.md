# Betty

Betty is an SMS service for friendly bets. One friend texts Betty to set up a bet, the other accepts by text, and on the resolution date Betty texts both of them to settle up.

Version 1 keeps track of bets and sends reminders. It does not decide who won and does not handle money. Stakes can be anything: `$20`, `loser buys dinner`, `has to plan a date`.

## How a bet works

1. Alex texts `bet Sam that the Jets win Sunday`.
2. Betty asks for anything missing: Alex's name (first time only), the friend's name and number, the stakes, when betting closes, and when the result will be known.
3. Betty shows a summary. Alex replies `YES` and Betty texts Sam the invite.
4. Sam replies `YES` to accept or `NO` to pass. If Sam doesn't answer before betting closes, the bet is off.
5. On the resolution date Betty texts both to settle up, then again 2 and 7 days later, until either one replies `PAID`.

A date with no time gets a default: betting closes at 11:59 PM that day, and settle-up texts go out at 6:00 PM. The summary shows the exact times before anything is sent.

### Commands

| Text | What it does |
| --- | --- |
| `BET ...` | Start a new bet |
| `YES` / `NO` | Accept or pass on an invite (`YES 4` if you have several) |
| `PAID` | Mark a bet as settled (`PAID 4` if you have several) |
| `BETS` | List your open bets |
| `DROP` | Call off a bet you started that hasn't been accepted, or scrap one you're setting up |
| `HELP` | How Betty works |
| `STOP` / `START` | Stop or resume texts |

Betty uses `DROP` rather than `CANCEL` because Twilio and US carriers treat `CANCEL` as an opt-out word.

## Running it

Needs Python 3.11 or newer.

```bash
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
```

### Try it in the terminal (no Twilio needed)

```bash
.venv/bin/python -m betty.simulate
```

Type `alex: bet Sam that the Jets win Sunday`, answer as Alex, then `sam: yes`. Use `/skip 7d` to jump ahead and see the reminders.

### Run the tests

```bash
.venv/bin/python -m pytest
```

### Run the web service

```bash
cp .env.example .env   # then fill it in
set -a; . ./.env; set +a
.venv/bin/python -m betty
```

Without Twilio credentials, texts are printed to the console instead of sent.

To hook up Twilio, point your Twilio number's "A message comes in" webhook to `https://<your host>/sms` (HTTP POST), and set `BETTY_PUBLIC_URL` to `https://<your host>` so Betty can check that requests really come from Twilio.

### The reminder job

Reminders need a job that runs every minute. Either set `BETTY_RUN_SCHEDULER=1` to run it inside the web service (simplest, for one server), or run it from cron:

```bash
* * * * * cd /path/to/betty && .venv/bin/python -m betty.scheduler
```

## Deploying on Railway

The repo includes `railway.json`, which tells Railway how to start Betty (`python -m betty`).

1. Sign in at [railway.com](https://railway.com) with GitHub and choose the Hobby plan.
2. **New Project → Deploy from GitHub repo →** pick this repository.
3. On the service, add a **Volume** with mount path `/data`. This keeps the database when Betty restarts.
4. **Settings → Networking → Generate Domain.** Copy the address, like `https://betty-production.up.railway.app`.
5. **Variables:** add these. Get the Twilio values from the Twilio Console home page.

   | Name | Value |
   | --- | --- |
   | `TWILIO_ACCOUNT_SID` | starts with `AC` |
   | `TWILIO_AUTH_TOKEN` | the auth token |
   | `TWILIO_FROM_NUMBER` | your Twilio number, like `+15551234567` |
   | `BETTY_PUBLIC_URL` | the address from step 4 |
   | `BETTY_DB_PATH` | `/data/betty.db` |
   | `BETTY_RUN_SCHEDULER` | `1` |
   | `BETTY_TIMEZONE` | `America/New_York` (or your zone) |

6. In Twilio: **Phone Numbers → Active numbers →** your number **→ Messaging configuration → A message comes in:** Webhook, `https://<your address>/sms`, HTTP POST. Save.
7. Text `HELP` to your Twilio number.

Keep the service at one instance: the reminder job runs inside it.

On a Twilio trial account, Betty can only text numbers you've verified under **Phone Numbers → Verified Caller IDs**, and texts start with a trial notice.

## Code layout

| File | What's in it |
| --- | --- |
| `betty/conversation.py` | Everything Betty says and how it reads replies |
| `betty/scheduler.py` | The reminder job |
| `betty/app.py` | The web service Twilio calls |
| `betty/db.py` | SQLite storage |
| `betty/parsing.py` | Reading phone numbers and dates |
| `betty/sms.py` | Sending texts through Twilio, or printing them |
| `betty/simulate.py` | The terminal simulator |

## Before going live

- US carriers require the Twilio number to be registered (A2P 10DLC or toll-free verification) before it can text people who haven't been verified on a trial account.
- Every user is assumed to be in one time zone (`BETTY_TIMEZONE`). Per-user time zones are a later improvement.
- Phone numbers are read as US numbers unless they start with `+`.
