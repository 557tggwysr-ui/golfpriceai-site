"""The Easter egg hunt page, /easter/ (built with every price run, called from society.build).

js/egg-hunt.js draws it and hides the eggs. The hunt switches itself on for 22 to 29 March 2027 (UK dates) and off
again; ?eggs=demo tries it any time, and demo finds don't count. OPEN_TO_SEARCH stays False until John launches it.
"""
from price_pages import SITE, _write, breadcrumb, page_shell

OPEN_TO_SEARCH = False


def page():
    crumbs, schema = breadcrumb([("Home", "/"), ("Easter egg hunt", None)])
    body = f"""<div class="pp-wrap">
{crumbs}
<section class="pp-hub-top">
  <h1>The Easter egg hunt</h1>
  <p>Ten golden eggs are hidden on ten pages of this site. Find them all by the end of Easter Monday and you get a golden ball to play with in Wild Nine, our free golf game.</p>
</section>
<div id="eg-page" aria-live="polite"><p>Getting the eggs…</p></div>
<noscript><p>The egg hunt needs JavaScript switched on.</p></noscript>
<section class="pp-block">
  <h2>How it works</h2>
  <p>Follow a clue to the right page, scroll until you spot the egg, then tap it. Any order you like.</p>
  <p>It’s free. There’s nothing to buy, no sign-up and no prize draw. Your eggs are remembered on this phone or computer only, so stick to the one you started on.</p>
</section>
</div>"""
    return page_shell(title="Easter Egg Hunt for Golfers | GolfPrice AI",
                      description="Ten golden eggs hidden across GolfPrice AI. Follow the clues, find them all and win a golden ball for Wild Nine, our free golf game. Free, no sign-up.",
                      canonical=f"{SITE}/easter/", body=body, section="play", schema=[schema], noindex=not OPEN_TO_SEARCH)


def build(root):
    return ["/easter/"] if _write(root / "easter/index.html", page()) else []
