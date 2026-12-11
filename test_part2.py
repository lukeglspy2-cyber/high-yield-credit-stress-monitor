"""Offline synthetic unit tests. No test data are distributed as market data."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
import pandas as pd
from part2 import prior_stats, prepare, forward_targets, features, lead_lag, summarize, load_inputs, read_frame, DAILY_REQUIRED, ETF_REQUIRED


def fixture(n=800):
    idx=pd.bdate_range('2023-01-02',periods=n,name='Date'); rng=np.random.default_rng(12)
    d=pd.DataFrame(index=idx)
    for i,c in enumerate(DAILY_REQUIRED):
        d[c]=100+100*i+np.cumsum(rng.normal(0,2,n)) if c.endswith('_OAS') or c=='Baa_Treasury_proxy' else 20+rng.random(n)
    e=pd.DataFrame({f'{t}_Adj_Close':100*np.exp(np.cumsum(rng.normal(.0002,.008,n))) for t in ETF_REQUIRED},index=idx)
    return d,e


class Tests(unittest.TestCase):
    def test_csv_roundtrip_precision(self):
        expected = pd.DataFrame({"spread": [461.00000000000006, 350.00000000000006, 350.0]}, index=pd.date_range("2026-01-01", periods=3, name="Date"))
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"precision.csv"
            expected.to_csv(path)
            pd.testing.assert_frame_equal(expected, read_frame(path), check_exact=True, check_freq=False)

    def test_prior_only_and_missing(self):
        idx=pd.bdate_range('2024-01-01',periods=7); s=pd.Series([1.,2.,3.,np.nan,5.,6.,100.],index=idx)
        a=prior_stats(s,3); self.assertAlmostEqual(a.loc[idx[4],'z'],3); self.assertEqual(a.loc[idx[4],'percentile'],100); self.assertTrue(pd.isna(a.loc[idx[3],'z']))
        changed=s.copy(); changed.iloc[-1]=10000; pd.testing.assert_frame_equal(a.iloc[:-1],prior_stats(changed,3).iloc[:-1])
    def test_flat_and_ties(self):
        a=prior_stats(pd.Series([2.,2.,2.,2.]),3); self.assertTrue(pd.isna(a.z.iloc[-1])); self.assertEqual(a.percentile.iloc[-1],50)
    def test_exact_forward_endpoints(self):
        d,e=fixture(); f=prepare(d,e); y=forward_targets(f,1)
        self.assertAlmostEqual(y.HY_OAS__fwd5.iloc[0],f.HY_OAS.iloc[6]-f.HY_OAS.iloc[1]); self.assertAlmostEqual(y.HYG__fwd5.iloc[0],100*(f.HYG.iloc[6]/f.HYG.iloc[1]-1)); self.assertTrue(pd.isna(y.HYG__fwd5.iloc[-6]))
        f.loc[f.index[6],'HY_OAS']=np.nan; self.assertTrue(pd.isna(forward_targets(f,1).HY_OAS__fwd5.iloc[0]))
    def test_session_alignment(self):
        d,e=fixture(); d=d.drop(d.index[20]); f=prepare(d,e); self.assertEqual(len(f),len(e)); self.assertTrue(pd.isna(f.HY_OAS.iloc[20])); self.assertTrue(pd.isna(f.HY_change20.iloc[40]))
    def test_nonoverlap(self):
        idx=pd.bdate_range('2024-01-01',periods=31); s=pd.Series(2.,index=idx); y=pd.Series(1.,index=idx)
        a=summarize(s,y,5,1,True); self.assertEqual(a[1]['n'],7)
    def test_lag_direction(self):
        d,e=fixture(); f=prepare(d,e); rng=np.random.default_rng(42); f['CCC_minus_BB']=rng.normal(size=len(f)).cumsum(); f['HY_OAS']=f.CCC_minus_BB.shift(10)
        a=lead_lag(f); r=a[(a.signal=='CCC-BB')&(a.target=='HY OAS')]; self.assertAlmostEqual(r.loc[r.lag==10,'pearson'].iloc[0],1.)
    def test_audit(self):
        d,e=fixture(); rows=[]
        for name,s in [(c,d[c]) for c in DAILY_REQUIRED]+[(t,e[f'{t}_Adj_Close']) for t in ETF_REQUIRED]:
            unit='bp' if name.endswith('_OAS') or name=='Baa_Treasury_proxy' else ('USD adjusted close' if name in ETF_REQUIRED else ('percent' if name=='Treasury_5Y' else 'index'))
            rows.append(dict(name=name,observations=len(s),last=s.index[-1].date(),latest=s.iloc[-1],unit=unit))
        with TemporaryDirectory() as tmp:
            p=Path(tmp); d.to_csv(p/'fred_daily.csv'); e.to_csv(p/'etf_prices.csv'); pd.DataFrame(rows).to_csv(p/'data_audit.csv',index=False); load_inputs(p)
            d.iloc[-1,0]+=5; d.to_csv(p/'fred_daily.csv')
            with self.assertRaises(ValueError): load_inputs(p)

if __name__=='__main__': unittest.main()
