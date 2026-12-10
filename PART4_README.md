# Part 4 — LGCSI predictive validation and macroeconomic factor analysis

## Install and run
Extract these three files into the existing project root beside `part1.py`, `part2.py`, `part3.py`, `macro_charts.py` and `01_credit_data.ipynb`. Do not replace previous project files. In a notebook code cell, run `%pip install statsmodels`, then run `%run part4.py` in a new cell. If the installation requests a kernel restart, restart before running. Optional tests: `!python -m unittest test_part4 -v` (or `python -m unittest test_part4 -v` in the activated finance environment). For terminal-only execution: `python part4.py --no-show`. Paths may be overridden with `--data-dir` and `--out-dir`.

Part 4 recomputes the unchanged LGCSI from audited Part 1 processed inputs using Part 3 functions. It does not read cached Part 3 results, fetch current data, or change the index. Run on the original snapshot for comparability. Future refresh orchestration will update Part 1 and rerun the index and downstream analyses; Part 4 is not a scheduler.

## Design
- Four outcomes: HY OAS change (bp), HYG adjusted-close return (%), HYG minus IEI adjusted-close returns (percentage points, not a DV01-hedged trade), SPY adjusted-close return (%).
- Forecast at signal observation t, assumed data availability delay of 1 or 2 SPY sessions, target between close t+delay and close t+delay+h, h=5/20/60 sessions. No forward filling. Same complete-case sample for all models for each target/horizon/delay; missing future outcomes are not evaluable. Publication timestamps and historical data vintages are not verified.
- Daily contemporaneous and one-session lagged OLS: Treasury 5Y change (bp), SPY return (%), VIX change (points). Targets: HY OAS and CCC-BB changes, Baa–Treasury proxy change, HYG adjusted-close return. HAC intervals with 5 lags are exploratory; same-date markets may have different close times. OAS and Baa proxy are distinct. SPY and VIX can be correlated.
- Forward descriptive OLS with HAC lags h+delay: HY OAS level (100bp units), LGCSI (10-point units), VIX (points), Baa–Treasury proxy (100bp units), Treasury 5Y level (percentage points), trailing 20-session SPY return (%). Coefficients are full-sample associations, not forecasts or causal effects. The HAC implementation counts retained observations, not calendar days, and does not solve short-sample inference or multiple comparisons. No slow macro release series included because observation dates are not publication dates.
- Walk-forward: expanding training set, minimum 126 matured complete labels, refit every 5 eligible signals, train-only standardization, OLS via least squares, strictly prior label exits. No parameter selection on forecast outcomes. The common sample requires all model inputs, so baselines may omit dates they could independently forecast. Zero change and historical mean are mandatory comparators. Evaluate both all dates and a deterministic earliest-first nonoverlapping subset (positions at least h sessions apart). No assumption that overlapping observations are independent.
- Models: zero change; historical mean; HY OAS; LGCSI; HY OAS + LGCSI; HY OAS + macro; HY OAS + macro + LGCSI. Macro controls: VIX, Baa proxy, Treasury 5Y, trailing SPY return. Multiple correlated predictors can make coefficients unstable. The index is partly constructed from the controls; incremental model comparison is more informative than same-date correlation.
- RMSE and MAE lower is better; out-of-sample R² = 1 − model MSE / baseline MSE (historical mean or HY OAS only), can be negative. Directional hit rate excludes zero actuals or zero predictions; denominator saved. Incremental MSE improvement compares each model adding LGCSI against its corresponding baseline. Positive means reduced forecast error, not profitable trading. All returns are historical adjusted-close outcomes, not executed trades.

## Outputs (`outputs/part4`)
- `macro_regressions.csv`: daily macro coefficients, 95% HAC intervals, sample size, fit, dates.
- `forward_hac_regressions.csv`: full-sample forward coefficient diagnostics across horizons and delays.
- `walk_forward_predictions.csv`: one row per forecast/model, dates, training cutoff, actual outcome and forecast.
- `walk_forward_metrics.csv`: matched-sample accuracy metrics, both overlapping and nonoverlapping.
- Six charts in PNG and SVG: HY OAS/HYG forecast accuracy, HY OAS/HYG actual vs forecast, macro sensitivity, incremental forecast value.

## Limitations and next stage
The existing OAS coverage is only about three years and index history about two years. The 60-session nonoverlap subset can be tiny. Treat this as a retrospective pseudo-out-of-sample diagnostic, not an untouched holdout or certified point-in-time backtest: index design may have been informed by this same period. Do not retune based on these results without reserving new independent data. No causal or trading claims, no probability calibration, no transaction costs or actual position returns. Future stage: HYG price scenario model; final dashboard must implement automatic data refresh and freshness checks. Check provider redistribution permissions before public release.

Tests use synthetic inputs solely to validate mechanics. No test data are used by the production script.
