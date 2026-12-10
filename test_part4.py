import unittest
import numpy as np
import pandas as pd
from part4 import MODELS, walk_forward, outcomes, evaluate, regression

class TestPart4(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(42); idx=pd.bdate_range('2024-01-01',periods=150)
        self.f=pd.DataFrame({c:rng.normal(size=len(idx)) for cols in MODELS.values() for c in cols},index=idx)
        self.f['HY_OAS']=300+self.f.HY_OAS.cumsum(); self.f['HYG']=100+self.f.LGCSI.cumsum()/10
        self.f['IEI']=100+self.f.VIX.cumsum()/10; self.f['SPY']=100+self.f.SPY_ret20.cumsum()/10
    def test_outcome_timing(self):
        f=self.f; y=outcomes(f,5,2); self.assertAlmostEqual(y.iloc[0]['HY OAS (bp)'],f.HY_OAS.iloc[7]-f.HY_OAS.iloc[2]); self.assertTrue(y.iloc[-7:].isna().all().all())
    def test_purge_and_matched_dates(self):
        f=self.f; y=outcomes(f,5,2)['HY OAS (bp)']; p=walk_forward(f,y,5,2,30,5)
        self.assertTrue((p.last_training_exit<p.fit_date).all()); self.assertTrue((p.fit_date<=p.signal_date).all()); self.assertTrue((p.signal_date<p.entry_date).all())
        self.assertTrue((p.groupby('signal_date').model.nunique()==len(MODELS)+1).all())
        m=evaluate(p,5); self.assertTrue((m[m['sample']=='Nonoverlapping'].n<m[m['sample']=='All forecasts'].n.iloc[0]).all()); self.assertAlmostEqual(m[(m.model=='HY OAS only')&(m['sample']=='All forecasts')].oos_r2_vs_oas.iloc[0],0)
    def test_future_invariance(self):
        f=self.f; y=outcomes(f,5,1)['HY OAS (bp)']; p=walk_forward(f,y,5,1,30,5)
        cutoff=f.index[100]; g=f.copy(); g.loc[cutoff:,'HY_OAS']+=1000
        q=walk_forward(g,outcomes(g,5,1)['HY OAS (bp)'],5,1,30,5)
        a=p[p.signal_date<cutoff].forecast.to_numpy(); b=q[q.signal_date<cutoff].forecast.to_numpy(); np.testing.assert_allclose(a,b)
    def test_missing_no_fill(self):
        f=self.f.copy(); f.loc[f.index[80],'LGCSI']=np.nan
        p=walk_forward(f,outcomes(f,5,1)['HY OAS (bp)'],5,1,30,5); self.assertFalse((p.signal_date==f.index[80]).any())
    def test_regression_known_beta(self):
        x=self.f[['VIX']]; y=2*x.VIX+3; rows,_=regression(y,x,5); self.assertAlmostEqual(rows[0]['beta'],2.)

if __name__=='__main__': unittest.main()
