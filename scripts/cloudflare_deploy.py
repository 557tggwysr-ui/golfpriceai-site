"""Puts workers/alerts-worker.js live on Cloudflare after a merge, so nobody has to paste it (2 Jan 2027).

It changes the code only: the database, secrets, timers and settings stay as they are (Cloudflare's "content" call).
Before it does anything it reads what's live now. If that isn't a version from our own history, someone has changed it by
hand, so it stops and says so. After the change it checks the worker answers, and puts the old code back if it doesn't.

    python scripts/cloudflare_deploy.py [--force]      needs CF_DEPLOY_TOKEN and CF_ACCOUNT_ID
"""
import email
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILE, NAME = "workers/alerts-worker.js", "golfpriceai-alerts"
LIVE = "https://golfpriceai-alerts.golfpriceai.workers.dev/wm/now"


def same(a, b):
    tidy = lambda s: "\n".join(line.rstrip() for line in s.replace("\r\n", "\n").strip().split("\n"))
    return tidy(a) == tidy(b)


def unpack(ctype, raw):
    """(file name, code) from Cloudflare's answer, which is a form for module workers and plain text for old ones."""
    if not ctype.startswith("multipart/"):
        return "worker.js", raw.decode("utf-8")
    parts = [p for p in email.message_from_bytes(b"Content-Type: " + ctype.encode() + b"\r\n\r\n" + raw).walk() if not p.is_multipart()]
    code = [p for p in parts if "javascript" in p.get_content_type()] or parts
    if len(code) != 1:
        raise SystemExit("::error::The live worker has more than one file, which ours never had. Nothing changed.")
    p = code[0]
    return p.get_param("name", header="content-disposition") or p.get_filename() or "worker.js", p.get_payload(decode=True).decode("utf-8")


def pack(name, code):
    b = uuid.uuid4().hex
    return b, (f'--{b}\r\nContent-Disposition: form-data; name="metadata"\r\nContent-Type: application/json\r\n\r\n{json.dumps({"main_module": name})}\r\n'
               f'--{b}\r\nContent-Disposition: form-data; name="{name}"; filename="{name}"\r\nContent-Type: application/javascript+module\r\n\r\n'
               f"{code}\r\n--{b}--\r\n").encode("utf-8")


def api(path, data=None, ctype=None, method="GET"):
    r = urllib.request.Request(f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CF_ACCOUNT_ID']}/workers/scripts/{NAME}{path}",
                               data, {"Authorization": "Bearer " + os.environ["CF_DEPLOY_TOKEN"], **({"Content-Type": ctype} if ctype else {})}, method=method)
    try:
        with urllib.request.urlopen(r, timeout=60) as f:
            return f.headers.get("Content-Type", ""), f.read()
    except urllib.error.HTTPError as e:
        raise SystemExit(f"::error::Cloudflare said no ({e.code}). {'The key needs Workers Scripts: Edit.' if e.code in (401, 403) else ''}")


def put(name, code):
    b, body = pack(name, code)
    api("/content", body, f"multipart/form-data; boundary={b}", "PUT")


def ours(text):
    """True if this is a version of the file that's been on main."""
    git = lambda *a: subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True, encoding="utf-8").stdout
    return any(same(git("show", f"{h}:{FILE}"), text) for h in git("log", "--format=%H", "-60", "--", FILE).split())


def well():
    for wait in (5, 10, 20):
        time.sleep(wait)
        try:
            r = urllib.request.Request(LIVE, headers={"User-Agent": "GolfPriceAI-deploy", "Origin": "https://golfpriceai.com"})
            with urllib.request.urlopen(r, timeout=30) as f:
                if json.load(f).get("ok"):
                    return True
        except Exception as e:
            print("not answering yet:", repr(e)[:120])
    return False


def main(force=False):
    if not os.environ.get("CF_DEPLOY_TOKEN") or not os.environ.get("CF_ACCOUNT_ID"):
        print("::warning::Not set up yet (CF_DEPLOY_TOKEN and CF_ACCOUNT_ID), so the worker wasn't updated.")
        return
    new = (ROOT / FILE).read_text(encoding="utf-8")
    name, old = unpack(*api("/content/v2"))
    if same(old, new):
        print("Cloudflare already has this version."); return
    if not force and not ours(old):
        raise SystemExit("::error::What's live isn't any version we've had on GitHub, so somebody changed it by hand. Nothing was touched.")
    put(name, new)
    if well():
        print("Live on Cloudflare, and answering."); return
    put(name, old)
    raise SystemExit("::error::The new version didn't answer, so the old one is back. " + ("It's working again." if well() else "It isn't answering either: please look at Cloudflare."))


if __name__ == "__main__":
    main("--force" in sys.argv)
