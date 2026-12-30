"""Throwaway on diag/thursday-voices, never merge: records The Thursday Club, episodes 1 to 3, two takes a line, with word times."""
import json,os,pathlib,subprocess,sys,urllib.request
K=os.environ["ELEVENLABS_API_KEY"]; O=pathlib.Path("assets/social/audio/thursday-lines"); O.mkdir(parents=True,exist_ok=True)
V={"jess":"oW8bn5YtBB89X2nJ0DT9","danny":"gpYTodEbX9z98axldaGD","claire":"RU8huomG1ebFQW6nNko3","rob":"MLSOvrM2Tyi3okEfyOiI"}
L={"1a-jess":"[panicking, wide-eyed] We need a fourth. [horrified] In TEN minutes!","1b-danny":"[cheeky, slowly having an idea] What about... her?","1c-claire":"[surprised, polite, a little defensive] I only gave Jess a lift.",
"1d-danny":"[huge battle roar, full effort] HAAAAARGH!","1e-claire":"[innocent, mildly surprised] Oh. [pause] Did that go in?","1f-danny":"[flat out on the floor, exhausted, out of breath, hopeful] Same time... Thursday?",
"2a-jess":"[icy calm] Eight pounds, Danny. Since the fourteenth.","2b-danny":"[delighted, thinks he's got away with it] The fourteenth? That's today!","2c-jess":"[deadpan, slow] Of December.",
"2d-danny":"[proud, triumphant] I got the drinks in!","2e-rob":"[reading in disbelief] On... MY tab.","2f-rob":"[weary sigh] Same time Thursday?",
"3a-rob":"[very pleased with himself] In tennis, that's a winner.","3b-jess":"[dry, unimpressed] In padel, that's OUR point.","3c-claire":"[conspiratorial whisper, amused] I saw nothing.","3d-rob":"[mortified, trying to recover] Same time Thursday?"}
for n,t in L.items():
    for k,st in ((1,.0),(2,.3)):
        b={"text":t,"model_id":"eleven_v4","voice_settings":{"stability":st,"similarity_boost":.85,"style":.6}}
        try:
            d=urllib.request.urlopen(urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{V[n.split('-')[1]]}?output_format=mp3_44100_128",data=json.dumps(b).encode(),headers={"xi-api-key":K,"Content-Type":"application/json"}),timeout=120).read()
            (O/f"{n}-{k}.mp3").write_bytes(d)
        except Exception as e: print("ERR",n,k,getattr(e,"code",e),getattr(e,"read",lambda:b"")()[:160])
try:
    subprocess.run([sys.executable,"-m","pip","install","-q","faster-whisper"],check=True)
    import numpy as np
    from faster_whisper import WhisperModel
    m=WhisperModel("small.en",compute_type="int8")
    for f in sorted(O.glob("*.mp3")):
        x=np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",str(f),"-f","f32le","-ac","1","-ar","16000","-"],capture_output=True,check=True).stdout,np.float32)
        s,_=m.transcribe(x,word_timestamps=True); print("HEARD",f.stem,f"{len(x)/16000:.2f}","|"," ".join(f"{w.word.strip()}@{w.start:.2f}" for q in s for w in q.words))
except Exception as e: print("whisper check skipped",repr(e)[:200])
