"""Tests for the web page and the local app. A fake app replaces the model."""
import json
from collections import Counter
from datetime import date, timedelta
import threading
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer

import numpy as np
import pandas as pd
import pytest

import run_app
from job_outlook import store
from job_outlook.ai.occupation_model import OccupationModel
from job_outlook.app import page
from job_outlook.app.jobs import FAR, NEAR, JobFinder, to_json


class FakeApp:
    current = (None, b"<p>page</p>")

    def find(self, text):
        return {"job": text}

    def status(self):
        return {"message": "", "problem": "", "version": "1"}


@pytest.fixture
def address():
    # Port 0 lets the system pick a free port.
    server = ThreadingHTTPServer(("127.0.0.1", 0), run_app.make_handler(FakeApp()))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def test_app_serves_page_and_unicode_matches(address):
    assert urllib.request.urlopen(address + "/").read() == b"<p>page</p>"
    query = urllib.parse.urlencode({"text": "رانندگی"})
    assert json.load(urllib.request.urlopen(f"{address}/match?{query}"))["job"] == "رانندگی"


@pytest.mark.parametrize("path, status", [
    ("/match?text=", 400), ("/match?text=" + "a" * 301, 400), ("/run_app.py", 404)])
def test_app_refuses_bad_requests(address, path, status):
    with pytest.raises(urllib.error.HTTPError) as error:
        urllib.request.urlopen(address + path)
    assert error.value.code == status


def test_data_cannot_break_out_of_the_script_tag():
    html = page.render({"title": "</script><b>"})
    assert "__DATA__" not in html and "</script><b>" not in html


def test_page_numbers(tmp_path, monkeypatch):
    monkeypatch.setattr(page, "load_occupation_names", lambda: {"2512": "Developers"})
    monkeypatch.setattr(page.outlook, "load_exposure", lambda: pd.Series({"2512": 0.5}))
    monkeypatch.setattr(page.outlook, "load_fields", lambda: pd.Series({"2512": "IT"}))
    connection = store.connect(tmp_path / "ads.sqlite")
    last = date(2026, 12, 23)
    days = [last - timedelta(days=n) for n in range(365)]
    ads = [(str(n), str(day), "2512", n % 2 == 0, "text") for n, day in enumerate(days)]
    store.add_days(connection, days, ads)
    store.replace_news(connection, [("1", "jobs", "2026-12-24", "AI takes jobs", "https://a.b", 9),
                                    ("2", "jobs", "2026-11-20", "AI layoffs", "https://a.b", 9)])
    occupations = page.occupation_table(connection)
    assert occupations.loc["2512", ["name", "year", "recent"]].tolist() == ["Developers", 365, 28]
    data = page.collect_data(connection, occupations, {})
    assert len(data["weeks"]) == 52 and data["weeks"][-1] == {"end": "2026-12-23", "ads": 7}
    assert data["ai_jobs"] == [["Developers", 0.5014]]
    periods = data["ai_signals"]["periods"]
    assert len(periods) == 13 and periods[-1] == {"end": "2026-12-23", "share": 1.0, "headlines": 1}
    assert periods[-2]["headlines"] == 1


def test_failed_update_keeps_the_app_running(monkeypatch):
    app = object.__new__(run_app.App)  # without loading the language model
    app.message = app.problem = ""
    monkeypatch.setattr(run_app.sys, "executable", "/usr/bin/false")
    app.update()
    assert app.message == "" and "try again" in app.problem


@pytest.fixture
def finder():
    """A finder with four jobs, without database or language model."""
    finder = object.__new__(JobFinder)
    finder.occupations = pd.DataFrame({
        "name": ["Professional nurses", "Psychiatry nurses", "Truck drivers", "Actors"],
        "category": "x", "year": [900, 80, 500, 40], "recent": 1, "exposure": [0.2, 0.3, 0.1, float("nan")],
    }, index=["2221", "2224", "8332", "2655"])
    table = pd.DataFrame({"change": [0.1, 0.3, -0.2, np.nan], "low": -0.4, "high": 0.4,
                          "chance_up": [0.6, 0.8, 0.2, np.nan]}, index=finder.occupations.index)
    finder.forecasts = {NEAR: table, FAR: table}
    finder.related = {"2221": ["8332", "2224", "2655"]}
    finder.titles = {title.casefold(): (title, code) for title, code in [
        ("Professional nurses", "2221"), ("Psychiatry nurses", "2224"), ("Lorry driver", "8332"), ("Actor", "2655")]}
    finder.headlines = {"kotlin": Counter({"8332": 9, "2221": 3}), "senior": Counter({"8332": 20, "2221": 30, "2224": 25}),
                        "rare": Counter({"2224": 2})}
    finder.model = OccupationModel(np.array(["2655", "8332"]), np.eye(2), np.zeros(2), {})
    return finder


def as_actor(text):
    """Stands in for the language model, which then says "Actors"."""
    return np.array([[1.0, 0.0]])


@pytest.mark.parametrize("text, name, source", [
    ("Lorry driver", "Truck drivers", "titles"),
    ("Truck driver", "Truck drivers", "titles"),        # a plural "s" makes no difference
    ("nurse", "Professional nurses", "titles"),         # both nurses match; the larger job wins
    ("lorry dri", "Truck drivers", "titles"),           # unfinished
    ("Senior Kotlin wizard", "Truck drivers", "ads"),   # "kotlin" is clearer than "senior"
    ("rare thing", "Actors", "model"),                  # too few headlines: the model decides
])
def test_title_is_found(finder, text, name, source):
    answer = finder.find(text, as_actor)
    assert (answer["job"]["name"], answer["source"]) == (name, source)


def test_suggestions_while_typing(finder):
    assert [item["title"] for item in finder.suggest("nur", as_actor)["items"]] == ["Professional nurses", "Psychiatry nurses"]
    assert finder.suggest("lorry dr", as_actor)["items"] == [{"title": "Lorry driver", "job": "Truck drivers"}]
    from_ads = finder.suggest("kotlin", as_actor)
    assert (from_ads["source"], from_ads["items"][0]["job"]) == ("ads", "Truck drivers")
    assert finder.suggest("act driver", as_actor)["source"] == "model"  # only the last word may be unfinished
    assert finder.suggest("???", as_actor)["source"] == "model"


def test_related_jobs_are_ranked_by_outlook(finder):
    related = finder.find("nurse", as_actor)["related"]
    assert [job["name"] for job in related] == ["Psychiatry nurses", "Professional nurses", "Truck drivers", "Actors"]
    assert [job["direction"] for job in related] == ["up", "unclear", "down", "unknown"]
    assert related[1]["chosen"] and to_json(related)  # missing numbers must not break the page
