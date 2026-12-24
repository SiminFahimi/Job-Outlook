# Research plan and Phase 0 feasibility report

24 December 2026

> **Later the same day the project changed direction.** It is now an app that forecasts demand for a job title
> in Sweden (see `README.md`). This file records the earlier feasibility study.
>
> The app's forecast was tested on all years from 2020 to 2026, **including the years reserved below as the
> final test**. Those years can no longer serve as an untouched test for Gap A; use months from December 2026 on.

## Verdict

**Feasible, but narrower than the original idea.** Public skill data over time was found for Sweden only.
A Europe-wide study of skills and forecasts is not possible with the open data found so far.
Whether the result is publishable depends on a deeper literature check and on the results.

## The project in short

- **Research contribution:** a fair test of whether the *skill content* of job ads improves forecasts of occupational demand, beyond ad volume and past values.
- **Software product:** a pipeline and later a recommender. They support the research but are not the contribution.

## Main facts from Phase 0

1. Sweden has over 7 million open job ads, with skills extracted for 2016-2026.
2. Official Swedish employment has four method changes since 2013. Only six clean yearly changes overlap with enriched ads. That is too few for strong conclusions about yearly employment.
3. Monthly ad counts give 120 months (2016-2025) for up to about 400 occupations. That is enough for a proper forecasting test.
4. Eighteen countries have comparable yearly ad volumes for 2019-2025, without skills.
5. ESCO describes occupations at one point in time. It cannot supply trends.

## Research gaps considered

### Gap A. Does skill content improve occupational demand forecasts?

- **Question:** do skill features lower out-of-sample error compared with the same model using only history and ad volume?
- **Literature:** Lovaglio & Mezzanzanica (2026) use ad volume; Dawson et al. (2020) predict shortage labels; Job-SDF forecasts skills.
- **Unresolved:** the added value of skill content for occupational demand. Not found in our first search.
- **Data:** JobTech ads, SCB employment, JobTech taxonomy.
- **Method:** ablation with rolling-origin evaluation.
- **Feasibility:** high for ad demand, low for yearly employment.
- **Contribution:** a clear answer, positive or negative, with open data and code.
- **Risks:** skills may only repeat what volume says; enrichment may leak future information; one country.

### Gap B. Does pooling countries help where data is short?

- **Question:** does a model trained on 18 countries beat a national model for ISCO 2-digit employment?
- **Literature:** Lovaglio (2024) already does cross-learning for 30 countries.
- **Unresolved:** whether ad volume adds value when pooled, and for which countries.
- **Data:** `lfsa_egai2d`, `jvs_a_isco3_r1`.
- **Method:** leave-one-country-out, pooled against local models.
- **Feasibility:** medium. Seven years, with a break in 2021.
- **Contribution:** smaller, but truly European.
- **Risks:** short period, COVID, ad data under development.

### Gap C. Do forecasts make career recommendations better?

- **Question:** do forecast-aware rankings point people to occupations that later had more demand, without losing skill fit?
- **Literature:** Dawson et al. (2021) combine skills and market variables; Süalp et al. (2026) find ESCO skills add little.
- **Unresolved:** the value of *forecast* rather than current demand.
- **Data:** Gap A's forecasts, ESCO, and real career histories, which were not found in open Swedish data.
- **Method:** compare rankings on later demand and skill fit.
- **Feasibility:** medium for demand outcomes, low for personal outcomes.
- **Contribution:** useful extension of Gap A.
- **Risks:** no ground truth for whether a recommendation helped someone.

## Ranking

Scores are my judgement, from 1 (weak) to 5 (strong).

| Criterion | A | B | C |
|---|---|---|---|
| Scientific significance | 4 | 3 | 4 |
| European policy relevance | 3 | 5 | 4 |
| Data availability | 4 | 3 | 2 |
| Technical feasibility | 4 | 4 | 2 |
| Potential for a publishable result | 4 | 2 | 3 |
| Fit for one researcher | 5 | 4 | 2 |
| **Total** | **24** | **21** | **17** |

## Recommendation

- **Primary: Gap A.** It has the best data, a question that can be proven wrong, and a useful answer either way.
- **Backup: Gap B.** It needs no skill data and all of its data is already tested.
- **Gap C** becomes the applied chapter, built on Gap A's forecasts.

### What happens to the original questions

| Question | Role |
|---|---|
| RQ1 trends | Descriptive chapter: Sweden in detail, 18 countries in outline |
| RQ2 skills | Sweden only |
| RQ3 forecasting | **Central question** |
| RQ4 cross-country | Secondary, ad volume only |
| RQ5 recommendation | Applied chapter, with limited claims |

## Evaluation protocol for Gap A

Fixed **before** any model is trained. Changes must be dated and explained here.

**Hypothesis.** Skill features reduce forecast error compared with the same model without them. It fails if they do not.

**Targets**

- *T1, main:* new ads per occupation and month. This is **posted demand**, not employment.
- *T2, check:* yearly change in employees (SCB), clean years only. Reported as exploratory.

