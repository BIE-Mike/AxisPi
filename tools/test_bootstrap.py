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
        for i in range(8):
            m='02AA0000001'+str(i)
            ip='10.0.1.'+str(42+i)
            inv.cache[m]=dict(ip=ip,mac=m,ok=True)
            result=inv.adopt(dict(ip=ip,mac=m,ticket=inv.token,slot='new',name='Example '+str(i),confirmed='yes',password='fixture'))
            assert result.startswith('Adopted' if i<7 else 'Seven'),result
        assert len(live.rows())==7 and live.rows()[0]['ip']=='10.0.1.42'
    print('PASS empty install, overwrite refusal, custom LAN, pairing MAC, enrollment and capacity')
