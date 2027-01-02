"""The "For golf shops" page, /for-shops/ (built with every price run, called from society.build).

It's the page John links to when he asks a shop to join (1 Jan 2027). Only shops that pay commission are listed (John, 2 Jan 2027). OPEN_TO_SEARCH stays False for now: it isn't for
golfers searching, and nothing new goes in front of Google while its January update is due.
"""
from price_pages import SITE, _write, breadcrumb, page_shell

OPEN_TO_SEARCH = False
MAIL = "mailto:hello@golfpriceai.com?subject=Adding%20our%20shop%20to%20GolfPrice%20AI"


def page():
    crumbs, schema = breadcrumb([("Home", "/"), ("For golf shops", None)])
    body = f"""<div class="pp-wrap">
<style>.pp-block li{{margin:0 0 10px}}.pp-block a:not(.pp-btn){{color:var(--gp-green-dark);text-decoration:underline}}</style>
{crumbs}
<section class="pp-hub-top">
  <h1>For golf shops: get your prices in front of golfers</h1>
  <p>GolfPrice AI is a free UK golf price comparison site. We show your products next to other UK shops’, and golfers click through to buy from you. There’s no fee to join: we earn a commission when we send you a sale.</p>
  <p><a class="pp-btn" href="{MAIL}">Email us about your shop</a></p>
</section>
<section class="pp-block">
  <h2>What you get</h2>
  <ul>
    <li><strong>Golfers who are ready to buy.</strong> They land on your product page, and the sale is yours.</li>
    <li><strong>A level playing field.</strong> The cheapest price goes first. No shop can pay to move up.</li>
    <li><strong>Your real price.</strong> We check every 6 hours, so when you change a price, we do too.</li>
  </ul>
</section>
<section class="pp-block">
  <h2>What we need from you</h2>
  <ul>
    <li><strong>A product feed.</strong> The file you’d send to Google Shopping is ideal: name, price, stock, photo and link. Most online shop systems can make one.</li>
    <li><strong>Your OK to show your product photos</strong> beside your prices.</li>
    <li><strong>An affiliate programme that pays commission.</strong> Awin, CJ, Partnerize, Avelon or your own is fine. We only list shops that have one.</li>
  </ul>
  <p>There’s nothing to install, and your website stays as it is.</p>
</section>
<section class="pp-block">
  <h2>Good to know</h2>
  <p><strong>How do you make money?</strong> Every shop we list pays us a commission when a golfer buys through our link, and nothing if they don’t buy. It never changes the order of the prices.</p>
  <p><strong>We don’t have an affiliate programme. Can we still join?</strong> Not yet. Set one up with any affiliate network, then email us.</p>
  <p><strong>Do you list used and ex-demo clubs?</strong> Yes, in their own section, so they’re never mixed up with new ones.</p>
  <p><strong>Will you say we’re having a sale when we aren’t?</strong> No. We only call something a price drop if it’s below the prices we’ve recorded ourselves.</p>
  <p><strong>What if we change our mind?</strong> Email us and we’ll take your products off.</p>
  <p>Sell padel kit too? Our sister site is <a href="https://padelpriceai.com/for-shops/">PadelPrice AI</a>, and one email covers both.</p>
  <p><a class="pp-btn" href="{MAIL}">Email us about your shop</a></p>
  <p>Or write to hello@golfpriceai.com. John, who runs the site, will reply.</p>
</section>
</div>"""
    return page_shell(title="For Golf Shops: Join GolfPrice AI",
                      description="Run a UK golf shop? Get your prices in front of golfers on GolfPrice AI. No fee to join, commission on sales only, and the cheapest price always goes first.",
                      canonical=f"{SITE}/for-shops/", body=body, section="about", schema=[schema], noindex=not OPEN_TO_SEARCH)


def build(root):
    out = root / "for-shops" / "index.html"
    out.parent.mkdir(exist_ok=True)
    return ["/for-shops/"] if _write(out, page()) else []
