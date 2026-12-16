import inventory as i
from unittest.mock import patch
r=dict(mac='001122334455',ip='192.0.2.222',ok=True,name='AXIS M1034-W - Test')
p=dict(ip=r['ip'],first='example',again='example',hz='60Hz')
with patch.object(i,'matches',return_value=True),patch.object(i.u,'build_opener') as op:
 read=op.return_value.open.return_value.__enter__.return_value.read
 read.return_value=b'configured'
 assert 'No changes' in i.initialize(r,[],p)
 assert 'No changes' in i.initialize(r,[r],p)
 assert 'No changes' in i.initialize(r,[],dict(p,again='bad'))
 assert op.return_value.open.call_count==1
 for hz in ('50Hz','60Hz'):
  read.side_effect=[b'url=/pwdroot/pwdRoot.shtml',b'action=update&user=root&pwd= name="submitForm" action="/pwdroot/pwdRoot.shtml" method="post"',b'',b'root.ImageSource.I0.CaptureFrequency=60Hz\nroot.System.CaptureFrequencySet=no',b'OK',('root.ImageSource.I0.CaptureFrequency='+hz+'\nroot.System.CaptureFrequencySet=yes').encode()]
  assert hz+' verified' in i.initialize(r,[],dict(p,hz=hz))
  assert b'pwd=example' in op.return_value.open.call_args_list[-4].kwargs['data']
  assert hz.encode() in op.return_value.open.call_args_list[-2].kwargs['data']
print('PASS first setup, configured and registered refusal, password confirmation and frequency readback')
