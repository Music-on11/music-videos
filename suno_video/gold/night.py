"""Cut real footage to a song's bars. usage: night.py [preview]"""
import json,subprocess,sys,os
from concurrent.futures import ThreadPoolExecutor
U='/mnt/user-data/uploads/'; FPS=30; END=215.0
_b=[b['time_s'] for b in json.load(open('/home/claude/gold/an.json'))['beats']]; d=_b[::4]
d[0]=0.0
def T(b):
    i=int(b); 
    if i>=len(d): return END
    n=d[i+1] if i+1<len(d) else END
    return d[i]+(b-i)*(n-d[i])
S=dict(gold='9d385ce8-186070-876973719',splash='f08a10c5-183960-872226574',sunsea='0b6f2a5c-383541',palm='15ef72ba-363-136081785',city='0224a4ed-14385-256955049',
 rain='20cecb5e-5278-182817488',fire='e2401bd8-162821-826740506',dance='49029e5c-15936-267503910',fw='2bada177-694-138408488',town='326677',bay='225661',
 tt='457328f5-mixkit-dj-turntable-830',crowd='8801b9cf-mixkit-people-dancing-at-a-night-club-4344',blue='2dd01d00-mixkit-woman-dancing-alone-in-the-club-332',
 djb='77579865-mixkit-dj-at-a-nightclub-mixing-music-832',girl='80e26204-mixkit-girl-dancing-in-nightclub-302',djp='6042bd4f-mixkit-dj-playing-music-at-a-nightclub-831',peak='1ff2d13b-277097',ridge='6736bd92-22512-328261507',matter='f10b62ce-270940',rocks='223244',fog='170b9e3d-34608-402679728',falls='cc6e15b1-28707-371213524',sunset='9e323a64-41752-430090759',shore='227567')