**Models**

| Model | Information |
|---|---|
| M0 | Seasonal naive: the same month last year |
| M1 | Past values of the target |
| M2 (Model A) | M1 + total ads, related occupations, employment level |
| M3 (Model B) | M2 + skill features |

The key comparison is **M3 against M2**, using the same algorithm. Start with ridge regression, then gradient boosting. No deep learning unless these clearly fall short.

**Skill features:** share of digital, green and social skills; how fast an occupation's skill mix changes; new skills; skill diversity.

**Time split**

- Training and tuning: 2016-2021.
- Validation: 2022-2023.
- Final test: 2024-2025, **opened once**.
- AI-period test: January-September 2026, also opened once and reported separately.
- At each forecast date the model is trained again on everything known by then, so it can learn from recent change.
- Horizons: 3, 6 and 12 months, rolling origin.

**Generative AI as a possible structural break**

Added on 24 December 2026, before any model was trained.

- *Question:* does skill content help more, or less, once generative AI spreads?
- *Reason:* patterns learned before ChatGPT (November 2022) may no longer hold. This threatens every model here, and it is also where skill data could prove most useful.
- *Separate feature group:* AI skills (such as machine learning, language models, AI tools). M3 is reported with and without them.
- *Separate errors:* results for occupations with low, middle and high AI exposure (ILO index).
- *Adaptation:* compare training on all past years with training on the latest 36 months only.
- *Limit:* this shows whether forecasts got worse, **not that AI caused it**. Interest rates rose in the same period, and a study of Swedish ads links the general decline to them.
- *Blind spot:* early evidence points to young workers. Ads do not show the age of the person hired, so this study may miss that effect.

**Rules against leakage**

- Skill word lists and scaling use training data only.
- The ILO index dates from 2025. It groups results and is not a model input.
- New AI terms appear over time. A word enters the list only after it has appeared in the training data.
- Employment figures enter only after their real publication date.
- Results are repeated with a fixed ESCO word list, in case the publisher's extraction saw later ads.

**Metrics:** MASE (main) and WAPE. RMSE as extra.

**Decision:** M3 counts as better only if the 95 % interval of its MASE gain over M2 excludes zero. Intervals come from a bootstrap that resamples both occupations and blocks of time. Results are also shown by occupation group and horizon.

**Sample:** occupations with at least 100 ads a year in the training period. The samples suggest about 342 (average over all complete sample years).

No link between skills and later growth has been examined yet, so the hypothesis is untouched.

## AI engineering part

The forecasting study asks a research question. The AI part turns text into the data it needs, and later into advice.
Everything runs locally with free, open models.

| Step | AI component | How it is judged | Status |
|---|---|---|---|
| 1 | Match free text to ESCO skills with multilingual embeddings | 1,253 links made by the publisher | **Built** |
| 2 | Extract skills from ads with a small open language model, as checked JSON | 200 ads labelled by hand; compared with the publisher's skills and with step 1 | Planned |
| 3 | Career assistant: retrieve real ESCO skills and forecasts, then let a language model explain them | Every claim must be traceable to retrieved data; checked by hand | Planned, after the forecasts |

### First result: the skill matcher

Task: find the right skill among 13,939 ESCO skills, in Swedish. Model: `intfloat/multilingual-e5-small`, used as it is, without extra training.

| Correct answer | Spelling baseline (TF-IDF) | Language model | Gain, 95 % interval |
|---|---|---|---|
| First result | 50.5 % | 54.3 % | 1.4 to 6.1 points |
| In the first five | 69.0 % | 72.4 % | 1.3 to 5.5 points |
| First result, different wording only (1,036) | 40.2 % | 44.8 % | 1.7 to 7.4 points |

- The language model is better, but only modestly. It is not good enough to use without checking.
- Persian and English input was only tried on a few examples. "Caring for the elderly" in Persian worked; "building websites" in Persian gave wrong skills.
- The similarity scores are all high (about 0.85), even for wrong answers. They cannot be read as confidence.
- Next: combine both methods, then try fine-tuning, with part of the links kept aside for the final test.

**Leakage warning.** Language models were trained on recent text. A model released in 2023 or later "knows" things a forecaster in 2018 could not. Models may label skills, but must never be asked to predict demand, and results are repeated with the fixed word list.

## Main risks

| Risk | Response |
|---|---|
| Ads differ from real demand | Say "posted demand"; compare with Eurostat vacancy totals |
| Ads per year double from 2020 to 2022 | Find out why in Phase 1; model shares as well as counts |
| Generative AI breaks past patterns | Separate AI-period test, errors by exposure, short training window |
| COVID in the training period | Report with and without 2020-2021 |
| Skill extraction is noisy | Check 200 ads by hand; use the ESCO word list |
| Someone has already done this | Finish the literature check by week 2, before modelling |
| Results apply to Sweden only | State it in the title and conclusions |
| Personal data in ads | Keep raw files local; never copy names or contacts |
