# GolfPrice AI: full handover (updated 4 Dec 2026)

Written for a new Claude chat taking over from the long build chat (Nov to 4 Dec 2026). §12 to §15 are new on 4 Dec: start there for what's live now and what's next. Read this first, then the files it points to. Everything important lives in this repo; nothing depends on the old chat.

**How to start a new chat:** "Read .github/HANDOVER.md in 557tggwysr-ui/golfpriceai-site and carry on as my GolfPrice AI partner." Attach the repo with push access.

---

## 1. John and how he works

- **John Willson**, founder, runs GolfPrice AI solo alongside a full-time job. UK, Windows, no coding background. Claude Pro plan; ChatGPT Go (makes all images there). No Excel. Calls Claude "partner".
- **Every change arrives as an opened pull request** into `main`. John merges; Claude never merges and never commits to `main`. Bundle related changes into one PR; keep urgent ones separate and say "merge now".
- **Agents fix as well as find**, but John approves every change (merging is approval).
- Plain English, short phone-friendly replies, honest risk-flagging. He wants mock-ups (or a storyboard / preview frames) before big creative builds.
- **Visual learner (1 Dec):** charts and graphs alongside text, short skimmable bullets, no big paragraphs. Every agent report leads with charts.
- He works some evenings on his Windows PC (OpenMontage, ChatGPT images) and often from his phone (merges PRs there).
- **Free, or within the Pro plan.** Paid only with his say-so (approved: up to USD 10 per fortnight for one OpenMontage "hero" video he runs on his PC).
- **Keep usage, traffic and money numbers private** (direction only in messages; figures only on the key-locked private stats page and the analyst's email).
- Repo is public; never commit secrets (the GSC service-account .json key must never go in).

## 2. The business and the brand

- **golfpriceai.com**: UK golf price-comparison affiliate site. Tagline **"Full Swing. Not full price."** Promise: no hype, no fake discounts, just better golf gear prices.
- Revenue: Awin affiliate links (publisher, promotional type "Comparison Engine"). Retailer feeds (secrets `AWIN_*_FEED_URL`): Clickgolf, Affordable Golf, Callaway, Callaway Preowned, Clarkes Golf, Major Golf, PAYNTR, Scottsdale Golf. Applied to all golf retailers on Awin plus Greaves Sports, Net World Sports, Reflo (golf products only). Amazon Associates (golfpriceai-21), CJ account (no advertiser yet).
- Competitors watched: Caddence, CaddyCompare, Golf Price Compare, ClubCompass, RiddyGolf, plus whatever the monthly scout finds (never a fixed list).
- Long-term: the UK one-stop shop for golfers ("Golf Ecosystem" is an internal term only, never public).
- Accounts: Instagram @golfpriceai, TikTok @golfprice.ai, YouTube channel UCfAw38hJZ0gYvI0q-NMKqaQ, Pinterest uk.pinterest.com/golfpriceai, Bluesky (auto-posts), X. **No Facebook page** (refused). Reddit u/JohnSarcastic suspended (appeal 18 Nov). Contact GolfPriceAI@outlook.com (hello@golfpriceai.com forwards). Wikidata Q141969698. Open data on Kaggle (golfpriceai), Zenodo, Hugging Face.

## 3. House rules (never bend)

Full versions: `.github/EDITOR.md` (house style, read by the Editor agent) and `.github/SOCIAL.md` (social brief).
- **Never name retailers** in public or marketing copy: "multiple UK retailers".
- **No fake urgency**, countdowns, "only 2 left", or **"was" prices**. "Lowest we've tracked" only when true; "new low" only if the low is from the last 2 days.
- **Positive framing**: show what IS genuinely cheaper.
- **#Ad at the start** of every caption on a post showing a specific product and price (ASA/CAP).
- Tone: golf-club banter plus gentle humour ("think Bob Does Sports"). **Never political, never tragic news, never anyone's real photograph**, never a real person implied to endorse us.
- Original work only; no other brand's assets, logos, characters or music. Event tie-ins borrow colours and mood only (Doomsday = black and green).
- **Ride every trend fully (John, 4 Dec: "It is all about riding on the back of the coattails of a trending subject... We must do everything we can to maximise that.")** A trend post carries the trend's own hashtags first (#SpotifyWrapped #Spotify, #IronMan, #AvengersDoomsday #Doomsday #Avengers), a cover recognisable from the trend's colours and mood, and a caption first line that nods to it. Still never logos, characters, lettering, quotes, music or an implied partnership. On #Ad posts the trend is named in the hashtags only. (Lesson: a "no character names" note once got over-applied and #IronMan was dropped; John was unhappy. Hashtags are fine.) Full rule in `.github/SOCIAL.md` "Trend tie-ins too"; the Editor flags a tie-in missing its trend hashtag.
- **Don't pay to boost trend posts** (a paid post using another brand's hashtag reads as a tie-in). Paid boosts go on His & Hers (see §13).
- Video: music with a beat, **cut on the beat**, sound effects in moderation, no swoosh on every cut. Never invent trends or sounds. **No words baked into photos** (text is added as layers).
- Characters are fictional: banter never bullying, everyone gets a win sometimes, tools shown only as they really are, no invented prices.
- Men's items lead listings (women's shown, not leading). Used/ex-demo/Callaway Preowned stock only in Clubs > Preowned and trade-ins.
- UK spelling.

