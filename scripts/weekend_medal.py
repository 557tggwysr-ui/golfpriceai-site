"""The Weekend Medal page, /play/weekend-medal/ (built with every price run, called from society.build).

A free national stableford for golfers' normal weekend rounds. js/weekend-medal.js draws it; the cards live in the
alerts worker (/wm/..., see "The Weekend Medal" there for the rules). ?demo=1 is a pretend weekend.
OPEN_TO_SEARCH stays False until John launches it: then set it True, and link to it from /play/ and the menu.
"""
from price_pages import SITE, _write, breadcrumb, page_shell

OPEN_TO_SEARCH = False
FAQS = [
    ("Do I have to play a certain course?", "No. Any course in the UK, any tee time on Saturday or Sunday, with whoever you normally play with."),
    ("How do you stop people cheating?", "Someone you played with signs your card from their own phone, and scores of 45 or more need two signatures. "
     "It’s golf with your mates, for a medal and nothing else, so it also relies on the thing golf has always relied on."),
    ("Which handicap do I use?", "The playing handicap you used in your round. If you just know your handicap index, play off 95% of your course handicap, "
     "the usual allowance for a stableford. No official handicap yet? Use the one your mates let you get away with."),
    ("Does it change my official handicap?", "No. This is separate from your club and the World Handicap System. Put your card in there as well if you’d like it to count."),
    ("Is there a prize or an entry fee?", "Neither. It’s free, and you play for a medal and a place on the table."),
    ("What if I miss a weekend?", "Nothing happens. Your medals stay in your cabinet and your next weekend is still your next weekend."),
]


def page():
    url = f"{SITE}/play/weekend-medal/"
    crumbs, schema = breadcrumb([("Home", "/"), ("The Clubhouse", "/play/"), ("The Weekend Medal", None)])
    faq = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in FAQS]}
    faqs = "".join(f'<details class="sh-q"><summary>{q}</summary><p>{a}</p></details>' for q, a in FAQS)
    body = f"""<div class="soc-wrap sh-wrap wm-wrap">
{crumbs}
<section class="soc-hero wm-hero">
  <span class="soc-kick">Free · any course · every weekend</span>
  <h1>The Weekend Medal</h1>
  <p>Your normal weekend round, now with a medal on it. Play wherever you like, put your points in, get a mate to sign the card. Result at 9pm on Sunday.</p>
</section>
<div id="wm" aria-live="polite"><p class="soc-loading">Opening the clubhouse…</p></div>
<noscript><p>The Weekend Medal needs JavaScript switched on.</p></noscript>
<section class="soc-card sh-faq">
  <h2>Golfers ask</h2>
  {faqs}
</section>
<p class="gp-real">We keep a random player number, your nickname, the course, the handicap you used and your score. No email, no real name. <a href="/legal/privacy-policy.html">Privacy</a></p>
</div>
<script src="/js/weekend-medal.js?v=20261225" defer></script>"""
    return page_shell(title="The Weekend Medal: Free UK Golf Competition | GolfPrice AI",
                      description="A free national stableford for your normal weekend round. Play any UK course, put your points in, get a mate to sign the card and win bronze, silver or gold.",
                      canonical=url, body=body, section="play", schema=[schema, faq], noindex=not OPEN_TO_SEARCH,
                      extra_head='<link rel="stylesheet" href="/css/society.css?v=20261102b">\n<link rel="stylesheet" href="/css/live.css?v=20261101c">\n<link rel="stylesheet" href="/css/weekend-medal.css?v=20261225">\n')


def build(root):
    return ["/play/weekend-medal/"] if _write(root / "play/weekend-medal/index.html", page()) else []
