"""Private GitHub Actions snapshot transport; no network in local dashboard mode."""
import io
import json
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

import requests
from dashboard_data import load_dashboard
from refresh_data import active_data, atomic_json, validate_candidate

ARTIFACT = 'lgcsi-validated-snapshot'
WORKFLOW = 'lgcsi_refresh.yml'
REQUIRED = {'processed/fred_daily.csv', 'processed/etf_prices.csv',
            'processed/data_audit.csv', 'publication.json'}
RESEARCH = {'part4/macro_regressions.csv', 'part4/walk_forward_metrics.csv',
            'part5/hyg_sensitivity.csv', 'part5/conditional_holdout.csv'}
ALLOWED = REQUIRED | {'processed/'+n for n in ('fred_weekly.csv','fred_monthly.csv',
    'fred_quarterly.csv','credit_features_bp.csv','review.txt')} | {'research/'+n for n in RESEARCH} | {'research/metadata.json'}
LIMIT = 25 * 1024 * 1024


def api(repo, token, path, **kwargs):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repo):
        raise ValueError('Invalid GitHub repository name')
    return requests.get(f'https://api.github.com/repos/{repo}/{path}',
        headers={'Authorization': f'Bearer {token}', 'Accept': 'application/vnd.github+json',
                 'X-GitHub-Api-Version': '2022-11-28'}, timeout=(10,60), **kwargs)


def latest_artifact(repo, token):
    """Find newest retained artifact from a successful run of our workflow."""
    response = api(repo,token,f'actions/workflows/{WORKFLOW}/runs',params={'status':'success','per_page':30})
    response.raise_for_status()
    for run in response.json()['workflow_runs']:
        response = api(repo,token,f"actions/runs/{run['id']}/artifacts",params={'per_page':100})
        response.raise_for_status()
        matches = [a for a in response.json()['artifacts'] if a['name']==ARTIFACT and not a['expired']]
        if matches:
            return max(matches,key=lambda a:a['id'])
    return None


def latest_run(repo,token):
    response=api(repo,token,f'actions/workflows/{WORKFLOW}/runs',params={'per_page':1})
    response.raise_for_status()
    runs=response.json()['workflow_runs']
    return {k:runs[0].get(k) for k in ('status','conclusion','created_at')} if runs else None


def download(repo,token,artifact_id):
    # requests removes Authorization when redirected to another hostname.
    with api(repo,token,f'actions/artifacts/{int(artifact_id)}/zip',stream=True) as response:
        response.raise_for_status()
        b=bytearray()
        for chunk in response.iter_content(65536):
            b.extend(chunk)
            if len(b)>LIMIT: raise ValueError('Cloud archive exceeds size limit')
    return bytes(b)


def unpack(blob, destination):
    """Allowlist archive paths and verify index / reference before accepting it."""
    destination=Path(destination)
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        files=[i for i in z.infolist() if not i.is_dir()]
        names={i.filename for i in files}
        if not REQUIRED<=names or not names<=ALLOWED or len(names)!=len(files):
            raise ValueError('Unexpected or incomplete cloud archive')
        if sum(i.file_size for i in files)>LIMIT: raise ValueError('Expanded archive too large')
        for i in files:
            p=destination/i.filename; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(z.read(i))
    pub=json.loads((destination/'publication.json').read_text(encoding='utf-8'))
    if pub['state']!='success' or not re.fullmatch(r'\d{8}T\d{12}Z',pub['snapshot']):
        raise ValueError('Invalid publication manifest')
    data=load_dashboard(destination/'processed')
    summary,ref=validate_candidate(data,end=pub['requested_end'])
    if (summary['score_date']!=pub['score_date'] or abs(summary['score']-pub['score'])>1e-7
            or ref['as_of']!=pub['scenario_date'] or summary['latest_observed_spy_date']!=pub['latest_spy']):
        raise ValueError('Cloud manifest does not reconcile with data')
    return pub


def restore(root,blob):
    """Restore previous successful cloud snapshot for Part 7 regression checks."""
    root=Path(root); state=root/'refresh_state'
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp); pub=unpack(blob,base)
        dest=state/'snapshots'/pub['snapshot']; dest.mkdir(parents=True,exist_ok=True)
        shutil.copytree(base/'processed',dest/'processed',dirs_exist_ok=True)
        shutil.copy2(base/'publication.json',dest/'publication.json')
        if (base/'research').exists(): shutil.copytree(base/'research',root/'cloud_research',dirs_exist_ok=True)
        atomic_json(state/'current.json',{'snapshot':pub['snapshot']})
        atomic_json(state/'status.json',pub)
    return pub


def pack(root, dest):
    root=Path(root); dest=Path(dest); dest.mkdir(parents=True,exist_ok=True)
    active=active_data(root); shutil.copy2(active.parent/'publication.json',dest/'publication.json')
    for name in ALLOWED:
        if name.startswith('processed/'):
            src=active/Path(name).name
        elif name.startswith('research/'):
            src=root/'cloud_research'/name.removeprefix('research/')
        else: continue
        if src.is_file():
            p=dest/name; p.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(src,p)
    if not all((dest/n).is_file() for n in REQUIRED): raise ValueError('Incomplete publication')
