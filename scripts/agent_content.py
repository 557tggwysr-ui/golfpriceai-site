"""Throwaway on diag/fourball-voices, never merge: records the Golf Vs UFOs commentary."""
import json,os,urllib.request,pathlib
K=os.environ["ELEVENLABS_API_KEY"]; O=pathlib.Path("assets/social/audio/gvu"); O.mkdir(parents=True,exist_ok=True)
V="TdfSA3lJhYDuSNaJJ1GD"
L={"start1":"[excited] And we're under way! Defend that course!","start2":"[hushed, tense] Quiet please... aliens on the tee.",
"run3a":"[thrilled] That's three in a row!","run3b":"[shouting] He is on FIRE!","run3c":"[laughing, amazed] Three from three! Somebody check that club!","run3d":"[thrilled] Hat-trick! Oh, that is glorious golf!",
"run5a":"[screaming with excitement] Five in a row! Unbelievable scenes!","run5b":"[breathless] He can't miss! He simply cannot miss!","run8":"[losing his mind] Eight in a row! Somebody call the clubhouse!",
"broke":"[disappointed] Ohh... and the streak is gone.","eagle":"[thrilled] Two with one ball! That's an eagle!","albatross":"[screaming] Three with one ball! That's an albatross!",
"flag":"[alarmed] They've taken a flag!","last":"[urgent] Last flag! This is it! Do not let them have it!","buggy":"[relieved] The buggy is saved! Good man.",
"boss":"[dramatic, building] Oh my word... look at the size of that.","bossdown":"[screaming with joy] Down it goes! What a shot!","win":"[triumphant] The course is safe! Take a bow!","lose":"[gutted] They've taken the lot. Back to the range."}
for n,t in L.items():
    b={"text":t.replace("He is on","You are on").replace("He can't miss! He simply","You can't miss! You simply").replace("Good man","Well played"),"model_id":"eleven_v4","voice_settings":{"stability":0.0,"similarity_boost":.8,"style":.6}}
    try:
        d=urllib.request.urlopen(urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{V}?output_format=mp3_44100_128",data=json.dumps(b).encode(),headers={"xi-api-key":K,"Content-Type":"application/json"}),timeout=120).read()
        (O/f"{n}.mp3").write_bytes(d); print("GOT",n,len(d))
    except Exception as e: print("ERR",n,getattr(e,"code",e),getattr(e,"read",lambda:b"")()[:160])
