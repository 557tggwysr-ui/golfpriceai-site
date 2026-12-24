"""Throwaway on diag/fourball-voices, never merge: new commentator lines for Golf Vs UFOs."""
import json,os,urllib.request,pathlib
K=os.environ["ELEVENLABS_API_KEY"]; O=pathlib.Path("assets/social/audio/ufo"); O.mkdir(parents=True,exist_ok=True)
L={"chase1":"[urgent] It's got the flag! After it!","chase2":"[panicked] Oi! Bring that back!","back1":"[relieved, laughing] Oh, he's got it back!","back2":"[amazed] Snatched it back! What a shot.","clutch1":"[breathless] Just in time. My heart.","clutch2":"[relieved] Oh, that was close.",
"bank":"[intrigued] Bank it... or play on?","playon1":"[delighted] He's playing on! Brave. Or daft.","playon2":"[amused] One more hole? Go on, then.","potgone":"[wincing] Ooh. There goes half the pot.","nineteenth":"[triumphant] The nineteenth hole! Get them in!","trophy":"[proud] That's one for the trophy wall.","kev":"[wary] Kev's joined in. Stand back, everyone.","guest":"[surprised] Hang on. What's that doing here?"}
for n,t in L.items():
    b={"text":t,"model_id":"eleven_v4","voice_settings":{"stability":.35,"similarity_boost":.9,"style":.4}}
    try:
        d=urllib.request.urlopen(urllib.request.Request("https://api.elevenlabs.io/v1/text-to-speech/wiF43F1vngB3iRFsbWhJ?output_format=mp3_44100_128",data=json.dumps(b).encode(),headers={"xi-api-key":K,"Content-Type":"application/json"}),timeout=120).read()
        (O/f"{n}.mp3").write_bytes(d); print("GOT",n,len(d))
    except Exception as e: print("ERR",n,getattr(e,"code",e),getattr(e,"read",lambda:b"")()[:160])
