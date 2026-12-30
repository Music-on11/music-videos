"""Three 9:16 Shorts for Take Me Higher Still, cut on the bars from real club clips."""
import sys,os,subprocess
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,'/home/claude/club')
from night import M,S,U,T
A='/mnt/user-data/uploads/1fe5adec-Take_Me_Higher_Still_Balkan_Tech_House_Mix.mp3'; F=30
CX=dict(tt1=.55,tt4=.62,tt2=.6,tt3=.6,tt5=.4,cr1=.6,cr2=.35,cr5=.6,cr7=.4,cr8=.7,w5=.45,w6=.45,w1=.45,w3=.55,w7=.35,w4=.55,j1=.5,j2=.5,j5=.68,h1=.45,h2=.6,h3=.55,h4=.7,k2=.12,k9=.12,d1=.5,d7=.45,d2=.55,d4=.4,d9=.55,q1=.45,q2=.45,q3=.55,q4=.5,q5=.3)
G={'hands':',eq=gamma=1.3:contrast=1.15:saturation=1.4','dance':',eq=gamma=1.25:saturation=1.1','blue':',eq=gamma=1.25:contrast=1.1','girl':',eq=gamma=1.15'}
SH={ # name: (bar ranges, shots, captions(start,end,big,small))
'1 The Drop':([(105,120)],"h2|tt4|w6 q2|cr8|d2|k2 q1|j5|h1 tt1|cr1|d4|w3 cr7|tt2|q3 h4|j1|cr5 w4",
 [(199.30,199.56,'HEJ!',''),(199.56,203.5,'LIFT ME UP',''),(206.91,208.9,'LIFT ME UP',''),(210.43,212.7,'HIGHER STILL',''),(214.34,216.6,'HIGHER STILL','')]),
'2 Hej Hej Hej':([(66,80)],"q3 d4|cr7 q1|cr5|k9|h1|tt2 w3|d2|cr1|q2 tt5|j1|h4|tt4 d7|cr8|h2 w4",
 [(122.78,123.15,'HEJ!',''),(123.17,123.6,'HEJ!',''),(123.65,124.2,'HEJ!',''),(125.02,125.45,'HEJ!',''),(125.47,127.1,'LIFT ME UP',''),(127.13,127.8,'HEJ!',''),(129.21,130.8,'HIGHER STILL',''),(130.84,131.5,'HEJ!',''),(132.91,134.6,'LIFT ME UP',''),(134.62,135.3,'HEJ!',''),(136.65,138.6,'HIGHER STILL','')]),
'3 Digni Me Visoko':([(92,100),(84,92)],"d9:2|h4:2|w6|q4|h3|q5|cr5|k9|w3 h1|tt5|d4|cr1|j5 q2|cr8",
 [(171.0,173.4,'OJ, DIGNI ME','lift me up'),(173.54,175.6,'DIGNI ME','lift me up'),(177.41,179.4,'VISOKO','up high'),(181.08,183.3,'VISOKO','up high'),(183.44,184.2,'HEJ!',''),(184.87,185.25,'HEJ!',''),(185.28,185.66,'HEJ!','')])}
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
        vf=f'crop=trunc(ih*9/32)*2:ih:(iw-ow)*{CX[m]}:0,setpts=(PTS-STARTPTS)/{sp}'+(',minterpolate=fps=30:mi_mode=blend' if sp<.75 else '')+f',fps={F},scale=1080:1920:flags=lanczos,setsar=1,unsharp=5:5:0.5'+G.get(c,'')+(',deflicker=size=25:mode=am' if c in('crowd','djb','djp') else '')+',format=yuv420p'
        o=f'seg/{k}_{i:02d}.mp4'
        subprocess.run(['ffmpeg','-v','error','-y','-ss',str(s0),'-t',str(n/F*sp+.4),'-i',U+S[c]+('-hd-ready.mp4' if 'mixkit' in S[c] else '_medium.mp4'),'-an','-vf',vf,'-frames:v',str(n),'-c:v','libx264','-preset','veryfast','-crf','16',o],check=True)
        g=int(subprocess.check_output(['ffprobe','-v','error','-select_streams','v','-count_packets','-show_entries','stream=nb_read_packets','-of','csv=p=0',o]).strip().strip(b','))
        return (m,n,g) if n!=g else None
    with ThreadPoolExecutor(3) as x: bad=[r for r in x.map(job,range(len(seq))) if r]
    open(f'{k}.txt','w').write(''.join(f"file 'seg/{k}_{i:02d}.mp4'\n" for i in range(len(seq))))
    L=edges[-1]; t0=T(rng[0][0])
    ev=[]
    for a,z,big,sm in caps:
        a=max(0,a-t0); z=min(L,z-t0)
        ev.append(f"Dialogue: 0,{ts(a)},{ts(z)},Big,,0,0,0,,{{\\fscx112\\fscy112\\t(0,110,\\fscx100\\fscy100)}}{big}"+(f"\\N{{\\fs84\\c&H4DCDFF&\\b900}}{sm}" if sm else ''))
    ev.append(f"Dialogue: 0,{ts(L-2.6)},{ts(L)},Tag,,0,0,0,,{{\\fad(200,0)}}FULL VIDEO ON THE CHANNEL")
    ev.append(f"Dialogue: 0,{ts(0)},{ts(3)},Tag,,0,0,0,,{{\\fad(0,250)}}TAKE ME HIGHER STILL")
    open(f'{k}.ass','w').write("[Script Info]\nPlayResX: 1080\nPlayResY: 1920\n[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,OutlineColour,BackColour,Bold,Alignment,MarginL,MarginR,MarginV,BorderStyle,Outline,Shadow\nStyle: Big,Montserrat Black,176,&H00FFFFFF,&H00200018,&H80000000,0,2,90,90,560,1,7,3\nStyle: Tag,Montserrat Black,68,&H00FFFFFF,&H00200018,&H80000000,0,8,90,90,270,1,4,2\n[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"+'\n'.join(ev)+'\n')
    parts=''.join(f"[1:a]atrim={T(a)}:{T(z)},asetpts=PTS-STARTPTS,afade=in:d=0.004,afade=out:st={T(z)-T(a)-.004}:d=0.004[p{i}];" for i,(a,z) in enumerate(rng))
    au=parts+''.join(f'[p{i}]' for i in range(len(rng)))+f"concat=n={len(rng)}:v=0:a=1,afade=out:st={L-.4}:d=0.4[a]"
    out=f'Take Me Higher Still - Short {name}.mp4'
    subprocess.run(['ffmpeg','-v','error','-y','-f','concat','-i',f'{k}.txt','-i',A,'-filter_complex',f"[0:v]ass={k}.ass[v];"+au,'-map','[v]','-map','[a]','-c:v','libx264','-preset','medium','-crf','19','-maxrate','12M','-bufsize','18M','-pix_fmt','yuv420p','-c:a','aac','-b:a','320k','-ar','48000','-shortest','-movflags','+faststart',out],check=True)
    return out,round(L,2),bad
if __name__=='__main__':
    for n in SH: print(make(n))
