import re, ipaddress, pathlib, fleet
profile=fleet.db.parent/'ssh-enroll'/'wifi.profile'

def build(r):
    mac=r['mac']
    ip=ipaddress.IPv4Address(r['ip'])
    if not fleet.local(str(ip)) or not re.fullmatch('[A-F0-9]{12}',mac):
        raise ValueError()
    lan=ipaddress.IPv4Network(fleet.prefix+'0/24')
    if profile.stat().st_mode & 0o077: raise ValueError()
    import json
    cfg=json.loads(profile.read_text())
    gateway=str(ipaddress.IPv4Address(cfg['gateway']))
    if not fleet.local(gateway) or str(ip) in (gateway,cfg['controller']): raise ValueError()
    raw=fields(cfg['ssid'],cfg['password'])
    expected=':'.join(mac[i:i+2] for i in range(0,12,2))
    return f"""set -e
umask 077
cd /etc/conf.d
grep -i '^MAC={expected}$' mac >/dev/null
grep '^INTERFACEMODE=auto$' interface_select >/dev/null
grep '^SYSTEMDEVICE="eth1"$' net.eth1 >/dev/null
grep '^TYPE="802.11"$' net.eth1 >/dev/null
grep '^INET_ENABLED="yes"$' net.eth1 >/dev/null
grep '^BOOTPROTO="dhcp"$' net.eth0 >/dev/null
grep '^eth0[[:space:]]' /proc/net/route >/dev/null
test -f wlan.eth1 && test ! -L wlan.eth1 || exit 1
test ! -L net.eth1
d=$(mktemp -d /etc/conf.d/.axispi.XXXXXX)
trap 'rm -f "$d/wlan" "$d/net"; rmdir "$d"' EXIT
sed -e '/^ESSID=/d' -e '/^BSSID=/d' -e '/^MODE=/d' -e '/^WPAENABLED=/d' -e '/^WPAMETHOD=/d' -e '/^WPAGENERATIONMETHOD=/d' -e '/^WPAPASSPHRASE=/d' -e '/^WPAKEY=/d' -e '/^USEWEP=/d' -e '/^WPA_ENTERPRISE_ENABLED=/d' wlan.eth1 > "$d/wlan"
cat >> "$d/wlan" <<'END_PROFILE'
{raw}
END_PROFILE
sed -e 's/^BOOTPROTO=.*/BOOTPROTO="none"/' -e 's/^IP=.*/IP="{ip}"/' -e 's/^NETMASK=.*/NETMASK="{lan.netmask}"/' -e 's/^BROADCAST=.*/BROADCAST="{lan.broadcast_address}"/' -e 's/^GATEWAY=.*/GATEWAY="{gateway}"/' net.eth1 > "$d/net"
grep '^IP="{ip}"$' "$d/net" >/dev/null
grep '^BOOTPROTO="none"$' "$d/net" >/dev/null
grep '^GATEWAY="{gateway}"$' "$d/net" >/dev/null
grep '^NETMASK="255.255.255.0"$' "$d/net" >/dev/null
chmod 644 "$d/net"
chmod 600 "$d/wlan"
if cmp "$d/wlan" wlan.eth1 >/dev/null && cmp "$d/net" net.eth1 >/dev/null; then echo verified; exit 0; fi
backup=/root/.axispi-wifi-before
mkdir -p "$backup"
test -f "$backup/wlan.eth1" || cp -p wlan.eth1 "$backup/"
test -f "$backup/net.eth1" || cp -p net.eth1 "$backup/"
cp -p net.eth1 "$d/old"
mv "$d/net" net.eth1
if ! mv "$d/wlan" wlan.eth1; then mv "$d/old" net.eth1; exit 1; fi
rm -f "$d/old"
sync
echo verified
"""

def apply(client,r):
    data=build(r).encode()
    stdin,out,err=client.exec_command('/bin/sh -s',timeout=15)
    stdin.write(data)
    stdin.flush()
    stdin.channel.shutdown_write()
    if out.read(256).strip()!=b'verified' or out.channel.recv_exit_status()!=0:
        raise ValueError()


def fields(ssid,password):
    if not (1<=len(ssid.encode())<=32 and 8<=len(password)<=63 and password.isascii()):
        raise ValueError('Check SSID and WPA passphrase length')
    if not (ssid+password).isprintable() or "'" in ssid+password:
        raise ValueError('Legacy cameras require printable values without single quotes')
    vals=dict(ESSID=ssid,BSSID='',MODE='managed',USEWEP='no',WPAENABLED='yes',
              WPAMETHOD='WPA-PSK',WPAGENERATIONMETHOD='psk-phrase',
              WPAPASSPHRASE=password,WPAKEY='',WPA_ENTERPRISE_ENABLED='no')
    return chr(10).join(f"{k}='{v}'" for k,v in vals.items())
