/* Golf Vs UFOs: the artwork (25 Dec 2026). Everything is drawn in code, so there's nothing to download but this file.
   Bodies are painted once into small canvases and reused, which is both prettier and quicker than redrawing gradients.
   craft(c, u, tw, look): one enemy at 0,0. boss(...): the nine bosses. paint(...): a course in layers. weather(...), bloom(...). */
(function () {
  'use strict';
  var INK = '#0b1020', TAU = Math.PI * 2, cache = {};

  // ---------------------------------------------------------------- small brushes
  function hex(h) { var n = parseInt(h.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; }
  function mix(a, b, k) { a = hex(a); b = hex(b); return '#' + [0, 1, 2].map(function (i) { return ('0' + Math.round(a[i] + (b[i] - a[i]) * k).toString(16)).slice(-2); }).join(''); }
  function rgba(h, a) { h = hex(h); return 'rgba(' + h[0] + ',' + h[1] + ',' + h[2] + ',' + a + ')'; }
  function lin(c, x0, y0, x1, y1, s) { var g = c.createLinearGradient(x0, y0, x1, y1); for (var i = 0; i < s.length; i += 2) g.addColorStop(s[i], s[i + 1]); return g; }
  function rad(c, x, y, r0, r1, s, x2, y2) { var g = c.createRadialGradient(x, y, r0, x2 === undefined ? x : x2, y2 === undefined ? y : y2, r1); for (var i = 0; i < s.length; i += 2) g.addColorStop(s[i], s[i + 1]); return g; }
  function ell(c, x, y, rx, ry, rot, a, b) { c.beginPath(); c.ellipse(x, y, Math.max(.1, rx), Math.max(.1, ry), rot || 0, a || 0, b === undefined ? TAU : b); }
  function poly(c, pts) { c.beginPath(); pts.forEach(function (p, i) { if (i) c.lineTo(p[0], p[1]); else c.moveTo(p[0], p[1]); }); c.closePath(); }
  function rr(c, x, y, w, h, r) { r = Math.min(r, w / 2, h / 2); c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r); c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath(); }
  function ink(c, w) { c.lineWidth = w || 2.2; c.strokeStyle = INK; c.lineJoin = 'round'; c.stroke(); }
  function rng(seed) { return function () { seed |= 0; seed = seed + 0x6D2B79F5 | 0; var t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  function glow(c, x, y, r, col, a) { c.save(); c.globalCompositeOperation = 'lighter'; c.fillStyle = rad(c, x, y, 0, r, [0, rgba(col, a === undefined ? .8 : a), 1, rgba(col, 0)]); ell(c, x, y, r, r); c.fill(); c.restore(); }
  function oval(c, x, y, rx, ry, col, a) { c.save(); c.globalCompositeOperation = 'lighter'; c.translate(x, y); c.scale(1, ry / rx); c.fillStyle = rad(c, 0, 0, rx * .1, rx, [0, rgba(col, a), .5, rgba(col, a * .38), 1, rgba(col, 0)]); ell(c, 0, 0, rx, rx); c.fill(); c.restore(); }
  // a body, painted once at 2.4x and then stamped
  function stamp(c, key, w, h, fn) {
    var s = cache[key];
    if (!s) { var k = 2.4, cv = document.createElement('canvas'); cv.width = Math.ceil(w * k); cv.height = Math.ceil(h * k); var x = cv.getContext('2d'); x.scale(k, k); x.translate(w / 2, h / 2); fn(x); s = cache[key] = { cv: cv, w: w, h: h }; }
    c.drawImage(s.cv, -s.w / 2, -s.h / 2, s.w, s.h);
  }
  function metal(c, h, base) { return lin(c, 0, -h * .4, 0, h * .4, [0, mix(base, '#ffffff', .72), .32, mix(base, '#ffffff', .3), .55, base, 1, mix(base, '#070a1e', .62)]); }
  function hullLine(c, w, h, y) { c.strokeStyle = 'rgba(10,14,34,.45)'; c.lineWidth = 1.1; ell(c, 0, y, w * .5, h, 0, .12, Math.PI - .12); c.stroke(); }
  function rivets(c, w, h, y, n) { c.fillStyle = 'rgba(10,14,34,.5)'; for (var i = 1; i < n; i++) { var a = i / n * Math.PI; ell(c, Math.cos(a) * w * .5, y + Math.sin(a) * h, 1, 1); c.fill(); } }
  function shine(c, w, h, y) { c.save(); c.globalAlpha = .55; c.strokeStyle = '#ffffff'; c.lineWidth = 1.6; c.lineCap = 'round'; ell(c, 0, y, w * .47, h, 0, Math.PI * 1.08, Math.PI * 1.42); c.stroke(); c.restore(); }

  // ---------------------------------------------------------------- the crew: they watch the ball, and they don't like it
  function alien(c, x, y, r, skin, lk, o) {
    o = o || {}; var sc = lk && lk.fear > .5, ex = lk ? lk.x : 0, ey = lk ? lk.y : .3;
    c.save(); c.translate(x, y);
    if (o.horns) { c.strokeStyle = skin; c.lineWidth = r * .16; c.lineCap = 'round'; [-1, 1].forEach(function (d) { c.beginPath(); c.moveTo(d * r * .4, -r * .7); c.quadraticCurveTo(d * r * .8, -r * 1.3, d * r * .6, -r * 1.6); c.stroke(); c.fillStyle = mix(skin, '#ffffff', .4); ell(c, d * r * .6, -r * 1.65, r * .2, r * .2); c.fill(); }); }
    c.fillStyle = rad(c, -r * .3, -r * .4, r * .1, r * 1.25, [0, mix(skin, '#ffffff', .45), .6, skin, 1, mix(skin, '#06122a', .45)]);
    c.beginPath(); c.moveTo(0, -r); c.bezierCurveTo(r * 1.15, -r, r * 1.05, r * .3, 0, r * .95); c.bezierCurveTo(-r * 1.05, r * .3, -r * 1.15, -r, 0, -r); c.fill(); ink(c, r * .12);
    var eyes = o.eyes === 1 ? [0] : o.eyes === 3 ? [-.5, 0, .5] : [-.42, .42];
    eyes.forEach(function (e, i) {
      var er = (o.eyes === 1 ? .5 : o.eyes === 3 ? .27 : .33) * r * (sc ? 1.18 : 1), yy = -r * (o.eyes === 3 && i === 1 ? .55 : .2);
      c.fillStyle = '#ffffff'; ell(c, e * r, yy, er, er * 1.15, e * .3); c.fill(); ink(c, r * .07);
      c.fillStyle = INK; ell(c, e * r + ex * er * .42, yy + ey * er * .42, er * (sc ? .32 : .5), er * (sc ? .36 : .58)); c.fill();
      c.fillStyle = '#fff'; ell(c, e * r + ex * er * .42 - er * .15, yy + ey * er * .42 - er * .2, er * .15, er * .15); c.fill();
    });
    c.strokeStyle = INK; c.lineWidth = r * .1; c.lineCap = 'round';
    if (sc) { c.fillStyle = '#5a1030'; ell(c, 0, r * .48, r * .17, r * .2); c.fill(); c.stroke(); } else { c.beginPath(); c.arc(0, r * .3, r * .24, .3, Math.PI - .3); c.stroke(); }
    if (!sc && o.brow) { c.lineWidth = r * .13; [-1, 1].forEach(function (d) { c.beginPath(); c.moveTo(d * r * .75, -r * .78); c.lineTo(d * r * .18, -r * .55); c.stroke(); }); }
    c.restore();
  }
  function glass(c, w, h, col) { // the dome over them
    c.fillStyle = rad(c, -w * .18, -h * .55, 1, w * .7, [0, 'rgba(255,255,255,.5)', .3, rgba(col, .16), .8, rgba(col, .34), 1, rgba(col, .6)]);
    c.beginPath(); c.ellipse(0, 0, w / 2, h, 0, Math.PI, 0); c.closePath(); c.fill(); ink(c, 2);
    c.strokeStyle = 'rgba(255,255,255,.85)'; c.lineWidth = 2; c.lineCap = 'round'; ell(c, 0, 0, w * .38, h * .8, 0, Math.PI * 1.12, Math.PI * 1.36); c.stroke(); c.lineWidth = 1.4; ell(c, 0, 0, w * .38, h * .8, 0, Math.PI * 1.41, Math.PI * 1.45); c.stroke();
  }
  function lamps(c, n, rx, ry, y, col, tw, sp, r) {
    c.save(); c.globalCompositeOperation = 'lighter';
    for (var i = 0; i < n; i++) { var a = i / n * TAU + tw * sp, f = Math.sin(a); if (f < -.05) continue; var x = Math.cos(a) * rx, yy = y + f * ry, on = (i + Math.floor(tw * 6)) % 3 === 0, q = r * (.65 + f * .45); c.fillStyle = rad(c, x, yy, 0, q * 3.2, [0, '#fffef0', .25, rgba(on ? '#fff3b0' : col, .85), 1, rgba(col, 0)]); ell(c, x, yy, q * 3.2, q * 3.2); c.fill(); }
    c.restore();
  }
  function jet(c, x, y, w, len, col, tw, k) { // a flickering engine flame, pointing down
    var l = len * (.8 + .2 * Math.sin(tw * 31 + x) + (k || 0)); c.save(); c.globalCompositeOperation = 'lighter';
    c.fillStyle = lin(c, 0, y, 0, y + l, [0, '#ffffff', .18, rgba(col, .9), 1, rgba(col, 0)]);
    c.beginPath(); c.moveTo(x - w / 2, y); c.quadraticCurveTo(x - w * .35, y + l * .6, x, y + l); c.quadraticCurveTo(x + w * .35, y + l * .6, x + w / 2, y); c.fill(); c.restore();
  }

  // ---------------------------------------------------------------- the regulars
  var BODY = {
    scout: function (c, w, h, col) { // a little wok with fins
      [-1, 1].forEach(function (d) { c.fillStyle = mix(col, '#10203a', .35); poly(c, [[d * w * .3, h * .02], [d * w * .54, -h * .42], [d * w * .5, h * .16]]); c.fill(); ink(c, 1.8); });
      c.fillStyle = mix(col, '#0a1228', .6); ell(c, 0, h * .14, w * .3, h * .26); c.fill(); ink(c, 1.8);
      c.fillStyle = metal(c, h, mix(col, '#7d86a6', .45)); ell(c, 0, 0, w * .48, h * .29); c.fill(); ink(c, 2.2);
      hullLine(c, w * .78, h * .16, h * .02); shine(c, w, h * .24, 0);
    },
    cruiser: function (c, w, h, col) { // twin engines, two crew
      [-1, 1].forEach(function (d) { c.save(); c.translate(d * w * .39, h * .08); c.fillStyle = metal(c, h, '#5b6286'); rr(c, -w * .09, -h * .28, w * .18, h * .6, 7); c.fill(); ink(c, 2); c.fillStyle = col; c.fillRect(-w * .09 + 1, -h * .06, w * .18 - 2, h * .12); c.fillStyle = '#1a1f3a'; rr(c, -w * .065, h * .26, w * .13, h * .12, 2); c.fill(); ink(c, 1.6); c.restore(); });
      c.fillStyle = mix(col, '#0a1228', .62); ell(c, 0, h * .16, w * .28, h * .24); c.fill(); ink(c, 2);
      c.fillStyle = metal(c, h, mix(col, '#8f95b8', .5)); c.beginPath(); c.moveTo(-w * .46, h * .02); c.bezierCurveTo(-w * .3, -h * .42, w * .3, -h * .42, w * .46, h * .02); c.bezierCurveTo(w * .3, h * .36, -w * .3, h * .36, -w * .46, h * .02); c.fill(); ink(c, 2.4);
      c.fillStyle = rgba(col, .85); c.beginPath(); c.moveTo(-w * .4, h * .06); c.quadraticCurveTo(0, h * .34, w * .4, h * .06); c.quadraticCurveTo(0, h * .2, -w * .4, h * .06); c.fill();
      hullLine(c, w * .7, h * .13, -h * .02); rivets(c, w * .6, h * .1, -h * .04, 9); shine(c, w * .9, h * .26, 0);
    },
    mother: function (c, w, h, col) { // three decks and a chandelier of engines
      for (var i = -2; i <= 2; i++) { c.fillStyle = metal(c, h * .5, '#4a4f72'); rr(c, i * w * .16 - 8, h * .16, 16, h * .3 - Math.abs(i) * 3, 5); c.fill(); ink(c, 2); }
      c.fillStyle = metal(c, h, mix(col, '#6a6f94', .62)); ell(c, 0, h * .1, w * .5, h * .27); c.fill(); ink(c, 2.6);
      hullLine(c, w * .9, h * .16, h * .13); rivets(c, w * .84, h * .13, h * .13, 18);
      c.fillStyle = metal(c, h, mix(col, '#9aa0c0', .4)); ell(c, 0, -h * .06, w * .37, h * .22); c.fill(); ink(c, 2.4);
      for (var j = -4; j <= 4; j++) { c.fillStyle = '#fff0b0'; ell(c, j * w * .076, h * .055 - Math.abs(j) * h * .013, 4, 5); c.fill(); ink(c, 1.4); }
      c.fillStyle = metal(c, h, mix(col, '#c0c5dd', .5)); ell(c, 0, -h * .22, w * .22, h * .14); c.fill(); ink(c, 2.2);
      c.strokeStyle = '#9aa0c0'; c.lineWidth = 2.5; [-1, 1].forEach(function (d) { c.beginPath(); c.moveTo(d * w * .3, -h * .1); c.lineTo(d * w * .36, -h * .44); c.stroke(); });
      shine(c, w * .96, h * .22, h * .08);
    },
    abduct: function (c, w, h, col) { // the raider: a claw machine with a licence
      [-1, 1].forEach(function (d) { c.strokeStyle = INK; c.lineWidth = 7; c.lineCap = 'round'; c.beginPath(); c.moveTo(d * w * .3, h * .1); c.quadraticCurveTo(d * w * .52, h * .3, d * w * .34, h * .72); c.stroke(); c.strokeStyle = mix(col, '#7a5a10', .25); c.lineWidth = 3.6; c.stroke(); });
      c.fillStyle = '#3a3150'; poly(c, [[-w * .2, h * .16], [w * .2, h * .16], [w * .13, h * .46], [-w * .13, h * .46]]); c.fill(); ink(c, 2);
      c.fillStyle = metal(c, h, mix(col, '#c98a10', .35)); c.beginPath(); c.moveTo(-w * .5, h * .05); c.lineTo(-w * .32, -h * .24); c.lineTo(w * .32, -h * .24); c.lineTo(w * .5, h * .05); c.lineTo(w * .3, h * .26); c.lineTo(-w * .3, h * .26); c.closePath(); c.fill(); ink(c, 2.4);
      c.save(); c.clip(); c.fillStyle = 'rgba(20,16,40,.8)'; for (var i = -6; i < 7; i++) poly(c, [[i * 14, h * .1], [i * 14 + 7, h * .1], [i * 14 + 1, h * .27], [i * 14 - 6, h * .27]]), c.fill(); c.restore(); shine(c, w * .8, h * .2, 0);
    },
    skimmer: function (c, w, h, col) { // a dart with a smirk; faces right
      c.fillStyle = mix(col, '#1a3a66', .5); poly(c, [[-w * .5, -h * .5], [-w * .1, -h * .1], [-w * .3, h * .1]]); c.fill(); ink(c, 1.8);
      c.fillStyle = metal(c, h, mix(col, '#5f87b8', .4)); c.beginPath(); c.moveTo(w * .55, h * .04); c.quadraticCurveTo(w * .1, -h * .55, -w * .46, -h * .12); c.quadraticCurveTo(-w * .3, h * .1, -w * .5, h * .34); c.quadraticCurveTo(w * .1, h * .5, w * .55, h * .04); c.fill(); ink(c, 2);
      c.fillStyle = '#ff7a59'; c.beginPath(); c.moveTo(w * .4, h * .1); c.quadraticCurveTo(0, h * .36, -w * .4, h * .24); c.quadraticCurveTo(0, h * .2, w * .4, h * .1); c.fill();
    },
    cloak: function (c, w, h, col) { // stealth: all edges
      c.fillStyle = lin(c, 0, -h * .5, 0, h * .5, [0, '#5a3a7a', .5, '#241636', 1, '#0c0716']); poly(c, [[-w * .5, h * .12], [-w * .16, -h * .3], [w * .16, -h * .3], [w * .5, h * .12], [w * .2, h * .06], [w * .1, h * .34], [-w * .1, h * .34], [-w * .2, h * .06]]); c.fill(); ink(c, 2.2);
      c.strokeStyle = col; c.lineWidth = 1.8; c.beginPath(); c.moveTo(-w * .46, h * .1); c.lineTo(-w * .16, -h * .24); c.moveTo(w * .46, h * .1); c.lineTo(w * .16, -h * .24); c.moveTo(-w * .1, h * .28); c.lineTo(w * .1, h * .28); c.stroke();
      c.fillStyle = 'rgba(255,255,255,.12)'; poly(c, [[-w * .16, -h * .3], [0, -h * .3], [-w * .1, h * .1], [-w * .4, h * .06]]); c.fill();
    },
    pod: function (c, w, h, col) { // one half of a pod ship, or a loose pod
      c.fillStyle = rad(c, -w * .12, -h * .2, 1, w * .62, [0, mix(col, '#ffffff', .7), .4, col, 1, mix(col, '#0c2a10', .7)]); ell(c, 0, 0, w * .46, h * .46); c.fill(); ink(c, 2.2);
      c.strokeStyle = 'rgba(12,50,20,.55)'; c.lineWidth = 1.6; ell(c, 0, 0, w * .2, h * .45); c.stroke(); c.fillStyle = '#7a4bd1'; [[-.27, -.05], [.27, .06], [-.14, .24], [.12, -.27]].forEach(function (p) { ell(c, p[0] * w, p[1] * h, w * .055, h * .055); c.fill(); ink(c, 1); });
    },
    freezer: function (c, w, h, col) { // a snow globe nobody asked for
      for (var i = 0; i < 9; i++) { var a = Math.PI + (i + .5) / 9 * Math.PI, x = Math.cos(a) * w * .4, s = 1 + (i % 2) * .5; c.fillStyle = lin(c, x, h * .1, x, -h * .5, [0, mix(col, '#2a6fa0', .4), 1, '#ffffff']); poly(c, [[x - 7, h * .06], [x + Math.cos(a) * 8, -h * .2 * s - h * .12], [x + 7, h * .06]]); c.fill(); ink(c, 1.4); }
      c.fillStyle = metal(c, h, mix(col, '#6c9ec4', .4)); ell(c, 0, h * .06, w * .5, h * .27); c.fill(); ink(c, 2.4);
      c.fillStyle = '#eefaff'; c.beginPath(); c.moveTo(-w * .48, h * .02); for (var k = 0; k <= 12; k++) { var xx = -w * .48 + k / 12 * w * .96; c.lineTo(xx, h * (.06 + (k % 2 ? .2 : .04))); } c.lineTo(w * .48, 0); c.quadraticCurveTo(0, -h * .28, -w * .48, h * .02); c.fill(); ink(c, 1.4);
      c.fillStyle = '#16344f'; ell(c, 0, h * .34, w * .13, h * .14); c.fill(); ink(c, 2); c.fillStyle = '#c8f4ff'; ell(c, 0, h * .36, w * .07, h * .07); c.fill();
    }
  };
  var SKIN = { scout: '#6fdc6b', cruiser: '#8fb8ff', mother: '#ff9ecb', abduct: '#ffb347', skimmer: '#ffd36e', splitter: '#c58bff', seed: '#c58bff', freezer: '#7fd8ff', cloak: '#ff6bd6', mirage: '#e8c08a' };

  function craft(c, u, tw, lk) {
    var w = u.w, h = u.h, k = u.k, col = u.c, dead = u.dead, thr = dead ? 0 : 1;
    if (thr) { oval(c, 0, h * .3, w * .7, h * .9, col, .5); }
    if (u.elite && thr) { c.save(); c.globalCompositeOperation = 'lighter'; oval(c, 0, 0, w * .8, h * 1.5, '#ffd250', .5); c.strokeStyle = 'rgba(255,225,130,.8)'; c.lineWidth = 2; for (var q = 0; q < 3; q++) { var qa = tw * 2.4 + q * TAU / 3; ell(c, 0, 0, w * .62, h * .72, .25, qa, qa + .7); c.stroke(); } c.restore(); }
    if (k === 'scout') { if (thr) jet(c, 0, h * .32, w * .2, 26, col, tw); if (!dead) { alien(c, 0, -h * .32, h * .4, SKIN.scout, lk, { eyes: 1 }); } glass0(); stamp(c, 'scout' + col, w * 1.4, h * 2.2, function (x) { BODY.scout(x, w, h, col); }); lamps(c, 7, w * .4, h * .13, h * .05, col, tw, 2.4, 2.1); }
    else if (k === 'cruiser' || k === 'mirage') { if (thr && k !== 'mirage') [-1, 1].forEach(function (d) { jet(c, d * w * .39, h * .44, w * .11, 24, '#7ec8ff', tw + d); }); if (!dead) { alien(c, -w * .1, -h * .32, h * .33, SKIN[k], lk, {}); alien(c, w * .1, -h * .3, h * .3, mix(SKIN[k], '#ffffff', .25), lk, {}); } dome(w * .46, h * .62, -h * .16); stamp(c, k + col, w * 1.3, h * 2, function (x) { BODY.cruiser(x, w, h, col); }); if (k !== 'mirage') lamps(c, 8, w * .33, h * .15, h * .07, col, tw, 1.8, 2.4); }
    else if (k === 'mother') { if (thr) for (var i = -2; i <= 2; i++) jet(c, i * w * .16, h * .46 - Math.abs(i) * 3, 12, 26, '#ff7ab8', tw + i); if (!dead) { alien(c, 0, -h * .46, h * .24, SKIN.mother, lk, { eyes: 3, brow: 1 }); } dome(w * .22, h * .42, -h * .28); stamp(c, 'mother' + col, w * 1.15, h * 2, function (x) { BODY.mother(x, w, h, col); }); lamps(c, 12, w * .45, h * .16, h * .14, col, tw, .9, 3); if (Math.floor(tw * 2) % 2) [-1, 1].forEach(function (d) { glow(c, d * w * .36, -h * .46, 9, '#ff4d6b', .9); }); }
    else if (k === 'abduct') { if (!dead) { alien(c, 0, -h * .36, h * .42, SKIN.abduct, lk, { brow: 1 }); } dome(w * .4, h * .72, -h * .2); stamp(c, 'abduct' + col, w * 1.3, h * 2.4, function (x) { BODY.abduct(x, w, h, col); }); if (thr) glow(c, 0, h * .44, 16, '#ffe9a0', .9); }
    else if (k === 'skimmer') { c.save(); if (u.vx < 0) c.scale(-1, 1); if (thr) { c.save(); c.rotate(Math.PI / 2); jet(c, h * .06, w * .42, h * .4, 40, '#7ec8ff', tw); c.restore(); } if (!dead) alien(c, w * .04, -h * .28, h * .36, SKIN.skimmer, lk && u.vx < 0 ? { x: -lk.x, y: lk.y, fear: lk.fear } : lk, { eyes: 1 }); c.save(); c.translate(w * .04, -h * .1); glass(c, w * .42, h * .66, col); c.restore(); stamp(c, 'skimmer' + col, w * 1.4, h * 2, function (x) { BODY.skimmer(x, w, h, col); }); c.restore(); }
    else if (k === 'cloak') { if (thr) [-1, 1].forEach(function (d) { jet(c, d * w * .06, h * .34, 6, 20, col, tw + d); }); stamp(c, 'cloak' + col, w * 1.2, h * 2, function (x) { BODY.cloak(x, w, h, col); }); c.save(); c.globalCompositeOperation = 'lighter'; c.fillStyle = lin(c, -w * .1, 0, w * .1, 0, [0, rgba(col, 0), .5, rgba(col, .95), 1, rgba(col, 0)]); ell(c, (lk ? lk.x : 0) * w * .05, -h * .12, w * .12, h * .07); c.fill(); c.restore(); }
    else if (k === 'splitter') { var wob = Math.sin(tw * 5 + u.t) * 2; [-1, 1].forEach(function (d) { c.save(); c.translate(d * w * .25, d * wob * .6); if (thr) jet(c, 0, h * .4, 10, 22, '#c58bff', tw + d); stamp(c, 'podb' + col, w * .62, h * 1.2, function (x) { BODY.pod(x, w * .55, h * 1.02, col); }); if (!dead) alien(c, 0, 0, h * .3, SKIN.splitter, lk, { eyes: d < 0 ? 1 : 2 }); c.restore(); }); c.fillStyle = '#5a6080'; rr(c, -6, -h * .3, 12, h * .6, 4); c.fill(); ink(c, 2); if (thr) glow(c, 0, 0, 12 + wob, '#fff3b0', .9); }
    else if (k === 'seed') { if (thr) jet(c, 0, h * .4, 8, 16, '#c58bff', tw); stamp(c, 'seed' + col, w * 1.1, h * 1.6, function (x) { BODY.pod(x, w * .8, h * 1.4, col); }); if (!dead) alien(c, 0, 0, h * .46, SKIN.seed, lk, { eyes: 1 }); }
    else if (k === 'freezer') { if (!dead) alien(c, 0, -h * .36, h * .36, SKIN.freezer, lk, { brow: 1 }); dome(w * .42, h * .72, -h * .14); stamp(c, 'freezer' + col, w * 1.3, h * 2.4, function (x) { BODY.freezer(x, w, h, col); }); if (thr) glow(c, 0, h * .36, 12 + (u.ray || 0) * 16, '#bff2ff', .7 + (u.ray || 0) * .3); }
    else { if (!dead) alien(c, 0, -h * .32, h * .36, SKIN.scout, lk, {}); dome(w * .4, h * .6, -h * .12); stamp(c, k + col, w * 1.4, h * 2.2, function (x) { BODY.scout(x, w, h, col); }); lamps(c, 7, w * .4, h * .13, h * .05, col, tw, 2.4, 2.2); }
    if (u.elite) { c.save(); c.translate(0, -h * .98); c.fillStyle = '#ffd75e'; poly(c, [[-11, 4], [-13, -7], [-6, -1], [0, -10], [6, -1], [13, -7], [11, 4]]); c.fill(); ink(c, 1.8); c.restore(); }
    if (u.hit > 0) { c.save(); c.globalCompositeOperation = 'lighter'; c.globalAlpha = Math.min(1, u.hit * 4) * .75; c.fillStyle = '#ffffff'; ell(c, 0, 0, w * .5, h * .5); c.fill(); c.restore(); }
    function dome(dw, dh, y) { c.save(); c.translate(0, y); glass(c, dw, dh, col); c.restore(); }
    function glass0() { dome(w * .46, h * .72, -h * .08); }
  }

  // ---------------------------------------------------------------- the nine bosses. hurt: 0 fresh, 1 nearly gone
  function crackle(c, w, h, hurt, tw, seed) {
    if (hurt < .34) return; var r = rng(seed); c.save(); c.lineCap = 'round';
    for (var i = 0; i < Math.floor(hurt * 6); i++) { var d = i % 2 ? 1 : -1, x = d * w * (.26 + r() * .1), y = h * (-.12 + r() * .16); c.beginPath(); c.moveTo(x, y); for (var j = 0; j < 3; j++) { x += d * (3 + r() * 7); y += j % 2 ? -4 - r() * 3 : 5 + r() * 5; c.lineTo(x, y); } c.strokeStyle = 'rgba(8,8,22,.9)'; c.lineWidth = 2.6; c.stroke(); c.strokeStyle = 'rgba(255,190,90,' + (.35 + .3 * Math.sin(tw * 8 + i)).toFixed(2) + ')'; c.lineWidth = 1; c.stroke(); }
    c.restore();
    if (hurt > .6) for (var k = 0; k < 3; k++) if (Math.sin(tw * 13 + k * 2.1) > .55) glow(c, (k - 1) * w * .32, h * (.1 - (k % 2) * .2), 22, '#ffb347', .95);
  }
  var BOSS = {
    links: function (c, w, h, u, tw, lk, hurt) { // a haggis with bagpipes for engines
      [-1, 0, 1].forEach(function (d) { c.save(); c.translate(d * w * .2, -h * .42); c.rotate(d * .32 + Math.sin(tw * 3 + d) * .05); c.fillStyle = '#3a2618'; rr(c, -5, -h * .62, 10, h * .7, 3); c.fill(); ink(c, 2); c.fillStyle = '#f2e2b8'; rr(c, -7, -h * .66, 14, 7, 2); c.fill(); ink(c, 1.6); rr(c, -6.5, -h * .3, 13, 5, 2); c.fill(); ink(c, 1.4); c.restore(); if (Math.sin(tw * 5 + d * 2) > .2) { c.save(); c.globalAlpha = .7; c.fillStyle = '#ffd36e'; c.font = '800 20px Poppins,system-ui'; c.fillText('\u266A', d * w * .3 + Math.sin(tw * 2) * 5, -h * 1.15 - ((tw * 22 + d * 9) % 24)); c.restore(); } });
      jet(c, -w * .24, h * .36, 26, 40, '#ff9f5a', tw); jet(c, w * .24, h * .36, 26, 40, '#ff9f5a', tw + 1);
      stamp(c, 'b-links', w * 1.2, h * 1.9, function (x) {
        x.fillStyle = rad(x, -w * .14, -h * .26, 4, w * .56, [0, '#e0a070', .45, '#a5663c', 1, '#4a2414']); x.beginPath(); x.moveTo(-w * .5, 0); x.bezierCurveTo(-w * .46, -h * .62, w * .46, -h * .62, w * .5, 0); x.bezierCurveTo(w * .44, h * .56, -w * .44, h * .56, -w * .5, 0); x.fill(); ink(x, 3);
        x.save(); x.clip(); x.fillStyle = '#b3262e'; x.fillRect(-w, -h * .02, w * 2, h * .3); x.fillStyle = 'rgba(16,60,40,.75)'; for (var i = -9; i < 10; i++) x.fillRect(i * 28, -h * .02, 9, h * .3); x.fillRect(-w, h * .08, w * 2, 8); x.fillStyle = 'rgba(255,220,110,.85)'; for (var j = -9; j < 10; j++) x.fillRect(j * 28 + 16, -h * .02, 2, h * .3); x.fillRect(-w, h * .2, w * 2, 2); x.restore();
        x.strokeStyle = INK; x.lineWidth = 2; x.beginPath(); x.moveTo(-w * .5, -h * .02); x.quadraticCurveTo(0, h * .02, w * .5, -h * .02); x.stroke();
        x.fillStyle = 'rgba(60,30,14,.4)'; var r = rng(4); for (var q = 0; q < 40; q++) { ell(x, (r() - .5) * w * .8, -h * .1 - r() * h * .28, 1.6, 1.2); x.fill(); }
        [-1, 1].forEach(function (d) { x.fillStyle = '#c98a5e'; x.beginPath(); x.moveTo(d * w * .47, -h * .06); x.quadraticCurveTo(d * w * .62, -h * .26, d * w * .58, h * .02); x.quadraticCurveTo(d * w * .54, h * .14, d * w * .47, h * .06); x.fill(); ink(x, 2.4); });
      });
      face(c, 0, -h * .2, h * .2, lk, hurt, '#fff'); lamps(c, 9, w * .42, h * .1, h * .3, '#ffd36e', tw, 1.2, 3.4);
    },
    desert: function (c, w, h, u, tw, lk, hurt) { // a gold scarab, sand pouring off it
      c.save(); c.globalCompositeOperation = 'lighter'; for (var s = 0; s < 6; s++) { c.fillStyle = 'rgba(255,205,120,' + (.12 + .05 * Math.sin(tw * 4 + s)) + ')'; ell(c, (s - 2.5) * w * .14, h * .5 + Math.sin(tw * 3 + s) * 6, 13, 34); c.fill(); } c.restore();
      [-1, 1].forEach(function (d) { for (var i = 0; i < 3; i++) { c.save(); c.translate(d * w * (.3 + i * .05), h * (.02 + i * .1)); c.rotate(d * (.3 + i * .45 + Math.sin(tw * 9 + i) * .12)); c.strokeStyle = INK; c.lineWidth = 9; c.lineCap = 'round'; c.beginPath(); c.moveTo(0, 0); c.lineTo(d * 30, -6); c.lineTo(d * 44, 14); c.stroke(); c.strokeStyle = '#c98a1e'; c.lineWidth = 5; c.stroke(); c.restore(); } c.save(); c.globalAlpha *= .55; c.translate(d * w * .2, -h * .3); c.rotate(d * (.35 + Math.sin(tw * 34) * .16)); c.fillStyle = lin(c, 0, 0, d * w * .5, 0, [0, 'rgba(120,230,220,.9)', 1, 'rgba(255,240,200,.35)']); ell(c, d * w * .24, -h * .16, w * .27, h * .17, d * -.2); c.fill(); ink(c, 1.4); c.restore(); });
      stamp(c, 'b-desert', w * 1.1, h * 1.8, function (x) {
        [-1, 1].forEach(function (d) { x.fillStyle = lin(x, 0, -h * .5, d * w * .4, h * .5, [0, '#fff0b0', .35, '#f2b52e', 1, '#7a4a0c']); x.beginPath(); x.moveTo(0, -h * .42); x.bezierCurveTo(d * w * .5, -h * .52, d * w * .46, h * .46, 0, h * .46); x.closePath(); x.fill(); ink(x, 2.8); x.strokeStyle = 'rgba(90,50,8,.5)'; x.lineWidth = 2; for (var i = 1; i < 4; i++) { x.beginPath(); x.moveTo(d * 4, -h * .36 + i * 8); x.quadraticCurveTo(d * w * .1 * i, 0, d * 4, h * .4 - i * 4); x.stroke(); } });
        x.fillStyle = '#1b8f86'; x.beginPath(); x.moveTo(-w * .27, -h * .22); x.quadraticCurveTo(0, -h * .7, w * .27, -h * .22); x.quadraticCurveTo(0, -h * .06, -w * .27, -h * .22); x.fill(); ink(x, 2.6);
        x.fillStyle = '#f2b52e'; [-1, 1].forEach(function (d) { poly(x, [[d * w * .06, -h * .5], [d * w * .16, -h * .8], [d * w * .15, -h * .44]]); x.fill(); ink(x, 2); });
      });
      eye(c, 0, -h * .27, h * .17, lk, '#ff5a3c', tw); if (hurt < 1) lamps(c, 6, w * .3, h * .1, h * .2, '#7ef0e0', tw, .8, 3);
    },
    alps: function (c, w, h, u, tw, lk, hurt) { // a flying mountain hut with a cowbell
      jet(c, -w * .28, h * .4, 24, 36, '#bfe6ff', tw); jet(c, w * .28, h * .4, 24, 36, '#bfe6ff', tw + 1); jet(c, 0, h * .46, 30, 42, '#bfe6ff', tw + 2);
      stamp(c, 'b-alps', w * 1.2, h * 2.5, function (x) {
        x.fillStyle = lin(x, 0, 0, 0, h * .5, [0, '#7a8296', 1, '#2b3044']); poly(x, [[-w * .5, h * .06], [w * .5, h * .06], [w * .34, h * .34], [w * .16, h * .3], [w * .04, h * .5], [-w * .14, h * .32], [-w * .32, h * .4]]); x.fill(); ink(x, 2.8);
        x.fillStyle = lin(x, 0, -h * .5, 0, h * .1, [0, '#b3713c', 1, '#6b3a1c']); x.fillRect(-w * .3, -h * .42, w * .6, h * .5); x.strokeStyle = 'rgba(40,18,6,.45)'; x.lineWidth = 1.5; for (var i = 1; i < 6; i++) { x.beginPath(); x.moveTo(-w * .3, -h * .42 + i * h * .083); x.lineTo(w * .3, -h * .42 + i * h * .083); x.stroke(); } x.beginPath(); x.rect(-w * .3, -h * .42, w * .6, h * .5); ink(x, 2.6);
        x.fillStyle = '#8f2f2a'; poly(x, [[-w * .42, -h * .34], [0, -h * 1], [w * .42, -h * .34]]); x.fill(); ink(x, 2.8);
        x.fillStyle = '#f4faff'; x.beginPath(); x.moveTo(-w * .44, -h * .32); x.lineTo(0, -h * 1.06); x.lineTo(w * .44, -h * .32); for (var k = 0; k < 9; k++) x.quadraticCurveTo(w * .44 - (k + .5) * w * .098, -h * (.5 + (k % 2) * .1 + (.45 - Math.abs(k - 4) * .1)), w * .44 - (k + 1) * w * .098, -h * (.44 + (.42 - Math.abs(k + .5 - 4) * .1))); x.closePath(); x.fill(); ink(x, 2);
        x.fillStyle = '#eef6ff'; x.beginPath(); x.moveTo(-w * .52, h * .08); x.quadraticCurveTo(-w * .4, -h * .1, -w * .3, h * .04); x.quadraticCurveTo(0, -h * .02, w * .3, h * .04); x.quadraticCurveTo(w * .4, -h * .1, w * .52, h * .08); x.quadraticCurveTo(0, h * .2, -w * .52, h * .08); x.fill(); ink(x, 2);
      });
      [-1, 1].forEach(function (d) { c.fillStyle = '#ffe9a0'; rr(c, d * w * .2 - 9, -h * .32, 18, h * .22, 2); c.fill(); ink(c, 2); glow(c, d * w * .2, -h * .22, 20, '#ffd36e', .35); });
      face(c, 0, -h * .2, h * .17, lk, hurt, '#fff'); c.save(); c.translate(0, h * .44); c.rotate(Math.sin(tw * 4) * .3); c.fillStyle = '#f2b52e'; poly(c, [[-7, 2], [7, 2], [12, 22], [-12, 22]]); c.fill(); ink(c, 2.2); c.fillStyle = INK; ell(c, 0, 24, 4, 4); c.fill(); c.restore();
    },
    cliffs: function (c, w, h, u, tw, lk, hurt) { // tentacles, and a hat it stole
      for (var i = 0; i < 7; i++) { var x0 = (i - 3) * w * .12, ph = tw * 2.4 + i * .9, l = h * (.72 + .12 * (i % 3)); c.save(); c.lineCap = 'round'; for (var pass = 0; pass < 2; pass++) { for (var s = 0; s < 9; s++) { var a = s / 9, b = (s + 1) / 9, f = function (t) { return [x0 * (1 + t * .5) + Math.sin(ph + t * 4) * 15 * t, h * .14 + t * l]; }, p = f(a), q = f(b); c.strokeStyle = pass ? mix('#2fae8e', '#c8ffe8', (i % 2) * .15) : INK; c.lineWidth = (13 - a * 9) + (pass ? 0 : 4); c.beginPath(); c.moveTo(p[0], p[1]); c.lineTo(q[0], q[1]); c.stroke(); if (pass && s % 2) { c.fillStyle = '#ffd6e8'; ell(c, p[0] + 2, p[1], 2.4 - a, 2.4 - a); c.fill(); } } } c.restore(); }
      stamp(c, 'b-cliffs', w * 1.1, h * 2.2, function (x) {
        x.fillStyle = rad(x, -w * .1, -h * .5, 4, w * .5, [0, '#d8fff0', .4, '#4fc9a4', 1, '#0f5a4c']); x.beginPath(); x.moveTo(-w * .42, h * .2); x.bezierCurveTo(-w * .52, -h * 1, w * .52, -h * 1, w * .42, h * .2); x.quadraticCurveTo(0, h * .42, -w * .42, h * .2); x.fill(); ink(x, 3);
        x.fillStyle = 'rgba(10,80,66,.35)'; [[-.28, -.3, 9], [.3, -.22, 11], [.2, -.46, 6], [-.18, -.52, 5], [-.33, -.06, 6]].forEach(function (p) { ell(x, p[0] * w, p[1] * h, p[2], p[2] * .8); x.fill(); });
        x.fillStyle = metal(x, h * .5, '#8c92b0'); ell(x, 0, h * .14, w * .48, h * .16); x.fill(); ink(x, 2.6); shine(x, w * .9, h * .12, h * .12);
      });
      c.save(); c.translate(w * .06, -h * .72); c.rotate(.18); c.fillStyle = '#16325c'; c.beginPath(); c.arc(0, 0, 22, Math.PI, 0); c.closePath(); c.fill(); ink(c, 2.4); c.fillStyle = '#f2c230'; c.fillRect(-22, -5, 44, 5); c.fillStyle = '#10264a'; ell(c, 4, 1, 29, 5); c.fill(); ink(c, 2); c.restore();
      [-1, 1].forEach(function (d) { eye(c, d * w * .15, -h * .2, h * .17, lk, '#ffd36e', tw); }); mouth(c, 0, h * .02, 22, hurt); lamps(c, 10, w * .43, h * .1, h * .17, '#7ee2c0', tw, 1, 3);
    },
    city: function (c, w, h, u, tw, lk, hurt) { // a neon gyroscope
      var cols = ['#ff4dd2', '#38e8ff', '#ffe14d']; c.save(); c.lineCap = 'round';
      for (var i = 0; i < 3; i++) { var a = tw * (1.1 + i * .45) * (i % 2 ? -1 : 1), rx = w * (.5 - i * .07), ry = Math.max(6, Math.abs(Math.sin(a)) * h * .62); c.strokeStyle = INK; c.lineWidth = 13; ell(c, 0, 0, rx, ry, i * .5 - .5); c.stroke(); c.strokeStyle = '#3a3560'; c.lineWidth = 9; c.stroke(); c.globalCompositeOperation = 'lighter'; c.strokeStyle = cols[i]; c.lineWidth = 3.4; c.stroke(); c.globalAlpha = .3 * (u.alpha || 1); c.lineWidth = 11; c.stroke(); c.globalAlpha = u.dead ? 1 : (u.alpha || 1); c.globalCompositeOperation = 'source-over'; } c.restore();
      stamp(c, 'b-city', h * 1.6, h * 1.6, function (x) { x.fillStyle = rad(x, -h * .14, -h * .18, 3, h * .56, [0, '#cfd2ff', .4, '#5a4f9a', 1, '#17123a']); ell(x, 0, 0, h * .5, h * .5); x.fill(); ink(x, 3); x.fillStyle = '#0a0820'; rr(x, -h * .38, -h * .15, h * .76, h * .28, 9); x.fill(); ink(x, 2); });
      c.save(); c.globalCompositeOperation = 'lighter'; var ex = Math.sin(tw * 3) * h * .22; c.fillStyle = rad(c, ex, 0, 0, h * .24, [0, '#ffffff', .3, hurt > .6 ? '#ff5a5a' : '#ff4dd2', 1, 'rgba(255,77,210,0)']); ell(c, ex, 0, h * .24, h * .11); c.fill(); c.restore();
      glow(c, 0, 0, h * .9, '#ff4dd2', .16); jet(c, 0, h * .48, 26, 40, '#38e8ff', tw);
    },
    jungle: function (c, w, h, u, tw, lk, hurt) { // a very hungry flower
      for (var v = 0; v < 6; v++) { c.save(); c.lineCap = 'round'; var d = v < 3 ? -1 : 1, n = v % 3, bx = d * w * (.16 + n * .1), ph = tw * 1.8 + v; c.beginPath(); c.moveTo(bx, h * .2); c.quadraticCurveTo(bx + d * 26 + Math.sin(ph) * 12, h * .6, bx + d * 8 + Math.cos(ph) * 16, h * (.9 + n * .1)); c.strokeStyle = INK; c.lineWidth = 9; c.stroke(); c.strokeStyle = '#3f9a3a'; c.lineWidth = 5; c.stroke(); c.fillStyle = '#6fd05a'; c.save(); c.translate(bx + d * 8 + Math.cos(ph) * 16, h * (.9 + n * .1)); c.rotate(Math.sin(ph) * .5); c.beginPath(); c.moveTo(0, -4); c.quadraticCurveTo(12, 6, 0, 22); c.quadraticCurveTo(-12, 6, 0, -4); c.fill(); ink(c, 2); c.restore(); c.restore(); }
      for (var p = 0; p < 9; p++) { c.save(); c.rotate((p - 4) * .36 + Math.sin(tw * 1.5 + p) * .03); c.fillStyle = lin(c, 0, 0, 0, -h * 1.05, [0, '#7a1f5a', .5, '#e0489a', 1, '#ffc2e2']); c.beginPath(); c.moveTo(-15, -h * .1); c.quadraticCurveTo(-30, -h * .75, 0, -h * .98); c.quadraticCurveTo(30, -h * .75, 15, -h * .1); c.fill(); ink(c, 2.4); c.restore(); }
      stamp(c, 'b-jungle', w * 1.1, h * 1.6, function (x) { x.fillStyle = rad(x, -w * .1, -h * .1, 4, w * .46, [0, '#d6ff9a', .45, '#5fb83c', 1, '#1a4a18']); ell(x, 0, h * .06, w * .42, h * .38); x.fill(); ink(x, 3); x.fillStyle = 'rgba(20,70,20,.4)'; [[-.3, .1], [.28, .16], [-.1, .28], [.12, .3], [.34, -.02]].forEach(function (q) { ell(x, q[0] * w, q[1] * h, 7, 5); x.fill(); }); });
      var open = .5 + .5 * Math.sin(tw * 3); c.fillStyle = '#5a0f36'; ell(c, 0, h * .12, w * .25, h * (.1 + .12 * open)); c.fill(); ink(c, 2.6); c.fillStyle = '#fffbe6'; for (var t = -4; t <= 4; t++) { var yy = Math.sqrt(1 - Math.pow(t / 5, 2)) * h * (.1 + .12 * open); poly(c, [[t * w * .05 - 6, h * .12 - yy], [t * w * .05 + 6, h * .12 - yy], [t * w * .05, h * .12 - yy + 11]]); c.fill(); poly(c, [[t * w * .05 - 5, h * .12 + yy], [t * w * .05 + 5, h * .12 + yy], [t * w * .05, h * .12 + yy - 9]]); c.fill(); }
      [-1, 1].forEach(function (d2) { eye(c, d2 * w * .16, -h * .16, h * .13, lk, '#ffe14d', tw); });
    },
    volcano: function (c, w, h, u, tw, lk, hurt) { // a lump of angry lava
      oval(c, 0, 0, w * .8, h * 1.3, '#ff6e28', .7);
      [-1, 0, 1].forEach(function (d) { jet(c, d * w * .26, h * .36, 34, 46, '#ff6b1a', tw + d); });
      stamp(c, 'b-volcano', w * 1.2, h * 2.1, function (x) {
        var pts = [], r = rng(12); for (var i = 0; i < 20; i++) { var a = i / 20 * TAU, k = .96 + r() * .08; pts.push([Math.cos(a) * w * .5 * k, Math.sin(a) * h * .6 * k]); }
        x.fillStyle = rad(x, -w * .12, -h * .3, 6, w * .6, [0, '#7a4a3c', .5, '#3c1c18', 1, '#140808']); poly(x, pts); x.fill(); ink(x, 3.2);
        x.save(); x.clip(); x.lineCap = 'round'; for (var pass = 0; pass < 2; pass++) { var q = rng(31); x.strokeStyle = pass ? '#ffd36e' : '#ff5a1a'; x.lineWidth = pass ? 2 : 6; for (var j = 0; j < 9; j++) { var px = (q() - .5) * w * .9, py = (q() - .5) * h; x.beginPath(); x.moveTo(px, py); for (var s = 0; s < 4; s++) { px += (q() - .5) * 44; py += (q() - .3) * 20; x.lineTo(px, py); } x.stroke(); } } x.restore();
        x.fillStyle = '#4a2620'; [-1, 1].forEach(function (d) { x.beginPath(); x.moveTo(d * w * .24, -h * .5); x.quadraticCurveTo(d * w * .44, -h * .62, d * w * .4, -h * 1); x.quadraticCurveTo(d * w * .3, -h * .8, d * w * .12, -h * .56); x.closePath(); x.fill(); ink(x, 2.6); });
      });
      [-1, 1].forEach(function (d) { c.save(); c.globalCompositeOperation = 'lighter'; c.fillStyle = rad(c, d * w * .15, -h * .16, 0, 22, [0, '#ffffff', .35, '#ffd36e', 1, 'rgba(255,90,20,0)']); ell(c, d * w * .15, -h * .16, 22, 15, d * .3); c.fill(); c.restore(); c.strokeStyle = INK; c.lineWidth = 6; c.lineCap = 'round'; c.beginPath(); c.moveTo(d * w * .26, -h * .4); c.lineTo(d * w * .07, -h * .24); c.stroke(); });
      var o = .6 + .4 * Math.sin(tw * 4); c.fillStyle = lin(c, 0, 0, 0, h * .4, [0, '#ff5a1a', 1, '#ffe08a']); c.beginPath(); c.moveTo(-w * .24, h * .08); for (var z = 0; z <= 10; z++) c.lineTo(-w * .24 + z * w * .048, h * (z % 2 ? .18 : .08)); c.lineTo(w * .2, h * (.2 + .2 * o)); for (var z2 = 0; z2 <= 8; z2++) c.lineTo(w * .2 - z2 * w * .05, h * ((z2 % 2 ? .14 : .24) + .18 * o)); c.closePath(); c.fill(); ink(c, 2.6);
    },
    arctic: function (c, w, h, u, tw, lk, hurt) { // a gate of ice with something looking through it
      c.save(); c.globalCompositeOperation = 'lighter'; c.fillStyle = rad(c, 0, 0, 2, h * .56, [0, 'rgba(255,255,255,.95)', .35, 'rgba(120,220,255,.75)', 1, 'rgba(60,120,255,.12)']); ell(c, 0, 0, w * .3, h * .56); c.fill(); c.strokeStyle = 'rgba(220,250,255,.6)'; c.lineWidth = 2; for (var s = 0; s < 4; s++) { var k = ((tw * .5 + s / 4) % 1); ell(c, 0, 0, w * .3 * k, h * .56 * k, tw); c.globalAlpha = (1 - k) * (u.alpha || 1); c.stroke(); } c.restore();
      eye(c, 0, 0, h * .24, lk, '#1e6fd0', tw);
      stamp(c, 'b-arctic', w * 1.35, h * 2.5, function (x) {
        for (var i = 0; i < 18; i++) { var a = i / 18 * TAU, rx = w * .4, ry = h * .72, l = 24 + (i % 3) * 12, px = Math.cos(a) * rx, py = Math.sin(a) * ry; x.save(); x.translate(px, py); x.rotate(Math.atan2(Math.sin(a) * rx, Math.cos(a) * ry) + Math.PI / 2); x.fillStyle = lin(x, -12, 0, 12, -l, [0, '#4f9fd6', .5, '#c8f0ff', 1, '#ffffff']); poly(x, [[-13, 10], [-9, -l * .5], [0, -l], [9, -l * .5], [13, 10], [0, 16]]); x.fill(); ink(x, 2.2); x.strokeStyle = 'rgba(255,255,255,.8)'; x.lineWidth = 1.5; x.beginPath(); x.moveTo(0, -l + 4); x.lineTo(-3, 8); x.stroke(); x.restore(); }
        x.strokeStyle = 'rgba(20,60,100,.6)'; x.lineWidth = 3; ell(x, 0, 0, w * .31, h * .57); x.stroke();
      });
      lamps(c, 10, w * .4, h * .7, 0, '#d6f3ff', tw, .7, 3); jet(c, -w * .3, h * .55, 16, 30, '#8fe3ff', tw); jet(c, w * .3, h * .55, 16, 30, '#8fe3ff', tw + 1);
    },
    moon: function (c, w, h, u, tw, lk, hurt) { // the Overlord, in golf shoes for all we know
      [-2, -1, 0, 1, 2].forEach(function (d) { jet(c, d * w * .17, h * .46 - Math.abs(d) * 5, 22, 50, '#ff4d6b', tw + d); });
      if (!u.dead) { alien(c, 0, -h * .52, h * .38, '#8bdc6a', lk, { eyes: 3, brow: hurt < .7 }); c.save(); c.translate(0, -h * .88); c.fillStyle = '#f2f2f2'; c.beginPath(); c.arc(0, 0, 22, Math.PI, 0); c.closePath(); c.fill(); ink(c, 2.4); c.fillStyle = '#c8323a'; c.fillRect(-22, -5, 44, 5); c.fillStyle = '#f2f2f2'; c.beginPath(); c.moveTo(12, -2); c.quadraticCurveTo(40, -4, 44, 4); c.lineTo(12, 4); c.closePath(); c.fill(); ink(c, 2.2); c.restore(); }
      c.save(); c.translate(0, -h * .2); glass(c, w * .36, h * .98, '#ff4d6b'); c.restore();
      stamp(c, 'b-moon', w * 1.2, h * 2, function (x) {
        [-1, 1].forEach(function (d) { x.fillStyle = lin(x, d * w * .2, 0, d * w * .56, 0, [0, '#8a1f38', 1, '#2a0a18']); poly(x, [[d * w * .3, -h * .06], [d * w * .56, -h * .62], [d * w * .52, h * .1], [d * w * .34, h * .22]]); x.fill(); ink(x, 2.8); x.fillStyle = '#ffd75e'; poly(x, [[d * w * .56, -h * .62], [d * w * .545, -h * .4], [d * w * .5, -h * .47]]); x.fill(); ink(x, 1.6); });
        for (var i = -2; i <= 2; i++) { x.fillStyle = metal(x, h * .6, '#3b3558'); rr(x, i * w * .17 - 13, h * .12, 26, h * .36 - Math.abs(i) * 5, 6); x.fill(); ink(x, 2.4); }
        x.fillStyle = metal(x, h, '#8c4a62'); ell(x, 0, h * .08, w * .5, h * .3); x.fill(); ink(x, 3); x.fillStyle = metal(x, h, '#c98aa0'); ell(x, 0, -h * .08, w * .37, h * .2); x.fill(); ink(x, 2.6);
        x.fillStyle = '#ffd75e'; x.beginPath(); x.moveTo(-w * .46, h * .12); x.quadraticCurveTo(0, h * .5, w * .46, h * .12); x.quadraticCurveTo(0, h * .38, -w * .46, h * .12); x.fill(); ink(x, 1.6); rivets(x, w * .8, h * .16, h * .06, 20); shine(x, w * .96, h * .24, h * .06);
      });
      lamps(c, 14, w * .45, h * .18, h * .12, '#ff4d6b', tw, 1.1, 3.8);
    }
  };
  function face(c, x, y, r, lk, hurt, white) { [-1, 1].forEach(function (d) { c.fillStyle = white; ell(c, x + d * r * 1.25, y, r * .85, r); c.fill(); ink(c, 2.2); c.fillStyle = INK; ell(c, x + d * r * 1.25 + (lk ? lk.x : 0) * r * .36, y + (lk ? lk.y : 0) * r * .4, r * .4, r * .46); c.fill(); c.fillStyle = '#fff'; ell(c, x + d * r * 1.25 - r * .1, y - r * .2, r * .13, r * .13); c.fill(); c.strokeStyle = INK; c.lineWidth = r * .32; c.lineCap = 'round'; c.beginPath(); c.moveTo(x + d * r * 2.2, y - r * (hurt > .6 ? .7 : 1.25)); c.lineTo(x + d * r * .5, y - r * (hurt > .6 ? 1.2 : .8)); c.stroke(); }); mouth(c, x, y + r * 1.45, r * 1.1, hurt); }
  function mouth(c, x, y, r, hurt) { c.fillStyle = '#4a1024'; c.beginPath(); if (hurt > .6) { c.ellipse(x, y + r * .1, r * .4, r * .42, 0, 0, TAU); } else { c.moveTo(x - r, y); c.quadraticCurveTo(x, y + r * .9, x + r, y); c.closePath(); } c.fill(); ink(c, 2.2); if (hurt <= .6) { c.fillStyle = '#fff'; poly(c, [[x - r * .6, y + 1], [x - r * .3, y + 1], [x - r * .45, y + r * .35]]); c.fill(); poly(c, [[x + r * .6, y + 1], [x + r * .3, y + 1], [x + r * .45, y + r * .35]]); c.fill(); } }
  function eye(c, x, y, r, lk, iris, tw) { c.fillStyle = rad(c, x - r * .2, y - r * .3, 1, r * 1.1, [0, '#ffffff', .8, '#dfe6f4', 1, '#9aa6c4']); ell(c, x, y, r, r); c.fill(); ink(c, 2.6); var ex = x + (lk ? lk.x : 0) * r * .34, ey = y + (lk ? lk.y : 0) * r * .34; c.fillStyle = rad(c, ex, ey, 0, r * .62, [0, mix(iris, '#ffffff', .5), .6, iris, 1, mix(iris, '#000000', .5)]); ell(c, ex, ey, r * .6, r * .6); c.fill(); c.fillStyle = INK; ell(c, ex, ey, r * (.2 + .05 * Math.sin(tw * 3)), r * .36); c.fill(); c.fillStyle = '#fff'; ell(c, ex - r * .2, ey - r * .22, r * .12, r * .12); c.fill(); }
  function boss(c, id, u, tw, lk) {
    var w = u.w, h = u.h, hurt = 1 - Math.max(0, u.hp) / u.max; c.save();
    if (hurt > .6 && !u.dead) c.translate(Math.sin(tw * 40) * 1.6, 0);
    (BOSS[id] || BOSS.links)(c, w, h, u, tw, lk, hurt); crackle(c, w, h, hurt, tw, 9 + id.length);
    if (u.hit > 0) { c.globalCompositeOperation = 'lighter'; c.globalAlpha = Math.min(1, u.hit * 4) * .5; c.fillStyle = '#ffffff'; ell(c, 0, 0, w * .46, h * .55); c.fill(); }
    c.restore();
  }

  // ---------------------------------------------------------------- a course, in layers that slide a little against each other
  function canvas(w, h, d) { var c = document.createElement('canvas'); c.width = Math.round(w * d); c.height = Math.round(h * d); var x = c.getContext('2d'); x.scale(d, d); return { cv: c, x: x, w: w, h: h }; }
  function ridge(x, W, y0, f, col, H, top) { x.fillStyle = typeof col === 'string' ? col : lin(x, 0, top || y0 - 60, 0, H, col); x.beginPath(); x.moveTo(-30, H); for (var i = -30; i <= W + 30; i += 6) x.lineTo(i, y0 + f(i)); x.lineTo(W + 30, H); x.closePath(); x.fill(); }
  function wave(a, f, p, a2, f2) { return function (x) { return Math.sin(x / f + p) * a + Math.sin(x / f2 + p * 2) * a2; }; }
  function pine(x, px, py, h, col, snow) { x.fillStyle = mix(col, '#1a0e06', .5); x.fillRect(px - h * .035, py - h * .12, h * .07, h * .14); for (var i = 0; i < 4; i++) { var y = py - h * .1 - i * h * .2, w = h * (.27 - i * .052); x.fillStyle = lin(x, px - w, 0, px + w, 0, [0, mix(col, '#ffffff', .1), .5, col, 1, mix(col, '#000010', .4)]); poly(x, [[px - w, y], [px, y - h * .36], [px + w, y], [px + w * .3, y - h * .04], [px - w * .3, y - h * .04]]); x.fill(); if (snow) { x.fillStyle = 'rgba(240,248,255,.85)'; poly(x, [[px - w * .55, y - h * .15], [px, y - h * .36], [px + w * .4, y - h * .2], [px, y - h * .2]]); x.fill(); } } }
  function mountain(x, px, py, w, h, dark, light, snow) { x.fillStyle = dark; poly(x, [[px - w / 2, py], [px, py - h], [px + w / 2, py]]); x.fill(); x.fillStyle = light; poly(x, [[px - w / 2, py], [px, py - h], [px - w * .04, py - h * .52], [px + w * .03, py - h * .3], [px - w * .06, py]]); x.fill(); if (snow) { x.fillStyle = 'rgba(248,252,255,.95)'; poly(x, [[px, py - h], [px - w * .15, py - h * .7], [px - w * .08, py - h * .74], [px - w * .03, py - h * .62], [px + w * .04, py - h * .73], [px + w * .09, py - h * .66], [px + w * .16, py - h * .68]]); x.fill(); x.fillStyle = 'rgba(120,150,200,.5)'; poly(x, [[px, py - h], [px + w * .04, py - h * .73], [px + w * .09, py - h * .66], [px + w * .16, py - h * .68]]); x.fill(); } }
  function stars(x, W, r, n, a) { for (var i = 0; i < n; i++) { var s = r(), px = r() * W, py = r() * 520; x.globalAlpha = a * (.35 + r() * .65); x.fillStyle = s < .12 ? '#ffd9b0' : s < .24 ? '#b0d0ff' : '#ffffff'; ell(x, px, py, .5 + s * s * 1.5, .5 + s * s * 1.5); x.fill(); if (s > .97) { x.globalAlpha = a * .5; x.fillRect(px - 6, py - .4, 12, .8); x.fillRect(px - .4, py - 6, .8, 12); } } x.globalAlpha = 1; }
  function nebula(x, r, cols, n) { x.save(); x.globalCompositeOperation = 'lighter'; for (var i = 0; i < n; i++) { var px = r() * 560, py = 40 + r() * 340, q = 110 + r() * 150; x.fillStyle = rad(x, px, py, 0, q, [0, rgba(cols[i % cols.length], .09 + r() * .05), .5, rgba(cols[i % cols.length], .035), 1, rgba(cols[i % cols.length], 0)]); ell(x, px, py, q * 1.5, q); x.fill(); } x.restore(); }
  function moonAt(x, px, py, r, tint) { x.fillStyle = rad(x, px, py, r * .6, r * 5, [0, rgba(tint, .4), .3, rgba(tint, .12), 1, rgba(tint, 0)]); ell(x, px, py, r * 5, r * 5); x.fill(); x.fillStyle = rad(x, px - r * .35, py - r * .35, r * .1, r * 1.35, [0, '#ffffff', .6, mix(tint, '#ffffff', .4), 1, mix(tint, '#404060', .5)]); ell(x, px, py, r, r); x.fill(); x.fillStyle = 'rgba(120,110,90,.22)'; [[-.35, -.25, .2], [.3, .15, .15], [-.1, .4, .12], [.35, -.35, .1], [-.5, .2, .09]].forEach(function (c) { ell(x, px + c[0] * r, py + c[1] * r, c[2] * r, c[2] * r); x.fill(); }); }
  function sunAt(x, px, py, r, col) { x.save(); x.globalCompositeOperation = 'lighter'; x.fillStyle = rad(x, px, py, r * .4, r * 7, [0, rgba(col, .75), .25, rgba(col, .28), 1, rgba(col, 0)]); x.fillRect(px - r * 7, py - r * 7, r * 14, r * 14); x.restore(); x.fillStyle = rad(x, px, py, 0, r, [0, '#fff8e0', .7, mix(col, '#fff2c0', .5), 1, col]); ell(x, px, py, r, r); x.fill(); }
  var SCENE = {
    links: { sky: ['#071030', '#1b2a62', '#5a4c86', '#c98a8e'], ground: ['#3f8a4c', '#1d5230', '#0c2a18'], light: '#ffe0b0',
      far: function (x, W, r) { ridge(x, W, 604, wave(12, 80, 1, 5, 31), [0, '#4a4a78', 1, '#2b3058'], 720); x.fillStyle = lin(x, 0, 628, 0, 690, [0, '#5d6ea6', .3, '#3c4d86', 1, '#1f2c56']); x.fillRect(-30, 630, W + 60, 70); x.fillStyle = 'rgba(255,214,190,.45)'; for (var i = 0; i < 46; i++) { var y = 634 + r() * 48; x.fillRect(r() * W, y, 6 + r() * 26 * (y - 620) / 60, 1.4); } },
      near: function (x, W, r) { ridge(x, W, 668, function (i) { return (i < 210 ? -44 * Math.exp(-Math.pow((i - 78) / 92, 2)) : 0) + Math.sin(i / 40) * 4 + 8; }, [0, '#2f4a44', 1, '#142a24'], 760, 610); x.fillStyle = lin(x, 60, 0, 104, 0, [0, '#ffffff', .4, '#e6e2da', 1, '#8a8798']); poly(x, [[64, 636], [72, 528], [96, 528], [104, 636]]); x.fill(); x.fillStyle = '#c8323a'; [[548, 566], [588, 606]].forEach(function (b) { var t = (b[0] - 528) / 108, u = (b[1] - 528) / 108; poly(x, [[72 - 8 * t, b[0]], [96 + 8 * t, b[0]], [96 + 8 * u, b[1]], [72 - 8 * u, b[1]]]); x.fill(); }); x.fillStyle = 'rgba(10,14,40,.28)'; poly(x, [[88, 528], [96, 528], [104, 636], [90, 636]]); x.fill(); x.fillStyle = '#2a2f4a'; x.fillRect(68, 522, 32, 6); x.fillStyle = '#ffe9a0'; x.fillRect(74, 506, 20, 16); x.fillStyle = '#c8323a'; poly(x, [[70, 506], [84, 492], [98, 506]]); x.fill(); x.fillStyle = '#efe9dc'; x.fillRect(112, 614, 40, 22); x.fillStyle = '#6b3a34'; poly(x, [[107, 616], [132, 600], [157, 616]]); x.fill(); x.fillStyle = '#ffd98a'; x.fillRect(120, 621, 7, 8); x.fillRect(136, 621, 7, 8); gorse(x, r, W, '#3a5a36', '#f2c230'); } },
    desert: { sky: ['#160c34', '#5a2458', '#d0604e', '#ffc27a'], ground: ['#5fa04c', '#2e6636', '#163a1e'], light: '#ffd0a0', sun: [402, 590, 40, '#ff9a4a'],
      far: function (x, W, r) { [[70, 150, 120, 78], [250, 110, 96, 52], [470, 170, 150, 104]].forEach(function (m) { x.fillStyle = lin(x, m[0] - m[1] / 2, 0, m[0] + m[1] / 2, 0, [0, '#c0604e', .5, '#97424a', 1, '#5a2444']); poly(x, [[m[0] - m[1] / 2, 690], [m[0] - m[2] / 2 + 6, 690 - m[3]], [m[0] - m[2] / 2 + 14, 684 - m[3]], [m[0] + m[2] / 2 - 10, 684 - m[3]], [m[0] + m[2] / 2, 692 - m[3]], [m[0] + m[1] / 2 + 8, 690]]); x.fill(); x.fillStyle = 'rgba(255,190,140,.16)'; for (var i = 1; i < 5; i++) x.fillRect(m[0] - m[2] / 2 + 4, 690 - m[3] + i * m[3] / 5.4, m[2] - 8, 3); }); ridge(x, W, 676, wave(9, 70, 2, 4, 23), [0, '#a04c46', 1, '#5a2838'], 760); },
      near: function (x, W, r) { ridge(x, W, 684, wave(7, 60, 0, 3, 19), [0, '#8a4a34', 1, '#4a2420'], 760); [[36, 92], [150, 58], [214, 40], [330, 48], [508, 96]].forEach(function (c) { cactus(x, c[0], 694, c[1]); }); } },
    alps: { sky: ['#040f2a', '#123a72', '#4f86c4', '#cfe6f6'], ground: ['#4aa060', '#1f6a40', '#0e3a24'], light: '#e6f4ff',
      far: function (x, W) { [[30, 260, 190], [500, 280, 210], [150, 240, 150], [390, 250, 170]].forEach(function (m) { mountain(x, m[0], 690, m[1], m[2], '#3a5a8e', '#6f98c8', 1); }); mountain(x, 268, 696, 300, 270, '#2c4a80', '#7aa6d6', 1); x.fillStyle = lin(x, 0, 600, 0, 700, [0, 'rgba(207,230,246,0)', 1, 'rgba(207,230,246,.45)']); x.fillRect(-30, 600, W + 60, 100); },
      near: function (x, W, r) { ridge(x, W, 676, wave(10, 66, 1, 4, 27), [0, '#2a5a44', 1, '#12301f'], 760); for (var i = 0; i < 15; i++) { var px = i * 40 - 6 + r() * 18; if (px > 60 && px < 110) continue; pine(x, px, 694 + r() * 6, 46 + r() * 40, '#1f4a38', 1); } x.fillStyle = '#8a5632'; x.fillRect(410, 660, 46, 26); x.fillStyle = '#ffd98a'; x.fillRect(418, 668, 8, 9); x.fillRect(438, 668, 8, 9); x.fillStyle = '#f4faff'; poly(x, [[402, 662], [433, 638], [464, 662]]); x.fill(); } },
    cliffs: { sky: ['#08163a', '#2c4484', '#b0688a', '#ffb890'], ground: ['#46985a', '#1f6038', '#0d3420'], light: '#ffd0b8', sun: [150, 606, 34, '#ff9a6a'],
      far: function (x, W, r) { x.fillStyle = lin(x, 0, 622, 0, 700, [0, '#e08a86', .2, '#7a6aa6', 1, '#2a3a72']); x.fillRect(-30, 622, W + 60, 80); x.save(); x.globalCompositeOperation = 'lighter'; for (var i = 0; i < 60; i++) { var y = 624 + r() * 66, k = (y - 622) / 66; x.fillStyle = 'rgba(255,200,150,' + (.5 - k * .3) + ')'; x.fillRect(150 + (r() - .5) * (40 + k * 190), y, 5 + r() * 22, 1.6); } x.restore(); x.fillStyle = '#4a4470'; poly(x, [[486, 640], [500, 596], [520, 590], [548, 640]]); x.fill(); },
      near: function (x, W, r) { x.fillStyle = lin(x, 380, 0, 560, 0, [0, '#f2e6da', .4, '#c9b4b0', 1, '#7a6a86']); poly(x, [[356, 706], [378, 640], [392, 628], [398, 596], [420, 584], [570, 574], [570, 706]]); x.fill(); x.strokeStyle = 'rgba(90,70,100,.35)'; x.lineWidth = 2; for (var i = 0; i < 7; i++) { x.beginPath(); x.moveTo(386 + i * 22, 600 + r() * 20); x.lineTo(378 + i * 24, 700); x.stroke(); } x.fillStyle = '#3f8a4c'; x.beginPath(); x.moveTo(396, 598); x.quadraticCurveTo(410, 576, 440, 578); x.quadraticCurveTo(500, 566, 572, 570); x.lineTo(572, 588); x.quadraticCurveTo(480, 584, 396, 598); x.fill(); x.fillStyle = 'rgba(255,255,255,.75)'; for (var j = 0; j < 12; j++) { ell(x, 340 + j * 10 + r() * 8, 696 + r() * 7, 9, 4); x.fill(); } ridge(x, 330, 688, wave(4, 34, 0, 2, 13), [0, '#2f5a48', 1, '#16342a'], 760); } },
    city: { sky: ['#04041a', '#1c1250', '#5a2a86', '#ff6ab0'], ground: ['#3fae5c', '#1d6a3c', '#0c3620'], light: '#ff9ad8',
      far: function (x, W, r) { for (var k = 0; k < 16; k++) { var w = 26 + r() * 26, bx = k * 36 - 20, h = 60 + r() * 150; tower(x, r, bx, 690 - h, w, h, '#2c1f5e', .28); } x.fillStyle = lin(x, 0, 560, 0, 700, [0, 'rgba(255,106,176,0)', 1, 'rgba(255,106,176,.32)']); x.fillRect(-30, 560, W + 60, 140); },
      near: function (x, W, r) { [[-10, 62, 176], [58, 50, 120], [112, 42, 210], [334, 58, 150], [398, 44, 226], [446, 60, 132], [508, 60, 190]].forEach(function (b) { tower(x, r, b[0], 700 - b[2], b[1], b[2], '#150f38', .5); }); sign(x, 118, 508, 30, 62, '#38e8ff', 'FORE'); sign(x, 404, 494, 32, 50, '#ff4dd2', '19TH'); x.fillStyle = '#0c0a22'; x.fillRect(-30, 684, W + 60, 20); x.fillStyle = '#3affb0'; x.fillRect(-30, 684, W + 60, 2); for (var i = 0; i < 20; i++) { x.strokeStyle = 'rgba(160,200,255,.22)'; x.lineWidth = 1; x.beginPath(); x.moveTo(i * 30, 646); x.lineTo(i * 30, 688); x.stroke(); } } },
    jungle: { sky: ['#03140f', '#0f4a38', '#3f9a68', '#d6f0a0'], ground: ['#4fae48', '#1f6a2c', '#0b3416'], light: '#d8ffb0',
      far: function (x, W, r) { ridge(x, W, 590, wave(20, 60, 0, 9, 21), [0, '#2f7a5a', 1, '#174a38'], 760); x.fillStyle = 'rgba(214,240,160,.18)'; x.fillRect(-30, 600, W + 60, 100); x.fillStyle = lin(x, 0, 540, 0, 680, [0, '#4f8a6a', 1, '#1f4a3a']); poly(x, [[190, 690], [204, 640], [216, 640], [224, 604], [238, 604], [246, 570], [296, 570], [304, 604], [318, 604], [326, 640], [338, 640], [352, 690]]); x.fill(); x.fillStyle = '#0c2a20'; x.fillRect(262, 578, 18, 22); x.fillStyle = 'rgba(214,240,160,.3)'; [570, 604, 640].forEach(function (y, i) { x.fillRect(246 - i * 21, y, 50 + i * 42, 3); }); },
      near: function (x, W, r) { ridge(x, W, 660, function (i) { return -Math.abs(Math.sin(i / 21)) * 20 - Math.abs(Math.sin(i / 9)) * 6 + 22; }, [0, '#1f5a38', 1, '#0a2a18'], 760); [[-4, 170, 1], [60, 120, -1], [520, 190, -1], [462, 128, 1]].forEach(function (p) { palm(x, p[0], 700, p[1], p[2]); }); for (var i = 0; i < 9; i++) fern(x, r() * W, 706, 24 + r() * 16, r); } },
    volcano: { sky: ['#100408', '#4a0f1a', '#b83a1e', '#ff9a3c'], ground: ['#6a8a3c', '#3a4a26', '#1c2212'], light: '#ffb070',
      far: function (x, W, r) { x.fillStyle = lin(x, 90, 0, 460, 0, [0, '#5a2426', .45, '#3a1418', 1, '#1a080c']); poly(x, [[70, 700], [190, 520], [222, 468], [240, 476], [262, 466], [284, 478], [306, 468], [340, 524], [470, 700]]); x.fill(); x.save(); x.globalCompositeOperation = 'lighter'; x.fillStyle = rad(x, 264, 466, 4, 150, [0, 'rgba(255,200,90,.95)', .25, 'rgba(255,110,30,.6)', 1, 'rgba(255,60,10,0)']); x.fillRect(110, 316, 310, 300); x.restore(); lava(x, [[256, 474], [246, 540], [262, 590], [232, 690]], 9); lava(x, [[286, 480], [312, 560], [300, 620], [338, 696]], 7); lava(x, [[238, 480], [200, 580], [168, 690]], 5); },
      near: function (x, W, r) { ridge(x, W, 680, function (i) { return -Math.abs(Math.sin(i / 27)) * 26 * (i < 150 || i > 380 ? 1 : .25) + 14; }, [0, '#3a1c1c', 1, '#140a0a'], 760); [[24, 70], [66, 48], [492, 82], [452, 44]].forEach(function (t) { deadtree(x, t[0], 696, t[1]); }); x.save(); x.globalCompositeOperation = 'lighter'; [[120, 696, 60], [420, 698, 70]].forEach(function (p) { x.fillStyle = rad(x, p[0], p[1], 0, p[2], [0, 'rgba(255,120,40,.6)', 1, 'rgba(255,60,10,0)']); ell(x, p[0], p[1], p[2], 14); x.fill(); }); x.restore(); } },
    arctic: { sky: ['#020824', '#0c2a5e', '#2f7a9e', '#c0f0f0'], ground: ['#ffffff', '#c6dcee', '#86a6c8'], light: '#d8fbff', snow: 1,
      far: function (x, W) { [[60, 240, 130], [220, 220, 170], [400, 260, 150], [530, 200, 190]].forEach(function (m) { mountain(x, m[0], 690, m[1], m[2], '#5a86b4', '#b8dcf0', 1); }); x.fillStyle = lin(x, 0, 644, 0, 700, [0, '#3a7aa6', 1, '#1a4a78']); x.fillRect(-30, 650, W + 60, 50); x.fillStyle = '#eaf8ff'; [[40, 664, 70], [180, 676, 54], [330, 660, 40], [460, 672, 80]].forEach(function (b) { poly(x, [[b[0] - b[2] / 2, b[1] + 8], [b[0] - b[2] * .3, b[1] - 8], [b[0] + b[2] * .2, b[1] - 12], [b[0] + b[2] / 2, b[1] + 8]]); x.fill(); x.fillStyle = 'rgba(90,150,200,.5)'; x.fillRect(b[0] - b[2] / 2, b[1] + 8, b[2], 4); x.fillStyle = '#eaf8ff'; }); },
      near: function (x, W, r) { ridge(x, W, 690, wave(7, 52, 1, 3, 17), [0, '#f4fbff', 1, '#a8c6de'], 760); x.fillStyle = lin(x, 420, 0, 500, 0, [0, '#ffffff', 1, '#9cc0dc']); x.beginPath(); x.arc(452, 692, 38, Math.PI, 0); x.fill(); x.strokeStyle = 'rgba(80,130,180,.5)'; x.lineWidth = 1.6; [12, 25].forEach(function (q) { x.beginPath(); x.arc(452, 692, q, Math.PI, 0); x.stroke(); }); x.fillStyle = '#16304c'; x.beginPath(); x.arc(452, 692, 11, Math.PI, 0); x.fill(); [[176, 1], [196, .8], [212, .9]].forEach(function (p) { penguin(x, p[0], 694, 22 * p[1]); }); } },
    moon: { sky: ['#000004', '#070718', '#14143a', '#3a2f6a'], ground: ['#b8b8c6', '#74748a', '#3a3a4e'], light: '#cfd6ff', grey: 1,
      far: function (x, W, r) { ridge(x, W, 640, wave(14, 62, 1, 7, 25), [0, '#6a6a86', 1, '#2c2c44'], 760); },
      near: function (x, W, r) { ridge(x, W, 680, wave(6, 44, 2, 3, 15), [0, '#8c8ca2', 1, '#3c3c50'], 760); base(x, 96, 690); x.fillStyle = '#d8d8e6'; x.fillRect(500, 626, 3, 64); x.fillStyle = '#e94b3c'; x.fillRect(503, 626, 27, 17); x.fillStyle = '#fff'; ell(x, 516, 634, 5, 5); x.fill(); } }
  };
  function gorse(x, r, W, a, b) { for (var i = 0; i < 16; i++) { var px = r() * W, py = 690 + r() * 8, q = 9 + r() * 12; x.fillStyle = a; ell(x, px, py, q * 1.4, q); x.fill(); x.fillStyle = b; for (var k = 0; k < 7; k++) { ell(x, px + (r() - .5) * q * 2.2, py - r() * q * .8, 1.7, 1.5); x.fill(); } } }
  function cactus(x, px, py, h) { x.lineCap = 'round'; [[11, '#143a24'], [8, '#2f7a48']].forEach(function (s, i) { x.strokeStyle = s[1]; x.lineWidth = s[0] * h / 70; x.beginPath(); x.moveTo(px, py); x.lineTo(px, py - h); x.moveTo(px, py - h * .4); x.quadraticCurveTo(px - h * .26, py - h * .38, px - h * .25, py - h * .7); x.moveTo(px, py - h * .3); x.quadraticCurveTo(px + h * .25, py - h * .28, px + h * .24, py - h * .56); x.stroke(); }); x.strokeStyle = 'rgba(200,255,180,.35)'; x.lineWidth = 1; x.beginPath(); x.moveTo(px - 2, py); x.lineTo(px - 2, py - h); x.stroke(); x.fillStyle = '#ff7ab8'; ell(x, px, py - h - 3, 3.4, 3); x.fill(); }
  function tower(x, r, bx, by, w, h, col, lit) { x.fillStyle = lin(x, bx, 0, bx + w, 0, [0, mix(col, '#8a6aff', .28), .4, col, 1, mix(col, '#000000', .45)]); x.fillRect(bx, by, w, h); x.fillStyle = 'rgba(255,140,220,.5)'; x.fillRect(bx, by, w, 1.6); for (var y = by + 8; y < by + h - 6; y += 11) for (var q = bx + 5; q < bx + w - 7; q += 9) if (r() < lit) { x.fillStyle = r() < .6 ? 'rgba(255,224,150,.9)' : r() < .5 ? 'rgba(120,220,255,.85)' : 'rgba(255,130,210,.85)'; x.fillRect(q, y, 4.5, 6); } if (r() < .5) { x.strokeStyle = '#4a3a8a'; x.lineWidth = 2; x.beginPath(); x.moveTo(bx + w / 2, by); x.lineTo(bx + w / 2, by - 20); x.stroke(); x.fillStyle = '#ff5a6b'; ell(x, bx + w / 2, by - 21, 2.4, 2.4); x.fill(); } }
  function sign(x, px, py, w, h, col, t) { x.save(); x.fillStyle = '#0a0820'; rr(x, px, py, w, h, 5); x.fill(); x.shadowColor = col; x.shadowBlur = 14; x.strokeStyle = col; x.lineWidth = 2.4; x.stroke(); x.fillStyle = mix(col, '#ffffff', .5); x.font = '800 12px Poppins,system-ui'; x.textAlign = 'center'; t.split('').forEach(function (l, i) { x.fillText(l, px + w / 2, py + 14 + i * (h - 12) / t.length); }); x.restore(); }
  function palm(x, px, py, h, d) { var tx = px + d * h * .18, ty = py - h; x.lineCap = 'round'; x.strokeStyle = '#2a1c10'; x.lineWidth = 12; x.beginPath(); x.moveTo(px, py); x.quadraticCurveTo(px + d * h * .02, py - h * .6, tx, ty); x.stroke(); x.strokeStyle = '#7a5a34'; x.lineWidth = 8; x.stroke(); for (var i = 0; i < 9; i++) { var a = -Math.PI * 1.08 + i / 8 * Math.PI * 1.16, l = h * .42; x.save(); x.translate(tx, ty); x.rotate(a); x.fillStyle = i % 2 ? '#2f8a40' : '#1a5a2c'; x.beginPath(); x.moveTo(0, 0); x.quadraticCurveTo(l * .5, -l * .26, l, l * .2 * (Math.cos(a) >= 0 ? 1 : -1)); x.quadraticCurveTo(l * .5, l * .02, 0, 6); x.fill(); x.strokeStyle = 'rgba(200,255,160,.3)'; x.lineWidth = 1.2; x.beginPath(); x.moveTo(0, 1); x.quadraticCurveTo(l * .5, -l * .14, l * .9, l * .12 * (Math.cos(a) >= 0 ? 1 : -1)); x.stroke(); x.restore(); } x.fillStyle = '#8a4a20'; [[-6, 6], [5, 8], [0, 12]].forEach(function (c) { ell(x, tx + c[0], ty + c[1], 5, 5); x.fill(); }); }
  function fern(x, px, py, h, r) { x.strokeStyle = r() < .5 ? '#3f9a48' : '#2a7038'; x.lineWidth = 3; x.lineCap = 'round'; for (var i = -3; i <= 3; i++) { x.beginPath(); x.moveTo(px, py); x.quadraticCurveTo(px + i * h * .2, py - h, px + i * h * .4, py - h * .5); x.stroke(); } }
  function lava(x, p, w) { x.save(); x.lineCap = x.lineJoin = 'round'; [['rgba(255,80,20,.35)', w * 2.4], ['#ff5a1a', w], ['#ffd36e', w * .4]].forEach(function (s) { x.strokeStyle = s[0]; x.lineWidth = s[1]; x.beginPath(); p.forEach(function (q, i) { if (i) x.lineTo(q[0], q[1]); else x.moveTo(q[0], q[1]); }); x.stroke(); }); x.restore(); }
  function deadtree(x, px, py, h) { x.strokeStyle = '#120808'; x.lineCap = 'round'; (function b(ax, ay, a, l, w) { if (l < 7) return; var ex = ax + Math.cos(a) * l, ey = ay + Math.sin(a) * l; x.lineWidth = w; x.beginPath(); x.moveTo(ax, ay); x.lineTo(ex, ey); x.stroke(); b(ex, ey, a - .45, l * .66, w * .65); b(ex, ey, a + .38, l * .7, w * .65); })(px, py, -Math.PI / 2, h * .42, h * .09); }
  function penguin(x, px, py, h) { x.fillStyle = '#16202e'; ell(x, px, py - h * .5, h * .32, h * .5); x.fill(); x.fillStyle = '#fff'; ell(x, px, py - h * .42, h * .21, h * .36); x.fill(); x.fillStyle = '#f2a33a'; poly(x, [[px - 3, py - h * .74], [px + 3, py - h * .74], [px, py - h * .62]]); x.fill(); ell(x, px - 4, py, 4, 2); x.fill(); ell(x, px + 4, py, 4, 2); x.fill(); }
  function base(x, px, py) { [[0, 44], [-52, 26], [44, 22]].forEach(function (d) { x.fillStyle = rad(x, px + d[0] - d[1] * .3, py - d[1] * .7, 2, d[1] * 1.2, [0, '#c8f0ff', .5, '#5a7ab0', 1, '#26304e']); x.beginPath(); x.arc(px + d[0], py, d[1], Math.PI, 0); x.fill(); ink(x, 2); x.strokeStyle = 'rgba(255,255,255,.3)'; x.lineWidth = 1; [.35, .7].forEach(function (k) { x.beginPath(); x.ellipse(px + d[0], py, d[1] * k, d[1], 0, Math.PI, 0); x.stroke(); }); }); x.fillStyle = '#9dff6b'; for (var i = 0; i < 5; i++) { ell(x, px - 70 + i * 32, py - 4, 2.4, 2.4); x.fill(); } }

  function earthAt(x) { x.fillStyle = rad(x, 408, 176, 30, 120, [0, 'rgba(90,160,255,.55)', 1, 'rgba(90,160,255,0)']); ell(x, 408, 176, 120, 120); x.fill(); x.save(); ell(x, 408, 176, 54, 54); x.clip(); x.fillStyle = rad(x, 390, 158, 6, 82, [0, '#6fc0ff', .6, '#2f6fd0', 1, '#0a1a4a']); x.fillRect(350, 120, 120, 120); x.fillStyle = '#5fbf5a'; [[392, 150, 20, 11, .5], [428, 178, 17, 24, -.3], [386, 200, 16, 9, .2], [430, 138, 12, 6, 0]].forEach(function (e) { ell(x, e[0], e[1], e[2], e[3], e[4]); x.fill(); }); x.fillStyle = 'rgba(255,255,255,.75)'; [[400, 134, 30, 5], [420, 164, 26, 4], [386, 182, 28, 5], [414, 208, 30, 5]].forEach(function (e) { ell(x, e[0], e[1], e[2], e[3], -.2); x.fill(); }); x.fillStyle = 'rgba(0,0,20,.45)'; ell(x, 436, 194, 56, 56); x.globalCompositeOperation = 'source-atop'; x.restore(); }

  function paint(id, seed, W, H, GROUND, TEE, d) {
    var s = SCENE[id] || SCENE.links, r = rng(seed || 42), L = {};
    var sky = canvas(W, H, d), x = sky.x; x.fillStyle = lin(x, 0, 0, 0, 690, [0, s.sky[0], .45, s.sky[1], .82, s.sky[2], 1, s.sky[3]]); x.fillRect(0, 0, W, H);
    nebula(x, r, id === 'city' ? ['#8a4bff', '#ff4dd2'] : id === 'jungle' ? ['#3fd6a0', '#7ae06a'] : id === 'volcano' ? ['#ff5a2a', '#a01a3a'] : id === 'desert' ? ['#a04bd1', '#ff7a59'] : id === 'moon' ? ['#5a4bff', '#ff4d8d', '#38b8ff'] : ['#5a6bff', '#9b5bd1', '#38a8d8'], id === 'moon' ? 12 : 8);
    stars(x, W, r, id === 'moon' ? 320 : id === 'desert' || id === 'cliffs' || id === 'volcano' ? 90 : 190, id === 'jungle' ? .5 : .95);
    if (id === 'links') moonAt(x, 436, 176, 34, '#fff0c8'); if (id === 'alps') moonAt(x, 116, 186, 26, '#e8f4ff'); if (id === 'city') moonAt(x, 416, 200, 44, '#ffb8e8'); if (id === 'jungle') moonAt(x, 420, 206, 38, '#f0ffd0');
    if (id === 'moon') earthAt(x);
    if (s.sun) sunAt(x, s.sun[0], s.sun[1], s.sun[2], s.sun[3]);
    var top = 290, far = canvas(W + 60, H - top, d); far.x.translate(30, -top); s.far(far.x, W, r); far.top = top;
    var near = canvas(W + 60, H - top, d); near.x.translate(30, -top); s.near(near.x, W, r); near.top = top;
    var g = canvas(W, 140, d), y0 = 660; g.top = y0; x = g.x; x.translate(0, -y0);
    function edge() { x.beginPath(); x.moveTo(0, 700); x.quadraticCurveTo(W / 2, 668, W, 700); x.lineTo(W, H); x.lineTo(0, H); x.closePath(); }
    edge(); x.fillStyle = lin(x, 0, 672, 0, H, [0, s.ground[0], .45, s.ground[1], 1, s.ground[2]]); x.fill(); x.save(); edge(); x.clip();
    for (var i = -7; i < 8; i++) if (i % 2) { x.fillStyle = s.snow ? 'rgba(120,160,200,.14)' : s.grey ? 'rgba(0,0,0,.08)' : 'rgba(255,255,255,.075)'; poly(x, [[270 + i * 26, 670], [270 + (i + 1) * 26, 670], [270 + (i + 1) * 84, H], [270 + i * 84, H]]); x.fill(); }
    [[84, 706, 66], [424, 706, 104]].forEach(function (q) { x.fillStyle = s.grey ? 'rgba(230,230,245,.35)' : s.snow ? 'rgba(170,225,190,.6)' : rgba(mix(s.ground[0], '#d8ff9a', .45), .75); ell(x, q[0], q[1] + 1, q[2], 12); x.fill(); x.strokeStyle = 'rgba(255,255,255,.14)'; x.lineWidth = 1.4; x.stroke(); });
    if (!s.grey) { [[214, 712, 30, 7], [330, 730, 36, 8]].forEach(function (q) { x.fillStyle = s.snow ? '#8fb2d0' : '#8a6a3c'; ell(x, q[0], q[1], q[2], q[3]); x.fill(); x.fillStyle = s.snow ? '#dff0fb' : '#f0d9a0'; ell(x, q[0], q[1] + 1.6, q[2] - 2, q[3] - 1.8); x.fill(); }); } else [[212, 716, 34], [340, 734, 44], [30, 734, 24], [500, 742, 40]].forEach(function (q) { x.fillStyle = 'rgba(20,20,40,.4)'; ell(x, q[0], q[1], q[2], q[2] * .22); x.fill(); x.strokeStyle = 'rgba(255,255,255,.35)'; x.lineWidth = 2; ell(x, q[0], q[1] + 1, q[2], q[2] * .22, 0, .15, Math.PI - .15); x.stroke(); });
    x.save(); x.globalCompositeOperation = 'lighter'; x.fillStyle = lin(x, 0, 668, 0, 716, [0, rgba(s.light, .34), 1, rgba(s.light, 0)]); x.fillRect(0, 660, W, 60); x.restore();
    for (var b = 0; b < 520; b++) { var gx = r() * W, gy = 690 + r() * 108, gl = (gy - 660) / 16; if (s.grey || s.snow) { x.fillStyle = r() < .5 ? 'rgba(255,255,255,.3)' : 'rgba(40,60,100,.14)'; ell(x, gx, gy, 1.2, .8); x.fill(); continue; } x.strokeStyle = r() < .5 ? rgba(mix(s.ground[0], '#e8ffb0', .35), .5) : rgba(mix(s.ground[2], '#000000', .2), .5); x.lineWidth = 1; x.beginPath(); x.moveTo(gx, gy); x.lineTo(gx + (r() - .5) * 3, gy - gl); x.stroke(); }
    x.restore();
    x.fillStyle = 'rgba(0,0,0,.25)'; ell(x, TEE.x - 6, GROUND - 1, 60, 10); x.fill(); x.fillStyle = s.snow ? '#9fc0da' : s.grey ? '#8a8aa0' : mix(s.ground[0], '#eaffc0', .3); ell(x, TEE.x - 6, GROUND - 4, 56, 9); x.fill(); [-1, 1].forEach(function (d2) { x.fillStyle = '#f2c230'; ell(x, TEE.x - 6 + d2 * 46, GROUND - 7, 4.5, 4.5); x.fill(); ink(x, 1.5); });
    L.id = id; L.sky = sky; L.far = far; L.near = near; L.ground = g; L.s = s; return L;
  }
  function draw(c, L, W, H, px) { // px: -1..1, how far the view leans
    c.drawImage(L.sky.cv, 0, 0, W, H);
    c.drawImage(L.far.cv, -30 + px * 7, L.far.top, L.far.w, L.far.h); c.drawImage(L.near.cv, -30 + px * 16, L.near.top, L.near.w, L.near.h);
  }
  function ground(c, L, W) { c.drawImage(L.ground.cv, 0, L.ground.top, W, L.ground.h); }

  // ---------------------------------------------------------------- weather and life
  var parts = [], wid = '';
  function weather(c, id, dt, tw, wind, W, H) {
    if (wid !== id) { wid = id; parts = []; var r = rng(5), n = { links: 0, desert: 26, alps: 46, cliffs: 0, city: 60, jungle: 22, volcano: 40, arctic: 60, moon: 14 }[id] || 0; for (var i = 0; i < n; i++) parts.push({ x: r() * W, y: r() * 720, z: .4 + r() * .6, p: r() * 6 }); }
    c.save(); var g;
    if (id === 'arctic') { c.globalCompositeOperation = 'lighter'; for (var a = 0; a < 3; a++) { c.fillStyle = lin(c, 0, 110 + a * 34, 0, 330 + a * 34, [0, 'rgba(90,255,190,0)', .45, a === 1 ? 'rgba(170,110,255,.2)' : 'rgba(90,255,190,.24)', 1, 'rgba(90,255,190,0)']); c.beginPath(); c.moveTo(0, 340 + a * 34); for (var x = 0; x <= W; x += 20) c.lineTo(x, 150 + a * 36 + Math.sin(x / 70 + tw * .4 + a * 2) * 36 + Math.sin(x / 31 - tw * .6) * 9); c.lineTo(W, 340 + a * 34); c.closePath(); c.fill(); } c.globalCompositeOperation = 'source-over'; }
    if (id === 'links') { var an = Math.sin(tw * .5); g = c.globalCompositeOperation; c.globalCompositeOperation = 'lighter'; c.fillStyle = lin(c, 84, 514, 84 + an * 420, 440, [0, 'rgba(255,240,170,.42)', 1, 'rgba(255,240,170,0)']); poly(c, [[84, 511], [84 + an * 520, 390], [84 + an * 520, 500], [84, 517]]); c.fill(); c.fillStyle = rad(c, 84, 514, 0, 30, [0, 'rgba(255,245,200,.9)', 1, 'rgba(255,245,200,0)']); ell(c, 84, 514, 30, 30); c.fill(); c.globalCompositeOperation = g; }
    if (id === 'city') { c.globalCompositeOperation = 'lighter'; [[150, .35, 0], [420, .3, 2]].forEach(function (s) { var q = Math.sin(tw * s[1] + s[2]) * .5 - Math.PI / 2; c.fillStyle = lin(c, s[0], 690, s[0] + Math.cos(q) * 560, 690 + Math.sin(q) * 560, [0, 'rgba(150,170,255,.22)', 1, 'rgba(150,170,255,0)']); poly(c, [[s[0] - 5, 690], [s[0] + Math.cos(q - .07) * 640, 690 + Math.sin(q - .07) * 640], [s[0] + Math.cos(q + .07) * 640, 690 + Math.sin(q + .07) * 640], [s[0] + 5, 690]]); c.fill(); }); c.globalCompositeOperation = 'source-over'; }
    parts.forEach(function (p) {
      if (id === 'alps' || id === 'arctic') { p.y += (34 + 40 * p.z) * dt; p.x += (wind * .5 * p.z + Math.sin(tw + p.p) * 12) * dt; c.globalAlpha = .35 + p.z * .5; c.fillStyle = '#ffffff'; ell(c, p.x, p.y, 1 + p.z * 1.8, 1 + p.z * 1.8); c.fill(); }
      else if (id === 'city') { p.y += 560 * p.z * dt; p.x += (wind * .6 - 40) * p.z * dt; c.globalAlpha = .2 * p.z + .06; c.strokeStyle = '#bcd0ff'; c.lineWidth = 1.2; c.beginPath(); c.moveTo(p.x, p.y); c.lineTo(p.x + 2, p.y - 15 * p.z); c.stroke(); }
      else if (id === 'desert') { p.x += (60 + wind) * p.z * dt; c.globalAlpha = .12 + .12 * p.z; c.fillStyle = '#ffd9a0'; ell(c, p.x, 560 + (p.y % 160), 16 * p.z, 1.6); c.fill(); }
      else if (id === 'jungle') { p.x += Math.sin(tw * .9 + p.p) * 16 * dt; p.y += Math.cos(tw * .7 + p.p * 2) * 10 * dt; var f = Math.max(0, Math.sin(tw * 1.8 + p.p * 3)); c.globalAlpha = f; var fy = 460 + (p.y % 240); c.globalCompositeOperation = 'lighter'; c.fillStyle = rad(c, p.x, fy, 0, 9, [0, '#f4ffb0', .3, 'rgba(200,255,90,.7)', 1, 'rgba(160,255,60,0)']); ell(c, p.x, fy, 9, 9); c.fill(); c.globalCompositeOperation = 'source-over'; }
      else if (id === 'volcano') { p.y -= (30 + 60 * p.z) * dt; p.x += (Math.sin(tw * 2 + p.p) * 20 + wind * .3) * dt; c.globalAlpha = .5 + .4 * Math.sin(tw * 7 + p.p); c.globalCompositeOperation = 'lighter'; c.fillStyle = p.z > .7 ? '#ffd36e' : '#ff6b2a'; ell(c, p.x, p.y, 1 + p.z * 1.4, 1 + p.z * 1.4); c.fill(); c.globalCompositeOperation = 'source-over'; }
      else if (id === 'moon') { p.x += 4 * p.z * dt; c.globalAlpha = .25; c.fillStyle = '#cfd6ff'; ell(c, p.x, p.y, .9, .9); c.fill(); }
      if (p.y > 726) { p.y = -8; } if (p.y < -10) p.y = 720; if (p.x > W + 12) p.x = -10; if (p.x < -12) p.x = W + 10;
    });
    c.restore();
  }

  // ---------------------------------------------------------------- bloom: bright things glow. A small copy, squared so only highlights stay.
  var small = null, sx = null;
  function bloom(cv, c, W, H) {
    if (!small) { small = document.createElement('canvas'); small.width = 135; small.height = 200; sx = small.getContext('2d'); }
    sx.globalCompositeOperation = 'copy'; sx.drawImage(cv, 0, 0, 135, 200); sx.globalCompositeOperation = 'multiply'; sx.drawImage(small, 0, 0); sx.drawImage(small, 0, 0);
    c.save(); c.globalCompositeOperation = 'screen'; c.globalAlpha = .5; c.imageSmoothingEnabled = true; c.drawImage(small, 0, 0, W, H); c.globalAlpha = .22; c.drawImage(small, -9, -9, W + 18, H + 18); c.restore();
  }
  window.GVUArt = { craft: craft, boss: boss, alien: alien, paint: paint, draw: draw, ground: ground, weather: weather, bloom: bloom, glow: glow, mix: mix, rgba: rgba, poly: poly, oval: oval, ell: ell, rr: rr, ink: ink, lin: lin, rad: rad, clear: function () { cache = {}; } };
})();
