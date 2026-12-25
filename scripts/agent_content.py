"""Throwaway on diag/fourball-voices, never merge: the 14 Fourball lines with character, three takes each."""
import json,os,urllib.request,pathlib
K=os.environ["ELEVENLABS_API_KEY"]; O=pathlib.Path("assets/social/audio/takes2"); O.mkdir(parents=True,exist_ok=True)
V={"dave":"1TE7ou3jyxHsyRehUuMB","phil":"4qy6wMAq6VeiLdadIajj","gaz":"DfE5EkknFF950NR6OMui","kev":"kOVqQImaJYcrUxZmjqgl","steve":"QMc6FU2Fkzs9Dkeq7swc"}
L={"1a-dave":"[wheedling, hopeful] That's good, that... [nervous chuckle] isn't it? ...Lads?",
"1b-kev":"[trying not to laugh] Ooh, no no no. Let's see it, Dave.",
"1c-kev":"[bursts out laughing] Oh, DAVE! [wheezing laugh]",
"2a-gaz":"[shouting across a field, totally confident] Three minutes, lads! I saw it come down!",
"2b-steve":"[slurps tea] [flat, deadpan] Aye. He said that two flasks ago.",
"2c-gaz":"[shouting, triumphant] GOT IT! Told ya! Told ya!",
"2d-phil":"[slow, weary, precise] That one's orange, Gaz. [sighs] Yours... was white.",
"3a-phil":"[smug, patronising] No, no, no, Gaz. Over the top again. [inhales] Head still. Elbow in... Watch, and learn.",
"3b-kev":"[sharp intake of breath] Oooh! [giggling] That's the car park, that.",
"3c-phil":"[clears throat] [stiff, wounded pride] The wind... took that.",
"4a-dave":"[breezy, far too casual] Yeah, stick me down for a four, Phil.",
"4b-phil":"[reading out a charge sheet, dry] Trees. Bunker. OTHER bunker. [pause] Three putts, David.",
"4c-dave":"[long pause] [sheepish, muttering] ...Go on, then. Five.",
"4d-kev":"[slow, delighted, sarcastic] Oh, magnificent. [laughs]"}
for n,t in L.items():
    for k,st in (("a",.4),("b",.2),("c",.0)):
        b={"text":t,"model_id":"eleven_v4","voice_settings":{"stability":st,"similarity_boost":.85,"style":.6}}
        try:
            d=urllib.request.urlopen(urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{V[n.split('-')[1]]}?output_format=mp3_44100_128",data=json.dumps(b).encode(),headers={"xi-api-key":K,"Content-Type":"application/json"}),timeout=120).read()
            (O/f"{n}-{k}.mp3").write_bytes(d); print("GOT",n,k,len(d))
        except Exception as e: print("ERR",n,k,getattr(e,"code",e),getattr(e,"read",lambda:b"")()[:160])
