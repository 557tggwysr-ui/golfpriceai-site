"""Throwaway on diag/thursday-voices, never merge: voice samples for The Thursday Club, each checked by ear (Whisper)."""
import json,os,pathlib,subprocess,sys,urllib.request
K=os.environ["ELEVENLABS_API_KEY"]; O=pathlib.Path("assets/social/audio/thursday-samples"); O.mkdir(parents=True,exist_ok=True)
C={"jess":("[panicking] We need a fourth. [horrified] In ten minutes!",[("verity","oW8bn5YtBB89X2nJ0DT9"),("daisy","MJqcNjMbvfGUxatGjPcI"),("beth","zH7TN9vEZAsEway9xWev"),("katie","zxPaDs5RuZh7fQDkY6mP")]),
"danny":("[cheeky, having an idea] Ooh... what about her? [hopeful] Same time Thursday?",[("james","yBXjgyIwt8fF3slvxWZi"),("john","WzmlX931X1K9JlyMCDRq"),("jack","gpYTodEbX9z98axldaGD"),("jofra","L6s7ahP9mHOb2S1Qynng")]),
"claire":("[surprised, polite] I only gave Jess a lift. [innocent, mildly surprised] Oh. Did that go in?",[("maria","RU8huomG1ebFQW6nNko3"),("kay","vBRU4ztAu1MfP8arDoB3"),("anna","exsUS4vynmxd379XN4yO"),("katy","fxQ8pIRFOvD6uqZ3Aer8")]),
"rob":("[very pleased with himself] In tennis, that's a winner. [flat, deadpan] On my tab. Again.",[("jay","c8MZcZcr0JnMAwkwnTIu"),("marcus","MLSOvrM2Tyi3okEfyOiI"),("sael","aGv5jHWKBy8K5xKvYeSX"),("smith","ssHwp0KCFDTGtFbiUYl6")])}
for who,(t,vs) in C.items():
    for n,v in vs:
        b={"text":t,"model_id":"eleven_v4","voice_settings":{"stability":.2,"similarity_boost":.85,"style":.5}}
        try:
            d=urllib.request.urlopen(urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{v}?output_format=mp3_44100_128",data=json.dumps(b).encode(),headers={"xi-api-key":K,"Content-Type":"application/json"}),timeout=120).read()
            (O/f"{who}-{n}.mp3").write_bytes(d); print("GOT",who,n,len(d))
        except Exception as e: print("ERR",who,n,getattr(e,"code",e),getattr(e,"read",lambda:b"")()[:160])
try:
    subprocess.run([sys.executable,"-m","pip","install","-q","faster-whisper"],check=True)
    import numpy as np
    from faster_whisper import WhisperModel
    m=WhisperModel("small.en",compute_type="int8")
    for f in sorted(O.glob("*.mp3")):
        x=np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",str(f),"-f","f32le","-ac","1","-ar","16000","-"],capture_output=True,check=True).stdout,np.float32)
        s,_=m.transcribe(x); print("HEARD",f.stem,"|"," ".join(q.text.strip() for q in s))
except Exception as e: print("whisper check skipped",repr(e)[:200])
