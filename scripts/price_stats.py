"""How much golf equipment costs in the UK: /prices/how-much-does-golf-cost/

One page of price statistics from our own tracking, rebuilt with every price run: what each kind of kit typically
costs, what a full bag costs at three levels, how much the same model varies between shops, and brand by brand.

Why (23 Dec 2026): Google already shows our category pages near page one for "how much does a golf driver cost" and
"how much should I expect to pay for a decent set of golf irons in the UK?", and AI apps quote pages that put one
clear, dated figure in a sentence. No page answered the whole question. One page, our data only (FINDABILITY.md).

What a figure means, so nobody changes it by accident:
  typical price   the median of the lowest new prices of every standard adult model (price_pages.is_headline)
  usual range     the middle half: a quarter of models cost less, a quarter cost more
  shop gap        dearest shop minus cheapest shop for the same model, median, models sold by 2+ shops. Iron sets are
                  left out because shops can list different numbers of clubs under one model name.
"""
import csv
import io
import statistics
from collections import defaultdict

URL = "prices/how-much-does-golf-cost/"
ORDER = ["driver", "wood", "hybrid", "irons", "wedge", "putter", "set", "ball", "bag", "gps-watch", "rangefinder", "electric-trolley", "launch-monitor"]
BAG = [("driver", 1), ("wood", 1), ("hybrid", 1), ("irons", 1), ("wedge", 2), ("putter", 1), ("bag", 1), ("ball", 1)]
NAME = {"driver": "Driver", "wood": "Fairway wood", "hybrid": "Hybrid", "irons": "Iron set", "wedge": "Wedge", "putter": "Putter", "set": "Package set",
        "ball": "Golf balls (dozen)", "bag": "Golf bag", "gps-watch": "GPS watch", "rangefinder": "Rangefinder", "electric-trolley": "Electric trolley",
        "launch-monitor": "Launch monitor"}
MIN_MODELS, MIN_BRAND = 20, 7
RECYCLED = {"Second Chance Ltd", "Second Chance"}  # recycled balls, sold in bulk: not the price of a new dozen


def pick(v, p):
    return v[min(len(v) - 1, int(len(v) * p))]


def stats(ms):
    from price_pages import is_headline
    out = {}
    for t in ORDER:
        rows = [m for m in ms if m["type"] == t and m.get("brand") not in RECYCLED and m.get("minPrice") and m.get("retailers") and is_headline(m) and not m.get("junior")]
        v = sorted(m["minPrice"] for m in rows)
        if len(v) < MIN_MODELS:
            continue
        gaps = []
        for m in rows:
            shops = [r["min"] for r in m["retailers"].values() if r.get("min")]
            if len(shops) >= 2:
                gaps.append((max(shops) - min(shops), (max(shops) - min(shops)) / min(shops)))
        brands = defaultdict(list)
        for m in rows:
            brands[m["brand"]].append(m["minPrice"])
        out[t] = {"n": len(v), "q1": pick(v, .25), "med": statistics.median(v), "q3": pick(v, .75), "gaps": gaps,
                  "brands": sorted(((statistics.median(p), b, len(p)) for b, p in brands.items() if b and len(p) >= MIN_BRAND), reverse=True)}
    return out


def r(n):
    """Whole pounds: these are typical figures, so pennies would claim more than they know."""
    return f"£{n:,.0f}"


def bars(rows, label):
    """[(name, value, note)] as a bar chart in HTML, so the words stay full size on a phone."""
    top = max(v for _, v, _ in rows)
    return (f'<ul class="hm-bars" aria-label="{label}">' + "".join(
        f'<li><span>{n}</span><i><b style="width:{max(1.5, 100 * v / top):.1f}%"></b></i><strong>{note}</strong></li>' for n, v, note in rows) + "</ul>")


