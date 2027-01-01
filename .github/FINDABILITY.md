# Findability policy: SEO, GEO and AEO

John's brief (13 Dec 2026): "maximise our reach and make ourselves as findable as possible by SEO/GEO/AEO
however we can every single day, without putting the site at risk."

This is the master policy. Every agent that touches pages, links, markup, the sitemap or listings follows it:
the Reach lead (`.github/REACH.md`), the search watch (`.github/SEARCH-WATCH.md`), the search agent, the linker,
the AI-answer optimiser, the price page builders and any Claude session. Where another playbook says less,
this one applies. Numbers stay private (the repo is public): direction only in files, figures to John by email.

- **SEO:** being found in Google and Bing results.
- **GEO:** being used and cited by AI answers (ChatGPT, Gemini, Perplexity, Claude, Copilot).
- **AEO:** being the direct answer (AI Overviews, featured snippets, "People also ask").

## The one rule

**Every page we offer to search answers a real golfer's question with data only we have.**
Google's scaled content policy (March 2024, enforced hard through 2026) demotes whole sites that publish many
template pages mainly to rank. Our defence is the same as our strength: our own price record, checked every
6 hours. If a page can't say something no other page says, it stays out of search until it can.

## Every day (what runs, and what it's for)

| When | Who | What it does for findability |
|---|---|---|
| Every 6 hours | Price run (`update_deals.py`, `price_pages.py`) | Fresh prices, verdicts and data stories; an honest sitemap (a date changes only when a fact does) |
| Every 6 hours | Search boost (`seo_boost.py`) | Homepage links to the pages closest to page one |
| After each price run | IndexNow (`indexnow.py`) | Tells Bing (and so ChatGPT search) about **real** changes only |
| Every 3 hours | Search watch | Catches noindex, canonical, robots, sitemap faults, Google updates, missing data stories and page bursts the day they happen |
| Daily (Fix pack) | AI-answer optimiser, internal linker | Markup matches the live price; links lift pages that are nearly ranking |
| Daily 07:43 | SEO navigator (`SEO-NAVIGATOR.md`) | Watches rule changes, upcoming updates and what's happening to sites like ours; sets the course every other agent reads |
| Weekdays 08:23 | Reach lead | Up to 3 risk-scored improvements a day as one PR: long questions answered on the page Google already shows, honest comparisons, seasonal searches, listings |
| Daily | Content engine | Social posts and films that send people (and links) back to the site |
| Weekly | Search agent, coverage hunter | Finds searches to win; adds retailers so more pages compare 2+ shops |
| Monday | Weekly report | The direction of impressions, clicks, AI visits and citations |

## How we win in each

