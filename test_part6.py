"""Synthetic test fixtures only, never used by the dashboard."""
import tempfile
from pathlib import Path
import unittest
import numpy as np
import pandas as pd
from dashboard_data import load_dashboard, scenario, matrix, read_saved
from part2 import lead_lag, regimes
from part3 import forward_study

def fixture(path):
    i=pd.bdate_range('2024-01-01',periods=550); rng=np.random.default_rng(18)
    d=pd.DataFrame(index=i); e=pd.DataFrame(index=i)
    for c,base in [('HY_OAS',350),('IG_OAS',100),('BB_OAS',200),('B_OAS',400),('CCC_OAS',1000),('Baa_Treasury_proxy',180),('VIX',20),('Treasury_5Y',4)]:
        d[c]=base+np.cumsum(rng.normal(0,.005 if c=='Treasury_5Y' else .1 if c=='VIX' else 1,len(i)))
    for c,base in [('SPY',500),('HYG',76),('IEI',110)]:
        e[c+'_Adj_Close']=base*np.exp(np.cumsum(rng.normal(0,.005,len(i)))); e[c+'_Close']=e[c+'_Adj_Close']
    rows=[]
    for c in d: rows.append(dict(name=c,unit='percent' if c=='Treasury_5Y' else 'index' if c=='VIX' else 'bp',last=i[-1],observations=len(i),latest=d[c].iloc[-1]))
    for c in ['SPY','HYG','IEI']: rows.append(dict(name=c,unit='USD adjusted close',last=i[-1],observations=len(i),latest=e[c+'_Adj_Close'].iloc[-1]))
    d.to_csv(path/'fred_daily.csv',index_label='Date'); e.to_csv(path/'etf_prices.csv',index_label='Date'); pd.DataFrame(rows).to_csv(path/'data_audit.csv',index=False)

class TestPart6(unittest.TestCase):
    def test_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp); fixture(path); a=load_dashboard(path)
            self.assertEqual(a['summary']['score_date'],a['reference']['as_of']); self.assertAlmostEqual(a['detail'].contribution.sum(),a['summary']['score']); self.assertTrue(a['history'].LGCSI.dropna().between(0,100).all())
            self.assertFalse(lead_lag(a['frame']).empty); self.assertFalse(regimes(a['frame']).empty); self.assertFalse(forward_study(a['frame'],a['history']).empty)
    def test_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp); fixture(path); a=pd.read_csv(path/'data_audit.csv'); a.loc[a.name=='HY_OAS','latest']=999.; a.to_csv(path/'data_audit.csv',index=False)
            with self.assertRaises(ValueError): load_dashboard(path)
    def test_scenario(self):
        r={'close':76.33,'oas_bp':348}; a=scenario(r,600,0,3,3,-100,1000000,1)
        self.assertAlmostEqual(a['modeled_price'],70.559452); self.assertAlmostEqual(a['net_pnl_usd'],577.0548)
        self.assertAlmostEqual(matrix(r,[600],[0],3,3).iloc[0,0],a['modeled_price']); self.assertTrue(np.isnan(matrix(r,[100000],[0],3,3).iloc[0,0]))
    def test_optional(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'x.csv'; self.assertIsNone(read_saved(p,['a'])); pd.DataFrame({'b':[1]}).to_csv(p,index=False)
            with self.assertRaises(ValueError): read_saved(p,['a'])
if __name__=='__main__': unittest.main()
