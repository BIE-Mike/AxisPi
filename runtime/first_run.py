"""Interactive, local CamPi onboarding. Run as the installed service owner."""
import getpass
import ipaddress
import json
import os
import re
import sys
import tempfile
import threading
import warnings

import fleet
import inventory as inv
import ssh_enroll
import wifi_adopt

def yes(prompt):
    return input(prompt+' [y/N] ').strip().lower() in ('y','yes')

def secret(label):
    with warnings.catch_warnings():
        warnings.simplefilter('error',getpass.GetPassWarning)
        value=getpass.getpass(label+' (hidden) ')
        if not value or value!=getpass.getpass('Confirm (hidden) '):
            raise ValueError('Empty entry or confirmation mismatch')
        return value

def save_profile(controller, gateway, ssid, password):
    for address in (controller,gateway):
        if not fleet.local(str(ipaddress.IPv4Address(address))):
            raise ValueError('Use a host on the configured camera LAN')
    if controller==gateway:
        raise ValueError('The gateway and controller must differ')
    wifi_adopt.fields(ssid,password)
    dest=wifi_adopt.profile
    with tempfile.NamedTemporaryFile(mode='w',dir=dest.parent,delete=False) as f:
        json.dump(dict(controller=controller,gateway=gateway,ssid=ssid,password=password),f)
    os.replace(f.name,dest)

def candidates(found, rows):
    return [r for r in found.values() if r['ok'] and fleet.local(r['ip'])
            and re.fullmatch('[A-F0-9]{12}',r['mac'])
            and not any(x['mac']==r['mac'] or x['ip']==r['ip'] for x in rows)]

def onboard(r,name,admin,password,hz,ssh,wifi,initial,viewer='',server=inv):
    inv=server
    p=dict(ip=r['ip'],mac=r['mac'],ticket=inv.token,slot='new',confirmed='yes',
           name=name,admin=admin,adminpw=password,setup='auto',enable_ssh='yes' if ssh else 'no',
           wifi_profile='yes' if wifi else 'no')
    if not fleet.matches(r):return 'Identity changed. Scan again.'
    inv.plan(fleet.fleet(),r,p)
    if initial:
        if admin!='root':return 'Factory initialization requires root.'
        result=inv.adopt(dict(p,slot='initialize',first=password,again=password,hz=hz))
        if not result.startswith('Administrator login and '):return result
    if viewer:
        p.update(setup='manual',password=viewer,enable_ssh='no',wifi_profile='no')
    result=inv.adopt(p)
    if viewer and ssh and result.startswith('Adopted '):
        result+=' '+inv.adopt(dict(p,ticket=inv.token,slot='ssh',wifi_profile='yes' if wifi else 'no'))
    return result

def main():
    os.umask(0o077)
    if not sys.stdin.isatty():raise ValueError('Use a local console or interactive SSH terminal')
    print('=== CamPi camera setup ===')
    print('Use an isolated wired LAN. Legacy cameras receive new account passwords over HTTP.')
    print('Existing cameras stay registered. Only selected devices will be changed.')
    controller=(fleet.db.parent/'controller-ip').read_text().strip()
    print('Controller',controller,'· Camera LAN',fleet.prefix+'0/24')
    admin=input('Camera administrator [root] ').strip() or 'root'
    hz=(input('Factory camera power frequency [60] or 50 Hz ').strip() or '60')+'Hz'
    if hz not in ('50Hz','60Hz'):raise ValueError('Choose 50 or 60')
    ssh=admin=='root' and yes('Enable SSH and restricted monitoring on selected cameras? Legacy cameras may restart.')
    wifi=False
    if ssh:
        saved=wifi_adopt.profile.exists()
        wifi=saved and yes('Reuse the saved camera Wi-Fi profile?')
        if not wifi and yes('Save a new camera Wi-Fi profile locally on this Pi?'):
            gateway=input('Camera LAN gateway IPv4 ').strip()
            ssid=input('2.4 GHz WPA-PSK network name ')
            save_profile(controller,gateway,ssid,secret('Camera Wi-Fi passphrase'))
            wifi=True
    print('Scanning for AXIS cameras…')
    inv.cache=fleet.scan()
    found=candidates(inv.cache,fleet.fleet())
    if not found:
        print('No new verified cameras. Connect by Ethernet and retry later.')
        return
    for i,r in enumerate(found,1):
        print(i,r['ip'],r['mac'],ascii(r['name']))
    choices=input('Check physical serials. Enter matching numbers separated by spaces, or Return to skip. ').split()
    selected=list(dict.fromkeys(int(i) for i in choices))
    if not selected:return
    if not all(1<=i<=len(found) for i in selected):raise ValueError('Invalid selection')
    shared=None
    if len(selected)>1 and yes('Use one existing administrator login for selected configured cameras this session?'):
        shared=secret('Existing camera password for '+admin)
    for i in selected:
        r=found[i-1]
        print('=== AXIS',r['mac'],admin+'@'+r['ip'],'===')
        name=input('Unique camera name, or Return to skip ').strip()
        if not name:continue
        try:
            inv.plan(fleet.fleet(),r,dict(slot='new',ip=r['ip'],name=name))
            initial=inv.initial_state(r)
            if initial:
                if admin!='root':
                    print('Use root to initialize this camera. Skipped.')
                    continue
                print('Factory setup will set root and',hz)
                pw=secret('New root password for '+r['ip'])
            else:
                pw=shared or secret('Existing '+admin+' password for '+r['ip'])
            viewer=''
            if not fleet.matches(r):
                print('Identity changed. Skipped.')
                continue
            if not initial and not inv.key(dict(r,added=True)).with_suffix('.pending').exists() and inv.viewer_status(r['ip'],(admin,pw))=='existing':
                viewer=secret('Existing axispi Viewer password')
            use_wifi=wifi and yes('Apply Wi-Fi to wired M1034-W and confirm '+r['ip']+' is reserved for it?')
            print('Viewer', 'existing' if viewer else 'generate a unique password if missing',
                  '· SSH',ssh,'· Wi-Fi',use_wifi)
            if yes('Adopt '+name+' now?'):
                print(onboard(r,name,admin,pw,hz,ssh,use_wifi,initial,viewer))
        except ValueError as exc:
            print('Skipped.',exc)
        except Exception as exc:
            print('Setup interrupted.',type(exc).__name__,'Check Discovery before retrying.')
    for t in threading.enumerate():
        if t is not threading.current_thread() and not t.daemon:t.join()
    for i in selected:
        status=ssh_enroll.status(found[i-1])
        if status:print(found[i-1]['ip'],status)

if __name__=='__main__':
    try:main()
    except (KeyboardInterrupt,EOFError):print('Setup stopped. Completed changes remain.')
    except (ValueError,getpass.GetPassWarning) as exc:sys.exit(str(exc))
