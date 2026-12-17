try:
 import ssh_enroll, wifi_adopt
except ModuleNotFoundError as error:
 if error.name not in ('ssh_enroll','wifi_adopt'):raise
 ssh_enroll=wifi_adopt=None

def enroll_monitor(device,admin,result):
 if ssh_enroll is None:return result
 return ssh_enroll.schedule(device,admin,result)

import urllib.parse
import provision
from fleet import *
from http.server import BaseHTTPRequestHandler,HTTPServer
from html import escape as esc
import secrets,urllib.request as u,urllib.error
from vapix_test import NoRedirect
from viewer import frame
token=secrets.token_urlsafe()
cache={}
def page(body):
 return """<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><title>CamPi discovery</title><style>body{max-width:870px;margin:5vh auto;padding:16px;background:#10212b;color:#eef5fa;font:16px/1.5 system-ui}article{background:#1b3442;padding:18px;margin:12px 0;border-radius:12px}input,select,button{padding:10px;border-radius:5px;border:none;font:inherit;margin:6px;max-width:90%}button{background:#aee8ef;cursor:pointer}small,summary,a{color:#92dfdb}label{display:block;margin-top:10px}h2{font-size:19px;margin:0}</style><a href="/cameras">← Camera dashboard</a><h1>CamPi discovery</h1>"""+body
def form(action):
 return f'<form method="post" action="/cameras/discover" autocomplete="off"><input type="hidden" name="ticket" value="{token}"><input type="hidden" name="op" value="{action}">'
ROOT_PAGE='/pwdroot/pwdRoot.shtml'
FREQ='ImageSource.I0.CaptureFrequency'
FLAG='System.CaptureFrequencySet'

def initial_state(r):
 if not r.get('ok') or not local(r['ip']) or not r.get('name','').upper().startswith('AXIS M1034-W '):
  return False
 base='http://'+r['ip']
 try:
  op=u.build_opener(u.ProxyHandler({}),NoRedirect())
  with op.open(base+'/',timeout=2) as response:
   if b'url=/pwdroot/pwdRoot.shtml' not in response.read(8192):return False
  with op.open(base+ROOT_PAGE,timeout=2) as response:
   raw=response.read(100000)
  return b'action=update&user=root&pwd=' in raw and b'name="submitForm" action="/pwdroot/pwdRoot.shtml" method="post"' in raw and matches(r)
 except Exception:return False

def first_form(r):
 return form('adopt')+f"""<fieldset><legend>First-time setup · AXIS M1034-W</legend>
 <input type="hidden" name="mac" value="{esc(r['mac'])}"><input type="hidden" name="ip" value="{esc(r['ip'])}">
 <input type="hidden" name="slot" value="initialize">
 <p>Use only on an isolated wired network. This camera receives the new root password over unencrypted HTTP. For encrypted setup, use the camera’s own HTTPS wizard instead.</p>
 <label>New root password<input type="password" name="first" required maxlength="64" autocomplete="new-password"></label>
 <label>Confirm root password<input type="password" name="again" required maxlength="64" autocomplete="new-password"></label>
 <label>Power line frequency<select name="hz"><option value="60Hz">60 Hz</option><option value="50Hz">50 Hz</option></select></label>
 <label><input type="checkbox" name="confirmed" value="yes" required>I verified the serial and want to initialize this camera over HTTP.</label>
 <button>Set password and frequency</button></fieldset></form>"""

def frequency(r,password,hz):
 ip=r['ip']
 url='http://'+ip+'/axis-cgi/param.cgi'
 mgr=u.HTTPPasswordMgrWithDefaultRealm()
 mgr.add_password(None,url,'root',password)
 op=u.build_opener(u.ProxyHandler({}),NoRedirect(),u.HTTPDigestAuthHandler(mgr))
 def read():
  with op.open(url+'?action=list&group='+FREQ+','+FLAG,timeout=4) as res:
   return dict(line.split('=',1) for line in res.read(8192).decode().splitlines() if '=' in line)
 fields=read()
 if fields.get('root.'+FLAG)=='no' and fields.get('root.'+FREQ) in ('50Hz','60Hz','0',''):
  if not matches(r):return False
  data=urllib.parse.urlencode({'action':'update',FREQ:hz,FLAG:'yes'}).encode()
  with op.open(url,data=data,timeout=5) as res:
   if res.read(256).strip()!=b'OK':return False
  fields=read()
 return fields.get('root.'+FLAG)=='yes' and fields.get('root.'+FREQ)==hz and matches(r)