def build(passing, built, today):
    from price_pages import PRICES_DIR, SITE, TYPES, _write, breadcrumb, esc, long_date, method_note, page_shell
    s = stats([m for m in passing if m["slug"] in built])
    if not all(t in s for t, _ in BAG):
        return [], []
    when, total = long_date(today), sum(x["n"] for x in s.values())
    lev = {k: sum(s[t][k] * n for t, n in BAG) for k in ("q1", "med", "q3")}
    allgaps = [g for t, x in s.items() if t != "irons" for g in x["gaps"]]
    gap_gbp, gap_pct = statistics.median(a for a, _ in allgaps), statistics.median(b for _, b in allgaps)
    differ = sum(1 for a, _ in allgaps if a >= 1) / len(allgaps)
    link = lambda t: f"/prices/{TYPES[t][0]}/"

    rows = "".join(f'<tr><th scope="row"><a href="{link(t)}">{NAME[t]}</a></th><td class="pp-price">{r(x["med"])}</td><td>{r(x["q1"])} to {r(x["q3"])}</td><td>{x["n"]}</td></tr>'
                   for t, x in s.items())
    bag_rows = "".join(f'<tr><th scope="row">{"2 wedges" if n == 2 else NAME[t]}</th><td>{r(s[t]["q1"]*n)}</td><td class="pp-price">{r(s[t]["med"]*n)}</td><td>{r(s[t]["q3"]*n)}</td></tr>' for t, n in BAG)
    gap_rows = sorted(((NAME[t], statistics.median(a for a, _ in x["gaps"]), statistics.median(b for _, b in x["gaps"]), len(x["gaps"]))
                       for t, x in s.items() if t != "irons" and len(x["gaps"]) >= 10), key=lambda g: -g[1])
    brand_html = ""
    for t in ("driver", "irons", "putter", "ball"):
        b = s[t]["brands"][:9]
        if len(b) >= 4:
            brand_html += f'<div class="pp-card hm-b"><h3>{NAME[t]}</h3>{bars([(esc(n), v, r(v)) for v, n, _ in b], "Typical " + NAME[t].lower() + " price by brand")}</div>'
    d, i, w, p, ball, st = s["driver"], s["irons"], s["wedge"], s["putter"], s["ball"], s.get("set")
    faqs = [
        ("How much does a golf driver cost in the UK?",
         f"A new driver typically costs {r(d['med'])}, and half of the {d['n']} models we track are between {r(d['q1'])} and {r(d['q3'])} ({when})."),
        ("How much should I expect to pay for a decent set of golf irons in the UK?",
         f"Around {r(i['med'])} for a new set. The usual range is {r(i['q1'])} to {r(i['q3'])} across {i['n']} iron sets. A quarter of sets cost {r(i['q1'])} or less, so a good set doesn’t have to cost four figures."),
        ("How much does it cost to buy a full bag of golf clubs?",
         f"About {r(lev['med'])} at typical prices for a driver, fairway wood, hybrid, irons, two wedges, putter, bag and a dozen balls, all new. Choosing from the cheaper end of each brings it to about {r(lev['q1'])}."
         + (f" A boxed package set is far cheaper: typically {r(st['med'])}, with a quarter at {r(st['q1'])} or less." if st else "")),
        ("How much is a single golf ball?",
         f"About £{ball['med']/12:.2f} at the typical price of {r(ball['med'])} a dozen. The usual range is {r(ball['q1'])} to {r(ball['q3'])} a dozen, or £{ball['q1']/12:.2f} to £{ball['q3']/12:.2f} a ball."),
        ("Do golf shops charge different prices for the same club?",
         f"Usually, yes. {differ:.0%} of the {len(allgaps)} models we find at two or more UK shops have a different price at each. The typical gap is {r(gap_gbp)}, or {gap_pct:.0%} of the cheaper price."),
        ("Are these sale prices or full prices?",
         "Whatever you’d pay today. We take the lowest new, in-stock price for each model, whether or not the shop calls it a sale. Second-hand, junior and practice kit is left out."),
    ]
    crumbs_html, crumbs = breadcrumb([("Home", "/"), ("Prices", "/prices/"), ("How much golf kit costs", None)])
    cite = f"GolfPrice AI, UK golf equipment price statistics, {when}. {SITE.split('//')[1]}/{URL}"
    body = f"""<div class="pp-wrap hm">
{crumbs_html}
<section class="pp-hub-top">
  <span class="sb-kicker">Price statistics · {esc(when)}</span>
  <h1>How much does golf equipment cost in the UK?</h1>
  <p class="pp-answer">A new driver typically costs {r(d['med'])}, a set of irons {r(i['med'])}, a putter {r(p['med'])} and a dozen balls {r(ball['med'])}. A full bag comes to about {r(lev['med'])}, or {r(lev['q1'])} if you shop at the cheaper end. That’s from {total:,} models we price-check every 6 hours across multiple UK retailers.</p>
</section>
<section class="pp-block"><h2>Typical price of each piece of kit</h2>
  <div class="pp-card" style="padding:18px 20px">{bars([(NAME[t], x['med'], r(x['med'])) for t, x in s.items()], 'Typical UK price of each kind of golf equipment')}</div>
  <div class="pp-card hm-w" style="margin-top:14px"><table class="hm-tb"><thead><tr><th scope="col">Kit</th><th scope="col">Typical price</th><th scope="col">Usual range</th><th scope="col">Models</th></tr></thead><tbody>{rows}</tbody></table></div>
  <p class="pp-small">Typical is the median: half of models cost less, half cost more. The usual range is the middle half.</p>
</section>
<section class="pp-block"><h2>What a full bag costs</h2>
  <p>Everything new, bought piece by piece at today’s lowest prices.</p>
  <div class="pp-card hm-w"><table class="hm-tb"><thead><tr><th scope="col">Kit</th><th scope="col">Cheaper end</th><th scope="col">Typical</th><th scope="col">Dearer end</th></tr></thead><tbody>{bag_rows}
  <tr class="hm-t"><th scope="row">Full bag</th><td>{r(lev['q1'])}</td><td class="pp-price">{r(lev['med'])}</td><td>{r(lev['q3'])}</td></tr></tbody></table></div>
  <p class="pp-small">New to the game? You don’t need all of this. See <a href="/prices/start-golf/">what a beginner’s kit costs today</a> or <a href="/prices/golf-package-sets/">package sets</a>.</p>
</section>
<section class="pp-block"><h2>The same club, a different price</h2>
  <p>{differ:.0%} of models sold by two or more UK shops cost more at one than the other. The typical gap is <b>{r(gap_gbp)}</b>, or {gap_pct:.0%}.</p>
  <div class="pp-card" style="padding:18px 20px">{bars([(n, a, f"{r(a)} ({b:.0%})") for n, a, b, _ in gap_rows], 'Typical gap between the dearest and cheapest shop for the same model')}</div>
  <p class="pp-small">Iron sets are left out here, because shops can include a different number of clubs under the same name.</p>
</section>
<section class="pp-block"><h2>Typical price by brand</h2><div class="hm-g">{brand_html}</div>
  <p class="pp-small">Median of today’s lowest new prices, brands with {MIN_BRAND} or more models. A higher figure means a dearer range, not better or worse clubs.</p></section>
<section class="pp-block hm-f"><h2>Golf cost questions</h2>{''.join(f'<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>' for q, a in faqs)}</section>
<section class="pp-block"><h2>Use these figures</h2>
  <p>Free to quote in articles, videos and research. Please credit:</p>
  <p class="pp-card" style="padding:14px 18px"><b>{esc(cite)}</b></p>
  <p><a href="/{URL}golf-equipment-prices-uk.csv" download>Download this table (CSV)</a> · <a href="/prices/data/">Every model’s price and history</a> · <a href="/fairway-index.html">Are golf prices rising or falling?</a></p></section>
{method_note(today)}
</div>"""
    css = ('<style>.hm-g{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}.hm-b{padding:18px 20px}.hm-b h3{margin:0 0 10px;font-size:18px}'
           '.hm-w{padding:6px 18px;overflow-x:auto}.hm-tb{width:100%;border-collapse:collapse;font-size:15px}.hm-tb th,.hm-tb td{padding:11px 8px 11px 0;text-align:left;border-bottom:1px solid #eef0ec}'
           '.hm-tb thead th{font-size:13px;color:#5b665f}.hm-tb tbody th{font-weight:600}.hm-tb tr:last-child th,.hm-tb tr:last-child td{border-bottom:0}'
           '.hm-bars{list-style:none;margin:0;padding:0;display:grid;gap:10px}.hm-bars li{display:grid;grid-template-columns:150px minmax(0,1fr) 96px;gap:12px;align-items:center;font-size:15px}'
           '.hm-bars i{display:block;background:#eef3ea;border-radius:6px;height:18px}.hm-bars i b{display:block;height:100%;background:#2f8a1f;border-radius:6px}'
           '.hm-f details{background:#fff;border:1px solid #e4e6e0;border-radius:14px;padding:14px 16px;margin-bottom:10px}.hm-f summary{font-weight:700;cursor:pointer}.hm-f p{margin:10px 0 0;color:#4a554e}'
           '.hm-t th,.hm-t td{border-top:2px solid #14211a;font-weight:700}@media(max-width:760px){.hm-g{grid-template-columns:minmax(0,1fr)}.hm-bars li{grid-template-columns:104px minmax(0,1fr) 84px;gap:8px;font-size:14px}.hm-tb{font-size:14px}}</style>\n')
    fq = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faqs]}
    data = {"@context": "https://schema.org", "@type": "Dataset", "name": "UK golf equipment price statistics",
            "description": "Median and usual range of the lowest new UK price for each kind of golf equipment, from GolfPrice AI’s own price tracking.",
            "url": f"{SITE}/{URL}", "license": "https://creativecommons.org/licenses/by/4.0/", "isAccessibleForFree": True, "spatialCoverage": "United Kingdom",
            "creator": {"@type": "Organization", "name": "GolfPrice AI", "url": SITE}, "dateModified": today.isoformat(),
            "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": f"{SITE}/{URL}golf-equipment-prices-uk.csv"}]}
    page = page_shell(title="How Much Does Golf Equipment Cost in the UK? | GolfPrice AI",
                      description=f"Typical UK prices today: driver {r(d['med'])}, irons {r(i['med'])}, putter {r(p['med'])}, full bag about {r(lev['med'])}. Statistics from {total:,} models, updated every 6 hours.",
                      canonical=f"{SITE}/{URL}", body=body, section="", schema=[crumbs, data, fq], noindex=False, extra_head=css)
    f = io.StringIO()
    c = csv.writer(f, lineterminator="\n")
    c.writerow(["date", "category", "typical_price_gbp", "lower_quartile_gbp", "upper_quartile_gbp", "models"])
    for t, x in s.items():
        c.writerow([today.isoformat(), NAME[t], f"{x['med']:.2f}", f"{x['q1']:.2f}", f"{x['q3']:.2f}", x["n"]])
    _write(PRICES_DIR.parent / URL / "golf-equipment-prices-uk.csv", f.getvalue())
    changed = [f"/{URL}"] if _write(PRICES_DIR.parent / URL / "index.html", page) else []
    return changed, [(URL, None)]
