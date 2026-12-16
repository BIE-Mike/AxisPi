import sys,ssl,threading,time,struct,secrets,json,socket,ipaddress,urllib.request as u,os
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from http.cookies import SimpleCookie
from fleet import fleet,key,matches,neighbor
from vapix_test import NoRedirect
D=Path(__file__).resolve().parent/'live'
MAC='020000000017'
LAN=ipaddress.ip_network('192.0.2.0/24')
def allowed(ip):
 return ipaddress.ip_address(ip) in LAN and neighbor(ip)==MAC
def rows():
 return fleet()

def selection(mode,count):
 if mode=='all':return list(range(min(count,7)))
 parts=mode.split(',')
 if not 1<=len(parts)<=7 or any(not i.isascii() or not i.isdigit() or len(i)>3 for i in parts):return []
 ids=[int(i) for i in parts]
 return ids if len(set(ids))==len(ids) and max(ids)<count else []
def pump(r,large,stop,latest,i):
 garage=r['ip']=='192.0.2.201' and r['mac']=='020000000011'
 fallback=False
 delay=1 if garage else 4
 while not stop.is_set():
  try:
   if not matches(r):raise ValueError()
   login=json.loads(key(r).read_text())
   if login[0]!='axispi':raise ValueError()
   q='1280x720&fps=12&compression=40' if large else '640x360&fps=4&compression=50'
   if garage:q='1280x720&fps=6&compression=55' if large else '640x360&fps=3&compression=65'
   url='http://'+r['ip']+'/axis-cgi/mjpg/video.cgi?'+('fps=3&compression=55' if fallback else 'resolution='+q)
   m=u.HTTPPasswordMgrWithDefaultRealm()
   m.add_password(None,url,*login)
   op=u.build_opener(u.ProxyHandler({}),NoRedirect(),u.HTTPDigestAuthHandler(m))
   with op.open(url,timeout=5) as f:
    while not stop.is_set():
     size=0
     for _ in range(20):
      line=f.readline(1024)
      if not line:raise EOFError()
      if line.lower().startswith(b'content-length:'):size=int(line.split(b':')[1])
      if size and not line.strip():break
     if not 0<size<1500000:raise ValueError()
     jpg=f.read(size)
     if not jpg.startswith(b'\xff\xd8') or not jpg.endswith(b'\xff\xd9'):raise ValueError()
     latest[i]=jpg
     if garage:delay=1
  except Exception as exc:
   if getattr(exc,'code',None) in (400,422):fallback=True
   if garage and not stop.is_set():
    print('Camera 2 video retry',type(exc).__name__,delay,flush=True)
   stop.wait(delay)
   delay=min(4,delay*2)
lock=threading.Lock()
current=None
def health(cams):
 snapshot=json.loads((D.parent/'data/ipad-health.json').read_text())
 stamp=snapshot['checked']
 devices=snapshot['devices']
 result=[]
 for r in cams:
  rec=devices.get(r['mac'] if r.get('added') else r['ip'],{})
  state=rec.get('state','Unknown')
  watch=rec.get('watch','Waiting')
  ok=state=='Frame verified' and watch=='Healthy'
  result.append([r['camera'],ok,'Healthy' if ok else (state if state!='Frame verified' else watch)])
 return dict(checked=time.strftime('%H:%M:%S',time.localtime(stamp)),stale=abs(time.time()-stamp)>180,cameras=result)

class H(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def reply(self,body=b'',typ='text/plain',status=200,cookie=None):
  self.send_response(status)
  self.send_header('Content-Type',typ)
  self.send_header('Cache-Control','no-store')
  self.send_header('X-Content-Type-Options','nosniff')
  self.send_header('Referrer-Policy','no-referrer')
  self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' blob:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
  if cookie:self.send_header('Set-Cookie','__Host-view='+cookie+'; Secure; HttpOnly; SameSite=Strict; Path=/; Max-Age=31536000')
  if body is not None:self.send_header('Content-Length',str(len(body)))
  self.end_headers()
  if body:self.wfile.write(body)
 def do_GET(self):
  global current
  ip=self.client_address[0]
  if not allowed(ip):return self.reply(b'Only the paired iPad can open this viewer.',status=403)
  if self.path=='/':return self.reply((D/'index.html').read_bytes(),'text/html; charset=utf-8')
  c=SimpleCookie(self.headers.get('Cookie',''))
  if '__Host-view' not in c or not secrets.compare_digest(c['__Host-view'].value,(D/'token').read_text().strip()):return self.reply(status=401)
  cams=rows()
  if self.path=='/health':
   try:return self.reply(json.dumps(health(cams)).encode(),'application/json')
   except (OSError,ValueError,KeyError):return self.reply(status=503)
  if self.path=='/list':return self.reply(json.dumps([[r['camera'],r.get('flip',False)] for r in cams]).encode(),'application/json')
  if not self.path.startswith('/live/'):return self.reply(status=404)
  mode=self.path.split('/')[-1]
  ids=selection(mode,len(cams))
  if not ids:return self.reply(status=404)
  stop=threading.Event()
  with lock:
   if current:current.set()
   current=stop
  self.reply(None,'application/octet-stream')
  latest={}
  for i,r in enumerate(cams):
   if i in ids:threading.Thread(target=pump,args=(r,mode.isdigit(),stop,latest,i),daemon=True).start()
  tick=time.monotonic()
  try:
   while not stop.wait(.025):
    if time.monotonic()-tick>2:
     if not allowed(ip):break
     self.wfile.write(bytes([255,0,0,0,0]))
     tick=time.monotonic()
    for i in list(latest):
     jpg=latest.pop(i)
     self.wfile.write(struct.pack('!BI',i,len(jpg))+jpg)
  finally:stop.set()
 def do_POST(self):
  if self.path!='/pair' or not allowed(self.client_address[0]) or self.headers.get('Origin')!='https://'+self.headers.get('Host','') or self.headers.get('Content-Length')!='8':return self.reply(status=403)
  pin=self.rfile.read(8)
  with lock:
   p=D/'pin'
   if not p.exists() or not secrets.compare_digest(pin,p.read_bytes().strip()):return self.reply(status=403)
   p.unlink()
   self.reply(b'ok',cookie=(D/'token').read_text().strip())
class Server(ThreadingHTTPServer):
 def process_request_thread(self,s,a):
  s.settimeout(8)
  try:
   with ctx.wrap_socket(s,server_side=True) as tls:self.finish_request(tls,a)
  except (OSError,ValueError):pass
  finally:s.close()
if __name__=='__main__':
 ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
 ctx.load_cert_chain(D/'server.crt',D/'server.key')
 Server(('0.0.0.0',8443),H).serve_forever()

