/* Paste your season (2 Jan 2027): an organiser pastes the fixture list they already have, from a message, an email or a spreadsheet,
   and every golf day goes into Society HQ at once. Read on the phone: nothing is sent until they've checked the list and tapped Add. */
(function (root) {
  'use strict';
  var M = ['jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'];
  var FULL = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  var MON = '(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\\b\\.?';
  var WD = '(?:(?:mon|tues?|wed(?:nes)?|thu(?:rs?)?|fri|sat(?:ur)?|sun)(?:day)?\\b[\\s,.]*)?';
  var TO = '(?:\\s*(?:-|–|to|&|and)\\s*\\d{1,2}(?:st|nd|rd|th)?)?';   // "17-18 April": a two-day trip starts on the 17th
  var YR = '(?:[\\s,]+(20\\d\\d|\\d\\d(?![\\d:.]|\\s*[ap]m)))?';
  var DATES = [
    [new RegExp('\\b(20\\d\\d)-(\\d{1,2})-(\\d{1,2})\\b', 'i'), function (m) { return [+m[3], +m[2], m[1]]; }],
    [new RegExp(WD + '\\b(\\d{1,2})(?:st|nd|rd|th)?' + TO + '\\s+(?:of\\s+)?' + MON + YR, 'i'), function (m) { return [+m[1], M.indexOf(m[2].slice(0, 3).toLowerCase()) + 1, m[3]]; }],
    [new RegExp(WD + '\\b' + MON + '\\s+(\\d{1,2})(?:st|nd|rd|th)?\\b' + YR, 'i'), function (m) { return [+m[2], M.indexOf(m[1].slice(0, 3).toLowerCase()) + 1, m[3]]; }],
    [new RegExp(WD + '\\b(\\d{1,2})[/.](\\d{1,2})(?:[/.](20\\d\\d|\\d\\d))?\\b(?!\\s*[ap]m)', 'i'), function (m) { return [+m[1], +m[2], m[3]]; }]
  ];
  var COURSE = /\b(golf (?:club|course|centre|resort|links)|g\.?c\.?|links|country club|resort)\b/i;
  var two = function (n) { return (n < 10 ? '0' : '') + n; };

  function when(line, today) {
    for (var i = 0; i < DATES.length; i++) {
      var m = DATES[i][0].exec(line);
      if (!m) continue;
      var p = DATES[i][1](m), d = p[0], mo = p[1], y = p[2] ? +p[2] : 0;
      if (y && y < 100 && (y < +today.slice(2, 4) || y > +today.slice(2, 4) + 3)) { y = 0; m[0] = m[0].slice(0, m[0].lastIndexOf(p[2])); }   // "1 May 24 players" isn't 2024
      if (y && y < 100) y += 2000;
      if (!y) { y = +today.slice(0, 4); if (y + '-' + two(mo) + '-' + two(d) < today) y += 1; }   // no year: the next one coming
      var t = new Date(Date.UTC(y, mo - 1, d));
      if (mo < 1 || mo > 12 || t.getUTCDate() !== d) continue;     // 31 April isn't a day
      return { day: y + '-' + two(mo) + '-' + two(d), rest: line.slice(0, m.index) + ' | ' + line.slice(m.index + m[0].length) };
    }
    return null;
  }
  function time(s) {
    var m = /\b(\d{1,2})(?:[:.](\d\d))?\s*(am|pm)\b/i.exec(s) || /\b([01]?\d|2[0-3]):(\d\d)\b()/.exec(s);
    if (!m) return { tee: '', rest: s };
    var h = +m[1], ap = (m[3] || '').toLowerCase();
    if (ap === 'pm' && h < 12) h += 12; if (ap === 'am' && h === 12) h = 0;
    if (h > 23 || +(m[2] || 0) > 59) return { tee: '', rest: s };
    return { tee: two(h) + ':' + (m[2] || '00'), rest: s.slice(0, m.index) + ' | ' + s.slice(m.index + m[0].length) };
  }
  function read(text, today) {
    var good = [], missed = [], seen = {};
    String(text || '').slice(0, 8000).split(/\r?\n/).forEach(function (raw) {
      var line = raw.replace(/\u00a0/g, ' ').trim();
      if (!line) return;
      var w = when(line, today);
      if (!w) { missed.push(line); return; }
      var t = time(w.rest), entry = '', rest = t.rest.replace(/£\s*(\d{1,3}(?:\.\d\d)?)(?:\s*(?:pp|each|per (?:person|head|player)))?/i, function (_, v) { entry = v; return ' | '; });
      var bits = rest.split(/\s*[|\t;•]\s*|\s+[-–—]\s+|,\s+/).map(function (b) {
        return b.replace(/^(?:\d{1,2}[.)]|[-–—*•:@,)]|at\b|first tee|tee(?: off| time)?|from)\s*/gi, '').replace(/(?:\s*(?:\bfirst tee|\btee(?: off)?|[-–—:,(@]))+\s*$/i, '').trim();
      }).filter(function (b) { return b && !/^(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*$/i.test(b) && /[a-z]/i.test(b); });
      var v = bits.findIndex(function (b) { return COURSE.test(b); });
      if (v < 0) v = bits.length > 1 ? bits.length - 1 : 0;       // "Spring Cup - Little Aston": the day's name comes first
      if (bits.length > 1 && v < 0) v = 0;
      var venue = (bits[v] || '').slice(0, 60), title = bits.filter(function (_, i) { return i !== v; })[0] || FULL[+w.day.slice(5, 7) - 1] + ' golf day';
      if (w.day < today || seen[w.day + venue]) { missed.push(line); return; }
      seen[w.day + venue] = 1;
      good.push({ day: w.day, tee: t.tee, venue: venue, title: title.slice(0, 50), entry: entry });
    });
    good.sort(function (a, b) { return a.day < b.day ? -1 : a.day > b.day ? 1 : 0; });
    return { good: good.slice(0, 30), missed: missed };
  }
  root.gpSeason = { read: read };
  if (typeof module === 'object' && module.exports) module.exports = root.gpSeason;
})(typeof window === 'object' ? window : globalThis);
