import urllib.request as u,urllib.parse as up,urllib.error as err
from vapix_test import NoRedirect
from fleet import *
from html import escape as e
from viewer import frame
import secrets,hashlib
target='192.0.2.221';final='192.0.2.206';serial='020000000016'
net={'Network.HostName':'cam-slot-7','Network.IPAddress':final,'Network.SubnetMask':'255.255.255.0','Network.DefaultRouter':'192.0.2.1','Network.BootProto':'none'}
fields='Image.I0.Appearance.Resolution Image.I0.Appearance.Compression Image.I0.Stream.FPS Image.I0.MPEG.PCount Image.I0.MPEG.BitRate Image.I0.MPEG.MaxBitrate Image.I0.MPEG.BitRateMode Image.I0.MPEG.VideoKeyFrameInterval Image.I0.Audio.Enabled Audio.A0.Enabled ImageSource.I0.Sensor.Brightness ImageSource.I0.Sensor.Contrast ImageSource.I0.Sensor.Sharpness ImageSource.I0.Sensor.ColorLevel ImageSource.I0.Sensor.ExposureValue Time.POSIXTimeZone Time.DST Time.SyncSource Time.NTP.Server Time.NTP.Server2 Network.DNSServer1 Network.DNSServer2 Network.Resolver.NameServer1 Network.Resolver.NameServer2 Network.Resolver.ObtainFromDHCP Network.HostNameFromDHCP'.split()
groups='Brand,Properties.Firmware,Network,Time,Image.I0,ImageSource.I0.Sensor,Audio.A0,StreamProfile'
class Stop(Exception):pass
def require(ok,msg):
 if not ok:raise Stop(msg)
def contact(ip,login,changes=None):
 if changes is not None:require(ip==target,'Writes allowed only to the replacement.')
 url='http://'+ip+'/axis-cgi/param.cgi'
 if changes is None:url+='?action=list&group='+groups
 mgr=u.HTTPPasswordMgrWithDefaultRealm();mgr.add_password(None,url,*login)
 op=u.build_opener(u.ProxyHandler({}),NoRedirect(),u.HTTPDigestAuthHandler(mgr))
 data=None if changes is None else up.urlencode(dict(action='update',**changes)).encode()
 with op.open(url,data=data,timeout=5) as r:raw=r.read(500000).decode(errors='replace')
 if changes is not None:
  require(raw.strip()=='OK','Camera did not confirm the update. Check the current settings before retrying.')
  return
 return {k[5:]:v for k,v in (x.split('=',1) for x in raw.splitlines() if x.startswith('root.') and '=' in x)}
def identity(r):
 try:
  with socket.create_connection((r['ip'],80),timeout=2):pass
 except OSError:return False
 return matches(r)
def vacant():
 require(not neighbor(final),'The .206 address has a neighbor entry. Check for a conflict.')
 subprocess.run(['ping','-c','2','-W','2',final],stdout=subprocess.DEVNULL,timeout=6)
 time.sleep(1)
 state=subprocess.check_output(['ip','neigh','show',final],text=True)
 require('FAILED' in state and 'lladdr' not in state,'Could not confirm .206 is unused. No IP change.')
def plan(a,b):
 require(a.get('Brand.ProdNbr')==b.get('Brand.ProdNbr')=='M1034-W','Both devices must be M1034-W cameras.')
 require(all(k in b for k in net),'Administrator access or required network fields missing on replacement.')
 require('Network.HostName' in a,'Source administrator access required.')
 allowed=[k for k in fields if k in a and k in b]
 for k in a:
  if re.fullmatch(r'StreamProfile\.S\d+\.Parameters',k) and k in b and a.get(k[:-10]+'Name')==b.get(k[:-10]+'Name') and not re.search('password|://',a[k],re.I):allowed.append(k)
 return {k:a[k] for k in allowed if a[k]!=b[k]}
def choose(rows):
 opts=''.join('<option value="'+a['ip']+'" '+('selected' if a['ip'].endswith('.204') else '')+'>'+e(a['camera'])+' · '+a['ip']+'</option>' for a in rows if a['mac'] and a['ip'] not in [target,final])
 return '''<article><h2>Clone and replace · Camera 7</h2><p>020000000016 · .221 → .206 · cam-slot-7</p><p>Use a wired connection. Keep the retired camera offline and exclude .206 from DHCP. This copies supported shared settings only. Wi-Fi, ONVIF, accounts, certificates and events stay separate. Preview needs both administrator logins. Apply can create a missing axispi viewer on the replacement. Choose a separate viewer password. Root stays unchanged.</p><p>Administrator credentials are used for this request only. Camera-side HTTP Digest does not encrypt settings.</p>'''+opts
