D='cheeky, breezy';P='smug, precise';G='shouting, breathless';K='laughing'
ME={
'dave':{'pick':[(D,'Big Dave? Wise. Very wise.')],
'start':[(D,"Quick nine, lads. Home by four."),(D,"Put me down for a par already."),('confident',"I've got a good feeling about my maths.")],
'hit':[(D,"Stick that on the card. Twice."),('smug',"I meant that. All of that."),(D,"One shot, four points. Roughly."),('proud',"They don't teach that, you know."),(D,"Somebody tell Phil. Loudly."),('delighted',"Gimme! That's a gimme!")],
'miss':[('casual',"Practice swing, that."),(D,"I'm calling that a lay-up."),('hopeful',"That hit something. Put it down."),('muttering',"The sun was in my eyes."),(D,"Mulligan. I've got six left."),('casual',"Close enough. Write it down.")],
'special':[('shouting',"Mind the paintwork!"),(D,"Big Dave. Big ball. Simple.")],
'save':[(D,"You owe me for that flag."),('pleased',"Flag's back. I'll have a point for that."),('heroic',"Never leave a flag behind, lads.")],
'flag':[('casual',"That flag was loose anyway."),(D,"We had too many flags, really."),('shifty',"I was never using that one.")],
'win':[('delighted',"Put me down for the lot!"),(D,"World saved. Eighteen points. At least.")],
'lose':[('hopeful',"We'll call that a draw."),('wheedling',"Give us that one. Go on.")]},
'phil':{'pick':[(P,"Correct. Shall we begin?")],
'start':[(P,"I've brought a laminated plan."),(P,"Watch closely. There will be questions."),('tutting',"Tee time was two minutes ago.")],
'hit':[(P,"Grip. Stance. Spaceship."),(P,"And that is why we practise."),('smug',"I did say, didn't I?"),(P,"Head still. Every time."),(P,"Note that down, David."),(P,"Precisely where I was looking.")],
'miss':[('defensive',"There was a gust. I felt it."),('indignant',"It moved on my backswing."),('stiff',"Interesting. Very interesting."),('stiff',"The ball is at fault."),('indignant',"I'd like that one measured."),('quietly relieved',"Nobody saw that. Good.")],
'special':[(P,"Penalties all round, I'm afraid."),('stern',"You were warned. In writing.")],
'save':[('stern',"That flag is club property."),('curt',"Return that at once. Thank you."),(P,"Back in its hole, please.")],
'flag':[('outraged',"That is theft. Plain theft."),('stern',"I'm making a note of that."),('outraged',"Flags are not souvenirs!")],
'win':[('smug',"A very tidy round, if I say so."),(P,"For the minutes. We won.")],
'lose':[('stiff',"Frankly, the pace of play was poor."),('weary',"We shall discuss this. At length.")]},
'gaz':{'pick':[(G,"Get in! You won't regret it! You won't regret it!")],
'start':[(G,"New grip! New shoes! Let's have it!"),(G,"I can feel it today! I can feel it!"),(G,"Stand back, lads! Further back!")],
'hit':[(G,"Flushed it! Absolutely flushed it!"),(G,"That's the driver! That's all the driver!"),(G,"Boom! Did you hear that? Boom!"),(G,"Straight as you like! Nearly!"),(G,"Told you! I told you!"),(G,"Best one yet! Best one yet!")],
'miss':[(G,"It was straight on the range! Dead straight!"),(G,"It's the wind! Is it windy?"),(G,"It slipped! My hand slipped!"),(G,"Wrong glove! I've got the wrong glove!"),(G,"It'll come back! Give it a minute!"),(G,"Loft! It needs more loft!")],
'special':[(G,"Full send! Full send!"),(G,"All of them! I'm hitting all of them!")],
'save':[(G,"Got your flag! Got your flag!"),(G,"Drop it! Go on, drop it!"),(G,"That's ours, that! That's ours!")],
'flag':[(G,"They've nicked it! They've nicked it!"),(G,"Oi! That's a flag! Oi!"),(G,"I'll get it back! Watch me!")],
'win':[(G,"Get in! Get in! Get in!"),(G,"It's the driver! I said it was the driver!")],
'lose':[(G,"One more go! Just one more go!"),('indignant, loud',"It's not me! It's the clubs!")]},
'kev':{'pick':[(K,"Oh, this'll be carnage!")],
'start':[(K,"I've had one lesson. It went badly."),(K,"Nobody stand anywhere!"),(K,"What could possibly go wrong?")],
'hit':[(K,"That came off my shin!"),(K,"Ha! Don't ask me how!"),(K,"Did everyone see that? Anyone?"),(K,"I was aiming at the other one!"),(K,"Somebody ring my mum!"),(K,"That's never happened before!")],
'miss':[(K,"I think I hit a cloud!"),(K,"That's in the next village!"),(K,"At least it went up!"),(K,"Ooh, that's somebody's greenhouse!"),(K,"I blame the trousers!"),(K,"Where's it gone? No, really, where?")],
'special':[(K,"Everybody duck!"),(K,"This one's got a mind of its own!")],
'save':[(K,"Ha! He dropped it!"),(K,"Come to Kev, little flag!"),(K,"I've saved something! Me!")],
'flag':[(K,"He's walked off with it! The cheek!"),(K,"Does he want the hole as well?"),(K,"Ha! Phil's going to be furious!")],
'win':[(K,"Don't tell them it was luck!"),(K,"Drinks! Quick, before they come back!")],
'lose':[(K,"Same time next week, then?"),(K,"That was terrible! I loved it!")]}}
MATE={'here':[(K,"I was told there'd be cake!"),(K,"Did I miss the easy ones?")],'hit':[(K,"Ha! That was a practice swing!"),(K,"Put me down for one! One!")],'miss':[(K,"Does it count if I was close?"),(K,"I nearly had his hat off!")]}
CHAT=[
[(1,P,"Has anybody read the risk assessment?"),(0,D,"I skimmed it."),(3,K,"He used it as a scorecard!"),(2,G,"Which one's mine? I'll have them all!"),(4,'',"Aye. Kettle's on.")],
[(2,G,"They're hovering! How are they hovering?"),(1,P,"Better balance than you, Gaz."),(0,D,"I had one of them in the eighties."),(3,K,"You had a caravan, Dave!"),(4,'',"Aye. Nice caravan.")],
[(0,D,"I'll take the big one. You take the rest."),(1,P,"How very generous, David."),(2,G,"I've hit the moon! I think I've hit the moon!"),(3,K,"He's only gone and dented it!"),(4,'',"Aye. It'll buff out.")],
[(3,K,"Do you reckon they've paid a green fee?"),(1,P,"They have not. I checked."),(2,G,"Fore! Fore! Fore, everybody!"),(0,D,"That was mine. The good one."),(4,'',"Aye. Watch the daffodils.")],
[(1,P,"Rule twenty-four. No hovering."),(3,K,"He's made that up!"),(0,D,"I've broken that one before."),(2,G,"Is mine still going up? It's still going up!"),(4,'',"Aye. It'll be down Thursday.")],
[(2,G,"I've got a new putter as well! Want to see it?"),(1,P,"Not now, Gaz."),(3,K,"He's brought a putter to an invasion!"),(0,D,"That's in. I'm calling that in."),(4,'',"Aye. Shut the gate after.")]]
E='excited';NAR={
'start3':('warm',"Good morning, golf fans. We have visitors."),'start4':('hushed',"First tee. Clear skies. Well. Nearly clear."),
'run3e':(E,"Three on the bounce! Somebody's had a lesson!"),'run3f':(E,"That's three! The crowd's gone wild! Both of them!"),
'run5c':(E,"Five straight! Frame that scorecard!"),'run5d':(E,"Five! I've spilt my tea!"),
'run8b':(E,"Eight! I have never seen anything like it!"),'run8c':(E,"Eight on the spin! Stop the clocks!"),
'broke2':('dry',"Ah. Normal service resumes."),'broke3':('rueful',"And there goes the streak. Lovely while it lasted."),
'eagle2':(E,"Two for the price of one!"),'eagle3':(E,"That's a pair! Eagle!"),'albatross2':(E,"Three! With one ball! I need to sit down."),
'flag2':('alarmed',"Oh no. There goes a flag."),'flag3':('alarmed',"That's our flag! They've got our flag!"),'last2':('tense',"One flag left. No pressure."),
'buggy2':('relieved',"Buggy saved! Somebody's walk home just got shorter."),
'boss2':('dramatic',"Here it comes. And it has not booked."),'boss3':('awed',"That's not a cloud. That is not a cloud."),
'bossdown2':(E,"Timber! What a hit!"),'bossdown3':(E,"It's down! And nobody had it in the sweepstake!"),
'win2':(E,"They're off! And the course is ours!"),'win3':(E,"Saved! Get the kettle on!"),
'lose2':('dry',"Well. The aliens have the honour."),'lose3':('kind',"Not today. But what a go."),
'chase3':('urgent',"It's off with the flag! Don't just stand there!"),'chase4':('urgent',"Flag on the move!"),
'back3':(E,"Got it! Put that back where you found it!"),'back4':('relieved',"The flag's coming home!"),
'clutch3':('breathless',"With a second to spare!"),'clutch4':('breathless',"I couldn't look! Is it safe? It's safe!"),
'playon3':('nervous',"Playing on. My pulse can't take it."),'swarm4':('alarmed',"Look at them all! Somebody ring the lads!"),
'trophy2':('proud',"Make some room on that shelf!"),'nineteenth2':(E,"The nineteenth hole! Mine's a shandy!"),
'potgone2':('wincing',"Half the pot. Gone. Ouch."),'guest2':('puzzled',"Now that's not on the card.")}
PRE={'dave':'d','phil':'p','gaz':'g','kev':'v'};WHO=['dave','phil','gaz','kev','steve']
REC={};GAME={'me':{},'mate':{},'chat':[],'nar':{}}
for w,o in ME.items():
    n=12;GAME['me'][w]={}
    for k,L in o.items():
        for t,s in L: i=PRE[w]+str(n);n+=1;REC[i]=(w,t,s);GAME['me'][w].setdefault(k,[]).append([s,i])
n=9
for k,L in MATE.items():
    for t,s in L: i='k'+str(n);n+=1;REC[i]=('kev',t,s);GAME['mate'].setdefault(k,[]).append([s,i])
for j,c in enumerate(CHAT):
    r=[]
    for l,(w,t,s) in zip('abcde',c): i='u%d%s'%(10+j,l);REC[i]=(WHO[w],t or 'flat Yorkshire, deadpan',s);r.append([w,s,i])
    GAME['chat'].append(r)
for i,(t,s) in NAR.items(): REC[i]=('narrator',t,s)
if __name__=='__main__':
    import json;print(len(REC),sum(len(a[2])+len(a[1])+20 for a in REC.values()));json.dump(REC,open('/tmp/uv/rec.json','w'),ensure_ascii=False);json.dump(GAME,open('/tmp/uv/game.json','w'),ensure_ascii=False)