def initialize(r,rows,p):
 pw=p.get('first','')
 hz=p.get('hz')
 if not pw or pw!=p.get('again') or len(pw)>64 or hz not in ('50Hz','60Hz'):
  return 'Check password confirmation and frequency. No changes sent.'
 if r['ip']!=p.get('ip') or any(a['mac']==r['mac'] or a['ip']==r['ip'] for a in rows) or not initial_state(r):
  return 'Factory setup no longer verified. No changes sent. Scan again.'
 data=urllib.parse.urlencode(dict(submitdata='action=update&user=root&pwd=',pwd=pw,dummy='')).encode()
 try:
  op=u.build_opener(u.ProxyHandler({}),NoRedirect())
  with op.open('http://'+r['ip']+ROOT_PAGE,data=data,timeout=5) as res:res.read(1024)
 except u.HTTPError as e:
  if e.code not in (301,302,303):return 'Password submission unconfirmed. Check the camera directly before retrying.'
 except Exception:return 'Password submission unconfirmed. Check the camera directly before retrying.'
 try:
  if matches(r) and frequency(r,pw,hz):
   return 'Administrator login and '+hz+' verified. Scan again to add this camera and create its Viewer.'
 except Exception:pass
 return 'Password submitted. Setup not fully verified. Check login and frequency on the camera before adopting.'

def ssh_enabled_by_default():
 return (db.parent/'enable-ssh-on-adoption').is_file()

def ssh_banner(ip):
 try:
  with socket.create_connection((ip,22),timeout=1) as conn:
   return conn.recv(128).startswith(b'SSH-')
 except OSError:return False

def legacy_ssh(record,admin):
 import re
 from html.parser import HTMLParser
 class Editor(HTMLParser):
  def __init__(self):
   super().__init__()
   self.active=False
   self.contents=[]
  def handle_starttag(self,tag,attrs):
   if tag=='textarea' and dict(attrs).get('name')=='content':
    self.active=True
    self.contents.append('')
  def handle_data(self,text):
   if self.active:self.contents[-1]+=text
  def handle_endtag(self,tag):
   if tag=='textarea':self.active=False
 host='http://'+record['ip']
 info=host+'/axis-cgi/param.cgi?action=list&group=Brand,Properties.Firmware'
 path='/etc/conf.d/ssh'
 editor=host+'/admin-bin/editcgi.cgi?file='+path
 restart=host+'/axis-cgi/restart.cgi'
 mgr=u.HTTPPasswordMgrWithDefaultRealm()
 for url in (info,editor,restart):mgr.add_password(None,url,*admin)
 op=u.build_opener(u.ProxyHandler({}),NoRedirect(),u.HTTPDigestAuthHandler(mgr))
 def read(url):
  with op.open(url,timeout=4) as response:return response.read(65536).decode()
 fields=dict(line.split('=',1) for line in read(info).splitlines() if '=' in line)
 if fields.get('root.Brand.Brand','').upper()!='AXIS' or not re.match(r'^5\.51(?:\.|$)',fields.get('root.Properties.Firmware.Version','')):
  return 'SSH setting unavailable on this firmware.'
 def config():
  parser=Editor()
  parser.feed(read(editor))
  return parser.contents[0].replace('\r\n','\n') if len(parser.contents)==1 else ''
 old=config()
 if not re.fullmatch(r'\n*SSHD_ENABLED="(yes|no)"\nSSHD_OPTIONS=""\n*',old):
  return 'Unrecognized SSH configuration. No file changed.'
 if 'SSHD_ENABLED="yes"' in old:return 'SSH already configured. Check port 22 or restart the camera.'
 new=old.replace('SSHD_ENABLED="no"','SSHD_ENABLED="yes"')
 if not matches(record):return 'SSH skipped. Camera identity changed.'
 data=urllib.parse.urlencode(dict(save_file=path,mode='0100644',convert_crlf_to_lf='on',content=new.replace('\n','\r\n'))).encode()
 with op.open(editor,data=data,timeout=5) as response:response.read(4096)
 if config()!=new or not matches(record):return 'SSH save unverified. Restart skipped.'
 try:
  read(restart)
 except urllib.error.HTTPError as e:
  if e.code not in (301,302,303):raise
 except OSError:return 'SSH saved. Restart unconfirmed. Check again after startup.'
 return 'SSH saved. Camera restart requested. Check SSH after startup.'

