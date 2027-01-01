"""Throwaway on diag/thursday-voices, never merge: more Golf Vs UFOs lines, several takes each, keeping the most English one that says the right words."""
import json, os, re, subprocess, sys, urllib.request, pathlib, difflib, time
from concurrent.futures import ThreadPoolExecutor
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "torch==2.5.1", "torchaudio==2.5.1", "--index-url", "https://download.pytorch.org/whl/cpu"], check=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "speechbrain==1.0.3", "huggingface_hub==0.25.2", "faster-whisper", "requests", "numpy<2.3"], check=True)
sys.path.insert(0, "scripts")
import numpy as np, torch
from faster_whisper import WhisperModel
from speechbrain.inference.classifiers import EncoderClassifier
import fourball_voices as FV
K = os.environ["ELEVENLABS_API_KEY"]; O = pathlib.Path("assets/social/audio/ufo-missing"); (O / "takes").mkdir(parents=True, exist_ok=True)
V = {"dave":"1TE7ou3jyxHsyRehUuMB","kev":"kOVqQImaJYcrUxZmjqgl","phil":"4qy6wMAq6VeiLdadIajj","gaz":"DfE5EkknFF950NR6OMui","steve":"QMc6FU2Fkzs9Dkeq7swc","narrator":"TdfSA3lJhYDuSNaJJ1GD"}
REC = json.loads(r'''{"g18": ["gaz", "shouting, breathless", "Boom! Did you hear that? Boom!"], "g20": ["gaz", "shouting, breathless", "Told you! I told you!"], "g22": ["gaz", "shouting, breathless", "It was straight on the range! Dead straight!"], "g23": ["gaz", "shouting, breathless", "It's the wind! Is it windy?"], "g24": ["gaz", "shouting, breathless", "It slipped! My hand slipped!"], "g26": ["gaz", "shouting, breathless", "It'll come back! Give it a minute!"], "g28": ["gaz", "shouting, breathless", "Full send! Full send!"], "g29": ["gaz", "shouting, breathless", "All of them! I'm hitting all of them!"], "g33": ["gaz", "shouting, breathless", "They've nicked it! They've nicked it!"], "g35": ["gaz", "shouting, breathless", "I'll get it back! Watch me!"], "g36": ["gaz", "shouting, breathless", "Get in! Get in! Get in!"], "g37": ["gaz", "shouting, breathless", "It's the driver! I said it was the driver!"], "g39": ["gaz", "indignant, loud", "It's not me! It's the clubs!"], "v28": ["kev", "laughing", "Everybody duck!"], "v37": ["kev", "laughing", "Drinks! Quick, before they come back!"], "k9": ["kev", "laughing", "I was told there'd be cake!"], "u10e": ["steve", "flat Yorkshire, deadpan", "Aye. Kettle's on."], "u11a": ["gaz", "shouting, breathless", "They're hovering! How are they hovering?"], "u11b": ["phil", "smug, precise", "Better balance than you, Gaz."], "u11c": ["dave", "cheeky, breezy", "I had one of them in the eighties."], "u11d": ["kev", "laughing", "You had a caravan, Dave!"], "u11e": ["steve", "flat Yorkshire, deadpan", "Aye. Nice caravan."], "u12c": ["gaz", "shouting, breathless", "I've hit the moon! I think I've hit the moon!"], "u12e": ["steve", "flat Yorkshire, deadpan", "Aye. It'll buff out."], "u13e": ["steve", "flat Yorkshire, deadpan", "Aye. Watch the daffodils."], "u14b": ["kev", "laughing", "He's made that up!"], "u14e": ["steve", "flat Yorkshire, deadpan", "Aye. It'll be down Thursday."], "u15a": ["gaz", "shouting, breathless", "I've got a new putter as well! Want to see it?"], "u15b": ["phil", "smug, precise", "Not now, Gaz."], "u15c": ["kev", "laughing", "He's brought a putter to an invasion!"], "u15d": ["dave", "cheeky, breezy", "That's in. I'm calling that in."], "u15e": ["steve", "flat Yorkshire, deadpan", "Aye. Shut the gate after."], "run3e": ["narrator", "excited", "Three on the bounce! Somebody's had a lesson!"], "run8c": ["narrator", "excited", "Eight on the spin! Stop the clocks!"], "flag3": ["narrator", "alarmed", "That's our flag! They've got our flag!"], "chase4": ["narrator", "urgent", "Flag on the move!"], "swarm4": ["narrator", "alarmed", "Look at them all! Somebody ring the lads!"], "nineteenth2": ["narrator", "excited", "The nineteenth hole! Mine's a shandy!"]}''')
CAP = 10000; used = [0]  # characters sent, about one credit each (John, 1 Jan 2027): stops there
ears = WhisperModel("small.en", compute_type="int8")
acc = EncoderClassifier.from_hparams(source="Jzuluaga/accent-id-commonaccent_ecapa", savedir="/tmp/acc")
names = [acc.hparams.label_encoder.ind2lab[i] for i in range(len(acc.hparams.label_encoder.ind2lab))]
def words(t): return FV.plain(re.sub(r"\[.*?\]", " ", t).replace("-", " ").replace("...", " ").split())
def right(a, b): return difflib.SequenceMatcher(None, "".join(words(a)), "".join(words(b)), autojunk=False).ratio()
def judge(path, plain):
    x = FV.pcm(path); y = np.concatenate([x, x])[:16000 * 12]
    out = acc.classify_batch(torch.tensor(y.copy()).unsqueeze(0))[0].squeeze(); p = torch.softmax(out * (30 if out.max() <= 1.01 else 1), 0).tolist(); d = dict(zip(names, p))
    h = " ".join(s.text.strip() for s in ears.transcribe(x, beam_size=5, condition_on_previous_text=False)[0])
    return [round(d.get("england", 0), 3), round(d.get("us", 0), 3), max(d, key=d.get), h, round(right(plain, h), 2), round(len(x) / 16000, 2)]
