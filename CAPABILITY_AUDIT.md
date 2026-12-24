# Capability audit

Checked on 24 December 2026.

| Capability | Agent Skill | Tool used | Alternative or limit |
|---|---|---|---|
| Web research | None used (`deep-research` is available) | Web search, page reader | Some sites refuse automated reading |
| Paper search | None | OpenAlex, Crossref and arXiv APIs | Semantic Scholar returned HTTP 429. Google Scholar has no API and was not used |
| Dataset retrieval | None | Python `requests`, official APIs | Cedefop returned HTTP 403 to scripts |
| Python | None | Python 3.12.16, installed with `uv` 0.14.0 | The Mac had no working Python before |
| Statistics | None | pandas, NumPy | statsmodels is added in Phase 4 |
| Forecasting | None | Not needed yet | statsmodels, scikit-learn, XGBoost in Phase 4 |
| NLP and AI | None | `sentence-transformers` on this Mac, tested | Small open language models later. No paid API |
| Recommendation | None | Not needed yet | Own code in Phase 6 |
| Knowledge graph | None | ESCO web service tested | NetworkX in Phase 6 |
| Charts | `dataviz` (colours and layout rules) | Matplotlib | |
| Files | None | Yes | |
| Git | None | **Not available**: macOS asks for the Command Line Tools | Run `xcode-select --install`, then `git init` |
| VS Code | None | **Not found on this Mac** | Install from code.visualstudio.com |

Computer: Apple M3 Pro, 11 cores, 18 GB memory, about 409 GB free. That is enough for the plan. No GPU server is needed.

No third-party Skill was installed. No Skill in this environment covers academic search,
econometrics, forecasting or recommender systems.
