"""TikTok drafts: sends each ticked post to the GolfPrice AI TikTok inbox as a draft (John, 1 Dec 2026).

TikTok only lets audited apps publish, and apps for your own account can't pass the audit, so this
uses the Content Posting API's *upload* mode from a Sandbox app: the video lands in the TikTok
inbox, John taps the notification, adds a sound, pastes the caption (TikTok's video upload can't
carry one; photo carousels can) and posts. TikTok allows at most 5 pending drafts a day.

Secrets: TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET, TIKTOK_REFRESH_TOKEN (lasts 365 days; made with the
PowerShell sign-in John ran on 1 Dec 2026).
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://open.tiktokapis.com"
SITE = "https://golfpriceai.com"
MAX_CHUNK = 64 * 1024 * 1024


def configured():
    return all(os.environ.get(k) for k in ("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_REFRESH_TOKEN"))


def _req(url, data=None, headers=None, method=None, timeout=120):
    req = urllib.request.Request(url, data=data, method=method or ("POST" if data is not None else "GET"))
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


_token = None


def access_token():
    """A fresh access token (they last 24 hours) from the long-lived refresh token."""
    global _token
    if _token:
        return _token
    body = urllib.parse.urlencode({"client_key": os.environ["TIKTOK_CLIENT_KEY"], "client_secret": os.environ["TIKTOK_CLIENT_SECRET"],
                                   "grant_type": "refresh_token", "refresh_token": os.environ["TIKTOK_REFRESH_TOKEN"]}).encode()
    s, txt = _req(f"{API}/v2/oauth/token/", body, {"Content-Type": "application/x-www-form-urlencoded"})
    j = json.loads(txt or "{}")
    if s != 200 or not j.get("access_token"):
        raise RuntimeError(f"token refresh failed ({s}): {txt[:300]}")
    days = int(j.get("refresh_expires_in") or 0) // 86400
    if days and days < 30:
        print(f"TikTok sign-in expires in {days} days: John needs to re-run the PowerShell sign-in")
    _token = j["access_token"]
    return _token


def _api(path, payload):
    s, txt = _req(f"{API}{path}", json.dumps(payload).encode(),
                  {"Authorization": f"Bearer {access_token()}", "Content-Type": "application/json; charset=UTF-8"})
    j = json.loads(txt or "{}")
    err = (j.get("error") or {}).get("code")
    if s != 200 or (err and err != "ok"):
        raise RuntimeError(f"{path} failed ({s}): {txt[:300]}")
    return j.get("data") or {}


def _download(url):
    req = urllib.request.Request(url, headers={"User-Agent": "GolfPriceAI-content-engine"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read()


def whoami():
    """The connected account's display name, so we can check the drafts go to GolfPrice AI."""
    s, txt = _req(f"{API}/v2/user/info/?fields=open_id,display_name,avatar_url", headers={"Authorization": f"Bearer {access_token()}"})
    return (json.loads(txt or "{}").get("data") or {}).get("user") or txt[:300]


def send_video(video_url):
    """Upload one MP4 to the TikTok inbox. Returns the publish id."""
    blob = _download(video_url if video_url.startswith("http") else SITE + video_url)
    size = len(blob)
    if size > MAX_CHUNK:  # our films are far smaller; TikTok wants 5-64MB chunks, the last one taking the rest
        chunk = 32 * 1024 * 1024
        count = size // chunk
    else:
        chunk, count = size, 1
    d = _api("/v2/post/publish/inbox/video/init/",
             {"source_info": {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk, "total_chunk_count": count}})
    for i in range(count):
        a = i * chunk
        b = size if i == count - 1 else a + chunk
        s, txt = _req(d["upload_url"], blob[a:b], {"Content-Type": "video/mp4", "Content-Length": str(b - a),
                                                   "Content-Range": f"bytes {a}-{b - 1}/{size}"}, method="PUT", timeout=300)
        if s not in (200, 201, 206):
            raise RuntimeError(f"upload failed ({s}): {txt[:200]}")
    return d["publish_id"]


def send_photos(urls, title, description):
    """A carousel's slides to the TikTok inbox (photo mode), pulled from golfpriceai.com (a verified domain)."""
    d = _api("/v2/post/publish/content/init/", {
        "post_info": {"title": title[:90], "description": description[:4000]},
        "source_info": {"source": "PULL_FROM_URL", "photo_cover_index": 0,
                        "photo_images": [u if u.startswith("http") else SITE + u for u in urls][:35]},
        "post_mode": "MEDIA_UPLOAD", "media_type": "PHOTO"})
    return d["publish_id"]


def status(publish_id, tries=12):
    """Waits until TikTok has the draft (or gives up quietly: the upload itself already worked)."""
    last = {}
    for _ in range(tries):
        try:
            last = _api("/v2/post/publish/status/fetch/", {"publish_id": publish_id})
        except Exception as e:
            return str(e)[:120]
        st = last.get("status", "")
        if st in ("SEND_TO_USER_INBOX", "PUBLISH_COMPLETE") or st.startswith("FAILED"):
            return st + (f" ({last.get('fail_reason')})" if last.get("fail_reason") else "")
        time.sleep(5)
    return last.get("status", "PROCESSING")


def send_post(p):
    """Sends one plan post to the TikTok inbox and returns a note for the plan."""
    cap = (p.get("captions") or {}).get("tiktok", "")
    if p.get("slides"):
        pid = send_photos(p["slides"], p.get("headline") or p.get("hook") or "", cap)
    elif p.get("video"):
        pid = send_video(p["video"])
    else:
        return None
    return {"publish_id": pid, "status": status(pid)}


if __name__ == "__main__":  # python scripts/agent_tiktok.py <video url>: a one-off test draft
    import sys
    pid = send_video(sys.argv[1])
    print("sent", pid, status(pid))
