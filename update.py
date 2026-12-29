"""One update round: get the newest ads and AI news, then train and test a new model.

    python update.py           # does nothing if everything is already up to date
    python update.py --force   # trains again even if there are no new ads

run_app.py starts this by itself, once when the app opens and then once a day.
"""
import argparse
import fcntl
import json
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

# Let Python find our own package in the "src" folder.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import requests

from job_outlook import ingest, store
from job_outlook.ai import training
from job_outlook.ai.encoder import Encoder
from job_outlook.data_collection import ai_news
from job_outlook.paths import MODELS


def report(message: str) -> None:
    print(message, flush=True)  # flush: the app shows these lines while we work


def is_up_to_date(last_day: date) -> bool:
    history = training.load_history()
    return bool(history) and history[-1]["data_until"] == last_day.isoformat()


def update_news(connection: sqlite3.Connection, today: date) -> None:
    """Refresh the AI headlines. A problem here must not stop the ads and the model."""
    try:
        store.replace_news(connection, ai_news.fetch_news(store.window(today)[0]))
    except (requests.RequestException, KeyError, ValueError) as error:
        report(f"AI news could not be refreshed, the earlier headlines stay: {error}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--force", action="store_true", help="train even without new ads")
    args = parser.parse_args()

    MODELS.mkdir(exist_ok=True)
    with open(MODELS / "update.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            report("Another update is running, waiting for it")
            fcntl.flock(lock, fcntl.LOCK_EX)

        today = date.today()
        last_day = today - timedelta(days=1)  # the newest day that is over
        connection = store.connect()
        report("Looking for new ads")
        update_news(connection, today)
        added = ingest.update(connection, today, report)
        ingest.update_months(connection, today, report)
        if not added and is_up_to_date(last_day) and not args.force:
            report("Everything is up to date")
            return
        entry = training.update(connection, last_day, Encoder(), report)
        report(json.dumps(entry, indent=2))
        report("The new model is now in use" if entry["accepted"]
               else "The new model was not better, so the old one stays in use")


if __name__ == "__main__":
    main()
