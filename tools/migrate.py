"""Offline CamPi conversion. Run with sudo on a trusted, quiescent controller."""
import argparse
import json
import os
from pathlib import Path as P
import pwd
import re
import shutil
import subprocess as sp
import time
import urllib.request

units = P('/etc/systemd/system')
backup = P('/var/backups/campi-migration')
home = P('/home/campi')
runtime = home/'campi-runtime'
guard = P('/usr/local/lib/campi-monitor-guard.py')
cloud = P('/etc/cloud/cloud.cfg.d/99-campi-hostname.cfg')
services = ('inventory','nodered','ipad','monitor-guard','performance','readings','ssh-readings')


def run(*args):
    sp.run(args, check=True)


def yes(*args):
    return sp.run(['systemctl', *args], stdout=sp.DEVNULL, stderr=sp.DEVNULL).returncode == 0


def require(value, message):
    if not value:
        raise RuntimeError(message)


def rename(text, old):
    return (text.replace(str(old)+'/axis-runtime', str(runtime))
            .replace(str(old)+'/.ssh', str(home)+'/.ssh')
            .replace('axis-ssh-readings','campi-readings')
            .replace('axis-runtime','campi-runtime')
            .replace('axis-monitor','campi-monitor')
            .replace('axis-performance','campi-performance')
            .replace('axis-nodered','campi-nodered')
            .replace('axis-inventory','campi-inventory')
            .replace('axis-ipad','campi-ipad')
            .replace('axis-readings','campi-readings')
            .replace('AxisPi','CamPi').replace('Axis<em>Pi','Cam<em>Pi')
            .replace('AXIS camera health','CamPi camera health')
            .replace('AXIS discovery','CamPi discovery')
            .replace('AXIS · Performance','CamPi · Performance')
            .replace('Description=AXIS ','Description=CamPi ')
            .replace('Check AXIS','Check CamPi'))


def ctl(action, names):
    if names:
        run('systemctl',action,*names)


def rollback(state):
    pairs=state['pairs']
    new=[n for n in pairs.values() if (units/n).exists()]
    ctl('stop',sorted(new,key=lambda n:not n.endswith('.timer')))
    ctl('disable',[n for n in new if yes('is-enabled',n)])
    for old,n in pairs.items():
        if (units/old).is_symlink():
            (units/old).unlink()
        shutil.copy2(backup/old,units/old)
        (units/n).unlink(missing_ok=True)
    if state['hostname']:
        cloud.unlink(missing_ok=True)
        shutil.copy2(backup/'hosts','/etc/hosts')
        run('hostnamectl','set-hostname',state['original'])
        yes('try-restart','avahi-daemon.service')
    guard.unlink(missing_ok=True)
    if P('/var/lib/axispi-lean').is_symlink() and P('/var/lib/axispi-lean').readlink()==P('campi-lean'):
        P('/var/lib/axispi-lean').unlink()
        P('/var/lib/campi-lean').rename('/var/lib/axispi-lean')
    run('systemctl','daemon-reload')
    ctl('enable',state['enabled'])
    ctl('start',state['active'])
    (backup/'rolled-back').touch()
    print('Restored previous services. CamPi data retained separately.')


