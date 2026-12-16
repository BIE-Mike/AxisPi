from pathlib import Path
import json, tempfile, subprocess, sys
from bootstrap import prepare, mac, network
from unittest.mock import patch

for fn,value in [(network,'1.1.1.1'),(network,'10.0.1.255'),(mac,'01:00:00:00:00:01'),(mac,'')]:
    try: fn(value)
    except ValueError: continue
    raise AssertionError(value)
with tempfile.TemporaryDirectory() as d:
    site=Path(d)/'site'
    prepare(site,'10.0.1.10','02:AA:00:00:00:09')
    assert json.loads(subprocess.check_output([sys.executable,'fleet_check.py'],cwd=site))['cameras']==[]
    try: prepare(site,'10.0.1.10')
    except FileExistsError: pass
    else: raise AssertionError('existing deployment overwritten')
    sys.path.insert(0,str(site))
    import inventory as inv, ipad_live as live
    assert live.MAC=='02AA00000009' and not live.rows()
    with patch.object(inv,'matches',return_value=True),patch.object(inv,'frame',return_value=True),patch.object(inv.u,'build_opener') as op:
        op.return_value.open.return_value.__enter__.return_value.read.return_value=b'root.Brand.Brand=AXIS\nroot.Brand.ProdNbr=test'
        for i in range(32):
            m=f'02AA000001{i:02X}'
            ip='10.0.1.'+str(42+i)
            inv.cache[m]=dict(ip=ip,mac=m,ok=True)
            result=inv.adopt(dict(ip=ip,mac=m,ticket=inv.token,slot='new',name='Example '+str(i),confirmed='yes',password='fixture'))
            assert result.startswith('Adopted'),result
        assert len(live.rows())==32 and live.rows()[0]['ip']=='10.0.1.42'
    print('PASS empty install, overwrite refusal, custom LAN, pairing MAC, enrollment and capacity')
    import schedule
    assert live.selection('28,29,30,31',32)==[28,29,30,31]
    assert live.selection('31',32)==[31]
    for bad in ('32','-1','1,1','0,1,2,3,4,5,6,7',''):
        assert not live.selection(bad,32)
    devices={r['ip']:r for r in live.rows()}
    cursor=site/'data/sweep.json'
    seen=[]
    for step in range(5):
        work,state=schedule.batch(devices,cursor)
        seen.extend(work)
        result=schedule.merge(devices,state,[dict(r,image='preview') for r in work.values()],cursor)
        assert len(result)==32 and sum('image' in r for r in result)<=7
        assert 'preview' not in cursor.read_text()
    assert seen==list(devices)
    assert list(schedule.batch(devices,cursor)[0])==seen[:7]
    print('PASS 32-camera sweep, page selection, cache and wraparound')

    import fleet_auth as auth
    for brand,model in [('AXIS','M1034-W'),('AXIS','Example-PTZ'),('Other','Unknown')]:
        row=dict(ip='10.0.1.42',vapix=401)
        payload=f'root.Brand.Brand={brand}\nroot.Brand.ProdNbr={model}'.encode()
        with patch.object(auth,'query',return_value=(200,payload)):
            auth.verify(row,site/'data/fleet.json')
        assert row.get('model')==(model if brand=='AXIS' else None)
    with patch.object(inv.u,'build_opener') as op:
        op.return_value.open.return_value.__enter__.return_value.headers.get_content_type.return_value='multipart/x-mixed-replace'
        assert inv.viewer_capability(op.return_value,'10.0.1.42')=='MJPEG endpoint available'
    print('PASS model handling, optional firmware, brand and MJPEG checks')
    import runpy,io,contextlib
    with patch('socket.create_connection',side_effect=TimeoutError),patch('fleet.matches',return_value=False),patch.object(sys,'argv',['fleet_check.py']):
        for i in range(5):
            output=io.StringIO()
            with contextlib.redirect_stdout(output):
                runpy.run_path(str(site/'fleet_check.py'),run_name='__main__')
            report=json.loads(output.getvalue())
            assert len(report['cameras'])==32
        assert all(r.get('sampled') and r['state']=='No response' for r in report['cameras'])
        assert len(live.health(live.rows())['cameras'])==32
    print('PASS five complete monitor invocations with 32 offline fixtures')
