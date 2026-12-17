"""Update application code only. Run as the controller service owner."""
from pathlib import Path
import base64, argparse, ast, fcntl, hashlib, ipaddress, json, os, re, shutil
import subprocess as sp
import tempfile, time, urllib.request

URL = 'https://github.com/BIE-Mike/CamPi.git'
LEGACY = '08d2e3f8aeb9967ec839054fe3bff9ae9fdd6f15'
INSTALL = 'e97850eaef5c049720221b7b17abeaa0f493c223'
PAGED = '42400f5073105e4c6bb5b30f18e437a97b62994e'
FILES = ('fleet_check.py','fleet_auth.py','fleet_frame.py','guard.py','inventory.py',
         'ipad_live.py','live/index.html','performance.py','schedule.py','data/flows.json')
MARK = '.campi-version'
UNITS = ('campi-readings.timer','campi-monitor-guard.timer','campi-performance.timer','campi-ipad.service',
         'campi-inventory.service','campi-nodered.service')
PROTECTED = ('private','data/viewers','data/fleet.json','data/settings.js',
             'live/token','live/pin','live/server.key','live/server.crt')


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def git(repo, *args):
    return sp.check_output(['git','-C',str(repo),*args],text=True)


def read(path):
    require(not path.is_symlink(), 'Unexpected link: '+path.name)
    return path.read_text() if path.exists() else None


def merge(local, base, upstream, name):
    if upstream == base or local == upstream:
        return local
    if local == base:
        return upstream
    require(None not in (local,base,upstream), 'File conflict: '+name)
    with tempfile.TemporaryDirectory() as tmp:
        paths = [Path(tmp)/s for s in ('local','base','upstream')]
        for path,text in zip(paths,(local,base,upstream)):
            path.write_text(text)
        result = sp.run(['git','merge-file','-p',*paths],stdout=sp.PIPE,text=True)
        require(result.returncode == 0, 'Local edits conflict in '+name)
        return result.stdout


