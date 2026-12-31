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
V = {"jess":"oW8bn5YtBB89X2nJ0DT9","danny":"gpYTodEbX9z98axldaGD","rob":"MLSOvrM2Tyi3okEfyOiI"}
ALT = {"jess":[("ruby","jUPSOpRcPt8GMPsWx5fy"),("beth","zH7TN9vEZAsEway9xWev")],"danny":[("james","yBXjgyIwt8fF3slvxWZi"),("george","j57KDF72L6gxbLk4sOo5")]}
ACC = {"jess":["[British accent]","[strong Southern English accent]"],"danny":["[strong London accent]","[strong Southern English accent]"],"rob":["[British accent]","[strong Northern English accent]"]}
L = {"glassA-jess":"[lively, straight to the point] Come from tennis? Stop doing this. Let it bounce. Then let it hit the glass.",
"glassB-jess":"[friendly, relaxed] Now it's coming back to you. Turn sideways. Give it room. And hit. See? Loads of time.",
"serveA-jess":"[dry, lively] Your serve isn't a weapon. But the pros still win about six in ten points when they serve.",
"serveB-jess":"[friendly, quick] It's what they do next. Put it near the side glass. Then go. Both of you, at the net.",
"sideA-jess":"[lively, straight to the point] Left or right? Here's your job. On the right, keep it going. Lob. Don't miss.",
"sideB-jess":"[friendly, quick] On the left, you finish it. One of you left-handed? They usually play on the right.",
"starA-jess":"[lively, curious] Forty all. Know what happens next? Somebody gets advantage. Lose it, and you're level again.",
"starB-jess":"[friendly, building up] You get one more go at that. Level a third time? That's the Star Point. One point wins the game. And the pair receiving pick the side.",
"starC-danny":"[triumphant] Yes! Get in!"}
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
    b = {"text": txt, "model_id": model, "voice_settings": {"stability": st, "similarity_boost": .9, "style": sty}}
    try:
        mp3 = urllib.request.urlopen(urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{v}?output_format=mp3_44100_128", data=json.dumps(b).encode(), headers={"xi-api-key": K, "Content-Type": "application/json"}), timeout=120).read()
    except Exception as e:
        print("ERR", name, getattr(e, "code", e), getattr(e, "read", lambda: b"")()[:160]); return
    f = O / "takes" / f"{name}.mp3"; f.write_bytes(mp3); score(name, f, plain)
def score(name, f, plain):
    d, h, s, at = judge(f); res[name] = [round(d.get("england", 0), 3), round(d.get("us", 0), 3), max(d, key=d.get), h, round(right(plain, h), 2), round(s, 2), at]; print("TAKE", name, res[name], flush=True)
for n, t in L.items():
    plain = re.sub(r"\[.*?\]\s*", "", t); tag = re.match(r"\[(.*?)\]", t).group(1); who = n.split("-")[1]; A = ACC[who]
    for k, (txt, model, st, sty) in {"m": (f"{A[1]} [{tag}] {plain}", "eleven_v4", .5, .3), "n": (f"{A[1]} [{tag}] {plain}", "eleven_v4", .6, .2), "f": (f"{A[0]} [{tag}] {plain}", "eleven_v4", .5, .4), "h": (f"{A[0]} [{tag}] {plain}", "eleven_v4", .35, .5), "i": (f"{A[1]} [{tag}] {plain}", "eleven_v4", .35, .5)}.items():
        take(f"{n}-{k}", V[who], txt, plain, model, st, sty)
(O / "scores3.json").write_text(json.dumps(res, indent=0))
