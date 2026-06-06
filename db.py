"""
KeyPulse storage layer.

Stores ONLY counts of keystrokes, bucketed by (day, hour).
It never records which keys were pressed. There is deliberately no
column anywhere in this schema for key identity, text, or content.
"""

import os
import sqlite3
from datetime import datetime, date, timedelta
from contextlib import contextmanager

# Data lives in the user's home dir so it survives reinstalls / moving the exe.
DATA_DIR = os.environ.get(
    "KEYPULSE_DATA_DIR",
    os.path.join(os.path.expanduser("~"), ".keypulse"),
)
DB_PATH = os.path.join(DATA_DIR, "keypulse.db")


@contextmanager
def _connect():
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS keystrokes (
                day   TEXT    NOT NULL,   -- 'YYYY-MM-DD'
                hour  INTEGER NOT NULL,   -- 0..23
                count INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (day, hour)
            )
            """
        )
        # WAL = the tracker can write while the dashboard reads, no lock fights.
        conn.execute("PRAGMA journal_mode=WAL")


def add_count(n: int, when: datetime | None = None):
    """Add n keystrokes to the bucket for the given moment (default: now)."""
    if n <= 0:
        return
    when = when or datetime.now()
    day = when.strftime("%Y-%m-%d")
    hour = when.hour
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO keystrokes (day, hour, count) VALUES (?, ?, ?)
            ON CONFLICT(day, hour) DO UPDATE SET count = count + excluded.count
            """,
            (day, hour, n),
        )


# ----------------------------------------------------------------------------
# Read / aggregation queries
# ----------------------------------------------------------------------------

def hourly_for_day(day: str) -> list[dict]:
    """Return 24 rows (hour 0..23) for one day; missing hours filled with 0."""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT hour, count FROM keystrokes WHERE day = ?",
            (day,),
        ).fetchall()
    counts = {r["hour"]: r["count"] for r in rows}
    return [{"hour": h, "count": counts.get(h, 0)} for h in range(24)]


def daily_totals(start: str, end: str) -> list[dict]:
    """Daily totals between start and end (inclusive), every day filled in."""
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT day, SUM(count) AS count
            FROM keystrokes
            WHERE day BETWEEN ? AND ?
            GROUP BY day
            """,
            (start, end),
        ).fetchall()
    counts = {r["day"]: r["count"] for r in rows}
    out, d = [], date.fromisoformat(start)
    end_d = date.fromisoformat(end)
    while d <= end_d:
        key = d.isoformat()
        out.append({"day": key, "count": counts.get(key, 0)})
        d += timedelta(days=1)
    return out


def weekly_totals(weeks: int = 12) -> list[dict]:
    """Totals grouped by ISO-ish week (Monday start), most recent `weeks`."""
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT strftime('%Y-%W', day) AS wk,
                   MIN(day)               AS week_start,
                   SUM(count)             AS count
            FROM keystrokes
            GROUP BY wk
            ORDER BY wk DESC
            LIMIT ?
            """,
            (weeks,),
        ).fetchall()
    return [
        {"label": r["week_start"], "count": r["count"]}
        for r in reversed(rows)
    ]


def monthly_totals(months: int = 12) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT strftime('%Y-%m', day) AS mo,
                   SUM(count)             AS count
            FROM keystrokes
            GROUP BY mo
            ORDER BY mo DESC
            LIMIT ?
            """,
            (months,),
        ).fetchall()
    return [{"label": r["mo"], "count": r["count"]} for r in reversed(rows)]


def lifetime_total() -> int:
    with _connect() as conn:
        row = conn.execute("SELECT SUM(count) AS c FROM keystrokes").fetchone()
    return row["c"] or 0