def plan(root, repo, target):
    version = read(root/MARK)
    base = version.strip() if version else (PAGED if (root/'schedule.py').exists()
            else INSTALL if (root/'data/installer').exists() else LEGACY)
    require(re.fullmatch('[0-9a-f]{40}',base), 'Invalid local revision')
    git(repo,'merge-base','--is-ancestor',base,target)
    prefix = ast.literal_eval(re.search(r'(?m)^prefix\s*=\s*(.+)$',read(root/'fleet.py'))[1])
    ipaddress.IPv4Network(prefix+'0/24')
    require(isinstance(json.loads(read(root/'data/fleet.json')),list),'Inventory missing')
    for package in ('package-lock.json','package.json'):
        require(read(root/package).replace('"name": "axis-runtime"', '"name": "campi-runtime"',1)==git(repo,'show',target+':runtime/'+package),
                'Dependency change requires manual review')
    for folder in ('data','live','private'):
        require((root/folder).is_dir() and not (root/folder).is_symlink(),'Unsafe directory '+folder)
    changes={}
    files=list(FILES)
    extras=('setup.html','web_setup.py','first_run.py','wifi_adopt.py','ssh_enroll.py','telemetry.py','ssh_collect.py')
    if git(repo,'ls-tree',target,'--','runtime/setup.html'):
        require((root/'data/controller-ip').is_file(),'Wizard update requires a configured controller-ip. Review migration first.')
        files.extend(extras)
    for name in files:
        src='runtime/'+name.removeprefix('data/')
        def source(rev):
            if not git(repo,'ls-tree',rev,'--',src):
                return None
            return git(repo,'show',rev+':'+src).replace('192.0.2.',prefix)
        before,after=source(base),source(target)
        current=read(root/name)
        require(current is not None or before is None,'Missing '+name)
        if name=='inventory.py':
            # Preserve a site-specific clone label independently of nearby form edits.
            label=r'<details open id="[a-z0-9-]+"><summary>Clone and replace [A-Za-z0-9 _-]+ · preview first</summary>'
            site=re.search(label,current)
            if site and re.findall(label,before)==re.findall(label,after):
                before,after=(re.sub(label,lambda _:site[0],text) for text in (before,after))
        if name=='ipad_live.py':
            # Preserve the exact existing pairing and low-bandwidth profile.
            for pattern in (r'^MAC=.*$', r'^ garage=.*$',r"^    print\('.*video retry'.*$"):
                site=re.search(pattern,current,re.M)
                if site:
                    def personalize(text):
                        return re.sub(pattern,lambda _:site[0],text,flags=re.M)
                    before,after=personalize(before),personalize(after)
        if name=='data/flows.json':
            # Compare by node ID and field, retaining local paths and custom nodes.
            nodes=json.loads(current)
            by_id={n['id']:n for n in nodes}
            old,new=({n['id']:n for n in json.loads(s)} for s in (before,after))
            added=new.keys()-old.keys()
            require(old.keys()<=new.keys() and added<={'setupget','setuppost'} and len(by_id)==len(nodes),'Flow layout needs review')
            for key in sorted(added):
                require(key not in by_id or by_id[key]==new[key],'Custom setup route conflict')
                if key not in by_id:
                    nodes.append(new[key])
                old[key]=new[key]
            for key,node in new.items():
                if key=='perfheaders':
                    # Keep the local graph template and its matching CSP together.
                    script=re.search(r'<script>(.*?)</script>',read(root/'performance.html'),re.S)[1]
                    digest=base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
                    require('sha256-'+digest in by_id[key]['func'],'Local graph policy mismatch')
                    continue
                if old[key]==node:
                    continue
                require(key in by_id and old[key].keys()==node.keys(),'Flow conflict: '+key)
                for field,value in node.items():
                    if old[key][field]!=value:
                        if key=='a7' and field=='func' and 'const notice=' in value and 'const notice=' in old[key][field]:
                            # Allow the notification already installed on the legacy dashboard.
                            partial=value.split('const notice=',1)[0]+'const notice='+old[key][field].split('const notice=',1)[1]
                            if by_id[key].get(field)==partial:
                                by_id[key][field]=value
                        require(by_id[key].get(field) in (old[key][field],value),'Custom flow conflict: '+key)
                        by_id[key][field]=value
            updated=json.dumps(nodes,ensure_ascii=False,indent=2) if nodes!=json.loads(current) else current
        else:
            updated=merge(current,before,after,name)
        require(updated is not None,'Removal requires review: '+name)
        if name.endswith('.py'):
            compile(updated,name,'exec')
        if current!=updated:
            changes[name]=updated
    if base!=target or not version:
        changes[MARK]=target+'\n'
    return changes


def fingerprint(root):
    result={}
    for name in PROTECTED:
        p=root/name
        for f in (p.rglob('*') if p.is_dir() else [p]):
            if f.is_file():
                result[str(f.relative_to(root))]=hashlib.sha256(f.read_bytes()).digest()
    return result


def write(path,text):
    if text is None:
        path.unlink(missing_ok=True)
        return
    with tempfile.NamedTemporaryFile(mode='w',dir=path.parent,delete=False) as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,path)


def ctl(action,units):
    if units:
        sp.run(['sudo','-n','systemctl',action,*units],check=True)


def active(unit):
    return sp.run(['systemctl','is-active','--quiet',unit]).returncode==0


def verify(root,units,protected,started):
    deadline=time.monotonic()+105
    while time.monotonic()<deadline:
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
                    'http://127.0.0.1:1880/cameras',timeout=4) as response:
                page=response.read()
            status=json.loads((root/'data/ipad-health.json').read_text())
            if (b'CamPi camera health' in page and status['checked']>=started
                    and len(status['devices'])==len(json.loads((root/'data/fleet.json').read_text()))
                    and all(active(u) for u in units)):
                require(fingerprint(root)==protected,'Protected files changed during update')
                return
        except (OSError,ValueError,KeyError):
            pass
        time.sleep(3)
    raise RuntimeError('Dashboard, service or fresh monitoring check failed')