**SEO**
- Answer first: the first two sentences of a page answer its main question with one concrete figure from our data.
- One page per question. Improve the page Google already shows before making a new one.
- Internal links from strong pages to pages on page two. Descriptive link text (the product's name).
- Fast, mobile-first, no broken pages. Canonical points at itself. Titles say what's on the page.

**GEO** (AI answers)
- AI answers mostly cite pages that already rank, so good SEO comes first. Then:
- Extractable facts: short, dated, specific sentences ("lowest UK price on 13 Dec: £X at N retailers").
- Fresh: AI apps favour recent pages. Our 6-hourly prices are the edge; keep "checked on" dates honest.
- Machine-readable: `llms.txt`, `data.json` on every price page, Product markup that matches the live price.
- Be talked about elsewhere: most AI citations point at third-party pages. Earn mentions through listings,
  data stories for the press desk, golf clubs and societies (Society HQ), social films people share.
- Original data people can quote: price indexes, seasonal reports, "biggest drops" (our Black Friday report is the model).
- Bing matters: ChatGPT search leans on it. Keep IndexNow and Bing Webmaster Tools healthy.

**AEO** (direct answers)
- Questions as headings, answered in 40–60 words straight underneath. FAQ blocks only with real data in the answer.
- Comparisons answer "which should I buy" honestly, including when the other one wins.
- One clear verdict per product page (good time to buy / wait / typical), from our own record.

## The quality gate (before any page is offered to search)

A page may be indexed and listed in the sitemap only if **all** of these are true:
1. It answers a question golfers actually search for or ask AI apps.
2. It has data only we have, in a paragraph no other page says (price pages: "What our tracking shows";
   used pages: "What the data shows").
3. There's enough record to say something: price pages need 2+ shops, 30+ days and a price that has moved or 3+ shops;
   used pages 8+ for sale and a week of record (they leave again below 5); brand pages 3+ models from 2+ shops; county pages at least one society.
4. Under a fifth of its words are text repeated on every page of its kind.
5. It's not out of season. Black Friday pages are the exception: they stay in search all year (15 Dec), because Search Console shows they are among our best-ranked pages.
6. Nothing on it is invented: no fake reviews, no "was" prices, no fake urgency, no retailer names in our own copy.

Pages that fail stay live for visitors, as noindex,follow, and join search automatically when they pass.

**Resting pages** (1 Jan 2027): `data/seo-rest.json` lists weaker pages Google had a month or more to show and never did. They carry
`<meta name="googlebot" content="noindex, follow">` and leave the sitemap, so Google alone skips them; Bing and the AI apps that read it
don't. A model returns by itself at three shops. Pages comparing three or more shops are never rested for lack of views: they are our
best work, and the whole site's standing is what holds them back. Add to the list at most once a quarter, never during a Google update.

## The scale rule

- **Grow steadily, never in bursts.** No more than about 10% more indexable pages in any week (the search watch alerts on a burst).
- **A new kind of page** (a new template) starts with **5–10 pages, noindex**, for John to review. Only when they pass the gate
  and earn impressions does the rest follow, in weekly batches.
- No AI-written filler at scale. AI can draft; every indexed sentence must come from our data or be checked.

## Red lines (never, whatever the upside)

- Pages made mainly to rank (doorways): city/town × product, every-colour variants, near-copies.
- Bought links, link swaps, private blog networks, paid "featured" placements, spammy directories, comment spam.
- Hidden text, cloaking (showing Google something visitors don't see), keyword stuffing.
- Fake or AI-made reviews, ratings or testimonials. Markup that claims what the page doesn't show.
- Sitemap dates that change when nothing changed; pinging search engines with unchanged pages.
- Expired-domain tricks or hosting other people's content to borrow our reputation.
- Big structural changes (templates, URL moves, mass noindex) during a Google update or the week after.

## Measure (direction only in files)

- Weekly: Google impressions, clicks and pages shown; Bing; AI-app visits; whether AI apps name and cite us (Friday check).
- Every change says what should move and is checked a week later. If an approach fails twice, change it.
- After any incident, add the lesson to `.github/SEARCH-WATCH.md` and here.

## Lessons

- **24 Dec 2026.** Full audit against Google's scaled content and thin affiliation rules. Since 30 Nov Google has switched
  our whole site between shown and hardly shown, several days at a time (off 30 Nov to 9 Dec, on 10 to 17 Dec, off 18 to 21 Dec,
  back on 22 Dec). Every kind of page moved together, which suggests a judgement on the site as a whole rather than on single
  pages. The site checks found no fault (loading, noindex, canonicals, robots). The weak spot is **used-club pages**: about a third of our searchable pages, most never shown, and
  hardly any clicks. Rule from now on: a page earns its place by being found, not just by passing a word check. The
  tighter gate for used and one-shop brand pages is a separate PR (#451).

- **13 Dec 2026.** Audit after Google's late-November drop: about 760 indexable price pages shared most of their wording,
  60 county pages had no societies, 30 Black Friday pages were out of season. Fixed with the quality gate, a data story
  on every indexed page, and cutting repeated text by more than half. Rule: data first, then the page.
- **10 Dec 2026.** A sitemap date must mean a real change; only send Bing real changes; a one-shop page compares nothing.
