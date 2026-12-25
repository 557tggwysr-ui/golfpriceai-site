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
L = {"start1":"[excited] And we're under way! Defend that course!","start2":"[hushed, tense] Quiet please... aliens on the tee.","run3a":"[thrilled] That's three in a row!","run3b":"[shouting] You are on FIRE!","run3c":"[laughing, amazed] Three from three! Somebody check that club!","run3d":"[thrilled] Hat-trick! Oh, that is glorious golf!",
"run5a":"[screaming with excitement] Five in a row! Unbelievable scenes!","run5b":"[breathless] You can't miss! You simply cannot miss!","run8":"[losing his mind] Eight in a row! Somebody call the clubhouse!","broke":"[disappointed] Ohh... and the streak is gone.","eagle":"[thrilled] Two with one ball! That's an eagle!","albatross":"[screaming] Three with one ball! That's an albatross!",
"flag":"[alarmed] They've taken a flag!","last":"[urgent] Last flag! This is it! Do not let them have it!","buggy":"[relieved] The buggy is saved! Well played.","boss":"[dramatic, building] Oh my word... look at the size of that.","bossdown":"[screaming with joy] Down it goes! What a shot!","win":"[triumphant] The course is safe! Take a bow!","lose":"[gutted] They've taken the lot. Back to the range.",
"chase1":"[urgent] It's got the flag! After it!","chase2":"[panicked] Oi! Bring that back!","back1":"[relieved, laughing] Oh, you've got it back!","back2":"[amazed] Snatched it back! What a shot.","clutch1":"[breathless] Just in time. My heart.","clutch2":"[relieved] Oh, that was close.","bank":"[intrigued] Bank it... or play on?","playon1":"[delighted] Playing on! Brave. Or daft.","playon2":"[amused] One more hole? Go on, then.","potgone":"[wincing] Ooh. There goes half the pot.","nineteenth":"[triumphant] The nineteenth hole! Get them in!","trophy":"[proud] That's one for the trophy wall.","kev":"[wary] Kev's joined in. Stand back, everyone.","guest":"[surprised] Hang on. What's that doing here?",
"swarm":"[dramatic, urgent] It's a swarm! There's far too many of them!","lads":"[delighted, shouting] Here come the lads!","allyours":"[building] One hit left. It's all yours!"}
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
for f in sorted(pathlib.Path("play/lab/golf-vs-ufos/voice").glob("*.mp3")) + sorted(pathlib.Path("assets/social/audio/fourball").glob("u*.mp3")):
    d, t, s = judge(f); res["now/" + f.stem] = [round(d.get("england", 0), 3), round(d.get("us", 0), 3), max(d, key=d.get), t]; print("NOW", f.stem, res["now/" + f.stem], flush=True)
for n, t in L.items():
    plain = re.sub(r"\[.*?\]\s*", "", t); tag = re.match(r"\[(.*?)\]", t).group(1)
    for k, (txt, model, st, sty) in {"a": (f"[British accent] [{tag}] {plain}", "eleven_v4", .5, .4), "b": (f"[strong English accent] [{tag}] {plain}", "eleven_v4", .5, .4), "c": (f"[British accent] [{tag}] {plain}", "eleven_v4", 0.0, .6), "d": (f"[posh English cricket commentator] [{tag}] {plain}", "eleven_v4", .5, .5), "e": (plain, "eleven_multilingual_v2", .35, .55)}.items():
        b = {"text": txt, "model_id": model, "voice_settings": {"stability": st, "similarity_boost": .9, "style": sty}}
        try:
            mp3 = urllib.request.urlopen(urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{V}?output_format=mp3_44100_128", data=json.dumps(b).encode(), headers={"xi-api-key": K, "Content-Type": "application/json"}), timeout=120).read()
        except Exception as e:
            print("ERR", n, k, getattr(e, "code", e), getattr(e, "read", lambda: b"")()[:160]); continue
        f = O / "takes" / f"{n}-{k}.mp3"; f.write_bytes(mp3); d, h, s = judge(f)
        res[f"{n}-{k}"] = [round(d.get("england", 0), 3), round(d.get("us", 0), 3), max(d, key=d.get), h, round(right(plain, h), 2), round(s, 2)]; print("TAKE", n, k, res[f"{n}-{k}"], flush=True)
(O / "scores.json").write_text(json.dumps(res, indent=0))
