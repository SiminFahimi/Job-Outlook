"""Tests for the demand forecast, on made-up numbers with a known answer."""
import numpy as np
import pandas as pd
import pytest

from job_outlook.ai import forecast


def make_counts(growth_by_job, n_months=96, seed=0):
    """Jobs with a strong summer dip and a constant yearly growth."""
    rng = np.random.default_rng(seed)
    months = np.arange(n_months)
    season = 1 + 0.4 * np.cos(2 * np.pi * months / 12)
    return pd.DataFrame({f"{i:04}": rng.poisson(300 * season * np.exp(g * months / 12))
                         for i, g in enumerate(growth_by_job)},
                        index=pd.period_range("2016-01", periods=n_months, freq="M")).astype(float)


@pytest.fixture
def panel():
    growth = np.linspace(-0.2, 0.2, 30)
    counts = make_counts(growth)
    field = pd.Series(np.where(growth < 0, "a", "b"), index=counts.columns)
    exposure = pd.Series(np.linspace(0, 1, 30), index=counts.columns)
    return forecast.build_panel(counts, field, exposure, horizon=6)


def test_outcome_compares_with_the_same_months_a_year_earlier():
    counts = make_counts([0.0])
    counts.iloc[:, 0] = np.arange(96.0)
    panel = forecast.build_panel(counts, pd.Series({"0000": "a"}), pd.Series({"0000": 0.5}), horizon=3)
    coming, year_before = 61 + 62 + 63, 49 + 50 + 51
    assert panel.outcome[60, 0] == pytest.approx(np.log(coming + 5) - np.log(year_before + 5))
    assert np.isnan(panel.outcome[-1, 0])


def test_forecast_finds_growing_and_shrinking_jobs(panel):
    predicted = forecast.Forecaster.replay(panel, 6).forecast(95)
    assert (predicted[:10] < 0).all() and (predicted[-10:] > 0).all()


def test_forecast_never_uses_the_future(panel):
    before = forecast.fit(panel, 60, 6, 12, 30.0)
    panel.outcome[55:] = 99  # month 55 looks 6 months ahead, to month 61: not known in month 60
    assert np.array_equal(before, forecast.fit(panel, 60, 6, 12, 30.0))
    panel.outcome[54] = 99   # this one is known
    assert not np.array_equal(before, forecast.fit(panel, 60, 6, 12, 30.0))


def test_short_half_life_follows_the_newest_months(panel):
    # The world changes: demand always fell, but in the last known months it rises.
    panel.inputs[:] = 0
    panel.inputs[:, :, 0] = 1
    panel.outcome[:] = -0.3
    panel.outcome[80:] = 0.3
    short = forecast.fit(panel, 95, 6, 6, 1.0)[0]
    long = forecast.fit(panel, 95, 6, 96, 1.0)[0]
    assert short > 0 > long
