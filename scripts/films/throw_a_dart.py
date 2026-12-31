"""Throw A Dart (28 Dec 2026): the pause-to-throw par 3 film, an endless loop. Run throw_a_dart_green.py first, from the repo root."""
import cv2,numpy as np,math,subprocess,random,cairocffi as cairo,sys
from PIL import Image,ImageDraw,ImageFont
W,H,FPS,SR=1080,1920,30,44100; CX,CY,R=520,1035,300.; FD='assets/fonts/'
BG=cv2.imread('bg.png'); OFF=0.491; ORD=[20,1,18,4,13,6,10,15,2,17,3,19,7,16,8,11,14,9,12,5]
def font(n,s): return ImageFont.truetype(FD+n,s)
# ---- the dart, seen from the drone: point in the turf, flights towards us
def dart_sprite():
    S=2; w=620; s=cairo.ImageSurface(cairo.FORMAT_ARGB32,w*S,w*S); c=cairo.Context(s); c.scale(S,S); c.translate(110,110); c.rotate(math.radians(43))
    def lg(y,cols):
        g=cairo.LinearGradient(0,-y,0,y)
        for o,a in cols: g.add_color_stop_rgb(o,*[v/255 for v in a])
        return g
    c.move_to(0,0); c.line_to(52,-3.6); c.line_to(52,3.6); c.close_path(); c.set_source(lg(4,[(0,(240,240,235)),(.5,(170,172,175)),(1,(70,72,78))])); c.fill()
    c.move_to(50,-7); c.curve_to(66,-14,80,-15,98,-15); c.line_to(196,-13); c.curve_to(208,-12,212,-9,216,-7); c.line_to(216,7); c.curve_to(212,9,208,12,196,13); c.line_to(98,15); c.curve_to(80,15,66,14,50,7); c.close_path()
    c.set_source(lg(15,[(0,(150,112,30)),(.25,(255,226,130)),(.5,(226,176,60)),(1,(92,62,12))])); c.fill()
    for x in range(100,196,8):
        c.set_source_rgba(.2,.12,.02,.55); c.rectangle(x,-14.6,2.6,29.2); c.fill(); c.set_source_rgba(1,.95,.7,.5); c.rectangle(x+2.6,-14,1.2,18); c.fill()
    c.rectangle(214,-6,96,12); c.set_source(lg(6,[(0,(60,66,62)),(.3,(120,130,124)),(1,(12,16,14))])); c.fill()
    # four flights: two broad ones we see flat, two edge on
    for sg,col,edge in((-1,(24,142,84),(150,240,190)),(1,(12,92,54),(60,170,110))):
        c.move_to(284,0); c.line_to(322,sg*62); c.curve_to(350,sg*74,384,sg*72,398,sg*62); c.line_to(384,0); c.close_path(); g=cairo.LinearGradient(284,0,384,sg*70); g.add_color_stop_rgb(0,*[v/255*.8 for v in col]); g.add_color_stop_rgb(1,*[min(1,v/255*1.35) for v in col]); c.set_source(g); c.fill_preserve(); c.set_source_rgba(*[v/255 for v in edge],.8); c.set_line_width(2); c.stroke()
    for sg,col in((-1,(244,196,60)),(1,(170,126,26))):
        c.move_to(286,0); c.line_to(330,sg*22); c.line_to(400,sg*27); c.line_to(386,0); c.close_path(); c.set_source_rgb(*[v/255 for v in col]); c.fill()
    a=np.frombuffer(s.get_data(),np.uint8).reshape(w*S,w*S,4).astype(np.float32); a=cv2.resize(a,(w,w),interpolation=cv2.INTER_AREA); return a[...,:3],a[...,3]/255
DC,DA=dart_sprite(); OX=OY=110
SHA=cv2.GaussianBlur(cv2.warpAffine(DA,cv2.getAffineTransform(np.float32([[110,110],[400,380],[110,380]]),np.float32([[110,110],[452,262],[150,330]])),(620,620)),(0,0),3.2)*.5
def paste(f,x,y,scale=1.,alpha=1.,shadow=1.,lift=0,ang=0,dscale=.58):
    s=scale*dscale; c_,s_=math.cos(ang)*s,math.sin(ang)*s
    def M(px,py): return np.float32([[c_,-s_,px-c_*OX+s_*OY],[s_,c_,py-s_*OX-c_*OY]])
    if shadow: a=cv2.warpAffine(SHA,M(x+lift*.9,y+lift*.6),(W,H))*shadow; f=f*(1-a)[...,None]
    a=cv2.warpAffine(DA,M(x,y),(W,H),flags=cv2.INTER_AREA if s<.7 else 1)*alpha; p=cv2.warpAffine(DC,M(x,y),(W,H))*alpha
    return f*(1-a)[...,None]+p