def apply(state,old):
    pairs=state['pairs']
    ctl('stop',[n for n in pairs if n.endswith('.timer')])
    ctl('stop',[n for n in pairs if n.endswith('.service')])
    ctl('disable',state['enabled'])
    run('useradd','--system','--user-group','--create-home','--home-dir',home,
        '--shell','/usr/sbin/nologin','campi')
    os.chmod(home,0o700)
    # Stage in a root-only location. Never follow symlinks while editing as root.
    stage=backup/'stage'
    stage.mkdir()
    tree=stage/'campi-runtime'
    shutil.copytree(old/'axis-runtime',tree,symlinks=True)
    for name in ('data','live','private'):
        require(not (tree/name).is_symlink(),'Unexpected link '+name)
    files=[*tree.glob('*.py'),tree/'performance.html',tree/'setup.html',
           tree/'live/index.html',tree/'data/flows.json',tree/'data/settings.js']
    monitor=old/'.ssh/axis-monitor'
    if monitor.is_dir():
        require(not monitor.is_symlink() and not monitor.parent.is_symlink(),'Unexpected SSH path')
        dest=stage/'.ssh/campi-monitor'
        dest.parent.mkdir(mode=0o700)
        shutil.copytree(monitor,dest,symlinks=True)
        files.append(dest/'collect.py')
    for f in files:
        if f.is_file() and not f.is_symlink():
            text=f.read_text()
            changed=rename(text,old)
            if changed!=text:
                f.write_text(changed)
    lock=tree/'package-lock.json'
    if lock.is_file() and not lock.is_symlink():
        lock.write_text(lock.read_text().replace('"name": "axis-runtime"', '"name": "campi-runtime"',1))
    for name in ('.axispi-version',):
        if (tree/name).is_file():
            (tree/name).rename(tree/'.campi-version')
    require(json.loads((tree/'data/fleet.json').read_text())==
            json.loads((old/'axis-runtime/data/fleet.json').read_text()),'Inventory changed')
    json.loads((tree/'data/flows.json').read_text())
    for child in stage.iterdir():
        run('chown','-hR','campi:campi',child)
        shutil.move(str(child),home/child.name)
    if (units/'axis-monitor-guard.service').exists():
        guard.write_text(rename(P('/usr/local/lib/axis-monitor-guard.py').read_text(),old))
        guard.chmod(0o644)
    for src,dst in pairs.items():
        text=rename((backup/src).read_text(),old)
        text=re.sub(r'(?m)^(User|Group)=.*$',r'\1=campi',text)
        (units/dst).write_text(text)
        (units/dst).chmod(0o644)
        (units/src).unlink()
        (units/src).symlink_to(dst)
    if P('/var/lib/axispi-lean').is_dir():
        P('/var/lib/axispi-lean').rename('/var/lib/campi-lean')
        P('/var/lib/axispi-lean').symlink_to('campi-lean')
    run('systemctl','daemon-reload')
    ctl('enable',[pairs[n] for n in state['enabled']])
    active=[pairs[n] for n in state['active']]
    ctl('start',active)
    if 'axis-performance.service' in pairs:
        run('systemctl','start','campi-performance.service')
    for _ in range(60):
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
                    'http://127.0.0.1:1880/cameras',timeout=4) as response:
                if b'CamPi camera health' in response.read() and all(yes('is-active',n) for n in active):
                    break
        except OSError:
            pass
        time.sleep(2)
    else:
        raise RuntimeError('Controller health check failed')
    if state['hostname']:
        name=state['hostname']
        if cloud.parent.exists():
            cloud.write_text('preserve_hostname: true\nmanage_etc_hosts: false\n')
        hosts=(backup/'hosts').read_text()
        hosts=re.sub(r'(?m)^127[.]0[.]1[.]1[ \t].*$', '127.0.1.1 '+name+' '+state['original'], hosts)
        if not re.search(r'(?m)^127[.]0[.]1[.]1\s',hosts):
            hosts+='\n127.0.1.1 '+name+'\n'
        P('/etc/hosts').write_text(hosts)
        run('hostnamectl','set-hostname',name)
        yes('try-restart','avahi-daemon.service')
    print('CamPi ready. Private rollback state in',backup)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--hostname')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--apply',action='store_true')
    mode.add_argument('--rollback',action='store_true')
    args=parser.parse_args()
    require(os.geteuid()==0,'Run with sudo')
    os.umask(0o077)
    if args.rollback:
        require(not (backup/'rolled-back').exists(),'Already rolled back')
        return rollback(json.loads((backup/'state.json').read_text()))
    require(not args.hostname or re.fullmatch('[a-z][a-z0-9-]{0,61}[a-z0-9]',args.hostname),'Invalid hostname')
    for path in (home,backup,guard,cloud,P('/var/lib/campi-lean')):
        require(not os.path.lexists(path),'Already exists '+str(path))
    require(not P('/var/lib/axispi-lean').is_symlink(),'Review legacy lean state')
    for db in ('passwd','group'):
        require(sp.run(['getent',db,'campi'],stdout=sp.DEVNULL).returncode==2,'Existing campi '+db)
    wd=P(sp.check_output(['systemctl','show','axis-nodered','-p','WorkingDirectory','--value'],text=True).strip())
    old=wd.parent
    require(wd.name=='axis-runtime' and old.parent==P('/home') and wd.resolve()==wd and
            pwd.getpwnam(old.name).pw_dir==str(old) and yes('is-active','axis-nodered.service'),'Unknown installation')
    pairs={}
    for base in services:
        for suffix in ('.timer','.service'):
            name='axis-'+base+suffix
            if not (units/name).exists():
                continue
            dst=rename(name,old)
            require(not (units/name).is_symlink() and dst not in pairs.values() and
                    not os.path.lexists(units/dst) and not yes('cat',dst),'Unit conflict '+dst)
            require(not sp.check_output(['systemctl','show',name,'-p','DropInPaths','--value']).strip(),'Review unit overrides')
            pairs[name]=dst
    require('axis-nodered.service' in pairs,'Missing dashboard unit')
    state=dict(pairs=pairs,hostname=args.hostname,original=os.uname().nodename,
               enabled=[n for n in pairs if yes('is-enabled',n)],
               active=[n for n in pairs if yes('is-active',n) and (n.endswith('.timer') or
                       n in ('axis-inventory.service','axis-ipad.service','axis-nodered.service'))])
    print(wd,'->',runtime,pairs,flush=True)
    if not args.apply:
        return
    backup.mkdir(mode=0o700)
    for n in pairs:
        shutil.copy2(units/n,backup/n)
    shutil.copy2('/etc/hosts',backup/'hosts')
    (backup/'state.json').write_text(json.dumps(state))
    try:
        apply(state,old)
    except BaseException:
        rollback(state)
        raise


if __name__=='__main__':
    main()
