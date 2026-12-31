import cv2,numpy as np,math
from PIL import Image,ImageDraw,ImageFont
W,H=1080,1920; CX,CY=520,1035; R=300.; rng=np.random.default_rng(9)
Y,X=np.mgrid[0:H,0:W].astype(np.float32)
def noise(s,seed=None):
    n=rng.normal(0,1,(int(H/s)+3,int(W/s)+3)).astype(np.float32); n=cv2.resize(n,(int((n.shape[1])*s),int(n.shape[0]*s)),interpolation=cv2.INTER_CUBIC)[:H,:W]; return n/n.std()
def fbm(s,o=4): return sum(noise(s/2**k)*.55**k for k in range(o))/1.5
fine=cv2.GaussianBlur(rng.normal(0,1,(H,W)).astype(np.float32),(0,0),.8); fine/=fine.std()
SM=lambda d,w=1.5:np.clip(.5-d/w,0,1)          # inside a shape (signed distance d)
def mix(a,b,m): return a*(1-m[...,None])+b*m[...,None]
C=lambda r,g,b:np.array([b,g,r],np.float32)
wob=fbm(150,3)
def blob(cx,cy,a,b,rot=0,w=14):
    c,s=math.cos(rot),math.sin(rot); x=(X-cx)*c+(Y-cy)*s; y=-(X-cx)*s+(Y-cy)*c
    return (np.sqrt((x/a)**2+(y/b)**2)-1)*min(a,b)+wob*w
rr=np.hypot(X-CX,Y-CY); th=np.degrees(np.arctan2(X-CX,-(Y-CY)))%360
# rough, with the light rolling over it
hgt=fbm(260,4); lit=cv2.GaussianBlur(np.roll(hgt,14,0)-hgt,(0,0),7); lit/=lit.std()
rough=C(52,96,40)[None,None]*(1+.10*lit+.10*fbm(60,4)+.13*fine)[...,None]
# fairway up from the tee, striped
fw=blob(620,1800,240,300,.25,20); st=np.sign(np.sin((X*.8+Y*.35)/26)); fair=C(86,142,58)[None,None]*(1+.055*cv2.GaussianBlur(st,(0,0),2)+.05*lit+.06*fine)[...,None]
img=mix(rough,fair,SM(fw,3))
fr=rr-(R+80)+wob*5; fringe=C(80,138,56)[None,None]*(1+.05*lit+.075*fine+.03*np.sign(np.sin(rr/9)))[...,None]
img=img*(1-.22*np.exp(-np.clip(fr,0,None)/16)*(fr>0))[...,None]; img=mix(img,fringe,SM(fr,3))
# the green: a dartboard, mown in
seg=np.floor(((th+9)%360)/18).astype(int); alt=(seg%2).astype(np.float32); alt=cv2.GaussianBlur(alt,(0,0),.9)
rel=rr/R; ring=((rel>.905)|((rel>.545)&(rel<.64))).astype(np.float32)*(rel<=1); ring=cv2.GaussianBlur(ring,(0,0),.9)
light,dark=C(150,196,92),C(74,134,58); red,grn=C(176,58,46),C(28,104,62)
base=mix(np.broadcast_to(light,(H,W,3)),np.broadcast_to(dark,(H,W,3)),alt); rg=mix(np.broadcast_to(grn,(H,W,3)),np.broadcast_to(red,(H,W,3)),alt)
g=mix(base,rg,ring*.86); g=mix(g,np.broadcast_to(grn,(H,W,3)),SM(rr-R*.115,2)*.9); g=mix(g,np.broadcast_to(red,(H,W,3)),SM(rr-R*.05,2)*.95)
mow=np.sign(np.sin((X*.5-Y*.86)/11)); g=g*(1+.028*cv2.GaussianBlur(mow,(0,0),1.5)+.045*lit*.6+.05*fine+.02*fbm(90,3))[...,None]
img=mix(img,g,SM(rr-R,2))
chalk=np.zeros((H,W),np.float32)
for q in (1,.905,.64,.545,.115): chalk=np.maximum(chalk,SM(abs(rr-R*q)-1.5,1.6))
sd=np.abs(((th+9)%18)); sd=np.minimum(sd,18-sd); chalk=np.maximum(chalk,SM(np.radians(sd)*rr-1.5,1.6)*(rel<1)*(rel>.115))
im=Image.new('L',(W,H)); f=ImageFont.truetype('assets/fonts/Anton-Regular.ttf',50)
for k,n in enumerate([20,1,18,4,13,6,10,15,2,17,3,19,7,16,8,11,14,9,12,5]):
    a=math.radians(k*18); ImageDraw.Draw(im).text((CX+math.sin(a)*(R+38),CY-math.cos(a)*(R+38)),str(n),font=f,fill=255,anchor='mm')