def inputs():
 return '''<label>Source administrator <input name="su" autocomplete="section-source username" value="root" required></label><label>Source admin password (existing) <input type="password" name="sp" required autocomplete="section-source current-password"></label><label>Replacement administrator <input name="du" autocomplete="section-replacement username" value="root" required></label><label>Replacement admin password (existing .221) <input type="password" name="dp" required autocomplete="section-replacement current-password"></label><label>Replacement axispi password <input type="password" name="vp" required autocomplete="new-password"></label>'''
import hmac
pending={}
def admin_tags(p,key):
 return tuple(hmac.digest(key,json.dumps([p[u],p[w]]).encode(),'sha256') for u,w in [('su','sp'),('du','dp')])

def start(rows,form):
 content=choose(rows)
 i=content.index('<option')
 return content[:i]+form('preview')+'<label>Source camera<select name="source">'+content[i:]+'</select></label>'+inputs().split('<label>Replacement axispi')[0]+'<button>Preview clone · no changes</button></form></article>'
def finish(rows,new,viewer,admin):
 require(identity(new),'Replacement not yet confirmed at .206. Rescan when it reconnects.')
 b=contact(final,admin)
 require(all(b.get(k)==v for k,v in net.items()),'Network readback mismatch. Inventory unchanged.')
 require(frame(final,viewer) and matches(new),'Video verification failed. Inventory unchanged.')
 path=key(new);path.parent.mkdir(mode=0o700,exist_ok=True)
 tmp=path.with_suffix('.new');tmp.write_text(json.dumps(viewer));tmp.replace(path)
 db.with_name('previous-'+str(time.time_ns())+'.json').write_text(json.dumps(rows))
 save([new if a['ip']==final else a for a in rows])
 return '<article>Camera 7 adopted at .206. Network settings and video verified.</article>'