## 4. Systems

| Part | Where |
|---|---|
| Site | Plain HTML/CSS/JS on **GitHub Pages**, repo `557tggwysr-ui/golfpriceai-site`, domain at Namecheap. Many pages are generated by Python scripts in `scripts/` (e.g. `price_pages.py` → `/prices/<model>/`, `seasonal_pages.py`, `site_chrome.py` = header/menu on ~2,700 pages, `home_v2_build.py` = homepage). Change the script, not just the output. |
| Data | `data/products.json` (~80k listings from feeds, refreshed every 6h by `update_deals.py`), `data/models.json` (price history per model), `data/home-deals.json`, etc. |
| Backend | **Cloudflare Worker** `workers/alerts-worker.js` (~4,750 lines) with a **D1** database: price/back-in-stock alerts, Fourball alerts, Par Price, leagues, Wild Nine scores/groups/avatars (`/wn/...`), Society HQ (`/soc/...`), live scorecard (`/sc`), Bag Draft, polls, Clubhouse keys and passkeys, stats. **John deploys it by hand**: Cloudflare → Workers & Pages → the alerts worker → Edit code → paste the file → Deploy. Free Workers plan. Tables are created by the worker itself ("no such table" on first run is fine). |
| Email | **Brevo** (Friday "Genuine Drops" at 16:00 UK, alerts, journalist list). |
| Analytics | GA4 G-7ZQDX25S1W and Microsoft Clarity, only after cookie consent. Search Console via service account (secret `GSC_SERVICE_ACCOUNT_JSON`), Bing Webmaster Tools. SEO connector chosen: Windsor.ai (free, GSC only). |
| Socials | Instagram Graph API (secrets `IG_USER_ID`, `IG_ACCESS_TOKEN`: an "EAA" token, so `ig_api()` uses graph.facebook.com). **The working token comes from the Meta app → "API setup with Unified login" → Generate token, with `instagram_manage_insights` added to that section's permissions (fixed 4 Dec: insights now read reach and likes).** Graph API Explorer tokens can't see the IG account (there's no Facebook Page), so never use one. Bluesky (`BLUESKY_HANDLE`, `BLUESKY_APP_PASSWORD`), YouTube Data API key (read only). ElevenLabs (`ELEVENLABS_API_KEY`) for music and narration. |
| Claude in Actions | `CLAUDE_CODE_OAUTH_TOKEN` (the Editor and some agents call Claude). |
| MCP | The site publishes its own MCP connector (`server.json`, workflow `publish-mcp.yml`); John has it connected as "GolfPrice_AI". |

Secrets in use (names only): ALERTS_SECRET, AWIN_* (API token, publisher id, advertiser id, 8 feed URLs), BLUESKY_*, BREVO_API_KEY, CF_ACCOUNT_ID, CF_API_TOKEN, CH_API_KEY (Companies House: **not added yet**, step D5 left for later), CJ_*, CLAUDE_CODE_OAUTH_TOKEN, GA, GSC_SERVICE_ACCOUNT_JSON, HF_TOKEN, IG_*, KAGGLE_*, PSI_API_KEY, YOUTUBE_API_KEY, ZENODO_TOKEN.

**Claude-side notes:** in Claude sessions GitHub's GraphQL API is blocked: use REST (`gh api repos/...`), e.g. open PRs with `gh api repos/557tggwysr-ui/golfpriceai-site/pulls -f title -f head -f base=main -f body`, download release assets with `gh api -H "Accept: application/octet-stream" repos/.../releases/assets/<id>`. Commit as `git -c user.name=Claude -c user.email=noreply@anthropic.com`, push with `git -c push.negotiate=true push`. Work in a git worktree per change off `origin/main`.

## 5. The site (main areas)

Shop and price pages (`/shop/`, `/prices/<model>/` with price history, seasonal hubs incl. Black Friday/Cyber Monday/Christmas/winter, `/prices/watch/` monthly report + press note), deal tools (price check, back-in-stock, alerts, best time to buy, Assemble Your Arsenal `build-your-bag.html`, cheat sheet, compare, find your fit, wishlist, browser extension), **the Clubhouse `/play/`**: Wild Nine, Par Price (daily), Higher or Lower, the Bag Draft (monthly fantasy kit), the Oracle, People's Bag, leagues, Ace Board, Pin Seeker coming January, beta games in `/play/lab/`; My Clubhouse (`/play/my-clubhouse/`), live scorecard, **Society HQ** (`/societies/`: Money Sorted payments, awards, league, Society Day Finder), courses, The Fourball pages (`/fourball/`), The Clubhouse Journal (`/journal/`), private stats page (key-locked), `llms.txt` for AI apps.

Held-back menu items (add when their pages exist): "Improve" and "Courses" in the top menu; "The People's Bag" and "Start golf for £X" cards on `/shop/`; a live "biggest drop" card in the Shop mega menu.

## 6. The agents

### GitHub Actions (`.github/workflows/`, reports in `data/agents/`)
| Agent | When (UTC) | Does |
|---|---|---|
| update-deals | every 6h | pulls all feeds, rebuilds products and pages |
| catalogue autopilot | 06:50 daily | feed health, misfiled products (`catalogue-report`) |
| claims guardian | 06:55 daily | checks every price claim against retailer pages (`claims-report`, target ≥99%) |
| revenue guardian | 06:20 daily | broken/untracked affiliate links |
| fix pack | 07:30 daily | **opens the daily "Fix pack" PR** (hides wrong listings for 3 days, refreshes llms.txt, etc.); John ticks/merges |
| mystery shopper | 02:10 daily | walks pages like a shopper (`shopper-report`) |
| content engine | see §7 | plans, makes and posts social |
| editor | after content/fix runs | Claude review of every post and pack; can **hold** posts (`editor-holds.json`) |
| search-to-page | Mon 05:10 | search gaps → pages |
| watchdog | every 3h | alerts John (GitHub "Agent health" issue) if an agent is late or failing |
| retailer insights | 2nd monthly | |
| data story | 1st monthly | monthly price story (`story.json`) for the press |
| most-compared | 04:20 daily | ranking |
| friday-email | Fri 15:00/16:00 + sale days | Genuine Drops email |
| press-email | daily 09:15 check | monthly UK Golf Price Report email |
| bluesky | manual | genuine drops to Bluesky |
| His & Hers render | manual | test renders of the comic series |
| publish-open-data / zenodo / mcp | manual | |

### Claude scheduled tasks (run in fresh cloud sessions; they open PRs or message John)
Recurring:
- **Daily 11:43**: sends John today's TikTok/YouTube videos, covers and captions with times (he posts those himself).
- **Findability policy** (13 Dec 2026): `.github/FINDABILITY.md` is the master SEO/GEO/AEO rulebook (daily routine, quality gate, scale rule, red lines). Every agent that touches pages, links, markup, the sitemap or listings follows it.
- **Weekdays 08:23 Reach lead** (new 2 Dec; playbook `.github/REACH.md`, settings `data/agents/reach.json`): one "Reach pack" PR a day of risk-scored SEO/AI-discovery changes; Mondays 2–3 listing packs for John to submit (target 5 live listings by 31 Jan); Fridays the AI-answer check (recommended / named / cited / missing).
- **Mon 09:13 weekly review**: reads every report, runs the ideas loop (`.github/IDEAS.md`, `data/ideas.json`), charts first, one PR.
- **Thu 19:37 Fourball writers' room**: writes The Fourball episodes (`data/fourball.json`, `social-bank.json` sequences), asks John for photos.
- **Sun 10:17 press reminder** (only before a first Tuesday) and **Tue 08:40 press desk** (first Tuesday only: pitch drafts per outlet + new writers).
- **5th & 19th joke hopper**, **8th & 22nd channel scout** (platforms + format/trend review, opens a PR, charts first), **1st & 15th moments planner** (events 90 days ahead, colours, queue drafts, hero brief), **2nd monthly** AI-answer/competitor/SEO/AI-app check, **5th games scout & lab** (Wild Nine improvement + one beta, charts first), **9th strategy board**.

One-offs booked (4 Dec):
- Sat 12 Dec 10:00: brand-value data carousel for Mon 14 Dec (which brands' prices drop most).
- Mon 14 Dec 10:00: Fourball EP7 script and photo prompts (EP7 airs Wed 6 Jan).
- Tue 15 Dec 08:47 "Doomsday hero: captures pack": **obsolete** (the film was made from the v1 brief; brief v2 PR #161 was closed). Ignore it or ask John to delete it.
- Wed 16 Dec 08:47 and 10:00: two Doomsday price checks (duplicates; either one does the job): compare the film's prices (Callaway Elyte Driver £249, Wilson DYNAPWR Irons £399, Ping Prodi G 24 Putter £89, total £737, checked 28 Nov) with `data/models.json` minPrice. On 4 Dec the driver was **£279**. If anything moved, give John a ready-to-paste OpenMontage prompt to update only those price cards (he wants the rest of the film, incl. the black opening and the pause, kept exactly).
- Mon 4 Jan 09:00: Journal January article (which brands' clubs lose value fastest), go-live Thu 7 Jan; also the 5 Jan press pitch angle.

## 7. Social media: how it runs now

**Read `.github/SOCIAL.md` and `.github/EDITOR.md`.** Engine: `scripts/agent_content.py` (+ `agent_video.py`, `agent_cine.py`, `agent_brush.py`, `agent_audio.py`, `agent_social.py`, `agent_heist.py`, `agent_newsroom.py`, `agent_editor.py`).

- **Modes** (Actions → "Agent: content engine" → Run workflow → pick mode → green Run workflow): `plan` (Sun 17:00: next week), `trends` (Wed), `moment` (08:15 and 17:45: newsroom + price moments), `post` (12:30 and 19:30), `sound`, `resound`, `remake` (rebuilds this week's guess videos, tips carousels, price moments), `hishers` (adds His & Hers to the next two Sundays).
- **Approval**: each post has a tick box in a GitHub issue labelled `content-pack` (weekly pack issue, same-day issues, "His & Hers: tick to approve"). Only ticked posts auto-post. If no pack issue is open, same-day posts get their own issue.
- **Auto-posting**: Instagram and Bluesky at the post's slot. John posts TikTok, YouTube Shorts, X and Pinterest himself from the **content pack page** `golfpriceai.com/social/pack/` (5-week schedule at the top with status: ✓ Posted / Ticked / To tick / Held; tap ▶ Watch; captions per platform; suggested times; downloads).
- **Timing test** (from 24 Nov, four weeks): posts alternate lunchtime 12:30 v evening 19:30 (`SLOTS`, `slot_test`); Monday's 11:43 message asks John "lunch or evening" from his TikTok/YouTube analytics.
- **Weekly rhythm**: Wed **The Fourball** (Big Dave, Phil, Steady Steve, Gaz, Kev; fixed day), Fri **Price Check Friday**, fortnightly **Myth or Mulligan** and **Budget or Bougie?**, Sun 19:30 **His & Hers**; plus price drops, Wild Nine, guess games ("Higher or lower? No googling": the real price comes in UNDER the guess, covers never show the answer), tips carousels (colour journeys, real products with today's price), memes from `data/social-bank.json` + photos in `data/social-library.json`, event tie-ins from `data/moments.json` / `data/content-queue.json`, and same-day newsroom posts.
- **Every post**: original music (Fourball keeps its theme), a polished cover matching the video's colours, TikTok caption = same full message as Instagram, one claim per platform, suggested release times, **story hashtag first on news/event posts** (#Doomsday, #BlackFriday: newsroom gives `tags`), posts' video files live on GitHub releases `pack-<monday>`.
- **The Editor**: holds posts that break rules or the premium visual standard. Holds are in `data/agents/editor-holds.json`; a post John has released goes in its `released` list and **is never re-held** (fixed 25 Nov after Doomsday was held three times). To release: PR removing the id from `posts` + a `released` entry.
- **Posting windows**: a timed run that GitHub starts late only posts 11:45–16:00 or 18:45–23:00 UK; otherwise it stops (a 19:30 run once arrived at 03:07). Manual runs always post. Saves retry on push races.

### His & Hers (comic series, new 26 Nov)
**Locked style from EP4 (John, 4 Dec 2026): animated panels + commentary.** Each episode is still four portrait panels drawn in John's ChatGPT His & Hers chat; then each panel is animated in OpenMontage on John's PC with **Gemini Omni** image-to-video (same art style, natural cartoon acting, no text, no cuts, about 5–8 s each, roughly $1–2 a panel inside the fortnightly budget). Clips go to `assets/social/heist/clips/epNN-K.mp4` and the panel's `clip` field in `data/heist-episodes.json`; `scripts/agent_heist.py` plays them under the caption boxes and bubbles (short clips ease to 60% speed, then hold). Commentary is back: the caption boxes are read by ElevenLabs **Older Joe** (`data/heist-voice.json`); content-engine mode `hhtest` (env HH_EP) renders an episode with the voice to `assets/social/heist/tests/` to hear first. Claude writes each episode's motion prompts (one per panel) for John to paste into OpenMontage.
Him (navy hoodie, beard) v her (green quarter-zip, sunglasses on head) and his golf-kit habit; she gets the last word. (History: John rejected Piper computer narrators on 26 Nov; ElevenLabs Older Joe brought back and locked in on 4 Dec.) Caption boxes now lean to traditional golf commentary over everyday life ("Textbook course management", "You simply can't teach that"), comic speech bubbles, an original sneaky music theme, cuts on the beat, the hook big in the first second, end card back to a category page (no prices, so no #Ad). EP1 was the original "Golf Heist" video (the driver, made in OpenMontage). EP2 **The Golf Balls** posts Sun 29 Nov 19:30; EP3 **The Rangefinder** Sun 6 Dec 19:30 (both ticked in issue #56). Next: EP4 The Receipt, EP5 The Early Tee Time, EP6 The Christmas List (December) — prompts in `.github/handoff/HIS-AND-HERS-PROMPT-PACK.txt` with reference frames in `assets/social/heist/reference/`. Panels → `assets/social/heist/epNN-K.jpg`; script → `data/heist-episodes.json` (hook, ig/x/yt captions, tags, narr, say bubbles with `box`/`to` positions, `replace`, `cap_right`, end card); renderer `scripts/agent_heist.py`. Reach: captions ask for a send/tag; IG #HisAndHers #golfhumour #golfcouple #golflife #golfer #golf; TikTok #HisAndHers #golftok #golfhumor #couplecomedy #golf. Landscape panels make a two-panel comic page; portrait fill the screen. A separate His & Hers chat may be used for episodes.

### Photo requests
John makes images in ChatGPT from prompt packs in `.github/handoff/` (no words in pictures, portrait 1024x1536). Claude checks each (character match, no logos/lettering; blur small logos), saves as JPG q88 and tags it in `social-library.json`. Still wanted: the rest of the 30-scene pack (scenes 11–30, 15 and 30 seasonal first) and **scene 10 again in portrait**.

## 8. Wild Nine (flagship daily golf game)

Source now in `games/wild-nine-src/` (see its README); built page `play/wild-nine/index.html`. Launched 24 Nov (first Bluesky video post). Birdies currency (earned per round/under par/challenges, practice capped 3/day) spent in a cosmetics-only Pro Shop linked to real products; monthly drops lined up Dec–May 2027 (Easter ball in March because Easter is 28 Mar 2027; April season "The Spring Blossom Open"; no "Masters" names). Birdies live in the player's browser (localStorage), not the server. Leagues, mates' tables, avatars (`js/wn-avatar.js`, `css/wn-board.css`), share card. Caddie cards reduced on 24 Nov (see README). The game master agent reports difficulty (target +2 to +4).

## 9. Known gotchas (learned the hard way)

- **GitHub's scheduled runs are unreliable** (delayed hours or skipped). For important posts, check after the slot and start the run manually (Actions → content engine → post). The watchdog flags agents that are late.
- **The clock** (27 Nov): because of that, the Cloudflare worker starts the on-time runs itself (`CLOCK_JOBS` in `workers/alerts-worker.js`: posts 12:30/19:30, price update every 6h, claims 07:00, Friday email 16:00, sale-day 07:05 email). It needs the worker secret `GH_DISPATCH_TOKEN` and a `*/5 * * * *` cron trigger. Only add jobs that are safe to run twice (GitHub's late run may still arrive).
- **"Run workflow" needs the final green button**; John has missed it once (remake didn't run).
- Several agents commit to `main` at once: all workflows now retry the push 5 times.
- When a cover or card looks off, the Editor will hold the post: fix the visuals at the source (engine code), not just the file.
- Cookie banner covers the buy button on phones on first visit (shopper agent flags it daily) — a slimmer banner is a pending suggestion.
- 7 club **shafts are filed as clubs** (e.g. "ACCRA FX 3.0 Shaft" under drivers), spoiling those pages' lowest prices — pending tidy-up.
- The Instagram token is a long-lived EAA token: when posting fails with an auth error, John regenerates it in Meta's app dashboard and updates the `IG_ACCESS_TOKEN` secret.
- The worker must be re-pasted into Cloudflare by John whenever `workers/alerts-worker.js` changes.
- **Crawlers inflated / broke the visitor counter** (2–3 Dec: Meta's `meta-webindexer` flooded `/signal` with no Origin, and price-page visits read 3 v a usual ~39 while Awin clicks were normal). Fixed by PR #148 (worker `BOT_UA` regex + Cloudflare verified-bot category; beacons with no Origin accepted via Referer and tallied as `sigx/referer`; `js/site.js` stops crawlers sending beacons). John deployed it. If counts look odd again, suspect counting before suspecting traffic.
- **Claude's sandbox can't reach retailer image CDNs, golfpriceai.com or workers.dev.** Anything that needs the live site or product photos (screen recordings) runs in GitHub Actions: add a mode to `scripts/agent_content.py`, push a branch, then dispatch "Agent: content engine" with `ref=<branch>` (`gh api -X POST repos/.../actions/workflows/agent-content.yml/dispatches -f ref=<branch> -f 'inputs[mode]=<mode>'`). The run uses that branch's workflow file and commits its outputs back to the branch. **Remember to add any new output folder to the workflow's "Save the plan, cards and pack" list** (missed once, cost a re-run). Wild Nine runs locally from `games/wild-nine-src/index.html`, so it can be recorded in the sandbox.
- **Don't push more commits to a PR John may already have merged**: check `merged` first; if it's merged, open a new PR (happened with #166 → #167).
- Video renders of 1080x1920 clips must stream frames (a whole episode held in memory was OOM-killed at ~6 GB).
- `workflow_dispatch` and a no-op `update_trigger` have occasionally been blocked by the session's safety classifier; deleting a scheduled task was blocked on 4 Dec. Ask John to do it in his scheduled tasks list.

## 10. Open items and the roadmap

See §14 for the live action list (4 Dec). Longer-term direction:

**Agreed direction (from John, Oct–Dec 2026)**
- Weekend Medal (parkrun for golf: free weekly national competition from normal weekend rounds, Sunday-night result, a mate signs the card) is the headline idea; society competitions (Society Cup, Draft Night, Society Day Finder, Prize Picker, tour planner); Internet-Invitational-style societies v societies. Course Report, Cost of Golf and the Preowned upgrade are frozen.
- Identity: backed-up Clubhouse key and co-organisers, passkey log-in, then society growth (start-a-society guide, Find a Society, polls, live scoring, county pages).
- Wild Nine: Hometown moonshot (every UK town a course from its real map), County Cup, Send a Round, "your golfer is your wishlist"; continuous monthly improvements; **high-quality animated characters** to build stories and promos around (2 Dec; mock-ups and a pilot first, not puppet-style).
- **Reach**: be found on Google and in AI apps for golf price comparison (Reach lead, listings, long-question and comparison answers), white-hat only, never risking months of work.
- **Social**: premium video every day, ride every trend fully, one feature/tool video a week with real screen recordings, His & Hers animated weekly, The Fourball weekly, a hero film each fortnight, big moments planned 90 days ahead.
- The Clubhouse Journal (about one data-led article a fortnight). Monthly press pitch (first Tuesday). WLGM "watch the course tour" links on course pages and the Society Day Finder (scoped 1 Dec). Padel version scoped, not built. Headwear filter split. More My Game stats. Growth plays: The Cheat Sheet, Restock Radar, The Cost to Change. Social profile-picture icon. B2B idea: licence the price pipeline.
- Ideas loop: every idea goes through `.github/IDEAS.md` (objectives traffic/revenue/retention/trust/efficiency; challenge; Impact × Confidence × Ease; shortlist at 36+).

## 11. Recent history (23–27 Nov 2026)

Agents set up end to end (Monday checklist, GSC/Instagram/YouTube/Cloudflare keys); Instagram + Bluesky auto-posting live; Wild Nine launched and in menus/hub/My Clubhouse leagues; League page redesigned; music and SFX on every video; caption and cover rules from John's social review; timing test; story hashtags; content pack page with 5-week schedule; Editor re-hold fix; posting-window guard; push retries; price moments made honest; Wild Nine card fixes, fewer cards, Birdies verified, seasonal shop fixed; homepage search hint fixed ("Clubs, balls, brands…"); His & Hers series built and scheduled.

## 12. Recent history (28 Nov – 4 Dec 2026)

- **Golf Advent Calendar** (1–24 Dec): a door a day (`scripts/agent_advent.py`), 07:05 tick email, backup crons `5 8,9,10 1-24 12 *` because GitHub dropped two scheduled runs on 3 Dec; door video keeps the whole row of doors in shot with words on a solid panel; green-and-gold `advent` palette (PRs #143, #146).
- **Wild Nine Christmas** (PR #139): the course gets more Christmassy hole by hole 14 Dec–1 Jan (North Pole sign counting the miles down, sleigh trails, reindeer, gingerbread, stockings, fairy lights, wreaths, jumpers, presents). The seasonal **North Pole hole "The Sleigh Run"** (green inside a snow globe; find a way in via Santa's grotto chimney or the sleigh) plays Sat 19 Dec and 24, 25, 26 Dec. Labels no longer overlap (PR #165).
- **Year-in-review film** (Spotify Wrapped-style, `scripts/social_golf_year.py`, 11 cards, general relatable jokes, Wrapped colour scheme, "ONE GOOD DRIVE" replay card): posted Fri 4 Dec 19:30 with #SpotifyWrapped #Spotify (PRs #140, #152, #157, #159).
- **"Iron, man… Wrong kind."** reactive post in red and gold (no character or brand named; #IronMan to be added by hand on the live IG post). "Love you 3000" advised against (Marvel sells official merch with it).
- **Visitor-counter fix** (PR #148) and **Instagram insights** working (Unified-login token with `instagram_manage_insights`).
- **Reach lead** set up (PRs #137, #138, #150, #151): charts helpers `bars()`/`trend()` in `scripts/agent_common.py`; listings track with approved copy (tagline "Full Swing. Not full price.", clothing mentioned); long-question and comparison finds from 90 days of Search Console.
- **Content pack** honours `"skipped": true` (PR #158; the duplicate Secret Santa).
- **Build Your Bag beat film** (PR #160, posts Tue 8 Dec 19:30): John loved the music, so the film was rebuilt bigger and cut on its beats (`scripts/social_bag_film_rec.mjs` records six real picks on the live site; `scripts/social_bag_film.py` cuts them on a fixed ~112 BPM beat grid; content-engine mode `bagfilm` re-records from the live site in ~10 min). Real products and prices, so **#Ad**; picks skip junior/practice/left-hand items and search for a proper wedge.
- **Doomsday hero film** (OpenMontage, John) queued for Fri 18 Dec 19:30 with **John's own thumbnail** ("DOOMSDAY? GOLFPRICE AI") and #AvengersDoomsday #Doomsday #Avengers (PRs #162, #163).
- **North Pole teaser film** (OpenMontage, from real gameplay Claude recorded with a virtual clock, `scripts/social_northpole_rec.mjs` with `VCLOCK=1`) queued for Sat 12 Dec 19:30 with John's ChatGPT snow-globe thumbnail (PR #166). John may send a re-cut with a longer putt-drop; swap it in `assets/social/launch/north-pole-hole-teaser.mp4` if so.
- **His & Hers goes animated with commentary** (PRs #164, #166, #167): see §13.

## 13. Video-making playbook (how we make premium video now)

- **John's PC route (OpenMontage + Claude Code):** File Explorer → `C:\Projects\GolfPriceVideos\OpenMontage` → type `powershell` in the address bar → `claude` → paste the brief (the part between the dashed lines). Inputs and outputs live in a fixed structure (John, 11 Dec 2026): `OpenMontage\GolfPrice\His-and-Hers\EPNN-Title\{panels,clips,previews}\` (files `epNN-K.png` / `epNN-K.mp4`), `GolfPrice\Fourball\EPNN-Title\photos\`, `GolfPrice\Hero-Films\`, `GolfPrice\Tests\`, `GolfPrice\Inbox\`; every brief names these exact paths. Each brief carries a hard **budget cap**, asks for a cost check before paid steps, and asks for 6 preview frames before finishing. Budget: **USD 10 a fortnight** in total (hero film + His & Hers clips + tests); say what's been used. Music and voice come from John's **ElevenLabs** (already paid). He can run two PowerShell windows at once.
- **Briefs Claude writes** are plain text files sent with SendUserFile: brief at the top, rules (no retailers, no fake urgency, #Ad only with prices, UK spelling, no real people, no brand/film assets, Instagram safe areas: top 250 px and bottom 350 px clear), end card ("Full Swing. Not full price." + URL), caption with trend hashtags. Real figures only from `data/`.
- **Real footage beats generated footage.** For tools and games, Claude records the real thing and hands it over: site pages via Actions (`bagfilm`-style modes), Wild Nine locally with the virtual clock (smooth 30 fps at full phone resolution; Chrome's own screencast is only 390 px / ~9 fps). Give OpenMontage a MOMENTS.txt with the seconds of each key moment.
- **Thumbnails:** John likes making them in ChatGPT. Give him a paste-ready prompt (9:16, text inside the centre 4:5, exact spelling, no people/brands). Resize his image to 1080x1920 (crop, don't squash) and use it as the cover.
- **His & Hers (locked 4 Dec):** four portrait panels from John's His & Hers ChatGPT chat → Claude writes one motion prompt per panel (keep the exact comic art style, natural cartoon acting, no text, no cuts, 5–8 s, Gemini Omni, cap ~$5 an episode) → John runs them in OpenMontage (he may send one joined MP4: split it at the cuts, e.g. with a frame-difference check) → clips to `assets/social/heist/clips/epNN-K.mp4` and each panel's `clip` field → `scripts/agent_heist.py` renders captions, bubbles, music, end card and **Older Joe's commentary** (`data/heist-voice.json`; content-engine mode `hhtest` with env `HH_EP` renders a voiced test). EP4 "The Receipt" is the template (Sun 13 Dec 19:30). Next: EP5 "The Early Tee Time", EP6 "The Stocking" (panels exist; motion prompts not yet written).
- **TikTok boost plan (4 Dec):** boost His & Hers, not trend or #Ad posts. Wait for EP4, give it 24 h; if it beats EP2 (best so far: ~0.9 likes per 100 views, about double anything else), Promote with **Goal: followers**, UK 18+, sports/golf interests, **£5–£10 over 2–3 days**, then compare followers gained with spend. Likes overall are under 1 per 100 views: normal for a new account.

## 14. Action list (as of 4 Dec 2026, 20:30)

**Waiting on John**
- Awin → Toolbox → Create-a-Feed: tick Scottsdale Golf's **large_image** and **alternate_image** columns, save (same feed URL). Then Claude checks the next refresh pulls the bigger photos.
- Add **#IronMan** to the live Instagram irons post caption by hand.
- Optional: North Pole re-cut (longer putt drop) → swap the file.
- Delete the obsolete "Doomsday hero: captures pack" scheduled task (15 Dec) and one of the two duplicate 16 Dec Doomsday price checks.
- Boost EP4 on TikTok after 24 h if it performs (above).

**Next for Claude, in order**
1. His & Hers EP5 and EP6 motion prompts (one per panel) for an OpenMontage session.
2. Bing Webmaster Tools: it was verified in Oct 2026; next is getting the Reach lead its readings (AI/Copilot citations, inbound links) and making sure IndexNow and the sitemap are submitted. Send John short steps.
3. WLGM: confirm the course-tour URL format and the Awin deep-link, then the "watch the course tour" links on course pages and the Society Day Finder.
4. Catalogue follow-up: a model's minimum price can mix ex-demo/used listings with new ones (found via the year-in-review Srixon card); keep minPrice to new stock (used stays in Preowned only).
5. Optional: run a D1 query to confirm signal counts look normal after the worker deploy.

**Coming up**
| When | What |
|---|---|
| Sat 5 Dec | Games scout & lab; joke hopper; Secret Santa collage 19:30 |
| Tue 8 Dec 19:30 | Build Your Bag beat film (#Ad) |
| Tue 8 Dec | Channel scout (opens a PR) |
| Wed 9 Dec | Strategy board |
| Thu 10 Dec | Journal: "What golf gifts actually cost in 2026" live |
| Sat 12 Dec 19:30 | North Pole teaser (no #Ad) |
| Sun 13 Dec 19:30 | His & Hers EP4, animated + commentary |
| Mon 14 Dec | Brand-value data carousel; Fourball EP7 prep |
| Wed 16 Dec | Doomsday price check |
| Fri 18 Dec 19:30 | Doomsday hero film (#Ad, film's UK release day) |
| Sat 19 Dec | North Pole hole first plays (also 24, 25, 26 Dec) |
| ~22 Dec | Timing test (12:30 v 19:30) ends: use the winner |

**Open PRs:** none at 20:30 on 4 Dec (all of #157–#167 merged or closed).

## 15. How to pick up

Start the new chat with: *"Read .github/HANDOVER.md in 557tggwysr-ui/golfpriceai-site (especially §12–§15) and carry on as my GolfPrice AI partner."* Attach the repo with push access. Then:
1. `git fetch` and skim `git log origin/main --oneline -30` for anything after 4 Dec.
2. Check open PRs and the scheduled tasks list.
3. Ask John which item from §14 he wants first (he usually says what's next himself).
