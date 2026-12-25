/* The Weekend Medal (/play/weekend-medal/): a free national stableford for normal weekend rounds.
   Your card goes to the alerts worker (/wm/...), a mate signs it from a link, the result is in at 9pm on Sunday.
   ?c=<card>  a mate has been sent a card to sign      ?demo=1  a pretend weekend, kept in this tab only */
(function () {
  'use strict';
  var box = document.getElementById('wm');
  if (!box) return;
  var API = 'https://golfpriceai-alerts.golfpriceai.workers.dev', PAGE = 'https://golfpriceai.com/play/weekend-medal/';
  var Q = new URLSearchParams(location.search), DEMO = Q.get('demo') === '1';
  if (/^(localhost|127\.0\.0\.1)$/.test(location.hostname) && Q.get('api')) API = 'http://localhost:' + Number(Q.get('api')); // tests only
  function get(k, d) { try { var v = JSON.parse(localStorage.getItem(k)); return v == null ? d : v; } catch (e) { return d; } }
  function put(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* private tab */ } }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function track(n, p) { try { if (window.gtag && !DEMO) window.gtag('event', n, p || {}); } catch (e) { /* fine */ } }
  function $(id) { return document.getElementById(id); }
  function pid() {
    var p = get('gpPid', '');
    if (!/^[a-z0-9]{12,32}$/.test(p)) {
      var a = 'abcdefghijklmnopqrstuvwxyz0123456789', b = new Uint8Array(16); crypto.getRandomValues(b);
      p = Array.prototype.map.call(b, function (x) { return a[x % a.length]; }).join(''); put('gpPid', p);
    }
    return p;
  }
  function api(path, body) {
    if (DEMO) return Promise.resolve(demo(path, body));
    if (body) body.pid = pid(); else path += (path.indexOf('?') < 0 ? '?' : '&') + 'pid=' + pid();
    return fetch(API + path, body ? { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) } : {}).then(function (r) { return r.json(); });
  }

  /* ------------------------------------------------------------ words and dates */
  var NAMES = { gold: 'Gold', silver: 'Silver', bronze: 'Bronze' };
  var LINE = {
    gold: ['Your handicap secretary has just sat up.', 'Print it. Frame it. Mention it at every meal.', 'Somebody check this golfer’s bag for wings.'],
    silver: ['Played to your handicap or better. Most golfers don’t, most weekends.', 'Properly good golf. Act like it happens all the time.'],
    bronze: ['A medal’s a medal. Get it on the fridge.', 'Solid. One fewer three-putt and it’s silver.'],
    '': ['You turned up and you signed for it. That’s the hard part.', 'We’ve all had that round. Most of us had it last week.', 'The course won this one. Rematch on Saturday.'] };
  function line(c) { var l = LINE[c.medal || '']; return l[(c.pts + c.hcp + 60) % l.length]; }
  function date(iso) { return new Date(iso + 'T12:00:00Z'); }
  function add(iso, n) { var d = date(iso); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); }
  function nice(iso, o) { return date(iso).toLocaleDateString('en-GB', Object.assign({ timeZone: 'UTC' }, o || { day: 'numeric', month: 'long' })); }
  function weekend(wk) { var s = add(wk, 1); return nice(wk, { day: 'numeric', month: wk.slice(5, 7) === s.slice(5, 7) ? undefined : 'short' }) + '–' + nice(s, { day: 'numeric', month: 'short' }); }
  function plural(n, w) { return n + ' ' + w + (n === 1 ? '' : 's'); }
  function hcp(n) { return n < 0 ? '+' + (-n) : String(n); }
  function toNext(t) { return t >= 40 ? '' : t >= 36 ? plural(40 - t, 'point') + ' from gold' : t >= 32 ? plural(36 - t, 'point') + ' from silver' : plural(32 - t, 'point') + ' from bronze'; }

  /* ------------------------------------------------------------ the medal itself, drawn */
  var COL = { gold: ['#fff1b8', '#e9b93a', '#8a5f0c'], silver: ['#ffffff', '#c3cbd1', '#66727b'], bronze: ['#ffd9b5', '#c97f45', '#6d3a14'], '': ['#eef2ec', '#c9d2c6', '#7b887c'] };
  function medal(m, top, size, small) {
    var c = COL[m || ''], id = 'g' + (m || 'n') + Math.random().toString(36).slice(2, 7), notch = '';
    for (var i = 0; i < 48; i++) { var a = i * Math.PI / 24; notch += '<line x1="' + (100 + 82 * Math.cos(a)).toFixed(1) + '" y1="' + (128 + 82 * Math.sin(a)).toFixed(1) + '" x2="' + (100 + 88 * Math.cos(a)).toFixed(1) + '" y2="' + (128 + 88 * Math.sin(a)).toFixed(1) + '"/>'; }
    return '<svg class="wm-medal" width="' + size + '" height="' + Math.round(size * 1.1) + '" viewBox="0 0 200 220" role="img" aria-label="' + (m ? NAMES[m] + ' medal, ' : 'Card in, ') + top + ' points">' +
      '<defs><radialGradient id="' + id + '" cx=".36" cy=".28" r=".85"><stop offset="0" stop-color="' + c[0] + '"/><stop offset=".55" stop-color="' + c[1] + '"/><stop offset="1" stop-color="' + c[2] + '"/></radialGradient></defs>' +
      '<path d="M62 0h34l14 52-30 14z" fill="#1f7a33"/><path d="M138 0h-34L90 52l30 14z" fill="#2f9a47"/><path d="M79 0h8l14 55-8 4z" fill="#fff" opacity=".85"/><path d="M121 0h-8L99 55l8 4z" fill="#fff" opacity=".85"/>' +
      '<circle cx="100" cy="128" r="90" fill="url(#' + id + ')"/><g stroke="' + c[2] + '" stroke-width="2" opacity=".55">' + notch + '</g><circle cx="100" cy="128" r="74" fill="none" stroke="' + c[2] + '" stroke-width="2.5" opacity=".6"/>' +
      '<text x="100" y="' + (small ? 150 : 143) + '" text-anchor="middle" font-family="Poppins,sans-serif" font-weight="800" font-size="' + (small ? 74 : 66) + '" fill="#1b2a20">' + top + '</text>' +
      (small ? '' : '<text x="100" y="172" text-anchor="middle" font-family="Poppins,sans-serif" font-weight="700" font-size="17" letter-spacing="2" fill="#1b2a20">POINTS</text>') + '</svg>';
  }

  /* ------------------------------------------------------------ state */
  var S = { now: null, cards: [], board: null }, form = null, COURSES = null;
  function courses() { return COURSES || (COURSES = fetch('/data/courses/uk.json').then(function (r) { return r.json(); }).then(function (d) { return d.courses || []; }).catch(function () { return []; })); }
  function mine() { return S.cards.filter(function (c) { return c.wk === S.now.wk; })[0]; }
  function load() {
    return Promise.all([api('/wm/my'), api('/wm/board')]).then(function (r) {
      if (!r[0].ok) throw new Error(r[0].error);
      S.now = r[0].now; S.cards = r[0].cards; S.board = r[1].ok ? r[1] : null;
    });
  }
  function closed() { // the worker hasn't been updated yet, or it's having a rest
    box.innerHTML = '<section class="soc-card wm-soon">' + medal('gold', 40, 120) + '<div><h2>The first Weekend Medal is on Saturday 6 February</h2>' +
      '<p class="soc-help">Play anywhere, any time that weekend. Until then, have a go at a pretend one: put a card in, get it signed and see the Sunday result.</p>' +
      '<a class="soc-btn" href="?demo=1">Try the pretend weekend</a></div></section>';
  }

  /* ------------------------------------------------------------ the page */
  function status() {
    var n = S.now, wk = weekend(n.wk), no = n.no ? 'Medal no. ' + n.no : 'Practice medal';
    if (n.phase === 'open') return { t: no + ' is open', s: 'Rounds played ' + wk + '. Cards in by 8.30pm on Sunday, result at 9pm.', live: 1 };
    if (n.phase === 'signing') return { t: 'Cards are in. Last signatures', s: 'Mates have until 9pm to sign. Then the result.', live: 1 };
    return { t: no + ': the result', s: 'The next one is ' + weekend(n.next) + '. Any course, any tee time.' };
  }
  function home() {
    var st = status(), c = mine(), h = '<div class="wm-status' + (st.live ? ' is-live' : '') + '"><b>' + st.t + '</b><span>' + st.s + '</span></div>';
    if (c) h += cardHtml(c);
    else if (S.now.phase === 'open') h += '<section class="soc-card wm-enter"><h2>Played this weekend?</h2><p class="soc-help">Any course in the UK. All you need is your stableford points. It takes about 30 seconds.</p>' +
      '<div id="wm-live"></div><button type="button" class="soc-btn wm-big" id="wm-go">Put my card in</button></section>';
    else h += '<section class="soc-card wm-enter"><h2>Playing at the weekend?</h2><p class="soc-help">Come back with your points on Saturday or Sunday. ' + (S.now.phase === 'signing' ? 'This weekend’s cards are all in.' : 'Cards open first thing on Saturday.') + '</p></section>';
    h += '<section class="soc-card"><h2>What you’re playing for</h2><div class="wm-std">' +
      [['gold', '40', 'Gold', '40 points or more'], ['silver', '36', 'Silver', '36 to 39: played to your handicap'], ['bronze', '32', 'Bronze', '32 to 35']].map(function (x) {
        return '<div>' + medal(x[0], x[1], 78, 1) + '<b>' + x[2] + '</b><span>' + x[3] + '</span></div>'; }).join('') +
      '</div><p class="soc-small">Everyone plays against their own handicap, so a 28-handicapper can beat a scratch golfer. Only got time for nine? They count too: we add 18 points for the holes you missed.</p></section>';
    h += boardHtml() + cabinet();
    box.innerHTML = h; wire(c);
  }
  function cardHtml(c) {
    var over = S.now.phase === 'result', need = c.need - c.signs, y = S.board && (S.board.rows.filter(function (r) { return r.mine; })[0] || S.board.you);
    var h = '<section class="soc-card wm-mine wm-' + (c.medal || 'none') + '"><div class="wm-mine-top">' + medal(c.signed ? c.medal : '', c.total, 132) +
      '<div><span class="soc-kick">' + (c.signed ? (c.medal ? NAMES[c.medal] + ' medal' : 'Card signed') : 'Waiting for a signature') + '</span><h2>' + esc(c.nick) + ', ' + plural(c.total, 'point') + '</h2>' +
      '<p class="soc-help">' + esc(c.cname) + ' · ' + nice(c.day, { weekday: 'long' }) + ' · off ' + hcp(c.hcp) + (c.holes === 9 ? ' · nine holes: ' + c.pts + ' plus 18' : '') + '</p>' +
      (c.signed ? '<p class="wm-line">' + line(c) + (toNext(c.total) ? ' <span>' + toNext(c.total).replace(/^./, function (x) { return x.toUpperCase(); }) + '.</span>' : '') + '</p>' : '') + '</div></div>';
    if (c.signed && c.nos >= c.signs) h += '<p class="wm-note">Someone you played with says this score isn’t right, so it’s off the table for now. Another mate’s signature puts it back.</p>';
    if (!c.signed) h += over ? '<p class="wm-note">Nobody signed this one in time, so it isn’t a medal round. Still counts towards your weekends.</p>'
      : '<div class="wm-sign"><b>' + (c.need > 1 && c.signs ? 'One more signature needed' : c.need > 1 ? 'A score that good needs two signatures' : 'Get a mate to sign it') + '</b><p class="soc-help">Send this to someone you played with. They tap once and it’s official. No sign-up for them either.</p>' +
        '<button type="button" class="soc-btn wm-big" id="wm-send">Send it to a mate</button></div>';
    else {
      if (y) h += '<p class="wm-pos">' + (S.board.done ? 'You finished ' : 'Right now you’re ') + '<b>' + ord(y.pos) + '</b> in the Weekend Medal</p>';
      h += '<div class="soc-btns"><button type="button" class="soc-btn" id="wm-pic">Share my medal card</button>' + (c.need <= c.signs && !over ? '<button type="button" class="soc-btn2" id="wm-send">Get another signature</button>' : '') + '</div>';
    }
    if (S.now.phase === 'open') h += '<p class="soc-small"><button type="button" class="wm-lnk" id="wm-edit">Change it</button> <button type="button" class="wm-lnk" id="wm-del">Take it out</button>' + (c.signed ? ' A new score has to be signed again.' : '') + '</p>';
    return h + '<p class="soc-msg" id="wm-msg" role="status"></p></section>';
  }
  function ord(n) { var s = ['th', 'st', 'nd', 'rd'], v = n % 100; return n + (s[(v - 20) % 10] || s[v] || s[0]); }
  function boardHtml() {
    var b = S.board; if (!b) return '';
    var h = '<section class="soc-card"><h2>' + (b.done ? 'The result, ' + weekend(b.wk) : 'The leaderboard so far') + '</h2>';
    if (!b.open) return h + '<p class="soc-help">' + (b.done ? 'Not enough signed cards for a national table this time. The medals still count.' : 'The table opens when enough cards are signed. Your medal doesn’t depend on it: you’re playing against your own handicap.') + '</p></section>';
    var row = function (r) { return '<li class="' + (r.mine ? 'is-me ' : '') + 'wm-r-' + (r.medal || 'n') + '"><span class="wm-p">' + r.pos + '</span><span class="wm-n"><b>' + esc(r.nick) + '</b><small>' + esc(r.cname) + ' · off ' + hcp(r.hcp) + (r.holes === 9 ? ' · nine holes' : '') + '</small></span><span class="wm-t">' + r.total + '</span></li>'; };
    var top = b.rows.slice(0, S.all ? 50 : 10);
    return h + '<ol class="wm-table">' + top.map(row).join('') + (b.you ? row(b.you) : !S.all && b.rows.slice(10).some(function (r) { return r.mine; }) ? row(b.rows.filter(function (r) { return r.mine; })[0]) : '') + '</ol>' +
      (b.rows.length > 10 && !S.all ? '<button type="button" class="soc-btn2" id="wm-all">Show the top 50</button>' : '') + '<p class="soc-small">Signed cards only. Level on points: the better back nine, then the lower handicap.</p></section>';
  }
  function cabinet() {
    var done = S.cards.filter(function (c) { return c.signed; }); if (!S.cards.length || (S.cards.length === 1 && mine() && !done.length)) return '';
    var n = { gold: 0, silver: 0, bronze: 0 }; done.forEach(function (c) { if (c.medal) n[c.medal]++; });
    var best = done.slice().sort(function (a, b) { return b.total - a.total; })[0], where = new Set(S.cards.map(function (c) { return c.course || c.cname; })).size;
    var last = done.slice(0, 5), avg = last.length > 1 ? Math.round(last.reduce(function (a, c) { return a + c.total; }, 0) / last.length * 10) / 10 : null;
    var marks = [1, 5, 10, 25, 50, 100], next = marks.filter(function (m) { return m > S.cards.length; })[0];
    return '<section class="soc-card"><h2>Your cabinet</h2><div class="wm-tot">' + ['gold', 'silver', 'bronze'].map(function (m) { return '<span>' + medal(m, n[m], 56, 1) + NAMES[m] + '</span>'; }).join('') + '</div>' +
      '<div class="wm-facts"><span><b>' + S.cards.length + '</b>weekends played</span><span><b>' + (best ? best.total : '–') + '</b>best score</span><span><b>' + (avg == null ? '–' : avg) + '</b>average, last ' + Math.min(5, done.length) + '</span><span><b>' + where + '</b>different courses</span></div>' +
      '<p class="soc-help">' + (next ? plural(next - S.cards.length, 'more weekend') + ' to your ' + next + '-weekend tag. No rush, and missing one costs you nothing.' : 'A hundred weekends. Get yourself a sandwich.') + '</p>' + trend() + '</section>';
  }
  function trend() { // the last dozen weekends against the 36 line
    var l = S.cards.slice(0, 12).reverse(); if (l.length < 3) return '';
    var w = 320, hh = 110, y = function (t) { return hh - 14 - (Math.max(16, Math.min(46, t)) - 16) / 30 * (hh - 26); }, bw = w / l.length;
    return '<svg class="wm-trend" viewBox="0 0 ' + w + ' ' + hh + '" role="img" aria-label="Your last ' + l.length + ' weekends: ' + l.map(function (c) { return c.total; }).join(', ') + ' points">' +
      l.map(function (c, i) { return '<rect x="' + (i * bw + 4) + '" y="' + y(c.total) + '" width="' + (bw - 8) + '" height="' + (hh - 14 - y(c.total)) + '" rx="4" fill="' + COL[c.signed ? c.medal : ''][1] + '"/><text x="' + (i * bw + bw / 2) + '" y="' + (y(c.total) - 4) + '" text-anchor="middle" font-size="11" font-weight="700" fill="#16241c">' + c.total + '</text>'; }).join('') +
      '<line x1="0" x2="' + w + '" y1="' + y(36) + '" y2="' + y(36) + '" stroke="#2f8a1f" stroke-dasharray="4 4"/><text x="2" y="' + (hh - 2) + '" font-size="10" fill="#4a554e">The green line is 36: your handicap</text></svg>';
  }

  function wire(c) {
    if ($('wm-go')) { $('wm-go').onclick = function () { start(); }; offerLive(); }
    if ($('wm-send')) $('wm-send').onclick = function () { send(c); };
    if ($('wm-pic')) $('wm-pic').onclick = function () { picture(c); };
    if ($('wm-all')) $('wm-all').onclick = function () { S.all = 1; home(); };
    if ($('wm-edit')) $('wm-edit').onclick = function () { start(c); };
    if ($('wm-del')) $('wm-del').onclick = function () {
      if (this.dataset.sure) return void api('/wm/withdraw', { id: c.id }).then(refresh);
      this.dataset.sure = 1; this.textContent = 'Tap again to take it out';
    };
  }
  function refresh() { return load().then(home); }
  function say(t) { var m = $('wm-msg'); if (m) m.textContent = t; }

  /* A round scored on our live scorecard this weekend needs no typing and no signature. */
  function offerLive() {
    if (DEMO) return;
    api('/lv/mine').then(function (r) {
      var l = (r.rounds || []).filter(function (x) { return x.e && Object.keys(x.h || {}).length === 18 && (x.day === S.now.wk || x.day === add(S.now.wk, 1)); });
      if (!l.length || !$('wm-live')) return;
      $('wm-live').innerHTML = l.slice(0, 2).map(function (x, i) { return '<button type="button" class="wm-livebtn" data-i="' + i + '"><b>Use your live scorecard</b><span>' + esc(x.cname || x.title) + ', ' + nice(x.day, { weekday: 'long' }) + '. Already scored with your group, so it’s already signed.</span></button>'; }).join('');
      $('wm-live').querySelectorAll('button').forEach(function (b) { b.onclick = function () { var x = l[+b.dataset.i]; b.disabled = true;
        api('/wm/card', { live: { e: x.e, m: x.m } }).then(function (r2) { if (!r2.ok) { b.querySelector('span').textContent = r2.error; b.disabled = false; return; } track('weekend_medal_card', { from: 'live' }); refresh(); }); }; });
    }).catch(function () { /* the form is always there */ });
  }

  /* ------------------------------------------------------------ putting a card in */
  function start(c) {
    var me = get('gpMedal', {}), sun = S.now.today === add(S.now.wk, 1);
    form = c ? { nick: c.nick, course: c.course, cname: c.cname, day: c.day, holes: c.holes, hcp: c.hcp, pts: c.pts } : { nick: me.nick || get('gpNick', '') || '', course: '', cname: '', day: sun ? add(S.now.wk, 1) : S.now.wk, holes: 18, hcp: me.hcp == null ? '' : me.hcp, pts: 32, last: me.course ? me : null };
    var sat = S.now.wk, can = sun || S.now.today > sat;
    box.innerHTML = '<section class="soc-card wm-form"><button type="button" class="wm-lnk" id="wm-back">‹ Back</button><h2>' + (c ? 'Change your card' : 'Your card') + '</h2>' +
      '<label>Where did you play?<input id="wm-course" autocomplete="off" maxlength="60" placeholder="Start typing the course" value="' + esc(form.cname) + '"></label><div id="wm-sug" class="wm-sug"></div>' +
      (form.last ? '<button type="button" class="wm-chip" id="wm-last">' + esc(form.last.cname) + ' again</button>' : '') +
      '<div class="wm-two"><div><span class="wm-lab">Which day?</span><div class="wm-seg" id="wm-day"><button type="button" data-v="' + sat + '">Saturday</button><button type="button" data-v="' + add(sat, 1) + '"' + (can ? '' : ' disabled') + '>Sunday</button></div></div>' +
      '<div><span class="wm-lab">How many holes?</span><div class="wm-seg" id="wm-holes"><button type="button" data-v="18">18</button><button type="button" data-v="9">9</button></div></div></div>' +
      '<div class="wm-two"><label>Handicap you played off<input id="wm-hcp" inputmode="numeric" placeholder="e.g. 18, or +2" maxlength="3" value="' + (form.hcp === '' ? '' : hcp(form.hcp)) + '"></label><label>Nickname<input id="wm-nick" maxlength="14" autocomplete="nickname" placeholder="Big Dave" value="' + esc(form.nick) + '"></label></div>' +
      '<span class="wm-lab" id="wm-ptl">Your stableford points</span><div class="wm-pts"><button type="button" aria-label="One fewer" id="wm-less">−</button><div id="wm-show" aria-live="polite"></div><button type="button" aria-label="One more" id="wm-more">+</button></div>' +
      '<input type="range" id="wm-range" aria-labelledby="wm-ptl" min="0" max="50">' +
      '<details class="wm-help"><summary>Don’t know your points?</summary><p>On each hole: 2 points for a net par, 3 for a net birdie, 1 for a net bogey, none for worse. Next time, <a href="/play/scorecard/">our free scorecard</a> works them out as you go round.</p></details>' +
      '<button type="button" class="soc-btn wm-big" id="wm-save">Put it in</button><p class="soc-msg" id="wm-msg" role="status"></p></section>';
    $('wm-back').onclick = home;
    var paint = function () {
      var t = form.pts + (form.holes === 9 ? 18 : 0), m = t >= 40 ? 'gold' : t >= 36 ? 'silver' : t >= 32 ? 'bronze' : '';
      $('wm-show').innerHTML = medal(m, form.pts, 120) + '<span>' + (m ? NAMES[m] : toNext(t).replace(/^./, function (x) { return x.toUpperCase(); })) + (form.holes === 9 ? ' · counts as ' + t : '') + '</span>';
      $('wm-range').max = form.holes === 9 ? 27 : 50; $('wm-range').value = form.pts;
      [['wm-day', form.day], ['wm-holes', String(form.holes)]].forEach(function (x) { $(x[0]).querySelectorAll('button').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.v === x[1]); }); });
    };
    var step = function (n) { form.pts = Math.max(0, Math.min(form.holes === 9 ? 30 : 60, form.pts + n)); paint(); };
    $('wm-less').onclick = function () { step(-1); }; $('wm-more').onclick = function () { step(1); };
    $('wm-range').oninput = function () { form.pts = +this.value; paint(); };
    $('wm-day').onclick = function (e) { if (e.target.dataset.v) { form.day = e.target.dataset.v; paint(); } };
    $('wm-holes').onclick = function (e) { if (e.target.dataset.v) { var h = +e.target.dataset.v; if (h !== form.holes) { form.holes = h; form.pts = h === 9 ? Math.round(form.pts / 2) : Math.min(60, form.pts * 2); } paint(); } };
    if ($('wm-last')) $('wm-last').onclick = function () { form.course = form.last.course; form.cname = form.last.cname; $('wm-course').value = form.cname; this.remove(); $('wm-sug').innerHTML = ''; };
    $('wm-course').oninput = function () {
      var v = this.value, w = v.toLowerCase().split(/[^a-z0-9]+/).filter(Boolean); form.course = ''; form.cname = v;
      if (v.trim().length < 3) { $('wm-sug').innerHTML = ''; return; }
      courses().then(function (l) {
        if ($('wm-course').value !== v) return;
        var hit = l.filter(function (c2) { var t = (c2.n + ' ' + (c2.t || '')).toLowerCase(); return w.every(function (x) { return t.indexOf(x) >= 0; }); }).slice(0, 5);
        $('wm-sug').innerHTML = hit.map(function (c2) { return '<button type="button" data-id="' + esc(c2.id) + '" data-n="' + esc(c2.n) + '"><b>' + esc(c2.n) + '</b> ' + esc(c2.t || '') + '</button>'; }).join('');
        $('wm-sug').querySelectorAll('button').forEach(function (b) { b.onclick = function () { form.course = b.dataset.id; form.cname = b.dataset.n; $('wm-course').value = form.cname; $('wm-sug').innerHTML = ''; }; });
      });
    };
    $('wm-save').onclick = function () {
      var raw = $('wm-hcp').value.trim().replace(/\s/g, ''), h = /^\+\d{1,2}$/.test(raw) ? -Number(raw.slice(1)) : /^\d{1,2}$/.test(raw) ? Number(raw) : null;
      form.nick = $('wm-nick').value.trim();
      if (!form.cname.trim()) return say('Which course did you play?');
      if (h === null) return say('What handicap did you play off? A whole number, like 18. Plus golfers: +2.');
      if (!form.nick) return say('Pop in a nickname for the leaderboard.');
      form.hcp = h; var btn = this; btn.disabled = true; say('Putting it in…');
      api('/wm/card', { nick: form.nick, course: form.course, cname: form.cname, day: form.day, holes: form.holes, hcp: h, pts: form.pts }).then(function (r) {
        if (!r.ok) { btn.disabled = false; return say(r.error); }
        if (!DEMO) { put('gpMedal', { nick: form.nick, hcp: h, course: form.course, cname: form.cname }); if (!get('gpNick', '')) put('gpNick', form.nick); }
        track('weekend_medal_card', { from: 'points', holes: form.holes }); return refresh().then(top);
      }).catch(function () { btn.disabled = false; say('We couldn’t reach the clubhouse. Your card is still here: please try again.'); });
    };
    paint(); top();
  }
  function top() { box.scrollIntoView({ block: 'start' }); }

  /* ------------------------------------------------------------ signing */
  function send(c) {
    var url = PAGE + '?c=' + c.id, text = c.nick + ' has put ' + c.pts + ' points in the Weekend Medal (' + c.cname + ', ' + nice(c.day, { weekday: 'long' }) + (c.holes === 9 ? ', nine holes' : '') + '). Were you there? Sign the card: ' + url;
    track('weekend_medal_send');
    if (DEMO) { say('In a real weekend this opens WhatsApp. In here, Kev signs it for you…'); return void setTimeout(function () { demo('/wm/sign', { id: c.id, nick: 'Kev', ok: true }); refresh(); }, 1200); }
    if (navigator.share) return void navigator.share({ text: text }).catch(function () {});
    window.open('https://wa.me/?text=' + encodeURIComponent(text), '_blank', 'noopener');
  }
  function signing(id) {
    api('/wm/c?id=' + encodeURIComponent(id)).then(function (r) {
      if (!r.ok) { box.innerHTML = '<section class="soc-card"><h2>That card isn’t there any more</h2><p class="soc-help">It may have been taken out. Ask your mate to send it again.</p><a class="soc-btn" href="/play/weekend-medal/">See the Weekend Medal</a></section>'; return; }
      var c = r.card; S.now = r.now;
      if (c.mine) { history.replaceState(null, '', '/play/weekend-medal/'); return refresh(); }
      if (r.did || c.wk !== r.now.wk || r.now.phase === 'result') return thanks(c, r.did);
      box.innerHTML = '<section class="soc-card wm-ask">' + medal('', c.pts, 132) + '<h2>Were you there?</h2><p class="wm-claim"><b>' + esc(c.nick) + '</b> says they had <b>' + plural(c.pts, 'point') + '</b> off ' + hcp(c.hcp) + (c.holes === 9 ? ' over nine holes' : '') + ' at <b>' + esc(c.cname) + '</b> on ' + nice(c.day, { weekday: 'long' }) + '.</p>' +
        '<label>Your nickname<input id="wm-nick" maxlength="14" autocomplete="nickname" value="' + esc(get('gpMedal', {}).nick || get('gpNick', '') || '') + '"></label>' +
        '<button type="button" class="soc-btn wm-big" id="wm-yes">Yes, I was there. Sign it</button><button type="button" class="soc-btn2" id="wm-no">That’s not right</button>' +
        '<p class="soc-msg" id="wm-msg" role="status"></p><p class="soc-small">No sign-up. ' + (c.need > 1 ? 'Big scores need two signatures. ' : '') + 'They’ll see your nickname on the card.</p></section>';
      var go = function (ok) { $('wm-yes').disabled = $('wm-no').disabled = true; api('/wm/sign', { id: c.id, nick: $('wm-nick').value.trim(), ok: ok }).then(function (x) {
        if (!x.ok) { $('wm-yes').disabled = $('wm-no').disabled = false; return say(x.error); }
        if (ok && !get('gpNick', '')) put('gpNick', $('wm-nick').value.trim());
        track('weekend_medal_sign', { ok: ok ? 1 : 0 }); thanks(x.card, true, !ok); }).catch(function () { $('wm-yes').disabled = $('wm-no').disabled = false; say('We couldn’t reach the clubhouse. Please try again.'); }); };
      $('wm-yes').onclick = function () { go(true); }; $('wm-no').onclick = function () { go(false); };
    }).catch(closed);
  }
  function thanks(c, did, no) {
    var open = S.now.phase === 'open' && c.wk === S.now.wk;
    box.innerHTML = '<section class="soc-card wm-ask">' + medal(c.signed ? c.medal : '', c.total, 132) + '<h2>' + (no ? 'Thanks. We’ve taken note' : did ? 'Signed. Thank you' : 'This one’s finished') + '</h2><p class="wm-claim">' +
      (no ? 'The card stays off the table unless someone else signs for it.' : esc(c.nick) + (c.signed && c.medal ? ' has a ' + NAMES[c.medal].toLowerCase() + ' medal.' : c.signed ? '’s card is official.' : ' needs one more signature.')) + '</p>' +
      (open ? '<div class="wm-sign"><b>And what did you have?</b><p class="soc-help">You were there too. Put your own card in and ' + esc(c.nick) + ' can sign it.</p><button type="button" class="soc-btn wm-big" id="wm-own">Put my card in</button></div>' : '<a class="soc-btn" href="/play/weekend-medal/">See the Weekend Medal</a>') + '</section>';
    if ($('wm-own')) $('wm-own').onclick = function () { history.replaceState(null, '', '/play/weekend-medal/'); load().then(function () { if (mine()) home(); else { start(); if (!form.cname) { form.course = c.course; form.cname = c.cname; form.day = c.day; $('wm-course').value = c.cname; $('wm-day').querySelectorAll('button').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.v === c.day); }); } } }); };
  }

  /* ------------------------------------------------------------ the medal card, as a picture */
  function picture(c) {
    var W = 1080, H = 1350, cv = document.createElement('canvas'); cv.width = W; cv.height = H; var x = cv.getContext('2d');
    say('Making your card…');
    var svg = new Blob([medal(c.medal, c.total, 600).replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" ')], { type: 'image/svg+xml' }), url = URL.createObjectURL(svg), im = new Image();
    var y = S.board && (S.board.rows.filter(function (r) { return r.mine; })[0] || S.board.you);
    im.onload = function () {
      x.fillStyle = '#12261a'; x.fillRect(0, 0, W, H);
      for (var i = 0; i < 9; i++) { x.fillStyle = i % 2 ? '#14301f' : '#12261a'; x.beginPath(); x.moveTo(i * 135 - 60, 0); x.lineTo(i * 135 + 75, 0); x.lineTo(i * 135 + 195, H); x.lineTo(i * 135 + 60, H); x.fill(); }
      x.strokeStyle = '#d9b45a'; x.lineWidth = 6; x.strokeRect(36, 36, W - 72, H - 72);
      var t = function (s, yy, f, col) { x.font = f; x.fillStyle = col; x.textAlign = 'center'; var z = parseInt(/(\d+)px/.exec(f)[1], 10); while (x.measureText(s).width > W - 160 && z > 20) { z -= 2; x.font = f.replace(/\d+px/, z + 'px'); } x.fillText(s, W / 2, yy); };
      t('THE WEEKEND MEDAL', 130, '800 58px Poppins, sans-serif', '#fff'); t((S.now.no ? 'No. ' + S.now.no + ' · ' : 'Practice · ') + weekend(c.wk), 184, '600 32px Inter, sans-serif', '#d9b45a');
      x.drawImage(im, W / 2 - 280, 216, 560, 616);
      t(c.nick, 930, '800 92px Poppins, sans-serif', '#fff'); t(c.medal ? NAMES[c.medal].toUpperCase() + ' MEDAL' : 'CARD SIGNED', 992, '800 44px Poppins, sans-serif', COL[c.medal || ''][1]);
      t(c.cname, 1066, '600 40px Inter, sans-serif', '#e4ede6'); t('Off ' + hcp(c.hcp) + (c.holes === 9 ? ' · nine holes' : '') + (y && S.board.done ? ' · ' + ord(y.pos) + ' overall' : ''), 1120, '500 34px Inter, sans-serif', '#b9c7bd');
      t('What did you have?', 1212, '800 46px Poppins, sans-serif', '#8fd97c'); t('golfpriceai.com/play/weekend-medal', 1268, '600 32px Inter, sans-serif', '#fff');
      URL.revokeObjectURL(url);
      cv.toBlob(function (b) {
        var f = new File([b], 'weekend-medal.png', { type: 'image/png' }); track('weekend_medal_share', { medal: c.medal || 'none' }); say('');
        if (navigator.canShare && navigator.canShare({ files: [f] })) return void navigator.share({ files: [f], text: plural(c.total, 'point') + ' in the Weekend Medal. What did you have? ' + PAGE }).catch(function () {});
        var a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = 'weekend-medal.png'; a.click(); say('Saved to your downloads.');
      }, 'image/png');
    };
    im.onerror = function () { say('We couldn’t make the picture on this phone. A screenshot works too.'); };
    im.src = url;
  }

  /* ------------------------------------------------------------ the pretend weekend: nothing leaves this tab */
  var D = null;
  function demo(path, body) {
    var sat = '2027-06-05', md = function (t) { return t >= 40 ? 'gold' : t >= 36 ? 'silver' : t >= 32 ? 'bronze' : ''; };
    if (!D) {
      var who = [['Birdie Num Nums', 'St Enodoc Golf Club', 11, 43], ['Steady Steve', 'Hallowes Golf Club', 16, 41], ['Lofty', 'Royal Dornoch Golf Club', 4, 40], ['Gaz', 'Hickleton Golf Club', 21, 39], ['Moira', 'Southerness Golf Club', 28, 38], ['Phil', 'Lindrick Golf Club', 9, 37], ['The Vicar', 'Church Stretton Golf Club', 18, 37], ['Bunker Mentality', 'Royal Porthcawl', 13, 36], ['Kev', 'Hickleton Golf Club', 19, 35], ['Three Putt Pete', 'Brancaster', 7, 34], ['Aileen', 'Machrihanish Golf Club', 24, 33], ['Big Dave', 'Hickleton Golf Club', 24, 31], ['Shanksy', 'Minchinhampton', 22, 24]];
      D = { phase: 'open', field: who.map(function (w) { return { nick: w[0], cname: w[1], hcp: w[2], total: w[3], pts: w[3], holes: 18, medal: md(w[3]) }; }),
        mine: [[34, 'Hickleton Golf Club'], [29, 'Hallowes Golf Club'], [37, 'Hickleton Golf Club'], [31, 'Lindrick Golf Club'], [35, 'Hickleton Golf Club']].map(function (m, i) { return { id: 'old' + i, wk: add(sat, -7 * (i + 1)), nick: 'You', course: '', cname: m[1], day: add(sat, -7 * (i + 1)), holes: 18, hcp: 18, pts: m[0], total: m[0], need: 1, signs: 1, nos: 0, signed: true, medal: md(m[0]), mine: true }; }) };
    }
    var now = { wk: sat, today: add(sat, 1), phase: D.phase, no: 18, next: add(sat, 7) }, me = D.mine.filter(function (c) { return c.wk === sat; })[0];
    if (path === '/wm/my') return { ok: true, now: now, cards: D.mine.map(function (c) { return Object.assign({}, c); }) };
    if (path === '/wm/card') {
      var t = body.pts + (body.holes === 9 ? 18 : 0); D.mine = D.mine.filter(function (c) { return c.wk !== sat; });
      D.mine.unshift(Object.assign({ id: 'demo', wk: sat, total: t, need: t >= 45 ? 2 : 1, signs: 0, nos: 0, signed: false, medal: md(t), mine: true }, body)); return { ok: true, card: D.mine[0] };
    }
    if (path === '/wm/sign') { me.signs++; me.signed = me.signs >= me.need; return { ok: true, card: me }; }
    if (path === '/wm/withdraw') { D.mine = D.mine.filter(function (c) { return c.wk !== sat; }); return { ok: true }; }
    if (path === '/wm/board') {
      var l = D.field.concat(me && me.signed ? [me] : []).sort(function (a, b) { return b.total - a.total || a.hcp - b.hcp; }).map(function (r, i) { return Object.assign({}, r, { pos: i + 1, mine: r === me }); });
      return { ok: true, wk: sat, done: D.phase === 'result', open: true, rows: l, you: null };
    }
    return { ok: false, error: 'Not in the pretend weekend.' };
  }
  function demoBar() {
    var b = document.createElement('div'); b.className = 'wm-demo'; b.innerHTML = '<span><b>Pretend weekend.</b> Made-up golfers, nothing saved.</span><button type="button">Skip to Sunday 9pm</button>'; box.parentNode.insertBefore(b, box);
    b.querySelector('button').onclick = function () { D.phase = D.phase === 'open' ? 'result' : 'open'; this.textContent = D.phase === 'open' ? 'Skip to Sunday 9pm' : 'Back to Sunday lunchtime'; refresh(); };
  }

  var id = Q.get('c');
  if (id && !DEMO) signing(id); else load().then(function () { if (DEMO) demoBar(); home(); }).catch(closed);
})();