def enable_camera_ssh(record,admin):
 ip=record['ip']
 try:
  if not local(ip) or not matches(record):return 'SSH skipped. Camera identity changed.'
  if ssh_banner(ip):return 'SSH already responding on port 22.'
  url='http://'+ip+'/axis-cgi/param.cgi'
  mgr=u.HTTPPasswordMgrWithDefaultRealm()
  mgr.add_password(None,url,*admin)
  op=u.build_opener(u.ProxyHandler({}),NoRedirect(),u.HTTPDigestAuthHandler(mgr))
  def state():
   with op.open(url+'?action=list&group=Network.SSH.Enabled',timeout=4) as response:
    for line in response.read(4096).decode().splitlines():
     k,_,v=line.partition('=')
     if k=='root.Network.SSH.Enabled':return v.strip('" ').lower()
  try:current=state()
  except urllib.error.HTTPError as e:
   if e.code not in (400,404):raise
   current=None
  if current not in ('yes','no'):return legacy_ssh(record,admin)
  if current=='no':
   if not matches(record):return 'SSH skipped. Camera identity changed.'
   with op.open(url,data=b'action=update&Network.SSH.Enabled=yes',timeout=5) as response:
    if response.read(256).strip()!=b'OK':return 'Camera did not confirm SSH activation.'
   if state()!='yes':return 'SSH setting could not be verified.'
  for delay in (0,0.5,1,2):
   time.sleep(delay)
   if not matches(record):return 'SSH unverified. Camera identity changed.'
   if ssh_banner(ip):return 'SSH enabled and responding on port 22.'
  return 'SSH enabled but port 22 has not responded yet.'
 except urllib.error.HTTPError as e:return 'SSH setup HTTP error '+str(e.code)+'. Check administrator access.'
 except Exception:return 'SSH setup unverified. Check the camera and retry from discovery.'

def wifi_option():
 if not wifi_adopt or not wifi_adopt.profile.exists():return ''
 return '<label><input type="checkbox" name="wifi_profile" value="yes">Apply saved Wi-Fi via SSH on wired M1034-W. Confirm this address is reserved for wireless use.</label>'

def ssh_form(r):
 return '<details><summary>Enable SSH</summary>'+form('adopt')+f"""
 <input type="hidden" name="slot" value="ssh">
 <input type="hidden" name="ip" value="{esc(r['ip'])}">
 <input type="hidden" name="mac" value="{esc(r['mac'])}">
 <label>Administrator<input name="admin" value="root" required></label>
 <label>Current administrator password<input name="adminpw" type="password" required autocomplete="off"></label>
 <label><input type="checkbox" name="confirmed" value="yes" required>I verified the serial and want to enable remote shell access. Firmware 5.51 will restart this camera and briefly interrupt video.</label>
 {wifi_option()}<button>Enable SSH and enroll monitoring</button></form></details>"""

