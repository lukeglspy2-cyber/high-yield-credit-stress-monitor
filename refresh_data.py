"""Part 7: transactional local end-of-day refresh. No synthetic fallback."""
from pathlib import Path
from datetime import datetime, timezone, timedelta, time
from zoneinfo import ZoneInfo
import argparse, json, os, shutil, tempfile, traceback
import pandas as pd
from filelock import FileLock, Timeout
import credit_data as cd
from dashboard_data import load_dashboard

ROOT = Path(__file__).resolve().parent

def utcnow():
    return datetime.now(timezone.utc)

def cutoff(now=None):
    """Exclude potentially intraday ETF bars. After 4:15 ET allow today's close."""
    eastern=(now or utcnow()).astimezone(ZoneInfo('America/New_York'))
    return (eastern.date() if eastern.time() >= time(16,15) else eastern.date()-timedelta(days=1)).isoformat()

def atomic_json(path, payload):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False) as f:
        tmp=Path(f.name); json.dump(payload,f,indent=2,allow_nan=False); f.flush(); os.fsync(f.fileno())
    try: os.replace(tmp,path)
    finally: tmp.unlink(missing_ok=True)

def active_data(root=ROOT):
    root=Path(root); pointer=root/'refresh_state'/'current.json'
    if not pointer.exists(): return root/'data'/'processed'
    p=json.loads(pointer.read_text(encoding='utf-8'))['snapshot']
    # Restrict manifest to a direct child of the snapshot store.
    if not isinstance(p,str) or Path(p).name!=p or p in ('.','..'): raise ValueError('Invalid snapshot pointer')
    folder=root/'refresh_state'/'snapshots'/p/'processed'
    if not folder.is_dir(): raise ValueError('Active snapshot missing; inspect refresh_state/current.json')
    return folder

def read_status(root=ROOT):
    p=Path(root)/'refresh_state'/'status.json'
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else None

def validate_candidate(data, old=None, end=None):
    summary,ref=data['summary'],data['reference']
    if not 0<=summary['score']<=100: raise ValueError('Invalid index score')
    if abs(float(data['detail'].contribution.sum())-summary['score'])>1e-7: raise ValueError('LGCSI contribution mismatch')
    if end and any(pd.Timestamp(x)>pd.Timestamp(end) for x in (summary['score_date'],summary['latest_observed_spy_date'],ref['as_of'])): raise ValueError('Future-dated or incomplete session')
    if old:
        for name,new,prior in [('LGCSI',summary['score_date'],old['summary']['score_date']),('SPY',summary['latest_observed_spy_date'],old['summary']['latest_observed_spy_date']),('HYG',ref['as_of'],old['reference']['as_of'])]:
            if pd.Timestamp(new)<pd.Timestamp(prior): raise ValueError(f'{name} observation date regressed: {new} < {prior}')
        prior_a=old['audit'].set_index('name'); new_a=data['audit'].set_index('name')
        for name in prior_a.index.intersection(new_a.index):
            if pd.Timestamp(new_a.at[name,'last'])<pd.Timestamp(prior_a.at[name,'last']): raise ValueError(f'{name} source date regressed')
    return summary,ref

def refresh(root=ROOT, end=None, fetch=None):
    root=Path(root); state=root/'refresh_state'; state.mkdir(parents=True,exist_ok=True)
    snapshots=state/'snapshots'; snapshots.mkdir(exist_ok=True)
    end=end or cutoff(); stamp=utcnow().strftime('%Y%m%dT%H%M%S%fZ')
    with FileLock(str(state/'refresh.lock'),timeout=0):
        stage=snapshots/stamp; stage.mkdir()
        status=dict(attempt_utc=utcnow().isoformat(),requested_end=end,state='running')
        atomic_json(state/'status.json',status)
        old_raw,old_out=cd.RAW,cd.OUT
        try:
            prev=active_data(root); old=load_dashboard(prev) if prev.is_dir() else None
            cd.RAW=stage/'raw'; cd.OUT=stage/'processed'
            _,_,audit,issues=(fetch or cd.run)(end,True)
            if issues: raise ValueError('Source validation failed: '+'; '.join(issues))
            expected=set(cd.SERIES)|set(cd.ETF)
            if set(audit['series'])!=expected or len(audit)!=len(expected): raise ValueError('Incomplete source audit')
            data=load_dashboard(cd.OUT)
            summary,ref=validate_candidate(data,old,end)
            status.update(state='success',completed_utc=utcnow().isoformat(),snapshot=stamp,score_date=summary['score_date'],score=summary['score'],latest_spy=summary['latest_observed_spy_date'],scenario_date=ref['as_of'],session_lag=summary['session_lag'],scenario_lag=ref['session_lag'])
            # Store immutable as-observed publication record and reconstructed series separately.
            data['history'].to_csv(stage/'lgcsi_history.csv',index_label='Date')
            atomic_json(stage/'publication.json',{**status,'summary':summary,'reference':ref})
            atomic_json(state/'current.json',{'snapshot':stamp})
        except Exception as exc:
            status.update(state='failed',completed_utc=utcnow().isoformat(),error=str(exc))
            atomic_json(state/'status.json',status)
            shutil.rmtree(stage,ignore_errors=True)
            raise
        finally:
            cd.RAW,cd.OUT=old_raw,old_out
        atomic_json(state/'status.json',status)
        return status

def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--end',help='Optional historical cutoff; cannot regress current snapshot'); args=parser.parse_args()
    try:
        if args.end and pd.Timestamp(args.end)>pd.Timestamp(cutoff()): raise ValueError('End exceeds completed-session cutoff')
        result=refresh(end=args.end); print(json.dumps(result,indent=2)); print('REFRESH COMPLETE: reopen/reload dashboard.')
    except Timeout: print('Another refresh is running.'); return 2
    except Exception: traceback.print_exc(); return 1
    return 0

if __name__=='__main__': raise SystemExit(main())
