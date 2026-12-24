"""The outlook of every job: its category, its forecast and the jobs related to it."""
import json
import sqlite3

import numpy as np
import pandas as pd

from job_outlook import store
from job_outlook.ai import forecast
from job_outlook.data_collection import ilo, jobtech
from job_outlook.data_collection.http import fetch
from job_outlook.data_collection.jobtech import TAXONOMY
from job_outlook.paths import RAW, ROOT

FIELDS_QUERY = ('{concepts(type:"occupation-field"){id narrower(type:"ssyk-level-4"){ssyk_code_2012}}}')
N_RELATED = 6
STUDY = ROOT / "reports" / "ai" / "forecast_study.json"  # made by study_forecast.py

# The 21 categories of the Swedish Public Employment Service, translated by us.
CATEGORIES = {
    "whao_Q6A_ScE": "Cleaning and waste", "ASGV_zcE_bWf": "Transport and warehousing",
    "yhCP_AqT_tns": "Installation and maintenance", "kJeN_wmw_9wX": "Natural sciences",
    "MVqp_eS8_kDZ": "Education", "bH5L_uXD_ZAX": "Military",
    "X82t_awd_Qyc": "Administration, finance and law", "9puE_nYg_crq": "Culture, media and design",
    "6Hq3_tKo_V57": "Engineering", "PaxQ_o1G_wWH": "Crafts", "Uuf1_GMh_Uvw": "Beauty and body care",
    "wTEr_CBC_bqh": "Manufacturing", "VuuL_7CH_adj": "Farming, forestry and nature",
    "NYW6_mP6_vwf": "Health care", "ScKy_FHB_7wT": "Hotels, restaurants and catering",
    "RPTn_bxG_ExZ": "Sales, purchasing and marketing", "bh3H_Y3h_5eD": "Management",
    "GazW_2TU_kJw": "Social work", "apaJ_2ja_LuF": "IT", "E7hm_BLq_fqZ": "Security",
    "j7Cq_ZJe_GkT": "Construction",
}


def load_fields() -> pd.Series:
    """SSYK code -> category."""
    path = fetch(TAXONOMY, RAW / "jobtech" / "field_occupations.json", params={"query": FIELDS_QUERY})
    concepts = json.loads(path.read_text(encoding="utf-8"))["data"]["concepts"]
    return pd.Series({job["ssyk_code_2012"]: CATEGORIES[field["id"]]
                      for field in concepts for job in field["narrower"]})


def load_exposure() -> pd.Series:
    """How well generative AI can do the tasks of each occupation, 0 to 1 (ILO, 2025)."""
    ilo.download()
    jobtech.download_crosswalk()
    table = ilo.to_ssyk(ilo.load(), jobtech.load_crosswalk())
    return table.set_index("ssyk4")["ai_exposure"]


def forecasts(connection: sqlite3.Connection) -> tuple[dict[int, pd.DataFrame], dict]:
    """The outlook for each number of months ahead, and how it was made."""
    counts = store.monthly_table(connection)
    fields, exposure = load_fields(), load_exposure()
    tables, info = {}, {"last_month": str(counts.index[-1]), "half_life": {}}
    if STUDY.exists():
        info["study"] = json.loads(STUDY.read_text())["3_months"]
    for horizon in forecast.HORIZONS:
        panel = forecast.build_panel(counts, fields, exposure, horizon)
        forecaster = forecast.Forecaster.replay(panel, horizon)
        origin = len(counts) - 1
        tables[horizon] = forecaster.outlook(origin).set_axis(counts.columns)
        info["half_life"][str(horizon)] = forecaster.choose(origin)[0]
    return tables, info


def related_jobs(connection: sqlite3.Connection) -> dict[str, list[str]]:
    """For each job, the jobs whose ads are most alike in meaning, most alike first."""
    rows = connection.execute("SELECT ssyk4, vector FROM ads WHERE vector IS NOT NULL").fetchall()
    codes = np.array([code for code, _ in rows])
    vectors = np.stack([np.frombuffer(blob, dtype=np.float16) for _, blob in rows]).astype(np.float32)
    names = np.unique(codes)
    average = np.stack([vectors[codes == name].mean(axis=0) for name in names])
    average -= average.mean(axis=0)  # remove what all ads share; the differences remain
    average /= np.linalg.norm(average, axis=1, keepdims=True)
    likeness = average @ average.T
    np.fill_diagonal(likeness, -1)
    return {name: names[np.argsort(-row)[:N_RELATED]].tolist()
            for name, row in zip(names, likeness, strict=True)}
