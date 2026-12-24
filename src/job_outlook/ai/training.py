"""Train a new model on fresh ads, test it, and keep it only if it is good enough.

    ads older than 7 days   -> training, together with short job titles and skills
    ads of the last 7 days  -> test (no model has seen them)

The new model and the model in use take the same test. The new one replaces the old one
only when it is at least as good. Every attempt is written to a history file.
"""
import json
import sqlite3
from collections.abc import Callable
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd

from job_outlook import store
from job_outlook.ai.encoder import Encoder
from job_outlook.ai.occupation_model import OccupationModel, top_k_hits
from job_outlook.data_collection import short_texts
from job_outlook.paths import MODELS

CURRENT = MODELS / "current.npz"
PREVIOUS = MODELS / "previous.npz"  # kept so that a bad model can be undone
HISTORY = MODELS / "history.json"

TEST_DAYS = 7
ADS_PER_OCCUPATION = 150  # the newest ones; keeps common jobs from filling the memory
MIN_ADS = 20              # fewer examples are not enough to learn an occupation
MAX_TEST_ADS = 4000


def choose_ads(connection: sqlite3.Connection,
               last_day: date) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split the ads by date into training and test ads."""
    test_start = (last_day - timedelta(days=TEST_DAYS - 1)).isoformat()
    train = store.query(connection, """
        SELECT id, ssyk4, text, day FROM (
            SELECT *, ROW_NUMBER() OVER (PARTITION BY ssyk4 ORDER BY day DESC, id) AS newest,
                      COUNT(*) OVER (PARTITION BY ssyk4) AS available
            -- Employers often publish the same ad again; one copy is enough.
            FROM (SELECT id, ssyk4, text, MAX(day) AS day FROM ads
                  WHERE day < ? AND ssyk4 IS NOT NULL GROUP BY text)
        ) WHERE newest <= ? AND available >= ?""", (test_start, ADS_PER_OCCUPATION, MIN_ADS))
    test = store.query(connection, """
        SELECT id, ssyk4, text, day FROM ads WHERE day BETWEEN ? AND ? AND ssyk4 IS NOT NULL
        -- A repeated ad would be an exam question the model has already seen.
        AND text NOT IN (SELECT text FROM ads WHERE day < ?)
        GROUP BY text ORDER BY id""", (test_start, last_day.isoformat(), test_start))
    if len(test) > MAX_TEST_ADS:
        test = test.sample(MAX_TEST_ADS, random_state=0)
    return train, test


def vectors_for(connection: sqlite3.Connection, ads: pd.DataFrame, encoder: Encoder,
                report: Callable[[str], None]) -> np.ndarray:
    """Vectors of the ads. Each ad is encoded once and then remembered in the database."""
    ids = ads["id"].tolist()
    # Reading them all and picking in Python is simpler than a query with 50,000 ids.
    known = dict(connection.execute("SELECT id, vector FROM ads WHERE vector IS NOT NULL"))
    new = ads[~ads["id"].isin(known)]
    for start in range(0, len(new), 4096):
        report(f"Encoding new ads: {start:,} of {len(new):,}")
        part = new.iloc[start:start + 4096]
        vectors = encoder.encode(part["text"].tolist()).astype(np.float16)
        rows = [(vector.tobytes(), ad_id) for vector, ad_id in zip(vectors, part["id"], strict=True)]
        with connection:
            connection.executemany("UPDATE ads SET vector = ? WHERE id = ?", rows)
        known.update((ad_id, blob) for blob, ad_id in rows)
    return np.stack([np.frombuffer(known[i], dtype=np.float16) for i in ids]).astype(np.float32)


def examine(model: OccupationModel, vectors: np.ndarray, codes: np.ndarray) -> dict[str, float]:
    """Share of test ads whose occupation was found, first try and within five."""
    return {f"top_{k}": round(float(top_k_hits(model, vectors, codes, k).mean()), 4) for k in (1, 5)}


def examine_short(model: OccupationModel, vectors: np.ndarray, answers: list[set[str]]) -> float:
    """Share of unseen skills, such as "sell insurance", with a right job in the first five."""
    return round(float(np.mean([bool(set(top) & right) for top, right in
                                zip(model.top_codes(vectors, 5), answers, strict=True)])), 4)


def load_history() -> list[dict]:
    return json.loads(HISTORY.read_text()) if HISTORY.exists() else []


def should_replace(new: dict[str, float], current: dict[str, float] | None) -> bool:
    """The gate: the new model must find the right job in its first five at least as often."""
    return current is None or new["top_5"] >= current["top_5"]


def update(connection: sqlite3.Connection, last_day: date, encoder: Encoder,
           report: Callable[[str], None] = print) -> dict:
    """One complete round: train, test, decide, write down. Returns the history entry."""
    train, test = choose_ads(connection, last_day)
    train_vectors = vectors_for(connection, train, encoder, report)
    test_vectors = vectors_for(connection, test, encoder, report)
    test_codes = test["ssyk4"].to_numpy()

    # Ads are long, but people type a few words. These examples teach the model both.
    short, exam = short_texts.load()
    short = short[short["ssyk4"].isin(train["ssyk4"])]
    short_vectors = encoder.encode(short["text"].tolist())

    report("Training the new model")
    entry = {
        "trained_at": datetime.now().isoformat(timespec="minutes"),
        "data_until": last_day.isoformat(),
        "training_ads": len(train),
        "training_titles_and_skills": len(short),
        "newest_training_day": train["day"].max(),
        "test_ads": len(test),
        "occupations": int(train["ssyk4"].nunique()),
    }
    new_model = OccupationModel.train(np.vstack([train_vectors, short_vectors]),
                                      np.concatenate([train["ssyk4"], short["ssyk4"]]), entry)

    report("Testing it against the model in use")
    entry["new"] = examine(new_model, test_vectors, test_codes)
    entry["short_top_5"] = examine_short(new_model, encoder.encode(exam["text"].tolist()), exam["codes"])
    current = OccupationModel.load(CURRENT) if CURRENT.exists() else None
    entry["current"] = examine(current, test_vectors, test_codes) if current else None
    entry["accepted"] = should_replace(entry["new"], entry["current"])

    if entry["accepted"]:
        if current:
            current.save(PREVIOUS)
        new_model.save(CURRENT)
    MODELS.mkdir(exist_ok=True)
    HISTORY.write_text(json.dumps([*load_history(), entry], indent=2) + "\n")
    return entry
