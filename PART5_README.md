# Part 5 — HYG valuation and scenario modeling

Add these three files beside `part4.py` in the existing project root. No earlier files are replaced. Part 5 uses existing `data/processed/fred_daily.csv`, `etf_prices.csv`, and `data_audit.csv`. It does not rerun earlier parts, alter LGCSI v1.0, or download market data. Requires the dependencies from Parts 1–4, including statsmodels. Add `statsmodels>=0.14` to `requirements.txt` before final deployment if not already listed.

## Run in JupyterLab

In a new code cell:

```python
%run part5.py
```

Optional illustrative put spread (not an actual option quote or your actual position):

```python
%run part5.py --put-spread 75 70 1.00 5
```

Arguments: long put strike, short put strike, net debit per share, number of contracts (100 shares each). For different share exposure or duration assumptions:

```python
%run part5.py --rate-duration 3 --spread-duration 3 --shares -100 --nav 1000000 --risk-budget-pct 1
```

Test in JupyterLab:

```python
import sys
import subprocess
subprocess.run([sys.executable, '-m', 'unittest', 'test_part5', '-v'], check=True)
```

## Methodology

- **Reference:** latest date on the observed SPY weekday grid with HYG raw close, adjusted close, HY OAS (bp), and 5-year Treasury yield (%). Dates for each series and lag relative to the latest local SPY session are reported. This is not proof of current external freshness. Required processed series are checked against Part 1 audit values, dates and counts; the raw close is checked for positive values and matching adjusted-close coverage, not independently reconciled with the source. No forward filling.
- **Price scenarios:** `P1 = P0 * (1 - Dr * deltaTreasury_bp/10000 - Ds * deltaOAS_bp/10000)`. Independent rate and spread duration assumptions default to 3 years each, not fund-reported metrics. 5Y Treasury is a proxy for parallel rate shocks, broad HY OAS is a proxy for HYG's portfolio spread. Neither is exact. No carry, distributions, convexity, defaults, portfolio turnover, or changing duration. Large shocks are stress approximations, not fair-value targets. OAS grid includes 200–1200 bp and the reference; rate shocks range from -200 to +200 bp.
- **Historical sensitivities:** 1- and 20-SPY-session adjusted-close returns (%) regressed on contemporaneous Treasury yield and OAS changes (bp), with intercept and HAC 95% intervals. Changes computed before dropping missing endpoints. 20-session windows overlap. Full-sample betas estimate historical conditional associations, not causal or predictive effects. Grid reports 20-session shock component (excludes intercept), not a price forecast; marginal range flags identify extrapolation but do not establish joint support.
- **Chronological conditional check:** initial roughly 70% of matched changes for training; remove training windows ending on/after first test window start. Test remaining dates using realized shocks; RMSE compared with fixed 3-year rate and spread duration and zero change. This is a conditional repricing check, not a tradable forecast or independent 20-session sample. Revised history and non-synchronous market closes may limit interpretation.
- **Trade P&L:** signed shares (negative = short), entry = matched reference close. Default -100 shares, $1m NAV, 1% NAV risk budget, zero costs/distributions in grid. Risk budget is a denominator, not a stop, loss cap or capital invested. Importable `trade_pnl` also accepts assumed distributions per share, total borrow and execution costs. No actual positions, margin or borrowing availability implied.
- **Optional debit put spread:** expiration intrinsic payoff less supplied debit, assuming standard 100-share multiplier and both legs held to expiry. No live options quotes, early exercise/assignment, implied volatility, fees or pre-expiry mark-to-market. Grid option P&L assumes the shocked price is the expiry price; instantaneous shocks need not persist until expiry. Optional files from a previous run are not refreshed if the flag is omitted.

## Outputs

`outputs/part5/`: four charts in PNG and SVG, three CSVs (`hyg_scenario_grid`, `hyg_sensitivity`, `conditional_holdout`) and `scenario_reference.json`. Optional put spread adds one chart (two formats), one CSV and option payoff columns to the main grid. All calculations are reusable via `duration_scenario`, `trade_pnl`, `put_spread_expiry`, `fit_sensitivity`, and `scenario_grid` for Part 6. No API credentials are required for Part 5. Daily fetching and validation are a separate planned integration; the Part 1 default is still a fixed snapshot, so simply rerunning Part 5 does not update the market data.

Review source terms before redistributing market data or derived outputs. No actual market data included in this patch. Tests use synthetic fixtures only; real market analysis requires local Part 1 outputs.
