# GolfPrice AI: social media creative brief

John approved this on 21 Nov 2026. It merges his creative brief (written with ChatGPT) with our
house rules. Every agent that makes, plans or reviews social posts reads this alongside
`.github/EDITOR.md`, and where they disagree, EDITOR.md wins.

**Make people laugh first. Give them something useful second. Help them save money third.**

## The January test: 4 to 31 January 2027 (John, 24 Dec 2026)

Why: the audit of 24 Dec found most films were a still with words on, seven in ten were adverts, and formats were ranked on a handful
of viewers. Fewer posts, more people in them. Code: `scripts/social_shows.py` (`LINEUP`), planned by `agent_content.plan_week`.

| Day | Show | Rule |
|---|---|---|
| Mon | One carousel | Worth saving or arguing about, not an advert |
| Wed | The Fourball, out loud | One scene, one joke, 8 to 15 seconds, spoken (`data/fourball-scenes.json`); one scene keeps one season, never frosty and sunny photos together |
| Thu | A second carousel (added 27 Dec 2026) | 7 Jan new v used, 14 Jan January excuses, 21 Jan The Price Is Wrong round, 28 Jan what £100 buys |
| Fri | Worth It? | One product, one question, a verdict from our own record. Buy and wait take turns |
| Sat | You Know The Feeling | One tiny moment every golfer knows, no faces, made with OpenMontage (brief: `.github/handoff/YOU-KNOW-THE-FEELING-BRIEF.txt`) and labelled as AI. Never passed off as filmed footage. No clip, no post |
| Sun | His & Hers | As now, ending on a question people answer |

**Carousels stay, with a moving first slide wherever possible** (John, 27 Dec 2026: "Carousels are doing well at the moment so let's keep them"). `scripts/moving_first.py` makes it for every kind from the slide's own pieces: the whole headline from frame one, pictures in on the beat, ending on the still, with upbeat music at 124 BPM (three styles take turns). Instagram gets the film; TikTok can't mix video and photos in a swipe post, so John uses the still `-s1.jpg` there. A new carousel design needs nothing extra if it's a web page (`carousel_pro.py`); a painted one calls `mark()` after each piece.

**Six rules for every video:** 1) frame one is already happening; 2) finish "Send this to the mate who..." or don't make it;
3) something changes by second one, three and seven; 4) somebody speaks, and it works with the sound off; 5) one idea;
6) end on the payoff, then finish properly: the last face holds for the laugh and a short sign-off lands with a sting (John, 27 Dec 2026: without one, The Fourball films "don't appear to be finished"). Never a separate logo card. `opening_problems()` holds a film whose first frame is blank, dark, washed out or still.

