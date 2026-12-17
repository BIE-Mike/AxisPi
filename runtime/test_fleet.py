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
q=dict(p,ticket=inv.token,setup='yes',admin='root',adminpw='other')
for role in ('missing','existing','unknown','elevated'):
 with patch.object(inv,'matches',return_value=True),patch.object(inv,'viewer_status',side_effect=[role,'existing']),patch.object(inv,'add_viewer') as create,patch.object(inv,'verify_and_save',return_value='No frame') as verify:
  result=inv.adopt(q)
  assert verify.called==(role in ('missing','existing'))
  assert create.called==(role=='missing')
  if create.called:
   create.assert_called_once_with(r['ip'],('root','other'),'dummy')
   assert 'Viewer created' in result
with patch.object(inv,'matches',side_effect=[True,False]),patch.object(inv,'viewer_status',return_value='missing'),patch.object(inv,'add_viewer') as create:
 assert 'identity changed' in inv.adopt(q)
 create.assert_not_called()
print('PASS optional Viewer creation, role protection, retry and identity change')
from urllib.error import HTTPError
with patch.object(inv,'matches',return_value=True),patch.object(inv.u,'build_opener') as op,patch.object(inv,'add_viewer') as create:
 for error,msg in [(HTTPError('',401,'',{},None),'401'),(HTTPError('',403,'',{},None),'403'),(TimeoutError(),'timed out'),(ValueError(),'process')]:
  op.return_value.open.side_effect=error
  assert msg in inv.adopt(q)
 op.return_value.open.side_effect=None
 op.return_value.open.return_value.__enter__.return_value.read.return_value=b'html'
 assert 'unrecognized' in inv.adopt(q)
 create.assert_not_called()
print('PASS admin diagnostics and no writes on failure')
with tempfile.TemporaryDirectory() as td:
 path=Path(td)/r['mac']
 auto=dict(q,setup='auto',password=q['adminpw'])
 with patch.object(inv,'key',return_value=path),patch.object(inv,'matches',return_value=True),patch.object(inv,'viewer_status',side_effect=['existing','missing','existing','existing']),patch.object(inv,'add_viewer') as create,patch.object(inv,'verify_and_save',side_effect=['No frame','Adopted test']) as verify:
  assert 'already has' in inv.adopt(auto)
  create.assert_not_called()
  assert 'Retry automatic' in inv.adopt(auto)
  pw=create.call_args.args[2]
  assert pw!=auto['adminpw'] and len(pw)==32
  pending=path.with_suffix('.pending')
  assert pending.stat().st_mode & 0o777==0o600
  assert inv.adopt(auto).startswith('Adopted')
  assert verify.call_args.args[1]==pw and not pending.exists()
  create.assert_called_once()
print('PASS automatic setup, private storage, existing account protection and retry')
url='http://'+r['ip']+'/axis-cgi/param.cgi?action=list'
mgr=inv.viewer_manager(r['ip'],url,('axispi','fixture'))
for endpoint in (url,inv.mjpeg_url(r['ip'])):
 assert mgr.find_user_password('camera',endpoint)==('axispi','fixture')
assert mgr.find_user_password('camera','http://'+r['ip']+'/axis-cgi/pwdgrp.cgi')==(None,None)
print('PASS viewer authentication scope for settings and MJPEG')
