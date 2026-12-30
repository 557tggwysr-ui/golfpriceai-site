"""Golf trip cost calculator: /societies/trips/ (js/golf-trip.js does the sums).

Everything happens in the browser: nothing is stored or sent. A travel partner's
card appears only once data/trip-partners.json has a partner switched on.
INDEXED stays False until John says so: the page is linked on the site but kept
out of search while a Google update is due.
"""
import html
import json
import statistics
from pathlib import Path

from price_pages import SITE, breadcrumb, page_shell

INDEXED = False
CSS = ('<link rel="stylesheet" href="/css/society.css?v=20261111a">\n'
       '<link rel="stylesheet" href="/css/golf-trip.css?v=20261230a">\n')

FAQ = [
    ("How do you split the cost of a golf trip?",
     "Add up what each golfer pays for themselves (rounds, room and food), then share the group costs, such as fuel and prizes, equally. If anyone skips a round or a night, work theirs out separately."),
    ("How much deposit should an organiser collect?",
     "Collect at least what the hotel or golf club asks you to pay up front, and collect it before you book. Then a late drop-out isn’t your bill."),
    ("What if someone drops out of the golf trip?",
     "Agree the rule before anyone pays. A simple one: deposits are kept unless a replacement is found, and the full balance is due once the club or hotel can no longer refund it."),
    ("How many rounds should you play on a golf weekend?",
     "For two nights, two or three rounds suits most groups. Leave a gap after a long drive and check whether everyone wants 36 holes in a day before you book it."),
]


def e(x):
    return html.escape(str(x), quote=True)


def partner_card(root):
    try:
        rows = json.loads((root / "data" / "trip-partners.json").read_text())["partners"]
    except (OSError, ValueError, KeyError):
        return ""
    for p in rows:
        if p.get("on") is True and p.get("name") and str(p.get("href", "")).startswith("https://"):
            return (f'<section class="soc-card gt-partner"><span class="soc-kick">Ad</span><h2>{e(p["name"])}</h2>'
                    f'<p>{e(p.get("line", ""))}</p><a class="soc-btn" href="{e(p["href"])}" target="_blank" '
                    f'rel="sponsored nofollow noopener">{e(p.get("cta") or "Get a quote")}</a>'
                    '<p class="soc-small">We may earn a commission if you use this link. It costs you nothing extra.</p></section>')
    return ""


def guide_line(root):
    """What clubs really publish, from the Society Day Finder's own checks."""
    try:
        clubs = json.loads((root / "data" / "society-days.json").read_text())["clubs"].values()
    except (OSError, ValueError, KeyError):
        return ""
    prices = [c["from"] for c in clubs if c.get("from")]
    if len(prices) < 10:
        return ""
    mid = statistics.median(prices)
    mid = f"£{mid:.0f}" if mid == int(mid) else f"£{mid:.2f}"
    return (f'<p class="soc-help gt-guide">Need a starting point? Across the {len(prices)} UK clubs in our '
            f'<a href="/societies/days/">Society Day Finder</a>, the middle starting price for a day is {mid} per golfer.</p>')


