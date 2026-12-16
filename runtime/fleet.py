import os,pathlib,json,subprocess,socket,time,re,concurrent.futures as cf
base=pathlib.Path(__file__).resolve().parent
db=base/'data'/'fleet.json'
prefix='192.0.2.'
def fleet():return json.loads(db.read_text())
def save(rows):
 tmp=db.with_suffix('.tmp')
 tmp.write_text(json.dumps(rows,indent=1));tmp.replace(db)
def key(r):return base/('private/'+r['ip'] if not r.get('added') else 'data/viewers/'+r['mac'])
def local(ip):return ip.startswith(prefix) and ip.split('.')[-1].isdigit() and 0<int(ip.split('.')[-1])<255
def neighbor(ip):
 if not local(ip):return ''
 s=subprocess.check_output(['ip','neigh','show',ip],text=True)
 m=re.search(r'lladdr ([0-9a-f:]{17})',s)
 return m[1].replace(':','').upper() if m else ''
def matches(r):return bool(r['mac']) and neighbor(r['ip'])==r['mac']
def resolve(host):
 if not re.fullmatch(r'[a-zA-Z0-9_-]{1,63}\.local',host):return ''
 q=b''.join(bytes([len(x)])+x.encode() for x in host.split('.'))
 with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
  s.settimeout(1.6)
  s.sendto(bytes.fromhex('424200000001000000000000')+q+bytes.fromhex('0000010001'),('224.0.0.251',5353))
  try:
   b,a=s.recvfrom(3500)
   if a[1]==5353 and local(a[0]) and socket.inet_aton(a[0]) in b:return a[0]
  except OSError:pass
 return ''
def browse(service):
 try:out=subprocess.run(['avahi-browse','-rtp',service+'._tcp'],capture_output=True,timeout=6,text=True).stdout
 except subprocess.TimeoutExpired as e:out=(e.stdout or b'').decode(errors='ignore')
 result=[]
 for line in out.splitlines():
  p=line.split(';')
  if len(p)<9 or p[0]!='=' or p[2]!='IPv4':continue
  name=p[3].replace(chr(92)+'032',' ')
  m=re.search(r'(?i)(?:macaddress=|\b)([a-f0-9]{12})\b',line)
  if m:result.append((m[1].upper(),name,p[6],p[7]))
 return result
def scan():
 found={}
 with cf.ThreadPoolExecutor(8) as pool:
  for group in pool.map(browse,['_axis-video','_vapix-http','_vapix-https']):
   for mac,name,host,ip in group:
    if mac not in found or local(ip):found[mac]=dict(mac=mac,name=name,host=host,ip=ip)
  def enrich(r):
   if not local(r['ip']):r['ip']=resolve(r['host']) or r['ip']
   ip=r['ip'];r['ok']=False
   if local(ip):
    try:
     with socket.create_connection((ip,80),timeout=2):pass
     r['ok']=matches(r)
    except OSError:pass
  list(pool.map(enrich,found.values()))
 return found
if __name__=='__main__':
 if not db.exists():
  names=['Camera 1','Camera 2','Camera 3','Camera 4','Camera 5','Camera 6','Camera 7']
  macs='020000000010 020000000011 020000000012 020000000013 020000000014 020000000015'.split()+['']
  save([dict(ip=prefix+str(i),camera=n,mac=macs[i-200],flip=i in (201,203)) for i,n in enumerate(names,200)])
 print(scan())
