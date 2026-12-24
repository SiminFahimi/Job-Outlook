# Literature review (first round)

Search date: 24 December 2026. Bibliographic details come from OpenAlex, Crossref or arXiv.

**How much was read:** *Passages* = relevant parts of the full text. *Abstract* = abstract only.
No paper has been read from start to finish yet, so methods and limitations below need confirming in weeks 1-2.

## Search strategy

- **Sources:** OpenAlex, Crossref, arXiv and general web search. Semantic Scholar refused the request (rate limit).
- **Themes:** occupational employment forecasting, skill-demand forecasting, job-ad representativeness, skill extraction, career recommendation, occupational mobility, cross-country learning.
- **Period:** mainly 2021-2026, plus older key papers.
- **Selection:** closeness to RQ3-RQ5, traceable source, clear data and method. Papers from venues with unclear review were left out.

## Closest studies

### 1. Forecasting employment by occupation

**Lovaglio & Mezzanzanica (2026).** Forecasting New Employment Using Nonrepresentative Online Job Advertisements With an Application to the Italian and EU Labor Market. *Journal of Forecasting* 45(4). https://doi.org/10.1002/for.70090 — *Abstract*
- Objective: forecast official counts of recent job starters from bias-corrected online ads.
- Data and method: Italian ads 2013-2018, Skills-OVATE for four countries in 2022; sample-selection model and VECM.
- Finding: raw ads are strongly biased; correction halves the bias; the approach is a useful alternative to univariate forecasts.
- Relevance: **closest competitor**. It uses ad volume. The abstract does not mention skill content.

**Lovaglio (2024).** Cross-Learning With Panel Data Modeling for Stacking and Forecast Time Series Employment in Europe. *Journal of Forecasting* 44(2). https://doi.org/10.1002/for.3224 — *Abstract*
- Data and method: employment by occupation in 30 countries, 2010-Q1 to 2022-Q4; ARIMA and state-space models stacked with panel estimators; last year as test set.
- Finding: panel stacking is worth considering, mainly when the base models are weak.
- Relevance: cross-country learning for occupational employment **already exists**, so RQ4 alone is not new.

**Dawson, Rizoiu, Johnston & Williams (2020).** Predicting Skill Shortages in Labor Markets: A Machine Learning Approach. *IEEE Big Data*. https://doi.org/10.1109/bigdata50022.2020.9377773 — *Passages*
- Data and method: 7.7 million Australian ads and 20 official measures, 2012-2018; XGBoost for 132 occupations, one year ahead.
- Finding: macro-F1 up to 83 %. Ad data and employment statistics were the strongest feature groups.
- Limits they state: the shortage label is not a statistically valid sample; ads over-represent white-collar jobs.
- Relevance: shows occupational ad features can be predictive. The target is a yes/no shortage label, not employment or demand.

**Lovaglio (2021).** Do job vacancies variations anticipate employment variations by sector? *Labour* 36(1). https://doi.org/10.1111/labr.12213 — *Abstract*
- Finding: in Italy, vacancy changes lead employment changes by one quarter, by sector. Not by occupation.

### 2. Forecasting skill demand

**Chen et al. (2024).** Job-SDF: A Multi-Granularity Dataset for Job Skill Demand Forecasting and Benchmarking. NeurIPS 2024. https://arxiv.org/abs/2406.11920 — *Passages*
- Data and method: Chinese ads 2021-2023, 2,324 skills, 52 occupations; many models, forecasts three months ahead.
- Finding: structural breaks and rare skills are hard to forecast.
- Relevance: forecasts *skills*, not occupations. Its evaluation design is a useful model.

**Chao et al. (2024).** A Cross-View Hierarchical Graph Learning Hypernetwork for Skill Demand-Supply Joint Prediction. AAAI 2024. https://arxiv.org/abs/2401.17838 — *Abstract*
- Joint prediction of skill demand and supply with graph networks on three datasets.

**Fettach, Bahaj & Ghogho (2025).** Skill Demand Forecasting Using Temporal Knowledge Graph Embeddings. arXiv. https://doi.org/10.48550/arxiv.2504.07233 — *Passages*
- Moroccan IT ads; treats skill demand as predicting future links between jobs and skills.

**Butt et al. (2026).** Forecasting Green Skill Demand in the Automotive Industry. arXiv. https://doi.org/10.48550/arxiv.2605.05280 — *Abstract*
- 204,373 skill records over one year in Mexico; 15 models with rolling-origin evaluation. One year is short for trends.

### 3. Are job ads a fair picture of demand?

**Dalton, Kahn & Mueller (2026).** Do Online Job Postings Capture Job Vacancies? NBER WP 35697. https://doi.org/10.3386/w35697 — *Abstract*
- US postings became more representative between 2007 and 2022. Skill-demand results survive reweighting, but concentration is overstated nearly threefold.

**Evans et al. (2023).** An algorithm for predicting job vacancies using online job postings in Australia. *Humanities and Social Sciences Communications* 10. https://doi.org/10.1057/s41599-023-01562-9 — *Abstract*
- Smoothing the signal beats raw ad counts for predicting vacancies.

