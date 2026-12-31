"""Throwaway on test/ufo-fourball-voices, never merge: five padel tactics films, English voices."""
import json, os, re, subprocess, sys, urllib.request, pathlib
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "torch==2.5.1", "torchaudio==2.5.1", "--index-url", "https://download.pytorch.org/whl/cpu"], check=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "speechbrain==1.0.3", "huggingface_hub==0.25.2", "faster-whisper", "requests", "numpy<2.3"], check=True)
sys.path.insert(0, "scripts")
import numpy as np, torch
from faster_whisper import WhisperModel
from speechbrain.inference.classifiers import EncoderClassifier
import fourball_voices as FV
K = os.environ["ELEVENLABS_API_KEY"]; O = pathlib.Path("assets/social/audio/padel-tactics"); (O / "takes").mkdir(parents=True, exist_ok=True)
V = {"dave":"1TE7ou3jyxHsyRehUuMB","kev":"kOVqQImaJYcrUxZmjqgl","phil":"4qy6wMAq6VeiLdadIajj","gaz":"DfE5EkknFF950NR6OMui","steve":"QMc6FU2Fkzs9Dkeq7swc","jess":"oW8bn5YtBB89X2nJ0DT9","danny":"gpYTodEbX9z98axldaGD","rob":"MLSOvrM2Tyi3okEfyOiI","claire":"RU8huomG1ebFQW6nNko3"}
ALT = {"jess":[("ruby","jUPSOpRcPt8GMPsWx5fy"),("beth","zH7TN9vEZAsEway9xWev")],"danny":[("james","yBXjgyIwt8fF3slvxWZi"),("george","j57KDF72L6gxbLk4sOo5")]}
ACC = {"jess":["[British accent]","[strong Southern English accent]"],"danny":["[strong London accent]","[strong Southern English accent]"],"claire":["[British accent]","[strong Southern English accent]"],"rob":["[British accent]","[strong Northern English accent]"]}
L = {"tabA-jess":"[bright, friendly] Great game! That's eight pounds each, please.... [still polite] Danny, that's sixteen.... [patience going] Yes, Danny.... [tight, clipped] Twenty-four.... [sharp] Which one?... [furious, shouting] Thirty-two!... [icy sweet, slow] Not naming names.... Danny.",
"tabB-danny":"[cheerful, breezy] I'll get you next week!... [innocent] Is it eight pounds each?... [confident] I thought I'd paid that one.... [vague, shifty] The other one.... [hopeful, cheerful] Can I pay you Thursday?",
"tabC-rob":"[calm, brisk] Paid.","tabD-claire":"[bright, quick] Paid!",
"wedA-phil":"[grave, wounded] Somebody has my wedge.... [precise] It has my name on it. In capitals.... [flat, unimpressed] Like a wedge, David.... [snapping] Twice!... [slow, dawning realisation] David.",
"wedB-gaz":"[loud, breathless] Not me! Not me!... [panicking] It's been nicked! It's been NICKED!","wedC-kev":"[trying not to laugh] Here we go.... [bursting out laughing] Oh, DAVE!",
"wedD-dave":"[breezy, innocent] What does it look like?... [helpful] Have you checked your bag?... [dreamy, letting it slip] Lovely club, that. Lovely off the sand.","wedE-steve":"[flat Yorkshire, deadpan, calm] Aye. He's had my putter since March."}
ears = WhisperModel("small.en", compute_type="int8")
acc = EncoderClassifier.from_hparams(source="Jzuluaga/accent-id-commonaccent_ecapa", savedir="/tmp/acc")
names = [acc.hparams.label_encoder.ind2lab[i] for i in range(len(acc.hparams.label_encoder.ind2lab))]; print("LABELS", names)
def judge(path):
    x = FV.pcm(path); y = np.concatenate([x, x])[:16000 * 12]
    out = acc.classify_batch(torch.tensor(y.copy()).unsqueeze(0))[0].squeeze(); p = torch.softmax(out * (30 if out.max() <= 1.01 else 1), 0).tolist()
    d = dict(zip(names, p)); seg = list(ears.transcribe(x, beam_size=5, condition_on_previous_text=False, word_timestamps=True)[0])
    return d, " ".join(s.text.strip() for s in seg), len(x) / 16000, [round(float(w.start), 2) for s in seg for w in s.words]
def words(t): return FV.plain([w for w in re.sub(r"\[.*?\]", " ", t).replace("-", " ").replace("...", " ").split()])
import difflib
def right(a, b): return difflib.SequenceMatcher(None, "".join(words(a)), "".join(words(b)), autojunk=False).ratio()
res = {}
def take(name, v, txt, plain, model, st, sty):
    b = {"text": txt, "model_id": model, "voice_settings": {"stability": st, "similarity_boost": .85, "style": sty}}
    try:
        mp3 = urllib.request.urlopen(urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{v}?output_format=mp3_44100_128", data=json.dumps(b).encode(), headers={"xi-api-key": K, "Content-Type": "application/json"}), timeout=120).read()
    except Exception as e:
        print("ERR", name, getattr(e, "code", e), getattr(e, "read", lambda: b"")()[:160]); return
    f = O / "takes" / f"{name}.mp3"; f.write_bytes(mp3); score(name, f, plain)
def score(name, f, plain):
    d, h, s, at = judge(f); res[name] = [round(d.get("england", 0), 3), round(d.get("us", 0), 3), max(d, key=d.get), h, round(right(plain, h), 2), round(s, 2), at]; print("TAKE", name, res[name], flush=True)
for n, t in L.items():
    plain = re.sub(r"\[.*?\]\s*", "", t); tag = re.match(r"\[(.*?)\]", t).group(1); who = n.split("-")[1]; A = [""]
    G = who in ("dave", "kev", "phil", "gaz", "steve"); E = "[strong Southern English accent] "; B = "[British accent] "
    for k, (txt, model, st, sty) in {"a": ((t if G else E + t), "eleven_v4", .2 if G else .5, .6 if G else .3), "b": (B + t, "eleven_v4", .0 if G else .6, .6 if G else .2), "c": ((t if G else B + t), "eleven_v4", .4 if G else .5, .5 if G else .4), "d": (B + t, "eleven_v4", .3, .5)}.items():
        take(f"{n}-{k}", V[who], txt, plain, model, st, sty)
(O / "scores8.json").write_text(json.dumps(res, indent=0))
