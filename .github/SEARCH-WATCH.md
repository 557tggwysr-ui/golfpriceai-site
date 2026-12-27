# Search watch: the playbook

Why: on 30 Nov 2026 Google stopped showing most of our pages overnight and nobody noticed for ten days.
The search watch (`scripts/agent_search_watch.py`, every 3 hours) now catches problems the day they happen.
Numbers go to John by email only. `data/agents/search-watch.json` keeps the events and lessons, direction only.

## What it checks

| Every 3 hours | Once a day (after 07:00 UK) |
|---|---|
| robots.txt doesn't block us and still names the sitemap | Search Console: impressions, clicks and pages shown vs the same weekday over 4 weeks |
| Sitemaps load and list pages | Google's index verdict on the key pages |
| Sitemap honesty: no more than half the pages claim the newest date, and never over 25% three days running (a big shop sale can honestly move 25% for a day) | Sitemap errors, and that Google read it in the last 10 days |
| Key pages and a random sample: load, no stray noindex, canonical points at itself | AI apps (ChatGPT etc.) still sending visitors |
| Google's update list: start, end, and the before/after a week later | Monday: the 8-week picture, so silence never means "not running" |

## When an alert comes

1. **A site check fails** (noindex, canonical, robots, sitemap): it's ours. Fix it today, as an urgent PR on its own.
2. **Google search fell by half or more:**
   - First rule out our side: any site check alerts? Any big merge in the 48 hours before?
   - Check Search Console: **Manual actions** and **Security issues** (John).
   - Is a Google update running? (The watch emails when one starts.) If so, don't change templates, URLs or noindex rules until a week after it ends.
   - If no update and no fault: Google is re-sorting. Keep publishing, change nothing big, wait for the weekly picture.
3. **AI apps went quiet:** check Bing Webmaster Tools (ChatGPT search reads Bing) and that IndexNow is still sending.
4. **The sitemap date bug is back:** find which builder stamps today's date on unchanged pages (`scripts/price_pages.py`, `page_fingerprint` and `write_sitemaps`). The menu, footer, dates and running averages must never count as a change (24 Dec 2026: one new menu link re-dated unchanged pages).

## During a Google update

- No big structural changes (templates, URL moves, mass noindex) from the day it starts until a week after it ends.
- Normal content, prices and social posts carry on.
- Judge the update only by the before/after email: the week after it ends vs the week before it began.

## Lessons (newest first; the agent's file keeps the full list)

- **10 Dec 2026.** Watch search daily, not weekly. A sitemap date must mean a real change. Only send Bing real changes. A one-shop comparison page compares nothing, and thin pages at scale drag the whole site down. Don't react to swings during an update.

After every incident, add the lesson here and to `data/agents/search-watch.json` ("lessons"), with the rule that now prevents it.
