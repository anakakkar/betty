"""The web service Twilio calls when someone texts Betty's number."""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse

from .config import Config
from .conversation import Betty
from .db import Store
from .pages import opt_in_page, privacy_page, terms_page
from .scheduler import run_due
from .sms import ConsoleSender, Sender, TwilioSender

log = logging.getLogger("betty")

EMPTY_TWIML = '<?xml version="1.0" encoding="UTF-8"?><Response></Response>'


def build_betty(config: Config, sender: Optional[Sender] = None) -> Betty:
    if sender is None:
        if config.twilio_account_sid and config.twilio_auth_token:
            sender = TwilioSender(
                config.twilio_account_sid, config.twilio_auth_token, config.twilio_from_number
            )
        else:
            log.warning("No Twilio credentials set: texts will be printed, not sent")
            sender = ConsoleSender()
    return Betty(Store(config.db_path), sender, config.timezone)


def create_app(config: Optional[Config] = None, sender: Optional[Sender] = None) -> FastAPI:
    config = config or Config.from_env()
    betty = build_betty(config, sender)
    lock = asyncio.Lock()

    async def scheduler_loop() -> None:
        while True:
            try:
                async with lock:
                    run_due(betty, datetime.now(timezone.utc))
            except Exception:  # keep the loop alive; the next run retries
                log.exception("Reminder job failed")
            await asyncio.sleep(60)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        task = asyncio.create_task(scheduler_loop()) if config.run_scheduler else None
        yield
        if task:
            task.cancel()

    app = FastAPI(title="Betty", lifespan=lifespan)
    app.state.betty = betty

    @app.get("/health")
    async def health() -> dict:
        return {"ok": True}

    @app.get("/privacy", response_class=HTMLResponse)
    async def privacy() -> str:
        return privacy_page(config.contact_email)

    @app.get("/opt-in", response_class=HTMLResponse)
    async def opt_in() -> str:
        return opt_in_page(config.twilio_from_number, config.contact_email)

    @app.get("/terms", response_class=HTMLResponse)
    async def terms() -> str:
        return terms_page(config.contact_email)

    @app.post("/sms")
    async def incoming_sms(request: Request) -> Response:
        form = dict(await request.form())
        if config.twilio_auth_token:
            _check_twilio_signature(config, request, form)
        phone = form.get("From", "")
        body = form.get("Body", "")
        if not phone:
            raise HTTPException(status_code=400, detail="Missing From")
        async with lock:
            betty.handle(phone, body, datetime.now(timezone.utc))
        return Response(content=EMPTY_TWIML, media_type="application/xml")

    return app


def _check_twilio_signature(config: Config, request: Request, form: dict) -> None:
    from twilio.request_validator import RequestValidator

    signature = request.headers.get("X-Twilio-Signature", "")
    validator = RequestValidator(config.twilio_auth_token)
    candidates = _signature_urls(config, request)
    if any(validator.validate(url, form, signature) for url in candidates):
        return
    log.warning(
        "Rejected /sms request: Twilio signature matched none of %s. Check TWILIO_AUTH_TOKEN "
        "and that BETTY_PUBLIC_URL is your app's address, like https://example.up.railway.app",
        candidates,
    )
    raise HTTPException(status_code=403, detail="Bad Twilio signature")


def _signature_urls(config: Config, request: Request) -> list[str]:
    """The URLs Twilio may have signed. Twilio signs the exact webhook URL it called.

    Behind a host like Railway, the app sees plain http and an internal address, so we
    rebuild the public URL from BETTY_PUBLIC_URL and from the forwarded headers.
    """
    path = request.url.path
    query = f"?{request.url.query}" if request.url.query else ""
    urls = []
    if config.public_url:
        base = config.public_url
        if "://" not in base:
            base = "https://" + base
        if base.endswith(path):  # someone pasted the full webhook URL
            base = base[: -len(path)]
        urls.append(base + path + query)
    proto = request.headers.get("x-forwarded-proto", request.url.scheme).split(",")[0].strip()
    host = request.headers.get("x-forwarded-host") or request.headers.get("host", "")
    if host:
        urls.append(f"{proto}://{host}{path}{query}")
    urls.append(str(request.url))
    return list(dict.fromkeys(urls))
