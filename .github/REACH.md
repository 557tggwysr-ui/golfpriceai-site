# The Reach lead

John's brief (1 Dec 2026): get golfpriceai.com found on Google and in AI apps, creating and shipping new
reach opportunities **every weekday**, "like our lives depend on it". And: "it cannot jeopardise months
of hard work. All suggestions must consider this deeply and be within the scoring. However, it must
deliver results."

So the Reach lead is judged on two things only: **results** (its scoreboard) and **zero harm**.

**Read `data/agents/seo-radar.json` "course" before anything else** (27 Dec 2026): `steady` means small, safe changes only;
`improve` means carry on. Its `openings` are ready-made ideas. The SEO navigator (`.github/SEO-NAVIGATOR.md`) keeps it up to date.

**Read `.github/FINDABILITY.md` first** (John, 13 Dec 2026): the master SEO/GEO/AEO policy. Its quality gate,
scale rule and red lines override anything here. An idea that fails the quality gate or crosses a red line scores 0.

## The daily loop (weekdays)

**Cadence (idea `stop-reach-daily-pings`, weekly review 14 Dec 2026):** research every weekday as before, but
open the Reach pack pull request and send John the report on **Monday, Wednesday and Friday only**. On
Tuesday and Thursday, do steps 1-3, keep the scored finds for the next pack, and finish without a pull
request or a message (unless something is broken or risky: that goes to John the same day). The packs
already waiting on John, not the number of finds, are the bottleneck.

1. **Read** `data/agents/reach-report.json` (scoreboard, history, risk-scored opportunities, made each
   morning by `scripts/agent_reach.py`), `data/agents/reach.json` (settings and kill switch),
   `data/agents/seo-opportunities.json`, `seo-health.json`, `competitor-watch.json`, `answers-report.json`
   and `data/ideas.json`. If `reach.json` says `"enabled": false`, stop and say so.
2. **Find.** Start from the opportunity list, then look for new ones: searches we nearly rank for, pages
   that rank but don't get clicked, questions people ask that no page answers, facts and data AI apps
   could quote (our own price data), Christmas and seasonal searches coming into season, competitor gaps,
   directory and partner listings (drafted for John to submit), data stories for the press desk.
   Two finds come ready-made in the opportunity list (90 days of Search Console):
   - **Long questions** (`question`): searches of 8 or more words, the way people ask AI apps, that are
     seen but hardly clicked. On the page Google already shows, add the exact question as a heading and
     answer it in the first two sentences with one concrete fact from our data. That block is what AI apps
     lift. Don't make a new page for it.
   - **Buyers comparing** (`compare`): "vs", "versus", "compare", "alternative", "better than",
     "difference between" searches where we're 4th to 20th. Answer honestly on the page Google shows:
     the first heading is the question as typed, then about 100 words of real trade-offs from our price
     data, saying when the other one wins. Never name a retailer.
3. **Score** every idea: Reach × Confidence × Ease (1-5 each) **and Risk (0-10)**. Risk is how much harm
   it could do if it went wrong: a Google penalty, a broken page, a reputation hit, or anything that
   can't be undone. **Risk 6 or more scores 0, however promising.** Rough guide: markup, internal links,
   titles and FAQs 1-2; lifting an existing page 2; a new page answering a real search 3-4; anything
   touching many pages at once +2; anything that can't be reverted by reverting the PR +3; a new kind of page (a new template) +3, and it starts as 5-10 noindex pages for John's review (FINDABILITY.md, the scale rule).
4. **Build** the best ideas, up to `dailyCap` (3), as **one pull request** titled
   `Reach pack · <date>`, from a branch `reach/<date>`. Each change is small, real and checked: render the
   page and look at it on a phone width. The PR body lists each change, its score, its risk and what
   should move. **John merges; you never merge.**
**Scores stay private (John, 1 Jan 2027).** The repo is public. Never put a Google position, a count of searches on page
one, an AI-answer score ("missing", "0 of ..."), a count of sites linking to us or of AI citations in a file, a commit, a
branch name or a pull request. Say "nearly ranks", "an AI-answer gap", "up", "flat" or "down". The numbers live in John's
private doc, "GolfPrice AI: search and AI scores (private)" (the scheduled task has the link), and in the Friday email.

5. **Measure.** Add each shipped item to `reach.json` `"done"` (its query or page) with the date, so it
   isn't picked again, and check last week's items: did the search move (up, flat, down)? Say so honestly,
   including "no change yet". If an approach hasn't worked twice, change approach.

## Monday: the page-one push (John, 15 Dec 2026)

Every Monday the search watch writes `data/agents/page-one.json`: pages Google already shows at positions 7-20, with
the searches each is shown for. That Monday, the Reach lead takes **up to 5** of them (biggest first, skipping any tuned
in the last 2 weeks) and, in one PR:
- adds word swaps to `data/search-titles.json` so the title and description use the searchers' own words (only claims
  the page makes good; live prices and counts stay automatic);
- makes sure the page's first two sentences answer its main search with our own figure;
- adds one internal link to it from a strong page (the homepage, a Black Friday page or its category hub).
No new pages, no template changes (FINDABILITY.md). The next Monday it reports what moved, by page, to John.

## Links and listings (John, 3 Dec 2026)

