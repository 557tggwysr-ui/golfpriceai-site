# Wild Nine: source

The game at `play/wild-nine/index.html` is **built** from these files. Edit here, never the built page.

| File | What it is |
|---|---|
| `engine.js` | Course generator (daily seed), shot physics, wind, terrain, caddie cards (`CARDS`), scoring. Exposes `window.WildNine`. |
| `ui.js` | Everything on screen: title, holes, Pro Shop (`ITEMS`, monthly `DROPS`), Birdies wallet, seasons, challenges, leagues, share card (`roundCardSvg`), tutorial. Test hook: `window.__wn`. |
| `template.html` | The page shell and CSS; `build.py` inlines everything into it. |
| `quips.js` | Caddie and commentary lines. |
| `kit.json`, `shopprices.json` | Pro Shop items linked to real site products and their live prices (`kit.mjs` refreshes them). |
| `promo.json` | `WN_PROMO`: deal of the day and the monthly season names (`majors`, shared with the Bag Draft). |

## Build and ship
```
python3 build.py                 # writes index.html (and index-test.html with test mode on)
cp index.html ../../play/wild-nine/index.html
```
Then open a pull request (John merges).

## Test (headless Chrome + puppeteer-core: `npm install`)
- `node play.mjs solo|match|scramble` plays a full round and prints the log and any page errors.
- `node test-cards.mjs` taps every caddie card for real and checks its effect.
- `node test-birdies.mjs` plays an official round and 4 practice rounds and checks the Birdies wallet.
- `node bot.mjs` / `node cardsim.mjs '{"drafts":[2,5],"hand":2}'` simulate hundreds of rounds to check difficulty (target average +2 to +4 for a human; the bot averages about level par with no cards).

## Close putts (28 Nov 2026)
Under 11 feet on the green the camera zooms in on the ball and the cup, and a full drag reaches about three times the distance to the hole (the bar shows feet of roll). The physics don't change: the same break, lip-outs and capture speed. Ball and flag sizes are capped in close-ups. The cup is 15% smaller than before (0.53, from 28 Nov 2026), for every putt.

