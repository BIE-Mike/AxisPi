import concurrent.futures as cf,json,os,re,subprocess as sp,time,pathlib
home=pathlib.Path.home()

import sys,ipaddress
sys.path.insert(0,str(home/'campi-runtime'))
import fleet,telemetry
base=home/'.ssh/campi-monitor'
def probe(n):
 try:
  ip=str(ipaddress.IPv4Address(n))
  mac=next(row['mac'] for row in rows if row['ip']==ip)
  if not re.fullmatch('[A-F0-9]{12}',mac):return None
  pin=fleet.db.parent/'ssh-enroll'/mac
  if not pin.is_file() or not fleet.local(ip):return None
  hosts=pin
  r=sp.run(['ssh','-F','/dev/null','-T','-i',str(base/'readings'),'-o','IdentitiesOnly=yes','-o','BatchMode=yes','-o','ConnectTimeout=7','-o','StrictHostKeyChecking=yes','-o','UserKnownHostsFile='+str(hosts),'-o','GlobalKnownHostsFile=/dev/null','root@'+ip,'readings'],capture_output=True,text=True,timeout=18,stdin=sp.DEVNULL)
  if r.returncode:return None
  s=r.stdout
  def field(pattern,fn=str):
   m=re.search(pattern,s,re.M)
   return fn(m[1]) if m else None
  mac=field('^MAC=([0-9A-Fa-f:]{17})').replace(':','').upper()
  up=field(r'^(\d+)\.\d+ ',int)
  if up is None:return None
  wifi=re.search(r'eth1:\s+\S+\s+(.+)',s)
  counts=wifi[1].split() if wifi else []
  return dict(mac=mac,up=up,boot=field('^([a-f0-9-]{36})$'),flash=field(r'Sensor S0: ([-.\d]+)',float),pcb=field(r'Sensor S1: ([-.\d]+)',float),interface=field(r'^(eth[01])\s+00000000\s+\S+\s+0003'),ap=field('Access Point: ([A-Fa-f0-9:]{17})'),signal=field(r'Signal level:(-?\d+)',int),retry=int(counts[6]) if len(counts)>=9 else None,beacons=int(counts[8]) if len(counts)>=9 else None,links=field(r'^links=(\d+)',int),at=int(time.time()))
 except Exception:return None

rows=fleet.fleet()
ips=[r['ip'] for r in rows if re.fullmatch('[A-F0-9]{12}',r['mac']) and (fleet.db.parent/'ssh-enroll'/r['mac']).is_file()]
if not ips:sys.exit(0)
with cf.ThreadPoolExecutor(3) as pool:
 data=dict(zip(ips,pool.map(probe,ips)))
for row in rows:
 if row['ip'] not in data:continue
 x=data[row['ip']]
 print(row['ip'], 'verified' if x and x['mac']==row['mac'] else 'unavailable')
if sys.argv[1:]==['--publish']:telemetry.ingest(data,partial=True)

