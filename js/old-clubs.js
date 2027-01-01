/* What are my old clubs worth? Searches our used prices in the browser. Nothing typed here is sent anywhere. */
(function () {
  var box = document.getElementById('ocw-q'), out = document.getElementById('ocw-out'), rows = null, asked = null;
  if (!box) return;
  var KIND = { driver: 'driver', wood: 'fairway wood', hybrid: 'hybrid rescue', irons: 'irons iron set', wedge: 'wedge', putter: 'putter' };
  var flat = function (s) { return s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/(\D)(\d)/g, '$1 $2').replace(/(\d)(\D)/g, '$1 $2').replace(/[^a-z0-9]+/g, ' ').trim(); };
  var money = function (v) { return '£' + (v % 1 ? v.toFixed(2) : String(v)).replace(/\B(?=(\d{3})+(?!\d)(\.|$))/g, ','); };
  function find(q) {
    var w = flat(q).split(' ').filter(function (x) { return x && !/^(golf|club|clubs|my|old|the|used|mens|ladies)$/.test(x); });
    if (!w.length) return [];
    return rows.map(function (r) {
      var have = r.h, n = 0;
      for (var i = 0; i < w.length; i++) { if (have.indexOf(w[i]) >= 0) n += 2; else if (w[i].length > 2 && have.some(function (h) { return h.indexOf(w[i]) === 0; })) n += 1; else return null; }
      return { r: r, n: n * 20 - have.length };      // every word must be there; then the closest name wins
    }).filter(Boolean).sort(function (a, b) { return b.n - a.n || b.r.v[5] - a.r.v[5]; }).slice(0, 6);
  }
  function say(text) { out.textContent = ''; var p = document.createElement('p'); p.className = 'pp-small'; p.textContent = text; out.appendChild(p); }
  function el(tag, text) { var n = document.createElement(tag); n.textContent = text; return n; }
  function draw() {
    var q = box.value.trim();
    if (q.length < 2) return say('Brand and model is enough. It’s usually on the sole.');
    var hits = find(q);
    if (!hits.length) return say('We haven’t found two of those for sale today. Try fewer words, such as just the brand and model. If it’s very old, that may be your answer.');
    out.textContent = '';
    hits.forEach(function (h) {
      var v = h.r.v, a = document.createElement('a'); a.className = 'ocw-hit'; a.href = v[6];
      a.appendChild(el('b', v[0])); a.appendChild(el('strong', money(v[3])));
      a.appendChild(el('span', v[2] === v[4] ? v[5] + ' for sale' : v[5] + ' for sale, ' + money(v[2]) + ' to ' + money(v[4]))); a.appendChild(el('em', 'middle price'));
      out.appendChild(a);
    });
    var p = el('p', 'These are what shops ask. Expect an offer below the lowest one.'); p.className = 'pp-small'; out.appendChild(p);
  }
  function load() {
    asked = asked || fetch('prices.json').then(function (r) { if (!r.ok) throw 0; return r.json(); }).then(function (d) {
      rows = d.map(function (v) { return { v: v, h: flat(v[0] + ' ' + (KIND[v[1]] || '')).split(' ') }; });
    }).catch(function () { asked = null; say('The prices didn’t load. Check your signal and try again.'); });
    return asked;
  }
  box.addEventListener('focus', load);
  box.addEventListener('input', function () { load().then(function () { if (rows) draw(); }); });
})();
