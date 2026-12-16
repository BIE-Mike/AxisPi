import provision as p,inventory as inv,tempfile
from unittest.mock import patch
from pathlib import Path
rows=p.fleet()
a=dict(p.net);a.update({'Brand.ProdNbr':'M1034-W','Image.I0.Stream.FPS':'10','Network.IPAddress':'192.0.2.204'})
b=dict(a);b.update({'Network.IPAddress':p.target,'Image.I0.Stream.FPS':'30'})
writes=[]
def fake(ip,login,changes=None):
 if changes is None:return a if ip==a['Network.IPAddress'] else b
 assert ip==p.target
 writes.append(changes);b.update(changes)
with tempfile.TemporaryDirectory() as td,patch.object(p,'viewer_status',return_value='existing'),patch.object(p,'contact',fake),patch.object(p,'db',Path(td)/'test'),patch.object(p,'fleet',return_value=rows),patch.object(p,'identity',return_value=True),patch.object(p,'matches',return_value=True),patch.object(p,'frame',return_value=True),patch.object(p,'key',return_value=Path(td)/'creds'),patch.object(p,'save') as save,patch.object(p,'vacant'),patch.object(p.time,'sleep'):
 q=dict(op='preview',su='root',du='root',sp='fake',dp='fake',source=a['Network.IPAddress'])
 assert 'Preview valid' in p.workflow(q,inv.form) and not writes
 q.update(op='apply',preview=next(iter(p.pending)),vp='mock',confirmed='yes')
 assert 'adopted' in p.workflow(q,inv.form)
 assert writes==[{'Image.I0.Stream.FPS':'10'},p.net]
 assert save.call_args.args[0][-1]['mac']==p.serial
 print('PASS preview, write order, verified adoption, no source writes')
