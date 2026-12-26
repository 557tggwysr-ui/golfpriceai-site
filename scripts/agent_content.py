"""Throwaway on test/ufo-fourball-voices, never merge: every Golf Vs UFOs commentator line again, one narrator, English accent."""
import json, os, re, subprocess, sys, urllib.request, pathlib
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "torch==2.5.1", "torchaudio==2.5.1", "--index-url", "https://download.pytorch.org/whl/cpu"], check=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "speechbrain==1.0.3", "huggingface_hub==0.25.2", "faster-whisper", "requests", "numpy<2.3"], check=True)
sys.path.insert(0, "scripts")
import numpy as np, torch
from faster_whisper import WhisperModel
from speechbrain.inference.classifiers import EncoderClassifier
import fourball_voices as FV
K = os.environ["ELEVENLABS_API_KEY"]; O = pathlib.Path("assets/social/audio/ufo"); (O / "takes").mkdir(parents=True, exist_ok=True)
V = "TdfSA3lJhYDuSNaJJ1GD"
V2 = {"dave":"1TE7ou3jyxHsyRehUuMB","phil":"4qy6wMAq6VeiLdadIajj","gaz":"DfE5EkknFF950NR6OMui","kev":"kOVqQImaJYcrUxZmjqgl","steve":"QMc6FU2Fkzs9Dkeq7swc"}
ACC = {"gaz":["[strong Cockney accent]","[London geezer]"],"kev":["[strong Essex accent]","[London pub accent]"],"phil":["[posh English accent]","[British accent]"],"dave":["[British accent]","[East London accent]"],"steve":["[strong Yorkshire accent]","[Northern English accent]"]}
L = {"u4a-phil": "[weary, precise] Four UFOs on the first tee. No booking.", "u4b-dave": "[breezy, confident] I'll sort it. I know the greenkeeper.", "u4c-gaz": "[shouting, thrilled] Carbon face! Listen to that! Carbon face!", "u4d-kev": "[laughing] He's hit the greenkeeper's shed!", "u4e-steve": "[flat, deadpan] Aye. Pass my flask.", "u5a-gaz": "[excited] I saw this on YouTube! Watch my hips!", "u5b-kev": "[laughing] Don't watch his hips. Nobody watch his hips!", "u5c-phil": "[smug] That's a two-shot penalty, Gaz.", "u5d-dave": "[cheeky] Give him that one. And give me mine.", "u5e-steve": "[flat, deadpan] Aye. Been a long day.", "u6a-dave": "[booming] Stand back. This is a driver hole.", "u6b-phil": "[dry] It's a flying saucer, David.", "u6c-kev": "[laughing] He's shouting fore at Martians!", "u6d-gaz": "[breathless, proud] Low spin! Did you hear how low that spin was?", "u6e-steve": "[flat, deadpan] Aye. Mind your backs.", "u7a-kev": "[giggling] I've not laughed this much since Gaz's buggy!", "u7b-gaz": "[indignant] That wasn't my fault! The buggy pulled left!", "u7c-phil": "[precise] Local rule. Alien craft are a free drop.", "u7d-dave": "[chancing it] I had that one. It clipped mine.", "u7e-steve": "[flat, deadpan] Aye. Is that the lot?", "u8a-phil": "[weary] Somebody should be filling in a card.", "u8b-dave": "[pleased with himself] Already done it. I'm three under.", "u8c-kev": "[laughing] Three under what? The table?", "u8d-gaz": "[shouting] Smashed it! Absolutely smashed it! Where did it go?", "u8e-steve": "[flat, deadpan] Aye. Nowt to it.", "u9a-gaz": "[jealous, amazed] It's got lights! Why has mine not got lights?", "u9b-dave": "[calm, smug] Swing easy, lads. Like me.", "u9c-kev": "[laughing hard] He's fallen over! Dave's fallen over!", "u9d-phil": "[dry] I'm putting that down as a practice swing.", "u9e-steve": "[flat, deadpan] Aye. Home time.", "k1-kev": "[delighted] You want me? Oh, this'll be good!", "k2-kev": "[cheerful] Right, who's got a spare club?", "k3-kev": "[whispering, giggling] Go on then. Nobody tell Phil.", "k4-kev": "[amazed, laughing] I hit one! I actually hit one!", "k5-kev": "[laughing] Oi! Come back, little fella!", "k6-kev": "[cheeky] Was that yours or mine? I'm having it!", "k7-kev": "[laughing] Missed it by a mile!", "k8-kev": "[laughing] I've lost another ball. That's twelve!", "swarm2": "[alarmed] Good grief, they're everywhere!", "swarm3": "[urgent] Here they all come! Where on earth is the marshal?", "allyours2": "[building] It's hanging by a thread. Finish it off!"}
ears = WhisperModel("small.en", compute_type="int8")
acc = EncoderClassifier.from_hparams(source="Jzuluaga/accent-id-commonaccent_ecapa", savedir="/tmp/acc")
names = [acc.hparams.label_encoder.ind2lab[i] for i in range(len(acc.hparams.label_encoder.ind2lab))]; print("LABELS", names)
def judge(path):
    x = FV.pcm(path); y = np.concatenate([x, x])[:16000 * 12]
    out = acc.classify_batch(torch.tensor(y.copy()).unsqueeze(0))[0].squeeze(); p = torch.softmax(out * (30 if out.max() <= 1.01 else 1), 0).tolist()
    d = dict(zip(names, p)); seg, _ = ears.transcribe(x, beam_size=5, condition_on_previous_text=False)
    return d, " ".join(s.text.strip() for s in seg), len(x) / 16000
def words(t): return FV.plain([w for w in re.sub(r"\[.*?\]", " ", t).replace("-", " ").replace("...", " ").split()])
import difflib
def right(a, b): return difflib.SequenceMatcher(None, "".join(words(a)), "".join(words(b)), autojunk=False).ratio()
res = {}
for n, t in L.items():
    plain = re.sub(r"\[.*?\]\s*", "", t); tag = re.match(r"\[(.*?)\]", t).group(1)
    who = n.split("-")[1] if "-" in n else None; v = V2[who] if who else V
    A = ACC[who] if who else ["[posh English cricket commentator]", "[strong English accent]"]
    for k, (txt, model, st, sty) in {"f": (f"{A[0]} [{tag}] {plain}", "eleven_v4", .5, .4), "g": (f"{A[1]} [{tag}] {plain}", "eleven_v4", .5, .4), "h": (f"{A[0]} [{tag}] {plain}", "eleven_v4", .35, .5), "i": (f"{A[0]} {plain}", "eleven_v4", .5, .2)}.items():
        b = {"text": txt, "model_id": model, "voice_settings": {"stability": st, "similarity_boost": .9, "style": sty}}
        try:
            mp3 = urllib.request.urlopen(urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{v}?output_format=mp3_44100_128", data=json.dumps(b).encode(), headers={"xi-api-key": K, "Content-Type": "application/json"}), timeout=120).read()
        except Exception as e:
            print("ERR", n, k, getattr(e, "code", e), getattr(e, "read", lambda: b"")()[:160]); continue
        f = O / "takes" / f"{n}-{k}.mp3"; f.write_bytes(mp3); d, h, s = judge(f)
        res[f"{n}-{k}"] = [round(d.get("england", 0), 3), round(d.get("us", 0), 3), max(d, key=d.get), h, round(right(plain, h), 2), round(s, 2)]; print("TAKE", n, k, res[f"{n}-{k}"], flush=True)
(O / "scores3.json").write_text(json.dumps(res, indent=0))
