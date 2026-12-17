import os,time,pathlib,subprocess,urllib.request as u,re
def decide(now,started,last,stamp):
 if now-started<210 or (last and now-last<900):return False
 return stamp is None or now-stamp>180
if __name__=='__main__':
 svc='campi-nodered.service'
 def ctl(*args):return subprocess.check_output(['/usr/bin/systemctl',*args,svc],text=True).strip()
 if ctl('show','-p','ActiveState','--value')!='active':quit()
 t=time.monotonic()
 start=int(ctl('show','-p','ActiveEnterTimestampMonotonic','--value'))/1000000
 mark=pathlib.Path('/run/campi-monitor-guard/restarted')
 last=float(mark.read_text()) if mark.exists() else 0
 stamp=None
 try:
  with u.build_opener(u.ProxyHandler({})).open('http://127.0.0.1:1880/cameras',timeout=6) as r:
   match=re.search(rb'(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)',r.read(8192))
   if match:stamp=t-(time.time()-time.mktime(time.strptime(match[1].decode(),'%Y-%m-%d %H:%M:%S')))
 except Exception:pass
 if decide(t,start,last,stamp):
  print('Dashboard stale. Restarting monitoring service.',flush=True)
  mark.write_text(str(t))
  ctl('try-restart')
 else:print('Dashboard age (seconds):',int(t-stamp) if stamp else 'waiting')
