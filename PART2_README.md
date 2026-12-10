# Part 2 — Historical credit stress and divergence analysis

## Install and run

Copy `part2.py`, `test_part2.py`, and this guide into the existing `high-yield-credit-stress-monitor` project root, alongside `part1.py`, `macro_charts.py`, and `01_credit_data.ipynb`. Do not replace Part 1. No new dependencies beyond Part 1's requirements are needed.

In a fresh **code cell** below Part 1 in the existing Jupyter notebook:

```python
%run part2.py
```

Optional offline unit tests, also in a code cell:

```python
!python -m unittest test_part2 -v
```

Alternatively, from the activated `finance` Conda environment and project root: `python part2.py` (add `--no-show` for batch processing). No network requests are made. Inputs are `data/processed/fred_daily.csv`, `etf_prices.csv`, `data_audit.csv`. Required input series are checked for coverage, units, finite values and agreement with the latest Part 1 audit (count, final date and value). This is not a full independent source audit. All results are written to `outputs/part2/`.

To update manually, run Part 1 with a new explicit end date and `--refresh`, review all download and coverage results, then rerun Part 2. Part 1's default end date remains December 2, 2026. It currently refreshes by replacing caches, not by appending verified historical vintages. Production orchestration, archives subject to licensing, and release-time handling are later work. Part 2 has no fixed analysis end date and uses the latest saved observations, not live prices. Each signal reports its own last observation date and observed-session lag from the last SPY date.

## Methodology

- Credit OAS values are already in basis points from Part 1; do not multiply again. CCC minus BB, B minus BB and HY minus IG use same-date values. Moody's Baa minus 10-year Treasury is a distinct long-run proxy, never spliced into HY OAS.
- SPY's observed weekday adjusted-price dates define the trading-session calendar. No weekend OAS or forward-filled data are used. Missing endpoints invalidate changes or returns; intermediate observations are not required for endpoint changes. A missing SPY quote can alter the calendar; this is not an independently validated exchange calendar.
- Rolling 30/60/252 statistics use strictly prior valid observations, excluding the current value. Z-scores use sample standard deviation; constant histories have undefined z-scores. Percentiles use midrank for ties. Twenty-session widening uses exact endpoints on the observed session calendar. HYG minus IEI weakness is the negative of the trailing 20-session adjusted-return difference, in percentage points (not duration matched).
- Lead-lag: correlate trailing five-session changes in signals with five-session changes/returns in targets ending k sessions later. Positive k means the signal precedes the target's endpoint; at k>=5 the individual intervals do not overlap, although consecutive samples still overlap. Zero lag is contemporaneous, not predictive. At least 30 paired observations are required. Rating cohorts are components of HY, so part-whole relationships and common shocks may inflate correlations.
- Forward study: signal dated t; outcome starts at t+1 close and ends 5/20/60 sessions later. A two-session delay sensitivity is also exported. These are assumptions, not verified availability timestamps. Historical data can be revised; no point-in-time vintage reconstruction. ETF adjusted-close changes are total-return proxies, not execution-price P&L. HYG minus IEI is a simple return difference, not a hedged portfolio.
- Fixed stress groups use prior-252 z>=1 (elevated), -1<z<1 (neutral), z<=-1 (subdued), and all eligible observations. Report n, mean, median, positive-outcome share and signal date range. Common OAS-era dates additionally require observed HY and CCC-BB on signal date; the actual eligible sample can differ by target, horizon, signal and delay. Do not compare cross-signal means as if exact samples were identical. Nonoverlap sensitivity greedily retains earliest eligible signals with at least h sessions between them within each group. It does not make observations independent. Charts omit groups with n<10; small samples remain exploratory. Conditional tables stratify by broad HY elevation and CCC-BB elevation, for descriptive incremental comparisons only.
- Historical windows are illustrative, selected in advance for this module, unequal in duration and not exhaustive. Historical OAS is missing where not supplied, even if Baa or ETF data exist. No inference about actual historical HY OAS from the proxy. Historical ETF drawdown is relative to the within-window observed peak.
- This is in-sample exploratory work. Do not tune composite weights solely to these results. Part 3 constructs the index; Part 4 should test against a broad-HY baseline with walk-forward splits, release-aware inputs, purging overlapping outcomes, costs where relevant and robustness checks.

## Outputs

10 charts in PNG and SVG using the established personal palette: CCC-BB/B-BB history, HY OAS history, rolling z-scores, lead-lag correlations, forward HY/BB spread changes and HYG/SPY returns, Baa historical proxy and selected regime peaks.

7 CSV tables: `session_inputs`, `stress_features`, `lead_lag`, `forward_outcomes`, `conditional_outcomes`, `historical_regimes`, `latest_stress`. Keep provider data and generated outputs local unless source permissions allow redistribution. Code-only publication is possible; the repository's existing ignore rules should be retained.

## Validation

Seven offline unit tests and a complete end-to-end pipeline with synthetic inputs matching Part 1 schema and approximate coverage were run during development. Synthetic fixtures are only in the test code and temporary development run, never a fallback or packaged market dataset. The user's actual locally downloaded market CSVs were unavailable for this test. Review real results after running locally.
