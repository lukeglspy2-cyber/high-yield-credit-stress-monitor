# High-Yield Credit Stress Monitor

**Author:** Luke Gillespie  
**Version:** 1.0.0

[Launch the Interactive Research Dashboard](https://high-yield-credit-stress-monitor.streamlit.app/)

## Project Overview

A Python-based corporate credit research platform designed to monitor
high-yield credit conditions, identify credit-quality divergence,
analyze macroeconomic drivers and evaluate hypothetical credit trades.

The platform incorporates an original composite indicator, the
Luke Gillespie Credit Stress Index (LGCSI), alongside historical
stress analysis, statistical validation and interactive HYG
scenario modeling.

## Luke Gillespie Credit Stress Index (LGCSI)

The LGCSI is a composite credit stress indicator ranging from 0 to 100,
constructed using eight underlying components across five weighted
research pillars.

| Pillar | Weight |
|---|---:|
| Aggregate credit spreads | 25% |
| Credit-quality divergence | 25% |
| Spread-widening momentum | 20% |
| Credit ETF weakness | 15% |
| Broader financial stress | 15% |

Individual components are normalized using trailing 252-observation
percentile rankings.

### Credit Stress Regimes

| LGCSI Score | Regime |
|---|---|
| 0–20 | Low |
| 20–40 | Subdued |
| 40–60 | Normal |
| 60–80 | Elevated |
| 80–100 | High |

The index measures relative credit stress rather than the probability
of a financial crisis.

## Research Modules

### 1. Credit Data Acquisition

Automated acquisition, normalization and validation of corporate
credit spreads, Treasury yields, financial conditions indicators
and ETF market data.

### 2. Historical Credit Stress

- Credit spreads across BB, B and CCC ratings
- Credit-quality divergence
- Rolling z-scores and percentile rankings
- Historical stress regimes
- Lead-lag relationships
- Forward asset returns and spread movements

### 3. Composite Credit Stress Index

- Eight underlying indicators
- Five fixed-weight research pillars
- Daily composite index calculation
- Component-level attribution
- Stress level and momentum decomposition

### 4. Macroeconomic and Predictive Validation

- Multivariate OLS regressions
- HAC-adjusted confidence intervals
- Expanding-window forecast evaluation
- Benchmark model comparisons
- Nonoverlapping observation sensitivity tests
- Incremental forecasting value analysis

Historical testing did not establish reliable incremental forecasting
value for LGCSI. The index is therefore presented as a descriptive
credit monitoring tool rather than a validated trading signal.

### 5. HYG Valuation and Scenario Modeling

- Interest-rate and credit-spread sensitivity
- Duration-based price approximations
- Empirical regression-based shock estimates
- Hypothetical long and short position P&L
- Portfolio risk-budget analysis
- Debit put-spread expiration payoffs

### 6. Interactive Research Dashboard

A six-tab Streamlit research terminal covering:

- LGCSI overview
- Corporate credit markets
- Historical credit stress
- Macroeconomic drivers and validation
- HYG scenario laboratory
- Data coverage and methodology

## Automated Data Pipeline

GitHub Actions supports scheduled cloud-based data refreshes,
validation and snapshot generation.

The Streamlit dashboard retrieves the latest available validated
snapshot and displays observation dates and data freshness warnings.

Data is end-of-day and subject to source publication delays.

## Technology Stack

- Python
- pandas
- NumPy
- Matplotlib
- Plotly
- statsmodels
- Streamlit
- GitHub Actions
- pytest

## Running Locally

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Run automated tests:

```bash
python -m pytest -q
```

Refresh the research data:

```bash
python refresh_data.py
```

Launch the dashboard:

```bash
python -m streamlit run credit_dashboard.py
```

## Data Sources

- Federal Reserve Economic Data (FRED)
- ICE BofA corporate credit indices
- Moody's
- Federal Reserve
- CBOE
- Yahoo Finance

## Research Limitations

The platform is intended for research and educational purposes.
Historical sample limitations, data publication delays, model
assumptions and overlapping observations should be considered
when interpreting results.

Scenario valuations are conditional estimates, not price forecasts.

## Author

Luke Gillespie

Independent global macroeconomic and financial markets research,
with an emphasis on fixed income, corporate credit, currencies
and cross-asset investment analysis.
