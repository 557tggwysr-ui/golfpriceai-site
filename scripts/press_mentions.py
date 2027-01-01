"""Who's written about us (1 Jan 2027). Looks up "GolfPrice AI" and "PadelPrice AI" in Google News and Bing News, and emails John the
new ones with a short thank-you he can send. Only public news links are kept (data/press/mentions.json), so nothing is sent twice.

    python scripts/press_mentions.py [--dry]
"""
import html
import json
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEEN = ROOT / "data" / "press" / "mentions.json"
ASK = ('"GolfPrice AI"', '"golfpriceai.com"', '"PadelPrice AI"', '"padelpriceai.com"')
FEEDS = ("https://news.google.com/rss/search?q={q}&hl=en-GB&gl=GB&ceid=GB:en", "https://www.bing.com/news/search?q={q}&format=rss&cc=gb")
OURS = re.compile(r"(golf|padel)priceai\.com|github\.|instagram\.|tiktok\.|youtube\.|facebook\.|pinterest\.", re.I)


def read(xml):
    out = []
    for it in ET.fromstring(xml).iter("item"):
        g = lambda k: (it.findtext(k) or "").strip()
        out.append({"title": html.unescape(g("title")), "link": g("link"), "date": g("pubDate"), "text": re.sub(r"<[^>]+>", " ", html.unescape(g("description")))})
    return out


def about_us(x):
    """The news search matches loosely: the words have to be there, close together, as a name."""
    return bool(re.search(r"\b(golf|padel)\s?price\s?ai\b", x["title"] + " " + x["text"], re.I)) and not OURS.search(urllib.parse.urlsplit(x["link"]).netloc)


def key(x):
    return re.sub(r"\W+", "", x["title"].lower())[:80]


def main():
    seen = json.loads(SEEN.read_text(encoding="utf-8")) if SEEN.exists() else {"about": "News articles that mention us, so each is only reported once.", "found": []}
    have, new = {x["key"] for x in seen["found"]}, []
    for q in ASK:
        for f in FEEDS:
            try:
                with urllib.request.urlopen(urllib.request.Request(f.format(q=urllib.parse.quote(q)), headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r:
                    got = read(r.read())
            except Exception as e:
                print("one news search didn't answer:", repr(e)[:80]); continue
            for x in got:
                if about_us(x) and key(x) not in have:
                    have.add(key(x)); new.append(x)
    print(f"press mentions: {len(new)} new")
    if not new or "--dry" in sys.argv:
        return [print("-", x["title"], x["link"]) for x in new] and None
    seen["found"] += [{"key": key(x), "title": x["title"], "link": x["link"], "date": x["date"], "seen": str(datetime.now(timezone.utc).date())} for x in new]
    SEEN.write_text(json.dumps(seen, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    from agent_common import email_owner
    li = "".join(f"<li style=\"margin:0 0 10px\"><a href=\"{html.escape(x['link'])}\">{html.escape(x['title'])}</a></li>" for x in new)
    email_owner(f"You're in the news: {len(new)} new mention{'s' if len(new) > 1 else ''}",
                f"<div style=\"font-family:Arial,sans-serif;font-size:15px;line-height:1.5;color:#14211a;max-width:620px\"><ul>{li}</ul><p>A short thank-you goes a long way, and it's the best time to ask for a link if there isn't one:</p>"
                "<blockquote style=\"border-left:3px solid #3fae29;margin:0;padding:4px 14px\">Hi, thanks for including us in your piece, I really appreciate it. If you're able to link to the page the figures came from, readers will always see the latest ones. "
                "And if you ever need a golf or padel price checking, just ask.<br><br>John</blockquote></div>")


if __name__ == "__main__":
    main()
