"""The Fairway Index's monthly headline (idea golf-price-index, weekly review 14 Dec 2026).

The strategy board's binding constraint is authority: almost no sites link to us and AI apps
don't name us. Writers and AI apps cite one clear number on a permanent page. The data story
agent already writes one finding a month (data/agents/story.json); this puts it at the top of
the Fairway Index (a permanent URL) with its chart, the method and a ready-made citation line,
so the January outreach has one page to point at.

Run after agent_story.py (it is called at the end of that script). Idempotent: it rewrites only
the block between the index-story markers.
"""
import html
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "fairway-index.html"
STORY = ROOT / "data" / "agents" / "story.json"
START, END = "<!-- index-story:start -->", "<!-- index-story:end -->"


def block(st):
    e = html.escape
    month = date(int(st["month"][:4]), int(st["month"][5:7]), 1).strftime("%B %Y")
    pts = "".join(f"<li>{e(p)}</li>" for p in st.get("points", [])[:3])
    chart = st.get("chart") or ""
    img = (f'<img src="{e(chart)}" alt="{e(st["headline"])} (chart)" width="1200" height="900" loading="lazy">' if chart else "")
    cite = f"GolfPrice AI Fairway Index, {month}. golfpriceai.com/fairway-index.html"
    return (f'{START}\n  <section class="fi-story" aria-labelledby="fi-story-h">\n'
            f'    <p class="fi-story-kicker">This month in UK golf prices · {e(month)}</p>\n'
            f'    <h2 id="fi-story-h">{e(st["headline"])}</h2>\n'
            f'    <ul>{pts}</ul>\n'
            f'    {img}\n'
            f'    <p class="fi-story-method"><strong>Method:</strong> we track the lowest new UK price of every golf equipment model '
            f'across multiple UK retailers every six hours. Figures come from our own tracked history; no ‘was’ prices are used.</p>\n'
            f'    <p class="fi-story-cite"><strong>Using this figure?</strong> Please cite: <span>{e(cite)}</span></p>\n'
            f'  </section>\n  {END}')


def main():
    if not STORY.exists() or not PAGE.exists():
        print("index story: nothing to do"); return
    st = json.loads(STORY.read_text(encoding="utf-8"))
    if not st.get("headline") or not st.get("month"):
        print("index story: story.json has no headline"); return
    s = PAGE.read_text(encoding="utf-8")
    new = block(st)
    if START in s:
        s = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda m: new, s, flags=re.S)
    else:  # first run: straight after the banner
        anchor = '<div id="fi-loading"'
        if anchor not in s:
            print("index story: anchor not found"); return
        s = s.replace(anchor, new + "\n\n  " + anchor, 1)
    PAGE.write_text(s, encoding="utf-8")
    print("index story:", st["headline"])


if __name__ == "__main__":
    main()
