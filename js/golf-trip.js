/* GolfPrice AI: golf trip cost calculator. Everything happens in the browser;
   nothing is stored or sent. Sums are in pence so the parts always add up. */
(function () {
  'use strict';
  var out = document.getElementById('gt-out');
  if (!out) return;
  function $(id) { return document.getElementById(id); }
  function num(id, min, max) { var v = parseFloat(String($(id).value).replace(/[£%,\s]/g, '')); return isFinite(v) ? Math.min(max, Math.max(min, v)) : min; }
  function money(p) { return '£' + (p / 100).toLocaleString('en-GB', { minimumFractionDigits: p % 100 ? 2 : 0, maximumFractionDigits: 2 }); }
  function plural(n, w) { return n + ' ' + w + (n === 1 ? '' : 's'); }
  var last = '';
  out.innerHTML = '<div id="gt-res"></div><div class="soc-btns"><button type="button" class="soc-btn" id="gt-share">Send to the group chat</button></div>';
  $('gt-share').onclick = function () {
    if (window.gtag) window.gtag('event', 'golf_trip_shared');
    if (navigator.share) navigator.share({ text: last }).catch(function () {});
    else window.open('https://wa.me/?text=' + encodeURIComponent(last), '_blank', 'noopener');
  };
  function calc() {
    var n = Math.round(num('gt-n', 1, 200)), nights = Math.round(num('gt-nights', 0, 30)), rounds = Math.round(num('gt-rounds', 0, 30));
    var months = Math.round(num('gt-months', 0, 24)), dep = num('gt-dep', 0, 100);
    var pence = function (id) { return Math.round(num(id, 0, 100000) * 100); };
    /* Shares are rounded up to the penny, so the organiser is never short. */
    var parts = [
      ['Golf', pence('gt-fee') * rounds, 'a'], ['Rooms', pence('gt-room') * nights, 'b'], ['Food and drink', pence('gt-food'), 'c'],
      ['Travel share', Math.ceil(pence('gt-fuel') / n), 'd'], ['Prizes and extras', Math.ceil(pence('gt-extra') / n), 'e']
    ].filter(function (p) { return p[1] > 0; });
    var each = parts.reduce(function (s, p) { return s + p[1]; }, 0);
    var deposit = Math.ceil(each * dep / 100), left = each - deposit, monthly = months > 0 ? Math.ceil(left / months) : 0;
    var pay = months > 0 && left > 0 ? '<span>Then each month, for ' + plural(months, 'month') + '</span><b>' + money(monthly) + '</b>' : '<span>Balance left to pay</span><b>' + money(left) + '</b>';
    $('gt-res').innerHTML = '<span class="gt-kick">Each golfer pays</span><b class="gt-each">' + money(each) + '</b>' +
      '<div class="gt-bar" role="img" aria-label="' + parts.map(function (p) { return p[0] + ' ' + money(p[1]); }).join(', ') + '">' +
      parts.map(function (p) { return '<i class="gt-' + p[2] + '" style="flex-grow:' + p[1] + '"></i>'; }).join('') + '</div>' +
      '<ul class="gt-key">' + parts.map(function (p) { return '<li><i class="gt-' + p[2] + '"></i>' + p[0] + '<b>' + money(p[1]) + '</b></li>'; }).join('') + '</ul>' +
      '<div class="hq-fund-g"><span>Deposit now</span><b>' + money(deposit) + '</b>' + pay + '<span>Total for ' + plural(n, 'golfer') + '</span><b>' + money(each * n) + '</b></div>' +
      (monthly * months > left ? '<p class="soc-small">Monthly payments are rounded up, so the last one is a little less.</p>' : '');
    last = 'Golf trip: ' + plural(n, 'golfer') + ', ' + plural(nights, 'night') + ', ' + plural(rounds, 'round') + '. ' + money(each) + ' each (' +
      parts.map(function (p) { return p[0].toLowerCase() + ' ' + money(p[1]); }).join(', ') + '). Deposit now: ' + money(deposit) + '.' +
      (months > 0 && left > 0 ? ' Then ' + money(monthly) + ' a month for ' + plural(months, 'month') + '.' : '') +
      ' Who’s in? Worked out free at golfpriceai.com/societies/trips/';
  }
  document.getElementById('gt').addEventListener('input', calc);
  calc();
})();
