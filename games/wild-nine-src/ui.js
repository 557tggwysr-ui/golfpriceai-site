(function () {
  'use strict';
  const E = window.WildNine, Q = window.WN_QUIPS, KIT = window.WN_KIT || {};
  const $ = s => document.querySelector(s);
  const $$ = s => Array.from(document.querySelectorAll(s));
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const cv = $('#cv'), ctx = cv.getContext('2d');
  const SITE = 'https://golfpriceai.com';
  const store = {
    get(k) { try { return JSON.parse(localStorage.getItem(k)); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* storage unavailable */ } }
  };
  const pick = arr => arr[Math.floor(Math.random() * arr.length)];
  const once = fn => { let used = false; return (...a) => { if (used) return; used = true; return fn(...a); }; };
  const money = p => '£' + (p >= 100 || p % 1 === 0 ? Math.round(p) : p.toFixed(2));

  // ---------- day ----------
  const now = new Date();
  const ymd = now.getFullYear() * 10000 + (now.getMonth() + 1) * 100 + now.getDate();
  const dayNo = Math.floor((Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()) - Date.UTC(2026, 10, 1)) / 864e5) + 1;

  const MODES = {
    solo: { name: 'Solo', players: 1, desc: "Today's course. Post your card." },
    match: { name: 'Match play', players: 2, desc: 'Head to head, hole by hole. Win the hole, pick your card first.' },
    scramble: { name: 'Scramble', players: 2, desc: 'Team game: you both hit, then play from the better ball.' },
    alt: { name: 'Alternate shot', players: 2, desc: 'Team game: one ball, take turns. No hiding.' }
  };
  const PCOL = ['#ffffff', '#ffd166'];
  const CAT_LABEL = { driver: 'Driver', wood: 'Fairway wood', hybrid: 'Hybrid', irons: 'Irons', wedge: 'Wedge', putter: 'Putter', ball: 'Balls', rangefinder: 'Rangefinder', 'gps-watch': 'GPS watch', 'launch-monitor': 'Launch monitor' };

  let S = null;   // game state
  let SETUP = null;

  // ---------- setup flow ----------
  // player settings: sound, vibration, left-handed, high-contrast greens
  const SET = Object.assign({ sound: true, haptics: true, lefty: false, cb: false }, (() => { try { return JSON.parse(localStorage.getItem('wildnine-settings')) || {}; } catch (e) { return {}; } })());
  const saveSet = () => { try { localStorage.setItem('wildnine-settings', JSON.stringify(SET)); } catch (e) { /* private mode */ } };
  function buzz(p) { if (!SET.haptics) return; try { if (navigator.vibrate) navigator.vibrate(p); } catch (e) { /* no vibration */ } }
  function defaultPlayer(i) {
    const saved = store.get('wildnine-player-' + i);
    return saved && saved.bag ? saved : { name: i ? 'Player 2' : 'Player 1', bag: E.DEFAULT_BAG.slice(), kit: { ball: 'soft', tech: 'rangefinder' }, models: {} };
  }

  function setupPlayer() {
    const i = SETUP.i, n = MODES[SETUP.mode].players;
    const P = defaultPlayer(i);
    const ARS = i === 0 ? arsenalModels() : null;
    if (ARS) for (const [c, s] of Object.entries(ARS)) if (!P.models[c]) P.models[c] = s;
    const draw = () => {
      const chosen = P.bag.length;
      overlay(`<div class="kicker">${n > 1 ? `Player ${i + 1} of ${n}` : 'Build your bag'}</div>
        <h2>${n > 1 ? 'Who\'s playing?' : 'Your bag'}</h2>
        ${n > 1 ? `<input class="name" id="pname" maxlength="14" value="${esc(P.name)}" aria-label="Player name">` : ''}
        <div class="sect">Pick 6 clubs <small>(${chosen}/6, putter included free)</small></div>
        <div class="clubpick">${E.BAG_ORDER.map(c => { const C = E.CLUBS[c]; return `<button class="cp ${P.bag.includes(c) ? 'on' : ''}" data-c="${c}"><b>${C.name}</b><span>${C.carry} yds</span></button>`; }).join('')}</div>
        <div class="sect">Ball</div>
        <div class="opts">${Object.entries(E.BALLS).map(([k, b]) => `<button class="opt ${P.kit.ball === k ? 'on' : ''}" data-ball="${k}"><b>${b.name}</b><span>${b.desc}</span></button>`).join('')}</div>
        <div class="sect">Tech</div>
        <div class="opts">${Object.entries(E.TECH).map(([k, t]) => `<button class="opt ${P.kit.tech === k ? 'on' : ''}" data-tech="${k}"><b>${t.name}</b><span>${t.desc}</span></button>`).join('')}</div>
        ${ARS && Object.keys(ARS).some(c => P.models[c] === ARS[c]) ? `<div class="done">Filled from your <a href="${SITE}/build-your-bag.html" target="_blank" rel="noopener">Assemble Your Arsenal</a> bag.</div>` : ''}
        <details class="real"><summary>Make it your real bag <small>(optional)</small></summary>
          <p class="fine">Pick the actual models you play, with today's lowest UK prices. Just for show: every club of a type plays the same, so no brand gets an advantage.</p>
          ${realBagPickers(P)}
        </details>
        <button class="primary" id="next" ${chosen === 6 ? '' : 'disabled'}>${chosen === 6 ? (i + 1 < n ? 'Next player' : 'Tee off') : 'Pick ' + (6 - chosen) + ' more'}</button>`);
      $$('.cp').forEach(b => b.onclick = () => {
        const c = b.dataset.c, k = P.bag.indexOf(c);
        if (k >= 0) P.bag.splice(k, 1); else if (P.bag.length < 6) P.bag.push(c);
        keepName(); draw();
      });
      $$('[data-ball]').forEach(b => b.onclick = () => { P.kit.ball = b.dataset.ball; keepName(); draw(); });
      $$('[data-tech]').forEach(b => b.onclick = () => { P.kit.tech = b.dataset.tech; keepName(); draw(); });
      $$('select.model').forEach(s => s.onchange = () => { P.models[s.dataset.cat] = s.value || undefined; keepName(); const d = $('details.real'); const open = d && d.open; draw(); if (open) $('details.real').open = true; });
      $('#next').onclick = once(() => {
        keepName();
        P.bag = E.BAG_ORDER.filter(c => P.bag.includes(c));
        store.set('wildnine-player-' + i, P);
        SETUP.players.push(P); SETUP.i++;
        if (SETUP.i < n) setupPlayer(); else { closeOverlay(); newGame(SETUP); }
      });
    };
    const keepName = () => { const el = $('#pname'); if (el) P.name = el.value.trim() || P.name; };
    draw();
  }

  function catsFor(P) {
    const cats = [];
    for (const c of P.bag) { const cat = E.CLUBS[c].cat; if (!cats.includes(cat)) cats.push(cat); }
    cats.push('putter', 'ball', E.TECH[P.kit.tech].cat);
    return cats;
  }
  function priceNote(m) {
    if (!m) return '';
    if (m.c <= -3) return `${money(m.p)} today, ${-m.c}% below its ${m.days || 90}-day high`;
    return `${money(m.p)} today`;
  }
  function realBagPickers(P) {
    return catsFor(P).map(cat => {
      const list = KIT[cat] || [];
      if (!list.length) return '';
      const sel = P.models[cat];
      const cur = list.find(m => m.s === sel);
      return `<label class="mp"><span>${CAT_LABEL[cat]}</span>
        <select class="model" data-cat="${cat}"><option value="">Any ${CAT_LABEL[cat].toLowerCase()}</option>
        ${list.map(m => `<option value="${m.s}" ${m.s === sel ? 'selected' : ''}>${esc(m.n)}: ${money(m.p)}${m.c <= -3 ? ` (${m.c}%)` : ''}</option>`).join('')}</select>
        ${cur ? `<small>${priceNote(cur)}</small>` : ''}</label>`;
    }).join('');
  }

  // ---------- game state ----------
  function newGame(cfg) {
    const course = E.makeCourse(cfg.seed, cfg.tryWild ? { tryWild: cfg.tryWild } : null);
    if (cfg.tryWild) { course.holes = [course.holes[0]]; course.offers = [[]]; course.name = E.MODS[cfg.tryWild].name + ': try it'; } // just the featured hole
    if (cfg.lesson) { const h = course.holes.find(x => x.num === lessonHole().num) || course.holes[0]; course.holes = [h]; course.name = 'The Practice Ground'; course.offers = [[]]; course.startCard = 'mulligan'; }
    const mode = cfg.mode;
    const sides = mode === 'match' ? [[0], [1]] : mode === 'solo' ? [[0]] : [[0, 1]];
    const startCard = mode === 'scramble' && course.startCard === 'mulligan' ? 'steady' : course.startCard;
    const myBall = look(null, 'ball').ball;
    const cols = [myBall, ['#f4e04d', '#ff8a3d'].includes(myBall) ? '#ffffff' : '#ffd166'];
    S = { cfg, mode, course, h: 0, players: cfg.players.map((p, i) => ({ ...p, col: cols[i], lost: 0 })),
      sides: sides.map(pl => ({ players: pl, hand: [startCard], scores: [] })),
      match: { up: 0, holes: [] }, cur: null, last: null, busy: false, aim: null, anim: null, toastT: 0,
      rival: RIVAL && mode === 'solo' && seedFor(RIVAL.day) === cfg.seed ? RIVAL : null };
    RIVAL = null;
    startHole();
  }
  const hole = () => S.bonus ? S.tenth : S.course.holes[S.h];
  const side = () => S.sides[S.cur.side];
  const player = () => S.players[S.cur.player];
  const multi = () => S.players.length > 1;

  function startHole() {
    const h = hole();
    S.sides.forEach(sd => Object.assign(sd, { ball: { x: h.tee.x, y: h.tee.y }, strokes: 0, swings: 0, done: false, holed: false, history: [], armed: {}, holeFlags: {}, scr: null }));
    S.anim = null; S.busy = false; S.last = null; S.cur = null; S.holeEnded = false; S.shape = null;
    if (S.mode === 'solo') trackStart();
    fitCamera(true);
    if (S.cfg.lesson) { closeOverlay(); S.last = null; nextTurn(); return; }
    showHoleIntro();
  }

  // whose turn is it?
  function nextTurn() {
    if (holeOver()) return endHole();
    let sd = 0, pl;
    if (S.mode === 'match') {
      const live = S.sides.map((s, i) => i).filter(i => !S.sides[i].done);
      live.sort((a, b) => E.dist(S.sides[b].ball, hole().cup) - E.dist(S.sides[a].ball, hole().cup));
      sd = live[0];
      if (live.length > 1 && Math.abs(E.dist(S.sides[live[0]].ball, hole().cup) - E.dist(S.sides[live[1]].ball, hole().cup)) < 0.5 && S.last && S.last.side === sd) sd = live[1];
      pl = S.sides[sd].players[0];
    } else if (S.mode === 'alt') {
      pl = (S.h + S.sides[0].swings) % 2;
    } else if (S.mode === 'scramble') {
      const s0 = S.sides[0];
      if (!s0.scr) s0.scr = { from: { ...s0.ball }, res: [], first: S.h % 2 };
      pl = (s0.scr.first + s0.scr.res.length) % 2;
    } else pl = 0;
    const changed = !S.last || S.last.player !== pl;
    S.cur = { side: sd, player: pl };
    const sdObj = side();
    S.club = E.suggestClub(hole(), sdObj.ball, player().bag.concat('putter'), player().kit);
    fitCamera(!S.last);
    renderHud();
    if (multi() && changed) handoff();
  }

  function holeOver() {
    if (S.mode !== 'match') return S.sides[0].done;
    const [a, b] = S.sides;
    if (a.done && b.done) return true;
    if (a.holed && !b.done && b.strokes >= a.strokes) return true;
    if (b.holed && !a.done && a.strokes >= b.strokes) return true;
    return false;
  }

  function handoff() {
    const P = player(), h = hole(), sd = side();
    const lie = ({ tee: 'on the tee', fairway: 'on the fairway', rough: 'in the rough', sand: 'in a bunker', green: 'on the green' })[E.terrainAt(h, sd.ball)] || '';
    let extra = '';
    if (S.mode === 'scramble' && sd.scr && sd.scr.res.length) extra = `<div class="fine">${esc(S.players[sd.scr.res[0].player].name)} has hit. Your turn from the same spot.</div>`;
    overlay(`<div class="kicker">Hole ${h.num} · Par ${h.par}</div>
      <h2>Over to ${esc(P.name)}</h2>
      <div class="big">${Math.round(E.dist(sd.ball, h.cup))} yards out, ${lie}</div>${extra}
      <button class="primary" id="ready">Ready</button>`);
    $('#ready').onclick = once(closeOverlay);
  }

  // ---------- close putts (28 Nov 2026) ----------
  // Under 11 feet the camera zooms in on the ball and the cup, and a full drag only reaches about three
  // times the distance to the hole, so a thumb has room to judge the strength. The physics are unchanged:
  // the same break, the same lip-outs, the same capture speed. Easier to strike, not easier to sink.
  const CLOSE_YD = 12 / 3; // anything under 12 ft (30 Nov 2026: was 11 ft, and the zoom came too late)
  // on the green, or just off it on the fringe: a putt either way
  const onPuttingSurface = (h, b) => E.terrainAt(h, b) === 'green' || E.dist(b, h.green) <= h.GR + 2.5;
  function closePutt() {
    if (!S || !S.cur || S.bonus) return 0;
    const h = hole(), b = side().ball;
    if (!onPuttingSurface(h, b)) return 0;
    const d = E.dist(b, h.cup);
    return d < CLOSE_YD ? d : 0;
  }
  const closeScaleYd = d => Math.max(4, d * 3); // what a full drag rolls, on a flat green

  // ---------- camera ----------
  let cam = { cx: 200, cy: 320, s: 1 }, camT = null;
  function liveBalls() {
    const out = [];
    for (const sd of S.sides) if (!sd.done) out.push(sd.ball);
    if (S.mode === 'scramble' && S.sides[0].scr) for (const r of S.sides[0].scr.res) if (r.end) out.push(r.end);
    return out.length ? out : [hole().cup];
  }
  function targetCam() {
    const h = hole();
    let balls = liveBalls();
    const near = balls.every(b => E.dist(b, h.green) < 120);
    let pts;
    // close putt: the player about to putt is within 12 ft, so zoom in on that ball and the cup
    // (30 Nov 2026: it used to wait until every ball in the group was close, and framed 15 yards of green)
    const mine = S.cur && !S.busy && !S.anim ? side().ball : null;
    const tight = mine ? onPuttingSurface(h, mine) && E.dist(mine, h.cup) < CLOSE_YD : balls.length && balls.every(b => onPuttingSurface(h, b) && E.dist(b, h.cup) < CLOSE_YD);
    if (tight) {
      if (mine) balls = [mine];
      const m = 4.5; // about 9 yards of green: the line and the break are easy to see
      pts = balls.concat([{ x: h.cup.x - m, y: h.cup.y - m }, { x: h.cup.x + m, y: h.cup.y + m }]);
      let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      for (const p of pts) { x0 = Math.min(x0, p.x); y0 = Math.min(y0, p.y); x1 = Math.max(x1, p.x); y1 = Math.max(y1, p.y); }
      const s = Math.min(cv.width / (x1 - x0 + 3), cv.height / (y1 - y0 + 3));
      return { cx: (x0 + x1) / 2, cy: (y0 + y1) / 2, s };
    }
    if (near) {
      const m = h.GR + 22;
      pts = balls.concat([{ x: h.green.x - m, y: h.green.y - m }, { x: h.green.x + m, y: h.green.y + m }]);
    } else {
      const far = Math.max(...balls.map(b => E.dist(b, h.cup)));
      pts = balls.concat(h.pts.filter(p => E.dist(p, h.cup) <= far + 5), [{ x: h.green.x - 45, y: h.green.y - 45 }, { x: h.green.x + 45, y: h.green.y + 45 }]);
    }
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const p of pts) { x0 = Math.min(x0, p.x); y0 = Math.min(y0, p.y); x1 = Math.max(x1, p.x); y1 = Math.max(y1, p.y); }
    const cx0 = x0, cy0 = y0, cx1 = x1, cy1 = y1; // what must stay on screen: balls, the route in play, the green
    const pad = near ? 18 : 30;
    x0 -= pad; y0 -= pad; x1 += pad; y1 += pad + (near ? 0 : 10);
    let s = Math.min(cv.width / (x1 - x0), cv.height / (y1 - y0));
    // phones are tall and the course is narrow: rather than show dead space past the out-of-bounds line,
    // zoom in until the course fills the width, as far as the tee-to-green picture still fits (padding is what we give up)
    const inset = 2, fillW = cv.width / (E.W + 2 * E.XM - 2 * inset), fillH = cv.height / (E.H - 2 * inset);
    const fitContent = Math.min(cv.width / (cx1 - cx0 + 16), cv.height / (cy1 - cy0 + 16 + (near ? 0 : 22)));
    s = Math.max(s, Math.min(Math.max(fillW, fillH), fitContent));
    // then slide the view so it stays inside the course where it can
    let cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
    const hw = cv.width / s / 2, hh = cv.height / s / 2;
    const clampC = (c, half, lo, hi) => half * 2 >= hi - lo ? (lo + hi) / 2 : Math.min(Math.max(c, lo + half), hi - half);
    cx = clampC(cx, hw, inset - E.XM, E.W + E.XM - inset); cy = clampC(cy, hh, inset, E.H - inset);
    // never at the cost of hiding what matters
    cx = Math.min(Math.max(cx, cx1 + 8 - hw), cx0 - 8 + hw); cy = Math.min(Math.max(cy, cy1 + 8 - hh), cy0 - 8 + hh);
    return { cx, cy, s };
  }
  function fitCamera(snap) { const t = targetCam(); if (snap) { cam = t; camT = null; } else camT = { from: { ...cam }, to: t, t0: performance.now() }; }
  const W2S = p => ({ x: (p.x - cam.cx) * cam.s + cv.width / 2, y: (p.y - cam.cy) * cam.s + cv.height / 2 });

  function resize() {
    const wrap = $('#stage');
    const w = wrap.clientWidth, hgt = wrap.clientHeight;
    const dpr = Math.min(window.devicePixelRatio || 1, 2.5);
    cv.width = Math.round(w * dpr); cv.height = Math.round(hgt * dpr);
    cv.style.width = w + 'px'; cv.style.height = hgt + 'px';
    if (S) fitCamera(true);
  }

  // ---------- drawing ----------
  const COL = { rough: '#3f7a3a', rough2: '#3a7236', fair: '#5fa84e', fair2: '#67b155', green: '#7cc867', fringe: '#6dba5a',
    sand: '#e9d7a6', sandEdge: '#cdb57c', water: '#3b8fc4', waterEdge: '#9fd2ef', tree: '#24512a', treeHi: '#33693a' };
  // Christmas look (14 Dec to 1 Jan, UK date; ?festive=1 to preview) on the ordinary holes. It gets more Christmassy
  // hole by hole (John, 2 Dec 2026), as the "North Pole" sign by each tee counts the miles down: frost, Christmas trees
  // and snow from hole 1; reindeer (2); sleigh tracks and fairy lights along the fairway (3); log cabins and snowmen (4);
  // presents and gingerbread men (5); Christmas-jumper washing lines, stockings and lights round the green (6); garlands,
  // candy canes and a candy-cane flagstick (7); Santa's workshops and elves (8); gingerbread houses, the big tree and
  // Santa's sleigh overhead (9). No lamp posts: from above they look like a cup. Looks only: nothing about how a ball plays, the course of the day or the scoring changes, and the
  // decorations come from their own random stream, so the course's own stream is never touched.
  const FEST = (() => {
    try { if (/[?&]festive=1/.test(location.search)) return true; } catch (e) { /* no location */ }
    const d = new Date(new Date().toLocaleString('en-US', { timeZone: 'Europe/London' })), m = d.getMonth(), dd = d.getDate();
    return (m === 11 && dd >= 14) || (m === 0 && dd <= 1);
  })();
  const FEST_GROUND = ['#c7d6c6', '#cbd9ca', '#cfdccf', '#d4e0d4', '#d9e4da', '#dee8e0', '#e4ece6', '#e9f0eb', '#eef3f1'];
  const festN = h => Math.max(0, Math.min(8, (h.num || 1) - 1)); // 0 on hole 1 .. 8 on hole 9 (and the bonus hole)
  const festCache = new Map();
  // what joins on which hole (n = 0 on hole 1 .. 8 on hole 9), and how much room each needs (world units)
  const FEST_MILES = [900, 750, 600, 450, 300, 180, 90, 25, 0];
  const FEST_ROOM = { cabin: 28, workshop: 32, gingerbread: 22, bigtree: 24, jumpers: 26, garland: 22, sign: 14, trail: 0, reindeer: 10, snowman: 9, presents: 9, gbman: 9, stocking: 8, candy: 8, elf: 8 };
  function festWant(n) {
    return [['sign', 1], ['reindeer', n >= 1 ? Math.min(8, 1 + n) : 0], ['trail', n >= 2 ? (n >= 5 ? 2 : 1) : 0],
      ['cabin', n >= 3 ? 1 + ((n - 3) >> 1) : 0], ['snowman', n >= 3 ? 1 + (n - 3) * 2 : 0],
      ['presents', n >= 4 ? 2 + (n - 4) * 2 : 0], ['gbman', n >= 4 ? 2 + (n - 4) * 2 : 0],
      ['jumpers', n >= 5 ? 1 + (n >= 7 ? 1 : 0) : 0], ['stocking', n >= 5 ? 2 + (n - 5) : 0],
      ['garland', n >= 6 ? 2 + (n - 6) : 0], ['candy', n >= 6 ? 3 + (n - 6) * 2 : 0],
      ['workshop', n >= 7 ? 1 + (n - 7) : 0], ['elf', n >= 7 ? 3 + (n - 7) * 3 : 0],
      ['gingerbread', n >= 8 ? 2 : 0], ['bigtree', n >= 8 ? 1 : 0]];
  }
  function festDecor(h) {
    const key = (S.course && S.course.seed) + ':' + h.num + ':' + (S.bonus ? 'b' : '');
    if (festCache.has(key)) return festCache.get(key);
    const n = festN(h), r = E.mulberry32((h.num * 7919 + 4243) >>> 0), out = [], trails = [], GR = h.GR || 20; // its own stream: the course's is never touched
    const ok = (q, room) => E.terrainAt(h, q) === 'rough' && E.fairDist(h, q) >= h.hw + 14 + room && E.dist(q, h.tee) >= 26 + room && E.dist(q, h.green) >= GR + 22 + room
      && !h.trees.some(t2 => E.dist(t2, q) < t2.r + room * 0.6 + 4) && !out.some(d => E.dist(d, q) < (FEST_ROOM[d.kind] || 8) + room + 4);
    for (const [kind, cnt] of festWant(n)) for (let k = 0, tries = 0; k < cnt && tries < 700; tries++) {
      if (kind === 'trail') { // a sleigh's runner tracks across the snow: two lines, drawn only where they cross the rough
        const a0 = r() * Math.PI * 2, c = { x: r() * E.W, y: 40 + r() * (E.H - 80) }, bend = (r() - 0.5) * 0.012, pts = [];
        for (let i = -90; i <= 90; i += 2.5) { const a = a0 + bend * i, q = { x: c.x + Math.cos(a) * i, y: c.y + Math.sin(a) * i }; pts.push({ q, nx: -Math.sin(a), ny: Math.cos(a), rough: E.terrainAt(h, q) === 'rough' && E.fairDist(h, q) > h.hw + 6 }); }
        trails.push(pts); k++; continue;
      }
      const room = FEST_ROOM[kind] || 8;
      const sf = 0.25 + r() * 0.35, q = kind === 'sign' && tries < 300 ? festAlong(h, sf, (r() < 0.5 ? -1 : 1) * (h.hw + 20 + room + r() * 20)) // beside the fairway, clear of the tee's labels
        : { x: -E.XM + 12 + r() * (E.W + 2 * E.XM - 24), y: 16 + r() * (E.H - 32) };
      if (q.x < -E.XM + 12 || q.x > E.W + E.XM - 12 || q.y < 16 || q.y > E.H - 16 || !ok(q, room)) continue;
      if (kind === 'sign') { // the board points away from the fairway (so it never hangs over it); the plate's arrow points on down the hole
        const c = festAlong(h, sf, 0), dir = q.x >= c.x ? 1 : -1, end = { x: q.x + dir * 50, y: q.y }, mid = { x: q.x + dir * 25, y: q.y };
        if ([mid, end].some(e => E.terrainAt(h, e) !== 'rough' || E.fairDist(h, e) < h.hw + 6 || h.trees.some(t2 => E.dist(t2, e) < t2.r + 6)) || end.x > E.W + E.XM - 6 || end.x < -E.XM + 6) continue;
        Object.assign(q, { dir, sub: n >= 8 ? "\u2605 YOU'RE HERE! \u2605" : '\u25B2 ' + FEST_MILES[n] + ' MILES' });
      }
      Object.assign(q, { kind, a: r() * Math.PI });
      out.push(q); k++;
    }
    out.sort((d1, d2) => d1.y - d2.y);
    const res = { items: out, trails };
    festCache.set(key, res); return res;
  }
  function festAlong(h, f, off) { // a point a fraction f of the way down the fairway, off to one side
    const F = h.fair; let tot = 0; for (let i = 1; i < F.length; i++) tot += E.dist(F[i - 1], F[i]);
    let want = tot * f; for (let i = 1; i < F.length; i++) { const L = E.dist(F[i - 1], F[i]) || 1; if (want <= L || i === F.length - 1) { const u = Math.min(1, want / L), a = F[i - 1], b = F[i];
      return { x: a.x + (b.x - a.x) * u - (b.y - a.y) / L * off, y: a.y + (b.y - a.y) * u + (b.x - a.x) / L * off }; } want -= L; }
    return { x: h.tee.x, y: h.tee.y };
  }
  function festWreath(x, y, r, k) { // a holly wreath with berries and a red bow
    ctx.strokeStyle = '#2e7d32'; ctx.lineWidth = Math.max(1.1, r * 0.55 * k); ctx.beginPath(); ctx.arc(x * k, y * k, r * k, 0, 7); ctx.stroke();
    ctx.fillStyle = '#e53935'; for (let i = 0; i < 5; i++) { const a = i * 1.26 + 0.4; ctx.beginPath(); ctx.arc((x + Math.cos(a) * r) * k, (y + Math.sin(a) * r) * k, Math.max(0.7, 0.24 * r * k), 0, 7); ctx.fill(); }
    ctx.fillStyle = '#c62828'; ctx.beginPath(); ctx.moveTo(x * k, (y + r) * k); ctx.lineTo((x - r * 0.75) * k, (y + r * 1.55) * k); ctx.lineTo((x + r * 0.75) * k, (y + r * 1.55) * k); ctx.fill();
  }
  const XMAS = ['#ff5252', '#ffd740', '#69f0ae', '#40c4ff'];
  function festItem(d, s) { // the decorations that aren't on the North Pole hole already
    const q = W2S(d), fpx = cv.width / (cv.clientWidth || cv.width), t = wildT;
    let k = s * 1.7; ctx.save(); ctx.translate(q.x, q.y);
    const shadow = (w, h2) => { ctx.fillStyle = 'rgba(0,0,0,0.16)'; ctx.beginPath(); ctx.ellipse(2 * k, 2.5 * k, w * k, h2 * k, 0, 0, 7); ctx.fill(); };
    if (d.kind === 'cabin') { // a log cabin: snow on the roof, smoke from the chimney, a wreath on the door, lights under the eaves
      shadow(11, 7); ctx.fillStyle = '#8d5a3b'; ctx.fillRect(-10 * k, -4 * k, 20 * k, 10 * k);
      ctx.strokeStyle = '#5d3a24'; ctx.lineWidth = Math.max(0.6, 0.3 * k); for (let y = -2; y < 6; y += 2) { ctx.beginPath(); ctx.moveTo(-10 * k, y * k); ctx.lineTo(10 * k, y * k); ctx.stroke(); }
      ctx.fillStyle = '#5d3a24'; ctx.fillRect(5 * k, -10.5 * k, 2.4 * k, 5 * k);
      ctx.fillStyle = '#f5f8fb'; ctx.beginPath(); ctx.moveTo(-12 * k, -3 * k); ctx.lineTo(0, -10 * k); ctx.lineTo(12 * k, -3 * k); ctx.closePath(); ctx.fill(); ctx.strokeStyle = '#cfd8dc'; ctx.stroke();
      const f = (t * 0.5 + d.a) % 1; ctx.fillStyle = `rgba(225,225,225,${0.7 * (1 - f)})`; ctx.beginPath(); ctx.arc(6.2 * k + f * 3 * k, -11.5 * k - f * 8 * k, (1 + f * 2.5) * k, 0, 7); ctx.fill();
      ctx.fillStyle = '#ffe082'; ctx.fillRect(-7.6 * k, -0.5 * k, 3.6 * k, 3 * k); ctx.fillRect(4 * k, -0.5 * k, 3.6 * k, 3 * k);
      ctx.fillStyle = '#4e342e'; ctx.fillRect(-1.8 * k, 0.5 * k, 3.6 * k, 5.5 * k); festWreath(0, 2.4, 1.1, k);
      for (let i = 0; i < 9; i++) { ctx.fillStyle = XMAS[i % 4]; ctx.globalAlpha = 0.6 + 0.4 * Math.sin(t * 3 + i); ctx.beginPath(); ctx.arc((-10 + i * 2.5) * k, (-3 + Math.abs(Math.sin(i * 1.3)) * 0.6) * k, 0.65 * k, 0, 7); ctx.fill(); } ctx.globalAlpha = 1;
    } else if (d.kind === 'gbman') { // a gingerbread man, waving
      ctx.rotate((d.a - 1.5) * 0.3); shadow(2.5, 1.5); ctx.strokeStyle = '#b5651d'; ctx.fillStyle = '#b5651d'; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.arc(0, -3.2 * k, 1.7 * k, 0, 7); ctx.fill(); const w = Math.sin(t * 4 + d.a * 5) * 0.7;
      ctx.lineWidth = 1.6 * k; ctx.beginPath(); ctx.moveTo(-2.8 * k, (-1.5 + w) * k); ctx.lineTo(2.8 * k, (-1.5 - w) * k); ctx.stroke();
      ctx.lineWidth = 2.6 * k; ctx.beginPath(); ctx.moveTo(0, -2 * k); ctx.lineTo(0, 1 * k); ctx.stroke();
      ctx.lineWidth = 1.6 * k; ctx.beginPath(); ctx.moveTo(0, 1 * k); ctx.lineTo(-1.7 * k, 3.6 * k); ctx.moveTo(0, 1 * k); ctx.lineTo(1.7 * k, 3.6 * k); ctx.stroke();
      ctx.fillStyle = '#fff'; for (const y of [-1.2, 0, 1]) { ctx.beginPath(); ctx.arc(0, y * k, 0.32 * k, 0, 7); ctx.fill(); }
      ctx.fillStyle = '#e53935'; ctx.fillRect(-0.9 * k, -1.95 * k, 1.8 * k, 0.5 * k);
    } else if (d.kind === 'jumpers') { // a washing line of Christmas jumpers (and a stocking)
      ctx.rotate((d.a - 1.5) * 0.25); ctx.fillStyle = '#6d4c41'; ctx.fillRect(-15 * k, -6 * k, 0.9 * k, 9 * k); ctx.fillRect(14 * k, -6 * k, 0.9 * k, 9 * k);
      ctx.strokeStyle = '#eceff1'; ctx.lineWidth = Math.max(0.6, 0.25 * k); ctx.beginPath(); ctx.moveTo(-14.5 * k, -5.6 * k); ctx.quadraticCurveTo(0, -3.6 * k, 14.5 * k, -5.6 * k); ctx.stroke();
      const cols = [['#c62828', '#fff'], ['#2e7d32', '#ffd23f'], null, ['#1565c0', '#fff']];
      for (let i = 0; i < 4; i++) { ctx.save(); ctx.translate((-10.5 + i * 7) * k, -4.6 * k); ctx.rotate(Math.sin(t * 2 + i) * 0.06);
        if (!cols[i]) { ctx.fillStyle = '#c62828'; ctx.beginPath(); ctx.moveTo(-1 * k, 0); ctx.lineTo(1 * k, 0); ctx.lineTo(1 * k, 3.2 * k); ctx.lineTo(2.7 * k, 4 * k); ctx.lineTo(2 * k, 5.1 * k); ctx.lineTo(-1 * k, 4 * k); ctx.fill(); ctx.fillStyle = '#fff'; ctx.fillRect(-1.3 * k, -0.2 * k, 2.6 * k, 1 * k); }
        else { const [c1, c2] = cols[i]; ctx.fillStyle = c1; ctx.fillRect(-2.3 * k, 0, 4.6 * k, 4.6 * k); ctx.fillRect(-3.8 * k, 0, 1.7 * k, 3.4 * k); ctx.fillRect(2.1 * k, 0, 1.7 * k, 3.4 * k);
          ctx.fillStyle = c2; ctx.fillRect(-2.3 * k, 1.5 * k, 4.6 * k, 0.6 * k); for (const xx of [-1.3, 0, 1.3]) { ctx.beginPath(); ctx.arc(xx * k, 3 * k, 0.38 * k, 0, 7); ctx.fill(); } }
        ctx.restore(); }
    } else if (d.kind === 'garland') { // a garland swagged between two posts, baubles along it and a wreath at each end
      ctx.rotate((d.a - 1.5) * 0.4); const L = 13;
      ctx.fillStyle = '#6d4c41'; ctx.fillRect(-L * k - 0.5 * k, -5 * k, 1 * k, 6 * k); ctx.fillRect(L * k - 0.5 * k, -5 * k, 1 * k, 6 * k);
      ctx.strokeStyle = '#2e7d32'; ctx.lineWidth = Math.max(1.4, 1 * k); ctx.lineCap = 'round'; ctx.beginPath(); ctx.moveTo(-L * k, -4.5 * k);
      ctx.quadraticCurveTo(-L / 2 * k, -1 * k, 0, -4.5 * k); ctx.quadraticCurveTo(L / 2 * k, -1 * k, L * k, -4.5 * k); ctx.stroke();
      for (let i = 1; i < 8; i++) { if (i === 4) continue; const u = i / 8, x = (-L + 2 * L * u), y = -4.5 + 3.5 * Math.sin(((u * 2) % 1) * Math.PI) * 0.5; ctx.fillStyle = XMAS[i % 4]; ctx.beginPath(); ctx.arc(x * k, (y + 0.9) * k, 0.7 * k, 0, 7); ctx.fill(); }
      festWreath(-L, -5.6, 1, k); festWreath(L, -5.6, 1, k);
    } else if (d.kind === 'sign') { // "North Pole, this way": points at the green, and the miles count down hole by hole
      k = Math.max(s * 1.2, 2.2 * fpx); shadow(4, 2);
      ctx.fillStyle = '#6d4c41'; ctx.fillRect(-0.7 * k, -11 * k, 1.4 * k, 13 * k);
      ctx.font = `900 ${Math.max(8 * fpx, 2.4 * k)}px Inter,sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      const txt = 'NORTH POLE', tw = ctx.measureText(txt).width, bw = tw + 2.6 * k, bh = 3.8 * k, dir = d.dir;
      ctx.save(); ctx.translate(0, -9 * k); ctx.scale(dir, 1); ctx.fillStyle = '#fdf6e3'; ctx.strokeStyle = '#c62828'; ctx.lineWidth = Math.max(1, 0.4 * k);
      ctx.beginPath(); ctx.moveTo(-1 * k, -bh / 2); ctx.lineTo(bw, -bh / 2); ctx.lineTo(bw + 2.2 * k, 0); ctx.lineTo(bw, bh / 2); ctx.lineTo(-1 * k, bh / 2); ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.ellipse(bw / 2, -bh / 2, bw / 2, 0.7 * k, 0, Math.PI, 0); ctx.fill(); ctx.restore();
      ctx.fillStyle = '#c62828'; ctx.fillText(txt, dir * (bw / 2 - 0.5 * k), -9 * k);
      ctx.font = `800 ${Math.max(6.5 * fpx, 1.8 * k)}px Inter,sans-serif`; const sw = ctx.measureText(d.sub).width + 2 * k;
      ctx.fillStyle = '#1b5e20'; ctx.fillRect(-sw / 2, -6 * k, sw, 2.8 * k); ctx.fillStyle = '#fff'; ctx.fillText(d.sub, 0, -4.6 * k);
      festWreath(0, -1.2, 1.1, k);
    }
    ctx.restore();
  }
  function drawFestive(h, s) { // before the trees: the hole's decorations and the fairy lights
    const n = festN(h), t = wildT, F = festDecor(h);
    ctx.save(); ctx.strokeStyle = 'rgba(140,160,178,0.6)'; ctx.lineWidth = Math.max(1, 0.45 * s); ctx.lineCap = 'round';
    for (const pts of F.trails) for (const sg of [-1.6, 1.6]) { ctx.beginPath(); let on = false;
      for (const P of pts) { if (!P.rough) { on = false; continue; } const q = W2S({ x: P.q.x + P.nx * sg, y: P.q.y + P.ny * sg }); on ? ctx.lineTo(q.x, q.y) : ctx.moveTo(q.x, q.y); on = true; } ctx.stroke(); }
    ctx.restore();
    for (const d of F.items) {
      if (d.kind === 'reindeer') { const ph = t * 0.12 + d.a * 6, p1 = { x: d.x + Math.cos(ph) * 9, y: d.y + Math.sin(ph) * 6 }, p2 = { x: d.x + Math.cos(ph + 0.05) * 9, y: d.y + Math.sin(ph + 0.05) * 6 };
        drawReindeer(p1, Math.atan2(p2.y - p1.y, p2.x - p1.x), s * 1.35, t * 3 + d.a * 9); }
      else if (['cabin', 'gbman', 'jumpers', 'garland', 'sign'].includes(d.kind)) festItem(d, s);
      else drawDecor('northpole', d, s * 1.9); // bigger than on the North Pole hole, so they read on the whole-hole view
    }
    if (n >= 2 && h.fair) { // fairy lights along both edges of the fairway, every one lit
      let m = 0; ctx.save();
      for (let i = 1; i < h.fair.length; i++) { const a = h.fair[i - 1], b = h.fair[i], L = Math.hypot(b.x - a.x, b.y - a.y) || 1, u = { x: (b.x - a.x) / L, y: (b.y - a.y) / L }, nn = { x: -u.y, y: u.x };
        for (let d = 0; d < L; d += 10) for (const sg of [-1, 1]) { m++; const q = W2S({ x: a.x + u.x * d + nn.x * sg * (h.hw + 3), y: a.y + u.y * d + nn.y * sg * (h.hw + 3) });
          ctx.fillStyle = XMAS[m % 4]; ctx.globalAlpha = 0.6 + 0.4 * Math.sin(t * 3 + m); ctx.beginPath(); ctx.arc(q.x, q.y, Math.max(2.6, 1.05 * s), 0, 7); ctx.fill(); } }
      if (n >= 5) { const G = h.green, R = (h.GR || 20) + 3; for (let i = 0; i < 36; i++) { const a = i / 36 * Math.PI * 2, q = W2S({ x: G.x + Math.cos(a) * R, y: G.y + Math.sin(a) * R }); // and round the green
        ctx.fillStyle = XMAS[i % 4]; ctx.globalAlpha = 0.6 + 0.4 * Math.sin(t * 3 + i); ctx.beginPath(); ctx.arc(q.x, q.y, Math.max(2.4, 0.95 * s), 0, 7); ctx.fill(); } }
      ctx.restore();
    }
  }
  function drawFestSleigh(h, s) { // hole 9: Santa's sleigh and reindeer cross the sky every 16 seconds
    const t = wildT % 16, f = t / 9; if (f > 1) return;
    const x = -E.XM - 60 + f * (E.W + 2 * E.XM + 120), y = E.H * 0.22 + Math.sin(f * Math.PI) * -40, ang = -0.08;
    for (let i = 0; i < 4; i++) drawReindeer({ x: x + 16 + i * 9 + (i % 2) * 2, y: y + (i % 2 ? 3 : -3) }, ang, s * 0.8, wildT * 9 + i);
    const q = W2S({ x, y }), k = s * 1.7; ctx.save(); ctx.translate(q.x, q.y); ctx.rotate(ang);
    for (let i = 1; i < 9; i++) { ctx.fillStyle = `rgba(255,236,130,${0.7 - i * 0.07})`; ctx.beginPath(); ctx.arc(-6 * k - i * 3 * k, Math.sin(wildT * 8 + i) * k, (1.2 - i * 0.1) * k, 0, 7); ctx.fill(); }
    ctx.fillStyle = '#c62828'; ctx.beginPath(); ctx.roundRect ? ctx.roundRect(-5 * k, -3 * k, 9 * k, 6 * k, 2 * k) : ctx.rect(-5 * k, -3 * k, 9 * k, 6 * k); ctx.fill();
    ctx.strokeStyle = '#ffd23f'; ctx.lineWidth = Math.max(1, 0.6 * k); ctx.beginPath(); ctx.moveTo(-6 * k, 3.6 * k); ctx.lineTo(6 * k, 3.6 * k); ctx.stroke();
    ctx.fillStyle = '#e53935'; ctx.beginPath(); ctx.arc(0, 0, 1.8 * k, 0, 7); ctx.fill(); ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(0.4 * k, -0.6 * k, 0.9 * k, 0, 7); ctx.fill();
    ctx.restore();
  }
  function drawSnowfall() { // screen-space flakes, drifting gently; drawn over the hole, heavier hole by hole
    const t = performance.now() / 1000, W = cv.width, H = cv.height, k = W / cv.clientWidth, n = 36 + festN(hole()) * 11;
    ctx.save(); ctx.fillStyle = 'rgba(255,255,255,0.85)';
    for (let i = 0; i < n; i++) { const x = ((i * 97.3 + t * (8 + (i % 4) * 3) + Math.sin(t * 0.7 + i) * 12) % W + W) % W, y = ((i * 151.7 + t * (22 + (i % 5) * 6)) * k % H + H) % H; ctx.beginPath(); ctx.arc(x, y, (0.9 + (i % 3) * 0.6) * k, 0, 7); ctx.fill(); }
    ctx.restore();
  }
  function ell(e, grow) {
    ctx.save(); const c = W2S(e); ctx.translate(c.x, c.y); ctx.rotate(e.rot || 0);
    ctx.beginPath(); ctx.ellipse(0, 0, (e.rx + (grow || 0)) * cam.s, (e.ry + (grow || 0)) * cam.s, 0, 0, Math.PI * 2); ctx.restore();
  }
  function drawBall(p, z, col, ring) {
    const s = cam.s, q = W2S(p), px = cv.width / (cv.clientWidth || cv.width), r = Math.max(4.2, Math.min(1.7 * s, 9 * px)); // capped, so a close-up never shows a beach ball
    ctx.fillStyle = 'rgba(0,0,0,0.3)'; ctx.beginPath(); ctx.ellipse(q.x + 1, q.y + 1.5, r, r * 0.7, 0, 0, 7); ctx.fill();
    const lift = z * s * 0.55;
    ctx.fillStyle = col; ctx.beginPath(); ctx.arc(q.x, q.y - lift, r * (1 + z / 120), 0, 7); ctx.fill();
    ctx.strokeStyle = ring ? '#ff5d8f' : 'rgba(0,0,0,0.3)'; ctx.lineWidth = ring ? 2.5 : 1; ctx.stroke();
  }

  function draw() {
    // slow motion: the camera punches in on the cup so it reads as a replay, not as lag
    const sk = slowLevel(), camBase = cam;
    if (sk > 0.01 && S.anim) { const c = hole().cup, z = 1 + 1.1 * sk * sk * (3 - 2 * sk) / 1; cam = { ...cam, cx: cam.cx + (c.x - cam.cx) * sk * 0.85, cy: cam.cy + (c.y - cam.cy) * sk * 0.85, s: cam.s * z }; }
    try { drawScene(); } finally { cam = camBase; }
    if (FEST && !hole().wild) { if (festN(hole()) >= 8) { const s0 = cam.s; drawFestSleigh(hole(), s0); } drawSnowfall(); }
    drawSlowScreen();
    if (!S.callout) drawClipCap();
    drawCallout();
    drawParty();
  }
  function drawScene() {
    const h = hole(), s = cam.s;
    const shk = S.shake ? performance.now() - S.shake : 1e9;
    const sd_ = S.shakeBig ? 1100 : 320; ctx.save(); if (shk >= 0 && shk < sd_) { const a = (1 - shk / sd_) * (S.shakeBig ? 10 : 5) * (cv.width / cv.clientWidth); ctx.translate((Math.random() - 0.5) * a, (Math.random() - 0.5) * a); }
    if (h.wild && S.cur && !S.busy) h.wstate = { stroke: side().strokes };
    drawTerrain(h, s);
    if (h.wild) drawWild(h, s);
    drawBoards(h);
    drawGhost(h);
    drawRival(h);
    drawRide(h);
    if (S.aim && !S.busy) drawAim();
    // balls: other sides first, then scramble markers, then the active ball
    S.sides.forEach((sd, i) => {
      if (sd.done || (S.cur && i === S.cur.side)) return;
      drawBall(sd.ball, 0, S.players[sd.players[0]].col, false);
    });
    if (S.mode === 'scramble' && S.sides[0].scr) {
      for (const r of S.sides[0].scr.res) if (r.end && !r.holed && !r.pen) drawBall(r.end, 0, S.players[r.player].col, false);
    }
    if (S.anim && S.anim.idx > 1 && S.cur && S.cur.player === 0) drawTrail(S.anim);
    if (S.cur) {
      const sd = side();
      drawSlowWorld();
      drawFx();
      if (S.anim) { if (!(S.anim.holed && S.anim.done)) drawBall(S.anim.cur, S.anim.z || 0, player().col, multi()); }
      else if (!sd.done) drawBall(sd.ball, 0, player().col, multi());
    }
    if (S.cur && !S.anim && !S.busy) {
      const sd = side();
      if (!sd.done) {
        const lbl = S.aim ? null : (S.bonus ? 'Blind shot' : Math.round(E.dist(sd.ball, h.cup)) + ' yds to pin');
        if (lbl) pill(W2S(sd.ball), lbl, -1);
      }
    }
    // fog (the GPS watch sees through it)
    const ref = S.cur ? side().ball : h.tee;
    if (h.mod === 'fog' && E.dist(ref, h.green) > 150 && !(S.cur && player().kit.tech === 'gps')) {
      const p = W2S(ref);
      const grd = ctx.createRadialGradient(p.x, p.y, 120 * s, p.x, p.y, 155 * s);
      grd.addColorStop(0, 'rgba(226,232,232,0)'); grd.addColorStop(1, 'rgba(226,232,232,0.96)');
      ctx.fillStyle = grd; ctx.fillRect(0, 0, cv.width, cv.height);
    }
    vignette();
    brandBug(h);
    ctx.restore();
  }


  // ---------- the course, drawn properly ----------
  const TEX = {};
  function grassTex(base, seed) {
    // a small tile of speckled grass, so the rough reads as turf rather than flat paint
    if (TEX[base]) return TEX[base];
    const c = document.createElement('canvas'); c.width = c.height = 64; const x = c.getContext('2d');
    x.fillStyle = base; x.fillRect(0, 0, 64, 64);
    let r = seed || 7; const rnd = () => (r = (r * 16807) % 2147483647) / 2147483647;
    for (let i = 0; i < 420; i++) { const l = rnd() < 0.5; x.fillStyle = l ? 'rgba(255,255,255,0.05)' : 'rgba(0,0,0,0.07)'; x.fillRect(rnd() * 64, rnd() * 64, 1 + rnd() * 1.5, 1 + rnd() * 2.5); }
    return (TEX[base] = ctx.createPattern(c, 'repeat'));
  }
  function worldPattern(p, scaleK) {
    if (p && p.setTransform && window.DOMMatrix) { const o = W2S({ x: 0, y: 0 }); p.setTransform(new DOMMatrix().translateSelf(o.x, o.y).scaleSelf(scaleK, scaleK)); }
    return p;
  }
  function pathOf(pts) { ctx.beginPath(); pts.forEach((p, i) => i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)); }
  // ---------- featured holes (Wild West, Pirate Cove, Volcano) ----------
  const WP = p => W2S(p);
  function rrect(R, s, fill, stroke, lw) { // a rotated world rectangle
    const c = WP(R); ctx.save(); ctx.translate(c.x, c.y); ctx.rotate(R.a || 0);
    ctx.fillStyle = fill; ctx.fillRect(-R.w / 2 * s, -R.h / 2 * s, R.w * s, R.h * s);
    if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw || 2; ctx.strokeRect(-R.w / 2 * s, -R.h / 2 * s, R.w * s, R.h * s); }
    ctx.restore();
  }
  function dashTo(a, b, col, s) { const p = WP(a), q = WP(b); ctx.save(); ctx.strokeStyle = col; ctx.lineWidth = Math.max(2, s * 0.6); ctx.setLineDash([6, 5]); ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(q.x, q.y); ctx.stroke(); ctx.restore(); }
  function arrowHead(a, b, col, s) { const q = WP(b), p = WP(a), an = Math.atan2(q.y - p.y, q.x - p.x), L = Math.max(8, 3 * s); ctx.fillStyle = col; ctx.beginPath(); ctx.moveTo(q.x, q.y); ctx.lineTo(q.x - Math.cos(an - 0.45) * L, q.y - Math.sin(an - 0.45) * L); ctx.lineTo(q.x - Math.cos(an + 0.45) * L, q.y - Math.sin(an + 0.45) * L); ctx.fill(); }
  // featured-hole labels: shown on the tee before the first shot, then they fade so the course is clean.
  // Tap the hole's name chip to see them again for a few seconds. Live status labels (force) always show.
  let labelA = 1;
  // labels never sit on top of each other: one drawn where another already is moves down until it's clear (4 Dec 2026)
  let labelBoxes = [];
  function label(p, txt, s, force) { const a = force ? 1 : labelA; if (a < 0.02) return; const q = { ...WP(p) }, dpr = cv.width / cv.clientWidth; ctx.save(); ctx.globalAlpha = a; ctx.font = `800 ${Math.round(11 * dpr)}px Inter,system-ui,sans-serif`; const w = ctx.measureText(txt).width + 10 * dpr;
    for (let k = 0; k < 6 && labelBoxes.some(b => Math.abs(b.x - q.x) < (b.w + w) / 2 && Math.abs(b.y - q.y) < 19 * dpr); k++) q.y += 20 * dpr;
    labelBoxes.push({ x: q.x, y: q.y, w }); ctx.fillStyle = 'rgba(12,20,14,0.72)'; ctx.beginPath(); ctx.roundRect ? ctx.roundRect(q.x - w / 2, q.y - 9 * dpr, w, 18 * dpr, 9 * dpr) : ctx.rect(q.x - w / 2, q.y - 9 * dpr, w, 18 * dpr); ctx.fill(); ctx.fillStyle = '#ffd23f'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(txt, q.x, q.y + 0.5); ctx.restore(); }
  function drawIslands(h, s) {
    for (const e of h.wild.islands) { ell({ ...e }, 3); ctx.fillStyle = 'rgba(214,236,246,0.6)'; ctx.fill(); ell(e, 0); ctx.fillStyle = '#e9d7a6'; ctx.fill(); ell(e, -6); ctx.fillStyle = worldPattern(grassTex(COL.rough, 11), Math.max(1, s * 0.45)); ctx.fill(); }
    const sb = h.wild.sandbar;
    if (E.tideLow(h)) { const a = WP(sb.a), b = WP(sb.b); ctx.save(); ctx.lineCap = 'round'; ctx.strokeStyle = '#e9d7a6'; ctx.lineWidth = sb.w * 2 * s; ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke(); ctx.restore(); }
  }
  function drawLava(w, s) {
    ell(w, 2.5); ctx.fillStyle = '#2a2523'; ctx.fill();
    ell(w, 0.5); ctx.fillStyle = '#ff6a00'; ctx.fill();
    ell(w, -3.5); ctx.fillStyle = '#ffb300'; ctx.fill();
    const c = WP(w), t = performance.now() / 600;
    ctx.save(); ell(w, -2); ctx.clip(); ctx.fillStyle = 'rgba(255,240,180,0.55)';
    for (let i = -3; i <= 3; i++) { const x = c.x + Math.cos(w.rot || 0) * i * w.rx * 0.28 * s, y = c.y + Math.sin(w.rot || 0) * i * w.rx * 0.28 * s; ctx.beginPath(); ctx.arc(x, y, (1.2 + 0.6 * Math.sin(t + i)) * s, 0, 7); ctx.fill(); }
    ctx.restore();
  }
  function themeTree(WT, tr, s) {
    const p = WP(tr), R = tr.r * s;
    if (WT === 'west') { // saguaro cactus
      ctx.fillStyle = '#2f6b35'; ctx.strokeStyle = '#24512a'; ctx.lineWidth = Math.max(1, R * 0.08);
      const bar = (x, y, w2, h2) => { ctx.beginPath(); ctx.roundRect ? ctx.roundRect(p.x + x * R, p.y + y * R, w2 * R, h2 * R, w2 * R / 2) : ctx.rect(p.x + x * R, p.y + y * R, w2 * R, h2 * R); ctx.fill(); ctx.stroke(); };
      bar(-0.18, -0.95, 0.36, 1.5); bar(-0.62, -0.55, 0.26, 0.6); bar(-0.62, -0.12, 0.5, 0.22); bar(0.36, -0.75, 0.26, 0.55); bar(0.12, -0.35, 0.5, 0.22);
    } else if (WT === 'pirate' || WT === 'splash') { // palm
      ctx.strokeStyle = '#2e7d32'; ctx.lineCap = 'round'; ctx.lineWidth = Math.max(2, R * 0.32);
      for (const [c, d] of [[1, 0], [-1, 0], [0.7, 0.8], [-0.7, 0.8], [0.6, -0.8], [-0.6, -0.8]]) { ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.quadraticCurveTo(p.x + c * R * 0.6, p.y + d * R * 0.6 - R * 0.3, p.x + c * R, p.y + d * R); ctx.stroke(); }
      ctx.fillStyle = '#7a5a2b'; ctx.beginPath(); ctx.arc(p.x, p.y, R * 0.18, 0, 7); ctx.fill();
    } else if (WT === 'arcade') { // a glowing light pylon
      ctx.save(); ctx.shadowColor = '#00e5ff'; ctx.shadowBlur = 10; ctx.strokeStyle = '#00e5ff'; ctx.lineWidth = Math.max(1.2, R * 0.12); ctx.beginPath(); for (let k = 0; k < 6; k++) { const a = k * Math.PI / 3; k ? ctx.lineTo(p.x + Math.cos(a) * R * 0.8, p.y + Math.sin(a) * R * 0.8) : ctx.moveTo(p.x + Math.cos(a) * R * 0.8, p.y + Math.sin(a) * R * 0.8); } ctx.closePath(); ctx.stroke();
      ctx.fillStyle = 'rgba(0,229,255,0.12)'; ctx.fill(); ctx.fillStyle = '#ff9100'; ctx.beginPath(); ctx.arc(p.x, p.y, R * 0.18, 0, 7); ctx.fill(); ctx.restore();
    } else if (WT === 'northpole') { // a snowy Christmas tree with baubles
      for (const [rr2, col] of [[1, '#1b5e20'], [0.72, '#2e7d32'], [0.45, '#388e3c']]) { ctx.fillStyle = col; ctx.beginPath(); for (let k = 0; k < 8; k++) { const a = k * Math.PI / 4, r2 = (k % 2 ? 0.6 : 1) * R * rr2; k ? ctx.lineTo(p.x + Math.cos(a) * r2, p.y + Math.sin(a) * r2) : ctx.moveTo(p.x + Math.cos(a) * r2, p.y + Math.sin(a) * r2); } ctx.closePath(); ctx.fill(); }
      ctx.fillStyle = 'rgba(255,255,255,0.85)'; ctx.beginPath(); ctx.arc(p.x - 0.3 * R, p.y - 0.35 * R, 0.24 * R, 0, 7); ctx.fill();
      const tw = wildT * 2 + tr.x; for (const [dx, dy, c] of [[0.5, 0.1, '#e53935'], [-0.45, 0.35, '#ffd23f'], [0.1, -0.55, '#42a5f5'], [0.2, 0.5, '#e53935']]) { ctx.fillStyle = c; ctx.globalAlpha = 0.6 + 0.4 * Math.sin(tw + dx * 9); ctx.beginPath(); ctx.arc(p.x + dx * R, p.y + dy * R, Math.max(1.2, 0.12 * R), 0, 7); ctx.fill(); } ctx.globalAlpha = 1;
    } else if (WT === 'space') { // a rock spire on the moon's surface
      ctx.fillStyle = 'rgba(0,0,0,0.35)'; ctx.beginPath(); ctx.ellipse(p.x + R * 0.25, p.y + R * 0.3, R * 0.9, R * 0.6, 0, 0, 7); ctx.fill();
      for (const [dx, dy, rr, c] of [[0, 0, 0.8, '#5c6170'], [-0.35, -0.25, 0.45, '#757b8c'], [0.3, -0.1, 0.38, '#8a90a1']]) { ctx.fillStyle = c; ctx.beginPath(); ctx.arc(p.x + dx * R, p.y + dy * R, R * rr, 0, 7); ctx.fill(); }
    } else if (WT === 'mountain') { // snowy pine
      for (const [rr2, col] of [[1, '#1f4d3a'], [0.72, '#2a6249'], [0.45, '#357a5a']]) { ctx.fillStyle = col; ctx.beginPath(); for (let k = 0; k < 8; k++) { const a = k * Math.PI / 4, r2 = (k % 2 ? 0.6 : 1) * R * rr2; k ? ctx.lineTo(p.x + Math.cos(a) * r2, p.y + Math.sin(a) * r2) : ctx.moveTo(p.x + Math.cos(a) * r2, p.y + Math.sin(a) * r2); } ctx.closePath(); ctx.fill(); }
      ctx.fillStyle = 'rgba(255,255,255,0.85)'; for (const [dx, dy, r2] of [[-0.3, -0.35, 0.28], [0.25, -0.1, 0.22], [-0.05, 0.3, 0.2]]) { ctx.beginPath(); ctx.arc(p.x + dx * R, p.y + dy * R, r2 * R, 0, 7); ctx.fill(); }
    } else { // charred tree
      ctx.fillStyle = '#5a4f47'; for (const [dx, dy, rr] of [[0, 0, 0.8], [-0.4, -0.3, 0.5], [0.4, -0.2, 0.5]]) { ctx.beginPath(); ctx.arc(p.x + dx * R, p.y + dy * R, R * rr, 0, 7); ctx.fill(); }
      ctx.fillStyle = 'rgba(255,106,0,0.35)'; ctx.beginPath(); ctx.arc(p.x - R * 0.2, p.y - R * 0.25, R * 0.18, 0, 7); ctx.fill();
    }
  }
  // the featured-hole clock: seconds since this hole started, for everything that moves in real time
  let wildT = 0, wildKey = null, wildLastT = null, wildFx = { next: {}, rocks: [], puffs: [], shake: 0, erupt: -99 };
  function wildClock(tnow) {
    const key = S && S.cur && S.course ? S.course.seed + ':' + S.h + ':' + (S.bonus ? 'b' : '') : null;
    const dt = wildLastT == null ? 0 : Math.min(0.1, (tnow - wildLastT) / 1000); wildLastT = tnow;
    if (key !== wildKey) { wildKey = key; wildT = 0; wildFx = { next: {}, rocks: [], puffs: [], shake: 0, erupt: -99 }; }
    wildT += dt;
    const h = S && S.cur ? hole() : null;
    if (h && h.wild && !S.bonus) wildTick(h, dt);
    else if (cv.style.transform) cv.style.transform = '';
  }
  const every = (k, gap) => { if (wildT >= (wildFx.next[k] ?? 0)) { wildFx.next[k] = wildT + gap; return true; } return false; };
  // ambient sound, cannon fire, eruptions and the screen shake that goes with them
  function wildTick(h, dt) {
    const W0 = h.wild, th = W0.theme;
    if (th === 'west') {
      const tn = E.trainAt(h, wildT);
      if (tn.dir && every('chuff', 0.42)) sfx('chuff', 0.6);
      if (every('whistle', 11 + (wildT % 5))) sfx('whistle');
    } else if (th === 'pirate') {
      if (every('waves', 3.2)) sfx('waves');
      if (every('cannon', 2.6)) { // the ships take turns to fire
        const from = W0.ships[Math.floor(wildT / 2.6) % 2], to = W0.ships.find(q => q !== from);
        const miss = { x: to.x + (Math.random() - 0.5) * 30, y: to.y + (Math.random() - 0.5) * 22 };
        wildFx.rocks.push({ a: { x: from.x, y: from.y }, b: miss, t0: wildT, dur: 1.1, ball: true });
        wildFx.puffs.push({ x: from.x, y: from.y, t0: wildT, r: 7, col: '235,235,235' });
        sfx('boom', 0.7);
      }
    } else if (th === 'park') {
      // a fairground organ tune, the coaster rattling round, and a whoop on the big drop
      const tune = [523, 659, 784, 659, 698, 880, 784, 0, 587, 698, 880, 698, 659, 784, 523, 0];
      if (every('organ', 0.32)) { const f = tune[Math.floor(wildT / 0.32) % tune.length]; if (f) sfx('organ', f); }
      if (every('rattle', 0.18)) sfx('rattle', 0.5);
      const lap = (wildT / E.COASTER_LAP + W0.coaster.ph) % 1;
      if (lap < 0.02 && every('whee', 2)) sfx('whee');
      if (every('bonk', 1.7 + (wildT % 1.3))) sfx('bonk', 0.4);
    } else if (th === 'splash') {
      if (every('waves', 2.8)) sfx('waves');
      if (every('splashy', 1.9 + (wildT % 1.7))) { sfx('plop'); const P = E.wavePool(h); wildFx.puffs.push({ x: P.x + (Math.random() - 0.5) * P.rx, y: P.y + (Math.random() - 0.5) * P.ry, t0: wildT, r: 6, col: '214,236,246' }); }
      if (every('slidewhoosh', 6.5)) sfx('slidewhoosh');
      if (every('lifeguard', 17)) sfx('lifeguard');
      const f = E.cannonFiring(h, wildT); if (f >= 0 && every('jetspray', 0.25)) sfx('jetspray', 0.6);
      if (f >= 0 && every('cannonpuff' + f, 1.5)) { const C = W0.cannons, from = f === 0 ? C.a : C.b; wildFx.puffs.push({ x: from.x, y: from.y, t0: wildT, r: 5, col: '214,236,246' }); }
    } else if (th === 'mountain') {
      if (every('wind', 2.6)) sfx('windhowl', 0.6 + 0.4 * Math.sin(wildT * 0.3));
      if (every('eagle', 13 + (wildT % 4))) sfx('eaglecry');
      if (every('growl', 9 + (wildT % 3))) sfx('growl');
      if (every('avalanche', 21)) { wildFx.erupt = wildT; wildFx.shake = 0.6; sfx('rumble', 1.2); buzz([80, 60, 120]); }
      if (wildFx.shake > 0) { wildFx.shake -= dt; const k = Math.max(0, wildFx.shake) * 2; cv.style.transform = k > 0.05 ? `translate(${(Math.random() - 0.5) * k}px, ${(Math.random() - 0.5) * k}px)` : ''; }
    } else if (th === 'northpole') {
      const sl = E.sleighAt(h, wildT);
      if (sl.fly) { if (every('bells', 0.32)) sfx('bells', 1); if (!wildFx.hoho) { wildFx.hoho = 1; sfx('hoho'); buzz([40, 40, 40]); } }
      else { wildFx.hoho = 0; if (sl.wait <= 3 && every('tock', 1)) sfx('tock', 1.5); }
      if (every('clank', 0.7)) sfx('clank', 0.35);
      if (every('jingle', 9 + (wildT % 3))) sfx('bells', 0.4);
    } else if (th === 'space') {
      if (every('hum', 2.5)) sfx('hum', 1);
      if (every('blips', 3.1 + (wildT % 1.3))) sfx('blip');
      if (every('whoom', 6)) sfx('whoom', 0.35);
    } else if (th === 'arcade') {
      const tune = [659, 0, 784, 659, 523, 0, 587, 659, 784, 880, 784, 0, 659, 523, 587, 0];
      if (every('chip', 0.2)) { const f2 = tune[Math.floor(wildT / 0.2) % tune.length]; if (f2) sfx('chip', f2); }
      if (every('blips', 2.3 + (wildT % 1.1))) sfx('blip');
      const gp = E.gobblerAt(h, wildT); if (every('chomp', 0.45)) sfx('chomp', 0.35);
      void gp;
    } else {
      if (every('rumble', 2.4)) sfx('rumble', 0.35);
      if (every('erupt', 13)) { // an eruption: shake, boom, rocks across the map
        wildFx.erupt = wildT; wildFx.shake = 1.4; sfx('erupt'); buzz([180, 70, 260, 70, 360]);
        const c = W0.cone;
        for (let i = 0; i < 14; i++) {
          const a = Math.random() * Math.PI * 2, d = 60 + Math.random() * 260;
          const b = { x: Math.max(-XMg + 10, Math.min(EW + XMg - 10, c.x + Math.cos(a) * d)), y: Math.max(20, Math.min(EH - 20, c.y + Math.sin(a) * d)) };
          wildFx.rocks.push({ a: { ...c }, b, t0: wildT + Math.random() * 0.8, dur: 1.2 + Math.random() * 0.9 });
        }
      }
      if (wildFx.shake > 0) {
        wildFx.shake -= dt; const k = Math.max(0, wildFx.shake) * 3.2;
        cv.style.transform = k > 0.05 ? `translate(${(Math.random() - 0.5) * k}px, ${(Math.random() - 0.5) * k}px)` : '';
      }
    }
    // rocks and cannonballs that have landed leave a puff and are cleared
    wildFx.rocks = wildFx.rocks.filter(q => {
      if (wildT - q.t0 < q.dur) return true;
      const tt = E.terrainAt(h, q.b), wet = tt === 'water';
      wildFx.puffs.push({ x: q.b.x, y: q.b.y, t0: wildT, r: q.ball ? 6 : 8, col: wet ? (th === 'volcano' ? '255,140,40' : '214,236,246') : '150,140,130' });
      if (q.ball && wet && Math.random() < 0.5) sfx('plop');
      return false;
    });
    wildFx.puffs = wildFx.puffs.filter(q => wildT - q.t0 < 1.2);
  }
  const XMg = 40, EW = 400, EH = 640; // the world box the scenery stays in (engine units)

  function drawWild(h, s) {
    const W0 = h.wild, t = wildT;
    const want = (S.cur && side().strokes === 0 && !S.busy) || t < (wildFx.helpUntil || 0) ? 1 : 0;
    wildFx.la = wildFx.la == null ? want : wildFx.la + (want - wildFx.la) * 0.08; labelA = wildFx.la;
    if (W0.decor) for (const d of W0.decor) drawDecor(W0.theme, d, s);
    if (W0.theme === 'west') {
      // tumbleweeds rolling across the whole map on the wind
      for (let i = 0; i < 4; i++) {
        const span = EW + 2 * XMg + 60, sp = 9 + i * 3, x = -XMg - 30 + ((t * sp + i * 137) % span), y = 120 + ((i * 151) % (EH - 220)) + Math.sin(t * 2 + i) * 6;
        const q = W2S({ x, y }), R = Math.max(5, 2.4 * s), rot = t * sp / 2.4;
        ctx.save(); ctx.translate(q.x, q.y + Math.abs(Math.sin(t * 5 + i)) * -R * 0.5); ctx.rotate(rot); ctx.strokeStyle = '#a5824a'; ctx.lineWidth = Math.max(1.2, s * 0.3);
        for (let k = 0; k < 7; k++) { ctx.beginPath(); ctx.ellipse(0, 0, R, R * (0.35 + 0.1 * k), k * 0.45, 0, 7); ctx.stroke(); }
        ctx.restore();
      }
      // horses galloping their loops
      for (const ho of W0.horses || []) {
        const a = t * ho.sp + ho.ph, p = { x: ho.x + Math.cos(a) * ho.rx, y: ho.y + Math.sin(a) * ho.ry }, v = { x: -Math.sin(a) * ho.rx, y: Math.cos(a) * ho.ry };
        drawHorse(p, Math.atan2(v.y, v.x), ho.col, s, t * 9 + ho.ph);
      }
      // rails, sleepers and the two stations
      const T = W0.train, a = W2S(T.a), b = W2S(T.b), u = { x: (T.b.x - T.a.x) / T.len, y: (T.b.y - T.a.y) / T.len }, n = { x: -u.y, y: u.x };
      ctx.save(); ctx.strokeStyle = '#6b5a45'; ctx.lineWidth = 7 * s; ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
      ctx.strokeStyle = '#4a3a28'; ctx.lineWidth = Math.max(1.5, 1.2 * s);
      for (let d = 0; d <= T.len; d += 4) { const p = W2S({ x: T.a.x + u.x * d, y: T.a.y + u.y * d }); ctx.beginPath(); ctx.moveTo(p.x - n.x * 4.5 * s, p.y - n.y * 4.5 * s); ctx.lineTo(p.x + n.x * 4.5 * s, p.y + n.y * 4.5 * s); ctx.stroke(); }
      ctx.strokeStyle = '#9aa0a6'; ctx.lineWidth = Math.max(1, 0.6 * s);
      for (const k of [-1.8, 1.8]) { ctx.beginPath(); ctx.moveTo(a.x + n.x * k * s, a.y + n.y * k * s); ctx.lineTo(b.x + n.x * k * s, b.y + n.y * k * s); ctx.stroke(); }
      ctx.restore();
      for (const st of [T.a, T.b]) { rrect({ x: st.x, y: st.y, w: 18, h: 10, a: Math.atan2(u.y, u.x) }, s, '#8a5a2b', '#4a2e14', 2); rrect({ x: st.x, y: st.y, w: 14, h: 6, a: Math.atan2(u.y, u.x) }, s, '#a8743f'); }
      // the train, running now: engine, tender, two carriages, steam
      const tn = E.trainAt(h, t), ang = Math.atan2(u.y, u.x), dir = tn.dir || 1;
      const cars = [['#2b2b2b', 14], ['#3a3a3a', 9], ['#6b3b1d', 13], ['#7a4524', 13]];
      let off = 18;
      cars.forEach(([col, len], i) => {
        off -= (i ? (cars[i - 1][1] + len) / 2 + 1.5 : 0);
        const c = { x: tn.p.x + u.x * off * dir, y: tn.p.y + u.y * off * dir };
        rrect({ x: c.x + 0.8, y: c.y + 1, w: len, h: 8, a: ang }, s, 'rgba(0,0,0,0.25)');
        rrect({ x: c.x, y: c.y, w: len, h: 8, a: ang }, s, col, '#151515', 1.5);
        if (i === 0) { const f = { x: c.x + u.x * 6 * dir, y: c.y + u.y * 6 * dir }; rrect({ x: f.x, y: f.y, w: 3, h: 9, a: ang }, s, '#8b1d1d'); const ch = W2S({ x: c.x + u.x * 3 * dir, y: c.y + u.y * 3 * dir }); ctx.fillStyle = '#111'; ctx.beginPath(); ctx.arc(ch.x, ch.y, 1.6 * s, 0, 7); ctx.fill(); }
        if (i >= 2) { ctx.fillStyle = 'rgba(255,215,120,0.8)'; for (const k of [-0.3, 0.3]) { const w = W2S({ x: c.x + u.x * len * k, y: c.y + u.y * len * k }); ctx.fillRect(w.x - s * 1.2, w.y - s * 1.2, s * 2.4, s * 2.4); } }
      });
      if (tn.dir) for (let k = 0; k < 7; k++) { // steam trailing behind the chimney
        const f = ((t * 1.6 + k / 7) % 1), base = { x: tn.p.x + u.x * (21 - f * 30) * dir, y: tn.p.y + u.y * (21 - f * 30) * dir }, q = W2S(base);
        ctx.fillStyle = `rgba(240,240,240,${0.75 * (1 - f)})`; ctx.beginPath(); ctx.arc(q.x + Math.sin(k * 3 + t) * s, q.y - f * 9 * s, (1.8 + f * 4.5) * s, 0, 7); ctx.fill();
      }
      label({ x: tn.p.x, y: tn.p.y - 11 }, tn.dir > 0 ? 'Train to the green' : tn.dir < 0 ? 'Train to the tee' : 'At the station', s, true);
      // the saloon
      const S0 = W0.saloon;
      rrect({ ...S0, x: S0.x + 1.2, y: S0.y + 1.6 }, s, 'rgba(0,0,0,0.25)');
      rrect(S0, s, '#8a5a2b', '#4a2e14', Math.max(2, s * 0.6));
      rrect({ ...S0, w: S0.w - 6, h: S0.h - 6 }, s, '#6b4220');
      rrect(S0.doors, s, '#e0b070', '#4a2e14', 1.5);
      const sc = W2S(S0); ctx.save(); ctx.translate(sc.x, sc.y); ctx.rotate(S0.a); ctx.fillStyle = '#ffd23f'; ctx.font = `900 ${Math.max(8, 5 * s)}px Inter,system-ui,sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText('SALOON', 0, 0); ctx.restore();
      dashTo(S0.doors, S0.exit, 'rgba(255,210,63,0.85)', s); arrowHead(S0.doors, S0.exit, 'rgba(255,210,63,0.85)', s);
      // TNT barrels and which way they blow
      const B = W0.barrels;
      for (const [dx, dy] of [[0, -1.5], [4.2, 3], [-4, 3.2]]) { const p = W2S({ x: B.x + dx, y: B.y + dy }), r = Math.max(5, 3.6 * s); ctx.fillStyle = '#8a4b22'; ctx.strokeStyle = '#4a2810'; ctx.lineWidth = Math.max(1, s * 0.4); ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, 7); ctx.fill(); ctx.stroke(); ctx.fillStyle = '#ffd23f'; ctx.font = `900 ${Math.max(6, 2.3 * s)}px Inter,sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText('TNT', p.x, p.y + 0.5); }
      dashTo(B, B.to, '#ff7a59', s); arrowHead(B, B.to, '#ff7a59', s);
      label({ x: B.x, y: B.y - 11 }, B.fwd ? 'TNT: blows you on' : 'TNT: blows you sideways', s);
    } else if (W0.theme === 'pirate') {
      // X marks the hole
      const X = W2S(W0.treasure), r = 2.4 * s; ctx.save(); ctx.strokeStyle = 'rgba(183,28,28,0.9)'; ctx.lineWidth = Math.max(3, s * 0.8); ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(X.x - r, X.y - r); ctx.lineTo(X.x + r, X.y + r); ctx.moveTo(X.x + r, X.y - r); ctx.lineTo(X.x - r, X.y + r); ctx.stroke(); ctx.restore();
      // rocks with mermaids swimming round them
      for (const [i, rk] of (W0.rocks || []).entries()) {
        const q = W2S(rk);
        for (const [dx, dy, rr2] of [[0, 0, 6.5], [5, 3, 4.4], [-4.5, 3.5, 3.8]]) { ctx.fillStyle = '#6f7378'; ctx.beginPath(); ctx.arc(q.x + dx * s, q.y + dy * s, rr2 * s, 0, 7); ctx.fill(); ctx.fillStyle = 'rgba(255,255,255,0.18)'; ctx.beginPath(); ctx.arc(q.x + dx * s - rr2 * 0.3 * s, q.y + dy * s - rr2 * 0.3 * s, rr2 * 0.4 * s, 0, 7); ctx.fill(); }
        if (i < 3) { const a = t * 0.6 + i * 2, p = { x: rk.x + Math.cos(a) * 16, y: rk.y + Math.sin(a) * 12 }; drawMermaid(p, a + Math.PI / 2, s, t + i, i); }
      }
      // two ships trading cannon fire
      for (const sp of W0.ships) drawShip(sp, s, t);
      for (const q of wildFx.rocks) { // cannonballs in flight, with a shadow on the water
        const f = Math.min(1, (t - q.t0) / q.dur); if (f < 0) continue;
        const p = { x: q.a.x + (q.b.x - q.a.x) * f, y: q.a.y + (q.b.y - q.a.y) * f }, z = Math.sin(f * Math.PI) * 18, w = W2S(p);
        ctx.fillStyle = 'rgba(0,0,0,0.25)'; ctx.beginPath(); ctx.arc(w.x, w.y, 1.4 * s, 0, 7); ctx.fill();
        ctx.fillStyle = '#1b1b1b'; ctx.beginPath(); ctx.arc(w.x, w.y - z * s * 0.6, 1.6 * s, 0, 7); ctx.fill();
      }
      const mid = { x: (W0.ships[0].x + W0.ships[1].x) / 2, y: (W0.ships[0].y + W0.ships[1].y) / 2 };
      const sb = W0.sandbar, sbm = { x: (sb.a.x + sb.b.x) / 2, y: (sb.a.y + sb.b.y) / 2 }, away = { x: sbm.x + (sbm.x - mid.x) * 0.6, y: sbm.y + (sbm.y - mid.y) * 0.6 };
      label(away, E.tideLow(h) ? 'Low tide: sandbar' : 'High tide', s, true);
      label({ x: mid.x, y: mid.y + 16 }, 'Pirate ships: solid', s);
    } else if (W0.theme === 'park') {
      drawPark(h, s, t); drawMonorail(h, s, t); drawSkyRide(h, s, t);
    } else if (W0.theme === 'splash') {
      drawSplash(h, s, t); drawSplashExtras(h, s, t);
    } else if (W0.theme === 'mountain') {
      drawMountain(h, s, t);
    } else if (W0.theme === 'arcade') {
      drawArcade(h, s, t);
    } else if (W0.theme === 'northpole') {
      drawNorthPole(h, s, t);
    } else if (W0.theme === 'space') {
      drawSpace(h, s, t);
    } else {
      // the volcano, the lava pouring off it, the obsidian strip and the geyser
      const V = W0.cone, c = W2S(V), R = 34 * s, since = t - wildFx.erupt, hot = since >= 0 && since < 4;
      ctx.fillStyle = 'rgba(0,0,0,0.3)'; ctx.beginPath(); ctx.ellipse(c.x + 3 * s, c.y + 4 * s, R, R * 0.8, 0, 0, 7); ctx.fill();
      const g = ctx.createRadialGradient(c.x, c.y, R * 0.2, c.x, c.y, R); g.addColorStop(0, '#6a5a4f'); g.addColorStop(1, '#3a322d');
      ctx.fillStyle = g; ctx.beginPath(); ctx.ellipse(c.x, c.y, R, R * 0.8, 0, 0, 7); ctx.fill();
      ctx.strokeStyle = 'rgba(255,106,0,0.85)'; ctx.lineCap = 'round'; ctx.lineWidth = Math.max(2, 2.2 * s);
      for (let k = 0; k < 5; k++) { const a = k * 1.26 + 0.4, L = R * (0.55 + 0.45 * ((t * 0.3 + k * 0.2) % 1)); ctx.beginPath(); ctx.moveTo(c.x + Math.cos(a) * R * 0.3, c.y + Math.sin(a) * R * 0.25); ctx.quadraticCurveTo(c.x + Math.cos(a + 0.3) * L * 0.7, c.y + Math.sin(a + 0.3) * L * 0.6, c.x + Math.cos(a) * L, c.y + Math.sin(a) * L * 0.8); ctx.stroke(); }
      ctx.fillStyle = hot ? '#fff1a8' : '#ff6a00'; ctx.beginPath(); ctx.ellipse(c.x, c.y, R * 0.36, R * 0.26, 0, 0, 7); ctx.fill();
      ctx.fillStyle = '#ffd23f'; ctx.beginPath(); ctx.ellipse(c.x, c.y, R * 0.2, R * 0.13, 0, 0, 7); ctx.fill();
      if (hot) { const k = 1 - since / 4; ctx.fillStyle = `rgba(255,120,20,${0.5 * k})`; ctx.beginPath(); ctx.arc(c.x, c.y - 18 * s * (1 - k), R * (0.5 + since * 0.4), 0, 7); ctx.fill(); }
      ctx.fillStyle = 'rgba(110,100,95,0.55)'; for (let k = 0; k < 6; k++) { const f = (t * (hot ? 0.9 : 0.35) + k / 6) % 1; ctx.beginPath(); ctx.arc(c.x + Math.sin(f * 5 + k) * 6 * s, c.y - f * 55 * s, (3 + f * 10) * s, 0, 7); ctx.fill(); }
      const O = W0.obsidian, oa = W2S(O.a), ob = W2S(O.b);
      ctx.save(); ctx.lineCap = 'butt'; ctx.strokeStyle = '#1c1c22'; ctx.lineWidth = O.w * 2 * s; ctx.beginPath(); ctx.moveTo(oa.x, oa.y); ctx.lineTo(ob.x, ob.y); ctx.stroke();
      ctx.strokeStyle = 'rgba(200,210,255,0.35)'; ctx.lineWidth = Math.max(1, s * 0.4); ctx.setLineDash([3 * s, 6 * s]); ctx.beginPath(); ctx.moveTo(oa.x, oa.y); ctx.lineTo(ob.x, ob.y); ctx.stroke(); ctx.restore();
      const G0 = W0.geyser, gp = W2S(G0);
      ctx.fillStyle = '#222'; ctx.beginPath(); ctx.ellipse(gp.x, gp.y, G0.r * s, G0.r * 0.6 * s, 0, 0, 7); ctx.fill();
      ctx.fillStyle = '#ff6a00'; ctx.beginPath(); ctx.ellipse(gp.x, gp.y, G0.r * 0.55 * s, G0.r * 0.3 * s, 0, 0, 7); ctx.fill();
      ctx.fillStyle = 'rgba(230,230,230,0.6)'; for (let k = 0; k < 3; k++) { const f = (t * 0.8 + k / 3) % 1; ctx.beginPath(); ctx.arc(gp.x, gp.y - f * 18 * s, (2 + f * 3) * s, 0, 7); ctx.fill(); }
      dashTo(G0, G0.to, 'rgba(255,210,63,0.9)', s); arrowHead(G0, G0.to, 'rgba(255,210,63,0.9)', s);
      // rocks raining down from the eruption
      for (const q of wildFx.rocks) {
        const f = (t - q.t0) / q.dur; if (f < 0 || f > 1) continue;
        const p = { x: q.a.x + (q.b.x - q.a.x) * f, y: q.a.y + (q.b.y - q.a.y) * f }, z = Math.sin(f * Math.PI) * 70, w = W2S(p);
        ctx.fillStyle = 'rgba(0,0,0,0.3)'; ctx.beginPath(); ctx.arc(w.x, w.y, 2 * s * (0.6 + f * 0.4), 0, 7); ctx.fill();
        ctx.fillStyle = '#3a302a'; ctx.beginPath(); ctx.arc(w.x, w.y - z * s * 0.5, 2.6 * s, 0, 7); ctx.fill();
        ctx.fillStyle = 'rgba(255,120,20,0.9)'; ctx.beginPath(); ctx.arc(w.x - s * 0.6, w.y - z * s * 0.5 - s * 0.6, 1 * s, 0, 7); ctx.fill();
      }
      if (hot) label({ x: V.x, y: V.y + 30 }, 'ERUPTING!', s, true); else label({ x: V.x, y: V.y + 30 }, 'Green tilts after every shot', s);
    }
    for (const q of wildFx.puffs) { // dust, spray and smoke where things land
      const f = (t - q.t0) / 1.2, w = W2S(q); ctx.fillStyle = `rgba(${q.col},${0.7 * (1 - f)})`;
      for (let k = 0; k < 5; k++) { ctx.beginPath(); ctx.arc(w.x + Math.cos(k * 1.3) * q.r * f * s, w.y + Math.sin(k * 1.3) * q.r * f * s * 0.7, (1.5 + q.r * 0.4 * f) * s, 0, 7); ctx.fill(); }
    }
  }
  // ---------- Theme Park ----------
  const FUN = ['#e53935', '#fdd835', '#1e88e5', '#43a047', '#8e24aa', '#fb8c00'];
  function drawFairground(h, s) { // paved midway paths between the attractions
    ctx.save(); ctx.strokeStyle = 'rgba(232,220,196,0.85)'; ctx.lineCap = 'round'; ctx.lineWidth = 9 * s;
    const C = h.wild.coaster, A = h.wild.bumpers, WH = h.wild.wheel, pts = [h.tee, A, C, WH];
    ctx.beginPath(); pts.forEach((p, i) => { const w = W2S(p); i ? ctx.lineTo(w.x, w.y) : ctx.moveTo(w.x, w.y); }); ctx.stroke(); ctx.restore();
  }
  function drawPark(h, s, t) {
    const W0 = h.wild, C = W0.coaster;
    // balloons drifting up and across the sky
    for (let i = 0; i < 6; i++) {
      const span = EH + 120, y = EH + 40 - ((t * (7 + i * 2) + i * 173) % span), x = -XMg + ((i * 97 + Math.sin(t * 0.5 + i) * 20) % (EW + 2 * XMg)), q = W2S({ x, y });
      ctx.strokeStyle = 'rgba(40,40,40,0.5)'; ctx.lineWidth = Math.max(1, s * 0.2); ctx.beginPath(); ctx.moveTo(q.x, q.y); ctx.lineTo(q.x + Math.sin(t * 2 + i) * s, q.y + 7 * s); ctx.stroke();
      ctx.fillStyle = FUN[i % 6]; ctx.beginPath(); ctx.ellipse(q.x, q.y, 2.6 * s, 3.2 * s, 0, 0, 7); ctx.fill(); ctx.fillStyle = 'rgba(255,255,255,0.45)'; ctx.beginPath(); ctx.arc(q.x - s * 0.8, q.y - s * 1.2, s * 0.7, 0, 7); ctx.fill();
    }
    // hook-a-duck pond: ducks bobbing round the edge
    for (const w of h.water) if (w.ducks) for (let i = 0; i < 6; i++) {
      const a = t * 0.5 + i * 1.05, p = { x: w.x + Math.cos(a) * (w.rx - 4), y: w.y + Math.sin(a) * (w.ry - 3) }, q = W2S(p), b = Math.sin(t * 4 + i) * 0.4 * s;
      ctx.fillStyle = '#fdd835'; ctx.beginPath(); ctx.ellipse(q.x, q.y + b, 2 * s, 1.5 * s, 0, 0, 7); ctx.fill(); ctx.beginPath(); ctx.arc(q.x + 1.4 * s, q.y - 1.1 * s + b, 1 * s, 0, 7); ctx.fill();
      ctx.fillStyle = '#fb8c00'; ctx.beginPath(); ctx.moveTo(q.x + 2.3 * s, q.y - 1.1 * s + b); ctx.lineTo(q.x + 3.2 * s, q.y - 0.8 * s + b); ctx.lineTo(q.x + 2.3 * s, q.y - 0.6 * s + b); ctx.fill();
    }
    // bumper cars: a rink with cars bouncing round
    const A = W0.bumpers;
    rrect({ ...A, x: A.x + 1, y: A.y + 1.5 }, s, 'rgba(0,0,0,0.25)'); rrect(A, s, '#455a64', '#ffd23f', Math.max(2, s * 0.7)); rrect({ ...A, w: A.w - 4, h: A.h - 4 }, s, '#37474f');
    for (let i = 0; i < 5; i++) {
      const u = (Math.sin(t * (0.9 + i * 0.23) + i * 2) * 0.5) * (A.w - 9), v = (Math.cos(t * (1.1 + i * 0.17) + i) * 0.5) * (A.h - 9);
      const c = Math.cos(A.a), sn = Math.sin(A.a), p = { x: A.x + u * c - v * sn, y: A.y + u * sn + v * c };
      rrect({ x: p.x, y: p.y, w: 5, h: 4, a: A.a + t * (i % 2 ? 1 : -1) }, s, FUN[i], '#111', 1);
    }
    dashTo(A, A.to, '#ff7a59', s); arrowHead(A, A.to, '#ff7a59', s);
    label({ x: A.x, y: A.y + A.h / 2 + 8 }, A.fwd ? 'Bumper cars: bumped on' : 'Bumper cars: bumped sideways', s);
    // the coaster: supports, twin rails, the platform, and the train going round in real time
    ctx.save(); ctx.strokeStyle = 'rgba(0,0,0,0.18)'; ctx.lineWidth = 7 * s; ctx.beginPath();
    for (let k = 0; k <= 64; k++) { const q = W2S(E.coasterPt(C, k / 64 * Math.PI * 2)); k ? ctx.lineTo(q.x + 2 * s, q.y + 3 * s) : ctx.moveTo(q.x + 2 * s, q.y + 3 * s); } ctx.stroke();
    ctx.strokeStyle = '#b0bec5'; ctx.lineWidth = Math.max(1, 0.6 * s);
    for (let k = 0; k < 32; k++) { const q = W2S(E.coasterPt(C, k / 32 * Math.PI * 2)); ctx.beginPath(); ctx.moveTo(q.x, q.y); ctx.lineTo(q.x + 2 * s, q.y + 3 * s); ctx.stroke(); }
    for (const [col, w] of [['#c62828', 5.5], ['#ef5350', 3]]) { ctx.strokeStyle = col; ctx.lineWidth = w * s; ctx.beginPath(); for (let k = 0; k <= 64; k++) { const q = W2S(E.coasterPt(C, k / 64 * Math.PI * 2)); k ? ctx.lineTo(q.x, q.y) : ctx.moveTo(q.x, q.y); } ctx.closePath(); ctx.stroke(); }
    ctx.restore();
    const st = E.coasterPt(C, C.stop); rrect({ x: st.x, y: st.y, w: 16, h: 9, a: 0 }, s, '#6d4c41', '#3e2723', 1.5);
    dashTo(st, C.exit, 'rgba(255,210,63,0.9)', s); arrowHead(st, C.exit, 'rgba(255,210,63,0.9)', s);
    const th = E.coasterAt(h, t);
    for (let i = 0; i < 4; i++) { const a = th - i * C.span / 3, p = E.coasterPt(C, a), p2 = E.coasterPt(C, a + 0.05); rrect({ x: p.x, y: p.y, w: 7, h: 5, a: Math.atan2(p2.y - p.y, p2.x - p.x) }, s, FUN[(i + 2) % 6], '#111', 1.2); }
    const front = E.coasterPt(C, th); label({ x: front.x, y: front.y - 10 }, 'Coaster: ride it to the green', s);
    // the big wheel, turning (solid)
    const WH = W0.wheel, c = W2S(WH), R = 15 * s;
    ctx.fillStyle = 'rgba(0,0,0,0.22)'; ctx.beginPath(); ctx.ellipse(c.x + 3 * s, c.y + 4 * s, R, R * 0.5, 0, 0, 7); ctx.fill();
    ctx.strokeStyle = '#eceff1'; ctx.lineWidth = Math.max(1.5, 0.7 * s); ctx.beginPath(); ctx.arc(c.x, c.y, R, 0, 7); ctx.stroke();
    for (let k = 0; k < 8; k++) { const a = t * 0.35 + k * Math.PI / 4; ctx.beginPath(); ctx.moveTo(c.x, c.y); ctx.lineTo(c.x + Math.cos(a) * R, c.y + Math.sin(a) * R); ctx.stroke(); ctx.fillStyle = FUN[k % 6]; ctx.beginPath(); ctx.arc(c.x + Math.cos(a) * R, c.y + Math.sin(a) * R + 1.2 * s, 2.2 * s, 0, 7); ctx.fill(); }
    ctx.fillStyle = '#ffd23f'; ctx.beginPath(); ctx.arc(c.x, c.y, 2 * s, 0, 7); ctx.fill();
    label({ x: WH.x, y: WH.y + 20 }, 'Big wheel: solid', s);
    // the golden ticket
    const T = W0.ticket, tq = W2S(T), glow = 0.5 + 0.5 * Math.sin(t * 4);
    ctx.fillStyle = `rgba(255,214,0,${0.25 + 0.25 * glow})`; ctx.beginPath(); ctx.arc(tq.x, tq.y, T.r * s * 1.5, 0, 7); ctx.fill();
    ctx.fillStyle = '#ffd600'; ctx.strokeStyle = '#a07800'; ctx.lineWidth = Math.max(1, s * 0.3); ctx.beginPath();
    for (let k = 0; k < 10; k++) { const a = -Math.PI / 2 + k * Math.PI / 5, r = (k % 2 ? 0.45 : 1) * T.r * s; k ? ctx.lineTo(tq.x + Math.cos(a) * r, tq.y + Math.sin(a) * r) : ctx.moveTo(tq.x + Math.cos(a) * r, tq.y + Math.sin(a) * r); } ctx.closePath(); ctx.fill(); ctx.stroke();
    label({ x: T.x, y: T.y + 12 }, 'Golden ticket: +2 Birdies', s);
  }
  // ---------- Water Park ----------
  function drawPoolDecks(h, s) { // pale stone decks round the pools and the river
    const P = h.wild.pool, R = h.wild.river;
    ctx.save(); ctx.fillStyle = '#e8e2d2';
    ell({ ...P, rx: P.rx * 1.3 + 12, ry: P.ry * 1.3 + 12 }, 0); ctx.fill();
    ell({ ...R, ry: R.ry + 9 }, 0); ctx.fill();
    ctx.strokeStyle = 'rgba(0,0,0,0.06)'; ctx.lineWidth = Math.max(1, s * 0.3);
    for (const e of [{ ...P, rx: P.rx * 1.3 + 12, ry: P.ry * 1.3 + 12 }, { ...R, ry: R.ry + 9 }]) { ctx.save(); ell(e, 0); ctx.clip(); const c = W2S(e); for (let k = -30; k <= 30; k++) { ctx.beginPath(); ctx.moveTo(c.x + k * 4 * s, c.y - 200 * s); ctx.lineTo(c.x + k * 4 * s, c.y + 200 * s); ctx.stroke(); } ctx.restore(); }
    ctx.restore();
  }
  function poolWater(e, s, t, flow) {
    ell(e, 1.5); ctx.fillStyle = '#ffffff'; ctx.fill();
    ell(e, 0); const c = W2S(e), R = Math.max(e.rx, e.ry) * s, g = ctx.createRadialGradient(c.x, c.y, R * 0.1, c.x, c.y, R); g.addColorStop(0, '#4fc3f7'); g.addColorStop(1, '#29b6f6'); ctx.fillStyle = g; ctx.fill();
    ctx.save(); ell(e, -1); ctx.clip(); ctx.strokeStyle = 'rgba(255,255,255,0.55)'; ctx.lineWidth = Math.max(1, s * 0.4);
    const ax = { x: Math.cos(e.rot || 0), y: Math.sin(e.rot || 0) }, nx = { x: -ax.y, y: ax.x };
    for (let i = 0; i < 18; i++) { // caustic ripples, drifting along a river's flow
      const u = ((i * 0.13 + (flow ? t * 0.05 * flow : 0)) % 1 + 1) % 1 * 2 - 1, v = ((i * 0.37) % 1) * 2 - 1, p = { x: e.x + ax.x * u * e.rx + nx.x * v * e.ry, y: e.y + ax.y * u * e.rx + nx.y * v * e.ry }, q = W2S(p);
      ctx.beginPath(); ctx.moveTo(q.x - 3 * s, q.y); ctx.quadraticCurveTo(q.x, q.y - 1.2 * s + Math.sin(t * 3 + i) * 0.5 * s, q.x + 3 * s, q.y); ctx.stroke();
    }
    ctx.restore();
  }
  function drawSplashWater(h, s) {
    const t = wildT, R = h.wild.river, P = E.wavePool(h), P0 = h.wild.pool;
    poolWater(R, s, t, R.side);
    // the wave pool: its full size shown faintly, the water now, and waves rolling in
    { ell({ ...P0, rx: P0.rx * 1.3, ry: P0.ry * 1.3 }, 0); ctx.fillStyle = 'rgba(41,182,246,0.18)'; ctx.fill(); }
    poolWater(P, s, t, 0);
    ctx.save(); ell(P, -1); ctx.clip(); ctx.strokeStyle = 'rgba(255,255,255,0.8)'; ctx.lineWidth = Math.max(1.5, s * 0.8);
    for (let i = 0; i < 4; i++) { const f = ((t * 0.25 + i / 4) % 1), r = (1 - f) * P.rx; const c = W2S(P); ctx.globalAlpha = f; ctx.beginPath(); ctx.ellipse(c.x, c.y, r * s, r * P.ry / P.rx * s, P.rot, 0, 7); ctx.stroke(); }
    ctx.restore();
  }
  function drawSplash(h, s, t) {
    const W0 = h.wild, R = W0.river, ax = { x: Math.cos(R.rot), y: Math.sin(R.rot) };
    // rubber rings floating down the lazy river
    for (let i = 0; i < 5; i++) {
      const u = (((t * 0.04 * R.side + i / 5) % 1) + 1) % 1 * 2 - 1, p = { x: R.x + ax.x * u * (R.rx - 6), y: R.y + ax.y * u * (R.rx - 6) }, q = W2S(p);
      ctx.strokeStyle = FUN[i % 6]; ctx.lineWidth = 1.8 * s; ctx.beginPath(); ctx.arc(q.x, q.y + Math.sin(t * 3 + i) * 0.4 * s, 2.6 * s, 0, 7); ctx.stroke();
    }
    const ex = R.exit, eq = W2S(ex); ctx.fillStyle = '#cfd8dc'; for (let k = 0; k < 3; k++) ctx.fillRect(eq.x - 4 * s, eq.y - (k * 1.6 + 1) * s, 8 * s, 1 * s);
    const mid = { x: R.x + ax.x * R.side * (R.rx * 0.55), y: R.y + ax.y * R.side * (R.rx * 0.55) };
    label({ x: R.x - ax.x * R.side * R.rx * 0.62, y: R.y - ax.y * R.side * R.rx * 0.62 + 16 }, 'Lazy river: floats you on', s);
    dashTo(mid, ex, 'rgba(255,255,255,0.9)', s); arrowHead(mid, ex, 'rgba(255,255,255,0.9)', s);
    // the water slide: a tower, the twisting tube, and water running down it
    const S1 = W0.slide;
    ctx.save(); ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    for (const [col, w] of [['rgba(0,0,0,0.2)', 7], ['#fdd835', 6], ['#1e88e5', 3.6]]) { ctx.strokeStyle = col; ctx.lineWidth = w * s; ctx.beginPath(); S1.path.forEach((p, i) => { const q = W2S(col.startsWith('rgba') ? { x: p.x + 1.5, y: p.y + 2 } : p); i ? ctx.lineTo(q.x, q.y) : ctx.moveTo(q.x, q.y); }); ctx.stroke(); }
    ctx.restore();
    for (let i = 0; i < 4; i++) { const f = (t * 0.6 + i / 4) % 1, k = Math.floor(f * (S1.path.length - 1)), a = S1.path[k], b = S1.path[k + 1], fr = f * (S1.path.length - 1) - k, q = W2S({ x: a.x + (b.x - a.x) * fr, y: a.y + (b.y - a.y) * fr }); ctx.fillStyle = 'rgba(255,255,255,0.9)'; ctx.beginPath(); ctx.arc(q.x, q.y, 1.2 * s, 0, 7); ctx.fill(); }
    const tq = W2S(S1); ctx.fillStyle = 'rgba(0,0,0,0.25)'; ctx.fillRect(tq.x - 7 * s + 2 * s, tq.y - 7 * s + 3 * s, 14 * s, 14 * s);
    ctx.fillStyle = '#ef5350'; ctx.fillRect(tq.x - 7 * s, tq.y - 7 * s, 14 * s, 14 * s); ctx.fillStyle = '#ffccbc'; ctx.fillRect(tq.x - 5 * s, tq.y - 5 * s, 10 * s, 10 * s);
    ctx.strokeStyle = '#b71c1c'; ctx.lineWidth = Math.max(1, s * 0.4); ctx.strokeRect(tq.x - 7 * s, tq.y - 7 * s, 14 * s, 14 * s);
    const sp = W2S(S1.to); for (let k = 0; k < 6; k++) { const a = k * 1.05 + t * 2, f = (t * 1.5 + k / 6) % 1; ctx.fillStyle = `rgba(214,236,246,${0.8 * (1 - f)})`; ctx.beginPath(); ctx.arc(sp.x + Math.cos(a) * f * 6 * s, sp.y + Math.sin(a) * f * 4 * s - f * 4 * s, 1.2 * s, 0, 7); ctx.fill(); }
    label({ x: S1.x, y: S1.y - 13 }, 'Slide: land on the top deck', s);
    // the giant inflatable duck (solid), bobbing
    const D = W0.duck, b = Math.sin(t * 2) * 0.03;
    ctx.save(); const dq = W2S(D); ctx.translate(dq.x, dq.y); ctx.rotate(D.a + b); const k = s;
    ctx.fillStyle = 'rgba(0,0,0,0.2)'; ctx.beginPath(); ctx.ellipse(2 * k, 3 * k, 10 * k, 7 * k, 0, 0, 7); ctx.fill();
    ctx.fillStyle = '#fdd835'; ctx.strokeStyle = '#f9a825'; ctx.lineWidth = Math.max(1, k * 0.5); ctx.beginPath(); ctx.ellipse(0, 0, 9 * k, 7 * k, 0, 0, 7); ctx.fill(); ctx.stroke();
    ctx.beginPath(); ctx.arc(6 * k, 0, 4.4 * k, 0, 7); ctx.fill(); ctx.stroke();
    ctx.fillStyle = '#fb8c00'; ctx.beginPath(); ctx.moveTo(10 * k, -1.6 * k); ctx.lineTo(13.5 * k, 0); ctx.lineTo(10 * k, 1.6 * k); ctx.fill();
    ctx.fillStyle = '#111'; ctx.beginPath(); ctx.arc(7.6 * k, -2 * k, 0.8 * k, 0, 7); ctx.arc(7.6 * k, 2 * k, 0.8 * k, 0, 7); ctx.fill();
    ctx.restore(); label({ x: D.x, y: D.y + 13 }, 'Giant duck: solid', s);
    const P = E.wavePool(h); label({ x: P.x, y: P.y - P.ry - 8 }, E.wavesIn(h) ? 'Wave pool: waves IN' : 'Wave pool: drained back', s, true);
  }
  // a loop round the edge of the map (the monorail, the flume): point at fraction f along it
  // it hugs the edge of what's on screen at the start of the hole (the tee view), so it's always in sight
  function loopBox(inset) {
    if (!wildFx.view || wildT < 1.5) {
      const hw2 = cv.width / cam.s / 2, hh2 = cv.height / cam.s / 2;
      wildFx.view = { x0: Math.max(-E.XM + 6, cam.cx - hw2), x1: Math.min(E.W + E.XM - 6, cam.cx + hw2), y0: Math.max(6, cam.cy - hh2), y1: Math.min(E.H - 6, cam.cy + hh2) };
    }
    const v = wildFx.view; return { x0: v.x0 + inset, x1: v.x1 - inset, y0: v.y0 + inset + 22, y1: v.y1 - inset - 34 };
  }
  function edgeLoop(inset, f) {
    const B = loopBox(inset), x0 = B.x0, x1 = B.x1, y0 = B.y0, y1 = B.y1, w = x1 - x0, hh = y1 - y0, L = 2 * (w + hh);
    let d = ((f % 1) + 1) % 1 * L;
    if (d < w) return { x: x0 + d, y: y0, a: 0 }; d -= w;
    if (d < hh) return { x: x1, y: y0 + d, a: Math.PI / 2 }; d -= hh;
    if (d < w) return { x: x1 - d, y: y1, a: Math.PI }; d -= w;
    return { x: x0, y: y1 - d, a: -Math.PI / 2 };
  }
  function edgePath(inset, col, w, s, dash) {
    ctx.save(); ctx.strokeStyle = col; ctx.lineWidth = w * s; ctx.lineJoin = 'round'; if (dash) ctx.setLineDash(dash.map(v => v * s));
    ctx.beginPath(); for (let k = 0; k <= 200; k++) { const q = W2S(edgeLoop(inset, k / 200)); k ? ctx.lineTo(q.x, q.y) : ctx.moveTo(q.x, q.y); } ctx.stroke(); ctx.restore();
  }
  function drawMonorail(h, s, t) {
    const M = h.wild.monorail;
    edgePath(8, 'rgba(0,0,0,0.18)', 6, s); edgePath(8, '#90a4ae', 4.2, s); edgePath(8, '#cfd8dc', 1.6, s);
    for (let k = 0; k < 40; k++) { const q = W2S(edgeLoop(8, k / 40)); ctx.fillStyle = '#78909c'; ctx.fillRect(q.x - 1.3 * s, q.y - 1.3 * s, 2.6 * s, 2.6 * s); }
    const f = t / 40 + M.ph;
    for (let i = 0; i < 4; i++) { const q = edgeLoop(8, f - i * 0.012), q2 = edgeLoop(8, f - i * 0.012 + 0.002); rrect({ x: q.x, y: q.y, w: 9, h: 5, a: Math.atan2(q2.y - q.y, q2.x - q.x) }, s, i ? '#eceff1' : '#1e88e5', '#37474f', 1.2); if (i) { const w = W2S(q); ctx.fillStyle = 'rgba(79,195,247,0.9)'; ctx.fillRect(w.x - 1.6 * s, w.y - 1 * s, 3.2 * s, 2 * s); } }
    const fr = edgeLoop(8, f), Bx = loopBox(8); label({ x: Math.min(Math.max(fr.x, Bx.x0 + 30), Bx.x1 - 30), y: Math.min(Math.max(fr.y, Bx.y0 + 12), Bx.y1 - 12) }, 'Monorail', s);
  }
  function drawSkyRide(h, s, t) {
    const K = h.wild.skyride, a = W2S(K.a), b = W2S(K.b), L = E.dist(K.a, K.b);
    for (const st of [K.a, K.b]) { const q = W2S(st); ctx.fillStyle = 'rgba(0,0,0,0.2)'; ctx.fillRect(q.x - 5 * s + 2 * s, q.y - 5 * s + 3 * s, 10 * s, 10 * s); ctx.fillStyle = '#8d6e63'; ctx.fillRect(q.x - 5 * s, q.y - 5 * s, 10 * s, 10 * s); ctx.fillStyle = '#e53935'; ctx.fillRect(q.x - 5 * s, q.y - 5 * s, 10 * s, 3 * s); }
    for (const off of [-1.6, 1.6]) { const u = { x: (K.b.x - K.a.x) / L, y: (K.b.y - K.a.y) / L }, n = { x: -u.y * off * s, y: u.x * off * s }; ctx.strokeStyle = '#424242'; ctx.lineWidth = Math.max(1, 0.4 * s); ctx.beginPath(); ctx.moveTo(a.x + n.x, a.y + n.y); ctx.lineTo(b.x + n.x, b.y + n.y); ctx.stroke(); }
    for (let i = 0; i < 6; i++) { const dir = i % 2 ? 1 : -1, f = (((t / 30 + K.ph + i / 6) % 1) + 1) % 1, ff = dir > 0 ? f : 1 - f, u = { x: (K.b.x - K.a.x) / L, y: (K.b.y - K.a.y) / L };
      const p = { x: K.a.x + (K.b.x - K.a.x) * ff - u.y * dir * 1.6, y: K.a.y + (K.b.y - K.a.y) * ff + u.x * dir * 1.6 }, q = W2S(p);
      ctx.fillStyle = 'rgba(0,0,0,0.2)'; ctx.beginPath(); ctx.ellipse(q.x + 4 * s, q.y + 7 * s, 2.2 * s, 1.4 * s, 0, 0, 7); ctx.fill();
      ctx.fillStyle = FUN[i % 6]; ctx.beginPath(); ctx.roundRect ? ctx.roundRect(q.x - 2.4 * s, q.y - 1.2 * s, 4.8 * s, 3.6 * s, 1 * s) : ctx.rect(q.x - 2.4 * s, q.y - 1.2 * s, 4.8 * s, 3.6 * s); ctx.fill(); ctx.fillStyle = 'rgba(255,255,255,0.7)'; ctx.fillRect(q.x - 1.6 * s, q.y - 0.6 * s, 3.2 * s, 1.2 * s); }
    label({ x: (K.a.x + K.b.x) / 2, y: (K.a.y + K.b.y) / 2 - 9 }, 'Sky ride', s);
  }
  function drawSplashExtras(h, s, t) {
    const W0 = h.wild, Fl = W0.flume;
    // the big flume round the edge, with riders on rings
    edgePath(8, 'rgba(0,0,0,0.18)', 8, s); edgePath(8, '#fdd835', 6.5, s); edgePath(8, '#29b6f6', 4, s); edgePath(8, 'rgba(255,255,255,0.7)', 1, s, [4, 7]);
    for (let i = 0; i < 6; i++) { const q = W2S(edgeLoop(8, t / 26 + Fl.ph + i / 6)); ctx.strokeStyle = FUN[i % 6]; ctx.lineWidth = 1.6 * s; ctx.beginPath(); ctx.arc(q.x, q.y, 2.4 * s, 0, 7); ctx.stroke(); ctx.fillStyle = '#ffcc80'; ctx.beginPath(); ctx.arc(q.x, q.y, 1.1 * s, 0, 7); ctx.fill(); }
    const fq = edgeLoop(8, 0.08), Bf = loopBox(8); label({ x: Math.min(Math.max(fq.x, Bf.x0 + 40), Bf.x1 - 40), y: fq.y + 10 }, 'The Big Flume', s);
    // floor jets
    for (const J of W0.jets) { const q = W2S(J); ctx.fillStyle = '#90a4ae'; ctx.beginPath(); ctx.arc(q.x, q.y, J.r * s, 0, 7); ctx.fill(); ctx.fillStyle = '#b3e5fc'; ctx.beginPath(); ctx.arc(q.x, q.y, J.r * 0.65 * s, 0, 7); ctx.fill();
      for (let k = 0; k < 4; k++) { const f = (t * 1.4 + k / 4 + J.x * 0.01) % 1; ctx.fillStyle = `rgba(255,255,255,${0.9 * (1 - f)})`; ctx.beginPath(); ctx.arc(q.x + Math.sin(k * 2) * f * 3 * s, q.y - f * 12 * s, (1 + f * 2) * s, 0, 7); ctx.fill(); } }
    label({ x: W0.jets[0].x, y: W0.jets[0].y + 11 }, 'Floor jet: fires you anywhere', s);
    // the water cannons, firing in turn across the landing zone
    const C = W0.cannons, fire = E.cannonFiring(h, t);
    for (const [k, c] of [[0, C.a], [1, C.b]]) { const q = W2S(c), o = k ? C.a : C.b, an = Math.atan2(o.y - c.y, o.x - c.x);
      ctx.save(); ctx.translate(q.x, q.y); ctx.rotate(an); ctx.fillStyle = 'rgba(0,0,0,0.2)'; ctx.fillRect(-4 * s + 1.5 * s, -3 * s + 2 * s, 9 * s, 6 * s); ctx.fillStyle = '#ef6c00'; ctx.fillRect(-4 * s, -3 * s, 9 * s, 6 * s); ctx.fillStyle = '#37474f'; ctx.fillRect(4 * s, -1.4 * s, 5 * s, 2.8 * s); ctx.restore(); }
    if (fire >= 0) { const from = fire === 0 ? C.a : C.b, to = fire === 0 ? C.b : C.a, a = W2S(from), b = W2S(to);
      ctx.save(); ctx.lineCap = 'round'; for (const [w, col] of [[C.w * 2.2, 'rgba(129,212,250,0.35)'], [C.w * 1.2, 'rgba(225,245,254,0.75)']]) { ctx.strokeStyle = col; ctx.lineWidth = w * s; ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke(); } ctx.restore();
      for (let k = 0; k < 10; k++) { const f = ((t * 2.2 + k / 10) % 1), q = W2S({ x: from.x + (to.x - from.x) * f, y: from.y + (to.y - from.y) * f }); ctx.fillStyle = 'rgba(255,255,255,0.9)'; ctx.beginPath(); ctx.arc(q.x + Math.sin(k * 7 + t * 9) * 2 * s, q.y + Math.cos(k * 5 + t * 8) * 2 * s, 1.3 * s, 0, 7); ctx.fill(); } }
    const mid = { x: (C.a.x + C.b.x) / 2, y: (C.a.y + C.b.y) / 2 }; label({ x: mid.x, y: mid.y - 14 }, fire >= 0 ? 'Water cannon FIRING' : 'Water cannons: time it', s, fire >= 0);
    // the lifeguard tower
    const G = W2S(W0.guard), k = s * 1.7; ctx.save(); ctx.translate(G.x, G.y);
    ctx.fillStyle = 'rgba(0,0,0,0.22)'; ctx.fillRect(-3 * k + 3 * k, -3 * k + 3 * k, 7 * k, 7 * k); ctx.strokeStyle = '#ffffff'; ctx.lineWidth = Math.max(1, 0.5 * k); for (const [x, y] of [[-3, -3], [3, -3], [-3, 3], [3, 3]]) { ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(x * k, y * k); ctx.stroke(); }
    ctx.fillStyle = '#d32f2f'; ctx.fillRect(-3 * k, -3 * k, 6 * k, 6 * k); ctx.fillStyle = '#fff'; ctx.fillRect(-0.6 * k, -2.2 * k, 1.2 * k, 4.4 * k); ctx.fillRect(-2.2 * k, -0.6 * k, 4.4 * k, 1.2 * k);
    ctx.fillStyle = '#ffeb3b'; ctx.fillRect(3 * k, -6 * k, 0.4 * k, 5 * k); ctx.fillStyle = '#d32f2f'; ctx.fillRect(3.4 * k, -6 * k, 3 * k, 1.6 * k); ctx.fillStyle = '#ffeb3b'; ctx.fillRect(3.4 * k, -4.4 * k, 3 * k, 1.6 * k);
    ctx.restore(); label({ x: W0.guard.x, y: W0.guard.y + 12 }, 'Lifeguard', s);
  }
  // ---------- Mountain ----------
  function drawPeaks(h, s) {
    const t = wildT;
    for (const P of h.wild.peaks) { const c = W2S(P), R = 30 * P.s * s;
      ctx.fillStyle = 'rgba(40,60,80,0.18)'; ctx.beginPath(); ctx.moveTo(c.x - R + 6 * s, c.y + R * 0.6 + 4 * s); ctx.lineTo(c.x + 6 * s, c.y - R + 4 * s); ctx.lineTo(c.x + R + 6 * s, c.y + R * 0.6 + 4 * s); ctx.fill();
      ctx.fillStyle = '#7d8c99'; ctx.beginPath(); ctx.moveTo(c.x - R, c.y + R * 0.6); ctx.lineTo(c.x, c.y - R); ctx.lineTo(c.x + R, c.y + R * 0.6); ctx.fill();
      ctx.fillStyle = '#5f6f7c'; ctx.beginPath(); ctx.moveTo(c.x, c.y - R); ctx.lineTo(c.x + R, c.y + R * 0.6); ctx.lineTo(c.x + R * 0.15, c.y + R * 0.6); ctx.fill();
      ctx.fillStyle = '#ffffff'; ctx.beginPath(); ctx.moveTo(c.x - R * 0.42, c.y - R * 0.16); ctx.lineTo(c.x, c.y - R); ctx.lineTo(c.x + R * 0.42, c.y - R * 0.16); ctx.lineTo(c.x + R * 0.2, c.y - R * 0.28); ctx.lineTo(c.x, c.y - R * 0.12); ctx.lineTo(c.x - R * 0.2, c.y - R * 0.3); ctx.fill(); }
    const since = t - wildFx.erupt;
    if (since >= 0 && since < 3 && h.wild.peaks.length) { const P = h.wild.peaks[Math.floor(wildFx.erupt) % h.wild.peaks.length], c = W2S(P), R = 30 * P.s * s; // an avalanche on a far peak
      for (let k = 0; k < 9; k++) { const f = since / 3; ctx.fillStyle = `rgba(255,255,255,${0.8 * (1 - f)})`; ctx.beginPath(); ctx.arc(c.x + (k - 4) * R * 0.12, c.y - R * 0.6 + f * R * 1.3, (3 + f * 8) * s, 0, 7); ctx.fill(); } }
  }
  function drawMountain(h, s, t) {
    const W0 = h.wild, I = W0.ice;
    ell(I, 2); ctx.fillStyle = 'rgba(255,255,255,0.95)'; ctx.fill(); ell(I, 0); const c = W2S(I), g = ctx.createLinearGradient(c.x - I.rx * s, c.y, c.x + I.rx * s, c.y); g.addColorStop(0, '#b3e5fc'); g.addColorStop(0.5, '#e1f5fe'); g.addColorStop(1, '#81d4fa'); ctx.fillStyle = g; ctx.fill();
    ctx.save(); ell(I, -1); ctx.clip(); ctx.strokeStyle = 'rgba(255,255,255,0.9)'; ctx.lineWidth = Math.max(1, s * 0.35); for (let k = 0; k < 6; k++) { ctx.beginPath(); ctx.moveTo(c.x + (k * 13 % 40 - 20) * s, c.y - 20 * s); ctx.lineTo(c.x + (k * 7 % 30 - 15) * s, c.y); ctx.lineTo(c.x + (k * 11 % 36 - 18) * s, c.y + 20 * s); ctx.stroke(); }
    const gl = (t * 0.2) % 1; ctx.fillStyle = 'rgba(255,255,255,0.5)'; ctx.fillRect(c.x - I.rx * s + gl * I.rx * 2 * s, c.y - 30 * s, 6 * s, 60 * s); ctx.restore();
    label({ x: I.x, y: I.y - I.ry - 7 }, 'Frozen lake: runs like glass', s);
    const CV = h.water.find(w => w.crevasse); if (CV) label({ x: CV.x, y: CV.y + 12 }, 'Crevasse: a long way down', s);
    for (const L of W0.lions) { const p = E.lionAt(h, L, t), p2 = E.lionAt(h, L, t + 0.05); drawLion(p, Math.atan2(p2.y - p.y, p2.x - p.x), s, t * 8 + L.ph); }
    label({ x: W0.lions[0].x, y: W0.lions[0].y - 17 }, 'Mountain lion: keep clear', s);
    for (let i = 0; i < 2; i++) { const a = t * 0.3 + i * 3, p = { x: 200 + Math.cos(a) * (120 + i * 40), y: 260 + Math.sin(a) * (90 + i * 30) }, q = W2S(p), fl = Math.sin(t * 6 + i) * 0.4; // eagles circling
      ctx.save(); ctx.translate(q.x, q.y); ctx.rotate(a + Math.PI / 2); ctx.strokeStyle = '#3e2723'; ctx.lineWidth = 1.4 * s; ctx.beginPath(); ctx.moveTo(-6 * s, fl * 3 * s); ctx.quadraticCurveTo(-3 * s, -2 * s, 0, 0); ctx.quadraticCurveTo(3 * s, -2 * s, 6 * s, fl * 3 * s); ctx.stroke(); ctx.restore(); }
    // snow falling and blowing with the wind
    const w = E.windVec(h, {}, h.tee);
    ctx.fillStyle = 'rgba(255,255,255,0.9)'; for (let i = 0; i < 70; i++) { const x = (((i * 61 + t * (6 + w.x * 1.5)) % (EW + 2 * XMg)) + EW + 2 * XMg) % (EW + 2 * XMg) - XMg, y = (((i * 89 + t * (14 + w.y)) % EH) + EH) % EH, q = W2S({ x, y }); ctx.beginPath(); ctx.arc(q.x, q.y, (0.6 + (i % 3) * 0.3) * s, 0, 7); ctx.fill(); }
  }
  function drawLion(p, ang, s, ph) {
    const q = W2S(p); ctx.save(); ctx.translate(q.x, q.y); ctx.rotate(ang); const k = s * 1.6;
    ctx.fillStyle = 'rgba(0,0,0,0.2)'; ctx.beginPath(); ctx.ellipse(1 * k, 1.5 * k, 5.5 * k, 2.2 * k, 0, 0, 7); ctx.fill();
    ctx.strokeStyle = '#a1764a'; ctx.lineWidth = Math.max(1, 0.9 * k); ctx.lineCap = 'round'; const leg = Math.sin(ph) * 1.6 * k;
    for (const [x, sg] of [[2.6, 1], [-2.6, -1]]) for (const y of [-1.4, 1.4]) { ctx.beginPath(); ctx.moveTo(x * k, y * k); ctx.lineTo(x * k + leg * sg * (y > 0 ? 1 : -1), y * k * 1.8); ctx.stroke(); }
    ctx.fillStyle = '#c69c6d'; ctx.beginPath(); ctx.ellipse(0, 0, 4.6 * k, 1.8 * k, 0, 0, 7); ctx.fill(); ctx.beginPath(); ctx.arc(5 * k, 0, 1.6 * k, 0, 7); ctx.fill();
    ctx.fillStyle = '#8d6e4a'; ctx.beginPath(); ctx.arc(5.6 * k, -1.2 * k, 0.5 * k, 0, 7); ctx.arc(5.6 * k, 1.2 * k, 0.5 * k, 0, 7); ctx.fill();
    ctx.strokeStyle = '#c69c6d'; ctx.lineWidth = Math.max(1, 0.7 * k); ctx.beginPath(); ctx.moveTo(-4.4 * k, 0); ctx.quadraticCurveTo(-7 * k, Math.sin(ph * 0.4) * 2 * k, -8 * k, -1 * k); ctx.stroke();
    ctx.restore();
  }
  // ---------- Arcade ----------
  function drawNeonFloor(h, s) {
    const t = wildT; ctx.save(); ctx.strokeStyle = 'rgba(0,229,255,0.22)'; ctx.lineWidth = 1;
    for (let x = -E.XM; x <= E.W + E.XM; x += 20) { const a = W2S({ x, y: 0 }), b = W2S({ x, y: E.H }); ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke(); }
    for (let y = 0; y <= E.H; y += 20) { const a = W2S({ x: -E.XM, y }), b = W2S({ x: E.W + E.XM, y }); ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke(); }
    ctx.restore();
    // light trails racing along the grid
    ctx.save(); ctx.lineCap = 'round';
    for (let i = 0; i < 4; i++) { const horiz = i % 2, base = 40 + i * 140, L = 70, pos = ((t * (60 + i * 15) + i * 200) % (E.W + 2 * E.XM + L)) - E.XM - L, col = i < 2 ? '0,229,255' : '255,145,0';
      const a = W2S(horiz ? { x: pos, y: base } : { x: base - 40, y: pos }), b = W2S(horiz ? { x: pos + L, y: base } : { x: base - 40, y: pos + L }); const g = ctx.createLinearGradient(a.x, a.y, b.x, b.y); g.addColorStop(0, `rgba(${col},0)`); g.addColorStop(1, `rgba(${col},0.95)`); ctx.strokeStyle = g; ctx.lineWidth = 2.2 * s; ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke(); }
    ctx.restore();
  }
  function drawArcade(h, s, t) {
    const W0 = h.wild;
    // the fairway: dark glass with glowing cyan edges; the green ringed in orange; bunkers outlined
    ctx.save(); ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    const route = () => { ctx.beginPath(); h.fair.forEach((p, i) => { const w = W2S(p); i ? ctx.lineTo(w.x, w.y) : ctx.moveTo(w.x, w.y); }); };
    ctx.shadowColor = '#00e5ff'; ctx.shadowBlur = 14; ctx.strokeStyle = '#00e5ff'; ctx.lineWidth = (h.hw * 2 + 2) * s; route(); ctx.stroke(); ctx.shadowBlur = 0;
    ctx.strokeStyle = '#0a2433'; ctx.lineWidth = (h.hw * 2 - 1.5) * s; route(); ctx.stroke();
    ctx.strokeStyle = 'rgba(0,229,255,0.16)'; ctx.lineWidth = Math.max(1, 0.4 * s); ctx.setLineDash([4 * s, 8 * s]); route(); ctx.stroke(); ctx.setLineDash([]);
    for (const b of h.bunkers) { ell(b, 0); ctx.fillStyle = '#1a1206'; ctx.fill(); ctx.strokeStyle = '#ff9100'; ctx.lineWidth = Math.max(1, 0.5 * s); ctx.shadowColor = '#ff9100'; ctx.shadowBlur = 8; ctx.stroke(); ctx.shadowBlur = 0; }
    const gc = W2S(h.green); ctx.fillStyle = '#0d3b2e'; ctx.beginPath(); ctx.arc(gc.x, gc.y, h.GR * s, 0, 7); ctx.fill(); ctx.strokeStyle = '#ff9100'; ctx.lineWidth = Math.max(1.5, 0.7 * s); ctx.shadowColor = '#ff9100'; ctx.shadowBlur = 12; ctx.stroke(); ctx.shadowBlur = 0;
    ctx.strokeStyle = 'rgba(0,229,255,0.25)'; ctx.lineWidth = 1; for (let r2 = h.GR * 0.3; r2 < h.GR; r2 += h.GR * 0.25) { ctx.beginPath(); ctx.arc(gc.x, gc.y, r2 * s, 0, 7); ctx.stroke(); }
    const cp = W2S(h.cup); ctx.fillStyle = '#000'; ctx.beginPath(); ctx.arc(cp.x, cp.y, Math.max(2, 0.9 * s), 0, 7); ctx.fill(); ctx.fillStyle = '#ff9100'; ctx.fillRect(cp.x - 0.3 * s, cp.y - 10 * s, 0.6 * s, 10 * s); ctx.beginPath(); ctx.moveTo(cp.x, cp.y - 10 * s); ctx.lineTo(cp.x + 4 * s, cp.y - 8.5 * s); ctx.lineTo(cp.x, cp.y - 7 * s); ctx.fill();
    const tc = W2S(h.tee); ctx.strokeStyle = '#00e5ff'; ctx.lineWidth = Math.max(1, 0.5 * s); ctx.strokeRect(tc.x - 12 * s, tc.y - 8 * s, 24 * s, 16 * s);
    ctx.restore();
    // players at the machines and gamers wandering between them (our own pixel people)
    const D = W0.decor.filter(d => d.kind === 'cabinet' || d.kind === 'racer');
    D.forEach((d, i) => { if (i % 2) return; const q = W2S({ x: d.x, y: d.y + 6 }); pixelPerson(q, s, t * 6 + i, i, true); });
    for (let i = 0; i < Math.min(6, D.length - 1); i++) { const a = D[i], b = D[(i + 3) % D.length], u = (Math.sin(t * 0.25 + i * 1.7) + 1) / 2, p = { x: a.x + (b.x - a.x) * u, y: a.y + 8 + (b.y - a.y) * u }; pixelPerson(W2S(p), s, t * 8 + i, i + 3, false, b.x >= a.x === Math.cos(t * 0.25 + i * 1.7) > 0); }
    // the grabber: a gantry claw cruising over the course, its target marked on the ground
    const gb = E.grabberAt(h, t), gq = W2S(gb), pulse = 0.5 + 0.5 * Math.sin(t * 6);
    ctx.save(); ctx.strokeStyle = `rgba(255,23,68,${0.5 + 0.4 * pulse})`; ctx.lineWidth = Math.max(1.5, 0.6 * s); ctx.setLineDash([3 * s, 3 * s]); ctx.beginPath(); ctx.arc(gq.x, gq.y, 9 * s, 0, 7); ctx.stroke(); ctx.setLineDash([]);
    ctx.beginPath(); ctx.moveTo(gq.x - 4 * s, gq.y); ctx.lineTo(gq.x + 4 * s, gq.y); ctx.moveTo(gq.x, gq.y - 4 * s); ctx.lineTo(gq.x, gq.y + 4 * s); ctx.stroke();
    const top = { x: gq.x, y: gq.y - 34 * s }; ctx.strokeStyle = '#b0bec5'; ctx.lineWidth = Math.max(1, 0.4 * s); ctx.beginPath(); ctx.moveTo(top.x, top.y - 10 * s); ctx.lineTo(top.x, top.y); ctx.stroke();
    ctx.fillStyle = '#37474f'; ctx.fillRect(top.x - 5 * s, top.y - 3 * s, 10 * s, 4 * s); ctx.strokeStyle = '#eceff1'; ctx.lineWidth = Math.max(1.2, 0.7 * s); const op = 2 + pulse * 2;
    for (const sg of [-1, 0, 1]) { ctx.beginPath(); ctx.moveTo(top.x + sg * 2 * s, top.y + 1 * s); ctx.lineTo(top.x + sg * (2 + op) * s, top.y + 6 * s); ctx.lineTo(top.x + sg * 1.5 * s, top.y + 9 * s); ctx.stroke(); }
    ctx.fillStyle = 'rgba(255,23,68,0.9)'; ctx.beginPath(); ctx.arc(top.x, top.y - 1 * s, 1 * s, 0, 7); ctx.fill(); ctx.restore();
    label({ x: gb.x, y: gb.y + 15 }, 'The Grabber: back to the tee!', s);
    // pixel critters marching across the top, and pixel clouds
    for (let i = 0; i < 7; i++) { const x = -E.XM + (((t * 10 + i * 30) % (E.W + 2 * E.XM)) + (E.W + 2 * E.XM)) % (E.W + 2 * E.XM), y = 30 + (Math.floor(t * 2) % 2) * 2, q = W2S({ x, y }), k = s * 0.9, col = ['#00e5ff', '#ff9100', '#00e5ff'][i % 3];
      ctx.fillStyle = col; for (const [px, py] of [[-2, -2], [2, -2], [-3, -1], [-1, -1], [1, -1], [3, -1], [-3, 0], [-2, 0], [-1, 0], [0, 0], [1, 0], [2, 0], [3, 0], [-2, 1], [2, 1], [(Math.floor(t * 2) % 2 ? -3 : -1), 2], [(Math.floor(t * 2) % 2 ? 3 : 1), 2]]) ctx.fillRect(q.x + px * 1.6 * k, q.y + py * 1.6 * k, 1.6 * k, 1.6 * k); }
    // pinball bumpers
    for (const B of W0.bumpers3) { const q = W2S(B), pulse = 0.5 + 0.5 * Math.sin(t * 6 + B.x); ctx.fillStyle = 'rgba(0,0,0,0.3)'; ctx.beginPath(); ctx.arc(q.x + 2 * s, q.y + 3 * s, B.r * s, 0, 7); ctx.fill();
      ctx.fillStyle = `rgba(0,229,255,${0.25 + 0.3 * pulse})`; ctx.beginPath(); ctx.arc(q.x, q.y, (B.r + 3) * s, 0, 7); ctx.fill(); ctx.fillStyle = '#0a2433'; ctx.strokeStyle = '#00e5ff'; ctx.lineWidth = Math.max(1.5, 0.6 * s); ctx.beginPath(); ctx.arc(q.x, q.y, B.r * s, 0, 7); ctx.fill(); ctx.stroke(); ctx.fillStyle = '#ff9100'; ctx.beginPath(); ctx.arc(q.x, q.y, B.r * 0.55 * s, 0, 7); ctx.fill(); ctx.fillStyle = '#0a2433'; ctx.font = `900 ${Math.max(7, 3 * s)}px Inter,sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText('100', q.x, q.y + 0.5); }
    label({ x: W0.bumpers3[1].x, y: W0.bumpers3[1].y + 13 }, 'Pinball bumpers', s);
    // the Gobbler's track and the Gobbler (an original pixel monster)
    const G = W0.gobbler; dashTo(G.a, G.b, 'rgba(255,214,0,0.45)', s);
    for (const sp of G.spits) { const q = W2S(sp); ctx.fillStyle = 'rgba(255,214,0,0.85)'; ctx.beginPath(); ctx.arc(q.x, q.y, 1.6 * s + Math.sin(t * 5) * 0.4 * s, 0, 7); ctx.fill(); }
    const gp = E.gobblerAt(h, t), gp2 = E.gobblerAt(h, t + 0.05), q = W2S(gp), k = s * 1.1, open = Math.abs(Math.sin(t * 9)), dirx = gp2.x >= gp.x ? 1 : -1;
    ctx.save(); ctx.translate(q.x, q.y); ctx.scale(dirx, 1); ctx.fillStyle = 'rgba(0,0,0,0.3)'; ctx.fillRect(-5 * k + 2 * k, -5 * k + 3 * k, 10 * k, 10 * k);
    ctx.fillStyle = '#ff6d00'; ctx.shadowColor = '#ff9100'; ctx.shadowBlur = 10; ctx.fillRect(-5 * k, -5 * k, 10 * k, 10 * k); ctx.shadowBlur = 0; ctx.fillStyle = '#ffab40'; ctx.fillRect(-5 * k, -5 * k, 10 * k, 2 * k);
    ctx.fillStyle = '#1a0033'; ctx.fillRect(1 * k, (-1 - open * 2) * k, 4 * k, (2 + open * 4) * k); ctx.fillStyle = '#fff'; for (let i = 0; i < 2; i++) ctx.fillRect((1.5 + i * 1.8) * k, (-1 - open * 2) * k, 1 * k, 1 * k);
    ctx.fillStyle = '#fff'; ctx.fillRect(-3 * k, -3.6 * k, 2.4 * k, 2.4 * k); ctx.fillStyle = '#000'; ctx.fillRect(-2 * k, -3 * k, 1.2 * k, 1.2 * k);
    ctx.fillStyle = '#ff6d00'; const lg = Math.floor(t * 6) % 2; ctx.fillRect(-4 * k, 5 * k, 2 * k, (1 + lg) * k); ctx.fillRect(2 * k, 5 * k, 2 * k, (2 - lg) * k); ctx.restore();
    label({ x: gp.x, y: gp.y + 12 }, 'The Gobbler', s);
    // the claw machine
    const CL = W0.claw; rrect({ ...CL, x: CL.x + 1.2, y: CL.y + 1.6 }, s, 'rgba(0,0,0,0.3)'); rrect(CL, s, '#0a2433', '#00e5ff', Math.max(2, s * 0.6)); rrect({ ...CL, w: CL.w - 4, h: CL.h - 4 }, s, 'rgba(0,229,255,0.18)');
    const cq = W2S(CL), sw = Math.sin(t * 0.9) * CL.w * 0.3 * s; ctx.strokeStyle = '#eeeeee'; ctx.lineWidth = Math.max(1, s * 0.4); ctx.beginPath(); ctx.moveTo(cq.x + sw, cq.y - CL.h * 0.45 * s); ctx.lineTo(cq.x + sw, cq.y - 1 * s); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(cq.x + sw - 2.5 * s, cq.y + 1.5 * s); ctx.lineTo(cq.x + sw, cq.y - 1 * s); ctx.lineTo(cq.x + sw + 2.5 * s, cq.y + 1.5 * s); ctx.stroke();
    for (let i = 0; i < 5; i++) { ctx.fillStyle = FUN[i]; ctx.beginPath(); ctx.arc(cq.x + (i - 2) * 2.6 * s, cq.y + CL.h * 0.3 * s, 1.5 * s, 0, 7); ctx.fill(); }
    label({ x: CL.x, y: CL.y + CL.h / 2 + 8 }, 'Claw machine: drops you on the green', s);
    // the bonus coin, spinning
    const C0 = W0.coin, cc = W2S(C0), sx = Math.abs(Math.cos(t * 3)); ctx.fillStyle = '#ffd600'; ctx.strokeStyle = '#ff8f00'; ctx.lineWidth = Math.max(1, s * 0.5); ctx.beginPath(); ctx.ellipse(cc.x, cc.y, C0.r * s * Math.max(0.15, sx), C0.r * s, 0, 0, 7); ctx.fill(); ctx.stroke();
    if (sx > 0.4) { ctx.fillStyle = '#ff8f00'; ctx.font = `900 ${Math.max(7, 3.4 * s * sx)}px Inter,sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText('$', cc.x, cc.y + 0.5); }
    label({ x: C0.x + (C0.x < (h.green.x + h.tee.x) / 2 ? -26 : 26), y: C0.y - 12 }, 'Bonus coin: +2 Birdies', s);
  }
  function pixelPerson(q, s, ph, i, playing, flip) { // an original blocky gamer
    const k = s * 0.95, cols = [['#ff9100', '#263238'], ['#00e5ff', '#1a237e'], ['#ff4081', '#212121'], ['#76ff03', '#3e2723'], ['#ffd600', '#004d40'], ['#e040fb', '#263238']][i % 6];
    ctx.save(); ctx.translate(q.x, q.y); if (flip) ctx.scale(-1, 1);
    ctx.fillStyle = 'rgba(0,0,0,0.35)'; ctx.beginPath(); ctx.ellipse(0, 4 * k, 3 * k, 1 * k, 0, 0, 7); ctx.fill();
    const step = playing ? 0 : Math.sin(ph) * 1.2 * k;
    ctx.fillStyle = cols[1]; ctx.fillRect(-1.6 * k, 0.5 * k, 1.2 * k, 3 * k + step); ctx.fillRect(0.4 * k, 0.5 * k, 1.2 * k, 3 * k - step);
    ctx.fillStyle = cols[0]; ctx.fillRect(-2 * k, -3 * k, 4 * k, 4 * k);
    const arm = playing ? Math.sin(ph * 2) * 0.8 * k : -step; ctx.fillRect(-3 * k, -2.6 * k + arm, 1 * k, 2.6 * k); ctx.fillRect(2 * k, -2.6 * k - arm, 1 * k, 2.6 * k);
    ctx.fillStyle = '#ffcc80'; ctx.fillRect(-1.4 * k, -6 * k, 2.8 * k, 2.8 * k); ctx.fillStyle = cols[1]; ctx.fillRect(-1.6 * k, -6.4 * k, 3.2 * k, 1 * k);
    ctx.restore();
  }
  // ---------- North Pole ----------
  function drawNorthPole(h, s, t) {
    const W0 = h.wild, strokes = (h.wstate && h.wstate.stroke) || 0, dpr = cv.width / cv.clientWidth;
    // the presents: every bunker is a wrapped gift
    h.bunkers.forEach((b, i) => { ell(b, 0); ctx.fillStyle = ['#c62828', '#2e7d32', '#1565c0', '#ad1457'][i % 4]; ctx.fill(); const c = W2S(b); ctx.save(); ctx.translate(c.x, c.y); ctx.rotate(b.rot || 0); ctx.fillStyle = '#ffd23f'; ctx.fillRect(-b.rx * s, -1.2 * s, b.rx * 2 * s, 2.4 * s); ctx.fillRect(-1.2 * s, -b.ry * s, 2.4 * s, b.ry * 2 * s); ctx.beginPath(); ctx.ellipse(-2.2 * s, 0, 2.2 * s, 1.3 * s, 0.4, 0, 7); ctx.ellipse(2.2 * s, 0, 2.2 * s, 1.3 * s, -0.4, 0, 7); ctx.fill(); ctx.restore(); });
    // fairy lights strung along both edges of the fairway: more come on with every shot you play
    { const F = h.fair, lit = 0.5 + 0.2 * strokes; let n = 0; ctx.save();
      for (let i = 1; i < F.length; i++) { const a = F[i - 1], b = F[i], L = Math.hypot(b.x - a.x, b.y - a.y) || 1, u = { x: (b.x - a.x) / L, y: (b.y - a.y) / L }, nn = { x: -u.y, y: u.x };
        for (let d = 0; d < L; d += 9) for (const sg of [-1, 1]) { n++; const p = { x: a.x + u.x * d + nn.x * sg * (h.hw + 3), y: a.y + u.y * d + nn.y * sg * (h.hw + 3) }, q = W2S(p), on = ((n * 37) % 100) / 100 < lit;
          ctx.fillStyle = on ? ['#ff5252', '#ffd740', '#69f0ae', '#40c4ff'][n % 4] : 'rgba(90,90,90,0.5)'; ctx.globalAlpha = on ? 0.65 + 0.35 * Math.sin(t * 3 + n) : 1; ctx.beginPath(); ctx.arc(q.x, q.y, Math.max(on ? 3.6 : 2.2, (on ? 1.25 : 0.8) * s), 0, 7); ctx.fill(); } }
      ctx.restore(); }
    // the snow globe: thin ice round it, a glass dome over the green, snow swirling inside
    { const G = h.green, R0 = h.GR + E.GLOBE_PAD, R1 = R0 + E.ICE_RING, c = W2S(G);
      ctx.save(); ctx.beginPath(); ctx.arc(c.x, c.y, R1 * s, 0, 7); ctx.arc(c.x, c.y, R0 * s, 0, 7, true); const gi = ctx.createRadialGradient(c.x, c.y, R0 * s, c.x, c.y, R1 * s); gi.addColorStop(0, '#81d4fa'); gi.addColorStop(1, '#e1f5fe'); ctx.fillStyle = gi; ctx.fill();
      ctx.strokeStyle = 'rgba(255,255,255,0.8)'; ctx.lineWidth = Math.max(1, s * 0.35); for (let k = 0; k < 10; k++) { const a = k * 0.63 + 0.3, r1 = (R0 + 2) * s, r2 = (R1 - 2) * s; ctx.beginPath(); ctx.moveTo(c.x + Math.cos(a) * r1, c.y + Math.sin(a) * r1); ctx.lineTo(c.x + Math.cos(a + 0.15) * (r1 + r2) / 2, c.y + Math.sin(a + 0.15) * (r1 + r2) / 2); ctx.lineTo(c.x + Math.cos(a + 0.05) * r2, c.y + Math.sin(a + 0.05) * r2); ctx.stroke(); } // cracks in the thin ice
      ctx.beginPath(); ctx.arc(c.x, c.y, R0 * s, 0, 7); ctx.fillStyle = 'rgba(200,235,255,0.18)'; ctx.fill(); ctx.lineWidth = Math.max(2.5, 1.1 * s); ctx.strokeStyle = 'rgba(255,255,255,0.95)'; ctx.stroke();
      ctx.strokeStyle = 'rgba(255,255,255,0.7)'; ctx.lineWidth = Math.max(2, 1.4 * s); ctx.beginPath(); ctx.arc(c.x, c.y, R0 * s * 0.86, Math.PI * 1.05, Math.PI * 1.45); ctx.stroke(); // the glass catching the light
      ctx.beginPath(); ctx.arc(c.x, c.y, R0 * s, 0, 7); ctx.clip(); ctx.fillStyle = 'rgba(255,255,255,0.95)';
      for (let i = 0; i < 26; i++) { const a = t * (0.4 + (i % 5) * 0.12) + i * 2.4, r2 = R0 * s * (0.15 + ((i * 37) % 80) / 100); ctx.beginPath(); ctx.arc(c.x + Math.cos(a) * r2, c.y + Math.sin(a) * r2 * 0.8, Math.max(1, 0.5 * s), 0, 7); ctx.fill(); }
      ctx.restore();
      const bq = W2S({ x: G.x, y: G.y + R1 + 3 }); rrect({ x: G.x, y: G.y + R1 + 3, w: R0 * 1.2, h: 6, a: 0 }, s, '#6d4c41', '#3e2723', 1.5); void bq;
      }
    // the conveyor
    const C = W0.conveyor, toChute = E.conveyorToChute(h, t), dir = toChute ? 1 : -1, u = { x: (C.chute.x - C.bin.x) / C.w, y: (C.chute.y - C.bin.y) / C.w };
    rrect({ ...C, x: C.x + 1.2, y: C.y + 1.6, h: C.h + 2 }, s, 'rgba(0,0,0,0.25)'); rrect(C, s, '#424a52', '#1f2428', Math.max(1.5, s * 0.5)); rrect({ ...C, h: C.h - 4 }, s, '#5f6a73');
    ctx.save(); ctx.strokeStyle = toChute ? '#69f0ae' : '#ff8a80'; ctx.lineWidth = Math.max(1.5, s * 0.6); ctx.lineCap = 'round';
    for (let d = -C.w / 2 + 4; d < C.w / 2 - 2; d += 7) { const off = ((t * 9 * dir) % 7 + 7) % 7, m = d + off - 3.5; if (m < -C.w / 2 + 2 || m > C.w / 2 - 3) continue; const c0 = { x: C.x + u.x * m, y: C.y + u.y * m }, nn = { x: -u.y, y: u.x }, tip = W2S({ x: c0.x + u.x * 1.8 * dir, y: c0.y + u.y * 1.8 * dir }), a = W2S({ x: c0.x - u.x * 1.2 * dir + nn.x * 2.6, y: c0.y - u.y * 1.2 * dir + nn.y * 2.6 }), b = W2S({ x: c0.x - u.x * 1.2 * dir - nn.x * 2.6, y: c0.y - u.y * 1.2 * dir - nn.y * 2.6 }); ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(tip.x, tip.y); ctx.lineTo(b.x, b.y); ctx.stroke(); }
    ctx.restore();
    for (const [p, txt, col] of [[C.chute, 'CHUTE', '#2e7d32'], [C.bin, 'REJECTS', '#c62828']]) { rrect({ x: p.x, y: p.y, w: 13, h: 13, a: C.a }, s, col, '#1b1b1b', 1.5); const q = W2S(p); ctx.save(); ctx.fillStyle = '#fff'; ctx.font = `900 ${Math.max(7, 2.4 * s)}px Inter,system-ui,sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(txt, q.x, q.y); ctx.restore(); }
    dashTo(C.chute, C.out, 'rgba(105,240,174,0.8)', s); arrowHead(C.chute, C.out, 'rgba(105,240,174,0.8)', s);
    label({ x: C.x, y: C.y - 12 }, toChute ? 'Conveyor: to the chute' : 'Conveyor: to the reject bin', s, true);
    // the cottages: chimneys smoke, windows glow, fairy lights come on as you play
    W0.cottages.forEach((c, ci) => {
      rrect({ ...c, x: c.x + 1.4, y: c.y + 1.8 }, s, 'rgba(0,0,0,0.22)'); rrect(c, s, '#8d4b2a', '#4a2a17', 1.5); rrect({ ...c, w: c.w - 4, h: c.h - 6 }, s, '#b71c1c'); rrect({ ...c, w: c.w - 6, h: 3 }, s, '#ffffff');
      const ch = { x: c.x + Math.cos(c.a) * 5 - Math.sin(c.a) * 4, y: c.y + Math.sin(c.a) * 5 + Math.cos(c.a) * 4 }; rrect({ x: ch.x, y: ch.y, w: 4, h: 4, a: c.a }, s, '#6d4c41', '#3e2723', 1);
      for (let k = 0; k < 4; k++) { const f = ((t * 0.5 + k / 4 + ci * 0.3) % 1), q = W2S(ch); ctx.fillStyle = `rgba(235,235,235,${0.6 * (1 - f)})`; ctx.beginPath(); ctx.arc(q.x + Math.sin(k + t) * 2 * s, q.y - f * 10 * s, (1.2 + f * 3) * s, 0, 7); ctx.fill(); }
      const n = 9; for (let k = 0; k < n; k++) { const f = k / (n - 1) - 0.5, on = (k + ci) % 4 < 1 + strokes, q = W2S({ x: c.x + Math.cos(c.a) * f * c.w + Math.sin(c.a) * c.h / 2, y: c.y + Math.sin(c.a) * f * c.w - Math.cos(c.a) * c.h / 2 }); ctx.fillStyle = on ? ['#ff5252', '#ffd740', '#69f0ae', '#40c4ff'][k % 4] : 'rgba(80,80,80,0.6)'; ctx.globalAlpha = on ? 0.7 + 0.3 * Math.sin(t * 4 + k) : 1; ctx.beginPath(); ctx.arc(q.x, q.y, Math.max(1.4, 0.6 * s), 0, 7); ctx.fill(); } ctx.globalAlpha = 1;
    });
    { const G = h.green, R1 = h.GR + E.GLOBE_PAD + E.ICE_RING; label({ x: G.x, y: G.y + R1 + 12 }, "Snow globe: you can't hit it. Find a way in", s); } // drawn after the cottages so a roof never covers it
    for (const c of W0.cottages) label({ x: c.x, y: c.y + (c.goes === 'tee' ? 17 : -15) }, c.grotto ? "Santa's grotto: into the globe" : c.goes === 'tee' ? 'Chimney: back to the tee' : 'Chimney: out halfway', s);
    // reindeer wandering across the fairway
    for (const D of W0.deer) { const p = E.deerAt(h, D, t), p2 = E.deerAt(h, D, t + 0.05); drawReindeer(p, Math.atan2(p2.y - p.y, p2.x - p.x), s, t * 7 + D.ph); }
    label({ x: W0.deer[0].x, y: W0.deer[0].y - 14 }, 'Reindeer: they nudge you', s);
    // the grotto glows: it's the way in
    { const g = W0.cottages.find(c => c.grotto), q = W2S(g), pu = 0.5 + 0.5 * Math.sin(t * 3); ctx.save(); ctx.strokeStyle = `rgba(255,215,64,${0.5 + 0.4 * pu})`; ctx.lineWidth = Math.max(2, s * 0.8); ctx.setLineDash([4 * s, 3 * s]); ctx.beginPath(); ctx.arc(q.x, q.y, (16 + pu * 2) * s, 0, 7); ctx.stroke(); ctx.restore(); }
    // the clock tower counts down to the sleigh
    const K = W0.clock, kq = W2S(K), sl = E.sleighAt(h, t);
    rrect({ x: K.x, y: K.y, w: 10, h: 10, a: 0 }, s, '#5d4037', '#3e2723', 1.5); ctx.fillStyle = '#fffde7'; ctx.beginPath(); ctx.arc(kq.x, kq.y, 3.4 * s, 0, 7); ctx.fill(); ctx.strokeStyle = '#3e2723'; ctx.lineWidth = Math.max(1, 0.5 * s);
    const hand = sl.fly ? 0 : -Math.PI / 2 + (1 - sl.wait / (E.SLEIGH_CYCLE - 5)) * Math.PI * 2; ctx.beginPath(); ctx.moveTo(kq.x, kq.y); ctx.lineTo(kq.x + Math.cos(hand) * 2.8 * s, kq.y + Math.sin(hand) * 2.8 * s); ctx.moveTo(kq.x, kq.y); ctx.lineTo(kq.x, kq.y - 2 * s); ctx.stroke();
    label({ x: K.x, y: K.y - 12 }, sl.fly ? 'SLEIGH! Get under it: he drops you in the globe' : `Santa's sleigh in ${sl.wait}s`, s, true);
    // the sleigh's flight line, and the sleigh itself when the clock strikes
    if (!sl.fly) { ctx.save(); ctx.globalAlpha = 0.35; dashTo(W0.sleigh.a, W0.sleigh.b, '#ffd23f', s); ctx.restore(); }
    else drawSleigh(h, sl, s, t);
    // snow falling
    ctx.fillStyle = 'rgba(255,255,255,0.9)'; for (let i = 0; i < 60; i++) { const x = ((i * 61 + t * 5) % (EW + 2 * XMg)) - XMg, y = ((i * 89 + t * 12) % EH), q = W2S({ x: x + Math.sin(t + i) * 4, y }); ctx.beginPath(); ctx.arc(q.x, q.y, (0.6 + (i % 3) * 0.3) * s, 0, 7); ctx.fill(); }
    void dpr;
  }
  function drawReindeer(p, ang, s, ph) {
    const q = W2S(p); ctx.save(); ctx.translate(q.x, q.y); ctx.rotate(ang); const k = s * 1.5;
    ctx.fillStyle = 'rgba(0,0,0,0.18)'; ctx.beginPath(); ctx.ellipse(1 * k, 1.5 * k, 5 * k, 2 * k, 0, 0, 7); ctx.fill();
    ctx.strokeStyle = '#5d4037'; ctx.lineWidth = Math.max(1, 0.8 * k); ctx.lineCap = 'round'; const leg = Math.sin(ph) * 1.4 * k;
    for (const [x, sg] of [[2.4, 1], [-2.4, -1]]) for (const y of [-1.3, 1.3]) { ctx.beginPath(); ctx.moveTo(x * k, y * k); ctx.lineTo(x * k + leg * sg * (y > 0 ? 1 : -1), y * k * 1.8); ctx.stroke(); }
    ctx.fillStyle = '#8d6e63'; ctx.beginPath(); ctx.ellipse(0, 0, 4.2 * k, 1.8 * k, 0, 0, 7); ctx.fill(); ctx.beginPath(); ctx.arc(4.8 * k, 0, 1.5 * k, 0, 7); ctx.fill();
    ctx.fillStyle = '#efebe9'; ctx.beginPath(); ctx.arc(-4 * k, 0, 0.8 * k, 0, 7); ctx.fill();
    ctx.strokeStyle = '#d7ccc8'; ctx.lineWidth = Math.max(1, 0.5 * k); for (const sg of [-1, 1]) { ctx.beginPath(); ctx.moveTo(4.4 * k, sg * 0.8 * k); ctx.lineTo(3.4 * k, sg * 3.2 * k); ctx.moveTo(3.8 * k, sg * 2 * k); ctx.lineTo(2.4 * k, sg * 2.6 * k); ctx.moveTo(3.6 * k, sg * 2.6 * k); ctx.lineTo(4.6 * k, sg * 3.6 * k); ctx.stroke(); }
    ctx.restore();
  }
  function drawSleigh(h, sl, s, t) {
    const S0 = h.wild.sleigh, u = { x: S0.b.x - S0.a.x, y: S0.b.y - S0.a.y }, L = Math.hypot(u.x, u.y) || 1, ang = Math.atan2(u.y, u.x), p = sl.p;
    const g = W2S(p); ctx.save(); ctx.strokeStyle = 'rgba(255,210,63,0.9)'; ctx.setLineDash([4, 4]); ctx.lineWidth = Math.max(1.5, 0.6 * s); ctx.beginPath(); ctx.arc(g.x, g.y, 14 * s, 0, 7); ctx.stroke(); ctx.restore(); // the catch zone on the ground
    ctx.fillStyle = 'rgba(0,0,0,0.2)'; ctx.beginPath(); ctx.ellipse(g.x, g.y, 9 * s, 4 * s, ang, 0, 7); ctx.fill();
    const air = { x: p.x, y: p.y - 16 };
    for (let i = 0; i < 10; i++) { const f = i / 10, q = W2S({ x: air.x - u.x / L * (6 + i * 4), y: air.y - u.y / L * (6 + i * 4) + Math.sin(t * 9 + i) * 1.2 }); ctx.fillStyle = `rgba(255,236,130,${0.8 * (1 - f)})`; ctx.beginPath(); ctx.arc(q.x, q.y, (1.6 - f) * s, 0, 7); ctx.fill(); }
    for (const [d, sd] of [[20, -2.4], [20, 2.4], [30, -2.4], [30, 2.4]]) { const q = { x: air.x + u.x / L * d - u.y / L * sd, y: air.y + u.y / L * d + u.x / L * sd }; drawReindeer(q, ang, s * 0.85, t * 14 + d); }
    const a = W2S(air); ctx.save(); ctx.translate(a.x, a.y); ctx.rotate(ang); const k = s * 2.1;
    ctx.strokeStyle = '#8d6e63'; ctx.lineWidth = Math.max(1, 0.4 * k); ctx.beginPath(); ctx.moveTo(4 * k, 0); ctx.lineTo(10 * k, 0); ctx.stroke();
    ctx.fillStyle = '#c62828'; ctx.beginPath(); ctx.roundRect ? ctx.roundRect(-5 * k, -3 * k, 9 * k, 6 * k, 2 * k) : ctx.rect(-5 * k, -3 * k, 9 * k, 6 * k); ctx.fill();
    ctx.strokeStyle = '#ffd23f'; ctx.lineWidth = Math.max(1, 0.6 * k); ctx.beginPath(); ctx.moveTo(-6 * k, 3.6 * k); ctx.lineTo(5 * k, 3.6 * k); ctx.quadraticCurveTo(7 * k, 3.6 * k, 6 * k, 1.5 * k); ctx.moveTo(-6 * k, -3.6 * k); ctx.lineTo(5 * k, -3.6 * k); ctx.quadraticCurveTo(7 * k, -3.6 * k, 6 * k, -1.5 * k); ctx.stroke();
    ctx.fillStyle = '#8d6e63'; ctx.beginPath(); ctx.arc(-2.5 * k, 0, 2 * k, 0, 7); ctx.fill(); ctx.fillStyle = '#e53935'; ctx.beginPath(); ctx.arc(1 * k, 0, 1.8 * k, 0, 7); ctx.fill(); ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(1 * k, 0, 0.9 * k, 0, 7); ctx.fill();
    ctx.restore();
  }
  function npDecor(d, k, s) {
    const t = wildT, sh = (w, h2) => { ctx.fillStyle = 'rgba(0,0,0,0.16)'; ctx.beginPath(); ctx.ellipse(2 * k, 2.5 * k, w * k, h2 * k, 0, 0, 7); ctx.fill(); };
    if (d.kind === 'workshop') { sh(12, 8); ctx.rotate(d.a * 0.2); ctx.fillStyle = '#6d4c41'; ctx.fillRect(-11 * k, -7 * k, 22 * k, 14 * k); ctx.fillStyle = '#c62828'; ctx.fillRect(-12 * k, -8 * k, 24 * k, 5 * k); ctx.fillStyle = '#fff'; ctx.fillRect(-12 * k, -8.5 * k, 24 * k, 1.6 * k); ctx.fillStyle = '#ffe082'; for (const x of [-7, 0, 7]) ctx.fillRect((x - 1.5) * k, 0, 3 * k, 3 * k); ctx.fillStyle = '#ffd23f'; ctx.font = `900 ${Math.max(6, 2.2 * k)}px Inter,sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText('TOYS', 0, -5.5 * k); }
    else if (d.kind === 'xtree') { sh(5, 4); for (const [rr, c] of [[5, '#1b5e20'], [3.6, '#2e7d32'], [2.2, '#43a047']]) { ctx.fillStyle = c; ctx.beginPath(); ctx.arc(0, 0, rr * k, 0, 7); ctx.fill(); } ctx.fillStyle = '#ffd23f'; ctx.beginPath(); for (let i = 0; i < 10; i++) { const a = i * Math.PI / 5 - Math.PI / 2, r2 = (i % 2 ? 0.6 : 1.4) * k; i ? ctx.lineTo(Math.cos(a) * r2, Math.sin(a) * r2) : ctx.moveTo(Math.cos(a) * r2, Math.sin(a) * r2); } ctx.fill(); for (let i = 0; i < 6; i++) { const a = i + d.a; ctx.fillStyle = ['#ff5252', '#40c4ff', '#ffd740'][i % 3]; ctx.globalAlpha = 0.6 + 0.4 * Math.sin(t * 3 + i); ctx.beginPath(); ctx.arc(Math.cos(a) * 3.8 * k, Math.sin(a) * 3.8 * k, 0.7 * k, 0, 7); ctx.fill(); } ctx.globalAlpha = 1; }
    else if (d.kind === 'snowman') { sh(3, 2); ctx.fillStyle = '#fff'; ctx.strokeStyle = '#cfd8dc'; ctx.lineWidth = Math.max(0.8, 0.3 * k); for (const [y, r] of [[1.5, 2.6], [-1.6, 1.8]]) { ctx.beginPath(); ctx.arc(0, y * k, r * k, 0, 7); ctx.fill(); ctx.stroke(); } ctx.fillStyle = '#ff7043'; ctx.beginPath(); ctx.moveTo(0, -1.6 * k); ctx.lineTo(2 * k, -1.3 * k); ctx.lineTo(0, -1.1 * k); ctx.fill(); ctx.fillStyle = '#c62828'; ctx.fillRect(-1.8 * k, -0.4 * k, 3.6 * k, 0.8 * k); }
    else if (d.kind === 'presents') { sh(4, 3); for (const [x, y, w, c] of [[-2, 0.5, 3.4, '#c62828'], [1.6, 0.8, 3, '#1565c0'], [0, -2, 2.6, '#2e7d32']]) { ctx.fillStyle = c; ctx.fillRect((x - w / 2) * k, (y - w / 2) * k, w * k, w * k); ctx.fillStyle = '#ffd23f'; ctx.fillRect((x - 0.25) * k, (y - w / 2) * k, 0.5 * k, w * k); ctx.fillRect((x - w / 2) * k, (y - 0.25) * k, w * k, 0.5 * k); } }
    else if (d.kind === 'candy') { ctx.rotate(d.a); ctx.lineCap = 'round'; ctx.lineWidth = 1.4 * k; ctx.strokeStyle = '#fff'; ctx.beginPath(); ctx.moveTo(0, 4 * k); ctx.lineTo(0, -2 * k); ctx.arc(1.4 * k, -2 * k, 1.4 * k, Math.PI, 0); ctx.stroke(); ctx.strokeStyle = '#e53935'; ctx.setLineDash([1.2 * k, 1.2 * k]); ctx.stroke(); ctx.setLineDash([]); }
    else if (d.kind === 'lamp') { ctx.fillStyle = 'rgba(255,224,130,0.25)'; ctx.beginPath(); ctx.arc(0, 0, 5 * k, 0, 7); ctx.fill(); ctx.fillStyle = '#263238'; ctx.beginPath(); ctx.arc(0, 0, 1.1 * k, 0, 7); ctx.fill(); ctx.fillStyle = '#ffe082'; ctx.beginPath(); ctx.arc(0, 0, 0.7 * k, 0, 7); ctx.fill(); }
    else if (d.kind === 'sledge') { ctx.rotate(d.a); ctx.fillStyle = '#8d6e63'; ctx.fillRect(-3 * k, -1.5 * k, 6 * k, 3 * k); ctx.strokeStyle = '#c62828'; ctx.lineWidth = Math.max(0.8, 0.4 * k); ctx.beginPath(); ctx.moveTo(-3.5 * k, 2 * k); ctx.lineTo(3.5 * k, 2 * k); ctx.moveTo(-3.5 * k, -2 * k); ctx.lineTo(3.5 * k, -2 * k); ctx.stroke(); }
    else if (d.kind === 'gingerbread') { sh(7, 5); ctx.rotate(d.a * 0.2); ctx.fillStyle = '#a0522d'; ctx.fillRect(-7 * k, -5 * k, 14 * k, 10 * k); ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.moveTo(-8 * k, -5 * k); for (let x = -8; x <= 8; x += 2) ctx.lineTo(x * k, (-5 + (x % 4 ? 1.2 : 0)) * k); ctx.lineTo(8 * k, -6.5 * k); ctx.lineTo(-8 * k, -6.5 * k); ctx.fill(); for (const [x, c] of [[-4, '#e53935'], [0, '#43a047'], [4, '#fdd835']]) { ctx.fillStyle = c; ctx.beginPath(); ctx.arc(x * k, -1 * k, 1 * k, 0, 7); ctx.fill(); } ctx.fillStyle = '#5d2e0c'; ctx.fillRect(-1.5 * k, 1 * k, 3 * k, 4 * k); }
    else if (d.kind === 'igloo') { sh(6, 4); ctx.fillStyle = '#f5fbff'; ctx.strokeStyle = '#b3d4e6'; ctx.lineWidth = Math.max(0.8, 0.35 * k); ctx.beginPath(); ctx.arc(0, 0, 6 * k, 0, 7); ctx.fill(); ctx.stroke(); for (const r of [2, 4]) { ctx.beginPath(); ctx.arc(0, 0, r * k, 0, 7); ctx.stroke(); } ctx.fillStyle = '#90a4ae'; ctx.beginPath(); ctx.arc(0, 5 * k, 2 * k, Math.PI, 0); ctx.fill(); }
    else if (d.kind === 'stable') { sh(10, 6); ctx.rotate(d.a * 0.2); ctx.fillStyle = '#795548'; ctx.fillRect(-10 * k, -5 * k, 20 * k, 10 * k); ctx.fillStyle = '#fff'; ctx.fillRect(-10 * k, -6 * k, 20 * k, 2 * k); ctx.fillStyle = '#4e342e'; for (const x of [-6, 0, 6]) ctx.fillRect((x - 2) * k, -1 * k, 4 * k, 6 * k); ctx.fillStyle = '#ffd23f'; ctx.font = `900 ${Math.max(5, 1.8 * k)}px Inter,sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText('REINDEER', 0, -3 * k); }
    else if (d.kind === 'bigtree') { sh(9, 7); for (const [rr, c] of [[9, '#1b5e20'], [7, '#2e7d32'], [5, '#388e3c'], [3, '#43a047']]) { ctx.fillStyle = c; ctx.beginPath(); for (let i = 0; i < 16; i++) { const a = i * Math.PI / 8, r2 = (i % 2 ? 0.72 : 1) * rr * k; i ? ctx.lineTo(Math.cos(a) * r2, Math.sin(a) * r2) : ctx.moveTo(Math.cos(a) * r2, Math.sin(a) * r2); } ctx.closePath(); ctx.fill(); }
      for (let i = 0; i < 14; i++) { const a = i * 0.9, r2 = (3 + (i % 3) * 2.2) * k; ctx.fillStyle = ['#ff5252', '#ffd740', '#40c4ff', '#e040fb'][i % 4]; ctx.globalAlpha = 0.55 + 0.45 * Math.sin(t * 4 + i); ctx.beginPath(); ctx.arc(Math.cos(a) * r2, Math.sin(a) * r2, 0.8 * k, 0, 7); ctx.fill(); } ctx.globalAlpha = 1;
      ctx.fillStyle = '#ffd23f'; ctx.beginPath(); for (let i = 0; i < 10; i++) { const a = i * Math.PI / 5 - Math.PI / 2, r2 = (i % 2 ? 1 : 2.4) * k; i ? ctx.lineTo(Math.cos(a) * r2, Math.sin(a) * r2) : ctx.moveTo(Math.cos(a) * r2, Math.sin(a) * r2); } ctx.fill(); }
    else if (d.kind === 'pole') { sh(2, 1.5); ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(0, 0, 1.6 * k, 0, 7); ctx.fill(); ctx.strokeStyle = '#e53935'; ctx.lineWidth = Math.max(1, 0.6 * k); ctx.beginPath(); ctx.arc(0, 0, 1.1 * k, 0, 4); ctx.stroke(); ctx.fillStyle = '#ffd23f'; ctx.beginPath(); ctx.arc(0, 0, 0.7 * k, 0, 7); ctx.fill(); ctx.save(); ctx.fillStyle = '#1b5e20'; ctx.fillRect(1.6 * k, -3 * k, 9 * k, 3 * k); ctx.fillStyle = '#fff'; ctx.font = `900 ${Math.max(5, 1.6 * k)}px Inter,sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText('NORTH POLE', 6.1 * k, -1.5 * k); ctx.restore(); }
    else if (d.kind === 'market') { sh(5, 4); ctx.rotate(d.a * 0.3); ctx.fillStyle = '#6d4c41'; ctx.fillRect(-5 * k, -3 * k, 10 * k, 6 * k); for (let i = 0; i < 5; i++) { ctx.fillStyle = i % 2 ? '#fff' : '#c62828'; ctx.fillRect((-5 + i * 2) * k, -4.5 * k, 2 * k, 2.5 * k); } ctx.fillStyle = '#ffe082'; ctx.fillRect(-3.5 * k, 0, 7 * k, 1.4 * k); }
    else if (d.kind === 'bear') { const w = Math.sin(t * 1.5 + d.a * 4) * 0.8 * k; sh(4, 2); ctx.translate(w, 0); ctx.fillStyle = '#fafafa'; ctx.strokeStyle = '#cfd8dc'; ctx.lineWidth = Math.max(0.8, 0.3 * k); ctx.beginPath(); ctx.ellipse(0, 0, 4 * k, 2.4 * k, 0, 0, 7); ctx.fill(); ctx.stroke(); ctx.beginPath(); ctx.arc(4.2 * k, -0.4 * k, 1.6 * k, 0, 7); ctx.fill(); ctx.stroke(); ctx.fillStyle = '#263238'; ctx.beginPath(); ctx.arc(5.6 * k, -0.4 * k, 0.4 * k, 0, 7); ctx.fill(); }
    else if (d.kind === 'bauble') { sh(3, 2); ctx.fillStyle = ['#e53935', '#1e88e5', '#fdd835'][Math.floor(d.a * 3) % 3]; ctx.beginPath(); ctx.arc(0, 0, 3 * k, 0, 7); ctx.fill(); ctx.fillStyle = 'rgba(255,255,255,0.5)'; ctx.beginPath(); ctx.arc(-1 * k, -1 * k, 1 * k, 0, 7); ctx.fill(); ctx.fillStyle = '#ffd23f'; ctx.fillRect(-0.8 * k, -3.8 * k, 1.6 * k, 1 * k); }
    else if (d.kind === 'stocking') { ctx.rotate(d.a * 0.3); ctx.fillStyle = '#c62828'; ctx.beginPath(); ctx.moveTo(-1.2 * k, -3 * k); ctx.lineTo(1.2 * k, -3 * k); ctx.lineTo(1.2 * k, 1 * k); ctx.lineTo(3 * k, 2 * k); ctx.lineTo(2.4 * k, 3.4 * k); ctx.lineTo(-1.2 * k, 2 * k); ctx.fill(); ctx.fillStyle = '#fff'; ctx.fillRect(-1.5 * k, -3.8 * k, 3 * k, 1.2 * k); }
    else if (d.kind === 'elf') { const b = Math.abs(Math.sin(t * 5 + d.a * 9)) * k; sh(1.6, 1); ctx.fillStyle = '#2e7d32'; ctx.beginPath(); ctx.arc(0, -b * 0.4, 1.6 * k, 0, 7); ctx.fill(); ctx.fillStyle = '#ffccbc'; ctx.beginPath(); ctx.arc(0, -b * 0.4 - 1.6 * k, 1 * k, 0, 7); ctx.fill(); ctx.fillStyle = '#c62828'; ctx.beginPath(); ctx.moveTo(-1 * k, -b * 0.4 - 2.2 * k); ctx.lineTo(1 * k, -b * 0.4 - 2.2 * k); ctx.lineTo(1.6 * k, -b * 0.4 - 4 * k); ctx.fill(); }
  }
  // ---------- Space Station ----------
  function drawSpaceBg(h, s) {
    const t = wildT, W0 = h.wild;
    // the asteroid the course is built on: grey moon rock either side of the fairway, craters in it
    ctx.save(); ctx.lineJoin = 'round'; ctx.lineCap = 'round'; ctx.beginPath(); h.fair.forEach((p, i) => { const w = W2S(p); i ? ctx.lineTo(w.x, w.y) : ctx.moveTo(w.x, w.y); });
    ctx.strokeStyle = '#3c4152'; ctx.lineWidth = (h.hw + E.LAND_W) * 2 * s + 6 * s; ctx.stroke(); ctx.strokeStyle = '#5a6072'; ctx.lineWidth = (h.hw + E.LAND_W) * 2 * s; ctx.stroke(); ctx.restore();
    ctx.save(); ctx.beginPath(); h.fair.forEach((p, i) => { const w = W2S(p); i ? ctx.lineTo(w.x, w.y) : ctx.moveTo(w.x, w.y); }); ctx.lineWidth = (h.hw + E.LAND_W) * 2 * s; ctx.strokeStyle = 'rgba(0,0,0,0)'; ctx.restore();
    for (let i = 0; i < 120; i++) { const x = ((i * 97.3) % (EW + 2 * XMg)) - XMg, y = (i * 53.7) % EH, q = W2S({ x, y }), tw = 0.45 + 0.55 * Math.abs(Math.sin(t * (0.6 + (i % 5) * 0.3) + i)); ctx.fillStyle = `rgba(255,255,255,${tw * (i % 4 ? 0.6 : 1)})`; ctx.fillRect(q.x, q.y, Math.max(1, (i % 7 ? 0.35 : 0.7) * s), Math.max(1, (i % 7 ? 0.35 : 0.7) * s)); }
    const P = W0.planet, py = EH + 40 - ((t * 1.5 + P.ph * 60) % 120), pc = W2S({ x: P.x, y: py }), R = 70 * s; // a planet rising slowly behind the course
    const g = ctx.createRadialGradient(pc.x - R * 0.3, pc.y - R * 0.3, R * 0.1, pc.x, pc.y, R); g.addColorStop(0, '#81d4fa'); g.addColorStop(0.6, '#1565c0'); g.addColorStop(1, '#0b1f4a'); ctx.fillStyle = g; ctx.beginPath(); ctx.arc(pc.x, pc.y, R, 0, 7); ctx.fill(); // Earth, rising behind the station
    ctx.save(); ctx.beginPath(); ctx.arc(pc.x, pc.y, R, 0, 7); ctx.clip(); ctx.fillStyle = 'rgba(102,187,106,0.8)'; for (const [dx, dy, rx, ry] of [[-0.3, -0.2, 0.3, 0.18], [0.25, 0.1, 0.22, 0.3], [-0.05, 0.45, 0.25, 0.12]]) { ctx.beginPath(); ctx.ellipse(pc.x + dx * R, pc.y + dy * R, rx * R, ry * R, 0.4, 0, 7); ctx.fill(); } ctx.fillStyle = 'rgba(255,255,255,0.5)'; ctx.beginPath(); ctx.ellipse(pc.x + 0.1 * R, pc.y - 0.5 * R, 0.4 * R, 0.08 * R, -0.2, 0, 7); ctx.fill(); ctx.restore();
    ctx.strokeStyle = 'rgba(129,212,250,0.5)'; ctx.lineWidth = Math.max(2, s * 1.2); ctx.beginPath(); ctx.arc(pc.x, pc.y, R + 2 * s, 0, 7); ctx.stroke();
    const ss = (t * 0.35) % 1; if (ss < 0.18) { const f = ss / 0.18, a = W2S({ x: -40 + f * 400, y: 80 + f * 140 }), b = W2S({ x: -40 + f * 400 - 30, y: 80 + f * 140 - 10 }); const gr = ctx.createLinearGradient(a.x, a.y, b.x, b.y); gr.addColorStop(0, 'rgba(255,255,255,0.9)'); gr.addColorStop(1, 'rgba(255,255,255,0)'); ctx.strokeStyle = gr; ctx.lineWidth = Math.max(1, s * 0.5); ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke(); }
  }
  function drawSpace(h, s, t) {
    const W0 = h.wild, hungry = ((h.wstate && h.wstate.stroke) || 0) % 2 === 1;
    // the void between the asteroid and the platform (anything here is lost), then the floating platform
    { const G = h.green, c = W2S(G), Rv = E.VOID_R * s, Rp = (h.GR + E.PLATFORM_PAD) * s;
      ctx.save(); ctx.beginPath(); ctx.arc(c.x, c.y, Rv, 0, 7); ctx.arc(c.x, c.y, Rp + 3 * s, 0, 7, true); ctx.clip('evenodd');
      ctx.fillStyle = '#0a0f24'; ctx.fillRect(0, 0, cv.width, cv.height);
      for (let i = 0; i < 90; i++) { const a = i * 2.39996, r2 = Rp + 6 * s + ((i * 53) % 100) / 100 * (Rv - Rp), q = { x: c.x + Math.cos(a) * r2, y: c.y + Math.sin(a) * r2 }; ctx.fillStyle = `rgba(255,255,255,${0.35 + 0.6 * Math.abs(Math.sin(t * 0.8 + i))})`; ctx.fillRect(q.x, q.y, Math.max(1, 0.45 * s), Math.max(1, 0.45 * s)); }
      ctx.restore();
      ctx.save(); ctx.beginPath(); ctx.arc(c.x, c.y, Rp + 3 * s, 0, 7); ctx.arc(c.x, c.y, h.GR * s, 0, 7, true); ctx.fillStyle = '#90a4ae'; ctx.fill('evenodd'); ctx.restore(); // the platform's metal deck
      ctx.save(); ctx.strokeStyle = '#18ffff'; ctx.shadowColor = '#18ffff'; ctx.shadowBlur = 10; ctx.lineWidth = Math.max(1.5, 0.6 * s); ctx.beginPath(); ctx.arc(c.x, c.y, Rp + 3 * s, 0, 7); ctx.stroke(); ctx.restore();
      for (let k = 0; k < 8; k++) { const a = k * Math.PI / 4 + t * 0.2, q = { x: c.x + Math.cos(a) * (Rp + 3 * s), y: c.y + Math.sin(a) * (Rp + 3 * s) }; ctx.fillStyle = k % 2 ? '#ff5252' : '#69f0ae'; ctx.beginPath(); ctx.arc(q.x, q.y, Math.max(1.5, 0.7 * s), 0, 7); ctx.fill(); }
      ctx.save(); ctx.setLineDash([5 * s, 5 * s]); ctx.strokeStyle = 'rgba(255,82,82,0.45)'; ctx.lineWidth = Math.max(1, 0.5 * s); ctx.beginPath(); ctx.arc(c.x, c.y, Rv, 0, 7); ctx.stroke(); ctx.restore();
      label({ x: G.x, y: G.y + h.GR + E.PLATFORM_PAD + 9 }, "Platform: out of reach. Find a way across", s);
      label(W0.edge, 'End of the asteroid: the void beyond', s); }
    drawSaturn(h, s, t);
    // the launch pad on the tee
    const tp = W2S(h.tee); ctx.save(); ctx.strokeStyle = '#ffd23f'; ctx.lineWidth = Math.max(2, s * 0.8); ctx.setLineDash([3 * s, 3 * s]); ctx.beginPath(); ctx.arc(tp.x, tp.y, 11 * s, 0, 7); ctx.stroke(); ctx.restore();
    rrect({ x: h.tee.x - 13, y: h.tee.y, w: 3, h: 16, a: 0 }, s, '#90a4ae', '#455a64', 1);
    // low-gravity rings
    for (const g of W0.rings) { const q = W2S(g), pu = 0.5 + 0.5 * Math.sin(t * 3 + g.x); ctx.save(); ctx.shadowColor = '#18ffff'; ctx.shadowBlur = 12; ctx.strokeStyle = `rgba(24,255,255,${0.55 + 0.4 * pu})`; ctx.lineWidth = Math.max(1.5, s * 0.6); for (const f of [1, 0.66, 0.33]) { ctx.beginPath(); ctx.arc(q.x, q.y, g.r * s * (f + 0.1 * pu), 0, 7); ctx.stroke(); } ctx.restore(); }
    label({ x: W0.rings[0].x, y: W0.rings[0].y - 14 }, 'Low gravity: floats you on', s);
    // the asteroid belt
    const B = W0.belt; ctx.save(); ctx.globalAlpha = 0.3; dashTo(B.a, B.b, '#b0bec5', s); ctx.restore();
    for (const [i, A] of B.rocks.entries()) { const p = E.asteroidAt(h, A, t), q = W2S(p), R = A.r * s; ctx.save(); ctx.translate(q.x, q.y); ctx.rotate(t * (0.6 + i * 0.2)); ctx.fillStyle = 'rgba(0,0,0,0.3)'; ctx.beginPath(); ctx.ellipse(R * 0.4, R * 0.5, R, R * 0.7, 0, 0, 7); ctx.fill(); ctx.fillStyle = '#6d6a66'; ctx.beginPath(); for (let k = 0; k < 9; k++) { const a = k * Math.PI * 2 / 9, r2 = R * (0.75 + 0.25 * Math.sin(k * 2.3 + i)); k ? ctx.lineTo(Math.cos(a) * r2, Math.sin(a) * r2) : ctx.moveTo(Math.cos(a) * r2, Math.sin(a) * r2); } ctx.closePath(); ctx.fill(); ctx.fillStyle = '#4e4b48'; ctx.beginPath(); ctx.arc(R * 0.2, -R * 0.2, R * 0.25, 0, 7); ctx.arc(-R * 0.3, R * 0.25, R * 0.15, 0, 7); ctx.fill(); ctx.restore(); }
    label({ x: (B.a.x + B.b.x) / 2, y: (B.a.y + B.b.y) / 2 - 12 }, 'Asteroid belt', s);
    // the black hole
    const HB = W0.hole, c = W2S(HB), core = (HB.core + (hungry ? 5 : 0)) * s;
    for (let k = 0; k < 3; k++) { ctx.save(); ctx.translate(c.x, c.y); ctx.rotate(t * (1.4 - k * 0.3) + k * 2); const gr = ctx.createLinearGradient(-HB.ring * s, 0, HB.ring * s, 0); gr.addColorStop(0, 'rgba(255,111,0,0)'); gr.addColorStop(0.5, k % 2 ? 'rgba(170,0,255,0.55)' : 'rgba(255,145,0,0.6)'); gr.addColorStop(1, 'rgba(255,111,0,0)'); ctx.strokeStyle = gr; ctx.lineWidth = Math.max(2, (4 - k) * s); ctx.beginPath(); ctx.ellipse(0, 0, (HB.ring - 4 - k * 5) * s, (HB.ring - 4 - k * 5) * s * 0.55, 0, 0, Math.PI * 1.6); ctx.stroke(); ctx.restore(); }
    ctx.save(); ctx.setLineDash([3 * s, 4 * s]); ctx.strokeStyle = 'rgba(255,145,0,0.6)'; ctx.lineWidth = Math.max(1, s * 0.4); ctx.beginPath(); ctx.arc(c.x, c.y, HB.ring * s, 0, 7); ctx.stroke(); ctx.restore();
    const gc = ctx.createRadialGradient(c.x, c.y, core * 0.3, c.x, c.y, core * 1.5); gc.addColorStop(0, '#000'); gc.addColorStop(0.65, '#000'); gc.addColorStop(1, 'rgba(0,0,0,0)'); ctx.fillStyle = gc; ctx.beginPath(); ctx.arc(c.x, c.y, core * 1.5, 0, 7); ctx.fill();
    ctx.strokeStyle = 'rgba(255,200,120,0.9)'; ctx.lineWidth = Math.max(1, s * 0.5); ctx.beginPath(); ctx.arc(c.x, c.y, core, 0, 7); ctx.stroke();
    label({ x: HB.x, y: HB.y + HB.ring + 7 }, hungry ? 'Black hole: HUNGRY' : 'Black hole: calm', s, true);
    label({ x: HB.x, y: HB.y + HB.ring + 21 }, 'Skim the edge to slingshot', s);
    dashTo(HB, HB.fling, 'rgba(255,145,0,0.45)', s);
    // the wormhole pair
    const WM = { ...E.wormAt(h, t), r: W0.worm.a.r };
    for (const [P, col] of [[WM, '186,104,200'], [W0.worm.b, '124,77,255']]) { const q = W2S(P); for (let k = 0; k < 4; k++) { ctx.save(); ctx.translate(q.x, q.y); ctx.rotate(-t * 2 + k * 1.6); ctx.strokeStyle = `rgba(${col},${0.9 - k * 0.18})`; ctx.lineWidth = Math.max(1.5, s * 0.6); ctx.beginPath(); ctx.arc(0, 0, (6.5 - k * 1.3) * s, 0, Math.PI * 1.3); ctx.stroke(); ctx.restore(); } }
    ctx.save(); ctx.globalAlpha = 0.25; dashTo(WM, W0.worm.b, '#ce93d8', s); ctx.restore();
    label({ x: W0.worm.a.x, y: W0.worm.a.y + 16 }, 'Wormhole: catch it as it drifts', s);
    drawUfos(h, s, t);
  }
  function drawSaturn(h, s, t) {
    const S0 = h.wild.saturn, c = W2S(S0), ring = (front) => { ctx.save(); ctx.translate(c.x, c.y); ctx.rotate(S0.tilt); for (const [f, col, w] of [[1.12, 'rgba(255,224,178,0.55)', 3.2], [0.95, 'rgba(215,170,110,0.85)', 4.2], [0.75, 'rgba(255,236,200,0.7)', 3], [0.58, 'rgba(190,150,100,0.6)', 2]]) { ctx.strokeStyle = col; ctx.lineWidth = Math.max(1.5, w * s); ctx.beginPath(); ctx.ellipse(0, 0, S0.rx * f * s, S0.ry * f * s, 0, front ? 0 : Math.PI, front ? Math.PI : Math.PI * 2); ctx.stroke(); } ctx.restore(); };
    ctx.fillStyle = 'rgba(0,0,0,0.35)'; ctx.beginPath(); ctx.ellipse(c.x + 4 * s, c.y + 5 * s, S0.rx * s, S0.ry * s, S0.tilt, 0, 7); ctx.fill();
    ring(false); // the back of the rings
    const R = S0.body * s, g = ctx.createRadialGradient(c.x - R * 0.35, c.y - R * 0.35, R * 0.1, c.x, c.y, R); g.addColorStop(0, '#ffe0b2'); g.addColorStop(0.55, '#e0a96d'); g.addColorStop(1, '#8d5a2b'); ctx.fillStyle = g; ctx.beginPath(); ctx.arc(c.x, c.y, R, 0, 7); ctx.fill();
    ctx.save(); ctx.beginPath(); ctx.arc(c.x, c.y, R, 0, 7); ctx.clip(); ctx.strokeStyle = 'rgba(141,90,43,0.45)'; ctx.lineWidth = Math.max(1, 0.8 * s); for (const y of [-0.45, -0.1, 0.25, 0.55]) { ctx.beginPath(); ctx.moveTo(c.x - R, c.y + y * R); ctx.quadraticCurveTo(c.x, c.y + y * R + 2 * s, c.x + R, c.y + y * R); ctx.stroke(); } ctx.restore();
    ring(true); // the front of the rings, over the planet
    for (let k = 0; k < 3; k++) { const a = t * 0.9 + k * 2.1, q = { x: c.x + Math.cos(S0.tilt) * Math.cos(a) * S0.rx * 0.85 * s - Math.sin(S0.tilt) * Math.sin(a) * S0.ry * 0.85 * s, y: c.y + Math.sin(S0.tilt) * Math.cos(a) * S0.rx * 0.85 * s + Math.cos(S0.tilt) * Math.sin(a) * S0.ry * 0.85 * s }; ctx.fillStyle = 'rgba(255,255,255,0.9)'; ctx.beginPath(); ctx.arc(q.x, q.y, Math.max(1, 0.6 * s), 0, 7); ctx.fill(); } // ring dust racing round
    dashTo(S0, S0.toGreen, 'rgba(105,240,174,0.75)', s); arrowHead(S0, S0.toGreen, 'rgba(105,240,174,0.75)', s);
    label({ x: S0.x, y: S0.y - S0.ry - 9 }, "Saturn: land on the green side of the rings", s);
  }
  function drawUfos(h, s, t) {
    for (const U of h.wild.ufos || []) {
      const a = t * U.sp + U.ph, p = { x: U.cx + Math.sin(a) * U.ax, y: U.cy + Math.sin(a * 1.7) * U.ay }, q = W2S(p), k = s * 1.5, bob = Math.sin(t * 3 + U.ph) * 1.2 * k;
      ctx.fillStyle = 'rgba(0,0,0,0.25)'; ctx.beginPath(); ctx.ellipse(q.x + 6 * k, q.y + 8 * k, 6 * k, 2 * k, 0, 0, 7); ctx.fill();
      if (Math.sin(a * 2.3) > 0.6) { ctx.fillStyle = `rgba(${U.col === '#69f0ae' ? '105,240,174' : U.col === '#ff4081' ? '255,64,129' : '64,196,255'},0.18)`; ctx.beginPath(); ctx.moveTo(q.x - 2 * k, q.y + bob); ctx.lineTo(q.x + 2 * k, q.y + bob); ctx.lineTo(q.x + 5 * k, q.y + 10 * k); ctx.lineTo(q.x - 5 * k, q.y + 10 * k); ctx.fill(); } // a tractor beam now and then
      ctx.fillStyle = '#b0bec5'; ctx.beginPath(); ctx.ellipse(q.x, q.y + bob, 6 * k, 2.2 * k, 0, 0, 7); ctx.fill();
      ctx.fillStyle = 'rgba(178,235,242,0.85)'; ctx.beginPath(); ctx.ellipse(q.x, q.y - 1.2 * k + bob, 2.8 * k, 2.2 * k, 0, Math.PI, 0); ctx.fill();
      ctx.fillStyle = '#76ff03'; ctx.beginPath(); ctx.arc(q.x, q.y - 1.6 * k + bob, 0.9 * k, 0, 7); ctx.fill(); // the little green pilot
      for (let i = 0; i < 5; i++) { ctx.fillStyle = (Math.floor(t * 6) + i) % 2 ? U.col : '#fff'; ctx.beginPath(); ctx.arc(q.x + (i - 2) * 2.4 * k, q.y + 0.6 * k + bob, 0.55 * k, 0, 7); ctx.fill(); }
    }
  }
  function drawAurora(h, s) {
    const t = wildT; ctx.save(); ctx.globalCompositeOperation = 'source-over';
    for (let b = 0; b < 3; b++) { const y0 = 30 + b * 22; ctx.beginPath(); for (let x = -E.XM; x <= E.W + E.XM; x += 10) { const y = y0 + Math.sin(x * 0.03 + t * 0.4 + b) * 10 + Math.sin(x * 0.011 - t * 0.25) * 8, q = W2S({ x, y }); x === -E.XM ? ctx.moveTo(q.x, q.y) : ctx.lineTo(q.x, q.y); }
      ctx.strokeStyle = ['rgba(0,200,120,0.45)', 'rgba(0,160,230,0.38)', 'rgba(150,90,255,0.35)'][b]; ctx.lineWidth = (18 - b * 3) * s; ctx.stroke(); }
    ctx.restore();
  }
  function spaceDecor(d, k, s) {
    const t = wildT, sh = (w, h2) => { ctx.fillStyle = 'rgba(0,0,0,0.3)'; ctx.beginPath(); ctx.ellipse(2 * k, 2.5 * k, w * k, h2 * k, 0, 0, 7); ctx.fill(); };
    if (d.kind === 'crater') { ctx.fillStyle = '#1c2236'; ctx.beginPath(); ctx.ellipse(0, 0, 5 * k, 3.6 * k, d.a, 0, 7); ctx.fill(); ctx.strokeStyle = '#3a4260'; ctx.lineWidth = Math.max(1, 0.6 * k); ctx.stroke(); }
    else if (d.kind === 'dish') { sh(6, 4); ctx.rotate(Math.sin(t * 0.3 + d.a) * 0.6); ctx.fillStyle = '#cfd8dc'; ctx.beginPath(); ctx.ellipse(0, 0, 6 * k, 4 * k, 0, 0, 7); ctx.fill(); ctx.fillStyle = '#90a4ae'; ctx.beginPath(); ctx.ellipse(0, 0, 4 * k, 2.6 * k, 0, 0, 7); ctx.fill(); ctx.strokeStyle = '#455a64'; ctx.lineWidth = Math.max(1, 0.4 * k); ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, -4 * k); ctx.stroke(); }
    else if (d.kind === 'satellite') { ctx.rotate(d.a + t * 0.2); ctx.fillStyle = '#1e88e5'; ctx.fillRect(-7 * k, -1.5 * k, 4.5 * k, 3 * k); ctx.fillRect(2.5 * k, -1.5 * k, 4.5 * k, 3 * k); ctx.fillStyle = '#ffd54f'; ctx.fillRect(-2 * k, -2 * k, 4 * k, 4 * k); }
    else if (d.kind === 'rover') { const x = Math.sin(t * 0.4 + d.a) * 6 * k; sh(4, 2.5); ctx.translate(x, 0); ctx.fillStyle = '#eceff1'; ctx.fillRect(-3 * k, -2 * k, 6 * k, 4 * k); ctx.fillStyle = '#263238'; for (const [wx, wy] of [[-3, -2.4], [3, -2.4], [-3, 2.4], [3, 2.4]]) { ctx.beginPath(); ctx.arc(wx * k, wy * k, 1 * k, 0, 7); ctx.fill(); } }
    else if (d.kind === 'beacon') { const on = Math.sin(t * 4 + d.a * 5) > 0; ctx.fillStyle = on ? 'rgba(255,82,82,0.35)' : 'rgba(255,82,82,0.1)'; ctx.beginPath(); ctx.arc(0, 0, 4 * k, 0, 7); ctx.fill(); ctx.fillStyle = on ? '#ff5252' : '#7f2a2a'; ctx.beginPath(); ctx.arc(0, 0, 1.1 * k, 0, 7); ctx.fill(); }
    else if (d.kind === 'antenna') { ctx.strokeStyle = '#b0bec5'; ctx.lineWidth = Math.max(1, 0.5 * k); ctx.beginPath(); ctx.moveTo(0, 3 * k); ctx.lineTo(0, -5 * k); ctx.moveTo(-2 * k, -3 * k); ctx.lineTo(2 * k, -3 * k); ctx.stroke(); ctx.fillStyle = Math.sin(t * 6 + d.a) > 0 ? '#69f0ae' : '#1b5e20'; ctx.beginPath(); ctx.arc(0, -5 * k, 0.8 * k, 0, 7); ctx.fill(); }
    else if (d.kind === 'base') { sh(10, 7); ctx.fillStyle = '#eceff1'; ctx.beginPath(); ctx.arc(0, 0, 8 * k, Math.PI, 0); ctx.fill(); ctx.fillStyle = 'rgba(128,216,255,0.6)'; ctx.beginPath(); ctx.arc(0, 0, 6 * k, Math.PI, 0); ctx.fill(); ctx.fillStyle = '#b0bec5'; ctx.fillRect(-10 * k, 0, 20 * k, 2 * k); for (const x of [-5, 0, 5]) { ctx.fillStyle = Math.sin(t * 3 + x) > 0 ? '#ffd23f' : '#ff8f00'; ctx.beginPath(); ctx.arc(x * k, -2 * k, 0.8 * k, 0, 7); ctx.fill(); } }
    else if (d.kind === 'rocket') { sh(4, 3); ctx.fillStyle = '#eceff1'; ctx.beginPath(); ctx.moveTo(0, -10 * k); ctx.quadraticCurveTo(3 * k, -6 * k, 2.4 * k, 3 * k); ctx.lineTo(-2.4 * k, 3 * k); ctx.quadraticCurveTo(-3 * k, -6 * k, 0, -10 * k); ctx.fill(); ctx.fillStyle = '#e53935'; ctx.beginPath(); ctx.moveTo(-2.4 * k, 1 * k); ctx.lineTo(-4.5 * k, 4 * k); ctx.lineTo(-2.4 * k, 3 * k); ctx.moveTo(2.4 * k, 1 * k); ctx.lineTo(4.5 * k, 4 * k); ctx.lineTo(2.4 * k, 3 * k); ctx.fill(); ctx.fillStyle = '#40c4ff'; ctx.beginPath(); ctx.arc(0, -4 * k, 1.2 * k, 0, 7); ctx.fill(); ctx.fillStyle = `rgba(255,${150 + Math.floor(Math.random() * 80)},0,0.8)`; ctx.beginPath(); ctx.moveTo(-1.6 * k, 3 * k); ctx.lineTo(0, (6 + Math.random() * 2) * k); ctx.lineTo(1.6 * k, 3 * k); ctx.fill(); }
    else if (d.kind === 'astro') { const b = Math.sin(t * 1.2 + d.a * 5) * 1.5 * k; sh(2, 1.4); ctx.translate(0, -Math.abs(b)); ctx.fillStyle = '#fafafa'; ctx.beginPath(); ctx.ellipse(0, 1 * k, 1.8 * k, 2.4 * k, 0, 0, 7); ctx.fill(); ctx.beginPath(); ctx.arc(0, -2 * k, 1.7 * k, 0, 7); ctx.fill(); ctx.fillStyle = '#ffb300'; ctx.beginPath(); ctx.arc(0.4 * k, -2 * k, 1.1 * k, 0, 7); ctx.fill(); ctx.fillStyle = '#90a4ae'; ctx.fillRect(-2.6 * k, -0.5 * k, 1 * k, 2.6 * k); }
    else if (d.kind === 'alien') { const b = Math.abs(Math.sin(t * 4 + d.a * 7)) * k; sh(1.8, 1.2); ctx.fillStyle = '#76ff03'; ctx.beginPath(); ctx.ellipse(0, -b, 1.6 * k, 2 * k, 0, 0, 7); ctx.fill(); ctx.strokeStyle = '#76ff03'; ctx.lineWidth = Math.max(0.8, 0.35 * k); ctx.beginPath(); ctx.moveTo(-0.8 * k, -1.8 * k - b); ctx.lineTo(-1.4 * k, -3.6 * k - b); ctx.moveTo(0.8 * k, -1.8 * k - b); ctx.lineTo(1.4 * k, -3.6 * k - b); ctx.stroke(); ctx.fillStyle = '#000'; ctx.beginPath(); ctx.arc(0, -0.6 * k - b, 0.7 * k, 0, 7); ctx.fill(); ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(0.2 * k, -0.8 * k - b, 0.25 * k, 0, 7); ctx.fill(); }
    else if (d.kind === 'moonrock') { for (const [x, y, r, c] of [[0, 0, 3, '#757b8c'], [2.5, 1.5, 2, '#8a90a1'], [-2, 1.8, 1.6, '#6b7080']]) { ctx.fillStyle = c; ctx.beginPath(); ctx.arc(x * k, y * k, r * k, 0, 7); ctx.fill(); } }
    else if (d.kind === 'flagx') { ctx.strokeStyle = '#cfd8dc'; ctx.lineWidth = Math.max(0.8, 0.35 * k); ctx.beginPath(); ctx.moveTo(0, 3 * k); ctx.lineTo(0, -5 * k); ctx.stroke(); ctx.fillStyle = '#2e7d32'; ctx.fillRect(0, -5 * k, 4 * k, 2.6 * k); ctx.fillStyle = '#ffd23f'; ctx.beginPath(); ctx.arc(2 * k, -3.7 * k, 0.6 * k, 0, 7); ctx.fill(); }
    else if (d.kind === 'module') { sh(10, 6); ctx.rotate(d.a * 0.3); ctx.fillStyle = '#eceff1'; ctx.beginPath(); ctx.roundRect ? ctx.roundRect(-9 * k, -4 * k, 18 * k, 8 * k, 4 * k) : ctx.rect(-9 * k, -4 * k, 18 * k, 8 * k); ctx.fill(); ctx.fillStyle = '#1565c0'; ctx.fillRect(-16 * k, -2.5 * k, 6 * k, 5 * k); ctx.fillRect(10 * k, -2.5 * k, 6 * k, 5 * k); ctx.fillStyle = '#80d8ff'; for (const x of [-5, 0, 5]) { ctx.beginPath(); ctx.arc(x * k, 0, 1.2 * k, 0, 7); ctx.fill(); } }
  }
  function parkDecor(d, k, s) {
    const t = wildT;
    const sh = (w, h2) => { ctx.fillStyle = 'rgba(0,0,0,0.2)'; ctx.beginPath(); ctx.ellipse(2 * k, 2.5 * k, w * k, h2 * k, 0, 0, 7); ctx.fill(); };
    if (d.kind === 'tent') { sh(7, 5); for (let i = 0; i < 8; i++) { ctx.fillStyle = i % 2 ? '#fafafa' : ['#e53935', '#1e88e5'][Math.floor(d.a * 3) % 2]; ctx.beginPath(); ctx.moveTo(0, 0); ctx.arc(0, 0, 7 * k, i * Math.PI / 4, (i + 1) * Math.PI / 4); ctx.fill(); } ctx.fillStyle = '#ffd23f'; ctx.beginPath(); ctx.arc(0, 0, 1.2 * k, 0, 7); ctx.fill(); ctx.fillStyle = '#e53935'; ctx.fillRect(-0.2 * k, -7 * k, 3 * k, 1.6 * k); }
    else if (d.kind === 'carousel') { sh(11, 8); ctx.fillStyle = '#ad1457'; ctx.beginPath(); ctx.arc(0, 0, 11 * k, 0, 7); ctx.fill(); ctx.fillStyle = '#fce4ec'; ctx.beginPath(); ctx.arc(0, 0, 9 * k, 0, 7); ctx.fill();
      for (let i = 0; i < 8; i++) { const a = t * 0.8 + i * Math.PI / 4, y = Math.sin(t * 3 + i) * 0.6 * k; ctx.fillStyle = FUN[i % 6]; ctx.beginPath(); ctx.ellipse(Math.cos(a) * 6.5 * k, Math.sin(a) * 6.5 * k + y, 1.6 * k, 1 * k, a + Math.PI / 2, 0, 7); ctx.fill(); }
      for (let i = 0; i < 12; i++) { ctx.fillStyle = i % 2 ? '#ffd23f' : '#e53935'; ctx.beginPath(); ctx.moveTo(0, 0); ctx.arc(0, 0, 3.6 * k, i * Math.PI / 6, (i + 1) * Math.PI / 6); ctx.fill(); } }
    else if (d.kind === 'teacups') { sh(9, 6); ctx.fillStyle = '#b3e5fc'; ctx.beginPath(); ctx.arc(0, 0, 9 * k, 0, 7); ctx.fill(); for (let i = 0; i < 4; i++) { const a = t * 0.6 + i * Math.PI / 2, x = Math.cos(a) * 5 * k, y = Math.sin(a) * 5 * k; ctx.fillStyle = FUN[i + 1]; ctx.beginPath(); ctx.arc(x, y, 2.3 * k, 0, 7); ctx.fill(); ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(x, y, 1.2 * k, 0, 7); ctx.fill(); } }
    else if (d.kind === 'stall') { ctx.rotate(d.a); sh(5, 3.5); ctx.fillStyle = '#fff'; ctx.fillRect(-4.5 * k, -3 * k, 9 * k, 6 * k); for (let i = 0; i < 5; i++) { ctx.fillStyle = i % 2 ? '#fff' : ['#e53935', '#43a047', '#1e88e5'][Math.floor(d.a * 5) % 3]; ctx.fillRect((-4.5 + i * 1.8) * k, -3 * k, 1.8 * k, 2.2 * k); } ctx.fillStyle = '#f8bbd0'; ctx.beginPath(); ctx.arc(0, 1.2 * k, 1.3 * k, 0, 7); ctx.fill(); }
    else if (d.kind === 'balloons') { for (let i = 0; i < 5; i++) { const bx = (i - 2) * 1.6 * k, by = -6 * k + Math.sin(t * 2 + i) * 0.5 * k; ctx.strokeStyle = 'rgba(0,0,0,0.4)'; ctx.lineWidth = Math.max(0.6, 0.2 * k); ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(bx, by); ctx.stroke(); ctx.fillStyle = FUN[i]; ctx.beginPath(); ctx.ellipse(bx, by, 1.4 * k, 1.8 * k, 0, 0, 7); ctx.fill(); } }
    else if (d.kind === 'lights') { ctx.rotate(d.a); ctx.strokeStyle = '#555'; ctx.lineWidth = Math.max(0.6, 0.2 * k); ctx.beginPath(); ctx.moveTo(-12 * k, 0); ctx.quadraticCurveTo(0, 3 * k, 12 * k, 0); ctx.stroke(); for (let i = 0; i <= 8; i++) { const x = (-12 + i * 3) * k, y = (1 - ((i - 4) / 4) ** 2) * 1.5 * k, on = (Math.floor(t * 3) + i) % 3; ctx.fillStyle = on ? FUN[i % 6] : '#fff8e1'; ctx.beginPath(); ctx.arc(x, y, 0.8 * k, 0, 7); ctx.fill(); } }
    else if (d.kind === 'bench') { ctx.rotate(d.a); ctx.fillStyle = '#795548'; ctx.fillRect(-3.5 * k, -1 * k, 7 * k, 2 * k); }
    else if (d.kind === 'lounger') { ctx.rotate(d.a); sh(4, 2); ctx.fillStyle = '#fafafa'; ctx.fillRect(-4 * k, -1.4 * k, 8 * k, 2.8 * k); ctx.fillStyle = ['#29b6f6', '#ef5350', '#66bb6a'][Math.floor(d.a * 3) % 3]; ctx.fillRect(-1.5 * k, -1.2 * k, 5.2 * k, 2.4 * k); }
    else if (d.kind === 'parasol') { sh(5, 4); for (let i = 0; i < 8; i++) { ctx.fillStyle = i % 2 ? '#fff' : ['#ef5350', '#29b6f6', '#fdd835'][Math.floor(d.a * 3) % 3]; ctx.beginPath(); ctx.moveTo(0, 0); ctx.arc(0, 0, 5 * k, i * Math.PI / 4 + d.a, (i + 1) * Math.PI / 4 + d.a); ctx.fill(); } }
    else if (d.kind === 'ring') { ctx.strokeStyle = ['#ef5350', '#fdd835', '#ab47bc'][Math.floor(d.a * 3) % 3]; ctx.lineWidth = 1.6 * k; ctx.beginPath(); ctx.arc(0, 0, 2.4 * k, 0, 7); ctx.stroke(); }
    else if (d.kind === 'lifeguard') { sh(4, 3); ctx.fillStyle = '#d32f2f'; ctx.fillRect(-3 * k, -3 * k, 6 * k, 6 * k); ctx.fillStyle = '#fff'; ctx.fillRect(-0.5 * k, -2.2 * k, 1 * k, 4.4 * k); ctx.fillRect(-2.2 * k, -0.5 * k, 4.4 * k, 1 * k); }
    else if (d.kind === 'splashpad') { ctx.fillStyle = '#b3e5fc'; ctx.beginPath(); ctx.arc(0, 0, 8 * k, 0, 7); ctx.fill(); for (let i = 0; i < 5; i++) { const a = i * 1.26, f = (t * 1.2 + i / 5) % 1; ctx.fillStyle = `rgba(255,255,255,${0.9 * (1 - f)})`; ctx.beginPath(); ctx.arc(Math.cos(a) * 4 * k, Math.sin(a) * 4 * k - f * 4 * k, (0.8 + f * 1.4) * k, 0, 7); ctx.fill(); } }
    else if (d.kind === 'surf') { const t2 = wildT; sh(15, 9); ctx.fillStyle = '#eceff1'; ctx.fillRect(-15 * k, -8 * k, 30 * k, 16 * k); ctx.fillStyle = '#0288d1'; ctx.fillRect(-13 * k, -6 * k, 26 * k, 12 * k);
      ctx.fillStyle = 'rgba(255,255,255,0.85)'; for (let i = 0; i < 4; i++) { const x = ((t2 * 18 + i * 7) % 26) - 13; ctx.beginPath(); ctx.moveTo(x * k, -6 * k); ctx.quadraticCurveTo((x + 3) * k, 0, x * k, 6 * k); ctx.lineTo((x - 1) * k, 6 * k); ctx.quadraticCurveTo((x + 2) * k, 0, (x - 1) * k, -6 * k); ctx.fill(); }
      const bx = Math.sin(t2 * 1.3) * 7 * k, by = Math.cos(t2 * 0.9) * 2.5 * k; ctx.save(); ctx.translate(bx, by); ctx.rotate(Math.sin(t2 * 1.3) * 0.4); ctx.fillStyle = '#ff7043'; ctx.beginPath(); ctx.ellipse(0, 0, 3.6 * k, 1.1 * k, 0, 0, 7); ctx.fill(); ctx.fillStyle = '#ffcc80'; ctx.beginPath(); ctx.arc(0, 0, 0.9 * k, 0, 7); ctx.fill(); ctx.restore();
      ctx.fillStyle = '#ffd23f'; ctx.font = `900 ${Math.max(6, 2.2 * k)}px Inter,sans-serif`; ctx.textAlign = 'center'; ctx.fillText('SURF SIM', 0, -9 * k); }
    else if (d.kind === 'chalet') { sh(10, 7); ctx.fillStyle = '#6d4c41'; ctx.fillRect(-9 * k, -6 * k, 18 * k, 12 * k); ctx.fillStyle = '#fafafa'; ctx.beginPath(); ctx.moveTo(-11 * k, -1 * k); ctx.lineTo(0, -9 * k); ctx.lineTo(11 * k, -1 * k); ctx.lineTo(11 * k, 1 * k); ctx.lineTo(-11 * k, 1 * k); ctx.fill(); ctx.fillStyle = 'rgba(255,200,80,0.9)'; ctx.fillRect(-6 * k, 2 * k, 3 * k, 2.4 * k); ctx.fillRect(3 * k, 2 * k, 3 * k, 2.4 * k);
      const f = (wildT * 0.5) % 1; ctx.fillStyle = `rgba(220,220,220,${0.7 * (1 - f)})`; ctx.beginPath(); ctx.arc(6 * k + f * 4 * k, -9 * k - f * 10 * k, (1.2 + f * 3) * k, 0, 7); ctx.fill(); }
    else if (d.kind === 'lift') { ctx.rotate(d.a); ctx.strokeStyle = '#37474f'; ctx.lineWidth = Math.max(0.8, 0.3 * k); ctx.beginPath(); ctx.moveTo(-14 * k, 0); ctx.lineTo(14 * k, 0); ctx.stroke(); for (const x of [-14, 14]) { ctx.fillStyle = '#546e7a'; ctx.fillRect((x - 1) * k, -1 * k, 2 * k, 2 * k); } for (let i = 0; i < 4; i++) { const x = ((wildT * 3 + i * 7) % 28) - 14; ctx.fillStyle = FUN[i]; ctx.fillRect((x - 1) * k, 0.5 * k, 2 * k, 1.6 * k); } }
    else if (d.kind === 'boulder') { for (const [x, y, r] of [[0, 0, 3.6], [2.6, 1.8, 2.4]]) { ctx.fillStyle = '#78909c'; ctx.beginPath(); ctx.arc(x * k, y * k, r * k, 0, 7); ctx.fill(); ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.ellipse(x * k - r * 0.2 * k, y * k - r * 0.5 * k, r * 0.7 * k, r * 0.4 * k, 0, 0, 7); ctx.fill(); } }
    else if (d.kind === 'flagx') { ctx.fillStyle = '#5d4037'; ctx.fillRect(-0.3 * k, -8 * k, 0.6 * k, 8 * k); const wv = Math.sin(wildT * 5 + d.a) * 0.6 * k; ctx.fillStyle = ['#e53935', '#1e88e5', '#fdd835'][Math.floor(d.a * 3) % 3]; ctx.beginPath(); ctx.moveTo(0.3 * k, -8 * k); ctx.lineTo(4.5 * k, -7 * k + wv); ctx.lineTo(0.3 * k, -5.6 * k); ctx.fill(); }
    else if (d.kind === 'snowman') { ctx.fillStyle = '#fff'; ctx.strokeStyle = '#b0bec5'; ctx.lineWidth = Math.max(0.6, 0.2 * k); ctx.beginPath(); ctx.arc(0, 1.5 * k, 2.4 * k, 0, 7); ctx.fill(); ctx.stroke(); ctx.beginPath(); ctx.arc(0, -1.6 * k, 1.6 * k, 0, 7); ctx.fill(); ctx.stroke(); ctx.fillStyle = '#ff7043'; ctx.fillRect(0, -1.8 * k, 1.4 * k, 0.4 * k); ctx.fillStyle = '#c62828'; ctx.fillRect(-1.6 * k, -0.5 * k, 3.2 * k, 0.6 * k); }
    else if (d.kind === 'sledge') { ctx.rotate(d.a); ctx.fillStyle = '#c62828'; ctx.fillRect(-3 * k, -1.4 * k, 6 * k, 2.8 * k); ctx.strokeStyle = '#3e2723'; ctx.lineWidth = Math.max(0.6, 0.3 * k); ctx.beginPath(); ctx.moveTo(-3.5 * k, -1.8 * k); ctx.lineTo(3.5 * k, -1.8 * k); ctx.moveTo(-3.5 * k, 1.8 * k); ctx.lineTo(3.5 * k, 1.8 * k); ctx.stroke(); }
    else if (d.kind === 'cairn') { for (const [y, r] of [[1.6, 2], [0, 1.6], [-1.3, 1.2], [-2.3, 0.8]]) { ctx.fillStyle = '#90a4ae'; ctx.beginPath(); ctx.ellipse(0, y * k, r * k, r * 0.6 * k, 0, 0, 7); ctx.fill(); } }
    else if (d.kind === 'skis') { ctx.rotate(d.a); for (const y of [-0.8, 0.8]) { ctx.fillStyle = y < 0 ? '#e53935' : '#1e88e5'; ctx.fillRect(-4 * k, y * k - 0.3 * k, 8 * k, 0.6 * k); } }
    else if (d.kind === 'cabinet') { ctx.rotate(Math.round(d.a / (Math.PI / 2)) * Math.PI / 2); sh(4, 3); ctx.fillStyle = '#212121'; ctx.fillRect(-3.4 * k, -3 * k, 6.8 * k, 6 * k); ctx.fillStyle = Math.floor(d.a * 7) % 2 ? '#00b8d4' : '#ff6d00'; ctx.shadowColor = ctx.fillStyle; ctx.shadowBlur = 6; ctx.fillRect(-2.6 * k, -2.4 * k, 5.2 * k, 3.2 * k); ctx.shadowBlur = 0; ctx.fillStyle = 'rgba(0,0,0,0.5)'; for (let i = 0; i < 3; i++) ctx.fillRect((-2 + i * 1.6) * k, (-1.8 + ((wildT * 3 + i) % 2)) * k, 0.8 * k, 0.8 * k); ctx.fillStyle = '#ff1744'; ctx.beginPath(); ctx.arc(-1.4 * k, 2 * k, 0.6 * k, 0, 7); ctx.fill(); ctx.fillStyle = '#00e5ff'; ctx.beginPath(); ctx.arc(1.4 * k, 2 * k, 0.6 * k, 0, 7); ctx.fill(); }
    else if (d.kind === 'racer') { // a driving simulator: seat, wheel and a screen with the road racing past
      ctx.rotate(Math.round(d.a / (Math.PI / 2)) * Math.PI / 2); sh(6, 4); ctx.fillStyle = '#212121'; ctx.fillRect(-5 * k, -4 * k, 10 * k, 8 * k);
      ctx.fillStyle = '#0a0f1a'; ctx.fillRect(-4.4 * k, -3.6 * k, 8.8 * k, 3.6 * k); ctx.save(); ctx.beginPath(); ctx.rect(-4.4 * k, -3.6 * k, 8.8 * k, 3.6 * k); ctx.clip();
      ctx.fillStyle = '#ff9100'; ctx.beginPath(); ctx.moveTo(-0.4 * k, -3.6 * k); ctx.lineTo(0.4 * k, -3.6 * k); ctx.lineTo(3 * k, 0); ctx.lineTo(-3 * k, 0); ctx.fill(); ctx.fillStyle = '#00e5ff'; for (let i = 0; i < 3; i++) { const f = ((wildT * 1.5 + i / 3) % 1); ctx.fillRect(-0.2 * k - f * 0.4 * k, -3.6 * k + f * 3.6 * k, 0.4 * k + f * 0.8 * k, 0.5 * k * (0.4 + f)); } ctx.restore();
      ctx.strokeStyle = '#eceff1'; ctx.lineWidth = Math.max(0.8, 0.4 * k); ctx.beginPath(); ctx.arc(0, 1.6 * k, 1.4 * k, 0, 7); ctx.stroke(); ctx.fillStyle = '#d50000'; ctx.fillRect(-2.4 * k, 3 * k, 4.8 * k, 2 * k); }
    else if (d.kind === 'neon') { const on = Math.sin(wildT * 4 + d.a * 9) > -0.8; ctx.fillStyle = on ? ['#ff9100', '#00e5ff', '#00e5ff'][Math.floor(d.a * 3) % 3] : '#333'; ctx.font = `900 ${Math.max(7, 3.2 * k)}px Inter,sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.shadowColor = ctx.fillStyle; ctx.shadowBlur = on ? 8 : 0; ctx.fillText(['GAME ON', 'HI-SCORE', 'PLAYER 1', 'INSERT COIN', 'BONUS', 'LEVEL UP'][Math.floor(d.a * 6) % 6], 0, 0); ctx.shadowBlur = 0; }
    else if (d.kind === 'score') { sh(12, 6); ctx.fillStyle = '#111'; ctx.fillRect(-12 * k, -5 * k, 24 * k, 10 * k); ctx.strokeStyle = '#00e5ff'; ctx.lineWidth = Math.max(1, 0.4 * k); ctx.strokeRect(-12 * k, -5 * k, 24 * k, 10 * k); ctx.fillStyle = '#76ff03'; ctx.font = `900 ${Math.max(7, 3 * k)}px monospace`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(String(100000 + Math.floor(wildT * 37) * 10).slice(-6), 0, 0.3 * k); }
    else if (d.kind === 'tokens') { for (let i = 0; i < 4; i++) { ctx.fillStyle = '#ffd600'; ctx.strokeStyle = '#ff8f00'; ctx.lineWidth = Math.max(0.5, 0.2 * k); ctx.beginPath(); ctx.arc((i - 1.5) * 1.6 * k, (i % 2) * 1.2 * k, 1 * k, 0, 7); ctx.fill(); ctx.stroke(); } }
    else if (d.kind === 'joystick') { ctx.fillStyle = '#212121'; ctx.fillRect(-2.6 * k, -1.6 * k, 5.2 * k, 3.2 * k); const jx = Math.sin(wildT * 3 + d.a) * 0.8 * k; ctx.strokeStyle = '#424242'; ctx.lineWidth = Math.max(0.8, 0.4 * k); ctx.beginPath(); ctx.moveTo(-1 * k, 0); ctx.lineTo(-1 * k + jx, -2.4 * k); ctx.stroke(); ctx.fillStyle = '#ff1744'; ctx.beginPath(); ctx.arc(-1 * k + jx, -2.4 * k, 0.9 * k, 0, 7); ctx.fill(); ctx.fillStyle = '#00e5ff'; ctx.beginPath(); ctx.arc(1.4 * k, 0, 0.6 * k, 0, 7); ctx.fill(); }
    else if (d.kind === 'prize') { sh(4, 3); ctx.fillStyle = '#ec407a'; ctx.fillRect(-3 * k, -3 * k, 6 * k, 6 * k); ctx.fillStyle = '#ffd600'; ctx.fillRect(-0.5 * k, -3 * k, 1 * k, 6 * k); ctx.fillRect(-3 * k, -0.5 * k, 6 * k, 1 * k); }
    else if (d.kind === 'pool') { ctx.fillStyle = '#e8e2d2'; ctx.beginPath(); ctx.ellipse(0, 0, 14 * k, 9 * k, d.a, 0, 7); ctx.fill(); ctx.fillStyle = '#4fc3f7'; ctx.beginPath(); ctx.ellipse(0, 0, 11.5 * k, 7 * k, d.a, 0, 7); ctx.fill(); ctx.strokeStyle = 'rgba(255,255,255,0.6)'; ctx.lineWidth = Math.max(0.6, 0.3 * k); for (let i = -1; i <= 1; i++) { ctx.beginPath(); ctx.moveTo(-6 * k, i * 2.4 * k + Math.sin(t * 2 + i) * 0.5 * k); ctx.quadraticCurveTo(0, i * 2.4 * k - k, 6 * k, i * 2.4 * k); ctx.stroke(); } }
  }
  function drawHorse(p, ang, col, s, ph) {
    const q = W2S(p); ctx.save(); ctx.translate(q.x, q.y); ctx.rotate(ang); const k = s * 1.7;
    ctx.fillStyle = 'rgba(0,0,0,0.25)'; ctx.beginPath(); ctx.ellipse(1 * k, 1.5 * k, 5 * k, 2.2 * k, 0, 0, 7); ctx.fill();
    ctx.strokeStyle = col; ctx.lineWidth = Math.max(1, 0.9 * k); ctx.lineCap = 'round';
    const leg = Math.sin(ph) * 2 * k; // galloping legs
    for (const [x, sgn] of [[2.6, 1], [-2.6, -1]]) for (const y of [-1.6, 1.6]) { ctx.beginPath(); ctx.moveTo(x * k, y * k); ctx.lineTo(x * k + leg * sgn * (y > 0 ? 1 : -1), y * k * 1.9); ctx.stroke(); }
    ctx.fillStyle = col; ctx.beginPath(); ctx.ellipse(0, 0, 4.4 * k, 1.9 * k, 0, 0, 7); ctx.fill();
    ctx.beginPath(); ctx.ellipse(5 * k, -0.3 * k, 2 * k, 1.1 * k, -0.3, 0, 7); ctx.fill();
    ctx.strokeStyle = '#1e140c'; ctx.lineWidth = Math.max(1, 0.7 * k); ctx.beginPath(); ctx.moveTo(3.2 * k, -0.8 * k); ctx.lineTo(0.5 * k, -1.2 * k); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(-4.2 * k, 0); ctx.quadraticCurveTo(-6.5 * k, Math.sin(ph * 0.5) * 1.5 * k, -7.2 * k, 0.6 * k); ctx.stroke();
    ctx.restore();
  }
  function drawMermaid(p, ang, s, ph, i) {
    const q = W2S(p); ctx.save(); ctx.translate(q.x, q.y); ctx.rotate(ang); const k = s * 1.8;
    ctx.fillStyle = 'rgba(214,236,246,0.35)'; ctx.beginPath(); ctx.ellipse(-2 * k, 0, 7 * k, 2.6 * k, 0, 0, 7); ctx.fill();
    const tail = ['#2bb5a0', '#7b5cd6'][i % 2];
    ctx.fillStyle = tail; ctx.beginPath(); ctx.moveTo(0, -1.3 * k); ctx.quadraticCurveTo(-4 * k, -1.2 * k + Math.sin(ph * 4) * 0.6 * k, -6.5 * k, Math.sin(ph * 4) * k); ctx.quadraticCurveTo(-4 * k, 1.3 * k + Math.sin(ph * 4) * 0.6 * k, 0, 1.3 * k); ctx.fill();
    ctx.beginPath(); ctx.moveTo(-6.5 * k, Math.sin(ph * 4) * k); ctx.lineTo(-8.5 * k, -1.6 * k + Math.sin(ph * 4) * k); ctx.lineTo(-8.5 * k, 1.6 * k + Math.sin(ph * 4) * k); ctx.fill();
    ctx.fillStyle = '#f1c9a5'; ctx.beginPath(); ctx.ellipse(1.6 * k, 0, 1.8 * k, 1.2 * k, 0, 0, 7); ctx.fill();
    ctx.fillStyle = ['#c0392b', '#f2c230'][i % 2]; ctx.beginPath(); ctx.ellipse(2.6 * k, 0, 1.6 * k, 1.9 * k, 0, 0, 7); ctx.fill();
    ctx.fillStyle = '#f1c9a5'; ctx.beginPath(); ctx.arc(3.2 * k, 0, 1.1 * k, 0, 7); ctx.fill();
    ctx.restore();
  }
  function drawShip(sp, s, t) {
    const c = W2S(sp); ctx.save(); ctx.translate(c.x, c.y); ctx.rotate(sp.a + Math.sin(t * 0.8 + sp.side) * 0.02);
    const L = sp.w / 2 * s, Wd = sp.h / 2 * s;
    ctx.fillStyle = 'rgba(0,0,0,0.22)'; ctx.beginPath(); ctx.ellipse(2 * s, 3 * s, L * 1.1, Wd * 1.3, 0, 0, 7); ctx.fill();
    ctx.fillStyle = 'rgba(214,236,246,0.5)'; ctx.beginPath(); ctx.ellipse(0, 0, L * 1.15, Wd * 1.4, 0, 0, 7); ctx.fill();
    ctx.fillStyle = '#5a3418'; ctx.strokeStyle = '#2e1a0b'; ctx.lineWidth = Math.max(2, s * 0.6);
    ctx.beginPath(); ctx.moveTo(-L, -Wd * 0.8); ctx.quadraticCurveTo(L * 0.6, -Wd * 1.15, L * 1.1, 0); ctx.quadraticCurveTo(L * 0.6, Wd * 1.15, -L, Wd * 0.8); ctx.closePath(); ctx.fill(); ctx.stroke();
    ctx.fillStyle = '#a9773f'; ctx.fillRect(-L * 0.9, -Wd * 0.62, L * 1.55, Wd * 1.24);
    ctx.fillStyle = '#222'; for (let k = -2; k <= 2; k++) { const x = k * L * 0.3; ctx.fillRect(x - s, -Wd * 1.05, 2 * s, Wd * 0.35); ctx.fillRect(x - s, Wd * 0.7, 2 * s, Wd * 0.35); }
    ctx.fillStyle = 'rgba(245,240,225,0.95)'; for (const [x, w] of [[-L * 0.45, 0.42], [L * 0.2, 0.5]]) { ctx.beginPath(); ctx.ellipse(x, 0, Wd * 0.45, Wd * (1.2 + w), 0, 0, 7); ctx.fill(); }
    ctx.fillStyle = '#111'; ctx.fillRect(L * 0.2 - s * 0.6, -Wd * 2.2, s * 1.2, Wd * 0.9); ctx.beginPath(); ctx.moveTo(L * 0.2 + s * 0.6, -Wd * 2.2); ctx.lineTo(L * 0.2 + s * 5, -Wd * 2.0); ctx.lineTo(L * 0.2 + s * 0.6, -Wd * 1.75); ctx.fill();
    ctx.restore();
  }
  function drawDecor(th, d, s) {
    const q = W2S(d), k = s * (th === 'west' && d.kind !== 'mesa' && d.kind !== 'fence' ? 1.7 : th === 'pirate' ? 1.5 : th === 'arcade' ? 2.1 : th === 'park' || th === 'splash' || th === 'mountain' || th === 'northpole' || th === 'space' ? 1.6 : 1.3);
    ctx.save(); ctx.translate(q.x, q.y);
    if (th === 'west') {
      if (d.kind === 'tower') { ctx.fillStyle = 'rgba(0,0,0,0.22)'; ctx.beginPath(); ctx.ellipse(3 * k, 3 * k, 6 * k, 4 * k, 0, 0, 7); ctx.fill(); ctx.strokeStyle = '#5a3a1e'; ctx.lineWidth = Math.max(1, k * 0.7); for (const [x, y] of [[-4, -4], [4, -4], [-4, 4], [4, 4]]) { ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(x * k, y * k); ctx.stroke(); } ctx.fillStyle = '#7a5230'; ctx.beginPath(); ctx.arc(0, 0, 5 * k, 0, 7); ctx.fill(); ctx.fillStyle = '#9b6b3d'; ctx.beginPath(); ctx.arc(0, 0, 3.4 * k, 0, 7); ctx.fill(); }
      else if (d.kind === 'wagon') { ctx.rotate(d.a); ctx.fillStyle = 'rgba(0,0,0,0.22)'; ctx.fillRect(-6 * k, -2.5 * k, 13 * k, 7 * k); ctx.fillStyle = '#6b4220'; ctx.fillRect(-6 * k, -3 * k, 12 * k, 6 * k); ctx.fillStyle = '#efe6d2'; ctx.beginPath(); ctx.roundRect ? ctx.roundRect(-4.5 * k, -3.6 * k, 9 * k, 7.2 * k, 3 * k) : ctx.rect(-4.5 * k, -3.6 * k, 9 * k, 7.2 * k); ctx.fill(); ctx.strokeStyle = '#c9b48f'; ctx.lineWidth = Math.max(1, 0.4 * k); for (const x of [-2, 0, 2]) { ctx.beginPath(); ctx.moveTo(x * k, -3.6 * k); ctx.lineTo(x * k, 3.6 * k); ctx.stroke(); } }
      else if (d.kind === 'mesa') { for (const [r, col] of [[16, '#a0663a'], [12, '#b57744'], [8, '#c98a54']]) { ctx.fillStyle = col; ctx.beginPath(); ctx.ellipse(0, (16 - r) * 0.4 * k, r * k, r * 0.7 * k, 0.2, 0, 7); ctx.fill(); } }
      else if (d.kind === 'skull') { ctx.fillStyle = '#efe9dc'; ctx.beginPath(); ctx.ellipse(0, 0, 1.6 * k, 2 * k, 0, 0, 7); ctx.fill(); ctx.strokeStyle = '#efe9dc'; ctx.lineWidth = Math.max(1, 0.6 * k); ctx.beginPath(); ctx.moveTo(-1.2 * k, -1.2 * k); ctx.quadraticCurveTo(-4 * k, -2.5 * k, -3.8 * k, -4.4 * k); ctx.moveTo(1.2 * k, -1.2 * k); ctx.quadraticCurveTo(4 * k, -2.5 * k, 3.8 * k, -4.4 * k); ctx.stroke(); }
      else if (d.kind === 'fence') { ctx.rotate(d.a); ctx.strokeStyle = '#6b4a2b'; ctx.lineWidth = Math.max(1, 0.7 * k); ctx.beginPath(); ctx.moveTo(-14 * k, -0.6 * k); ctx.lineTo(14 * k, -0.6 * k); ctx.moveTo(-14 * k, 0.6 * k); ctx.lineTo(14 * k, 0.6 * k); ctx.stroke(); ctx.fillStyle = '#4a3220'; for (let x = -14; x <= 14; x += 7) ctx.fillRect(x * k - k * 0.7, -k * 0.9, k * 1.4, k * 1.8); }
      else if (d.kind === 'barrel') { for (const [x, y] of [[0, 0], [2.6, 1.6]]) { ctx.fillStyle = '#7a4a22'; ctx.beginPath(); ctx.arc(x * k, y * k, 1.8 * k, 0, 7); ctx.fill(); ctx.strokeStyle = '#2d2d2d'; ctx.lineWidth = Math.max(0.8, 0.3 * k); ctx.stroke(); } }
      else if (d.kind === 'cart') { ctx.rotate(d.a); ctx.fillStyle = '#5c5c5c'; ctx.fillRect(-3.5 * k, -2.5 * k, 7 * k, 5 * k); ctx.fillStyle = '#ffd23f'; ctx.beginPath(); ctx.arc(0, 0, 1.6 * k, 0, 7); ctx.fill(); }
    } else if (th === 'pirate') {
      if (d.kind === 'chest') { ctx.rotate(d.a); ctx.fillStyle = '#6b3b1d'; ctx.fillRect(-3 * k, -2 * k, 6 * k, 4 * k); ctx.fillStyle = '#ffd23f'; ctx.fillRect(-3 * k, -0.4 * k, 6 * k, 0.8 * k); ctx.fillRect(-0.6 * k, -2 * k, 1.2 * k, 4 * k); }
      else if (d.kind === 'barrel') { ctx.fillStyle = '#7a4a22'; ctx.beginPath(); ctx.arc(0, 0, 1.8 * k, 0, 7); ctx.fill(); }
      else if (d.kind === 'crate') { ctx.rotate(d.a); ctx.fillStyle = '#a9773f'; ctx.fillRect(-2 * k, -2 * k, 4 * k, 4 * k); ctx.strokeStyle = '#6b4220'; ctx.lineWidth = Math.max(0.8, 0.4 * k); ctx.strokeRect(-2 * k, -2 * k, 4 * k, 4 * k); }
      else if (d.kind === 'flagpole') { ctx.fillStyle = '#3e2410'; ctx.fillRect(-0.4 * k, -9 * k, 0.8 * k, 9 * k); ctx.fillStyle = '#111'; ctx.fillRect(0.4 * k, -9 * k, 5 * k, 3.4 * k); ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(2.9 * k, -7.3 * k, 0.9 * k, 0, 7); ctx.fill(); }
    } else if (th === 'park' || th === 'splash' || th === 'mountain' || th === 'arcade') {
      parkDecor(d, k, s);
    } else if (th === 'northpole') {
      npDecor(d, k, s);
    } else if (th === 'space') {
      spaceDecor(d, k, s);
    } else {
      if (d.kind === 'rock') { for (const [x, y, r] of [[0, 0, 4], [3, 2, 2.6]]) { ctx.fillStyle = '#2b2522'; ctx.beginPath(); ctx.arc(x * k, y * k, r * k, 0, 7); ctx.fill(); ctx.strokeStyle = 'rgba(255,106,0,0.55)'; ctx.lineWidth = Math.max(0.8, 0.3 * k); ctx.stroke(); } }
      else if (d.kind === 'vent') { ctx.fillStyle = '#1e1a18'; ctx.beginPath(); ctx.ellipse(0, 0, 3 * k, 1.8 * k, d.a, 0, 7); ctx.fill(); ctx.fillStyle = '#ff6a00'; ctx.beginPath(); ctx.ellipse(0, 0, 1.6 * k, 0.8 * k, d.a, 0, 7); ctx.fill(); const f = (wildT * 0.6 + d.a) % 1; ctx.fillStyle = `rgba(200,200,200,${0.5 * (1 - f)})`; ctx.beginPath(); ctx.arc(0, -f * 12 * k, (1.5 + f * 3) * k, 0, 7); ctx.fill(); }
    }
    ctx.restore();
  }
  // Volcano: lava everywhere off the course (bubbling), with the course on a bed of ash
  function drawLavaFields(h, s) {
    const g = ctx.createLinearGradient(0, 0, cv.width, cv.height); g.addColorStop(0, '#c43e00'); g.addColorStop(0.5, '#ff6a00'); g.addColorStop(1, '#b33600');
    ctx.fillStyle = g; ctx.fillRect(0, 0, cv.width, cv.height);
    const t = wildT;
    ctx.fillStyle = 'rgba(60,20,8,0.45)'; // drifting crust
    for (let i = 0; i < 40; i++) { const x = ((i * 97 + t * 4) % (EW + 2 * XMg)) - XMg, y = (i * 61) % EH, w = W2S({ x, y }); ctx.beginPath(); ctx.ellipse(w.x, w.y, (6 + (i % 5) * 2) * s, (3 + (i % 3)) * s, i, 0, 7); ctx.fill(); }
    for (let i = 0; i < 26; i++) { // bubbles that swell and pop
      const per = 1.6 + (i % 4) * 0.5, f = ((t + i * 0.37) % per) / per, x = ((i * 131) % (EW + 2 * XMg)) - XMg, y = (i * 83) % EH;
      if (!E.lavaField(h, { x, y })) continue;
      const w = W2S({ x, y }); ctx.fillStyle = `rgba(255,220,120,${0.8 * (1 - f)})`; ctx.beginPath(); ctx.arc(w.x, w.y, (0.8 + f * 2.6) * s, 0, 7); ctx.fill();
    }
    // the ash the course sits on: the same shape as where the lava stops
    ctx.save(); ctx.lineCap = 'round'; ctx.lineJoin = 'round'; ctx.strokeStyle = '#2a2523'; ctx.lineWidth = (h.hw + E.LAVA_MARGIN + 2) * 2 * s;
    ctx.beginPath(); h.fair.forEach((p, i) => { const w = W2S(p); i ? ctx.lineTo(w.x, w.y) : ctx.moveTo(w.x, w.y); }); ctx.stroke();
    ctx.strokeStyle = '#4a4641'; ctx.lineWidth = (h.hw + E.LAVA_MARGIN) * 2 * s; ctx.stroke();
    for (const [p, r] of [[h.green, h.GR + 38], [h.tee, 40]]) { const w = W2S(p); ctx.fillStyle = '#2a2523'; ctx.beginPath(); ctx.arc(w.x, w.y, (r + 2) * s, 0, 7); ctx.fill(); ctx.fillStyle = '#4a4641'; ctx.beginPath(); ctx.arc(w.x, w.y, r * s, 0, 7); ctx.fill(); }
    ctx.restore();
  }
  // Pirate Cove: a sunken wreck under the waves, and the waves themselves
  function drawSea(h, s) {
    const t = wildT, wr = h.wild.wreck;
    if (wr) { const c = W2S(wr); ctx.save(); ctx.translate(c.x, c.y); ctx.rotate(wr.a); ctx.globalAlpha = 0.35; ctx.fillStyle = '#1b3a4a';
      ctx.beginPath(); ctx.moveTo(-26 * s, -6 * s); ctx.lineTo(18 * s, -7 * s); ctx.lineTo(26 * s, 0); ctx.lineTo(18 * s, 7 * s); ctx.lineTo(-26 * s, 6 * s); ctx.closePath(); ctx.fill();
      ctx.strokeStyle = '#1b3a4a'; ctx.lineWidth = 2 * s; for (let x = -20; x < 18; x += 6) { ctx.beginPath(); ctx.moveTo(x * s, -6 * s); ctx.lineTo(x * s, 6 * s); ctx.stroke(); }
      ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(10 * s, -18 * s); ctx.stroke(); ctx.restore(); }
    ctx.save(); ctx.strokeStyle = 'rgba(214,236,246,0.45)'; ctx.lineWidth = Math.max(1, 0.5 * s);
    for (let i = 0; i < 34; i++) { const x = ((i * 89 + t * 6) % (EW + 2 * XMg)) - XMg, y = (i * 47 + Math.sin(t + i) * 2) % EH, w = W2S({ x, y }); ctx.beginPath(); ctx.moveTo(w.x, w.y); ctx.quadraticCurveTo(w.x + 3 * s, w.y - 2 * s, w.x + 6 * s, w.y); ctx.quadraticCurveTo(w.x + 9 * s, w.y + 2 * s, w.x + 12 * s, w.y); ctx.stroke(); }
    ctx.restore();
  }

  function drawTerrain(h, s) {
    const dpr = cv.width / cv.clientWidth;
    // rough: textured turf with broad mowing bands
    const WT = h.wild && h.wild.theme, ground = WT === 'west' ? '#c9a46a' : WT === 'volcano' ? '#4a4641' : WT === 'pirate' ? '#3b8fc4' : WT === 'splash' ? '#7fc46c' : WT === 'park' ? '#69b552' : WT === 'mountain' ? '#eef3f7' : WT === 'arcade' ? '#05080f' : WT === 'northpole' ? '#f3f6fa' : WT === 'space' ? '#0a0f24' : FEST ? FEST_GROUND[festN(h)] : COL.rough;
    ctx.fillStyle = worldPattern(grassTex(ground, 11), Math.max(1, s * 0.45)); ctx.fillRect(0, 0, cv.width, cv.height);
    if (WT === 'volcano') drawLavaFields(h, s);
    if (WT === 'pirate') { drawSea(h, s); drawIslands(h, s); }
    if (WT === 'park') drawFairground(h, s);
    if (WT === 'splash') drawPoolDecks(h, s);
    if (WT === 'mountain') drawPeaks(h, s);
    if (WT === 'arcade') drawNeonFloor(h, s);
    if (WT === 'space') drawSpaceBg(h, s);
    if (WT === 'northpole') drawAurora(h, s);
    ctx.fillStyle = 'rgba(0,0,0,0.045)';
    for (let y = -40; y < E.H + 40; y += 24) { const a = W2S({ x: -50 - E.XM, y }), b = W2S({ x: 450 + E.XM, y: y + 12 }); ctx.fillRect(0, a.y, cv.width, b.y - a.y); }
    const tl = W2S({ x: 4 - E.XM, y: 4 }), br = W2S({ x: E.W + E.XM - 4, y: E.H - 4 });
    ctx.fillStyle = 'rgba(20,40,20,0.55)';
    ctx.fillRect(0, 0, cv.width, Math.max(0, tl.y)); ctx.fillRect(0, br.y, cv.width, cv.height - br.y);
    ctx.fillRect(0, 0, Math.max(0, tl.x), cv.height); ctx.fillRect(br.x, 0, cv.width - br.x, cv.height);
    ctx.setLineDash([6, 6]); ctx.strokeStyle = 'rgba(255,255,255,0.7)'; ctx.lineWidth = 2;
    ctx.strokeRect(tl.x, tl.y, br.x - tl.x, br.y - tl.y); ctx.setLineDash([]);
    ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    if (WT === 'pirate') { ctx.save(); ctx.beginPath(); for (const e of h.wild.islands) { const c = W2S(e); ctx.moveTo(c.x + e.rx * s, c.y); ctx.ellipse(c.x, c.y, (e.rx - 6) * s, (e.ry - 6) * s, e.rot || 0, 0, Math.PI * 2); } ctx.clip(); }
    // buggy path: a pale ribbon down one side of the hole
    const side = (h.num % 2 ? 1 : -1), path = [];
    for (let i = 0; i < h.pts.length; i++) {
      const a = h.pts[Math.max(0, i - 1)], b = h.pts[Math.min(h.pts.length - 1, i + 1)], d = E.dist(a, b) || 1;
      const off = (i === h.pts.length - 1 ? h.GR + 14 : h.hw + 16) * side;
      path.push(W2S({ x: h.pts[i].x - (b.y - a.y) / d * off, y: h.pts[i].y + (b.x - a.x) / d * off }));
    }
    if (WT !== 'pirate') { ctx.strokeStyle = 'rgba(0,0,0,0.12)'; ctx.lineWidth = 5.5 * s; pathOf(path); ctx.stroke();
    ctx.strokeStyle = WT === 'west' ? '#b08850' : '#cfc6a8'; ctx.lineWidth = 4 * s; pathOf(path); ctx.stroke(); }
    // first cut, then the fairway with diagonal mowing stripes
    const fp = h.fair.map(W2S);
    ctx.strokeStyle = 'rgba(0,0,0,0.12)'; ctx.lineWidth = (h.hw * 2 + 7) * s; pathOf(fp); ctx.stroke();
    ctx.strokeStyle = '#4f9343'; ctx.lineWidth = (h.hw * 2 + 6) * s; pathOf(fp); ctx.stroke();
    ctx.strokeStyle = COL.fair; ctx.lineWidth = h.hw * 2 * s; pathOf(fp); ctx.stroke();
    const ang = Math.atan2(h.green.y - h.tee.y, h.green.x - h.tee.x) + Math.PI / 2;
    if (!h._mow) {
      const m = document.createElement('canvas'); h._mow = m;
    }
    const m = h._mow; if (m.width !== cv.width || m.height !== cv.height) { m.width = cv.width; m.height = cv.height; }
    const mx = m.getContext('2d'); mx.clearRect(0, 0, m.width, m.height);
    mx.lineCap = 'round'; mx.lineJoin = 'round'; mx.strokeStyle = '#000'; mx.lineWidth = (h.hw * 2 - 1) * s;
    mx.beginPath(); fp.forEach((p, i) => i ? mx.lineTo(p.x, p.y) : mx.moveTo(p.x, p.y)); mx.stroke();
    mx.globalCompositeOperation = 'source-in'; mx.fillStyle = 'rgba(255,255,255,0.13)';
    mx.save(); const o = W2S(h.tee); mx.translate(o.x, o.y); mx.rotate(ang);
    const band = 9 * s; for (let k = -60; k < 60; k += 2) mx.fillRect(k * band, -3000, band, 6000);
    mx.restore(); mx.globalCompositeOperation = 'source-over';
    ctx.drawImage(m, 0, 0);
    if (WT === 'pirate') ctx.restore();
    // tee box: neat stripes and branded gold markers
    const t = W2S(h.tee);
    ctx.save(); ctx.translate(t.x, t.y); ctx.rotate(ang - Math.PI / 2);
    ctx.fillStyle = 'rgba(0,0,0,0.15)'; ctx.fillRect(-12 * s + 1.5, -8 * s + 1.5, 24 * s, 16 * s);
    ctx.fillStyle = COL.fair2; ctx.fillRect(-12 * s, -8 * s, 24 * s, 16 * s);
    ctx.fillStyle = 'rgba(255,255,255,0.08)'; for (let i = 0; i < 4; i++) if (i % 2) ctx.fillRect(-12 * s + i * 6 * s, -8 * s, 6 * s, 16 * s);
    ctx.fillStyle = '#e3b23c'; ctx.strokeStyle = '#16241c'; ctx.lineWidth = Math.max(1, s * 0.3);
    for (const dx of [-9, 9]) { ctx.beginPath(); ctx.arc(dx * s, -5 * s, 1.5 * s, 0, 7); ctx.fill(); ctx.stroke(); }
    ctx.restore();
    // water: deep-to-shallow gradient, a pale shore and a few glints
    for (const w of h.water) {
      if (w.lava) { drawLava(w, s); continue; }
      if (w.crevasse) { ell(w, 3); ctx.fillStyle = '#cfe3f1'; ctx.fill(); ell(w, 0.5); ctx.fillStyle = '#5b86a8'; ctx.fill(); ell(w, -2.5); ctx.fillStyle = '#0d2236'; ctx.fill(); continue; }
      ell(w, 2); ctx.fillStyle = 'rgba(214,236,246,0.9)'; ctx.fill();
      ell(w, 0.6); ctx.fillStyle = '#7cc0e3'; ctx.fill();
      const c = W2S(w), R = Math.max(w.rx, w.ry) * s;
      const g = ctx.createRadialGradient(c.x - R * 0.2, c.y - R * 0.2, R * 0.1, c.x, c.y, R);
      g.addColorStop(0, '#2f7fb8'); g.addColorStop(1, '#3f9bd0');
      ell(w, -1.2); ctx.fillStyle = g; ctx.fill();
      ctx.save(); ell(w, -2); ctx.clip(); ctx.strokeStyle = 'rgba(255,255,255,0.35)'; ctx.lineWidth = Math.max(1, s * 0.5);
      for (let i = -2; i <= 2; i++) { const yy = c.y + i * w.ry * 0.35 * s, xx = c.x + ((i * 37) % 3) * w.rx * 0.15 * s; ctx.beginPath(); ctx.moveTo(xx - 5 * s, yy); ctx.quadraticCurveTo(xx, yy - 1.4 * s, xx + 5 * s, yy); ctx.stroke(); }
      ctx.restore();
    }
    if (WT === 'splash') drawSplashWater(h, s);
    // where the buggy path crosses water, it becomes a little timber bridge
    if (h.water.length) {
      ctx.save(); ctx.beginPath();
      for (const w of h.water) { const c = W2S(w); ctx.moveTo(c.x, c.y); ctx.ellipse(c.x, c.y, (w.rx + 2.5) * s, (w.ry + 2.5) * s, w.rot || 0, 0, Math.PI * 2); }
      ctx.clip();
      ctx.strokeStyle = 'rgba(0,0,0,0.25)'; ctx.lineWidth = 6.5 * s; ctx.lineCap = 'butt'; pathOf(path); ctx.stroke();
      ctx.strokeStyle = '#8a6a44'; ctx.lineWidth = 5 * s; pathOf(path); ctx.stroke();
      ctx.strokeStyle = '#a7845a'; ctx.lineWidth = 3.6 * s; ctx.setLineDash([1.2 * s, 0.5 * s]); pathOf(path); ctx.stroke(); ctx.setLineDash([]);
      ctx.restore(); ctx.lineCap = 'round';
    }
    // green: fringe ring, soft shadow, then the putting surface
    const g = W2S(h.green);
    ctx.fillStyle = 'rgba(0,0,0,0.14)'; ctx.beginPath(); ctx.arc(g.x + 1.2 * s, g.y + 1.6 * s, (h.GR + 3.4) * s, 0, 7); ctx.fill();
    ctx.fillStyle = COL.fringe; ctx.beginPath(); ctx.arc(g.x, g.y, (h.GR + 3) * s, 0, 7); ctx.fill();
    const gg = ctx.createRadialGradient(g.x - h.GR * 0.35 * s, g.y - h.GR * 0.35 * s, 2, g.x, g.y, h.GR * s);
    gg.addColorStop(0, '#93d97c'); gg.addColorStop(1, COL.green);
    ctx.fillStyle = gg; ctx.beginPath(); ctx.arc(g.x, g.y, h.GR * s, 0, 7); ctx.fill();
    if (!h.ridge || S.revealed) drawGreenRead(h);
    // bunkers: raised lip, inner shadow, rake lines
    for (const b of h.bunkers) {
      ell(b, 1.6); ctx.fillStyle = '#4f9343'; ctx.fill();
      ell(b, 0.6); ctx.fillStyle = COL.sandEdge; ctx.fill();
      const c = W2S(b), R = Math.max(b.rx, b.ry) * s, sg = ctx.createRadialGradient(c.x + R * 0.15, c.y + R * 0.2, R * 0.2, c.x, c.y, R);
      sg.addColorStop(0, '#f3e4b8'); sg.addColorStop(1, '#dcc58c');
      ell(b); ctx.fillStyle = sg; ctx.fill();
      ctx.save(); ell(b, -0.8); ctx.clip(); ctx.translate(c.x, c.y); ctx.rotate((b.rot || 0) + 0.4);
      ctx.strokeStyle = 'rgba(160,130,70,0.18)'; ctx.lineWidth = Math.max(0.8, s * 0.25);
      for (let k = -R; k < R; k += 1.6 * s) { ctx.beginPath(); ctx.moveTo(-R, k); ctx.lineTo(R, k); ctx.stroke(); }
      ctx.restore();
    }
    // cup and flag, with a flag shadow on the turf
    const c = W2S(h.cup), fpx = cv.width / (cv.clientWidth || cv.width), fh = Math.max(22, Math.min(9 * s, 70 * fpx)), fw = Math.max(1.5, Math.min(s * 0.5, 3 * fpx)); // capped in close-ups
    ctx.strokeStyle = 'rgba(0,0,0,0.22)'; ctx.lineWidth = fw; ctx.beginPath(); ctx.moveTo(c.x, c.y); ctx.lineTo(c.x + fh * 0.5, c.y - fh * 0.12); ctx.stroke();
    ctx.fillStyle = '#163016'; ctx.beginPath(); ctx.arc(c.x, c.y, Math.max(3, E.capR(h) * 1.1 * s), 0, 7); ctx.fill();
    ctx.strokeStyle = '#f4f4f4'; ctx.lineWidth = fw;
    ctx.beginPath(); ctx.moveTo(c.x, c.y); ctx.lineTo(c.x, c.y - fh); ctx.stroke();
    if (FEST && !h.wild && festN(h) >= 6) { ctx.strokeStyle = '#d32f2f'; for (let k = 0; k < 7; k++) { const y0 = c.y - fh * (k + 0.2) / 7; ctx.beginPath(); ctx.moveTo(c.x - fw * 0.6, y0); ctx.lineTo(c.x + fw * 0.6, y0 - fh * 0.06); ctx.stroke(); } } // a candy-cane flagstick
    ctx.fillStyle = '#e8483b'; ctx.beginPath(); ctx.moveTo(c.x, c.y - fh); ctx.lineTo(c.x + fh * 0.55, c.y - fh * 0.82); ctx.lineTo(c.x, c.y - fh * 0.64); ctx.fill();
    if (h.ridge && !S.revealed) drawRidge(h);
    // trees: a cluster of lobes per tree, lit from the top left
    if (FEST && !WT) drawFestive(h, s);
    for (const tr of h.trees) { const p = W2S(tr); ctx.fillStyle = 'rgba(0,0,0,0.22)'; ctx.beginPath(); ctx.ellipse(p.x + 3.5 * s, p.y + 3 * s, tr.r * 1.05 * s, tr.r * 0.95 * s, 0.4, 0, 7); ctx.fill(); }
    for (const tr of h.trees) {
      if (WT && WT !== 'park') { themeTree(WT, tr, s); continue; }
      if (!WT && FEST) { themeTree('northpole', { x: tr.x, y: tr.y, r: tr.r * 1.3 }, s); continue; }
      const p = W2S(tr), R = tr.r * s, k = ((tr.x * 13 + tr.y * 7) | 0) % 5;
      const lobes = [[0, 0, 1], [-0.45, -0.3, 0.62], [0.45, -0.2, 0.6], [0.1, 0.45, 0.6], [-0.35, 0.35, 0.5]].slice(0, 3 + (k % 3));
      for (const [dx, dy, rr] of lobes) { ctx.fillStyle = COL.tree; ctx.beginPath(); ctx.arc(p.x + dx * R, p.y + dy * R, R * rr, 0, 7); ctx.fill(); }
      for (const [dx, dy, rr] of lobes) { ctx.fillStyle = COL.treeHi; ctx.beginPath(); ctx.arc(p.x + dx * R - R * rr * 0.25, p.y + dy * R - R * rr * 0.28, R * rr * 0.55, 0, 7); ctx.fill(); }
      ctx.fillStyle = 'rgba(255,255,255,0.08)'; ctx.beginPath(); ctx.arc(p.x - R * 0.35, p.y - R * 0.4, R * 0.25, 0, 7); ctx.fill();
    }
    drawTeeSign(h, dpr);
  }
  // a sponsored tee sign on every hole, the way real courses do it
  function drawTeeSign(h, dpr) {
    if (S.bonus) return;
    const t = W2S(h.tee), w = 104 * dpr, hh = 40 * dpr;
    const gap = Math.max(16 * cam.s, 66 * dpr);
    let x = t.x + gap; if (x + w > cv.width - 6 * dpr) x = t.x - gap - w;
    let y = t.y - hh / 2 + 8 * dpr; y = Math.min(Math.max(y, 6 * dpr), cv.height - hh - 36 * dpr);
    ctx.save();
    ctx.fillStyle = 'rgba(0,0,0,0.25)'; rr(x + 2 * dpr, y + 3 * dpr, w, hh, 6 * dpr); ctx.fill();
    ctx.fillStyle = '#143f27'; rr(x, y, w, hh, 6 * dpr); ctx.fill();
    ctx.strokeStyle = '#e3b23c'; ctx.lineWidth = 1.5 * dpr; rr(x + 2 * dpr, y + 2 * dpr, w - 4 * dpr, hh - 4 * dpr, 5 * dpr); ctx.stroke();
    ctx.textBaseline = 'middle'; ctx.fillStyle = '#e3b23c'; ctx.font = `800 ${18 * dpr}px system-ui, sans-serif`; ctx.fillText(String(h.num), x + 9 * dpr, y + 15 * dpr);
    ctx.fillStyle = '#f4efe1'; ctx.font = `700 ${8.5 * dpr}px system-ui, sans-serif`;
    ctx.fillText(`PAR ${h.par} · ${h.length} YDS`, x + 30 * dpr, y + 11 * dpr);
    ctx.font = `600 ${8 * dpr}px system-ui, sans-serif`; ctx.globalAlpha = 0.8;
    let nm = h.name || ''; while (ctx.measureText(nm).width > w - 36 * dpr && nm.length > 3) nm = nm.slice(0, -2); if (nm !== (h.name || '')) nm = nm.trim() + '…';
    ctx.fillText(nm, x + 30 * dpr, y + 21 * dpr); ctx.globalAlpha = 1;
    ctx.fillStyle = '#0d2a19'; ctx.fillRect(x + 3 * dpr, y + hh - 13 * dpr, w - 6 * dpr, 10 * dpr);
    brandWord(x + w / 2, y + hh - 8 * dpr, 7.5 * dpr, 'center');
    ctx.restore();
  }
  function rr(x, y, w, h, r) { ctx.beginPath(); if (ctx.roundRect) ctx.roundRect(x, y, w, h, r); else ctx.rect(x, y, w, h); }
  function brandWord(x, y, size, align) {
    ctx.font = `800 ${size}px system-ui, sans-serif`; ctx.textBaseline = 'middle';
    const parts = [['Golf', '#ffffff'], ['Price', '#3fae29'], [' AI', '#ffffff']];
    const tw = parts.reduce((a, [t]) => a + ctx.measureText(t).width, 0);
    let cx = align === 'center' ? x - tw / 2 : x;
    for (const [t, c] of parts) { ctx.fillStyle = c; ctx.textAlign = 'left'; ctx.fillText(t, cx, y); cx += ctx.measureText(t).width; }
    return tw;
  }
  // broadcast-style corner bug, so every screenshot carries the brand
  function brandBug(h) {
    const dpr = cv.width / cv.clientWidth, x = 8 * dpr, y = cv.height - 30 * dpr;
    ctx.save(); ctx.font = `800 ${11 * dpr}px system-ui, sans-serif`;
    const t2 = `  Wild Nine #${(S.cfg && S.cfg.day) || dayNo}`, w1 = ['Golf', 'Price', ' AI'].reduce((a, t) => a + ctx.measureText(t).width, 0);
    ctx.font = `600 ${10 * dpr}px system-ui, sans-serif`; const w2 = ctx.measureText(t2).width;
    const w = w1 + w2 + 18 * dpr, hh = 22 * dpr;
    ctx.fillStyle = 'rgba(10,30,18,0.78)'; rr(x, y, w, hh, hh / 2); ctx.fill();
    ctx.fillStyle = '#3fae29'; ctx.beginPath(); ctx.arc(x + 10 * dpr, y + hh / 2, 3 * dpr, 0, 7); ctx.fill();
    brandWord(x + 16 * dpr, y + hh / 2 + 0.5 * dpr, 11 * dpr);
    ctx.font = `600 ${10 * dpr}px system-ui, sans-serif`; ctx.fillStyle = 'rgba(255,255,255,0.75)'; ctx.fillText(t2, x + 16 * dpr + w1, y + hh / 2 + 0.5 * dpr);
    ctx.restore();
  }
  function vignette() {
    const R = Math.hypot(cv.width, cv.height) / 2, g = ctx.createRadialGradient(cv.width / 2, cv.height / 2, R * 0.6, cv.width / 2, cv.height / 2, R);
    g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, 'rgba(0,20,8,0.28)'); ctx.fillStyle = g; ctx.fillRect(0, 0, cv.width, cv.height);
  }

  // ---------- course advertising: our own boards, never anyone else's ----------
  function boardSpots(h) {
    if (h._boards) return h._boards;
    let bx0 = Infinity, bx1 = -Infinity;
    for (const q of h.pts) { bx0 = Math.min(bx0, q.x); bx1 = Math.max(bx1, q.x); }
    bx0 = Math.min(bx0, h.green.x - 45) - 30; bx1 = Math.max(bx1, h.green.x + 45) + 30;
    // the full-hole view is also widened to the screen's shape, so allow a little extra room
    const view = (p, half) => p.x - half >= Math.max(6, bx0 - 20) && p.x + half <= Math.min(E.W - 6, bx1 + 20);
    const out = [], ok = p => p.x > 50 && p.x < E.W - 50 && p.y > 20 && p.y < E.H - 14 &&
      ['rough', 'tee'].includes(E.terrainAt(h, p)) && E.terrainAt(h, { x: p.x - 42, y: p.y }) === 'rough' && E.terrainAt(h, { x: p.x + 42, y: p.y }) === 'rough' &&
      !h.trees.some(t => Math.abs(t.x - p.x) < 44 + t.r && Math.abs(t.y - p.y) < 10 + t.r);
    const prev = h.pts[h.pts.length - 2] || h.tee, g = h.green, d = E.dist(prev, g) || 1;
    for (const k of [h.GR + 34, h.GR + 48, h.GR + 62]) {
      const p = { x: g.x + (g.x - prev.x) / d * k, y: g.y + (g.y - prev.y) / d * k };
      if (ok(p)) { out.push({ ...p, text: h.num % 2 ? 'Full Swing. Not full price.' : 'Stop overpaying for golf gear.' }); break; }
    }
    const P = window.WN_PROMO;
    if (P) {
      const cands = [];
      for (let si = 0; si < h.pts.length - 1; si++) for (const t of [0.5, 0.7, 0.35, 0.85]) {
        const a = h.pts[si], b = h.pts[si + 1];
        for (const off of [h.hw + 52, -(h.hw + 52), h.hw + 74, -(h.hw + 74)]) cands.push({ x: a.x + (b.x - a.x) * t + off, y: a.y + (b.y - a.y) * t });
      }
      for (const p of cands) {
        if (view(p, 56) && ok(p) && ['rough'].includes(E.terrainAt(h, { x: p.x - 55, y: p.y })) && ['rough'].includes(E.terrainAt(h, { x: p.x + 55, y: p.y })) && !h.trees.some(t => Math.abs(t.x - p.x) < 58 + t.r && Math.abs(t.y - p.y) < 14 + t.r) && !out.some(o => E.dist(o, p) < 40) && !h.bunkers.some(b => E.dist(b, p) < 30) && !h.water.some(w => E.dist(w, p) < w.rx + 30)) {
          out.push({ ...p, kind: 'promo', label: h.num % 2 ? 'THE BAG DRAFT' : 'DEAL OF THE DAY',
            text: h.num % 2 ? P.major : `${shortName(P.deal.name)} \u00A3${Math.round(P.deal.now)}, down ${P.deal.pct}%` });
          break;
        }
      }
    }
    h._boards = out; return out;
  }
  const BR = { ink: '#16241c', green: '#3fae29', dark: '#2f8a1f', gold: '#f5a623' };
  function fitFont(text, maxW, size) { ctx.font = `800 ${size}px system-ui, sans-serif`; const tw = ctx.measureText(text).width; if (tw > maxW) { size *= maxW / tw; ctx.font = `800 ${size}px system-ui, sans-serif`; } return size; }
  function pinMark(x, y, r) { // the GolfPrice AI map pin with a ball, simplified
    ctx.fillStyle = BR.ink; ctx.beginPath(); ctx.arc(x, y - r * 0.2, r, Math.PI * 0.85, Math.PI * 2.15); ctx.lineTo(x, y + r * 1.25); ctx.closePath(); ctx.fill();
    ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(x, y - r * 0.2, r * 0.66, 0, 7); ctx.fill();
    ctx.strokeStyle = BR.green; ctx.lineWidth = Math.max(1, r * 0.28); ctx.beginPath(); ctx.ellipse(x, y + r * 0.05, r * 1.35, r * 0.42, -0.35, Math.PI * 0.95, Math.PI * 1.95, true); ctx.stroke();
  }
  function drawLogoBoard(p, w, hh, s) {
    ctx.fillStyle = '#ffffff'; ctx.fillRect(p.x - w / 2, p.y - hh / 2, w, hh);
    ctx.fillStyle = BR.green; ctx.fillRect(p.x - w / 2, p.y + hh / 2 - 1.2 * s, w, 1.2 * s);
    pinMark(p.x - w / 2 + 8 * s, p.y - 0.5 * s, 4 * s);
    const parts = [['Golf', BR.ink], ['Price', BR.green], [' AI', BR.ink]], txt = parts.map(x => x[0]).join('');
    const fs = fitFont(txt, w - 20 * s, 9 * s);
    let x = p.x - w / 2 + 16 * s; ctx.textBaseline = 'middle';
    for (const [t, c] of parts) { ctx.fillStyle = c; ctx.fillText(t, x, p.y); x += ctx.measureText(t).width; }
    ctx.textBaseline = 'alphabetic';
  }
  function shortName(n) { return n.replace(/\b(Driver|Fairway Wood|Hybrid|Irons|Putter|Golf Balls|Launch Monitor|Laser Rangefinder)\b.*$/, '$1').replace(/^(Callaway|TaylorMade|Titleist|Ping|PING|Cobra|Mizuno|Srixon|Cleveland|Odyssey|Wilson|Bushnell|Garmin) /, '$1 ').slice(0, 34); }
  function drawPromoBoard(p, w, hh, s, b) {
    ctx.fillStyle = 'rgba(0,0,0,0.25)'; ctx.fillRect(p.x - w / 2 + 2 * s, p.y - hh / 2 + 2 * s, w, hh);
    ctx.fillStyle = '#ffffff'; ctx.fillRect(p.x - w / 2, p.y - hh / 2, w, hh);
    ctx.fillStyle = b.label === 'THE BAG DRAFT' ? BR.ink : BR.green; ctx.fillRect(p.x - w / 2, p.y - hh / 2, w, hh * 0.38);
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    fitFont(b.label, w - 8 * s, hh * 0.24); ctx.fillStyle = b.label === 'THE BAG DRAFT' ? BR.gold : '#ffffff'; ctx.fillText(b.label, p.x, p.y - hh * 0.31);
    fitFont(b.text, w - 8 * s, hh * 0.3); ctx.fillStyle = BR.ink; ctx.fillText(b.text, p.x, p.y + hh * 0.18);
    ctx.textAlign = 'start'; ctx.textBaseline = 'alphabetic';
  }
  function drawSloganBoard(p, w, hh, s, text) {
    ctx.fillStyle = BR.ink; ctx.fillRect(p.x - w / 2, p.y - hh / 2, w, hh);
    ctx.fillStyle = BR.green; ctx.fillRect(p.x - w / 2, p.y - hh / 2, 2.2 * s, hh); ctx.fillRect(p.x + w / 2 - 2.2 * s, p.y - hh / 2, 2.2 * s, hh);
    fitFont(text, w - 10 * s, 7.5 * s);
    ctx.fillStyle = '#ffffff'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(text, p.x, p.y + 0.2 * s);
    ctx.textAlign = 'start'; ctx.textBaseline = 'alphabetic';
  }
  // ---------- reading the greens ----------
  function greenRange(h) {
    if (h._hr) return h._hr;
    let lo = Infinity, hi = -Infinity;
    for (let x = -h.GR; x <= h.GR; x += 2) for (let y = -h.GR; y <= h.GR; y += 2) {
      if (x * x + y * y > h.GR * h.GR) continue;
      const v = E.heightAt(h, { x: h.green.x + x, y: h.green.y + y }); lo = Math.min(lo, v); hi = Math.max(hi, v);
    }
    return (h._hr = { lo, hi: hi > lo ? hi : lo + 1 });
  }
  function drawGreenRead(h) {
    const s = cam.s, g = W2S(h.green), R = h.GR * s, rg = greenRange(h);
    const near = s * (cv.clientWidth / cv.width) > 3.2; // zoomed in around the green
    ctx.save(); ctx.beginPath(); ctx.arc(g.x, g.y, R, 0, 7); ctx.clip();
    // light = high ground, dark = low ground: a smooth shaded map, cached per hole
    if (h._shade && h._shadeCb !== SET.cb) h._shade = null;
    if (!h._shade) {
      h._shadeCb = SET.cb; const AL = SET.cb ? 215 : 120;
      const N = 48, c2 = document.createElement('canvas'); c2.width = N; c2.height = N;
      const g2 = c2.getContext('2d'), img = g2.createImageData(N, N);
      for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
        const wx = h.green.x - h.GR + (i + 0.5) / N * 2 * h.GR, wy = h.green.y - h.GR + (j + 0.5) / N * 2 * h.GR;
        const v = (E.heightAt(h, { x: wx, y: wy }) - rg.lo) / (rg.hi - rg.lo), k = (j * N + i) * 4;
        if (v > 0.5) { img.data[k] = 255; img.data[k + 1] = 255; img.data[k + 2] = 220; img.data[k + 3] = (v - 0.5) * 2 * AL; }
        else { img.data[k] = 8; img.data[k + 1] = 45; img.data[k + 2] = 18; img.data[k + 3] = (0.5 - v) * 2 * AL; }
      }
      g2.putImageData(img, 0, 0); h._shade = c2;
    }
    ctx.imageSmoothingEnabled = true;
    ctx.drawImage(h._shade, g.x - R, g.y - R, 2 * R, 2 * R);
    // contour lines (marching squares), when zoomed in
    if (near) {
    const M = 26, cs = 2 * h.GR / M, lv = 8;
    const H = (i, j) => (E.heightAt(h, { x: h.green.x - h.GR + i * cs, y: h.green.y - h.GR + j * cs }) - rg.lo) / (rg.hi - rg.lo) * lv;
    if (!h._grid) { h._grid = []; for (let j = 0; j <= M; j++) { h._grid[j] = []; for (let i = 0; i <= M; i++) h._grid[j][i] = H(i, j); } }
    const G2 = h._grid, P = (i, j) => W2S({ x: h.green.x - h.GR + i * cs, y: h.green.y - h.GR + j * cs });
    ctx.strokeStyle = 'rgba(255,255,255,0.28)'; ctx.lineWidth = 1; ctx.beginPath();
    for (let L = 1; L < lv; L++) for (let j = 0; j < M; j++) for (let i = 0; i < M; i++) {
      const v = [G2[j][i], G2[j][i + 1], G2[j + 1][i + 1], G2[j + 1][i]], cr = [];
      const e = [[0, 1, [i, j], [i + 1, j]], [1, 2, [i + 1, j], [i + 1, j + 1]], [2, 3, [i + 1, j + 1], [i, j + 1]], [3, 0, [i, j + 1], [i, j]]];
      for (const [a, b, pa, pb] of e) if ((v[a] - L) * (v[b] - L) < 0) { const t = (L - v[a]) / (v[b] - v[a]); cr.push([pa[0] + (pb[0] - pa[0]) * t, pa[1] + (pb[1] - pa[1]) * t]); }
      if (cr.length >= 2) { const p1 = P(cr[0][0], cr[0][1]), p2 = P(cr[1][0], cr[1][1]); ctx.moveTo(p1.x, p1.y); ctx.lineTo(p2.x, p2.y); }
    }
    ctx.stroke();
    }
    // downhill arrows: longer means steeper
    const sp = near ? 5 : 9;
    const aw = Math.max(1, s * (near ? 0.35 : 0.5));
    for (const pass of SET.cb ? [0, 1] : [1])
    for (let x = -h.GR + sp / 2; x < h.GR; x += sp) for (let y = -h.GR + sp / 2; y < h.GR; y += sp) {
      if (x * x + y * y > (h.GR - 2) ** 2) continue;
      const w = { x: h.green.x + x, y: h.green.y + y }, a = E.slopeAt(h, w), m = Math.hypot(a.x, a.y);
      if (m < 2) continue;
      const L = (0.8 + m / 32 * (near ? 2.8 : 3.6)), ux = a.x / m, uy = a.y / m, p = W2S(w);
      ctx.strokeStyle = pass ? (SET.cb ? '#ffffff' : 'rgba(255,255,255,0.7)') : 'rgba(0,0,0,0.75)'; ctx.lineWidth = pass ? aw * (SET.cb ? 1.3 : 1) : aw * 1.3 + 2.5;
      ctx.beginPath(); ctx.moveTo(p.x - ux * L * s, p.y - uy * L * s); ctx.lineTo(p.x + ux * L * s, p.y + uy * L * s);
      ctx.lineTo(p.x + (ux * (L - 0.9) - uy * 0.8) * s, p.y + (uy * (L - 0.9) + ux * 0.8) * s); ctx.stroke();
    }
    // water-on-the-green dots that drift downhill: the joy of reading it
    if (near) {
      const fl = h._flow || (h._flow = Array.from({ length: 22 }, () => ({ x: 0, y: 0, life: 0 })));
      for (const d of fl) {
        if (d.life <= 0) { const r = Math.random() * h.GR * 0.95, t = Math.random() * 6.283; d.x = h.green.x + Math.cos(t) * r; d.y = h.green.y + Math.sin(t) * r; d.life = 60 + Math.random() * 60; }
        const a = E.slopeAt(h, d); d.x += a.x * 0.006; d.y += a.y * 0.006; d.life--;
        if (E.dist(d, h.green) > h.GR) d.life = 0;
        const p = W2S(d); ctx.fillStyle = `rgba(200,235,255,${Math.min(1, d.life / 40) * 0.8})`; ctx.beginPath(); ctx.arc(p.x, p.y, Math.max(1.2, s * 0.32), 0, 7); ctx.fill();
      }
    }
    ctx.restore();
  }

  function drawBoards(h) {
    const s = cam.s;
    for (const b of boardSpots(h)) {
      const p = W2S(b), w = 84 * s, hh = 15 * s;
      ctx.fillStyle = 'rgba(0,0,0,0.25)'; ctx.fillRect(p.x - w / 2 + 2 * s, p.y - hh / 2 + 2 * s, w, hh);
      if (b.kind === 'logo') drawLogoBoard(p, w, hh, s); else if (b.kind === 'promo') drawPromoBoard(p, w * 1.25, hh * 1.5, s, b); else drawSloganBoard(p, w, hh, s, b.text);
    }
  }

  // the trolley or buggy parks beside your ball and drives up after each shot
  function drawRide(h) {
    if (!S.cur || S.bonus || S.cur.player !== 0) return;
    const rd = look(null, 'ride');
    if (!rd.ride) return;
    const sd = side(), b = sd.ball, d = E.dist(b, h.cup) || 1;
    const ux = (h.cup.x - b.x) / d, uy = (h.cup.y - b.y) / d;
    const off = rd.ride === 'buggy' ? 9 : 4.5;
    const tgt = { x: b.x - uy * off - ux * 3, y: b.y + ux * off - uy * 3, a: Math.atan2(uy, ux) };
    if (E.terrainAt(h, b) === 'green' || E.dist(b, h.green) < (h.GR || 12) + off) {
      // park just off the green, on the side you came from
      const g = h.green, from = h.bend && E.dist(h.bend, h.green) > 60 ? h.bend : h.tee, gx = from.x - g.x, gy = from.y - g.y, gd = Math.hypot(gx, gy) || 1, R0 = (h.GR || 12) + off + 3;
      tgt.x = g.x + gx / gd * R0 - gy / gd * off; tgt.y = g.y + gy / gd * R0 + gx / gd * off; tgt.a = Math.atan2(-gy, -gx);
    }
    if (E.terrainAt(h, tgt) === 'water') return; // island greens: you walk the bridge
    if (!S.ride || S.ride.hole !== S.h) S.ride = { x: tgt.x, y: tgt.y, a: tgt.a, hole: S.h };
    const R = S.ride, k = S.anim ? 0 : 0.06;
    R.x += (tgt.x - R.x) * k; R.y += (tgt.y - R.y) * k;
    let da = tgt.a - R.a; while (da > Math.PI) da -= 2 * Math.PI; while (da < -Math.PI) da += 2 * Math.PI; R.a += da * k;
    const p = W2S(R), s = cam.s;
    ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(R.a);
    if (rd.ride === 'buggy') {
      const L = 7 * s, Wd = 4 * s;
      ctx.fillStyle = 'rgba(0,0,0,0.25)'; ctx.fillRect(-L / 2 + s, -Wd / 2 + s, L, Wd);
      const pt = look(null, 'paint'), wh = look(null, 'wheels');
      ctx.fillStyle = wh.hub === '#9aa0a6' ? '#111' : wh.hub; for (const [x, y] of [[-L * 0.32, -Wd * 0.55], [L * 0.32, -Wd * 0.55], [-L * 0.32, Wd * 0.55], [L * 0.32, Wd * 0.55]]) ctx.fillRect(x - s * 0.8, y - s * 0.4, s * 1.6, s * 0.8);
      ctx.fillStyle = pt.paint || rd.c; ctx.beginPath(); if (ctx.roundRect) ctx.roundRect(-L / 2, -Wd / 2, L, Wd, s); else ctx.rect(-L / 2, -Wd / 2, L, Wd); ctx.fill();
      if (pt.stripe) { ctx.fillStyle = pt.stripe; ctx.fillRect(-L / 2, -s * 0.25, L, s * 0.5); }
      ctx.fillStyle = pt.roof || rd.roof; ctx.fillRect(-L * 0.3, -Wd / 2, L * 0.55, Wd);
      if ((wallet().extras || []).includes('x_cool')) { ctx.fillStyle = '#2e7fd1'; ctx.fillRect(-L / 2 - s * 1.6, -Wd * 0.25, s * 1.1, Wd * 0.5); }
      ctx.fillStyle = look(null, 'bag').c; ctx.fillRect(-L / 2 - s * 0.4, -Wd * 0.3, s * 1.2, Wd * 0.6);
    } else {
      const r = 1.6 * s;
      ctx.strokeStyle = rd.c; ctx.lineWidth = Math.max(1, s * 0.35); ctx.beginPath(); ctx.moveTo(-r * 1.2, 0); ctx.lineTo(r * 1.4, 0); ctx.stroke();
      ctx.fillStyle = '#111'; ctx.fillRect(-r * 1.4, -r * 1.1, r * 0.6, r * 0.5); ctx.fillRect(-r * 1.4, r * 0.6, r * 0.6, r * 0.5);
      ctx.fillStyle = look(null, 'bag').c; ctx.beginPath(); ctx.arc(-r * 0.3, 0, r * 0.75, 0, 7); ctx.fill();
      if (rd.ride === 'electric') { ctx.fillStyle = '#3fae29'; ctx.fillRect(-r * 0.6, r * 0.55, r * 0.6, r * 0.3); }
    }
    ctx.restore();
  }

  function hexA(h, a) { const n = parseInt((h || '#e3b23c').slice(1), 16); return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`; }
  function drawTrail(A) {
    const kind = look(null, 'trail').trail;
    if (!kind) return;
    const s = cam.s, n = A.idx;
    for (let i = 1; i <= n; i++) {
      const a = A.path[i - 1], b = A.path[i], pa = W2S(a), pb = W2S(b);
      const fade = 0.25 + 0.75 * (i / n);
      ctx.strokeStyle = kind === 'season' ? hexA(look(null, 'trail').c, fade) : kind === 'gold' ? `rgba(227,178,60,${fade})` : kind === 'smoke' ? `rgba(240,240,240,${fade * 0.45})` : `hsla(${(i * 9) % 360},90%,60%,${fade})`;
      ctx.lineWidth = (kind === 'smoke' ? 5 : 2.5) * Math.max(1, s * 0.6);
      ctx.beginPath(); ctx.moveTo(pa.x, pa.y - (a.z || 0) * s * 0.55); ctx.lineTo(pb.x, pb.y - (b.z || 0) * s * 0.55); ctx.stroke();
    }
  }

  function pill(p, text, dir) {
    const dpr = cv.width / cv.clientWidth;
    ctx.save(); ctx.font = `700 ${Math.round(12 * dpr)}px system-ui, sans-serif`;
    const w = ctx.measureText(text).width + 14 * dpr, hh = 20 * dpr;
    let x = Math.min(Math.max(p.x - w / 2, 4), cv.width - w - 4), y = p.y + (dir < 0 ? -hh - 12 * dpr : 12 * dpr);
    if (y < 4) y = p.y + 12 * dpr;
    ctx.fillStyle = 'rgba(10,30,18,0.82)'; ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(x, y, w, hh, hh / 2); else ctx.rect(x, y, w, hh);
    ctx.fill(); ctx.fillStyle = '#fff'; ctx.textBaseline = 'middle'; ctx.fillText(text, x + 7 * dpr, y + hh / 2); ctx.restore();
  }
  function drawRidge(h) {
    const c = W2S(h.green), s = cam.s;
    const grd = ctx.createRadialGradient(c.x, c.y + 10 * s, 5 * s, c.x, c.y, 75 * s);
    grd.addColorStop(0, '#4f8a43'); grd.addColorStop(0.75, '#3d7536'); grd.addColorStop(1, 'rgba(61,117,54,0)');
    ctx.fillStyle = grd; ctx.beginPath(); ctx.ellipse(c.x, c.y + 6 * s, 80 * s, 56 * s, 0, 0, 7); ctx.fill();
    ctx.strokeStyle = 'rgba(255,255,255,0.12)'; ctx.lineWidth = 1.5;
    for (const k of [0.35, 0.55, 0.75]) { ctx.beginPath(); ctx.ellipse(c.x, c.y + 6 * s, 80 * s * k, 56 * s * k, 0, 0, 7); ctx.stroke(); }
    // just the top of the flag pokes over the hill
    const q = W2S(h.cup), fh = Math.max(22, 9 * s);
    ctx.strokeStyle = '#f4f4f4'; ctx.lineWidth = Math.max(1.5, s * 0.5);
    ctx.beginPath(); ctx.moveTo(q.x, q.y - fh * 0.45); ctx.lineTo(q.x, q.y - fh); ctx.stroke();
    ctx.fillStyle = '#e8483b'; ctx.beginPath(); ctx.moveTo(q.x, q.y - fh); ctx.lineTo(q.x + fh * 0.55, q.y - fh * 0.82); ctx.lineTo(q.x, q.y - fh * 0.64); ctx.fill();
  }

  function shotFlags() {
    const sd = side();
    return { ...sd.holeFlags, tailwind: sd.armed.tailwind, bigstick: sd.armed.bigstick, steady: sd.armed.steady, bounceback: sd.armed.bounceback, laser: !!sd.armed.laser && S.club !== 'putter', shape: S.club === 'putter' ? null : engShape(S.shape) };
  }
  function engShape(s) { return !SET.lefty || !s ? s : s === 'draw' ? 'fade' : 'draw';
  }

  function drawAim() {
    const h = hole(), a = S.aim, s = cam.s, sd = side(), P = player();
    const b = W2S(sd.ball);
    if (sd.armed.laser && S.club !== 'putter') {
      // Laser Line shows the flight and exactly where it lands; how it runs out after that is still the golfer's read
      const pl = E.planShot(h, sd.ball, S.club, a.ang, a.power, shotFlags(), () => 0.5, P.kit);
      const li = pl.carryEnd ? pl.path.findIndex(p => p.x === pl.carryEnd.x && p.y === pl.carryEnd.y) : -1;
      const fl = li >= 0 ? pl.path.slice(0, li + 1) : pl.path;
      ctx.save(); ctx.strokeStyle = '#ffe14d'; ctx.lineWidth = 2; ctx.setLineDash([4, 4]);
      ctx.beginPath(); fl.forEach((p, i) => { const q = W2S(p); i ? ctx.lineTo(q.x, q.y) : ctx.moveTo(q.x, q.y); }); ctx.stroke();
      const e = W2S(pl.carryEnd || fl[fl.length - 1]);
      ctx.setLineDash([]); ctx.beginPath(); ctx.arc(e.x, e.y, 6, 0, 7); ctx.stroke(); ctx.restore();
      return;
    }
    let end;
    const lie = E.terrainAt(h, sd.ball);
    if (S.club === 'putter') {
      const r = a.power * 90 * (lie === 'green' ? 1 : 0.6) * 0.55;
      end = { x: sd.ball.x + Math.cos(a.ang) * r, y: sd.ball.y + Math.sin(a.ang) * r };
    } else {
      const carry = E.carryFor(S.club, lie, a.power, shotFlags(), P.kit);
      const es = engShape(S.shape), Cv = es === 'draw' ? 0.09 * carry : es === 'fade' ? -0.09 * carry : 0;
      const dx = Math.cos(a.ang), dy = Math.sin(a.ang);
      end = { x: sd.ball.x + dx * carry + dy * Cv, y: sd.ball.y + dy * carry - dx * Cv };
      let wx = 0, wy = 0;
      if (P.kit.tech === 'rangefinder') { const w = E.windVec(h, shotFlags(), sd.ball), C = E.CLUBS[S.club], B = E.BALLS[P.kit.ball], k = 0.9 * C.wind * B.wind * (carry / C.carry); wx = w.x * k; wy = w.y * k; }
      a.curvePts = Cv ? Array.from({ length: 17 }, (_, i) => { const t = i / 16; return { x: sd.ball.x + dx * carry * t + dy * Cv * t * t + wx * t, y: sd.ball.y + dy * carry * t - dx * Cv * t * t + wy * t }; }) : null;
      end = { x: end.x + wx, y: end.y + wy };
    }
    const e = W2S(end);
    const hot = a.power > E.sprayStart(shotFlags(), P.kit) && !sd.armed.steady;
    const putt = S.club === 'putter';
    // the putt line is gold, so it never blends into the white slope arrows on the green
    if (putt) { ctx.save(); ctx.strokeStyle = 'rgba(10,30,18,0.55)'; ctx.lineWidth = 4.5; ctx.setLineDash([6, 4]); ctx.beginPath(); ctx.moveTo(b.x, b.y); ctx.lineTo(e.x, e.y); ctx.stroke(); ctx.restore(); }
    ctx.save(); ctx.strokeStyle = hot ? '#ff7a59' : putt ? (SET.cb ? '#ff9e1b' : '#ffd23f') : 'rgba(255,255,255,0.9)'; ctx.lineWidth = putt ? 2.6 : 2; ctx.setLineDash(putt ? [6, 4] : [5, 5]);
    ctx.beginPath();
    if (a.curvePts && S.club !== 'putter') a.curvePts.forEach((q, i) => { const w2 = W2S(q); i ? ctx.lineTo(w2.x, w2.y) : ctx.moveTo(w2.x, w2.y); });
    else { ctx.moveTo(b.x, b.y); ctx.lineTo(e.x, e.y); }
    ctx.stroke(); ctx.setLineDash([]);
    if (S.club !== 'putter') {
      const sc = Math.max(5, E.dist(sd.ball, end) * (sd.armed.steady ? 0.02 : 0.05) * s);
      ctx.beginPath(); ctx.ellipse(e.x, e.y, sc, sc * 0.75, Math.atan2(end.y - sd.ball.y, end.x - sd.ball.x), 0, 7); ctx.stroke();
      ctx.fillStyle = hot ? 'rgba(255,122,89,0.18)' : 'rgba(255,255,255,0.14)'; ctx.fill();
    }
    if (putt) { ctx.setLineDash([]); ctx.fillStyle = SET.cb ? '#ff9e1b' : '#ffd23f'; ctx.strokeStyle = 'rgba(10,30,18,0.7)'; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(e.x, e.y, 4, 0, 7); ctx.fill(); ctx.stroke(); }
    ctx.restore();
    if (S.club !== 'putter') {
      const carry = Math.round(E.dist(sd.ball, end));
      pill(e, S.bonus ? `Carry ${carry}` : `Carry ${carry} · ${Math.round(E.dist(end, h.cup))} to pin`, 1);
    }
  }

  // ---------- loop ----------
  function frame(tnow) {
    labelBoxes = [];
    if (camT) {
      const k = Math.min(1, (tnow - camT.t0) / 450), q = k * k * (3 - 2 * k);
      cam = { cx: camT.from.cx + (camT.to.cx - camT.from.cx) * q, cy: camT.from.cy + (camT.to.cy - camT.from.cy) * q, s: camT.from.s + (camT.to.s - camT.from.s) * q };
      if (k >= 1) camT = null;
    }
    if (S) wildClock(tnow);
    if (S && S.anim && !S.anim.done) stepAnim(tnow);
    if (S) draw();
    coachTick();
    requestAnimationFrame(frame);
  }
  // ---- the big moments: a callout, the crowd, a burst of colour ----
  function epic(sh, sd) {
    const h = hole(), from = S.anim ? S.anim.from : E.dist(sd.ball, h.cup), left = E.dist(sh.end, h.cup), carry = Math.round(sh.carry || 0);
    let t = null, sub = '', lvl = 1;
    if (sh.result === 'holed') {
      if (sd.strokes === 0) { t = 'HOLE IN ONE'; sub = Math.round(from) + ' yards · ' + (player().name || 'Ace'); lvl = 4; }
      else if (sh.club !== 'putter') { t = from < 45 ? 'CHIPPED IN' : 'HOLED OUT'; sub = Math.round(from) + ' yards'; lvl = 3; }
      else if (from >= 12) { t = 'DRAINED IT'; sub = Math.round(from) + ' yards'; lvl = 2; }
      else if (from >= 6) { t = 'IN THE HOLE'; lvl = 1; }
    } else if (sh.result !== 'water' && sh.result !== 'ob') {
      if (sh.club !== 'putter' && left <= 2.5 && from >= 70) { t = 'STIFFED IT'; sub = Math.max(1, Math.round(left * 3)) + ' feet'; lvl = 2; }
      else if (['driver', 'w3'].includes(sh.club) && carry >= 255 && sh.finish === 'fairway') { t = carry >= 285 ? 'BOMB' : 'CRUSHED'; sub = carry + ' yards'; lvl = carry >= 285 ? 2 : 1; }
      else if (S.anim && S.anim.drama && S.anim.drama.miss) { t = ['OHHH!', 'SO CLOSE', 'LIPPED OUT', 'BURNED THE EDGE'][Math.min(3, Math.floor(Math.random() * 4))]; sub = left < 1 ? Math.max(1, Math.round(left * 36)) + ' inches away' : left < 3 ? Math.round(left * 3) + ' feet away' : 'it shaved the hole'; lvl = 0; setTimeout(() => sfx('groan'), 60); }
    }
    if (!t) return;
    S.callout = { t, sub, lvl, t0: performance.now() };
    if (lvl >= 4) aceParty();
    if (lvl >= 2 && lvl < 4) { S.shake = performance.now(); setTimeout(() => sfx('roar', lvl), 120); buzz(lvl >= 3 ? [40, 60, 40, 60, 140] : [30, 50, 30]); }
    else if (lvl === 1) sfx('clap');
    // particles in world space: sparkle at the cup, dust where a bomb lands
    S.fx = S.fx || [];
    const at = sh.result === 'holed' ? h.cup : sh.end, n = sh.result === 'holed' ? 26 + lvl * 8 : 16;
    for (let i = 0; i < n; i++) {
      const a = Math.random() * 6.283, v = 4 + Math.random() * (sh.result === 'holed' ? 14 : 7);
      S.fx.push({ x: at.x, y: at.y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, t0: performance.now(), life: 700 + Math.random() * 600,
        c: sh.result === 'holed' ? ['#e3b23c', '#ffffff', '#3fae29', '#f6d77a'][i % 4] : 'rgba(214,196,150,0.9)', r: sh.result === 'holed' ? 1.4 : 2.2 });
    }
  }
  function aceParty() {
    const now = performance.now(), W = cv.width, H = cv.height, dpr = W / cv.clientWidth;
    S.flash = now; S.shake = now; S.shakeBig = true; setTimeout(() => { S.shakeBig = false; }, 1200); // a second shake as the crowd goes up
    S.confetti = [];
    const cols = ['#e3b23c', '#f6d77a', '#ffffff', '#3fae29', '#ff5d8f', '#4fa3ff'];
    for (let i = 0; i < 140; i++) S.confetti.push({ x: Math.random() * W, y: -Math.random() * H * 0.6, vx: (Math.random() - 0.5) * 60 * dpr, vy: (90 + Math.random() * 160) * dpr, rot: Math.random() * 6, vr: (Math.random() - 0.5) * 9, w: (5 + Math.random() * 5) * dpr, c: cols[i % cols.length], t0: now });
    S.bursts = [0, 420, 900, 1500, 2100].map((d, i) => ({ x: W * (0.2 + 0.6 * Math.random()), y: H * (0.12 + 0.25 * Math.random()), t0: now + d, c: cols[i % 4] }));
    setTimeout(() => sfx('roar', 4), 120); setTimeout(fanfare, 450);
    [400, 900, 1500, 2100].forEach(d => setTimeout(() => sfx('pop'), d));
    buzz([60, 50, 60, 50, 60, 50, 300]);
  }
  function drawParty() {
    drawThemeParty();
    const now = performance.now(), W = cv.width, H = cv.height, dpr = W / cv.clientWidth;
    if (S.flash) { const a = (now - S.flash) / 500; if (a < 1) { ctx.fillStyle = `rgba(255,240,190,${0.75 * (1 - a)})`; ctx.fillRect(0, 0, W, H); } else S.flash = 0; }
    if (S.bursts) {
      for (const b of S.bursts) {
        const k = (now - b.t0) / 1100; if (k < 0 || k > 1) continue;
        ctx.globalAlpha = 1 - k; ctx.fillStyle = b.c;
        for (let j = 0; j < 22; j++) { const a = j / 22 * 6.283, r = (20 + 90 * Math.sqrt(k)) * dpr; ctx.beginPath(); ctx.arc(b.x + Math.cos(a) * r, b.y + Math.sin(a) * r + 30 * k * k * dpr, 2.6 * dpr, 0, 7); ctx.fill(); }
      }
      ctx.globalAlpha = 1;
      if (S.bursts.every(b => now - b.t0 > 1100)) S.bursts = null;
    }
    if (S.confetti) {
      let alive = 0;
      for (const p of S.confetti) {
        const t = (now - p.t0) / 1000; if (t > 4.2) continue; alive++;
        const x = p.x + p.vx * t + Math.sin(t * 3 + p.rot) * 14 * dpr, y = p.y + p.vy * t;
        ctx.save(); ctx.globalAlpha = t > 3.4 ? (4.2 - t) / 0.8 : 1; ctx.translate(x, y); ctx.rotate(p.rot + p.vr * t);
        ctx.fillStyle = p.c; ctx.fillRect(-p.w / 2, -p.w / 4, p.w, p.w / 2 * Math.abs(Math.cos(t * 6 + p.rot))+1); ctx.restore();
      }
      if (!alive) S.confetti = null;
    }
  }
  // slow motion should look deliberate, not like lag: a glowing gold comet tail,
  // a pulsing ring round the cup and cinema bars sliding in
  function slowLevel() {
    const A = S.anim, want = A && !A.done ? A.slowT || 0 : 0;
    S.slowK = (S.slowK || 0) + (want - (S.slowK || 0)) * (want > (S.slowK || 0) ? 0.25 : 0.08);
    return S.slowK;
  }
  function drawSlowWorld() {
    const k = S.slowK || 0, A = S.anim; if (k < 0.03 || !A || !A.trail) return;
    const s = cam.s, cup = W2S(hole().cup), now = performance.now();
    // ring round the cup, breathing
    ctx.save(); ctx.globalAlpha = k * (0.55 + 0.25 * Math.sin(now / 120));
    ctx.strokeStyle = '#ffd86b'; ctx.shadowColor = '#ffd86b'; ctx.shadowBlur = 12 * cv.width / cv.clientWidth; ctx.lineWidth = Math.max(3 * cv.width / cv.clientWidth, 0.35 * s);
    const dpr = cv.width / cv.clientWidth; ctx.beginPath(); ctx.arc(cup.x, cup.y, Math.max(1.6 * s, 18 * dpr) * (1 + 0.12 * Math.sin(now / 160)), 0, 7); ctx.stroke(); ctx.restore();
    // comet tail: afterimages that glow gold
    const T = A.trail, n = T.length;
    ctx.save(); ctx.globalCompositeOperation = 'lighter';
    for (let i = 0; i < n; i++) {
      const p = T[i], f = (i + 1) / n, q = W2S(p), lift = (p.z || 0) * s * 0.55;
      ctx.globalAlpha = k * f * 0.5 * Math.max(0.3, p.k);
      ctx.fillStyle = i > n - 4 ? '#fff6d6' : '#f2c14e';
      ctx.beginPath(); ctx.arc(q.x, q.y - lift, Math.max(3 * cv.width / cv.clientWidth, 0.32 * s) * (0.5 + f * 0.9), 0, 7); ctx.fill();
    }
    const h0 = W2S(T[n - 1]), gr = Math.max(1.4 * s, 16 * cv.width / cv.clientWidth), g = ctx.createRadialGradient(h0.x, h0.y, 0, h0.x, h0.y, gr);
    g.addColorStop(0, `rgba(255,236,170,${0.6 * k})`); g.addColorStop(1, 'rgba(255,236,170,0)');
    ctx.globalAlpha = 1; ctx.fillStyle = g; ctx.beginPath(); ctx.arc(h0.x, h0.y, gr, 0, 7); ctx.fill();
    ctx.restore();
  }
  function drawSlowScreen() {
    const k = S.slowK || 0; if (k < 0.03) return;
    const W = cv.width, H = cv.height, dpr = W / cv.clientWidth, bar = H * 0.075 * k;
    ctx.save();
    const v = ctx.createRadialGradient(W / 2, H / 2, Math.min(W, H) * 0.3, W / 2, H / 2, Math.max(W, H) * 0.75);
    v.addColorStop(0, 'rgba(0,0,0,0)'); v.addColorStop(1, `rgba(5,15,8,${0.45 * k})`);
    ctx.fillStyle = v; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = 'rgba(6,14,9,0.92)'; ctx.fillRect(0, 0, W, bar); ctx.fillRect(0, H - bar, W, bar);
    ctx.globalAlpha = Math.min(1, k * 1.4); ctx.fillStyle = '#f2c14e'; ctx.font = `800 ${11 * dpr}px system-ui, sans-serif`; ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
    const blink = Math.floor(performance.now() / 400) % 2;
    if (blink) { ctx.beginPath(); ctx.arc(14 * dpr, H - bar / 2, 4 * dpr, 0, 7); ctx.fill(); }
    ctx.fillText('SLOW-MO', 24 * dpr, H - bar / 2);
    ctx.restore();
  }
  function drawFx() {
    if (!S.fx || !S.fx.length) return;
    const now = performance.now(), s = cam.s;
    S.fx = S.fx.filter(p => now - p.t0 < p.life);
    for (const p of S.fx) {
      const k = (now - p.t0) / p.life, q = W2S({ x: p.x + p.vx * k, y: p.y + p.vy * k });
      ctx.globalAlpha = 1 - k; ctx.fillStyle = p.c; ctx.beginPath(); ctx.arc(q.x, q.y, Math.max(1.5, p.r * s * (1 - k * 0.4)), 0, 7); ctx.fill();
    }
    ctx.globalAlpha = 1;
  }
  function drawCallout() {
    const c = S.callout; if (!c) return;
    const age = performance.now() - c.t0, dur = c.lvl >= 4 ? 3600 : c.lvl === 0 ? 1500 : 1900;
    if (age > dur) { S.callout = null; return; }
    const dpr = cv.width / cv.clientWidth, pop = age < 160 ? 0.6 + 0.4 * age / 160 + Math.sin(age / 160 * Math.PI) * 0.15 : 1, fade = age > dur - 350 ? (dur - age) / 350 : 1;
    const fit = Math.min(1, cv.clientWidth / 360), throb = c.lvl >= 4 ? 1 + Math.sin(age / 140) * 0.04 : 1;
    const size = (c.lvl >= 4 ? 54 * fit : c.lvl === 3 ? 40 : c.lvl === 2 ? 34 : 26) * dpr * pop * throb, y = cv.height * (c.lvl >= 4 ? 0.3 : 0.26);
    ctx.save(); ctx.globalAlpha = fade; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    if (c.lvl >= 4) { // spinning gold rays behind the words
      ctx.save(); ctx.translate(cv.width / 2, y); ctx.rotate(age / 1800);
      const R = Math.max(cv.width, cv.height) * 0.7, rg = ctx.createRadialGradient(0, 0, 0, 0, 0, R);
      rg.addColorStop(0, 'rgba(255,226,140,0.55)'); rg.addColorStop(1, 'rgba(255,226,140,0)'); ctx.fillStyle = rg;
      for (let i = 0; i < 14; i++) { ctx.beginPath(); ctx.moveTo(0, 0); ctx.arc(0, 0, R, i / 14 * 6.283, (i + 0.45) / 14 * 6.283); ctx.closePath(); ctx.fill(); }
      ctx.restore();
    }
    ctx.font = `900 italic ${size}px system-ui, sans-serif`;
    ctx.lineWidth = 7 * dpr; ctx.strokeStyle = 'rgba(10,30,18,0.9)'; ctx.strokeText(c.t, cv.width / 2, y);
    const g = ctx.createLinearGradient(0, y - size / 2, 0, y + size / 2); g.addColorStop(0, '#fff3c4'); g.addColorStop(0.5, '#e3b23c'); g.addColorStop(1, '#b8861d');
    ctx.fillStyle = c.lvl === 0 ? '#ffffff' : g; ctx.fillText(c.t, cv.width / 2, y);
    if (c.sub) { ctx.font = `800 ${14 * dpr}px system-ui, sans-serif`; ctx.lineWidth = 4 * dpr; ctx.strokeText(c.sub.toUpperCase(), cv.width / 2, y + size * 0.72); ctx.fillStyle = '#ffffff'; ctx.fillText(c.sub.toUpperCase(), cv.width / 2, y + size * 0.72); }
    ctx.restore();
  }
  // does this ball threaten the cup? Holed or not, the camera can't tell you which
  function dramaFor(A) {
    const cup = hole().cup, from = A.from || 0, putt = A.shot.club === 'putter';
    if (putt && from < 4) return 0; // tap-ins stay quick
    let best = 1e9, bi = 0;
    A.path.forEach((p, i) => { if ((p.z || 0) < 1) { const d = E.dist(p, cup); if (d < best) { best = d; bi = i; } } });
    const near = putt ? 0.75 : 1.6; // a lip-out, a burned edge, a chip that runs just by
    if (!A.holed && best > near) return 0;
    if (A.holed) bi = A.path.length - 1;
    // start the slow-motion a few yards out (and at least a couple of points back)
    const zone = putt ? 3 : 6;
    let en = bi; while (en > 0 && E.dist(A.path[en - 1], cup) < zone && (A.path[en - 1].z || 0) < 1) en--;
    en = Math.max(0, Math.min(en, bi - 2));
    return { i: bi, enter: en, miss: !A.holed };
  }
  function stepAnim(tnow) {
    const A = S.anim, L = A.path.length;
    if (!L) { A.done = true; finishShot(); return; }
    if (A.last == null) { A.last = A.t0; A.prog = 0; }
    const dt = Math.min(0.25, Math.max(0, (tnow - A.last) / 1000)); A.last = tnow;
    if (A.drama == null) A.drama = dramaFor(A);
    const D = A.drama;
    // the moment of truth runs on the clock, not the frame rate: a fixed, deliberate slow-motion
    if (D && !A.slow && A.prog >= D.enter) { A.slow = { t0: tnow, from: A.prog, dur: D.miss ? 1.05 : 1.35 }; sfx('slow'); }
    if (A.slow && !A.slow.end) {
      const t = Math.min(1, (tnow - A.slow.t0) / 1000 / A.slow.dur), ease = 1 - Math.pow(1 - t, 1.7);
      A.prog = A.slow.from + (D.i - A.slow.from) * ease; A.slowT = 1;
      if (t >= 1) A.slow.end = tnow;
    } else {
      let warp = 1;
      if (A.slow && A.slow.end) { const after = (tnow - A.slow.end) / 1000; warp = after < 0.7 ? 0.35 : 1; A.slowT = Math.max(0, 1 - after / 0.7); }
      A.prog += dt * A.rate * warp;
    }
    const pr = Math.max(0, Math.min(L - 1, A.prog)), idx = Math.floor(pr), f = pr - idx;
    const p = A.path[idx], q = A.path[Math.min(L - 1, idx + 1)];
    A.cur = { x: p.x + (q.x - p.x) * f, y: p.y + (q.y - p.y) * f }; A.z = (p.z || 0) + ((q.z || 0) - (p.z || 0)) * f; A.idx = idx;
    (A.trail = A.trail || []).push({ x: A.cur.x, y: A.cur.y, z: A.z, k: A.slowT || 0 }); if (A.trail.length > 26) A.trail.shift();
    if (pr >= L - 1) { A.done = true; finishShot(); }
  }

  // ---------- input ----------
  let drag = null;
  cv.addEventListener('pointerdown', ev => {
    if (!S || !S.cur || S.busy || $('.overlay.show')) return;
    cv.setPointerCapture(ev.pointerId);
    drag = { x: ev.clientX, y: ev.clientY }; S.aim = null;
  });
  cv.addEventListener('pointermove', ev => {
    if (!drag) return;
    const dx = ev.clientX - drag.x, dy = ev.clientY - drag.y, len = Math.hypot(dx, dy);
    const full = Math.min(cv.clientWidth, cv.clientHeight) * 0.42;
    if (len < 6) { S.aim = null; updatePower(0); return; }
    const frac = Math.min(1, len / full), cd = S.club === 'putter' ? closePutt() : 0;
    // close putt: the same drag covers a short range, so small strengths get real thumb room
    const power = cd ? frac * closeScaleYd(cd) / E.CLUBS.putter.putt : frac;
    S.aim = { ang: Math.atan2(-dy, -dx), power, frac, close: !!cd };
    updatePower(power, S.aim);
  });
  function endDrag() {
    if (!drag) return;
    drag = null;
    if (S.aim && (S.aim.frac ?? S.aim.power) >= 0.04) takeShot(S.aim.ang, S.aim.power);
    S.aim = null; updatePower(0);
  }
  cv.addEventListener('pointerup', endDrag);
  cv.addEventListener('pointercancel', () => { drag = null; if (S) S.aim = null; updatePower(0); });

  function updatePower(p, aim) {
    const ss = S && S.cur ? E.sprayStart(shotFlags(), player().kit) : 0.9;
    const close = aim ? aim.close : !!(S && S.cur && S.club === 'putter' && closePutt());
    const hot = !close && p > ss && !(S && S.cur && side().armed.steady);
    $('#pfill').style.width = ((close && aim ? aim.frac : p) * 100).toFixed(0) + '%';
    $('#pfill').classList.toggle('hot', hot);
    $('.power .mark').style.left = (ss * 100) + '%';
    $('.power .mark').style.display = close ? 'none' : '';
    const ft = Math.max(1, Math.round(p * E.CLUBS.putter.putt * 3)); // what it rolls on a flat green
    $('#ptext').textContent = close ? (p ? `Close putt · ${ft} ft of roll` : 'Close putt: fine control. Drag back gently')
      : p ? Math.round(p * 100) + '%' + (hot ? ' · risky' : '') : 'Drag back from anywhere, then release';
  }

  // ---------- shots ----------
  function takeShot(ang, power) {
    const h = hole(), sd = side(), P = player();
    if (S.mode !== 'scramble') sd.history.push({ ball: { ...sd.ball }, strokes: sd.strokes, swings: sd.swings });
    const flags = shotFlags();
    if (S.bonus) { const a = Math.random() * Math.PI * 2, m = Math.sqrt(Math.random()) * h.gustMax; flags.gust = { x: Math.cos(a) * m, y: Math.sin(a) * m }; }
    if (h.wild) h.wstate = { stroke: sd.strokes };
    let sh = E.planShot(h, sd.ball, S.club, ang, power, flags, flags.laser ? () => 0.5 : Math.random, P.kit);
    if (h.wild && h.wild.train && S.club !== 'putter' && sh.carryEnd && !S.bonus) {
      // the train is where it is when the ball comes down, so work out when that is on screen
      sh.rate = Math.max(30, sh.path.length / 1.6);
      const li = sh.path.findIndex(p => p.x === sh.carryEnd.x && p.y === sh.carryEnd.y);
      const dir = li > 0 ? E.trainHit(h, sh.carryEnd, wildT + li / sh.rate) : 0;
      if (dir) { const r0 = sh.rate; sh = E.trainRide(h, sh, dir); sh.rate = r0; }
    } // Laser Line: no spray, so it lands where the line showed
    if (h.wild && h.wild.coaster && S.club !== 'putter' && sh.carryEnd && !S.bonus) {
      // the coaster is where it is when the ball comes down: catch a car and ride it round to the platform
      sh.rate = sh.rate || Math.max(30, sh.path.length / 1.6);
      const li = sh.path.findIndex(p => p.x === sh.carryEnd.x && p.y === sh.carryEnd.y), at = wildT + li / sh.rate;
      if (li > 0 && E.coasterHit(h, sh.carryEnd, at)) { const r0 = sh.rate; sh = E.coasterRide(h, sh, at); sh.rate = r0; sfx('whee'); }
    }
    if (h.wild && S.club !== 'putter' && sh.carryEnd && !S.bonus && !(sh.events || []).includes('coaster') && (h.wild.cannons || h.wild.lions || h.wild.gobbler || h.wild.grabber || h.wild.conveyor || h.wild.deer || h.wild.sleigh || h.wild.belt)) {
      // water cannons, mountain lions and the Gobbler act on the ball where they are when it lands on screen
      sh.rate = sh.rate || Math.max(30, sh.path.length / 1.6);
      const li = sh.path.findIndex(p => p.x === sh.carryEnd.x && p.y === sh.carryEnd.y);
      const tl = li > 0 ? E.timedLanding(h, sh, wildT + li / sh.rate) : null;
      if (tl) { const r0 = sh.rate; sh = tl; sh.rate = r0; }
    }
    sh.from = { ...sd.ball };
    S.shape = null; // every shot starts straight again
    sh.bounce = flags.bounceback;
    S.busy = true;
    ['tailwind', 'bigstick', 'steady', 'laser', 'bounceback'].filter(k => sd.armed[k] && !(S.club === 'putter' && (k === 'tailwind' || k === 'bigstick' || k === 'laser'))).forEach(k => consume(sd, k));
    sd.armed = {};
    S.anim = { path: sh.path, t0: performance.now(), rate: S.club === 'putter' ? 60 : sh.rate || Math.max(30, sh.path.length / 1.6), cur: { ...sd.ball }, shot: sh, holed: sh.result === 'holed', from: E.dist(sd.ball, hole().cup), start: { ...sd.ball } };
    sfx(S.club === 'putter' ? 'putt' : 'swing', power); buzz(S.club === 'putter' ? 8 : 18);
    if (typeof clipStart === 'function') clipStart(sh);
    renderHud();
  }

  function quipFor(sh) {
    const h = hole();
    const ev = sh.events || [];
    if (sh.result === 'holed') {
      if (ev.includes('dunk')) return pick(Q.dunk);
      if (sh.putt && E.dist(sh.from, h.cup) > 8) return pick(Q.longputt);
      return null;
    }
    if (ev.includes('pin')) return pick(Q.pin);
    for (const k of ['train', 'trainback', 'saloon', 'barrel', 'ship', 'geyser', 'wall', 'obsidian', 'coaster', 'bumper', 'wheel', 'slide', 'duck', 'river', 'watercannon', 'jet', 'lion', 'ice', 'pinball', 'grabber', 'gobble', 'claw', 'sleigh', 'chimney', 'conveyor', 'reject', 'reindeer', 'blackhole', 'slingshot', 'wormhole', 'asteroid', 'lowg', 'globe', 'grotto', 'saturn', 'saturnback', 'planet']) if (ev.includes(k) && Q[k]) return pick(Q[k]);
    if (sh.result === 'water') return pick(Q.water);
    if (sh.result === 'ob') return pick(Q.ob);
    const hk = SET.lefty ? 'slice' : 'hook', sl = SET.lefty ? 'hook' : 'slice';
    if (ev.includes(hk)) return pick(Q.hook);
    if (ev.includes(sl)) return pick(Q.slice);
    if (ev.includes('shaped') && ['fairway', 'green'].includes(sh.finish)) return pick((sh.curve > 0) !== SET.lefty ? Q.draw : Q.fade);
    if (ev.includes('lip')) return pick(Q.lip);
    if (ev.includes('tree')) return pick(Q.tree);
    if (sh.finish === 'sand') return pick(Q.sand);
    if (sh.putt && E.dist(sh.from, h.cup) < 5 && E.dist(sh.end, h.cup) > 1.5) return pick(Q.missshort);
    if (ev.includes('spray') && sh.finish === 'rough') return pick(Q.spray);
    if (sh.finish === 'green' && !sh.putt && E.dist(sh.from, h.cup) > 60) return pick(Q.green);
    if ((sh.club === 'driver' || sh.club === 'w3') && sh.carry > 225 && (sh.finish === 'fairway')) return pick(Q.bomb);
    if (sh.finish === 'rough' && Math.random() < 0.6) return pick(Q.rough);
    if (sh.finish === 'fairway' && Math.random() < 0.35) return pick(Q.fairway);
    return null;
  }

  function finishShot() {
    const sh = S.anim.shot, h = hole(), sd = side(), P = player();
    if (REC) clipStop(sh);
    if (!S.bonus) { const ev = sh.events || []; sfx(sh.result === 'holed' ? 'cup' : sh.result === 'water' ? 'splash' : ev.includes('tree') ? 'tree' : sh.finish === 'sand' ? 'sand' : sh.club === 'putter' ? null : 'land'); if (sh.result === 'holed') buzz([30, 40, 60]); }
    if (!S.bonus) { const ev = sh.events || [], ES = { sleigh: 'hoho', chimney: 'chimney', conveyor: 'clank', reject: 'clank', reindeer: 'bonk', lowg: 'boing', asteroid: 'bonk', blackhole: 'whoom', slingshot: 'warp', wormhole: 'warp', globe: 'bonk', grotto: 'chimney', saturn: 'whee', saturnback: 'whee', planet: 'bonk' }; for (const k in ES) if (ev.includes(k)) { sfx(ES[k], 1); break; } }
    if (!S.bonus) epic(sh, sd);
    if (S.bonus) return tenthResult(sh);
    const pen = (sh.result === 'water' || sh.result === 'ob') && !sh.bounce ? 1 : 0;
    if (sh.club !== 'putter') { const st = (P.stats = P.stats || {})[sh.club] = (P.stats || {})[sh.club] || { n: 0, good: 0 }; st.n++; if (!pen && (sh.result === 'holed' || ['fairway', 'green'].includes(sh.finish))) st.good++; }
    if (sh.result === 'water' || sh.result === 'ob') P.lost++;
    let q = quipFor(sh);
    if (pen) q = (q ? q + ' ' : '') + '+1 penalty.';
    else if (sh.bounce && (sh.result === 'water' || sh.result === 'ob')) q = (q ? q + ' ' : '') + 'Bounce Back: no penalty.';
    if (q) toast(q);
    S.anim = null; S.busy = false;
    S.last = { ...S.cur };

    if (S.mode === 'scramble') {
      const scr = sd.scr;
      scr.res.push({ player: S.cur.player, end: { ...sh.end }, pen, holed: sh.result === 'holed' });
      sd.swings++;
      if (sh.result === 'holed' || scr.res.length === 2) return scrambleChoose();
      sd.ball = { ...scr.from };
      return nextTurn();
    }
    trackShot(sh, sd, pen);
    sd.strokes += 1 + pen; sd.swings++;
    sd.ball = { ...sh.end };
    if (h.wild && h.wild.theme === 'pirate' && sh.result === 'holed' && sd.strokes <= h.par && !sd.treasure) { // X marks the hole: par or better digs it up
      sd.treasure = true; setTimeout(() => toast(pick(Q.treasure) + (S.cfg.official ? ' ' + awardBonus(3, 'X marks the spot') : ' (Birdies in official rounds.)')), 1400);
    }
    if (h.wild && h.wild.theme === 'arcade' && (sh.events || []).includes('coin') && !sd.ticket) { // the bonus coin pays once
      sd.ticket = true; setTimeout(() => toast(pick(Q.coin) + (S.cfg.official ? ' ' + awardBonus(2, 'Bonus coin') : ' (Birdies in official rounds.)')), 900);
    }
    if (h.wild && h.wild.theme === 'park' && (sh.events || []).includes('ticket') && !sd.ticket) { // the golden ticket pays once
      sd.ticket = true; setTimeout(() => toast(pick(Q.ticket) + (S.cfg.official ? ' ' + awardBonus(2, 'Golden ticket') : ' (Birdies in official rounds.)')), 900);
    }
    if (sh.result === 'holed') { sd.holed = true; sd.done = true; S.busy = true; return holeFinishedFor(sd, () => nextTurn()); }
    if (sd.strokes >= 10) { sd.done = true; toast('Picked up at 10. Onwards.'); }
    nextTurn();
  }

  function holeFinishedFor(sd, then) {
    if (S.mode === 'match') {
      const P = S.players[sd.players[0]];
      toast(`${P.name}: ${E.scoreName(sd.strokes, hole().par)}`);
      setTimeout(() => { S.busy = false; then(); }, 1100);
    } else { S.busy = false; then(); }
  }

  function scrambleChoose() {
    const sd = S.sides[0], scr = sd.scr, h = hole();
    const holed = scr.res.find(r => r.holed);
    S.busy = true;
    const apply = once(r => {
      S.busy = false;
      sd.strokes += 1 + r.pen; sd.ball = { ...r.end }; sd.scr = null;
      if (r.holed) { sd.holed = true; sd.done = true; }
      else if (sd.strokes >= 10) { sd.done = true; toast('Picked up at 10. Onwards.'); }
      S.last = null; // both players had a go: always hand over
      closeOverlay(); fitCamera(false); nextTurn();
    });
    if (holed) return setTimeout(() => apply(holed), 900);
    const describe = r => {
      const t = r.pen ? 'Penalty: back where you started' : (({ fairway: 'Fairway', rough: 'Rough', sand: 'Bunker', green: 'Green', tee: 'Tee' })[E.terrainAt(h, r.end)] + ', ' + Math.round(E.dist(r.end, h.cup)) + ' yds');
      return `<button class="opt choose" data-i="${scr.res.indexOf(r)}" style="border-left:6px solid ${S.players[r.player].col}"><b>${esc(S.players[r.player].name)}'s ball</b><span>${t}</span></button>`;
    };
    fitCamera(false);
    setTimeout(() => {
      overlay(`<div class="kicker">Scramble · Hole ${h.num}</div><h2>Pick the better ball</h2><div class="opts">${scr.res.map(describe).join('')}</div>`, true);
      $$('.choose').forEach(b => b.onclick = () => apply(scr.res[+b.dataset.i]));
    }, 600);
  }

  function toast(m) {
    const el = $('#toast'); el.textContent = m; el.classList.add('show');
    clearTimeout(S.toastT); S.toastT = setTimeout(() => el.classList.remove('show'), 2600);
  }

  // ---------- cards ----------
  function consume(sd, id) { const i = sd.hand.indexOf(id); if (i >= 0) { sd.hand.splice(i, 1); if (S.rs) S.rs.cards++; } }
  function useCard(id) {
    if (S.busy || !S.cur) return;
    const h = hole(), sd = side(), C = E.CARDS[id];
    if (id === 'mulligan') {
      const last = sd.history.pop();
      if (!last) { toast('Nothing to undo yet.'); return; }
      Object.assign(sd, { ball: last.ball, strokes: last.strokes, swings: last.swings }); consume(sd, id);
      toast('Mulligan! Nobody saw that.'); S.last = null; nextTurn(); return;
    } else if (id === 'gimme') {
      if (E.dist(sd.ball, h.cup) > 10) { toast('Gimme works within 10 yards.'); return; }
      consume(sd, id);
      if (S.mode === 'scramble') sd.scr = null;
      sd.strokes++; sd.swings++; sd.holed = true; sd.done = true; sd.ball = { ...h.cup };
      toast("That's a gimme. Pick it up."); S.last = { ...S.cur };
      S.busy = true; return holeFinishedFor(sd, () => nextTurn());
    } else if (id === 'sandwizard' || id === 'stillair') {
      consume(sd, id); sd.holeFlags[id] = true; toast(C.name + ' is on for this hole.');
    } else sd.armed[id] = !sd.armed[id];
    renderHud();
  }

  // ---------- HUD ----------
  const fmtPar = d => d === 0 ? 'E' : d > 0 ? '+' + d : String(d);
  function toPar(sd) { return sd.scores.reduce((a, s, i) => a + s - S.course.holes[i].par, 0); }
  function matchStatus() {
    const u = S.match.up;
    if (!u) return 'All square';
    return `${S.players[u > 0 ? 0 : 1].name} ${Math.abs(u)} UP`;
  }

  function renderHud() {
    if (!S.cur) return;
    const h = hole(), sd = side(), P = player();
    if (h.wild) h.wstate = { stroke: sd.strokes };
    if (!S.aim) updatePower(0); // shows the close-putt hint as soon as the ball stops within 10 feet
    $('#hHole').textContent = S.bonus ? 'Hole 10 · Bonus' : `${h.num}. ${h.name}`;
    $('#hPar').textContent = `Par ${h.par} · ${h.length} yds`;
    $('#hStrokes').textContent = sd.strokes;
    $('#hTotalLbl').textContent = S.mode === 'match' ? 'Match' : 'Total';
    $('#hTotal').textContent = S.mode === 'match' ? (S.match.up ? Math.abs(S.match.up) + ' UP' : 'AS') : fmtPar(toPar(sd));
    $('#hWho').textContent = multi() ? P.name + (S.mode === 'match' ? '' : ' (team)') : 'Solo';
    $('#hWho').style.display = multi() ? '' : 'none';
    $('#hWho').style.borderColor = P.col;
    let dtxt = Math.round(E.dist(sd.ball, h.cup)) + ' yds';
    if (P.kit.tech === 'gps' && E.terrainAt(h, sd.ball) !== 'green') {
      const d = E.dist(sd.ball, h.green);
      dtxt = `F ${Math.max(0, Math.round(d - h.GR))} · B ${Math.round(d + h.GR)}`;
    }
    $('#hDist').textContent = dtxt;
    $('#hDist').style.display = P.kit.tech === 'gps' && !S.bonus ? '' : 'none';
    $('#hPin').textContent = S.bonus ? '?' : Math.round(E.dist(sd.ball, h.cup));
    $('#cards').style.display = S.bonus ? 'none' : '';
    $('#hLie').textContent = ({ tee: 'Tee', fairway: 'Fairway', rough: 'Rough', sand: 'Bunker', green: 'Green' })[E.terrainAt(h, sd.ball)] || '';
    $('#hMod').textContent = S.bonus ? 'Blind Faith' : E.MODS[h.mod].name + (h.wild ? ' ⓘ' : '');
    $('#hMod').style.cursor = h.wild ? 'pointer' : '';
    $('#hMod').onclick = h.wild ? () => { wildFx.helpUntil = wildT + 5; sfx('click'); } : null;
    const sb = $('#sndBtn'); if (sb) { sb.textContent = SET.sound ? '\u{1F50A}' : '\u{1F507}'; sb.onclick = () => { SET.sound = !SET.sound; saveSet(); unlockAudio(); renderHud(); }; }
    const w = E.windVec(h, sd.holeFlags, sd.ball);
    $('#windArrow').style.transform = `rotate(${Math.atan2(w.y, w.x) * 180 / Math.PI}deg)`;
    $('#windArrow').style.opacity = w.mph ? 1 : 0.2;
    $('#windTxt').textContent = S.bonus ? 'Swirling' : h.wild && h.wild.theme === 'space' ? 'No air' : w.mph ? w.mph + ' mph' : 'Calm';
    if (S.bonus) $('#windArrow').style.opacity = 0.2;
    // clubs from this player's bag
    const lie = E.terrainAt(h, sd.ball), onGreen = lie === 'green';
    const clubs = P.bag.concat('putter');
    $('#clubs').innerHTML = clubs.map(c => {
      const C = E.CLUBS[c];
      const yd = c === 'putter' ? '' : Math.round(E.carryFor(c, lie, 1, shotFlags(), P.kit));
      return `<button class="club ${c === S.club ? 'on' : ''}" data-c="${c}" ${S.busy || (onGreen && c !== 'putter') ? 'disabled' : ''}><b>${C.short}</b><span>${yd}</span></button>`;
    }).join('');
    $$('.club').forEach(b => b.onclick = () => { if (!S.busy) { S.club = b.dataset.c; renderHud(); } });
    const shp = $('#shape');
    if (shp) {
      const cap = $$('#shape small'); if (cap.length === 2) { cap[0].textContent = SET.lefty ? 'curves right' : 'curves left'; cap[1].textContent = SET.lefty ? 'curves left' : 'curves right'; }
      shp.style.display = S.club === 'putter' || S.bonus ? 'none' : '';
      $$('#shape button').forEach(b => { b.classList.toggle('on', (b.dataset.s || null) === (S.shape || null)); b.onclick = () => { if (!S.busy) { S.shape = b.dataset.s || null; renderHud(); } }; });
    }
    const box = $('#cards'); box.innerHTML = '';
    if (!sd.hand.length) box.innerHTML = '<div class="nocards">No caddie cards. Your caddie offers one after holes 3 and 6.</div>';
    sd.hand.forEach(id => {
      const C = E.CARDS[id], b = document.createElement('button');
      b.className = 'card' + (sd.armed[id] ? ' armed' : '');
      b.innerHTML = `<b>${C.name}</b><span>${C.desc}</span>`;
      b.disabled = S.busy || (id === 'mulligan' && S.mode === 'scramble') || (onGreen && (id === 'tailwind' || id === 'bigstick' || id === 'laser'));
      b.onclick = () => useCard(id);
      box.appendChild(b);
    });
    const act = Object.keys(sd.holeFlags).map(k => E.CARDS[k].name);
    $('#active').textContent = act.length ? 'Active: ' + act.join(', ') : (S.mode === 'match' ? matchStatus() : '');
  }

  // ---------- overlays ----------
  function overlay(html) { $('#ovBox').innerHTML = html; $('#ov').classList.add('show'); $('#ovBox').scrollTop = 0; }
  function closeOverlay() { $('#ov').classList.remove('show'); }

  function showHoleIntro() {
    const h = hole(), m = E.MODS[h.mod];
    const shape = h.par === 3 ? 'Short hole' : h.pts.length === 4 ? 'Double dogleg' : Math.abs(h.pts[1].x - h.tee.x) > 60 ? `Dogleg ${h.pts[1].x < h.tee.x ? 'left' : 'right'}` : 'Straightaway';
    const hz = [h.water.length ? (h.water.some(w => w.creek) ? 'a creek' : h.water.some(w => w.island) ? 'an island green' : 'water') : null, h.bunkers.length + ' bunkers'].filter(Boolean).join(', ');
    const label = (S.course.major ? 'Sunday Major · ' : '') + (S.cfg.official ? 'Wild Nine #' + dayNo : S.mode === 'solo' ? 'Practice round' : MODES[S.mode].name);
    overlay(`<div class="kicker">${label}${S.mode === 'match' ? ' · ' + esc(matchStatus()) : ''}</div>
      <h2>Hole ${h.num}</h2>
      <div class="big">Par ${h.par} · ${h.length} yards · ${shape}</div>
      <div class="mod"><b>${m.name}</b><span>${m.desc}</span></div>
      <div class="fine">Watch for ${hz}. Wind: ${h.wild && h.wild.theme === 'space' ? 'none (no atmosphere)' : h.wind.mph ? h.wind.mph + ' mph' : 'calm'}.</div>
      ${S.h === 0 && S.mode === 'solo' && !S.cfg.lesson && !S.lockerUsed && lockerCount() ? `<div class="locker"><b>From your locker: bring one card</b><span>One per round. The rest stay for another day.</span><div class="lk-row">${Object.entries(locker()).filter(([, n]) => n > 0).map(([id, n]) => `<button class="lk" data-lk="${id}"><b>${esc(E.CARDS[id].name)}</b><small>x${n}</small></button>`).join('')}</div></div>` : ''}
      <button class="primary" id="go">Tee off</button>`);
    $$('[data-lk]').forEach(b => b.onclick = once(() => {
      const w2 = wallet(), id = b.dataset.lk; if (!(w2.cards || {})[id]) return;
      w2.cards[id]--; saveWallet(w2); S.lockerUsed = true; S.sides[0].hand.push(id);
      toastTop(`${E.CARDS[id].name} is in your hand for this round.`); showHoleIntro();
    }));
    $('#go').onclick = once(() => { closeOverlay(); S.last = null; nextTurn(); });
  }

  function endHole() {
    if (S.holeEnded) return;
    S.holeEnded = true;
    if (S.mode === 'solo') trackHoleEnd(S.sides[0]);
    const h = hole();
    S.sides.forEach(sd => sd.scores.push(sd.holed ? sd.strokes : Math.max(sd.strokes, 10)));
    S.anim = null; S.cur = null;
    let head, quip, firstPick = 0;
    if (S.mode === 'match') {
      const [a, b] = S.sides;
      const sa = a.holed ? a.strokes : 99, sb = b.holed ? b.strokes : 99;
      const res = sa < sb ? 0 : sb < sa ? 1 : -1;
      S.match.holes.push(res);
      if (res === 0) S.match.up++; else if (res === 1) S.match.up--;
      head = res < 0 ? 'Hole halved' : `${esc(S.players[res].name)} wins the hole`;
      quip = res < 0 ? 'Honours even. The tension builds.' : pick(['Take that.', 'One back in the bag.', 'Banter rights, temporarily.']);
      firstPick = res >= 0 ? res : (S.match.up > 0 ? 1 : 0);
      const left = 8 - S.h;
      if (Math.abs(S.match.up) > left) return endRound();
    } else {
      const sd = S.sides[0], d = sd.scores[S.h] - h.par;
      head = E.scoreName(sd.scores[S.h], h.par);
      if (d <= -2) { setTimeout(() => sfx('eagle'), 350); buzz([40, 50, 40, 50, 120]); } else if (d === -1) { setTimeout(() => sfx('birdie'), 350); buzz([30, 40, 30]); }
      quip = pick(sd.scores[S.h] === 1 ? Q.ace : d <= -2 ? Q.eagle : d === -1 ? Q.birdie : d === 0 ? Q.par : d === 1 ? Q.bogey : d === 2 ? Q.double : Q.worse);
      if (S.rival) quip = `${S.rival.name} took ${S.rival.scores[S.h]} here. You're ${rivalLine()}. ` + quip;
    }
    if (S.cfg.lesson) return setTimeout(lessonDone, 700);
    // a featured hole finished under par gets its own celebration first (30 Nov 2026)
    const party = h.wild && !S.cfg.lesson && S.sides.some(x => x.scores[S.h] < h.par) ? themeParty(h.wild.theme) : 0;
    const go = () => { if (S.h === 8) return endRound(); draftStep(head, quip, firstPick, 0); };
    if (party) return setTimeout(go, party);
    if (S.h === 8) return endRound();
    draftStep(head, quip, firstPick, 0);
  }
  // ---------- themed celebrations for a featured hole finished under par ----------
  const PARTY = {
    west: { t: 'YEE-HAW!', c: '#ffd23f', snd: () => { sfx('clap'); setTimeout(() => sfx('chuff', 1), 200); } },
    pirate: { t: 'TREASURE!', c: '#ffd23f', snd: () => { fanfare(); [300, 600, 900].forEach(d => setTimeout(() => sfx('ding'), d)); } },
    volcano: { t: 'ERUPTION!', c: '#ff6a00', snd: () => { sfx('erupt'); } },
    park: { t: 'WHAT A RIDE!', c: '#ff4fa3', snd: () => { sfx('whee'); [400, 800, 1300].forEach(d => setTimeout(() => sfx('pop'), d)); } },
    splash: { t: 'SPLASHDOWN!', c: '#40c4ff', snd: () => { sfx('splash'); setTimeout(() => sfx('jetspray', 1), 150); } },
    mountain: { t: 'SUMMIT!', c: '#ffffff', snd: () => { sfx('eagle'); setTimeout(() => sfx('windhowl', 1), 200); } },
    arcade: { t: 'LEVEL UP!', c: '#00e5ff', snd: () => { [659, 784, 988, 1319, 1568].forEach((f, i) => setTimeout(() => sfx('chip', f), i * 110)); } },
    northpole: { t: 'HO HO HO!', c: '#ffd23f', snd: () => { sfx('hoho'); [200, 500, 800, 1100].forEach(d => setTimeout(() => sfx('bells', 1), d)); } },
    space: { t: 'OUT OF THIS WORLD!', c: '#18ffff', snd: () => { sfx('whoom', 1.4); setTimeout(() => sfx('warp'), 600); } },
  };
  function themeParty(th) {
    const P = PARTY[th]; if (!P) return 0;
    const W = cv.width, H = cv.height, now = performance.now(), n = 70, R = Math.random;
    S.tparty = { th, t0: now, bits: Array.from({ length: n }, (_, i) => ({ x: R() * W, y: R() * H, vx: (R() - 0.5), vy: R(), r: R(), k: i })) };
    P.snd(); buzz([40, 40, 40, 40, 120]);
    if (th === 'volcano') { S.shake = now; S.shakeBig = true; setTimeout(() => { S.shakeBig = false; }, 900); }
    return 2800;
  }
  function drawThemeParty() {
    const P = S.tparty; if (!P) return;
    const now = performance.now(), T = (now - P.t0) / 1000; if (T > 2.8) { S.tparty = null; return; }
    const W = cv.width, H = cv.height, dpr = W / cv.clientWidth, k = dpr, th = P.th, fade = T > 2.3 ? (2.8 - T) / 0.5 : 1;
    ctx.save(); ctx.globalAlpha = 0.28 * fade; ctx.fillStyle = th === 'space' ? '#050816' : th === 'northpole' ? '#0d2a4a' : '#000'; ctx.fillRect(0, 0, W, H); ctx.globalAlpha = fade;
    const star = (x, y, r, c) => { ctx.fillStyle = c; ctx.beginPath(); for (let i = 0; i < 10; i++) { const a = i * Math.PI / 5 - Math.PI / 2, rr = i % 2 ? r * 0.45 : r; i ? ctx.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr) : ctx.moveTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr); } ctx.fill(); };
    for (const b of P.bits) {
      if (th === 'west') { const x = b.x + b.vx * 90 * k * T, y = H + 20 * k - (300 + b.r * 300) * k * T + 260 * k * T * T; ctx.save(); ctx.translate(x, y); ctx.rotate(T * (b.vx * 8)); ctx.fillStyle = '#8a5a2b'; ctx.beginPath(); ctx.ellipse(0, 0, 11 * k, 3.5 * k, 0, 0, 7); ctx.fill(); ctx.fillStyle = '#6b4220'; ctx.fillRect(-5 * k, -7 * k, 10 * k, 6 * k); ctx.restore(); if (b.k > 18) break; }
      else if (th === 'pirate' || th === 'arcade') { const y = -20 * k + (b.y * 0.3) + (120 + b.r * 240) * k * T, x = b.x + Math.sin(T * 4 + b.k) * 10 * k, sp = Math.abs(Math.cos(T * 8 + b.k)); if (th === 'arcade') { ctx.fillStyle = ['#00e5ff', '#ff9100', '#76ff03', '#ff4081'][b.k % 4]; ctx.fillRect(x, y, 6 * k, 6 * k); } else { ctx.fillStyle = '#e3b23c'; ctx.beginPath(); ctx.ellipse(x, y, 6 * k * sp + 1, 6 * k, 0, 0, 7); ctx.fill(); ctx.fillStyle = '#fff3b0'; ctx.beginPath(); ctx.ellipse(x, y, 3 * k * sp + 0.5, 3 * k, 0, 0, 7); ctx.fill(); } }
      else if (th === 'volcano' || th === 'park') { const bx = W * (0.15 + (b.k % 5) * 0.17), by = H * (0.2 + ((b.k * 7) % 5) * 0.08), t2 = T - (b.k % 5) * 0.25; if (t2 < 0 || t2 > 1.4) continue; const a = b.k * 2.39996, rr = (30 + 110 * Math.sqrt(t2)) * k; ctx.fillStyle = th === 'volcano' ? ['#ff6a00', '#ffd23f', '#ff1744'][b.k % 3] : ['#ff4fa3', '#4fa3ff', '#ffd23f', '#76ff03'][b.k % 4]; ctx.beginPath(); ctx.arc(bx + Math.cos(a) * rr, by + Math.sin(a) * rr + 40 * k * t2 * t2, 3.2 * k, 0, 7); ctx.fill(); }
      else if (th === 'splash') { const col = b.k % 6, bx = W * (0.1 + col * 0.16), v = (420 + b.r * 260) * k, x = bx + b.vx * 60 * k * T, y = H - v * T + 380 * k * T * T; ctx.fillStyle = `rgba(${b.k % 2 ? '64,196,255' : '255,255,255'},0.85)`; ctx.beginPath(); ctx.arc(x, y, (3 + b.r * 3) * k, 0, 7); ctx.fill(); }
      else if (th === 'mountain' || th === 'northpole') { const x = (b.x + T * (th === 'mountain' ? 260 : 40) * k * (0.5 + b.r)) % W, y = (b.y * 0.2 + (80 + b.r * 120) * k * T) % H; ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(x, y, (1.5 + b.r * 2.5) * k, 0, 7); ctx.fill(); if (th === 'northpole' && b.k < 14) { const py = -30 * k + (160 + b.r * 160) * k * T, px = b.x; ctx.fillStyle = ['#c62828', '#2e7d32', '#1565c0'][b.k % 3]; ctx.fillRect(px - 7 * k, py - 7 * k, 14 * k, 14 * k); ctx.fillStyle = '#ffd23f'; ctx.fillRect(px - 1.5 * k, py - 7 * k, 3 * k, 14 * k); ctx.fillRect(px - 7 * k, py - 1.5 * k, 14 * k, 3 * k); } }
      else if (th === 'space') { const a = b.k * 2.39996, rr = (b.r * 60 + T * 400) * k, x = W / 2 + Math.cos(a) * rr, y = H * 0.45 + Math.sin(a) * rr; ctx.strokeStyle = 'rgba(255,255,255,0.8)'; ctx.lineWidth = 1.5 * k; ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x - Math.cos(a) * 18 * k * T, y - Math.sin(a) * 18 * k * T); ctx.stroke(); }
    }
    // each theme's hero moment
    if (th === 'northpole') { // Santa's sleigh across the screen with its sparkle trail
      const f = Math.min(1, T / 2.2), x = -120 * k + (W + 240 * k) * f, y = H * 0.32 - Math.sin(f * Math.PI) * 60 * k;
      for (let i = 0; i < 24; i++) star(x - (20 + i * 9) * k, y + Math.sin(T * 10 + i) * 4 * k, (3 - i * 0.1) * k, `rgba(255,215,64,${1 - i / 24})`);
      ctx.fillStyle = '#c62828'; ctx.fillRect(x - 18 * k, y - 8 * k, 30 * k, 14 * k); ctx.fillStyle = '#ffd23f'; ctx.fillRect(x - 22 * k, y + 7 * k, 38 * k, 3 * k);
      ctx.fillStyle = '#e53935'; ctx.beginPath(); ctx.arc(x - 6 * k, y - 10 * k, 7 * k, 0, 7); ctx.fill(); ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(x - 6 * k, y - 6 * k, 5 * k, 0, Math.PI); ctx.fill();
      for (let i = 0; i < 4; i++) { const rx = x + (26 + i * 22) * k, ry = y - 2 * k + Math.sin(T * 14 + i) * 3 * k; ctx.fillStyle = '#8d6e63'; ctx.beginPath(); ctx.ellipse(rx, ry, 9 * k, 4.5 * k, 0, 0, 7); ctx.fill(); ctx.strokeStyle = '#d7ccc8'; ctx.lineWidth = 1.5 * k; ctx.beginPath(); ctx.moveTo(rx + 7 * k, ry - 3 * k); ctx.lineTo(rx + 5 * k, ry - 10 * k); ctx.stroke(); }
    } else if (th === 'space') { // a rocket blasting off
      const y = H + 40 * k - Math.max(0, T - 0.2) ** 2 * 260 * k, x = W / 2;
      for (let i = 0; i < 14; i++) { ctx.fillStyle = `rgba(${i % 2 ? '255,145,0' : '255,235,59'},${0.8 - i * 0.05})`; ctx.beginPath(); ctx.arc(x + (Math.random() - 0.5) * 10 * k, y + (40 + i * 7) * k, (10 - i * 0.5) * k, 0, 7); ctx.fill(); }
      ctx.fillStyle = '#eceff1'; ctx.beginPath(); ctx.moveTo(x, y - 50 * k); ctx.quadraticCurveTo(x + 16 * k, y - 20 * k, x + 13 * k, y + 32 * k); ctx.lineTo(x - 13 * k, y + 32 * k); ctx.quadraticCurveTo(x - 16 * k, y - 20 * k, x, y - 50 * k); ctx.fill();
      ctx.fillStyle = '#e53935'; ctx.beginPath(); ctx.moveTo(x - 13 * k, y + 14 * k); ctx.lineTo(x - 24 * k, y + 36 * k); ctx.lineTo(x - 13 * k, y + 32 * k); ctx.moveTo(x + 13 * k, y + 14 * k); ctx.lineTo(x + 24 * k, y + 36 * k); ctx.lineTo(x + 13 * k, y + 32 * k); ctx.fill(); ctx.fillStyle = '#40c4ff'; ctx.beginPath(); ctx.arc(x, y - 18 * k, 6 * k, 0, 7); ctx.fill();
    } else if (th === 'pirate') { // the treasure chest bursts open
      const x = W / 2, y = H * 0.7, o = Math.min(1, T * 2); ctx.fillStyle = '#6b3b1d'; ctx.fillRect(x - 40 * k, y - 20 * k, 80 * k, 40 * k); ctx.fillStyle = '#ffd23f'; ctx.fillRect(x - 40 * k, y - 4 * k, 80 * k, 6 * k); ctx.save(); ctx.translate(x - 40 * k, y - 20 * k); ctx.rotate(-o * 1.2); ctx.fillStyle = '#7a4524'; ctx.fillRect(0, -16 * k, 80 * k, 16 * k); ctx.restore(); ctx.fillStyle = `rgba(255,215,64,${0.5 * o})`; ctx.beginPath(); ctx.arc(x, y - 24 * k, 60 * k * o, 0, 7); ctx.fill();
    } else if (th === 'mountain') { // an eagle soaring across
      const f = T / 2.4, x = -60 * k + (W + 120 * k) * f, y = H * 0.3 + Math.sin(f * 6) * 20 * k, fl = Math.sin(T * 9) * 10 * k; ctx.strokeStyle = '#3e2723'; ctx.lineWidth = 5 * k; ctx.lineCap = 'round'; ctx.beginPath(); ctx.moveTo(x - 40 * k, y + fl); ctx.quadraticCurveTo(x - 18 * k, y - 14 * k, x, y); ctx.quadraticCurveTo(x + 18 * k, y - 14 * k, x + 40 * k, y + fl); ctx.stroke(); ctx.fillStyle = '#fff'; ctx.beginPath(); ctx.arc(x + 4 * k, y - 2 * k, 4 * k, 0, 7); ctx.fill();
    } else if (th === 'west') { // a sheriff's star
      star(W / 2, H * 0.62, 46 * k * Math.min(1, T * 3), '#e3b23c'); star(W / 2, H * 0.62, 30 * k * Math.min(1, T * 3), '#f6d77a');
    } else if (th === 'park') { // balloons drifting up
      for (let i = 0; i < 9; i++) { const x = W * (0.08 + i * 0.11), y = H + 30 * k - (120 + (i % 3) * 40) * k * T; ctx.strokeStyle = 'rgba(255,255,255,0.7)'; ctx.lineWidth = 1 * k; ctx.beginPath(); ctx.moveTo(x, y + 14 * k); ctx.lineTo(x + Math.sin(T * 3 + i) * 4 * k, y + 40 * k); ctx.stroke(); ctx.fillStyle = ['#ff4fa3', '#4fa3ff', '#ffd23f', '#76ff03', '#ff7043'][i % 5]; ctx.beginPath(); ctx.ellipse(x, y, 11 * k, 14 * k, 0, 0, 7); ctx.fill(); }
    }
    // the big word, bouncing in
    const s0 = Math.min(1, T * 3.2), sc = s0 < 1 ? 1.4 - 0.4 * s0 + Math.sin(s0 * Math.PI) * 0.15 : 1, txt = PARTY[th].t;
    ctx.translate(W / 2, H * 0.46); ctx.scale(sc, sc); ctx.font = `900 ${Math.round(Math.min(W / Math.max(8, txt.length) * 1.5, 46 * k))}px Poppins,Inter,system-ui,sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.lineWidth = 7 * k; ctx.strokeStyle = 'rgba(0,0,0,0.75)'; ctx.strokeText(txt, 0, 0); ctx.fillStyle = th === 'arcade' && Math.floor(T * 8) % 2 ? '#ff9100' : PARTY[th].c; ctx.fillText(txt, 0, 0);
    ctx.restore();
  }

  // the caddie only offers a card after holes 3 and 6 (John, 24 Nov 2026: fewer cards, tougher scoring)
  const DRAFT_AFTER = [2, 5], HAND_MAX = 2;
  function draftStep(head, quip, firstPick, step) {
    const h = hole();
    const draftNow = DRAFT_AFTER.includes(S.h);
    const offers = draftNow ? S.course.offers[S.h].filter(id => !(S.mode === 'scramble' && id === 'mulligan')) : [];
    const taken = S.draftTaken || [];
    const avail = offers.filter(id => !taken.includes(id));
    const sideIdx = S.mode === 'match' ? (step === 0 ? firstPick : 1 - firstPick) : 0;
    const sd = S.sides[sideIdx];
    const who = S.mode === 'match' ? esc(S.players[sd.players[0]].name) : null;
    const full = sd.hand.length >= HAND_MAX;
    const scoreLine = S.mode === 'match' ? esc(matchStatus()) : `${S.sides[0].scores[S.h]} stroke${S.sides[0].scores[S.h] === 1 ? '' : 's'} · ${fmtPar(toPar(S.sides[0]))} overall`;
    overlay(`<div class="kicker">Hole ${h.num} · Par ${h.par}</div>
      <h2>${head}</h2>
      <div class="big">${scoreLine}</div>
      <div class="quip">${esc(quip)}</div>
      <div class="draft-title">${who ? who + (step === 0 ? ', you pick first.' : ', your pick.') + ' ' : ''}${!draftNow ? 'Your caddie offers a card after holes 3 and 6.' : full ? 'Hand full (' + HAND_MAX + '). A new card replaces your oldest.' : 'Your caddie offers a card:'}</div>
      <div class="draft">${avail.map(id => `<button class="card pick" data-id="${id}"><b>${E.CARDS[id].name}</b><span>${E.CARDS[id].desc}</span></button>`).join('')}</div>
      <button class="${draftNow ? 'ghost' : 'primary'}" id="skip">${draftNow ? 'Skip' : 'Next hole'}</button>`);
    const next = once(() => {
      if (S.mode === 'match' && step === 0 && draftNow) return draftStep(head, quip, firstPick, 1);
      S.draftTaken = []; S.h++; closeOverlay(); startHole();
    });
    $$('.pick').forEach(b => b.onclick = () => {
      if (sd.hand.length >= HAND_MAX) sd.hand.shift();
      sd.hand.push(b.dataset.id); S.draftTaken = taken.concat(b.dataset.id); next();
    });
    $('#skip').onclick = next;
  }

  // ---------- days, archive, streak ----------
  const EPOCH = Date.UTC(2026, 10, 1);
  function seedFor(n) { const d = new Date(EPOCH + (n - 1) * 864e5); return d.getUTCFullYear() * 10000 + (d.getUTCMonth() + 1) * 100 + d.getUTCDate(); }
  function dateLabel(n) { return new Date(EPOCH + (n - 1) * 864e5).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }); }
  function bumpStreak() {
    const st = store.get('wildnine-streak') || { last: 0, n: 0 };
    if (st.last === dayNo) return st;
    const n = st.last === dayNo - 1 ? st.n + 1 : 1;
    const out = { last: dayNo, n, best: Math.max(n, st.best || 0) };
    store.set('wildnine-streak', out); return out;
  }
  function streakNow() { const st = store.get('wildnine-streak'); return st && st.last >= dayNo - 1 ? st.n : 0; }

  function promoStrip() {
    const P = window.WN_PROMO; if (!P) return '';
    return `<div class="promo"><div class="pr-k">Today on GolfPrice AI</div>
      <a href="${SITE}${P.deal.url}" target="_blank" rel="noopener" class="pr-deal"><b>Deal of the day</b><span>${esc(P.deal.name)}: ${money(P.deal.now)}, down ${P.deal.pct}% from ${money(P.deal.was)}</span></a>
      <a href="${SITE}/play/draft/" target="_blank" rel="noopener" class="pr-draft"><b>The Bag Draft: ${esc(P.major)}</b><span>Draft a dream bag on a \u00A31,500 budget at today's real prices. Next up: ${esc(P.next)}.</span></a></div>`;
  }


  const ic = d => `<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
  const ICON = {
    match: ic('<circle cx="8" cy="7" r="3"/><circle cx="16" cy="7" r="3"/><path d="M3 20c0-3 2.5-5 5-5s5 2 5 5M11 20c0-3 2.5-5 5-5s5 2 5 5"/>'),
    scramble: ic('<circle cx="12" cy="12" r="8"/><path d="M12 4v16M4 12h16"/>'),
    alt: ic('<path d="M4 8h13l-3-3M20 16H7l3 3"/>'),
    ch: ic('<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r="0.8" fill="currentColor"/>'),
    mates: ic('<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>'),
    se: ic('<path d="M7 4h10v4a5 5 0 0 1-10 0zM7 6H4a3 3 0 0 0 3 4M17 6h3a3 3 0 0 1-3 4M12 13v4M8 21h8M9 17h6"/>'),
    golfer: ic('<circle cx="12" cy="6" r="3"/><path d="M6 21v-5a6 6 0 0 1 12 0v5"/>'),
    stats: ic('<path d="M3 17l5-5 4 3 8-8M15 7h5v5"/>'),
    pp: ic('<rect x="5" y="3" width="14" height="18" rx="2"/><circle cx="12" cy="11" r="3"/><path d="M9 17h6"/>'),
    arch: ic('<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>'),
    hof: ic('<path d="M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/>'),
    set: ic('<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M2 12h3M19 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1"/>'),
    how: ic('<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.7.3-1 .9-1 1.7M12 17h.01"/>')
  };
  function showTitle() {
    const played = store.get('wildnine-' + ymd);
    const todayName = E.courseName(ymd), st = streakNow();
    overlay(`<div class="kicker">GolfPrice AI presents</div>
      <h2 class="ovtitle">Wild Nine</h2>
      <div class="strap">Full Swing. Not full price.</div>
      <div class="today"><span>${E.wildFor(ymd) ? 'Featured hole: ' + E.MODS[E.wildFor(ymd)].name : E.makeCourse(ymd).major ? 'Sunday Major' : "Today's course"} · #${dayNo}</span><b>${esc(todayName)}</b>${st ? `<i>${st}-day streak</i>` : ''}</div>
      <p class="lede">A new nine every day, the same for everyone. Beat par to unlock Hole 10.</p>
      ${played ? `<div class="done">Today's card: <b>${played.tot} (${fmtPar(played.tp)})</b>${played.tenth ? ` · Hole 10: ${esc(played.tenth)}` : ''}. New course tomorrow.</div>${endNav()}` : ''}
      <button class="mode hero" data-m="solo" ${played ? 'data-practice="1"' : ''}><b>${played ? 'Practice round' : "Play today's nine"}</b><span>${played ? 'Your card is in. Have another go for fun.' : "Same course for everyone. Post your card."}</span></button>
      <div class="sect2">Play with a mate <small>2 players, pass the phone</small></div>
      <div class="modes3">${['match', 'scramble', 'alt'].map(k => `<button class="mode mini" data-m="${k}">${ICON[k]}<b>${MODES[k].name.replace('Alternate', 'Alt')}</b><span>${{ match: 'Head to head', scramble: 'Best ball, team', alt: 'One ball, take turns' }[k]}</span></button>`).join('')}</div>
      ${(() => {
        const w = wallet(), g = w.goal && ITEM[w.goal] && !w.owned.includes(w.goal) ? ITEM[w.goal] : null;
        const nNew = ITEMS.filter(i => i.drop === monthKey()).length, nxt = DROPS[monthKey(1)];
        return `<button class="shopcard" data-go="shop"><span class="sc-g">${golferSvg(w, 92)}</span><span class="sc-t">
          <em>The Pro Shop</em><b>${bz(w.bal)} <small>Birdies</small></b>
          ${g ? `<span class="tgoal"><span style="width:${Math.min(100, w.bal / g.cost * 100)}%"></span></span><i>Saving for ${esc(g.name.toLowerCase())}: ${w.bal}/${g.cost}</i>` : `<i>Rides, buggy upgrades, kit and colours</i>`}
          <i class="sc-new">${nNew ? `${nNew} new this month` : nxt ? `New drop on the 1st` : 'Looks only, never paid'}</i></span><span class="sc-arrow">›</span></button>`;
      })()}
      ${(() => { const wd = new Date(EPOCH + (dayNo - 1) * 864e5).getUTCDay(), wk = (wd === 0 || wd === 1) ? weekData() : null; return wk ? `<button class="weekban" data-go="week"><b>Your week in Wild Nine</b><span>${wk.n} of 7 days · ${wk.birdies + wk.eagles} birdies · best ${fmtPar(wk.best.tp)}</span><em>See it</em></button>` : ''; })()}
      <div class="sect2">Today</div>
      <div class="tiles">
        <button class="tile" data-go="ch">${ICON.ch}<b>Challenges</b><i>${(() => { const d = store.get('wildnine-ch-' + ymd); return d ? d.filter(Boolean).length + '/3 done' : '3 to try'; })()}</i></button>
        <button class="tile" data-go="groups">${ICON.mates}<b>Group tables</b><i>${myGroups().length ? myGroups().length + ' group' + (myGroups().length > 1 ? 's' : '') : 'Society and mates'}</i></button>
        <button class="tile" data-go="se">${ICON.se}<b>Season</b><i>${esc(seasonInfo(seasonKey()).name.replace(/^The /, ''))}</i></button>
      </div>
      <div class="sect2">Your game</div>
      <div class="tiles">
        <button class="tile" data-go="golfer">${ICON.golfer}<b>My golfer</b><i>Card and sharing</i></button>
        <button class="tile" data-go="stats">${ICON.stats}<b>My game</b><i>Stats, ghosts</i></button>
        <button class="tile" data-go="pp">${ICON.pp}<b>Passport</b><i>${passport().days.length} stamps · ${rain()} rain</i></button>
        <button class="tile" data-go="arch">${ICON.arch}<b>Past courses</b><i>The archive</i></button>
        <button class="tile" data-go="hof">${ICON.hof}<b>Hall of Fame</b><i>Hole 10 aces</i></button>
        <button class="tile" data-go="how">${ICON.how}<b>How to play</b><i>Lesson and rules</i></button>
      </div>
      <button class="setrow" data-go="set">${ICON.set}<span><b>Settings</b><i>Sound ${SET.sound ? 'on' : 'off'} · ${SET.lefty ? 'Left' : 'Right'}-handed · Daily reminder</i></span><em>›</em></button>
      ${promoStrip()}
      <details class="how"><summary>How to play</summary><ol>
        <li><b>Drag back</b> from anywhere on the course, like a slingshot. Release to swing.</li>
        <li><b>Over 90% power</b> goes further but can spray. Watch the wind arrow.</li>
        <li><b>Rough and bunkers</b> cost distance (hybrids cope best in the rough, sand wedges in the sand). Water and out of bounds cost a stroke.</li>
        <li><b>Caddie cards</b> are one-use. Tap one to play it.</li>
        <li><b>Finish under par</b> to unlock Hole 10: one blind shot at a 1 in 10,000 hole in one.</li>
      </ol></details>`);
    $$('.mode').forEach(b => b.onclick = () => {
      const m = b.dataset.m;
      if (m === 'solo' && !store.get('wildnine-tut') && !(store.get('wildnine-stats') || {}).rounds) {
        overlay(`<div class="kicker">First time here?</div><h2>Learn it in one hole</h2><p class="lede">A 60-second practice hole with a caddie in your ear. Nothing counts.</p>
          <button class="mode hero" id="tutGo"><b>Show me</b><span>One short par 3</span></button><button class="ghost" id="tutSkip">I know golf games: just play</button>`);
        $('#tutGo').onclick = once(() => startLesson(showTitle));
        $('#tutSkip').onclick = once(() => { store.set('wildnine-tut', 1); startOfficial(!!b.dataset.practice); });
        return;
      }
      const official = m === 'solo' && !b.dataset.practice;
      SETUP = { mode: m, official, day: dayNo, seed: official ? ymd : m === 'solo' ? Math.floor(Math.random() * 1e9) : ymd + 7, players: [], i: 0 };
      setupPlayer();
    });
    const go = { shop: () => showShop(showTitle), golfer: () => showGolfer(showTitle), ch: showChallenges, pp: () => showPassport(showTitle), se: () => showSeason(showTitle),
      mates: () => showMates(dayNo, showTitle), stats: () => showStats(showTitle), arch: showArchive, hof: showHof,
      how: () => { const d = $('details.how'); d.open = true; d.scrollIntoView({ behavior: 'smooth', block: 'center' }); }, set: () => showSettings(showTitle), week: () => showWeek(showTitle), groups: () => showGroups(showTitle) };
    $$('.tile, .shopcard, .setrow, .weekban').forEach(b => b.onclick = () => go[b.dataset.go]());
  }

  // a one-hole lesson for first-timers: play, don't read
  let LESSON_HOLE = null;
  function lessonHole() {
    if (LESSON_HOLE) return LESSON_HOLE;
    for (let sd = 9001; sd < 9400; sd++) {
      const c = E.makeCourse(sd), h = c.holes.find(x => x.par === 3 && x.mod === 'classic' && !x.water.length && x.length < 165 && x.length > 120);
      if (h) { LESSON_HOLE = { seed: sd, num: h.num }; break; }
    }
    return LESSON_HOLE || { seed: 9001, num: 1 };
  }
  function startLesson(back) {
    const L = lessonHole();
    S = null;
    newGame({ mode: 'solo', official: false, lesson: true, back, day: dayNo, seed: L.seed, players: [{ ...defaultPlayer(0), name: wallet().name || 'You' }], i: 0 });
  }
  const COACH = {
    tee: 'Drag back from anywhere on the course, like a slingshot, then let go. Aim at the flag.',
    aim: 'Further back = more power. The dotted line shows where it lands. Past 90% the ball can spray.',
    second: 'Good. The arrow by the wind speed shows the wind. Pick a club below: the game suggests one for the distance.',
    green: 'On the green. The arrows show the slope: the ball drifts the way they point. The gold line is your putt.',
    holed: ''
  };
  function coachTick() {
    const el = $('#coach'); if (!el) return;
    if (!S || !S.cfg || !S.cfg.lesson || !S.cur || S.holeEnded) { el.classList.remove('show'); return; }
    const sd = side(), lie = E.terrainAt(hole(), sd.ball);
    const k = lie === 'green' ? 'green' : S.aim ? 'aim' : sd.strokes === 0 ? 'tee' : 'second';
    if (el.dataset.k !== k) { el.dataset.k = k; el.innerHTML = `<b>Lesson</b>${esc(COACH[k])}`; }
    el.classList.add('show');
  }
  function lessonDone() {
    const sd = S.sides[0], h = hole();
    store.set('wildnine-tut', 1);
    const back = S.cfg.back;
    overlay(`<div class="kicker">Lesson complete</div><h2>${esc(E.scoreName(sd.scores[0], h.par))}. You're ready.</h2>
      <p class="lede">That's the whole game: drag, aim, read the green. Today's nine has doglegs, water, wild twists and caddie cards to draft after holes 3 and 6.</p>
      <button class="mode hero" id="lsGo"><b>Play today's nine</b><span>${esc(E.courseName(ymd))}</span></button>
      <button class="ghost" id="lsBack">Back to the clubhouse</button>`);
    $('#lsGo').onclick = once(() => { S = null; startOfficial(); });
    $('#lsBack').onclick = once(() => { S = null; (back || showTitle)(); });
  }
  function startOfficial(practice) {
    SETUP = { mode: 'solo', official: !practice, day: dayNo, seed: practice ? Math.floor(Math.random() * 1e9) : ymd, players: [], i: 0 };
    setupPlayer();
  }

  // Shop this look: every real item behind your golfer's outfit, with today's lowest price. Only when you open it.
  function lookPanel(w) {
    const rows = SLOTS.map(s => ITEM[w.eq[s.k]]).filter(it => it && it.link && !it.game);
    if (!rows.length) return '';
    const total = rows.reduce((a, it) => { const p = it.p && SHOP_P[it.p]; return a + (p && p.from ? p.from : 0); }, 0);
    return `<details class="lookp"><summary>Shop this look <small>${rows.length} real item${rows.length > 1 ? 's' : ''}${total ? `, from ${money(total)} in total today` : ''}</small></summary>
      <div class="lookl">${rows.map(it => `<div class="lookr">${swatch(it, w)}<span><b>${esc(it.name)}</b>${priceLine(it)}</span></div>`).join('')}</div>
      <p class="fine">Links go to GolfPrice AI's comparison pages. We may earn a commission if you buy (ad: affiliate links). Prices change; check before you buy.</p></details>`;
  }
  function wireLook() { /* links open in a new tab; nothing else to wire */ }
  // Assemble Your Arsenal: if you've built your real bag on the site, the game can fill in the same models
  function arsenalModels() {
    let st = null; try { st = JSON.parse(localStorage.getItem('golfpriceai-bag-builder') || 'null'); } catch (e) { /* no storage */ }
    if (!st || !Array.isArray(st.clubIds) || !st.clubIds.length) return null;
    const out = {}, generic = new Set(['golf', 'driver', 'drivers', 'fairway', 'woods', 'wood', 'hybrid', 'hybrids', 'irons', 'iron', 'wedge', 'wedges', 'putter', 'steel', 'graphite', 'mens', 'men', 's']);
    for (const id of st.clubIds.concat(st.bagId ? [st.bagId] : [])) {
      const cat = String(id).split('-')[0], toks = new Set(String(id).split('-'));
      const list = KIT[cat] || []; let best = null, bestN = 0;
      for (const m of list) { const mt = m.s.split('-').filter(t => !generic.has(t)); if (mt.length && mt.every(t => toks.has(t)) && mt.length > bestN) { best = m; bestN = mt.length; } }
      if (best && !out[cat]) out[cat] = best.s;
    }
    return Object.keys(out).length ? out : null;
  }

  function showSettings(back) {
    const row = (k, t, d) => `<button class="tog ${SET[k] ? 'on' : ''}" data-k="${k}"><span><b>${t}</b><i>${d}</i></span><em>${SET[k] ? 'On' : 'Off'}</em></button>`;
    const rem = store.get('wildnine-remind');
    overlay(`<div class="kicker">Wild Nine</div><h2>Settings</h2>
      <div class="togs">
        ${row('sound', 'Sound', 'Strikes, splashes and the rattle of the cup.')}
        ${row('haptics', 'Vibration', 'A little buzz on contact and when you hole out.')}
        ${row('lefty', 'Left-handed', 'Draw curves right and fade curves left, like your real swing.')}
        ${row('cb', 'High-contrast greens', 'Stronger slope shading and outlined arrows. Easier for colour-blind players and bright sun.')}
      </div>
      <div class="sect">Daily reminder</div>
      <p class="fine" style="text-align:left">Off unless you set it. Your own calendar reminds you, not us: delete the event and it stops. It never mentions your streak.</p>
      <div class="remind"><input type="time" id="remT" value="${rem || '08:00'}"><button class="primary" id="remGo">Add to my calendar</button></div>
      <p class="fine" id="remMsg"></p>
      <button class="ghost" id="lesson">Replay the one-hole lesson</button>
      <button class="ghost" id="setBack">Back</button>`);
    $$('.tog').forEach(b => b.onclick = () => { SET[b.dataset.k] = !SET[b.dataset.k]; saveSet(); unlockAudio(); if (b.dataset.k === 'sound' && SET.sound) sfx('birdie'); if (b.dataset.k === 'haptics') buzz(30); showSettings(back); });
    $('#remGo').onclick = async () => { const tm = $('#remT').value || '08:00'; store.set('wildnine-remind', tm); const ok = await saveFile('wild-nine-daily.ics', icsFor(tm), 'text/calendar'); $('#remMsg').textContent = ok ? 'Done: open the file and your calendar adds a daily reminder at ' + tm + '.' : 'Calendar files can\'t be saved from this preview. On golfpriceai.com this button adds it straight to your calendar.'; };
    $('#lesson').onclick = () => startLesson(back);
    $('#setBack').onclick = back || showTitle;
  }
  function icsFor(tm) {
    const [hh, mm] = tm.split(':'), d = new Date(), pad = n => String(n).padStart(2, '0');
    const day = `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}`, stamp = new Date().toISOString().replace(/[-:]/g, '').slice(0, 15) + 'Z';
    return ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//GolfPrice AI//Wild Nine//EN', 'BEGIN:VEVENT', 'UID:wild-nine-daily@golfpriceai.com', 'DTSTAMP:' + stamp,
      `DTSTART:${day}T${pad(hh)}${pad(mm)}00`, 'DURATION:PT10M', 'RRULE:FREQ=DAILY', 'SUMMARY:Wild Nine: today\'s course is up',
      'DESCRIPTION:A new nine every day. golfpriceai.com/play/wild-nine', 'URL:https://golfpriceai.com/play/wild-nine',
      'BEGIN:VALARM', 'ACTION:DISPLAY', 'DESCRIPTION:Wild Nine: today\'s course is up', 'TRIGGER:PT0M', 'END:VALARM', 'END:VEVENT', 'END:VCALENDAR'].join('\r\n');
  }
  // one way to hand the viewer a file: the artifact viewer's save prompt when there is one, a normal download otherwise
  async function saveFile(name, data, type) {
    const blob = data instanceof Blob ? data : new Blob([data], { type: type || 'application/octet-stream' });
    const dl = window.claude && window.claude.use ? await window.claude.use('downloads') : null;
    if (dl) { try { await dl.save({ filename: name, data: blob }); return true; } catch (e) { return e && e.code === 'declined' ? true : false; } }
    try { const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click(); a.remove(); return true; } catch (e) { return false; }
  }

  function showChallenges() {
    const done = store.get('wildnine-ch-' + ymd);
    const res = challengesFor(ymd).map((c, i) => ({ ...c, done: !!(done && done[i]) }));
    overlay(`<div class="kicker">Today's challenges · #${dayNo}</div><h2>Three to try</h2>
      <p class="fine">The same three for everyone, on today's course. 2 Birdies each, plus 3 more for all three. They count on your first round of the day.</p>
      ${challengeList(res)}
      <button class="primary" id="chPlay">${done ? 'Back' : "Play today's course"}</button>`);
    $('#chPlay').onclick = () => { if (done) return showTitle(); SETUP = { mode: 'solo', official: true, day: dayNo, seed: ymd, players: [], i: 0 }; setupPlayer(); };
  }

  function startArchived(n) {
    const seed = seedFor(n);
    SETUP = { mode: 'solo', official: n === dayNo && !store.get('wildnine-' + ymd), day: n, seed, players: [], i: 0 };
    setupPlayer();
  }

  function showArchive() {
    const favs = store.get('wildnine-favs') || [];
    const rows = [];
    for (let n = dayNo; n >= 1; n--) {
      const seed = seedFor(n), rec = store.get('wildnine-' + seed), c = E.makeCourse(seed);
      rows.push(`<div class="arow"><button class="ago" data-n="${n}"><b>#${n} · ${esc(c.name)}</b><span>${dateLabel(n)} · Par ${c.par}${rec ? ` · You: ${rec.tot} (${fmtPar(rec.tp)})` : ''}</span></button><button class="star ${favs.includes(n) ? 'on' : ''}" data-n="${n}" aria-label="Favourite">★</button></div>`);
    }
    const favRows = favs.length ? `<div class="sect">Your favourites</div>${favs.map(n => `<button class="ago chip2" data-n="${n}">#${n} ${esc(E.courseName(seedFor(n)))}</button>`).join('')}` : '';
    overlay(`<div class="kicker">The archive</div><h2>Past courses</h2>
      <p class="fine">Replay any course from the archive. Only today's course counts for the daily card; past ones are for fun and practice. Tip: share a course with a mate using its link, like golfpriceai.com/play/wild-nine#course-12.</p>
      ${favRows}<div class="sect">Every course</div><div class="alist">${rows.join('')}</div>
      <button class="ghost" id="back">Back</button>`);
    $$('.ago').forEach(b => b.onclick = () => startArchived(+b.dataset.n));
    $$('.star').forEach(b => b.onclick = () => {
      const n = +b.dataset.n, f = store.get('wildnine-favs') || [];
      const i = f.indexOf(n); if (i >= 0) f.splice(i, 1); else f.push(n);
      store.set('wildnine-favs', f.sort((a, b2) => b2 - a)); showArchive();
    });
    $('#back').onclick = showTitle;
  }

  function showHof() {
    const list = store.get('wildnine-hof') || [];
    const near = store.get('wildnine-ntp') || [];
    overlay(`<div class="kicker">Wild Nine</div><h2>Hall of Fame</h2>
      <p class="fine">Hole 10 aces, kept forever. In this prototype the Hall of Fame lives on this phone; on the site it becomes one national wall, with your society's aces on your society page.</p>
      ${list.length ? `<ol class="hof">${list.map(e => `<li><b>${esc(e.name)}</b><span>#${e.day} ${esc(e.course)} · ${esc(e.date)} · Certificate ${esc(e.cert)}</span></li>`).join('')}</ol>` : '<div class="done">No aces yet. The odds are 1 in 10,000 for a perfect strike. Somebody has to be first.</div>'}
      <div class="sect">Your nearest the pin on Hole 10</div>
      ${near.length ? `<ol class="hof">${near.slice(0, 5).map(e => `<li><b>${esc(e.txt)}</b><span>#${e.day} ${esc(e.course)}</span></li>`).join('')}</ol>` : '<p class="fine">Beat par to unlock Hole 10.</p>'}
      <button class="ghost" id="back">Back</button>`);
    $('#back').onclick = showTitle;
  }

  // ---------- scorecard ----------
  function scoreMark(s, par) {
    const d = s - par;
    return d <= -2 ? 'm-eagle' : d === -1 ? 'm-birdie' : d === 0 ? 'm-par' : d === 1 ? 'm-bogey' : 'm-double';
  }
  function scorecardHtml() {
    const c = S.course, holes = c.holes;
    const yards = holes.reduce((a, h) => a + h.length, 0);
    const rows = S.mode === 'match' ? S.players.map((P, i) => ({ name: P.name, scores: S.sides[i].scores })) :
      [{ name: S.mode === 'solo' ? (wallet().name || S.players[0].name) : S.players.map(p => p.name).join(' & '), scores: S.sides[0].scores }];
    const label = S.cfg.official ? `Wild Nine #${S.cfg.day || dayNo}` : S.mode === 'solo' ? `Wild Nine #${S.cfg.day || dayNo} · practice` : `Wild Nine · ${MODES[S.mode].name}`;
    return `<div class="card-sc ${look(null, 'card').theme || ''}">
      <div class="sc-head"><div class="sc-crest">${esc(c.name.split(' ').filter(w => /^[A-Z]/.test(w)).map(w => w[0]).join('').slice(0, 3))}</div>
        <div><div class="sc-club">${esc(c.name)}</div><div class="sc-sub">${label} · ${dateLabel(S.cfg.day || dayNo)}</div></div></div>
      <table class="sc2">
        <tr class="h"><th>Hole</th>${holes.map(h => `<td>${h.num}</td>`).join('')}<td class="t">Out</td></tr>
        <tr class="y"><th>Yards</th>${holes.map(h => `<td>${h.length}</td>`).join('')}<td class="t">${yards}</td></tr>
        <tr class="p"><th>Par</th>${holes.map(h => `<td>${h.par}</td>`).join('')}<td class="t">${c.par}</td></tr>
        ${rows.map(r => `<tr class="s"><th>${esc(r.name)}</th>${holes.map((h, i) => r.scores[i] == null ? '<td>–</td>' : `<td><span class="${scoreMark(r.scores[i], h.par)}">${r.scores[i] >= 10 && S.mode === 'match' ? '–' : r.scores[i]}</span></td>`).join('')}<td class="t">${S.mode === 'match' ? '' : r.scores.reduce((a, b) => a + b, 0)}</td></tr>`).join('')}
      </table>
      <div class="sc-names">${holes.map(h => `<span>${h.num}. ${esc(h.name)}</span>`).join('')}</div>
      ${S.tenthTxt ? `<div class="sc-ten">Hole 10, Blind Faith: <b>${esc(S.tenthTxt)}</b></div>` : ''}
      <div class="sc-foot"><span>Marker's signature</span><span>Player's signature</span></div>
      <div class="sc-ad"><b><span class="g1">Golf</span><span class="g2">Price</span><span class="g1"> AI</span></b><span>Full Swing. Not full price.</span></div>
    </div>`;
  }


  // ---------- sharing: every platform, plus the phone's own share sheet ----------
  function shareBar(id, label) {
    return `<div class="shareb" id="${id}"><div class="sb-k">${label || 'Share it'}</div>
      ${navigator.share ? '<button class="sb-main" data-sh="native">Share to Instagram, TikTok and more</button>' : ''}
      <div class="sb-row">
        <a data-sh="wa" class="sb wa" target="_blank" rel="noopener">WhatsApp</a>
        <a data-sh="fb" class="sb fb" target="_blank" rel="noopener">Facebook</a>
        <a data-sh="x" class="sb x" target="_blank" rel="noopener">X</a>
        <a data-sh="th" class="sb th" target="_blank" rel="noopener">Threads</a>
        <a data-sh="mail" class="sb ml">Email</a>
        <button data-sh="img" class="sb im">Save image</button>
        <button data-sh="copy" class="sb cp">Copy</button>
      </div><div class="sb-note" hidden></div></div>`;
  }
  function wireShare(id, o) {
    const root = $('#' + id); if (!root) return;
    const q = k => root.querySelector(`[data-sh="${k}"]`), note = t => { const n = root.querySelector('.sb-note'); n.hidden = false; n.textContent = t; };
    const url = 'https://' + o.url.replace(/^https?:\/\//, ''), text = o.text, both = text + (text.includes(o.url) ? '' : ' ' + url);
    q('wa').href = 'https://wa.me/?text=' + encodeURIComponent(both);
    q('fb').href = 'https://www.facebook.com/sharer/sharer.php?u=' + encodeURIComponent(url);
    q('x').href = 'https://twitter.com/intent/tweet?text=' + encodeURIComponent(o.short || text.split('\n')[0]) + '&url=' + encodeURIComponent(url);
    q('th').href = 'https://www.threads.net/intent/post?text=' + encodeURIComponent(both);
    q('mail').href = 'mailto:?subject=' + encodeURIComponent(o.subject || 'Wild Nine') + '&body=' + encodeURIComponent(both);
    let png = null; const getPng = async () => png || (png = o.image ? await o.image() : null);
    if (q('native')) q('native').onclick = async () => {
      try {
        const p = await getPng(); let files;
        if (p) { const blob = await (await fetch(p)).blob(); const f = new File([blob], (o.fname || 'wild-nine') + '.png', { type: 'image/png' }); if (navigator.canShare && navigator.canShare({ files: [f] })) files = [f]; }
        await navigator.share(files ? { files, text: both } : { text, url });
      } catch (e) { if (e && e.name !== 'AbortError') note('Sharing was blocked here. Use Save image, then post it from the app.'); }
    };
    q('img').onclick = async () => {
      const p = await getPng(); if (!p) { note('Could not make the image here: take a screenshot instead.'); return; }
      const blob = await (await fetch(p)).blob(), fname = (o.fname || 'wild-nine') + '.png';
      const dl = window.claude && window.claude.use ? await window.claude.use('downloads') : null;
      if (dl) { try { await dl.save({ filename: fname, data: blob }); } catch (e) { if (e && e.code === 'declined') return; note('Saving is not available here: take a screenshot instead.'); return; } }
      else { const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = fname; document.body.appendChild(a); a.click(); a.remove(); }
      note('Saved. For Instagram or TikTok: open the app, add it to your story or post, and paste the link.');
    };
    if (!o.image) q('img').remove();
    q('copy').onclick = async () => { try { await navigator.clipboard.writeText(both); q('copy').textContent = 'Copied'; } catch (e) { note(both); } };
  }
  // the round as a picture: sized for an Instagram post (4:5), branded top and bottom
  function roundCardSvg() {
    const c = S.course, holes = c.holes, day = S.cfg.day || dayNo, w = wallet();
    const rows = S.mode === 'match' ? S.players.map((P, i) => ({ name: P.name, scores: S.sides[i].scores })) :
      [{ name: S.mode === 'solo' ? (w.name || S.players[0].name) : S.players.map(p => p.name).join(' & '), scores: S.sides[0].scores }];
    const sd = S.sides[0], tot = sd.scores.reduce((a, b) => a + b, 0), tp = toPar(sd);
    let big = `${tot}`, sub = fmtPar(tp);
    if (S.mode === 'match') { const u = S.match.up, left = 9 - S.match.holes.length; big = !u ? 'Halved' : `${Math.abs(u)}${left > 0 ? '&' + left : ' UP'}`; sub = !u ? 'All square' : `${S.players[u > 0 ? 0 : 1].name} wins`; }
    const cell = (s, par, x, y) => {
      if (s == null) return `<text x="${x}" y="${y + 5}" text-anchor="middle" font-size="14" fill="#fff" opacity=".4">–</text>`;
      const d = s - par, t = `<text x="${x}" y="${y + 5}" text-anchor="middle" font-size="15" font-weight="800" fill="#fff">${s}</text>`;
      if (d <= -2) return `<circle cx="${x}" cy="${y}" r="12" fill="none" stroke="#e3b23c" stroke-width="1.6"/><circle cx="${x}" cy="${y}" r="9" fill="none" stroke="#e3b23c" stroke-width="1.6"/>` + t;
      if (d === -1) return `<circle cx="${x}" cy="${y}" r="11" fill="none" stroke="#e3b23c" stroke-width="2"/>` + t;
      if (d === 1) return `<rect x="${x - 10}" y="${y - 10}" width="20" height="20" fill="none" stroke="rgba(255,255,255,.55)" stroke-width="1.5"/>` + t;
      if (d >= 2) return `<rect x="${x - 11}" y="${y - 11}" width="22" height="22" fill="none" stroke="rgba(255,255,255,.55)" stroke-width="1.5"/><rect x="${x - 8}" y="${y - 8}" width="16" height="16" fill="none" stroke="rgba(255,255,255,.55)" stroke-width="1.5"/>` + t;
      return t;
    };
    const gx = i => 46 + i * 33.5;
    const grid = rows.map((r, ri) => {
      const y = 300 + ri * 36;
      return `${rows.length > 1 ? `<text x="20" y="${y - 16}" font-size="9" fill="#fff" opacity=".7">${esc(r.name)}</text>` : ''}${holes.map((h, i) => cell(r.scores[i], h.par, gx(i), y)).join('')}`;
    }).join('');
    const g = golferSvg(w, 120).replace('<svg ', '<svg x="222" y="96" ');
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 450" font-family="system-ui,-apple-system,Segoe UI,sans-serif">
      <defs><linearGradient id="rg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0f3b23"/><stop offset="1" stop-color="#226f40"/></linearGradient>
        <pattern id="mw" width="24" height="24" patternUnits="userSpaceOnUse" patternTransform="rotate(35)"><rect width="12" height="24" fill="rgba(255,255,255,.035)"/></pattern></defs>
      <rect width="360" height="450" fill="url(#rg)"/><rect width="360" height="450" fill="url(#mw)"/>
      <text x="24" y="44" font-size="11" font-weight="800" letter-spacing="2.2" fill="#e3b23c">WILD NINE #${day}${c.major ? ' · SUNDAY MAJOR' : ''}</text>
      <text x="24" y="74" font-family="Georgia,serif" font-size="${Math.min(25, Math.floor(312 / (c.name.length * 0.6)))}" font-weight="700" fill="#fff"${c.name.length * 0.6 * 14 > 312 ? ' textLength="312" lengthAdjust="spacingAndGlyphs"' : ''}>${esc(c.name)}</text>
      <text x="24" y="94" font-size="11" fill="#fff" opacity=".7">${esc(dateLabel(day))} · ${esc(S.mode === 'solo' ? (S.cfg.official ? 'Solo' : 'Practice') : MODES[S.mode].name)} · Par ${c.par}</text>
      <text x="24" y="${S.mode === 'match' ? 168 : 182}" font-size="${S.mode === 'match' ? 44 : 78}" font-weight="900" fill="#fff">${esc(big)}</text>
      <text x="26" y="214" font-size="20" font-weight="800" fill="#e3b23c">${esc(sub)}</text>
      <text x="26" y="236" font-size="12" fill="#fff" opacity=".75">${esc(rows[0].name || '')}</text>
      ${g}
      <rect x="20" y="256" width="320" height="${36 * rows.length + 34}" rx="12" fill="rgba(0,0,0,.22)"/>
      ${holes.map((h, i) => `<text x="${gx(i)}" y="276" text-anchor="middle" font-size="9" fill="#fff" opacity=".6">${h.num} · P${h.par}</text>`).join('')}
      ${grid}
      ${S.mode !== 'match' ? (() => { const sc = sd.scores, n = f => sc.filter((s, i) => f(s - holes[i].par)).length; const parts = [[n(d => d <= -2), 'eagle'], [n(d => d === -1), 'birdie'], [n(d => d === 0), 'par'], [n(d => d >= 1), 'bogey']].filter(([k]) => k).map(([k, l]) => `${k} ${l}${k > 1 ? 's' : ''}`); return `<text x="180" y="${S.tenthTxt ? 362 : 352}" text-anchor="middle" font-size="12" font-weight="700" fill="#fff" opacity=".85">${parts.join('  ·  ')}</text>`; })() : ''}
      ${S.tenthTxt ? `<text x="180" y="${306 + 36 * rows.length}" text-anchor="middle" font-size="11" fill="#e3b23c" font-weight="700">Hole 10: ${esc(S.tenthTxt)}</text>` : ''}
      <path d="M9 380H351V425A16 16 0 0 1 335 441H25A16 16 0 0 1 9 425Z" fill="#0b2516"/><rect x="9" y="380" width="342" height="2" fill="#e3b23c"/>
      <text x="24" y="408" font-size="19" font-weight="900"><tspan fill="#fff">Golf</tspan><tspan fill="#3fae29">Price</tspan><tspan fill="#fff"> AI</tspan></text>
      <text x="24" y="426" font-family="Georgia,serif" font-style="italic" font-size="11" fill="#fff" opacity=".75">Full Swing. Not full price.</text>
      <text x="336" y="406" text-anchor="end" font-size="12" font-weight="800" fill="#e3b23c">Can you beat it?</text>
      <text x="336" y="424" text-anchor="end" font-size="11" fill="#fff">golfpriceai.com/play/wild-nine</text>
      <rect x="9" y="9" width="342" height="432" rx="16" fill="none" stroke="#e3b23c" stroke-width="2"/><!-- frame drawn last, so the footer sits inside its rounded corners -->
      </svg>`;
  }


  // ---- shot of the day: each swing is filmed, only the best one is kept ----
  let REC = null;
  const CLIP_MIME = (() => { try { if (!window.MediaRecorder || !HTMLCanvasElement.prototype.captureStream) return null; return ['video/mp4;codecs=avc3', 'video/mp4', 'video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm'].find(t => MediaRecorder.isTypeSupported(t)) || null; } catch (e) { return null; } })();
  function clipStart(sh) {
    if (!CLIP_MIME || !S || S.mode !== 'solo' || S.cfg.lesson || S.bonus || REC) return;
    try {
      const stream = cv.captureStream(30), mr = new MediaRecorder(stream, { mimeType: CLIP_MIME, videoBitsPerSecond: 2500000 }), parts = [];
      mr.ondataavailable = e => { if (e.data && e.data.size) parts.push(e.data); };
      REC = { mr, parts, sh, from: { ...sh.from }, hole: S.h, strokes: side().strokes };
      mr.start();
    } catch (e) { REC = null; }
  }
  function clipScore(r, sh) {
    const h = S.course.holes[r.hole], d = E.dist(r.from, h.cup);
    if (sh.result === 'holed') return 100 + d * (sh.club === 'putter' ? 2 : 3) + (r.strokes === 0 ? 400 : 0);
    if (sh.result === 'water' || sh.result === 'ob') return 0;
    const left = E.dist(sh.end, h.cup);
    if (sh.club !== 'putter' && left < 4 && d > 60) return 60 + d / 4;
    if ((sh.club === 'driver' || sh.club === 'w3') && sh.finish === 'fairway') return (sh.carry || 0) / 8;
    return 0;
  }
  function clipStop(sh) {
    const r = REC; if (!r || r.sh !== sh || r.stopping) return;
    r.stopping = true;
    const score = clipScore(r, sh), h = S.course.holes[r.hole], d = Math.round(E.dist(r.from, h.cup));
    const label = sh.result === 'holed' ? (r.strokes === 0 ? `Hole in one, hole ${h.num}` : sh.club === 'putter' ? `${d}-yard putt to finish hole ${h.num}` : `Holed out from ${d} yards, hole ${h.num}`)
      : E.dist(sh.end, h.cup) < 4 ? `Stiff from ${d} yards, hole ${h.num}` : `${Math.round(sh.carry || d)}-yard drive, hole ${h.num}`;
    S.clipCap = sh.result === 'holed' ? (r.strokes === 0 ? 'HOLE IN ONE' : 'IN THE HOLE') : null;
    setTimeout(() => {
      try {
        r.mr.onstop = () => {
          REC = null; S && (S.clipCap = null);
          if (!S || score <= 0 || (S.clip && S.clip.score >= score)) return;
          S.clip = { blob: new Blob(r.parts, { type: CLIP_MIME.split(';')[0] }), score, label };
        };
        r.mr.stop();
      } catch (e) { REC = null; }
    }, 1100);
  }
  function drawClipCap() {
    if (!S.clipCap) return;
    const dpr = cv.width / cv.clientWidth;
    ctx.save(); ctx.font = `900 ${26 * dpr}px system-ui, sans-serif`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.lineWidth = 6 * dpr; ctx.strokeStyle = 'rgba(10,30,18,0.85)'; ctx.strokeText(S.clipCap, cv.width / 2, cv.height * 0.22);
    ctx.fillStyle = '#e3b23c'; ctx.fillText(S.clipCap, cv.width / 2, cv.height * 0.22); ctx.restore();
  }
  // tomorrow, stated plainly: no countdown
  function tomorrowLine() {
    const n = (S.cfg.day || dayNo) + 1; if (n !== dayNo + 1) return '';
    const c = E.makeCourse(seedFor(n)), twists = [...new Set(c.holes.map(h => h.mod).filter(m => m !== 'classic'))].slice(0, 2).map(m => E.MODS[m].name);
    return `<div class="tmrw"><b>Tomorrow, #${n}: ${esc(c.name)}</b><span>${c.major ? 'A Sunday Major. ' : ''}${twists.length ? 'Look out for ' + twists.join(' and ') + '.' : 'A classic nine.'}</span></div>`;
  }

  // ---------- end of round ----------
  function shareText() {
    const day = S.cfg.day || dayNo;
    const label = (FEST ? '\u{1F384} ' : '') + (S.cfg.official ? `Wild Nine #${day}` : S.mode === 'solo' ? `Wild Nine #${day} (practice)` : `Wild Nine #${day}, ${MODES[S.mode].name}`);
    const link = `golfpriceai.com/play/wild-nine#course-${day}`;
    const ten = S.tenthTxt ? `\nHole 10: ${S.tenthTxt}` : '';
    if (S.mode === 'match') {
      const u = S.match.up, left = 9 - S.match.holes.length;
      const res = !u ? 'Match halved' : `${S.players[u > 0 ? 0 : 1].name} beat ${S.players[u > 0 ? 1 : 0].name} ${Math.abs(u)}${left > 0 ? '&' + left : ' UP'}`;
      const grid = S.match.holes.map(r => r < 0 ? '\u{2B1C}' : r === 0 ? '\u{1F7E6}' : '\u{1F7E7}').join('');
      return `${label} · ${S.course.name}\n${res}\n${grid}\n${link}`;
    }
    const sd = S.sides[0], tot = sd.scores.reduce((a, b) => a + b, 0);
    const grid = sd.scores.map((s, i) => E.scoreEmoji(s, S.course.holes[i].par)).join('');
    const me = wallet().name;
    const team = S.mode === 'solo' ? (me ? me + ': ' : '') : `${S.players.map(p => p.name).join(' & ')}: `;
    const lnk = S.mode === 'solo' && sd.scores.length === 9 ? `golfpriceai.com/play/wild-nine#card-${cardCode()}` : link;
    const vs = S.rival ? `\nvs ${S.rival.name}'s ghost: ${S.rival.tot}` : '';
    return `${label}${S.course.major ? ' · Sunday Major' : ''} · ${S.course.name}\n${team}${tot} (${fmtPar(toPar(sd))})${vs}${ten}\n${grid}\n${lnk}`;
  }

  const CAT_SHOP = { driver: 'driver', wood: 'wood', hybrid: 'hybrid', irons: 'irons', wedge: 'wedge' };
  function clubOfDay(P) {
    const st = P.stats || {};
    const best = Object.entries(st).filter(([, v]) => v.n >= 2).sort((a, b) => b[1].good / b[1].n - a[1].good / a[1].n || b[1].n - a[1].n)[0];
    if (!best || !best[1].good) return '';
    const C = E.CLUBS[best[0]], list = KIT[C.cat] || [];
    const low = list.length ? Math.min(...list.map(m => m.p)) : null;
    const plural = { driver: 'Drivers', wood: 'Fairway woods', hybrid: 'Hybrids', irons: 'Iron sets', wedge: 'Wedges' }[C.cat];
    return `<p class="fine"><b>Club of the day${S.players.length > 1 ? ' for ' + esc(P.name) : ''}: ${C.name}.</b> ${best[1].good} of ${best[1].n} shots found the short grass.${low ? ` ${plural} from ${money(low)} today. <a href="${SITE}/shop.html?category=${CAT_SHOP[C.cat]}" target="_blank" rel="noopener">Compare prices</a>.` : ''}</p>`;
  }

  function bagPanel(P) {
    const rows = catsFor(P).map(cat => {
      const m = (KIT[cat] || []).find(x => x.s === P.models[cat]);
      if (!m) return '';
      return `<li><a href="${SITE}/prices/${m.s}/" target="_blank" rel="noopener"><b>${esc(m.n)}</b><span>${priceNote(m)}</span><i>Watch this price</i></a></li>`;
    }).filter(Boolean);
    let tot = 0, hi = 0;
    catsFor(P).forEach(cat => { const m = (KIT[cat] || []).find(x => x.s === P.models[cat]); if (m) { tot += m.p; hi += m.hi; } });
    const lost = P.lost ? `<p class="fine">${S.players.length > 1 ? esc(P.name) : 'You'} lost ${P.lost} ball${P.lost > 1 ? 's' : ''} today. The cheapest dozen we track is ${money(KIT._cheapBall || 5.98)}. <a href="${SITE}/shop.html?category=ball" target="_blank" rel="noopener">Restock here</a>.</p>` : '';
    const cod = clubOfDay(P);
    if (!rows.length) return cod + lost + `<p class="fine">Tip: set your real bag on the bag screen and we'll show what it costs today. It also saves to your Cheat Sheet, so gift buyers know exactly what you play.</p>`;
    const save = hi - tot >= 5 ? `, ${money(hi - tot)} less than its 90-day high` : '';
    return `<div class="bagbox"><div class="sect">${S.players.length > 1 ? esc(P.name) + "'s" : 'Your'} bag today: ${money(tot)}${save}</div><ul class="bag">${rows.join('')}</ul></div>${cod}${lost}`;
  }

  function endRound() {
    const sd0 = S.sides[0];
    let head, unlocked = false;
    if (S.mode === 'match') {
      const u = S.match.up, left = 9 - S.match.holes.length;
      head = !u ? 'Match halved' : `${esc(S.players[u > 0 ? 0 : 1].name)} wins ${Math.abs(u)}${left > 0 ? '&' + left : ' UP'}`;
    } else {
      const tot = sd0.scores.reduce((a, b) => a + b, 0), tp = toPar(sd0);
      head = `${tot} · ${fmtPar(tp)}`;
      if (S.cfg.official && !S.saved) {
        S.saved = true;
        store.set('wildnine-' + ymd, { scores: sd0.scores, tot, tp });
        bumpStreak();
      } else if (!S.cfg.official && !S.saved && S.mode === 'solo') {
        S.saved = true;
        const k = 'wildnine-' + S.cfg.seed, prev = store.get(k);
        if (S.cfg.day && (!prev || tot < prev.tot)) store.set(k, { scores: sd0.scores, tot, tp });
      }
      unlocked = S.mode === 'solo' && tp < 0 && !S.tenthTxt;
    }
    if (!S.award) S.award = awardRound();
    const aw = S.award;
    if (S.mode === 'solo' && !S.progressDone) {
      S.progressDone = true;
      const tot0 = sd0.scores.reduce((a, b) => a + b, 0), tp0 = toPar(sd0);
      S.ch = payChallenges();
      if (S.cfg.official) S.stampMsg = stampToday();
      addStats(tot0, tp0); saveGhost(tot0);
      if (S.cfg.official) postScoreToGroups(sd0);
    }
    const st = S.cfg.official ? streakNow() : 0;
    overlay(`<div class="kicker">${S.mode === 'match' ? 'Match play' : 'Your card'}${st > 1 ? ` · ${st}-day streak` : ''}</div><h2>${head}</h2>
      ${unlocked ? `<button class="gold" id="tenth"><b>Hole 10 unlocked</b><span>You beat par. One blind shot, a hidden gust, a 1 in 10,000 hole in one. Ace it for a clubhouse certificate.</span></button>` : ''}
      ${S.ch ? `<div class="sect">Today's challenges${S.ch.n ? ` <small>+${S.ch.n} Birdies</small>` : ''}</div>${challengeList(S.ch.res, true)}` : ''}
      ${S.stampMsg ? `<div class="done">${esc(S.stampMsg)}</div>` : S.cfg.official && S.mode === 'solo' ? '<p class="fine">Passport stamped for today.</p>' : ''}
      ${S.seasonGot && S.seasonGot.length ? `<div class="done">Season reward unlocked: <b>${S.seasonGot.map(esc).join(', ')}</b>. Wear it from the Pro Shop.</div>` : ''}
      ${aw && aw.n ? `<button class="birdies" id="toShop"><b>+${bz(aw.n)} Birdies</b><span>${aw.lines.map(esc).join(' · ')}</span><i>${wallet().bal} to spend in the Pro Shop</i></button>` : aw ? `<p class="fine">${esc(aw.lines.join(' '))}</p>` : ''}
      ${scorecardHtml()}
      ${S.rival ? `<div class="vsghost ${rivalLine().includes('ahead') ? 'won' : ''}"><b>${esc(rivalLine().includes('ahead') ? 'You beat ' + S.rival.name + "'s ghost" : rivalLine().includes('level') ? 'Level with ' + S.rival.name + "'s ghost" : S.rival.name + "'s ghost wins this time")}</b><span>You ${S.sides[0].scores.reduce((a, b) => a + b, 0)}, ${esc(S.rival.name)} ${S.rival.tot}</span></div>` : ''}
      ${S.cfg.official && S.mode === 'solo' ? (() => { const idx = wildIndex(), tot = S.sides[0].scores.reduce((a, b) => a + b, 0); return `<div class="lgbox"><b>Today's course league</b><span>${idx == null ? 'Your Wild Nine Index starts after 3 official rounds.' : `Index ${fmtIdx(idx)} · net ${tot - Math.round(idx)}`}</span><div class="lk-row"><button class="lk" id="lgPost">Post my score as ${esc(myNick() || 'me')}</button><button class="lk" id="lgView">See the league</button></div></div>`; })() : ''}
      ${tomorrowLine()}
      <div class="roundimg" id="roundImg"></div>
      ${shareBar('shRound', 'Share your round')}
      ${S.clip ? `<div class="clipbox"><div class="sb-k">Your shot of the day</div><video id="clipV" autoplay loop muted playsinline></video><b>${esc(S.clip.label)}</b>
        <div class="sb-row">${navigator.share ? '<button class="sb im" id="clipShare">Share the clip</button>' : ''}<button class="sb cp" id="clipSave">Save the clip</button></div><div class="sb-note" id="clipNote" hidden></div></div>` : ''}
      ${ghostCode() ? shareBar('shGhost', 'Challenge a mate: send your ghost') : ''}
      <pre id="share">${esc(shareText())}</pre>
      <button class="ghost" id="copy">Copy the text version</button>
      ${S.players.map(bagPanel).join('')}
      ${promoStrip()}
      ${endNav()}
      <button class="ghost" id="again">Back to the Wild Nine menu</button>`);
    $('#copy').onclick = async () => {
      try { await navigator.clipboard.writeText(shareText()); $('#copy').textContent = 'Copied. Paste it in the group chat'; }
      catch (e) { const r = document.createRange(); r.selectNodeContents($('#share')); const sel = getSelection(); sel.removeAllRanges(); sel.addRange(r); $('#copy').textContent = 'Selected. Copy it from the box'; }
    };
    { const svg = roundCardSvg(); svgToPng(svg, 1080, 1350).then(p => { if ($('#roundImg')) $('#roundImg').innerHTML = p ? `<img src="${p}" alt="Wild Nine round card">` : svg; });
      const st = shareText(), lnk = (st.match(/golfpriceai\.com\S*/) || ['golfpriceai.com/play/wild-nine'])[0];
      wireShare('shRound', { text: st.replace(lnk, '').trim(), short: st.split('\n').slice(0, 2).join(' · '), url: lnk, subject: 'My Wild Nine round', fname: `wild-nine-${S.cfg.day || dayNo}`, image: () => svgToPng(svg, 1080, 1350) }); }
    if (S.clip && $('#clipV')) {
      const ext = S.clip.blob.type.includes('mp4') ? 'mp4' : 'webm', fname = `wild-nine-shot-of-the-day.${ext}`;
      $('#clipV').src = URL.createObjectURL(S.clip.blob);
      $('#clipSave').onclick = async () => { const ok = await saveFile(fname, S.clip.blob); const n = $('#clipNote'); n.hidden = false; n.textContent = ok ? 'Saved. Post it to Instagram, TikTok or your group chat from your phone.' : 'Saving is not available here.'; };
      if ($('#clipShare')) $('#clipShare').onclick = async () => { try { const f = new File([S.clip.blob], fname, { type: S.clip.blob.type }); if (navigator.canShare && !navigator.canShare({ files: [f] })) throw new Error('no files'); await navigator.share({ files: [f], text: `${S.clip.label} on Wild Nine. golfpriceai.com/play/wild-nine` }); } catch (e) { if (!e || e.name !== 'AbortError') { const n = $('#clipNote'); n.hidden = false; n.textContent = 'Your phone would not share the video directly: use Save the clip, then post it.'; } } };
    }
    { const gc = ghostCode(); if (gc) { const sd0 = S.sides[0], tot = sd0.scores.reduce((a, b) => a + b, 0); wireShare('shGhost', { text: `I shot ${tot} (${fmtPar(toPar(sd0))}) on ${S.course.name}. My ghost is waiting for you: beat it if you can.`, short: `Beat my ghost on Wild Nine: I shot ${tot} at ${S.course.name}`, url: `golfpriceai.com/play/wild-nine#ghost-${gc}`, subject: 'Beat my Wild Nine ghost' }); } }
    if ($('#lgPost')) $('#lgPost').onclick = once(async () => { if (!LIVE) { toastTop('Course leagues go live on golfpriceai.com.'); return; } const r = await postToLeague(S.sides[0]); toastTop(r && r.ok ? (r.first ? 'Posted to today\'s league.' : 'Only your first round today counts, and it\'s already in.') : (r && r.error) || 'Could not post right now.'); });
    if ($('#lgView')) $('#lgView').onclick = () => { const back = () => showTitle(); showLeague(S.cfg.day || dayNo, back); };
    $('#again').onclick = showTitle;
    if ($('#tenth')) $('#tenth').onclick = once(startTenth);
    if ($('#toShop')) $('#toShop').onclick = () => showShop(endRound);
  }

  // ---------- Hole 10 ----------
  function startTenth() {
    S.bonus = true; S.revealed = false;
    S.tenth = E.makeTenth(S.cfg.seed); S.tenth.name = 'Blind Faith';
    const sd = S.sides[0];
    Object.assign(sd, { ball: { ...S.tenth.tee }, strokes: 0, swings: 0, done: false, holed: false, history: [], armed: {}, holeFlags: {} });
    S.cur = { side: 0, player: 0 }; S.last = { ...S.cur }; S.anim = null; S.busy = false;
    fitCamera(true);
    overlay(`<div class="kicker">Bonus hole</div><h2>Hole 10: Blind Faith</h2>
      <div class="big">Par 3 · ${S.tenth.length} yards · one shot</div>
      <div class="mod"><b>Hole in one or nothing</b><span>The green hides behind a hill: you can only see the top of the flag. It's soft, so the ball plugs where it lands. A swirling gust of up to 30 mph is decided at the moment you strike.</span></div>
      <div class="fine">A perfect strike holes out 1 time in 10,000. Everyone else gets their nearest-the-pin distance for the group chat.</div>
      <button class="primary" id="go10">Step up</button>`);
    $('#go10').onclick = once(() => { closeOverlay(); S.club = E.suggestClub(S.tenth, S.sides[0].ball, player().bag, player().kit); renderHud(); });
  }

  function feetText(yds) {
    const ft = yds * 3;
    if (ft < 30) { const f = Math.floor(ft), i = Math.round((ft - f) * 12); return `${f} ft ${i} in`; }
    return `${Math.round(yds)} yds`;
  }

  function tenthResult(sh) {
    S.anim0 = S.anim; S.anim = null; S.busy = true; S.revealed = true;
    const h = S.tenth, ace = sh.result === 'holed';
    Object.assign(S.sides[0], { ball: { ...sh.end }, done: true });
    const yds = ace ? 0 : E.dist(sh.end, h.cup);
    const onGreen = !ace && E.terrainAt(h, sh.end) === 'green';
    S.tenthTxt = ace ? 'HOLE IN ONE' : feetText(yds) + ' from the cup';
    if (S.cfg.official) { const rec = store.get('wildnine-' + ymd) || {}; rec.tenth = S.tenthTxt; store.set('wildnine-' + ymd, rec); }
    if (ace) S.bonusNote = awardBonus(50, 'a Hole 10 ace');
    else if (onGreen) S.bonusNote = awardBonus(1, 'finding the hidden green');
    if (S.bonusNote) toastTop(S.bonusNote);
    if (!ace) {
      const near = store.get('wildnine-ntp') || [];
      near.push({ yds, txt: S.tenthTxt, day: S.cfg.day || dayNo, course: S.course.name });
      near.sort((a, b) => a.yds - b.yds); store.set('wildnine-ntp', near.slice(0, 20));
      fitCamera(false);
      if (S.anim0 && S.anim0.drama && S.anim0.drama.miss) { sfx('groan'); S.callout = { t: 'OHHH!', sub: feetText(yds) + ' away', lvl: 0, t0: performance.now() }; }
      setTimeout(() => {
        const close = yds * 3 < 10;
        overlay(`<div class="kicker">Hole 10 · Blind Faith</div><h2>${close ? 'So close!' : onGreen ? 'On the dance floor' : 'The hill wins'}</h2>
          <div class="big">${esc(S.tenthTxt)}${onGreen ? '' : ', just off the green'}</div>
          <div class="quip">${esc(pick(close ? ['The flag stick is still shaking.', 'You can hear the groans from the clubhouse.', 'Agonising. Absolutely agonising.'] : onGreen ? ['Not bad for a shot you never saw.', 'Nearest the pin? Post it and find out.'] : ['Blind Faith giveth, Blind Faith taketh away.', 'The gust had other ideas.']))}</div>
          <button class="primary" id="tenthDone">Back to my card</button>`);
        $('#tenthDone').onclick = once(() => { S.bonus = false; endRound(); });
      }, 900);
      return;
    }
    // the big one: the crowd goes up on the course first, then the certificate
    S.callout = { t: 'HOLE IN ONE', sub: 'Hole 10 · blind · 1 in 10,000', lvl: 4, t0: performance.now() };
    aceParty();
    setTimeout(celebrate, 3000);
  }

  // ---------- the celebration ----------
  let actx = null;
  function unlockAudio() { try { if (!actx) actx = new (window.AudioContext || window.webkitAudioContext)(); if (actx.state === 'suspended') actx.resume(); } catch (e) { actx = null; } }
  cv.addEventListener('pointerdown', unlockAudio);
  document.addEventListener('click', unlockAudio);
  // little synthesised sounds: no files to load, all made on the fly
  let noiseBuf = null;
  function noise(len) { if (!noiseBuf) { noiseBuf = actx.createBuffer(1, actx.sampleRate * 1.5, actx.sampleRate); const d = noiseBuf.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; } const s = actx.createBufferSource(); s.buffer = noiseBuf; return s; }
  function sfx(kind, k) {
    if (!SET.sound || !actx) return;
    try {
      const t = actx.currentTime + 0.01, out = actx.createGain(); out.connect(actx.destination);
      const tone = (f, at, len, type, vol, f2) => { const o = actx.createOscillator(), g = actx.createGain(); o.type = type || 'sine'; o.frequency.setValueAtTime(f, t + at); if (f2) o.frequency.exponentialRampToValueAtTime(f2, t + at + len); g.gain.setValueAtTime(0.0001, t + at); g.gain.exponentialRampToValueAtTime(vol, t + at + 0.008); g.gain.exponentialRampToValueAtTime(0.0001, t + at + len); o.connect(g); g.connect(out); o.start(t + at); o.stop(t + at + len + 0.05); };
      const hiss = (at, len, vol, freq, q, type) => { const s = noise(), f = actx.createBiquadFilter(), g = actx.createGain(); f.type = type || 'bandpass'; f.frequency.value = freq; f.Q.value = q || 1; g.gain.setValueAtTime(0.0001, t + at); g.gain.exponentialRampToValueAtTime(vol, t + at + len * 0.3); g.gain.exponentialRampToValueAtTime(0.0001, t + at + len); s.connect(f); f.connect(g); g.connect(out); s.start(t + at); s.stop(t + at + len + 0.05); };
      if (kind === 'swing') { hiss(0, 0.22, 0.25 * (0.4 + k), 900 + 1400 * k, 0.8); tone(1800, 0.2, 0.05, 'square', 0.12); tone(240, 0.2, 0.09, 'triangle', 0.25, 120); }
      else if (kind === 'putt') tone(700, 0, 0.07, 'triangle', 0.25, 500);
      else if (kind === 'land') hiss(0, 0.12, 0.12, 300, 0.7, 'lowpass');
      else if (kind === 'sand') hiss(0, 0.25, 0.2, 2500, 0.6);
      else if (kind === 'splash') { hiss(0, 0.5, 0.3, 700, 0.5, 'lowpass'); hiss(0.05, 0.35, 0.12, 2500, 1); }
      else if (kind === 'tree') { tone(180, 0, 0.12, 'square', 0.12, 90); hiss(0, 0.25, 0.1, 3000, 0.7); }
      else if (kind === 'cup') { [0, 0.07, 0.13, 0.18].forEach((a, i) => tone(1500 - i * 150, a, 0.06, 'triangle', 0.18 - i * 0.03)); tone(160, 0.22, 0.15, 'sine', 0.25); }
      else if (kind === 'birdie') [784, 988, 1175].forEach((f, i) => tone(f, i * 0.1, 0.25, 'triangle', 0.14));
      else if (kind === 'eagle') [523, 659, 784, 1047, 1319].forEach((f, i) => tone(f, i * 0.09, 0.3, 'triangle', 0.14));
      else if (kind === 'click') tone(1200, 0, 0.03, 'sine', 0.08);
      else if (kind === 'roar') { const L = k >= 3 ? 2.4 : 1.6; hiss(0, L, 0.22, 900, 0.4, 'lowpass'); hiss(0.1, L * 0.8, 0.08, 2200, 0.6); for (let i = 0; i < (k >= 3 ? 24 : 14); i++) hiss(0.15 + Math.random() * L * 0.7, 0.05, 0.12, 2400 + Math.random() * 1200, 2); }
      else if (kind === 'pop') { hiss(0, 0.25, 0.25, 500, 0.6, 'lowpass'); for (let i = 0; i < 10; i++) hiss(0.08 + Math.random() * 0.5, 0.03, 0.06, 3000 + Math.random() * 2000, 2); }
      else if (kind === 'slow') { tone(520, 0, 0.7, 'sine', 0.06, 130); hiss(0, 0.6, 0.06, 1200, 0.4, 'lowpass'); tone(65, 0.05, 1.2, 'sine', 0.12); }
      else if (kind === 'groan') { tone(240, 0, 0.9, 'sawtooth', 0.035, 150); hiss(0, 1.0, 0.14, 600, 0.5, 'lowpass'); }
      else if (kind === 'clap') { for (let i = 0; i < 9; i++) hiss(Math.random() * 0.7, 0.04, 0.1, 2600 + Math.random() * 900, 2); }
      // featured holes
      else if (kind === 'chuff') { hiss(0, 0.16, 0.09 * (k || 1), 520, 0.7, 'lowpass'); hiss(0.02, 0.12, 0.05 * (k || 1), 1800, 1.2); }
      else if (kind === 'organ') { tone(k, 0, 0.28, 'square', 0.018); tone(k * 2, 0, 0.22, 'triangle', 0.012); tone(k / 2, 0, 0.3, 'sine', 0.02); }
      else if (kind === 'rattle') { hiss(0, 0.07, 0.03 * (k || 1), 900, 3); tone(90, 0, 0.05, 'square', 0.012); }
      else if (kind === 'whee') { tone(500, 0, 1.1, 'sine', 0.05, 1400); tone(520, 0.05, 1.0, 'triangle', 0.03, 1500); hiss(0, 1.1, 0.05, 1800, 0.5); }
      else if (kind === 'bells') { for (const [f, at] of [[2093, 0], [2637, 0.07], [3136, 0.14], [2637, 0.21]]) tone(f, at, 0.25, 'triangle', 0.025 * (k || 1)); }
      else if (kind === 'clank') { tone(180, 0, 0.07, 'square', 0.03 * (k || 1), 120); hiss(0, 0.06, 0.03, 2500, 2); }
      else if (kind === 'hoho') { for (const [f, at] of [[196, 0], [185, 0.28], [165, 0.56]]) { tone(f, at, 0.22, 'sawtooth', 0.04, f * 0.92); tone(f * 2, at, 0.2, 'sine', 0.03); } for (const [f, at] of [[2093, 0.85], [2637, 0.92], [3136, 0.99]]) tone(f, at, 0.3, 'triangle', 0.03); }
      else if (kind === 'chimney') { for (let i = 0; i < 4; i++) tone(700 - i * 120, i * 0.09, 0.08, 'triangle', 0.05); hiss(0.36, 0.3, 0.05, 400, 1); }
      else if (kind === 'tock') { tone(900, 0, 0.05, 'square', 0.02 * (k || 1)); }
      else if (kind === 'boing') { tone(180, 0, 0.6, 'sine', 0.07, 700); tone(360, 0.02, 0.5, 'triangle', 0.03, 1100); }
      else if (kind === 'hum') { tone(55, 0, 2.6, 'sine', 0.035 * (k || 1)); tone(110, 0, 2.6, 'sine', 0.012 * (k || 1)); }
      else if (kind === 'whoom') { tone(140, 0, 1.2, 'sine', 0.08 * (k || 1), 35); hiss(0, 1.1, 0.03 * (k || 1), 200, 1, 'lowpass'); }
      else if (kind === 'warp') { tone(260, 0, 0.6, 'sine', 0.06, 1800); tone(390, 0.05, 0.55, 'triangle', 0.03, 2400); }
      else if (kind === 'bonk') { tone(260, 0, 0.12, 'square', 0.05 * (k || 1), 140); hiss(0, 0.1, 0.04, 600, 1); }
      else if (kind === 'slidewhoosh') { hiss(0, 1.2, 0.08, 1400, 0.6); hiss(0.9, 0.5, 0.14, 600, 0.5, 'lowpass'); }
      else if (kind === 'lifeguard') { tone(2100, 0, 0.18, 'square', 0.03); tone(2100, 0.26, 0.4, 'square', 0.03); }
      else if (kind === 'jetspray') { hiss(0, 0.3, 0.05 * (k || 1), 2600, 0.7); }
      else if (kind === 'windhowl') { hiss(0, 2.6, 0.05 * (k || 1), 380 + Math.random() * 200, 3); tone(220 + Math.random() * 60, 0.2, 2.2, 'sine', 0.008, 180); }
      else if (kind === 'eaglecry') { tone(1900, 0, 0.5, 'sawtooth', 0.02, 1300); tone(2100, 0.55, 0.35, 'sawtooth', 0.015, 1500); }
      else if (kind === 'growl') { tone(90, 0, 0.8, 'sawtooth', 0.03, 70); hiss(0, 0.8, 0.04, 300, 2); }
      else if (kind === 'chip') { tone(k, 0, 0.16, 'square', 0.02); tone(k / 4, 0, 0.18, 'triangle', 0.025); }
      else if (kind === 'blip') { tone(1200 + Math.random() * 800, 0, 0.06, 'square', 0.02, 2200); }
      else if (kind === 'chomp') { tone(320, 0, 0.08, 'square', 0.015 * (k || 1), 160); }
      else if (kind === 'ding') { tone(1500, 0, 0.3, 'triangle', 0.08); tone(2250, 0, 0.25, 'sine', 0.04); }
      else if (kind === 'whistle') { tone(740, 0, 0.9, 'sine', 0.06); tone(932, 0, 0.9, 'sine', 0.05); tone(1110, 0.02, 0.85, 'triangle', 0.025); }
      else if (kind === 'boom') { tone(70, 0, 0.5, 'sine', 0.3 * (k || 1), 38); hiss(0, 0.45, 0.22 * (k || 1), 260, 0.6, 'lowpass'); }
      else if (kind === 'plop') { tone(420, 0, 0.12, 'sine', 0.06, 160); hiss(0, 0.2, 0.05, 1200, 0.8); }
      else if (kind === 'waves') { hiss(0, 2.4, 0.05, 500, 0.4, 'lowpass'); }
      else if (kind === 'rumble') { tone(42, 0, 2.2, 'sawtooth', 0.05 * (k || 1), 36); hiss(0, 2.2, 0.06 * (k || 1), 120, 0.5, 'lowpass'); }
      else if (kind === 'erupt') { tone(55, 0, 2.6, 'sawtooth', 0.16, 30); hiss(0, 2.8, 0.3, 180, 0.4, 'lowpass'); hiss(0.05, 1.6, 0.1, 900, 0.5); for (let i = 0; i < 10; i++) hiss(0.3 + Math.random() * 2, 0.06, 0.08, 400 + Math.random() * 500, 1.5); }
    } catch (e) { /* sound is optional */ }
  }
  function fanfare() {
    if (!actx) return;
    const notes = [[523, 0, 0.18], [659, 0.18, 0.18], [784, 0.36, 0.18], [1047, 0.54, 0.6], [784, 1.2, 0.16], [1047, 1.36, 0.9]];
    const t0 = actx.currentTime + 0.05;
    for (const [f, at, len] of notes) {
      for (const [type, gain, mult] of [['triangle', 0.18, 1], ['sawtooth', 0.04, 2]]) {
        const o = actx.createOscillator(), g = actx.createGain();
        o.type = type; o.frequency.value = f * mult;
        g.gain.setValueAtTime(0, t0 + at); g.gain.linearRampToValueAtTime(gain, t0 + at + 0.02); g.gain.exponentialRampToValueAtTime(0.001, t0 + at + len);
        o.connect(g); g.connect(actx.destination); o.start(t0 + at); o.stop(t0 + at + len + 0.05);
      }
    }
    // crowd-ish noise swell
    const len = 2.4, buf = actx.createBuffer(1, actx.sampleRate * len, actx.sampleRate), d = buf.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * Math.sin(Math.PI * i / d.length);
    const src = actx.createBufferSource(), flt = actx.createBiquadFilter(), g = actx.createGain();
    src.buffer = buf; flt.type = 'bandpass'; flt.frequency.value = 1200; g.gain.value = 0.12;
    src.connect(flt); flt.connect(g); g.connect(actx.destination); src.start(t0 + 0.5);
  }

  function celebrate() {
    const party = $('#party'), pc = party.querySelector('canvas'), px = pc.getContext('2d');
    party.classList.add('show');
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    pc.width = innerWidth * dpr; pc.height = innerHeight * dpr;
    fanfare();
    try { if (navigator.vibrate) navigator.vibrate([80, 60, 80, 60, 240]); } catch (e) { /* no vibration */ }
    const parts = [], rockets = [];
    const cols = ['#e3b23c', '#ff5d8f', '#7cc867', '#59c3ff', '#ffffff', '#ff7a59', '#c792ff'];
    const t0 = performance.now();
    let nextRocket = 0;
    function burst(x, y, col) {
      const n = 70 + Math.floor(Math.random() * 40), ring = Math.random() < 0.3;
      for (let i = 0; i < n; i++) {
        const a = Math.random() * Math.PI * 2, sp = (ring ? 5 : 1.5 + Math.random() * 4.5) * dpr;
        parts.push({ x, y, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp, life: 1, col: Math.random() < 0.8 ? col : '#fff', size: (1.5 + Math.random() * 2) * dpr, kind: 'spark' });
      }
    }
    function confetti() {
      for (let i = 0; i < 160; i++) parts.push({ x: Math.random() * pc.width, y: -Math.random() * pc.height * 0.5, vx: (Math.random() - 0.5) * 2 * dpr, vy: (1 + Math.random() * 2.5) * dpr,
        life: 1, col: cols[i % cols.length], size: (4 + Math.random() * 5) * dpr, kind: 'conf', rot: Math.random() * 6, vr: (Math.random() - 0.5) * 0.3 });
    }
    confetti();
    function tick(now) {
      const el = now - t0;
      if (el < 7000 && now > nextRocket) {
        rockets.push({ x: pc.width * (0.15 + Math.random() * 0.7), y: pc.height, vy: -(9 + Math.random() * 5) * dpr, col: cols[Math.floor(Math.random() * cols.length)], top: pc.height * (0.12 + Math.random() * 0.3) });
        nextRocket = now + 220 + Math.random() * 380;
      }
      if (el > 1500 && el < 1550) confetti();
      px.fillStyle = 'rgba(6,18,11,0.28)'; px.fillRect(0, 0, pc.width, pc.height);
      for (let i = rockets.length - 1; i >= 0; i--) {
        const r = rockets[i]; r.y += r.vy; r.vy *= 0.985;
        px.fillStyle = r.col; px.fillRect(r.x - dpr, r.y, 2 * dpr, 8 * dpr);
        if (r.y <= r.top || r.vy > -2) { burst(r.x, r.y, r.col); rockets.splice(i, 1); }
      }
      for (let i = parts.length - 1; i >= 0; i--) {
        const p = parts[i];
        if (p.kind === 'spark') { p.vy += 0.06 * dpr; p.vx *= 0.985; p.vy *= 0.985; p.life -= 0.012; }
        else { p.vy += 0.02 * dpr; p.rot += p.vr; p.life -= 0.003; }
        p.x += p.vx; p.y += p.vy;
        if (p.life <= 0 || p.y > pc.height + 20) { parts.splice(i, 1); continue; }
        px.globalAlpha = Math.max(0, p.life);
        px.fillStyle = p.col;
        if (p.kind === 'spark') { px.beginPath(); px.arc(p.x, p.y, p.size, 0, 7); px.fill(); }
        else { px.save(); px.translate(p.x, p.y); px.rotate(p.rot); px.fillRect(-p.size / 2, -p.size / 4, p.size, p.size / 2); px.restore(); }
        px.globalAlpha = 1;
      }
      if (el < 9000 || parts.length) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
    party.querySelector('.ace-text').classList.remove('go'); void party.offsetWidth; party.querySelector('.ace-text').classList.add('go');
    setTimeout(showCertificate, 4200);
  }

  function certNo() { return 'WN-' + String(S.cfg.day || dayNo).padStart(3, '0') + '-' + Math.random().toString(36).slice(2, 6).toUpperCase(); }

  function showCertificate() {
    const P = player(), cert = certNo(), course = S.course.name, day = S.cfg.day || dayNo;
    const official = !!S.cfg.official;
    const draw = name => overlay(`<div class="cert">
        <div class="cert-k">GolfPrice AI · Wild Nine</div>
        <div class="cert-t">Certificate of a Hole in One</div>
        <div class="cert-b">This is to certify that</div>
        <input class="cert-name" id="certName" value="${esc(name)}" maxlength="24" aria-label="Your name">
        <div class="cert-b">holed out in one stroke at</div>
        <div class="cert-h">Hole 10 · Blind Faith · ${S.tenth.length} yards</div>
        <div class="cert-b">${esc(course)}, Wild Nine #${day}, ${dateLabel(day)}${official ? '' : ' (practice round)'}</div>
        <div class="cert-odds">Against odds of 1 in 10,000</div>
        <div class="cert-seal"><span>ACE</span></div>
        <div class="cert-f"><span>Certificate ${cert}</span><span>Witnessed by the GolfPrice AI caddie</span></div>
      </div>
      <button class="primary" id="hofAdd">Add me to the Hall of Fame</button>
      ${shareBar('shAce', 'Tell everyone')}
      <button class="ghost" id="brag">Copy the brag</button>
      <p class="fine">On the site you'll be able to download and print this for the clubhouse wall, and your ace goes on the national Hall of Fame.</p>
      <button class="ghost" id="cardBack">Back to my card</button>`);
    draw(P.name && !/^Player \d$/.test(P.name) ? P.name : (wallet().name || ''));
    wireShare('shAce', { text: `HOLE IN ONE on Wild Nine Hole 10 (Blind Faith), ${course}. Odds: 1 in 10,000. Certificate ${cert}.`, url: `golfpriceai.com/play/wild-nine#course-${day}`, subject: 'Hole in one!' });
    const nameNow = () => ($('#certName').value.trim() || 'A golfing legend');
    $('#hofAdd').onclick = once(() => {
      const list = store.get('wildnine-hof') || [];
      list.unshift({ name: nameNow(), day, course, date: dateLabel(day), cert, official });
      store.set('wildnine-hof', list); $('#hofAdd').textContent = 'You are in the Hall of Fame';
    });
    $('#brag').onclick = async () => {
      const t = `HOLE IN ONE on Wild Nine Hole 10 (Blind Faith), ${course}. Odds: 1 in 10,000. Certificate ${cert}.\ngolfpriceai.com/play/wild-nine#course-${day}`;
      try { await navigator.clipboard.writeText(t); $('#brag').textContent = 'Copied. Go and gloat'; } catch (e) { $('#brag').textContent = 'Copy blocked here: screenshot the certificate instead'; }
    };
    $('#cardBack').onclick = once(() => { $('#party').classList.remove('show'); S.bonus = false; endRound(); });
  }

  // demo hook so the celebration can be seen without a 1 in 10,000 strike
  function aceDemo() {
    SETUP = null;
    newGame({ mode: 'solo', official: false, day: dayNo, seed: ymd, players: [defaultPlayer(0)] });
    closeOverlay();
    S.sides[0].scores = S.course.holes.map(h => h.par - 1);
    S.tenth = E.makeTenth(ymd); S.bonus = true; S.revealed = true; S.cur = { side: 0, player: 0 }; S.tenthTxt = 'HOLE IN ONE';
    Object.assign(S.sides[0], { ball: { ...S.tenth.cup }, done: true });
    fitCamera(true);
    celebrate();
  }

  function route() {
    const m = /^#course-(\d+)$/.exec(location.hash || '');
    if (m) { const n = +m[1]; if (n >= 1 && n <= dayNo) return startArchived(n); }
    if (location.hash === '#ace-demo') return aceDemo();
    const g = /^#golfer-(.+)$/.exec(location.hash || ''); if (g) return showSharedGolfer(g[1]);
    const cd = /^#card-(.+)$/.exec(location.hash || ''); if (cd) return openCardLink(cd[1]);
    const gh = /^#ghost-(.+)$/.exec(location.hash || ''); if (gh) return openGhostLink(gh[1]);
    const gr = /^#group-([A-Za-z0-9]{6})$/.exec(location.hash || ''); if (gr && typeof joinFromLink === 'function') return joinFromLink(gr[1].toUpperCase());
    showTitle();
  }

  // ---------- Birdies, the Pro Shop and your golfer ----------
  // the Birdie coin: a gold coin with a little bird, so nobody mistakes Birdies for money or for a birdie on the card
  const COIN = '<svg class="bzc" viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="9" fill="#e3b23c" stroke="#a07816" stroke-width="1.4"/><circle cx="10" cy="10" r="6.6" fill="none" stroke="#f6d77a" stroke-width=".8"/><path d="M4.6 11.2 Q7.4 7.6 10.6 9.2 Q12.6 6.4 15.6 7.6 Q13.6 8.6 13.4 10.2 Q12.4 13.2 8.6 13.2 Q6 13.2 4.6 11.2Z" fill="#7a5a10"/><circle cx="13.6" cy="8.4" r=".7" fill="#f6d77a"/></svg>';
  const bz = (n, big) => `<span class="bz ${big ? 'bzbig' : ''}">${COIN}${n}</span>`;
  // Looks only: nothing here changes how a shot plays. No random packs, no real money, no timers.
  const SHOP_P = window.WN_SHOPP || {};
  const SKINS = ['#f3d2b5', '#e0ac84', '#c68b5e', '#8d5a3b', '#5c3a26'];
  const HAIRS = ['#4a3426', '#1f1a17', '#a8743a', '#d9b26a', '#9a9a9a', '#b5432e'];
  // hair styles, for every golfer; [name, front shape, back shape drawn behind the head]
  const HAIRSTYLES = [
    ['Short back and sides', 'M122 132 Q124 106 150 106 Q176 106 178 132 Q170 118 150 118 Q130 118 122 132 Z', ''],
    ['Buzz cut', 'M121 131 Q123 109 150 109 Q177 109 179 131 Q170 122 150 122 Q130 122 121 131 Z', ''],
    ['Side parting', 'M120 138 Q117 104 150 103 Q183 104 180 138 Q177 117 160 113 L139 123 Q125 125 120 138 Z', ''],
    ['Quiff', 'M122 132 Q121 108 138 101 Q150 90 170 97 Q181 106 178 132 Q170 116 150 116 Q130 118 122 132 Z', ''],
    ['Curly', 'C', ''],
    ['Shoulder length', 'M118 140 Q116 104 150 103 Q184 104 182 140 L182 176 Q177 181 172 174 L172 134 Q160 117 150 117 Q140 117 128 134 L128 174 Q123 181 118 176 Z', ''],
    ['Ponytail', 'M120 140 Q118 104 150 104 Q182 104 180 140 Q174 116 150 116 Q126 116 120 140 Z', 'M176 122 Q200 130 196 166 Q192 182 184 176 Q190 150 172 132 Z'],
    ['Top bun', 'M121 134 Q122 106 150 105 Q178 106 179 134 Q170 118 150 118 Q130 118 121 134 Z', 'BUN'],
    ['Bob', 'M118 140 Q116 104 150 103 Q184 104 182 140 L182 160 Q173 165 170 156 L170 132 Q160 118 150 118 Q140 118 130 132 L130 156 Q127 165 118 160 Z', ''],
    ['Afro', 'M124 124 Q128 110 150 110 Q172 110 176 124 Q164 118 150 118 Q136 118 124 124 Z', 'AFRO'],
    ['Long and straight', 'M119 138 Q117 104 150 103 Q183 104 181 138 Q174 116 150 116 Q126 116 119 138 Z', 'M117 132 L117 206 Q150 214 183 206 L183 132 Z'],
    ['Clean shaven head', '', '']
  ];
  const defaultStyle = w => (w.hs != null ? w.hs : w.body === 'f' ? 6 : 0);
  const SLOTS = [
    { k: 'head', label: 'Headwear' }, { k: 'eyes', label: 'Sunglasses' }, { k: 'top', label: 'Tops' }, { k: 'layer', label: 'Body warmers' }, { k: 'bottom', label: 'Trousers & shorts' }, { k: 'shoes', label: 'Shoes' }, { k: 'glove', label: 'Gloves' }, { k: 'watch', label: 'Watches' },
    { k: 'bag', label: 'Bags' }, { k: 'ride', label: 'Rides' }, { k: 'paint', label: 'Buggy paint', buggy: true }, { k: 'wheels', label: 'Buggy wheels', buggy: true }, { k: 'ball', label: 'Balls' }, { k: 'trail', label: 'Shot trails' }, { k: 'card', label: 'Scorecards' }
  ];
  // link: shop query string for the real thing on GolfPrice AI; p: key into today's lowest prices
  const ITEMS = [
    { id: 'cap_white', slot: 'head', name: 'Club cap, white', cost: 0, look: { hat: 'cap', c: '#f4f4f0' }, link: 'category=apparel&types=cap&colour=White', p: 'cap_white' },
    { id: 'cap_navy', slot: 'head', name: 'Tour cap, navy', cost: 4, look: { hat: 'cap', c: '#1d2b4f' }, link: 'category=apparel&types=cap&colour=Navy', p: 'cap_navy' },
    { id: 'visor', slot: 'head', name: 'Sun visor', cost: 6, look: { hat: 'visor', c: '#ffffff' }, link: 'category=apparel&types=cap&q=visor', p: 'visor' },
    { id: 'bucket', slot: 'head', name: 'Bucket hat', cost: 8, look: { hat: 'bucket', c: '#c8b48a' }, link: 'category=apparel&types=cap&q=bucket', p: 'bucket' },
    { id: 'beanie', slot: 'head', name: 'Bobble hat, winter red', cost: 10, look: { hat: 'beanie', c: '#c0392b' }, link: 'category=apparel&types=cap&q=bobble', p: 'beanie' },
    { id: 'flatcap', slot: 'head', name: 'Tweed flat cap', cost: 14, look: { hat: 'flat', c: '#7a5a3a' }, game: true },
    { id: 'hat_none', slot: 'head', name: 'No hat: show off the hair', cost: 0, look: { hat: null }, game: true },
    { id: 'polo_white', slot: 'top', name: 'Club polo, white', cost: 0, look: { top: 'polo', c: '#f7f7f2' }, link: 'category=apparel&types=polo&colour=White', p: 'polo_white' },
    { id: 'polo_navy', slot: 'top', name: 'Polo, navy', cost: 4, look: { top: 'polo', c: '#1d2b4f' }, link: 'category=apparel&types=polo&colour=Navy', p: 'polo_navy' },
    { id: 'polo_pink', slot: 'top', name: 'Polo, Sunday pink', cost: 6, look: { top: 'polo', c: '#f28cb1' }, link: 'category=apparel&types=polo&colour=Pink', p: 'polo_pink' },
    { id: 'qzip', slot: 'top', name: 'Quarter-zip, grey', cost: 10, look: { top: 'qzip', c: '#8a9199' }, link: 'category=apparel&q=zip&colour=Grey', p: 'qzip' },
    { id: 'argyle', slot: 'top', name: 'Argyle jumper', cost: 16, look: { top: 'argyle', c: '#2f6b45', c2: '#e3b23c' }, link: 'category=apparel&q=argyle', p: 'argyle' },
    { id: 'rain', slot: 'top', name: 'Waterproof jacket', cost: 12, look: { top: 'rain', c: '#1b1d22' }, link: 'category=apparel&types=jacket&q=waterproof', p: 'rain' },
    { id: 'tr_grey', slot: 'bottom', name: 'Trousers, grey', cost: 0, look: { leg: 'trousers', c: '#6d737b' }, link: 'category=apparel&types=trousers&colour=Grey', p: 'tr_grey' },
    { id: 'tr_navy', slot: 'bottom', name: 'Trousers, navy', cost: 4, look: { leg: 'trousers', c: '#1d2b4f' }, link: 'category=apparel&types=trousers&colour=Navy', p: 'tr_navy' },
    { id: 'chino', slot: 'bottom', name: 'Stone chinos', cost: 6, look: { leg: 'trousers', c: '#cbbd9b' }, link: 'category=apparel&types=trousers&q=chino', p: 'chino' },
    { id: 'shorts', slot: 'bottom', name: 'Summer shorts', cost: 5, look: { leg: 'shorts', c: '#b9a77d' }, link: 'category=apparel&types=shorts' },
    { id: 'skort', slot: 'bottom', name: 'Pleated skort', cost: 6, look: { leg: 'skort', c: '#1d2b4f' }, link: 'category=apparel&types=skort' },
    { id: 'check', slot: 'bottom', name: 'Loud checked trousers', cost: 18, look: { leg: 'check', c: '#c0392b', c2: '#f3d27a' }, game: true },
    { id: 'sh_black', slot: 'shoes', name: 'Golf shoes, black', cost: 0, look: { shoe: '#1b1b1b' }, link: 'category=shoes&colour=Black', p: 'sh_black' },
    { id: 'sh_white', slot: 'shoes', name: 'Spikeless, white', cost: 6, look: { shoe: '#f5f5f5' }, link: 'category=shoes&colour=White', p: 'sh_white' },
    { id: 'sh_brown', slot: 'shoes', name: 'Classic brogues, brown', cost: 12, look: { shoe: '#6b3f22' }, link: 'category=shoes&colour=Brown', p: 'sh_brown' },
    { id: 'bag_carry', slot: 'bag', name: 'Carry bag, black', cost: 0, look: { bag: 'carry', c: '#26282c' }, link: 'category=bag&types=carry-bag&colour=Black', p: 'bag_carry' },
    { id: 'bag_cart', slot: 'bag', name: 'Cart bag, navy', cost: 8, look: { bag: 'cart', c: '#1d2b4f' }, link: 'category=bag&types=golf-bag&colour=Navy', p: 'bag_cart' },
    { id: 'bag_tour', slot: 'bag', name: 'Tour staff bag', cost: 20, look: { bag: 'staff', c: '#c0392b', c2: '#ffffff' }, link: 'category=bag&types=golf-bag&q=staff', p: 'bag_tour' },
    { id: 'ey_none', slot: 'eyes', name: 'No sunglasses', cost: 0, look: { shades: null }, game: true },
    { id: 'ey_aviator', slot: 'eyes', name: 'Aviators, gold frame', cost: 8, look: { shades: 'aviator', frame: '#c8a03a', lens: '#2a2d33' }, link: 'category=apparel&types=sunglasses', p: 'sunglasses' },
    { id: 'ey_sport', slot: 'eyes', name: 'Sport wraparounds', cost: 10, look: { shades: 'wrap', frame: '#1b1d22', lens: '#d0452b' }, link: 'category=apparel&types=sunglasses&q=prizm', p: 'sunglasses' },
    { id: 'ey_round', slot: 'eyes', name: 'Round retro', cost: 8, look: { shades: 'round', frame: '#6b4a2a', lens: '#3a3a2a' }, link: 'category=apparel&types=sunglasses', p: 'sunglasses' },
    { id: 'ey_mirror', slot: 'eyes', name: 'Blue mirror sports', cost: 10, look: { shades: 'wrap', frame: '#f4f4f0', lens: '#2e7fd1' }, link: 'category=apparel&types=sunglasses', p: 'sunglasses' },
    { id: 'ey_square', slot: 'eyes', name: 'Square, matte black', cost: 8, look: { shades: 'square', frame: '#16181c', lens: '#2a2d33' }, link: 'category=apparel&types=sunglasses', p: 'sunglasses' },
    { id: 'ey_gold', slot: 'eyes', name: 'Gold mirror, Sunday best', cost: 16, look: { shades: 'wrap', frame: '#16241c', lens: '#e3b23c' }, game: true, star: true },
    { id: 'bd_red', slot: 'head', name: 'Bandana, red paisley', cost: 6, look: { hat: 'bandana', c: '#b3262d', c2: '#f4f4f0' }, game: true },
    { id: 'bd_navy', slot: 'head', name: 'Bandana, navy', cost: 6, look: { hat: 'bandana', c: '#1d2b4f', c2: '#e3b23c' }, game: true },
    { id: 'bd_green', slot: 'head', name: 'Bandana, clubhouse green', cost: 6, look: { hat: 'bandana', c: '#1f6a3a', c2: '#e3b23c' }, game: true },
    { id: 'bd_black', slot: 'head', name: 'Bandana, black', cost: 6, look: { hat: 'bandana', c: '#1b1d22', c2: '#9aa0a6' }, game: true },
    { id: 'gl_classic', slot: 'glove', name: 'Classic white glove', cost: 0, look: { glove: 'one', c: '#f7f7f2', tab: '#d9dde2' }, game: true },
    { id: 'gl_black', slot: 'glove', name: 'Glove, black', cost: 3, look: { glove: 'one', c: '#22252a', tab: '#3fae29' }, link: 'category=accessories&types=glove&colour=Black', p: 'glove_black' },
    { id: 'gl_tour', slot: 'glove', name: 'Tour leather glove', cost: 5, look: { glove: 'one', c: '#fbf8ee', tab: '#1d2b4f', perf: true }, link: 'category=accessories&types=glove&q=cabretta', p: 'glove_leather' },
    { id: 'gl_navy', slot: 'glove', name: 'Glove, navy', cost: 4, look: { glove: 'one', c: '#1d2b4f', tab: '#f4f4f0' }, link: 'category=accessories&types=glove&colour=Navy', p: 'glove_navy' },
    { id: 'gl_pink', slot: 'glove', name: 'Glove, pink', cost: 4, look: { glove: 'one', c: '#f08bb0', tab: '#ffffff' }, link: 'category=accessories&types=glove&colour=Pink', p: 'glove_pink' },
    { id: 'gl_rain', slot: 'glove', name: 'Rain gloves (pair)', cost: 6, look: { glove: 'pair', c: '#2a2d33', tab: '#e3b23c', grip: true }, link: 'category=accessories&types=glove&q=rain', p: 'glove_rain' },
    { id: 'gl_winter', slot: 'glove', name: 'Winter mitts', cost: 8, look: { glove: 'mitt', c: '#7a1f2b', tab: '#f4f4f0' }, link: 'category=accessories&types=glove&q=winter', p: 'glove_winter' },
    { id: 'gl_gold', slot: 'glove', name: 'Gold leaf glove', cost: 14, look: { glove: 'one', c: '#e3b23c', tab: '#16241c', perf: true }, game: true },
    { id: 'wa_none', slot: 'watch', name: 'No watch', cost: 0, look: { watch: null }, game: true },
    { id: 'wa_black', slot: 'watch', name: 'GPS watch, black', cost: 10, look: { watch: 'gps', c: '#1b1d22', face: '#0f3b23' }, link: 'category=accessories&types=gps-watch&colour=Black', p: 'watch_gps' },
    { id: 'wa_white', slot: 'watch', name: 'GPS watch, white', cost: 10, look: { watch: 'gps', c: '#f4f4f0', face: '#0f3b23' }, link: 'category=accessories&types=gps-watch&colour=White', p: 'watch_gps' },
    { id: 'wa_cream', slot: 'watch', name: 'GPS watch, cream and gold', cost: 14, look: { watch: 'gps', c: '#efe4c8', face: '#16241c', bezel: '#c8901d' }, link: 'category=accessories&types=gps-watch&q=gold', p: 'watch_gps' },
    { id: 'wa_steel', slot: 'watch', name: 'Classic steel watch', cost: 12, look: { watch: 'dial', c: '#b9c0c7', face: '#f4f4f0' }, game: true },
    { id: 'wa_green', slot: 'watch', name: 'Clubhouse green dial', cost: 16, look: { watch: 'dial', c: '#c8901d', face: '#1f5a36' }, game: true, star: true },
    { id: 'gi_none', slot: 'layer', name: 'No body warmer', cost: 0, look: { gilet: null }, game: true },
    { id: 'gi_navy', slot: 'layer', name: 'Gilet, navy', cost: 10, look: { gilet: 'plain', c: '#1d2b4f' }, link: 'category=apparel&types=jacket&q=gilet&colour=Navy', p: 'gilet_navy' },
    { id: 'gi_black', slot: 'layer', name: 'Gilet, black', cost: 10, look: { gilet: 'plain', c: '#22252a' }, link: 'category=apparel&types=jacket&q=gilet&colour=Black', p: 'gilet_black' },
    { id: 'gi_grey', slot: 'layer', name: 'Gilet, grey', cost: 10, look: { gilet: 'plain', c: '#7d848c' }, link: 'category=apparel&types=jacket&q=gilet&colour=Grey', p: 'gilet_grey' },
    { id: 'gi_green', slot: 'layer', name: 'Gilet, racing green', cost: 10, look: { gilet: 'plain', c: '#1f5a36' }, link: 'category=apparel&types=jacket&q=gilet&colour=Green', p: 'gilet_green' },
    { id: 'gi_red', slot: 'layer', name: 'Gilet, red', cost: 10, look: { gilet: 'plain', c: '#b3262d' }, link: 'category=apparel&types=jacket&q=gilet&colour=Red', p: 'gilet_red' },
    { id: 'gi_white', slot: 'layer', name: 'Gilet, white', cost: 12, look: { gilet: 'plain', c: '#f2f2ee' }, link: 'category=apparel&types=jacket&q=gilet&colour=White', p: 'gilet_white' },
    { id: 'gi_puffer', slot: 'layer', name: 'Quilted puffer gilet, navy', cost: 14, look: { gilet: 'quilt', c: '#16224a' }, link: 'category=apparel&types=jacket&q=padded+gilet', p: 'gilet_puffer' },
    { id: 'gi_puffblk', slot: 'layer', name: 'Quilted puffer gilet, black', cost: 14, look: { gilet: 'quilt', c: '#1b1d22' }, link: 'category=apparel&types=jacket&q=padded+gilet', p: 'gilet_puffer' },
    { id: 'gi_club', slot: 'layer', name: 'Clubhouse gilet, gold trim', cost: 20, look: { gilet: 'quilt', c: '#0f3b23', trim: '#e3b23c' }, game: true, star: true },
    { id: 'walk', slot: 'ride', name: 'Walking', cost: 0, look: { ride: null }, game: true },
    { id: 'push', slot: 'ride', name: 'Push trolley', cost: 40, look: { ride: 'push', c: '#2a2d33' }, link: 'category=accessories&types=pushcart', p: 'push' },
    { id: 'electric', slot: 'ride', name: 'Electric trolley', cost: 90, look: { ride: 'electric', c: '#1b1d22' }, link: 'category=accessories&q=electric+trolley', p: 'electric' },
    { id: 'buggy', slot: 'ride', name: 'Golf buggy', cost: 300, look: { ride: 'buggy', c: '#f4f4f0', roof: '#0f3b23' }, game: true, star: true },
    { id: 'pt_factory', slot: 'paint', name: 'Factory finish', cost: 0, look: { paint: null }, game: true },
    { id: 'pt_green', slot: 'paint', name: 'Racing green and gold', cost: 30, look: { paint: '#1f5a36', roof: '#e3b23c', stripe: '#e3b23c' }, game: true },
    { id: 'pt_navy', slot: 'paint', name: 'Navy pinstripe', cost: 30, look: { paint: '#16224a', roof: '#f4f4f0', stripe: '#f4f4f0' }, game: true },
    { id: 'pt_sunday', slot: 'paint', name: 'Sunday red', cost: 30, look: { paint: '#b3262d', roof: '#16241c' }, game: true },
    { id: 'pt_black', slot: 'paint', name: 'Matte black', cost: 40, look: { paint: '#22252a', roof: '#22252a', stripe: '#3fae29' }, game: true },
    { id: 'pt_flag', slot: 'paint', name: 'Chequered flag wrap', cost: 60, look: { paint: '#f4f4f0', roof: '#16241c', check: '#16241c' }, game: true, star: true },
    { id: 'wh_std', slot: 'wheels', name: 'Standard wheels', cost: 0, look: { hub: '#9aa0a6', tyre: '#1b1b1b' }, game: true },
    { id: 'wh_chrome', slot: 'wheels', name: 'Chrome alloys', cost: 25, look: { hub: '#e6ebef', tyre: '#1b1b1b', spokes: 5 }, game: true },
    { id: 'wh_white', slot: 'wheels', name: 'Whitewall tyres', cost: 25, look: { hub: '#c9ced3', tyre: '#1b1b1b', wall: '#f4f4f0' }, game: true },
    { id: 'wh_offroad', slot: 'wheels', name: 'Off-road knobblies', cost: 30, look: { hub: '#e3b23c', tyre: '#2a2a2a', knob: true, big: 4 }, game: true },
    { id: 'wh_gold', slot: 'wheels', name: 'Gold spokes', cost: 45, look: { hub: '#e3b23c', tyre: '#1b1b1b', spokes: 8 }, game: true },
    { id: 'ball_white', slot: 'ball', name: 'White ball', cost: 0, look: { ball: '#ffffff' }, link: 'category=ball&colour=White' },
    { id: 'ball_yellow', slot: 'ball', name: 'Yellow ball', cost: 3, look: { ball: '#f4e04d' }, link: 'category=ball&colour=Yellow' },
    { id: 'ball_orange', slot: 'ball', name: 'Orange ball', cost: 5, look: { ball: '#ff8a3d' }, link: 'category=ball&colour=Orange' },
    { id: 'ball_pink', slot: 'ball', name: 'Pink matte ball', cost: 5, look: { ball: '#ff8fc0' }, link: 'category=ball&colour=Pink' },
    { id: 'ball_black', slot: 'ball', name: 'Stealth black ball', cost: 12, look: { ball: '#2a2a2a' }, link: 'category=ball&colour=Black' },
    { id: 'tr_none', slot: 'trail', name: 'No trail', cost: 0, look: { trail: null } },
    { id: 'tr_gold', slot: 'trail', name: 'Gold tracer', cost: 8, look: { trail: 'gold' }, game: true },
    { id: 'tr_smoke', slot: 'trail', name: 'Vapour trail', cost: 10, look: { trail: 'smoke' }, game: true },
    { id: 'tr_rainbow', slot: 'trail', name: 'Rainbow tracer', cost: 15, look: { trail: 'rainbow' }, game: true },
    { id: 'sc_classic', slot: 'card', name: 'Clubhouse green', cost: 0, look: { theme: '' }, game: true },
    { id: 'sc_links', slot: 'card', name: 'Links sand', cost: 10, look: { theme: 'th-links' }, game: true },
    { id: 'sc_royal', slot: 'card', name: 'Royal navy and gold', cost: 18, look: { theme: 'th-royal' }, game: true }
  ];
  const EXTRAS = [
    { id: 'x_cup', name: 'Drinks holder', cost: 10, blurb: 'Holds a brew. Or a pint, on the 19th.' },
    { id: 'x_cool', name: 'Cool box', cost: 20, blurb: 'Sandwiches at the turn, sorted.' },
    { id: 'x_brella', name: 'Umbrella holder', cost: 15, blurb: 'For proper British summers.' },
    { id: 'x_gps', name: 'Dash GPS screen', cost: 25, blurb: 'Looks the part. Tells you nothing new.' },
    { id: 'x_card', name: 'Scorecard clip', cost: 8, blurb: 'Pencil not included. Honesty is.' },
    { id: 'x_flag', name: 'Roof pennant', cost: 12, blurb: 'Fly your colours down the 1st.' },
    { id: 'x_speaker', name: 'Little speaker', cost: 18, blurb: 'Keep it down on the greens.' }
  ];
  const EXTRA = Object.fromEntries(EXTRAS.map(x => [x.id, x]));
  const ITEM = Object.fromEntries(ITEMS.map(i => [i.id, i]));
  // Monthly drops: a new set lands on the 1st of each month and stays in the shop for good.
  const DROPS = {
    '2026-12': [
      { id: 'd12-jumper', slot: 'top', name: 'Festive argyle jumper', cost: 20, look: { top: 'argyle', c: '#b3262d', c2: '#1f6a3a' }, game: true },
      { id: 'd12-snow', slot: 'head', name: 'Snowy bobble hat', cost: 12, look: { hat: 'beanie', c: '#f4f4f0' }, link: 'category=apparel&types=cap&q=bobble', p: 'beanie' },
      { id: 'd12-candy', slot: 'trail', name: 'Candy cane tracer', cost: 16, look: { trail: 'season', c: '#e8483b' }, game: true },
      { id: 'd12-mitts', slot: 'glove', name: 'Christmas mitts, red and white', cost: 8, look: { glove: 'mitt', c: '#b3262d', tab: '#f4f4f0' }, game: true },
      { id: 'd12-paint', slot: 'paint', name: 'Christmas wrap, holly and gold', cost: 45, look: { paint: '#b3262d', roof: '#1f6a3a', stripe: '#e3b23c' }, game: true },
      { id: 'd12-buggy', slot: 'ride', name: 'Golf buggy, holly red', cost: 320, look: { ride: 'buggy', c: '#b3262d', roof: '#f4f4f0' }, game: true, star: true }
    ],
    '2027-01': [
      { id: 'd01-qzip', slot: 'top', name: 'New Year quarter-zip, navy', cost: 12, look: { top: 'qzip', c: '#16224a' }, link: 'category=apparel&q=zip&colour=Navy' },
      { id: 'd01-rain', slot: 'top', name: 'Storm jacket, forest', cost: 14, look: { top: 'rain', c: '#1f4a33' }, link: 'category=apparel&types=jacket&q=waterproof', p: 'rain' },
      { id: 'd01-gilet', slot: 'layer', name: 'Thermal gilet, forest', cost: 14, look: { gilet: 'quilt', c: '#1f4a33' }, link: 'category=apparel&types=jacket&q=padded+gilet', p: 'gilet_puffer' },
      { id: 'd01-ball', slot: 'ball', name: 'Frost blue ball', cost: 6, look: { ball: '#8fd3ff' }, game: true },
      { id: 'd01-trolley', slot: 'ride', name: 'Electric trolley, gunmetal', cost: 100, look: { ride: 'electric', c: '#5a6068' }, link: 'category=accessories&q=electric+trolley', p: 'electric' }
    ],
    '2027-02': [
      { id: 'd02-polo', slot: 'top', name: 'Sweetheart polo', cost: 8, look: { top: 'polo', c: '#e8486b' }, link: 'category=apparel&types=polo&colour=Pink', p: 'polo_pink' },
      { id: 'd02-ball', slot: 'ball', name: 'Valentine red ball', cost: 6, look: { ball: '#d6213f' }, game: true },
      { id: 'd02-trail', slot: 'trail', name: 'Cupid tracer', cost: 14, look: { trail: 'season', c: '#f1a7bf' }, game: true }
    ],
    '2027-03': [
      { id: 'd03-cap', slot: 'head', name: 'Shamrock cap', cost: 8, look: { hat: 'cap', c: '#1f6a3a' }, link: 'category=apparel&types=cap&colour=Green' },
      { id: 'd03-tr', slot: 'bottom', name: 'Spring chinos, sage', cost: 8, look: { leg: 'trousers', c: '#9bb59a' }, link: 'category=apparel&types=trousers&q=chino', p: 'chino' },
      { id: 'd03-wheels', slot: 'wheels', name: 'Emerald alloys', cost: 35, look: { hub: '#3fae29', tyre: '#1b1b1b', spokes: 6 }, game: true },
      { id: 'd03-buggy', slot: 'ride', name: 'Golf buggy, racing green', cost: 320, look: { ride: 'buggy', c: '#1f6a3a', roof: '#e3b23c' }, game: true, star: true },
      { id: 'd04-ball', slot: 'ball', name: 'Easter egg yellow ball', cost: 6, look: { ball: '#f3e27a' }, game: true } // Easter 2027 is 28 March
    ],
    '2027-04': [
      { id: 'd04-jacket', slot: 'top', name: 'Spring major green jacket', cost: 60, look: { top: 'rain', c: '#1f6a3a' }, game: true, star: true },
      { id: 'd04-visor', slot: 'head', name: 'Spring visor, pastel', cost: 8, look: { hat: 'visor', c: '#c9e7f2' }, link: 'category=apparel&types=cap&q=visor', p: 'visor' },
      { id: 'd04-watch', slot: 'watch', name: 'Spring major watch, green and gold', cost: 18, look: { watch: 'dial', c: '#e3b23c', face: '#1f6a3a' }, game: true }
    ],
    '2027-05': [
      { id: 'd05-shorts', slot: 'bottom', name: 'Bank holiday shorts, navy', cost: 6, look: { leg: 'shorts', c: '#1d2b4f' }, link: 'category=apparel&types=shorts' },
      { id: 'd05-bucket', slot: 'head', name: 'Sunny bucket hat', cost: 10, look: { hat: 'bucket', c: '#f5a623' }, link: 'category=apparel&types=cap&q=bucket', p: 'bucket' },
      { id: 'd05-cart', slot: 'ride', name: 'Golf buggy, sky blue', cost: 320, look: { ride: 'buggy', c: '#59c3ff', roof: '#ffffff' }, game: true, star: true }
    ]
  };
  function monthKey(off) { const d = new Date(EPOCH + (dayNo - 1) * 864e5); d.setUTCMonth(d.getUTCMonth() + (off || 0)); return d.getUTCFullYear() + '-' + String(d.getUTCMonth() + 1).padStart(2, '0'); }
  function registerDrops() {
    const now = monthKey();
    for (const [mk, list] of Object.entries(DROPS)) if (mk <= now || window.WN_TEST) for (const it of list) if (!ITEM[it.id]) { const x = { ...it, drop: mk }; ITEMS.push(x); ITEM[x.id] = x; }
  }
  registerDrops();

  const DEFAULT_EQ = { head: 'cap_white', eyes: 'ey_none', top: 'polo_white', layer: 'gi_none', bottom: 'tr_grey', shoes: 'sh_black', glove: 'gl_classic', watch: 'wa_none', bag: 'bag_carry', ride: 'walk', paint: 'pt_factory', wheels: 'wh_std', ball: 'ball_white', trail: 'tr_none', card: 'sc_classic' };

  function wallet() {
    let w = store.get('wildnine-wallet');
    if (!w) { w = { bal: 5, earned: 5, owned: ITEMS.filter(i => !i.cost).map(i => i.id), eq: { ...DEFAULT_EQ }, skin: 0, name: '', gift: true }; store.set('wildnine-wallet', w); }
    w.eq = { ...DEFAULT_EQ, ...w.eq };
    if (window.WN_TEST && w.bal < 100000) { w.bal = 999999; w.earned = Math.max(w.earned || 0, 999999); store.set('wildnine-wallet', w); }
    for (const i of ITEMS) if (!i.cost && !i.season && !w.owned.includes(i.id)) w.owned.push(i.id);
    return w;
  }
  // A small snapshot of how your golfer looks (colours and shapes, not item ids), so My Clubhouse and the
  // league tables can draw your golfer without the whole game. Kept next to the wallet and sent with scores.
  const avPick = (o, ks) => { const r = {}; for (const k of ks) if (o && o[k] != null) r[k] = o[k]; return r; };
  function avSnap(w) {
    w = w || wallet(); const L = s => look(w, s);
    return { s: w.skin || 0, h: w.hair || 0, hs: defaultStyle(w), b: w.body === 'f' ? 'f' : 'm',
      hd: avPick(L('head'), ['hat', 'c', 'c2']), tp: avPick(L('top'), ['top', 'c', 'c2']), ly: avPick(L('layer'), ['gilet', 'c', 'trim']),
      ey: avPick(L('eyes'), ['shades', 'lens', 'frame']) };
  }
  const avStr = () => { try { return JSON.stringify(avSnap()); } catch (e) { return null; } };
  const saveWallet = w => { store.set('wildnine-wallet', w); try { store.set('wildnine-av', avSnap(w)); } catch (e) { /* drawing data only */ } };
  const look = (w, slot) => (ITEM[(w || wallet()).eq[slot]] || ITEM[DEFAULT_EQ[slot]]).look;
  try { store.set('wildnine-av', avSnap()); } catch (e) { /* drawing data only */ }

  // Earning: something for turning up, more for playing well. Practice is capped so it can't be farmed.
  function awardRound() {
    if (S.awarded || S.mode === 'match' && false) return null;
    S.awarded = true;
    const w = wallet(), lines = [];
    let n = 0;
    if (S.cfg.official) {
      n += 2; lines.push('2 for playing today\'s course');
      const under = Math.max(0, -toPar(S.sides[0]));
      if (under) { n += under; lines.push(`${under} for ${under === 1 ? 'the shot' : 'the shots'} under par`); }
      const st = streakNow();
      const sb = st >= 7 ? 2 : st >= 3 ? 1 : 0;
      if (sb) { n += sb; lines.push(`${sb} streak bonus (${st} days)`); }
    } else {
      const log = store.get('wildnine-earnlog') || {};
      if (log.day !== dayNo) { log.day = dayNo; log.n = 0; }
      if (log.n < 3) { n += 1; log.n++; lines.push('1 for a practice or friendly round (up to 3 a day)'); }
      else lines.push('Practice Birdies maxed out for today. Today\'s course still pays.');
      store.set('wildnine-earnlog', log);
    }
    w.bal += n; w.earned += n; saveWallet(w);
    if (n) S.seasonGot = (S.seasonGot || []).concat(addSeasonPoints(n));
    return { n, lines };
  }
  function awardBonus(n, why) { const w = wallet(); w.bal += n; w.earned += n; saveWallet(w); const got = addSeasonPoints(n); if (S) S.seasonGot = (S.seasonGot || []).concat(got); return `+${n} Birdies: ${why}`; }

  // ---------- the golfer, drawn from scratch ----------
  function golferSvg(w, size) {
    const L = s => look(w, s), skin = SKINS[w.skin || 0], hairC = HAIRS[w.hair || 0], fem = w.body === 'f';
    const ey = L('eyes');
    const eyes = !ey.shades ? '' : ey.shades === 'round'
      ? `<circle cx="139" cy="140" r="7.5" fill="${ey.lens}" stroke="${ey.frame}" stroke-width="2"/><circle cx="161" cy="140" r="7.5" fill="${ey.lens}" stroke="${ey.frame}" stroke-width="2"/><path d="M146.5 139 Q150 136 153.5 139 M131.5 139 L121 136 M168.5 139 L179 136" stroke="${ey.frame}" stroke-width="2" fill="none"/>`
      : ey.shades === 'wrap'
      ? `<path d="M124 134 Q150 128 176 134 L174 144 Q162 150 151 143 Q150 141 149 143 Q138 150 126 144 Z" fill="${ey.lens}" stroke="${ey.frame}" stroke-width="2.2"/><path d="M130 137 Q136 135 142 137" stroke="rgba(255,255,255,.55)" stroke-width="1.5" fill="none"/>`
      : ey.shades === 'square'
      ? `<rect x="130" y="134" width="17" height="12" rx="2" fill="${ey.lens}" stroke="${ey.frame}" stroke-width="2.2"/><rect x="153" y="134" width="17" height="12" rx="2" fill="${ey.lens}" stroke="${ey.frame}" stroke-width="2.2"/><path d="M147 138 H153 M130 137 L121 135 M170 137 L179 135" stroke="${ey.frame}" stroke-width="2"/>`
      : `<path d="M130 135 H147 Q148 147 139 148 Q130 147 130 135 Z M153 135 H170 Q170 147 161 148 Q152 147 153 135 Z" fill="${ey.lens}" stroke="${ey.frame}" stroke-width="1.8"/><path d="M147 136 Q150 134 153 136 M130 136 L121 134 M170 136 L179 134" stroke="${ey.frame}" stroke-width="1.8" fill="none"/>`;
    const hd = L('head'), tp = L('top'), lg = L('bottom'), sh = L('shoes'), bg = L('bag'), bl = L('ball'), gv = L('glove'), wt = L('watch'), gl = L('layer');
    const dk = c => shade(c, -0.25);
    let legs;
    if (lg.leg === 'skort') legs = `<rect x="126" y="300" width="18" height="42" fill="${skin}"/><rect x="156" y="300" width="18" height="42" fill="${skin}"/>
      <rect x="125" y="330" width="20" height="12" fill="#fff"/><rect x="155" y="330" width="20" height="12" fill="#fff"/>
      <path d="M114 266 L186 266 L194 306 L106 306 Z" fill="${lg.c}" stroke="${dk(lg.c)}"/><path d="M128 268 L122 306 M150 268 V306 M172 268 L178 306" stroke="${dk(lg.c)}" stroke-width="1.5"/>`;
    else if (lg.leg === 'shorts') legs = `<rect x="122" y="268" width="26" height="36" rx="5" fill="${lg.c}"/><rect x="152" y="268" width="26" height="36" rx="5" fill="${lg.c}"/>
      <rect x="126" y="302" width="18" height="40" fill="${skin}"/><rect x="156" y="302" width="18" height="40" fill="${skin}"/>
      <rect x="125" y="330" width="20" height="12" fill="#fff"/><rect x="155" y="330" width="20" height="12" fill="#fff"/>`;
    else legs = `<rect x="122" y="268" width="26" height="76" rx="5" fill="${lg.c}"/><rect x="152" y="268" width="26" height="76" rx="5" fill="${lg.c}"/>
      ${lg.leg === 'check' ? `<g stroke="${lg.c2}" stroke-width="2" opacity=".85"><path d="M122 285h56M122 305h56M122 325h56"/><path d="M131 268v76M141 268v76M161 268v76M171 268v76"/></g>` : ''}
      <path d="M150 272v70" stroke="${dk(lg.c)}" stroke-width="1.5"/>`;
    const shoes = `<ellipse cx="133" cy="347" rx="17" ry="7" fill="${sh.shoe}" stroke="${dk(sh.shoe)}"/><ellipse cx="167" cy="347" rx="17" ry="7" fill="${sh.shoe}" stroke="${dk(sh.shoe)}"/>`;
    const TORSO = fem ? 'M116 186 Q150 174 184 186 L180 226 Q188 250 190 272 L110 272 Q112 250 120 226 Z' : 'M112 186 Q150 172 188 186 L192 272 L108 272 Z';
    let torso = `<path d="${TORSO}" fill="${tp.c}" stroke="${dk(tp.c)}" stroke-width="1.5"/>`;
    if (tp.top === 'polo') torso += `<path d="M138 178 L150 196 L162 178 L158 176 L150 186 L142 176 Z" fill="${shade(tp.c, -0.12)}"/><circle cx="150" cy="200" r="1.8" fill="${dk(tp.c)}"/><circle cx="150" cy="208" r="1.8" fill="${dk(tp.c)}"/>`;
    if (tp.top === 'qzip') torso += `<path d="M138 176 Q150 170 162 176 L160 186 Q150 182 140 186 Z" fill="${dk(tp.c)}"/><path d="M150 182 V214" stroke="#d9dde2" stroke-width="2"/><rect x="147" y="212" width="6" height="5" fill="#d9dde2"/>`;
    if (tp.top === 'argyle') torso += `<clipPath id="ta"><path d="${TORSO}"/></clipPath><g clip-path="url(#ta)">${[0, 1, 2].map(r => [0, 1, 2, 3].map(c => `<path d="M${108 + c * 28} ${200 + r * 28} l14 -14 l14 14 l-14 14 z" fill="${(r + c) % 2 ? tp.c2 : shade(tp.c, 0.15)}" opacity=".9"/>`).join('')).join('')}</g><path d="M140 178 L150 192 L160 178" fill="none" stroke="${dk(tp.c)}" stroke-width="3"/>`;
    if (tp.top === 'rain') torso += `<path d="M150 178 V270" stroke="#555" stroke-width="2"/><path d="M128 178 Q150 160 172 178" fill="none" stroke="${shade(tp.c, 0.2)}" stroke-width="5"/><rect x="118" y="230" width="18" height="10" rx="2" fill="${shade(tp.c, 0.15)}"/><rect x="164" y="230" width="18" height="10" rx="2" fill="${shade(tp.c, 0.15)}"/>`;
    if (gl.gilet) {
      // a body warmer sits over the top: no sleeves, a zip, a collar, quilting on the puffer styles
      const gc = gl.c, GIL = fem ? 'M118 184 Q150 176 182 184 L178 226 Q186 250 188 272 L112 272 Q114 250 122 226 Z' : 'M114 184 Q150 174 186 184 L190 272 L110 272 Z';
      torso += `<clipPath id="gv"><path d="${GIL}"/></clipPath><path d="${GIL}" fill="${gc}" stroke="${dk(gc)}" stroke-width="1.5"/>
        <g clip-path="url(#gv)">${gl.gilet === 'quilt' ? [0, 1, 2, 3, 4].map(i => `<path d="M108 ${196 + i * 16} H192" stroke="${dk(gc)}" stroke-width="2" opacity=".6"/>`).join('') : ''}
        ${gl.trim ? `<path d="M108 270 H192" stroke="${gl.trim}" stroke-width="4"/>` : ''}</g>
        <path d="M136 176 Q150 186 164 176 L166 168 Q150 176 134 168 Z" fill="${shade(gc, -0.1)}" stroke="${dk(gc)}"/>
        <path d="M150 178 V270" stroke="${gl.trim || shade(gc, 0.35)}" stroke-width="2"/><rect x="147" y="186" width="6" height="7" rx="1" fill="${gl.trim || '#d9dde2'}"/>
        <rect x="120" y="236" width="14" height="3" rx="1.5" fill="${dk(gc)}"/><rect x="166" y="236" width="14" height="3" rx="1.5" fill="${dk(gc)}"/>`;
    }
    const sleeve = tp.top === 'polo' ? 'short' : 'long';
    const arms = sleeve === 'short'
      ? `<path d="M112 188 L94 214 L104 222 L118 200 Z" fill="${tp.c}" stroke="${dk(tp.c)}"/><rect x="92" y="216" width="13" height="38" rx="6" fill="${skin}" transform="rotate(-8 98 216)"/>
         <path d="M188 188 L206 214 L196 222 L182 200 Z" fill="${tp.c}" stroke="${dk(tp.c)}"/><rect x="195" y="216" width="13" height="38" rx="6" fill="${skin}" transform="rotate(8 202 216)"/>`
      : `<rect x="92" y="190" width="16" height="66" rx="8" fill="${tp.c}" stroke="${dk(tp.c)}" transform="rotate(-10 100 190)"/><rect x="192" y="190" width="16" height="66" rx="8" fill="${tp.c}" stroke="${dk(tp.c)}" transform="rotate(10 200 190)"/>`;
    const gHand = (cx, cy) => gv.glove === 'mitt'
      ? `<ellipse cx="${cx}" cy="${cy + 1}" rx="11" ry="10" fill="${gv.c}" stroke="${dk(gv.c)}"/><rect x="${cx - 10}" y="${cy - 11}" width="20" height="5" rx="2.5" fill="${gv.tab}"/>`
      : `<circle cx="${cx}" cy="${cy}" r="8" fill="${gv.c}" stroke="${dk(gv.c)}"/><rect x="${cx - 6}" y="${cy - 9}" width="12" height="4" rx="2" fill="${gv.tab}"/>${gv.perf ? `<circle cx="${cx - 3}" cy="${cy + 2}" r=".9" fill="${dk(gv.c)}"/><circle cx="${cx}" cy="${cy + 3}" r=".9" fill="${dk(gv.c)}"/><circle cx="${cx + 3}" cy="${cy + 2}" r=".9" fill="${dk(gv.c)}"/>` : ''}${gv.grip ? `<path d="M${cx - 5} ${cy + 1} h10 M${cx - 5} ${cy + 4} h10" stroke="${gv.tab}" stroke-width="1" opacity=".7"/>` : ''}`;
    const bare = gv.glove === 'pair' || gv.glove === 'mitt' ? gHand(104, 258) : `<circle cx="104" cy="258" r="8" fill="${skin}"/>`;
    const watch = !wt.watch ? '' : `<g transform="rotate(-10 100 246)"><rect x="92" y="242" width="17" height="7" rx="2" fill="${wt.watch === 'dial' ? wt.c : shade(wt.c, -0.05)}" stroke="${dk(wt.c)}"/>
      ${wt.watch === 'gps' ? `<rect x="94" y="238.5" width="13" height="13" rx="4" fill="${wt.bezel || wt.c}" stroke="${dk(wt.c)}"/><rect x="96" y="240.5" width="9" height="9" rx="2.5" fill="${wt.face}"/><path d="M98 245 h5" stroke="#3fae29" stroke-width="1.4"/>`
        : `<circle cx="100.5" cy="245.5" r="7" fill="${wt.c}" stroke="${dk(wt.c)}"/><circle cx="100.5" cy="245.5" r="5.2" fill="${wt.face}"/><path d="M100.5 245.5 V241.8 M100.5 245.5 L103 246.8" stroke="${wt.face === '#f4f4f0' ? '#222' : '#f4f4f0'}" stroke-width="1"/>`}</g>`;
    const hands = `${bare}${watch}${gHand(198, 258)}`;
    const club = `<path d="M198 256 L232 120" stroke="#9aa0a6" stroke-width="3" stroke-linecap="round"/><path d="M226 118 q10 -10 22 -2 q2 8 -8 12 z" fill="#222"/>`;
    const neck = `<rect x="141" y="160" width="18" height="20" fill="${skin}"/>`;
    const head = `<circle cx="150" cy="138" r="30" fill="${skin}"/><circle cx="120" cy="140" r="6" fill="${skin}"/><circle cx="180" cy="140" r="6" fill="${skin}"/>
      <circle cx="139" cy="140" r="3" fill="#2b2b2b"/><circle cx="161" cy="140" r="3" fill="#2b2b2b"/><path d="M140 153 Q150 161 160 153" fill="none" stroke="#7a3b2a" stroke-width="2.5" stroke-linecap="round"/>
      <circle cx="133" cy="150" r="4" fill="#e88" opacity=".25"/><circle cx="167" cy="150" r="4" fill="#e88" opacity=".25"/>`;
    const HS = HAIRSTYLES[Math.min(HAIRSTYLES.length - 1, defaultStyle(w))];
    const hairBack = HS[2] === 'AFRO' ? `<circle cx="150" cy="128" r="42" fill="${hairC}"/>` : HS[2] === 'BUN' ? `<circle cx="150" cy="100" r="12" fill="${hairC}"/><circle cx="150" cy="100" r="12" fill="none" stroke="${shade(hairC, -0.25)}" stroke-width="1.5"/>` : HS[2] ? `<path d="${HS[2]}" fill="${hairC}"/>` : '';
    const curls = [[124, 124], [131, 113], [141, 107], [152, 105], [163, 107], [172, 113], [178, 123]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="8" fill="${hairC}"/>`).join('');
    const hair = HS[1] === 'C' ? curls : HS[1] ? `<path d="${HS[1]}" fill="${hairC}"/>` + (defaultStyle(w) === 6 ? `<circle cx="178" cy="126" r="5" fill="${shade(hairC, 0.2)}"/>` : '') : '';
    const hairOld = fem
      ? `<path d="M120 140 Q118 104 150 104 Q182 104 180 140 Q174 116 150 116 Q126 116 120 140 Z" fill="${hairC}"/><path d="M176 122 Q200 130 196 166 Q192 182 184 176 Q190 150 172 132 Z" fill="${hairC}"/><circle cx="178" cy="126" r="5" fill="${shade(hairC, 0.25)}"/>`
      : `<path d="M122 132 Q124 106 150 106 Q176 106 178 132 Q170 118 150 118 Q130 118 122 132 Z" fill="${hairC}"/>`;
    const lashes = fem ? `<path d="M134 136 l-3 -3 M137 135 l-1 -4 M166 136 l3 -3 M163 135 l1 -4" stroke="#2b2b2b" stroke-width="1.4"/>` : '';
    let hat = '';
    if (hd.hat === 'cap') hat = `<path d="M118 128 Q120 96 150 96 Q180 96 182 128 Z" fill="${hd.c}" stroke="${dk(hd.c)}"/><path d="M118 127 Q150 118 196 130 Q170 138 118 132 Z" fill="${shade(hd.c, -0.12)}"/><circle cx="150" cy="97" r="3" fill="${dk(hd.c)}"/>`;
    if (hd.hat === 'visor') hat = hair + `<rect x="118" y="116" width="64" height="9" rx="4" fill="${hd.c}" stroke="#ccc"/><path d="M118 124 Q150 116 196 128 Q170 136 118 130 Z" fill="${hd.c}" stroke="#ccc"/>`;
    if (hd.hat === 'bucket') hat = `<path d="M126 124 L132 98 Q150 92 168 98 L174 124 Z" fill="${hd.c}" stroke="${dk(hd.c)}"/><ellipse cx="150" cy="125" rx="40" ry="8" fill="${shade(hd.c, -0.08)}" stroke="${dk(hd.c)}"/>`;
    if (hd.hat === 'beanie') hat = `<path d="M120 126 Q120 94 150 94 Q180 94 180 126 Z" fill="${hd.c}"/><rect x="118" y="118" width="64" height="12" rx="5" fill="${shade(hd.c, -0.15)}"/><circle cx="150" cy="90" r="9" fill="#fff"/>`;
    if (hd.hat === 'flat') hat = `<path d="M118 126 Q122 104 150 104 Q178 104 186 120 Q194 126 186 128 L118 130 Z" fill="${hd.c}" stroke="${dk(hd.c)}"/><path d="M124 112 L180 118" stroke="${shade(hd.c, 0.15)}" stroke-width="2" opacity=".6"/>`;
    if (hd.hat === 'bandana') hat = `<path d="M119 128 Q120 100 150 99 Q180 100 181 128 Q166 118 150 118 Q134 118 119 128 Z" fill="${hd.c}" stroke="${dk(hd.c)}"/>${[0, 1, 2, 3, 4].map(i => `<circle cx="${130 + i * 10}" cy="${110 + (i % 2) * 4}" r="1.6" fill="${hd.c2}"/>`).join('')}<path d="M180 124 L196 120 L192 128 Z M180 126 L194 136 L186 138 Z" fill="${hd.c}" stroke="${dk(hd.c)}"/>`;
    if (hd.hat !== 'visor') hat = hair + hat;
    let bag;
    const bx = 214, by = 196;
    if (bg.bag === 'carry') bag = `<path d="M${bx + 8} ${by + 140} l-12 18 M${bx + 30} ${by + 140} l12 18" stroke="#888" stroke-width="3"/><rect x="${bx}" y="${by}" width="38" height="140" rx="12" fill="${bg.c}"/><rect x="${bx + 4}" y="${by + 70}" width="30" height="30" rx="6" fill="${shade(bg.c, 0.18)}"/>`;
    else if (bg.bag === 'cart') bag = `<rect x="${bx - 2}" y="${by - 6}" width="44" height="150" rx="10" fill="${bg.c}"/><rect x="${bx + 4}" y="${by + 40}" width="32" height="50" rx="6" fill="${shade(bg.c, 0.2)}"/><rect x="${bx - 2}" y="${by + 128}" width="44" height="16" rx="6" fill="${shade(bg.c, -0.2)}"/>`;
    else bag = `<rect x="${bx - 4}" y="${by - 10}" width="48" height="156" rx="14" fill="${bg.c}"/><rect x="${bx - 4}" y="${by + 30}" width="48" height="14" fill="${bg.c2}"/><rect x="${bx - 4}" y="${by + 100}" width="48" height="14" fill="${bg.c2}"/><rect x="${bx + 6}" y="${by + 54}" width="28" height="36" rx="4" fill="${shade(bg.c, 0.18)}"/>`;
    const clubsInBag = `<g stroke="#9aa0a6" stroke-width="2.5">${[6, 16, 26, 34].map((d, i) => `<path d="M${bx + d} ${by + 4} L${bx + d - 4 + i * 2} ${by - 30 - (i % 2) * 8}"/>`).join('')}</g>
      ${[6, 16, 26, 34].map((d, i) => `<rect x="${bx + d - 9 + i * 2}" y="${by - 42 - (i % 2) * 8}" width="12" height="12" rx="4" fill="${['#e3b23c', '#2f6b45', '#1d2b4f', '#c0392b'][i]}"/>`).join('')}`;
    const ball = `<circle cx="96" cy="350" r="7" fill="${bl.ball}" stroke="rgba(0,0,0,.3)"/>`;
    const rd = L('ride');
    const wide = rd.ride === 'buggy';
    let ride = '', hideBag = false;
    if (rd.ride === 'push' || rd.ride === 'electric') {
      const el = rd.ride === 'electric';
      ride = `<path d="M${bx + 19} ${by + 150} L${bx + 2} ${by + 172} M${bx + 19} ${by + 150} L${bx + 40} ${by + 172} M${bx + 30} ${by + 20} L${bx + 70} ${by - 20}" stroke="${rd.c}" stroke-width="5" stroke-linecap="round"/>
        <rect x="${bx + 62}" y="${by - 30}" width="18" height="10" rx="4" fill="${rd.c}"/>
        <circle cx="${bx + 2}" cy="${by + 172}" r="${el ? 13 : 10}" fill="#222" stroke="#666" stroke-width="3"/><circle cx="${bx + 40}" cy="${by + 172}" r="${el ? 13 : 10}" fill="#222" stroke="#666" stroke-width="3"/>
        ${el ? `<rect x="${bx + 8}" y="${by + 140}" width="24" height="14" rx="3" fill="#3fae29"/><circle cx="${bx + 74}" cy="${by - 22}" r="2.5" fill="#3fae29"/>` : ''}`;
    }
    let back = '';
    if (rd.ride === 'buggy') {
      hideBag = true;
      const pt = L('paint'), wh = L('wheels'), xs = new Set(w.extras || []);
      const body = pt.paint || rd.c, roof = pt.roof || rd.roof;
      const wheel = cx => { const r = 20 + (wh.big || 0); return `<circle cx="${cx}" cy="${348 - r}" r="${r}" fill="${wh.tyre}" ${wh.knob ? `stroke="${wh.tyre}" stroke-width="4" stroke-dasharray="3 3"` : ''}/>${wh.wall ? `<circle cx="${cx}" cy="${348 - r}" r="${r - 6}" fill="none" stroke="${wh.wall}" stroke-width="3"/>` : ''}<circle cx="${cx}" cy="${348 - r}" r="9" fill="${wh.hub}"/>${wh.spokes ? Array.from({ length: wh.spokes }, (_, i) => { const a = i / wh.spokes * 6.283; return `<path d="M${cx} ${348 - r} l${(Math.cos(a) * (r - 7)).toFixed(1)} ${(Math.sin(a) * (r - 7)).toFixed(1)}" stroke="${wh.hub}" stroke-width="2"/>`; }).join('') : ''}`; };
      const bodyPath = 'M196 262 Q194 236 222 232 L290 232 Q312 232 312 262 L312 316 Q312 326 302 326 L204 326 Q194 326 194 316 Z';
      const deco = (pt.stripe ? `<path d="M196 292 H312" stroke="${pt.stripe}" stroke-width="5"/>` : '')
        + (pt.check ? `<clipPath id="bk"><path d="${bodyPath}"/></clipPath><g clip-path="url(#bk)">${Array.from({ length: 24 }, (_, i) => (i % 2 === Math.floor(i / 12) % 2) ? `<rect x="${194 + (i % 12) * 10}" y="${296 + Math.floor(i / 12) * 10}" width="10" height="10" fill="${pt.check}"/>` : '').join('')}</g>` : '');
      const extras = (xs.has('x_flag') ? `<path d="M206 132 V96" stroke="#9aa0a6" stroke-width="2"/><path d="M206 96 L232 104 L206 112 Z" fill="${pt.stripe || '#e3b23c'}"/>` : '')
        + (xs.has('x_brella') ? `<path d="M318 168 V118" stroke="#555" stroke-width="3"/><path d="M296 124 Q318 96 340 124 Z" fill="#3fae29"/><path d="M296 124 Q307 116 318 124 Q329 116 340 124" fill="none" stroke="#fff" stroke-width="1.5"/>` : '')
        + (xs.has('x_cup') ? `<rect x="286" y="216" width="13" height="17" rx="2" fill="#f4f4f0" stroke="#555"/><path d="M294 216 L298 205" stroke="#e8483b" stroke-width="2"/><rect x="283" y="230" width="19" height="4" rx="1" fill="#2a2d33"/>` : '')
        + (xs.has('x_cool') ? `<rect x="314" y="290" width="28" height="24" rx="3" fill="#2e7fd1"/><rect x="314" y="290" width="28" height="7" rx="2" fill="#f4f4f0"/><rect x="324" y="286" width="8" height="4" rx="1" fill="#9aa0a6"/>` : '')
        + (xs.has('x_gps') ? `<path d="M300 172 L292 188" stroke="#9aa0a6" stroke-width="3"/><rect x="278" y="186" width="26" height="18" rx="2" fill="#111" stroke="#9aa0a6"/><rect x="281" y="189" width="20" height="12" fill="#3fae29" opacity=".85"/>` : '')
        + (xs.has('x_card') ? `<rect x="262" y="150" width="18" height="24" fill="#fff" stroke="#999"/><path d="M265 156h12M265 161h12M265 166h9" stroke="#aaa"/><rect x="268" y="146" width="6" height="5" fill="#9aa0a6"/>` : '')
        + (xs.has('x_speaker') ? `<rect x="214" y="142" width="22" height="12" rx="3" fill="#222"/><circle cx="220" cy="148" r="3" fill="#555"/><circle cx="230" cy="148" r="3" fill="#555"/>` : '');
      back = `<g transform="translate(34 0)">
        <rect x="200" y="132" width="112" height="10" rx="5" fill="${roof}"/>
        <path d="M206 142 L206 262 M300 142 L300 262" stroke="#9aa0a6" stroke-width="4"/>
        <path d="${bodyPath}" fill="${body}" stroke="${shade(body, -0.3)}" stroke-width="2"/>${deco}
        <rect x="226" y="212" width="50" height="22" rx="6" fill="#2a2d33"/><rect x="220" y="244" width="62" height="18" rx="5" fill="#3a3d44"/>
        <rect x="300" y="168" width="22" height="110" rx="9" fill="${bg.c}"/>${[0, 1, 2].map(i => `<rect x="${302 + i * 6}" y="${150 - i * 6}" width="6" height="18" rx="2" fill="${['#e3b23c', '#2f6b45', '#c0392b'][i]}"/>`).join('')}
        ${wheel(222)}${wheel(292)}${extras}
        <rect x="240" y="276" width="34" height="12" rx="3" fill="#fff"/><text x="257" y="285" text-anchor="middle" font-family="system-ui,sans-serif" font-size="7" font-weight="800" fill="#16241c">GPAI</text></g>`;
    }
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="56 70 ${wide ? 320 : 270} 300" width="${size}" height="${size * 300 / (wide ? 320 : 270)}">
      <ellipse cx="170" cy="352" rx="110" ry="12" fill="rgba(0,0,0,.18)"/>${back}${hideBag ? '' : clubsInBag + bag + ride}${legs}${shoes}${arms}${torso}${neck}${hairBack}${head}${lashes}${eyes}${hat}${hands}${club}${ball}</svg>`;
  }
  function shade(hex, amt) {
    const n = parseInt(hex.slice(1), 16); let r = n >> 16, g = (n >> 8) & 255, b = n & 255;
    const f = v => Math.max(0, Math.min(255, Math.round(amt < 0 ? v * (1 + amt) : v + (255 - v) * amt)));
    return '#' + [f(r), f(g), f(b)].map(v => v.toString(16).padStart(2, '0')).join('');
  }

  function golferTitle(stats) {
    if (stats.aces) return 'Hole-in-One Hero';
    if (stats.best !== null && stats.best <= -8) return 'Birdie Machine';
    if (stats.streak >= 7) return 'Seven-Day Stalwart';
    if (stats.best !== null && stats.best <= -3) return 'Red Number Regular';
    if (stats.streak >= 3) return 'Daily Grinder';
    return 'Weekend Warrior';
  }
  // Wild Nine Index: a for-fun handicap, the average of your best recent official rounds (to par)
  function indexRounds() {
    const out = [];
    for (let d = dayNo; d >= 1 && out.length < 20; d--) { const r = store.get('wildnine-' + seedFor(d)); if (r && typeof r.tp === 'number') out.push({ d, tp: r.tp }); }
    return out;
  }
  function wildIndex() {
    const rs = indexRounds(), n = rs.length;
    if (n < 3) return null;
    const use = n <= 5 ? 1 : n <= 8 ? 2 : n <= 11 ? 3 : n <= 14 ? 4 : n <= 16 ? 5 : n <= 18 ? 6 : n === 19 ? 7 : 8;
    const best = rs.map(r => r.tp).sort((a, b) => a - b).slice(0, use);
    return Math.round(best.reduce((a, b) => a + b, 0) / use * 0.96 * 10) / 10;
  }
  const fmtIdx = i => i == null ? '–' : (i > 0 ? '+' : i < 0 ? '−' : '') + Math.abs(i).toFixed(1);
  function myStats() {
    const best = store.get('wildnine-best'), hof = store.get('wildnine-hof') || [];
    return { best: best ? best.tp : null, streak: streakNow(), earned: wallet().earned, aces: hof.length, index: wildIndex(), rounds: indexRounds().length };
  }

  // a code that rebuilds the golfer from a link: one character per slot, the skin tone, best score and name
  function golferCode(w, stats) {
    const chars = SLOTS.map(s => { const list = ITEMS.filter(i => i.slot === s.k); return Math.max(0, list.findIndex(i => i.id === w.eq[s.k])).toString(36); }).join('');
    const best = stats.best === null ? 'zz' : (stats.best + 100).toString(36).padStart(2, '0');
    const name = (w.name || 'Golfer').replace(/[^A-Za-z0-9]/g, '').slice(0, 14) || 'Golfer';
    const mask = EXTRAS.reduce((m, x, i) => m | ((w.extras || []).includes(x.id) ? 1 << i : 0), 0).toString(36).padStart(2, '0');
    const ix = stats.index == null ? 'zz' : Math.max(0, Math.min(1294, Math.round(stats.index * 10) + 300)).toString(36).padStart(2, '0');
    return `${chars}${(w.skin || 0).toString(36)}${w.body === 'f' ? 'f' : 'm'}${(w.hair || 0).toString(36)}${defaultStyle(w).toString(36)}${ix}${best}${Math.min(35, stats.streak).toString(36)}${mask}-${name}`;
  }
  function parseGolfer(code) {
    const m0 = new RegExp(`^([0-9a-z]{${SLOTS.length}})([0-9a-z])([mf])([0-9a-z])([0-9a-z])([0-9a-z]{2})([0-9a-z]{2})([0-9a-z])([0-9a-z]{2})-([A-Za-z0-9]{1,14})$`).exec(code);
    const m = m0 && [m0[0], m0[1], m0[2], m0[3], m0[4], m0[7], m0[8], m0[9], m0[10]];
    const hsx = m0 ? parseInt(m0[5], 36) : 0, ixx = m0 && m0[6] !== 'zz' ? (parseInt(m0[6], 36) - 300) / 10 : null;
    if (!m) return null;
    const eq = {};
    SLOTS.forEach((s, i) => { const list = ITEMS.filter(x => x.slot === s.k); eq[s.k] = (list[parseInt(m[1][i], 36)] || list[0]).id; });
    return { w: { eq, skin: Math.min(SKINS.length - 1, parseInt(m[2], 36)), body: m[3], hair: Math.min(HAIRS.length - 1, parseInt(m[4], 36)), hs: Math.min(HAIRSTYLES.length - 1, hsx), name: m[8], extras: EXTRAS.filter((x, i) => parseInt(m[7] || '0', 36) & (1 << i)).map(x => x.id) }, stats: { best: m[5] === 'zz' ? null : parseInt(m[5], 36) - 100, streak: parseInt(m[6], 36), aces: 0, index: ixx } };
  }

  function golferCardSvg(w, stats, shared) {
    const title = golferTitle(stats), name = esc(w.name || 'Your golfer');
    const best = stats.best === null ? '–' : fmtPar(stats.best);
    const th = look(w, 'card').theme;
    const bg = th === 'th-royal' ? ['#13204a', '#2a3a73', '#e3b23c'] : th === 'th-links' ? ['#b8925a', '#e7d3a6', '#0f3b23'] : ['#0f3b23', '#1f6a3a', '#e3b23c'];
    const g = golferSvg(w, 200).replace('<svg ', '<svg x="80" y="96" ');
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 560" width="360" height="560">
      <defs><linearGradient id="bgr" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${bg[0]}"/><stop offset="1" stop-color="${bg[1]}"/></linearGradient></defs>
      <rect width="360" height="560" rx="26" fill="url(#bgr)"/><rect x="10" y="10" width="340" height="540" rx="20" fill="none" stroke="${bg[2]}" stroke-width="3"/>
      <text x="180" y="44" text-anchor="middle" font-family="system-ui,sans-serif" font-size="13" font-weight="700" letter-spacing="3" fill="${bg[2]}">WILD NINE GOLFER</text>
      <text x="180" y="80" text-anchor="middle" font-family="Georgia,serif" font-size="30" font-weight="700" fill="#fff">${name}</text>
      <rect x="95" y="90" width="170" height="24" rx="12" fill="${bg[2]}"/><text x="180" y="107" text-anchor="middle" font-family="system-ui,sans-serif" font-size="13" font-weight="800" fill="${bg[0]}">${esc(title)}</text>
      <circle cx="180" cy="280" r="120" fill="rgba(255,255,255,.08)"/>${g}
      <g font-family="system-ui,sans-serif" text-anchor="middle" fill="#fff">
        <rect x="24" y="438" width="96" height="60" rx="12" fill="rgba(0,0,0,.22)"/><text x="72" y="470" font-size="24" font-weight="800">${best}</text><text x="72" y="489" font-size="10" opacity=".75">BEST ROUND</text>
        <rect x="132" y="438" width="96" height="60" rx="12" fill="rgba(0,0,0,.22)"/><text x="180" y="470" font-size="24" font-weight="800">${stats.streak || 0}</text><text x="180" y="489" font-size="10" opacity=".75">DAY STREAK</text>
        <rect x="240" y="438" width="96" height="60" rx="12" fill="rgba(0,0,0,.22)"/><text x="288" y="470" font-size="24" font-weight="800">${fmtIdx(stats.index)}</text><text x="288" y="489" font-size="10" opacity=".75">W9 INDEX</text>
      </g>
      <text x="180" y="526" text-anchor="middle" font-family="system-ui,sans-serif" font-size="13" font-weight="700" fill="${bg[2]}">golfpriceai.com/play/wild-nine</text>
      <text x="180" y="543" text-anchor="middle" font-family="Georgia,serif" font-size="11" font-style="italic" fill="#fff" opacity=".75">Full Swing. Not full price.</text></svg>`;
  }
  function svgToPng(svg, W, H) {
    W = W || 720; H = H || 1120;
    return new Promise(res => {
      const img = new Image();
      img.onload = () => { try { const c = document.createElement('canvas'); c.width = W; c.height = H; c.getContext('2d').drawImage(img, 0, 0, W, H); res(c.toDataURL('image/png')); } catch (e) { res(null); } };
      img.onerror = () => res(null);
      img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
    });
  }

  // ---------- Pro Shop ----------
  function priceLine(it) {
    if (it.game) return '<span class="ps-real">Game exclusive</span>';
    const p = it.p && SHOP_P[it.p];
    const txt = p && p.n >= 15 && p.from >= 3 ? `See the real one, from ${money(p.from)} today` : 'See the real ones';
    return `<a class="ps-real" href="${SITE}/shop.html?${it.link}" target="_blank" rel="noopener">${txt}</a>`;
  }
  function swatch(it, w) {
    const L = it.look;
    if (it.slot === 'ball') return `<span class="sw sw-ball" style="background:${L.ball}"></span>`;
    if (it.slot === 'trail') return `<span class="sw sw-trail ${L.trail || 'none'}" ${L.trail === 'season' ? `style="background:linear-gradient(90deg,transparent,${L.c})"` : ''}></span>`;
    if (it.slot === 'card') return `<span class="sw sw-card ${L.theme || 'th-classic'}"></span>`;
    if (it.slot === 'ride' && !L.ride) return '<span class="sw sw-walk">On foot</span>';
    const tw = { ...w, eq: { ...w.eq, [it.slot]: it.id } };
    if ((it.slot === 'paint' || it.slot === 'wheels') && ITEM[tw.eq.ride].look.ride !== 'buggy') tw.eq.ride = 'buggy';
    if (it.slot === 'eyes' && !L.shades) return '<span class="sw sw-walk">Bare eyes</span>';
    if (it.slot === 'watch' && !L.watch) return '<span class="sw sw-walk">Bare wrist</span>';
    if (it.slot === 'layer' && !L.gilet) return '<span class="sw sw-walk">Just your top</span>';
    // small kit gets a close-up so you can actually see it
    const zoom = it.slot === 'eyes' ? '112 104 76 64' : it.slot === 'head' ? '104 76 100 96' : it.slot === 'watch' ? '78 222 50 46' : it.slot === 'glove' ? (L.glove === 'one' ? '170 228 56 52' : '84 226 136 46') : null;
    if (zoom) return `<span class="sw sw-golfer sw-zoom">${golferSvg(tw, 64).replace(/viewBox="[^"]+"/, `viewBox="${zoom}"`).replace(/height="[^"]+"/, 'height="64"')}</span>`;
    return `<span class="sw sw-golfer">${golferSvg(tw, 64)}</span>`;
  }

  // caddie cards you can buy with Birdies; only one comes into each round, so the game never gets easy
  const CC_COST = { mulligan: 12, tailwind: 8, bigstick: 10, laser: 10, sandwizard: 6, gimme: 10, bounceback: 12, stillair: 8, steady: 10 };
  const locker = () => wallet().cards || {};
  const lockerCount = () => Object.values(locker()).reduce((a, b) => a + b, 0);
  let shopTab = 'head', shopTabX = 0;
  function showShop(back) {
    const w = wallet();
    const nowDrop = ITEMS.filter(i => i.drop === monthKey());
    const hasBuggy = w.owned.some(id => ITEM[id] && ITEM[id].look.ride === 'buggy');
    const items = shopTab === 'cc' ? [] : shopTab === 'new' ? nowDrop : shopTab === 'buggy' ? ITEMS.filter(i => i.slot === 'paint' || i.slot === 'wheels') : ITEMS.filter(i => i.slot === shopTab);
    const nextDrop = DROPS[monthKey(1)];
    const goal = w.goal && ITEM[w.goal] && !w.owned.includes(w.goal) ? ITEM[w.goal] : null;
    overlay(`<div class="kicker">The Pro Shop</div><h2>${bz(w.bal, true)} <small class="bzw">Birdies</small></h2>
      <p class="fine">Earn Birdies by playing: 2 for today's course, 1 for every shot under par, streak bonuses, and 50 for a Hole 10 ace. Kit is looks only and never changes a shot. Caddie cards are the one thing that helps, so you can bring just one into a round. Nothing here costs real money: every Birdie is earned on the course. </p>
      ${w.gift ? '<div class="done">Welcome gift: 5 Birdies to get you started.</div>' : ''}
      <div class="ps-preview">${golferSvg(w, 140)}<button class="ghost" id="myGolfer">My golfer card</button></div>
      ${goal ? `<div class="goal"><b>Saving for: ${esc(goal.name)}</b><div class="se-bar"><i style="width:${Math.min(100, w.bal / goal.cost * 100)}%"></i></div><span>${w.bal} of ${goal.cost} Birdies${w.bal >= goal.cost ? ' \u00B7 you can buy it now' : ''}</span></div>` : ''}
      <div class="tabwrap"><button class="tabarr l" aria-label="Earlier categories">&lsaquo;</button><div class="tabs"><button class="tab ${shopTab === 'new' ? 'on' : ''}" data-t="new">New this month</button>${SLOTS.filter(s => !s.buggy).map(s => `<button class="tab ${s.k === shopTab ? 'on' : ''}" data-t="${s.k}">${s.label}</button>`).join('')}<button class="tab ${shopTab === 'buggy' ? 'on' : ''}" data-t="buggy">Buggy upgrades</button><button class="tab ${shopTab === 'cc' ? 'on' : ''}" data-t="cc">Caddie cards</button></div><button class="tabarr r" aria-label="More categories">&rsaquo;</button></div>
      ${shopTab === 'cc' ? `<p class="fine">Cards wait in your locker. At the first tee of a solo round you can bring <b>one</b> with you, so they help without making the game easy. In your locker: ${lockerCount()}.</p><div class="ps-grid">${E.CARD_IDS.map(id => { const C = E.CARDS[id], have = (w.cards || {})[id] || 0; return `<div class="ps-item"><span class="sw sw-cc"><b>${esc(C.name)}</b></span><span class="ps-real">${esc(C.desc)}</span>${have ? `<em class="newb">In locker: ${have}</em>` : ''}<button class="ps-btn buy" data-cc="${id}" ${w.bal >= CC_COST[id] ? '' : 'disabled'}>${bz(CC_COST[id])}</button></div>`; }).join('')}</div>` : ''}
      ${shopTab === 'buggy' ? `<p class="fine">${hasBuggy ? 'Make it yours. Paint and wheels swap freely; extras stack, so fit as many as you like.' : 'These fit the golf buggy. Save up for the buggy first (in Rides), then kit it out.'}</p>` : ''}
      ${shopTab === 'new' ? `<p class="fine">A new set lands on the 1st of every month and stays in the shop for good, so you never miss out.${nextDrop ? ` Coming next month: ${nextDrop.map(i => esc(i.name)).join(', ')}.` : ''}</p>${nowDrop.length ? '' : '<div class="done">No new set this month. The next one lands on the 1st; until then, everything is in the main tabs.</div>'}` : ''}
      <div class="ps-grid">${items.map(it => {
        const own = w.owned.includes(it.id), on = w.eq[it.slot] === it.id, locked = (it.slot === 'paint' || it.slot === 'wheels') && !hasBuggy && !own, can = w.bal >= it.cost && !locked;
        return `<div class="ps-item ${on ? 'on' : ''} ${it.star ? 'bigone' : ''}">${it.drop ? '<em class="newb">New</em>' : ''}${it.star ? '<em class="starb">Big one</em>' : ''}${swatch(it, w)}<b>${esc(it.name)}</b>
          ${on ? `<button class="ps-btn eq" disabled>${['ride', 'paint', 'wheels'].includes(it.slot) ? 'In use' : 'Wearing'}</button>` : own ? `<button class="ps-btn" data-eq="${it.id}">Use</button>` : (it.season && !window.WN_TEST) ? '<button class="ps-btn" disabled>Season reward</button>' : locked ? '<button class="ps-btn" disabled>Needs the buggy</button>' : can ? `<button class="ps-btn buy" data-buy="${it.id}">${bz(it.cost)}</button>` : `<button class="ps-btn save ${w.goal === it.id ? 'on' : ''}" data-goal="${it.id}">${w.goal === it.id ? 'Saving for this' : `Save for it: ${bz(it.cost)}`}</button>`}
          ${it.season ? `<span class="ps-real">${esc(seasonInfo(it.season).name)}</span>` : priceLine(it)}</div>`; }).join('')}</div>
      ${shopTab === 'buggy' ? `<div class="kicker" style="margin-top:12px">Extras: fit as many as you like</div><div class="ps-grid">${EXTRAS.map(x => {
        const own = (w.xown || []).includes(x.id), fit = (w.extras || []).includes(x.id);
        const tw = { ...w, eq: { ...w.eq, ride: hasBuggy && ITEM[w.eq.ride].look.ride === 'buggy' ? w.eq.ride : 'buggy' }, extras: [x.id] };
        return `<div class="ps-item ${fit ? 'on' : ''}"><span class="sw sw-golfer">${golferSvg(tw, 64)}</span><b>${esc(x.name)}</b><span class="ps-real">${esc(x.blurb)}</span>
          ${own ? `<button class="ps-btn ${fit ? 'eq' : ''}" data-fit="${x.id}">${fit ? 'Fitted \u00B7 remove' : 'Fit it'}</button>` : !hasBuggy ? '<button class="ps-btn" disabled>Needs the buggy</button>' : `<button class="ps-btn buy" data-xbuy="${x.id}" ${w.bal >= x.cost ? '' : 'disabled'}>${bz(x.cost)}</button>`}</div>`; }).join('')}</div>` : ''}
      <button class="ghost" id="psBack">Back</button>`);
    $$('[data-cc]').forEach(b => b.onclick = once(() => {
      const w2 = wallet(), id = b.dataset.cc; if (w2.bal < CC_COST[id]) return;
      w2.bal -= CC_COST[id]; w2.cards = { ...(w2.cards || {}), [id]: ((w2.cards || {})[id] || 0) + 1 }; saveWallet(w2);
      toastTop(`${E.CARDS[id].name}: in your locker.`); showShop(back);
    }));
    $$('[data-fit]').forEach(b => b.onclick = () => { const w2 = wallet(), id = b.dataset.fit; w2.extras = (w2.extras || []).includes(id) ? w2.extras.filter(e => e !== id) : [...(w2.extras || []), id]; saveWallet(w2); showShop(back); });
    $$('[data-xbuy]').forEach(b => b.onclick = once(() => {
      const w2 = wallet(), x = EXTRA[b.dataset.xbuy];
      if (w2.bal < x.cost || (w2.xown || []).includes(x.id)) return;
      w2.bal -= x.cost; w2.xown = [...(w2.xown || []), x.id]; w2.extras = [...(w2.extras || []), x.id]; saveWallet(w2);
      toastTop(`${x.name}: fitted.`); showShop(back);
    }));
    if (w.gift) { w.gift = false; saveWallet(w); }
    $$('.tab').forEach(b => b.onclick = () => { const tb = $('.tabs'); shopTabX = tb ? tb.scrollLeft : 0; shopTab = b.dataset.t; showShop(back); });
    // the category row: keep its place, bring the chosen one into view, arrows and the mouse wheel move it along
    { const tb = $('.tabs'), on = tb && tb.querySelector('.tab.on');
      if (tb) {
        tb.scrollLeft = shopTabX;
        if (on) { const want = on.offsetLeft - (tb.clientWidth - on.offsetWidth) / 2; tb.scrollTo({ left: Math.max(0, want), behavior: 'smooth' }); }
        const arrows = () => { const l = $('.tabarr.l'), r = $('.tabarr.r'); if (l) l.hidden = tb.scrollLeft < 4; if (r) r.hidden = tb.scrollLeft + tb.clientWidth > tb.scrollWidth - 4; };
        tb.addEventListener('scroll', arrows, { passive: true }); setTimeout(arrows, 350); arrows();
        $('.tabarr.l').onclick = () => tb.scrollBy({ left: -tb.clientWidth * 0.7, behavior: 'smooth' });
        $('.tabarr.r').onclick = () => tb.scrollBy({ left: tb.clientWidth * 0.7, behavior: 'smooth' });
        tb.addEventListener('wheel', e => { if (Math.abs(e.deltaY) > Math.abs(e.deltaX)) { tb.scrollLeft += e.deltaY; e.preventDefault(); } }, { passive: false });
      } }
    $$('[data-eq]').forEach(b => b.onclick = () => { const w2 = wallet(); w2.eq[ITEM[b.dataset.eq].slot] = b.dataset.eq; saveWallet(w2); showShop(back); });
    $$('[data-goal]').forEach(b => b.onclick = () => { const w2 = wallet(); w2.goal = w2.goal === b.dataset.goal ? null : b.dataset.goal; saveWallet(w2); showShop(back); });
    $$('[data-buy]').forEach(b => b.onclick = once(() => {
      const w2 = wallet(), it = ITEM[b.dataset.buy];
      if (w2.bal < it.cost || w2.owned.includes(it.id)) return;
      w2.bal -= it.cost; w2.owned.push(it.id); w2.eq[it.slot] = it.id; if (w2.goal === it.id) w2.goal = null; saveWallet(w2);
      toastTop(`${it.name}: yours. Looking sharp.`); showShop(back);
    }));
    $('#myGolfer').onclick = () => showGolfer(() => showShop(back));
    $('#psBack').onclick = back || showTitle;
  }
  function toastTop(m) { const el = $('#toast'); el.textContent = m; el.classList.add('show'); clearTimeout(window.__tt); window.__tt = setTimeout(() => el.classList.remove('show'), 2200); }

  async function showGolfer(back) {
    const w = wallet(), stats = myStats();
    const draw = async () => {
      const svg = golferCardSvg(w, stats);
      overlay(`<div class="kicker">Your golfer</div>
        <input class="name" id="gName" maxlength="14" placeholder="Your name" value="${esc(w.name || '')}">
        <div class="seg"><button class="${w.body === 'f' ? '' : 'on'}" data-b="m">Male golfer</button><button class="${w.body === 'f' ? 'on' : ''}" data-b="f">Female golfer</button></div>
        <div class="pick-l">Skin</div><div class="skins">${SKINS.map((c, i) => `<button class="skin ${i === (w.skin || 0) ? 'on' : ''}" data-s="${i}" style="background:${c}" aria-label="Skin tone ${i + 1}"></button>`).join('')}</div>
        <div class="pick-l">Hair</div><div class="skins">${HAIRS.map((c, i) => `<button class="skin hairb ${i === (w.hair || 0) ? 'on' : ''}" data-h="${i}" style="background:${c}" aria-label="Hair colour ${i + 1}"></button>`).join('')}</div>
        <div class="pick-l">Hair style <small>(free, any style for any golfer)</small></div>
        <div class="hstyles">${HAIRSTYLES.map((h, i) => `<button class="hst ${i === defaultStyle(w) ? 'on' : ''}" data-hs="${i}" aria-label="${h[0]}">${golferSvg({ ...w, hs: i, eq: { ...w.eq, head: 'hat_none' } }, 64).replace(/viewBox="[^"]+"/, 'viewBox="100 80 100 100"').replace(/height="[^"]+"/, 'height="56"').replace(/width="[^"]+"/, 'width="56"')}<span>${h[0]}</span></button>`).join('')}</div>
        <div class="gcard" id="gcard">${svg}</div>
        <div class="idxline">${stats.index == null ? `Your Wild Nine Index appears after 3 official rounds (${stats.rounds || 0} so far).` : `Wild Nine Index <b>${fmtIdx(stats.index)}</b>: from your best recent official rounds. Just for fun, not a real handicap.`}</div>
        ${lookPanel(w)}
        ${shareBar('shGolfer', 'Share your golfer')}
        <a id="wa" hidden></a><button id="gCopy" hidden></button>
        <button class="ghost" id="gShop">Visit the Pro Shop</button>
        <button class="ghost" id="gBack">Back</button>`);
      const png = await svgToPng(svg);
      if (png && $('#gcard')) $('#gcard').innerHTML = `<img src="${png}" alt="${esc(w.name || 'My')} Wild Nine golfer card">`;
      const link = () => `golfpriceai.com/play/wild-nine#golfer-${golferCode(w, stats)}`;
      const msg = () => {
        const today = store.get('wildnine-' + ymd);
        return `Meet my Wild Nine golfer${w.name ? ', ' + w.name : ''}.${today ? ` Today's card: ${today.tot} (${fmtPar(today.tp)}) at ${E.courseName(ymd)}.` : ''} Think you can beat me? https://${link()}`;
      };
      $('#wa').href = 'https://wa.me/?text=' + encodeURIComponent(msg());
      wireShare('shGolfer', { text: msg().replace(/ https:\/\/\S+$/, ''), url: link(), subject: 'My Wild Nine golfer', fname: 'my-wild-nine-golfer', image: () => svgToPng(svg) });
      $('#gCopy').onclick = async () => { try { await navigator.clipboard.writeText(msg()); $('#gCopy').textContent = 'Copied. Paste it anywhere'; } catch (e) { $('#gCopy').textContent = link(); } };
      $('#gName').onchange = () => { w.name = $('#gName').value.trim().slice(0, 14); saveWallet(w); draw(); };
      const keep = () => { w.name = $('#gName').value.trim().slice(0, 14); };
      $$('[data-s]').forEach(b => b.onclick = () => { keep(); w.skin = +b.dataset.s; saveWallet(w); draw(); });
      $$('[data-h]').forEach(b => b.onclick = () => { keep(); w.hair = +b.dataset.h; saveWallet(w); draw(); });
      $$('[data-b]').forEach(b => b.onclick = () => { keep(); if (w.hs == null) w.hs = defaultStyle(w); w.body = b.dataset.b; saveWallet(w); draw(); });
      $$('[data-hs]').forEach(b => b.onclick = () => { keep(); w.hs = +b.dataset.hs; saveWallet(w); draw(); });
      wireLook();
      $('#gShop').onclick = () => showShop(() => showGolfer(back));
      $('#gBack').onclick = back || showTitle;
    };
    draw();
  }

  function showSharedGolfer(code) {
    const g = parseGolfer(code);
    if (!g) return showTitle();
    const svg = golferCardSvg(g.w, g.stats, true);
    overlay(`<div class="kicker">A challenge from ${esc(g.w.name)}</div><h2>${esc(g.w.name)} wants a game</h2>
      <div class="gcard">${svg}</div>
      <p class="fine">${g.stats.best === null ? 'They have not posted a round yet.' : `Their best round is ${fmtPar(g.stats.best)}.`} Today's course is the same for everyone: ${esc(E.courseName(ymd))}.</p>
      <button class="primary" id="sgPlay">Play today's course</button>
      <button class="ghost" id="sgMake">Build my own golfer</button>`);
    $('#sgPlay').onclick = () => { clearHash(); showTitle(); };
    $('#sgMake').onclick = () => { clearHash(); showGolfer(showTitle); };
  }
  // ---------- coming back for the right reasons: challenges, passport, seasons, stats, ghosts, mates ----------
  // House rules: no paid randomness, no countdowns, no guilt. Everything here rewards playing, never pressure.

  // ---- per-round tracking (solo rounds) ----
  function trackStart() { S.rs = S.rs || { fair: 0, fairTry: 0, gir: 0, holes: 0, putts: 0, pen: 0, three: 0, one: 0, shapedGreen: 0, cards: 0, longDrive: 0, paths: [], hole: [] }; S.hs = { putts: 0, gir: false, path: [{ ...hole().tee }] }; }
  function trackShot(sh, sd, pen) {
    if (!S.rs || S.mode !== 'solo' || S.bonus) return;
    const h = hole(), rs = S.rs, hs = S.hs;
    if (pen) rs.pen++;
    if (sh.club === 'putter') hs.putts++;
    if (sd.swings === 0 && h.par >= 4) { rs.fairTry++; if (sh.finish === 'fairway') rs.fair++; }
    if (sh.club !== 'putter' && (sh.finish === 'green' || sh.result === 'holed') && sd.strokes + 1 + pen <= h.par - 2) hs.gir = true;
    if ((sh.events || []).includes('shaped') && sh.finish === 'green') rs.shapedGreen++;
    if (sh.club === 'driver' && !pen && sh.carry) rs.longDrive = Math.max(rs.longDrive, sh.carry);
    hs.path.push(sh.result === 'holed' ? { ...h.cup } : { ...sh.end });
  }
  function trackHoleEnd(sd) {
    if (!S.rs || S.mode !== 'solo') return;
    const rs = S.rs, hs = S.hs;
    rs.holes++; if (hs.gir) rs.gir++;
    rs.putts += hs.putts; if (hs.putts >= 3) rs.three++; if (hs.putts === 1 && sd.holed) rs.one++;
    rs.paths[S.h] = hs.path; rs.hole[S.h] = { putts: hs.putts, gir: hs.gir };
  }

  // ---- daily challenges: three a day, the same for everyone ----
  const CH = {
    fair: n => ({ text: `Hit ${n} fairways off the tee`, test: rs => rs.fair >= n, prog: rs => `${Math.min(rs.fair, n)}/${n}` }),
    gir: n => ({ text: `Hit ${n} greens in regulation`, test: rs => rs.gir >= n, prog: rs => `${Math.min(rs.gir, n)}/${n}` }),
    noThree: () => ({ text: 'No three-putts all round', test: rs => rs.three === 0 && rs.holes === 9 }),
    noPen: () => ({ text: 'No penalty strokes', test: rs => rs.pen === 0 && rs.holes === 9 }),
    one: n => ({ text: `Hole ${n} one-putts`, test: rs => rs.one >= n, prog: rs => `${Math.min(rs.one, n)}/${n}` }),
    shaped: () => ({ text: 'Land a draw or a fade on the green', test: rs => rs.shapedGreen >= 1 }),
    noCards: () => ({ text: 'Finish without playing a caddie card', test: rs => rs.cards === 0 && rs.holes === 9 }),
    bomb: () => ({ text: 'Carry a drive 235 yards or more', test: rs => rs.longDrive >= 235 }),
    under: () => ({ text: 'Finish under par', test: () => S && toPar(S.sides[0]) < 0 && S.sides[0].scores.length === 9 })
  };
  function challengesFor(seed) {
    const r = E.mulberry32(seed * 13 + 5);
    const pool = [['fair', 3 + Math.floor(r() * 3)], ['gir', 3 + Math.floor(r() * 3)], ['noThree'], ['noPen'], ['one', 2 + Math.floor(r() * 2)], ['shaped'], ['noCards'], ['bomb'], ['under']];
    for (let i = pool.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [pool[i], pool[j]] = [pool[j], pool[i]]; }
    return pool.slice(0, 3).map(([k, n]) => ({ k, n, ...CH[k](n) }));
  }
  function challengeResults() {
    const list = challengesFor(S.cfg.seed);
    return list.map(c => ({ ...c, done: !!(S.rs && c.test(S.rs)) }));
  }
  function payChallenges() {
    if (!S.cfg.official || S.chPaid) return null;
    S.chPaid = true;
    const res = challengeResults(), won = res.filter(c => c.done).length;
    const n = won * 2 + (won === 3 ? 3 : 0);
    if (n) awardBonus(n, won === 3 ? 'all three daily challenges' : `${won} daily challenge${won > 1 ? 's' : ''}`);
    store.set('wildnine-ch-' + ymd, res.map(c => c.done));
    return { res, n };
  }
  function challengeList(res, small) {
    return `<ul class="ch ${small ? 'sm' : ''}">${res.map(c => `<li class="${c.done ? 'ok' : ''}"><i>${c.done ? '✓' : ''}</i><span>${esc(c.text)}${c.prog && S.rs ? ` <small>${c.prog(S.rs)}</small>` : ''}</span><b>+2</b></li>`).join('')}</ul>`;
  }

  // ---- Rain Delay: a streak that forgives a missed day ----
  const RAIN_COST = 6, RAIN_MAX = 2;
  function rain() { return (store.get('wildnine-rain') || { n: 0 }).n; }
  function setRain(n) { store.set('wildnine-rain', { n }); }
  // replaces the earlier streak rules: a missed day or two is covered by Rain Delays you hold
  bumpStreak = function () {
    const st = store.get('wildnine-streak') || { last: 0, n: 0 };
    if (st.last === dayNo) return st;
    let n = 1, used = 0;
    const gap = st.last ? dayNo - st.last - 1 : 99;
    if (gap === 0) n = st.n + 1;
    else if (gap > 0 && gap <= RAIN_MAX && rain() >= gap) { used = gap; setRain(rain() - gap); n = st.n + 1; }
    const out = { last: dayNo, n, best: Math.max(n, st.best || 0), saved: used };
    store.set('wildnine-streak', out); return out;
  };
  streakNow = function () {
    const st = store.get('wildnine-streak');
    if (!st) return 0;
    const gap = dayNo - st.last - 1;
    return gap <= 0 || (gap <= RAIN_MAX && rain() >= gap) ? st.n : 0;
  };

  // ---- course passport: a stamp for every daily course, a bag tag for every full week ----
  function passport() { return store.get('wildnine-passport') || { days: [], weeks: [] }; }
  function stampToday() {
    const pp = passport();
    if (pp.days.includes(dayNo)) return null;
    pp.days.push(dayNo);
    // weeks run Monday to Sunday; day 1 (1 Nov 2026) was a Sunday
    const wk = Math.floor((dayNo + 5) / 7), wkDays = Array.from({ length: 7 }, (_, i) => wk * 7 - 5 + i).filter(d => d >= 1);
    let msg = null;
    if (!pp.weeks.includes(wk) && wkDays.length === 7 && wkDays.every(d => pp.days.includes(d))) { pp.weeks.push(wk); msg = awardBonus(10, 'a full week in your passport'); }
    store.set('wildnine-passport', pp);
    return msg;
  }
  function showPassport(back) {
    const pp = passport(), weeks = [];
    for (let wk = Math.floor((dayNo + 5) / 7); wk >= 0; wk--) {
      const days = Array.from({ length: 7 }, (_, i) => wk * 7 - 5 + i);
      if (days[6] < 1) continue;
      weeks.push(`<div class="pp-week"><div class="pp-wl">${pp.weeks.includes(wk) ? '<b>Full week</b>' : ''}${dateLabel(Math.max(1, days[0]))}</div><div class="pp-row">${days.map(d => {
        if (d < 1 || d > dayNo) return '<span class="stamp empty"></span>';
        const c = E.courseName(seedFor(d)), ini = c.split(' ').filter(w => /^[A-Z]/.test(w)).map(w => w[0]).join('').slice(0, 3);
        const sun = new Date(EPOCH + (d - 1) * 864e5).getUTCDay() === 0;
        return pp.days.includes(d) ? `<span class="stamp on ${sun ? 'major' : ''}" title="${esc(c)}"><b>${ini}</b><i>#${d}</i></span>` : `<span class="stamp miss"><i>#${d}</i></span>`;
      }).join('')}</div></div>`);
    }
    overlay(`<div class="kicker">Your course passport</div><h2>${pp.days.length} stamp${pp.days.length === 1 ? '' : 's'}</h2>
      <p class="fine">Play the daily course to collect its stamp. Fill a whole week, Monday to Sunday, for 10 Birdies and a passport bag tag. Gold stamps are Sunday Majors.</p>
      <div class="pp">${weeks.join('')}</div>
      <div class="rain"><b>Rain Delays: ${rain()} of ${RAIN_MAX}</b><span>Miss a day and a Rain Delay keeps your streak alive, automatically. ${RAIN_COST} Birdies each.</span>
        <button class="ps-btn buy" id="buyRain" ${rain() >= RAIN_MAX || wallet().bal < RAIN_COST ? 'disabled' : ''}>${rain() >= RAIN_MAX ? 'Bag full' : `Buy for ${bz(RAIN_COST)}`}</button></div>
      <button class="ghost" id="ppBack">Back</button>`);
    $('#buyRain').onclick = once(() => { const w = wallet(); if (w.bal < RAIN_COST || rain() >= RAIN_MAX) return; w.bal -= RAIN_COST; saveWallet(w); setRain(rain() + 1); showPassport(back); });
    $('#ppBack').onclick = back || showTitle;
  }

  // ---- seasons, one per month, named after that month's Bag Draft major ----
  function seasonKey(d) { const x = new Date(EPOCH + ((d || dayNo) - 1) * 864e5); return x.getUTCFullYear() + '-' + String(x.getUTCMonth() + 1).padStart(2, '0'); }
  function seasonInfo(key) {
    const m = key.slice(5), M = (window.WN_PROMO && window.WN_PROMO.majors || {})[m] || { name: 'The Wild Nine Season', colour: '#0f3b23', accent: '#e3b23c' };
    const short = M.name.replace(/^The /, '');
    return { key, name: M.name, colour: M.colour, accent: M.accent, tiers: [
      { at: 4, id: `s${key}-cap`, slot: 'head', name: `${short} cap`, look: { hat: 'cap', c: M.colour } },
      { at: 12, id: `s${key}-ball`, slot: 'ball', name: `${short} ball`, look: { ball: M.accent === '#ffffff' ? '#ffffff' : M.accent } },
      { at: 24, id: `s${key}-polo`, slot: 'top', name: `${short} polo`, look: { top: 'polo', c: M.accent === '#ffffff' ? M.colour : M.accent } },
      { at: 40, id: `s${key}-trail`, slot: 'trail', name: `${short} tracer`, look: { trail: 'season', c: M.accent === '#ffffff' ? M.colour : M.accent } },
      { at: 60, id: `s${key}-bag`, slot: 'bag', name: `${short} staff bag`, look: { bag: 'staff', c: M.colour, c2: M.accent } }
    ] };
  }
  // season rewards join the item list so they can be worn like anything else
  function registerSeason(key) {
    for (const t of seasonInfo(key).tiers) if (!ITEM[t.id]) { const it = { id: t.id, slot: t.slot, name: t.name, cost: 0, look: t.look, season: key, game: true }; ITEMS.push(it); ITEM[t.id] = it; }
  }
  function seasonPoints(key) { return (store.get('wildnine-season') || {})[key] || 0; }
  function addSeasonPoints(n) {
    const key = seasonKey(), s = store.get('wildnine-season') || {};
    s[key] = (s[key] || 0) + n; store.set('wildnine-season', s);
    registerSeason(key);
    const w = wallet(), got = [];
    for (const t of seasonInfo(key).tiers) if (s[key] >= t.at && !w.owned.includes(t.id)) { w.owned.push(t.id); got.push(t.name); }
    saveWallet(w);
    return got;
  }
  function showSeason(back) {
    const key = seasonKey(), si = seasonInfo(key), pts = seasonPoints(key), w = wallet();
    registerSeason(key);
    const last = new Date(Date.UTC(+key.slice(0, 4), +key.slice(5), 0)).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', timeZone: 'UTC' });
    overlay(`<div class="kicker">This month's season</div><h2>${esc(si.name)}</h2>
      <p class="fine">Every Birdie you earn this month also counts towards the season. Rewards are free, yours to keep for good, and can't be bought. The season runs to ${last}; next month brings a new set.</p>
      <div class="season" style="--sc:${si.colour};--sa:${si.accent}"><div class="se-bar"><i style="width:${Math.min(100, pts / 60 * 100)}%"></i></div><div class="se-pts">${pts} season points</div>
        ${si.tiers.map(t => { const has = w.owned.includes(t.id); return `<div class="se-t ${has ? 'on' : ''}">${swatch(ITEM[t.id], w)}<b>${esc(t.name)}</b><span>${has ? (w.eq[t.slot] === t.id ? 'Wearing' : `<button class="ps-btn" data-eq="${t.id}">Use</button>`) : `${t.at} points`}</span></div>`; }).join('')}
      </div>
      <button class="ghost" id="seBack">Back</button>`);
    $$('[data-eq]').forEach(b => b.onclick = () => { const w2 = wallet(); w2.eq[ITEM[b.dataset.eq].slot] = b.dataset.eq; saveWallet(w2); showSeason(back); });
    $('#seBack').onclick = back || showTitle;
  }

  // ---- my game: stats that show you getting better ----
  function addStats(tot, tp) {
    if (!S.rs || S.rs.holes < 9) return;
    const st = store.get('wildnine-stats') || { rounds: 0, strokes: 0, tp: 0, fair: 0, fairTry: 0, gir: 0, holes: 0, putts: 0, pen: 0, best: null, recent: [] };
    const rs = S.rs;
    st.rounds++; st.strokes += tot; st.tp += tp; st.fair += rs.fair; st.fairTry += rs.fairTry; st.gir += rs.gir; st.holes += rs.holes; st.putts += rs.putts; st.pen += rs.pen;
    st.best = st.best === null ? tp : Math.min(st.best, tp);
    st.recent = (st.recent || []).concat(tp).slice(-10);
    store.set('wildnine-stats', st);
  }

  // ---- your week: a look back, never a nag ----
  function weekData() {
    const days = [];
    for (let d = Math.max(1, dayNo - 6); d <= dayNo; d++) { const rec = store.get('wildnine-' + seedFor(d)); if (rec && rec.scores) days.push({ d, ...rec, course: E.makeCourse(seedFor(d)) }); }
    if (!days.length) return null;
    let birdies = 0, eagles = 0, pars = 0;
    for (const x of days) x.scores.forEach((s, i) => { const k = s - x.course.holes[i].par; if (k <= -2) eagles++; else if (k === -1) birdies++; else if (k === 0) pars++; });
    const best = days.reduce((a, b) => (b.tp < a.tp ? b : a));
    return { days, n: days.length, birdies, eagles, pars, best, avg: days.reduce((a, b) => a + b.tp, 0) / days.length, from: Math.max(1, dayNo - 6), to: dayNo };
  }
  function weekCardSvg(wk) {
    const w = wallet(), g = golferSvg(w, 112).replace('<svg ', '<svg x="232" y="34" ');
    const dots = Array.from({ length: 7 }, (_, i) => { const d = wk.to - 6 + i, x = wk.days.find(y => y.d === d), cx = 40 + i * 47;
      const lbl = new Date(EPOCH + (d - 1) * 864e5).toLocaleDateString('en-GB', { weekday: 'short', timeZone: 'UTC' }).slice(0, 2);
      return `<circle cx="${cx}" cy="292" r="17" fill="${x ? (x.tp < 0 ? '#e3b23c' : '#3fae29') : 'rgba(255,255,255,.08)'}" stroke="rgba(255,255,255,.3)"/>
        <text x="${cx}" y="297" text-anchor="middle" font-size="12" font-weight="800" fill="${x ? '#0b2516' : '#fff'}" opacity="${x ? 1 : 0.35}">${x ? fmtPar(x.tp) : '·'}</text>
        <text x="${cx}" y="326" text-anchor="middle" font-size="9" fill="#fff" opacity=".6">${lbl}</text>`; }).join('');
    const stat = (x, v, l) => `<rect x="${x}" y="190" width="98" height="56" rx="10" fill="rgba(0,0,0,.22)"/><text x="${x + 49}" y="220" text-anchor="middle" font-size="22" font-weight="900" fill="#fff">${v}</text><text x="${x + 49}" y="237" text-anchor="middle" font-size="9" fill="#fff" opacity=".7">${l}</text>`;
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 450" font-family="system-ui,-apple-system,Segoe UI,sans-serif">
      <defs><linearGradient id="wg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0f3b23"/><stop offset="1" stop-color="#226f40"/></linearGradient></defs>
      <rect width="360" height="450" fill="url(#wg)"/><rect x="9" y="9" width="342" height="432" rx="16" fill="none" stroke="#e3b23c" stroke-width="2"/>
      <text x="24" y="44" font-size="11" font-weight="800" letter-spacing="2.2" fill="#e3b23c">MY WEEK IN WILD NINE</text>
      <text x="24" y="76" font-family="Georgia,serif" font-size="26" font-weight="700" fill="#fff">${esc(w.name || 'My week')}</text>
      <text x="24" y="96" font-size="11" fill="#fff" opacity=".7">${esc(dateLabel(wk.from))} to ${esc(dateLabel(wk.to))}</text>
      <text x="24" y="150" font-size="56" font-weight="900" fill="#fff">${wk.n}<tspan font-size="18" font-weight="700" opacity=".8"> of 7 days</tspan></text>
      ${g}
      ${stat(20, wk.birdies + wk.eagles, wk.eagles ? 'BIRDIES + EAGLES' : 'BIRDIES')}${stat(131, fmtPar(wk.best.tp), 'BEST ROUND')}${stat(242, (wk.avg > 0 ? '+' : '') + wk.avg.toFixed(1), 'AVERAGE')}
      ${dots}
      <text x="24" y="360" font-size="11" fill="#fff" opacity=".85">Best: ${esc(wk.best.course.name)}, ${wk.best.tot} (${fmtPar(wk.best.tp)})</text>
      <rect x="9" y="380" width="342" height="61" fill="#0b2516"/><rect x="9" y="380" width="342" height="2" fill="#e3b23c"/>
      <text x="24" y="408" font-size="19" font-weight="900"><tspan fill="#fff">Golf</tspan><tspan fill="#3fae29">Price</tspan><tspan fill="#fff"> AI</tspan></text>
      <text x="24" y="426" font-family="Georgia,serif" font-style="italic" font-size="11" fill="#fff" opacity=".75">Full Swing. Not full price.</text>
      <text x="336" y="406" text-anchor="end" font-size="12" font-weight="800" fill="#e3b23c">A new nine every day</text>
      <text x="336" y="424" text-anchor="end" font-size="11" fill="#fff">golfpriceai.com/play/wild-nine</text></svg>`;
  }
  function showWeek(back) {
    const wk = weekData();
    if (!wk) { overlay(`<div class="kicker">Your week</div><h2>Nothing yet this week</h2><p class="lede">Play today's nine and your week starts here.</p><button class="ghost" id="wkBack">Back</button>`); $('#wkBack').onclick = back || showTitle; return; }
    const svg = weekCardSvg(wk);
    overlay(`<div class="kicker">Your week</div><h2>${wk.n} round${wk.n === 1 ? '' : 's'} this week</h2>
      <div class="roundimg" id="wkImg">${svg}</div>${shareBar('shWeek', 'Share your week')}<button class="ghost" id="wkBack">Back</button>`);
    svgToPng(svg, 1080, 1350).then(p => { if (p && $('#wkImg')) $('#wkImg').innerHTML = `<img src="${p}" alt="My week in Wild Nine">`; });
    wireShare('shWeek', { text: `My week in Wild Nine: ${wk.n} of 7 days, ${wk.birdies + wk.eagles} birdies, best round ${fmtPar(wk.best.tp)}.`, url: 'golfpriceai.com/play/wild-nine', subject: 'My week in Wild Nine', fname: 'my-wild-nine-week', image: () => svgToPng(svg, 1080, 1350) });
    $('#wkBack').onclick = back || showTitle;
  }

  function showStats(back) {
    setTimeout(() => { const b = $('#stWeek'); if (b) b.onclick = () => showWeek(() => showStats(back)); }, 0);
    const st = store.get('wildnine-stats');
    const pct = (a, b) => b ? Math.round(a / b * 100) + '%' : '–';
    const avg = (a, b, d) => b ? (a / b).toFixed(d) : '–';
    const rec = st && st.recent && st.recent.length ? st.recent : [];
    const mx = Math.max(4, ...rec.map(v => Math.abs(v)));
    overlay(`<div class="kicker">My game</div><h2>${st ? st.rounds + ' round' + (st.rounds === 1 ? '' : 's') : 'No rounds yet'}</h2>
      ${st ? `<div class="stats">
        <div><b>${fmtPar(st.best)}</b><span>Best round</span></div><div><b>${(st.tp / st.rounds >= 0 ? '+' : '') + (st.tp / st.rounds).toFixed(1)}</b><span>Average</span></div>
        <div><b>${pct(st.fair, st.fairTry)}</b><span>Fairways</span></div><div><b>${pct(st.gir, st.holes)}</b><span>Greens in reg</span></div>
        <div><b>${avg(st.putts, st.rounds, 1)}</b><span>Putts a round</span></div><div><b>${avg(st.pen, st.rounds, 1)}</b><span>Penalties a round</span></div></div>
        <div class="sect">Your last ${rec.length} rounds (to par)</div>
        <div class="spark">${rec.map(v => `<i class="${v < 0 ? 'u' : v > 0 ? 'o' : 'e'}" style="height:${10 + Math.abs(v) / mx * 50}px" title="${fmtPar(v)}"><em>${fmtPar(v)}</em></i>`).join('')}</div>
        <p class="fine">Counted from solo rounds you finish. Your best round on each course also becomes a ghost: a faint line showing where your shots went, so you can try to beat yourself.</p>` : '<p class="fine">Finish a solo round and your stats start here.</p>'}
      <button class="ghost" id="stWeek">My week, as a picture</button>
      <button class="ghost" id="stBack">Back</button>`);
    $('#stBack').onclick = back || showTitle;
  }

  // ---- ghosts: your best round on this course, drawn faintly ----
  function saveGhost(tot) {
    if (!S.rs || S.rs.holes < 9) return;
    const k = 'wildnine-ghost-' + S.cfg.seed, prev = store.get(k);
    if (prev && prev.tot <= tot) return;
    store.set(k, { tot, paths: S.rs.paths.map(p => (p || []).map(q => [Math.round(q.x * 10) / 10, Math.round(q.y * 10) / 10])) });
  }
  function drawGhost(h) {
    if (S.mode !== 'solo' || S.bonus) return;
    const g = S.ghost || (S.ghost = store.get('wildnine-ghost-' + S.cfg.seed) || false);
    if (!g || !g.paths[S.h]) return;
    const pts = g.paths[S.h].map(([x, y]) => W2S({ x, y }));
    ctx.save(); ctx.strokeStyle = 'rgba(255,255,255,0.35)'; ctx.setLineDash([3, 5]); ctx.lineWidth = 1.5;
    ctx.beginPath(); pts.forEach((p, i) => i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)); ctx.stroke(); ctx.setLineDash([]);
    ctx.fillStyle = 'rgba(255,255,255,0.45)'; for (const p of pts.slice(1)) { ctx.beginPath(); ctx.arc(p.x, p.y, 3, 0, 7); ctx.fill(); }
    ctx.restore();
  }


  // ---- "beat my ghost": your whole round in a link, flown beside the next player ----
  const gq = (v, off) => Math.max(0, Math.min(1295, Math.round(v + off))).toString(36).padStart(2, '0');
  function ghostCode() {
    if (!S.rs || S.rs.holes < 9 || S.mode !== 'solo') return null;
    const sd = S.sides[0], w = wallet();
    const name = (w.name || 'Golfer').replace(/[^A-Za-z0-9]/g, '').slice(0, 14) || 'Golfer';
    const paths = S.rs.paths.map(p => (p || []).map(q => gq(q.x, 60) + gq(q.y, 10)).join('')).join('_');
    return `${S.cfg.day || dayNo}-${name}-${sd.scores.map(s => Math.min(35, s).toString(36)).join('')}-${paths}`;
  }
  function parseGhost(code) {
    const m = /^(\d{1,4})-([A-Za-z0-9]{1,14})-([0-9a-z]{9})-([0-9a-z_]+)$/.exec(code || '');
    if (!m) return null;
    const paths = m[4].split('_').map(p => (p.match(/.{4}/g) || []).map(c => ({ x: parseInt(c.slice(0, 2), 36) - 60, y: parseInt(c.slice(2), 36) - 10 })));
    if (paths.length !== 9) return null;
    const scores = [...m[3]].map(c => parseInt(c, 36));
    return { day: +m[1], name: m[2], scores, tot: scores.reduce((a, b) => a + b, 0), paths };
  }
  let RIVAL = null;
  function openGhostLink(code) {
    const g = parseGhost(code);
    if (!g || g.day < 1 || g.day > dayNo) return showTitle();
    const seed = seedFor(g.day), c = E.makeCourse(seed), tp = g.tot - c.par;
    const official = g.day === dayNo && !store.get('wildnine-' + ymd);
    overlay(`<div class="kicker">A ghost from ${esc(g.name)}</div><h2>Beat ${esc(g.name)}'s ghost</h2>
      <div class="today"><span>Wild Nine #${g.day} · ${esc(dateLabel(g.day))}</span><b>${esc(c.name)}</b><i>${esc(g.name)} shot ${g.tot} (${fmtPar(tp)})</i></div>
      <p class="lede">${esc(g.name)}'s ball flies the course with you, shot for shot, in gold. After each hole you'll see who's ahead.</p>
      <button class="mode hero" id="ghGo"><b>Take them on</b><span>${official ? "It's today's course, so this is your official round" : 'Practice round on that day\'s course'}</span></button>
      <button class="ghost" id="ghBack">Not now</button>`);
    $('#ghGo').onclick = once(() => { RIVAL = g; history.replaceState(null, '', location.pathname); SETUP = { mode: 'solo', official, day: g.day, seed, players: [], i: 0 }; setupPlayer(); });
    $('#ghBack').onclick = once(() => { history.replaceState(null, '', location.pathname); showTitle(); });
  }
  function drawRival(h) {
    const g = S.rival; if (!g || S.bonus || S.mode !== 'solo') return;
    const path = g.paths[S.h]; if (!path || !path.length) return;
    const pts = path.map(W2S), dpr = cv.width / cv.clientWidth;
    ctx.save(); ctx.strokeStyle = 'rgba(227,178,60,0.8)'; ctx.setLineDash([4, 5]); ctx.lineWidth = 1.8 * dpr;
    ctx.beginPath(); pts.forEach((p, i) => i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)); ctx.stroke(); ctx.setLineDash([]);
    // their ball sits where they were after the same number of shots as you
    const n = Math.min(pts.length - 1, S.sides[0].strokes), p = pts[n];
    ctx.fillStyle = '#e3b23c'; ctx.strokeStyle = '#16241c'; ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.arc(p.x, p.y, 4.5 * dpr, 0, 7); ctx.fill(); ctx.stroke();
    ctx.font = `700 ${10 * dpr}px system-ui, sans-serif`; ctx.textBaseline = 'middle'; const tw = ctx.measureText(g.name).width;
    ctx.fillStyle = 'rgba(10,30,18,0.8)'; rr(p.x + 7 * dpr, p.y - 8 * dpr, tw + 10 * dpr, 16 * dpr, 8 * dpr); ctx.fill();
    ctx.fillStyle = '#e3b23c'; ctx.fillText(g.name, p.x + 12 * dpr, p.y);
    ctx.restore();
  }
  function rivalLine() {
    const g = S.rival; if (!g) return '';
    const mine = S.sides[0].scores, n = mine.length, me = mine.reduce((a, b) => a + b, 0), them = g.scores.slice(0, n).reduce((a, b) => a + b, 0), d = them - me;
    return d > 0 ? `${d} ahead of ${g.name}'s ghost` : d < 0 ? `${-d} behind ${g.name}'s ghost` : `level with ${g.name}'s ghost`;
  }


  // ---- group tables: live on golfpriceai.com, through the site's worker ----
  const WN_API = window.WN_API || 'https://golfpriceai-alerts.golfpriceai.workers.dev';
  const LIVE = /(^|\.)golfpriceai\.com$/.test(location.hostname) || (() => { try { return localStorage.getItem('wildnine-api-test') === '1'; } catch (e) { return false; } })();
  function myPid() {
    let p = store.get('wildnine-pid');
    if (!p) { const a = new Uint8Array(12); (crypto.getRandomValues ? crypto.getRandomValues(a) : a.forEach((_, i) => a[i] = Math.random() * 256)); p = [...a].map(x => (x % 36).toString(36)).join('') + Date.now().toString(36).slice(-4); store.set('wildnine-pid', p); }
    return p;
  }
  // the golfer's name, or the nickname used in the site's leagues, so a league's Wild Nine table gets your rounds
  const myNick = () => (wallet().name || store.get('gpNick') || '').replace(/[^A-Za-z0-9 '\-]/g, '').trim().slice(0, 14);
  async function api(path, body) {
    const ctl = window.AbortController ? new AbortController() : null, t = ctl && setTimeout(() => ctl.abort(), 7000);
    try {
      const r = await fetch(WN_API + path, body ? { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body), signal: ctl && ctl.signal } : { signal: ctl && ctl.signal });
      return await r.json();
    } catch (e) { return { ok: false, error: 'Could not reach the clubhouse. Check your signal and try again.' }; }
    finally { if (t) clearTimeout(t); }
  }
  const myGroups = () => store.get('wildnine-groups') || [];
  function postToLeague(sd, btn) {
    const nick = myNick(); if (!nick) { toastTop('Add a name on your golfer card first.'); return; }
    const tot = sd.scores.reduce((a, b) => a + b, 0), idx = wildIndex();
    return api('/wn/score', { pid: myPid(), nick, day: S.cfg.day || dayNo, tot, tp: toPar(sd), idx: idx == null ? null : idx, league: 1, av: avStr(), grid: sd.scores.map(s => Math.min(35, s).toString(36)).join('') });
  }
  async function showLeague(day, back) {
    overlay(`<div class="kicker">Course league · #${day}</div><h2>Loading…</h2>`);
    const r = LIVE ? await api(`/wn/day?day=${day}&pid=${myPid()}`) : { ok: false, offline: true };
    const name = E.courseName(seedFor(day));
    if (!r.ok) {
      overlay(`<div class="kicker">Course league · #${day}</div><h2>${esc(name)}</h2>
        <p class="lede">Every daily course has its own league: the best rounds anyone posted, gross and net.</p>
        <div class="done">${r.offline ? 'Course leagues switch on when Wild Nine moves to golfpriceai.com/play/wild-nine.' : esc(r.error || '')}</div><button class="ghost" id="lgBack">Back</button>`);
      $('#lgBack').onclick = back || showTitle; return;
    }
    const row = (x, i, net) => `<tr class="${x.me ? 'me' : ''}"><td>${i + 1}</td><td>${esc(x.nick)}${x.idx != null ? ` <small>(${fmtIdx(x.idx)})</small>` : ''}</td><td>${net ? x.net : x.tot}</td><td><b>${fmtPar(net ? x.net - (x.tot - x.tp) : x.tp)}</b></td></tr>`;
    overlay(`<div class="kicker">Course league · #${day}</div><h2>${esc(name)}</h2>
      <div class="seg"><button class="on" data-lg="g">Gross</button><button data-lg="n">Net (Index)</button></div>
      <div id="lgG"><table class="gtab"><tr><th></th><th>Player</th><th>Score</th><th>To par</th></tr>${r.gross.map((x, i) => row(x, i)).join('')}</table></div>
      <div id="lgN" hidden><table class="gtab"><tr><th></th><th>Player</th><th>Net</th><th>To par</th></tr>${r.net.map((x, i) => row(x, i, true)).join('')}</table></div>
      ${r.mine ? `<p class="fine">You: ${r.mine.gross}${ordinal(r.mine.gross)} gross${r.mine.net ? `, ${r.mine.net}${ordinal(r.mine.net)} net` : ''}.</p>` : ''}
      <p class="fine">Net = your score minus your Wild Nine Index, rounded. Only the first official round of each day counts.</p>
      <button class="ghost" id="lgBack">Back</button>`);
    $$('[data-lg]').forEach(b => b.onclick = () => { $$('[data-lg]').forEach(x => x.classList.toggle('on', x === b)); $('#lgG').hidden = b.dataset.lg !== 'g'; $('#lgN').hidden = b.dataset.lg !== 'n'; });
    $('#lgBack').onclick = back || showTitle;
  }
  // after a round (on the result and on the title screen once today's card is in): the way back to the site
  const endNav = () => `<div class="endnav"><b>Where next?</b>
        <a class="en-lg" href="/play/my-clubhouse/?utm_source=wildnine#wn">My Clubhouse: your league tables</a>
        <a class="en-home" href="/?utm_source=wildnine">Take me back to GolfPrice AI</a></div>`;
  const ordinal = n => { const s = ['th', 'st', 'nd', 'rd'], v = n % 100; return s[(v - 20) % 10] || s[v] || s[0]; };
  function postScoreToGroups(sd) {
    if (!LIVE || !myGroups().length || !myNick()) return;
    const tot = sd.scores.reduce((a, b) => a + b, 0);
    api('/wn/score', { pid: myPid(), nick: myNick(), day: S.cfg.day || dayNo, tot, tp: toPar(sd), av: avStr(), grid: sd.scores.map(s => Math.min(35, s).toString(36)).join('') });
  }
  function nickField() { return `<input class="name" id="gNick" maxlength="14" placeholder="Your nickname on the table" value="${esc(myNick())}">`; }
  function takeNick() { const v = ($('#gNick') && $('#gNick').value || '').replace(/[^A-Za-z0-9 '\-]/g, '').trim().slice(0, 14); if (v) { const w = wallet(); w.name = v; saveWallet(w); } return v; }
  async function showGroups(back) {
    if (!LIVE) {
      overlay(`<div class="kicker">Group tables</div><h2>Your society, your mates, one table</h2>
        <p class="lede">Start a group, send one link, and everyone's daily score lands on the table by itself, with a weekly table on top.</p>
        <div class="done">Live group tables switch on when Wild Nine moves to golfpriceai.com/play/wild-nine. Until then, the Mates' table builds a table from the cards your mates send you.</div>
        <button class="primary" id="grMates">Open the Mates' table</button><button class="ghost" id="grLg">Today's course league</button><button class="ghost" id="grBack">Back</button>`);
      $('#grLg').onclick = () => showLeague(dayNo, () => showGroups(back));
      $('#grMates').onclick = () => showMates(dayNo, () => showGroups(back)); $('#grBack').onclick = back || showTitle; return;
    }
    const gs = myGroups();
    overlay(`<div class="kicker">Group tables · #${dayNo}</div><h2>${gs.length ? 'Your groups' : 'Start or join a group'}</h2>
      <div id="grList">${gs.map(g => `<button class="grp" data-c="${g.c}"><b>${esc(g.n)}</b><span id="gr-${g.c}">Loading today's table…</span><em>›</em></button>`).join('')}</div>
      <button class="primary" id="grLeague">Today's course league</button>
      <div class="sect">Start a group</div>${nickField()}<input class="name" id="gName" maxlength="40" placeholder="Group name, e.g. Thursday Roll-Up"><button class="primary" id="grNew">Start it and get the invite link</button>
      <div class="sect">Got a code?</div><div class="remind"><input id="gCode" maxlength="6" placeholder="ABC123" style="text-transform:uppercase;flex:1"><button class="primary" id="grJoin" style="flex:0 0 96px;margin:0">Join</button></div>
      <p class="fine" id="grMsg"></p><button class="ghost" id="grBack">Back</button>`);
    $$('.grp').forEach(b => b.onclick = () => showGroup(b.dataset.c, () => showGroups(back)));
    $('#grLeague').onclick = () => showLeague(dayNo, () => showGroups(back));
    $('#grBack').onclick = back || showTitle;
    $('#grNew').onclick = once(async () => {
      const nick = takeNick(), name = $('#gName').value.trim();
      if (!nick || !name) { $('#grMsg').textContent = 'Add a nickname and a group name.'; return showGroups(back); }
      const r = await api('/wn/new', { pid: myPid(), nick, name });
      if (!r.ok) { $('#grMsg').textContent = r.error; return; }
      store.set('wildnine-groups', myGroups().concat({ c: r.code, n: r.name })); showGroup(r.code, () => showGroups(back), true);
    });
    $('#grJoin').onclick = () => joinFromLink(($('#gCode').value || '').toUpperCase().trim(), () => showGroups(back));
    for (const g of gs) api(`/wn/group?c=${g.c}&day=${dayNo}&pid=${myPid()}`).then(r => { const el = $('#gr-' + g.c); if (!el) return; el.textContent = r.ok ? `${r.today.length} of ${r.members} played today${r.today[0] ? ` · leader ${r.today[0].nick} ${fmtPar(r.today[0].tp)}` : ''}` : r.error; });
  }
  async function showGroup(code, back, fresh) {
    overlay(`<div class="kicker">Group table</div><h2>Loading…</h2>`);
    const r = await api(`/wn/group?c=${code}&day=${dayNo}&pid=${myPid()}`);
    if (!r.ok) { overlay(`<div class="kicker">Group table</div><h2>Hmm</h2><p class="lede">${esc(r.error || '')}</p><button class="ghost" id="g1Back">Back</button>`); $('#g1Back').onclick = back || showTitle; return; }
    const row = (x, i, wk) => `<tr class="${x.me ? 'me' : ''}"><td>${i + 1}</td><td>${esc(x.nick)}</td><td>${wk ? x.rounds : x.tot}</td><td><b>${fmtPar(wk ? x.tp : x.tp)}</b></td></tr>`;
    const played = store.get('wildnine-' + ymd);
    overlay(`<div class="kicker">Group table · code ${esc(code)}</div><h2>${esc(r.name)}</h2>
      ${fresh ? '<div class="done">Your group is ready. Send the invite below: anyone who opens it joins with one tap.</div>' : ''}
      <div class="sect">Today, #${dayNo} · ${esc(E.courseName(ymd))}</div>
      ${r.today.length ? `<table class="gtab"><tr><th></th><th>Player</th><th>Score</th><th>To par</th></tr>${r.today.map((x, i) => row(x, i)).join('')}</table>` : '<p class="fine">Nobody has posted today yet.</p>'}
      ${played ? '' : `<button class="mode hero" id="g1Play"><b>Play today's nine</b><span>Your score goes on this table when you finish</span></button>`}
      <div class="sect">This week <small>average to par, last 7 days</small></div>
      ${r.week.length ? `<table class="gtab"><tr><th></th><th>Player</th><th>Rounds</th><th>To par</th></tr>${r.week.map((x, i) => row(x, i, true)).join('')}</table>` : '<p class="fine">The weekly table fills up as people play.</p>'}
      <p class="fine">${r.members} in the group. Only your nickname and scores are shared: no email, no real name.</p>
      ${shareBar('shGroup', 'Invite to ' + esc(r.name))}
      <button class="ghost" id="g1Leave">Leave this group</button><button class="ghost" id="g1Back">Back</button>`);
    wireShare('shGroup', { text: `Join ${r.name} on Wild Nine: a new nine every day, and our own table.`, url: `golfpriceai.com/play/wild-nine#group-${code}`, subject: `Join ${r.name} on Wild Nine` });
    if ($('#g1Play')) $('#g1Play').onclick = () => startOfficial();
    $('#g1Leave').onclick = once(async () => { await api('/wn/leave', { pid: myPid(), code }); store.set('wildnine-groups', myGroups().filter(g => g.c !== code)); (back || showTitle)(); });
    $('#g1Back').onclick = back || showTitle;
  }
  async function joinFromLink(code, back) {
    back = back || (() => { history.replaceState(null, '', location.pathname); showTitle(); });
    if (!/^[A-HJ-NP-Z2-9]{6}$/.test(code)) { toastTop('That code does not look right.'); return back(); }
    if (!LIVE) return showGroups(back);
    if (myGroups().some(g => g.c === code)) return showGroup(code, back);
    const info = await api(`/wn/group?c=${code}&pid=${myPid()}`);
    if (!info.ok) { overlay(`<div class="kicker">Group</div><h2>Hmm</h2><p class="lede">${esc(info.error || '')}</p><button class="ghost" id="jBack">Back</button>`); $('#jBack').onclick = back; return; }
    overlay(`<div class="kicker">You're invited</div><h2>Join ${esc(info.name)}</h2><p class="lede">${info.members} golfer${info.members === 1 ? '' : 's'} on the table. Your daily score goes on it after each official round.</p>
      ${nickField()}<button class="primary" id="jGo">Join the group</button><p class="fine" id="jMsg"></p><button class="ghost" id="jBack">Not now</button>`);
    $('#jBack').onclick = back;
    $('#jGo').onclick = async () => {
      const nick = takeNick(); if (!nick) { $('#jMsg').textContent = 'Pick a nickname for the table.'; return; }
      const r = await api('/wn/join', { pid: myPid(), nick, code });
      if (!r.ok) { $('#jMsg').textContent = r.error; return; }
      store.set('wildnine-groups', myGroups().filter(g => g.c !== code).concat({ c: code, n: r.name }));
      history.replaceState(null, '', location.pathname); showGroup(code, showTitle);
    };
  }

  // ---- mates' table: shared cards become a table for the day ----
  function cardCode() {
    const sd = S.sides[0], w = wallet();
    const name = (w.name || (S.players[0].name && !/^Player \d$/.test(S.players[0].name) ? S.players[0].name : 'Golfer')).replace(/[^A-Za-z0-9]/g, '').slice(0, 14) || 'Golfer';
    return `${S.cfg.day || dayNo}-${name}-${sd.scores.map(s => Math.min(35, s).toString(36)).join('')}`;
  }
  function parseCard(code) {
    const m = /^(\d{1,4})-([A-Za-z0-9]{1,14})-([0-9a-z]{9})$/.exec(code);
    if (!m) return null;
    const scores = m[3].split('').map(c => parseInt(c, 36));
    return { day: +m[1], name: m[2], scores };
  }
  function addMate(card) {
    const k = 'wildnine-mates-' + card.day, list = store.get(k) || [];
    const i = list.findIndex(x => x.name.toLowerCase() === card.name.toLowerCase());
    if (i >= 0) list[i] = card; else list.push(card);
    store.set(k, list); return list;
  }
  function showMates(day, back, flash) {
    day = day || dayNo;
    const c = E.makeCourse(seedFor(day)), mine = store.get('wildnine-' + seedFor(day)) || (day === dayNo ? store.get('wildnine-' + ymd) : null);
    const me = (wallet().name || 'You');
    const rows = (store.get('wildnine-mates-' + day) || []).map(x => ({ ...x, tot: x.scores.reduce((a, b) => a + b, 0) }));
    if (mine && mine.scores) rows.push({ name: me + ' (you)', scores: mine.scores, tot: mine.tot, me: true });
    rows.sort((a, b) => a.tot - b.tot);
    overlay(`<div class="kicker">Mates' table · #${day}</div><h2>${esc(c.name)}</h2>
      ${flash ? `<div class="done">${flash}</div>` : ''}
      ${rows.length ? `<table class="mates">${rows.map((r, i) => `<tr class="${r.me ? 'me' : ''}"><td>${i + 1}</td><td>${esc(r.name)}</td><td>${r.tot}</td><td>${fmtPar(r.tot - c.par)}</td></tr>`).join('')}</table>` : '<p class="fine">Nobody on the table yet.</p>'}
      <p class="fine">When a mate shares their card, open their link or paste their message here to add them. On the site, your society's table fills itself in.</p>
      <textarea id="mPaste" class="name" rows="3" placeholder="Paste a mate's Wild Nine message"></textarea>
      <button class="primary" id="mAdd">Add to the table</button>
      ${day === dayNo && !store.get('wildnine-' + ymd) ? '<button class="ghost" id="mPlay">Play today\'s course</button>' : ''}
      <button class="ghost" id="mBack">Back</button>`);
    $('#mAdd').onclick = () => {
      const t = $('#mPaste').value, m = /#card-([0-9]+-[A-Za-z0-9]+-[0-9a-z]{9})/.exec(t);
      const card = m && parseCard(m[1]);
      if (!card) { $('#mPaste').value = ''; $('#mPaste').placeholder = "That doesn't look like a Wild Nine card. Paste the whole message."; return; }
      addMate(card); showMates(card.day, back, `${esc(card.name)} added.`);
    };
    if ($('#mPlay')) $('#mPlay').onclick = () => { SETUP = { mode: 'solo', official: true, day: dayNo, seed: ymd, players: [], i: 0 }; setupPlayer(); };
    $('#mBack').onclick = back || showTitle;
  }
  function openCardLink(code) {
    const card = parseCard(code);
    if (!card) return showTitle();
    addMate(card); clearHash();
    showMates(card.day, showTitle, `${esc(card.name)} shot ${card.scores.reduce((a, b) => a + b, 0)} on Wild Nine #${card.day}. They're on your table now.`);
  }

  registerSeason(seasonKey());
  function clearHash() { try { history.replaceState(null, '', location.pathname + location.search); } catch (e) { /* the viewer may not allow it */ } }

  window.addEventListener('resize', resize);
  if (window.ResizeObserver) new ResizeObserver(() => resize()).observe($('#stage'));
  resize();
  // a course behind the title screen
  newGame({ mode: 'solo', official: false, seed: ymd, players: [defaultPlayer(0)] });
  closeOverlay();
  route();
  window.addEventListener('hashchange', route);
  // try a featured hole before its Saturday: ?try=west, pirate, volcano, park or splash (practice only, nothing recorded)
  (() => { const t = (new URLSearchParams(location.search).get('try') || '').toLowerCase();
    if (E.ALL_WILD.includes(t)) { SETUP = { mode: 'solo', official: false, day: dayNo, seed: ymd, tryWild: t, players: [], i: 0 }; setupPlayer(); } })();
  requestAnimationFrame(frame);
  // start a practice try of a featured hole (used by ?try= and by preview pages)
  window.wnTryWild = t => { if (!E.ALL_WILD.includes(t)) return; closeOverlay(); SETUP = { mode: 'solo', official: false, day: dayNo, seed: ymd, tryWild: t, players: [], i: 0 }; setupPlayer(); };
  window.__wn = { streak: () => ({ now: streakNow(), bump: bumpStreak(), rain: rain() }), boards: h => boardSpots(h), get S() { return S; }, takeShot, useCard, E, nextTurn, jump(i) { S.h = i; startHole(); }, endRound: () => endRound(), get SET() { return SET; }, get wildT() { return wildT; }, party: th => themeParty(th), fit: () => fitCamera(true) };
})();
