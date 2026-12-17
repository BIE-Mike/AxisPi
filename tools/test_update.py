"""Exercise a local pre-installer checkout without touching services."""
import json, subprocess, tempfile, os
from pathlib import Path
from unittest.mock import patch
import update as u
repo=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)/'runtime'
    root.mkdir()
    for d in ('data','private','live'):
        (root/d).mkdir()
    for name in (*u.FILES,'telemetry.py','package-lock.json','package.json','fleet.py','performance.html'):
        if name=='schedule.py':continue
        text=u.git(repo,'show',u.LEGACY+':runtime/'+name.removeprefix('data/'))
        (root/name).write_text(text.replace('192.0.2.','10.1.2.').replace('020000000017','02AA00000001'))
    (root/'data/controller-ip').write_text('10.1.2.2')
    (root/'data/fleet.json').write_text('[]')
    (root/'live/token').write_text('fixture')
    protected=u.fingerprint(root)
    target=u.git(repo,'rev-parse','HEAD').strip()
    changes=u.plan(root,repo,target)
    assert '02AA00000001' in changes['ipad_live.py']
    assert '10.1.2.' in changes['data/flows.json']
    assert not (set(changes)&set(u.PROTECTED))
    try:u.merge('mine','original','theirs','fixture')
    except RuntimeError:pass
    else:raise AssertionError('missed conflict')
    orig={n:u.read(root/n) for n in changes}
    with patch.object(u,'active',side_effect=lambda n:n=='campi-nodered.service'),patch.object(u,'ctl'),patch.object(u.sp,'check_output',return_value=str(root)),patch.object(u.sp,'run'),patch.object(u,'verify',side_effect=RuntimeError('health failure')):
        try:u.transaction(root,changes,Path(tmp))
        except RuntimeError as e:assert str(e)=='health failure'
        else:raise AssertionError('expected rollback')
    assert {n:u.read(root/n) for n in changes}==orig and protected==u.fingerprint(root)
    for n,s in changes.items():u.write(root/n,s)
    assert not u.plan(root,repo,target)
    print('PASS legacy merge, conflict rejection, rollback, protected data, repeat preview')
