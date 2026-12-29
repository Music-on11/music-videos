import json,glob,random
f=[x for x in glob.glob('/tmp/claude-tool-results/*/toolu_01Qorwu3SFrA9Yq6XkvSZsXN*')][0]
an=json.load(open(f)); beats=[b['time_s'] for b in an['beats']]; down=[b['time_s'] for b in an['beats'] if b['bar_position']==1]
END=231.72
P='ast_01a2c18'
A=dict(clubA=P+'e-46b7-7425-9626-ad62158e248c',clubB=P+'e-46b1-7426-a94a-fc5720613168',koloA=P+'e-a8dc-77a9-beb3-6160ea80ec08',koloB=P+'e-a8d5-727e-b18d-f6aa6dcef8ea',
 choirA=P+'e-3897-7770-a0c5-5f26997d8545',choirB=P+'e-388e-7624-8912-e0dbfddc37ed',danceA=P+'e-32c1-7561-8516-801d64df2f62',danceB=P+'e-32ba-7920-8f24-41469508c570',
 lead=P+'b-d05d-7032-9e9e-d55bea8057a0',lead2=P+'b-d05c-7ac2-954d-daa0e06bd84a',face=P+'c-c0c8-7da1-a948-f371bef9642a',feet=P+'c-c2c8-70f0-841c-8a0b08c9796f',ridge=P+'c-c4e7-748c-bb67-2b9f9ec4e05a',
 gospel=P+'c-c8f9-7500-8692-87d4b37c7134',dj=P+'c-cb17-7364-9ead-1df30999c368',sparks=P+'c-cd0b-7b30-8484-6395c80928a4',profile=P+'d-efe7-7948-bb90-013efd083c90',strobe=P+'d-f35d-782c-953f-1f4b8f24a9ac',
 top=P+'d-f861-75d8-a92c-5638f1a91dae',dawn=P+'d-faa4-78f3-aca4-7af86c5efb6d',hands=P+'e-725c-7092-89a4-378854b35e44',club0=P+'b-ce51-7074-a7c5-4b4968e36488',kolo0=P+'b-cc19-7c3e-a45f-5a9398856f9f')
VID={'clubA','clubB','koloA','koloB','choirA','choirB','danceA','danceB'}
sync={'choirB':92.1,'choirA':92.1,'danceA':125.47,'danceB':125.47}
def bar(t): return min(range(len(down)),key=lambda i:abs(down[i]-t))
print('bars',len(down),{t:(bar(t),round(down[bar(t)],2)) for t in (14.84,28.28,37.04,44.12,74.36,89.32,103.12,122.76,148.72,156.12,171,183.56,200.52,222.64)})
# (start bar, [(name, bars, trim)...])
def T(i): 
    k=int(i); fr=i-k
    if k>=len(down): return END
    a=down[k]; b=down[k+1] if k+1<len(down) else a+1.8547
    return a+fr*(b-a)
import sys
exec(open('plan.py').read()) if len(sys.argv)>1 else None
