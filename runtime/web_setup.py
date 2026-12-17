"""Browser setup via the local inventory service. Never echo credentials."""
import subprocess, ipaddress, json, pathlib, secrets, re
import fleet, first_run, ssh_enroll, wifi_adopt

def detect_network(controller):
    def read_ip(*args):
        return json.loads(subprocess.check_output(
            ['ip','-j','-4',*args],timeout=3,stderr=subprocess.DEVNULL))
    try:
        for link in read_ip('addr','show','up'):
            for addr in link.get('addr_info',[]):
                if addr.get('local')!=controller:continue
                network=ipaddress.IPv4Interface(controller+'/'+str(addr['prefixlen'])).network
                if str(network)!=fleet.prefix+'0/24':
                    return dict(error=f'Detected {network}. CamPi currently requires the configured /24 camera network. Check the Pi network settings.')
                dev=link['ifname']
                routes=read_ip('route','show','default','dev',dev)
                routers={r['gateway'] for r in routes if r.get('gateway') and fleet.local(r['gateway']) and r['gateway']!=controller}
                return dict(device=dev,ip=controller,network=str(network),mask=str(network.netmask),
                            gateway=routers.pop() if len(routers)==1 else '')
    except (OSError,ValueError,KeyError,subprocess.SubprocessError):
        return dict(error='Cannot read network settings. Check the Pi network service and retry.')
    return dict(error='The configured controller IP is offline. Check the Pi camera interface and retry.')

def handle(inv,p):
    controller=(fleet.db.parent/'controller-ip').read_text().strip()
    lab=(fleet.db.parent/'lab-mode').is_file()
    lan=fleet.prefix+'0/24'
    if p['op']=='setup':
        return pathlib.Path(__file__).with_name('setup.html').read_text().replace('@LABONLY@','' if lab else 'hidden').replace('@REALONLY@','hidden' if lab else '').replace('@LAN@',lan).replace('@TICKET@',inv.token).replace('@CONTROLLER@',controller).replace('@PROFILE@','yes' if wifi_adopt.profile.exists() else 'no')
    def reply(**values):return json.dumps(values)
    if p.get('ticket')!=inv.token:return reply(error='Setup expired. Reload the page.')
    if lab and (p['op']=='profile' or p.get('ssh')=='yes' or p.get('wifi')=='yes'):
        return reply(error='SSH and Wi-Fi require physical cameras. Reload the lab wizard.')
    if p['op']=='find':
        if p.get('permission')!='yes':return reply(error='Allow local network access first.')
        network=detect_network(controller)
        if p.get('inspect')=='yes' or 'error' in network:return reply(**network)
        inv.cache=fleet.scan()
        devices=first_run.candidates(inv.cache,fleet.fleet())
        return reply(devices=[dict(mac=r['mac'],name=r['name'],ip=r['ip'],factory=inv.initial_state(r)) for r in devices])
    if p['op']=='profile':
        if p.get('confirmed')!='yes':return reply(error='Confirm the new Wi-Fi profile.')
        try:gateway=str(ipaddress.IPv4Address(str(p.get('gateway','')).strip()))
        except ValueError:return reply(error='Enter a valid IPv4 gateway on '+lan+'.')
        if not fleet.local(gateway) or gateway==controller:
            return reply(error='Use the router address on '+lan+', different from the controller '+controller+'.')
        try:first_run.save_profile(controller,gateway,p['ssid'],p['passphrase'])
        except (KeyError,ValueError,TypeError):return reply(error='Use a 1–32 byte SSID and an 8–63 character printable ASCII WPA passphrase. Legacy values cannot contain single quotes.')
        return reply(saved=True)
    if p['op']!='join' or p.get('confirmed')!='yes':return reply(error='Check the serial number first.')
    r=inv.cache.get(p.get('mac'))
    if not r or r['ip']!=p.get('ip') or not first_run.candidates({r['mac']:r},fleet.fleet()) or not fleet.matches(r):
        return reply(error='Camera identity or inventory changed. Scan again.')
    admin=p.get('admin','').strip()
    pw=p.get('adminpw','')
    hz=p.get('hz')
    ssh=p.get('ssh')=='yes'
    wifi=p.get('wifi')=='yes'
    factory=p.get('factory')=='yes'
    viewer=p.get('viewer','')
    if not admin or not pw or hz not in ('60Hz','50Hz') or (ssh and admin!='root'):
        return reply(error='Check the administrator login. SSH requires root.')
    if wifi and (not ssh or not wifi_adopt.profile.exists() or p.get('reserved')!='yes'):
        return reply(error='Wi-Fi requires SSH, a saved profile and a reserved address.')
    if factory!=inv.initial_state(r) or (factory and (pw!=p.get('again') or viewer or admin!='root')):
        return reply(error='Verify factory status and the new root password. Scan again if setup changed.')
    if viewer==pw:return reply(error='Use a separate Viewer password.')
    # Use the running server module, including its discovery cache and rotating token.
    try:
        result=first_run.onboard(r,p['name'],admin,pw,hz,ssh,wifi,factory,viewer,server=inv)
    except ValueError as exc:return reply(error=str(exc))
    return reply(result=result,ok=result.startswith('Adopted '),ticket=inv.token)