def listing(found,rows):
 body=f'<p>{len(found)} unique devices advertised · {len(rows)} registered slots</p><p>Check the serial number on the camera before adopting. Setup can create a missing axispi Viewer. Existing users stay unchanged. Camera IP addresses and NICE settings stay unchanged.</p>'
 for m,r in sorted(found.items(),key=lambda x:x[0] in [a['mac'] for a in rows]):
  known=next((a for a in rows if a['mac']==m),None)
  ip=r['ip']
  body+=f'<article><h2>{esc(r["name"])}</h2><small>{esc(ip)} · {esc(m)}</small>'
  if not known and not any(a['ip']==ip for a in rows) and initial_state(r):
   body+=first_form(r)+'</article>'
   continue
  if m==provision.serial and ip==provision.target and r['ok'] and not known and any(x['ip']==provision.final and not x['mac'] for x in rows):
   body+='<details open id="slot-7"><summary>Clone and replace Camera 7 · preview first</summary>'+provision.start(rows,form)+'</details>'
  if known and known['ip']==ip:
   body+='<p>Registered · '+esc(known['camera'])+'</p>'
   if r['ok']:body+='<p>'+esc(ssh_enroll.status(r) if ssh_enroll else '')+'</p>'+ssh_form(r)
  elif not r['ok']:body+='<p>Address or identity unverified. Check LAN connectivity and HTTP availability.</p>'
  else:
   body+='<details><summary>'+('Update address' if known else 'Adopt at current IP' if m==provision.serial else 'Unassigned · Review adoption')+'</summary>'+form('adopt')+f'<input type="hidden" name="mac" value="{m}"><input type="hidden" name="ip" value="{ip}"><label>Assignment<select name="slot" required><option value="">Choose an action</option>'
   if not known and not any(a['ip']==ip for a in rows):body+='<option value="new">Add new camera</option>'
   for a in rows:
    if known and known!=a:continue
    if any(b!=a and b['ip']==ip for b in rows):continue
    body+=f'<option value="{a["ip"]}">'+('Update ' if known else 'Replace ')+esc(a['camera'])+' · '+a['ip']+'</option>'
   body+='''</select></label><label>Name for new camera only<input name="name" maxlength="40"></label><p>Replacement keeps the slot name and rotation. Old credentials and reboot permissions are not transferred. History stays with the prior device.</p><fieldset><legend>Camera login</legend>
<label><input type="radio" name="setup" value="auto" checked>Automatic setup</label>
<p>Enter only the camera administrator password. CamPi creates a missing axispi Viewer and saves a unique password locally. Existing accounts stay unchanged. Use an isolated wired network because the new Viewer password travels over HTTP.</p>
<label>Administrator<input name="admin" value="root" autocomplete="off"></label>
<label>Current administrator password<input name="adminpw" type="password" autocomplete="off"></label>
<label><input type="checkbox" name="enable_ssh" value="yes"'''+(' checked' if ssh_enabled_by_default() else '')+'''>Enable SSH and monitoring after automatic setup. Firmware 5.51 will restart this camera and briefly interrupt video.</label>
'''+wifi_option()+'''<details><summary>Already have an axispi Viewer?</summary>
<label><input type="radio" name="setup" value="manual">Use existing Viewer instead</label>
<label>Existing Viewer password<input type="password" name="password" autocomplete="off"></label></details></fieldset>
<label><input type="checkbox" required name="confirmed" value="yes">I checked the serial and selected the correct slot.</label><button>Verify video and adopt</button></form></details>'''
  body+='</article>'
 return body+'<a href="/cameras/discover">Scan again</a>'
def plan(rows,r,p):
 m=r['mac'];ip=r['ip'];slot=p.get('slot')
 if not r['ok'] or ip!=p.get('ip') or not local(ip):raise ValueError('Scan again to verify this address.')
 if any(a['ip']!=slot and (a['mac']==m or a['ip']==ip) for a in rows):raise ValueError('Already registered. Scan again.')
 new=dict(mac=m,ip=ip,added=True,flip=False)
 if slot=='new':
  name=p.get('name','').strip()
  if not 1<=len(name)<=40 or not name.isprintable() or any(a['camera'].casefold()==name.casefold() for a in rows):raise ValueError('Provide a unique name for the new camera.')
  new['camera']=name
  return rows+[new],new
 old=next((a for a in rows if a['ip']==slot),None)
 if not old:raise ValueError('Choose a valid slot.')
 new.update(camera=old['camera'],flip=old['flip'])
 return [new if a==old else a for a in rows],new
def mjpeg_url(ip):
 return 'http://'+ip+'/axis-cgi/mjpg/video.cgi?fps=1'

def viewer_manager(ip,url,login):
 mgr=u.HTTPPasswordMgrWithDefaultRealm()
 for endpoint in (url,mjpeg_url(ip)):
  mgr.add_password(None,endpoint,*login)
 return mgr

def viewer_capability(op,ip):
 # Read only the response headers. A full frame is verified by the viewer.
 try:
  with op.open(mjpeg_url(ip),timeout=4) as response:
   if response.headers.get_content_type()=='multipart/x-mixed-replace':
    return 'MJPEG endpoint available'
 except (OSError,ValueError):
  pass
 return 'MJPEG unconfirmed'

