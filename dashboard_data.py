"""Part 6: shared local-data and scenario interface. No network or synthetic fallback."""
from pathlib import Path
import pandas as pd
import numpy as np
from part2 import load_inputs, prior_stats, lead_lag, regimes, current_snapshot, features
from part3 import prepare, compute, latest_snapshot, forward_study
from part5 import load_market, reference, duration_scenario, trade_pnl, put_spread_expiry

ROOT = Path(__file__).resolve().parent

def load_dashboard(folder):
    folder=Path(folder)
    d,e,audit=load_inputs(folder)
    f=prepare(d,e)
    for col in ['IG_OAS','Treasury_5Y']: f[col]=d[col].reindex(f.index)
    f['HY_minus_IG']=f.HY_OAS-f.IG_OAS
    r,s,p,c=compute(f)
    summary,detail=latest_snapshot(f,r,s,p,c)
    market=load_market(folder)
    return dict(daily=d,etfs=e,audit=audit,frame=f,history=r,pillars=p,contributions=c,summary=summary,detail=detail,reference=reference(market))

def scenario(ref, target, shock, dr, ds, shares, nav, budget, dist=0., borrow=0., costs=0.):
    x=duration_scenario(ref['close'],ref['oas_bp'],target,shock,dr,ds)
    return {**x,**trade_pnl(ref['close'],x['modeled_price'],shares,nav,budget,dist,borrow,costs)}

def matrix(ref, targets, shocks, dr, ds):
    rows=[]
    for target in targets:
        row=[]
        for shock in shocks:
            try: row.append(duration_scenario(ref['close'],ref['oas_bp'],target,shock,dr,ds)['modeled_price'])
            except ValueError: row.append(np.nan)
        rows.append(row)
    return pd.DataFrame(rows,index=pd.Index(targets,name='Target HY OAS (bp)'),columns=pd.Index(shocks,name='5Y Treasury shock (bp)'))

def read_saved(path, required):
    if not Path(path).is_file(): return None
    f=pd.read_csv(path)
    if not set(required).issubset(f): raise ValueError(f'Unexpected columns in {Path(path).name}; regenerate the research output.')
    return f