nums=np.array(im).astype(np.float32)/255
paint=np.maximum(chalk*.8,nums*.95)*(np.clip(.93+.10*fine,0,1)); img=mix(img,np.broadcast_to(C(246,248,240),(H,W,3)),np.clip(paint,0,1))
# bunkers: lip, shaded wall, raked sand
for b in [(120,735,84,56,.5),(985,800,60,92,.15),(840,1450,120,58,-.35)]:
    d=blob(*b,w=9); d2=np.roll(np.roll(d,-10,0),-8,1)
    img=img*(1+.16*np.exp(-np.clip(d,0,None)/6)*(d>0))[...,None]
    rake=np.sin((X*math.cos(b[4])+Y*.9+wob*14)/3.2); sand=C(232,214,170)[None,None]*(1+.018*rake+.028*fine+.03*fbm(50,3))[...,None]
    sand=sand*(1-.42*np.exp(-np.clip(-np.roll(np.roll(d,12,0),10,1),0,None)/15))[...,None]; img=mix(img,sand,SM(d,2))
# the pond, front left
pd=blob(130,1500,310,135,.36,16); rip=fbm(34,4); sky=np.clip((Y-1230)/420,0,1)
wat=mix(np.broadcast_to(C(28,74,92),(H,W,3)),np.broadcast_to(C(66,128,146),(H,W,3)),np.clip(.35+.3*sky+.12*rip,0,1)); gl=np.clip((cv2.GaussianBlur(fine,(0,0),2.2)*3+rip*.8-3.0),0,1)*np.exp(-((X-170)**2+(Y-1450)**2)/130**2); wat=wat+gl[...,None]*150
wat=wat*(1-.45*np.exp(-np.clip(-pd,0,None)/11))[...,None]
img=mix(img,np.broadcast_to(C(120,112,74),(H,W,3))*(1+.1*fine)[...,None],SM(pd-9,4)); img=mix(img,wat,SM(pd,2))
# trees from above: long shadow, then lit crowns
T=[(60,300,95),(210,235,80),(-10,470,70),(330,160,74),(1030,330,100),(905,215,86),(1075,480,64),(760,130,72),(560,95,80),(420,40,90),(1060,900,56),(1068,1080,60),(1015,1590,88),(1085,1700,90),(20,1690,95),(150,1800,90),(20,1850,80),(960,1790,72),(18,820,58),(8,1060,52),(100,120,110),(980,80,110),(260,60,90),(700,20,80)]
sh=np.zeros((H,W),np.float32)
for x,y,r in T: cv2.ellipse(sh,(int(x+r*.75),int(y+r*.62)),(int(r*1.12),int(r*.95)),40,0,360,1,-1)
sh=cv2.GaussianBlur(sh,(0,0),7); img=img*(1-.52*sh)[...,None]
for x,y,r in sorted(T,key=lambda t:-t[2]):
    hue=rng.choice(3); base=[C(48,92,36),C(62,104,38),C(38,80,42)][hue]
    for lay in range(5):
        q=1-lay*.17; n=int(26*q)+5
        for _ in range(n):
            a=rng.uniform(0,2*math.pi); e=rng.uniform(.0,.86)*r*q; px,py=x+math.cos(a)*e-lay*r*.035,y+math.sin(a)*e-lay*r*.035; s=r*rng.uniform(.13,.24)
            x0,x1,y0,y1=[int(v) for v in(max(0,px-s-3),min(W,px+s+3),max(0,py-s-3),min(H,py+s+3))]
            if x1<=x0 or y1<=y0: continue
            xx,yy=X[y0:y1,x0:x1],Y[y0:y1,x0:x1]; d=np.hypot(xx-px,yy-py)-s+fine[y0:y1,x0:x1]*2.2
            l=.52+.17*lay+.38*np.clip((-(xx-px)-(yy-py))/s,-1,1)*.6+.12*fine[y0:y1,x0:x1]; m=SM(d,3)
            img[y0:y1,x0:x1]=mix(img[y0:y1,x0:x1],base*l[...,None],m)
# hole and light
img=mix(img,np.broadcast_to(C(18,22,18),(H,W,3)),SM(np.hypot(X-CX,Y-CY)-9,1.5))
img=img*(1.06-.26*((X/W)*.5+(Y/H)*.5))[...,None]*np.array([.95,1.0,1.05]); vg=1-.30*np.clip(np.hypot((X-540)/900,(Y-930)/1250),0,1)**2.2; img*=vg[...,None]
cv2.imwrite('bg.png',np.clip(img*1.06,0,255).astype(np.uint8))
np.savez_compressed('m.npz',pd=pd.astype(np.float16)); 
