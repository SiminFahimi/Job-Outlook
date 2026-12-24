"""How good is the demand forecast? We replay the past to find out.

For every month since 2020 the program forgets everything that came later, makes its
forecast, and compares it with what really happened.

    python study_forecast.py     # needs the database made by update.py; takes seconds
"""
import json
import sys
from dataclasses import replace
from pathlib import Path

# Let Python find our own package in the "src" folder.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import numpy as np
import pandas as pd

from job_outlook import store
from job_outlook.ai import forecast, outlook
from job_outlook.paths import ROOT

RESULTS = ROOT / "reports" / "ai" / "forecast_study.json"
BLOCK_MONTHS = 6    # neighbouring months overlap, so the bootstrap draws them in blocks
CLEAR_CHANGE = 0.1  # log scale, about 10 %; smaller changes are not counted as up or down


def right_pairs(predicted: np.ndarray, actual: np.ndarray, field: np.ndarray) -> float:
    """Of two jobs in the same field: how often did we pick the one that did better?"""
    right, total = 0.0, 0
    for name in np.unique(field):
        p, a = predicted[field == name], actual[field == name]
        first, second = np.triu_indices(len(p), k=1)
        gap = a[first] - a[second]
        clear = np.abs(gap) > CLEAR_CHANGE
        agreement = np.sign(p[first] - p[second])[clear] * np.sign(gap[clear])
        right += (agreement > 0).sum() + 0.5 * (agreement == 0).sum()  # a tie is half right
        total += clear.sum()
    return right / total


def judge(predicted: np.ndarray, actual: np.ndarray, field: np.ndarray) -> dict[str, float]:
    clear = np.abs(actual) > CLEAR_CHANGE
    return {"error": np.abs(predicted - actual).mean(),
            "right_direction": (np.sign(predicted) == np.sign(actual))[clear].mean(),
            "right_pairs": right_pairs(predicted, actual, field)}


def interval(differences: np.ndarray) -> list[float]:
    """95 % interval of the average monthly difference (moving-block bootstrap)."""
    rng, n = np.random.default_rng(0), len(differences)
    starts = rng.integers(0, n - BLOCK_MONTHS + 1, size=(5000, -(-n // BLOCK_MONTHS)))
    months = (starts[:, :, None] + np.arange(BLOCK_MONTHS)).reshape(5000, -1)[:, :n]
    return [round(float(x), 4) for x in np.percentile(differences[months].mean(axis=1), [2.5, 97.5])]


def study(counts: pd.DataFrame, field: pd.Series, exposure: pd.Series, horizon: int) -> dict:
    panel = forecast.build_panel(counts, field, exposure, horizon)
    forecaster = forecast.Forecaster.replay(panel, horizon)
    # Two variations show what our own ideas add: decaying weights and AI exposure.
    equal_weights = forecast.Forecaster.replay(panel, horizon, half_lives=(np.inf,))
    without = panel.inputs.copy()
    without[:, :, panel.names.index("AI exposure")] = 0
    without_ai = forecast.Forecaster.replay(replace(panel, inputs=without), horizon)
    fields = field.reindex(counts.columns).to_numpy(str)
    recent_growth = panel.inputs[:, :, panel.names.index("last 3 months")]
    start = forecast.first_origin(panel, horizon) + 2 * horizon + 12

    scores, ranges, chances, came_up = [], [], [], []
    for origin in range(start, len(counts) - horizon):
        actual, table = panel.outcome[origin], forecaster.outlook(origin)
        known = np.isfinite(actual) & panel.usable[origin] & table["change"].notna().to_numpy()
        for name, predicted in {"model": forecaster.forecast(origin),
                                "all_years_weigh_the_same": equal_weights.forecast(origin),
                                "without_ai_exposure": without_ai.forecast(origin),
                                "no_change": np.zeros(len(actual)),
                                "half_of_recent_growth": recent_growth[origin] / 2}.items():
            scores.append({"method": name, "year": str(counts.index[origin])[:4],
                           **judge(predicted[known], actual[known], fields[known])})
        real = np.expm1(actual[known])
        ranges += list((real >= table["low"][known]) & (real <= table["high"][known]))
        chances += list(table["chance_up"][known])
        came_up += list(real > 0)

    scores = pd.DataFrame(scores)
    groups = pd.cut(pd.Series(chances), [0, 0.2, 0.35, 0.5, 0.65, 0.8, 1], include_lowest=True)
    check = pd.DataFrame({"said": chances, "happened": came_up}).groupby(groups, observed=True)
    by_method = {name: rows.drop(columns=["method", "year"]).to_numpy() for name, rows in scores.groupby("method")}
    errors_by_year = scores.pivot_table(index="year", columns="method", values="error")
    return {
        "forecasts_from": str(counts.index[start]), "forecasts_until": str(counts.index[-horizon - 1]),
        "methods": scores.drop(columns="year").groupby("method").mean().round(3).to_dict("index"),
        # Model minus the other method; below zero is good for errors, above zero for the rest.
        "model_minus": {name: {metric: interval(by_method["model"][:, i] - values[:, i])
                               for i, metric in enumerate(["error", "right_direction", "right_pairs"])}
                        for name, values in by_method.items() if name != "model"},
        "error_by_year": errors_by_year.round(3).to_dict("index"),
        "months": len(by_method["model"]), "forecasts": len(ranges),
        "range_was_right": round(float(np.mean(ranges)), 3),
        "chance_up_check": check.mean().round(3).assign(cases=check.size()).to_dict("records"),
        "half_life_now": forecaster.choose(len(counts) - 1)[0],
    }


def main() -> None:
    counts = store.monthly_table(store.connect())
    results = {f"{horizon}_months": study(counts, outlook.load_fields(), outlook.load_exposure(), horizon)
               for horizon in (*forecast.HORIZONS, 12)}
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    RESULTS.write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
