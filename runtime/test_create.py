from unittest.mock import patch
import provision as p
from urllib.parse import parse_qs
with patch.object(p.u,'build_opener') as op:
 r=op.return_value.open.return_value.__enter__.return_value
 r.read.return_value=b'Created account axispi.'
 p.add_viewer(('root','dummy'),'mock&password')
 call=op.return_value.open.call_args
 assert call.args[0]=='http://192.0.2.221/axis-cgi/pwdgrp.cgi'
 assert parse_qs(call.kwargs['data'].decode())==dict(action=['add'],user=['axispi'],pwd=['mock&password'],grp=['users'],sgrp=['viewer'])
 for extra,state in [('', 'missing'),(',axispi','existing')]:
  r.read.return_value=('admin="root"\noperator="root"\nviewer="root'+extra+'"').encode()
  assert p.viewer_status(('root','dummy'))==state
for fail in (True,False):
 s=open('test_provision.py').read().replace("return_value='existing'", "side_effect=['missing','missing','existing']").replace("vp='mock'", "vp='dummyviewer123'").replace("patch.object(p,'frame',return_value=True)", "patch.object(p,'frame',return_value=not fail)")
 if fail:s=s[:s.index(" assert 'adopted'")]+""" assert 'Viewer created' in p.workflow(q,inv.form)
 assert not writes and not save.called
"""
 with patch.object(p,'add_viewer') as create:
  exec(s,dict(fail=fail))
  create.assert_called_once_with(('root','fake'),'dummyviewer123')
print('PASS viewer POST, roles, creation, failed video prevents configuration')
