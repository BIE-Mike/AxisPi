import time,sys,guard
started=time.monotonic()
manual=int(sys.argv[1]) if len(sys.argv)==2 else None
from fleet import fleet,key,matches,prefix,db as inventory_path
import schedule
import socket, concurrent.futures,time,json
devices={x['ip']:x for x in fleet()}
def new_cameras():
 from fleet import scan
 import re
 found=scan()
 registered={r['mac'] for r in fleet()}
 return [{'mac':m,'ip':r['ip']} for m,r in sorted(found.items())
         if m not in registered and r.get('ok') and re.fullmatch('[A-F0-9]{12}',m)
         and r.get('name','').upper().startswith('AXIS ')]
if manual is None:
 discovery_pool=concurrent.futures.ThreadPoolExecutor(1)
 discovery=discovery_pool.submit(new_cameras)
if manual is not None:
 target=prefix+str(manual)
 devices={target:devices[target]}
cursor=inventory_path.parent/'sweep.json'
work,state_cache=schedule.batch(devices,cursor)
def check(record):
 ip=record['ip'];name=record['camera']
 def probe(port,request,protocol):
  try:
   with socket.create_connection((ip,port),timeout=3) as s:
    s.sendall((request+'\r\nCSeq: 1\r\nHost: '+ip+'\r\nConnection: close\r\n\r\n').encode())
    status=s.makefile('rb').readline(512).decode(errors='replace').split()
    if len(status)>1 and status[0].startswith(protocol) and status[1].isdigit():return int(status[1])
    return 'unexpected reply'
  except TimeoutError:return 'timeout'
  except OSError as e:return e.strerror or 'connection failed'
 return dict(viewerCapability=record.get('viewerCapability'),flip=record["flip"],added=record.get("added",False),camera=name,ip=ip,vapix=probe(80,'GET /axis-cgi/param.cgi?action=list&group=Brand HTTP/1.0','HTTP/'),rtsp=probe(554,'DESCRIBE rtsp://'+ip+'/axis-media/media.amp RTSP/1.0','RTSP/'))
with concurrent.futures.ThreadPoolExecutor(4) as pool:
 rows=list(pool.map(check,work.values()))
import os,subprocess,pathlib
from viewer import root
db=root.parent/'data'/'history.json'
def stamp():return time.strftime('%b %d %H:%M:%S')
history=json.loads(db.read_text()) if db.exists() else {'devices':{},'events':[]}
from fleet_auth import verify as authenticate
def verify(r):
 dev=devices[r['ip']]
 if not matches(dev):
  r['auth']='Identity mismatch' if isinstance(r['vapix'],int) else 'Unreachable'
  r['blocked']=True
  return
 authenticate(r,key(dev))
def ident(r):
 dev=devices[r['ip']]
 return dev['mac'] if dev.get('added') else r['ip']

with concurrent.futures.ThreadPoolExecutor(6) as pool:
 list(pool.map(verify,rows))
def video(r):
 ip=r['ip']
 if r.get('blocked') or not key(devices[ip]).exists():return 'Needs setup'
 if r['rtsp'] not in (200,401):return 'Unreachable'
 try:
  b=subprocess.check_output(['/usr/bin/python3',str(root.parent/'fleet_frame.py'),ip,str(key(devices[ip]))],timeout=9,stderr=subprocess.DEVNULL).decode().strip()
  if not b.startswith('/9j/'):r['fault']=b[:60]
  if b=='DENIED':r['loginDenied']=True
  if b.startswith('/9j/'):
   r['image']=b
   return 'Frame verified'
 except subprocess.TimeoutExpired:r['fault']='9s deadline'
 except (subprocess.SubprocessError,OSError):r['fault']='local process error'
 return 'No frame'
def assess(r):
 h=history['devices'].get(ident(r),{})
 r['video']=video(r)
 if not manual and guard.allow_extra(h,r,int(time.time())) and time.monotonic()-started<39:
  r['retried']=True
  r['video']=video(r)
with concurrent.futures.ThreadPoolExecutor(2) as pool:
 list(pool.map(assess,rows))
if manual:
 print(json.dumps(dict(ip=rows[0]['ip'],video=rows[0]['video'],auth=rows[0]['auth'])))
 sys.exit()
before=len(history.get('watchlog',[]))
changed=False
for r in rows:
  h=history['devices'].setdefault(ident(r),{})
  def note(msg):
   global changed
   changed=True
   history.setdefault('watchlog',[]).insert(0,[stamp(),r['camera'],msg])
  now=int(time.time())
  if r.get('fault') and (not h.get('miss') or h.get('miss') in (1,2) or h.get('fault')!=r['fault']):
   h['fault']=r['fault']
   note('RTSP '+str(r['rtsp'])+' · VAPIX '+str(r.get('authCode','—'))+' · '+r['fault'])
  if r.get('retried'):
   h['extra']=now
   note('Extra RTSP reconnect · '+r['video'])
  guard.update(h,r,now,note)
  if h.get('miss')==2:changed=True
  v=r['video']
  good=sum(r[k] in (401,200) for k in ('rtsp','vapix'))
  state=['No response','Partial','Responding'][good]
  if v in ('Frame verified','No frame'):state=v if good==2 else state+' / '+v
  if good:h['last']=stamp()
  if 'image' in r:h['frame']=stamp()
  if h.get('state')!=state:
   h.update(state=state,since=stamp())
   history['events'].insert(0,[h['since'],r['camera'],state])
  r.update(h)
history['events']=history['events'][:60]
history['watchlog']=history.get('watchlog',[])[:80]
if len(devices)>schedule.SIZE or changed or not db.exists() or any(history['devices'][ident(r)]['state']!=old.get('devices',{}).get(ident(r),{}).get('state') for old in [json.loads(db.read_text())] for r in rows) or time.time()-db.stat().st_mtime>=900:
 tmp=db.with_suffix('.tmp')
 tmp.write_text(json.dumps(history))
 tmp.replace(db)
import recovery
try:recovery.process([r for r in rows if not r['added']])
except Exception:print('Recovery unavailable',file=sys.stderr)
if manual is None:
 if len(devices)>schedule.SIZE:rows=schedule.merge(devices,state_cache,rows,cursor)
 try:
  import os
  snap=db.parent/'ipad-health.json'
  temp=snap.with_suffix('.'+str(os.getpid())+'.tmp')
  temp.write_text(json.dumps({'checked':time.time(),'devices':{ident(r):{k:r.get(k) for k in ('state','watch')} for r in rows}}))
  temp.replace(snap)
 except Exception:
  print('Viewer status unavailable',file=sys.stderr)
try:
 import telemetry
 telemetry.attach(rows,devices)
except Exception:
 print('Supplemental diagnostics unavailable',file=sys.stderr)
try:
 candidates=discovery.result()
except Exception:
 candidates=[]
finally:
 discovery_pool.shutdown()
print(json.dumps(dict(discovered=candidates,checked=time.strftime('%Y-%m-%d %H:%M:%S %Z'),cameras=rows,watchlog=history['watchlog'][:15],events=history['events'][:12])))
