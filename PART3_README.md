# Part 3 — Luke Gillespie Credit Stress Index (LGCSI), v1.0

## Install and run
Copy `part3.py`, `test_part3.py`, and this guide into the existing project root beside `part2.py`, `macro_charts.py`, and `01_credit_data.ipynb`. Keep all existing files. No new dependencies. In a new Jupyter code cell:

```python
%run part3.py
```

Optional tests in another cell: `!python -m unittest test_part3 -v`. From the finance Conda prompt, `python part3.py --no-show` saves files without displaying charts. The script reads the Part 1 `data/processed` files and reuses Part 2's input/audit validation; no internet request or synthetic fallback. Outputs: `outputs/part3/` (8 charts in PNG/SVG, 3 CSVs, 1 JSON). These files are local, not necessarily suitable for public redistribution. Review provider permissions before publishing.

## Methodology
For each input, take its current value's empirical midrank percentile (0–100) relative to the preceding 252 **valid observations**, excluding the current observation. Ties count as half. All inputs are oriented so higher values represent greater stress. Use observed weekday SPY sessions as the alignment calendar; no forward filling. 20-session changes require current and t−20 endpoints. Within pillars, inputs receive equal weights. The composite sums fixed-weight pillar scores; no reweighting or filling when inputs are missing. All eight inputs must be scored on the same session.

| Pillar | Weight | Inputs |
|---|---:|---|
| Aggregate spreads | 25% | HY OAS |
| Credit quality divergence | 25% | CCC−BB OAS, B−BB OAS |
| Spread widening momentum | 20% | 20-session changes in HY OAS and CCC−BB OAS |
| Credit ETF weakness | 15% | 20-session IEI adjusted return minus HYG adjusted return (percentage points) |
| Broader financial stress | 15% | VIX and Baa−10Y Treasury spread proxy |

Stress level is the normalized blend of aggregate spreads, divergence, and broader financial stress (65% of composite weight). Stress momentum is the spread widening momentum pillar. Both have a 0–100 scale. Change in index points uses exact 1/5/20 session endpoints, so missing endpoints yield missing changes.

Regimes: 0 to <20 Low, 20 to <40 Subdued, 40 to <60 Normal, 60 to <80 Elevated, 80–100 High. These are heuristic bands, not crisis probabilities, empirical percentiles of the composite itself, or optimized trading thresholds. Rolling percentiles can decline even while absolute spreads remain high; inspect levels and momentum together. Components are correlated and overlap mechanically (HY contains rated segments; CCC−BB and its momentum share inputs). IEI is a Treasury comparator, not an exact duration hedge. VIX measures equity volatility, not credit exclusively. Baa is investment-grade and not HY OAS. No weekly/monthly/quarterly series in this initial index: observation dates are not release dates, and revisions can create look-ahead bias. Use true release/vintage metadata before including them in historical tests.

Part 2's OAS history begins December 2023; the full composite starts after roughly 272 valid/session observations of warm-up. There is no reconstructed 2008 or 2020 composite. Historical results are exploratory, not out-of-sample; current source snapshots may contain revisions. Forward outcomes use 1- and 2-session assumed delays, 5/20/60-session horizons, adjusted ETF returns, and actual spread changes. Overlapping and greedily non-overlapping outcomes are saved separately per group. Counts are not independent evidence; groups with fewer than 10 observations are omitted in forward charts. No causal claims, forecasts, transaction-level returns or optimization.

## Refresh and dashboard integration
Part 3 deliberately reads local processed files so research is reproducible. Part 1 defaults to the original snapshot date, so pass a new date explicitly when refreshing. Example in Jupyter (US/Eastern date; use latest completed session for close-based analysis):

```python
from datetime import datetime
from zoneinfo import ZoneInfo
end = datetime.now(ZoneInfo('America/New_York')).date().isoformat()
%run part1.py --end $end --refresh --no-show
```

Inspect Part 1 audit/review and do not publish on a failed refresh. Then `%run part3.py`. The index uses latest **complete common** score date, which may lag the latest SPY observation; `latest_score.json` reports both dates and session lag. It cannot independently establish today's freshness, nor guarantee providers have released today's values. For production, schedule ingestion after market close plus publication delay, preserve last-good data and timestamps, retry failures, and mark stale/missing series visibly. Part 6 will implement scheduling/dashboard integration; it is not active yet. No API keys or data files included here.
