"""Throwaway on diag/fourball-voices, never merge: check the words with open-source Whisper on the runner."""
import subprocess,sys,pathlib,json
subprocess.run([sys.executable,"-m","pip","install","-q","faster-whisper"],check=True)
from faster_whisper import WhisperModel
m=WhisperModel("small.en",compute_type="int8"); out={}
import numpy as np
for f in sorted(pathlib.Path("assets/social/audio/takes2").glob("*.mp3")):
    wav=np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",str(f),"-f","f32le","-ac","1","-ar","16000","-"],capture_output=True).stdout,dtype=np.float32)
    s,_=m.transcribe(wav,word_timestamps=True,beam_size=5,condition_on_previous_text=False); w=[(x.word.strip(),round(x.start,2),round(x.end,2)) for g in s for x in g.words]
    out[f.stem]=w; print("TXT",f.stem,"|"," ".join(x[0] for x in w))
pathlib.Path("assets/social/audio/takes2/words.json").write_text(json.dumps(out))
