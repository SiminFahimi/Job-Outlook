# Job Outlook

A small app for the Swedish job market. Type a job title. The app finds the job, forecasts whether demand
for it will rise or fall, and compares it with related jobs. It collects new job ads every day and retrains itself.

Demand means the **number of job ads**. It is not the number of people in work, or their pay.

## راه‌اندازی در VS Code

1. همین پوشه را در VS Code باز کنید (File → Open Folder) و افزونهٔ Python را نصب کنید.
2. از نوار کناری **Run and Debug** گزینهٔ **Open the app (HTML page)** را انتخاب کنید و F5 بزنید.
3. صفحه خودش در مرورگر باز می‌شود. برای توقف، دکمهٔ مربع قرمز را بزنید.
4. تا وقتی برنامه باز است، هر ساعت بررسی می‌کند و اگر روز جدیدی باشد داده و مدل را به‌روز می‌کند.

## Set up on another computer

Needs Python 3.12, on macOS or Linux. The first start downloads about 1.5 GB and takes roughly half an hour or more.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run_app.py
```

| Command | What it does |
|---|---|
| `run_app.py` | Opens the app at http://127.0.0.1:8765 and keeps it up to date |
| `update.py` | One update without the page: news, ads, monthly counts, model |
| `study_forecast.py` | Tests the forecast on past years (under a minute) |
| `study_model.py` | Compares the job model with an old model and with plain word matching (some minutes) |
| `build_report.py` | Draws the figures and prints the technical report to PDF (needs Google Chrome) |
| `-m pytest` | Runs the tests |

## How it works

1. **Collect** (`src/job_outlook/ingest.py`). All ads of the last 12 months, plus monthly counts per job since 2016.
2. **Understand the title** (`src/job_outlook/app/jobs.py`). The page lists matching titles while you type and says so if
   there are none. Then the words in real ad headlines decide ("Android engineer"). If they do not help either, a
   language model turns the text into numbers and a classifier, trained on ads, titles and skills, picks the job.
3. **Forecast** (`src/job_outlook/ai/forecast.py`). Ridge regression on the growth of the job, its category and the
   whole market, and on AI exposure. It predicts the change against the same months last year.
4. **Compare** (`src/job_outlook/ai/outlook.py`). Jobs have 21 categories. Related jobs are those whose ads are most alike.
5. **Learn again** (`src/job_outlook/ai/training.py`). Each new job model is tested on the latest 7 days and replaces
   the old one only if it does at least as well. The forecast is recalculated at every start and update.

### Older data counts less

A month's weight is `0.5 ** (age / half_life)`. The program tries half-lives of 6, 12, 24, 48 and 96 months
and keeps the one with the smallest errors in past forecasts whose outcome is known.

## How good is the forecast?

Every month of the past was forecast as if the future were unknown (`reports/ai/forecast_study.json`).

| 3 months ahead, Sep 2020 to Aug 2026 | Average error (log) | Right direction | Better of two jobs in a category |
|---|---|---|---|
| **Our model** | 0.262 | 76.0 % | 70.9 % |
| Rule: half of the recent growth continues | 0.264 | 76.0 % | 70.1 % |
| Model with equal weights for all years | 0.261 | 76.3 % | 71.0 % |
| Model without AI exposure | 0.262 | 75.9 % | 70.9 % |
| No change | 0.343 | - | 50.0 % |

What this means:

- It is clearly better than assuming no change. It does not beat the simple rule on error or direction, but it
  ranks jobs in a category better (95 % interval of the gain: 0.6 to 1.3 points; at 6 months 1.4 to 3.6).
- Decaying weights and AI exposure **did not improve** the forecast. The best half-life is the longest one tried.
- For 6 months the model picks the better of two jobs more often than the rule (71.0 % against 68.5 %), but its
  average error is larger (0.267 against 0.237). So the page uses 6 months to rank related jobs, not as the main forecast.
- For 12 months it was no better than "no change", so the app does not show it.
- Ranges meant to hold in 80 % of cases held in 76 %. High and low chances of growth were somewhat too confident.
- The design was adjusted while looking at these same years, so expect slightly worse results in future.
- The forecast changes when a month is complete, not every day.

AI news is shown as background only. The headlines cover one year and rarely name a job, so they cannot be tested as an input.

## Where things are

| Path | Content |
|---|---|
| `src/job_outlook/data_collection/` | One file per data source |
| `src/job_outlook/ai/` | Models |
| `src/job_outlook/app/` | The web page |
| `data/processed/ads.sqlite` | The local database |
| `models/` | The model in use, the previous one and the history |
| `reports/` | Results of the studies |
| `reports/job_outlook_report/` | The technical report, as HTML and PDF |
| `run_phase0.py`, `run_skill_matcher.py`, `RESEARCH_PLAN.md`, `DATASET_AUDIT.md`, `LITERATURE_REVIEW.md` | The first, Europe-wide feasibility study |

Ad texts can contain names. `data/` and `models/` are excluded from Git; do not publish them.
