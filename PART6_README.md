# Part 6 — Interactive high-yield credit research dashboard

Add the five files from this ZIP to the existing project root beside `part5.py`. Do not replace Parts 1–5 or the existing data/outputs folders. No market data or fabricated demo data is included.

## Installation and launch

From the existing Jupyter notebook, run:

```python
%pip install -r requirements-dashboard.txt
```

In a separate cell run the calculation tests:

```python
import sys
import subprocess
subprocess.run([sys.executable, '-m', 'pytest', 'test_part6.py', '-q'], check=True)
```

Open an Anaconda Prompt and activate `finance`, change to the project root, then run:

```bat
conda activate finance
cd /d "%USERPROFILE%\OneDrive\Documents\Python\High_Yield_Credit_Part1\high-yield-credit-stress-monitor"
python -m streamlit run credit_dashboard.py --server.port 8503
```

If the folder moved, use its actual path. Navigate to http://localhost:8503/ while the terminal is running. No need to rerun earlier parts if the local processed inputs remain intact. Save the notebook. `Ctrl+C` in the terminal stops the app.

## Tabs

- LGCSI overview: exact Part 3 v1.0 calculation, historical score, level, momentum, fixed-weight contributions, latest component percentiles, and 1/5/20-session changes.
- Credit markets: HY/IG and rating spreads, credit-quality divergence, 30/60/252-observation z-scores and common-date adjusted ETF performance.
- Historical stress: long-run Baa proxy, regime peaks, lead-lag correlations, and selectable 5/20/60-session forward outcome tables with one/two-session assumed delay and within-group nonoverlap option.
- Macro & validation: existing Part 4 output files, including HAC sensitivities and chronological forecast error comparisons. Saved outputs are labeled and are not silently recomputed or presented as current. LGCSI has not demonstrated reliable incremental forecasting power.
- HYG scenario lab: uses Part 5 matched reference and imported functions, with independent durations, rates/spread shocks, position size, risk budget, costs/distributions, shock matrix and hypothetical expiration-only debit put spreads. Saved sensitivities and conditional holdout metrics are optional.
- Data & methodology: audit, review notes, observation dates, score/reference freshness and assumptions.

Sidebar history changes displayed time-series charts, not full-sample studies or current local metrics. Missing required inputs fail closed; invalid scenario prices are omitted from the matrix. Required data are audited using existing Part 2/5 loaders. No external calls occur in the app. A file-change signature invalidates the cached calculations; reload button rereads local files. Saved studies can be older than the displayed snapshot and are labeled accordingly. `session_lag=0` only means aligned to the local SPY series, not today's market.

## Remaining work

Part 7 must introduce unattended refresh with an explicit dynamic end date (Part 1 defaults to December 2, 2026), source publication timing, data completeness checks, retained last-good snapshots, rolling-history preservation, and deployment/monitoring. A live intraday feed is not implied. Part 8 will cover publishing and reproducibility. Review source permissions before public redistribution.

## Verification

The calculation-layer tests use temporary synthetic fixtures exclusively. They exercise audited loading, contribution reconciliation, failure on audit mismatch, forward diagnostics, the 600 bp scenario and optional file handling. The app is syntax-checked; a real Streamlit browser session and real local market inputs still need verification in your environment.
