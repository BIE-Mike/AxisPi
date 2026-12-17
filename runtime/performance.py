import sqlite3,time,subprocess,re,json,concurrent.futures,pathlib,os,ipaddress
from fleet import fleet
from telemetry import read
P=pathlib.Path
now=int(time.time())
cams=fleet()
def ping(c):
 ip=ipaddress.ip_address(c['ip'])
 if ip not in ipaddress.ip_network('192.0.2.0/24'):return
 try:
  p=subprocess.run(['/usr/bin/ping','-n','-q','-c','5','-i','0.3','-W','1',str(ip)],capture_output=True,text=True,timeout=6,env=dict(LC_ALL='C'))
  m=re.search(r'5 packets transmitted, (\d+) received',p.stdout)
  if m and p.returncode in (0,1):return 5-int(m[1])
 except (OSError,subprocess.TimeoutExpired):pass
db=sqlite3.connect('performance.sqlite')
db.execute('create table if not exists samples(mac text,t integer,lost integer,primary key(mac,t))')
with concurrent.futures.ThreadPoolExecutor(7) as pool:
 # Bound ping work even if many cameras are down.
 groups=max(1,(len(cams)+13)//14)
 start=((now//60)%groups)*14
 targets=cams[start:start+14]
 for c,l in zip(targets,pool.map(ping,targets)):
  db.execute('insert or replace into samples values(?,?,?)',(c['mac'],now,l))
db.execute('delete from samples where t<?',(now-86400,))
db.commit()
data=[]
for c in cams:
 mac=c['mac']
 h=read().get(mac,{})
 points=[]
 for s in h.get('samples',[]):
  if s['at']<now-86400:continue
  wifi=s['interface']=='eth1'
  points.append([s['at'],s['pcb'],s['flash'],s['signal'] if wifi else None,s['up'],s['links'] if wifi else None,s['ap'] if wifi else None,s['interface'],s['boot']!=None and s['boot']!=h['samples'][-1]['boot']])
 data.append(dict(name=c['camera'],ip=c['ip'],points=points,error=h.get('error',''),events=[e for e in h.get('events',[]) if e[0]>=now-86400],loss=list(db.execute('select t,lost from samples where mac=? order by t',(mac,)))))
template=P('performance.html')
if template.exists():
 dest=P('/run/campi-performance/index.html')
 tmp=dest.with_suffix('.tmp')
 tmp.write_text(template.read_text().replace('DATA_HERE',json.dumps([now,data],separators=(',',':')).replace('<','\\u003c')))
 tmp.replace(dest)

