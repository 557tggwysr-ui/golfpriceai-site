// Wild Nine engine v2: course generation, clubs, balls, tech and shot physics (no DOM).
(function (G) {
  'use strict';
  const W = 400, H = 640;
  // the out-of-bounds line sits XM yards beyond each side of the design area, so a phone screen is all course
  const XM = 44;

  function mulberry32(a) {
    return function () {
      a |= 0; a = a + 0x6D2B79F5 | 0;
      let t = Math.imul(a ^ a >>> 15, 1 | a);
      t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
      return ((t ^ t >>> 14) >>> 0) / 4294967296;
    };
  }
  const rr = (r, a, b) => a + (b - a) * r();
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
  function shuffle(r, arr) {
    const a = arr.slice();
    for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
    return a;
  }
  function segDist(p, a, b) {
    const dx = b.x - a.x, dy = b.y - a.y;
    const l2 = dx * dx + dy * dy || 1;
    const t = clamp(((p.x - a.x) * dx + (p.y - a.y) * dy) / l2, 0, 1);
    return Math.hypot(p.x - (a.x + t * dx), p.y - (a.y + t * dy));
  }
  const inEllipse = (p, e) => {
    const c = Math.cos(-e.rot || 0), s = Math.sin(-e.rot || 0);
    const dx = p.x - e.x, dy = p.y - e.y;
    const x = dx * c - dy * s, y = dx * s + dy * c;
    return (x * x) / (e.rx * e.rx) + (y * y) / (e.ry * e.ry) <= 1;
  };

  // Every club of a type plays the same: the game never favours a brand.
  // lie: distance multiplier from tee/fairway, rough, sand.
  const CLUBS = {
    driver: { id: 'driver', name: 'Driver', short: 'Dr', carry: 250, roll: 0.14, loft: 0.12, wind: 1.0, rough: 0.72, sand: 0.4, cat: 'driver' },
    w3: { id: 'w3', name: '3 Wood', short: '3W', carry: 225, roll: 0.12, loft: 0.14, wind: 0.95, rough: 0.8, sand: 0.5, cat: 'wood' },
    w5: { id: 'w5', name: '5 Wood', short: '5W', carry: 205, roll: 0.11, loft: 0.16, wind: 0.9, rough: 0.86, sand: 0.55, cat: 'wood' },
    hy: { id: 'hy', name: 'Hybrid', short: 'Hy', carry: 190, roll: 0.10, loft: 0.17, wind: 0.85, rough: 0.93, sand: 0.72, cat: 'hybrid' },
    i4: { id: 'i4', name: '4 Iron', short: '4i', carry: 180, roll: 0.09, loft: 0.17, wind: 0.8, rough: 0.78, sand: 0.6, cat: 'irons' },
    i6: { id: 'i6', name: '6 Iron', short: '6i', carry: 160, roll: 0.08, loft: 0.2, wind: 0.8, rough: 0.82, sand: 0.65, cat: 'irons' },
    i8: { id: 'i8', name: '8 Iron', short: '8i', carry: 140, roll: 0.07, loft: 0.24, wind: 0.85, rough: 0.85, sand: 0.7, cat: 'irons' },
    pw: { id: 'pw', name: 'Pitching Wedge', short: 'PW', carry: 115, roll: 0.05, loft: 0.3, wind: 1.0, rough: 0.86, sand: 0.76, cat: 'wedge' },
    sw: { id: 'sw', name: 'Sand Wedge', short: 'SW', carry: 85, roll: 0.03, loft: 0.36, wind: 1.1, rough: 0.88, sand: 0.97, cat: 'wedge' },
    putter: { id: 'putter', name: 'Putter', short: 'Pt', putt: 90, cat: 'putter' }
  };
  const BAG_ORDER = ['driver', 'w3', 'w5', 'hy', 'i4', 'i6', 'i8', 'pw', 'sw'];
  const BAG_SIZE = 6; // plus the putter
  const DEFAULT_BAG = ['driver', 'w5', 'hy', 'i6', 'pw', 'sw'];

  const BALLS = {
    distance: { name: 'Distance ball', desc: 'Carries 5% further and runs out more. Harder to stop on the green.', carry: 1.05, roll: 1.15, greenRoll: 1.25, wind: 1.05, cap: 0 },
    tour: { name: 'Tour ball', desc: 'Spins: stops quickly on the green and holds its line in the wind. 3% shorter.', carry: 0.97, roll: 0.9, greenRoll: 0.45, wind: 0.85, cap: 0 },
    soft: { name: 'Soft feel ball', desc: 'Forgiving on the greens: putts drop in at higher speed.', carry: 0.99, roll: 1, greenRoll: 0.9, wind: 1, cap: 14 }
  };
  const TECH = {
    rangefinder: { name: 'Rangefinder', desc: 'Your aim ring allows for the wind.', cat: 'rangefinder' },
    gps: { name: 'GPS watch', desc: 'Sees through fog, and shows yards to the front and back of the green.', cat: 'gps-watch' },
    launch: { name: 'Launch monitor', desc: 'Grooved swing: spray only starts above 95% power.', cat: 'launch-monitor' }
  };

  const MU = { tee: 140, fairway: 140, rough: 420, sand: 1100, green: 70 };
  const ROLLF = { tee: 1, fairway: 1, rough: 0.35, sand: 0.05, green: 0.7 };

  const MODS = {
    classic: { name: 'Classic', desc: 'A straightforward opener. Find your rhythm.' },
    gale: { name: 'Gale Force', desc: 'Wind is doubled on this hole.' },
    fast: { name: 'Glass Greens', desc: 'Putts roll much further. Go gently.' },
    fog: { name: 'Sea Fret', desc: 'Fog hides everything beyond 150 yards from your ball.' },
    island: { name: 'Island Green', desc: 'Water all the way round the green.' },
    tiny: { name: 'Thimble Cup', desc: 'The hole is half its normal size.' },
    bucket: { name: 'Bucket Cup', desc: 'The hole is twice its normal size. Go for it.' },
    frost: { name: 'Frosty Fairways', desc: 'Hard ground: the ball runs 60% further on the fairway.' },
    narrow: { name: 'Tightrope', desc: 'A narrow fairway lined with trees.' },
    // Saturday featured holes (from 5 Dec 2026): one per round, rotating
    west: { name: 'Wild West', desc: 'A steam train runs across the fairway all hole: land on a carriage and ride it to the station it\'s heading for. Thread the saloon\'s swing doors, and mind the TNT.' },
    pirate: { name: 'Pirate Cove', desc: 'Islands in the sea, with two pirate ships trading cannon fire across the fairway: they\'re solid, so don\'t hit them. The tide opens a sandbar, and X marks the hole: par or better digs up the treasure.' },
    volcano: { name: 'Volcano', desc: 'It\'s erupting. Lava everywhere off the course and a river to carry. The green tilts after every shot, the black obsidian strip runs fast, and the geyser launches you on.' },
    park: { name: 'Theme Park', desc: 'The roller coaster runs all hole: land on a car and ride it to the green-side platform. The bumper cars bump you on, the big wheel is solid, the duck pond is wet, and the golden ticket pays 2 Birdies.' },
    splash: { name: 'Water Park', desc: 'Time it past the water cannons: they fire across the landing zone in turn. Land on the slide\'s top deck and shoot down to the green; floor jets fire you somewhere random. The lazy river floats you on (no penalty), the wave pool swells and drains, and the giant duck is solid.' },
    mountain: { name: 'Mountain', desc: 'Up in the snow. The wind swings round and gets up after every shot. Mountain lions prowl the slopes: land near one and it swats the ball away. The frozen lake runs like glass, and the crevasse in front of the green is a long way down.' },
    arcade: { name: 'Arcade', desc: 'Game on. Pinball bumpers fire the ball away, the Gobbler roams the fairway and spits you out somewhere new, the claw machine by the green drops you on the putting surface, and the bonus coin pays 2 Birdies.' },
    northpole: { name: 'North Pole', desc: 'The green is inside a giant snow globe, ringed by thin ice: you can\'t hit it, you have to find a way in. Santa\'s sleigh drops you by the pin if you\'re under it when the clock strikes, and the grotto chimney (the middle cottage) leads straight into the globe. The other chimneys send you elsewhere. The toy conveyor flips direction every few seconds: the chute or the reject bin. Reindeer wander the fairway.' },
    space: { name: 'Space Station', desc: 'The green floats on a platform out in the void: you can\'t reach it from the asteroid. Find a way across: the wormhole beams you onto the platform, Saturn\'s rings carry you round and off onto it (land on the side nearest the green), and the black hole\'s edge slingshots you there. Fall into the void or the black hole at your peril. Low-gravity rings float you on, and asteroids drift across.' }
  };
  const WILD_THEMES = ['west', 'pirate', 'volcano', 'park', 'splash', 'mountain', 'arcade', 'space']; // a new theme joins the end of the rotation
  // seasonal holes: not in the rotation; they take over their own Saturday (the rotation carries on counting)
  const SEASONAL_THEMES = ['northpole'];
  const ALL_WILD = WILD_THEMES.concat(SEASONAL_THEMES);
  const WILD_START = 20261205; // the first featured Saturday
  const WILD_HOLE = 5;

  const CARDS = {
    mulligan: { name: 'Mulligan', desc: 'Undo your last shot. No stroke counted.', instant: true },
    tailwind: { name: 'Tailwind', desc: 'Next shot: a 15 mph wind blows straight at the flag.' },
    bigstick: { name: 'Big Stick', desc: 'Next shot carries 25% further.' },
    laser: { name: 'Laser Line', desc: 'Next shot: see exactly where it lands. Not for putts.' },
    sandwizard: { name: 'Sand Wizard', desc: 'Bunkers play like fairway for the rest of this hole.', instant: true },
    gimme: { name: 'Gimme', desc: 'Within 10 yards of the cup? Tap it in for one stroke.', instant: true },
    bounceback: { name: 'Bounce Back', desc: 'Next shot: water or out of bounds costs no penalty.' },
    stillair: { name: 'Still Air', desc: 'No wind for the rest of this hole.', instant: true },
    steady: { name: 'Steady Hands', desc: 'Next shot: full power with no spray.' }
  };
  const CARD_IDS = Object.keys(CARDS);

  // ---------- course ----------
  function genHole(r, par, mod, num) {
    const L = par === 3 ? rr(r, 140, 205) : par === 4 ? rr(r, 340, 430) : rr(r, 480, 550);
    const tee = { x: rr(r, 150, 250), y: 600 };
    let pts;
    if (par === 3) {
      const green = { x: clamp(tee.x + rr(r, -80, 80), 70, 330), y: tee.y - L };
      pts = [tee, green];
    } else if (par === 4) {
      // a real dogleg most of the time
      const f = rr(r, 0.5, 0.6);
      const off = r() < 0.75 ? (r() < 0.5 ? -1 : 1) * rr(r, 70, 150) : rr(r, -30, 30);
      const bend = { x: clamp(tee.x + off, 60, 340), y: tee.y - L * f };
      const rem = L * (1 - f);
      const back = r() < 0.6 ? -Math.sign(off || 1) * rr(r, 40, 120) : rr(r, -40, 40);
      const gx = clamp(bend.x + back, 60, 340);
      const dy = Math.sqrt(Math.max(rem * rem - (gx - bend.x) ** 2, (rem * 0.55) ** 2));
      pts = [tee, bend, { x: gx, y: Math.max(48, bend.y - dy) }];
    } else {
      // par 5: double dogleg (an S) most of the time
      const s1 = (r() < 0.5 ? -1 : 1);
      const b1 = { x: clamp(tee.x + s1 * rr(r, 50, 130), 60, 340), y: tee.y - L * rr(r, 0.4, 0.46) };
      const b2 = { x: clamp(b1.x - s1 * rr(r, 60, 150), 60, 340), y: b1.y - L * rr(r, 0.27, 0.33) };
      const g = { x: clamp(b2.x + rr(r, -60, 60), 60, 340), y: Math.max(48, b2.y - L * rr(r, 0.22, 0.28)) };
      pts = [tee, b1, b2, g];
    }
    const green = pts[pts.length - 1];
    const GR = 22;
    const hw = mod === 'narrow' ? 14 : par === 3 ? 18 : 24;
    let fair;
    if (par === 3) {
      fair = [{ x: tee.x + (green.x - tee.x) * 0.55, y: tee.y + (green.y - tee.y) * 0.55 }, green];
    } else {
      fair = [{ x: tee.x + (pts[1].x - tee.x) * 0.3, y: tee.y + (pts[1].y - tee.y) * 0.3 }].concat(pts.slice(1));
    }
    const ca = rr(r, 0, Math.PI * 2), cd = rr(r, 0, 10);
    const cup = { x: green.x + Math.cos(ca) * cd, y: green.y + Math.sin(ca) * cd };
    const sa = rr(r, 0, Math.PI * 2), sm = rr(r, 13, 28);
    const slope = { x: Math.cos(sa) * sm, y: Math.sin(sa) * sm };
    // greens have shape: a bowl that gathers putts (c > 0) or a crown that throws them off (c < 0)
    const bowl = { c: r() < 0.2 ? 0 : (r() < 0.62 ? -1 : 1) * rr(r, 0.25, 0.65), x: green.x + rr(r, -14, 14), y: green.y + rr(r, -14, 14) };
    const wa = rr(r, 0, Math.PI * 2);
    const wind = { mph: Math.round(rr(r, 0, 15)) * (mod === 'gale' ? 2 : 1), ang: wa };
    let length = 0; for (let i = 1; i < pts.length; i++) length += dist(pts[i - 1], pts[i]);

    const h = { num, par, length: Math.round(length), tee, pts, bend: pts[1], green, GR, hw, fair, cup, slope, bowl, wind, mod,
      bunkers: [], water: [], trees: [] };

    const okSpot = (p, pad) => p.x > 12 && p.x < W - 12 && p.y > 12 && p.y < H - 12 && dist(p, tee) > 30 + (pad || 0);

    // greenside bunkers, never dead in front
    const prev = pts[pts.length - 2];
    const inc = Math.atan2(prev.y - green.y, prev.x - green.x);
    const nb = 2 + Math.floor(r() * 2.2);
    for (let i = 0; i < nb; i++) {
      let a;
      for (let k = 0; k < 20; k++) { a = rr(r, 0, Math.PI * 2); const d = Math.abs(Math.atan2(Math.sin(a - inc), Math.cos(a - inc))); if (d > 0.45 && !h.bunkers.some(b => Math.abs(Math.atan2(Math.sin(b.a - a), Math.cos(b.a - a))) < 0.7)) break; }
      h.bunkers.push({ a, x: green.x + Math.cos(a) * (GR + 10), y: green.y + Math.sin(a) * (GR + 10), rx: rr(r, 9, 14), ry: rr(r, 6, 8), rot: a + Math.PI / 2 });
    }
    // fairway bunkers: in the driving zone and at each bend
    if (par > 3) {
      const a = tee, b = pts[1], l = dist(a, b);
      const dir = { x: (b.x - a.x) / l, y: (b.y - a.y) / l };
      const nf = 1 + Math.floor(r() * 2.5);
      for (let i = 0; i < nf; i++) {
        const d = Math.min(l - 10, rr(r, 205, 255));
        const side = r() < 0.5 ? -1 : 1, off = rr(r, -hw * 0.4, hw + 8) * side;
        h.bunkers.push({ x: a.x + dir.x * d - dir.y * off, y: a.y + dir.y * d + dir.x * off, rx: rr(r, 10, 15), ry: rr(r, 6, 9), rot: Math.atan2(dir.y, dir.x) });
      }
      for (let i = 1; i < pts.length - 1; i++) {
        if (r() < 0.6) {
          const p = pts[i], q = pts[i + 1], l2 = dist(p, q);
          const t = rr(r, 0.15, 0.4), side = r() < 0.5 ? -1 : 1, off = (hw + rr(r, 0, 8)) * side;
          const nx = -(q.y - p.y) / l2, ny = (q.x - p.x) / l2;
          h.bunkers.push({ x: p.x + (q.x - p.x) * t + nx * off, y: p.y + (q.y - p.y) * t + ny * off, rx: rr(r, 9, 13), ry: rr(r, 6, 8), rot: Math.atan2(q.y - p.y, q.x - p.x) });
        }
      }
    }
    // water: more of it
    if (mod === 'island') {
      h.water.push({ x: green.x, y: green.y, rx: GR + 30, ry: GR + 30, rot: 0, island: true });
    } else {
      const roll = r();
      if (par === 3) {
        if (roll < 0.7) {
          const t = rr(r, 0.4, 0.62);
          h.water.push({ x: tee.x + (green.x - tee.x) * t, y: tee.y + (green.y - tee.y) * t, rx: rr(r, 50, 75), ry: rr(r, 14, 22), rot: rr(r, -0.25, 0.25) });
        }
      } else {
        if (roll < 0.45) { // creek across the fairway: lay up or carry it
          const si = pts.length === 4 ? 2 : 1;
          const a = pts[si], b = pts[si + 1];
          const t = rr(r, 0.35, 0.6);
          const p = { x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t };
          h.water.push({ x: p.x, y: p.y, rx: hw + rr(r, 30, 55), ry: rr(r, 6, 9), rot: Math.atan2(b.y - a.y, b.x - a.x) + Math.PI / 2, creek: true });
        }
        if (roll > 0.25) { // pond beside a landing zone or the green
          const si = Math.floor(r() * (pts.length - 1));
          const a = pts[si], b = pts[si + 1];
          const t = si === 0 ? rr(r, 0.65, 0.95) : rr(r, 0.4, 0.85);
          const p = { x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t };
          const l = dist(a, b) || 1, side = r() < 0.5 ? -1 : 1;
          const nx = -(b.y - a.y) / l, ny = (b.x - a.x) / l;
          const rx = rr(r, 22, 36), ry = rr(r, 15, 24), off = hw + rx * rr(r, 0.4, 0.8);
          h.water.push({ x: clamp(p.x + nx * off * side, 10, W - 10), y: p.y + ny * off * side, rx, ry, rot: Math.atan2(b.y - a.y, b.x - a.x) });
        }
      }
    }
    // clear any water off the tee, cup and green, and any sand off the green
    h.water = h.water.filter(w => w.island || (!inEllipse(tee, { ...w, rx: w.rx + 20, ry: w.ry + 20 }) && !inEllipse(green, { ...w, rx: w.rx + GR + 4, ry: w.ry + GR + 4 })));
    h.bunkers = h.bunkers.filter(b => dist(b, green) > GR + 3 && dist(b, tee) > 25 && !h.water.some(w => inEllipse(b, w)));

    // trees: guard the inside of each dogleg so the corner can't be cut for free
    const addTree = (p, rad) => {
      const tr = { x: p.x, y: p.y, r: rad };
      if (!okSpot(p, 5)) return false;
      if (fairDist(h, p) < hw + 4 + rad * 0.5) return false;
      if (dist(p, green) < GR + 24) return false;
      if (h.water.some(w => inEllipse(p, { ...w, rx: w.rx + 10, ry: w.ry + 10 })) || h.bunkers.some(b => dist(p, b) < 18)) return false;
      if (h.trees.some(t2 => dist(t2, p) < t2.r + rad)) return false;
      h.trees.push(tr); return true;
    };
    for (let i = 1; i < pts.length - 1; i++) {
      const a = pts[i - 1], b = pts[i], c = pts[i + 1];
      const v1 = { x: (a.x - b.x) / dist(a, b), y: (a.y - b.y) / dist(a, b) }, v2 = { x: (c.x - b.x) / dist(b, c), y: (c.y - b.y) / dist(b, c) };
      let bx = v1.x + v2.x, by = v1.y + v2.y; const bl = Math.hypot(bx, by);
      if (bl < 0.3) continue; bx /= bl; by /= bl; // bisector points into the inside corner
      for (let k = 0; k < 14; k++) addTree({ x: b.x + bx * rr(r, hw + 12, hw + 70) + rr(r, -14, 14), y: b.y + by * rr(r, hw + 12, hw + 70) + rr(r, -14, 14) }, rr(r, 8, 12));
    }
    const want = h.trees.length + (mod === 'narrow' ? 26 : Math.floor(rr(r, 10, 16)));
    let tries = 0;
    while (h.trees.length < want && tries++ < 700) {
      let p;
      if ((mod === 'narrow' && r() < 0.8) || r() < 0.3) {
        const si = Math.floor(r() * (h.fair.length - 1));
        const a = h.fair[si], b = h.fair[si + 1], t = r(), l = dist(a, b) || 1;
        const side = r() < 0.5 ? -1 : 1, off = hw + rr(r, 9, 18);
        p = { x: a.x + (b.x - a.x) * t - (b.y - a.y) / l * off * side, y: a.y + (b.y - a.y) * t + (b.x - a.x) / l * off * side };
      } else {
        p = { x: rr(r, 15, W - 15), y: rr(r, Math.min(green.y, tee.y) - 30, tee.y + 20) };
      }
      addTree(p, rr(r, 7, 11));
    }
    // the wider strip each side gets its own woodland (its own random stream, so the holes themselves are unchanged)
    const r2 = mulberry32(Math.floor(tee.x * 977 + green.y * 131 + num * 7919));
    for (let i = 0, tries = 0; i < 12 && tries < 80; tries++) {
      const left = r2() < 0.5, p = { x: left ? rr(r2, -XM + 10, -2) : rr(r2, W + 2, W + XM - 10), y: rr(r2, 20, H - 20) };
      if (h.water.some(w => inEllipse(p, { ...w, rx: w.rx + 12, ry: w.ry + 12 }))) continue;
      const rad = rr(r2, 7, 12);
      if (h.trees.some(t2 => dist(t2, p) < t2.r + rad) || fairDist(h, p) < hw + 10 + rad) continue;
      h.trees.push({ x: p.x, y: p.y, r: rad }); i++;
    }
    return h;
  }

  // downhill pull on the green at a point, and the height used to draw it
  function slopeOf(h) { // the volcano tilts its green a new way after every shot
    if (!h.wild || h.wild.theme !== 'volcano') return h.slope;
    const a = h.wild.rumble + wstroke(h) * 2.1, m = Math.max(16, Math.hypot(h.slope.x, h.slope.y));
    return { x: Math.cos(a) * m, y: Math.sin(a) * m };
  }
  function slopeAt(h, p) {
    const b = h.bowl || { c: 0, x: 0, y: 0 }, sl = slopeOf(h);
    let ax = sl.x - b.c * (p.x - b.x), ay = sl.y - b.c * (p.y - b.y);
    const m = Math.hypot(ax, ay); if (m > 32) { ax *= 32 / m; ay *= 32 / m; }
    return { x: ax, y: ay };
  }
  function heightAt(h, p) {
    const b = h.bowl || { c: 0, x: 0, y: 0 };
    const sl = slopeOf(h);
    return -(sl.x * (p.x - h.green.x) + sl.y * (p.y - h.green.y)) + b.c / 2 * ((p.x - b.x) ** 2 + (p.y - b.y) ** 2);
  }

  function fairDist(h, p) {
    let d = Infinity;
    for (let i = 0; i < h.fair.length - 1; i++) d = Math.min(d, segDist(p, h.fair[i], h.fair[i + 1]));
    return d;
  }

  function terrainAt(h, p) {
    if (p.x < 4 - XM || p.x > W + XM - 4 || p.y < 4 || p.y > H - 4) return 'ob';
    if (dist(p, h.green) <= h.GR) return 'green';
    if (h.wild && h.wild.theme === 'northpole') { // inside the snow globe: an apron round the green; then a ring of thin ice
      const dg = dist(p, h.green);
      if (dg <= h.GR + GLOBE_PAD) return 'fairway';
      if (dg <= h.GR + GLOBE_PAD + ICE_RING) return 'water';
    }
    if (h.wild && h.wild.theme === 'space') { // the green floats on a platform; the asteroid ends well short of it; the rest is the void
      const dg = dist(p, h.green);
      if (dg <= h.GR + PLATFORM_PAD) return 'fairway';
      if (dg < VOID_R) return 'water';
      for (const b of h.bunkers) if (inEllipse(p, b)) return 'sand';
      if (Math.abs(p.x - h.tee.x) < 12 && Math.abs(p.y - h.tee.y) < 8) return 'tee';
      const fd = fairDist(h, p);
      return fd <= h.hw ? 'fairway' : fd <= h.hw + LAND_W ? 'rough' : 'water';
    }
    if (h.wild && h.wild.theme === 'pirate') {
      const P = h.wild;
      if (tideLow(h) && segDist(p, P.sandbar.a, P.sandbar.b) <= P.sandbar.w) return 'rough';
      const e = P.islands.find(q => inEllipse(p, q));
      if (!e) return 'water';
      for (const b of h.bunkers) if (inEllipse(p, b)) return 'sand';
      if (Math.abs(p.x - h.tee.x) < 12 && Math.abs(p.y - h.tee.y) < 8) return 'tee';
      if (fairDist(h, p) <= h.hw) return 'fairway';
      return 'rough'; // the beach plays like rough (firm sand)
    }
    for (const w of h.water) if (inEllipse(p, w)) return 'water';
    if (h.wild && h.wild.theme === 'volcano' && lavaField(h, p)) return 'water'; // off the course it's all lava
    if (h.wild && h.wild.theme === 'splash' && (inEllipse(p, wavePool(h)) || inRiver(h, p))) return 'water';
    for (const b of h.bunkers) if (inEllipse(p, b)) return 'sand';
    if (Math.abs(p.x - h.tee.x) < 12 && Math.abs(p.y - h.tee.y) < 8) return 'tee';
    if (fairDist(h, p) <= h.hw) return 'fairway';
    return 'rough';
  }

  const GLOBE_PAD = 8, ICE_RING = 14; // North Pole: the snow globe's apron and the thin ice round it
  const VOID_R = 215, PLATFORM_PAD = 14, LAND_W = 62; // Space: nothing lands within 215 yards of the flag except the platform
  // ---------- featured holes (Wild Nine, from Sat 5 Dec 2026) ----------
  // The train runs in real time (the UI checks it at the moment the ball lands, so what you see is what
  // you get). The tide and the volcano's tilt of the green change between shots (h.wstate.stroke, set by
  // the UI), so they're always drawn as they'll be before you swing. Everyone that day gets the same hole.
  const wstroke = h => (h.wstate && h.wstate.stroke) || 0;
  const along = (a, b, t) => ({ x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t });
  const unit = (a, b) => { const l = dist(a, b) || 1; return { x: (b.x - a.x) / l, y: (b.y - a.y) / l }; };
  const left = u => ({ x: u.y, y: -u.x });
  function pointAtYards(h, d) { // a point on the fairway centre line, d yards from the tee
    let acc = 0;
    for (let i = 1; i < h.pts.length; i++) {
      const l = dist(h.pts[i - 1], h.pts[i]);
      if (acc + l >= d) return along(h.pts[i - 1], h.pts[i], (d - acc) / l);
      acc += l;
    }
    return { ...h.pts[h.pts.length - 1] };
  }
  function wildFor(seed) {
    if (seed < WILD_START) return null;
    const yy = Math.floor(seed / 10000), mo = Math.floor(seed / 100) % 100, dd = seed % 100;
    if (!(yy > 2000 && yy < 2200 && mo >= 1 && mo <= 12 && dd >= 1 && dd <= 31)) return null;
    const t = Date.UTC(yy, mo - 1, dd);
    if (mo === 12 && dd >= 24 && dd <= 26 && seed >= 20261224) return 'northpole'; // Christmas Eve, Christmas Day and Boxing Day too (John, 2 Dec 2026)
    if (new Date(t).getUTCDay() !== 6) return null;
    if (mo === 12 && dd >= 18 && dd <= 24) return 'northpole'; // the Saturday before Christmas
    const wk = Math.round((t - Date.UTC(2026, 11, 5)) / 864e5 / 7);
    const n = WILD_THEMES.length;
    return WILD_THEMES[((wk % n) + n) % n];
  }
  function inRect(p, R) { // R: { x, y, w, h, a } centre, size, angle
    const c = Math.cos(-R.a || 0), s = Math.sin(-R.a || 0), dx = p.x - R.x, dy = p.y - R.y;
    const lx = dx * c - dy * s, ly = dx * s + dy * c;
    return Math.abs(lx) <= R.w / 2 && Math.abs(ly) <= R.h / 2;
  }
  // The train runs in real time: out and back along its line, stopping 3 seconds at each station.
  const TRAIN_SPEED = 26, TRAIN_STOP = 3;
  function trainAt(h, time) {
    const T = h.wild.train, run = T.len / TRAIN_SPEED, P = 2 * (run + TRAIN_STOP);
    let u = ((time + T.ph * P) % P + P) % P, c, dir;
    if (u < run) { c = u * TRAIN_SPEED; dir = 1; }
    else if ((u -= run) < TRAIN_STOP) { c = T.len; dir = 0; }
    else if ((u -= TRAIN_STOP) < run) { c = T.len - u * TRAIN_SPEED; dir = -1; }
    else { c = 0; dir = 0; }
    return { c, dir, p: along(T.a, T.b, c / T.len) };
  }
  // Did a ball landing at `land` at time `time` hit a carriage? Returns 1 (heading to the green end), -1 or 0.
  function trainHit(h, land, time) {
    if (!h.wild || !h.wild.train) return 0;
    const T = h.wild.train, tn = trainAt(h, time), u = unit(T.a, T.b);
    const al = (land.x - T.a.x) * u.x + (land.y - T.a.y) * u.y, off = Math.abs((land.x - T.a.x) * u.y - (land.y - T.a.y) * u.x);
    if (off > 5 || Math.abs(al - tn.c) > T.cars / 2) return 0;
    return tn.dir || (tn.c > T.len / 2 ? 1 : -1); // stopped at a station: you're already there
  }
  // Rebuild a shot that landed on the train: the ball rides it to the station it's heading for.
  function trainRide(h, sh, dir) {
    const T = h.wild.train, to = dir > 0 ? T.stationB : T.stationA;
    const i = sh.path.findIndex(p => sh.carryEnd && p.x === sh.carryEnd.x && p.y === sh.carryEnd.y);
    const path = sh.path.slice(0, i >= 0 ? i + 1 : sh.path.length);
    const st = dir > 0 ? T.b : T.a, land = path[path.length - 1];
    for (let k = 1; k <= 24; k++) path.push({ x: land.x + (st.x - land.x) * k / 24, y: land.y + (st.y - land.y) * k / 24, z: 1.2 });
    for (let k = 1; k <= 10; k++) path.push({ x: st.x + (to.x - st.x) * k / 10, y: st.y + (to.y - st.y) * k / 10, z: 0 });
    return { ...sh, path, end: { ...to }, result: 'ok', finish: terrainAt(h, to), events: (sh.events || []).concat([dir > 0 ? 'train' : 'trainback']) };
  }
  // Theme Park: the coaster runs round its loop in real time; land on the cars and ride it to the platform by the green.
  const COASTER_LAP = 12; // seconds a lap
  function coasterPt(C, th) {
    const c = Math.cos(C.a), s = Math.sin(C.a), x = Math.cos(th) * C.rx, y = Math.sin(th) * C.ry;
    return { x: C.x + x * c - y * s, y: C.y + x * s + y * c };
  }
  function coasterAt(h, time) { const C = h.wild.coaster; return ((time / COASTER_LAP + C.ph) % 1) * Math.PI * 2; }
  function coasterHit(h, land, time) {
    if (!h.wild || !h.wild.coaster) return false;
    const C = h.wild.coaster, th = coasterAt(h, time);
    for (let k = -C.span; k <= C.span; k += C.span / 4) if (dist(coasterPt(C, th - k), land) < 6) return true;
    return false;
  }
  function coasterRide(h, sh, time) {
    const C = h.wild.coaster, i = sh.path.findIndex(p => sh.carryEnd && p.x === sh.carryEnd.x && p.y === sh.carryEnd.y);
    const path = sh.path.slice(0, i >= 0 ? i + 1 : sh.path.length);
    let th = coasterAt(h, time), to = C.stop, guard = 0;
    const tw = Math.PI * 2;
    let left0 = ((to - th) % tw + tw) % tw; if (left0 < 0.4) left0 += tw; // always forwards, round to the platform
    for (let k = 1; k <= 40; k++) { const q = coasterPt(C, th + left0 * k / 40); path.push({ x: q.x, y: q.y, z: 2 + Math.sin(k / 40 * Math.PI * 3) * 1.5 }); guard++; }
    const st = coasterPt(C, C.stop);
    for (let k = 1; k <= 10; k++) path.push({ x: st.x + (C.exit.x - st.x) * k / 10, y: st.y + (C.exit.y - st.y) * k / 10, z: 0 });
    return { ...sh, path, end: { ...C.exit }, result: 'ok', finish: terrainAt(h, C.exit), events: (sh.events || []).concat(['coaster']) };
  }
  // Water Park: the wave pool swells on odd strokes and drains on even ones
  const wavesIn = h => wstroke(h) % 2 === 1;
  function wavePool(h) { const P = h.wild.pool; return wavesIn(h) ? { ...P, rx: P.rx * 1.3, ry: P.ry * 1.3 } : P; }
  function inRiver(h, p) { const R = h.wild && h.wild.river; return !!R && inEllipse(p, R); }
  function floatOn(h, out, from) { // the lazy river carries the ball downstream to the exit steps
    const R = h.wild.river, to = R.exit, ax = { x: Math.cos(R.rot), y: Math.sin(R.rot) };
    const along2 = (to.x - R.x) * ax.x + (to.y - R.y) * ax.y, here = (from.x - R.x) * ax.x + (from.y - R.y) * ax.y;
    const mid = { x: R.x + ax.x * along2, y: R.y + ax.y * along2 };
    for (let k = 1; k <= 30; k++) { const f = k / 30, d = here + (along2 - here) * f; out.path.push({ x: R.x + ax.x * d + Math.sin(f * 9) * 1.5, y: R.y + ax.y * d + Math.cos(f * 9) * 1.5, z: 0 }); }
    for (let k = 1; k <= 8; k++) out.path.push({ x: mid.x + (to.x - mid.x) * k / 8, y: mid.y + (to.y - mid.y) * k / 8, z: 0 });
    out.result = 'ok'; out.end = { ...to }; out.finish = terrainAt(h, to); if (!out.events.includes('river')) out.events.push('river');
  }
  // ---- things that move in real time and act on a ball when it comes down (the UI asks at landing time) ----
  const hash01 = (a, b) => { const x = Math.sin(a * 12.9898 + b * 78.233) * 43758.5453; return x - Math.floor(x); };
  function redirect(h, sh, pts, ev) { // rebuild a shot from where it came down
    const i = sh.path.findIndex(p => sh.carryEnd && p.x === sh.carryEnd.x && p.y === sh.carryEnd.y);
    const path = sh.path.slice(0, i >= 0 ? i + 1 : sh.path.length);
    for (const q of pts) path.push(q);
    const to = pts[pts.length - 1], tt = terrainAt(h, to);
    const out = { ...sh, path, events: (sh.events || []).concat([ev]) };
    if (tt === 'water' && inRiver(h, to)) { out.path = path; out.result = 'ok'; floatOn(h, out, to); return out; }
    if (tt === 'water' || tt === 'ob') { out.result = tt; out.end = { ...sh.start }; return out; }
    out.result = 'ok'; out.end = { x: to.x, y: to.y }; out.finish = tt; return out;
  }
  const arc = (a, b, n, hgt) => { const o = []; for (let k = 1; k <= n; k++) { const f = k / n; o.push({ x: a.x + (b.x - a.x) * f, y: a.y + (b.y - a.y) * f, z: Math.sin(f * Math.PI) * hgt }); } return o; };
  const inWorld = q => ({ x: clamp(q.x, 10 - XM, W + XM - 10), y: clamp(q.y, 14, H - 14) });
  const inWorldEdge = q => ({ x: clamp(q.x, 26 - XM, W + XM - 26), y: clamp(q.y, 30, H - 30) });
  // Water Park cannons: a 6-second cycle; the near cannon fires for 1.6 s, then the far one
  const CANNON_CYCLE = 6;
  function cannonFiring(h, time) { const u = ((time + h.wild.cannons.ph * CANNON_CYCLE) % CANNON_CYCLE + CANNON_CYCLE) % CANNON_CYCLE; return u < 1.6 ? 0 : u >= 3 && u < 4.6 ? 1 : -1; }
  function lionAt(h, L, time) { const a = time * L.sp + L.ph; return { x: L.x + Math.cos(a) * L.rx, y: L.y + Math.sin(a) * L.ry }; }
  const GOBBLE_RUN = 9; // seconds each way
  function gobblerAt(h, time) { const G = h.wild.gobbler, u = ((time / GOBBLE_RUN + G.ph) % 2 + 2) % 2, f = u < 1 ? u : 2 - u; return along(G.a, G.b, f); }
  const GRAB_LAP = 24; // seconds for the grabber to work its way round
  function grabberAt(h, time) {
    const G = h.wild.grabber, P = G.pts, n = P.length, u = (((time / GRAB_LAP + G.ph) % 1) + 1) % 1 * n, i = Math.floor(u), f = u - i;
    const e = f < 0.35 ? 0 : f > 0.85 ? 1 : (f - 0.35) / 0.5; // it pauses over each spot, then glides to the next
    return along(P[i], P[(i + 1) % n], e * e * (3 - 2 * e));
  }
  // North Pole: Santa's sleigh crosses the sky when the clock strikes, every SLEIGH_CYCLE seconds
  const SLEIGH_CYCLE = 20, SLEIGH_FLY = 5;
  function sleighAt(h, time) {
    const S0 = h.wild.sleigh, u = ((time + S0.ph * SLEIGH_CYCLE) % SLEIGH_CYCLE + SLEIGH_CYCLE) % SLEIGH_CYCLE;
    const fly = u >= SLEIGH_CYCLE - SLEIGH_FLY, f = fly ? (u - (SLEIGH_CYCLE - SLEIGH_FLY)) / SLEIGH_FLY : 0;
    return { fly, f, p: along(S0.a, S0.b, f), wait: Math.ceil(SLEIGH_CYCLE - SLEIGH_FLY - u) };
  }
  const BELT_FLIP = 4; // the conveyor changes direction every 4 seconds
  function conveyorToChute(h, time) { return Math.floor(time / BELT_FLIP + h.wild.conveyor.ph) % 2 === 0; }
  function deerAt(h, D, time) { const a = time * D.sp + D.ph; return { x: D.x + Math.cos(a) * D.rx, y: D.y + Math.sin(a) * D.ry }; }
  // Space: asteroids drift across the second shot, one after another along the belt
  function wormAt(h, time) { const a = h.wild.worm.a, t = time * 0.45 + a.ph; return { x: a.x + Math.cos(t) * 16, y: a.y + Math.sin(t * 1.3) * 10 }; }
  function asteroidAt(h, A, time) { const B = h.wild.belt, f = (((time * B.sp / B.len + A.o) % 1) + 1) % 1; return along(B.a, B.b, f); }
  function timedLanding(h, sh, time) {
    const W0 = h.wild, land = sh.carryEnd; if (!W0 || !land) return null;
    if (W0.sleigh) {
      const sl = sleighAt(h, time);
      if (sl.fly && dist(sl.p, land) < 14) { // scooped up, flown over and dropped by the pin
        const a = hash01(land.x, land.y + time) * Math.PI * 2, rr2 = h.GR * 0.5 * Math.sqrt(hash01(land.y, time)), to = { x: h.cup.x + Math.cos(a) * rr2, y: h.cup.y + Math.sin(a) * rr2 };
        const up = []; for (let k = 1; k <= 6; k++) up.push({ x: land.x, y: land.y, z: k * 3 });
        for (let k = 1; k <= 28; k++) { const f = k / 28; up.push({ x: land.x + (to.x - land.x) * f, y: land.y + (to.y - land.y) * f, z: 18 + Math.sin(f * Math.PI) * 6 }); }
        for (let k = 1; k <= 6; k++) up.push({ x: to.x, y: to.y, z: 18 - k * 3 });
        return redirect(h, sh, up, 'sleigh');
      }
    }
    if (W0.conveyor && inRect(land, W0.conveyor)) { // onto the belt: carried to its end, then the chute or the reject bin
      const C = W0.conveyor, toChute = conveyorToChute(h, time), end = toChute ? C.chute : C.bin, to = toChute ? C.out : C.reject, pts = [];
      for (let k = 1; k <= 18; k++) pts.push({ x: land.x + (end.x - land.x) * k / 18, y: land.y + (end.y - land.y) * k / 18, z: 0.8 });
      pts.push(...arc(end, to, 12, toChute ? 6 : 2));
      return redirect(h, sh, pts, toChute ? 'conveyor' : 'reject');
    }
    if (W0.deer) for (const D of W0.deer) {
      if (dist(deerAt(h, D, time), land) < 7) { const sd2 = hash01(land.x + time, land.y) < 0.5 ? 1 : -1, d0 = left(unit(h.tee, h.green)); return redirect(h, sh, arc(land, inWorld({ x: land.x + d0.x * sd2 * 22, y: land.y + d0.y * sd2 * 22 }), 10, 3), 'reindeer'); }
    }
    if (W0.worm && dist(wormAt(h, time), land) < W0.worm.a.r) { // the wormhole drifts: catch it and you're beamed onto the platform
      const pts = [{ x: W0.worm.b.x, y: W0.worm.b.y, z: 0 }, ...arc(W0.worm.b, W0.worm.out, 8, 2)];
      return redirect(h, sh, pts, 'wormhole');
    }
    if (W0.belt) for (const A of W0.belt.rocks) {
      if (dist(asteroidAt(h, A, time), land) < A.r + 2) { const a = hash01(land.x, land.y + time * 3) * Math.PI * 2; return redirect(h, sh, arc(land, inWorld({ x: land.x + Math.cos(a) * 26, y: land.y + Math.sin(a) * 26 }), 12, 4), 'asteroid'); }
    }
    if (W0.cannons) {
      const C = W0.cannons, f = cannonFiring(h, time);
      if (f >= 0 && segDist(land, C.a, C.b) < C.w) { // blasted across by the jet
        const from = f === 0 ? C.a : C.b, to0 = f === 0 ? C.b : C.a, d = unit(from, to0);
        return redirect(h, sh, arc(land, inWorld({ x: land.x + d.x * 32 + C.fw.x * 6, y: land.y + d.y * 32 + C.fw.y * 6 }), 14, 3), 'watercannon');
      }
    }
    if (W0.lions) for (const L of W0.lions) {
      if (dist(lionAt(h, L, time), land) < 8) { const a = hash01(land.x, land.y + time) * Math.PI * 2; return redirect(h, sh, arc(land, inWorld({ x: land.x + Math.cos(a) * 26, y: land.y + Math.sin(a) * 26 }), 12, 4), 'lion'); }
    }
    if (W0.grabber && dist(grabberAt(h, time), land) < 9) { // grabbed: back to the start
      const up = [], tee = { x: h.tee.x, y: h.tee.y };
      for (let k = 1; k <= 8; k++) up.push({ x: land.x, y: land.y, z: k * 2.5 });
      for (let k = 1; k <= 26; k++) { const f = k / 26; up.push({ x: land.x + (tee.x - land.x) * f, y: land.y + (tee.y - land.y) * f, z: 20 }); }
      for (let k = 1; k <= 8; k++) up.push({ x: tee.x, y: tee.y, z: 20 - k * 2.5 });
      const out = redirect(h, sh, up, 'grabber'); out.end = tee; out.finish = 'tee'; out.result = 'ok'; return out;
    }
    if (W0.gobbler && dist(gobblerAt(h, time), land) < 9) {
      const spots = W0.gobbler.spits, q = spots[Math.floor(hash01(land.x + time, land.y) * spots.length) % spots.length];
      return redirect(h, sh, arc(land, q, 18, 8), 'gobble');
    }
    return null;
  }
  const tideLow = h => wstroke(h) % 2 === 0;
  const LAVA_MARGIN = 46; // yards of ash either side of the fairway before the lava starts
  function lavaField(h, p) {
    return fairDist(h, p) > h.hw + LAVA_MARGIN && dist(p, h.green) > h.GR + 38 && dist(p, h.tee) > 40;
  }
  function makeWild(theme, seed, num) {
    const r = mulberry32(seed * 7 + 99991 + num);
    const par = theme === 'volcano' || theme === 'mountain' || theme === 'space' ? 5 : 4;
    let h = null;
    for (let k = 0; k < 40; k++) {
      h = genHole(r, par, 'classic', num);
      const l1 = dist(h.pts[0], h.pts[1]);
      const ok = theme === 'volcano' || theme === 'mountain' || theme === 'space' ? l1 > 230 : theme === 'park' || theme === 'splash' || theme === 'arcade' || theme === 'northpole' ? l1 > 210 && h.length >= 330 && h.length <= 420 && Math.abs(h.pts[1].x - h.tee.x) < 110 : l1 > 210 && Math.abs(h.pts[1].x - h.tee.x) < 110;
      // Pirate Cove: the green island must be reachable from the fairway island with a fairway club
      if (ok && (theme !== 'pirate' || (h.length >= 300 && h.length <= 370))) break;
    }
    h.mod = theme; h.wild = { theme };
    const T0 = h.pts[0], B1 = h.pts[1], u1 = unit(T0, B1), n1 = left(u1), l1 = dist(T0, B1);
    const clearTrees = test => { h.trees = h.trees.filter(t => !test(t)); };
    if (theme === 'west') {
      h.water = [];
      const side = r() < 0.5 ? 1 : -1;
      // the saloon, short and to one side: thread the swing doors for a shortcut
      const sc = along(T0, B1, Math.min(0.62, 135 / l1));
      const S0 = { x: sc.x + n1.x * side * (h.hw + 24), y: sc.y + n1.y * side * (h.hw + 24), w: 30, h: 22, a: Math.atan2(u1.y, u1.x) };
      // its doors face the fairway; through them, out the back door and on down the fairway
      S0.doors = { x: S0.x - n1.x * side * 8, y: S0.y - n1.y * side * 8, w: 10, h: 8, a: S0.a };
      S0.exit = pointAtYards(h, 135 + 70);
      h.wild.saloon = S0;
      // TNT barrels on the edge of the driving zone; the arrow shows which way they blow
      const bc = along(T0, B1, Math.min(0.96, 228 / l1));
      const B = { x: bc.x - n1.x * side * (h.hw - 2), y: bc.y - n1.y * side * (h.hw - 2), r: 7 };
      const fwd = r() < 0.55;
      const bd = fwd ? u1 : { x: -n1.x * side, y: -n1.y * side };
      B.to = { x: B.x + bd.x * 30, y: B.y + bd.y * 30 }; B.fwd = fwd;
      h.wild.barrels = B;
      // the railway: a diagonal line across the second shot, with a station at each end
      const leg2b = h.pts[2], u2 = unit(B1, leg2b), n2 = left(u2), C = along(B1, leg2b, 0.35);
      const k = r() < 0.5 ? 1 : -1, ang = 0.62 * k; // about 35 degrees off the line to the green
      const ru = { x: u2.x * Math.cos(ang) + n2.x * Math.sin(ang), y: u2.y * Math.cos(ang) + n2.y * Math.sin(ang) };
      const a = { x: C.x - ru.x * 105, y: C.y - ru.y * 105 }, b = { x: C.x + ru.x * 100, y: C.y + ru.y * 100 };
      const cl = q => ({ x: clamp(q.x, 16 - XM, W + XM - 16), y: clamp(q.y, 30, H - 30) });
      h.wild.train = { a: cl(a), b: cl(b), len: dist(cl(a), cl(b)), ph: r(), cars: 46 };
      // a ball that rides the train gets off at the station: on the fairway at that end
      h.wild.train.stationB = (() => { const q = cl(b); let best = q, bd2 = 1e9; for (let d = 0; d <= h.length; d += 4) { const f = pointAtYards(h, d), dd = dist(f, q); if (dd < bd2) { bd2 = dd; best = f; } } return best; })();
      h.wild.train.stationA = (() => { const q = cl(a); let best = q, bd2 = 1e9; for (let d = 40; d <= h.length; d += 4) { const f = pointAtYards(h, d), dd = dist(f, q); if (dd < bd2) { bd2 = dd; best = f; } } return best; })();
      const TR = h.wild.train;
      clearTrees(t => inRect(t, { ...S0, w: S0.w + 2 * t.r + 6, h: S0.h + 2 * t.r + 6 }) || dist(t, B) < 18 + t.r || segDist(t, TR.a, TR.b) < t.r + 7);
      h.bunkers = h.bunkers.filter(b2 => !inRect(b2, { ...S0, w: S0.w + 26, h: S0.h + 26 }) && dist(b2, B) > 20 && segDist(b2, TR.a, TR.b) > 12);
    } else if (theme === 'pirate') {
      h.water = [];
      const fi = pointAtYards(h, Math.min(210, h.length - 140)); // always a mid-iron from the green island
      const isl = [{ x: T0.x, y: T0.y - 6, rx: 36, ry: 26, rot: 0, tee: true },
        { x: fi.x, y: fi.y, rx: 58, ry: 46, rot: Math.atan2(u1.y, u1.x) },
        { x: h.green.x, y: h.green.y, rx: h.GR + 32, ry: h.GR + 28, rot: 0 }];
      h.wild.islands = isl;
      const ug = unit(fi, h.green), ng = left(ug), mid = along(fi, h.green, 0.5), sd = r() < 0.5 ? 1 : -1;
      // two pirate ships, broadside to broadside across the line to the green, trading fire
      const sa = Math.atan2(ug.y, ug.x), gap = 26 + r() * 8;
      h.wild.ships = [-1, 1].map(k => ({ x: mid.x + ng.x * k * gap, y: mid.y + ng.y * k * gap, w: 46, h: 13, a: sa, side: k }));
      h.wild.wreck = { x: mid.x - ng.x * sd * 70 - ug.x * 30, y: mid.y - ng.y * sd * 70 - ug.y * 30, a: sa + 0.8 };
      h.wild.rocks = [0, 1, 2, 3, 4, 5, 6].map(() => { const a2 = r() * Math.PI * 2, d2 = 70 + r() * 70; return { x: clamp(mid.x + Math.cos(a2) * d2, 20 - XM, W + XM - 20), y: clamp(mid.y + Math.sin(a2) * d2 * 1.4, 50, H - 50) }; })
        .filter(q => !isl.some(e => inEllipse(q, { ...e, rx: e.rx + 18, ry: e.ry + 18 })));
      h.wild.sandbar = { a: along(fi, h.green, 0.3), b: along(fi, h.green, 0.78), w: 5, side: -sd };
      const sb = h.wild.sandbar; const off = { x: ng.x * -sd * 26, y: ng.y * -sd * 26 };
      sb.a = { x: sb.a.x + off.x, y: sb.a.y + off.y }; sb.b = { x: sb.b.x + off.x, y: sb.b.y + off.y };
      h.wild.treasure = { x: h.cup.x, y: h.cup.y }; // X marks the hole
      const inIsl = p => isl.some(e => inEllipse(p, { ...e, rx: e.rx - 4, ry: e.ry - 4 }));
      h.trees = h.trees.filter(t => inIsl(t) && fairDist(h, t) > h.hw + t.r && dist(t, h.green) > h.GR + 6);
      h.bunkers = h.bunkers.filter(b2 => inIsl(b2));
    } else if (theme === 'park') {
      h.water = [];
      const side = r() < 0.5 ? 1 : -1, leg2 = h.pts[2], u2 = unit(B1, leg2), n2 = left(u2);
      // the roller coaster: a loop over the second shot, the platform at the end nearest the green
      const cc = along(B1, leg2, 0.45);
      const C = { x: cc.x + n2.x * side * 46, y: cc.y + n2.y * side * 46, rx: 62, ry: 40, a: Math.atan2(u2.y, u2.x), ph: r(), span: 0.36 };
      C.x = clamp(C.x, 70 - XM, W + XM - 70); C.y = clamp(C.y, 60, H - 60);
      let best = 0, bd = 1e9; for (let k = 0; k < 64; k++) { const q = coasterPt(C, k / 64 * Math.PI * 2), d2 = dist(q, h.green); if (d2 < bd) { bd = d2; best = k / 64 * Math.PI * 2; } }
      C.stop = best;
      C.exit = (() => { const st = coasterPt(C, best); let b2 = st, bb = 1e9; for (let d = h.length * 0.55; d <= h.length - 30; d += 4) { const f = pointAtYards(h, d), dd = dist(f, st); if (dd < bb) { bb = dd; b2 = f; } } return b2; })();
      h.wild.coaster = C;
      // bumper cars beside the driving zone: land in the arena and get bumped
      const bc = along(T0, B1, Math.min(0.9, 205 / l1));
      const A = { x: bc.x + n1.x * -side * (h.hw + 22), y: bc.y + n1.y * -side * (h.hw + 22), w: 36, h: 26, a: Math.atan2(u1.y, u1.x) };
      const fwd = r() < 0.6; A.fwd = fwd;
      A.to = fwd ? pointAtYards(h, Math.min(h.length - 70, 240)) : { x: A.x + n1.x * side * (h.hw + 26), y: A.y + n1.y * side * (h.hw + 26) };
      h.wild.bumpers = A;
      // the big wheel: solid, short of the green on the far side
      const gl = h.pts[h.pts.length - 2], ug = unit(gl, h.green), ng = left(ug), wp = along(gl, h.green, 0.62);
      h.wild.wheel = { x: wp.x - ng.x * side * (h.hw + 6), y: wp.y - ng.y * side * (h.hw + 6), w: 26, h: 26, a: 0 };
      // hook-a-duck pond beside the green (a water hazard)
      h.water.push({ x: h.green.x + ng.x * side * (h.GR + 26), y: h.green.y + ng.y * side * (h.GR + 26), rx: 18, ry: 12, rot: 0, ducks: true });
      // the golden ticket: a gold star on the approach. Land on it for 2 Birdies (official rounds)
      h.wild.ticket = { ...pointAtYards(h, Math.max(150, h.length - 115)), r: 6 };
      h.wild.monorail = { inset: 14, ph: r() }; // round the outside of the park
      const sa = { x: h.tee.x - n1.x * side * 40, y: h.tee.y - n1.y * side * 40 }, sb2 = { x: h.green.x - ng.x * side * (h.GR + 54), y: h.green.y - ng.y * side * (h.GR + 54) };
      h.wild.skyride = { a: inWorldEdge(sa), b: inWorldEdge(sb2), ph: r() }; // the sky ride, tee end to green end
      const WH = h.wild.wheel, P0 = h.water[0];
      clearTrees(t => inRect(t, { ...A, w: A.w + 2 * t.r + 6, h: A.h + 2 * t.r + 6 }) || inRect(t, { ...WH, w: WH.w + 2 * t.r + 8, h: WH.h + 2 * t.r + 8 }) || inEllipse(t, { ...P0, rx: P0.rx + t.r + 4, ry: P0.ry + t.r + 4 }) || Math.abs(Math.hypot((t.x - C.x), (t.y - C.y)) - (C.rx + C.ry) / 2) < C.rx - C.ry + t.r + 6);
      h.bunkers = h.bunkers.filter(b2 => !inRect(b2, { ...A, w: A.w + 26, h: A.h + 26 }) && !inRect(b2, { ...WH, w: WH.w + 24, h: WH.h + 24 }) && dist(b2, h.wild.ticket) > 16 && !inEllipse(b2, { ...P0, rx: P0.rx + 10, ry: P0.ry + 10 }));
    } else if (theme === 'splash') {
      h.water = [];
      const side = r() < 0.5 ? 1 : -1, b1 = h.pts[1], b2 = h.pts[2];
      // the lazy river across the second shot: floats you downstream to the exit steps (no penalty)
      const rc = along(b1, b2, 0.4), rot = Math.atan2(b2.y - b1.y, b2.x - b1.x) + Math.PI / 2;
      const R = { x: rc.x, y: rc.y, rx: h.hw + 80, ry: 9, rot, creek: true, river: true };
      const ax = { x: Math.cos(rot), y: Math.sin(rot) }, ud = unit(b1, b2);
      // the exit steps: on the green side of the river, at the downstream end, just off the fairway
      R.exit = (() => { const dn = { x: rc.x + ax.x * side * (h.hw + 6) + ud.x * 16, y: rc.y + ax.y * side * (h.hw + 6) + ud.y * 16 }; return dn; })();
      R.side = side;
      h.wild.river = R;
      // the water slide: a tower beside the driving zone; land on its top deck and shoot down towards the green
      const sp = along(T0, B1, Math.min(0.86, 195 / l1));
      const S1 = { x: sp.x + n1.x * side * (h.hw + 14), y: sp.y + n1.y * side * (h.hw + 14), r: 7 };
      S1.to = pointAtYards(h, Math.min(h.length - 35, Math.max(240, h.length - 70)));
      // the slide's curve, for the ride and the drawing
      S1.path = []; for (let k = 0; k <= 24; k++) { const f = k / 24, q = { x: S1.x + (S1.to.x - S1.x) * f, y: S1.y + (S1.to.y - S1.y) * f }, nn = left(unit(S1, S1.to)); S1.path.push({ x: q.x + nn.x * Math.sin(f * Math.PI * 2.5) * 18 * (1 - f), y: q.y + nn.y * Math.sin(f * Math.PI * 2.5) * 18 * (1 - f) }); }
      h.wild.slide = S1;
      // the wave pool by the green: swells on odd strokes, drains on even ones
      const gl = h.pts[h.pts.length - 2], ug = unit(gl, h.green), ng = left(ug);
      h.wild.pool = { x: h.green.x + ng.x * side * (h.GR + 48), y: h.green.y + ng.y * side * (h.GR + 48), rx: 30, ry: 22, rot: Math.atan2(ug.y, ug.x) };
      // a giant inflatable duck on the approach: solid
      let dp = pointAtYards(h, h.length - 72); // clear of the lazy river
      for (let d = h.length - 60; d >= h.length - 110; d -= 5) { const q = pointAtYards(h, d); if (!inEllipse(q, { ...R, rx: R.rx + 20, ry: R.ry + 22 })) { dp = q; break; } }
      h.wild.duck = { x: dp.x - ng.x * side * (h.hw * 0.6), y: dp.y - ng.y * side * (h.hw * 0.6), w: 18, h: 14, a: Math.atan2(ug.y, ug.x) };
      // water cannons either side of the driving zone, firing across it in turn
      const clearOfRiver = d => { const p0 = pointAtYards(h, d), p1 = pointAtYards(h, d + 4), nn = left(unit(p0, p1)); for (let k = -1; k <= 1; k += 0.1) { const q = { x: p0.x + nn.x * k * (h.hw + 16), y: p0.y + nn.y * k * (h.hw + 16) }; if (inEllipse(q, { ...R, rx: R.rx + 10, ry: R.ry + 24 })) return false; } return true; };
      let cd = [h.length - 150, h.length - 175, 175, 200, 225, 250, h.length - 125].map(d => Math.max(150, Math.min(h.length - 90, d))).find(clearOfRiver) || Math.max(170, Math.min(250, h.length - 150));
      const cp = pointAtYards(h, cd), cq = pointAtYards(h, cd + 4), cu = unit(cp, cq), cn = left(cu);
      h.wild.cannons = { a: { x: cp.x + cn.x * (h.hw + 16), y: cp.y + cn.y * (h.hw + 16) }, b: { x: cp.x - cn.x * (h.hw + 16), y: cp.y - cn.y * (h.hw + 16) }, w: 8, fw: cu, ph: r() };
      // floor jets: land on one and it fires the ball somewhere random
      h.wild.jets = [];
      for (const [d, off] of [[cd - 40, 0.2], [cd + 30, -(h.hw + 10) / h.hw], [h.length - 105, (h.hw + 12) / h.hw]]) {
        const q = pointAtYards(h, Math.max(80, Math.min(h.length - 50, d))), q2 = pointAtYards(h, Math.max(84, Math.min(h.length - 46, d + 4))), nn = left(unit(q, q2));
        h.wild.jets.push({ x: q.x + nn.x * off * h.hw, y: q.y + nn.y * off * h.hw, r: 5 });
      }
      // the lifeguard's tower by the wave pool
      const PLc = h.wild.pool; h.wild.guard = { x: PLc.x + ng.x * side * (PLc.rx * 1.3 + 14), y: PLc.y + ng.y * side * (PLc.rx * 1.3 + 14) };
      h.wild.flume = { inset: 16, ph: r() }; // the big flume runs round the edge of the park
      const DK = h.wild.duck, PL = h.wild.pool;
      clearTrees(t => inEllipse(t, { ...R, rx: R.rx + 6, ry: R.ry + t.r + 6 }) || dist(t, S1) < 14 + t.r || segDist(t, S1, S1.to) < t.r + 8 || inRect(t, { ...DK, w: DK.w + 2 * t.r + 6, h: DK.h + 2 * t.r + 6 }) || inEllipse(t, { ...PL, rx: PL.rx * 1.3 + t.r + 6, ry: PL.ry * 1.3 + t.r + 6 }));
      h.bunkers = h.bunkers.filter(b3 => !inEllipse(b3, { ...R, rx: R.rx + 12, ry: R.ry + 12 }) && dist(b3, S1) > 16 && !inRect(b3, { ...DK, w: DK.w + 20, h: DK.h + 20 }) && !inEllipse(b3, { ...PL, rx: PL.rx * 1.3 + 10, ry: PL.ry * 1.3 + 10 }) && !h.wild.jets.some(j => dist(j, b3) < 14) && segDist(b3, h.wild.cannons.a, h.wild.cannons.b) > 12);
      clearTrees(t => h.wild.jets.some(j => dist(j, t) < 10 + t.r) || segDist(t, h.wild.cannons.a, h.wild.cannons.b) < t.r + 10 || dist(t, h.wild.guard) < t.r + 10);
    } else if (theme === 'mountain') {
      h.water = [];
      h.wind = { ang: r() * Math.PI * 2, mph: 10 + Math.floor(r() * 7) };
      const side = r() < 0.5 ? 1 : -1;
      // the frozen lake: on the line of the second shot, playable, but it runs like glass
      const lk = pointAtYards(h, Math.min(h.length - 170, l1 + 60)), lk2 = pointAtYards(h, Math.min(h.length - 166, l1 + 64));
      h.wild.ice = { x: lk.x, y: lk.y, rx: h.hw + 10, ry: 22, rot: Math.atan2(lk2.y - lk.y, lk2.x - lk.x) + Math.PI / 2 };
      // the crevasse across the fairway short of the green (a long way down: plays as water)
      const cv0 = pointAtYards(h, h.length - 95), cv1 = pointAtYards(h, h.length - 91);
      h.water.push({ x: cv0.x, y: cv0.y, rx: h.hw + 60, ry: 6, rot: Math.atan2(cv1.y - cv0.y, cv1.x - cv0.x) + Math.PI / 2, creek: true, crevasse: true });
      // mountain lions prowling loops either side of the driving zone and the approach
      h.wild.lions = [];
      for (const [d, sd2] of [[Math.min(240, l1 - 10), side], [h.length - 150, -side]]) {
        const q = pointAtYards(h, d), q2 = pointAtYards(h, d + 4), nn = left(unit(q, q2));
        h.wild.lions.push({ x: q.x + nn.x * sd2 * (h.hw + 4), y: q.y + nn.y * sd2 * (h.hw + 4), rx: 16, ry: 10, sp: 0.55 + r() * 0.2, ph: r() * 6.28 });
      }
      h.wild.peaks = []; for (let k = 0; k < 9; k++) h.wild.peaks.push({ x: rr(r, -XM + 10, W + XM - 10), y: rr(r, 20, H - 20), s: 0.8 + r() * 0.8 });
      h.wild.peaks = h.wild.peaks.filter(q => fairDist(h, q) > h.hw + 60 && dist(q, h.green) > h.GR + 60 && dist(q, h.tee) > 50);
      const ICE = h.wild.ice, CV = h.water[0];
      clearTrees(t => inEllipse(t, { ...ICE, rx: ICE.rx + t.r + 4, ry: ICE.ry + t.r + 4 }) || inEllipse(t, { ...CV, rx: CV.rx + 6, ry: CV.ry + t.r + 6 }) || h.wild.peaks.some(q => dist(q, t) < 30 * q.s));
      h.bunkers = h.bunkers.filter(b3 => !inEllipse(b3, { ...ICE, rx: ICE.rx + 12, ry: ICE.ry + 12 }) && !inEllipse(b3, { ...CV, rx: CV.rx + 12, ry: CV.ry + 12 }));
    } else if (theme === 'northpole') {
      h.water = [];
      const side = r() < 0.5 ? 1 : -1, fn = d => { const q = pointAtYards(h, d), q2 = pointAtYards(h, d + 4); return { q, u: unit(q, q2), n: left(unit(q, q2)) }; };
      // the toy-factory conveyor across the driving zone: to the chute (on down the fairway) or the reject bin (deep snow)
      const cd = Math.min(225, l1 - 8), C0 = fn(cd), half = h.hw + 30;
      const cv = { x: C0.q.x, y: C0.q.y, w: half * 2, h: 12, a: Math.atan2(C0.n.y, C0.n.x) };
      cv.chute = inWorld({ x: C0.q.x + C0.n.x * side * half, y: C0.q.y + C0.n.y * side * half });
      cv.bin = inWorld({ x: C0.q.x - C0.n.x * side * half, y: C0.q.y - C0.n.y * side * half });
      cv.out = pointAtYards(h, Math.min(h.length - 90, cd + 60)); // where the chute drops you
      cv.reject = inWorld({ x: cv.bin.x - C0.n.x * side * 12, y: cv.bin.y - C0.n.y * side * 12 });
      cv.ph = r() * 2;
      h.wild.conveyor = cv;
      // three cottages with chimneys: land on a roof and you come out of a random fireplace
      // three cottages: each chimney leads somewhere fixed. Only the grotto (the middle one) goes into the snow globe.
      const cot = [[70, side, 'halfway'], [Math.min(h.length - 105, cd + 55), -side, 'globe'], [h.length - 70, side, 'tee']].map(([d, sg, goes]) => {
        const F = fn(d), off = h.hw + 26; return { x: F.q.x + F.n.x * sg * off, y: F.q.y + F.n.y * sg * off, w: 26, h: 20, a: Math.atan2(F.u.y, F.u.x), door: pointAtYards(h, d), goes };
      });
      cot[1].grotto = true;
      h.wild.cottages = cot;
      // reindeer wandering loops across the fairway
      h.wild.deer = [[Math.min(cd - 35, 185)], [Math.min(h.length - 100, cd + 80)]].map(([d]) => { const F = fn(d); return { x: F.q.x, y: F.q.y, rx: h.hw + 8, ry: 9, sp: 0.42 + r() * 0.12, ph: r() * 6.28 }; });
      // Santa's sleigh: across the sky over the second shot when the clock strikes
      const sd0 = fn(Math.min(h.length - 80, cd + 90)), span = h.hw + 90;
      h.wild.sleigh = { a: inWorld({ x: sd0.q.x - sd0.n.x * span, y: sd0.q.y - sd0.n.y * span }), b: inWorld({ x: sd0.q.x + sd0.n.x * span, y: sd0.q.y + sd0.n.y * span }), ph: r() };
      // the clock tower by the tee counts down to the sleigh
      const tq = fn(30); h.wild.clock = inWorld({ x: tq.q.x - tq.n.x * side * (h.hw + 30), y: tq.q.y - tq.n.y * side * (h.hw + 30) });
      const GL = h.GR + GLOBE_PAD + ICE_RING;
      clearTrees(t => inRect(t, { ...cv, w: cv.w + 2 * t.r + 6, h: cv.h + 2 * t.r + 8 }) || cot.some(c => inRect(t, { ...c, w: c.w + 2 * t.r + 8, h: c.h + 2 * t.r + 8 })) || dist(t, h.wild.clock) < t.r + 12 || dist(t, h.green) < GL + t.r + 6);
      h.bunkers = h.bunkers.filter(b3 => !inRect(b3, { ...cv, w: cv.w + 20, h: cv.h + 20 }) && !cot.some(c => inRect(b3, { ...c, w: c.w + 20, h: c.h + 20 })) && dist(b3, h.green) > GL + 10);
    } else if (theme === 'space') {
      h.water = []; h.wind = { ang: 0, mph: 0 }; // no atmosphere
      const side = r() < 0.5 ? 1 : -1, fn = d => { const q = pointAtYards(h, d), q2 = pointAtYards(h, d + 4); return { q, u: unit(q, q2), n: left(unit(q, q2)) }; };
      let edge = h.length; while (edge > 120 && dist(pointAtYards(h, edge), h.green) < VOID_R + 14) edge -= 2; // where the asteroid ends (straight-line distance to the flag)
      h.wild.edge = pointAtYards(h, edge - 4);
      // low-gravity rings on the asteroid: land in one and the ball floats on (careful near the edge)
      h.wild.rings = [175, Math.min(edge - 60, l1 + 40)].map((d, i) => { const F = fn(d); return { x: F.q.x + F.n.x * (i % 2 ? -1 : 1) * h.hw * 0.35, y: F.q.y + F.n.y * (i % 2 ? -1 : 1) * h.hw * 0.35, r: 9 }; });
      // the asteroid belt drifting across the second shot
      const bd = fn(Math.min(edge - 35, l1 + 15)), bs = h.hw + 50;
      const ba = inWorld({ x: bd.q.x - bd.n.x * bs, y: bd.q.y - bd.n.y * bs }), bb = inWorld({ x: bd.q.x + bd.n.x * bs, y: bd.q.y + bd.n.y * bs });
      h.wild.belt = { a: ba, b: bb, len: dist(ba, bb), sp: 9 + r() * 3, rocks: [0, 0.27, 0.51, 0.78].map((o, i) => ({ o: o + r() * 0.05, r: 5 + (i % 2) * 2 })) };
      // the black hole just off the end of the asteroid: skim the edge and it slingshots you onto the platform; fall in and you come out on the platform or back at the launch pad
      const hd = fn(h.length - 175), hoff = h.hw + 22;
      h.wild.hole = { ...inWorld({ x: hd.q.x + hd.n.x * side * hoff, y: hd.q.y + hd.n.y * side * hoff }), core: 9, ring: 26 };
      const gTo = (from, pad) => { const u = unit(h.green, from); return { x: h.green.x + u.x * pad, y: h.green.y + u.y * pad }; };
      h.wild.hole.fling = gTo(h.wild.hole, h.GR - 4);
      h.wild.hole.exits = [gTo(h.wild.hole, h.GR * 0.5), pointAtYards(h, 90)];
      // Saturn: land on its rings and ride them round; off on the green side you roll onto the platform, off on the far side you're back on the asteroid
      const sd = fn(h.length - 105), soff = h.hw + 30;
      const SAT = { ...inWorld({ x: sd.q.x - sd.n.x * side * soff, y: sd.q.y - sd.n.y * side * soff }), body: 9, rx: 40, ry: 21, tilt: -0.35 + r() * 0.2 };
      SAT.toGreen = gTo(SAT, h.GR + 6); SAT.toBack = { ...h.wild.edge };
      h.wild.saturn = SAT;
      // the wormhole: in on the asteroid by the driving zone, out on the platform
      const wd = fn(Math.min(225, l1 - 15));
      h.wild.worm = { a: { ...inWorld({ x: wd.q.x - wd.n.x * side * (h.hw + 22), y: wd.q.y - wd.n.y * side * (h.hw + 22) }), r: 5, ph: r() * 6.28 } };
      h.wild.worm.out = gTo(h.wild.worm.a, h.GR + 7); h.wild.worm.b = gTo(h.wild.worm.a, h.GR + 12);
      h.wild.planet = { x: rr(r, 40, W - 40), ph: r() };
      h.wild.ufos = [0, 1, 2].map(i => ({ cx: rr(r, 40, W - 40), cy: rr(r, 90, H - 120), ax: 80 + r() * 80, ay: 50 + r() * 60, sp: 0.18 + r() * 0.15, ph: r() * 6.28, col: ['#69f0ae', '#ff4081', '#40c4ff'][i] }));
      h.trees = h.trees.filter(t => r() < 0.5 && fairDist(h, t) <= h.hw + LAND_W - 8 && dist(t, h.green) > VOID_R + 6);
      const HB = h.wild.hole, WA = h.wild.worm.a;
      clearTrees(t => dist(t, WA) < 12 + t.r || segDist(t, ba, bb) < t.r + 8 || h.wild.rings.some(g => dist(g, t) < g.r + t.r + 4));
      h.bunkers = h.bunkers.filter(b3 => dist(b3, WA) > 16 && !h.wild.rings.some(g => dist(g, b3) < g.r + 12) && segDist(b3, ba, bb) > 10 && dist(b3, h.green) > VOID_R + 10 && fairDist(h, b3) < h.hw + 30);
      void HB;
    } else if (theme === 'arcade') {
      h.water = [];
      const side = r() < 0.5 ? 1 : -1;
      // pinball bumpers round the driving zone: solid, and they fire the ball away
      const bd = Math.min(225, l1 - 5);
      h.wild.bumpers3 = [[bd - 25, 1], [bd, -1], [bd + 22, 1]].map(([d, sg]) => { const q = pointAtYards(h, d), q2 = pointAtYards(h, d + 4), nn = left(unit(q, q2)); return { x: q.x + nn.x * sg * side * (h.hw + 2), y: q.y + nn.y * sg * side * (h.hw + 2), r: 7, w: 12, h: 12, a: 0 }; });
      // the Gobbler: roams back and forth across the fairway on the second shot
      const gp = pointAtYards(h, Math.min(h.length - 110, l1 + 70)), gp2 = pointAtYards(h, Math.min(h.length - 106, l1 + 74)), gn = left(unit(gp, gp2));
      const G = { a: inWorld({ x: gp.x + gn.x * (h.hw + 40), y: gp.y + gn.y * (h.hw + 40) }), b: inWorld({ x: gp.x - gn.x * (h.hw + 40), y: gp.y - gn.y * (h.hw + 40) }), ph: r() * 2 };
      // where it spits you out: one great, one fine, one awkward
      G.spits = [pointAtYards(h, h.length - 40), pointAtYards(h, Math.min(h.length - 60, l1 + 40)), (() => { const q = pointAtYards(h, l1 + 30); return inWorld({ x: q.x + gn.x * side * (h.hw + 22), y: q.y + gn.y * side * (h.hw + 22) }); })()];
      h.wild.gobbler = G;
      // the claw machine beside the green: land in it and it drops you on the green
      const gl = h.pts[h.pts.length - 2], ug = unit(gl, h.green), ng = left(ug);
      h.wild.claw = { x: h.green.x + ng.x * side * (h.GR + 20), y: h.green.y + ng.y * side * (h.GR + 20), w: 20, h: 16, a: Math.atan2(ug.y, ug.x) };
      h.wild.coin = { ...pointAtYards(h, Math.max(150, h.length - 120)), r: 6 };
      // the grabber: a gantry claw that roams the course; land under it and it carries you back to the tee
      const gq = [pointAtYards(h, 150), pointAtYards(h, Math.min(h.length - 70, l1 + 20)), pointAtYards(h, h.length - 60)];
      const gpth = [], gn2 = left(unit(h.tee, h.green));
      gq.forEach((q, i) => { const sg = i % 2 ? 1 : -1; gpth.push(inWorld({ x: q.x + gn2.x * sg * (h.hw + 6), y: q.y + gn2.y * sg * (h.hw + 6) }), inWorld({ x: q.x - gn2.x * sg * (h.hw + 6), y: q.y - gn2.y * sg * (h.hw + 6) })); });
      h.wild.grabber = { pts: gpth, ph: r() };
      const CL = h.wild.claw;
      clearTrees(t => h.wild.bumpers3.some(b => dist(b, t) < 14 + t.r) || inRect(t, { ...CL, w: CL.w + 2 * t.r + 8, h: CL.h + 2 * t.r + 8 }) || segDist(t, G.a, G.b) < t.r + 10);
      h.bunkers = h.bunkers.filter(b3 => !h.wild.bumpers3.some(b => dist(b, b3) < 18) && !inRect(b3, { ...CL, w: CL.w + 20, h: CL.h + 20 }) && dist(b3, h.wild.coin) > 16);
    } else {
      // volcano: a lava river over the second shot, the obsidian strip, the geyser, the rumbling green
      h.water = [];
      const b1 = h.pts[1], b2 = h.pts[2], c = along(b1, b2, 0.5);
      h.water.push({ x: c.x, y: c.y, rx: h.hw + 70, ry: 8, rot: Math.atan2(b2.y - b1.y, b2.x - b1.x) + Math.PI / 2, creek: true, lava: true });
      h.wild.obsidian = { a: pointAtYards(h, 150), b: pointAtYards(h, Math.min(l1 - 4, 245)), w: 5 };
      const side = r() < 0.5 ? 1 : -1, gp = along(T0, B1, Math.min(0.85, 190 / l1));
      const G0 = { x: gp.x + n1.x * side * (h.hw + 13), y: gp.y + n1.y * side * (h.hw + 13), r: 5 };
      G0.to = pointAtYards(h, Math.min(h.length - 60, 190 + 75));
      h.wild.geyser = G0;
      const ug = unit(h.pts[h.pts.length - 2], h.green);
      h.wild.cone = { x: clamp(h.green.x + ug.x * (h.GR + 46) + left(ug).x * 30, 30 - XM, W + XM - 30), y: clamp(h.green.y + ug.y * (h.GR + 46) + left(ug).y * 30, 40, H - 40) };
      h.wild.rumble = r() * Math.PI * 2;
      const lava = h.water[0];
      clearTrees(t => dist(t, G0) < 12 + t.r || dist(t, h.wild.cone) < 40 + t.r || inEllipse(t, { ...lava, rx: lava.rx + 6, ry: lava.ry + 6 }) || lavaField(h, t) || fairDist(h, t) > h.hw + LAVA_MARGIN - t.r - 2);
      h.bunkers = h.bunkers.filter(b3 => !inEllipse(b3, { ...lava, rx: lava.rx + 12, ry: lava.ry + 12 }) && dist(b3, G0) > 14);
    }
    // scenery, placed clear of play (decoration only, apart from the lava it sits in)
    const deco = [], free = (q, m) => fairDist(h, q) > h.hw + m && dist(q, h.green) > h.GR + m + 4 && dist(q, h.tee) > 24
      && !(h.wild.saloon && inRect(q, { ...h.wild.saloon, w: h.wild.saloon.w + 24, h: h.wild.saloon.h + 24 }))
      && !(h.wild.train && segDist(q, h.wild.train.a, h.wild.train.b) < 14) && !h.trees.some(t => dist(t, q) < t.r + 8)
      && !(h.wild.coaster && Math.abs(Math.hypot(q.x - h.wild.coaster.x, q.y - h.wild.coaster.y) - 44) < 34) && !(h.wild.bumpers && inRect(q, { ...h.wild.bumpers, w: 60, h: 50 }))
      && !(h.wild.wheel && dist(q, h.wild.wheel) < 34) && !(h.wild.river && inEllipse(q, { ...h.wild.river, rx: h.wild.river.rx + 10, ry: 24 }))
      && !(h.wild.slide && (dist(q, h.wild.slide) < 22 || h.wild.slide.path.some(p => dist(p, q) < 16))) && !(h.wild.pool && dist(q, h.wild.pool) < 52)
      && !(h.wild.duck && dist(q, h.wild.duck) < 24) && !h.water.some(w => inEllipse(q, { ...w, rx: w.rx + 12, ry: w.ry + 12 }))
      && !(h.wild.cannons && segDist(q, h.wild.cannons.a, h.wild.cannons.b) < 18) && !(h.wild.jets && h.wild.jets.some(j => dist(j, q) < 14)) && !(h.wild.guard && dist(q, h.wild.guard) < 18)
      && !(h.wild.ice && inEllipse(q, { ...h.wild.ice, rx: h.wild.ice.rx + 10, ry: h.wild.ice.ry + 10 })) && !(h.wild.lions && h.wild.lions.some(L => dist(L, q) < 26)) && !(h.wild.peaks && h.wild.peaks.some(p2 => dist(p2, q) < 30 * p2.s))
      && !(h.wild.bumpers3 && h.wild.bumpers3.some(b => dist(b, q) < 18)) && !(h.wild.gobbler && segDist(q, h.wild.gobbler.a, h.wild.gobbler.b) < 16) && !(h.wild.claw && dist(q, h.wild.claw) < 26) && !(h.wild.coin && dist(q, h.wild.coin) < 14) && !(h.wild.grabber && h.wild.grabber.pts.some((p2, i, A) => segDist(q, p2, A[(i + 1) % A.length]) < 12))
      && !(h.wild.conveyor && inRect(q, { ...h.wild.conveyor, w: h.wild.conveyor.w + 30, h: 30 })) && !(h.wild.cottages && h.wild.cottages.some(c => dist(c, q) < 24)) && !(h.wild.clock && dist(q, h.wild.clock) < 18)
      && !(h.wild.hole && dist(q, h.wild.hole) < h.wild.hole.ring + 14) && !(h.wild.saturn && dist(q, h.wild.saturn) < 46) && !(h.wild.theme === 'northpole' && dist(q, h.green) < h.GR + 40) && !(h.wild.worm && (dist(q, h.wild.worm.a) < 16 || dist(q, h.wild.worm.b) < 16)) && !(h.wild.belt && segDist(q, h.wild.belt.a, h.wild.belt.b) < 14) && !(h.wild.rings && h.wild.rings.some(g => dist(g, q) < 18))
      && !((h.wild.monorail || h.wild.flume) && (q.x < 26 - XM || q.x > W + XM - 26 || q.y < 34 || q.y > H - 34)) && !(h.wild.skyride && segDist(q, h.wild.skyride.a, h.wild.skyride.b) < 10)
      && q.x > 14 - XM && q.x < W + XM - 14 && q.y > 70 && q.y < H - 40;
    const kinds = theme === 'west' ? ['mesa', 'mesa', 'mesa', 'tower', 'wagon', 'wagon', 'skull', 'skull', 'fence', 'fence', 'fence', 'barrel', 'barrel', 'cart', 'tower']
      : theme === 'pirate' ? ['chest', 'barrel', 'flagpole', 'crate', 'barrel', 'crate']
      : theme === 'park' ? ['carousel', 'carousel', 'teacups', 'teacups', 'tent', 'tent', 'tent', 'tent', 'stall', 'stall', 'stall', 'stall', 'stall', 'balloons', 'balloons', 'balloons', 'balloons', 'lights', 'lights', 'lights', 'lights', 'bench', 'bench', 'bench', 'bench']
      : theme === 'splash' ? ['surf', 'pool', 'pool', 'splashpad', 'splashpad', 'lifeguard', 'lounger', 'lounger', 'lounger', 'lounger', 'lounger', 'lounger', 'lounger', 'lounger', 'parasol', 'parasol', 'parasol', 'parasol', 'parasol', 'parasol', 'ring', 'ring', 'ring', 'ring']
      : theme === 'mountain' ? ['chalet', 'lift', 'boulder', 'boulder', 'boulder', 'flagx', 'flagx', 'snowman', 'sledge', 'boulder', 'cairn', 'cairn', 'skis', 'skis']
      : theme === 'arcade' ? ['score', 'racer', 'racer', 'racer', 'cabinet', 'cabinet', 'cabinet', 'cabinet', 'cabinet', 'cabinet', 'cabinet', 'cabinet', 'cabinet', 'cabinet', 'neon', 'neon', 'neon', 'neon', 'neon', 'tokens', 'tokens', 'tokens', 'joystick', 'joystick', 'joystick', 'prize', 'prize', 'prize']
      : theme === 'northpole' ? ['workshop', 'workshop', 'stable', 'gingerbread', 'gingerbread', 'igloo', 'igloo', 'bigtree', 'pole', 'market', 'market', 'market', 'bear', 'bear', 'xtree', 'xtree', 'xtree', 'xtree', 'xtree', 'xtree', 'snowman', 'snowman', 'snowman', 'snowman', 'presents', 'presents', 'presents', 'presents', 'presents', 'presents', 'bauble', 'bauble', 'bauble', 'candy', 'candy', 'candy', 'candy', 'candy', 'lamp', 'lamp', 'lamp', 'lamp', 'lamp', 'lamp', 'sledge', 'sledge', 'elf', 'elf', 'elf', 'elf', 'elf', 'elf', 'stocking', 'stocking', 'workshop', 'workshop', 'stable', 'gingerbread', 'gingerbread', 'igloo', 'igloo', 'bigtree', 'pole', 'market', 'market', 'market', 'bear', 'bear', 'xtree', 'xtree', 'xtree', 'xtree', 'xtree', 'xtree', 'snowman', 'snowman', 'snowman', 'snowman', 'presents', 'presents', 'presents', 'presents', 'presents', 'presents', 'bauble', 'bauble', 'bauble', 'candy', 'candy', 'candy', 'candy', 'candy', 'lamp', 'lamp', 'lamp', 'lamp', 'lamp', 'lamp', 'sledge', 'sledge', 'elf', 'elf', 'elf', 'elf', 'elf', 'elf', 'stocking', 'stocking']
      : theme === 'space' ? ['base', 'rocket', 'dish', 'dish', 'module', 'astro', 'astro', 'astro', 'rover', 'rover', 'satellite', 'satellite', 'alien', 'alien', 'alien', 'alien', 'crater', 'crater', 'crater', 'crater', 'crater', 'crater', 'beacon', 'beacon', 'beacon', 'antenna', 'antenna', 'moonrock', 'moonrock', 'moonrock', 'flagx']
      : ['rock', 'rock', 'rock', 'vent', 'vent', 'rock', 'vent', 'rock'];
    if (theme === 'park' || theme === 'splash' || theme === 'arcade' || theme === 'northpole') { // fewer woods: the space is the attractions'
      h.trees = h.trees.filter(() => r() < 0.45);
    }
    for (const kind of kinds) for (let k = 0; k < (theme === 'northpole' || theme === 'space' ? 80 : 40); k++) {
      let q;
      if (theme === 'pirate') { const e = h.wild.islands[1 + (k % 2)], a2 = r() * Math.PI * 2; q = { x: e.x + Math.cos(a2) * (e.rx - 4), y: e.y + Math.sin(a2) * (e.ry - 4) }; if (fairDist(h, q) < h.hw + 4 || dist(q, h.green) < h.GR + 3) continue; }
      else q = { x: rr(r, -XM + 20, W + XM - 20), y: rr(r, 80, H - 50) };
      if (theme === 'space' && !['satellite'].includes(kind) && (fairDist(h, q) > h.hw + LAND_W - 6 || dist(q, h.green) < VOID_R + 4)) continue; // on the asteroid
      if (theme !== 'pirate' && !free(q, kind === 'mesa' || kind === 'carousel' || kind === 'pool' || kind === 'surf' || kind === 'chalet' || kind === 'workshop' || kind === 'module' ? 34 : kind === 'teacups' || kind === 'splashpad' || kind === 'lift' || kind === 'score' || kind === 'racer' || kind === 'dish' ? 26 : 16)) continue;
      if (deco.some(d => dist(d, q) < (theme === 'pirate' ? 14 : theme === 'northpole' || theme === 'space' ? 16 : theme === 'park' || theme === 'splash' || theme === 'arcade' || theme === 'mountain' ? 20 : 26))) continue;
      deco.push({ kind, x: q.x, y: q.y, a: r() * Math.PI * 2 }); break;
    }
    h.wild.decor = deco;
    if (theme === 'west') { // horses galloping loops out in the scrub
      h.wild.horses = [];
      for (let k = 0; k < 60 && h.wild.horses.length < 4; k++) {
        const c = { x: rr(r, -XM + 40, W + XM - 40), y: rr(r, 110, H - 80) }, R = { x: 22 + r() * 18, y: 14 + r() * 12 };
        let ok = true; for (let a2 = 0; a2 < 6.28; a2 += 0.4) if (!free({ x: c.x + Math.cos(a2) * R.x, y: c.y + Math.sin(a2) * R.y }, 6)) { ok = false; break; }
        if (ok) h.wild.horses.push({ ...c, rx: R.x, ry: R.y, ph: r() * 6.28, sp: 0.35 + r() * 0.2, col: ['#8a5a2b', '#3b2a1e', '#d9c3a0', '#6b4a33'][h.wild.horses.length] });
      }
    }
    if (theme === 'park') h.wild.twinkle = r() * 6.28;
    h.name = HOLE_NAMES[theme][0];
    return h;
  }

  function makeCourse(seed, opt) {
    const r = mulberry32(seed);
    const pars = shuffle(r, [4, 3, 5, 4, 4, 3, 4, 5, 4]);
    const mods = ['classic'].concat(shuffle(r, ['gale', 'fast', 'fog', 'island', 'tiny', 'bucket', 'frost', 'narrow']));
    const iIdx = mods.indexOf('island');
    if (pars[iIdx] !== 3) { const j = pars.findIndex((p, k) => p === 3 && k > 0); if (j > 0) [mods[iIdx], mods[j]] = [mods[j], mods[iIdx]]; }
    const holes = pars.map((p, i) => genHole(r, p, mods[i], i + 1));
    const offers = holes.map(() => shuffle(r, CARD_IDS).slice(0, 3));
    const startCard = CARD_IDS[Math.floor(r() * CARD_IDS.length)];
    holes.forEach(h => { h.name = holeName(seed, h); });
    // Saturday featured hole (a separate random stream, so the other eight holes are untouched)
    const wildTheme = (opt && ALL_WILD.includes(opt.tryWild) && opt.tryWild) || wildFor(seed);
    if (wildTheme) { const i = (opt && opt.tryWild) ? 0 : WILD_HOLE - 1; holes[i] = makeWild(wildTheme, seed, i + 1); pars[i] = holes[i].par; }
    // Sunday Majors: tighter fairways, more wind, quicker breaks
    const yy = Math.floor(seed / 10000), mo = Math.floor(seed / 100) % 100, dd = seed % 100;
    const major = yy > 2000 && yy < 2200 && mo >= 1 && mo <= 12 && dd >= 1 && dd <= 31 && new Date(Date.UTC(yy, mo - 1, dd)).getUTCDay() === 0;
    if (major) holes.forEach(h => { h.hw *= 0.8; h.wind.mph += 5; h.slope = { x: h.slope.x * 1.15, y: h.slope.y * 1.15 }; if (h.bowl) h.bowl.c *= 1.15; });
    // Game master tuning (approved through the site's Fix pack): only ever set
    // for future days, so everyone playing a given day gets the same course.
    const TU = (G.WN_TUNING && G.WN_TUNING.days && G.WN_TUNING.days[String(seed)]) || null;
    if (TU) {
      const cl = (v, lo, hi) => Math.max(lo, Math.min(hi, Number(v) || 0));
      holes.forEach(h => {
        const m = (TU.mods && TU.mods[h.mod]) || {};
        const hw = cl((TU.hw || 1) * (m.hw || 1), 0.8, 1.25), sl = cl((TU.slope || 1) * (m.slope || 1), 0.8, 1.25), gr = cl((TU.GR || 1) * (m.GR || 1), 0.85, 1.2);
        h.hw *= hw; h.GR *= gr; h.slope = { x: h.slope.x * sl, y: h.slope.y * sl };
        h.wind.mph = Math.max(0, Math.round(h.wind.mph + cl((TU.wind || 0) + (m.wind || 0), -6, 6)));
      });
    }
    return { seed, major, name: courseName(seed), holes, offers, startCard, par: pars.reduce((a, b) => a + b, 0) };
  }

  // ---------- shots ----------
  function windVec(h, flags, ball) {
    if (h.mod === 'blind') { const g = flags.gust || { x: 0, y: 0 }; return { x: g.x, y: g.y, mph: Math.round(Math.hypot(g.x, g.y)) }; }
    if (flags.stillair) return { x: 0, y: 0, mph: 0 };
    if (flags.tailwind) {
      const d = dist(ball, h.cup) || 1;
      return { x: (h.cup.x - ball.x) / d * 15, y: (h.cup.y - ball.y) / d * 15, mph: 15 };
    }
    if (h.wild && h.wild.theme === 'space') return { x: 0, y: 0, mph: 0 }; // no air, no wind
    if (h.wild && h.wild.theme === 'mountain') { // the mountain wind swings round and gets up after every shot
      const k = wstroke(h), a = h.wind.ang + k * 1.9, m = h.wind.mph + (k % 3) * 4;
      return { x: Math.cos(a) * m, y: Math.sin(a) * m, mph: m };
    }
    return { x: Math.cos(h.wind.ang) * h.wind.mph, y: Math.sin(h.wind.ang) * h.wind.mph, mph: h.wind.mph };
  }
  function capR(h) { if (h.cupR) return h.cupR; return h.mod === 'tiny' ? 0.38 : h.mod === 'bucket' ? 1.4 : 0.53; } // 0.62 until 28 Nov 2026: 15% smaller, so short putts take some holing

  function lieFactor(clubId, lie, flags) {
    const c = CLUBS[clubId];
    if (lie === 'sand') return flags.sandwizard ? 1 : c.sand;
    if (lie === 'rough') return c.rough;
    return 1;
  }
  function carryFor(clubId, lie, power, flags, kit) {
    const c = CLUBS[clubId];
    const ball = BALLS[(kit && kit.ball) || 'soft'];
    return c.carry * power * lieFactor(clubId, lie, flags) * (flags.bigstick ? 1.25 : 1) * ball.carry;
  }
  function sprayStart(flags, kit) { return kit && kit.tech === 'launch' ? 0.95 : 0.9; }

  // A featured hole's landing features. Returns true when the landing decided where the ball ends up.
  function wildLanding(h, ball, land, t, out) {
    const W0 = h.wild, go = (to, ev) => {
      out.events.push(ev); out.path.push({ x: land.x, y: land.y, z: 0 }, { x: to.x, y: to.y, z: 0 });
      const tt = terrainAt(h, to);
      if (tt === 'water' || tt === 'ob') { out.result = tt; out.end = { x: ball.x, y: ball.y }; }
      else { out.end = { x: to.x, y: to.y }; out.finish = tt; }
      return true;
    };
    if (W0.theme === 'west') {
      const S0 = W0.saloon;
      if (inRect(land, S0)) {
        if (inRect(land, S0.doors)) return go(S0.exit, 'saloon');
        let q = { ...land }; const d0 = unit(S0, land);
        for (let i = 0; i < 40 && inRect(q, S0); i++) q = { x: q.x + d0.x, y: q.y + d0.y };
        return go({ x: q.x + d0.x * 1.5, y: q.y + d0.y * 1.5 }, 'wall');
      }
      if (dist(land, W0.barrels) < W0.barrels.r) return go(W0.barrels.to, 'barrel');
    } else if (W0.theme === 'pirate') {
      const sp = W0.ships.find(q => inRect(land, q));
      if (sp) { // solid: it clangs off the hull and drops in the sea beside the ship
        const d0 = unit(sp, land); let q = { ...land };
        for (let i = 0; i < 30 && inRect(q, sp); i++) q = { x: q.x + d0.x, y: q.y + d0.y };
        return go({ x: q.x + d0.x * 2, y: q.y + d0.y * 2 }, 'ship');
      }
    } else if (W0.theme === 'volcano') {
      if (dist(land, W0.geyser) < W0.geyser.r) return go(W0.geyser.to, 'geyser');
    } else if (W0.theme === 'park') {
      if (inRect(land, W0.wheel)) { // solid: off the big wheel and down beside it
        const d0 = unit(W0.wheel, land); let q = { ...land };
        for (let i = 0; i < 30 && inRect(q, W0.wheel); i++) q = { x: q.x + d0.x, y: q.y + d0.y };
        return go({ x: q.x + d0.x * 2, y: q.y + d0.y * 2 }, 'wheel');
      }
      if (inRect(land, W0.bumpers)) return go(W0.bumpers.to, 'bumper');
      if (dist(land, W0.ticket) < W0.ticket.r) out.events.push('ticket'); // it stays where it is; the UI pays out
    } else if (W0.theme === 'splash') {
      if (dist(land, W0.slide) < W0.slide.r) { // whoosh down the slide
        out.events.push('slide');
        for (const q of W0.slide.path) out.path.push({ x: q.x, y: q.y, z: 1 });
        const to = W0.slide.to; out.end = { x: to.x, y: to.y }; out.finish = terrainAt(h, to); return true;
      }
      if (inRect(land, W0.duck)) {
        const d0 = unit(W0.duck, land); let q = { ...land };
        for (let i = 0; i < 30 && inRect(q, W0.duck); i++) q = { x: q.x + d0.x, y: q.y + d0.y };
        return go({ x: q.x + d0.x * 2, y: q.y + d0.y * 2 }, 'duck');
      }
      if (inRiver(h, land)) { out.path.push({ x: land.x, y: land.y, z: 0 }); floatOn(h, out, land); return true; }
      const jet = (W0.jets || []).find(j => dist(land, j) < j.r);
      if (jet) { // the floor jet fires it somewhere random
        const a = hash01(land.x * 3, land.y + wstroke(h) * 7.3) * Math.PI * 2, d = 22 + hash01(land.y, land.x) * 22, to = inWorld({ x: land.x + Math.cos(a) * d, y: land.y + Math.sin(a) * d });
        out.events.push('jet'); out.path.push(...arc(land, to, 14, 9));
        const tt = terrainAt(h, to);
        if (tt === 'water' && inRiver(h, to)) { floatOn(h, out, to); return true; }
        if (tt === 'water' || tt === 'ob') { out.result = tt; out.end = { x: ball.x, y: ball.y }; } else { out.end = { ...to }; out.finish = tt; }
        return true;
      }
    } else if (W0.theme === 'northpole') {
      // the snow globe: glass all round, so a ball from outside bounces off it
      const dg = dist(land, h.green), GL = h.GR + GLOBE_PAD + ICE_RING;
      if (dg <= h.GR + GLOBE_PAD && dist(ball, h.green) > h.GR + GLOBE_PAD) {
        const u = unit(h.green, land.x === h.green.x && land.y === h.green.y ? ball : land), to = inWorld({ x: h.green.x + u.x * (GL + 12), y: h.green.y + u.y * (GL + 12) });
        out.events.push('globe'); out.path.push({ x: land.x, y: land.y, z: 0 }, ...arc(land, to, 10, 5));
        const tt = terrainAt(h, to); if (tt === 'water' || tt === 'ob') { out.result = tt; out.end = { x: ball.x, y: ball.y }; } else { out.end = { ...to }; out.finish = tt; }
        return true;
      }
      const roof = W0.cottages.find(c => inRect(land, c));
      if (roof) { // down the chimney: each one leads somewhere fixed
        const C = W0.cottages, ex = roof.goes === 'globe' ? null : roof.goes === 'halfway' ? C[1] : C[0];
        out.events.push(roof.goes === 'globe' ? 'grotto' : 'chimney'); out.path.push({ x: land.x, y: land.y, z: 0 });
        for (let k = 1; k <= 6; k++) out.path.push({ x: roof.x, y: roof.y, z: 3 - k * 0.5 });
        if (!ex) { // the grotto: out by the pin, inside the globe
          const a = hash01(land.x, land.y + wstroke(h)) * Math.PI * 2, rr2 = h.GR * 0.55 * Math.sqrt(hash01(land.y, land.x)), to = { x: h.cup.x + Math.cos(a) * rr2, y: h.cup.y + Math.sin(a) * rr2 };
          for (let k = 1; k <= 18; k++) { const f = k / 18; out.path.push({ x: roof.x + (to.x - roof.x) * f, y: roof.y + (to.y - roof.y) * f, z: 0.4 }); } // through the tunnel under the snow
          out.end = to; out.finish = terrainAt(h, to); return true;
        }
        for (let k = 1; k <= 4; k++) out.path.push({ x: ex.x, y: ex.y, z: 0 });
        out.path.push(...arc(ex, ex.door, 8, 2));
        out.end = { ...ex.door }; out.finish = terrainAt(h, ex.door); return true;
      }
    } else if (W0.theme === 'space') {
      const HB = W0.hole, dh = dist(land, HB), hungry = wstroke(h) % 2 === 1, core = HB.core + (hungry ? 5 : 0);
      if (dh < core) { // swallowed: out of the far side of nowhere
        const ex = HB.exits[Math.floor(hash01(land.x + wstroke(h) * 3.1, land.y) * HB.exits.length) % HB.exits.length];
        out.events.push('blackhole'); out.path.push({ x: land.x, y: land.y, z: 0 });
        for (let k = 1; k <= 14; k++) { const f = k / 14, a = Math.atan2(land.y - HB.y, land.x - HB.x) + f * 6, rr2 = dh * (1 - f); out.path.push({ x: HB.x + Math.cos(a) * rr2, y: HB.y + Math.sin(a) * rr2, z: 0 }); }
        out.path.push({ x: ex.x, y: ex.y, z: 4 }, { x: ex.x, y: ex.y, z: 0 });
        out.end = { ...ex }; out.finish = terrainAt(h, ex); out.blackOut = ex === HB.exits[0] ? 'green' : 'tee'; return true;
      }
      if (dh < HB.ring) { // the slingshot: whipped round the edge and flung onto the platform
        out.events.push('slingshot'); out.path.push({ x: land.x, y: land.y, z: 0 });
        const a0 = Math.atan2(land.y - HB.y, land.x - HB.x), tgt = Math.atan2(HB.fling.y - HB.y, HB.fling.x - HB.x);
        let da = ((tgt - a0) % (Math.PI * 2) + Math.PI * 3) % (Math.PI * 2) - Math.PI; if (Math.abs(da) < 1.2) da += Math.sign(da || 1) * Math.PI * 2;
        for (let k = 1; k <= 16; k++) { const a = a0 + da * k / 16; out.path.push({ x: HB.x + Math.cos(a) * (dh * 0.9), y: HB.y + Math.sin(a) * (dh * 0.9), z: 1 }); }
        const from = out.path[out.path.length - 1], to = { ...HB.fling };
        out.path.push(...arc(from, to, 16, 8)); out.end = { ...to }; out.finish = terrainAt(h, to); return true;
      }
      const SA = W0.saturn, c = Math.cos(-SA.tilt), sn = Math.sin(-SA.tilt), lx = (land.x - SA.x) * c - (land.y - SA.y) * sn, ly = (land.x - SA.x) * sn + (land.y - SA.y) * c;
      const er = Math.hypot(lx / SA.rx, ly / SA.ry);
      if (Math.hypot(land.x - SA.x, land.y - SA.y) < SA.body) { // off the planet itself and back onto the asteroid
        out.events.push('planet'); out.path.push({ x: land.x, y: land.y, z: 0 }, ...arc(land, SA.toBack, 14, 8)); out.end = { ...SA.toBack }; out.finish = terrainAt(h, SA.toBack); return true;
      }
      if (er > 0.5 && er < 1.18) { // on the rings: ride them round, and off at whichever launch point you reach
        const ang = p0 => { const qx = (p0.x - SA.x) * c - (p0.y - SA.y) * sn, qy = (p0.x - SA.x) * sn + (p0.y - SA.y) * c; return Math.atan2(qy / SA.ry, qx / SA.rx); };
        const a0 = Math.atan2(ly / SA.ry, lx / SA.rx), ag = ang(SA.toGreen), dg = ((ag - a0) % (Math.PI * 2) + Math.PI * 3) % (Math.PI * 2) - Math.PI;
        const toGreen = Math.abs(dg) <= Math.PI / 2, ab = ang(SA.toBack), db = ((ab - a0) % (Math.PI * 2) + Math.PI * 3) % (Math.PI * 2) - Math.PI, da = toGreen ? dg : db;
        const span = da + Math.sign(da || 1) * Math.PI * 2 * 0.75; // three-quarters of a lap first: a proper ride
        out.events.push(toGreen ? 'saturn' : 'saturnback'); out.path.push({ x: land.x, y: land.y, z: 0 });
        const ec = Math.cos(SA.tilt), es = Math.sin(SA.tilt);
        for (let k = 1; k <= 30; k++) { const a = a0 + span * k / 30, ex = Math.cos(a) * SA.rx * 0.88, ey = Math.sin(a) * SA.ry * 0.88; out.path.push({ x: SA.x + ex * ec - ey * es, y: SA.y + ex * es + ey * ec, z: 0.6 }); }
        const from = out.path[out.path.length - 1], to = toGreen ? SA.toGreen : SA.toBack;
        out.path.push(...arc(from, to, 14, 4)); out.end = { ...to }; out.finish = terrainAt(h, to); return true;
      }
      const ring = W0.rings.find(g => dist(land, g) < g.r);
      if (ring) { // low gravity: the ball floats on the way it was going
        const d0 = unit(ball, land), to = inWorld({ x: land.x + d0.x * 38, y: land.y + d0.y * 38 });
        out.events.push('lowg'); out.path.push(...arc(land, to, 20, 12)); const tt = terrainAt(h, to);
        if (tt === 'water' || tt === 'ob') { out.result = tt; out.end = { x: ball.x, y: ball.y }; } else { out.end = { ...to }; out.finish = tt; }
        return true;
      }
    } else if (W0.theme === 'arcade') {
      const bp = W0.bumpers3.find(b => dist(land, b) < b.r + 1);
      if (bp) { const d0 = unit(bp, land); return go(inWorld({ x: bp.x + d0.x * 36, y: bp.y + d0.y * 36 }), 'pinball'); }
      if (inRect(land, W0.claw)) { // the claw grabs it and drops it on the green
        const a = hash01(land.x, land.y) * Math.PI * 2, rr2 = h.GR * 0.65 * Math.sqrt(hash01(land.y, land.x));
        return go({ x: h.green.x + Math.cos(a) * rr2, y: h.green.y + Math.sin(a) * rr2 }, 'claw');
      }
      if (dist(land, W0.coin) < W0.coin.r) out.events.push('coin');
    }
    return false;
  }

  // Plan a whole shot. rnd() is used only for spray. Returns the full path for animation.
  function planShot(h, ball, clubId, ang, power, flags, rnd, kit) {
    kit = kit || { ball: 'soft', tech: 'rangefinder' };
    const club = CLUBS[clubId];
    const B = BALLS[kit.ball] || BALLS.soft;
    const lie = terrainAt(h, ball);
    const out = { path: [], start: { x: ball.x, y: ball.y }, end: null, result: 'ok', msg: '', carryEnd: null, events: [], club: clubId, power };
    let pos = { x: ball.x, y: ball.y }, vel;
    if (clubId === 'putter') {
      const muG = muFor(h, 'green', flags);
      const d = power * club.putt * (lie === 'green' ? 1 : 0.6) * (1 + (rnd() * 2 - 1) * (flags.steady ? 0.01 : 0.06));
      const pa = ang + (rnd() * 2 - 1) * (flags.steady ? 0.004 : 0.035);
      const sp = Math.sqrt(2 * muG * d);
      vel = { x: Math.cos(pa) * sp, y: Math.sin(pa) * sp };
      out.path.push({ x: pos.x, y: pos.y, z: 0 });
      out.putt = true;
    } else {
      const carry = carryFor(clubId, lie, power, flags, kit);
      out.carry = carry;
      let err = 0;
      const ss = sprayStart(flags, kit);
      if (power > ss && !flags.steady) { err += (rnd() * 2 - 1) * (power - ss) * 0.9 / (1 - ss) * 0.1; out.events.push('overswing'); }
      if (lie === 'rough' && !flags.steady) err += (rnd() * 2 - 1) * 0.04;
      if (!flags.steady) err += (rnd() * 2 - 1) * 0.028;
      const cErr = 1 + (rnd() * 2 - 1) * (flags.steady ? 0.015 : 0.05);
      if (Math.abs(err) > 0.07) out.events.push('spray');
      const a = ang + err;
      const w = windVec(h, flags, ball);
      const k = 0.9 * club.wind * B.wind * (carry / club.carry);
      // shaping: a draw curves left, a fade curves right; push it and it can become a hook or a slice
      let C = 0;
      if (flags.shape === 'draw' || flags.shape === 'fade') {
        C = (flags.shape === 'draw' ? 1 : -1) * 0.09 * carry;
        if (!flags.steady && !flags.previewShape) {
          const risk = 0.12 + Math.max(0, power - 0.85) * 1.6 + (lie === 'rough' ? 0.1 : 0) + (lie === 'sand' ? 0.15 : 0);
          if (rnd() < risk) { C *= 2.5; out.events.push(flags.shape === 'draw' ? 'hook' : 'slice'); }
          else out.events.push('shaped');
        }
      }
      out.curve = C;
      const dx = Math.cos(a), dy = Math.sin(a), lx = dy, ly = -dx; // left of the aim line, on screen
      const ex = carry * cErr, wx = w.x * k, wy = w.y * k;
      const at = t => ({ x: pos.x + dx * ex * t + lx * C * t * t + wx * t, y: pos.y + dy * ex * t + ly * C * t * t + wy * t });
      const land = at(1);
      const n = Math.max(14, Math.round(carry / 5));
      const hmax = carry * club.loft;
      for (let i = 0; i <= n; i++) {
        const t = i / n, q = at(t);
        out.path.push({ x: q.x, y: q.y, z: 4 * hmax * t * (1 - t) });
      }
      out.rollDir = { x: dx * ex + lx * 2 * C + wx, y: dy * ex + ly * 2 * C + wy };
      out.carryEnd = land;
      pos = land;
      const t = terrainAt(h, land);
      out.landed = t;
      if (h.wild) { const wl = wildLanding(h, ball, land, t, out); if (wl) return out; }
      // Laser Line (28 Nov 2026): it lands exactly where its line shows, so it can't also fly straight in.
      // A laser shot onto the cup hits the flag and drops dead beside the hole: a tap-in, not a guaranteed ace.
      if (flags.laser && dist(land, h.cup) < capR(h) * 0.9 && carry > 20) {
        const bk = dist(land, ball) || 1, e = { x: h.cup.x + (ball.x - land.x) / bk * 1.1, y: h.cup.y + (ball.y - land.y) / bk * 1.1 };
        out.events.push('pin'); out.path.push({ x: e.x, y: e.y, z: 0 }); out.end = e; out.finish = terrainAt(h, e); return out;
      }
      if (!h.kick && !h.plug && dist(land, h.cup) < capR(h) * 0.9 && carry > 20) { out.result = 'holed'; out.events.push('dunk'); out.end = { x: h.cup.x, y: h.cup.y }; return out; }
      if (t === 'ob') { out.result = 'ob'; out.end = { x: ball.x, y: ball.y }; return out; }
      if (t === 'water') { out.result = 'water'; out.end = { x: ball.x, y: ball.y }; return out; }
      if (h.plug) { // soft, hidden green: the ball plugs where it lands, so it's in the air or nothing
        out.dunkR = Math.max(0.05, 0.9 * club.wind * B.wind * (carry / club.carry) * h.gustMax / 100);
        out.path.push({ x: land.x, y: land.y, z: 0 });
        if (!flags.laser && dist(land, h.cup) < out.dunkR) { out.result = 'holed'; out.events.push('ace'); out.end = { x: h.cup.x, y: h.cup.y }; return out; }
        out.end = { x: land.x, y: land.y }; out.finish = t; return out;
      }
      const tree = h.trees.find(tr => dist(tr, land) < tr.r);
      if (tree) {
        const d = dist(tree, land) || 1;
        const e = { x: tree.x + (land.x - tree.x) / d * (tree.r + 2), y: tree.y + (land.y - tree.y) / d * (tree.r + 2) };
        out.path.push({ x: e.x, y: e.y, z: 0 });
        out.events.push('tree');
        out.end = e; out.finish = terrainAt(h, e); return out;
      }
      let rollD = carry * club.roll * (ROLLF[t] || 1) * B.roll * (h.mod === 'frost' && (t === 'fairway' || t === 'tee') ? 1.6 : 1) * (flags.shape === 'draw' ? 1.25 : flags.shape === 'fade' ? 0.8 : 1);
      if (t === 'green') rollD *= B.greenRoll;
      if (t === 'sand' && flags.sandwizard) rollD = carry * club.roll;
      const mu0 = muFor(h, t, flags);
      const sp = Math.sqrt(2 * mu0 * rollD);
      const rdl = Math.hypot(out.rollDir.x, out.rollDir.y) || 1;
      vel = { x: out.rollDir.x / rdl * sp, y: out.rollDir.y / rdl * sp };
      if (h.kick) { // hidden mounds: the first bounce goes where it likes
        const ka = (rnd() * 2 - 1) * h.kick, km = 0.6 + rnd() * 0.8, c = Math.cos(ka), s2 = Math.sin(ka);
        vel = { x: (vel.x * c - vel.y * s2) * km, y: (vel.x * s2 + vel.y * c) * km };
        out.events.push('kick');
      }
    }
    roll(h, pos, vel, flags, out, ball, B);
    out.finish = out.end ? terrainAt(h, out.end) : null;
    return out;
  }

  function muFor(h, t, flags) {
    if (t === 'sand' && flags.sandwizard) return MU.fairway;
    if (t === 'green' && h.mod === 'fast') return MU.green * 0.5;
    if (t === 'green' && h.mod === 'northpole') return MU.green * 0.6; // the frozen pond: it runs
    return MU[t] || MU.rough;
  }

  function roll(h, pos, vel, flags, out, origin, B) {
    const dt = 1 / 60;
    let lastDry = { x: pos.x, y: pos.y };
    const cr = capR(h), vCap = h.vCap || (40 + (B ? B.cap * 0.6 : 0));
    const Wd = h.wild || null, blocks = Wd ? (Wd.saloon ? [Wd.saloon] : []).concat(Wd.ships || [], Wd.wheel ? [Wd.wheel] : [], Wd.duck ? [Wd.duck] : [], Wd.bumpers3 || [], Wd.claw ? [] : []) : [];
    for (let step = 0; step < 3000; step++) {
      const t = terrainAt(h, pos);
      if (t === 'water' && inRiver(h, pos)) { floatOn(h, out, pos); return; } // the lazy river: no penalty
      if (t === 'water') { out.result = 'water'; out.end = nearestDry(h, lastDry, pos); return; }
      if (t === 'ob') { out.result = 'ob'; out.end = { x: origin.x, y: origin.y }; return; }
      lastDry = { x: pos.x, y: pos.y };
      const sp = Math.hypot(vel.x, vel.y);
      const dc = dist(pos, h.cup);
      if (dc < cr) {
        if (sp < vCap) { out.path.push({ x: h.cup.x, y: h.cup.y, z: 0 }); out.result = 'holed'; out.end = { x: h.cup.x, y: h.cup.y }; return; }
        if (dc < cr * 0.7 && !out.lipped) {
          out.lipped = true; out.events.push('lip'); const c = Math.cos(0.6), s = Math.sin(0.6);
          vel = { x: (vel.x * c - vel.y * s) * 0.55, y: (vel.x * s + vel.y * c) * 0.55 };
        }
      }
      let mu = muFor(h, t, flags);
      if (Wd && Wd.obsidian && segDist(pos, Wd.obsidian.a, Wd.obsidian.b) <= Wd.obsidian.w) { mu *= 0.5; if (!out.events.includes('obsidian')) out.events.push('obsidian'); }
      if (Wd && Wd.ice && inEllipse(pos, Wd.ice)) { mu *= 0.3; if (!out.events.includes('ice')) out.events.push('ice'); }
      const slopeA = t === 'green' ? slopeAt(h, pos) : { x: 0, y: 0 };
      if (sp < mu * dt * 1.2 && Math.hypot(slopeA.x, slopeA.y) < mu) break;
      const fx = sp > 0 ? -vel.x / sp * mu : 0, fy = sp > 0 ? -vel.y / sp * mu : 0;
      vel.x += (fx + slopeA.x) * dt; vel.y += (fy + slopeA.y) * dt;
      const prevPos = pos;
      pos = { x: pos.x + vel.x * dt, y: pos.y + vel.y * dt };
      if (blocks.length && blocks.some(q => inRect(pos, q))) { // bounces off the saloon wall or a ship's hull
        pos = prevPos; vel = { x: -vel.x * 0.3, y: -vel.y * 0.3 };
        const hit = blocks.find(q => inRect(prevPos, { ...q, w: q.w + 3, h: q.h + 3 })) || blocks[0];
        const ev = hit === Wd.saloon ? 'wall' : hit === Wd.wheel ? 'wheel' : hit === Wd.duck ? 'duck' : Wd.bumpers3 && Wd.bumpers3.includes(hit) ? 'pinball' : 'ship'; if (!out.events.includes(ev)) out.events.push(ev);
        if (ev === 'pinball') { const d0 = unit(hit, prevPos), v0 = Math.hypot(vel.x, vel.y) / 0.3; vel = { x: d0.x * Math.max(40, v0 * 1.2), y: d0.y * Math.max(40, v0 * 1.2) }; } // bumpers kick it back out
      }
      for (const tr of h.trees) {
        const d = dist(tr, pos);
        if (d < tr.r) {
          const nx = (pos.x - tr.x) / (d || 1), ny = (pos.y - tr.y) / (d || 1);
          const dot = vel.x * nx + vel.y * ny;
          vel = { x: (vel.x - 2 * dot * nx) * 0.4, y: (vel.y - 2 * dot * ny) * 0.4 };
          pos = { x: tr.x + nx * (tr.r + 0.5), y: tr.y + ny * (tr.r + 0.5) };
          if (!out.events.includes('tree')) out.events.push('tree');
        }
      }
      if (step % 2 === 0) out.path.push({ x: pos.x, y: pos.y, z: 0 });
    }
    out.path.push({ x: pos.x, y: pos.y, z: 0 });
    out.end = { x: pos.x, y: pos.y };
  }

  function nearestDry(h, p, wetP) {
    let q = { x: p.x, y: p.y };
    const d = dist(p, wetP) || 1;
    const ux = (p.x - wetP.x) / d, uy = (p.y - wetP.y) / d;
    for (let i = 0; i < 40 && terrainAt(h, q) === 'water'; i++) q = { x: q.x + ux * 2, y: q.y + uy * 2 };
    q = { x: q.x + ux * 3, y: q.y + uy * 3 };
    if (terrainAt(h, q) === 'water' || terrainAt(h, q) === 'ob') return { x: h.tee.x, y: h.tee.y };
    return q;
  }

  // Pick the shortest club in the bag that comfortably gets there; else the longest.
  function suggestClub(h, ball, bag, kit) {
    const t = terrainAt(h, ball);
    if (t === 'green') return 'putter';
    const d = dist(ball, h.cup);
    if (d < 14 && dist(ball, h.green) < h.GR + 12) return 'putter';
    const clubs = BAG_ORDER.filter(c => bag.includes(c) && !(c === 'driver' && t !== 'tee'));
    const reach = c => carryFor(c, t, 0.88, {}, kit);
    const ok = clubs.filter(c => reach(c) >= d * 0.95);
    if (ok.length) return ok[ok.length - 1];
    return clubs[0] || bag[0];
  }

  function scoreName(strokes, par) {
    const d = strokes - par;
    if (strokes === 1) return 'Hole in one!';
    return d <= -3 ? 'Albatross!' : d === -2 ? 'Eagle!' : d === -1 ? 'Birdie!' : d === 0 ? 'Par' : d === 1 ? 'Bogey' : d === 2 ? 'Double bogey' : 'Triple bogey or worse';
  }
  function scoreEmoji(strokes, par) {
    const d = strokes - par;
    return d <= -2 ? '\u{1F985}' : d === -1 ? '\u{1F426}' : d === 0 ? '\u{1F7E9}' : d === 1 ? '\u{1F7E8}' : '\u{1F7E5}';
  }

  const NAME_A = ['Royal', 'Old', 'Great', 'Little', 'Upper', 'Lower', 'North', 'West'];
  const NAME_B = ['Bogeyford', 'Slicester', 'Duffington', 'Shankwell', 'Pitchmarsh', 'Fescue Vale', 'Gorseby', 'Mulligan Moor', 'Puddleby', 'Divotdown', 'Topplewick', 'Fairway Parva', 'Sandtrap Magna', 'Wedgeworth', 'Yipsley', 'Birdie Bottom'];
  const NAME_C = ['Golf Club', 'Links', 'Park', 'Downs', 'Golf & Country Club', 'Heath'];
  function courseName(seed) {
    const r = mulberry32(seed * 31 + 7);
    const a = r() < 0.55 ? NAME_A[Math.floor(r() * NAME_A.length)] + ' ' : '';
    return a + NAME_B[Math.floor(r() * NAME_B.length)] + ' ' + NAME_C[Math.floor(r() * NAME_C.length)];
  }
  const HOLE_NAMES = { classic: ['The Welcome', 'First Impressions', 'Gentle Start'], gale: ['The Hurricane', 'Blowy Bill'], fast: ['The Ice Rink', 'Glassworks'],
    fog: ['Pea Souper', 'The Haar'], island: ['Davy Jones', 'Treasure Island'], tiny: ['The Thimble', 'Eye of the Needle'], bucket: ['Bucket List', 'The Big Easy'],
    frost: ['Jack Frost', 'Hard Pan'], narrow: ['The Corridor', 'Tightrope'], blind: ['Blind Faith'],
    west: ["Dead Man's Gulch"], pirate: ['Skull Island'], volcano: ['Mount Bogey'], park: ['The Big Dipper'], splash: ['The Big Splash'], mountain: ['The Summit'], arcade: ['Level Up'], northpole: ['The Sleigh Run'], space: ['Zero G'] };
  function holeName(seed, h) { const l = HOLE_NAMES[h.mod] || ['The Hole']; return l[Math.floor(mulberry32(seed + h.num * 99)() * l.length)]; }

  // Hole 10: blind, soft green, a hidden gust of up to 30 mph drawn at the strike.
  // A perfect strike holes out 1 time in 10,000 exactly; any other strike less often.
  function makeTenth(seed) {
    const r = mulberry32(seed ^ 0x51ced);
    const tee = { x: 200, y: 600 };
    const green = { x: 200 + rr(r, -30, 30), y: 600 - rr(r, 150, 185) };
    const GR = 18;
    const h = { num: 10, par: 3, mod: 'blind', tee, green, GR, hw: 14, pts: [tee, green],
      fair: [{ x: tee.x + (green.x - tee.x) * 0.6, y: tee.y + (green.y - tee.y) * 0.6 }, green],
      cup: { x: green.x + rr(r, -6, 6), y: green.y + rr(r, -6, 6) }, slope: { x: 0, y: 0 }, wind: { mph: 0, ang: 0 },
      bunkers: [], water: [], trees: [], plug: true, gustMax: 30,
      ridge: { x: green.x, y: green.y + GR + 26, rx: 150, ry: 24 } };
    for (const a of [0.6, 2.5, 3.9, 5.4]) h.bunkers.push({ x: green.x + Math.cos(a) * (GR + 9), y: green.y + Math.sin(a) * (GR + 9), rx: 10, ry: 6, rot: a + Math.PI / 2 });
    h.length = Math.round(dist(tee, green));
    return h;
  }

  G.WildNine = { slopeAt, heightAt, courseName, holeName, makeTenth, W, H, XM, mulberry32, makeCourse, genHole, terrainAt, planShot, suggestClub, scoreName, scoreEmoji, carryFor, lieFactor, sprayStart,
    CLUBS, BAG_ORDER, BAG_SIZE, DEFAULT_BAG, BALLS, TECH, CARDS, CARD_IDS, MODS, dist, capR, windVec, fairDist,
    WILD_THEMES, SEASONAL_THEMES, ALL_WILD, sleighAt, deerAt, asteroidAt, wormAt, conveyorToChute, GLOBE_PAD, ICE_RING, VOID_R, PLATFORM_PAD, LAND_W, SLEIGH_CYCLE, wildFor, trainAt, trainHit, trainRide, tideLow, inRect, slopeOf, lavaField, LAVA_MARGIN,
    coasterAt, coasterPt, coasterHit, coasterRide, COASTER_LAP, wavesIn, wavePool,
    timedLanding, cannonFiring, CANNON_CYCLE, lionAt, gobblerAt, GOBBLE_RUN, grabberAt };
})(typeof window !== 'undefined' ? window : globalThis);