**Riser, silence, impact** (John's reel, 24 Dec): build a rising sound for under two seconds into the reveal, stop it dead, then land the answer with one deep hit. Once per film. Everything that moves eases in and out. It lifts the middle of a film; it can't save a weak first second.

**Scoring:** watch time and sends are read for every Reel. A format isn't ranked until enough people have seen it (`REACH_ENOUGH`).
Reach is stored as an index (best post = 100), never a figure: this repo is public.

**On Monday 1 February:** compare January with December by watch time, sends and reach index, keep what earned its place, tell John
with a chart. Same-day news posts still run. Posts moved out of January (Price Is Wrong carousel, The Zero Fix, new v used) go out from 2 February.

## Who we are
GolfPrice AI helps UK golfers spend less on the kit they love, without searching dozens of shops.
We're not a retailer. We're the mate who always knows where it's cheaper.

- Premium but approachable. Funny, witty, occasionally sarcastic, British.
- Golf-obsessed, never too serious. Confident, never arrogant.
- Helpful without sounding like an advert. Never sounds like a corporate marketing department.
- Think entertaining golf creator, not golf retailer. Audience: everyday, weekend and amateur golfers.
- Lines we use: "Full Swing. Not full price." · "Stop overpaying for golf gear." ·
  "Better golf deals. Less searching." · "Your money deserves a better handicap than you do."

## The 14 formats (what a post is)
In `data/social-formats.json`, with the visual styles each can use:
1 Relatable golf meme · 2 Golf comedy sketch · 3 Golf challenge · 4 Reaction / hot take ·
5 Mini golf drama · 6 Educational carousel · 7 Myth buster · 8 Price drop alert ·
9 Budget vs premium · 10 Data nobody noticed · 11 Community / UGC · 12 Behind the scenes / lo-fi ·
13 Trending culture remix · 14 Golf confession / storytime.

**Mix across every 14 posts** (a guide, adapted to what performs): 4 entertainment, 2 challenge or
trend-led, 2 educational, 2 product or deal, 2 community, 1 data, 1 behind the scenes.
Never the same format twice in a row. No hook, joke or set-up repeated within 60 days.

**Series** (a reason to follow and subscribe): Price Check Friday (price drop alert, Fridays),
Myth or Mulligan (myth buster carousel), Budget or Bougie? (budget vs premium).

## The looks (how a post looks)
- **Style A, golf humour:** cinematic golf photo, dark green brush-stroke banner with the set-up at
  the top, the punchline in a yellow brush banner near the bottom, comic arrows, underlines and
  burst marks. For memes, sketches and relatable moments.
- **Style B, big headline:** full-screen photo, one oversized headline in white and yellow, a dark
  green supporting banner, minimal graphics. For quick facts, questions, hot takes and punchlines.
- **Carousel:** 5 to 7 slides (1080x1350). Style B cover, numbered deep-green slides, a yellow
  "save this" slide. For educational, myth-buster and data posts: the ones people save and share.
- **Cinematic styles** (spec, then v now, story, collage...) stay for price films and big moments.
- 9:16, 1080x1920, 6 to 15 seconds. The first frame grabs attention. Subtle zooms and pans, two
  text messages at most, a payoff, GolfPrice AI subtly on the closing frame. Text inside the safe
  areas. Cut on the beat; sound effects in moderation (EDITOR.md).
- **Colours:** everyday posts use the brand: deep golf green, white, bright yellow, natural greens.
  **Big moments keep their own colours** (GTA's sunset, Doomsday's green and black, Ryder Cup
  Europe v USA): John's rule, the colours are the recognition.
- **Photos** come from the library (`data/social-library.json`): text-free scenes John makes with
  the prompt pack, plus big site photos. At least 900px on the short side, a photo that actually
  shows the joke, never the same photo within 20 posts. The engine draws every word itself;
  never use an image with words baked in.

## Platforms
- **Instagram:** Reels, carousels and striking single images. Conversational captions with a strong
  first line; ask for saves, shares and comments; a few relevant hashtags; never pushy.
- **TikTok:** native-feeling, entertaining, hooks in the first second, searchable words woven into
  natural sentences (never a list of keywords), no long intros.
- **YouTube Shorts:** a story with a payoff, understandable without knowing us, searchable titles,
  series names in titles, natural call to action in the description.

## Every post records
Format, visual style, opening hook, script and on-screen text, captions for each platform, a cover
(thumbnail), and its objective: reach, engagement, trust, community or conversions.

## Honesty (never bend these)
- Never invent a price, discount, saving, stock level or retailer. Only real figures from our data.
- Savings are "the lowest we've tracked" or "£X under its tracked high", from our own price history.
  Never a "was" price, never an RRP comparison, never "exclusive" unless it is.
- No fake scarcity, countdowns or urgency.
- **Never invent a golfer's story, comment, review or experience and present it as real.** Community
  posts are questions and polls; real comments or stories are used only with the person's permission.
  Storytime posts are John's own stories, or clearly comedy.
- Characters in sketches and dramas are obviously fictional. AI-generated people never look like a
  real golfer, celebrity or private person; no real person's photo; winners are named in captions only.
- Never invent a trending sound, meme or cultural reference. Trend posts only ride trends the
  newsroom, the trends scout or the moments planner actually found; otherwise use evergreen formats.
- Product posts start every caption with "#Ad". Never name retailers ("multiple UK retailers").
- Brands may appear in opinions and comparisons; never mock a person, never political, never tragic news.

## Creative rules
Avoid generic marketing language and repeated openings ("Golfers, listen up"). Don't push the
website in every post or force the brand into every joke. Humour golfers genuinely recognise.
Original ideas, never copying another account. One strong idea beats several average ones.
Hashtags are never a substitute for a good idea. Every post needs a clear reason to exist.

## Learning and staying on trend
- The engine scores every post (saves and shares count most, website clicks matter more than views)
  and leans towards the formats, styles and hooks that work, without repeating the content itself.
- **Every fortnight the channel scout reviews the formats and looks** against what's working in
  short-form right now (memes, edit styles, hooks, thumbnails), marks formats fresh, tired or
  retired, proposes new ones with a spec, and writes it to `data/social-formats.json` "review".
  New visual styles and big format changes go on the ideas board for John.
- The weekly review reports the best formats and hooks, and one trend worth jumping on.

## Recurring characters (John, 21 Nov 2026)

Big Dave, Phil (the know-it-all), Steady Steve, Gaz and Kev (the wind-up merchant) are our recurring, obviously fictional cast (full looks, personalities and quirks in data/social-bank.json "characters"). Recurring characters build familiarity: people follow to see what Dave does next.

- Keep each character's look identical in every photo (same clothes, cap and build). Generate a set in one ChatGPT conversation so faces stay consistent.
- Build personalities and running gags across episodes (Dave's scorecard, Phil's props, Steve's 20-year-old irons, Gaz's new driver). Everyone gets a win sometimes; never mean-spirited.
- Never based on, named after or resembling a real person; never presented as real golfers or real stories.
- Kev's reaction shots (stifled laugh in the background, slow clap, fake commentary, wince) are a reusable stock: build them up in the library so any sketch can cut to Kev after a duff, thin or misplaced shot.
- Kev's reaction shots rotate: a sketch asks for a reaction (for example ["kev", "stifled"]) and the engine picks the least recently used matching photo, so the same face never repeats back to back. Optional cutaways are skipped until their photos exist.
- Running gag, Kev and Gaz: Kev knows Gaz is a kit addict ("must need a new driver"). Banter, never bullying: Gaz gives as good as he gets, and sometimes the new kit works. No character is ever mocked for looks, weight, age or anything personal; the jokes are about golf.
- Series and covers: the cast's sketches run as a series, "The Fourball", numbered by episode. Every sketch gets the cast cover (agent_brush.cast_cover): the set-up character's face on the left, the reaction face on the right, a yellow slash between, a two-tier hook in the middle (a short lead line, then one punch word huge in red with a swash, e.g. "Six shots. PAR?!"; red is used on covers only, and never with an invented price or figure), name tags, and "THE FOURBALL · EP n". Everything important sits inside the middle 4:5 and 3:4 profile-grid crops, so the grid looks like a run of episodes. Each sequence's "cover" sets ep, hook, names and which two photos to use.
- WEEKLY EPISODES (John, 21 Nov 2026): The Fourball airs every Wednesday (#TheFourball), in episode order. The series bible is data/fourball.json: rules, arcs, canon (what has happened), character development notes, the episode list and photo requests. The Fourball writers' room (a Claude scheduled task, every Thursday evening) reviews how the last episode landed, develops the characters, keeps two episodes ready ahead plus one spare that uses only existing photos, and asks John for any new photos with ready-made ChatGPT prompts and a need-by date. The channel scout adds trend notes for the series twice a month. A sketch only airs on its day, so the rhythm holds.
- Episodes link back to our tools without interrupting the joke: the joke plays untouched, then a 2.4-second outro (four beats) hands over to the tool that fits the episode: a line in the lead's name ("Got a Gaz in your four-ball?" or "Keep Big Dave honest."), a phone rising with the real tool page on screen, then the tool's name and address. Each episode's cover sets "tool": "fourball" (Fourball Alerts, the default) or "scorecard" (the live scorecard). Episodes can also show a real site screen inside the story: a line with "screen": <image> puts that screen on a phone over the scene (EP3: Phil proves Dave's score with our live scorecard). Screens are real captures of our own tools (a demo round with the cast's names is fine; never a made-up interface). The phone screenshots live in assets/social/outro/; refresh them when those pages change. Every aired episode gets its own page, golfpriceai.com/fourball/episodes/<n>/ (built by scripts/fourball_episodes.py in the Fix pack, a day before it airs), with the video, a one-tap "Send to your four-ball" WhatsApp button, and a hand-over to the tool that matches the joke (scoring jokes to the live scorecard, kit jokes to Fourball Alerts). The Fourball Alerts page shows the latest episodes. Captions point there, and the Content pack carries a WhatsApp line for John's group chats.


### Features and deal tools in the story (John, 21 Nov 2026)
Our tools live in the characters' world. About every other Fourball episode builds one real tool into the joke (the prop, the proof, the twist or the punchline), the outro hands over to that same tool, and the episode page's tool box follows it. The joke comes first; one tool per episode; rotate through the whole site. The list of tools, with story angles for each, is data/fourball.json "features"; the writers' room adds angles and logs how each tie-in did in "featureLog". Tools are only ever shown as they really are: real captures of our own pages (demo data with the cast's names is fine), never a made-up screen or a feature we don't have.

## John's social review, 23 Nov 2026 (standing rules for every agent that plans, writes or makes posts)
The content engine enforces most of these in code (`tidy_captions`, `suggest_times`, `slot_test`,
`agent_audio.py`, the carousel and cover builders); everyone else (the writers' room, the moments
planner, the channel scout, the joke hopper, the Editor) writes to them too.

**Captions**
- One message on every platform. TikTok carries the same full wording as Instagram, never a short line
  plus a keyword list. Hashtags: each once, at the end, up to 8 on Instagram and 5 on TikTok. TikTok
  says "link in bio", not a web address.
- One claim everywhere: if Instagram says "lowest price in 81 days", every platform says exactly that
  (never "lowest we've ever tracked" on one of them).
- Plural products take plural verbs ("the irons are", "the balls are"). Read captions aloud.
- YouTube titles: the series name once ("The Fourball, EP 1: ..."), no hashtags cut off mid-word.
  Pinterest titles: no stray colons.
- No product twice within a fortnight. Event tie-ins stop when the event ends (no Black Friday wording
  after Cyber Monday, no Christmas after the 25th).

**Covers and videos**
- The cover matches its video's colours (the video's palette), unless a big moment has its own look.
- Guessing games never show the answer on the cover. The guess sits above the real price, so the
  reveal is the good news: "UNDER!" in green, with how much cheaper it is.
