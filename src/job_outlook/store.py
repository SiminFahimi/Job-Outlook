"""The local database with all ads of the last 12 months.

It is one SQLite file; Python can read SQLite without installing anything.
The window moves: every update adds the newest days and removes days that are too old.
"""
import sqlite3
from collections.abc import Iterable
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from job_outlook.paths import PROCESSED

DATABASE = PROCESSED / "ads.sqlite"
WINDOW_DAYS = 365

TABLES = """
CREATE TABLE IF NOT EXISTS ads (
    id TEXT PRIMARY KEY,
    day TEXT NOT NULL,
    ssyk4 TEXT,
    ai INTEGER NOT NULL,
    text TEXT NOT NULL,
    vector BLOB              -- the text as numbers; filled in when the model needs it
);
CREATE INDEX IF NOT EXISTS ads_by_day ON ads (day);
CREATE TABLE IF NOT EXISTS days (day TEXT PRIMARY KEY, ads INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS monthly (  -- kept for all years; this is not a window
    month TEXT NOT NULL, ssyk4 TEXT NOT NULL, ads INTEGER NOT NULL, PRIMARY KEY (month, ssyk4)
);
CREATE TABLE IF NOT EXISTS news (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL, day TEXT NOT NULL,
    title TEXT NOT NULL, link TEXT NOT NULL, votes INTEGER NOT NULL
);
"""


def connect(path: Path = DATABASE) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=60)
    connection.execute("PRAGMA journal_mode=WAL")  # the page can read during an update
    connection.executescript(TABLES)
    return connection


def window(today: date) -> list[date]:
    """The last 365 full days. Today is left out because it is not over yet."""
    return [today - timedelta(days=n) for n in range(WINDOW_DAYS, 0, -1)]


def missing_days(connection: sqlite3.Connection, today: date) -> list[date]:
    stored = {row[0] for row in connection.execute("SELECT day FROM days")}
    return [day for day in window(today) if day.isoformat() not in stored]


def ads_per_day(connection: sqlite3.Connection) -> dict[str, int]:
    return dict(connection.execute("SELECT day, ads FROM days ORDER BY day"))


def add_days(connection: sqlite3.Connection, days: Iterable[date], ads: Iterable[tuple]) -> None:
    """Save complete days. Either everything is saved or, after an error, nothing."""
    names = {day.isoformat() for day in days}
    with connection:
        connection.executemany(
            "INSERT OR IGNORE INTO ads (id, day, ssyk4, ai, text) VALUES (?, ?, ?, ?, ?)",
            (ad for ad in ads if ad[1] in names))
        connection.executemany(
            "INSERT OR REPLACE INTO days SELECT ?, COUNT(*) FROM ads WHERE day = ?",
            [(name, name) for name in names])


def remove_old_days(connection: sqlite3.Connection, today: date) -> int:
    """Delete ads that are older than the window. Returns how many were deleted."""
    first = window(today)[0].isoformat()
    with connection:
        deleted = connection.execute("DELETE FROM ads WHERE day < ?", (first,)).rowcount
        connection.execute("DELETE FROM days WHERE day < ?", (first,))
    return deleted


def save_month(connection: sqlite3.Connection, month: str, counts: dict[str, int]) -> None:
    with connection:
        connection.executemany("INSERT OR REPLACE INTO monthly VALUES (?, ?, ?)",
                               [(month, code, ads) for code, ads in counts.items()])


def months_in_database(connection: sqlite3.Connection) -> list[str]:
    """Months of which every day is stored, so that we can count them ourselves."""
    days = pd.PeriodIndex(list(ads_per_day(connection)), freq="D")
    per_month = days.asfreq("M").value_counts()
    return sorted(str(month) for month, n in per_month.items() if n == month.days_in_month)


def monthly_table(connection: sqlite3.Connection) -> pd.DataFrame:
    """One row per month, one column per occupation."""
    table = query(connection, "SELECT * FROM monthly").pivot(index="month", columns="ssyk4", values="ads")
    table.index = pd.PeriodIndex(table.index, freq="M")
    return table.fillna(0).sort_index()


def replace_news(connection: sqlite3.Connection, news: Iterable[tuple]) -> None:
    """Save the headlines of the whole window. Votes change, so all are written again."""
    with connection:
        connection.execute("DELETE FROM news")
        connection.executemany("INSERT INTO news VALUES (?, ?, ?, ?, ?, ?)", news)


def query(connection: sqlite3.Connection, sql: str, parameters: tuple = ()) -> pd.DataFrame:
    return pd.read_sql_query(sql, connection, params=parameters)
