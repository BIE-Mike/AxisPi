from pathlib import Path
import os,sys,json,time,fcntl,subprocess,urllib.request as u,urllib.error,getpass,re
from vapix_test import NoRedirect,query
base=Path(__file__).resolve().parent
vault=base/'private'/'recovery'
db=base/'data'/'recovery.json'
macs='02:00:00:00:00:10 02:00:00:00:00:11 02:00:00:00:00:12 02:00:00:00:00:13 02:00:00:00:00:14 02:00:00:00:00:15'.split()
known={'192.0.2.'+str(i):m for i,m in enumerate(macs,200)}
def lock():
 f=open(db.with_suffix('.lock'),'a')
 fcntl.flock(f,fcntl.LOCK_EX)
 return f
def load():return json.loads(db.read_text()) if db.exists() else {}
def save(d):
 t=db.with_suffix('.new')
 with open(t,'w') as f:
  json.dump(d,f);f.flush();os.fsync(f.fileno())
 t.replace(db)
def identity(ip):
 if ip not in known:return False
 code,b=query(ip,'param.cgi?action=list&group=Brand.ProdNbr')
 mac=subprocess.check_output(['ip','neigh','show',ip],text=True)
 return code==200 and b'ProdNbr=M1034-W' in b and known[ip] in mac.lower().split()
def request(ip,pw,path):
 url='http://'+ip+'/axis-cgi/'+path
 mgr=u.HTTPPasswordMgrWithDefaultRealm()
 mgr.add_password(None,url,'axisrecovery',pw)
 op=u.build_opener(u.ProxyHandler({}),NoRedirect(),u.HTTPDigestAuthHandler(mgr))
 with op.open(url,timeout=4) as res:return res.read(32000)
def valid(ip,pw):
 data=request(ip,pw,'pwdgrp.cgi?action=get').decode(errors='ignore')
 return any('axisrecovery' in a.split(',') for a in re.findall(r'(?m)^admin="([^"]*)"',data))
def enroll():
 vault.mkdir(mode=0o700,exist_ok=True)
 print('Verify an existing axisrecovery administrator account. No camera settings change.')
 choice=input('Camera 200-205, or all if the same login was provisioned: ').strip()
 ips=list(known) if choice=='all' else ['192.0.2.'+choice]
 if any(ip not in known for ip in ips):return
 pw=getpass.getpass('Dedicated axisrecovery password (hidden): ')
 if not pw:return
 for ip in ips:
  try:
   if not identity(ip):print(ip,'Identity not verified; skipped');continue
   if not valid(ip,pw):print(ip,'Administrator role unconfirmed; stopped');break
   tmp=vault/(ip+'.tmp');tmp.write_text(pw);tmp.replace(vault/ip)
   print(ip,'Verified. Enable automatic recovery on dashboard when ready.')
  except Exception as e:print(ip,'Verification failed:',type(e).__name__);break
def limit(h,now):
 times=h.get('attempts',[])
 if times and now-times[-1]<1800:return '30 min cooldown'
 if sum(now-x<86400 for x in times)>=2:return 'Daily limit reached'
 return ''
def log(h,now,msg):
 h['events']=([[now,msg]]+h.get('events',[]))[:12]
def send(ip,h,d,now):
 reason=limit(h,now)
 if reason:return reason
 if any(now-t<300 for x in d.values() for t in x.get('attempts',[])):return 'Fleet cooldown'
 if not (vault/ip).is_file():return 'Setup required'
 try:
  if not identity(ip):return 'Identity or management unavailable'
  pw=(vault/ip).read_text()
  if not valid(ip,pw):return 'Administrator role unverified'
 except Exception:return 'Management verification failed'
 h['attempts']=(h.get('attempts',[])+[now])[-2:]
 h['pending']=now
 log(h,now,'Restart requested');save(d)
 try:
  data=request(ip,pw,'restart.cgi')
  return 'Restart request accepted' if b'error' not in data.lower() else 'Camera reported an error'
 except Exception:return 'Restart outcome unknown'
def candidate(r):
 return (r.get('authCode')==200 and r.get('model')=='M1034-W' and
 r.get('video')=='No frame' and not r.get('loginDenied') and r.get('rtsp') in (200,401))
def process(rows,now=None):
 now=now or int(time.time())
 with lock():
  d=load();old=json.dumps(d)
  healthy=sum(bool(r.get('image')) for r in rows)
  for r in rows:
   ip=r['ip'];h=d.setdefault(ip,{})
   ready=ip in known and (vault/ip).is_file()
   if h.get('pending') and now-h['pending']>=300:
    log(h,now,'Five-minute check: '+('video verified' if r.get('image') else 'video unavailable'))
    del h['pending']
   if ready and r.get("image"):h["baseline"]=True
   if ready and h.get('baseline') and h.get('auto') and candidate(r) and healthy>=5 and sum(candidate(x) for x in rows)==1:
    if now-h.get('seen',0)>105 or now<h.get('seen',0):h['since']=now
    h['seen']=now
    if now-h['since']>=300 and not limit(h,now) and now-h.get('try',0)>=300:
     h['try']=now
     result=send(ip,h,d,now)
     log(h,now,result)
   else:
    h.pop('since',None);h.pop('seen',None)
   r['recovery']=dict(ready=ready,auto=bool(ready and h.get('auto')),limit=limit(h,now),attempts=sum(now-x<86400 for x in h.get('attempts',[])),last=time.strftime('%b %d %H:%M',time.localtime(h['attempts'][-1])) if h.get('attempts') else 'None',events=[time.strftime('%b %d %H:%M',time.localtime(t))+' '+m for t,m in h.get('events',[])[:4]])
  if json.dumps(d)!=old:save(d)
def control(op,num):
 ip='192.0.2.'+num
 if ip not in known or op not in ('enable','disable','reboot'):return 'Unknown camera or action'
 with lock():
  d=load();h=d.setdefault(ip,{});now=int(time.time())
  if op!='disable' and not (vault/ip).is_file():return 'Setup required'
  if op=='reboot':msg=send(ip,h,d,now)
  else:
   h['auto']=op=='enable';h.pop('seen',None);msg='Automatic recovery '+op+'d'
  log(h,now,msg);save(d);return ip+' · '+msg
if __name__=='__main__':
 os.umask(0o077)
 if sys.argv[1:]==['setup']:enroll()
 elif len(sys.argv)==3:print(control(*sys.argv[1:]))
