"""Throwaway on diag/fourball-voices, never merge: the 14 Fourball lines in John's five voices, two takes each."""
import json,os,urllib.request,pathlib
K=os.environ["ELEVENLABS_API_KEY"]; O=pathlib.Path("assets/social/audio/takes"); O.mkdir(parents=True,exist_ok=True)
V={"dave":"1TE7ou3jyxHsyRehUuMB","phil":"4qy6wMAq6VeiLdadIajj","gaz":"DfE5EkknFF950NR6OMui","kev":"kOVqQImaJYcrUxZmjqgl","steve":"QMc6FU2Fkzs9Dkeq7swc"}
L={"1a-dave":"[hopeful] That's good... isn't it?","1b-kev":"[amused] Let's see it.","1c-kev":"[laughing] Oh, Dave!","2a-gaz":"[shouting cheerfully] Three minutes, lads!","2b-steve":"[deadpan] That was two flasks ago.","2c-gaz":"[excited] Found it!",
"2d-phil":"[dry] That one's orange, Gaz. Yours was white.","3a-phil":"[smug] You're coming over the top, Gaz. Head still. Elbow in. Watch.","3b-kev":"[wincing] Ooh. That's the car park.","3c-phil":"[defensive] The wind took that.",
"4a-dave":"[casual] Put me down for a four.","4b-phil":"[counting, dry] Trees. Bunker. Other bunker. Three putts.","4c-dave":"[sheepish] ...Five, then.","4d-kev":"[delighted, sarcastic] Magnificent."}
for n,t in L.items():
    for k,st in (("a",.45),("b",.3)):
        b={"text":t,"model_id":"eleven_v4","voice_settings":{"stability":st,"similarity_boost":.9,"style":.35}}
        try:
            d=urllib.request.urlopen(urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{V[n.split('-')[1]]}?output_format=mp3_44100_128",data=json.dumps(b).encode(),headers={"xi-api-key":K,"Content-Type":"application/json"}),timeout=120).read()
            (O/f"{n}-{k}.mp3").write_bytes(d); print("GOT",n,k,len(d))
        except Exception as e: print("ERR",n,k,getattr(e,"code",e),getattr(e,"read",lambda:b"")()[:160])
