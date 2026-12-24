"""Tests for the selection of AI headlines."""
import pytest

from job_outlook.data_collection.ai_news import kind_matches


@pytest.mark.parametrize("kind, title, expected", [
    ("jobs", "Goldman Sachs is seeing the first signs of AI taking American jobs", True),
    ("jobs", "Coinbase cuts 14% of workforce due to AI", True),
    ("jobs", "AI attacks hit at least 17 states' unemployment systems", False),
    ("jobs", "Factory cuts 200 jobs", False),
    ("jobs", "AI finds a new planet", False),
    ("progress", "Claude Opus 5", True),
    ("progress", "Startup launches AI to replace workers", False),
])
def test_headline_selection(kind, title, expected):
    assert kind_matches(kind, title) is expected