# windows: name -> (clip, start, zoom, cx, cy, speed, flip)
W={
 'g1':('gold',2,1,.5,.5,.8,0),'g2':('gold',14,1.15,.6,.4,.8,0),'g3':('gold',19,1,.5,.5,.8,1),
 's1':('splash',9.5,1,.5,.5,.9,0),'s2':('splash',15,1,.5,.5,.9,1),'s3':('splash',3,1.1,.5,.5,.9,0),
 'ss':('sunsea',1,1,.5,.5,1,0),'ss2':('sunsea',5.5,1.25,.55,.5,1,0),'pa':('palm',5,1.1,.6,.5,1,0),'ci':('city',.1,1.05,.5,.6,1,0),'ci2':('city',.6,1.6,.55,.62,1,0),
 'r1':('rain',8.4,1,.5,.5,1,0),'r2':('rain',13.5,1,.5,.5,1,0),'r3':('rain',18,1.1,.5,.5,1,0),'r4':('rain',24,1.35,.42,.35,1,0),'r5':('rain',28,1,.5,.5,1,0),
 'r6':('rain',33,1.35,.4,.3,1,0),'r7':('rain',40,1.2,.45,.4,1,0),'r8':('rain',44,1.45,.4,.95,1,0),'r9':('rain',49,1.35,.42,.3,1,0),'r10':('rain',54,1,.5,.5,1,0),
 'f1':('fire',2,1.05,.6,.7,1,0),'f2':('fire',9,2.2,.82,.72,1,0),'f3':('fire',17,1.5,.7,.6,1,0),'f4':('fire',25,2.6,.82,.62,1,0),'f5':('fire',33,1.2,.6,.6,1,0),
 'd1':('dance',.1,1.05,.5,.4,.8,0),'d2':('dance',2.2,1.05,.5,.4,.8,0),'d3':('dance',3.2,1.05,.5,.4,.8,0),'d4':('dance',4.4,1.05,.5,.4,.8,1),'d5':('dance',.8,1.3,.6,.5,.8,1),
 'x1':('fw',3.0,1.3,.6,.4,1,0),'x2':('fw',10.3,1.3,.5,.4,1,0),'x3':('fw',5.5,1.3,.45,.3,1,0),'x4':('fw',13.0,1.5,.5,.5,1,0),'x5':('fw',8.0,1.5,.35,.35,1,1),'x6':('fw',11.6,1.2,.5,.5,1,0),
 't1':('town',.2,1.2,.4,.2,1,0),'t2':('town',2.4,1.5,.4,.1,1,0),'t3':('town',6.2,1.3,.4,.15,1,0),'t4':('town',10.6,1.4,.6,.35,1,0),'t5':('town',12.8,1.2,.6,.3,1,0),'t6':('town',14.6,1.6,.7,.3,1,0),
 'b1':('bay',5,1.9,.5,.45,1,0),'b2':('bay',14.5,2.1,.5,.45,1,0),'b3':('bay',33.2,1.9,.72,.4,1,0),
 'tt1':('tt',.5,1.05,.4,.5,1,0),'tt2':('tt',4.6,1.3,.5,.4,1,0),'tt3':('tt',8.5,1.05,.5,.5,1,0),
 'cr1':('crowd',.2,1,.5,.5,1,0),'cr2':('crowd',3.2,1,.5,.5,1,0),'cr3':('crowd',7.9,1.2,.5,1,1,0),'cr4':('crowd',3.3,1.2,.5,.8,1,1),'cr5':('crowd',4.9,1.3,.5,.8,1,0),'cr6':('crowd',11.25,1.25,.5,1,.9,1),
 'w1':('blue',3.3,1.05,.5,.4,.85,0),'w2':('blue',4.95,1.05,.4,.4,.85,0),'w3':('blue',6.3,1,.5,.5,.85,0),'w4':('blue',9.2,1.05,.6,.4,.85,0),
 'j1':('djb',3.55,1.05,.5,.4,1,0),'j2':('djb',6.25,1.05,.5,.4,.85,0),'j3':('djb',4.4,1.3,.7,.2,.75,1),
 'h1':('girl',5.0,1.05,.5,.4,.9,0),'h2':('girl',6.8,1.05,.6,.4,.9,0),'h3':('girl',8.5,1.05,.5,.4,.9,0),'h4':('girl',11.3,1.1,.6,.4,.9,0),
 'k1':('djp',1.8,1.05,.4,.5,1,0),'k2':('djp',1.3,2.5,1.2,.1,.7,.55,'dj'),'k3':('djp',5.4,1.05,.5,.4,1,0),'k4':('djp',7.2,1.05,.5,.4,1,0),
 'p1':('peak',.8,1.03,.5,.4,1,0),'p2':('peak',9.5,1.3,.45,.2,1,0),'p3':('peak',13.5,1.1,.5,.3,1,0),'p4':('peak',4.5,1.03,.5,.5,1,1),
 'a1':('ridge',1.5,1.02,.5,.5,1,0),'a2':('ridge',12,1.35,.55,.1,1,0),'m1':('matter',.4,1.03,.5,.4,1,0),'m2':('matter',5.5,1.5,.4,.1,1,0),
 'v1':('rocks',.5,1.03,.5,.5,1,0),'v2':('rocks',8,1.1,.6,.6,1,0),'o1':('fog',1.5,1.05,.4,.5,1,0),'n1':('falls',.2,1.03,.5,.5,1,0),'n2':('falls',2.8,1.4,.3,.4,1,0),
 'su':('sunset',5,1.1,.55,.4,1,0),'su2':('sunset',20,1.3,.6,.4,1,0),
}
P=[]; b=0
S['hands']='dd849c66-'+__import__('glob').glob(U+'dd849c66*')[0].split('dd849c66-')[1][:-len('_medium.mp4')]
# source moments: name -> clip, start, last safe second, zoom, cx, cy, speed, kind
M={
'tt1':('tt',.3,4.4,1.05,.4,.5,1,'dj'),'tt4':('tt',2.4,6.2,1.6,.35,.45,1,'dj'),'tt2':('tt',4.6,8.4,1.25,.55,.4,1,'dj'),'tt3':('tt',8.2,12,1.05,.5,.5,1,'dj'),'tt5':('tt',6.4,10.2,1.7,.8,.35,1,'dj'),
'cr1':('crowd',.2,2.4,1,.5,.5,1,'crowd'),'cr2':('crowd',2.7,5.2,1,.5,.5,1,'crowd'),'cr5':('crowd',4.8,7.2,1.35,.45,.9,1,'crowd'),'cr7':('crowd',4.8,7.2,1.7,.25,.95,1,'crowd'),'cr8':('crowd',.6,2.9,1.6,.75,.95,1,'crowd'),
'w5':('blue',.1,2.4,1.05,.4,.4,.85,'girl'),'w6':('blue',1.6,3.6,1.2,.5,.4,.85,'girl'),'w1':('blue',3.3,5.2,1.05,.5,.4,.85,'girl'),'w3':('blue',6.2,8.0,1,.5,.5,.85,'girl'),'w7':('blue',7.8,9.6,1.05,.6,.4,.85,'girl'),'w4':('blue',9.7,12.1,1.05,.6,.4,.85,'girl'),
'j1':('djb',3.55,5.5,1.05,.5,.4,1,'dj'),'j5':('djb',9.4,11,1.2,.6,.3,.8,'dj'),
'g0':('girl',.8,2.6,1.05,.5,.4,.9,'girl'),'g5':('girl',2.6,4.5,1.05,.5,.4,.9,'girl'),'h1':('girl',5.7,7.4,1.05,.5,.4,.9,'girl'),'h2':('girl',6.8,8.5,1.05,.6,.4,.9,'girl'),'h3':('girl',8.5,10.4,1.05,.5,.4,.9,'girl'),'h4':('girl',11.05,13.4,1.1,.6,.4,.9,'girl'),
'k2':('djp',1.3,2.5,1.2,.1,.7,.55,'dj'),'k9':('djp',3.6,4.75,1.5,.1,1,.6,'dj'),
'd1':('dance',.1,2.0,1.05,.5,.4,.8,'girl'),'d7':('dance',1.0,2.9,1.35,.5,.3,.8,'girl'),'d2':('dance',2.5,4.3,1.05,.5,.4,.8,'girl'),'d4':('dance',4.2,6.3,1.05,.5,.4,.8,'girl'),
'q1':('hands',.1,2.0,1.05,.4,.4,1,'crowd'),'q2':('hands',2.0,3.95,1.05,.4,.4,1,'crowd'),'q3':('hands',3.9,5.9,1.05,.4,.4,1,'crowd'),'q4':('hands',1.0,3.2,1.5,.3,.3,.9,'crowd'),'q5':('hands',3.0,5.4,1.5,.5,.4,.9,'crowd'),
}
M.update({'k0':('djp',5.35,7.0,2.1,.05,1,.42,'dj'),'kd':('djp',5.4,6.8,2.0,.1,1,.7,'dj'),'ke':('djp',1.3,2.5,1.9,.05,.9,.55,'dj'),'d9':('dance',2.5,5.2,1.1,.5,.4,.62,'slow'),'h9':('girl',8.5,11.0,1.2,.6,.3,.62,'slow'),'t9':('tt',2.0,4.6,1.35,.35,.5,.62,'dj')})
M.update({f'r{n}':('rain',a,z,zm,x,y,1,'rain') for n,(a,z,zm,x,y) in enumerate([(8,12.4,1,.5,.5),(12.5,17,1,.5,.5),(17,21.3,1.1,.45,.5),(24,28,1.4,.42,.3),(28,32,1,.5,.5),(33,37,1.45,.38,.25),(37,41,1.15,.42,.4),(41,45,1.5,.45,.3),(45,49,1.05,.5,.5),(49.5,53.5,1.4,.42,.3)])})
W['street']=('rain',.2,1,.5,.5,1,0)
used={m:0 for m in M}; last={m:-99 for m in M}; rec=[]; made=0
def put(n,w): 
    global b
    P.append((b,b+n,w)); b+=n
