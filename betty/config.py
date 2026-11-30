import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""
    db_path: str = "betty.db"
    timezone: str = "America/New_York"
    run_scheduler: bool = False
    public_url: str = ""
    contact_email: str = ""

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            twilio_account_sid=os.environ.get("TWILIO_ACCOUNT_SID", "").strip(),
            twilio_auth_token=os.environ.get("TWILIO_AUTH_TOKEN", "").strip(),
            twilio_from_number=os.environ.get("TWILIO_FROM_NUMBER", "").strip(),
            db_path=os.environ.get("BETTY_DB_PATH", "betty.db"),
            timezone=os.environ.get("BETTY_TIMEZONE", "America/New_York"),
            run_scheduler=os.environ.get("BETTY_RUN_SCHEDULER", "") == "1",
            public_url=os.environ.get("BETTY_PUBLIC_URL", "").strip().rstrip("/"),
            contact_email=os.environ.get("BETTY_CONTACT_EMAIL", "").strip(),
        )