def viewer_status(target,login):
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
 except urllib.error.HTTPError as exc:
  if exc.code==401:return 'denied'
  if exc.code==403:return 'forbidden'
  return 'http'
 except (TimeoutError,urllib.error.URLError,OSError):return 'network'
 except Exception:return 'protocol'

def add_viewer(target,login,password):
 url='http://'+target+'/axis-cgi/pwdgrp.cgi'
 mgr=u.HTTPPasswordMgrWithDefaultRealm()
 mgr.add_password(None,url,*login)
 op=u.build_opener(u.ProxyHandler({}),NoRedirect(),u.HTTPDigestAuthHandler(mgr))
 data=urllib.parse.urlencode(dict(action='add',user='axispi',pwd=password,grp='users',sgrp='viewer')).encode()
 with op.open(url,data=data,timeout=5) as r:
  provision.require(b'Created account axispi' in r.read(4096),'Camera did not confirm viewer creation.')

def adopt(p):
 if p.get('ticket')!=token or p.get('confirmed')!='yes':return 'Expired or unconfirmed request. Scan again.'
 r=cache.get(p.get('mac'))
 if not r:return 'Scan again.'
 rows=fleet()
 if p.get('slot')=='ssh':
  admin=(p.get('admin','').strip(),p.get('adminpw',''))
  if not all(admin):return 'Enter the current camera administrator login.'
  if r['ok'] and r['ip']==p.get('ip'):
   for item in rows:
    if item['mac']==r['mac'] and item['ip']==r['ip']:
     return enroll_monitor(dict(item,wifi=p.get('wifi_profile')=='yes'),admin,enable_camera_ssh(item,admin))
  return 'Registered camera not verified. Scan again.'
 if p.get('slot')=='initialize':return initialize(r,rows,p)
 try:updated,new=plan(rows,r,p)
 except ValueError as e:return str(e)
 ip=new['ip'];pw=p.get('password','')
 if not matches(new):return 'Camera identity changed. Scan again.'
 auto=p.get('setup')=='auto'
 if p.get('wifi_profile')=='yes' and (not auto or p.get('enable_ssh')!='yes' or p.get('admin')!='root'):
  return 'Saved Wi-Fi requires automatic setup, root and SSH.'
 if not auto and not pw:return 'Enter an existing Viewer password or select automatic setup.'
 pending=key(new).with_suffix('.pending')
 created=False
 if auto or p.get('setup')=='yes':
  admin=(p.get('admin','').strip(),p.get('adminpw',''))
  if not all(admin):return 'Enter the current camera administrator login for setup.'
  if not auto and pw==admin[1]:return 'Choose a separate Viewer password.'
  role=viewer_status(ip,admin)
  if role not in ('existing','missing','elevated'):
   return {
    'denied':'Camera rejected administrator authentication (HTTP 401). Use the current camera admin login, separate from the Viewer password.',
    'forbidden':'Camera denied access to Users (HTTP 403). Check administrator permissions.',
    'network':'Camera Users request timed out or could not connect. Check network access.',
    'http':'Camera Users endpoint returned an unexpected HTTP error.',
    'protocol':'Could not process camera authentication or Users response.',
   }.get(role,'Camera returned an unrecognized user list. Check Users in camera setup.')+' No account changes sent.'
  if role=='elevated':return 'Existing axispi has elevated permissions. Check camera Users. No changes sent.'
  if auto:
   if role=='existing':
    saved=key(new) if key(new).exists() else pending
    if not saved.exists():return 'This camera already has an axispi account. Select Use existing Viewer instead. No changes sent.'
    pw=json.loads(saved.read_text())[1]
   else:
    pw=secrets.token_hex(16)
    pending.parent.mkdir(mode=0o700,exist_ok=True)
    with os.fdopen(os.open(pending,os.O_WRONLY|os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW,0o600),'w') as out:
     json.dump(['axispi',pw],out)
     out.flush()
     os.fsync(out.fileno())
  if role=='missing':
   if not matches(new):return 'Camera identity changed. Scan again.'
   try:
    add_viewer(ip,admin,pw)
    created=True
   except Exception:
    if auto:return 'Creation unconfirmed. Retry automatic setup to check the saved Viewer login.'
    return 'Creation unconfirmed. Check camera Users before retrying with the same Viewer password.'
   if viewer_status(ip,admin)!='existing':return 'Creation reported but Viewer role unverified. Check camera Users.'
 try:result=verify_and_save(ip,pw,new,rows,updated)
 except Exception:
  result='Could not finish adoption. Check inventory before retrying.'
 if result.startswith('Adopted '):
  pending.unlink(missing_ok=True)
  if auto and p.get('enable_ssh')=='yes':
   result+=' '+enroll_monitor(dict(new,wifi=p.get('wifi_profile')=='yes'),admin,enable_camera_ssh(new,admin))
 elif created:
  if auto:return 'Viewer created and saved. Retry automatic setup. '+result
  return 'Viewer created. Retry with the same Viewer password. '+result
 return result