def workflow(p,form):
 phase='Read-only checks. No changes sent.'
 try:
  rows=fleet()
  old=next(a for a in rows if a['ip']==final and a['camera']=='Camera 7' and not a['mac'])
  require(not any(a['mac']==serial or a['ip']==target for a in rows),'Replacement already assigned.')
  new=dict(old,mac=serial,added=True)
  src=next(a for a in rows if a['ip']==p['source'] and a['mac'])
  dest=dict(new,ip=target)
  require(identity(dest) and identity(src),'Source or replacement identity unavailable. Scan again.')
  admin=(p['du'],p['dp'])
  if p['op']=='apply':
   expiry,sig,key_bytes,tags=pending.pop(p.get('preview',''),(0,None,None,None))
   require(time.monotonic()<expiry and p.get('confirmed')=='yes','Preview expired or already used. Start again.')
   for label,old_tag,new_tag in zip(('Source','Replacement .221'),tags,admin_tags(p,key_bytes)):
    require(hmac.compare_digest(old_tag,new_tag),label+' administrator fields differ from the successful preview. Check autofill and preview again.')
  def read_admin(ip,login,label):
   try:return contact(ip,login)
   except err.HTTPError as exc:
    if exc.code==401:
     raise Stop(label+' ('+ip+') rejected administrator authentication (HTTP 401). Check the existing administrator username and password for this camera.')
    raise
  a=read_admin(src['ip'],(p['su'],p['sp']),'Source '+src['camera'])
  b=read_admin(target,admin,'Replacement Camera 7')
  changes=plan(a,b)
  vacant()
  relevant={k:b[k] for k in [*changes,*net]}
  role=viewer_status(admin)
  require(role in ('existing','missing'),'Cannot confirm viewer-only access. Check the replacement Users page. No account changed.')
  create=role=='missing'
  notice='Apply will create axispi as Viewer on .221. Use a unique viewer password different from both administrator passwords. The camera enforces its own length limits. HTTP sends this password unencrypted. Use a trusted wired network.' if create else 'Existing axispi viewer found. Enter its current password. It will be preserved.'
  signature=hashlib.sha256(json.dumps([rows,src,relevant,changes,net,role],sort_keys=True).encode()).hexdigest()
  if p['op']=='preview':
   code=secrets.token_urlsafe();pending.clear();key_bytes=secrets.token_bytes(32);pending[code]=(time.monotonic()+600,signature,key_bytes,admin_tags(p,key_bytes))
   diff=''.join('<p>'+e(k)+' · '+e(b[k])+' → <strong>'+e(v)+'</strong></p>' for k,v in {**changes,**net}.items())
   missing=', '.join(k for k in fields if k not in a or k not in b)
   return '<article><h2>'+e(src['camera'])+' → Camera 7</h2><p>'+e(notice)+'</p><p>No changes sent. Preview valid for 10 minutes. Enter credentials again to apply.</p>'+diff+'<details><summary>Unavailable parameters</summary>'+e(missing)+'</details><p>Only listed changes apply. No new stream profiles, Wi-Fi settings or ONVIF settings are created.</p>'+form('apply')+'<input type="hidden" name="source" value="'+src['ip']+'"><input type="hidden" name="preview" value="'+code+'">'+inputs().replace('Replacement axispi password','New axispi viewer password' if create else 'Current axispi password')+'<label><input type="checkbox" required name="confirmed" value="yes"> Apply to 020000000016 only. I verified the wired connection and .206 DHCP exclusion.</label><button>Apply settings and replace Camera 7</button></form></article>'
  require(p['op']=='apply' and sig==signature and time.monotonic()<expiry and p.get('confirmed')=='yes','Expired or changed preview. Start again.')
  viewer=['axispi',p['vp']]
  if create:
   require(bool(p['vp']) and p['vp'] not in (p['dp'],p['sp']),'Enter a viewer password different from both administrator passwords. No changes sent.')
   require(identity(dest),'Replacement identity changed.')
   phase='Viewer creation attempted. Preview again to check the account. IP unchanged.'
   add_viewer(admin,p['vp'])
   require(viewer_status(admin)=='existing','Viewer creation could not be verified.')
   phase='Viewer created. IP unchanged. Use the same viewer password on retry.'
  require(frame(target,viewer) and matches(dest),'Unable to verify viewer.')
  backup=db.with_name('preclone-'+str(time.time_ns())+'.json')
  backup.write_text(json.dumps(dict(mac=serial,original=relevant,desired={**changes,**net})))
  if changes:
   phase='Non-network settings may have changed. IP transfer has not started.'
   contact(target,admin,changes)
   check=contact(target,admin)
   require(all(check.get(k)==v for k,v in changes.items()),'Readback mismatch.')
  vacant()
  require(identity(dest),'Replacement identity changed.')
  phase='IP transfer attempted. Rescan .221 and .206 before retrying. Inventory unchanged.'
  try:contact(target,admin,net)
  except (OSError,TimeoutError):pass
  for i in range(6):
   time.sleep(2)
   if identity(new):return finish(rows,new,viewer,admin)
  raise Stop('Waiting for the replacement to reconnect.')
 except Stop as exc:reason=str(exc)
 except err.HTTPError as exc:reason='Camera HTTP '+str(exc.code)
 except Exception as exc:reason='Check camera access and credentials ('+type(exc).__name__+').'
 return '<article>'+e(phase)+' '+e(reason)+'</article><a href="/cameras/discover">Back to discovery</a>'


def viewer_status(login):
 import re
 url='http://'+target+'/axis-cgi/pwdgrp.cgi?action=get'
 try:
  mgr=u.HTTPPasswordMgrWithDefaultRealm()
  mgr.add_password(None,url,*login)
  op=u.build_opener(u.ProxyHandler({}),NoRedirect(),u.HTTPDigestAuthHandler(mgr))
  with op.open(url,timeout=4) as r:
   raw=r.read(65536).decode(errors='replace')
  roles={k:set(re.split(r'[,\s]+',v.strip('" '))) for k,v in re.findall(r'(?m)^(admin|operator|viewer|digusers|ptz)=(.*)$',raw.replace('\r',''))}
  if not all('root' in roles.get(k,()) for k in ('admin','operator','viewer')):return 'unknown'
  if any('axispi' in roles.get(k,()) for k in ('admin','operator','ptz')):return 'elevated'
  if 'axispi' in roles['viewer']:return 'existing'
  if 'axispi' in roles.get('digusers',()):return 'unknown'
  return 'missing'
 except Exception:return 'unknown'

def add_viewer(login,password):
 url='http://'+target+'/axis-cgi/pwdgrp.cgi'
 mgr=u.HTTPPasswordMgrWithDefaultRealm()
 mgr.add_password(None,url,*login)
 op=u.build_opener(u.ProxyHandler({}),NoRedirect(),u.HTTPDigestAuthHandler(mgr))
 data=up.urlencode(dict(action='add',user='axispi',pwd=password,grp='users',sgrp='viewer')).encode()
 with op.open(url,data=data,timeout=5) as r:
  require(b'Created account axispi' in r.read(4096),'Camera did not confirm viewer creation.')
