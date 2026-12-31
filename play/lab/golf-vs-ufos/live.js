/* Golf Vs UFOs: Fourball Live. Two to four phones, one game. Only loaded by people who open a live game.
   Every phone plays the same seeded holes against the room's clock and only swaps what happened: hits, swings, flags,
   scores. Your own hits always count straight away, so a slow signal never costs you a shot. One phone (the first in the
   list that's awake) decides when a flag has gone and when the next hole starts; if it drops out the next one takes over.
   mode 'team': one course and one set of flags between you. mode 'race': your own course each; an eagle sends a raider to
   whoever's doing best, and the last one with a flag wins. Server: workers/live/live-worker.js. */
window.GVULive = function (G, URL0) {
  'use strict';
  var PICK = 11000, QUIET = 3500, LOST = 20000, LONGEST = 45000, COL = ['#7ee2c0', '#ffd36e', '#ff9fd0', '#7ec8ff'], SAY = ['Shot!', 'Help!', 'Oi!', 'Aye.'], SPOTS = [152, 412, 486];
  var N = { ws: null, code: '', seat: -1, off: 0, rtt: 1e9, on: false, P: {}, q: [], out: [], phase: 'none', mode: 'team', hole: 0, gone: {}, dmg: {}, asg: {}, inc: [], gb: [], fit: true, tries: 0 };
  var stage = document.getElementById('gvu-stage'), menuEl = document.getElementById('gvu-menu'), endEl = document.getElementById('gvu-end'), pickEl = document.getElementById('gvu-pick'), lock = null;
  var bar = document.createElement('div'); bar.className = 'gvu-lv'; bar.hidden = true; stage.appendChild(bar);
  var wait = document.createElement('div'); wait.className = 'gvu-lvw'; wait.hidden = true; stage.appendChild(wait);
  function now() { return Date.now() + N.off; }
  function esc(s) { return G.esc(s); }
  function name(s) { var p = N.P[s]; return p ? p.n || G.lad(p.w).name : 'Someone'; }
  function me() { return N.P[N.seat]; }
  function list() { return Object.keys(N.P).map(function (k) { return N.P[k]; }).sort(function (a, b) { return a.s - b.s; }); }
  function team() { return N.mode === 'team'; }
  function key() { var k = ''; try { k = sessionStorage.getItem('gvu-lk') || ''; } catch (e) { /* private window */ } if (!k) { k = N.key || Array.prototype.map.call(crypto.getRandomValues(new Uint8Array(9)), function (x) { return ('0' + x.toString(16)).slice(-2); }).join(''); try { sessionStorage.setItem('gvu-lk', k); } catch (e) { /* fine */ } } N.key = k; return k; }

  // ------------------------------------------------------------------ the line to the room
  function tx(o) { if (N.ws && N.ws.readyState === 1) N.ws.send(JSON.stringify(o)); }
  function put(m) { N.out.push(m); }
  function flush() { if (N.out.length && N.on) { while (N.out.length) tx({ t: 'b', m: N.out.splice(0, 50) }); } }
  function ping() { tx({ t: 'ping', c: Date.now() }); }
  function person(p) { var o = N.P[p.s] || { s: p.s, score: 0, hole: 0, flags: 3, st: 'pick', pins: 0, hits: 0, saves: 0, fit: 1 }; o.n = p.n; o.w = p.w; o.on = true; o.last = now(); o.off = 0; N.P[p.s] = o; return o; }
  function connect(cb) {
    var ws; N.bye = 0; try { ws = new WebSocket(URL0.replace(/^http/, 'ws') + '/r/' + N.code + '?k=' + key() + '&n=' + encodeURIComponent(G.save().nick || '') + '&w=' + G.save().who); } catch (e) { cb && cb('line'); return; }
    N.ws = ws; var said = false, t = setTimeout(function () { if (!said) ws.close(); }, 8000);
    ws.onmessage = function (e) {
      var m; try { m = JSON.parse(e.data); } catch (x) { return; } if (N.ws !== ws) return; N.heard = Date.now();
      if (m.t === 'pong') { var r = Date.now() - m.c; if (r <= N.rtt * 1.15 || r < 80) { N.rtt = Math.min(r, N.rtt * 1.02 + 1); N.off = m.now + r / 2 - Date.now(); } return; }
      if (m.t === 'no') { said = true; N.bye = 1; clearTimeout(t); cb ? cb(m.why) : gameGone(m.why); return; }
      if (m.t === 'hi') {
        said = true; clearTimeout(t); N.seat = m.s; if (N.rtt > 1e8) N.off = m.now - Date.now(); N.on = true; N.tries = 0; var had = N.phase !== 'none' && N.phase !== 'lobby';
        list().forEach(function (p) { if (!m.players.some(function (x) { return x.s === p.s; })) { if (had) drop(p); else delete N.P[p.s]; } }); m.players.forEach(person);
        [0, 250, 600, 1100, 1800].forEach(function (d) { setTimeout(ping, d); });
        if (m.playing) { N.fit = false; N.askAt = now(); put(['q']); flush(); } else if (had && N.phase !== 'over') { N.phase = 'lobby'; }
        if (cb) { cb(null, m.playing); cb = null; } else if (N.phase === 'lobby') lobby(); return;
      }
      if (m.t === 'in') { var was = N.P[m.s], p = person(m); if (N.phase === 'lobby') { lobby(); G.sfx.pick(); } else if (was) G.note(name(p.s) + '\'s back', COL[p.s]); return; }
      if (m.t === 'out') { if (N.phase === 'lobby' || N.phase === 'none') { delete N.P[m.s]; lobby(); } else if (N.P[m.s]) { drop(N.P[m.s]); if (N.phase !== 'over') G.note(name(m.s) + '\'s lost signal', '#ffb08a'); } return; }
      if (m.t === 'start') { begin(m.mode, m.seed, m.at); return; }
      if (m.t === 'open') { list().forEach(function (x) { if (!x.on) delete N.P[x.s]; }); N.phase = 'lobby'; quiet(); lobby(); return; }
      if (m.t === 'b') { if (N.P[m.s]) { N.P[m.s].last = now(); m.m.forEach(function (x) { N.q.push([m.s, x]); }); if (N.phase === 'out' || N.phase === 'over') drain(); } }
    };
    ws.onclose = function () { clearTimeout(t); if (N.ws !== ws) return; N.ws = null; N.on = false; if (N.bye) return; if (cb && !said) { cb('line'); cb = null; return; } if (N.phase === 'over') return; again(); };
  }
  function deaf() { // phones often lose signal without being told: nothing heard for a few seconds means the line's gone
    if (!N.on || N.bye || !N.ws || (N.ws.readyState < 2 && Date.now() - N.heard < 6500)) return; var old = N.ws; old.onclose = null; N.ws = null; N.on = false; try { old.close(); } catch (e) { /* gone */ } if (N.phase !== 'over') again();
  }
  function there(p) { return p.on && (p.s === N.seat || now() - p.last < 7000); }
  function again() { if (N.bye) return; if (++N.tries > 40) { gameGone('line'); return; } setTimeout(function () { if (!N.bye && !N.on) connect(); }, Math.min(2500, 300 + N.tries * 300)); if (N.phase === 'lobby') lobby('Finding your signal...'); }
  function drop(p) { p.on = false; p.off = now(); }
  function gameGone(why) { var card = N.phase; leave(1); if (card !== 'none') { front(why === 'line' ? 'We couldn\'t get back to your game. Your signal may have dropped.' : 'That game has finished.'); } }
  function leave(stay) { N.bye = 1; try { if (N.ws) N.ws.close(); } catch (e) { /* gone */ } N.ws = null; N.on = false; N.P = {}; N.phase = 'none'; N.seat = -1; quiet(); try { history.replaceState(null, '', location.pathname + (G.test ? '?live=test' : '')); } catch (e) { /* fine */ } if (lock) { try { lock.release(); } catch (e) { /* fine */ } lock = null; } if (!stay) G.menu(); }
  function quiet() { bar.hidden = true; wait.hidden = true; pickEl.hidden = true; }

  // ------------------------------------------------------------------ getting everyone to the first tee
  function golfers() { var w = G.save().who || 'dave'; return '<div class="gvu-who" role="group" aria-label="Who\'s on the tee">' + G.LADS.slice(0, 4).map(function (l, i) { return '<button type="button" data-w="' + l.id + '" aria-pressed="' + (w === l.id) + '"><i style="background-position:' + i * 25 + '% 0"></i><b>' + l.name.replace(/^(Big|Steady) /, '') + '</b></button>'; }).join('') + '</div>'; }
  function logo() { return '<div class="gvu-logo" aria-label="Golf Vs UFOs"><span class="gvu-saucer" aria-hidden="true"></span><b>GOLF</b><i>VS</i><b>UFOs</b></div>'; }
  function card(html, bare) { G.backdrop(); G.buttons(); endEl.hidden = true; menuEl.innerHTML = (bare ? '' : logo()) + html; menuEl.hidden = false; menuEl.scrollTop = 0; }
  function on(id, f) { var e = document.getElementById(id); if (e) e.onclick = f; }
  function tidy(n) { return String(n || '').replace(/[^A-Za-z0-9\u00C0-\u024F' ]/g, '').replace(/\s+/g, ' ').trim().slice(0, 12); }
  function front(msg) { // start one, or join one
    var j = N.code && !msg; if (!G.save().who) G.setWho('dave');
    card('<p class="gvu-kick">Fourball Live</p><h2>' + (j ? 'You\'re wanted on the first tee' : 'Play with your mates, live') + '</h2>' + (msg ? '<p class="gvu-lverr" role="alert">' + esc(msg) + '</p>' : '') +
      (j ? '<p>UFOs are after the flags. You\'re here to stop them.</p>' : '<p>Two to four of you, each on your own phone.</p>') + '<div class="gvu-send"><label for="gvu-ln">Your name</label><input id="gvu-ln" maxlength="12" autocomplete="off" placeholder="What your mates call you" value="' + esc(tidy(G.save().nick)) + '"></div>' + golfers() + '<div class="gvu-golfstats" id="gvu-golfstats" aria-live="polite">' + G.trait() + '</div>' +
      '<button type="button" class="gvu-btn hot" id="gvu-lgo">' + (j ? 'Join the game' : 'Start a game') + '</button>' + (j ? '' : '<div class="gvu-lvcode"><label for="gvu-lc">Got a code?</label><input id="gvu-lc" maxlength="6" autocomplete="off" autocapitalize="characters" spellcheck="false" placeholder="ABCDEF"><button type="button" class="gvu-btn alt small" id="gvu-lj">Join</button></div>') +
      '<p class="gvu-note">No sign-up. Names are only shown to the people in your game and aren\'t kept.</p><button type="button" class="gvu-btn alt small" id="gvu-lx">Back to the game</button>');
    Array.prototype.forEach.call(menuEl.querySelectorAll('[data-w]'), function (b) { b.onclick = function () { G.setWho(b.getAttribute('data-w')); Array.prototype.forEach.call(menuEl.querySelectorAll('[data-w]'), function (x) { x.setAttribute('aria-pressed', x === b); }); document.getElementById('gvu-golfstats').innerHTML = G.trait(); G.sfx.pick(); }; });
    function mine() { G.au(); G.save().nick = tidy(document.getElementById('gvu-ln').value); G.persist(); }
    on('gvu-lx', function () { N.code = ''; leave(); });
    on('gvu-lj', function () { var c = document.getElementById('gvu-lc').value.toUpperCase().replace(/[^A-Z]/g, ''); if (c.length !== 6) { document.getElementById('gvu-lc').focus(); return; } mine(); N.code = c; join(); });
    on('gvu-lgo', function () { mine(); if (j) { join(); return; } busy(); fetch(URL0 + '/new').then(function (r) { if (!r.ok) throw 0; return r.json(); }).then(function (r) { N.code = r.code; join(); }).catch(function () { N.code = ''; front('Live games aren\'t available just now. Everything else still works, so have a round while you wait.'); }); });
  }
  function busy() { var b = document.getElementById('gvu-lgo'); if (b) { b.disabled = true; b.textContent = 'Walking to the tee...'; } }
  function join() {
    busy(); N.P = {}; N.rtt = 1e9; connect(function (why, playing) {
      if (why) { N.code = ''; front(why === 'full' ? 'That game already has four players.' : why === 'started' ? 'They\'ve already teed off. Ask for a shout when they start the next one.' : 'We couldn\'t reach that game. Check your signal and try again.'); return; }
      try { history.replaceState(null, '', location.pathname + '?live=' + N.code); } catch (e) { /* fine */ } G.step1('live-join');
      if (!playing) { N.phase = 'lobby'; lobby(); } else N.phase = 'lobby';
    });
  }
  function link() { return location.origin + location.pathname + '?live=' + N.code; }
  function lobby(msg) {
    if (N.phase !== 'lobby') return; var L = list(), first = L[0] && L[0].s === N.seat, can = L.length > 1 && N.on;
    card('<p class="gvu-kick">Fourball Live · ' + N.code + '</p><h2>' + (can ? 'Who\'s in' : 'Waiting for your mates') + '</h2>' + (msg ? '<p class="gvu-lverr">' + esc(msg) + '</p>' : '') + '<p>UFOs are after the flags. Hit them before they get away with one.</p><div class="gvu-lvin">' + [0, 1, 2, 3].map(function (i) { var p = L[i]; return p ? '<div style="--c:' + COL[p.s] + '"><i style="background-position:' + G.idx(p.w) * 25 + '% 0"></i><b>' + esc(name(p.s)) + (p.s === N.seat ? ' <small>you</small>' : '') + '</b></div>' : '<div class="none"><i></i><b>Free spot</b></div>'; }).join('') + '</div>' +
      (L.length < 4 ? '<button type="button" class="gvu-btn' + (can ? ' alt' : '') + '" id="gvu-lsh">Send the link to your mates</button>' : '') +
      (first ? '<h3>Pick a game</h3><div class="gvu-lvm"><button type="button" class="gvu-btn hot" data-m="team"' + (can ? '' : ' disabled') + '>Defend together<small>One course, three flags, all of you. How far can you get?</small></button><button type="button" class="gvu-btn hot" data-m="race"' + (can ? '' : ' disabled') + '>Last one standing<small>Your own flags each. An eagle sends a raider to whoever\'s doing best.</small></button></div>' + (can ? '' : '<p class="gvu-note">You can start as soon as one mate\'s here.</p>') : '<p>' + esc(L[0] ? name(L[0].s) : 'Your mate') + ' picks the game. Sit tight.</p>') +
      '<button type="button" class="gvu-btn alt small" id="gvu-lx">Leave</button>', 1);
    on('gvu-lx', function () { N.code = ''; leave(); });
    on('gvu-lsh', function () { var b = this, t = 'We need you on the first tee. Golf Vs UFOs, live, right now: '; G.au(); if (navigator.share) { navigator.share({ text: t, url: link() }).catch(function () { /* closed */ }); return; } try { navigator.clipboard.writeText(t + link()).then(function () { b.textContent = 'Copied: paste it in the group chat'; }); } catch (e) { b.textContent = link(); } });
    Array.prototype.forEach.call(menuEl.querySelectorAll('[data-m]'), function (b) { b.onclick = function () { G.au(); b.disabled = true; tx({ t: 'start', mode: b.getAttribute('data-m'), seed: crypto.getRandomValues(new Uint32Array(1))[0] >>> 1, at: now() + 1000 }); }; });
  }

  // ------------------------------------------------------------------ playing
  function begin(mode, seed, at, snap) {
    N.mode = mode; N.seed = seed; N.hole = 0; N.t0 = N.t0h = 0; N.fit = !snap; N.phase = 'pick'; N.q = []; N.out = []; N.gone = {}; N.dmg = {}; N.asg = {}; N.inc = []; N.gb = []; N.sent = 0; N.ghost = 0; N.pinsAll = 0; N.size = Math.max(1, list().filter(function (p) { return p.on; }).length); N.last = 0; N.rows = '';
    list().forEach(function (p) { if (!p.on) { delete N.P[p.s]; return; } p.score = 0; p.hole = 1; p.flags = 3; p.st = 'pick'; p.pins = p.hits = p.saves = 0; p.outT = 0; p.fit = 1; p.last = now(); p.sw = 0; p.say = ''; });
    N.pickBy = at + PICK; N.dead = N.pickBy + 1200; menuEl.hidden = true; endEl.hidden = true; wait.hidden = true;
    G.begin(mode, seed); if (document.activeElement && document.activeElement.blur) document.activeElement.blur(); bar.hidden = false; G.step1('live-' + mode);
    if (navigator.wakeLock) navigator.wakeLock.request('screen').then(function (l) { lock = l; }).catch(function () { /* fine */ });
  }
  function awake(p) { return p.on && (p.s === N.seat ? N.fit : p.fit && now() - p.last < QUIET); }
  function host() { var h = list().filter(awake)[0]; return !!h && h.s === N.seat; }
  function living() { return list().filter(function (p) { return p.st !== 'out' && (there(p) || now() - (p.on ? p.last : p.off) < LOST); }); }
  function beat() { var S = G.S(), p = me(); if (!p || !S) return; if (p.st !== 'out') { p.score = S.score; p.hole = S.hole; p.flags = G.flags(); p.pins = S.perks.pins || 0; p.hits = S.hits; p.saves = S.saved; } p.fit = N.fit ? 1 : 0; put(['s', p.score, p.hole, p.flags, p.st, p.pins, p.hits, p.saves, p.fit, p.outT || 0]); N.last = now(); if (host() && N.hole) put(['go', N.hole, N.t0h, N.size, N.pinsAll]); if (team() && host() && N.phase === 'play') put(['F', S.flags.join(''), N.hole]); } // said again every second, so nobody can miss a hole
  function state(st) { var p = me(); if (p && p.st !== 'out') p.st = st; beat(); flush(); }

  function drain() { while (N.q.length) { var m = N.q.shift(); got(m[0], m[1]); } }
  function got(s, m) {
    var S = G.S(), p = N.P[s], k = m[0], u; if (!p || !S) return;
    if (k === 's') { p.score = m[1]; p.hole = m[2]; p.flags = m[3]; if (m[4] === 'out' && p.st !== 'out') G.note(name(s) + '\'s out!', COL[s]); p.st = m[4]; p.pins = m[5]; p.hits = m[6]; p.saves = m[7]; p.fit = m[8]; p.outT = m[9]; return; }
    if (k === 'e') { p.say = SAY[m[1]] || ''; p.sayT = now(); N.rows = ''; if (N.phase === 'play') G.note(name(s) + ': ' + p.say, COL[s]); else G.sfx.pick(); if (N.phase === 'over' || N.phase === 'out') table(); return; }
    if (k === 'q') { if (host()) put(['S', { mode: N.mode, seed: N.seed, hole: N.hole, next: S.hole, t0: N.t0h, dead: N.dead, by: N.pickBy, play: N.phase === 'play' || N.phase === 'set', flags: S.flags.join(''), gone: Object.keys(N.gone), dmg: N.dmg, size: N.size, pins: N.pinsAll }]); return; }
    if (k === 'S') { if (!N.fit) snap(m[1]); return; }
    if (N.phase === 'lobby' || N.phase === 'none' || N.phase === 'over') return;
    if (k === 'go') { if (m[1] > N.hole) go(m[1], m[2], m[3], m[4]); return; }
    if (k === 'x') { if (m[1] === N.seat && N.phase !== 'out') for (var i = 0; i < Math.min(3, m[2]); i++) if (N.inc.length < 4) N.inc.push(s); return; }
    if (!team()) return;
    if (k === 'h') { if (m[3]) N.gone[m[1]] = 1; else N.dmg[m[1]] = (N.dmg[m[1]] || 0) + m[2]; u = G.find(m[1]); if (u) G.struck(u, m[2], m[3], name(s), COL[s]); return; }
    if (k === 'b') { p.sw = .35; p.arm = m[5]; if (N.gb.length < 24) N.gb.push({ s: s, x: G.TEE.x, y: G.TEE.y, vx: m[1], vy: m[2], g: m[3], w: m[4], t: 0, tr: [], sp: m[5] }); return; }
    if (k === 'a') { u = G.find(m[1]); if (u) { if (u.flag !== m[2] && u.flag >= 0) { u.flag = m[2]; u.x = G.FLAGS[m[2]]; } } else N.asg[m[1]] = m[2]; return; }
    if (k === 'F') { if (m[2] === N.hole && !host()) flags(m[1]); return; }
    if (k === 'g') { if (host()) { var f = S.flags.indexOf(0); if (f >= 0) { G.flagBack(f); beat(); } } return; }
    if (k === 'n') { if (m[1] > S.hole) next(m[1], m[2]); }
  }
  function flags(str) { var S = G.S(); [0, 1, 2].forEach(function (i) { var v = +str[i]; if (S.flags[i] && !v) G.loseFlag({ flag: i, x: G.FLAGS[i], y: 480, ok: 1 }); else if (!S.flags[i] && v) G.flagBack(i); }); }
  function next(h, by) { // everyone walks to the next tee
    var S = G.S(); if (team()) { G.clear(); N.gone = {}; N.dmg = {}; N.asg = {}; } while (S.hole < h) G.next(); N.phase = 'pick'; N.pickBy = by; N.dead = team() ? by + 1200 : N.dead; state('pick');
  }
  function go(h, t0, size, pins) {
    var S = G.S(); N.hole = h; N.t0 = N.t0h = t0; N.size = size; N.pinsAll = pins; N.ghost = 1; N.dead = t0 + LONGEST; if (N.phase === 'out') { spectate(); return; } if (S.lost) return;
    if (S.hole < h) { if (team()) { G.clear(); N.gone = {}; N.dmg = {}; N.asg = {}; } while (S.hole < h) G.next(); }
    G.auto(); N.phase = 'set'; N.cap = 0; state('ready');
  }
  function snap(o) { // back after losing signal: pick the game up where it is now
    if (!G.live()) begin(o.mode, o.seed, now(), 1); var S = G.S(); N.fit = true; N.size = o.size; N.pinsAll = o.pins; N.dead = o.dead;
    if (N.phase === 'out') { N.hole = o.hole; state('out'); return; }
    if (team()) { G.clear(); N.gone = {}; N.dmg = o.dmg || {}; N.asg = {}; (o.gone || []).forEach(function (x) { N.gone[x] = 1; }); flags(o.flags); }
    else if (o.play && o.hole === N.hole) { N.slip = 1; state(me().st); return; } // your own course waited for you
    if (!team() && S.hole > o.hole) { N.hole = o.hole; G.auto(); N.phase = 'pick'; N.pickBy = now(); state('ready'); return; } // we got ahead of the others while we couldn't hear them
    N.hole = o.hole; N.t0 = N.t0h = o.t0; var h = o.play ? o.hole : o.next; while (S.hole < h) G.next();
    if (o.play) { G.auto(); N.phase = 'set'; state('ready'); } else { N.phase = 'pick'; N.pickBy = o.by; state('pick'); }
  }
  function hosting() {
    if (!host()) return; var S = G.S(), L = living(), want = N.hole + 1, t = now();
    if (N.phase === 'over' || (team() && S.lost)) return;
    var here = L.filter(there); if (!here.length) return;
    if (team() && (N.phase === 'play' || N.phase === 'set')) return; // the hole ends when the sky's clear
    if (t > N.dead || here.every(function (p) { return p.hole >= want && p.st === 'ready'; })) { var pins = 0; list().forEach(function (p) { pins += p.pins || 0; }); var m = ['go', want, Math.round(t + 1700), here.length, pins]; put(m); flush(); go(m[1], m[2], m[3], m[4]); }
  }
  function frame(dt) {
    var S = G.S(), t = now(), i; drain(); if (!G.live() || N.phase === 'over') return; S = G.S();
    if (!N.on) { tell('<b>Finding your signal...</b><span>' + (team() ? 'Your mates are holding the fort.' : 'Your course is waiting for you.') + '</span>'); N.slip = 1; return; }
    if (!N.fit) { if (t - N.askAt > 2500) { N.fit = true; N.slip = 1; } else { tell('<b>Back on the tee...</b>'); return; } }
    if (N.phase === 'out') { if (t - N.last > 1000) beat(); hosting(); ended(); flush(); return; }
    if (N.phase === 'pick') { G.step(dt); if (S.pick) clock((N.pickBy - t) / PICK); if ((S.pick || S.want) && t > N.pickBy) G.auto(); if (!S.pick && !S.want && me().st === 'pick') state('ready'); waiting(); }
    else if (N.phase === 'set') { G.step(dt); if (t >= N.t0) { G.auto(); if (!team()) N.slip = 0; G.hole(); N.phase = 'play'; N.stepped = 0; state('play'); wait.hidden = true; } else waiting(); }
    else if (N.phase === 'play') {
      var goal = (t - N.t0) / 1000; if (N.slip) { if (!team()) N.t0 = t - S.T * 1000; N.slip = 0; goal = (t - N.t0) / 1000; } if (!team() && goal - S.T > 1) { N.t0 = t - S.T * 1000 - 33; goal = S.T + .033; }
      var behind = goal - S.T; if (behind > .6) G.hush(1); for (i = 0; i < 2400 && goal - S.T > .004 && N.phase === 'play' && !S.lost; i++) G.step(Math.min(.033, goal - S.T)); if (S.lost) G.step(dt); if (behind > .6) G.hush(0);
      if (wait.innerHTML) tell('');
      if (!team() && N.inc.length && S.T > 1.5 && (N.cool = (N.cool || 0) - dt) <= 0 && N.cap < 5) { var f = N.inc.shift(); N.cool = 1.8; N.cap++; G.raid(f + '', S.hole); G.note(name(f) + ' sent you a raider!', COL[f]); }
    }
    N.gb.forEach(function (b) { b.t += dt; b.vx += G.wind() * b.w * dt; b.vy += G.G * b.g * dt; b.x += b.vx * dt; b.y += b.vy * dt; b.tr.push([b.x, b.y]); if (b.tr.length > 14) b.tr.shift(); }); N.gb = N.gb.filter(function (b) { return b.t < 3 && b.y < G.TEE.y + 40 && b.x > -40 && b.x < 580 && !(b.t > .12 && !b.sp && G.near(b.x, b.y)); });
    list().forEach(function (p) { if (p.sw > 0) p.sw = Math.max(0, p.sw - dt); });
    if (t - N.last > 1000) beat(); if ((N.fl = (N.fl || 0) + dt) > .08) { N.fl = 0; flush(); } hosting(); ended(); rows();
  }

  // ------------------------------------------------------------------ what the game tells us
  var api = {
    frame: frame, front: front, busy: function () { return N.phase !== 'none'; }, playing: function () { return N.phase === 'play'; },
    open: function (code) { N.code = /^[A-Z]{6}$/.test(code) ? code : ''; front(); },
    size: function () { return team() ? N.size : 1; }, race: function () { return !team(); }, pins: function (n) { return team() ? N.pinsAll : n; },
    flagFor: function (e, f) { return team() && N.asg[e.id] !== undefined ? N.asg[e.id] : f; },
    born: function (u) { if (!team()) return; if (N.gone[u.id]) { u.gone = u.dead = true; return; } if (N.dmg[u.id]) { u.hp = Math.max(1, u.hp - N.dmg[u.id]); } if (u.k === 'abduct' && u.flag >= 0 && host()) put(['a', u.id, u.flag]); },
    hit: function (u, dmg) { if (!team() || u.id === undefined) return; var d = u.hp <= 0; if (d) N.gone[u.id] = 1; else N.dmg[u.id] = (N.dmg[u.id] || 0) + dmg; put(['h', u.id, dmg, d ? 1 : 0]); },
    lose: function (u) { if (!team() || u.ok) return true; if (!host()) return false; setTimeout(function () { beat(); flush(); }, 0); return true; },
    boss: function () { if (team()) { if (host()) { var f = G.S().flags.indexOf(0); if (f >= 0) { G.flagBack(f); beat(); } return f >= 0; } return G.S().flags.indexOf(0) >= 0; } attack(1, 1); return false; },
    green: function () { if (!team()) return false; if (host()) { var f = G.S().flags.indexOf(0); if (f >= 0) { G.flagBack(f); beat(); } } else put(['g']); return true; },
    eagle: function (n) { if (!team()) attack(n - 1); },
    shot: function (d, g, w, sp) { if (team()) put(['b', Math.round(d.vx), Math.round(d.vy), +g.toFixed(2), w, sp ? 1 : 0]); },
    clear: function () { // the sky's empty
      if (N.phase !== 'play') return; if (team()) { if (host()) { var by = Math.round(now() + PICK); put(['n', G.S().hole + 1, by]); flush(); next(G.S().hole + 1, by); } } else next(G.S().hole + 1, now() + PICK);
    },
    steve: function (u, dmg) { if (u.hp - dmg <= 0) N.gone[u.id] = 1; else N.dmg[u.id] = (N.dmg[u.id] || 0) + dmg; G.struck(u, dmg, u.hp - dmg <= 0, 'Steve', '#fff4d6'); }, // happens on every phone by itself, so nothing's sent
    over: over, draw: draw, where: function () { return 'Hole ' + G.S().hole + ' · ' + (team() ? 'Defend together' : 'Last one standing'); }, goal: function () { return team() ? 'Don\'t lose all three flags' : 'Last one with a flag wins'; },
    N: N, now: now, host: host, leave: function () { N.code = ''; leave(); }
  };
  function attack(n, all) { // an eagle: whoever's doing best gets the raider
    var L = living().filter(function (p) { return p.s !== N.seat; }).sort(function (a, b) { return b.flags - a.flags || b.score - a.score; }), t = now(); if (!L.length || (!all && t - N.sent < 2500)) return; N.sent = t;
    (all ? L : L.slice(0, 1)).forEach(function (p) { put(['x', p.s, Math.min(2, n)]); }); G.note(all ? 'Raiders for everyone!' : 'Raider sent to ' + name(L[0].s) + '!', '#ff8a7a');
  }

  // ------------------------------------------------------------------ on screen
  function tell(html) { if (wait.last === html) return; wait.last = html; wait.innerHTML = html; wait.hidden = !html; Array.prototype.forEach.call(wait.querySelectorAll('[data-e]'), function (b) { b.onclick = function () { shout(+b.getAttribute('data-e')); }; }); }
  function shout(i) { var p = me(); if (now() - (N.shoutT || 0) < 900) return; N.shoutT = now(); p.say = SAY[i]; p.sayT = now(); N.rows = ''; put(['e', i]); flush(); G.sfx.pick(); if (N.phase === 'over' || N.phase === 'out') table(); }
  function shouts() { return '<div class="gvu-lvs">' + SAY.map(function (x, i) { return '<button type="button" data-e="' + i + '">' + x + '</button>'; }).join('') + '</div>'; }
  function waiting() {
    var S = G.S(); if (S.pick || S.want) { tell(''); return; } if (N.phase === 'set') { tell(S.hole === 1 ? '' : '<b>Hole ' + S.hole + '</b><span>Here they come</span>'); return; }
    var L = living().filter(function (p) { return there(p) && p.s !== N.seat && !(p.hole >= S.hole && p.st === 'ready'); }); tell('<b>' + (L.length ? 'Waiting for ' + L.map(function (p) { return esc(name(p.s)); }).join(' and ') : 'Ready') + '</b><span>' + (L.length ? team() || L[0].st === 'pick' ? S.hole === 1 ? 'Reading the job' : 'Still choosing' : 'Still fighting them off' : 'Everyone\'s in') + '</span>' + shouts());
  }
  function clock(k) { var c = document.getElementById('gvu-lvt'); if (!c) { c = document.createElement('div'); c.id = 'gvu-lvt'; c.innerHTML = '<i></i>'; pickEl.insertBefore(c, pickEl.firstChild); } c.firstChild.style.width = Math.max(0, Math.min(1, k)) * 100 + '%'; }
  function rowHtml(p, big) { var on2 = there(p), fl = p.st === 'out' ? '<em>Out</em>' : !on2 ? '<em>No signal</em>' : team() ? '' : '<em>' + '\u2691'.repeat(Math.max(0, p.flags)) + '<s>' + '\u2691'.repeat(3 - Math.max(0, p.flags)) + '</s></em>'; return '<div class="' + (p.s === N.seat ? 'me ' : '') + (p.st === 'out' ? 'out' : '') + '" style="--c:' + COL[p.s] + '"><i></i><b>' + esc(name(p.s)) + '</b>' + (p.say && now() - p.sayT < 2600 ? '<q>' + p.say + '</q>' : fl) + '<u>' + p.score.toLocaleString('en-GB') + '</u></div>'; }
  function rows() { var p = me(), S = G.S(); if (p && p.st !== 'out') { p.score = S.score; p.flags = G.flags(); } var h = list().slice().sort(function (a, b) { return (a.st === 'out') - (b.st === 'out') || b.score - a.score; }).map(function (x) { return rowHtml(x); }).join(''); if (h !== N.rows) { N.rows = h; bar.innerHTML = h; } bar.hidden = !!S.pick || N.phase === 'over' || N.phase === 'out'; }
  function draw(cx, tw) {
    if (!team() || N.phase === 'none' || N.phase === 'lobby') return; var i = 0;
    list().forEach(function (p) {
      if (p.s === N.seat || !p.on) return; p.x = SPOTS[i++]; var left = p.x < 270, ks = p.sw > 0 ? 1 - p.sw / .35 : 0; cx.save(); cx.translate(p.x, G.GROUND - 5); cx.scale(left ? .82 : -.82, .82); G.drawGolfer(tw + p.s, cx, 0, 0, G.lad(p.w).look, '#d7dde6', p.sw > 0 ? -2.35 + ks * 3.6 : .32, G.lad(p.w).club); cx.restore();
      cx.save(); cx.font = '800 20px Poppins,system-ui'; cx.textAlign = 'center'; cx.lineWidth = 4; cx.strokeStyle = 'rgba(8,10,30,.8)'; cx.strokeText(name(p.s), p.x, G.GROUND - 112); cx.fillStyle = COL[p.s]; cx.fillText(name(p.s), p.x, G.GROUND - 112); cx.restore();
    });
    N.gb.forEach(function (b) { var p = N.P[b.s]; if (!p || p.x === undefined) return; var k = Math.max(0, 1 - b.t / .5), dx = (p.x - G.TEE.x) * k * k; cx.save(); cx.globalAlpha = .75; cx.fillStyle = COL[b.s]; b.tr.forEach(function (q, j) { cx.globalAlpha = .5 * j / b.tr.length; cx.beginPath(); cx.arc(q[0] + dx, q[1], 2 + 2 * j / b.tr.length, 0, 7); cx.fill(); }); cx.globalAlpha = 1; cx.fillStyle = '#fff'; cx.beginPath(); cx.arc(b.x + dx, b.y, b.sp ? 9 : 5, 0, 7); cx.fill(); cx.restore(); });
  }

  // ------------------------------------------------------------------ the end
  function order() { return list().slice().sort(function (a, b) { return team() ? b.score - a.score : (a.st === 'out') - (b.st === 'out') || (b.outT || 0) - (a.outT || 0) || b.score - a.score; }); }
  function over() { // your last flag's gone
    var p = me(); if (!p || N.phase === 'over' || N.phase === 'out') return; quiet();
    if (team()) { beat(); flush(); finished(); return; }
    beat(); p.st = 'out'; p.outT = Math.round(now()); state('out'); N.phase = 'out'; if (living().length > 1) spectate(); else ended();
  }
  function ended() { if (team() || N.phase === 'over' || !N.hole) return; var L = living(); if (L.length > 1) return; if (L.length === 1 && L[0].s === N.seat && N.phase !== 'out') { G.stop(); } finished(); }
  function table() { var t = document.getElementById('gvu-lvtab'); if (t) t.innerHTML = order().map(function (p) { return rowHtml(p, 1); }).join(''); }
  function endCard(html) { G.stop(); quiet(); menuEl.hidden = true; endEl.innerHTML = html; endEl.hidden = false; endEl.scrollTop = 0; table(); Array.prototype.forEach.call(endEl.querySelectorAll('[data-e]'), function (b) { b.onclick = function () { shout(+b.getAttribute('data-e')); }; }); on('gvu-lx', function () { N.code = ''; leave(); }); }
  function spectate() {
    var L = living(); endCard('<p class="gvu-kick">Last one standing · hole ' + Math.max(1, N.hole) + '</p><h2>You\'re out. Now cause trouble</h2><div class="gvu-lv big" id="gvu-lvtab"></div>' + (N.ghost > 0 ? '<p>You get one raider every hole. Who\'s having it?</p><div class="gvu-lvs">' + L.map(function (p) { return '<button type="button" data-g="' + p.s + '" style="border-color:' + COL[p.s] + '">' + esc(name(p.s)) + '</button>'; }).join('') + '</div>' : '<p>Raider sent. You get another one next hole.</p>') + shouts() + '<button type="button" class="gvu-btn alt small" id="gvu-lx">Leave</button>');
    Array.prototype.forEach.call(endEl.querySelectorAll('[data-g]'), function (b) { b.onclick = function () { if (N.ghost < 1) return; N.ghost = 0; put(['x', +b.getAttribute('data-g'), 1]); flush(); G.sfx.alarm(); spectate(); }; });
    clearInterval(N.tab); N.tab = setInterval(function () { if (N.phase !== 'out') { clearInterval(N.tab); return; } table(); }, 700);
  }
  function finished() {
    var S = G.S(), R = order(), won = !team() && R[0] && R[0].s === N.seat, h = Math.max(0, S.hole - 1), sv = G.save(), was; N.phase = 'over'; clearInterval(N.tab); sv.live = sv.live || { team: 0, wins: 0, plays: 0 }; was = sv.live.team; sv.live.plays++; if (won) sv.live.wins++; if (team()) sv.live.team = Math.max(was, h);
    var pay = G.pay(), tot = 0, saver = R.slice().sort(function (a, b) { return b.saves - a.saves; })[0]; R.forEach(function (p) { tot += p.score; });
    var share = team() ? R.map(function (p) { return name(p.s); }).join(', ') + ' held off the UFOs for ' + h + (h === 1 ? ' hole' : ' holes') + '. Golf Vs UFOs, live with your mates:' : name(R[0].s) + ' was the last one standing. Golf Vs UFOs, live with your mates:';
    var first = list().filter(function (p) { return p.on; })[0]; first = first && first.s === N.seat;
    endCard('<p class="gvu-kick">Fourball Live</p><h2>' + (team() ? h ? 'You held them off for ' + h + (h === 1 ? ' hole' : ' holes') : 'They got you on the first' : won ? 'Last one standing!' : esc(name(R[0].s)) + ' wins it') + '</h2><p>' + (team() ? (h > was && was ? '<b>Your best together.</b> ' : '') + tot.toLocaleString('en-GB') + ' points between you.' + (saver && saver.saves ? ' ' + esc(name(saver.s)) + ' saved the most flags: ' + saver.saves + '.' : '') : won ? 'They\'ll want another go. Give them one.' : 'You got to hole ' + (me() ? me().hole : S.hole) + '.') + '</p><div class="gvu-lv big" id="gvu-lvtab"></div>' + shouts() + '<p class="gvu-note">' + pay + '</p>' +
      (first ? '<button type="button" class="gvu-btn hot" id="gvu-lag">Go again</button>' : '<p>' + esc(name((list().filter(function (p) { return p.on; })[0] || R[0]).s)) + ' can start the next one.</p>') + '<button type="button" class="gvu-btn alt" id="gvu-lsr">Share it</button><button type="button" class="gvu-btn alt small" id="gvu-lx">Leave</button>');
    if (won) G.sfx.level();
    on('gvu-lag', function () { tx({ t: 'open' }); }); on('gvu-lsr', function () { var b = this, u = location.origin + location.pathname; if (navigator.share) { navigator.share({ text: share, url: u }).catch(function () { /* closed */ }); return; } try { navigator.clipboard.writeText(share + ' ' + u).then(function () { b.textContent = 'Copied'; }); } catch (e) { /* fine */ } });
    clearInterval(N.keep); N.keep = setInterval(function () { if (N.phase !== 'over') { clearInterval(N.keep); return; } var f = list().filter(function (p) { return p.on; })[0]; if (f && f.s === N.seat && !document.getElementById('gvu-lag')) { var b = document.createElement('button'); b.type = 'button'; b.className = 'gvu-btn hot'; b.id = 'gvu-lag'; b.textContent = 'Go again'; b.onclick = function () { tx({ t: 'open' }); }; endEl.appendChild(b); } }, 1500);
  }
  setInterval(function () { if (N.on) { ping(); deaf(); } }, 2500);
  document.addEventListener('visibilitychange', function () { if (document.hidden || N.phase === 'none') return; N.rtt = 1e9; ping(); if (!team()) N.slip = 1; setTimeout(deaf, 1500); N.heard = Math.max(N.heard || 0, Date.now() - 5000); if (navigator.wakeLock && G.live()) navigator.wakeLock.request('screen').then(function (l) { lock = l; }).catch(function () { /* fine */ }); });
  return api;
};
