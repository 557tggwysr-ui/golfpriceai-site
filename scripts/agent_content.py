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
L = {"d1-dave": "[pleased with himself] Good choice. Put me down for a win.", "d2-dave": "[booming] Stand back. Big Dave's on the tee.", "d3-dave": "[breezy, confident] I'll have this wrapped up by the turn.", "d4-dave": "[proud] Did you see that? Never in doubt.", "d5-dave": "[cheeky] That's two. Call it three.", "d6-dave": "[chancing it] That one doesn't count.", "d7-dave": "[indignant] Somebody coughed.", "d8-dave": "[jubilant] Drinks are on Phil!", "d9-dave": "[muttering, sheepish] I'd like a recount.", "p1-phil": "[smug] Sensible choice. Thank you.", "p2-phil": "[crisp] Right. No mulligans, no gimmes.", "p3-phil": "[smug] Allow me to demonstrate.", "p4-phil": "[very pleased with himself] Textbook. Absolutely textbook.", "p5-phil": "[smug] As I keep telling you. Tempo.", "p6-phil": "[wounded pride] That was the wind.", "p7-phil": "[indignant] I'll be checking the rule book.", "p8-phil": "[proud] Card signed. Course saved.", "p9-phil": "[cold, indignant] I shall be writing to the committee.", "g1-gaz": "[ecstatic] Yes! New driver! Let's go!", "g2-gaz": "[shouting, excited] Watch this, lads! Watch this!", "g3-gaz": "[breathless] I've been working on my swing!", "g4-gaz": "[shouting, thrilled] Smashed it! Get in!", "g5-gaz": "[amazed] Ball speed! Look at that ball speed!", "g6-gaz": "[indignant] It's the shaft! It's got to be the shaft!", "g7-gaz": "[urgent] I'll find it! I know where it is!", "g8-gaz": "[ecstatic, shouting] We've saved the world! Get in!", "g9-gaz": "[crushed] I need a new driver.", "v1-kev": "[delighted, laughing] Me? Oh, you'll regret this!", "v2-kev": "[cheerful] Right then! Which end do I hold?", "v3-kev": "[excited, laughing] Somebody film this!", "v4-kev": "[amazed, laughing] Get in! Did that actually work?", "v5-kev": "[laughing] I wasn't even looking!", "v6-kev": "[laughing] Fore! Sorry! Fore!", "v7-kev": "[laughing hard] Miles off! Absolutely miles off!", "v8-kev": "[amazed] We won? We actually won?", "v9-kev": "[laughing] Well, that went well!", "s1-steve": "[flat, deadpan] Aye. Go on, then.", "s2-steve": "[flat, deadpan] Aye. Let's be having them.", "s3-steve": "[flat, deadpan] Aye. Hold my flask.", "s4-steve": "[flat, deadpan] Aye. That one's done.", "s5-steve": "[flat, deadpan] Aye. Nice and steady.", "s6-steve": "[flat, deadpan] Aye. Never mind.", "s7-steve": "[flat, deadpan] Aye. I've seen worse.", "s8-steve": "[flat, deadpan, faintly warm] Aye. Home for tea.", "s9-steve": "[flat, deadpan] Aye. Well. That's golf.", "giant": "[awestruck, building] Good heavens. Look at the size of that!", "giantdown": "[ecstatic] They've felled it! The giant is down!", "winshot": "[hushed, building] This could be it..."}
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
    for k, (txt, model, st, sty) in {"f": (f"{A[0]} [{tag}] {plain}", "eleven_v4", .5, .4), "g": (f"{A[1]} [{tag}] {plain}", "eleven_v4", .5, .4), "i": (f"{A[0]} {plain}", "eleven_v4", .5, .2)}.items():
        b = {"text": txt, "model_id": model, "voice_settings": {"stability": st, "similarity_boost": .9, "style": sty}}
        try:
            mp3 = urllib.request.urlopen(urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{v}?output_format=mp3_44100_128", data=json.dumps(b).encode(), headers={"xi-api-key": K, "Content-Type": "application/json"}), timeout=120).read()
        except Exception as e:
            print("ERR", n, k, getattr(e, "code", e), getattr(e, "read", lambda: b"")()[:160]); continue
        f = O / "takes" / f"{n}-{k}.mp3"; f.write_bytes(mp3); d, h, s = judge(f)
        res[f"{n}-{k}"] = [round(d.get("england", 0), 3), round(d.get("us", 0), 3), max(d, key=d.get), h, round(right(plain, h), 2), round(s, 2)]; print("TAKE", n, k, res[f"{n}-{k}"], flush=True)
(O / "scores4.json").write_text(json.dumps(res, indent=0))
