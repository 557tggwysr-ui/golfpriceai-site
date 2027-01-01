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
K = os.environ["ELEVENLABS_API_KEY"]; O = pathlib.Path("assets/social/audio/chats-3"); (O / "takes").mkdir(parents=True, exist_ok=True)
V = {"dave":"1TE7ou3jyxHsyRehUuMB","kev":"kOVqQImaJYcrUxZmjqgl","phil":"4qy6wMAq6VeiLdadIajj","gaz":"DfE5EkknFF950NR6OMui","steve":"QMc6FU2Fkzs9Dkeq7swc","jess":"oW8bn5YtBB89X2nJ0DT9","danny":"gpYTodEbX9z98axldaGD","rob":"MLSOvrM2Tyi3okEfyOiI","claire":"RU8huomG1ebFQW6nNko3"}
REC = json.loads(r'''{"sxA-danny": ["danny", "[strong London accent] [hushed, amazed] There's a man on court two! It's six a.m.!... [flat] Bins.... [baffled] He's on his own. He's hitting it against the glass.", "There's a man on court 2! It's 6am! Bins . He's on his own. He's hitting it against the glass."], "sxB-danny": ["danny", "[strong London accent] [slowly realising] He's stopped.... He's looking at his phone.", "He's stopped . He's looking at his phone."], "sxC-jess": ["jess", "[British accent] [sleepy, annoyed] Why are you awake, Danny?... [baffled] Who does that?... [suspicious, slow] Is that your hoodie, Rob?... [shouting] ROB!", "Why are you awake, Danny? Who does that? Is that your hoodie, Rob? ROB!"], "sxD-rob": ["rob", "[British accent] [far too casual] Could be anyone.... [stiff, dignified] It's a popular hoodie.... [quick, caught out] No, I'm not.", "Could be anyone . It's a popular hoodie . No, I'm not."], "sxE-claire": ["claire", "[British accent] [innocent] No idea.... [fond, amused] Oh, Rob.", "No idea . Oh, Rob."], "scA-dave": ["dave", "[British accent] [very proud] Eighty-two today, gents. Career best.... [confident] Then you'll know.... [breezy] That was a practice hole.", "82 today, gents. Career best . Then you'll know . That was a practice hole."], "scB-dave": ["dave", "[British accent] [hopeful] Did you count the gimmes?... [smug, touched] Thank you, Steve.", "Did you count the gimmes? Thank you, Steve."], "scC-phil": ["phil", "[British accent] [dry] I was with you, David.... You had a nine on the first.... [savouring it] I have the card. It's a hundred and four.", "I was with you, David . You had a 9 on the first . I have the card. It's 104."], "scD-phil": ["phil", "[British accent] [outraged] From FORTY feet, David!", "From FORTY feet, David!"], "scE-kev": ["kev", "[British accent] [delighted] Eighty-two! Well played, Dave!... [cracking up] Forty feet! Oh, Dave!", "82! Well played, Dave! Forty feet! Oh, Dave!"], "scF-gaz": ["gaz", "[strong Southern English accent] [loud, excited] Practice holes? I want practice holes! I want practice holes!", "Practice holes? I want practice holes! I want practice holes!"], "scG-steve": ["steve", "[flat Yorkshire, deadpan] Aye. Eighty-two's right enough.... [pause] That was after fourteen.", "Aye. 82's right enough . That was after 14."], "shA-gaz": ["gaz", "[strong Southern English accent] [loud, thrilled] Shorts! I'm wearing shorts!... They're on! They're on already!", "Shorts! I'm wearing shorts! They're on! They're on already!"], "shB-gaz": ["gaz", "[strong Southern English accent] [loud, teeth chattering] It's FREEZING! I can't feel my knees!... [overjoyed] Steve! You're a hero!", "It's FREEZING! I can't feel my knees! Steve! You're a hero!"], "shC-phil": ["phil", "[British accent] [precise] Fourteen degrees tomorrow, gents.... [strict] Long socks only. It's in the rules.", "14 degrees tomorrow, gents . Long socks only. It's in the rules."], "shD-kev": ["kev", "[British accent] [amused] It's March, Gaz.... [nosy] What happened in nineteen ninety-four?... [laughing hard] I can see them from the car park! They're blue!", "It's March, Gaz . What happened in 1994? I can see them from the car park! They're blue!"], "shE-dave": ["dave", "[British accent] [grand] I've not worn shorts since nineteen ninety-four.... [haunted, quiet] We don't talk about nineteen ninety-four.", "I've not worn shorts since 1994 . We don't talk about 1994."], "shF-steve": ["steve", "[flat Yorkshire, deadpan] Aye. Spare trousers in my bag.... [pause] A tenner.", "Aye. Spare trousers in my bag . A tenner."]}''')
import threading; LK = threading.Lock(); real = [0]
CAP = 3950; used = [0]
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
    who, text, line = REC[i]
    with LK:
        if used[0] + len(text) > CAP: print('CAP, not recording', i, k); return None
        used[0] += len(text)
    g = True; st = [.3, .1, .5, .4][k]
    b = {"text": text, "model_id": "eleven_v4", "voice_settings": {"stability": st, "similarity_boost": .85, "style": .5 if g else .4}}
    for n in range(4):
        try:
            f = O / "takes" / f"{i}-{k}.mp3"; RR = urllib.request.urlopen(urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{V[who]}?output_format=mp3_44100_128", data=json.dumps(b).encode(), headers={"xi-api-key": K, "Content-Type": "application/json"}), timeout=120); f.write_bytes(RR.read()); real[0] += int(RR.headers.get("character-cost") or 0); return f
        except Exception as e:
            print("ERR", i, k, getattr(e, "code", type(e).__name__)); time.sleep(3 * (n + 1))
res = {}; todo = list(REC)
for k in range(4):
    with ThreadPoolExecutor(3) as ex: files = dict(zip(todo, ex.map(lambda i: speak(i, k), todo)))
    for i, f in files.items():
        if f: res.setdefault(i, {})[str(k)] = judge(f, REC[i][2]); print("TAKE", i, k, res[i][str(k)][:6], flush=True)
    good = lambda i: any(r[0] >= .8 and r[4] >= .85 for r in res.get(i, {}).values())
    todo = [i for i in todo if not good(i)]
print("USED about", used[0], "| charged", real[0]); (O / "scores.json").write_text(json.dumps(res, indent=0))
