"""Throwaway on test/ufo-fourball-voices, never merge: Jess and Danny again, English accent."""
import json, os, re, subprocess, sys, urllib.request, pathlib
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "torch==2.5.1", "torchaudio==2.5.1", "--index-url", "https://download.pytorch.org/whl/cpu"], check=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "speechbrain==1.0.3", "huggingface_hub==0.25.2", "faster-whisper", "requests", "numpy<2.3"], check=True)
sys.path.insert(0, "scripts")
import numpy as np, torch
from faster_whisper import WhisperModel
from speechbrain.inference.classifiers import EncoderClassifier
import fourball_voices as FV
K = os.environ["ELEVENLABS_API_KEY"]; O = pathlib.Path("assets/social/audio/thursday-accent"); (O / "takes").mkdir(parents=True, exist_ok=True)
V = {"jess":"oW8bn5YtBB89X2nJ0DT9","danny":"gpYTodEbX9z98axldaGD"}
ALT = {"jess":[("ruby","jUPSOpRcPt8GMPsWx5fy"),("beth","zH7TN9vEZAsEway9xWev")],"danny":[("james","yBXjgyIwt8fF3slvxWZi"),("george","j57KDF72L6gxbLk4sOo5")]}
ACC = {"jess":["[British accent]","[strong Southern English accent]"],"danny":["[strong London accent]","[strong Southern English accent]"]}
L = {"1a-jess":"[panicking] We need a fourth. In TEN minutes!","1b-danny":"[cheeky, having an idea] What about... her?","1f-danny":"[exhausted, out of breath, hopeful] Same time... Thursday?",
"2a-jess":"[icy calm] Eight pounds, Danny. Since the fourteenth.","2b-danny":"[delighted] The fourteenth? That's today!","2c-jess":"[deadpan] Of December.","2d-danny":"[proud, triumphant] I got the drinks in!","3b-jess":"[dry, unimpressed] In padel, that's OUR point."}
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
    for k, (txt, model, st, sty) in {"f": (f"{A[0]} [{tag}] {plain}", "eleven_v4", .5, .4), "g": (f"{A[1]} [{tag}] {plain}", "eleven_v4", .5, .4), "h": (f"{A[0]} [{tag}] {plain}", "eleven_v4", .35, .5), "i": (f"{A[1]} [{tag}] {plain}", "eleven_v4", .35, .5), "k": (plain, "eleven_multilingual_v2", .35, .5)}.items():
        take(f"{n}-{k}", V[who], txt, plain, model, st, sty)
    if n[0] == "1":
        for an, av in ALT[who]:
            for k, st in (("f", .5), ("h", .3)): take(f"{n}-{an}{k}", av, f"{A[0]} [{tag}] {plain}", plain, "eleven_v4", st, .5)
OLD = {"1a-jess-1":"We need a fourth. In TEN minutes!","1b-danny-2":"What about her?","1c-claire-1":"I only gave Jess a lift.","1e-claire-1":"Oh. Did that go in?","1f-danny-2":"Same time Thursday?","2e-rob-1":"On my tab.","3a-rob-1":"In tennis, that's a winner.","3c-claire-1":"I saw nothing."}
for n, p in OLD.items(): score("OLD-" + n, pathlib.Path("assets/social/audio/thursday-lines") / f"{n}.mp3", p)
(O / "scores.json").write_text(json.dumps(res, indent=0))
