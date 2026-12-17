"""Prepare the service user's fresh tree. Never import live site configuration."""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil

SOURCE = Path(__file__).resolve().parents[1] / 'runtime'


def network(value):
    ip = ipaddress.IPv4Address(value)
    if not any(ip in ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
        raise ValueError('Use a private LAN address')
    if int(ip) % 256 in (0,255):
        raise ValueError('Expected a host address')
    return str(ip).rsplit('.',1)[0] + '.'


def mac(value):
    result = value.replace(':','').replace('-','').upper()
    if not re.fullmatch('[0-9A-F]{12}',result) or int(result[:2],16)&1 or int(result,16)==0:
        raise ValueError('Expected a unicast MAC address')
    return result


def prepare(out, address, tablet=None):
    prefix = network(address)
    client = mac(tablet) if tablet else ''
    out.mkdir(mode=0o700)
    for d in ('data','private','live'):
        (out/d).mkdir(mode=0o700)
    files = [p for p in SOURCE.glob('*.py') if not p.name.startswith('test_')]
    files += [SOURCE/x for x in ('performance.html','setup.html','live/index.html','flows.json','settings.js','package.json','package-lock.json','campi-ipad.service')]
    for src in files:
        rel = src.relative_to(SOURCE)
        if src.name in ('flows.json','settings.js'):
            rel = Path('data')/rel
        s = src.read_text().replace('192.0.2.',prefix)
        if src.name=='ipad_live.py':
            s=s.replace("MAC='020000000017'",'MAC='+repr(client))
            if not client:
                s=s.replace('return ipaddress.ip_address(ip) in LAN', 'return bool(MAC) and ipaddress.ip_address(ip) in LAN')
        (out/rel).write_text(s)
    (out/'data/fleet.json').write_text('[]\n')
    (out/'data/installer').touch()
    (out/'data/controller-ip').write_text(address)
    shutil.copyfile(Path(__file__).with_name('enroll.py'),out/'enroll.py')


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument('destination',type=Path)
    parser.add_argument('address')
    parser.add_argument('tablet',nargs='?')

    args=parser.parse_args()
    prepare(args.destination,args.address,args.tablet)