- Every video has sound: an original backing track (made in `scripts/agent_audio.py`, nothing borrowed)
  with cuts on the beat. The Fourball keeps its own theme tune every week, so the series is recognisable;
  every other post rotates through six grooves (bossa, funk, arcade, lo-fi, oompah, clubhouse) in five
  keys, never the same groove two days running. Golf sound effects go only on the action (club strikes,
  sand, putts, the cup) and the punchline (a flourish, a rimshot, the music dropping out for a deadpan look).

**Carousels**
- Every slide can be downloaded from the pack page.
- Give a carousel a colour journey when the subject has one (winter golf warms from icy blue to
  fireside orange, with a COLD to TOASTY thermometer).
- When a tip names kit, show a real product on that slide: photo, name and today's lowest price
  (in stock, new, men's or unisex, widely stocked, mid-priced, a different brand on each slide). The
  caption then starts with #Ad.
- Cover and thumbnail (John, 29 Nov 2026: "the best example of a cover photo and thumbnail. Use this
  style"; reference: .github/reference/carousel-cover-best.jpg): a full-bleed people photo with faces
  clear in the top half; the headline in the lower third on a dark fade, white first line then yellow,
  2 or 3 short lines with a proper margin both sides and no colon hanging at the edge; the green brush
  banner underneath. The same image is the carousel's cover and its thumbnail. `agent_brush.carousel`
  builds it and flags a headline that climbs into the faces.

**When and where posts go out**
- Every post carries suggested release times (UK) for each platform, shown on the pack page and in the
  11:43 daily message.
- Times by kind of post (John, 24 Dec 2026, after a four-week test with no clear winner): questions and guessing
  games at 12:30; episodes (The Fourball, His & Hers, The Price Is Wrong) at 19:30. Everything else alternates between
  the two, and the engine keeps comparing them (`data/agents/content-learning.json` "slotTest", `SLOT_BY_FORMAT`).
- Instagram and Bluesky post themselves once ticked; John posts TikTok, YouTube Shorts, X and Pinterest
  by hand from the 11:43 message.

## Story hashtags (John, 25 Nov 2026)
Posts about news, events and moments carry the story's own hashtag on every platform, first in the list (#Doomsday on the Doomsday trailer post, #BlackFriday on Black Friday posts), so people following the story find us. The newsroom gives each post a "tags" list; the engine adds them to Instagram, TikTok, YouTube, X and Bluesky.

**Name the event in words too (John, 28 Dec 2026).** Any post off the news opens its caption with one true, plain
sentence that uses the event's full name, the way people search for it ("A nine-darter at the World Darts Championship
on Sunday night"), on every platform. The YouTube title carries it too when it fits. The newsroom gives "event" and "news"
with each post and the engine puts them in, so it can't be forgotten. It's news, never a partnership; on #Ad posts it's its own
sentence, before the selling one.

**Trend tie-ins too (John, 4 Dec 2026).** A post riding a trend carries the trend's own hashtags first,
even when the video and cover deliberately avoid the name: the year-in-review film takes #SpotifyWrapped
#Spotify, the irons wordplay post takes #IronMan. Hashtags, cover and caption all point at the same trend:
- the **hashtags** name it (the trend's official or most-used tag first, then up to one more);
- the **cover** makes it recognisable from colours and mood;
- the **caption's first line** nods to it in our own words ("Everyone's sharing their year in music.
  Here's your year in golf."), never claiming a link with the brand, film or person.
What stays the same: no other brand's logo, lettering, characters, artwork or music in the video or cover,
and nothing implying a partnership or endorsement. On #Ad posts the trend is named in the hashtags only,
never in the selling sentence.

## Kit variety (John, 20 Dec 2026)
"Let's add more variety going forwards." A kind of kit (drivers, putters, irons, balls, trolleys, watches...) features
in at most two posts within three days either side of any day. The Sunday planner enforces it when it picks each
day's post (`kit_of` / `kit_crowded` in scripts/agent_content.py) and only repeats a kind when nothing else is left.
Roundups of three or more kinds (scorecards, the noticeboard) don't count against any one kind. Claude keeps to the
same rule when writing tie-ins, His & Hers episodes and premium carousels by hand.
