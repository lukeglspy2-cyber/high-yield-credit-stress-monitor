"""Offline transport tests; synthetic fixtures only."""
import io, zipfile, json
import pytest
from refresh_data import refresh, active_data
from test_part7 import fake_fetch
from cloud_snapshot import pack, unpack, restore


def zipped(path):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:
        for f in path.rglob('*'):
            if f.is_file(): z.write(f,f.relative_to(path).as_posix())
    return b.getvalue()


def test_roundtrip(tmp_path):
    root=tmp_path/'source'; root.mkdir()
    status=refresh(root,'2026-12-02',fake_fetch)
    folder=tmp_path/'publish'; pack(root,folder)
    blob=zipped(folder)
    assert unpack(blob,tmp_path/'app')['score']==status['score']
    dest=tmp_path/'runner'; restore(dest,blob)
    assert (active_data(dest)/'fred_daily.csv').is_file()
    assert refresh(dest,'2026-12-03',fake_fetch)['state']=='success'


def test_bad_archive(tmp_path):
    root=tmp_path/'source'; root.mkdir(); refresh(root,'2026-12-02',fake_fetch)
    folder=tmp_path/'publish'; pack(root,folder)
    p=folder/'publication.json'; data=json.loads(p.read_text()); data['score']+=1; p.write_text(json.dumps(data))
    with pytest.raises(ValueError,match='reconcile'): unpack(zipped(folder),tmp_path/'app')
    (folder/'unapproved.txt').write_text('x')
    with pytest.raises(ValueError,match='Unexpected'): unpack(zipped(folder),tmp_path/'app2')
