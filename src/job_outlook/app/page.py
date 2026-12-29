"""Build the HTML page. All numbers come from the database or the model history."""
import json
import sqlite3
from datetime import timedelta
from pathlib import Path

import pandas as pd

from job_outlook import store
from job_outlook.ai import outlook, training
from job_outlook.data_collection.scb_names import load_occupation_names
from job_outlook.paths import ROOT

TEMPLATE = Path(__file__).with_name("template.html")
PAGE = ROOT / "reports" / "index.html"
PERIOD_DAYS = 28  # AI news and ads are compared in blocks of 4 weeks
MIN_ADS_FOR_SHARE = 300  # a percentage of fewer ads says little


def occupation_table(connection: sqlite3.Connection) -> pd.DataFrame:
    """For every occupation: ads in the last year, in the last 4 weeks, and about AI."""
    table = store.query(connection, """
        SELECT ssyk4, COUNT(*) AS year, SUM(ai) AS ai,
               SUM(day > (SELECT DATE(MAX(day), '-28 days') FROM days)) AS recent
        FROM ads WHERE ssyk4 IS NOT NULL GROUP BY ssyk4 ORDER BY year DESC""")
    names = load_occupation_names()
    table["name"] = [names.get(code, f"Occupation {code}").strip() for code in table["ssyk4"]]
    # Two different jobs can share an English name; the code tells them apart.
    twins = table["name"].duplicated(keep=False)
    table.loc[twins, "name"] += " (" + table["ssyk4"] + ")"
    table = table.set_index("ssyk4")
    table["exposure"] = outlook.load_exposure().reindex(table.index)
    table["category"] = outlook.load_fields().reindex(table.index)
    return table


def ai_signals(connection: sqlite3.Connection, occupations: pd.DataFrame) -> dict:
    """AI news next to the ads for the jobs that AI could affect most.

    "Most exposed" means the quarter of occupations with the highest ILO score. We use
    their share of all ads, because the total number of ads changes with the season.
    """
    exposed = occupations.index[occupations["exposure"] >= occupations["exposure"].quantile(0.75)]
    ads = store.query(connection, "SELECT day, ssyk4, COUNT(*) AS ads FROM ads GROUP BY day, ssyk4")
    news = store.query(connection, "SELECT * FROM news ORDER BY day DESC, votes DESC")
    last_day = pd.to_datetime(ads["day"].max())

    def period(days: pd.Series) -> pd.Series:
        """0 for the latest 4 weeks, 1 for the 4 weeks before, and so on."""
        return (last_day - pd.to_datetime(days)).dt.days.clip(lower=0) // PERIOD_DAYS

    total = ads.groupby(period(ads["day"]))["ads"].sum()
    in_exposed = ads[ads["ssyk4"].isin(exposed)]
    share = in_exposed.groupby(period(in_exposed["day"]))["ads"].sum() / total
    job_news = news[news["kind"] == "jobs"]
    headlines = job_news.groupby(period(job_news["day"])).size()
    n_periods = store.WINDOW_DAYS // PERIOD_DAYS
    return {
        "periods": [{
            "end": f"{last_day.date() - timedelta(days=int(age) * PERIOD_DAYS)}",
            "share": round(float(share.get(age, 0)), 4),
            "headlines": int(headlines.get(age, 0)),
        } for age in reversed(range(n_periods))],
        "exposed_jobs": len(exposed),
        "headlines": len(job_news),
        "latest": {kind: group.head(6)[["day", "title", "link"]].to_dict("records")
                   for kind, group in news.groupby("kind")},
    }


def ads_per_week(connection: sqlite3.Connection) -> list[dict]:
    """Ads in each of the last 52 weeks. A week ends on the weekday of the newest day."""
    days = pd.Series(store.ads_per_day(connection))
    days.index = pd.to_datetime(days.index)
    weeks = days.tail(52 * 7).groupby((days.index.max() - days.tail(52 * 7).index).days // 7).sum()
    end = days.index.max()
    return [{"end": f"{end.date() - timedelta(weeks=int(age))}", "ads": int(ads)}
            for age, ads in weeks.sort_index(ascending=False).items()]


def collect_data(connection: sqlite3.Connection, occupations: pd.DataFrame,
                 forecast_info: dict) -> dict:
    """Everything the page shows."""
    days = list(store.ads_per_day(connection))
    common = occupations[occupations["year"] >= MIN_ADS_FOR_SHARE]
    ai_share = (common["ai"] / common["year"]).sort_values(ascending=False).head(10)
    return {
        "first_day": days[0],
        "last_day": days[-1],
        "ads": int(sum(store.ads_per_day(connection).values())),
        "weeks": ads_per_week(connection),
        "forecast": forecast_info,
        "ai_total": round(float(occupations["ai"].sum() / occupations["year"].sum()), 4),
        "ai_jobs": [[occupations.at[code, "name"], round(float(share), 4)]
                    for code, share in ai_share.items()],
        "ai_signals": ai_signals(connection, occupations),
        "rounds": training.load_history()[-12:],
    }


def render(data: dict) -> str:
    """Put the data into the template."""
    # "</" inside the data could end the <script> tag early, so it is written as "<\/".
    as_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return TEMPLATE.read_text(encoding="utf-8").replace("__DATA__", as_json)
