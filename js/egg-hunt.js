/* The GolfPrice AI Easter egg hunt: ten golden eggs on ten real pages, Monday 22 to Monday 29 March 2027.
   js/site.js loads this file only while the hunt is on (or for ?eggs=demo), so it costs nothing the rest of the year.
   Finds live in this browser (gpEggs). No sign-up, no countdown, nothing to pay.
   All ten turn into the golden egg ball in Wild Nine's Pro Shop (play/wild-nine/index.html reads gpEggs).
   Each egg gets its own thin strip of grass between two sections, below the first screen, so it never covers anything. */
(function () {
  'use strict';
  if (window.gpEggHunt) return;
  var OPEN = '2027-03-22', CLOSE = '2027-03-29';
  // path, the section it sits above (or below, with a last 1), how far across (%), its clue. A clue names the kind of page, not the page.
  var EGGS = [
    ['/', '.hm-wrap > section:nth-of-type(2)', 78, 'Start where everyone starts. Then scroll past the first tee.'],
    ['/price-check.html', '#genuine-deal', 82, 'Someone’s quoted you a price. Where would you go to see if it’s any good?'],
    ['/prices/', '.pp-wrap > section:nth-of-type(3)', 80, 'Every price guide we have lives under one roof.'],
    ['/build-your-bag.html', '.club-picker-section', 76, 'Fourteen clubs, one bag, one total. This one’s hiding where you pick the clubs.'],
    ['/best-time-to-buy.html', '.timing-section:nth-of-type(2)', 84, 'Timing is everything in the downswing. And at the checkout.'],
    ['/journal/', '.jr .cards', 72, 'Put your feet up in the clubhouse and have a read.', 1],
    ['/courses/last-tee-time/', '#club', 80, 'Which page knows exactly when it’ll be too dark to find your ball?'],
    ['/play/par-price/', '.pr-how', 82, 'A price game with a par. There’s an egg just off the back of the green.', 1],
    ['/play/higher-or-lower/', '.hl-how', 78, 'Is it more? Is it less? It’s an egg.', 1],
    ['/societies/', '.sh-feat', 80, 'Last one. Twelve of you, three buggies and somebody has to do the spreadsheet.']
  ];
  var DEMO = /[?&]eggs=demo/.test(location.search);
  try { if (DEMO) sessionStorage.setItem('gpEggsDemo', '1'); else DEMO = sessionStorage.getItem('gpEggsDemo') === '1'; } catch (e) { /* fine */ }
  var KEY = DEMO ? 'gpEggsTry' : 'gpEggs', L = document.createElement('link');
  function today() { try { return new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/London' }).format(new Date()); } catch (e) { return new Date().toISOString().slice(0, 10); } }
  var now = today(), ON = DEMO || (now >= OPEN && now <= CLOSE);
  function got() {
    var g; try { g = JSON.parse(localStorage.getItem(KEY)); } catch (e) { g = null; }
    return (g && Array.isArray(g.f) ? g.f : []).filter(function (n, i, a) { return n >= 0 && n < EGGS.length && a.indexOf(n) === i; });
  }
  function save(f) { try { localStorage.setItem(KEY, JSON.stringify({ f: f, y: 2027 })); return true; } catch (e) { return false; } }
  function use(k) { if (!DEMO) try { navigator.sendBeacon('https://golfpriceai-alerts.golfpriceai.workers.dev/use', JSON.stringify({ k: k })); } catch (e) { /* counts are a nice-to-have */ } }
  function el(tag, cls, html) { var e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; }
  function next(f) { for (var i = 0; i < EGGS.length; i++) if (f.indexOf(i) < 0) return i; return -1; }

  function egg(id, plain) {
    var dots = '';
    [[24, 20], [36, 20], [18, 31], [30, 31], [42, 31], [14, 43], [25, 43], [36, 43], [46, 43], [20, 55], [31, 55], [42, 55], [27, 66], [37, 66]].forEach(function (d) { dots += '<circle cx="' + d[0] + '" cy="' + d[1] + '" r="2.6"/>'; });
    return '<svg viewBox="0 0 60 78" aria-hidden="true"><defs><radialGradient id="' + id + '" cx=".36" cy=".28" r=".85"><stop offset="0" stop-color="#fff3bf"/><stop offset=".4" stop-color="#f2c94c"/><stop offset="1" stop-color="#b57d12"/></radialGradient></defs>' +
      '<path d="M30 2C17 2 4 24 4 45c0 18 11 30 26 30s26-12 26-30C56 24 43 2 30 2z" fill="' + (plain ? '#e6ebe7' : 'url(#' + id + ')') + '" stroke="' + (plain ? '#a9b5ad' : '#8f6209') + '" stroke-width="2"' + (plain ? ' stroke-dasharray="5 5"' : '') + '/>' + (plain ? '' : '<g fill="#a87411" opacity=".45">' + dots + '</g><path d="M18 14c-5 6-8 15-8 22" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" opacity=".7"/>') + '</svg>';
  }

  /* ---------------------------------------------------------------- the egg on this page */
  function here() {
    var p = location.pathname.replace(/index\.html$/, '');
    for (var i = 0; i < EGGS.length; i++) if (EGGS[i][0] === p) return i;
    return -1;
  }
  function hide(i) {
    var on = document.querySelector(EGGS[i][1]); if (!on) return;
    var row = el('div', 'eg-spot', '<i class="eg-grass"></i>'), b = el('button', 'eg-egg', egg('egg-a')); b.type = 'button'; b.setAttribute('aria-label', 'A golden egg. Collect it');
    row.style.paddingLeft = EGGS[i][2] + '%'; row.insertBefore(b, row.firstChild);
    on.insertAdjacentElement(EGGS[i][4] ? 'afterend' : 'beforebegin', row);
    b.onclick = function () {
      var f = got(); if (f.indexOf(i) < 0) f.push(i);
      var kept = save(f); if (f.length === 1) use('egg_first'); if (f.length === EGGS.length) use('egg_all');
      b.classList.add('got'); b.disabled = true; setTimeout(function () { b.style.visibility = 'hidden'; }, 500);
      card(i, f, kept); bar();
    };
  }
  function card(i, f, kept) {
    var all = f.length === EGGS.length, n = next(f), d = el('dialog', 'eg-card');
    d.setAttribute('aria-labelledby', 'eg-t');
    d.innerHTML = '<div class="eg-big">' + egg('egg-b') + '</div><h2 id="eg-t">' + (all ? 'That’s all ten!' : 'Egg ' + f.length + ' of ' + EGGS.length + ' found') + '</h2>' +
      (all ? '<p>You’ve earned the golden egg ball. It’s waiting in Wild Nine’s Pro Shop, and it’s yours for good.</p>' : '<p class="eg-l">Next clue</p><p>' + EGGS[n][3] + '</p>') +
      (kept ? '' : '<p class="eg-w">Your browser is blocking saved progress, so this one won’t be remembered.</p>') +
      '<div class="eg-row">' + (all ? '<a class="eg-btn" href="/play/wild-nine/">Play with it</a><a class="eg-btn alt" href="/easter/">Get my card</a>' : '<button type="button" class="eg-btn">Carry on</button><a class="eg-btn alt" href="/easter/">All the clues</a>') + '</div>';
    document.body.appendChild(d);
    d.addEventListener('close', function () { d.remove(); });
    d.addEventListener('click', function (e) { if (e.target === d || e.target.closest('button')) d.close(); });
    if (d.showModal) d.showModal(); else d.setAttribute('open', '');
  }

  /* ---------------------------------------------------------------- the tracker: only once you've joined in */
  var B;
  function bar() {
    var f = got(), off; try { off = sessionStorage.getItem('gpEggsHide'); } catch (e) { /* fine */ }
    if (B) { B.remove(); B = null; }
    if (!f.length || off || document.getElementById('eg-page')) return;
    var n = next(f), dots = EGGS.map(function (_, i) { return '<i class="' + (f.indexOf(i) < 0 ? '' : 'on') + '"></i>'; }).join('');
    B = el('aside', 'eg-bar', '<a href="/easter/"><b>' + f.length + ' of ' + EGGS.length + ' found</b><span>' + (n < 0 ? 'The golden ball is yours.' : EGGS[n][3]) + '</span><em aria-hidden="true">' + dots + '</em></a><button type="button" aria-label="Hide the egg tracker">×</button>');
    B.setAttribute('aria-label', 'Easter egg hunt');
    B.querySelector('button').onclick = function () { try { sessionStorage.setItem('gpEggsHide', '1'); } catch (e) { /* fine */ } B.remove(); B = null; };
    document.body.appendChild(B);
    document.body.classList.add('eg-pad');
  }

  /* ---------------------------------------------------------------- the page: /easter/ */
  function page(box) {
    var f = got(), all = f.length === EGGS.length, n = next(f);
    if (DEMO) box.classList.add('demo');
    var state = !ON && now < OPEN ? '<h2>The hunt opens on Monday 22 March</h2><p>It runs to the end of Easter Monday, 29 March. Nothing to sign up for. Just turn up and start looking.</p>'
      : !ON && !all ? '<h2>The hunt has finished</h2><p>Thanks for looking. ' + (f.length ? 'You found ' + f.length + ' of ' + EGGS.length + '.' : 'There’ll be another one.') + '</p>'
      : all ? '<h2>You found all ten</h2><p>Your golden egg ball is in Wild Nine’s Pro Shop. It’s yours for good.</p><div class="eg-row"><a class="eg-btn" href="/play/wild-nine/">Play with it</a><button type="button" class="eg-btn alt" id="eg-share">Save my card</button></div><canvas id="eg-cv" width="1080" height="1350" role="img" aria-label="Your card: all ten golden eggs found"></canvas>'
      : '<h2>' + (f.length ? f.length + ' of ' + EGGS.length + ' found' : 'Your first clue') + '</h2><p class="eg-clue">' + EGGS[n][3] + '</p>' + (f.length ? '<p>Stuck? Skip it and try any other clue below. They can be found in any order.</p>' : '<p>Find that page, scroll until you spot the egg, and tap it.</p><div class="eg-row"><a class="eg-btn" href="/">Start looking</a></div>');
    var list = ON || all ? '<ol class="eg-list">' + EGGS.map(function (e, i) { var g = f.indexOf(i) >= 0; return '<li class="' + (g ? 'on' : '') + '">' + egg('egg-l' + i, !g) + '<span>' + (g ? '<b>Found</b> ' : '') + e[3] + '</span></li>'; }).join('') + '</ol>' : '';
    box.innerHTML = (DEMO ? '<p class="eg-demo">Demo: finds here don’t count. <button type="button" id="eg-again">Start again</button></p>' : '') + '<div class="eg-now">' + state + '</div>' + list;
    var a = document.getElementById('eg-again'); if (a) a.onclick = function () { save([]); page(box); };
    if (all) draw();
  }
  function draw() {
    var c = document.getElementById('eg-cv'), x = c.getContext('2d'), F = 'Poppins, Inter, sans-serif', im = new Image();
    var g = x.createLinearGradient(0, 0, 0, 1350); g.addColorStop(0, '#fff6cf'); g.addColorStop(.62, '#ffe48a'); g.addColorStop(.621, '#3fae29'); g.addColorStop(1, '#1f6a3a');
    x.fillStyle = g; x.fillRect(0, 0, 1080, 1350);
    x.fillStyle = '#16241c'; x.textAlign = 'center'; x.font = '800 104px ' + F; x.fillText('All ten found', 540, 170); x.font = '600 40px ' + F; x.fillText('The GolfPrice AI Easter egg hunt', 540, 240);
    im.onload = function () {
      var P = [[150, 760, 120], [310, 800, 130], [770, 800, 130], [930, 760, 120], [230, 930, 150], [850, 930, 150], [410, 960, 160], [670, 960, 160], [540, 1010, 170]];
      P.forEach(function (p) { x.drawImage(im, p[0] - p[2] / 2, p[1] - p[2] * .65, p[2], p[2] * 1.3); }); x.drawImage(im, 400, 330, 280, 364);
      x.fillStyle = '#fff'; x.font = '700 46px ' + F; x.fillText('Can you find them all?', 540, 1230); x.font = '600 38px ' + F; x.fillText('golfpriceai.com/easter', 540, 1290);
    };
    im.src = 'data:image/svg+xml,' + encodeURIComponent(egg('z').replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" width="560" height="728" '));
    document.getElementById('eg-share').onclick = function () {
      c.toBlob(function (b) {
        var file; try { file = new File([b], 'golfpriceai-egg-hunt.png', { type: 'image/png' }); } catch (e) { file = null; }
        if (file && navigator.canShare && navigator.canShare({ files: [file] })) { navigator.share({ files: [file], text: 'Found all ten eggs. golfpriceai.com/easter' }).catch(function () { /* they closed it */ }); return; }
        var a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = 'golfpriceai-egg-hunt.png'; a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 5000);
      }, 'image/png');
    };
  }

  function start() {
    var box = document.getElementById('eg-page'); if (box) page(box);
    if (!ON) return;
    var i = here(); if (i >= 0 && got().indexOf(i) < 0) hide(i);
    bar();
  }
  window.gpEggHunt = { eggs: EGGS, on: ON };
  L.rel = 'stylesheet'; L.href = '/css/egg-hunt.css?v=20261225'; L.onload = start; L.onerror = function () { /* no styles, no eggs */ }; document.head.appendChild(L);
})();
