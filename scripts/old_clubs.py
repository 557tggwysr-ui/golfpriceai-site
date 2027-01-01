"""/what-are-my-clubs-worth/: type in a club, see what shops ask for it used today, and what to do next (1 Jan 2027, John's list).

The prices are our own used records: what shops ask, never what they pay, and the page says so wherever there's a number. We don't
guess a trade-in figure, because we don't have one. Steps are checked against Golf Monthly (sources on the page).
OPEN_TO_SEARCH stays False until Google's January update is over: then set it True (that adds it to the sitemap) and link it from /prices/used/.
"""
import json
import statistics

from price_pages import SITE, _write, breadcrumb, esc, money, page_shell

OPEN_TO_SEARCH = False
HOME = "what-are-my-clubs-worth"
KINDS = (("driver", "Drivers"), ("wood", "Fairway woods"), ("hybrid", "Hybrids"), ("irons", "Iron sets"), ("wedge", "Wedges"), ("putter", "Putters"))
FEWEST = 2          # one club for sale is one shop's opinion, so a typical price needs at least two


def rows(models, used):
    """[name, kind, cheapest, typical, dearest, how many, link] for every club with used stock today."""
    out = {}
    day = max((r["last"] for r in used.values()), default="")
    for slug, r in used.items():
        s = r.get("snap") or {}
        if r["last"] == day and s.get("count", 0) >= FEWEST and r["t"] in dict(KINDS):
            out[slug] = [r["n"], r["t"], s["min"], s["median"], s["max"], s["count"], f"/prices/used/{slug}/"]
    for m in models:
        u = m.get("used") or {}
        if u.get("count", 0) >= FEWEST and m["type"] in dict(KINDS) and m.get("live", True):
            out[m["slug"]] = [m["name"], m["type"], u["min"], u["median"], u.get("max") or u["median"], u["count"], f"/prices/{m['slug']}/#new-or-used"]
    return sorted(out.values(), key=lambda x: x[0].lower())


def page(rs):
    body_rows = ""
    for k, label in KINDS:
        v = [r[3] for r in rs if r[1] == k]
        if len(v) >= 5:
            body_rows += f"<tr><th scope='row'>{label}</th><td>{money(statistics.median_low(v))}</td><td>{len(v):,}</td></tr>"
    faq = [("How much will a shop give me for my old clubs?", "Less than the prices on this page. Those are what shops ask when they sell, and they have to check, clean and guarantee a club before they can. Ask two shops for a quote: they’re free."),
           ("Are 20-year-old golf clubs worth anything?", "Usually not much. Newer models have pushed the price down. Look yours up anyway, because a few putters and well-known irons hold on."),
           ("Should I sell my clubs as a set?", "Keep iron sets together. Sell the driver, woods and putter one by one, as most people only need one of them.")]
    crumbs, crumb_schema = breadcrumb([("Home", "/"), ("Used prices", "/prices/used/"), ("What are my clubs worth?", f"/{HOME}/")])
    body = f"""<div class="pp-wrap ocw">
{crumbs}
<header class="pp-head"><h1>What are my old golf clubs worth?</h1>
<p class="pp-lede">Type one in. We’ll show you what UK shops are asking for it used today. You’ll be offered less than that, so it’s your ceiling.</p></header>
<section class="pp-card ocw-box"><label for="ocw-q">Your club</label><input id="ocw-q" type="search" autocomplete="off" placeholder="e.g. TaylorMade M2 driver" aria-controls="ocw-out"><div id="ocw-out" aria-live="polite"><p class="pp-small">{len(rs):,} models, updated every six hours.</p></div></section>
<section class="pp-block"><h2>What used clubs go for</h2><p class="pp-small">The middle asking price in UK shops today, across every model with at least two for sale.</p>
<div class="pp-card pp-table-wrap"><table class="pp-table"><thead><tr><th scope="col">Club</th><th scope="col">Middle price</th><th scope="col">Models</th></tr></thead><tbody>{body_rows}</tbody></table></div></section>
<section class="pp-block"><h2>Get more for them</h2><ol class="ocw-list">
<li><b>Clean them.</b> Warm water, an old toothbrush and ten minutes on the grooves. Shops grade on looks.</li>
<li><b>Find the headcover.</b> The original one adds value on a driver or a wood. So does the little wrench.</li>
<li><b>Sell soon.</b> Each new model makes the last one cheaper. They aren’t improving in the garage.</li>
<li><b>Get two quotes.</b> They’re free, and some shops will match a better one.</li></ol></section>
<section class="pp-block"><h2>Where to sell</h2><div class="ocw-two">
<div class="pp-card"><h3>To a shop</h3><p>Quick, and nobody asks if you’ll take a tenner. You’ll usually get less. Some pay a bit more if you spend it with them.</p></div>
<div class="pp-card"><h3>To another golfer</h3><p>Usually more money, and more work: photos, messages, postage and fees. Start with your club’s noticeboard, where it’s free and nobody has to post a driver.</p></div>
<div class="pp-card"><h3>Not worth selling?</h3><p>Ask your club’s junior section, or a charity shop. Somebody’s first set has to come from somewhere.</p></div></div></section>
<section class="pp-block"><h2>Thinking of swapping?</h2><p>Check <a href="/prices/used/">what the next one costs used</a> before you sell. Sometimes the gap is smaller than you’d think, and sometimes yours is the better club.</p></section>
<section class="pp-block"><h2>Good to know</h2>{"".join(f"<h3>{esc(q)}</h3><p>{esc(a)}</p>" for q, a in faq)}
<p class="pp-small">Prices are our own checks of multiple UK retailers. Selling advice checked against Golf Monthly: <a href="https://www.golfmonthly.com/features/how-much-are-my-golf-clubs-worth" rel="noopener">what clubs are worth</a> and <a href="https://www.golfmonthly.com/features/where-can-i-sell-my-golf-clubs" rel="noopener">where to sell them</a>.</p></section>
</div>
<script src="/js/old-clubs.js?v=1" defer></script>"""
    schema = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}
    return page_shell(title="What Are My Old Golf Clubs Worth? UK Used Prices | GolfPrice AI",
                      description="Type in your old golf club and see what UK shops are asking for it used today, how to get more for it, and where to sell.",
                      canonical=f"{SITE}/{HOME}/", body=body, section="", schema=[schema, crumb_schema], noindex=not OPEN_TO_SEARCH,
                      extra_head='<link rel="stylesheet" href="/css/old-clubs.css?v=1">\n')


def build(root, models):
    used = json.loads((root / "data/used-models.json").read_text(encoding="utf-8"))["m"]
    rs = rows([m for m in models if (root / "prices" / m["slug"] / "index.html").exists()], used)
    if len(rs) < 100:
        return []       # a thin feed day: leave yesterday's page alone
    a = _write(root / HOME / "prices.json", json.dumps(rs, ensure_ascii=False, separators=(",", ":")) + "\n")
    b = _write(root / HOME / "index.html", page(rs))
    return [f"/{HOME}/"] if a or b else []