def pick(n,kind=None):
    """longest-unseen moment that is long enough and not from the last two clips"""
    global made
    dur=T(b+n)-T(b)
    ok=[m for m,(c,s0,s1,z,x,y,sp,kd) in M.items() if (s1-s0)>=dur*(sp if n<2 or c=='rain' else min(sp,.62))-.12 and c not in rec[-2:] and (kd==kind or (kd=='slow' and n>=2 and kind=='girl'))]
    assert ok,(b,n,kind,rec[-2:])
    same=lambda m: max(last[q] for q in M if M[q][0]==M[m][0])
    m=min(ok,key=lambda q:(used[q],same(q),last[q]))
    c,s0,s1,z,x,y,sp,kd=M[m]
    if n>=2 and c!='rain': sp=min(sp,.62)
    u=used[m]; fl=u%2 if c not in('tt','crowd','rain') else 0; z=z*(1.18 if u%2 else 1)
    nm=f'{m}_{u}_{n}'; W[nm]=(c,s0,z,x,y,sp,fl); used[m]+=1; last[m]=made; made+=1; rec.append(c); put(n,nm)
def bl(t):   # each word one bar; "x+y" = two half-bar shots; c d g = crowd, dj, dancer
    K=dict(c='crowd',d='dj',g='girl',r='rain')
    for w in t.split():
        q=w.split('+'); [pick(1/len(q),K[k]) for k in q]
def at(x): assert abs(b-x)<1e-6,(b,x)
def two(t):  # each letter a two-bar shot
    K=dict(c='crowd',d='dj',g='girl',r='rain'); [pick(2,K[k]) for k in t.split()]
