"""Manually enroll a camera on the controller LAN."""
import getpass
import ipaddress
import socket
import sys
import os
import inventory as inv


def main():
    os.umask(0o077)
    ip=str(ipaddress.IPv4Address(input('Camera IPv4 address: ').strip()))
    if not inv.local(ip):
        sys.exit('Use a camera on the configured LAN.')
    name=input('Unique camera name: ').strip()
    with socket.create_connection((ip,80),timeout=4):
        pass
    mac=inv.neighbor(ip)
    if not mac:
        sys.exit('No local MAC found. Check the network interface.')
    print('Camera',ip,'reports',mac)
    check=input('Enter the MAC from the device or trusted inventory to confirm: ')
    if check.replace(':','').replace('-','').upper()!=mac:
        sys.exit('Identity mismatch. No changes.')
    inv.cache[mac]=dict(ip=ip,mac=mac,ok=True)
    password=getpass.getpass('Existing axispi viewer password for '+ip+' (hidden): ')
    result=inv.adopt(dict(ip=ip,mac=mac,slot='new',name=name,ticket=inv.token,
                          confirmed='yes',password=password))
    if not result.startswith('Adopted'):
        sys.exit(result)
    print(result)


if __name__=='__main__':
    try:
        main()
    except (ValueError,OSError) as error:
        sys.exit(str(error))
