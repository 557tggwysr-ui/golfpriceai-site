/* Budget and kit buttons for the deals list on /prices/boxing-day-sales/ (25 Dec 2026). The page lists the biggest 40 drops;
   the rest wait in <template id="sf-more"> and join in when someone filters, searches or asks for them. */
(function () {
  'use strict';
  var wrap = document.getElementById('sf-deals'), more = document.getElementById('sf-more');
  if (!wrap || !more) return;
  var body = wrap.querySelector('tbody'), first = body.rows.length;
  body.appendChild(more.content.cloneNode(true));
  var rows = Array.prototype.slice.call(body.rows), max = 0, kit = '', all = false, typed = false;

  var kinds = {};
  rows.forEach(function (r) { kinds[r.dataset.t] = (kinds[r.dataset.t] || 0) + 1; });
  var cap = function (t) { return t.charAt(0).toUpperCase() + t.slice(1); };
  var bar = document.createElement('div'); bar.className = 'sf-bar';
  bar.innerHTML = '<div class="sf-chips" role="group" aria-label="Your budget">' + [0, 25, 50, 100, 250].map(function (v) {
    return '<button type="button" data-v="' + v + '" aria-pressed="' + !v + '">' + (v ? 'Up to £' + v : 'Any budget') + '</button>';
  }).join('') + '</div><label class="sf-kit"><span class="sr-only">Type of kit</span><select><option value="">All kit</option></select></label><p class="sf-n" role="status"></p>';
  var sel = bar.querySelector('select'), say = bar.querySelector('.sf-n');
  Object.keys(kinds).sort().forEach(function (t) { var o = document.createElement('option'); o.value = t; o.textContent = cap(t) + ' (' + kinds[t] + ')'; sel.appendChild(o); });
  wrap.parentNode.insertBefore(bar, wrap);
  var btn = document.createElement('button'); btn.type = 'button'; btn.className = 'sf-all'; btn.textContent = 'Show all ' + rows.length + ' real drops';
  wrap.parentNode.insertBefore(btn, wrap.nextSibling);

  function show() {
    var on = max || kit, n = 0;
    rows.forEach(function (r, i) {
      var ok = (!max || +r.dataset.p <= max) && (!kit || r.dataset.t === kit);
      if (ok) n++;
      r.hidden = !ok || !(on || all || typed || i < first);
    });
    btn.hidden = !!(on || all || typed);
    say.textContent = !on || typed ? '' : n ? n + (n === 1 ? ' real drop' : ' real drops') + ', biggest first' : 'Nothing real at that price yet. Try a bigger budget or different kit.';
  }
  bar.addEventListener('click', function (e) {
    var b = e.target.closest('button'); if (!b) return;
    max = +b.dataset.v;
    bar.querySelectorAll('button').forEach(function (x) { x.setAttribute('aria-pressed', String(x === b)); });
    show();
  });
  sel.addEventListener('change', function () { kit = sel.value; show(); });
  btn.addEventListener('click', function () { all = true; show(); });
  document.addEventListener('input', function (e) { if (e.target.closest('.gp-find')) { typed = !!e.target.value.trim(); show(); } });
  show();
})();
