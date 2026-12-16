import recovery as a,tempfile,pathlib
from unittest.mock import Mock
with tempfile.TemporaryDirectory() as td:
 a.db=pathlib.Path(td)/'state.json';a.vault=pathlib.Path(td)
 a.identity=Mock(return_value=True);a.valid=Mock(return_value=True);a.request=Mock(return_value=b'ok')
 ip=list(a.known)[0]
 assert 'Setup' in a.control('enable','200')
 (a.vault/ip).write_text('test')
 a.control('enable','200')
 rows=[dict(ip=x,image=True) for x in a.known]
 a.process(rows,100000)
 r=rows[0];r.pop('image');r.update(authCode=200,model='M1034-W',video='No frame',rtsp=401)
 for t in range(100060,100360,60):a.process(rows,t)
 assert not a.request.called
 a.process(rows,100360);assert a.request.call_count==1
 assert a.request.call_args.args[-1]=='restart.cgi'
 for t in range(100420,102160,60):a.process(rows,t)
 assert a.request.call_count==1
 a.process(rows,102160);assert a.request.call_count==2
 assert a.limit(a.load()[ip],105000)=='Daily limit reached'
 for fault in [dict(loginDenied=True),dict(authCode=401),dict(video='Unreachable')]:
  assert not a.candidate(dict(r,**fault))
 rows[1].pop('image')
 for t in range(200000,201000,60):a.process(rows,t)
 assert a.request.call_count==2
 print('PASS: setup gate, five minutes, cooldown, rolling cap, login failure, offline, fleet failure')