def trips_page(root):
    crumbs, crumbs_schema = breadcrumb([("Home", "/"), ("Society HQ", "/societies/"), ("Golf trip cost calculator", None)])
    faq = "".join(f'<details class="sh-q"><summary>{q}</summary><p>{a}</p></details>' for q, a in FAQ)
    body = f"""<div class="soc-wrap">{crumbs}
<section class="soc-hero">
  <span class="soc-kick">Free tool · No sign-up</span>
  <h1>Golf trip cost calculator</h1>
  <p class="gd-answer">Work out what each golfer owes for a golf weekend, how much deposit to collect and what to pay each month. Then send it to the group chat before anyone says “I thought that was included”.</p>
</section>
<form class="soc-card gt-form" id="gt" novalidate onsubmit="return false">
  <p class="soc-help">These are example figures. Change them to match your quotes.</p>
  <fieldset><legend>The trip</legend><div class="gt-grid">
    <label>Golfers<input id="gt-n" inputmode="numeric" value="8"></label>
    <label>Nights<input id="gt-nights" inputmode="numeric" value="2"></label>
    <label>Rounds each<input id="gt-rounds" inputmode="numeric" value="3"></label>
    <label>Months to go<input id="gt-months" inputmode="numeric" value="4"></label>
  </div></fieldset>
  <fieldset><legend>Each golfer pays</legend><div class="gt-grid">
    <label>Green fee, per round (£)<input id="gt-fee" inputmode="decimal" value="45"></label>
    <label>Room, per night (£)<input id="gt-room" inputmode="decimal" value="50"></label>
    <label>Food and drink, whole trip (£)<input id="gt-food" inputmode="decimal" value="80"></label>
    <label>Deposit (%)<input id="gt-dep" inputmode="numeric" value="25"></label>
  </div></fieldset>
  <fieldset><legend>Shared by the whole group</legend><div class="gt-grid">
    <label>Travel and fuel (£)<input id="gt-fuel" inputmode="decimal" value="160"></label>
    <label>Prizes and extras (£)<input id="gt-extra" inputmode="decimal" value="80"></label>
  </div></fieldset>
  {guide_line(root)}
</form>
<section class="hq-fund gt-out" id="gt-out" aria-live="polite"><noscript><p>The calculator needs JavaScript. Add each golfer’s rounds, room and food, then an equal share of travel and prizes.</p></noscript></section>
{partner_card(root)}
<section class="soc-card gt-steps">
  <h2>Golf trip planner: what to sort, and when</h2>
  <ol>
    <li><b>Pick two dates, not ten.</b> Ask who’s in, and set a day for answers.</li>
    <li><b>Share the price first.</b> Send the cost per golfer before you ask for money.</li>
    <li><b>Collect deposits, then book.</b> Never the other way round.</li>
    <li><b>Ask the club four things.</b> Buggies, dress code, food times and its refund cut-off.</li>
    <li><b>Send one final message.</b> Tee times, room shares, lifts and what’s still owed.</li>
  </ol>
</section>
<section class="soc-card soc-next">
  <span class="soc-kick">Who’s in? Who’s paid?</span>
  <h2>Run the trip in Society HQ</h2>
  <p>Sign-ups, a waiting list, who’s paid and live scores, from one WhatsApp link. Free.</p>
  <a class="soc-btn" href="/societies/hq/">Set up your trip free</a>
</section>
<section class="soc-card sh-faq"><h2>Golf trip costs: questions organisers ask</h2>{faq}</section>
<p class="gd-more"><b>More for organisers:</b> <a href="/societies/days/">Golf society days and prices</a> · <a href="/societies/prize-fund-calculator/">Prize fund calculator</a> · <a href="/societies/guides/how-to-run-a-golf-society/">How to run a golf society</a></p>
</div>
<script src="/js/golf-trip.js?v=20261230a" defer></script>"""
    app = {"@context": "https://schema.org", "@type": "WebApplication", "name": "Golf trip cost calculator",
           "url": f"{SITE}/societies/trips/", "applicationCategory": "SportsApplication",
           "operatingSystem": "Any web browser", "inLanguage": "en-GB",
           "offers": {"@type": "Offer", "price": "0", "priceCurrency": "GBP"}}
    return page_shell(title="Golf trip cost calculator: price per golfer | GolfPrice AI",
                      description="Free golf trip cost calculator: what each golfer owes for rounds, rooms, food and travel, plus the deposit and monthly payments.",
                      canonical=f"{SITE}/societies/trips/", body=body, section="societies", schema=[crumbs_schema, app],
                      noindex=not INDEXED, og_image="/assets/cards/society-hq.jpg", extra_head=CSS)


def build(root=None):
    from price_pages import _write
    root = Path(root) if root else Path(__file__).resolve().parent.parent
    return ["/societies/trips/"] if _write(root / "societies" / "trips" / "index.html", trips_page(root)) else []


if __name__ == "__main__":
    print(build())