def layer(fn):
    im=Image.new('RGBA',(W,H)); fn(ImageDraw.Draw(im)); a=np.array(im).astype(np.float32); al=a[...,3:]/255; return a[...,[2,1,0]]*al,al
def put(f,l,k=1.,dy=0):
    p,a=l
    if dy: p,a=np.roll(p,dy,0),np.roll(a,dy,0)
    return f*(1-a*k)+p*k
def T(d,xy,s,f,fill,sw=0,anchor='mm'): d.text(xy,s,font=f,fill=fill,anchor=anchor,stroke_width=sw,stroke_fill=(8,20,12,255))
WH,GO=(255,255,255,255),(244,196,60,255)
def fit(name,s,size,w):
    while font(name,size).getlength(s)>w: size-=2
    return font(name,size)
def card(l1,l2,big=GO):
    def g(d):
        d.rounded_rectangle((124,494,884,640),26,fill=(8,24,15,238),outline=(244,196,60,255),width=4)
        T(d,(504,545),l1,fit('Anton-Regular.ttf',l1,76,720),big); T(d,(504,608),l2,fit('Poppins-Bold.ttf',l2,36,712),WH)
    return layer(g)
def title(a,b,sa=142,sb=142):
    def g(d): T(d,(540,262),a,fit('Anton-Regular.ttf',a,sa,980),WH,9); T(d,(540,262+sa*.93),b,fit('Anton-Regular.ttf',b,sb,980),GO,9)
    return layer(g)
def line(a,b):
    f=fit('Anton-Regular.ttf',a+' '+b,112,960); x=540-f.getlength(a+' '+b)/2
    def g(d): T(d,(x,240),a+' ',f,WH,8,'lm'); T(d,(x+f.getlength(a+' '),240),b,f,GO,8,'lm')
    return layer(g)
SITE=layer(lambda d:T(d,(540,1770),'golfpriceai.com',font('Poppins-Bold.ttf',36),WH,4))
# ---- where a dart can land, and what it means
def at(n,q): a=math.radians(ORD.index(n)*18); return CX+math.sin(a)*R*q,CY-math.cos(a)*R*q
rnd=random.Random(180); J=lambda v,s:v+rnd.uniform(-s,s)
THROWS=[]
def add(xy,a,b): THROWS.append((xy,a,b))
for n in ORD: r_=rnd.choice([.36,.77]); add(at(n,r_),f'SINGLE {n}',rnd.choice(['On the green. Two-putt par.','Safe. Boring. Par.','Thirty feet. Three putts. Bogey.']))
for n in(20,19,18,7,3): add(at(n,.592),f'TREBLE {n}','Stiff! Birdie.')
for n in(16,20,8,1): add(at(n,.952),f'DOUBLE {n}','Clinging on. Up and down for par.')
add((CX+4,CY+2),'BULLSEYE!','HOLE IN ONE. Drinks are on you.'); add((CX-24,CY+9),'OUTER BULL','Tap-in birdie. Say nothing.')
for xy in((110,1462),(205,1490),(60,1440)): add(xy,'SPLASH!',"In the pond. It didn't stop.")
add((120,730),'BUNKER','Two to get out. Double bogey.'); add((815,1452),'BUNKER',"Plugged. Of course it is.")
add((46,930),'IN THE TREES','Provisional, please.'); add((790,700),'OVER THE BACK',"One club too many. Blame the wind."); add((868,985),'OFF THE WIRE','Bounced out. Chip and a putt.')
rnd.shuffle(THROWS); 
# never two of the same kind in a row
for _ in range(400):
    b=[i for i in range(1,len(THROWS)) if THROWS[i][1].split()[0]==THROWS[i-1][1].split()[0]!='SINGLE' or THROWS[i][1]=='BULLSEYE!' and i in(0,len(THROWS)-1)]
    if not b: break
    i=b[0]; k=rnd.randrange(len(THROWS)); THROWS[i],THROWS[k]=THROWS[k],THROWS[i]