put(2,'ci'); put(2,'street'); two('d'); bl('g'); at(7)
two('g r'); bl('g d'); two('r g'); bl('c g'); two('r'); at(21)          # "I said I'd only stay for one"
bl('g d c g'); at(25)
bl('g c g r d g c g+c r d+g c+d'); at(36)                               # "Nobody move me like you do"
bl('c d g+c g c+g d c r g+d c g d+c'); at(48)
two('g r'); bl('g d r'); at(55)
two('c g r'); bl('c g c+g d+c'); at(65)                                 # "I let go"
bl('g c r g d c g+c g r d+g c+d'); at(76)
bl('c g+d c g d c+g r c g+c d g c+g d c g r c+d g d+g c'); at(96)
two('r g'); at(100); bl('c g d r g c d g'); at(108)
two('r'); W['end']=('rain',54,1,.5,.5,1,0); P.append((110,len(d),'end'))
def gold(k):
    """how strongly the picture is toned to gold: verses most, drops keep the club colours"""
    a,_,w=P[k]; c=W[w][0]
    g=.12 if 36<=a<48 or 76<=a<96 else .4 if 25<=a<36 or 65<=a<76 else .62
    return min(g,.25) if c=='rain' else g
TONE="split[_a][_b];[_b]hue=s=0,format=gbrp,curves=r='0/0.03 0.25/0.5 0.6/0.92 1/1':g='0/0.01 0.25/0.31 0.6/0.7 1/0.95':b='0/0.02 0.4/0.12 1/0.6'[_g];[_a][_g]blend=all_mode=normal:all_opacity=%.2f"
def tone(g): return (',eq=gamma=1.3:contrast=1.06' if g>.3 else ',eq=gamma=1.08')+',format=gbrp,'+TONE%(1-g)
def job(k):
    a,e,w=P[k]; n0=round(T(a)*FPS); n1=round(T(e)*FPS); n=n1-n0
    c,t,z,cx,cy,sp,fl=W[w]; out=f'seg2/{k:03d}.mp4'
    vf=f"scale=w='if(gte(iw/ih,16/9),-2,1920)':h='if(gte(iw/ih,16/9),1080,-2)',crop=1920:1080,crop=iw/{z}:ih/{z}:(iw-ow)*{cx}:(ih-oh)*{cy}" if z<1.31 else f"crop=trunc(min(iw\\,ih*16/9)/{z}/2)*2:trunc(min(ih\\,iw*9/16)/{z}/2)*2:(iw-ow)*{cx}:(ih-oh)*{cy}"
    vf+=(',hflip' if fl else '')+f',setpts=(PTS-STARTPTS)/{sp}'
    if sp<.75: vf+=',minterpolate=fps=30:mi_mode=blend'
    vf+=f',fps={FPS},scale=1920:1080:flags=lanczos,setsar=1'
    if c in('hands','dance','blue','girl'): vf+={'hands':',eq=gamma=1.3:contrast=1.15:saturation=1.4','dance':',eq=gamma=1.25:saturation=1.1','blue':',eq=gamma=1.2:contrast=1.12','girl':',eq=gamma=1.15'}[c]
    if c in('crowd','djb','djp'): vf+=',deflicker=size=25:mode=am'
    if c in('fw','town','bay'): vf+=',eq=contrast=1.12:brightness=0.02:saturation=1.3'
    vf+=tone(gold(k))+',format=yuv420p'
    if k==0: vf+=',fade=in:0:20'
    if k==len(P)-1: vf+=f',fade=out:{n-75}:75'
    subprocess.run(['ffmpeg','-v','error','-y','-ss',str(t),'-t',str(n/FPS*sp+.4),'-i',U+S[c]+('-hd-ready.mp4' if 'mixkit' in S[c] else '_medium.mp4'),'-an','-vf',vf+',format=yuv420p','-frames:v',str(n),'-c:v','libx264','-preset','veryfast','-crf','22','-maxrate','5M','-bufsize','9M','-video_track_timescale','15360','-threads','1','seg2/t%03d.mp4'%k],check=True)
    os.rename('seg2/t%03d.mp4'%k,out)
    g=int(subprocess.check_output(['ffprobe','-v','error','-select_streams','v','-count_packets','-show_entries','stream=nb_read_packets','-of','csv=p=0',out]).strip().strip(b','))
    return k,w,n,g
if __name__=='__main__':
    ks=[int(x) for x in sys.argv[1:]] or range(len(P))
    with ThreadPoolExecutor(3) as x: r=list(x.map(job,ks))
    print(len(P),'shots; short:',[q for q in r if q[2]!=q[3]])
    if len(sys.argv)==1:
        open('list.txt','w').write(''.join(f"file 'seg2/{k:03d}.mp4'\n" for k in range(len(P))))
        subprocess.run('ffmpeg -v error -y -f concat -i list.txt -c copy -movflags +faststart night.mp4',shell=True,check=True)
