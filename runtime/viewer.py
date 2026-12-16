from pathlib import Path
import os,sys,json,io,base64,getpass
from urllib.parse import quote
root=Path(__file__).resolve().parent/'private'
def frame(ip,login):
 import av
 av.logging.set_level(av.logging.PANIC)
 url='rtsp://' + ':'.join(quote(s,safe='') for s in login)+'@'+ip+'/axis-media/media.amp'
 with av.open(url,options={'rtsp_transport':'tcp'},timeout=(6,8)) as stream:
  try:image=next(stream.decode(video=0)).to_image()
  except Exception as exc:raise RuntimeError('decode') from exc
  image.thumbnail((320,200))
  b=io.BytesIO()
  image.save(b,'JPEG',quality=68)
  return base64.b64encode(b.getvalue()).decode()
if __name__=='__main__':
 os.umask(0o077)
 if len(sys.argv)>1:
  ip=sys.argv[1]
  try:print(frame(ip,json.loads((root/ip).read_text())))
  except Exception:sys.exit(1)
 else:
  print('AXIS viewer setup | Use a viewer account only. Credentials stay on this Pi.')
  def ask(prompt):
   try:return input(prompt).strip()
   except (EOFError,KeyboardInterrupt):sys.exit('Cancelled')
  while True:
   choice=ask('1/3 Camera number 200-206, all for shared login, or q to quit: ').lower()
   if choice=='q':sys.exit('Cancelled')
   if choice=='all' or choice in [str(i) for i in range(200,207)]:break
   print('Enter all or a number from 200 to 206. Username comes next.')
  ids=list(range(200,207)) if choice=='all' else [int(choice)]
  user=ask('2/3 Viewer username: ')
  if not user:sys.exit('Cancelled')
  admin=user.lower()=='root'
  if admin:
   print('Root is diagnostic only. Testing one camera without saving the password.')
   ids=ids[:1]
  pwd=getpass.getpass('3/3 Viewer password (hidden): ')
  if not user or not pwd:sys.exit('Cancelled')
  for n in ids:
   ip='192.0.2.'+str(n)
   try:frame(ip,[user,pwd])
   except Exception as exc:
    kind=type(exc).__name__
    reason={'HTTPUnauthorizedError':'401: camera rejected authentication','HTTPForbiddenError':'403: stream access denied','HTTPBadRequestError':'400: stream request rejected','HTTPNotFoundError':'404: stream not found','TimeoutError':'Stream timed out','ConnectionRefusedError':'Connection refused','ExitError':'Stream deadline exceeded'}.get(kind,'Stream open failed: '+kind)
    if isinstance(exc,RuntimeError) and exc.__cause__:reason='Stream opened but frame conversion failed: '+type(exc.__cause__).__name__
    print(ip,reason,'Login not saved.')
    if n==ids[0]:break
    continue
   if admin:
    print(ip,'Frame verified. Root credentials were not saved.')
    break
   tmp=root/(ip+'.new')
   tmp.write_text(json.dumps([user,pwd]))
   tmp.replace(root/ip)
   print(ip,'Video verified. Login saved.')