def transaction(root,changes,store):
    require(root.owner()==__import__('getpass').getuser() and os.geteuid()!=0,
            'Run as the non-root service owner')
    wd=sp.check_output(['systemctl','show','campi-nodered','-p','WorkingDirectory','--value'],text=True).strip()
    require(Path(wd)==root and active('campi-nodered.service'),'Different or inactive controller')
    sp.run(['sudo','-n','true'],check=True)
    units=[u for u in UNITS if active(u)]
    original={name:read(root/name) for name in changes}
    backup=Path(tempfile.mkdtemp(prefix='before-',dir=store))
    write(backup/'code.json',json.dumps(original))
    print('Private rollback:',backup.name,flush=True)
    writing=False
    try:
        ctl('stop',units)
        for u in ('campi-readings.service','campi-performance.service','campi-monitor-guard.service'):
            for _ in range(50):
                if not active(u):
                    break
                time.sleep(1)
            require(not active(u),'Busy: '+u)
        require(all(read(root/n)==v for n,v in original.items()),'Local edit during update')
        protected=fingerprint(root)
        for n in (*PROTECTED,'data/history.json','data/telemetry.json','data/recovery.json','performance.sqlite'):
            src=root/n
            if not src.exists():
                continue
            dest=backup/n
            dest.parent.mkdir(parents=True,exist_ok=True)
            if src.is_dir():
                shutil.copytree(src,dest,symlinks=True)
            else:
                shutil.copy2(src,dest)
        require(fingerprint(backup)==protected,'Backup verification failed')
        writing=True
        for name,text in changes.items():
            write(root/name,text)
        started=time.time()
        ctl('start',units[::-1])
        verify(root,units,protected,started)
    except BaseException:
        try:
            if writing:
                ctl('stop',units)
                for name,text in original.items():
                    write(root/name,text)
        finally:
            ctl('start',units[::-1])
        raise


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    options=parser.add_mutually_exclusive_group()
    options.add_argument('--apply',metavar='FULL_COMMIT')
    options.add_argument('--rollback',metavar='BACKUP_ID')
    args=parser.parse_args()
    os.umask(0o077)
    root=Path.home()/'campi-runtime'
    store=Path.home()/'.campi-updates'
    store.mkdir(mode=0o700,exist_ok=True)
    require(not store.is_symlink() and store.stat().st_mode & 0o077==0,'Backup directory must be private')
    with (store/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if args.rollback:
            require(re.fullmatch('before-[a-z0-9_]+',args.rollback),'Invalid backup ID')
            changes=json.loads((store/args.rollback/'code.json').read_text())
            require(set(changes)<=set(FILES+('setup.html','web_setup.py','first_run.py','wifi_adopt.py','ssh_enroll.py','telemetry.py','ssh_collect.py',MARK,)),'Unexpected rollback file')
            require(all(not (root/n).is_symlink() for n in ('data','private','live')),'Unsafe path')
        else:
            with tempfile.TemporaryDirectory(dir=store) as tmp:
                repo=Path(tmp)
                sp.run(['git','clone','-q','--no-checkout','--single-branch','--branch','main',URL,tmp],check=True)
                target=git(repo,'rev-parse','HEAD').strip()
                print('GitHub main:',target)
                changes=plan(root,repo,target)
                if args.apply:
                    require(args.apply==target,'GitHub changed. Preview again.')
        print('Files:',', '.join(changes) or 'already current')
        if not args.apply and not args.rollback:
            print('Preview only. No service or deployment changes.')
            return
        if changes:
            transaction(root,changes,store)
            print('Verified services, new monitoring cycle and protected settings.')


if __name__=='__main__':
    main()

