"""Offline smoke test for deployment, address mapping and inline script policy."""
import base64, hashlib, json, pathlib, subprocess, sys, tempfile, re
root = pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    d = pathlib.Path(tmp)
    rows = json.loads((root/'runtime/fleet.example.json').read_text())
    for i,r in enumerate(rows):
        r.update(ip='10.0.0.'+str(200+i),mac='02AA0000000'+str(i))
    (d/'example.json').write_text(json.dumps(rows))
    build = d/'build'
    subprocess.run([sys.executable,root/'tools/render.py','10.0.0.0/24',d/'example.json','02AA00000009',build],check=True)
    assert json.loads((build/'data/fleet.json').read_text()) == rows
    assert '02AA00000009' in (build/'ipad_live.py').read_text()
    flow = (build/'data/flows.json').read_text()
    assert '10.0.0.201' in flow
    for n in json.loads(flow):
        if n['type']=='function':
            subprocess.run(['node','--check'], input='async function f(msg){'+n['func']+'}',text=True,check=True)
    for path in ['performance.html','live/index.html','setup.html']:
        script = re.search(r'<script>(.*?)</script>',(build/path).read_text(),re.S)[1]
        subprocess.run(['node','--check'], input=script,text=True,check=True)
        if path in ('performance.html','setup.html'):
            assert base64.b64encode(hashlib.sha256(script.encode()).digest()).decode() in flow
    print('PASS deployment, JavaScript and graph policy')
