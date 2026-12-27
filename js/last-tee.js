/* Last Tee Time (/courses/last-tee-time/): pick a course, a day and a pace; see the latest tee-off that beats the dark. */
(function () {
  'use strict';
  var root = document.getElementById('lt'); if (!root || !window.GPSun) return;
  var S = window.GPSun, $ = function (i) { return document.getElementById(i); }, all = null, items = [];
  var KEY = 'gpLastTee', NEAR = JSON.parse(root.getAttribute('data-places'));
  var place = { n: 'Birmingham', lat: 52.48, lon: -1.9 };
  function esc(s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }
  function norm(s) { return String(s).toLowerCase().replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim(); }
  function iso(a) { return a[0] + '-' + ('0' + a[1]).slice(-2) + '-' + ('0' + a[2]).slice(-2); }
  function dist(a, b) { var x = (a.lon - b.lon) * Math.cos(a.lat * Math.PI / 180), y = a.lat - b.lat; return x * x + y * y; }
  function load() {
    return all ? Promise.resolve(all) : fetch('/data/courses/uk.json').then(function (r) { return r.json(); }).then(function (d) {
      all = d.courses || []; all.forEach(function (c) { c._k = norm(c.n + ' ' + (c.t || '')); }); return all;
    });
  }
  function dur(m) { return Math.floor(m / 60) + 'h ' + ('0' + Math.round(m % 60)).slice(-2) + 'm'; }
  function draw() {
    var v = $('lt-day').value.split('-').map(Number); if (v.length !== 3 || !v[0]) v = S.todayUK();
    var d = S.day(v[0], v[1], v[2], place.lat, place.lon), p18 = +$('lt-pace').value, p9 = p18 / 2;
    if (d.rise == null || d.set == null) return;
    var t18 = d.set - p18, t9 = d.set - p9, day = iso(v) === iso(S.todayUK());
    $('lt-where').textContent = place.n;
    var tm = S.todayUK(), nx = new Date(Date.UTC(tm[0], tm[1] - 1, tm[2] + 1)).toISOString().slice(0, 10);
    $('lt-when').textContent = day ? 'today' : iso(v) === nx ? 'tomorrow' : new Date(Date.UTC(v[0], v[1] - 1, v[2])).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' });
    var ok = t18 >= d.rise;
    $('lt-18').textContent = ok ? S.clock(d.base, t18) : 'Not today';
    $('lt-9').textContent = S.clock(d.base, t9);
    $('lt-rise').textContent = S.clock(d.base, d.rise); $('lt-set').textContent = S.clock(d.base, d.set);
    $('lt-len').textContent = dur(d.set - d.rise);
    var line = '';
    if (day) {
      var now = (Date.now() - d.base) / 6e4;
      line = now < t18 ? 'You’ve got ' + dur(t18 - now) + ' to get to the first tee for a full 18.' : now < t9 ? '18 has gone. You can still get 9 in if you’re off in the next ' + dur(t9 - now) + '.' : now < d.set ? 'Too late for 9 today. Have a putt.' : 'It’s dark out there. Try tomorrow.';
    }
    $('lt-live').textContent = line;
    // the day as a bar: 5am to 10pm UK time
    var off = (function () { var h = S.clock(d.base, 720).split(':'); return h[0] * 60 + +h[1] - 720; })();
    var x = function (m) { return Math.max(0, Math.min(100, (m + off - 300) / 1020 * 100)); };
    $('lt-light').style.left = x(d.rise) + '%'; $('lt-light').style.width = (x(d.set) - x(d.rise)) + '%';
    $('lt-safe').style.left = x(d.rise) + '%'; $('lt-safe').style.width = Math.max(0, x(t18) - x(d.rise)) + '%';
    $('lt-m18').style.left = x(t18) + '%'; $('lt-m9').style.left = x(t9) + '%';
    // the next 7 days
    var out = '';
    for (var i = 0; i < 7; i++) {
      var q = new Date(Date.UTC(v[0], v[1] - 1, v[2] + i)), e = S.day(q.getUTCFullYear(), q.getUTCMonth() + 1, q.getUTCDate(), place.lat, place.lon);
      out += '<tr><th scope="row">' + q.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' }) + '</th><td><b>' + S.clock(e.base, e.set - p18) + '</b></td><td>' + S.clock(e.base, e.set - p9) + '</td><td>' + S.clock(e.base, e.set) + '</td></tr>';
    }
    $('lt-week').innerHTML = out;
    cal(); code(p18);
  }
  function nearest() { return NEAR.slice().sort(function (a, b) { return dist(place, a) - dist(place, b); })[0]; }
  function cal() {
    var c = nearest(), u = 'golfpriceai.com/courses/last-tee-time/calendar/' + c.s + '.ics';
    $('lt-calname').textContent = c.n;
    $('lt-apple').href = 'webcal://' + u;
    $('lt-google').href = 'https://calendar.google.com/calendar/render?cid=' + encodeURIComponent('webcal://' + u);
    $('lt-outlook').href = 'https://outlook.live.com/calendar/0/addfromweb?url=' + encodeURIComponent('https://' + u) + '&name=' + encodeURIComponent('Last tee time');
  }
  function code(p) {
    var src = 'https://golfpriceai.com/embed/last-tee/?n=' + encodeURIComponent(place.n) + '&lat=' + place.lat + '&lon=' + place.lon + (p !== 240 ? '&p=' + p : '');
    $('lt-code').value = '<iframe src="' + src.replace(/&/g, '&amp;') + '" title="Last tee time today at ' + place.n.replace(/["<>&]/g, '') + '" width="100%" height="236" style="border:0;max-width:420px" loading="lazy"></iframe>';
    var f = $('lt-frame'), s = src.replace('https://golfpriceai.com', ''); if (f.getAttribute('data-s') !== s) { f.setAttribute('data-s', s); f.src = s; }
  }
  function pick(c) {
    place = { n: c.n, lat: +(+c.lat).toFixed(3), lon: +(+c.lon).toFixed(3) };
    try { localStorage.setItem(KEY, JSON.stringify(place)); } catch (e) {}
    $('lt-q').value = ''; $('lt-list').hidden = true; $('lt-q').setAttribute('aria-expanded', 'false'); draw();
  }
  $('lt-q').addEventListener('input', function () {
    var q = norm($('lt-q').value), list = $('lt-list');
    if (q.length < 2) { list.hidden = true; return; }
    load().then(function (cs) {
      if (q !== norm($('lt-q').value)) return;
      var w = q.split(' '), hit = function (k) { return w.every(function (x) { return k.indexOf(x) !== -1; }); };
      items = NEAR.filter(function (p) { return hit(norm(p.n)); }).map(function (p) { return { n: p.n, t: 'Town', lat: p.lat, lon: p.lon }; })
        .concat(cs.filter(function (c) { return hit(c._k); }).sort(function (a, b) { return (b._k.indexOf(q) === 0) - (a._k.indexOf(q) === 0) || a.n.length - b.n.length; })).slice(0, 7);
      list.innerHTML = items.length ? items.map(function (c, i) { return '<li><button type="button" data-i="' + i + '">' + esc(c.n) + (c.t ? ' <span>' + esc(c.t) + '</span>' : '') + '</button></li>'; }).join('') : '<li class="lt-none">No course by that name. Try the town.</li>';
      list.hidden = false; $('lt-q').setAttribute('aria-expanded', 'true');
    }).catch(function () { list.innerHTML = '<li class="lt-none">We couldn’t load the course list. Please try again.</li>'; list.hidden = false; });
  });
  $('lt-list').addEventListener('click', function (e) { var b = e.target.closest('button'); if (b) pick(items[+b.getAttribute('data-i')]); });
  $('lt-me').addEventListener('click', function () {
    var b = $('lt-me'); if (!navigator.geolocation) return; b.textContent = 'Finding you…';
    navigator.geolocation.getCurrentPosition(function (g) { b.textContent = 'Use my location'; pick({ n: 'where you are', lat: g.coords.latitude, lon: g.coords.longitude }); },
      function () { b.textContent = 'Location not available'; }, { maximumAge: 6e5, timeout: 8000 });
  });
  $('lt-day').addEventListener('change', draw); $('lt-pace').addEventListener('change', draw);
  $('lt-share').addEventListener('click', function () {
    var t = 'Last tee time for 18 at ' + place.n + ' ' + $('lt-when').textContent + ': ' + $('lt-18').textContent + '. Sunset ' + $('lt-set').textContent + '.', u = 'https://golfpriceai.com/courses/last-tee-time/';
    if (navigator.share) navigator.share({ text: t, url: u }).catch(function () {}); else window.open('https://wa.me/?text=' + encodeURIComponent(t + ' ' + u), '_blank', 'noopener');
  });
  $('lt-copy').addEventListener('click', function () {
    var c = $('lt-code'); c.select(); (navigator.clipboard ? navigator.clipboard.writeText(c.value) : Promise.reject()).catch(function () { document.execCommand('copy'); });
    $('lt-copy').textContent = 'Copied'; setTimeout(function () { $('lt-copy').textContent = 'Copy the code'; }, 2000);
  });
  $('lt-day').value = iso(S.todayUK());
  try { var s = JSON.parse(localStorage.getItem(KEY)); if (s && s.n && isFinite(s.lat) && isFinite(s.lon)) place = s; } catch (e) {}
  var id = new URLSearchParams(location.search).get('c');
  if (id) load().then(function (cs) { var c = cs.filter(function (x) { return x.id === id; })[0]; if (c) pick(c); });
  // Once it's too late for nine today, start on tomorrow: that's the round they're planning
  (function () {
    var t = S.todayUK(), d = S.day(t[0], t[1], t[2], place.lat, place.lon);
    if (Date.now() > d.base + (d.set - 120) * 6e4) $('lt-day').value = new Date(Date.UTC(t[0], t[1] - 1, t[2] + 1)).toISOString().slice(0, 10);
  })();
  draw(); setInterval(function () { if (!document.hidden) draw(); }, 60000);
})();
