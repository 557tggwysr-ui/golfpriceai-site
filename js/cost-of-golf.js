/* /cost-of-golf/: member against pay as you play, for the golf someone actually plays. Starting figures come from the page. */
(function () {
  'use strict';
  var box = document.getElementById('cg-calc'); if (!box) return;
  var C = JSON.parse(box.dataset.cg), $ = function (i) { return document.getElementById(i); };
  var gbp = function (v) { return '£' + v.toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ','); };
  var num = function (id, max) { var v = parseFloat($(id).value); return isFinite(v) ? Math.min(Math.max(v, 0), max) : 0; };

  function chart(sub, fee, extra, r) {
    var W = Math.max(270, Math.min(640, $('cg-chart').parentNode.clientWidth - 26)), H = 260, L = 50, R = 14, T = 34, B = 48, n = 120, by = function (k) { return k * extra.ball + extra.kit; };
    var top = Math.max(sub + by(n), fee * n + by(n), 1), step = Math.pow(10, Math.floor(Math.log10(top)));
    step = top / step > 5 ? step * 2 : top / step > 2 ? step : step / 2;
    var x = function (k) { return L + k / n * (W - L - R); }, y = function (v) { return H - B - v / top * (H - T - B); }, s = '';
    for (var v = 0; v <= top; v += step) s += '<path d="M' + L + ' ' + y(v) + 'H' + (W - R) + '" stroke="#e7e9e5"/><text x="' + (L - 6) + '" y="' + (y(v) + 4) + '" text-anchor="end">£' + v.toLocaleString('en-GB') + '</text>';
    for (var k = 0; k <= n; k += 30) s += '<text x="' + x(k) + '" y="' + (H - 28) + '" text-anchor="middle">' + k + '</text>';
    var line = function (f, c) { return '<path d="M' + x(0) + ' ' + y(f(0)) + 'L' + x(n) + ' ' + y(f(n)) + '" stroke="' + c + '" stroke-width="3" stroke-linecap="round" fill="none"/>'; };
    s += '<path d="M' + x(r) + ' ' + T + 'V' + (H - B) + '" stroke="#16241c" stroke-dasharray="3 4"/>';
    s += line(function (k) { return sub + by(k); }, '#16241c') + line(function (k) { return fee * k + by(k); }, '#3fae29');
    s += '<circle cx="' + x(r) + '" cy="' + y(sub + by(r)) + '" r="5" fill="#16241c"/><circle cx="' + x(r) + '" cy="' + y(fee * r + by(r)) + '" r="5" fill="#3fae29"/>';
    s += '<rect x="' + L + '" y="8" width="12" height="12" rx="3" fill="#16241c"/><text x="' + (L + 18) + '" y="18">Member</text><rect x="' + (L + 86) + '" y="8" width="12" height="12" rx="3" fill="#3fae29"/><text x="' + (L + 104) + '" y="18">Pay as you play</text>';
    $('cg-chart').innerHTML = '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="Yearly cost by number of rounds" font-family="Inter,sans-serif" font-size="13" fill="#4a554e">' + s + '<text x="' + (W - R) + '" y="' + (H - 8) + '" text-anchor="end">rounds a year</text></svg>';
  }

  function go() {
    var r = +$('cg-r').value, b = +$('cg-b').value, y = +$('cg-y').value;
    $('cg-r-o').textContent = r; $('cg-b-o').textContent = b; $('cg-y-o').textContent = y;
    var sub = num('cg-sub', 50000), fee = num('cg-fee', 2000), e = { ball: b * C.ball / 12, kit: num('cg-kit', 50000) / y };
    var ex = r * e.ball + e.kit, m = sub + ex, p = r * fee + ex, d = Math.abs(m - p);
    [['cg-m', m, m <= p], ['cg-p', p, p <= m]].forEach(function (a) {
      var el = $(a[0]); el.classList.toggle('cg-win', a[2] && d >= .005);
      el.querySelector('b').textContent = gbp(a[1]); el.querySelector('small').textContent = gbp(a[1] / r) + ' a round';
    });
    var even = fee > 0 ? Math.ceil(sub / fee - 1e-9) : 0, rs = r === 1 ? ' round, ' : ' rounds, ';
    $('cg-say').textContent = d < .005 ? 'At ' + r + rs + 'they cost the same.'
      : 'At ' + r + rs + (p < m ? 'paying as you play' : 'membership') + ' is ' + gbp(d) + ' a year cheaper.' + (p < m && even ? ' Membership pays off from ' + even + '.' : '');
    chart(sub, fee, e, r);
  }
  ['cg-r', 'cg-b', 'cg-y', 'cg-sub', 'cg-fee', 'cg-kit'].forEach(function (i) { $(i).addEventListener('input', go); });
  var w = 0; window.addEventListener('resize', function () { if (window.innerWidth !== w) { w = window.innerWidth; go(); } });
  go();
})();