def verify_and_save(ip,pw,new,rows,updated):
 global token
 login=['axispi',pw]
 url='http://'+ip+'/axis-cgi/param.cgi?action=list&group=Brand,Properties.Firmware'
 mgr=viewer_manager(ip,url,login)
 try:
  op=u.build_opener(u.ProxyHandler({}),NoRedirect(),u.HTTPDigestAuthHandler(mgr))
  with op.open(url,timeout=4) as res:b=res.read(8192)
  fields=dict(line.split('=',1) for line in b.decode(errors='replace').splitlines() if '=' in line)
  if fields.get('root.Brand.Brand','').strip().upper()!='AXIS' or not fields.get('root.Brand.ProdNbr','').strip():return 'Unable to verify AXIS model.'
 except u.HTTPError as error:
  if error.code in (401,403):return 'VAPIX denied the axispi viewer login. Check that the viewer exists and its password is correct.'
  return 'VAPIX HTTP error '+str(error.code)
 except Exception:return 'VAPIX request failed. Check camera access on port 80.'
 try:
  if not frame(ip,login):return 'RTSP returned no frame.'
 except Exception as error:
  if type(error).__name__ in ('HTTPUnauthorizedError','HTTPForbiddenError'):return 'RTSP denied the axispi viewer login.'
  return 'VAPIX succeeded but RTSP frame decoding failed. Check port 554 and stream availability.'
 if not matches(new):return 'Camera identity changed. Scan again.'
 new['viewerCapability']=viewer_capability(op,ip)
 if not matches(new):return 'Camera identity changed. Scan again.'
 key(new).parent.mkdir(mode=0o700,exist_ok=True)
 tmp=key(new).with_suffix('.tmp');tmp.write_text(json.dumps(login));tmp.replace(key(new))
 db.with_name('previous-'+str(time.time_ns())+'.json').write_text(json.dumps(rows))
 save(updated);token=secrets.token_urlsafe()
 return 'Adopted '+new['camera']+' at '+ip+' · '+fields['root.Brand.ProdNbr']+' · '+new['viewerCapability']+'. Allow one monitoring cycle for the dashboard to update.'
class Handler(BaseHTTPRequestHandler):
 def do_POST(self):
  global cache
  try:
   p=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
   if p['op'] in ('setup','find','join','profile'):
    import web_setup,sys
    try:data=web_setup.handle(sys.modules[__name__],p).encode()
    except Exception as e:
     self.log_message('setup error %s',type(e).__name__)
     data=b'{"error":"Setup unavailable. Check discovery before retrying."}'
    self.send_response(200);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    return
   if p['op']=='scan':
    cache=scan();body=listing(cache,fleet())
   elif p.get('op') in ('preview','apply') and p.get('ticket')==token:
    body=provision.workflow(p,form)
   else:
    result=adopt(p)
    self.log_message('adoption: %s','success' if result.startswith('Adopted ') else result)
    body='<article>'+esc(result)+'</article><a href="/cameras/discover">Scan again</a>'
  except Exception as error:
   self.log_message('inventory error: %s',type(error).__name__)
   body='Discovery unavailable. Please try again.'
  data=page(body).encode()
  self.send_response(200);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
if __name__=='__main__':
 os.umask(0o077)
 HTTPServer(('127.0.0.1',18792),Handler).serve_forever()
