"""Throwaway on diag/fourball-voices, never merge: 20 English voice samples for The Fourball."""
import json,os,urllib.request,pathlib
K=os.environ["ELEVENLABS_API_KEY"]; O=pathlib.Path("assets/social/audio/samples"); O.mkdir(parents=True,exist_ok=True)
V=[("eaststeve","1TE7ou3jyxHsyRehUuMB"),("cockneybob","DfE5EkknFF950NR6OMui"),("cockneyrob","6IUIqs7sZRyCUdspRsZy"),("cockneyjim","sQGQZsvZ9uPuxtTy1uNh"),("cockneyjohn","2LslKNCAKrrgSuf8fLbc"),("essexdave","0m71kiyu84bdUcKDzG0L"),("essexharry","kOVqQImaJYcrUxZmjqgl"),
("yorksjonathan","3ltjNBE5ajWuYDKAwYOA"),("yorksnige","QMc6FU2Fkzs9Dkeq7swc"),("sheffieldcraig","G9CHCYoBnKw0HOtpgKf9"),("yorksryan","EvfUC5EzfWjmoPWebkXG"),("lancswoodstock","tsZIuoP32cHvWfs5aIPK"),("lancsandy","CykdO0j5SUxVoZ4PxHhQ"),("scouselad","mNovOP4mNeHAKXtmGMB0"),("scousematthew","m3ERpbBFjTAqD5PJozID"),
("geordiepeter","xg0VZEBjTXUQKKWLnC3h"),("geordiejosh","TockUyWWZDWGrk7QuzTF"),("weststeve","33aGKIlf0SKhTTaSWPVO"),("poshtimothy","qkG6pQFWpZTnYnoQZGFs"),("rproger","4qy6wMAq6VeiLdadIajj"),("geordiemick","QMTUFSCSJ3j0mUEqU3BQ"),("rpnathaniel","wiF43F1vngB3iRFsbWhJ"),("mikenorth","S1GxattMxHrXozy2QM7J"),("rpjames","0c8J1N1i3sIcgiJsow0W")]
T="Put me down for a four. What? That one was a practice swing! Whose round is it, anyway?"
for n,v in V:
    for model in ("eleven_v4","eleven_multilingual_v2"):
        b={"text":T,"model_id":model,"voice_settings":{"stability":.5,"similarity_boost":.9,"style":.25}}
        try:
            d=urllib.request.urlopen(urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{v}?output_format=mp3_44100_128",data=json.dumps(b).encode(),headers={"xi-api-key":K,"Content-Type":"application/json"}),timeout=120).read()
            (O/f"{n}.mp3").write_bytes(d); print("GOT",n,model,len(d)); break
        except Exception as e: print("ERR",n,model,getattr(e,"code",e),getattr(e,"read",lambda:b"")()[:160])
