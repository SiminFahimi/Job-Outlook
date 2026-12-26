"""Fast tests on small hand-made inputs: no internet, no downloaded files."""
import json

import numpy as np
import pandas as pd
import pytest

from job_outlook.analysis import sweden
from job_outlook.data_collection import http, ilo, jobtech, scb
from job_outlook.data_collection.eurostat import jsonstat_to_frame
from job_outlook.preprocessing.occupations import harmonise_ssyk, is_country, isco_digits


def test_jsonstat_positions_flags_and_missing_values():
    payload = {
        "id": ["geo", "time"], "size": [2, 3],
        "dimension": {"geo": {"category": {"index": {"DE": 0, "SE": 1}}},
                      "time": {"category": {"index": {"2020": 0, "2021": 1, "2022": 2}}}},
        "value": {"0": 1.5, "5": 9.0}, "status": {"5": "b", "4": "|C"},
    }
    d = jsonstat_to_frame(payload).set_index(["geo", "time"])
    assert len(d) == 3
    assert d.loc[("DE", "2020"), "value"] == 1.5
    assert d.loc[("SE", "2022"), "value"] == 9.0 and d.loc[("SE", "2022"), "flag"] == "b"
    assert np.isnan(d.loc[("SE", "2021"), "value"])  # confidential, never zero


@pytest.mark.parametrize("code,expected", [
    ("OC251", "251"), ("OC25", "25"), ("OC1-3", None), ("OC4_5", None), ("TOTAL", None), ("NRP", None)])
def test_isco_digits(code, expected):
    assert isco_digits(code) == expected


def test_is_country_excludes_regions_and_aggregates():
    assert is_country(pd.Series(["DE", "DE1", "EU27_2020", "EA21"])).tolist() == [True, False, False, False]


def test_harmonise_ssyk_only_changes_split_manager_codes():
    codes = pd.Series(["1211", "1111", "2512", "5322"])
    assert harmonise_ssyk(codes, {"1210", "1111", "2512"}).tolist() == ["1210", "1111", "2512", "5322"]


def test_scb_parse_turns_dots_into_missing():
    payload = {"data": [{"key": ["2512", "2020"], "values": ["10"]}, {"key": ["2513", "2020"], "values": [".."]}]}
    d = scb.parse(payload, "bas_2020_2024")
    assert d["employees"].iloc[0] == 10 and np.isnan(d["employees"].iloc[1])


def test_parse_ad_drops_personal_data_and_survives_missing_fields():
    ad = {"id": "1", "occupation_group": [{"legacy_ams_taxonomy_id": "2512"}],
          "keywords": {"enriched": {"skill": ["sql", "python", "sql"]}},
          "application_contacts": [{"name": "Someone"}], "employer": {"name": "X"}}
    parsed = jobtech.parse_ad(ad)
    assert parsed["skills"] == ["python", "sql"]
    assert "Someone" not in json.dumps(parsed) and "employer" not in parsed
    assert jobtech.parse_ad({"id": "2", "keywords": None, "occupation_group": None})["ssyk4"] is None


def test_regimes_are_not_mixed_in_yearly_change():
    rows = [("2512", y, 1000 * f, r) for r, years, f in [
        ("register_2014_2018", range(2014, 2019), 2), ("register_2019_2021", range(2019, 2022), 3),
        ("bas_2020_2024", range(2020, 2025), 4)] for y in years]
    out = sweden.yearly_change(pd.DataFrame(rows, columns=["ssyk4", "year", "employees", "regime"]))
    assert out.loc[out["crosses_method_change"], "median_abs_change"].tolist() == [0.5]
    assert (out.loc[~out["crosses_method_change"], "median_abs_change"] == 0).all()


def test_ai_exposure_is_averaged_over_tasks_and_linked_codes():
    def job(code, *scores):
        return {"name": f"{code} - Job", "risk": "Not Exposed",
                "children": [{"name": f"( {s} ) - task (2 of 3)", "risk": "Low"} for s in scores]}
    exposure = ilo.parse({"name": "ISCO-08", "children": [{"name": "25 - ICT", "children": [
        job("2511", 0.2, 0.4), job("2512", 0.7)]}]})
    assert exposure["ai_exposure"].round(6).tolist() == [0.3, 0.7]
    links = pd.DataFrame({"ssyk4": ["2512", "9999"], "isco4": [["2511", "2512"], ["8888"]]})
    result = ilo.to_ssyk(exposure, links).set_index("ssyk4")["ai_exposure"]
    assert result["2512"] == 0.5 and np.isnan(result["9999"])


def test_months_covered_ignores_other_years_and_stray_ads():
    ads = pd.DataFrame({"ad_id": range(101), "file_year": 2025, "ssyk4": "2512", "skills": [["sql"]] * 101,
                        "published": ["2025-12-01"] * 99 + ["2025-05-01", "2024-12-31"]})
    employees = pd.DataFrame({"ssyk4": ["2512", "2513", "0002"]})
    assert sweden.sample_quality(ads, employees, {"2512"}).loc[2025, "months_covered"] == 1
    density = sweden.estimated_ads_per_occupation(ads, employees, {"2512"})
    assert density.to_dict() == {"2512": 10100, "2513": 0}  # unknown occupation is left out


def test_fetch_caches_and_records_provenance(tmp_path, monkeypatch):
    class Reply:
        content, url = b"data", "https://example.org/x"
        def raise_for_status(self): pass

    calls = []
    class Session:
        def get(self, *a, **k):
            calls.append(a)
            return Reply()

    monkeypatch.setattr(http, "new_session", Session)
    monkeypatch.setattr(http, "ROOT", tmp_path)
    monkeypatch.setattr(http, "PROVENANCE", tmp_path / "meta" / "provenance.json")
    target = tmp_path / "raw" / "x.json"
    http.fetch("https://example.org/x", target)
    http.fetch("https://example.org/x", target)
    assert len(calls) == 1 and target.read_bytes() == b"data"
    assert json.loads(http.PROVENANCE.read_text())["raw/x.json"]["bytes"] == 4
