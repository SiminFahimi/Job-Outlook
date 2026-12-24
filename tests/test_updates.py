"""Tests for the daily update. They use small made-up data and no internet or model."""
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from job_outlook import ingest, store
from job_outlook.ai import training
from job_outlook.ai.occupation_model import OccupationModel
from job_outlook.data_collection import daily_ads

TODAY = date(2026, 12, 24)


@pytest.fixture
def connection(tmp_path):
    return store.connect(tmp_path / "ads.sqlite")


def ad(ad_id, day, code="2512", text=None):
    return (ad_id, str(day), code, False, text or f"text {ad_id}")


class FakeEncoder:
    """Gives each occupation word its own direction, and counts its work."""
    encoded = 0

    def encode(self, texts):
        self.encoded += len(texts)
        words = ["nurse", "coder", "driver"]
        return np.array([[float(word in text) for word in words] for text in texts])


def test_window_has_365_days_and_ends_yesterday():
    days = store.window(TODAY)
    assert len(days) == 365 and days[-1] == date(2026, 12, 23)


def test_old_days_leave_and_missing_days_are_found(connection):
    old, recent = date(2025, 12, 1), date(2026, 12, 1)
    store.add_days(connection, [old, recent], [ad("a", old), ad("b", recent), ad("b", recent)])
    assert store.remove_old_days(connection, TODAY) == 1
    assert store.ads_per_day(connection) == {"2026-12-01": 1}
    assert recent not in store.missing_days(connection, TODAY)


def test_update_fetches_only_missing_days(connection, monkeypatch):
    days = store.window(TODAY)
    store.add_days(connection, days[:-2], [])
    asked = []
    monkeypatch.setattr(daily_ads, "fetch_day", lambda day: asked.append(day) or [ad(str(day), day)])
    assert ingest.update(connection, TODAY, lambda message: None) == 2
    assert sorted(asked) == days[-2:]
    assert ingest.update(connection, TODAY, lambda message: None) == 0


def test_incomplete_days_are_forgotten(connection, monkeypatch):
    good, bad = date(2026, 3, 7), date(2026, 3, 8)
    store.add_days(connection, [good, bad], [ad("a", good), ad("b", bad)])
    monkeypatch.setattr(daily_ads, "count_day", lambda day: 252 if day == bad else 1)
    assert ingest._forget_incomplete_days(connection, [good, bad]) == [bad]
    assert list(store.ads_per_day(connection)) == [str(good)]


def test_parse_ad_removes_contacts_and_finds_ai():
    row = daily_ads.parse_ad({
        "id": "hash", "original_id": 7, "publication_date": "2026-12-01T10:00:00",
        "headline": "Utvecklare", "occupation_group": [{"legacy_ams_taxonomy_id": "2512"}],
        "description": {"text": "Vi bygger AI. Ring 070-123 45 67 eller a@b.se"}})
    assert row[:4] == ("7", "2026-12-01", "2512", True)
    assert "070" not in row[4] and "@" not in row[4]
    assert not daily_ads.AI_WORDS.search("Vi söker en maid, aida")


def test_test_ads_are_newer_and_not_repeats(connection):
    last = TODAY - timedelta(days=1)
    old = last - timedelta(days=30)
    rows = [ad(f"t{n}", old) for n in range(25)] + [ad("new", last), ad("copy", last, text="text t3")]
    store.add_days(connection, [old, last], rows)
    train, test = training.choose_ads(connection, last)
    assert len(train) == 25 and train["day"].max() < str(last - timedelta(days=6))
    assert test["id"].tolist() == ["new"]


def test_full_round_and_gate(connection, tmp_path, monkeypatch):
    for name in ("CURRENT", "PREVIOUS", "HISTORY"):
        monkeypatch.setattr(training, name, tmp_path / getattr(training, name).name)
    short = pd.DataFrame({"text": ["nurse", "driver"], "ssyk4": ["2221", "8332"], "kind": "title"})
    exam = pd.DataFrame({"text": ["coder"], "codes": [{"2512"}]})
    monkeypatch.setattr(training.short_texts, "load", lambda: (short, exam))
    last = TODAY - timedelta(days=1)
    old = last - timedelta(days=30)
    jobs = [("2221", "nurse"), ("2512", "coder"), ("8332", "driver")]
    rows = [ad(f"{code}{n}", old, code, f"{word} {code} {n}") for code, word in jobs for n in range(30)]
    rows += [ad(f"new{code}", last, code, f"{word} {code} new") for code, word in jobs]
    store.add_days(connection, [old, last], rows)

    encoder = FakeEncoder()
    first = training.update(connection, last, encoder, lambda message: None)
    assert first["accepted"] and first["new"]["top_1"] == 1.0 and first["current"] is None
    training.update(connection, last, encoder, lambda message: None)
    assert encoder.encoded == 93 + 2 * 3  # ads once; the 3 short texts in both rounds
    assert len(training.load_history()) == 2

    # A model that performs worse must not replace the one in use.
    before = training.CURRENT.read_bytes()
    results = iter([{"top_1": 0.1, "top_5": 0.1}, {"top_1": 0.9, "top_5": 0.9}])  # new, current
    monkeypatch.setattr(training, "examine", lambda *args: next(results))
    assert not training.update(connection, last, encoder, lambda message: None)["accepted"]
    assert training.CURRENT.read_bytes() == before


def test_skills_are_split_and_exam_questions_are_new():
    uris = [f"http://skill/{n}" for n in range(200)]
    occupations = [{"ssyk_code_2012": "2512",
                    "narrower": [{"preferred_label": "Programmerare", "exact_match": [{"esco_uri": "job"}]}],
                    "related": [{"exact_match": [{"preferred_label": f"sv {u}", "esco_uri": u}]} for u in uris]}]
    names = {u: f"skill {n}" for n, u in enumerate(uris)}
    train, exam = training.short_texts.build(occupations, names, {"job": ["coder", "programmer"]})
    assert set(train[train["kind"] == "title"]["text"]) == {"Programmerare", "coder", "programmer"}
    assert 40 < len(exam) < 80 and not set(exam["text"]) & set(train["text"])


@pytest.mark.parametrize("text, expected", [
    ("Du utvecklar AI-lösningar för vården.", True),
    ("AI kan vara ett bra stöd när du skriver din ansökan.", False),
    ("AI kan vara ett stöd i din ansökan.\nI rollen bygger du modeller med AI.", True),
    ("AI kan vara ett bra stöd\nnär du skriver din ansökan.", False),  # a line break inside the tip
    ("Vi söker en kock.", False),
])
def test_ai_in_application_tips_does_not_count(text, expected):
    assert daily_ads.mentions_ai(text) is expected