if __name__=='__main__':
    # one endless loop: the dart never stops, so there is no first or last throw. 16 beats of our own track (124 BPM).
    BPM,HOLD=124,4; beat=60/BPM; N=round(16*beat*FPS/HOLD)*HOLD; n=N//HOLD
    pool=list(THROWS); more=[x for x in THROWS if not x[1].startswith('SINGLE')]; seq=(pool+more+pool)[:n]
    kind=lambda x:x[1] if x[1][:4] not in('SING','TREB','DOUB') else x[1].split()[0]
    def clash(q):
        c=[]
        for i in range(n):
            a,b=q[i-1],q[i]; far=math.hypot(a[0][0]-b[0][0],a[0][1]-b[0][1])
            if far<110 or (kind(a)==kind(b) and kind(b)!='SINGLE') or any(q[i-k][1]==b[1] for k in range(1,7)): c.append(i)
        return c
    best=seq; bc=len(clash(seq))
    for _ in range(60000):
        if not bc: break
        q=best[:]; i=rnd.choice(clash(best)) if _%5==0 else rnd.randrange(n); k=rnd.randrange(n); q[i],q[k]=q[k],q[i]; c=len(clash(q))
        if c<=bc: best,bc=q,c
    seq=best; print(n,'throws, clashes',bc,'| bullseyes',sum(x[1]=='BULLSEYE!' for x in seq),'| first',seq[0][1],'| last',seq[-1][1])
    two=lambda a,b,sz=100,w=768,x=504,y=338:layer(lambda d:(T(d,(x,y),a,fit('Anton-Regular.ttf',a,sz,w),WH,8),T(d,(x,y+sz*.98),b,fit('Anton-Regular.ttf',b,sz,w),GO,8)))
    T0=two('PAR 3.','THROW A DART.'); T1=two('YOUR SHOT.','TAP OR HOLD TO THROW.'); T2=two('golfpriceai.com','COMMENT YOUR SCORE.')
    CARDS={}
    p=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','30','-i','-','-c:v','libx264','-preset','medium','-crf','19','-pix_fmt','yuv420p','v.mp4'],stdin=subprocess.PIPE)
    base=BG.astype(np.float32); swap1,swap2=round(3*beat*FPS/HOLD)*HOLD,round(12*beat*FPS/HOLD)*HOLD
    for k in range(N):
        i,j=divmod(k,HOLD); (x,y),a,b=seq[i]
        if (a,b) not in CARDS: CARDS[a,b]=card(a,b)
        f=paste(base,x,y,1.10 if j==0 else 1.0); f=put(f,T0 if k<swap1 else T1 if k<swap2 else T2); f=put(f,CARDS[a,b])
        p.stdin.write(np.clip(f,0,255).astype(np.uint8)[...,::-1].tobytes())
    p.stdin.close(); p.wait()
    cv2.imwrite('cover.jpg',np.clip(put(paste(base.copy(),*at(20,.592)),two('PAR 3.','THROW A DART.',142,900,520,372)),0,255).astype(np.uint8),[1,91])
    mu=np.frombuffer(subprocess.run(['ffmpeg','-loglevel','error','-i','assets/social/audio/carousel/upbeat-funk.mp3','-f','f32le','-ac','2','-ar',str(SR),'-'],capture_output=True).stdout,np.float32).reshape(-1,2)
    print('track',len(mu)/SR,'s')
    L=int(N/FPS*SR); o=int(OFF*SR); x_=int(.03*SR); seg=mu[o:o+L].copy(); r=np.linspace(0,1,x_)[:,None]
    seg[-x_:]=seg[-x_:]*(1-r)+mu[o-x_:o]*r                 # the last 30 ms slide into the moment just before the first beat
    y=seg*1.05; ng=np.random.default_rng(3); m=int(.05*SR); tt=np.arange(m)/SR
    tk=(np.convolve(ng.normal(0,1,m),np.ones(3)/3,'same')*np.exp(-tt/.004)*.5+np.sin(2*np.pi*320*tt)*np.exp(-tt/.014)*.4)
    for i in range(n):
        q=int(i*HOLD/FPS*SR); y[q:q+m]+=(tk*(.26 if seq[i][1]=='BULLSEYE!' else .15))[:len(y)-q,None]
    (np.tanh(y*1.2)/1.2).astype(np.float32).tofile('a.f32')
    subprocess.run(['ffmpeg','-loglevel','error','-y','-i','v.mp4','-f','f32le','-ar',str(SR),'-ac','2','-i','a.f32','-c:v','copy','-c:a','aac','-b:a','160k','-movflags','+faststart','darts.mp4'],check=True)
    print(N/FPS,'s')
