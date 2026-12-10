"""Part 1: source acquisition, validation and descriptive credit features."""
from pathlib import Path
from datetime import datetime, timezone
from io import BytesIO
import hashlib
import time
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent
RAW = ROOT / 'data' / 'raw'
OUT = ROOT / 'data' / 'processed'
START = '2000-01-01'
# series: (frequency, input units, output units)
SERIES = {
    'BAMLH0A0HYM2': ('HY_OAS', 'daily', 'percent', 'bp'),
    'BAMLC0A0CM': ('IG_OAS', 'daily', 'percent', 'bp'),
    'BAMLH0A1HYBB': ('BB_OAS', 'daily', 'percent', 'bp'),
    'BAMLH0A2HYB': ('B_OAS', 'daily', 'percent', 'bp'),
    'BAMLH0A3HYC': ('CCC_OAS', 'daily', 'percent', 'bp'),
    'BAMLH0A0HYM2EY': ('HY_yield', 'daily', 'percent', 'percent'),
    'BAA10Y': ('Baa_Treasury_proxy', 'daily', 'percent', 'bp'),
    'DGS2': ('Treasury_2Y', 'daily', 'percent', 'percent'),
    'DGS5': ('Treasury_5Y', 'daily', 'percent', 'percent'),
    'DGS10': ('Treasury_10Y', 'daily', 'percent', 'percent'),
    'VIXCLS': ('VIX', 'daily', 'index', 'index'),
    'NFCI': ('NFCI', 'weekly', 'index', 'index'),
    'NFCICREDIT': ('NFCI_credit', 'weekly', 'index', 'index'),
    'DRTSCILM': ('Lending_standards', 'quarterly', 'percent', 'percent'),
    'UNRATE': ('Unemployment', 'monthly', 'percent', 'percent'),
}
ETF = ['HYG','JNK','LQD','IEI','SPY']

def parse_fred(content, sid):
    f = pd.read_csv(BytesIO(content), dtype=str)
    date_col = next((c for c in f.columns if c.lower() in ('date','observation_date')), None)
    if date_col is None or sid not in f.columns:
        raise ValueError(f'Expected a FRED date column and {sid}')
    dates = pd.to_datetime(f[date_col], errors='raise')
    if dates.duplicated().any():
        raise ValueError(f'{sid}: duplicate dates')
    v = f[sid].replace({'.':None, '':None})
    x = pd.to_numeric(v, errors='raise')
    s = pd.Series(x.to_numpy(dtype=float), index=pd.DatetimeIndex(dates, name='Date'), name=sid).sort_index().dropna()
    if s.empty or not s.map(lambda n: abs(n) < float('inf')).all():
        raise ValueError(f'{sid}: empty or nonfinite observations')
    return s

def fetch_fred(sid, end, refresh=False):
    path = RAW / f'{sid}.csv'
    url = f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={START}&coed={end}'
    if refresh or not path.exists():
        error = None
        for attempt in range(2):
            try:
                r = requests.get(url, timeout=(10,30)); r.raise_for_status()
                parse_fred(r.content, sid)  # validate before replacing cached file
                path.write_bytes(r.content)
                break
            except Exception as exc:
                error = exc
                if attempt == 0: time.sleep(1)
        else:
            raise RuntimeError(f'{sid}: {error}. Download CSV manually from https://fred.stlouisfed.org/series/{sid} into {path}')
    blob = path.read_bytes()
    s = parse_fred(blob, sid).loc[START:end]
    if s.empty: raise ValueError(f'{sid}: no values in requested interval')
    return s, path, hashlib.sha256(blob).hexdigest()

def fetch_etf(ticker, end, refresh=False):
    path = RAW / f'{ticker}_prices.csv'
    if refresh or not path.exists():
        import yfinance as yf
        f = yf.download(ticker, start=START, end=(pd.Timestamp(end)+pd.Timedelta(days=1)).strftime('%Y-%m-%d'), auto_adjust=False, multi_level_index=False, progress=False, threads=False, timeout=20)
        if f is None or f.empty or not {'Close','Adj Close'}.issubset(f.columns):
            raise ValueError(f'{ticker}: no valid Close and Adj Close from Yahoo Finance')
        f = f[['Close','Adj Close']].dropna()
        validate_etf(f)
        f.to_csv(path,index_label='Date')
    f = pd.read_csv(path,index_col='Date',parse_dates=True).sort_index().loc[START:end]
    validate_etf(f)
    return f, path, hashlib.sha256(path.read_bytes()).hexdigest()

