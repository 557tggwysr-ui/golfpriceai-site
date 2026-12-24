"""Throwaway on diag/fourball-voices, never merge: records the Fourball lines."""
import json,os,urllib.request,pathlib
K=os.environ["ELEVENLABS_API_KEY"]; O=pathlib.Path("assets/social/audio/fourball"); O.mkdir(parents=True,exist_ok=True)
V={"dave":"7rQX8r6PVq3gfJ8rZzyE","daveB":"1TE7ou3jyxHsyRehUuMB","kev":"yBXjgyIwt8fF3slvxWZi","kevB":"0m71kiyu84bdUcKDzG0L","phil":"Qnp3tqhQHIbPOCt45v0T","gaz":"IodXj5ztV6BBsLM59iBW","steve":"m1JdxoylOYG8QBo8giNn"}
L=[("1a","dave","[hopeful] That's good... isn't it?"),("1b","kev","[deadpan] Let's see it."),("1c","kev","[bursts out laughing] Oh, Dave!"),
("2a","gaz","[urgent] Three minutes, lads!"),("2b","steve","[calm, dry] That was two flasks ago."),("2c","gaz","[delighted] Found it!"),("2d","phil","[withering] That one's orange, Gareth. Yours was white."),
("3a","phil","[smug] You're coming over the top, Gary. Head still. Elbow in. Watch."),("3b","kev","[wincing] Ooh. That's the car park."),("3c","phil","[quickly] The wind took that."),
("4a","dave","[proudly] Put me down for a four."),("4b","phil","[dry] Trees. Bunker. Other bunker. Three putts."),("4c","dave","[grudging] ...Five, then."),("4d","kev","[slow, sarcastic] Magnificent."),
("1a","daveB","[hopeful] That's good... isn't it?"),("4a","daveB","[proudly] Put me down for a four."),("1b","kevB","[deadpan] Let's see it."),("3b","kevB","[wincing] Ooh. That's the car park.")]
L[6]=("2d","phil","[withering] That one's orange, Gaz. Yours was white."); L[7]=("3a","phil","[smug] You're coming over the top, Gaz. Head still. Elbow in. Watch.")
for n,w,t in L:
    for model in ("eleven_v4","eleven_v3","eleven_multilingual_v2"):
        import re
        tx=t if model!="eleven_multilingual_v2" else re.sub(r"\[[^\]]*\]\s*","",t)
        b={"text":tx,"model_id":model,"voice_settings":{"stability":.5 if model!="eleven_multilingual_v2" else .45,"similarity_boost":.8,"style":.4}}
        try:
            d=urllib.request.urlopen(urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{V[w]}?output_format=mp3_44100_128",data=json.dumps(b).encode(),headers={"xi-api-key":K,"Content-Type":"application/json"}),timeout=120).read()
            (O/f"{n}-{w}.mp3").write_bytes(d); print("GOT",n,w,model,len(d)); break
        except Exception as e: print("ERR",n,w,model,getattr(e,"code",e),getattr(e,"read",lambda:b"")()[:160])
