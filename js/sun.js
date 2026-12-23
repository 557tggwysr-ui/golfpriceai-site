/* Sunrise, sunset and the last tee time, worked out in the browser (NOAA solar equations). No data is sent anywhere.
   The same sums are in scripts/last_tee.py for the printed tables and the calendar feeds: change both together. */
(function (w) {
  'use strict';
  var R = Math.PI / 180;
  // Minutes after midnight UTC for sunrise (dir -1) or sunset (dir 1) on y-m-d; null if the sun doesn't cross.
  function event(y, m, d, lat, lon, dir) {
    var jd = Date.UTC(y, m - 1, d) / 864e5 + 2440587.5, t = 720;
    for (var i = 0; i < 3; i++) {
      var T = (jd + t / 1440 - 2451545) / 36525;
      var L = (280.46646 + T * (36000.76983 + T * 0.0003032)) % 360, M = 357.52911 + T * (35999.05029 - 0.0001537 * T);
      var e = 0.016708634 - T * (0.000042037 + 0.0000001267 * T);
      var C = Math.sin(M * R) * (1.914602 - T * (0.004817 + 0.000014 * T)) + Math.sin(2 * M * R) * (0.019993 - 0.000101 * T) + Math.sin(3 * M * R) * 0.000289;
      var om = 125.04 - 1934.136 * T, lam = L + C - 0.00569 - 0.00478 * Math.sin(om * R);
      var eps = 23 + (26 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60) / 60 + 0.00256 * Math.cos(om * R);
      var dec = Math.asin(Math.sin(eps * R) * Math.sin(lam * R)), v = Math.pow(Math.tan(eps / 2 * R), 2);
      var eq = 4 / R * (v * Math.sin(2 * L * R) - 2 * e * Math.sin(M * R) + 4 * e * v * Math.sin(M * R) * Math.cos(2 * L * R) - 0.5 * v * v * Math.sin(4 * L * R) - 1.25 * e * e * Math.sin(2 * M * R));
      var c = Math.cos(90.833 * R) / (Math.cos(lat * R) * Math.cos(dec)) - Math.tan(lat * R) * Math.tan(dec);
      if (c < -1 || c > 1) return null;
      t = 720 - 4 * lon - eq + dir * 4 * Math.acos(c) / R;
    }
    return t;
  }
  function day(y, m, d, lat, lon) {
    return { rise: event(y, m, d, lat, lon, -1), set: event(y, m, d, lat, lon, 1), base: Date.UTC(y, m - 1, d) };
  }
  var fmt = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
  function clock(base, min) { return fmt.format(new Date(base + Math.floor(min) * 6e4)); }  // rounded down: never a minute late
  function todayUK() {
    var p = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/London', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date()).split('-');
    return [+p[0], +p[1], +p[2]];
  }
  w.GPSun = { day: day, clock: clock, todayUK: todayUK };
})(window);
