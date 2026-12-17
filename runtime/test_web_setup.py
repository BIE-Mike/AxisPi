import json,tempfile
from pathlib import Path
from unittest.mock import patch
import inventory as inv,web_setup as web
r=dict(ip='192.0.2.43',mac='02000000AA43',name='Test camera',ok=True)
with tempfile.TemporaryDirectory() as tmp,patch.object(web.fleet,'db',Path(tmp)/'fleet.json'),patch.object(web.fleet,'fleet',return_value=[]),patch.object(web.fleet,'matches',return_value=True),patch.object(inv,'initial_state',return_value=False),patch.object(web.fleet,'scan',return_value={r['mac']:r}):
 (Path(tmp)/'controller-ip').write_text('192.0.2.2')
 def post(**p):return json.loads(web.handle(inv,dict(ticket=inv.token,**p)))
 assert 'error' in json.loads(web.handle(inv,dict(ticket='wrong',op='find')))
 assert 'error' in post(op='find')
 web.fleet.scan.assert_not_called()
 link=dict(ifname='test0',addr_info=[dict(local='192.0.2.2',prefixlen=24)])
 with patch.object(web.subprocess,'check_output',side_effect=[json.dumps([link]),'[]',json.dumps([link]),'[{"gateway":"192.0.2.1"}]']):
  net=post(op='find',permission='yes',inspect='yes')
  assert net['mask']=='255.255.255.0' and net['gateway']==''
  web.fleet.scan.assert_not_called()
  assert post(op='find',permission='yes')['devices'][0]['mac']==r['mac']
 link['addr_info'][0]['prefixlen']=23
 with patch.object(web.subprocess,'check_output',return_value=json.dumps([link])):
  assert 'error' in post(op='find',permission='yes')
 with patch.object(web.first_run,'save_profile') as save:
  profile=dict(op='profile',confirmed='yes',gateway='198.51.100.1',ssid='Demo',passphrase='test-only')
  assert web.fleet.prefix+'0/24' in post(**profile)['error']
  marker=Path(tmp)/'lab-mode'
  marker.touch()
  profile['gateway']='192.0.2.1'
  assert 'physical cameras' in post(**profile)['error']
  assert 'physical cameras' in post(op='join',ssh='yes')['error']
  save.assert_not_called()
  marker.unlink()
 data=dict(op='join',ip=r['ip'],mac=r['mac'],name='Example',admin='root',adminpw='fixture-secret',hz='60Hz')
 assert 'error' in post(**data)
 with patch.object(inv,'adopt',return_value='Adopted Example') as adopt:
  reply=post(**data,confirmed='yes')
  assert reply['ok'] and 'fixture-secret' not in str(reply)
  assert adopt.call_args.args[0]['slot']=='new'
print('PASS browser setup discovery, ticket, confirmation and adoption handoff')