def speak(i, k):
    if used[0] > CAP: return None
    who, tag, line = REC[i]; g = who not in ("narrator",)
    lead = {"steve": "", "gaz": "[strong Southern English accent] " if k % 2 else "[British accent] ", "kev": "[British accent] " if k % 2 else "[strong Southern English accent] "}.get(who, "[British accent] ")
    st = .5 if not g else [.3, .1, .5, .4][k]
    b = {"text": f"{lead}[{tag}] {line}", "model_id": "eleven_v4", "voice_settings": {"stability": st, "similarity_boost": .85, "style": .5 if g else .4}}
    used[0] += len(b["text"])
    for n in range(4):
        try:
            f = O / "takes" / f"{i}-{k}.mp3"; f.write_bytes(urllib.request.urlopen(urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{V[who]}?output_format=mp3_44100_128", data=json.dumps(b).encode(), headers={"xi-api-key": K, "Content-Type": "application/json"}), timeout=120).read()); return f
        except Exception as e:
            print("ERR", i, k, getattr(e, "code", type(e).__name__)); time.sleep(3 * (n + 1))
res = {}; todo = list(REC)
for k in range(4):
    with ThreadPoolExecutor(3) as ex: files = dict(zip(todo, ex.map(lambda i: speak(i, k), todo)))
    for i, f in files.items():
        if f: res.setdefault(i, {})[str(k)] = judge(f, REC[i][2]); print("TAKE", i, k, res[i][str(k)], flush=True)
    good = lambda i: any(r[0] >= .8 and r[4] >= .88 for r in res.get(i, {}).values())
    if k >= 1: todo = [i for i in todo if not good(i) and (k < 2 or REC[i][0] not in ("gaz",))]
(O / "scores.json").write_text(json.dumps(res, indent=0))
