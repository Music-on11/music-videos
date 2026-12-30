"""Cut real footage to a song's bars. usage: night.py [preview]"""
import json,subprocess,sys,os
from concurrent.futures import ThreadPoolExecutor
U='/mnt/user-data/uploads/'; FPS=30; END=231.72
d=[b['time_s'] for b in json.load(open('an.json'))['beats'] if b['bar_position']==1]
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
 'k1':('djp',1.8,1.05,.4,.5,1,0),'k2':('djp',2.9,1.2,.3,.7,1,0),'k3':('djp',5.4,1.05,.5,.4,1,0),'k4':('djp',7.2,1.05,.5,.4,1,0),
 'p1':('peak',.8,1.03,.5,.4,1,0),'p2':('peak',9.5,1.3,.45,.2,1,0),'p3':('peak',13.5,1.1,.5,.3,1,0),'p4':('peak',4.5,1.03,.5,.5,1,1),
 'a1':('ridge',1.5,1.02,.5,.5,1,0),'a2':('ridge',12,1.35,.55,.1,1,0),'m1':('matter',.4,1.03,.5,.4,1,0),'m2':('matter',5.5,1.5,.4,.1,1,0),
 'v1':('rocks',.5,1.03,.5,.5,1,0),'v2':('rocks',8,1.1,.6,.6,1,0),'o1':('fog',1.5,1.05,.4,.5,1,0),'n1':('falls',.2,1.03,.5,.5,1,0),'n2':('falls',2.8,1.4,.3,.4,1,0),
 'su':('sunset',5,1.1,.55,.4,1,0),'su2':('sunset',20,1.3,.6,.4,1,0),
}
P=[] ; b=0
def add(l,n):
    global b
    for w in l.split(): P.append((b,b+n,w)); b+=n
def bl(t):  # "a b|c" = bars split by |, words in a bar share it equally
    for bar in t.split('|'):
        w=bar.split(); add(bar,1/len(w))
def at(x): assert abs(b-x)<1e-6,(b,x)
add('p1 v1 o1 a1',2)                                             # mountains
bl('m1|f1|h1|p2|w1|ci|su'); at(15)
bl('tt1|r1|d2|a2|h3|k2|t2|f4 x1|cr5 j3'); at(24)
bl('cr1|h2|k3|x2 d3|cr2|w2|t5|j2|r7|f2 p3|k4|h4|cr4|x6 d4|tt3|t4'); at(40)
add('r5 m2',2); bl('v2|h1|f3|d2'); at(48)
add('f1 p4 a1 n1',2); bl('f2|w4|r6|m1|t3|d3|x4 a2|h3 f4|x1 k2|j3 cr5'); at(66)
bl('cr1|k3|h2 x2|cr4|t5|w1|j2 d4|cr2|tt2|k4|x5 h4|t1|cr5|f4 x6'); at(80)
add('r3 p3',2); bl('ci2|h1|cr1|k2|w2|t4|x4 d5|tt1'); at(92)
add('f5 v2 m2',2); bl('n2'); at(99)
bl('f2|d3|a2|t3|h3|r8|x1 w3|k2 f4|cr5 x4'); at(108)
bl('cr1|k3|cr4|x2 h2|t5|j2|cr2|w1 d2|p2|k4|h4|t4 x6'); at(120)
add('b3',2); P.append((122,len(d),'su2'))
def job(k):
    a,e,w=P[k]; n0=round(T(a)*FPS); n1=round(T(e)*FPS); n=n1-n0
    c,t,z,cx,cy,sp,fl=W[w]; out=f'seg2/{k:03d}.mp4'
    vf=f"scale=w='if(gte(iw/ih,16/9),-2,1920)':h='if(gte(iw/ih,16/9),1080,-2)',crop=1920:1080,crop=iw/{z}:ih/{z}:(iw-ow)*{cx}:(ih-oh)*{cy}" if z<1.31 else f"crop=trunc(min(iw\\,ih*16/9)/{z}/2)*2:trunc(min(ih\\,iw*9/16)/{z}/2)*2:(iw-ow)*{cx}:(ih-oh)*{cy}"
    vf+=(',hflip' if fl else '')+f',setpts=(PTS-STARTPTS)/{sp}'
    if sp<.75: vf+=',minterpolate=fps=30:mi_mode=blend'
    vf+=f',fps={FPS},scale=1920:1080:flags=lanczos,setsar=1'
    if c in('fw','town','bay'): vf+=',eq=contrast=1.12:brightness=0.02:saturation=1.3'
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
