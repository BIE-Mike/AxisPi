import telemetry as t
from unittest.mock import patch
p=dict(boot='a',up=800,pcb=47,flash=44,ap='ap1',interface='eth1',links=2,signal=-50,retry=5,beacons=1,at=1000)
def test(**kw):return list(t.changes(p,dict(p,**kw)))
assert test(up=900)==[]
assert 'confirmed' in test(boot='b',up=40)[0]
assert 'possible' in test(boot=None,up=1)[0]
assert len(test(ap='ap2',links=3))==2
assert 'high' in test(pcb=70)[0]
assert not test(pcb=69)
for age in (30,450):
 rows=[dict(ip='x')]
 with patch.object(t,'read',return_value={'k':dict(samples=[dict(p,pcb=71)])}),patch.object(t.time,'time',return_value=1000+age):
  t.attach(rows,{'x':dict(mac='k')})
  assert bool(rows[0].get('thermal'))==(age==30)
  assert ('Stale' in rows[0]['diag'][0])==(age==450)
print('Diagnostic checks passed')
