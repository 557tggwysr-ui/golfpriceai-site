"""Throwaway on diag/fourball-voices, never merge: lists candidate voices."""
import json,os,urllib.request,urllib.parse
K={"xi-api-key":os.environ["ELEVENLABS_API_KEY"]}
def g(u):
    try: return json.loads(urllib.request.urlopen(urllib.request.Request("https://api.elevenlabs.io"+u,headers=K),timeout=60).read())
    except Exception as e: print("ERR",u,getattr(e,"code",e),getattr(e,"read",lambda:b"")()[:200]); return {}
for v in g("/v1/voices").get("voices",[]): print("MINE",v["voice_id"],v["name"],v.get("labels"))
seen=set()
for q in ["yorkshire","lancashire","scouse","geordie","cockney","northern english","brummie","pub landlord","posh british","know it all british","gruff british","cheeky british","welsh","west country"]:
    for v in g("/v1/shared-voices?page_size=8&gender=male&language=en&search="+urllib.parse.quote(q)).get("voices",[]):
        if v["voice_id"] in seen: continue
        seen.add(v["voice_id"]); print("LIB",q,"|",v["voice_id"],"|",v["name"],"|",v.get("age"),v.get("accent"),v.get("use_case"),"|",(v.get("description") or "")[:150].replace("\n"," "),"|",v.get("cloned_by_count"),v.get("free_users_allowed"),v.get("rate"))
