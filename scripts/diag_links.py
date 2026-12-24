"""One-off (24 Dec 2026, never merged): is the live site healthy, and does the price-alert sign-up answer properly? Nobody is signed up, no email is sent."""
import json,urllib.request,urllib.error,re,time
UA={"User-Agent":"Mozilla/5.0 (GolfPriceAI check)","Origin":"https://golfpriceai.com"}
def go(u,data=None,method=None,h={}):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,data=json.dumps(data).encode() if data is not None else None,method=method,headers={**UA,**({"content-type":"application/json"} if data is not None else {}),**h}),timeout=30); return r.status,dict(r.headers),r.read().decode("utf-8","replace")
    except urllib.error.HTTPError as e: return e.code,dict(e.headers),e.read().decode("utf-8","replace")
    except Exception as e: return repr(e)[:80],{},""
W="https://golfpriceai-alerts.golfpriceai.workers.dev"
for n,a in (("cors",dict(data=None,method="OPTIONS",h={"Access-Control-Request-Method":"POST","Access-Control-Request-Headers":"content-type"})),("bad email",dict(data={"email":"nope","model":"titleist-pro-v1-golf-balls"})),("robot trap",dict(data={"email":"x@example.com","website":"spam","model":"titleist-pro-v1-golf-balls"})),("bad budget",dict(data={"email":"nobody@golfpriceai.com","budget":"zzz-1"}))):
    s,h,b=go(W+"/subscribe",**a); print("ALERT",n,s,h.get("Access-Control-Allow-Origin") or h.get("access-control-allow-origin"),b[:150])
s,h,b=go(W+"/lookup",data={"ids":[]}); print("ALERT lookup",s,b[:100])
for u in ("/","/shop/","/shop.html","/prices/","/prices/drivers/","/prices/titleist-pro-v1-golf-balls/","/play/","/play/lab/golf-vs-ufos/","/societies/","/courses/","/prices/boxing-day/","/prices/january-sales/","/sitemap.xml","/data/models.json","/data/products.json","/data/deals-feed.xml","/robots.txt","/social/pack/"):
    t=time.time(); s,h,b=go("https://golfpriceai.com"+u); print("PAGE",u,s,len(b)//1024,"KB",round(time.time()-t,1),"s","noindex" if re.search(r'name="robots"[^>]*noindex',b[:12000]) else "", "form" if "gp-alert-form" in b else "", (h.get("Last-Modified") or "")[5:22])
