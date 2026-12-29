/* Golf Vs UFOs: rewards (25 Dec 2026). The rules, so they stay fair:
   everything is earned by playing and you can always see what's next and what it takes; no random prizes, nothing for
   sale, and missing a day never costs you anything. Kept in this browser with the rest of the save.
   Pure logic, no page: node scripts can load it to test it. */
(function (root) {
  'use strict';
  function rng(seed) { return function () { seed |= 0; seed = seed + 0x6D2B79F5 | 0; var t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

  // ---------------------------------------------------------------- the defender ladder: 40 levels, each with its prize on show
  function need(l) { return l <= 1 ? 0 : Math.round(420 * Math.pow(l - 1, 1.88) / 10) * 10; }
  var TOP = 40;
  function level(xp) { var l = 1; while (l < TOP && xp >= need(l + 1)) l++; return l; }
  var LADDER = { // level: [kind, id, name] or scrap
    2: ['scrap', 20], 3: ['hat', 'tam', 'Tam o\'shanter'], 4: ['trail', 'bubbles', 'Bubble trail'], 5: ['pattern', 'stripes', 'Striped polo'], 6: ['boom', 'confetti', 'Confetti bangs'], 7: ['scrap', 40],
    8: ['hat', 'straw', 'Straw hat'], 9: ['pattern', 'argyle', 'Argyle polo'], 10: ['trail', 'ice', 'Ice trail'], 11: ['scrap', 60], 12: ['hat', 'propeller', 'Propeller cap'], 13: ['boom', 'balls', 'Golf ball bangs'],
    14: ['pattern', 'tartan', 'Tartan polo'], 15: ['trail', 'fire', 'Fire trail'], 16: ['scrap', 80], 17: ['hat', 'viking', 'Viking helmet'], 18: ['boom', 'fireworks', 'Firework bangs'], 19: ['pattern', 'camo', 'Camo polo'],
    20: ['trail', 'rainbow', 'Rainbow trail'], 21: ['scrap', 100], 22: ['hat', 'antenna', 'Alien boppers'], 23: ['pattern', 'stars', 'Starry polo'], 24: ['boom', 'hearts', 'Heart bangs'], 25: ['trail', 'lightning', 'Lightning trail'],
    26: ['scrap', 120], 27: ['hat', 'wizard', 'Wizard hat'], 28: ['pattern', 'flames', 'Flame polo'], 29: ['scrap', 140], 30: ['hat', 'space', 'Space helmet'], 31: ['boom', 'galaxy', 'Galaxy bangs'], 32: ['scrap', 160],
    33: ['pattern', 'leopard', 'Leopard polo'], 34: ['trail', 'stardust', 'Stardust trail'], 35: ['scrap', 200], 36: ['pattern', 'neon', 'Neon grid polo'], 37: ['scrap', 220], 38: ['trail', 'galaxy', 'Galaxy trail'], 39: ['scrap', 250], 40: ['hat', 'halo', 'Halo']
  };
  var GUESTS = [ // one opens for every full week card, in this order, so nobody misses one by missing a week
    ['hat', 'party', 'Party hat'], ['trail', 'hearts', 'Heart trail'], ['pattern', 'hearts', 'Lovely polo'], ['boom', 'feathers', 'Feather bangs'], ['hat', 'bunny', 'Bunny ears'], ['trail', 'petals', 'Petal trail'],
    ['hat', 'cowboy', 'Cowboy hat'], ['pattern', 'fruit', 'Fruity polo'], ['boom', 'bubbles', 'Bubble bangs'], ['hat', 'pumpkin', 'Pumpkin head'], ['pattern', 'snow', 'Snowflake polo'], ['hat', 'crown', 'Crown']
  ];
  function guestsOpen(save) { return Math.min(GUESTS.length, (save.week && save.week.full) || 0); }
  function owned(save, kind) { // everything of this kind, with how to get it
    var l = level(save.xp || 0), g = guestsOpen(save), out = [];
    for (var k in LADDER) if (LADDER[k][0] === kind) out.push({ id: LADDER[k][1], name: LADDER[k][2], ok: l >= +k, how: 'Level ' + k });
    GUESTS.forEach(function (x, i) { if (x[0] === kind) out.push({ id: x[1], name: x[2], ok: i < g, how: 'Week card ' + (i + 1) }); });
    return out;
  }
  function has(save, kind, id) { return owned(save, kind).some(function (o) { return o.id === id && o.ok; }); }
  function nextPrize(save) { var l = level(save.xp || 0); if (l >= TOP) return null; var p = LADDER[l + 1], a = need(l), b = need(l + 1); return { level: l + 1, kind: p[0], id: p[1], name: p[0] === 'scrap' ? p[1] + ' scrap' : p[2], left: b - (save.xp || 0), pct: Math.max(0, Math.min(1, ((save.xp || 0) - a) / (b - a))) }; }

  // ---------------------------------------------------------------- medals: bronze, silver, gold
  var MEDALS = [
    ['downs', 'Exterminator', 'UFOs downed', [50, 500, 3000]], ['eagles', 'Two For One', 'eagles', [5, 50, 300]], ['albatross', 'Three With One Ball', 'albatrosses', [1, 10, 60]],
    ['flags', 'Flag Marshal', 'flags saved', [10, 100, 500]], ['buggies', 'Buggy Rescue', 'buggies saved', [3, 25, 120]], ['clutch', 'Nerves Of Steel', 'last-second saves', [1, 15, 75]],
    ['chase', 'Give That Back', 'flags won back in a chase', [1, 10, 50]], ['bosses', 'Boss Buster', 'bosses beaten', [1, 15, 75]], ['m:run', 'On A Heater', 'hits in a row', [5, 10, 20]],
    ['m:holes', 'Night Shift', 'extra holes in one round', [1, 4, 9]], ['banked', 'Safe Hands', 'scrap banked from the pot', [50, 400, 2500]], ['clean', 'Clean Sheet', 'wins with all three flags', [1, 15, 75]],
    ['thread', 'By A Thread', 'wins with one flag left', [1, 10, 40]], ['deadeye', 'Dead Eye', 'rounds at 80% accuracy', [1, 10, 50]], ['elite', 'Crown Collector', 'crowned craft downed', [3, 30, 150]],
    ['k:mother', 'Big Game', 'motherships downed', [3, 30, 150]], ['k:skimmer', 'Speed Camera', 'skimmers downed', [5, 50, 250]], ['k:cloak', 'I Can See You', 'cloaked craft downed', [5, 50, 250]],
    ['k:splitter', 'Pod Popper', 'pod ships burst', [5, 50, 250]], ['k:freezer', 'Ice Breaker', 'ice ships downed', [5, 50, 250]], ['k:rock', 'Fire Marshal', 'lava bombs smashed', [5, 40, 200]],
    ['mirage', 'Fooled Again', 'mirages hit', [5, 30, 100]], ['gulls', 'Bird Feeder', 'balls fed to seagulls', [3, 20, 60]], ['ability', 'Press The Button', 'special moves', [10, 100, 500]],
    ['n:perks', 'Full Caddie', 'different caddie picks tried', [5, 12, 18]], ['notes', 'Good Student', 'caddie notes done', [3, 30, 150]], ['days', 'Regular', 'days played', [3, 20, 100]],
    ['stars', 'Star Collector', 'course stars', [9, 18, 27]], ['m:score', 'High Roller', 'points in one round', [2500, 6000, 15000]], ['n:trophies', 'Trophy Hunter', 'boss trophies', [3, 6, 9]], ['m:long', 'The Long Walk', 'holes of The Long Round survived', [5, 10, 18]], ['n:combos', 'Mad Scientist', 'combos found', [2, 6, 10]]
  ].map(function (m) { return { key: m[0], name: m[1], what: m[2], tiers: m[3] }; });
  var PAY = [15, 40, 120], TIER = ['Bronze', 'Silver', 'Gold'];
  function count(o) { var n = 0; for (var k in o || {}) if (o[k]) n++; return n; }
  function stat(save, key) {
    var s = save.st || {}, p = key.split(':');
    if (key === 'stars') { var t = 0; for (var k in save.stars || {}) t += save.stars[k]; return t; }
    if (key === 'n:perks') return count(save.perks); if (key === 'n:combos') return count(save.combos); if (key === 'n:trophies') return count(save.trophies);
    if (p[0] === 'k') return (s.k || {})[p[1]] || 0; if (p[0] === 'm') return (s.m || {})[p[1]] || 0;
    return s[key] || 0;
  }
  function tier(save, m) { var v = stat(save, m.key), t = 0; m.tiers.forEach(function (x) { if (v >= x) t++; }); return t; }

  // ---------------------------------------------------------------- the caddie's three notes for today, the same for everyone
  var NOTES = [
    [['rounds', 2, 'Play 2 rounds'], ['downs', 25, 'Down 25 UFOs'], ['flags', 3, 'Save 3 flags'], ['ability', 2, 'Use 2 special moves'], ['perks', 3, 'Take 3 caddie picks']],
    [['eagles', 3, 'Score 3 eagles'], ['m:run', 5, 'Hit 5 in a row'], ['bosses', 1, 'Beat a boss'], ['m:score', 1500, 'Score 1,500 in one round'], ['buggies', 2, 'Save 2 buggies'], ['elite', 2, 'Down 2 crowned craft'], ['downs', 60, 'Down 60 UFOs']],
    [['clutch', 1, 'Make a last-second save'], ['m:holes', 1, 'Play on and survive an extra hole'], ['albatross', 1, 'Three UFOs with one ball'], ['clean', 1, 'Win with all three flags'], ['m:run', 8, 'Hit 8 in a row'], ['m:score', 2600, 'Score 2,600 in one round'], ['chase', 1, 'Win a flag back in a chase']]
  ], NPAY = [[10, 120], [18, 200], [30, 320]];
  function notesFor(day) { return NOTES.map(function (pool, i) { var r = rng(day * 7919 + i * 977 + 3); r(); var n = pool[Math.floor(r() * pool.length)]; return { key: n[0], n: n[1], text: n[2], scrap: NPAY[i][0], xp: NPAY[i][1] }; }); }
  function monday(day) { return day - ((day + 3) % 7); } // day: whole days since 1 Jan 1970, a Thursday
  var STAMPS = 4; // days a week for a full card: miss three and you still fill it

  function today(save, day) {
    if (!save.day || save.day.d !== day) save.day = { d: day, c: {}, done: [0, 0, 0], first: 0 };
    var w = monday(day); if (!save.week || save.week.w !== w) save.week = { w: w, days: {}, full: (save.week && save.week.full) || 0, paid: 0 };
    return save.day;
  }
  function noteHave(save, n) { var c = save.day.c, p = n.key.split(':'); return Math.min(n.n, p[0] === 'm' ? (c['m' + p[1]] || 0) : (c[n.key] || 0)); }

  // ---------------------------------------------------------------- after a round: r holds what happened
  function apply(save, r, day) {
    var s = save.st = save.st || {}, news = { medals: [], levels: [], notes: [], first: 0, xp: 0, scrap: 0, stamp: 0, card: null }, d, k, lv0 = level(save.xp || 0);
    s.k = s.k || {}; s.m = s.m || {}; save.medals = save.medals || {}; save.perks = save.perks || {}; save.trophies = save.trophies || {};
    d = today(save, day); var newDay = save.lastDay !== day;
    if (newDay) { s.days = (s.days || 0) + 1; save.lastDay = day; }
    ['downs', 'eagles', 'albatross', 'flags', 'buggies', 'clutch', 'chase', 'bosses', 'banked', 'elite', 'mirage', 'gulls', 'ability'].forEach(function (x) { if (r[x]) { s[x] = (s[x] || 0) + r[x]; d.c[x] = (d.c[x] || 0) + r[x]; } });
    s.rounds = (s.rounds || 0) + 1; d.c.rounds = (d.c.rounds || 0) + 1;
    for (k in r.kills || {}) s.k[k] = (s.k[k] || 0) + r.kills[k];
    [['run', r.run], ['holes', r.holes], ['score', r.score], ['long', r.long]].forEach(function (x) { s.m[x[0]] = Math.max(s.m[x[0]] || 0, x[1] || 0); d.c['m' + x[0]] = Math.max(d.c['m' + x[0]] || 0, x[1] || 0); });
    if (r.won && r.left === 3) { s.clean = (s.clean || 0) + 1; d.c.clean = (d.c.clean || 0) + 1; }
    if (r.won && r.left === 1) s.thread = (s.thread || 0) + 1;
    if (r.shots >= 12 && r.acc >= .8) s.deadeye = (s.deadeye || 0) + 1;
    (r.perks || []).forEach(function (p) { save.perks[p] = 1; }); d.c.perks = (d.c.perks || 0) + (r.perks || []).length;
    (r.trophies || []).forEach(function (t) { if (!save.trophies[t]) { save.trophies[t] = 1; news.trophy = t; } });
    // the first round of the day counts double towards your level: a welcome back, never a penalty
    var base = r.cap ? Math.min(r.cap, r.score) : r.score, x = base; if (!d.first) { d.first = 1; news.first = base; x += base; } // The Long Round pays up to 1,000 a hole, so no one round skips the ladder
    news.xp += x;
    notesFor(day).forEach(function (n, i) { if (!d.done[i] && noteHave(save, n) >= n.n) { d.done[i] = 1; s.notes = (s.notes || 0) + 1; news.notes.push(n); news.xp += n.xp; news.scrap += n.scrap; } });
    if (d.done[0] + d.done[1] + d.done[2] >= 2 && !save.week.days[day]) {
      save.week.days[day] = 1; news.stamp = count(save.week.days);
      if (news.stamp >= STAMPS && !save.week.paid) { save.week.paid = 1; save.week.full++; if (save.week.full <= GUESTS.length) news.card = GUESTS[save.week.full - 1]; else { news.card = ['scrap', 200, '200 scrap']; news.scrap += 200; } }
    }
    save.xp = (save.xp || 0) + news.xp;
    MEDALS.forEach(function (m) { var t = tier(save, m), had = save.medals[m.key] || 0; while (had < t) { news.medals.push({ m: m, t: had }); news.scrap += PAY[had]; had++; } save.medals[m.key] = Math.max(had, save.medals[m.key] || 0); });
    for (var l = lv0 + 1; l <= level(save.xp); l++) { var p = LADDER[l]; news.levels.push({ level: l, kind: p[0], id: p[1], name: p[0] === 'scrap' ? p[1] + ' scrap' : p[2] }); if (p[0] === 'scrap') news.scrap += p[1]; }
    save.scrap = (save.scrap || 0) + news.scrap;
    return news;
  }
  function nearest(save) { // the medal you're closest to finishing, for the end card
    var best = null; MEDALS.forEach(function (m) { var t = tier(save, m); if (t > 2) return; var v = stat(save, m.key), a = t ? m.tiers[t - 1] : 0, k = (v - (m.key.charAt(0) === 'm' ? 0 : a)) / (m.tiers[t] - (m.key.charAt(0) === 'm' ? 0 : a)); if (v > 0 && (!best || k > best.k)) best = { m: m, k: k, left: m.tiers[t] - v, t: t, v: v, of: m.tiers[t] }; });
    return best;
  }

  // ---------------------------------------------------------------- the caddie's picks: choose one of three between waves
  // w: how often it's offered. max: how many times it can be taken in a round.
  var PERKS = [
    { id: 'bucket', name: 'Bigger bucket', d: 'Two more balls in the bucket', w: 10, max: 3, tone: '#9dff6b' }, { id: 'quick', name: 'Quick hands', d: 'The bucket refills a third faster', w: 10, max: 3, tone: '#9dff6b' },
    { id: 'fat', name: 'Fat ball', d: 'A bigger ball that\'s harder to miss with', w: 9, max: 3, tone: '#ffffff' }, { id: 'fizz', name: 'Chain spark', d: 'Hits zap the nearest UFO too', w: 7, max: 2, tone: '#7ec8ff' },
    { id: 'bang', name: 'Big bangs', d: 'Downed UFOs blow up their neighbours', w: 7, max: 2, tone: '#ff8a3d' }, { id: 'wall', name: 'Cushion shots', d: 'One soft bounce off the sides, then it\'s gone', w: 5, max: 1, tone: '#ffd36e' },
    { id: 'twin', name: 'Triple tee', d: 'Every fourth swing sends three balls', w: 6, max: 2, tone: '#9dff6b' }, { id: 'bend', name: 'Magnet ball', d: 'Balls curl towards nearby UFOs', w: 6, max: 2, tone: '#ff9fd0' },
    { id: 'punch', name: 'Drill ball', d: 'Every ball goes through one more UFO', w: 6, max: 2, tone: '#d6b3ff' }, { id: 'zen', name: 'Deep breath', d: 'Time slows while you aim', w: 6, max: 1, tone: '#7ec8ff' },
    { id: 'pins', name: 'Stiff flagsticks', d: 'Raiders take a third longer to lift', w: 8, max: 2, tone: '#ff8a7a' }, { id: 'green', name: 'Greenkeeper', d: 'Puts a lost flag back, or +150 points', w: 6, max: 9, tone: '#7ee2c0' },
    { id: 'kev', name: 'Kev joins in', d: 'He hits a ball every few seconds. Sometimes well.', w: 6, max: 2, tone: '#ffd36e' }, { id: 'power', name: 'Power meter', d: 'Special moves charge in three hits, and yours is ready now', w: 7, max: 1, tone: '#ff4d8d' },
    { id: 'calm', name: 'Dead calm', d: 'No wind for the rest of the round', w: 6, max: 1, tone: '#bfe6ff' }, { id: 'gold', name: 'Scrap dealer', d: 'Half as much scrap again', w: 6, max: 2, tone: '#f2c230' },
    { id: 'crit', name: 'Sweet spot', d: 'Dead-centre hits do double damage', w: 7, max: 1, tone: '#ffffff' }, { id: 'boss', name: 'Boss homework', d: 'Double damage to bosses and motherships', w: 6, max: 1, tone: '#ff6b6b' }
  ];
  // two picks that turn into a third thing when you hold both
  var COMBOS = [
    { id: 'thunder', a: 'fizz', b: 'bang', name: 'Thunderclap', d: 'Sparks jump to three more UFOs' }, { id: 'wreck', a: 'fat', b: 'punch', name: 'Wrecking ball', d: 'Every hit does double damage' },
    { id: 'shower', a: 'bucket', b: 'bang', name: 'Meteor shower', d: 'Every ten UFOs down, it rains golf balls' }, { id: 'snooker', a: 'wall', b: 'bend', name: 'Snooker night', d: 'Anything hit off a cushion pays double' },
    { id: 'range', a: 'twin', b: 'quick', name: 'Driving range', d: 'Every triple puts two balls back in the bucket' }, { id: 'pro', a: 'zen', b: 'crit', name: 'Tour pro', d: 'Dead-centre hits give you the ball back' },
    { id: 'mates', a: 'kev', b: 'power', name: 'Mates\' rates', d: 'Every special move brings {mate} running in with three balls' }, { id: 'fort', a: 'pins', b: 'green', name: 'Electric fence', d: 'Saving a flag zaps the three nearest UFOs' },
    { id: 'bounty', a: 'gold', b: 'boss', name: 'Bounty hunters', d: 'Bosses and motherships drop supplies and treble scrap' }, { id: 'moon', a: 'calm', b: 'fat', name: 'Moon ball', d: 'Your ball hangs in the air for ever' }
  ];
  function offer(r, have, ctx) { // three different picks, from the round's own dice, so the daily offers everyone the same
    var pool = PERKS.filter(function (p) { return (have[p.id] || 0) < p.max && !(p.id === 'calm' && ctx.still) && !(p.id === 'pins' && ctx.easy) && !(p.id === 'zen' && ctx.live); }).map(function (p) { return !ctx.long || have[p.id] || !COMBOS.some(function (c) { return (c.a === p.id && have[c.b]) || (c.b === p.id && have[c.a]); }) ? p : Object.assign({}, p, { w: p.w * 1.7 }); }), out = [];
    while (out.length < 3 && pool.length) { var t = pool.reduce(function (a, p) { return a + p.w; }, 0), v = r() * t, i = 0; while (i < pool.length - 1 && (v -= pool[i].w) > 0) i++; out.push(pool.splice(i, 1)[0]); }
    return out;
  }
  // ---------------------------------------------------------------- one twist a day for the daily invasion
  var TWISTS = [
    { id: 'crown', name: 'Crown jewels', d: 'Crowned craft everywhere. Double points each.' }, { id: 'lowg', name: 'Moon boots', d: 'Low gravity: the ball hangs for ever.' }, { id: 'bucket', name: 'Happy hour', d: 'Three extra balls in the bucket.' },
    { id: 'raid', name: 'Raid night', d: 'More raiders than usual. Guard those flags.' }, { id: 'swift', name: 'Rush hour', d: 'Everything flies a quarter faster, for half as many points again.' }, { id: 'kev', name: 'Kev\'s day out', d: 'Kev plays alongside you all round.' },
    { id: 'gust', name: 'Blowing a hoolie', d: 'The wind turns every few seconds.' }, { id: 'mirage', name: 'One too many', d: 'You\'re seeing double. Some aren\'t really there.' }
  ];
  function twist(n) { return TWISTS[(n * 5 + 2) % TWISTS.length]; }

  var API = { need: need, level: level, TOP: TOP, LADDER: LADDER, GUESTS: GUESTS, owned: owned, has: has, nextPrize: nextPrize, MEDALS: MEDALS, PAY: PAY, TIER: TIER, stat: stat, tier: tier, notesFor: notesFor, noteHave: noteHave, today: today, STAMPS: STAMPS, apply: apply, nearest: nearest, PERKS: PERKS, COMBOS: COMBOS, offer: offer, TWISTS: TWISTS, twist: twist, count: count };
  root.GVURewards = API; if (typeof module !== 'undefined' && module.exports) module.exports = API;
})(typeof window !== 'undefined' ? window : globalThis);
