# U.S. Corporate Credit Stress & High-Yield Relative Value

Part 1 — local research data pipeline and initial charts. Python 3.12 recommended.

Install: `python -m pip install -r requirements.txt`. Run `python part1.py` or `%run part1.py` in Jupyter from the project root. The default snapshot ends December 2, 2026; providers may report with a lag. Use `--end YYYY-MM-DD --refresh` to request a later snapshot. Without refresh the script reuses local CSVs. If a FRED request fails, download the specified series CSV from its FRED page into `data/raw/` using the exact series ID filename, then rerun without `--refresh`. ETF manual fallback: `data/raw/HYG_prices.csv` etc., with Date, Close, Adj Close columns.

Actual ICE OAS data have limited available history; Baa-Treasury is a different long-run proxy, never substituted for OAS. FRED percentages are converted to basis points only for spreads. ETF close and adjusted close are separate. No filling or interpolation; monthly, weekly, and quarterly observations remain separate. Observation dates are not release dates, and revised macro series are not point-in-time vintages. Later predictive research must handle publication lags, vintages and look-ahead. No proprietary index or trading results yet.

Review `data/processed/data_audit.csv` and `review.txt`. Download failures are explicit; do not advance until required series are verified. Raw files, processed data and charts are ignored by Git pending source permissions. Source links and SHA256 fingerprints appear in the audit. This is research, not live pricing.
