# %% [markdown]
# # First look at the Phase 0 data
# In VS Code, click **Run Cell** above each block. Run `run_phase0.py` once before this.

# %% Setup: find the project folder so that our own package can be imported
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] if "__file__" in globals() else Path.cwd()
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd

from job_outlook.data_collection import eurostat, jobtech, scb

# %% Swedish employees: nurses (2221) and software developers (2512)
# The three "regimes" are three counting methods. Do not compare across them.
employees = scb.load()
print(employees[employees["ssyk4"].isin(["2221", "2512"])]
      .pivot(index="year", columns=["ssyk4", "regime"], values="employees"))

# %% EU: ICT professionals (ISCO 25), thousand persons
lfs = eurostat.load("employment_isco2")
print(lfs[(lfs["isco08"] == "OC25") & lfs["geo"].isin(["DE", "FI", "NL", "FR", "SE"])]
      .pivot(index="time", columns="geo", values="value"))

# %% Most frequent enriched skills in the 2025 ad sample (mentions, not true demand)
ads = jobtech.load_sample(2025)
print(ads.explode("skills")["skills"].value_counts().head(20))
