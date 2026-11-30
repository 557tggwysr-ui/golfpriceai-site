import './engine.js';
const E = globalThis.WildNine;
const bag = E.DEFAULT_BAG, kit = { ball: 'soft', tech: 'rangefinder' };
function clear(h, a, b) {
  const n = 30;
  for (let i = 1; i < n; i++) {
    const p = { x: a.x + (b.x - a.x) * i / n, y: a.y + (b.y - a.y) * i / n };
    if (h.trees.some(t => E.dist(t, p) < t.r + 2)) return false;
  }
  const t = E.terrainAt(h, b);
  return t !== 'water' && t !== 'ob';
}
// puzzle holes: the bot plays for the way in (the grotto chimney; the wormhole or Saturn's rings)
function puzzleTarget(h, ball) {
  const W = h.wild; if (!W) return null;
  const lie = E.terrainAt(h, ball), clubs = E.BAG_ORDER.filter(c => bag.includes(c) && !(c === 'driver' && lie !== 'tee'));
  const reach = E.carryFor(clubs[0], lie, 0.88, {}, kit);
  if (W.theme === 'northpole' && E.dist(ball, h.green) > h.GR + E.GLOBE_PAD) {
    const g = W.cottages.find(c => c.grotto);
    if (E.dist(ball, g) <= reach * 0.98) return { target: { x: g.x, y: g.y }, d: E.dist(ball, g) };
    return { target: g.door, d: E.dist(ball, g.door) };
  }
  if (W.theme === 'space' && E.dist(ball, h.green) > h.GR + E.PLATFORM_PAD) {
    const S = W.saturn, c = Math.cos(S.tilt), sn = Math.sin(S.tilt), loc = p => { const dx = p.x - S.x, dy = p.y - S.y; return { x: dx * c + dy * sn, y: -dx * sn + dy * c }; };
    const lg = loc(S.toGreen), ag = Math.atan2(lg.y / S.ry, lg.x / S.rx);
    let rp = null;
    for (let k = 0; k < 48; k++) { const a = k / 48 * Math.PI * 2, da = Math.abs(((a - ag) % (Math.PI * 2) + Math.PI * 3) % (Math.PI * 2) - Math.PI); if (da > 0.6) continue;
      const lx = Math.cos(a) * S.rx * 0.88, ly = Math.sin(a) * S.ry * 0.88, q = { x: S.x + lx * c - ly * sn, y: S.y + lx * sn + ly * c };
      if (!rp || E.dist(ball, q) < E.dist(ball, rp)) rp = q; }
    const ahead = t => E.dist(ball, h.green) > E.dist(t, h.green) + 10;
    for (const t of [rp, W.worm.a]) if (ahead(t) && E.dist(ball, t) <= reach * 0.98) return { target: t, d: E.dist(ball, t) };
    if (E.dist(ball, W.edge) < 25) return { target: rp, d: E.dist(ball, rp) }; // at the edge: go for the rings whatever the club
    return { target: W.edge, d: E.dist(ball, W.edge) };
  }
  return null;
}
function plan(h, ball) {
  const pz = puzzleTarget(h, ball); if (pz) return pz;
  const lie = E.terrainAt(h, ball);
  if (lie === 'green' || E.dist(ball, h.cup) < 14) return { club: 'putter', target: h.cup };
  const clubs = E.BAG_ORDER.filter(c => bag.includes(c) && !(c === 'driver' && lie !== 'tee'));
  const maxReach = E.carryFor(clubs[0], lie, 0.88, {}, kit);
  // candidate targets: cup, then points along the fairway centreline
  const cands = [h.cup];
  for (let i = h.fair.length - 1; i > 0; i--) {
    const a = h.fair[i - 1], b = h.fair[i];
    for (let t = 1; t >= 0; t -= 0.1) cands.push({ x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t });
  }
  for (const c of cands) {
    const d = E.dist(ball, c);
    if (d > maxReach * 1.05) continue;
    if (E.dist(c, h.cup) >= E.dist(ball, h.cup) - 5) continue;
    if (c !== h.cup && !clear(h, ball, c)) continue;
    if (c === h.cup && !clear(h, ball, c) && d > 60) continue;
    return { target: c, d };
  }
  return { target: h.cup, d: E.dist(ball, h.cup) };
}
const themes = process.argv.slice(2).length ? process.argv.slice(2) : E.WILD_THEMES;
for (const th of themes) {
  const res = [], ev = {}; let bad = 0;
  for (let seed = 20261205; seed < 20261205 + 300; seed++) {
    const h = E.makeCourse(seed, { tryWild: th }).holes[0];
    if (E.terrainAt(h, h.tee) !== 'tee' || E.terrainAt(h, h.cup) !== 'green') bad++;
    let ball = { ...h.tee }, s = 0; const rnd = E.mulberry32(seed * 7 + 5); let clock = rnd() * 30;
    while (s < 12) {
      h.wstate = { stroke: s };
      const p = plan(h, ball), lie = E.terrainAt(h, ball), ang = Math.atan2(p.target.y - ball.y, p.target.x - ball.x), d = E.dist(ball, p.target);
      let club = p.club, pw;
      if (club === 'putter') pw = Math.min(1, (d + 2) / (90 * (lie === 'green' ? 1 : 0.6)) * (lie === 'green' ? 1 : 1.4));
      else { const clubs = E.BAG_ORDER.filter(c => bag.includes(c) && !(c === 'driver' && lie !== 'tee')); const ok = clubs.filter(c => E.carryFor(c, lie, 0.88, {}, kit) >= d * 0.95); club = ok.length ? ok[ok.length - 1] : clubs[0]; pw = Math.min(0.88, d * 0.93 / E.carryFor(club, lie, 1, {}, kit)); }
      let sh = E.planShot(h, ball, club, ang, Math.max(0.05, pw), {}, rnd, kit);
      clock += 8 + rnd() * 10;
      if (h.wild.coaster && club !== 'putter' && sh.carryEnd && E.coasterHit(h, sh.carryEnd, clock)) sh = E.coasterRide(h, sh, clock);
      if (h.wild.train && club !== 'putter' && sh.carryEnd) { const dir = E.trainHit(h, sh.carryEnd, clock); if (dir) sh = E.trainRide(h, sh, dir); }
      if (club !== 'putter' && sh.carryEnd && !(sh.events || []).includes('coaster')) { const tl = E.timedLanding(h, sh, clock); if (tl) sh = tl; }
      for (const e of sh.events || []) ev[e] = (ev[e] || 0) + 1;
      s++;
      if (sh.result === 'holed') break;
      if (sh.result === 'water' || sh.result === 'ob') { s++; ev['pen-' + sh.result] = (ev['pen-' + sh.result] || 0) + 1; }
      ball = sh.end;
      if (!ball || !isFinite(ball.x)) { bad++; break; }
    }
    res.push(s - h.par);
  }
  const avg = (res.reduce((a, b) => a + b, 0) / res.length).toFixed(2);
  console.log(th, 'avg over par', avg, 'bad', bad, 'gave up', res.filter(x => x >= 12 - 4).length, JSON.stringify(ev));
}
