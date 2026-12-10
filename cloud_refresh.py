"""Run in a PRIVATE GitHub repository only; keep vendor data out of git."""
import os
import shutil
import tempfile
from pathlib import Path
from datetime import datetime, timezone
from cloud_snapshot import latest_artifact, download, restore, pack, RESEARCH
from refresh_data import refresh, active_data, atomic_json, ROOT


def main():
    repo=os.environ['GITHUB_REPOSITORY']; token=os.environ['GITHUB_TOKEN']
    prior=latest_artifact(repo,token)
    if prior: restore(ROOT,download(repo,token,prior['id']))
    else: print('No retained successful artifact; starting initial cloud snapshot.')
    status=refresh(ROOT)
    research=ROOT/'cloud_research'
    if os.environ.get('REBUILD_RESEARCH')=='true' or not all((research/n).is_file() for n in RESEARCH):
        import part4,part5
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp)
            part4.main(active_data(ROOT),base/'part4',False)
            part5.main(active_data(ROOT),base/'part5',False)
            for name in RESEARCH:
                p=research/name; p.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(base/name,p)
            atomic_json(research/'metadata.json',{'input_score_date':status['score_date'],
                'built_utc':datetime.now(timezone.utc).isoformat()})
    pack(ROOT,ROOT/'cloud_publish')
    print('Validated private publication ready:',status['score_date'],status['score'])

if __name__=='__main__': main()
