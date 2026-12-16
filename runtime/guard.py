def update(h,r,now,log):
 ok=r.get('authCode')==200 and r.get('model') and r.get('image')
 if ok:
  if h.get('miss'):
   log('Recovered after %ds · %d failed checks'%(max(0,now-h['start']),h['miss']))
  h.update(miss=0,watch='Healthy')
  h.pop('start',None)
  return
 h.setdefault('start',now)
 h['miss']=h.get('miss',0)+1
 m=h['miss']
 if not any(isinstance(r.get(k),int) for k in ['vapix','rtsp']):
  reason='Offline · polling'
 elif r.get('auth')=='Access denied' or r.get('loginDenied'):
  reason='Check account'
 elif r['video']=='Needs setup':reason='Needs setup'
 elif r.get('image'):reason='VAPIX unavailable'
 else:reason='Stream unavailable'
 if m==1:log('First miss · '+reason)
 if m==3:log('Confirmed outage · '+reason)
 h['watch']=('Suspect' if m==1 else 'Retrying' if m==2 else 'Alert')+' · '+reason
 r['elapsed']=max(0,now-h['start'])

def allow_extra(h,r,now):
 return (h.get('miss',0)>=1 and now-h.get('extra',0)>=300
  and r.get('authCode')==200 and r.get('model') and r['video']=='No frame'
  and not r.get('loginDenied') and r.get('rtsp') in (200,401))
