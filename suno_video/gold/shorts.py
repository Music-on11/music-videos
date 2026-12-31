"""Three 9:16 Shorts for Into the Gold, cut on the bars from real club clips."""
import sys,os,subprocess
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,'/home/claude/gold')
from night import M,S,U,T,tone as tonef
A='/mnt/user-data/uploads/edff93fb-Into_the_Gold.mp3'; F=30
CX=dict(r0=.5,r1=.52,r2=.52,r3=.52,r4=.49,r5=.48,r6=.48,r7=.51,r8=.5,r9=.5,tt1=.55,tt4=.62,tt2=.6,tt3=.6,tt5=.4,cr1=.6,cr2=.35,cr5=.6,cr7=.4,cr8=.7,w5=.45,w6=.45,w1=.45,w3=.55,w7=.35,w4=.55,j1=.5,j2=.5,j5=.68,h1=.45,h2=.6,h3=.55,h4=.7,k2=.12,k9=.12,d1=.5,d7=.45,d2=.55,d4=.4,d9=.55,q1=.45,q2=.45,q3=.55,q4=.5,q5=.3)
G={'hands':',eq=gamma=1.3:contrast=1.15:saturation=1.4','dance':',eq=gamma=1.25:saturation=1.1','blue':',eq=gamma=1.25:contrast=1.1','girl':',eq=gamma=1.15'}
SH={
'1 Like You Do':([(25,41)],"w5|h2|r4|q3|h1 d2|cr5|w3|r6 q1|h4 d4|cr1 k2|w6 cr8|cr5|h2 tt2|q2|d2 w3|cr1",
 [(48.51,49.75,'NOBODY\\NMOVE ME',''),(49.78,51.6,'LIKE YOU DO',''),(56.0,57.4,'NOBODY\\NMOVE ME',''),(57.46,59.2,'LIKE YOU DO',''),(60.11,61.1,'I WAS FINE',''),(61.2,62.0,'I WAS FINE',''),(62.1,63.1,'I WAS FINE',''),(63.2,63.95,"'TIL YOU",''),(64.0,65.0,'NOBODY\\NMOVE ME',''),(65.1,66.9,'LIKE YOU DO',''),(67.8,69.2,'LIKE YOU DO',''),(71.6,72.9,'LIKE YOU',''),(75.4,76.8,'LIKE YOU DO','')]),
'2 Only Stay For One':([(7,21),(36,42)],"r1:2|h1|q4|d9:2|r3|w6|h4:2|r5|tt1|r9:2|cr5|h2 cr8|q3|d4 w3|cr1|r6",
 [(14.44,15.88,"I SAID I'D\\NONLY STAY",''),(15.9,17.6,'FOR ONE',''),(22.03,22.98,"I SAID\\NI'M NOT",''),(23.0,25.2,'THAT KIND\\NOF FUN',''),(29.57,30.95,"NOW IT'S\\NFOUR",''),(31.0,33.2,"AND I'M\\NSTILL HERE",''),(37.2,38.5,'SAYING\\NTHINGS',''),(38.52,39.95,'INTO\\NYOUR EAR',''),(71.6,73.0,'LIKE YOU',''),(75.4,76.9,'LIKE YOU DO','')]),
'3 Let It Go':([(55,62),(84,93)],"d9:2|r4|h3|q5|w3|h4|cr5|h2 k2|r6|cr1|q1 d4|tt2|cr8 w6|h1|r9",
 [(105.2,106.45,'I LET GO',''),(106.5,107.25,'LET IT GO',''),(107.3,108.35,'I LET GO',''),(108.4,109.1,'LET IT GO',''),(109.2,110.35,'ALL THAT PRIDE',''),(110.4,111.05,'LET IT GO',''),(111.1,112.15,'ALL THAT FEAR',''),(112.2,112.85,'LET IT GO',''),(112.9,113.8,'LET IT GO',''),(113.9,114.55,'LET IT GO',''),(114.6,115.7,'LET IT GO','')]),
}
def ts(t): return f'{int(t//3600)}:{int(t//60)%60:02d}:{t%60:05.2f}'
def make(name):
    rng,shots,caps=SH[name]; k=name[0]
    bars=[b for a,z in rng for b in range(a,z)]; edges=[0.]
    for b in bars: edges.append(edges[-1]+T(b+1)-T(b))
    def X(x): i=int(x); return edges[i]+(0 if i+1>=len(edges) else (x-i)*(edges[i+1]-edges[i]))
    pos=0.; seq=[]
    for bar in shots.split('|'):
        if ':' in bar: w,n=bar.split(':'); seq.append((pos,pos+int(n),w)); pos+=int(n)
        else:
            q=bar.split()
            for w in q: seq.append((pos,pos+1/len(q),w)); pos+=1/len(q)
    assert abs(pos-len(bars))<1e-6,(name,pos,len(bars))
    def job(i):
        a,z,m=seq[i]; n=round(X(z)*F)-round(X(a)*F); c,s0,s1,*_,sp,kd=M[m]
        if z-a>=2: sp=.62
        real=bars[int(a)]; tone=.12 if 36<=real<48 or real>=84 else .38 if 25<=real<36 else .62
        if c=='rain': tone=min(tone,.25)
        vf=f'crop=trunc(ih*9/32)*2:ih:(iw-ow)*{CX[m]}:0,setpts=(PTS-STARTPTS)/{sp}'+(',minterpolate=fps=30:mi_mode=blend' if sp<.75 else '')+f',fps={F},scale=1080:1920:flags=lanczos,setsar=1,unsharp=5:5:0.5'+G.get(c,'')+(',deflicker=size=25:mode=am' if c in('crowd','djb','djp') else '')+tonef(tone)+',format=yuv420p'
        o=f'seg/{k}_{i:02d}.mp4'
        subprocess.run(['ffmpeg','-v','error','-y','-ss',str(s0),'-t',str(n/F*sp+.4),'-i',U+S[c]+('-hd-ready.mp4' if 'mixkit' in S[c] else '_medium.mp4'),'-an','-vf',vf,'-frames:v',str(n),'-c:v','libx264','-preset','veryfast','-crf','16',o],check=True)
        g=int(subprocess.check_output(['ffprobe','-v','error','-select_streams','v','-count_packets','-show_entries','stream=nb_read_packets','-of','csv=p=0',o]).strip().strip(b','))
        return (m,n,g) if n!=g else None
    if '--sound' in sys.argv: bad=[]
    else:
     with ThreadPoolExecutor(3) as x: bad=[r for r in x.map(job,range(len(seq))) if r]
    open(f'{k}.txt','w').write(''.join(f"file 'seg/{k}_{i:02d}.mp4'\n" for i in range(len(seq))))
    L=edges[-1]; t0=T(rng[0][0])
    ev=[]
    for a,z,big,sm in caps:
        off=0
        for p,q in rng:
            if T(p)-.2<=a<T(q): a,z=max(0,off+a-T(p)),off+min(z,T(q))-T(p); break
            off+=T(q)-T(p)
        else: raise SystemExit(('caption outside',a,big))
        ev.append(f"Dialogue: 0,{ts(a)},{ts(z)},Big,,0,0,0,,{{\\fscx112\\fscy112\\t(0,110,\\fscx100\\fscy100)}}{big}"+(f"\\N{{\\fs84\\c&H4DCDFF&\\b900}}{sm}" if sm else ''))
    ev.append(f"Dialogue: 0,{ts(L-2.6)},{ts(L)},Tag,,0,0,0,,{{\\fad(200,0)}}FULL VIDEO ON THE CHANNEL")
    ev.append(f"Dialogue: 0,{ts(0)},{ts(3)},Tag,,0,0,0,,{{\\fad(0,250)}}INTO THE GOLD")
    open(f'{k}.ass','w').write("[Script Info]\nPlayResX: 1080\nPlayResY: 1920\n[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,OutlineColour,BackColour,Bold,Alignment,MarginL,MarginR,MarginV,BorderStyle,Outline,Shadow\nStyle: Big,Montserrat Black,176,&H00FFFFFF,&H00200018,&H80000000,0,2,90,90,560,1,7,3\nStyle: Tag,Montserrat Black,68,&H00FFFFFF,&H00200018,&H80000000,0,8,90,90,270,1,4,2\n[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"+'\n'.join(ev)+'\n')
    if not os.path.exists(A) or '--picture' in sys.argv:
        subprocess.run(['ffmpeg','-v','error','-y','-f','concat','-i',f'{k}.txt','-vf',f'ass={k}.ass','-c:v','libx264','-preset','medium','-crf','19','-maxrate','12M','-bufsize','18M','-pix_fmt','yuv420p','-an',f'pic{k}.mp4'],check=True)
    if not os.path.exists(A): return f'pic{k}.mp4',round(L,2),bad
    parts=''.join(f"[1:a]atrim={T(a)}:{T(z)},asetpts=PTS-STARTPTS,afade=in:d=0.004,afade=out:st={T(z)-T(a)-.004}:d=0.004[p{i}];" for i,(a,z) in enumerate(rng))
    au=parts+''.join(f'[p{i}]' for i in range(len(rng)))+f"concat=n={len(rng)}:v=0:a=1,afade=out:st={L-.4}:d=0.4[a]"
    out=f'Into the Gold - Short {name}.mp4'
    subprocess.run(['ffmpeg','-v','error','-y','-i',f'pic{k}.mp4','-i',A,'-filter_complex',au,'-map','0:v','-map','[a]','-c:v','copy','-c:a','aac','-b:a','320k','-ar','48000','-shortest','-movflags','+faststart',out],check=True)
    return out,round(L,2),bad
if __name__=='__main__':
    for n in SH:
        if not sys.argv[2:] or n[0] in sys.argv[2:]: print(make(n))
