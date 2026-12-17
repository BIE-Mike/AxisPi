import tempfile, pathlib, json
from unittest.mock import patch
import first_run as w
r=dict(mac='001122334455',ip='192.0.2.42',ok=True,name='AXIS M1034-W')
found={r['mac']:r}
assert w.candidates(found,[])==[r]
assert not w.candidates(found,[r])
assert not w.candidates(found,[dict(r,mac='001122334466')])
assert not w.candidates({'x':dict(r,ok=False)},[])
with tempfile.TemporaryDirectory() as d:
    p=pathlib.Path(d)/'profile'
    with patch.object(w.wifi_adopt,'profile',p):
        w.save_profile('192.0.2.12','192.0.2.254','test wifi','example only')
        assert p.stat().st_mode & 0o077==0
        script=w.wifi_adopt.build(r)
        assert 'GATEWAY="192.0.2.254"' in script and 'IP="192.0.2.42"' in script
        assert 'net.eth0 >' in script and 'mv "$d/net" net.eth0' not in script
        for bad in ('bad','bad\ninput','quote\'here'):
            try:w.save_profile('192.0.2.12','192.0.2.254','test',bad)
            except ValueError:pass
            else:raise AssertionError
        assert json.loads(p.read_text())['ssid']=='test wifi'
args=(r,'Example','root','test only','60Hz',True,True)
with patch.object(w.fleet,'fleet',return_value=[]),patch.object(w.fleet,'matches',return_value=True),patch.object(w.inv,'adopt') as adopt:
    adopt.return_value='Setup unverified'
    assert w.onboard(*args,True)=='Setup unverified'
    assert adopt.call_count==1
    adopt.reset_mock()
    adopt.side_effect=['Administrator login and 60Hz verified.', 'Adopted Example']
    assert w.onboard(*args,True)=='Adopted Example'
    assert [call.args[0]['slot'] for call in adopt.call_args_list]==['initialize','new']
    assert adopt.call_args.args[0]['wifi_profile']=='yes'
    adopt.reset_mock()
    with patch.object(w.fleet,'matches',return_value=False):
        assert 'Identity changed' in w.onboard(*args,False)
        adopt.assert_not_called()
print('PASS first-run selection, network, profile permissions, initialization and identity checks')
from unittest.mock import MagicMock
import io,contextlib
with tempfile.TemporaryDirectory() as d:
    root=pathlib.Path(d)
    (root/'controller-ip').write_text('192.0.2.12')
    out=io.StringIO()
    with patch.object(w.fleet,'db',root/'fleet.json'),patch.object(w.fleet,'fleet',return_value=[]),patch.object(w.fleet,'scan',return_value=found),patch.object(w.fleet,'matches',return_value=True),patch.object(w.inv,'initial_state',return_value=False),patch.object(w.inv,'viewer_status',return_value='missing'),patch.object(w.inv,'adopt',return_value='Adopted Example') as adopt,patch.object(w.sys.stdin,'isatty',return_value=True),patch.object(w.getpass,'getpass',return_value='example only'),patch.object(w.wifi_adopt,'profile',root/'wifi.profile'),patch('builtins.input',side_effect=['','','y','y','192.0.2.254','Lab','1','Example','y','y']),contextlib.redirect_stdout(out):
        w.main()
        assert adopt.call_args.args[0]['wifi_profile']=='yes'
        assert 'example only' not in out.getvalue()
        assert 'Adopted Example' in out.getvalue()
print('PASS guided Terminal session with simulated discovery and private prompts')
