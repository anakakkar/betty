"""SQLite storage for users, bets and in-progress bet drafts.

Times are stored as ISO 8601 strings in UTC.
"""
from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    phone TEXT PRIMARY KEY,
    name TEXT,
    opted_out INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS drafts (
    phone TEXT PRIMARY KEY,
    step TEXT NOT NULL,
    data TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    creator_phone TEXT NOT NULL,
    opponent_phone TEXT NOT NULL,
    description TEXT NOT NULL,
    stakes TEXT NOT NULL,
    deadline_at TEXT NOT NULL,
    resolve_at TEXT NOT NULL,
    status TEXT NOT NULL,
    reminders_sent INTEGER NOT NULL DEFAULT 0,
    next_reminder_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    settled_by TEXT
);

CREATE INDEX IF NOT EXISTS bets_status ON bets(status);
"""

# Bet statuses
PROPOSED = "proposed"    # waiting for the friend to reply YES or NO
LOCKED = "locked"        # both agreed, waiting for the resolution date
SETTLING = "settling"    # resolution date reached, reminding until someone replies PAID
SETTLED = "settled"      # someone replied PAID
DECLINED = "declined"    # the friend replied NO
EXPIRED = "expired"      # the betting deadline passed with no reply
CANCELLED = "cancelled"  # the creator withdrew it before it was accepted

OPEN_STATUSES = (PROPOSED, LOCKED, SETTLING)
ALL_STATUSES = (PROPOSED, LOCKED, SETTLING, SETTLED, DECLINED, EXPIRED, CANCELLED)


def to_db(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat()


def from_db(value: Optional[str]) -> Optional[datetime]:
    return datetime.fromisoformat(value) if value else None


@dataclass
class Bet:
    id: int
    creator_phone: str
    opponent_phone: str
    description: str
    stakes: str
    deadline_at: datetime
    resolve_at: datetime
    status: str
    reminders_sent: int
    next_reminder_at: Optional[datetime]

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Bet":
        return cls(
            id=row["id"],
            creator_phone=row["creator_phone"],
            opponent_phone=row["opponent_phone"],
            description=row["description"],
            stakes=row["stakes"],
            deadline_at=from_db(row["deadline_at"]),
            resolve_at=from_db(row["resolve_at"]),
            status=row["status"],
            reminders_sent=row["reminders_sent"],
            next_reminder_at=from_db(row["next_reminder_at"]),
        )

    def other_party(self, phone: str) -> str:
        return self.opponent_phone if phone == self.creator_phone else self.creator_phone


class Store:
    def __init__(self, path: str):
        folder = os.path.dirname(path)
        if folder and path != ":memory:":
            os.makedirs(folder, exist_ok=True)
        self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    # Users

    def ensure_user(self, phone: str, now: datetime) -> sqlite3.Row:
        self.conn.execute(
            "INSERT OR IGNORE INTO users (phone, created_at) VALUES (?, ?)",
            (phone, to_db(now)),
        )
        return self.conn.execute("SELECT * FROM users WHERE phone = ?", (phone,)).fetchone()

    def get_user(self, phone: str) -> Optional[sqlite3.Row]:
        return self.conn.execute("SELECT * FROM users WHERE phone = ?", (phone,)).fetchone()

    def set_name(self, phone: str, name: str) -> None:
        self.conn.execute("UPDATE users SET name = ? WHERE phone = ?", (name, phone))

    def set_opted_out(self, phone: str, opted_out: bool) -> None:
        self.conn.execute(
            "UPDATE users SET opted_out = ? WHERE phone = ?", (1 if opted_out else 0, phone)
        )

    def is_opted_out(self, phone: str) -> bool:
        row = self.get_user(phone)
        return bool(row and row["opted_out"])

    def display_name(self, phone: str) -> str:
        row = self.get_user(phone)
        if row and row["name"]:
            return row["name"]
        return format_phone(phone)

    # Drafts (a bet being set up over several texts)

    def get_draft(self, phone: str) -> Optional[tuple[str, dict[str, Any]]]:
        row = self.conn.execute("SELECT * FROM drafts WHERE phone = ?", (phone,)).fetchone()
        if not row:
            return None
        return row["step"], json.loads(row["data"])

    def save_draft(self, phone: str, step: str, data: dict[str, Any], now: datetime) -> None:
        self.conn.execute(
            "INSERT INTO drafts (phone, step, data, updated_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(phone) DO UPDATE SET step = excluded.step, data = excluded.data, "
            "updated_at = excluded.updated_at",
            (phone, step, json.dumps(data), to_db(now)),
        )

    def delete_draft(self, phone: str) -> None:
        self.conn.execute("DELETE FROM drafts WHERE phone = ?", (phone,))

    # Bets

    def create_bet(
        self,
        creator_phone: str,
        opponent_phone: str,
        description: str,
        stakes: str,
        deadline_at: datetime,
        resolve_at: datetime,
        now: datetime,
    ) -> Bet:
        cur = self.conn.execute(
            "INSERT INTO bets (creator_phone, opponent_phone, description, stakes, deadline_at, "
            "resolve_at, status, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                creator_phone,
                opponent_phone,
                description,
                stakes,
                to_db(deadline_at),
                to_db(resolve_at),
                PROPOSED,
                to_db(now),
                to_db(now),
            ),
        )
        return self.get_bet(cur.lastrowid)

    def get_bet(self, bet_id: int) -> Optional[Bet]:
        row = self.conn.execute("SELECT * FROM bets WHERE id = ?", (bet_id,)).fetchone()
        return Bet.from_row(row) if row else None

    def update_bet(self, bet_id: int, now: datetime, **fields: Any) -> None:
        values = {k: (to_db(v) if isinstance(v, datetime) else v) for k, v in fields.items()}
        values["updated_at"] = to_db(now)
        assignments = ", ".join(f"{k} = ?" for k in values)
        self.conn.execute(
            f"UPDATE bets SET {assignments} WHERE id = ?", (*values.values(), bet_id)
        )

    def bets_for(self, phone: str, statuses: tuple[str, ...]) -> list[Bet]:
        marks = ",".join("?" for _ in statuses)
        rows = self.conn.execute(
            f"SELECT * FROM bets WHERE (creator_phone = ? OR opponent_phone = ?) "
            f"AND status IN ({marks}) ORDER BY id DESC",
            (phone, phone, *statuses),
        ).fetchall()
        return [Bet.from_row(r) for r in rows]

    def bets_with_status(self, status: str) -> list[Bet]:
        rows = self.conn.execute(
            "SELECT * FROM bets WHERE status = ? ORDER BY id", (status,)
        ).fetchall()
        return [Bet.from_row(r) for r in rows]


def format_phone(phone: str) -> str:
    digits = phone.lstrip("+")
    if len(digits) == 11 and digits.startswith("1"):
        return f"({digits[1:4]}) {digits[4:7]}-{digits[7:]}"
    return phone
