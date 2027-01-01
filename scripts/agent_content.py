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
K = os.environ["ELEVENLABS_API_KEY"]; O = pathlib.Path("assets/social/audio/fourball-new"); (O / "takes").mkdir(parents=True, exist_ok=True)
V = {"dave":"1TE7ou3jyxHsyRehUuMB","kev":"kOVqQImaJYcrUxZmjqgl","phil":"4qy6wMAq6VeiLdadIajj","gaz":"DfE5EkknFF950NR6OMui","steve":"QMc6FU2Fkzs9Dkeq7swc","narrator":"TdfSA3lJhYDuSNaJJ1GD"}
REC = json.loads(r'''{"po-phil1": ["phil", "[British accent] [brisk, pleased with himself] Morning, gents. I've made a poll.", "Morning, gents. I've made a poll."], "po-phil2": ["phil", "[British accent] [precise] Eight o'clock, or half past eight?", "Eight o'clock, or half past eight?"], "po-dave1": ["dave", "[British accent] [breezy] Ten.", "Ten."], "po-phil3": ["phil", "[British accent] [clipped] Ten isn't an option, David.", "Ten isn't an option, David."], "po-gaz1": ["gaz", "[strong Southern English accent] [loud, excited] Voted! Voted twice!", "Voted! Voted twice!"], "po-kev1": ["kev", "[British accent] [laughing] He's voted for both!", "He's voted for both!"], "po-dave2": ["dave", "[British accent] [hopeful, cheeky] What about half ten?", "What about half ten?"], "po-phil4": ["phil", "[British accent] [losing patience] It's a poll, David. Not a menu.", "It's a poll, David. Not a menu."], "po-kev2": ["kev", "[British accent] [giggling] I've added bacon roll.", "I've added bacon roll."], "po-gaz2": ["gaz", "[strong Southern English accent] [loud, thrilled] Bacon roll's winning! Bacon roll's winning!", "Bacon roll's winning! Bacon roll's winning!"], "po-phil5": ["phil", "[British accent] [furious] That is NOT a tee time!", "That is not a tee time!"], "po-steve": ["steve", "[flat Yorkshire, deadpan] Aye. Booked it Monday. Nine o'clock.", "Aye. Booked it Monday. Nine o'clock."], "po-kev3": ["kev", "[British accent] [cracking up] Nine wasn't even on the poll!", "Nine wasn't even on the poll!"], "dr-gaz1": ["gaz", "[strong Southern English accent] [loud, salesman] Driver for sale! Hardly used! Hardly used!", "Driver for sale! Hardly used! Hardly used!"], "dr-phil1": ["phil", "[British accent] [dry, precise] You bought it on Tuesday, Gaz.", "You bought it on Tuesday, Gaz."], "dr-gaz2": ["gaz", "[strong Southern English accent] [loud, certain] It's the shaft! It's all wrong, that shaft!", "It's the shaft! It's all wrong, that shaft!"], "dr-dave1": ["dave", "[British accent] [cheeky, bargaining] A tenner. And half a sandwich.", "A tenner. And half a sandwich."], "dr-kev1": ["kev", "[British accent] [laughing] What's in the sandwich?", "What's in the sandwich?"], "dr-gaz3": ["gaz", "[strong Southern English accent] [loud, offended] It's worth a fortune! A fortune!", "It's worth a fortune! A fortune!"], "dr-phil2": ["phil", "[British accent] [smug] There's bark on it.", "There's bark on it."], "dr-gaz4": ["gaz", "[strong Southern English accent] [loud, defensive] That's a ball mark! That's a ball mark!", "That's a ball mark! That's a ball mark!"], "dr-kev2": ["kev", "[British accent] [laughing hard] What are your balls made of? Wood?", "What are your balls made of? Wood?"], "dr-dave2": ["dave", "[British accent] [casual] Fine. Just the sandwich.", "Fine. Just the sandwich."], "dr-gaz5": ["gaz", "[strong Southern English accent] [panicking] Has anyone seen my driver?", "Has anyone seen my driver?"], "dr-steve1": ["steve", "[flat Yorkshire, deadpan] Aye. I bought it. Goes dead straight.", "Aye. I bought it. Goes dead straight."], "dr-gaz6": ["gaz", "[strong Southern English accent] [quiet, hopeful] Can I have it back?", "Can I have it back?"], "dr-steve2": ["steve", "[flat Yorkshire, deadpan] Aye. [pause] No.", "Aye. No."], "28a-gaz": ["gaz", "[strong Southern English accent] [breathless, thrilled] It's DROPPED! The driver I WANT!", "It's dropped! The driver I want!"], "28b-phil": ["phil", "[British accent] [weary, precise] We KNOW, Gaz. [pause] Everyone who joined your link got the email.", "We know, Gaz. Everyone who joined your link got the email."], "28c-gaz": ["gaz", "[strong Southern English accent] [delighted, oblivious] Brilliant! Who's JOINED?", "Brilliant! Who's joined?"], "28d-steve": ["steve", "[flat, deadpan, still pouring] Aye. [pause] Your wife.", "Aye. Your wife."], "28e-gaz": ["gaz", "[strong Southern English accent] [quiet, horrified, slowly] Who sent her the link?", "...Who sent her the link?"], "28f-kev": ["kev", "[British accent] [cracking up, pointing] ME! [laughing]", "Me!"], "29a-kev": ["kev", "[British accent] [outraged, half laughing] Second! SECOND again! By ONE point!", "Second! Second again! By one point!"], "29b-phil": ["phil", "[British accent] [smug, precise, reading his phone] Third time this winter, Kevin.", "Third time this winter, Kevin."], "29c-kev": ["kev", "[British accent] [baffled, thumbing over his shoulder] So who keeps BEATING me?", "So who keeps beating me?"], "29d-steve": ["steve", "[flat, not looking up] Aye.", "Aye."]}''')
CAP = 7500; used = [0]
ears = WhisperModel("small.en", compute_type="int8")
acc = EncoderClassifier.from_hparams(source="Jzuluaga/accent-id-commonaccent_ecapa", savedir="/tmp/acc")
names = [acc.hparams.label_encoder.ind2lab[i] for i in range(len(acc.hparams.label_encoder.ind2lab))]
def words(t): return FV.plain(re.sub(r"\[.*?\]", " ", t).replace("-", " ").replace("...", " ").split())
def right(a, b): return difflib.SequenceMatcher(None, "".join(words(a)), "".join(words(b)), autojunk=False).ratio()
def judge(path, plain):
    x = FV.pcm(path); y = np.concatenate([x, x])[:16000 * 12]
    out = acc.classify_batch(torch.tensor(y.copy()).unsqueeze(0))[0].squeeze(); p = torch.softmax(out * (30 if out.max() <= 1.01 else 1), 0).tolist(); d = dict(zip(names, p))
    W = [(w.word.strip(), round(w.start, 2), round(w.end, 2)) for s in ears.transcribe(x, beam_size=5, condition_on_previous_text=False, word_timestamps=True)[0] for w in s.words]; h = " ".join(w[0] for w in W); loud = np.where(np.abs(x) > .015)[0]
    return [round(d.get("england", 0), 3), round(d.get("us", 0), 3), max(d, key=d.get), h, round(right(plain, h), 2), round(len(x) / 16000, 2), W, round(float(loud[0]) / 16000, 2) if len(loud) else 0]
