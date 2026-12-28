"""Forecast whether the demand for each job goes up or down.

Demand means the number of job ads. The forecast compares the coming months with the same
months one year earlier, so ordinary seasonal ups and downs cancel out.

Older data counts less. A month that is one "half-life" old has half the weight of the
newest month, two half-lives a quarter, and so on:

    weight = 0.5 ** (age / half_life)

The half-life is not guessed. For every candidate we look at how large its errors were
in the past, and use the one with the smallest errors. This choice is made again with
every update, using only forecasts whose outcome is already known.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

# Months ahead. We also tried 12 months, but on past data that was no better than saying
# "nothing changes" (see study_forecast.py), so it is not offered.
HORIZONS = (3, 6)
HALF_LIVES = (6, 12, 24, 48, 96)            # months; there is always some decay
STRENGTHS = (300.0, 3000.0, 10000.0, 30000.0)  # how strongly the model is pulled to "no change"
CHOICE_MONTHS = 24   # the half-life is judged on this many most recent known outcomes
MIN_ADS = 60         # jobs with fewer ads in 12 months jump around too much to forecast
SIZE_LIMITS = (300, 1500)  # small, middle and large jobs; small ones are harder to forecast
SMOOTHING = 5        # added to counts, so that tiny numbers do not explode


def _growth(new: pd.DataFrame, old: pd.DataFrame) -> pd.DataFrame:
    """Growth on a log scale: 0 is no change; +0.1 is about +10 %, -0.1 about -10 %."""
    return np.log(new + SMOOTHING) - np.log(old + SMOOTHING)


@dataclass
class Panel:
    """Everything the model may look at (inputs) and what it should predict (outcome)."""
    inputs: np.ndarray    # month x job x feature
    outcome: np.ndarray   # month x job; missing while the future is unknown
    usable: np.ndarray    # month x job; enough ads to say something
    size: np.ndarray      # month x job; 0 small, 1 middle, 2 large
    names: list[str]


def build_panel(counts: pd.DataFrame, field: pd.Series, exposure: pd.Series, horizon: int) -> Panel:
    """`counts` has a row per month and a column per job."""
    last_3, last_12 = counts.rolling(3).sum(), counts.rolling(12).sum()
    recent, yearly = _growth(last_3, last_3.shift(12)), _growth(last_12, last_12.shift(12))

    def of_field(sums: pd.DataFrame) -> pd.DataFrame:
        """Growth of the whole field (health care, IT, ...) that each job belongs to."""
        by_field = sums.T.groupby(field.reindex(counts.columns)).sum().T
        growth = _growth(by_field, by_field.shift(12))
        return growth[field.reindex(counts.columns)].set_axis(counts.columns, axis=1)

    def of_market(sums: pd.DataFrame) -> pd.DataFrame:
        total = sums.sum(axis=1, min_count=1).to_frame()
        growth = _growth(total, total.shift(12)).iloc[:, 0].to_numpy()
        return pd.DataFrame(np.repeat(growth[:, None], counts.shape[1], axis=1), counts.index, counts.columns)

    risk = exposure.reindex(counts.columns)
    risk = ((risk - risk.mean()) / risk.std()).fillna(0).to_numpy()
    features = {
        "always": pd.DataFrame(1.0, counts.index, counts.columns),
        "last 3 months": recent,
        "last 12 months": yearly,
        "field, last 3 months": of_field(last_3),
        "field, last 12 months": of_field(last_12),
        "market, last 3 months": of_market(last_3),
        "market, last 12 months": of_market(last_12),
        "AI exposure": pd.DataFrame(np.tile(risk, (len(counts), 1)), counts.index, counts.columns),
    }
    coming = counts.rolling(horizon).sum().shift(-horizon)          # the months ahead
    year_before = counts.rolling(horizon).sum().shift(12 - horizon)  # the same months last year
    inputs = np.stack([frame.to_numpy(float) for frame in features.values()], axis=2)
    usable = (last_12.to_numpy() >= MIN_ADS) & np.isfinite(inputs).all(axis=2)
    size = np.digitize(last_12.to_numpy(), SIZE_LIMITS)
    return Panel(inputs, _growth(coming, year_before).to_numpy(), usable, size, list(features))


def fit(panel: Panel, origin: int, horizon: int, half_life: float, strength: float) -> np.ndarray:
    """Learn one weight per input, from outcomes that were known in month `origin`."""
    months = np.arange(origin - horizon + 1)  # later months still wait for their outcome
    age = origin - months
    importance = 0.5 ** (age / half_life)
    usable = panel.usable[months] & np.isfinite(panel.outcome[months])
    rows, jobs = np.nonzero(usable)
    x, y, weight = panel.inputs[rows, jobs], panel.outcome[rows, jobs], importance[rows]
    # Weighted ridge regression: least squares, plus a pull of all weights towards zero.
    weight = weight * len(weight) / weight.sum()
    return np.linalg.solve((x * weight[:, None]).T @ x + strength * np.eye(x.shape[1]), (x * weight[:, None]).T @ y)


def first_origin(panel: Panel, horizon: int) -> int:
    """The first month with at least one year of known outcomes to learn from."""
    return int(np.argmax(panel.usable.any(axis=1))) + 12 + horizon


@dataclass
class Forecaster:
    """Forecasts of every candidate for every month in the past, made as if in that month."""
    panel: Panel
    horizon: int
    past: dict[tuple[float, float], np.ndarray]  # (half-life, strength) -> month x job

    @classmethod
    def replay(cls, panel: Panel, horizon: int,
               half_lives: tuple[float, ...] = HALF_LIVES) -> "Forecaster":
        n_months, start = len(panel.inputs), first_origin(panel, horizon)
        past = {}
        for candidate in [(h, s) for h in half_lives for s in STRENGTHS]:
            forecasts = np.full(panel.outcome.shape, np.nan)
            for origin in range(start, n_months):
                forecasts[origin] = panel.inputs[origin] @ fit(panel, origin, horizon, *candidate)
            past[candidate] = np.where(panel.usable, forecasts, np.nan)
        return cls(panel, horizon, past)

    def choose(self, origin: int) -> tuple[float, float]:
        """The candidate with the smallest errors among outcomes known in month `origin`."""
        known = slice(max(0, origin - self.horizon + 1 - CHOICE_MONTHS), origin - self.horizon + 1)
        errors = {candidate: np.nanmean(np.abs(f[known] - self.panel.outcome[known]))
                  if np.isfinite(f[known]).any() else np.inf for candidate, f in self.past.items()}
        return min(errors, key=errors.get)

    def forecast(self, origin: int) -> np.ndarray:
        return self.past[self.choose(origin)][origin]

    def past_surprises(self, origin: int) -> list[np.ndarray]:
        """Outcome minus forecast in recent known months, for small, middle and large jobs."""
        last_known = origin - self.horizon
        first = max(first_origin(self.panel, self.horizon) + self.horizon, last_known + 1 - CHOICE_MONTHS)
        months = range(first, last_known + 1)
        surprises = np.array([self.panel.outcome[m] - self.forecast(m) for m in months])
        sizes = self.panel.size[first:last_known + 1]
        known = np.isfinite(surprises)
        return [np.sort(surprises[known & (sizes == size)]) for size in range(len(SIZE_LIMITS) + 1)]

    def outlook(self, origin: int) -> pd.DataFrame:
        """For each job: expected change, the range that held in 8 of 10 past cases, and the
        chance that demand goes up. All follow from how wrong earlier forecasts were."""
        expected = self.forecast(origin)
        surprises = self.past_surprises(origin)
        rows = []
        for value, size in zip(expected, self.panel.size[origin], strict=True):
            past = surprises[size]
            if np.isnan(value) or not len(past):
                rows.append((np.nan,) * 4)
                continue
            low, high = value + np.quantile(past, [0.1, 0.9])
            rows.append((np.expm1(value), np.expm1(low), np.expm1(high), float(np.mean(value + past > 0))))
        return pd.DataFrame(rows, columns=["change", "low", "high", "chance_up"])
