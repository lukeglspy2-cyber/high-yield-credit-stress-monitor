"""Synthetic fixtures ONLY for unit tests; never used as market inputs."""
import tempfile
import unittest
from pathlib import Path
import numpy as np
import pandas as pd
from part5 import (duration_scenario, trade_pnl, put_spread_expiry, historical_changes,
                   fit_sensitivity, scenario_grid, load_market, reference)


class TestPart5(unittest.TestCase):
    def test_duration(self):
        r=duration_scenario(76.33,348,600,0)
        self.assertAlmostEqual(r['price_return_pct'],-7.56)
        self.assertAlmostEqual(r['modeled_price'],70.559452)
        self.assertAlmostEqual(duration_scenario(100,350,350,0)['modeled_price'],100)
        self.assertAlmostEqual(duration_scenario(100,350,450,-100)['modeled_price'],100)
        self.assertAlmostEqual(duration_scenario(100,350,450,50,2,4)['modeled_price'],95)
        with self.assertRaises(ValueError): duration_scenario(100,350,10000,0,3,20)

    def test_trade(self):
        p=trade_pnl(80,70,-100,1_000_000,1,.5,10,5)
        self.assertEqual(p['price_pnl_usd'],1000)
        self.assertEqual(p['net_pnl_usd'],935)
        self.assertAlmostEqual(p['return_on_budget_pct'],9.35)
        self.assertEqual(trade_pnl(80,70,100)['net_pnl_usd'],-1000)

    def test_put(self):
        for price,pnl in [(80,-100),(75,-100),(74,0),(72,200),(70,400),(60,400)]:
            self.assertEqual(put_spread_expiry(price,75,70,1)['net_pnl_usd'],pnl)
        with self.assertRaises(ValueError): put_spread_expiry(70,70,75,1)
        with self.assertRaises(ValueError): put_spread_expiry(70,75,70,5)

    def test_missing(self):
        f=pd.DataFrame({'treasury_pct':[4,4.1,4.2,4.3],'oas_bp':[300,np.nan,330,340], 'adjusted':[80,79,78,77]},index=pd.bdate_range('2025-01-01',periods=4))
        self.assertEqual(len(historical_changes(f,1)),1)
        self.assertEqual(len(historical_changes(f,2)),1)

    def test_fit(self):
        rng=np.random.default_rng(42); n=400
        rates=rng.normal(0,3,n); spread=rng.normal(0,6,n)
        ret=-.025*rates-.035*spread
        f=pd.DataFrame({'treasury_pct':4+np.cumsum(rates)/100,'oas_bp':500+np.cumsum(spread),
                        'adjusted':80*np.cumprod(1+ret/100)},index=pd.bdate_range('2024-01-01',periods=n))
        r,c,_=fit_sensitivity(f,1); b=r.set_index('factor').beta
        self.assertAlmostEqual(b.rates_bp,-.025,places=8); self.assertAlmostEqual(b.spread_bp,-.035,places=8)
        self.assertLess(c['conditional_rmse_pct'],1e-8)
        self.assertLess(c['train_last'],c['test_window_start'])
        r,c,_=fit_sensitivity(f,20); self.assertLess(c['train_last'],c['test_window_start'])
        g=scenario_grid({'close':80,'oas_bp':350},[350,500],[0,100],empirical=r)
        self.assertEqual(len(g),4); self.assertEqual(g.iloc[0].modeled_price,80)
        self.assertEqual(g.iloc[0].empirical_shock_return_pct,0)

    def test_audit_and_reference(self):
        idx=pd.bdate_range('2025-01-01',periods=3); d=pd.DataFrame({'HY_OAS':[300,310,np.nan],'Treasury_5Y':[4,4.1,4.2]},index=idx)
        e=pd.DataFrame({'HYG_Close':[80,79,78],'HYG_Adj_Close':[70,69,68],'SPY_Adj_Close':[500,501,502]},index=idx)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); d.to_csv(p/'fred_daily.csv',index_label='Date'); e.to_csv(p/'etf_prices.csv',index_label='Date')
            rows=[]
            for name,s,unit in [('HY_OAS',d.HY_OAS,'bp'),('Treasury_5Y',d.Treasury_5Y,'percent'),('HYG',e.HYG_Adj_Close,'USD adjusted close'),('SPY',e.SPY_Adj_Close,'USD adjusted close')]:
                s=s.dropna(); rows.append(dict(name=name,unit=unit,last=s.index[-1],observations=len(s),latest=s.iloc[-1]))
            pd.DataFrame(rows).to_csv(p/'data_audit.csv',index=False)
            r=reference(load_market(p)); self.assertEqual(r['close'],79); self.assertEqual(r['session_lag'],1)
            rows[0]['latest']=999; pd.DataFrame(rows).to_csv(p/'data_audit.csv',index=False)
            with self.assertRaises(ValueError): load_market(p)

if __name__=='__main__': unittest.main()
