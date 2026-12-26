# Dataset audit

Checked on 24 December 2026. "Tested" means data was downloaded and parsed.
Tables behind the numbers: `reports/dataset_audit/`. Re-create them with `run_phase0.py`.

## Five kinds of data that must not be mixed up

| Kind | What it measures | Dataset here |
|---|---|---|
| Employment | People who have a job | Eurostat LFS, SCB |
| Vacancy statistics | Open posts, from an employer survey | Eurostat JVS |
| Online job ads | Adverts, a partial and biased proxy for demand | JobTech, Eurostat OJA |
| Skill mentions | Words in adverts, not proven needs | JobTech enriched ads |
| Forecasts | Somebody else's model output | Cedefop Skills Forecast |

## Ranking

| Rank | Dataset | Access | Coverage | Role |
|---|---|---|---|---|
| **Essential** | JobTech historical ads | Tested | Sweden, files from 2006, enriched from 2016 | Ad volume and skills over time |
| **Essential** | SCB employees by occupation | Tested | Sweden, SSYK 4-digit, 2014-2024 | Real employment |
| **Essential** | JobTech taxonomy | Tested | 400 SSYK groups, 6,784 skills | Links SSYK, ISCO-08 and ESCO; answer key for the skill matcher |
| **Complementary** | Eurostat `lfsa_egai2d` | Tested | 36 countries, ISCO 2-digit, 2011-2025 | Cross-country employment |
| **Complementary** | Eurostat `jvs_a_isco3_r1` | Tested | 18 countries with public data, ISCO 3-digit, 2019-2025 | Cross-country ad volume |
| **Complementary** | ESCO | Web service tested | 2,942 occupations and 13,485 skills returned by the search service | Skill gaps, recommendations |
| **Complementary** | ILO generative-AI exposure index | Tested | 427 ISCO-08 occupations, 2025 | Compare errors by AI exposure |
| Optional | Eurostat `lfsq_egais` | Tested | ISCO 1-digit, 1998-Q1 to 2026-Q3 | Quarterly context |
| Optional | Eurostat `isoc_sk_oja1` | Small test | ICT specialists only, quarterly from 2019-Q4 | ICT case study |
| Optional | ILOSTAT | Small test (Germany) | ISCO 2-digit employment | Fallback |
| Optional | Cedefop Skills Forecast | **Not obtained** | EU, to 2035 | External benchmark only |
| Rejected for now | Skills-OVATE | **No public bulk file found** | Tool shows the latest four quarters | Would need a microdata application |
| Rejected | Eurostat `jvs_a_nace2` | Seen in catalogue | Ends in 2015 | Too old |
| Rejected | Eurostat `jvs_q_nace2` as an occupation measure | Seen in catalogue | By industry | Has no occupations |

## Essential datasets

### JobTech historical ads (Swedish Public Employment Service)

- **Source:** https://data.jobtechdev.se/annonser/historiska/
- **Documentation:** https://gitlab.com/arbetsformedlingen/job-ads/getting-started-code-examples/historical-ads-info
- **Licence:** CC0, stated for the historical ads service on https://data.arbetsformedlingen.se/dataservice/
- **Format:** zipped JSON lines, one file a year. Complete enriched files are 0.7-1.4 GB each.
- **Variables:** publication date, occupation (SSYK 2012), number of posts, place, full text, extracted skills and traits.
- **Tested:** the ten official 1 % samples (2016-2025) and the search API's counts for all 40 quarters.

Findings:

- 99.3-100 % of sampled ads match an SCB occupation once manager codes are merged (see Compatibility).
- 93-97 % of ads carry at least one extracted skill, about 7-9 on average.
- **The 1 % samples for 2023 and 2025 are incomplete.** They cover three months and one month. The full archive has ads in every quarter. Use the full files for research.
- **The plain 2018 and 2019 samples have no occupation or enriched skills.** The `municipality_patched` versions do.
- Yearly ad numbers rise from about 493,000 (2020) to 1,060,000 (2022). Part of this may be platform changes, not demand. This is not yet explained.
- Extracted "skills" are noisy: the most frequent include *barn* (children) and *miljö* (environment).
- The enrichment was run after the fact. If the extraction model learned from later ads, it could leak future information. Phase 2 needs a check with a fixed ESCO word list.
- About 342 of 404 occupations have 100 or more ads a year and 142 have 1,000 or more (estimated from the samples).
- Platsbanken is one job board. Its share of all Swedish vacancies was not established.

### SCB employees by occupation

