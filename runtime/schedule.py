"""Rotate expensive checks and expire old results when a sweep falls behind."""
import json
import time

SIZE = 7


def batch(devices, path):
    if len(devices) <= SIZE:
        return devices, {}
    try:
        state = json.loads(path.read_text())
    except (FileNotFoundError, ValueError):
        state = {}
    offset = state.get('next', 0)
    if offset >= len(devices):
        offset = 0
    return dict(list(devices.items())[offset:offset+SIZE]), state


def merge(devices, state, rows, path):
    now = int(time.time())
    cycle = (len(devices)+SIZE-1)//SIZE
    old = state.get('cache', {})
    fresh = {r['ip']:r for r in rows}
    cache = {}
    result = []
    for ip, device in devices.items():
        identity = device['mac']
        if ip in fresh:
            row = fresh[ip]
            row['sampled'] = now
            cache[ip] = [identity, {k:v for k,v in row.items() if k != 'image'}]
        else:
            mac, row = old.get(ip, [None, {}])
            if mac != identity or now-row.get('sampled',0) > (cycle+1)*60:
                row = dict(state='Awaiting check', watch='Pending', video='Pending')
            row.update(ip=ip, camera=device['camera'], added=device.get('added',False),flip=device['flip'])
            cache[ip] = [identity, row]
        result.append(row)
    start = list(devices).index(rows[0]['ip'])
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(dict(next=(start+len(rows))%len(devices),cache=cache)))
    temp.replace(path)
    return result
