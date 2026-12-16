import urllib.request as u,urllib.error,json,pathlib,sys
class NoRedirect(u.HTTPRedirectHandler):
 def redirect_request(self,*args):return None
def query(ip,path,file):
 url='http://'+ip+'/axis-cgi/'+path
 try:
  login=json.loads(file.read_text())
  if login[0]!='axispi':return 'No viewer',b''
  mgr=u.HTTPPasswordMgrWithDefaultRealm()
  mgr.add_password(None,url,*login)
  op=u.build_opener(u.ProxyHandler({}),NoRedirect(),u.HTTPDigestAuthHandler(mgr))
  with op.open(url,timeout=3) as r:return r.status,r.read(100000)
 except urllib.error.HTTPError as e:return e.code,b''
 except Exception as e:return type(e).__name__,b''
def verify(r,file):
 ip=r['ip']
 if r['vapix'] not in (401,200):
  r['auth']='Unreachable';return
 if not file.is_file():
  r['auth']='Needs setup';return
 code,b=query(ip,'param.cgi?action=list&group=Brand,Properties.Firmware',file)
 r['authCode']=code
 fields=dict(line.split('=',1) for line in b.decode(errors='replace').splitlines() if '=' in line)
 model=fields.get('root.Brand.ProdNbr')
 fw=fields.get('root.Properties.Firmware.Version')
 if code==200 and model and fields.get('root.Brand.Brand','').strip().upper()=='AXIS':
  r.update(auth='Authenticated' if r['vapix']==401 else 'Data verified',model=model,firmware=fw or 'unreported')
 else:r['auth']='Access denied' if code in (401,403) else 'Unverified'
