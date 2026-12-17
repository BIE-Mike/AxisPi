import concurrent.futures as cf,json,os,re,subprocess as sp,time,pathlib
home=pathlib.Path.home()
cmd="""grep '^MAC=' /etc/conf.d/mac
cat /proc/uptime
cat /proc/sys/kernel/random/boot_id 2>/dev/null
temperature_status.sh
cat /proc/net/route
iwconfig eth1 2>/dev/null | grep -e 'Access Point:' -e 'Signal level'
cat /proc/net/wireless
echo links=$(grep -c CTRL-EVENT-CONNECTED /var/log/messages)
"""
def probe(n):
 try:
  r=sp.run([str(home/'.local/bin/axis-ssh'),str(n),cmd],capture_output=True,text=True,timeout=18,stdin=sp.DEVNULL)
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
# Explicit SSH allowlist, independent of automatic camera discovery.
import sys
slots=list(dict.fromkeys(int(x) for x in sys.argv[1:]))
if not slots or not all(1<=x<=254 for x in slots):
 sys.exit('Pass the approved camera address suffixes, e.g. collect.py 42 43')
with cf.ThreadPoolExecutor(3) as pool:
 data=dict(zip(['192.0.2.'+str(n) for n in slots],pool.map(probe,slots)))
sp.run(['/usr/bin/ssh','-T','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8','campi-controller','cd campi-runtime && python3 -B telemetry.py'],input=json.dumps(data),text=True,timeout=25,check=True)