**Beręsewicz et al. (2025).** Multilingual Hierarchical Classification of Job Advertisements for Job Vacancy Statistics. *Journal of Official Statistics* 42(1). https://doi.org/10.1177/0282423x251395400 — *Abstract*
- Open-source occupation classifier for 24 languages. Useful if a second country's ads are added.

### 4. Skills and how they change

**Deming & Noray (2020).** Earnings Dynamics, Changing Job Skills, and STEM Careers. *Quarterly Journal of Economics* 135(4). https://doi.org/10.1093/qje/qjaa021 — *Metadata only; read first*
- Key source for measuring skill change within occupations from ads.

**Khaouja, Kassou & Ghogho (2021).** A Survey on Skill Identification From Online Job Ads. *IEEE Access* 9. https://doi.org/10.1109/access.2021.3106120 — *Abstract*
- Reviews 108 studies. Starting point for extraction methods.

**Zhang et al. (2022).** SkillSpan: Hard and Soft Skill Extraction from English Job Postings. https://doi.org/10.48550/arxiv.2204.12811 — *Abstract*
- Annotated data and models. Models adapted to job ads do better.

**Evans et al. (2024).** Accelerated demand for interpersonal skills in the Australian post-pandemic labour market. *Nature Human Behaviour* 8. https://doi.org/10.1038/s41562-023-01788-2 — *Abstract*
- 12 million ads; example of within-occupation skill trends.

### 5. Career recommendation

**Dawson, Williams & Rizoiu (2021).** Skill-driven recommendations for job transition pathways. *PLOS ONE* 16(8). https://doi.org/10.1371/journal.pone.0254722 — *Passages*
- 2,999 real Australian job changes plus ad-based skill similarity; 76 % accuracy.
- Combining skill distance with labour-market variables works best. This already covers part of RQ5.

**Süalp, Senger, Bogers & Plank (2026).** When Occupation-derived Skills Don't Help. arXiv. https://doi.org/10.48550/arxiv.2610.20186 — *Passages*
- **Important negative result:** adding ESCO skills to text models barely improves next-job prediction.

**Rosenberger et al. (2025).** CareerBERT. *Expert Systems with Applications* 275. https://doi.org/10.1016/j.eswa.2025.127043 — *Abstract*
- Matches CVs to ESCO jobs; evaluated with ads and HR experts.

**Basauri et al. (2026).** The role of skills and geography for job-to-job mobility in the green transition. OECD. https://doi.org/10.1787/4144ab74-en — *Abstract*
- Skill proximity from ads used to predict transitions in Italy, the UK and the US.

### 6. Sweden

**Engberg et al. (2025).** Artificial intelligence, hiring and employment: job postings evidence from Sweden. *Applied Economics Letters* 33(16). https://doi.org/10.1080/13504851.2025.2497431 — *Abstract*
- Uses the same public employment service ads, 2014-2022, with register data. Shows the source is accepted in published work. It is not a forecasting study.

### 7. Generative AI and labour demand

Added after the question of whether AI has changed the rules.

**Lodefalk, Löthman, Koch & Engberg (2026).** Same Storm, Different Boats: Generative AI and the Age Gradient in Hiring. Örebro University. http://urn.kb.se/resolve?urn=urn:nbn:se:oru:diva-132316 — *Abstract*
- Data: 4.6 million Swedish job ads and full register data.
- Finding: the broad fall in ads since 2022 fits rising interest rates better than AI. But employment of people aged 22-25 in highly exposed occupations fell by 5.5 % relative to less exposed ones by early 2025.
- Relevance: **very high**. Same country and a very similar source. AI may change *who* is hired more than *how many*.

**Labor Market Consequences of Generative AI: Early Evidence from Norway (2026).** https://doi.org/10.65864/8a4auliirt — *Abstract*
- Register data to March 2025. No robust evidence that young workers in exposed occupations were displaced.
- Relevance: a neighbouring country gives a different answer, so the effect is not settled.

**Gmyrek et al. (2025).** Generative AI and Jobs: A Refined Global Index of Occupational Exposure. ILO Working Paper 140. https://doi.org/10.54394/hetp0387 — *Abstract and data documentation*
- Source of the AI exposure score used in this project.

**Casas et al. (2026).** A rising tide: revisiting the occupational impact of AI in the generative era. *Structural Change and Economic Dynamics*. https://doi.org/10.1016/j.strueco.2026.07.016 — *Abstract*
- European AI exposure for 127 ISCO 3-digit occupations, 2008-2024. A possible second measure.

## What this suggests

1. Ad *volume* as a predictor of employment has been studied. Skill *forecasting* has too.
2. In this search, no study tested whether skill *content* improves forecasts of *occupational demand* beyond ad volume and history. **This is an absence in a first search, not proof of novelty.**
3. Evidence that skills always help is weak. A negative result here would be credible and useful.

## Still to check before claiming a gap

- Full text of Lovaglio & Mezzanzanica (2026), Lovaglio (2024), and Deming & Noray (2020).
- Labussière & Bol (2026, *Sociological Science*) and a 2026 study of upskilling in US ads (PMC12864811). Both were found but could not be opened.
- Papers citing Dawson et al. (2020) and Lovaglio & Mezzanzanica (2026).
- Searches in Google Scholar and Scopus by hand, including Swedish and German terms.
