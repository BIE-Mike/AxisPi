import json,sys,time,pathlib,os
from fleet import fleet
path=pathlib.Path(__file__).resolve().parent/'data'/'telemetry.json'
def read():
 return json.loads(path.read_text()) if path.exists() else {}
def changes(p,x):
 if p.get('boot') and x.get('boot') and p['boot']!=x['boot']:yield 'Reboot confirmed · boot ID changed'
 elif x['up']+10<p.get('up',0):yield 'Uptime reset · possible reboot'
 if p.get('ap') and x.get('ap') and p['ap']!=x['ap']:yield 'AP changed · '+p['ap']+' → '+x['ap']
 if x.get('interface')=='eth1' and x['up']>=p.get('up',0) and (x.get('links') or 0)>(p.get('links') or 0) and p.get('links') is not None:yield 'Wi-Fi connection logged'
 for k in ('flash','pcb'):
  if x.get(k) is None:continue
  if x[k]>=70 and (p.get(k) or 0)<70:yield k.upper()+' high · '+str(x[k])+' °C'
  if x[k]<70 and (p.get(k) or 0)>=70:yield k.upper()+' below 70 °C'
def ingest(data,partial=False):
 now=int(time.time());d=read()
 for row in fleet():
  if partial and row['ip'] not in data:continue
  mac=row['mac'];x=data.get(row['ip'])
  h=d.setdefault(mac,dict(samples=[],events=[]))
  err='SSH sample unavailable' if not x else 'Identity mismatch' if x['mac']!=mac else ''
  if err!=h.get('error',''):h['events'].insert(0,[now,err or 'SSH readings restored'])
  h['error']=err
  if not err:
   for event in changes(h['samples'][-1] if h['samples'] else {},x):h['events'].insert(0,[now,event])
   h['samples']=(h['samples']+[x])[-480:]
  h['events']=h['events'][:60]
 tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(d,separators=(',',':')));tmp.replace(path)
def attach(rows,devices):
 d=read();now=time.time()
 for r in rows:
  h=d.get(devices[r['ip']]['mac'],{})
  lines=r['diag']=[]
  if not h.get('samples'):lines.append(h.get('error') or 'Awaiting SSH readings');continue
  x=h['samples'][-1];age=int(now-x['at'])
  stale=age>420 or age< -30 or bool(h.get('error'))
  lines.append(('Stale · ' if stale else '')+'Sample '+time.strftime('%H:%M:%S',time.localtime(x['at'])))
  if h.get('error'):lines.append(h['error'])
  if not stale and max(x.get('pcb') or 0,x.get('flash') or 0)>=70:r['thermal']=True
  lines.append('Uptime %dh %02dm'%(x['up']//3600,x['up']//60%60))
  lines.append('PCB %s · Flash %s °C'%(x['pcb'] if x['pcb']!=None else '—',x['flash'] if x['flash']!=None else '—'))
  if x['interface']=='eth1':
   lines.extend(['Wi-Fi · %s dBm'%(x['signal'] if x['signal']!=None else '—'),'AP '+(x['ap'] or 'unknown'),'Excess retries %s · Missed beacons %s'%(x['retry'],x['beacons'])])
  else:lines.append('Ethernet' if x['interface']=='eth0' else 'Interface unknown')
  for t,msg in h.get('events',[])[:4]:lines.append(time.strftime('%b %d %H:%M ',time.localtime(t))+msg)
if __name__=='__main__':
 os.umask(0o077);ingest(json.load(sys.stdin))

