import inventory as inv
from unittest.mock import patch
import tempfile
from pathlib import Path
rows=inv.fleet(); orig=inv.db.read_bytes()
r=dict(mac='001122334455',ip='192.0.2.221',ok=True)
p=dict(name='Workshop',slot='new',ip=r['ip'],mac=r['mac'],confirmed='yes',ticket=inv.token,password='dummy')
a,new=inv.plan(rows,r,p)
assert len(a)==8
for test in [a]:
 try:inv.plan(test,r,p)
 except ValueError:pass
 else:raise AssertionError
b,new=inv.plan(rows,r,dict(p,slot=rows[1]['ip']))
assert len(b)==7 and new['flip'] and new['camera']=='Camera 2' and new['added']
with tempfile.TemporaryDirectory() as td:
 tmp=Path(td)
 inv.cache[r['mac']]=r
 with patch.object(inv,'db',tmp/'fleet.json'),patch.object(inv,'matches',return_value=True),patch.object(inv,'key',return_value=tmp/'viewers'/'fake'),patch.object(inv,'save') as save,patch.object(inv.u,'build_opener') as mock,patch.object(inv,'frame',return_value='jpeg'):
  mock.return_value.open.return_value.__enter__.return_value.read.return_value=b'root.Brand.Brand=AXIS\nroot.Brand.ProdNbr=test'
  assert inv.adopt(p).startswith('Adopted')
  a[-1]['viewerCapability']='MJPEG unconfirmed'
  save.assert_called_once_with(a)
assert orig==inv.db.read_bytes()
print('PASS add, replacement rotation, duplicates, mock verified adoption, original preserved')
