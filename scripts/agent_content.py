"""Throwaway on diag/thursday-voices, never merge: does the voice key work? One word, no numbers printed."""
import json, os, urllib.request, urllib.error
K = os.environ["ELEVENLABS_API_KEY"]
def go(url, body=None):
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(body).encode() if body else None, headers={"xi-api-key": K, "Content-Type": "application/json"}), timeout=60); return r.read(), None
    except urllib.error.HTTPError as e:
        try: d = json.loads(e.read()).get("detail", {}); return None, f"{e.code} {d.get('status') or d.get('code')}"
        except Exception: return None, str(e.code)
a, e = go("https://api.elevenlabs.io/v1/text-to-speech/QMc6FU2Fkzs9Dkeq7swc?output_format=mp3_44100_128", {"text": "Aye.", "model_id": "eleven_v4"})
print("PING voice:", "works" if a else e)
b, e = go("https://api.elevenlabs.io/v1/user/subscription")
if b:
    s = json.loads(b); left = s["character_limit"] - s["character_count"]
    print("PING balance readable: yes, over 15000 left:", left > 15000)
else: print("PING balance readable: no", e)
