import json
def P(*a): return [list(x) for x in a]
long_=P(("intro",8),("groove",8),("hook",16),("verse",8),("break",8),("build",4),("drop",16),("outro",8))
mid=P(("intro",4),("groove",8),("verse",8),("hook",16),("break",8),("build",4),("drop",16),("outro",8))
slow=P(("intro",4),("groove",8),("hook",16),("break",8),("drop",16),("outro",8))
C=[]
def add(title,seed,desc,tags,music,look): C.append(dict(title=title,seed=seed,description=desc,tags=tags,music=music,look=look))
# chords are scale degrees: 0=I 1=ii 2=iii 3=IV 4=V 5=vi
add("Salt Air Radio",101,"First light on the coast road, piano up, coffee going cold in the cup holder.",["piano house","sunrise","morning music"],
 dict(bpm=121,key=2,chords=[3,4,5,2],drums="four",bass="roll",keys="piano",lead="soft",range=74,plan=long_),
 dict(scene="drive",times=["dawn","sunrise","morning"],sun=[20,240],car="teal",vehicle="car",roadside="palms",viz="rays"))
add("Slow Tide",202,"A small boat, a big sunset and nowhere to be.",["chill house","downtempo","relaxing music","sunset"],
 dict(bpm=98,key=5,chords=[3,2,1,0],drums="chill",bass="long",keys="rhodes",lead="whistle",range=74,plan=slow,room=3.0,swing=.22,mix=dict(drum=.75)),
 dict(scene="sail",times=["golden","sunset","dusk"],sun=[235,30],viz="ring"))
add("Midnight Pier",303,"City lights across the water and a warm engine.",["deep house","night drive","late night music"],
 dict(bpm=119,key=9,chords=[5,5,3,1],drums="four",bass="dub",keys="organ",lead="bell",range=73,plan=long_,bright=.7,mix=dict(bass=1.15)),
 dict(scene="drive",times=["night","night","deepnight"],sun=[235,295],moon=True,car="violet",vehicle="car",roadside="lamps",skyline=True,viz="none"))
add("Coral Avenue",404,"Pink skies, striped umbrellas and a marimba that won't sit still.",["tropical house","summer music","beach music"],
 dict(bpm=110,key=7,chords=[0,4,5,3],drums="tropical",bass="off",keys="pluck",lead="marimba",range=79,plan=mid,swing=.16),
 dict(scene="drive",times=["pink","pink","sunset"],sun=[235,120],mirror=True,car="mint",vehicle="van",roadside="umbrellas",viz="ring"))
add("Windows Down",505,"Midday, no clouds worth mentioning, volume to the right.",["funky house","disco house","feel good music"],
 dict(bpm=123,key=4,chords=[1,4,0,5],drums="four",bass="disco",keys="piano",lead="saw",range=74,plan=long_,mix=dict(lead=.85)),
 dict(scene="drive",times=["midday","midday","golden"],sun=[240,205],car="yellow",vehicle="car",roadside="palms",viz="rays"))
add("Harbour Lights",606,"Drifting past the harbour after dark while the city keeps the beat.",["deep house","city lights","night music"],
 dict(bpm=115,key=0,chords=[5,3,0,4],drums="broken",bass="dub",keys="rhodes",lead="bell",range=76,plan=mid,room=2.8,bright=.8),
 dict(scene="sail",times=["dusk","night","night"],sun=[230,290],moon=True,skyline=True,viz="none"))
add("First Swim",707,"Cold water, warm light, the whole day still ahead.",["morning music","chill house","uplifting"],
 dict(bpm=106,key=9,chords=[0,3,5,4],drums="tropical",bass="long",keys="pluck",lead="bell",range=76,plan=slow,swing=.14),
 dict(scene="sail",times=["sunrise","morning","midday"],sun=[60,240],mirror=True,viz="rays"))
add("Pine Coast",808,"Up north the trees come right down to the sand.",["melodic house","road trip music","driving music"],
 dict(bpm=122,key=10,chords=[5,2,3,4],drums="four",bass="roll",keys="pluck",lead="soft",range=77,plan=long_,room=2.6),
 dict(scene="drive",times=["morning","golden","sunset"],sun=[238,80],mirror=True,car="cream",vehicle="van",roadside="pines",viz="rays"))
add("Blue Hour Drive",909,"That twenty minutes when the sky goes electric and nobody talks.",["melodic house","night drive","synth"],
 dict(bpm=124,key=3,chords=[3,5,4,2],drums="four",bass="off",keys="organ",lead="saw",range=75,plan=long_,bright=1.1,mix=dict(lead=.85)),
 dict(scene="drive",times=["dusk","bluehour","night"],sun=[90,290],moon=True,car="coral",vehicle="car",roadside="palms",viz="ring"))
