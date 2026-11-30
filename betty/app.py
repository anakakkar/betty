"""The web service Twilio calls when someone texts Betty's number."""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, HTTPException, Request, Response

from .config import Config
from .conversation import Betty
from .db import Store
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

    url = (config.public_url + request.url.path) if config.public_url else str(request.url)
    signature = request.headers.get("X-Twilio-Signature", "")
    if not RequestValidator(config.twilio_auth_token).validate(url, form, signature):
        raise HTTPException(status_code=403, detail="Bad Twilio signature")