## Featured holes (from Saturday 5 Dec 2026)
Every Saturday, hole 5 is a featured hole, rotating **Wild West** ("Dead Man's Gulch", par 4), **Pirate Cove** ("Skull Island", par 4), **Volcano** ("Mount Bogey", par 5), **Theme Park** ("The Big Dipper", par 4), **Water Park** ("The Big Splash", par 4), **Mountain** ("The Summit", par 5) and **Arcade** ("Level Up", par 4). New themes join the end of the rotation (`WILD_THEMES`), so the first Saturdays keep their themes. It's built from its own random stream (`makeWild` in `engine.js`), so the other eight holes and every earlier day are unchanged (checked against 400 days).
- **Real time** (round 2, 28 Nov): the hole has its own clock (`wildT` in `ui.js`). The train runs out and back all hole (26 yd/s, 3 s at each station); the UI checks it at the moment the ball lands on screen (`E.trainHit`, then `E.trainRide`), so what you see is what you get. The tide and the volcano's tilt of the green still change between shots (`h.wstate.stroke`).
- Wild West: ride the train to the station it's heading for; the saloon's swing doors are a shortcut, its walls stop the ball; TNT blows the ball the way the arrow shows. Scenery: horses galloping, tumbleweeds rolling, mesas, wagons, a water tower, fences, skulls, a mine cart. Sound: chuffing and a whistle.
- Pirate Cove: islands in the sea; two pirate ships trade cannon fire across the fairway and are **solid** (hit one and you're in the sea); low tide (even stroke counts) opens a sandbar; **X marks the hole**: par or better pays 3 Birdies in official rounds. Scenery: a sunken wreck, rocks with mermaids, waves, booms. The beach plays as rough; the green is always within about 140 yards of the fairway island.
- Volcano: **everything more than 46 yards off the fairway is lava** (plays as water), plus a lava river; it erupts every 13 seconds (screen shake, rocks raining across the map, rumble sound, phone vibration where supported); the green's slope turns after every shot; the obsidian strip halves friction; the geyser launches the ball 75 yards on.
- Theme Park (29 Nov): a **roller coaster** loops over the second shot and runs in real time (12 s a lap): land on the cars and ride round to the platform by the green (`E.coasterHit`, `E.coasterRide`, checked when the ball lands on screen, like the train). **Bumper cars** beside the driving zone bump you on (or sideways: the arrow shows which). The **big wheel** is solid; the **hook-a-duck pond** by the green is water; the **golden ticket** star on the approach pays 2 Birdies once in official rounds. Scenery: carousels and teacups turning, striped tents, stalls, strings of lights, balloons rising across the sky. Sound: a fairground organ tune, the coaster rattling round, a whoop on the drop, bumper-car bonks.
- Water Park (29 Nov): land on the **water slide**'s top deck and shoot down the twisting tube towards the green. The **lazy river** across the second shot floats the ball downstream to the exit steps, landing or rolling in, with **no penalty**. The **wave pool** by the green swells on odd strokes and drains on even ones (`E.wavesIn`). The **giant inflatable duck** on the approach is solid. Scenery: palms, pool decks, loungers, parasols, rubber rings drifting down the river, splash pads, extra pools, lifeguard posts. Sound: waves, splashes, the slide's whoosh, the lifeguard's whistle.
- Water Park extras (29 Nov, round 2): **water cannons** either side of the driving zone fire across it in turn on a 6-second cycle (near side 1.6 s, then the far side): a ball that comes down in the jet is blasted across (`E.timedLanding`, checked when the ball lands on screen). **Floor jets** fire a ball that lands on them somewhere random (22 to 44 yards, any direction; it can end up in the water). **The Big Flume** runs round the edge of the screen (it and the monorail hug the tee view, so they're always in sight) with riders on rings, plus a **surf simulator** and a **lifeguard tower** by the wave pool.
- Theme Park extras (29 Nov, round 2): a **monorail** runs round the outside of the park, and a **sky ride** carries gondolas from the tee end to the green end (scenery).
- Mountain (29 Nov): **the wind swings round and gets up after every shot** (`windVec`). **Mountain lions** prowl loops beside the driving zone and the approach in real time: land within 8 yards of one and it swats the ball away. The **frozen lake** on the second shot is playable but runs like glass (friction x0.3), and the **crevasse** short of the green plays as water. Scenery: snow-capped peaks with avalanches, snowy pines, a chalet with a smoking chimney, a ski lift, boulders, flags, a snowman, sledges, cairns, eagles circling, snow blowing on the wind. Sound: howling wind, eagle cries, growls, avalanche rumbles.
- Arcade (29 Nov, round 3 in a Tron look: black floor, cyan grid and light trails, a dark glass fairway with glowing edges, an orange-ringed green): **the Grabber**, a gantry claw, works its way round the course in real time (24 s a lap, pausing over each spot, its target marked in red on the ground): land under it and it carries the ball back to the tee. Our own pixel gamers play the machines and wander between them, and there are driving simulators with the road racing past. **pinball bumpers** are solid and fire the ball away. **The Gobbler** (an original pixel monster) roams back and forth across the second shot in real time: land on it and it spits you out at one of three spots (one great, one fine, one awkward). The **claw machine** beside the green drops a ball that lands in it onto the green. The **bonus coin** pays 2 Birdies once in official rounds. Scenery: a neon grid floor, a fairway that glows through the colours, arcade cabinets, flickering neon signs, a high-score board, tokens, joysticks, prizes and pixel critters marching across the top. Sound: a chiptune loop, blips, chomps. No real game characters or brands.
- Labels (29 Nov): a featured hole's explanation labels show on the tee before the first shot, then fade out so the course is clean; tapping the hole's name chip (marked ⓘ) brings them back for 5 seconds. Live status labels always show: the train's direction, the tide, the eruption, the wave pool, a water cannon firing.
- Try one any day as a one-hole practice round: `play/wild-nine/?try=west`, `?try=pirate`, `?try=volcano`, `?try=park`, `?try=splash`, `?try=mountain`, `?try=arcade`. `window.wnTryWild(theme)` starts one from a page.
- Bot check (300 layouts each, `node wildbot.mjs`): West -0.24, Pirate -0.07, Volcano -0.11, Theme Park -0.18, Water Park -0.37, Mountain +0.23 (a par 5 in the wind), Arcade -0.20 per hole, like an ordinary hole. Every ordinary hole and every earlier featured theme over 400 days is unchanged.

## Rules that must never break
- Everyone playing a day gets the same course (the daily seed). Never change past days' courses.
- No paid items, no loot boxes, no countdowns, no guilt-trip notifications. Cosmetics only.
- Never change how scores are checked for fair play. `js/site.js` counts plays; add no tracking of your own.
- Caddie cards (since 24 Nov 2026): a start card, one locker card, and the caddie offers one after holes 3 and 6 only; hand of 2. Laser Line lands exactly where its line shows (since 28 Nov 2026 the line shows the flight to where it lands, not the roll; a laser shot onto the cup hits the flag and stops beside the hole instead of dropping; and it can't be used for putts). Big Stick and Tailwind can't be played on the green.