def speak(i, k):
    if used[0] > CAP: return None
    who, text, line = REC[i]; used[0] += len(text); g = True; st = [.3, .1, .5, .4][k]
    b = {"text": text, "model_id": "eleven_v4", "voice_settings": {"stability": st, "similarity_boost": .85, "style": .5 if g else .4}}
    for n in range(4):
        try:
            f = O / "takes" / f"{i}-{k}.mp3"; f.write_bytes(urllib.request.urlopen(urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{V[who]}?output_format=mp3_44100_128", data=json.dumps(b).encode(), headers={"xi-api-key": K, "Content-Type": "application/json"}), timeout=120).read()); return f
        except Exception as e:
            print("ERR", i, k, getattr(e, "code", type(e).__name__)); time.sleep(3 * (n + 1))
res = {}; todo = list(REC)
for k in range(4):
    with ThreadPoolExecutor(3) as ex: files = dict(zip(todo, ex.map(lambda i: speak(i, k), todo)))
    for i, f in files.items():
        if f: res.setdefault(i, {})[str(k)] = judge(f, REC[i][2]); print("TAKE", i, k, res[i][str(k)][:6], flush=True)
    good = lambda i: any(r[0] >= .8 and r[4] >= .88 for r in res.get(i, {}).values())
    if k >= 1: todo = [i for i in todo if not good(i) and (k < 2 True)]
print("USED about", used[0]); (O / "scores.json").write_text(json.dumps(res, indent=0))