add("Last Light on the Bay",1010,"One more lap of the bay before the sun goes.",["sunset music","beach house","summer house"],
 dict(bpm=117,key=6,chords=[1,2,3,0],drums="broken",bass="roll",keys="rhodes",lead="whistle",range=78,plan=mid,swing=.18),
 dict(scene="drive",times=["sunset","ember","dusk"],sun=[190,6],mirror=True,car="navy",vehicle="van",roadside="palms",skyline=True,viz="rays"))
# ---- second batch: styles that are growing in 2026
add("Red Dust Road",2101,"Drums first, then the horizon. An afro house drive across open country.",["afro house","afro house 2026","tribal house"],
 dict(bpm=121,key=8,chords=[5,5,3,4],drums="afro",bass="dub",bass_sound="log",keys="pluck",lead="marimba",range=76,plan=long_,waves=.35,mix=dict(drum=1.05,arp=.8)),
 dict(scene="drive",land="savanna",times=["savanna","golden","ember"],sun=[225,60],car="cream",vehicle="van",roadside="acacias",viz="rays"))
add("Slow Burn Sunday",2202,"Log drums, soft keys and nowhere to be until Monday. Amapiano for the drive home.",["amapiano","amapiano 2026","amapiano instrumental"],
 dict(bpm=112,key=1,chords=[3,2,5,1],drums="piano",bass="log",bass_sound="log",keys="rhodes",lead="whistle",range=76,plan=mid,swing=.12,waves=.2,mix=dict(bass=1.25,drum=.85)),
 dict(scene="drive",land="city",times=["pink","sunset","dusk"],sun=[240,150],mirror=True,car="mint",vehicle="van",roadside="blocks",extra="lamps",skyline=True,viz="ring"))
add("Rain on the Ring Road",2303,"Two-step, wet tarmac and every light on green. UK garage for late nights.",["uk garage","ukg","2 step garage"],
 dict(bpm=132,key=6,chords=[5,3,1,2],drums="garage",bass="garage",bass_sound="wobble",keys="organ",lead="bell",range=77,plan=long_,swing=.30,waves=1.3,air=[1200,7000],wave=17,mix=dict(bass=1.1)),
 dict(scene="drive",land="city",times=["night","neon","night"],sun=[275,300],moon=True,rain=True,car="teal",vehicle="car",board=False,roadside="blocks",extra="lamps",skyline=True,viz="none"))
add("Redline After Dark",2404,"Cowbells, distortion and an empty road. Drift phonk, volume up.",["phonk","drift phonk","phonk instrumental"],
 dict(bpm=138,key=4,chords=[5,5,3,4],drums="phonk",bass="eight",bass_sound="808",keys="organ",lead="cowbell",busy=True,range=72,plan=long_,arp=False,swing=0,kick=7.5,waves=.2,room=1.4,mix=dict(bass=1.35,keys=.55,pad=.7,lead=1.05,drum=1.1)),
 dict(scene="drive",land="city",times=["crimson","crimson","deepnight"],sun=[265,290],moon=True,car="black",vehicle="car",board=False,roadside="blocks",skyline=True,viz="rays"))
add("Desert Signal",2505,"One road, one moon and something humming in the distance. Melodic techno.",["melodic techno","melodic house and techno","techno"],
 dict(bpm=125,key=11,chords=[5,5,3,2],drums="techno",bass="sixteen",keys="pluck",lead="saw",range=74,plan=long_,room=3.2,waves=.5,air=[150,900],bright=.9,mix=dict(lead=.85,arp=1.5)),
 dict(scene="drive",land="desert",times=["dusk","bluehour","deepnight"],sun=[70,295],moon=True,car="white",vehicle="car",board=False,roadside="cacti",viz="ring"))
add("Calle del Sol",2606,"Sun on the bonnet, dembow in the doors. An instrumental reggaeton cruise.",["reggaeton instrumental","latin music","dembow"],
 dict(bpm=95,key=2,chords=[5,3,0,4],drums="dembow",bass="dembow",keys="pluck",lead="whistle",range=77,plan=slow,swing=0,waves=.6,mix=dict(bass=1.15)),
 dict(scene="drive",times=["midday","golden","pink"],sun=[238,110],mirror=True,car="red",vehicle="car",roadside="palms",skyline=True,viz="rays"))
add("Coast Road",1,"Windows down, sea on one side, sun going down.",["beach house","summer house"],
 dict(bpm=122,plan=P(("intro",8),("groove",8),("verse",16),("hook",16),("break",8),("build",4),("drop",16),("outro",8))),
 dict(scene="drive",times=["golden","sunset","dusk"],sun=[215,10],car="coral",vehicle="car",roadside="palms",viz="rays"))
json.dump(C,open("catalog.json","w"),indent=1)
