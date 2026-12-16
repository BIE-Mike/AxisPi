from pathlib import Path
import os,sys,json,io,base64,getpass
from urllib.parse import quote
root=Path(__file__).resolve().parent/'private'
def frame(ip,login):
 import av
 av.logging.set_level(av.logging.PANIC)
 url='rtsp://' + ':'.join(quote(s,safe='') for s in login)+'@'+ip+'/axis-media/media.amp'
 if ip=='192.0.2.201' and not (root.parent/'data/installer').exists():
  url+='?resolution=640x360&fps=5&audio=0'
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
  try:print(frame(ip,json.loads(Path(sys.argv[2]).read_text())))
  except Exception as ex:
   if type(ex).__name__ in ('HTTPUnauthorizedError','HTTPForbiddenError'):print('DENIED')
   else:print('decode '+type(ex.__cause__).__name__ if ex.__cause__ else 'open '+type(ex).__name__)