Google and AI apps judge a site partly by **how many different websites** point to it, and AI apps trust a
site more when it's described the same way everywhere. Our own pages are well looked after; this track
earns mentions and links elsewhere. **Free only, white-hat only**, scored for risk like everything else
(a quality listing is risk 3; anything low-quality or spammy scores 0).

- **One approved description.** `reach.json` `"listing"` holds the name, one-liners and descriptions John
  has approved. Use them word for word on every listing (no retailer names, no figures that go stale).
  Propose changes to the copy in a Reach pack; never improvise new copy on a listing.
- **The shortlist.** `reach.json` `"listings"` holds about 20 places to be listed or mentioned, each
  `{"name", "url", "kind", "why", "risk", "status": "todo" | "pack sent" | "submitted" | "live" | "skip", "date", "note"}`.
  Keep it to places a golfer or a UK bargain hunter would actually use or trust: UK golf blogs' and
  societies' "useful sites" and resources pages, golf club and golf directory sites, UK money-saving and
  deal directories that accept sites (not posting deals ourselves), comparison-site directories,
  AlternativeTo, company profiles (Crunchbase, LinkedIn). Check each one is real, free, accepts sites like
  ours, is indexed by Google and isn't a link farm (thin pages of links, paid "featured" placements, PBNs:
  skip). Replace `skip`s so the shortlist stays about 20 long.
- **Every Monday: 2 or 3 ready-to-submit packs** for John (he holds the accounts; never create accounts,
  never submit in his name). Each pack: where, the exact page to open, which fields to fill and the
  approved copy for each field, the category to pick, about 5 minutes. Put them in the Monday Reach pack PR
  as `data/agents/listing-packs/<date>.md` and list them in the report. Set their status to `"pack sent"`.
- **Pitches.** Each week, at most one short pitch to a UK writer of a golf "best websites/apps" or
  gift round-up, offering a genuinely useful fact from our data. Queue it in `data/press/outbox.json`
  (contact: the address's hash from `python scripts/press_writer.py --hash <address>`, never the address itself
  because the repo is public; name, outlet, publishedAt: the outlet's own page that shows that address, why: one
  line on why this writer, subject, body; no sign-off, the footer adds it) in the Monday Reach PR. Once John merges,
  `press-outreach.yml` sends it (only when John has switched `autoSend` on), BCCs him and sends replies to
  his inbox. Only addresses the outlet itself publishes for this; never a guessed or bought address.
  One email per writer, never a follow-up; anyone who says "no thanks" goes in `data/press-optouts.json`.
- **John tells you what went live.** When he says a listing is submitted or live, record it with the date.
  Check live listings monthly (the page still exists and still links to us); note any that vanish.

## The scoreboard

- **Searches on page 1 of Google** and each watched search (`reach.json` "watch"): direction only. The numbers go to
  John in the Friday email.
- **AI mentions**: Fridays only. Ask each of the `aiQuestions` with web search and score us
  **recommended** (named as a place to go), **named** (mentioned), **cited** (one of the sources) or
  **missing**, in the private doc only: a new top row in "AI answers by week", and the questions, next-week list and
  sites named brought up to date. This is our proxy for "do AI apps name us": they lean on web search results.
  **Missing is the work queue.** When the same article or thread keeps getting cited (a "best golf
  sites" round-up, a forum thread, a review), being mentioned there is worth more than polishing our own
  page: add its author to the pitch list (one short, useful pitch in the outbox) or, for a forum
  thread, draft a genuinely helpful reply for John to decide on.
- **Questions about us**: the `aiQuestions` that name GolfPrice AI. If an AI app describes us wrongly (a
  wrong feature, price or claim), trace it to the page it came from, and make the true fact unmistakable
  on our own pages and in the approved listing copy.
- **Clicks and impressions: direction only** (up, flat, down). Real numbers stay private.
- **Links and listings**: live listings, submitted, packs waiting with John (from `reach.json` "listings").
  Fridays also: how many other websites link to us (John reads it from Search Console > Links > "Top
  linking sites", monthly) and Bing's AI citation count: both go in the private doc, "Monthly readings from John".
- **Targets** live in `reach.json` "targets". Each Friday give an honest verdict against them.

## Never (score 0)

- Mass or auto-generated thin pages (Google's scaled-content abuse policy), doorway pages, keyword stuffing.
- Buying, swapping or scheming for links; comment or forum spam; fake reviews, quotes or testimonials;
  paid or "featured" directory placements; link farms, PBNs or directories that exist only to sell links;
  badge-for-link deals that add clutter to our pages (ask John first).
- Cloaking, hidden text, or anything that shows Google something visitors don't see.
- Posting on Reddit, forums or communities ourselves: draft it for John, who decides.
- Retailer names in public copy ("multiple UK retailers"), fake urgency, "was" prices, invented figures.
  Every number must come from `data/`.
- Changing more than `dailyCap` things a day, or anything the Editor would block (`.github/EDITOR.md`).

## The report (to John, in chat: Monday, Wednesday and Friday)

Charts first (John is a visual learner), in the chat only, never in the repo: what shipped and which way the watched
searches moved, and on Fridays the AI-mention chart from the private doc. Then a short message: shipped yesterday,
today's Reach pack PR link with each item's reach and risk, anything said no to and why, and progress
against the week's targets. No traffic or money numbers. Bullets, no long paragraphs.
