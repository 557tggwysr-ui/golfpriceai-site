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
L = {"d10-dave": "[booming, delighted] Now THAT is a golf ball!", "d11-dave": "[proud] Say hello to the big one!", "p10-phil": "[crisp, smug] Two-shot penalty. Each.", "p11-phil": "[precise] Rule one. No parking on the fairway.", "g10-gaz": "[shouting, ecstatic] New driver! New driver! New driver!", "g11-gaz": "[breathless] I can't stop! I can't stop swinging!", "v10-kev": "[laughing hard] Ha! Watch this one go!", "v11-kev": "[laughing] It's still going! It's still going!", "s10-steve": "[flat, deadpan] Aye. Just the one, then.", "s11-steve": "[flat, deadpan] Aye. Mind out.", "g7-gaz": "[urgent] I'll find it! I know exactly where it is!", "s1-steve": "[flat, deadpan] Aye. Go on, then.", "s2-steve": "[flat, deadpan] Aye. Let's be having them.", "s5-steve": "[flat, deadpan] Aye. Nice and steady."}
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
    for k, (txt, model, st, sty) in {"f": (f"{A[0]} [{tag}] {plain}", "eleven_v4", .5, .4), "g": (f"{A[1]} [{tag}] {plain}", "eleven_v4", .5, .4), "i": (f"{A[0]} {plain}", "eleven_v4", .5, .2), "m": (f"{A[1]} {plain}", "eleven_v4", .5, .2), "n": (plain, "eleven_v4", .5, .2)}.items():
        b = {"text": txt, "model_id": model, "voice_settings": {"stability": st, "similarity_boost": .9, "style": sty}}
        try:
            mp3 = urllib.request.urlopen(urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{v}?output_format=mp3_44100_128", data=json.dumps(b).encode(), headers={"xi-api-key": K, "Content-Type": "application/json"}), timeout=120).read()
        except Exception as e:
            print("ERR", n, k, getattr(e, "code", e), getattr(e, "read", lambda: b"")()[:160]); continue
        f = O / "takes" / f"{n}-{k}.mp3"; f.write_bytes(mp3); d, h, s = judge(f)
        res[f"{n}-{k}"] = [round(d.get("england", 0), 3), round(d.get("us", 0), 3), max(d, key=d.get), h, round(right(plain, h), 2), round(s, 2)]; print("TAKE", n, k, res[f"{n}-{k}"], flush=True)
(O / "scores5.json").write_text(json.dumps(res, indent=0))
