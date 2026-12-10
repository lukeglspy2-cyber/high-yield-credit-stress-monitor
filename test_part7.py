"""Synthetic test fixtures only; no network requests."""
import tempfile
from pathlib import Path
from datetime import datetime, timezone
import pandas as pd
import pytest
import credit_data as cd
from test_part6 import fixture
from refresh_data import refresh, active_data, read_status, cutoff


def fake_fetch(end, refresh_flag):
    assert refresh_flag
    cd.OUT.mkdir(parents=True)
    fixture(cd.OUT)
    audit=pd.read_csv(cd.OUT/'data_audit.csv')
    lookup={v[0]:k for k,v in cd.SERIES.items()}; lookup.update({t:t for t in cd.ETF})
    audit['series']=audit['name'].map(lookup)
    remaining=set(cd.SERIES)|set(cd.ETF)
    remaining-=set(audit.series)
    extra=pd.DataFrame([dict(series=s,name=cd.SERIES[s][0] if s in cd.SERIES else s,last='2025-01-01') for s in remaining])
    audit=pd.concat([audit,extra],ignore_index=True)
    audit.to_csv(cd.OUT/'data_audit.csv',index=False)
    return None,None,audit,[]


def test_publish_and_failure():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        p=refresh(root,'2026-12-02',fake_fetch)
        assert p['state']=='success'
        first=active_data(root)
        assert (first.parent/'publication.json').exists()
        assert (first.parent/'lgcsi_history.csv').exists()
        def bad(end, flag): return None,None,pd.DataFrame(),['mock outage']
        with pytest.raises(ValueError,match='mock outage'): refresh(root,'2026-12-03',bad)
        assert active_data(root)==first
        assert read_status(root)['state']=='failed'
        assert len(list((root/'refresh_state'/'snapshots').iterdir()))==1
        q=refresh(root,'2026-12-03',fake_fetch)
        assert q['state']=='success' and active_data(root)!=first
        assert first.exists()


def test_cutoff():
    assert cutoff(datetime(2026,12,9,20,0,tzinfo=timezone.utc))=='2026-12-08'
    assert cutoff(datetime(2026,12,9,22,0,tzinfo=timezone.utc))=='2026-12-09'
    assert cutoff(datetime(2026,7,9,20,0,tzinfo=timezone.utc))=='2026-07-08'
    assert cutoff(datetime(2026,7,9,21,0,tzinfo=timezone.utc))=='2026-07-09'


def test_reject_future_and_partial():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        with pytest.raises(ValueError,match='Future-dated'): refresh(root,'2024-01-01',fake_fetch)
        assert not (root/'refresh_state'/'current.json').exists()
        def partial(end, flag):
            a,b,c,d=fake_fetch(end,flag); return a,b,c.iloc[:-1],d
        with pytest.raises(ValueError,match='Incomplete source audit'): refresh(root,'2026-12-02',partial)
        assert read_status(root)['state']=='failed'
