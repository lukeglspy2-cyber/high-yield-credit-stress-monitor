# High-Yield Credit Stress Monitor

**Luke Gillespie | Independent global macro and corporate credit research**

A Python research platform for monitoring US corporate credit conditions, quantifying relative stress, testing forward predictive value, and modeling high-yield bond ETF repricing under interest-rate and spread shocks.

**Dashboard:** [High-Yield Credit Stress Monitor](https://high-yield-credit-stress-monitor.streamlit.app/) (availability depends on app visibility and validated snapshot access).

## Luke Gillespie Credit Stress Index (LGCSI)

LGCSI v1.0 is a descriptive 0–100 weighted composite of eight indicators. Each input is ranked against its own strictly prior 252 valid observations using midranks; change metrics use 20 observed SPY sessions. No missing values are filled. All eight components must be present on a scored date.

| Pillar | Weight | Inputs |
|---|---:|---|
| Aggregate spreads | 25% | HY option-adjusted spread |
| Credit quality divergence | 25% | CCC–BB and B–BB OAS differences |
| Spread widening momentum | 20% | 20-session HY OAS and CCC–BB changes |
| Credit ETF weakness | 15% | 20-session IEI return minus HYG return |
| Broader financial stress | 15% | VIX and Moody's Baa–10Y Treasury spread |

Within each pillar, inputs are equally weighted. Regimes: Low [0,20), Subdued [20,40), Normal [40,60), Elevated [60,80), High [80,100]. The index measures stress relative to trailing conditions, not a crisis/default probability or a standalone trading signal.

## Research modules

| Module | Implementation |
|---|---|
| Data acquisition | `credit_data.py`, `part1.py` — 15 FRED series and five ETF histories; frequency separation, units, source coverage and hashes |
| Credit stress | `part2.py` — rolling z-scores, percentiles, lead–lag and conditional forward outcomes |
| Composite index | `part3.py` — LGCSI, pillar attribution and stress regimes |
| Predictive validation | `part4.py` — OLS/HAC, chronological expanding fits, matured training labels, baseline comparisons and nonoverlapping checks |
| HYG scenario lab | `part5.py` — conditional rate/spread sensitivities, duration shocks, signed-share P&L and put-spread expiry payoff |
| Dashboard | `credit_dashboard.py`, `dashboard_data.py`, `cloud_dashboard.py` — six interactive tabs |
| Data refresh | `refresh_data.py`, `cloud_refresh.py`, `cloud_snapshot.py` — staged validation, previous snapshot retention, cloud scheduling and manifest reconciliation |

Detailed implementation notes: [Part 2](PART2_README.md), [Part 3](PART3_README.md), [Part 4](PART4_README.md), [Part 5](PART5_README.md), [Part 6](PART6_README.md), [Part 7](PART7_README.md), [Part 8](PART8_README.md). Earlier notes describe their original development stages; this README and the current workflow supersede the original deployment instructions.

## Research conclusions and limitations

The composite describes relative credit stress. Chronological retrospective validation did **not** establish reliable incremental forecasting value from adding LGCSI to spread and macro baselines. The short OAS history, overlapping outcomes, correlated predictors, assumed release delays and revised data limit inference. No final untouched holdout or verified vintage dataset is claimed. The long-run Baa spread is a separate proxy, not historical HY OAS. The HYG scenario engine uses first-order rate and spread duration assumptions and is conditional on specified shocks, not a price forecast. Option payoffs assume expiration, not live options pricing. No simulated results are represented as executed trades.

## Reproduce locally

Python 3.12 recommended. From the repository root:

```sh
python -m pip install -r requirements.txt
python -m pytest -q
python refresh_data.py
python -m streamlit run credit_dashboard.py
```

The refresh fetches latest available completed-session observations. Source release lags can leave the index behind the latest ETF session. For saved regression studies, first acquire local Part 1 inputs using `python part1.py --end YYYY-MM-DD --refresh` (replace the date); then run `python part2.py --no-show` through `python part5.py --no-show` individually. Historical research outputs retain their own input dates. Source downloads require network access; test fixtures are synthetic and never substituted for missing production data.

## Cloud operation and auditability

GitHub Actions schedules refreshes at 4:35 PM and 8:17 PM Pacific on weekdays, subject to GitHub scheduling delays. The hosted dashboard reads the latest successful validated snapshot; a later failure is flagged. The browser cache is five minutes on interaction, not a real-time feed. Artifacts expire after 30 days, so this is not a permanent point-in-time archive. The separate offline test workflow runs without downloading market data.

Public code publication does not authorize redistribution of third-party data. The refresh workflow runs on private repositories or, on public repositories, only when the repository variable `LGCSI_PUBLIC_DATA_AUTHORIZED` is explicitly set to `true` by an owner who has verified applicable rights for artifacts, logs and app display. Existing private workflow artifacts and history must be reviewed before changing visibility. See [FRED series notes](https://fred.stlouisfed.org/series/BAMLH0A0HYM2) and [Yahoo Finance](https://finance.yahoo.com/). Do not commit source data, generated outputs, credentials or secrets. Hosted credentials are configured in Streamlit Secrets; no token belongs in code. See Part 8 for original secret configuration.

## Reproducibility note

The final audit explicitly selects round-trip floating-point precision when reading processed CSVs to preserve stored values and avoid parser-dependent percentile tie differences. The weights, inputs and index formula are unchanged. The original 38 tests passed independently; a regression test covers the CSV precision fix. Historical snapshots can revise as provider history changes; this is distinct from a new observation date.
