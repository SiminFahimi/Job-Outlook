"""Bring the database up to date: fetch missing days, drop days that are too old."""
import sqlite3
from collections import defaultdict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date

import pandas as pd

from job_outlook import store
from job_outlook.data_collection import daily_ads, monthly_counts

MANY_DAYS = 20  # from this many missing days in a quarter, one large file is faster


def quarter_of(day: date) -> str:
    return f"{day.year}-Q{(day.month - 1) // 3 + 1}"


def _add_from_quarter_files(connection: sqlite3.Connection, missing: list[date],
                            report: Callable[[str], None]) -> None:
    by_quarter = defaultdict(list)
    for day in missing:
        by_quarter[quarter_of(day)].append(day)
    for quarter, days in by_quarter.items():
        # The publisher offers files per quarter since 2026.
        if len(days) < MANY_DAYS or days[0].year < 2026:
            continue
        report(f"Reading the file for {quarter}")
        path = daily_ads.download_quarter(quarter)
        if path:
            store.add_days(connection, days, daily_ads.read_quarter(path))
            report(f"Checking that {quarter} is complete")
            incomplete = _forget_incomplete_days(connection, days)
            report(f"{len(incomplete)} incomplete days will be fetched again")


def _forget_incomplete_days(connection: sqlite3.Connection, days: list[date]) -> list[date]:
    """The quarterly files miss most ads on some days. Compare every day with the service
    and forget the incomplete ones, so that they are fetched again day by day."""
    with ThreadPoolExecutor(max_workers=6) as pool:
        expected = list(pool.map(daily_ads.count_day, days))
    stored = store.ads_per_day(connection)
    incomplete = [day for day, ads in zip(days, expected, strict=True)
                  if stored[day.isoformat()] < daily_ads.COMPLETE * ads]
    with connection:
        connection.executemany("DELETE FROM days WHERE day = ?",
                               [(day.isoformat(),) for day in incomplete])
    return incomplete


def update(connection: sqlite3.Connection, today: date,
           report: Callable[[str], None] = print) -> int:
    """Returns the number of days that were added. Safe to stop and run again."""
    n_missing = len(store.missing_days(connection, today))
    _add_from_quarter_files(connection, store.missing_days(connection, today), report)

    rest = store.missing_days(connection, today)
    # A few requests at a time, to be polite to the public service.
    with ThreadPoolExecutor(max_workers=4) as pool:
        tasks = {pool.submit(daily_ads.fetch_day, day): day for day in rest}
        try:
            for done, task in enumerate(as_completed(tasks), start=1):
                store.add_days(connection, [tasks[task]], task.result())
                report(f"Fetched day {done} of {len(rest)}")
        except BaseException:
            pool.shutdown(cancel_futures=True)  # do not start the remaining days
            raise
    store.remove_old_days(connection, today)
    return n_missing


def update_months(connection: sqlite3.Connection, today: date,
                  report: Callable[[str], None] = print) -> None:
    """Complete the monthly counts per occupation, from 2016 to the last full month."""
    codes = list(monthly_counts.occupation_ids())
    own_months = store.months_in_database(connection)
    for month in own_months:  # counted from our own ads, which is exact
        rows = connection.execute(
            "SELECT ssyk4, COUNT(*) FROM ads WHERE day LIKE ? GROUP BY ssyk4", (f"{month}-%",))
        found = dict(rows)
        store.save_month(connection, month, {code: found.get(code, 0) for code in codes})

    last_month = pd.Period(today, freq="M") - 1
    wanted = [str(m) for m in pd.period_range(monthly_counts.FIRST_MONTH, last_month, freq="M")]
    stored = {row[0] for row in connection.execute("SELECT DISTINCT month FROM monthly")}
    missing = [month for month in wanted if month not in stored]
    for done, (month, counts) in enumerate(monthly_counts.fetch_months(missing), start=1):
        store.save_month(connection, month, counts)
        if done % 12 == 0:
            report(f"Counted ads of earlier months: {done} of {len(missing)}")
