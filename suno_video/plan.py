S=[(0,"ridge2 koloA2@0 face1 sparks1 koloB2@0"),(8,"lead1 profile1 koloA1@3.2 lead2_1 hands1 gospel1 sparks1"),(15,"profile1 koloB1@3.2 feet1 face1 lead1"),(20,"dj1 club0_1 strobe.5 top.5 strobe.5 sparks.5"),
(24,"clubA2@0 danceA1@0 clubB1@0 dj1 clubA1@3.3 danceB1@0 top1 clubB2@1.4 danceA1@1.86 club0_1 danceB1@1.86 clubA1@1.7 strobe.5 dj.5 danceA1@3.3"),
(40,"lead2 profile1 clubB1@0 lead2_2 gospel1 profile1"),
(48,"face1.5 choirB2.5@0 hands1 koloA2@0 sparks.5 choirA2@0 feet.5 koloB2@0 face1 feet1 koloA1@3.2 hands.5 sparks.5 feet.5 ridge.5 face.5 strobe.5"),
(66,"clubB1.5@0 danceA2@0 clubA1@0 top1 danceB2@0 club0_.5 dj.5 clubB1@3.2 gospel1 danceA1@3.3 clubA1@3.3 strobe.5 top1"),
(80,"lead1 danceB1@3.3 profile1 koloA1@1.7"),(84,"clubB2@0 dj1 danceA1@1.86 clubA2@1.4 top1 danceB1@1.86"),
(92,"face.5 choirB2@0 koloB2@0 face1 feet.5 koloA1@3.2"),(99,"feet1 koloB1@3.2 hands1 ridge1 koloA2@1.4 sparks1 strobe.5 top.5 gospel1"),
(108,"clubA2@0 danceB1@0 gospel1 clubB1@0 danceA1@3.3 lead1 top1 clubA1@3.3 danceB1@3.3 koloA1@1.7 club0_1"),(120,"koloB2@0 dawn99")]
import re
names=sorted(A,key=len,reverse=True); shots=[]
for k,(b,line) in enumerate(S):
    nxt=S[k+1][0] if k+1<len(S) else None
    for tok in line.split():
        if tok.startswith('lead2_'): n,rest='lead2',tok[6:]
        elif tok=='lead2': n,rest='lead','2'
        else:
            n=next(x for x in names if tok.startswith(x)); rest=tok[len(n):].lstrip('_')
        m=re.match(r'([\d.]+)(?:@([\d.]+))?$',rest); L=float(m[1]); tr=float(m[2] or 0)
        s=0. if not shots else shots[-1][1]; e=END if L==99 else T(b+L); b+=L
        assert n in VID or m[2] is None
        if n in VID: tr=min(tr,5.15-(e-s)); assert tr>=-1e-6 and m[2] is not None,(tok,e-s)
        shots.append([s,e,n,max(0,tr)])
    assert nxt is None or abs(b-nxt)<1e-6,(line,b,nxt)
import collections
t=0; ops=[]; 
for s,e,n,tr in shots:
    a=round(s,3); z=round(e,3); d=round(z-a,3); t+=d
    ops.append({"action":"add","asset_id":A[n],**({"trim_start_s":round(tr,3),"trim_end_s":round(tr+d,3)} if n in VID else {"duration_s":d})})
print(len(shots),'shots, total',round(t,2),'moving %.0f%%'%(100*sum(e-s for s,e,n,_ in shots if n in VID)/END),'shortest %.2f'%min(e-s for s,e,_,_ in shots))
assert all(shots[i][2]!=shots[i+1][2] for i in range(len(shots)-1))
json.dump(ops,open('ops.json','w'))
rev=ops[::-1]
for c in range(0,len(rev),40): print('BATCH',c//40, json.dumps(rev[c:c+40],separators=(',',':')))
