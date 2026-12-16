import urllib.request as u,urllib.error,json,pathlib,sys
class NoRedirect(u.HTTPRedirectHandler):
 def redirect_request(self,*args):return None
def query(ip,path):
 url='http://'+ip+'/axis-cgi/'+path
 try:
  login=json.loads((pathlib.Path(__file__).resolve().parent/'private'/ip).read_text())
  if login[0]!='axispi':return 'No viewer',b''
  mgr=u.HTTPPasswordMgrWithDefaultRealm()
  mgr.add_password(None,url,*login)
  op=u.build_opener(u.ProxyHandler({}),NoRedirect(),u.HTTPDigestAuthHandler(mgr))
  with op.open(url,timeout=3) as r:return r.status,r.read(100000)
 except urllib.error.HTTPError as e:return e.code,b''
 except Exception as e:return type(e).__name__,b''
if __name__=='__main__':
 for p in ['param.cgi?action=list&group=Brand','param.cgi?action=list&group=Properties.Firmware','date.cgi?action=get','param.cgi?action=list&group=StreamProfile','param.cgi?action=list&group=Network.WLAN','jpg/image.cgi?resolution=320x200']:
  code,b=query('192.0.2.200',p)
  print(p,code,len(b),b[:85] if 'Brand' in p or 'Firmware' in p or 'date.cgi' in p else [a.split(b'=')[0][:45] for a in b.splitlines()[:2]] if 'param' in p else b[:2])
def verify(r):
 ip=r['ip']
 if r['vapix'] not in (401,200):
  r['auth']='Unreachable';return
 if not (pathlib.Path(__file__).resolve().parent/'private'/ip).is_file():
  r['auth']='Needs setup';return
 code,b=query(ip,'param.cgi?action=list&group=Brand,Properties.Firmware')
 r['authCode']=code
 fields=dict(line.split('=',1) for line in b.decode(errors='replace').splitlines() if '=' in line)
 model=fields.get('root.Brand.ProdNbr')
 fw=fields.get('root.Properties.Firmware.Version')
 if code==200 and model and fw:
  r.update(auth='Authenticated' if r['vapix']==401 else 'Data verified',model=model,firmware=fw)
 else:r['auth']='Access denied' if code in (401,403) else 'Unverified'