def validate_etf(f):
    if f.empty or f.index.has_duplicates or not {'Close','Adj Close'}.issubset(f.columns):
        raise ValueError('Empty, duplicate or incomplete ETF prices')
    p = f[['Close','Adj Close']]
    if p.isna().any().any() or not ((p>0)&(p<float('inf'))).all().all():
        raise ValueError('Invalid ETF prices')

def credit_features(daily):
    d = pd.DataFrame(index=daily.index)
    for name,a,b in [('HY_minus_IG','HY_OAS','IG_OAS'),('CCC_minus_BB','CCC_OAS','BB_OAS'),('B_minus_BB','B_OAS','BB_OAS'),('Treasury_10Y_minus_2Y_bp','Treasury_10Y','Treasury_2Y')]:
        if a in daily and b in daily:
            d[name]=(daily[a]-daily[b])*(100 if name.startswith('Treasury') else 1)
    return d

def run(end, refresh=False):
    RAW.mkdir(parents=True,exist_ok=True); OUT.mkdir(parents=True,exist_ok=True)
    groups = {f:{} for f in ['daily','weekly','monthly','quarterly']}
    audit=[]; issues=[]
    stamp=datetime.now(timezone.utc).isoformat()
    for sid,(name,freq,unit,out_unit) in SERIES.items():
        print('Loading',sid,name,flush=True)
        try:
            s,path,sha=fetch_fred(sid,end,refresh)
            if out_unit=='bp': s=s*100
            if name.endswith('_OAS') and (s<0).any(): issues.append(f'{name}: negative OAS; verify source')
            groups[freq][name]=s
            audit.append(dict(series=sid,name=name,frequency=freq,unit=out_unit,observations=len(s),first=s.index.min().date(),last=s.index.max().date(),minimum=s.min(),maximum=s.max(),latest=s.iloc[-1],sha256=sha,file=path.name,source=f'https://fred.stlouisfed.org/series/{sid}',audit_utc=stamp))
        except Exception as e: issues.append(str(e))
    for freq,series in groups.items():
        if series: pd.DataFrame(series).sort_index().to_csv(OUT/f'fred_{freq}.csv',index_label='Date')
    daily=pd.DataFrame(groups['daily']).sort_index()
    features=credit_features(daily)
    features.to_csv(OUT/'credit_features_bp.csv',index_label='Date')
    etfs={}
    for ticker in ETF:
        print('Loading',ticker,flush=True)
        try:
            f,path,sha=fetch_etf(ticker,end,refresh)
            for col in f.columns: etfs[f'{ticker}_{col.replace(" ","_")}']=f[col]
            s=f['Adj Close']
            audit.append(dict(series=ticker,name=ticker,frequency='daily',unit='USD adjusted close',observations=len(s),first=s.index.min().date(),last=s.index.max().date(),minimum=s.min(),maximum=s.max(),latest=s.iloc[-1],sha256=sha,file=path.name,source=f'https://finance.yahoo.com/quote/{ticker}/history/',audit_utc=stamp))
        except Exception as e: issues.append(f'{ticker}: {e}')
    if etfs: pd.DataFrame(etfs).sort_index().to_csv(OUT/'etf_prices.csv',index_label='Date')
    audit=pd.DataFrame(audit)
    audit.to_csv(OUT/'data_audit.csv',index=False)
    (OUT/'review.txt').write_text('\n'.join(issues) if issues else 'No download/parse failures. Review coverage, source dates and units manually.',encoding='utf-8')
    if not audit.empty:
        print(audit[['series','name','observations','first','last','latest','unit']].to_string(index=False))
    print('\nReview:', '\n'.join(issues) if issues else 'No download/parse failures.')
    print('Saved:',OUT)
    return daily,features,audit,issues
