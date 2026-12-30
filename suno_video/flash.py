import subprocess,numpy as np
from night import P,T
r=subprocess.run('ffmpeg -v error -i night.mp4 -vf scale=32:18,format=gray -f rawvideo -',shell=True,capture_output=True).stdout
m=((np.frombuffer(r,np.uint8).reshape(-1,576)/255.)**2.2).mean(1)
ev=[];hi=lo=m[0];hd=0   # opposing luminance swings of 10%+
for i,v in enumerate(m):
    hi=max(hi,v);lo=min(lo,v)
    if hd<=0 and v-lo>=.1: ev.append(i);hd=1;hi=v;lo=v
    elif hd>=0 and hi-v>=.1: ev.append(i);hd=-1;hi=v;lo=v
    if hd==1: lo=v if v>=hi else lo
    if hd==-1: hi=v if v<=lo else hi
ev=np.array(ev);c=[((ev>=e)&(ev<e+30)).sum() for e in ev] or [0]
print('swings',len(ev),'max in 1s',max(c),'(limit 6) at',round(ev[int(np.argmax(c))]/30,1) if len(ev) else '-')
for e,n in zip(ev,c):
    if n>4: print('  ',round(e/30,1),n,[w for a,b,w in P if T(a)<=e/30+1/30<T(b)])
