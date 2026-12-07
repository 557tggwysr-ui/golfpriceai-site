import urllib.request, time
UA="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"
def get(u, method="GET", data=None):
    t=time.time()
    try:
        r=urllib.request.urlopen(urllib.request.Request(u, method=method, data=data, headers={"User-Agent":UA,"Content-Type":"text/plain"}), timeout=20)
        b=r.read(); return r.status, len(b), round(time.time()-t,2), b[:160]
    except Exception as e:
        return getattr(e,"code","ERR"), 0, round(time.time()-t,2), str(e)[:160].encode()
def run():
    for u in ["https://golfpriceai.com/","https://golfpriceai.com/prices/titleist-pro-v1-golf-balls/","https://golfpriceai.com/prices/cobra-darkspeed-ls-driver/",
              "https://golfpriceai.com/js/site.js","https://golfpriceai.com/prices/drops/","https://golfpriceai-alerts.golfpriceai.workers.dev/"]:
        s,n,t,b=get(u); print("CHECK",s,n,t,u)
        if u.endswith(".js"): print("CHECK site.js has /signal view beacon:", b"" )
    s,n,t,b=get("https://golfpriceai-alerts.golfpriceai.workers.dev/signal","OPTIONS"); print("CHECK signal OPTIONS",s,t,b)
    s,n,t,b=get("https://golfpriceai.com/prices/titleist-pro-v1-golf-balls/")
    html=urllib.request.urlopen(urllib.request.Request("https://golfpriceai.com/prices/titleist-pro-v1-golf-balls/",headers={"User-Agent":UA}),timeout=20).read().decode("utf-8","ignore")
    print("CHECK alert form on price page:", 'gp-alert-form' in html, 'data-model="titleist-pro-v1-golf-balls"' in html, "site.js" in html)
    import re; print("CHECK script tags:", re.findall(r'<script[^>]+src="([^"]+)"', html)[:8])
