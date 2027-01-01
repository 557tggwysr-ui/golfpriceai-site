import json,subprocess,os,shutil
import numpy as np
A='/tmp/uv/assets/social/audio/ufo-more/';T=json.load(open(A+'scores.json'));R=json.load(open('/tmp/uv/rec.json'));P=json.load(open('/tmp/uv/picks.json'));V='/tmp/dgs/play/lab/golf-vs-ufos/voice/'
OKW={'u11c','nineteenth2','u13c'}
good={i for i,k in P.items() if T[i][k][2]=='england' and T[i][k][0]>=.55 and (T[i][k][4]>=.88 or i in OKW)}
g=json.load(open('/tmp/uv/game.json'))
for w,o in g['me'].items():
    for k in o:o[k]=[a for a in o[k] if a[1] in good]
for k in g['mate']:g['mate'][k]=[a for a in g['mate'][k] if a[1] in good]
c=g['chat'];S=lambda t,i:[4,t,i]
chats=[c[0][:4]+[S("Aye. Let's be having them.",'s2')],
 [c[2][0],c[2][1],[2,'Smashed it! Get in!','g4'],c[2][3],S("Aye. That one's done.",'s4')],
 c[3][:4]+[S("Aye. I've seen worse.",'s7')],
 [c[4][0],c[4][2],c[4][3],[3,'Miles off! Absolutely miles off!','v7'],S('Aye. Never mind.','s6')]]
for x in chats:
    for a in x: assert a[2] in good or os.path.exists(V+a[2]+'.mp3'),a
g['chat']=chats;g['nar']=[i for i in R if R[i][0]=='narrator' and i in good]
json.dump(g,open('/tmp/uv/game2.json','w'),ensure_ascii=False)
use=set(g['nar'])|{a[-1] for x in chats for a in x if a[2] in good}|{a[1] for o in g['me'].values() for L in o.values() for a in L}|{a[1] for L in g['mate'].values() for a in L}
SR=44100;tot=0
def rms(f):
    x=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',V+f+'.mp3','-ac','1','-ar',str(SR),'-f','s16le','-'],capture_output=True).stdout,np.int16)/32768;return float(np.sqrt(np.mean(x[np.abs(x)>.02]**2)))
LV={w:float(np.median([rms(f) for f in L.split()])) for w,L in {'dave':'d2 d3 d4 d5 d6 d8','phil':'p2 p3 p4 p5 p6 p8','gaz':'g2 g3 g4 g5 g6 g8','kev':'v2 v4 v5 v7 k1 k4','narrator':'start1 run3a run3b flag win boss'}.items()};print(LV)
for i in sorted(use):
    x=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',A+f'takes/{i}-{P[i]}.mp3','-ac','1','-ar',str(SR),'-f','s16le','-'],capture_output=True).stdout,np.int16)/32768
    w=np.where(np.abs(x)>.015)[0];x=x[max(0,w[0]-int(.03*SR)):min(len(x),w[-1]+int(.12*SR))].copy();r=np.sqrt(np.mean(x[np.abs(x)>.02]**2));x*=min(LV[R[i][0]]/r,2.5);x=np.tanh(x*1.0/.95)*.95 if np.abs(x).max()>.9 else x;x[-800:]*=np.linspace(1,0,800)
    subprocess.run(['ffmpeg','-v','error','-y','-f','s16le','-ar',str(SR),'-ac','1','-i','-','-b:a','64k',V+i+'.mp3'],input=(np.clip(x,-.98,.98)*32767).astype(np.int16).tobytes());tot+=os.path.getsize(V+i+'.mp3')
print(len(use),'recordings',tot//1024,'KB',{w:{k:len(v) for k,v in o.items()} for w,o in g['me'].items()},{k:len(v) for k,v in g['mate'].items()},len(g['nar']))
def rms(f):
    x=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',V+f+'.mp3','-ac','1','-ar',str(SR),'-f','s16le','-'],capture_output=True).stdout,np.int16)/32768;return round(float(np.sqrt(np.mean(x[np.abs(x)>.02]**2))),3)
print({f:rms(f) for f in 'd4 g4 v4 p4 start1 run3b k4 s4'.split()},{f:rms(f) for f in sorted(use)[:8]})
