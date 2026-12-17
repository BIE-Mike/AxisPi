import base64, ipaddress, re, shlex, socket, threading, time, urllib.request as u
from html.parser import HTMLParser
import fleet
from vapix_test import NoRedirect

directory = fleet.db.parent / 'ssh-enroll'
lock = threading.Lock()
pending = set()
diagnostics = """grep '^MAC=' /etc/conf.d/mac; cat /proc/uptime; cat /proc/sys/kernel/random/boot_id 2>/dev/null; temperature_status.sh; cat /proc/net/route; iwconfig eth1 2>/dev/null | grep -e 'Access Point:' -e 'Signal level'; cat /proc/net/wireless; echo links=$(grep -c CTRL-EVENT-CONNECTED /var/log/messages)"""

class Editor(HTMLParser):
    active = False
    body = ''
    def handle_starttag(self, tag, attrs):
        if tag == 'textarea' and dict(attrs).get('name') == 'content':
            self.active = True
    def handle_endtag(self, tag):
        if tag == 'textarea':
            self.active = False
    def handle_data(self, text):
        if self.active:
            self.body += text

def host_key(ip, admin):
    url = 'http://' + ip + '/admin-bin/editcgi.cgi?file=/etc/ssh/ssh_host_rsa_key.pub'
    mgr = u.HTTPPasswordMgrWithDefaultRealm()
    mgr.add_password(None, url, *admin)
    op = u.build_opener(u.ProxyHandler({}), NoRedirect(), u.HTTPDigestAuthHandler(mgr))
    parser = Editor()
    with op.open(url, timeout=5) as response:
        parser.feed(response.read(65536).decode())
    parts = parser.body.strip().split()
    if len(parts)<2 or parts[0]!='ssh-rsa':
        raise ValueError('public key unavailable')
    return parts[1]

def script(source, public, mac):
    source = str(ipaddress.IPv4Address(source))
    if not re.fullmatch(r'ssh-rsa [A-Za-z0-9+/=]+ (?:axispi|campi)-readings', public):
        raise ValueError()
    if not re.fullmatch('[A-F0-9]{12}', mac):
        raise ValueError()
    line = f'from="{source}",restrict,command="{diagnostics}" {public}'
    expected = ':'.join(mac[i:i+2] for i in range(0,12,2))
    return f"""set -e
grep -i '^MAC={expected}$' /etc/conf.d/mac >/dev/null || exit 1
umask 077
test ! -L /root/.ssh
mkdir -p /root/.ssh
cd /root/.ssh
test ! -L authorized_keys
touch authorized_keys
line={shlex.quote(line)}
found=no
while IFS= read -r existing || test -n "$existing"; do
  if test "$existing" = "$line"; then found=yes
  else
    case "$existing" in *{shlex.quote(public.split()[1])}*) exit 2;; esac
  fi
done < authorized_keys
if test "$found" = no; then
  printf '\\n%s\\n' "$line" >> authorized_keys
fi
echo enrolled"""

def current(r):
    return (fleet.matches(r) and any(x['mac']==r['mac'] and x['ip']==r['ip'] for x in fleet.fleet()))

def install(r, admin):
    import paramiko
    ip, mac = str(ipaddress.IPv4Address(r['ip'])), r['mac']
    if not current(r) or not re.fullmatch('[A-F0-9]{12}',mac):
        raise ValueError()
    pin = directory / mac
    key = host_key(ip, admin)
    for file in (directory/'original', pin):
        if file.exists():
            for line in file.read_text().splitlines():
                fields=line.split()
                if fields and (fields[0]==ip or file==pin) and fields[1:3]!=['ssh-rsa',key]:
                    raise ValueError('host key changed')
    with paramiko.SSHClient() as client:
        client.get_host_keys().add(ip,'ssh-rsa',paramiko.RSAKey(data=base64.b64decode(key,validate=True)))
        client.connect(ip,username='root',password=admin[1],allow_agent=False,look_for_keys=False,
                       timeout=6,banner_timeout=6,auth_timeout=6)
        if not current(r):
            raise ValueError()
        source=client.get_transport().sock.getsockname()[0]
        command=script(source,(directory/'readings.pub').read_text().strip(),mac)
        _,out,_=client.exec_command(command,timeout=8)
        if out.readline().strip()!='enrolled':
            raise ValueError()
        wifi=''
        if r.get('wifi'):
            try:
                import wifi_adopt
                url='http://'+ip+'/axis-cgi/param.cgi?action=list&group=Brand,Properties.Firmware'
                mgr=u.HTTPPasswordMgrWithDefaultRealm()
                mgr.add_password(None,url,*admin)
                op=u.build_opener(u.ProxyHandler({}),NoRedirect(),u.HTTPDigestAuthHandler(mgr))
                with op.open(url,timeout=5) as res:
                    info=dict(line.split('=',1) for line in res.read(65536).decode().splitlines() if '=' in line)
                if info.get('root.Brand.ProdNbr','').strip().upper()=='M1034-W' and info.get('root.Properties.Firmware.Version','').startswith('5.51.') and current(r):
                    wifi_adopt.apply(client,r)
                    wifi=' Wi-Fi saved. Power-cycle without Ethernet and verify video.'
                else:
                    wifi=' Wi-Fi skipped. Check model, firmware and identity.'
            except Exception:
                wifi=' Wi-Fi unconfirmed. Keep Ethernet connected and retry from Discovery.'
    tmp=pin.with_suffix('.new')
    tmp.write_text(f'{ip} ssh-rsa {key}\n')
    tmp.replace(pin)
    return wifi

def run(r,admin):
    mac=r['mac']
    status=directory/(mac+'.status')
    try:
        status.write_text('Waiting for camera startup')
        for _ in range(36):
            time.sleep(4)
            try:
                with socket.create_connection((r['ip'],22),timeout=1) as s:
                    if not s.recv(64).startswith(b'SSH-'): continue
            except OSError:
                continue
            if not current(r): break
            wifi=install(r,admin)
            status.write_text('Monitoring key installed. Check the dashboard after three minutes.'+(wifi if isinstance(wifi,str) else ''))
            return
        status.write_text('Camera unavailable or identity changed. Check the camera and retry.')
    except Exception as exc:
        status.write_text('SSH enrollment failed. Check the root login and host key, then retry.')
        print('SSH enrollment failed',mac,type(exc).__name__,flush=True)
    finally:
        with lock: pending.discard(mac)

def schedule(r,admin,result):
    if not (directory/'readings.pub').exists():return result
    if not result.startswith(('SSH saved.', 'SSH already','SSH enabled')):
        return result
    if admin[0]!='root' or not re.fullmatch('[A-F0-9]{12}',r['mac']):
        return result+' Monitoring requires the camera root login.'
    with lock:
        if r['mac'] in pending: return result+' Enrollment already running.'
        pending.add(r['mac'])
    threading.Thread(target=run,args=(dict(r),admin),daemon=False).start()
    return result+' CamPi is enrolling SSH monitoring. Check Discovery for status.'

def status(r):
    if re.fullmatch('[A-F0-9]{12}',r['mac']):
        try: return (directory/(r['mac']+'.status')).read_text()
        except OSError: pass
    return ''

