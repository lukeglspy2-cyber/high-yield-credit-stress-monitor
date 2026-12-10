import unittest
import pandas as pd
from credit_data import parse_fred, credit_features, validate_etf

class TestPart1(unittest.TestCase):
    def test_fred(self):
        s=parse_fred(b'observation_date,TEST\n2024-01-01,.\n2024-01-02,3.25\n','TEST')
        self.assertEqual(len(s),1); self.assertEqual(s.iloc[0],3.25)
    def test_duplicate(self):
        with self.assertRaises(ValueError): parse_fred(b'DATE,TEST\n2024-01-01,1\n2024-01-01,2\n','TEST')
    def test_features(self):
        d=pd.DataFrame({'HY_OAS':[300,None],'IG_OAS':[100,90],'CCC_OAS':[700,800],'BB_OAS':[200,200],'Treasury_10Y':[4,4],'Treasury_2Y':[3,3]})
        f=credit_features(d)
        self.assertEqual(f.HY_minus_IG.iloc[0],200);self.assertTrue(pd.isna(f.HY_minus_IG.iloc[1]));self.assertEqual(f.CCC_minus_BB.iloc[0],500);self.assertEqual(f.Treasury_10Y_minus_2Y_bp.iloc[0],100)
    def test_etf(self):
        with self.assertRaises(ValueError):validate_etf(pd.DataFrame({'Close':[0],'Adj Close':[1]}))
if __name__=='__main__':unittest.main()
