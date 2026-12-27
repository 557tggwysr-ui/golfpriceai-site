/* "Since you looked": kit you looked at that's genuinely cheaper now. Loaded by js/site.js only on price pages and,
   when there's something to say, on the homepage. Everything stays in this browser (gpSeen); nothing is sent to us.
   It remembers a price when the golfer asks it to ("Remember this price"), or by itself once they've accepted optional
   cookies under wording that mentions it (cookie-consent.js sets gpSeenOK). A drop only counts when today's lowest price
   is at least 3% and £2 under the price they saw, on a later day. */
(function () {
  'use strict';
  if (window.gpSince) return;
  var KEY = 'gpSeen', MAX = 40, KEEP = 180;
  function get() { try { var v = JSON.parse(localStorage.getItem(KEY)); return Array.isArray(v) ? v.filter(function (x) { return x && /^[a-z0-9-]+$/.test(x.s) && x.p > 0 && /^\d{4}-\d\d-\d\d$/.test(x.d); }) : []; } catch (e) { return []; } }
  function put(l) { try { if (l.length) localStorage.setItem(KEY, JSON.stringify(l.slice(0, MAX))); else localStorage.removeItem(KEY); return true; } catch (e) { return false; } }
  function allowed() { try { return localStorage.getItem('golfpriceai_cookie_consent') === 'accepted' && localStorage.getItem('gpSeenOK') === '1'; } catch (e) { return false; } }
  function day(n) { var d = new Date(Date.now() - (n || 0) * 864e5); try { return new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/London' }).format(d); } catch (e) { return d.toISOString().slice(0, 10); } }
  function gbp(n) { return '£' + Number(n).toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ','); }
  function nice(s) { return new Date(s + 'T12:00:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'short' }); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return '&#' + c.charCodeAt(0) + ';'; }); }
  function cut(x, now) { var c = Math.round((x.p - now) * 100) / 100; return x.d < day() && c >= 2 && c >= x.p * .03 ? c : 0; }
  function track(n, p) { try { if (window.gtag) window.gtag('event', n, p || {}); } catch (e) { /* fine */ } }
  var css = document.createElement('style');
  css.textContent = '.sy{max-width:1172px;margin:0 auto;padding:22px 18px 6px;box-sizing:border-box}.sy h2{font:800 22px/1.2 Poppins,sans-serif;margin:0 0 4px;color:#16241c}.sy-row{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:10px;margin:12px 0}.sy-c{display:grid;grid-template-columns:64px 1fr;gap:12px;align-items:center;background:#fff;border:1px solid #dfe7e1;border-radius:14px;padding:12px;color:#16241c;text-decoration:none}.sy-c:hover{border-color:#3fae29}.sy-c .im{width:64px;height:64px;background:#fff;display:grid;place-items:center}.sy-c img{max-width:64px;max-height:64px}.sy-c b{display:block;font:700 15px/1.3 Inter,sans-serif}.sy-c strong{font:800 20px/1.3 Poppins,sans-serif;color:#1f6a3a}.sy-c small,.sy p{font:14px/1.45 Inter,sans-serif;color:#46574d;margin:0}.sy-x,.sy-b{background:none;border:0;padding:8px 0;min-height:40px;font:600 14px Inter,sans-serif;color:#1f6a3a;text-decoration:underline;cursor:pointer}.sy-note{background:#e9f7e5;border-radius:12px;padding:12px 14px;margin:12px 0;font:600 15px/1.45 Inter,sans-serif;color:#16241c}.sy-ask{margin:-6px 0 18px;padding:0 4px;font:14px/1.5 Inter,sans-serif;color:#46574d}.sy-x:focus-visible,.sy-b:focus-visible,.sy-c:focus-visible{outline:3px solid #1f6a3a;outline-offset:2px;border-radius:8px}';
  document.head.appendChild(css);

  /* ---------------------------------------------------------------- a price page */
  function price(box) {
    var s = box.getAttribute('data-slug'), p = Number(box.getAttribute('data-price')), n = box.getAttribute('data-name') || '';
    if (!/^[a-z0-9-]+$/.test(s) || !(p > 0)) return;
    var l = get(), old = l.filter(function (x) { return x.s === s; })[0], top = document.querySelector('.pp-top'), img = document.querySelector('.pp-top img');
    var drop = old ? cut(old, p) : 0;
    if (drop && top) {
      var note = document.createElement('p'); note.className = 'sy-note'; note.setAttribute('role', 'status');
      note.textContent = gbp(drop) + ' less than when you looked on ' + nice(old.d) + '. You saw it at ' + gbp(old.p) + '.';
      top.insertAdjacentElement('afterend', note); track('since_note', { model: s });
    }
    function save(asked) {
      var rest = get().filter(function (x) { return x.s !== s; }), im = img && /^https:\/\//.test(img.src) ? img.src : '';
      return put([{ s: s, n: n.slice(0, 80), p: p, d: day(), i: im, k: asked ? 1 : 0 }].concat(rest));
    }
    // A price they asked us to keep stays as it was, so the comparison is with the day they asked. Others move with them.
    if (allowed() && !(old && old.k && !drop)) save(old && old.k);
    var where = document.getElementById('price-alert'); if (!where) return;
    var ask = document.createElement('div'); ask.className = 'sy-ask'; where.insertAdjacentElement('afterend', ask);
    (function draw() {
      var now = get().filter(function (x) { return x.s === s && x.k; })[0];
      ask.innerHTML = now ? 'We’ll remember ' + gbp(now.p) + ' on this phone or computer, and show you on the homepage if it gets cheaper. <button type="button" class="sy-b">Forget it</button>'
        : 'Rather not give an email? <button type="button" class="sy-b">Remember this price</button>';
      ask.querySelector('button').onclick = function () {
        if (now) put(get().filter(function (x) { return x.s !== s; }));
        else if (!save(true)) { ask.textContent = 'Your browser won’t let us keep it. The email alert above will work.'; return; }
        else track('since_keep', { model: s });
        draw(); ask.querySelector('button').focus();
      };
    })();
  }

  /* ---------------------------------------------------------------- the homepage */
  function home(at) {
    var l = get().filter(function (x) { return x.d >= day(KEEP); });
    if (!l.length) return;
    fetch('/data/prices-now.json').then(function (r) { return r.json(); }).then(function (d) {
      if (!d || d.d < day(2)) return;                        // stale prices: say nothing
      var hit = l.map(function (x) { return { x: x, now: d.p[x.s], c: d.p[x.s] ? cut(x, d.p[x.s]) : 0 }; }).filter(function (h) { return h.c; })
        .sort(function (a, b) { return b.c / b.x.p - a.c / a.x.p; }).slice(0, 4);
      if (!hit.length) return;
      var box = document.createElement('section'); box.className = 'sy'; box.setAttribute('aria-labelledby', 'sy-h');
      box.innerHTML = '<h2 id="sy-h">Cheaper since you looked</h2><p>Kit you’ve looked at, against the lowest price today. Only this device knows what you’ve viewed.</p><div class="sy-row">' + hit.map(function (h) {
        return '<a class="sy-c" href="/prices/' + h.x.s + '/"><span class="im">' + (/^https:\/\//.test(h.x.i) ? '<img src="' + esc(h.x.i) + '" alt="" loading="lazy" referrerpolicy="no-referrer">' : '') + '</span><span><b>' + esc(h.x.n) + '</b><strong>' + gbp(h.now) + '</strong><br><small>' + gbp(h.c) + ' less than on ' + nice(h.x.d) + '</small></span></a>'; }).join('') + '</div><button type="button" class="sy-x">Forget everything I’ve looked at</button>';
      at.insertAdjacentElement('beforebegin', box); track('since_strip', { items: hit.length });
      box.querySelectorAll('img').forEach(function (i) { i.onerror = function () { i.remove(); }; });
      box.querySelector('.sy-x').onclick = function () { put([]); box.innerHTML = '<p role="status">Forgotten. Nothing is stored any more.</p>'; };
    }).catch(function () { /* no strip, no harm */ });
  }
  window.gpSince = { cut: cut, get: get };
  var page = document.getElementById('crowd-caddie'), wrap = document.querySelector('.hm-wrap');
  if (page && /^\/prices\//.test(location.pathname)) price(page); else if (wrap) home(wrap);
})();
