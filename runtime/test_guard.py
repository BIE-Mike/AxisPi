from guard import *
r=dict(video='No frame',rtsp=401,vapix=401,model='test',authCode=200)
h={};events=[]
assert not allow_extra(h,r,1000)
update(h,r,1000,events.append)
assert allow_extra(h,r,1060)
assert not allow_extra(h,dict(r,loginDenied=True),1060)
h['extra']=1060
update(h,r,1060,events.append)
assert not allow_extra(h,r,1120)
update(h,r,1120,events.append)
assert h['watch'].startswith('Alert')
assert allow_extra(h,r,1360)
update(h,dict(r,image=True),1180,events.append)
assert h['watch']=='Healthy' and '180s' in events[-1]
for reason,t in [('Offline',dict(vapix='timeout',rtsp='timeout')),('Check account',dict(authCode=401,auth='Access denied'))]:
 x=dict(r,**t);update(h,x,1200,events.append);assert reason in h['watch'] and not allow_extra(h,x,2000)
print(events)
