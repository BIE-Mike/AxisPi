"""Build a fresh private deployment tree outside the source checkout."""
import argparse, ipaddress, pathlib, shutil, json, re, os
root = pathlib.Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('network', type=ipaddress.ip_network)
p.add_argument('inventory', type=pathlib.Path)
p.add_argument('ipad', help='Wi-Fi MAC for the intended client, 12 hex digits')
p.add_argument('output', type=pathlib.Path)
a = p.parse_args()
out = a.output.resolve()
if root in out.parents or out == root or out.exists():
    p.error('choose a new directory outside this repository')
if a.network.prefixlen != 24 or a.network.version != 4 or not any(a.network.subnet_of(ipaddress.ip_network(x)) for x in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
    p.error('use a private IPv4 /24')
rows = json.loads(a.inventory.read_text())
if len(rows) != 7: p.error('expected seven slots in address order')
macs = [r['mac'] for r in rows] + [a.ipad]
if len(set(macs)) != 8 or any(not re.fullmatch('[0-9A-F]{12}', m) or int(m[:2],16)&1 or m.startswith('0200000000') for m in macs):
    p.error('supply unique uppercase unicast hardware IDs, without separators')
for i,r in enumerate(rows):
    if r['ip'] != str(a.network[200+i]) or not re.fullmatch('[A-Za-z0-9 _-]{1,40}',r['camera']) or type(r['flip']) is not bool or set(r) != {'camera','ip','mac','flip'}:
        p.error('invalid inventory row '+str(i+1))
os.umask(0o077)
out.mkdir()
for d in ('private','data','live','tools'): (out/d).mkdir()
def colon(m): return ':'.join(re.findall('..',m)).lower()
for f in [*(root/'runtime').glob('*'),root/'runtime/live/index.html',root/'tools/collect.py']:
    if not f.is_file() or f.suffix not in ('.service','.timer','.py','.html','.js','.json') or f.name.startswith('test_') or f.name=='fleet.example.json': continue
    path = out / ('tools' if f.name=='collect.py' else 'live' if f.name=='index.html' else 'data' if f.name in ('flows.json','settings.js') else '') / f.name
    s = f.read_text().replace('192.0.2.',str(a.network.network_address)[:-1])
    for i,m in enumerate(macs):
        old = '0200000000%02d' % (10+i)
        if i == 6: continue  # leave replacement wizard bound to a synthetic spare
        s = s.replace(old,m).replace(colon(old),colon(m))
    path.write_text(s)
(out/'data/fleet.json').write_text(json.dumps(rows,indent=2))
print('Rendered without credentials:',out)
