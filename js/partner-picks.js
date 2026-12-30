/* Partner picks inside the shop's own sections (Alignment Sticks, Ball Markers, Putting Mats & Aids), above the results.
   Only for brands without a feed: a brand with one appears among the products by itself. Reads data/partner-picks.json,
   the same file and rules as scripts/partner_picks.py: off means nothing, and a hand-checked price hides after 3 days. */
(function () {
  'use strict';
  var PLACE = { 'alignment-sticks': 'alignment-sticks', 'ball-marker': 'ball-markers', 'mat': 'putting-mats', 'putting-aid': 'putting-mats' };
  var q = new URLSearchParams(location.search), grid = document.getElementById('shop-grid');
  var places = (q.get('types') || '').split(',').map(function (t) { return PLACE[t]; }).filter(Boolean);
  if (!grid || q.get('category') !== 'accessories' || !places.length) return;
  var esc = function (t) { return String(t).replace(/[&<>"']/g, function (c) { return '&#' + c.charCodeAt(0) + ';'; }); };
  var fresh = function (d) { var n = (Date.now() - Date.parse(d + 'T00:00:00Z')) / 864e5; return n >= 0 && n < 4; };
  fetch('/data/partner-picks.json').then(function (r) { return r.ok ? r.json() : { brands: [] }; }).then(function (d) {
    var items = [];
    d.brands.forEach(function (b) {
      if (b.on !== true) return;
      (b.items || []).forEach(function (i) {
        if (i.listing || !i.name || !/^https:\/\//.test(i.href || '')) return;
        if (!(i.places || []).some(function (p) { return places.indexOf(p) > -1; })) return;
        var price = typeof i.price === 'number' && i.checked && fresh(i.checked) ? '£' + i.price.toFixed(2) : 'See price';
        items.push('<a class="pk-card" href="' + esc(i.href) + '" target="_blank" rel="sponsored nofollow noopener">' +
          (/^(https:\/\/|\/)/.test(i.image || '') ? '<img src="' + esc(i.image) + '" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()">' : '') +
          '<span class="pk-body"><span class="pk-brand">' + esc(b.name) + ' <span class="pk-ad">Ad</span></span><span class="pk-name">' + esc(i.name) + '</span>' +
          (i.line ? '<span class="pk-line">' + esc(i.line) + '</span>' : '') + '<span class="pk-price"><b>' + price + '</b></span></span></a>');
      });
    });
    if (!items.length) return;
    var css = document.createElement('link'); css.rel = 'stylesheet'; css.href = '/css/partner-picks.css?v=20261230'; document.head.appendChild(css);
    var box = document.createElement('section'); box.className = 'pk-shopstrip'; box.setAttribute('data-nosnippet', '');
    box.innerHTML = '<h2>Something a bit different</h2><div class="pk-grid">' + items.slice(0, 4).join('') + '</div><p class="pk-note">Small brands we like. We may earn a commission if you buy. It never changes our prices or the order of the shops.</p>';
    grid.parentNode.insertBefore(box, grid);
  }).catch(function () {});
})();
