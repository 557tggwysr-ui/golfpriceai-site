"""Throwaway on diag/thursday-voices, never merge: lists British library voices for The Thursday Club. Uses no credits."""
import json,os,urllib.request,urllib.parse
K=os.environ["ELEVENLABS_API_KEY"]
def get(p,**q):
    u=f"https://api.elevenlabs.io/v1/{p}?"+urllib.parse.urlencode(q)
    return json.loads(urllib.request.urlopen(urllib.request.Request(u,headers={"xi-api-key":K}),timeout=60).read())
seen=set()
for g in ("female","male"):
    for age in ("young","middle_aged"):
        for uc in ("conversational","characters_animation","social_media"):
            try: v=get("shared-voices",page_size=30,gender=g,age=age,accent="british",language="en",use_cases=uc,sort="cloned_by_count")["voices"]
            except Exception as e: print("ERR",g,age,uc,getattr(e,"code",e),getattr(e,"read",lambda:b"")()[:150]); continue
            for x in v:
                if x["voice_id"] in seen: continue
                seen.add(x["voice_id"])
                print("V|"+"|".join(str(x.get(k) or "").replace("\n"," ")[:170] for k in ("voice_id","name","gender","age","descriptive","use_case","cloned_by_count","rate","free_users_allowed","description")))