- **Source:** tables `YREG51`, `YREG51N`, `YREG51BAS` at https://api.scb.se/OV0104/v1/doris/en/ssd/START/AM/AM0208/AM0208E
- **Documentation:** quality declarations for [2020](https://scb.se/contentassets/ba5b9a35c5e54a13bc711de91af92828/am0208_kd_2020.pdf), [2022](https://scb.se/contentassets/ba5b9a35c5e54a13bc711de91af92828/am0208_kd_2022.pdf) and [2023](https://scb.se/contentassets/ba5b9a35c5e54a13bc711de91af92828/am0208_kd_2023.pdf)
- **Coverage:** 429 occupations plus "unknown", yearly. The 2024 figures were published in January 2026, so official numbers arrive about a year late.
- **Licence:** not checked yet. Check before redistributing.

**This series looks continuous but is not:**

| Change | Problem | Decision |
|---|---|---|
| 2013 → 2014 | New classification. SCB says not to compare | Start in 2014 |
| 2018 → 2019 | New source. SCB says not to compare | Do not use this change |
| 2021 → 2022 | Register moves to BAS | BAS table runs back to 2020, so use it for 2020-2022 |
| 2022 → 2023 | SCB starts imputing missing occupations | Do not use this change |

The last one matters most. Employees with unknown occupation fall from 258,494 to 26,894 in one year,
and the median occupation changes by 8.1 % instead of the usual 3-5 %. Much of the apparent growth in 2023 may be reclassification.

![Unknown occupation](reports/figures/scb_unknown_occupation.png)

Two more limits. Only about three quarters of the occupation codes describe the reference year or the year after, and codes can be
up to five years old. Real changes therefore show up late. Eight clean yearly changes remain:
2014-15, 15-16, 16-17, 17-18, 19-20, 20-21, 21-22 and 23-24. Enriched ads exist for six of them.

## Complementary datasets

### Eurostat `lfsa_egai2d` (employment, ISCO 2-digit)

- **API:** https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/lfsa_egai2d
- **Documentation:** https://ec.europa.eu/eurostat/cache/metadata/en/employ_esms.htm
- Unit is thousand persons, aged 15-64. The series starts in 2011 with ISCO-08.
- Every country with 2021 data has a break in 2021. Several have others, for example France in 2013, 2014 and 2024.
- Unreliable cells: 0.2 % in the Netherlands, 1.0 % in Germany, 7.3 % in Finland and 21.5 % in Croatia.

### Eurostat `jvs_a_isco3_r1` (vacancies by occupation)

- **Documentation:** https://ec.europa.eu/eurostat/cache/metadata/en/jvs_a_isco3_r1_esmsip2.htm
- **How it is made:** Eurostat splits the official vacancy total using each occupation's share of online ads. The occupation detail is therefore *ad data*, not a survey count. The "employees" column is built from LFS shares.
- Labelled "statistics under development".
- 26 occupations are left out: 10 for poor online coverage, such as primary teachers, and 16 for being very small.
- 18 countries have public ad counts. Poland, Italy, Ireland, Greece, Croatia, Estonia, Luxembourg and Malta are fully confidential.
- Joined with employment: 18 countries, 35 occupation groups, 7 years, 4,248 cells.
- **It has no skills.**

![Coverage](reports/figures/eurostat_oja_coverage.png)

### ESCO

- Current version is 1.2.1. Bulk download is free but asks for an e-mail address. The web service needs none.
- Test: "data scientist" (2511.3) returned 23 essential and 16 optional skills.
- ESCO is a **static** dictionary. It cannot show how skill needs change over time.
- Licence was not stated on the download page. Check it before redistributing.

### ILO generative-AI exposure index (2025)

- **Data:** https://github.com/pgmyrek/2025_GenAI_scores_ISCO08 (CC BY 4.0). **Paper:** https://doi.org/10.54394/HETP0387
- Scores run from 0 to 1 for 427 occupations. Through the taxonomy, 393 of 400 Swedish occupations get a score.
- It measures what generative AI *could* do, not what it has done, and it predicts no job loss.
- It is one fixed score from 2025. Using it to "forecast" 2023 would be hindsight, so it only groups results.

## Not obtained

- **Cedefop Skills Forecast:** the site refused scripted access. Search results say the full spreadsheet is on request and access is paused. This was not confirmed on the page itself.
- **Skills-OVATE:** search results say detailed data goes through Eurostat's microdata access.
- **OECD:** no skill or shortage dataset was found by name in the list of its public API. Its *Skills for Jobs* data may exist elsewhere.
- **Not examined yet:** Destatis, Bundesagentur für Arbeit, Statistics Finland, CBS, INSEE, France Travail, EURES, Eurofound, World Bank.

## Compatibility

| Dimension | Can it be combined? | How, and what it costs |
|---|---|---|
| Occupation, ads ↔ SCB | Yes | Ads use one code for managers (1210) where SCB has two (1211, 1212). `harmonise_ssyk` merges them |
| Occupation, SSYK ↔ ISCO-08 | Partly | 301 of 400 groups map to one ISCO 4-digit code; 357 of 400 to one 2-digit code. The other 43 need weights or removal |
| Occupation, SSYK ↔ ESCO | Mostly | 354 of 400 groups link to at least one ESCO occupation |
| ISCO 3-digit → 2-digit | Partly | Easy to add up, but the 26 omitted groups make some totals incomplete |
| Skills, Sweden ↔ EU | **No** | No public multi-country skill series was found |
| Industry | Weak | NACE Rev. 2 is being replaced by Rev. 2.1. Not used in the main study |
| Time | Partly | Ads are daily, employment is yearly. Add ads up to the year and respect publication delay |
| Countries | Partly | 18 countries, ad volume only |
