"""Throwaway on diag/fourball-voices, never merge: transcribe the takes to check the words."""
import json,os,urllib.request,pathlib,uuid
K=os.environ["ELEVENLABS_API_KEY"]
for f in sorted(pathlib.Path("assets/social/audio/takes2").glob("*.mp3")):
    bd=uuid.uuid4().hex; body=b"".join([f"--{bd}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode() for k,v in (("model_id","scribe_v1"),("language_code","en"),("tag_audio_events","true"))])+f"--{bd}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.mp3\"\r\nContent-Type: audio/mpeg\r\n\r\n".encode()+f.read_bytes()+f"\r\n--{bd}--\r\n".encode()
    try: print("TXT",f.stem,"|",json.loads(urllib.request.urlopen(urllib.request.Request("https://api.elevenlabs.io/v1/speech-to-text",data=body,headers={"xi-api-key":K,"Content-Type":f"multipart/form-data; boundary={bd}"}),timeout=120).read())["text"])
    except Exception as e: print("TXT",f.stem,"ERR",getattr(e,"code",e),getattr(e,"read",lambda:b"")()[:200])
