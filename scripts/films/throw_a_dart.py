"""Throw A Dart (28 Dec 2026): the pause-to-throw par 3 film. Run throw_a_dart_green.py first, from the repo root."""
import cv2,numpy as np,math,subprocess,random,cairocffi as cairo,sys
from PIL import Image,ImageDraw,ImageFont
W,H,FPS,SR=1080,1920,30,44100; CX,CY,R=540,990,372.; FD='assets/fonts/'
BG=cv2.imread('bg.png'); ORD=[20,1,18,4,13,6,10,15,2,17,3,19,7,16,8,11,14,9,12,5]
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
def paste(f,x,y,scale=1.,alpha=1.,shadow=1.,lift=0,ang=0,dscale=.66):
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
        d.rounded_rectangle((100,322,980,514),30,fill=(8,24,15,238),outline=(244,196,60,255),width=4)
        T(d,(540,384),l1,fit('Anton-Regular.ttf',l1,92,820),big); T(d,(540,472),l2,fit('Poppins-Bold.ttf',l2,44,820),WH)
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
add((CX+5,CY+3),'BULLSEYE!','HOLE IN ONE. Drinks are on you.'); add((CX-29,CY+12),'OUTER BULL','Tap-in birdie. Say nothing.')
for xy in((95,1375),(60,1420),(40,1350)): add(xy,'SPLASH!',"In the pond. It didn't stop.")
add((140,625),'BUNKER','Two to get out. Double bogey.'); add((890,1385),'BUNKER',"Plugged. Of course it is.")
add((38,900),'IN THE TREES','Provisional, please.'); add((790,535),'OVER THE BACK',"One club too many. Blame the wind."); add((968,1010),'OFF THE WIRE','Bounced out. Chip and a putt.')
rnd.shuffle(THROWS); 
# never two of the same kind in a row
for _ in range(400):
    b=[i for i in range(1,len(THROWS)) if THROWS[i][1].split()[0]==THROWS[i-1][1].split()[0]!='SINGLE' or THROWS[i][1]=='BULLSEYE!' and i in(0,len(THROWS)-1)]
    if not b: break
    i=b[0]; k=rnd.randrange(len(THROWS)); THROWS[i],THROWS[k]=THROWS[k],THROWS[i]
if __name__=='__main__':
    HOLD=4                                               # frames each landing shows: long enough to read once paused
    t_demo,t_go=.55,2.25; go=round(t_go*FPS); n_go=len(THROWS)*HOLD; t_end=t_go+n_go/FPS; N=round((t_end+2.6)*FPS)
    A1=title('PAR 3.','THROW A DART.'); A0=line('PAR 3.','THROW A DART.'); A2=line('YOUR SHOT.','PAUSE TO THROW.'); A3=line('WHAT DID','YOU GET?')
    HINT=layer(lambda d:T(d,(655,1500),'Tap, or press and hold, to pause',font('Poppins-Bold.ttf',42),WH,6))
    demo=at(20,.592); cd=card('TREBLE 20','Stiff! Birdie.'); ce=card('Comment your score','No second throws. We know.',WH); CARDS=[card(a,b) for _,a,b in THROWS]
    p=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','30','-i','-','-c:v','libx264','-preset','medium','-crf','19','-pix_fmt','yuv420p','v.mp4'],stdin=subprocess.PIPE)
    base=BG.astype(np.float32); thunk=[]
    for k in range(N):
        t=k/FPS; f=base.copy(); sh=0
        if k<go:
            q=(t-t_demo+.2)/.2                            # the dart comes in over your shoulder
            if q>=0:
                if q<1: e=q**1.6; f=paste(f,demo[0]+(1-e)*330,demo[1]+(1-e)*760,1+(1-e)*2.4,min(1,q*3),.8*e,(1-e)*160)
                else:
                    u=t-t_demo; f=paste(f,*demo,1,1,1,0,.10*math.exp(-u/.10)*math.sin(u*62)); sh=9*math.exp(-u/.07)*math.sin(u*70)
            if t<=t_demo+.12: f=put(f,A1)
            else: f=put(put(f,A0),cd)
        elif k<go+n_go:
            i,j=divmod(k-go,HOLD); (x,y),_,_=THROWS[i]; f=paste(f,x,y,1.0+(.10 if j==0 else 0)); f=put(f,A2); f=put(f,CARDS[i])
        else:
            u=t-t_end; f=paste(f,CX+5,CY+3,1,1,1,0,.10*math.exp(-u/.10)*math.sin(u*62)); f=put(f,A3); f=put(f,ce)
        if sh: f=cv2.warpAffine(f,np.float32([[1,0,sh*.3],[0,1,sh]]),(W,H),borderMode=cv2.BORDER_REFLECT)
        f=put(f,HINT) if go<=k<go+n_go else put(f,SITE,.85); im=np.clip(f,0,255).astype(np.uint8); p.stdin.write(im[...,::-1].tobytes())
        if k in(0,30,go+9,go+40,go+90,N-20): cv2.imwrite(f'k{len(thunk)}.jpg',cv2.resize(im,(432,768),interpolation=cv2.INTER_AREA)); thunk.append(k)
    p.stdin.close(); p.wait()
    # sound: our own upbeat track, a thud for each real throw, a light tick for the flicker
    L=int(N/FPS*SR); mu=np.frombuffer(subprocess.run(['ffmpeg','-loglevel','error','-i','assets/social/audio/carousel/upbeat-funk.mp3','-f','f32le','-ac','2','-ar',str(SR),'-'],capture_output=True).stdout,np.float32).reshape(-1,2)[:L].copy(); y=np.zeros((L,2),np.float32); y[:len(mu)]=mu*.55
    ng=np.random.default_rng(3); n=int(.32*SR); tt=np.arange(n)/SR
    th=np.sin(2*np.pi*(150*tt-190*tt**2*(tt<.3)))*np.exp(-tt/.055)*.9+np.convolve(ng.normal(0,1,n),np.ones(5)/5,'same')*np.exp(-tt/.012)*.7+np.sin(2*np.pi*820*tt)*np.exp(-tt/.02)*.18
    tk=(np.convolve(ng.normal(0,1,n),np.ones(3)/3,'same')*np.exp(-tt/.004)*.5+np.sin(2*np.pi*320*tt)*np.exp(-tt/.014)*.4)
    def hit(t,a,g): i=int(t*SR); m=min(n,L-i); y[i:i+m]+=(a[:m]*g)[:,None]
    hit(t_demo,th,.95); hit(t_end,th,.95)
    for i in range(len(THROWS)): hit(t_go+i*HOLD/FPS,tk,.16)
    z=int(.35*SR); y[-z:]*=np.linspace(1,0,z)[:,None]; (np.tanh(y*1.15)/1.15).astype(np.float32).tofile('a.f32')
    subprocess.run(['ffmpeg','-loglevel','error','-y','-i','v.mp4','-f','f32le','-ar',str(SR),'-ac','2','-i','a.f32','-c:v','copy','-c:a','aac','-b:a','160k','-movflags','+faststart','-shortest','darts.mp4'],check=True)
    cv2.imwrite('cover.jpg',np.clip(put(put(paste(base.copy(),*demo),A1),SITE,.85),0,255).astype(np.uint8),[1,91])
    print(len(THROWS),'throws',N/FPS,'s','go',t_go,'end',t_end, 'bull at',[i for i,x in enumerate(THROWS) if x[1]=='BULLSEYE!'])
