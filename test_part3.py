import unittest
import numpy as np
import pandas as pd
from part3 import compute, prior_percentile, prepare, latest_snapshot, forward_study, classify, PILLARS

class TestIndex(unittest.TestCase):
    def setUp(self):
        idx=pd.bdate_range('2020-01-01',periods=320)
        x=np.arange(len(idx),dtype=float)
        self.f=pd.DataFrame({col:x.copy() for _,cols in PILLARS.values() for col in cols},index=idx)
        self.f['HYG']=100+x/100; self.f['SPY']=100+x/50
    def test_prior_only_ties_and_missing(self):
        s=pd.Series([1.,2.,2.,np.nan,4.,0.]); a=prior_percentile(s,2)
        self.assertEqual(a.iloc[2],75); self.assertTrue(pd.isna(a.iloc[3])); self.assertEqual(a.iloc[4],100); self.assertEqual(a.iloc[5],0)
    def test_bounds_weights_reconcile(self):
        r,s,p,c=compute(self.f,10)
        self.assertAlmostEqual(sum(w for w,_ in PILLARS.values()),1)
        self.assertTrue(r.LGCSI.iloc[:10].isna().all()); self.assertAlmostEqual(r.LGCSI.iloc[-1],100)
        self.assertAlmostEqual(c.iloc[-1].sum(),r.LGCSI.iloc[-1]); self.assertAlmostEqual(r.stress_level.iloc[-1],100)
        self.assertAlmostEqual(r.stress_momentum.iloc[-1],100)
    def test_no_reweight_missing(self):
        self.f.iloc[-1,self.f.columns.get_loc('VIX')]=np.nan
        r,s,p,c=compute(self.f,10)
        self.assertTrue(pd.isna(r.LGCSI.iloc[-1])); self.assertEqual(r.components_available.iloc[-1],7)
        summary,detail=latest_snapshot(self.f,r,s,p,c); self.assertEqual(summary['session_lag'],1)
        self.assertAlmostEqual(detail.contribution.sum(),summary['score'])
    def test_future_invariance(self):
        r,*_=compute(self.f,10); short,*_=compute(self.f.iloc[:100],10)
        pd.testing.assert_series_equal(r.LGCSI.iloc[:100],short.LGCSI)
    def test_regime_boundaries(self):
        self.assertEqual(list(classify(pd.Series([0,20,40,60,80,100])).astype(str)),['Low','Subdued','Normal','Elevated','High','High'])
    def test_forward_delays(self):
        r,*_=compute(self.f,10); fw=forward_study(self.f,r)
        b=fw[(fw.target=='HY OAS (bp)')&(fw.horizon==5)&(fw.delay==1)&(fw.regime=='All eligible')]
        self.assertTrue((b['mean']==5).all()); self.assertLess(b[b.nonoverlap].n.iloc[0],b[~b.nonoverlap].n.iloc[0])
    def test_prepare_sign_and_session_gaps(self):
        idx=pd.bdate_range('2020-01-01',periods=22)
        d=pd.DataFrame({c:np.arange(22,dtype=float)+100 for c in ['HY_OAS','BB_OAS','B_OAS','CCC_OAS','VIX','Baa_Treasury_proxy']},index=idx)
        e=pd.DataFrame({'SPY_Adj_Close':100.,'HYG_Adj_Close':100.,'IEI_Adj_Close':100.},index=idx); e.loc[idx[-1],'HYG_Adj_Close']=90
        d.loc[idx[20],'HY_OAS']=np.nan
        f=prepare(d,e); self.assertTrue(pd.isna(f.HY_change20.iloc[20])); self.assertAlmostEqual(f.HYG_IEI_weakness20.iloc[-1],10)
if __name__=='__main__': unittest.main()
