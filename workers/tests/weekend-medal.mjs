import { setTime, worker, caller, clearLimits, DB } from './d1.mjs'; import fs from 'node:fs'; import assert from 'node:assert';
const w = await worker(), api = caller(w); let n = 0; const ok = (c, m) => { assert(c, m); n++; };
const P = i => 'player' + String(i).padStart(8, '0');
const base = { cname: 'Hickleton Golf Club', day: '2027-02-06', holes: 18, hcp: 14, pts: 37, nick: 'Gaz' };
for (const [t, wk, ph, no] of [['2027-02-05T12:00:00Z','2027-01-30','result',0],['2027-02-06T00:00:01Z','2027-02-06','open',1],['2027-02-07T20:29:00Z','2027-02-06','open',1],['2027-02-07T20:31:00Z','2027-02-06','signing',1],['2027-02-07T21:00:00Z','2027-02-06','result',1],['2027-02-08T09:00:00Z','2027-02-06','result',1],['2027-06-05T22:59:00Z','2027-06-05','open',18],['2027-06-04T23:30:00Z','2027-06-05','open',18],['2027-06-06T19:31:00Z','2027-06-05','signing',18],['2027-03-28T19:29:00Z','2027-03-27','open',8],['2027-03-28T19:31:00Z','2027-03-27','signing',8],['2027-01-09T10:00:00Z','2027-01-09','open',0]]) { setTime(t); const r = await api('/wm/now'); ok(r.wk === wk && r.phase === ph && r.no === no, t + ' ' + JSON.stringify(r)); }
setTime('2027-02-06T15:00:00Z');
let r = await api('/wm/card', { pid: P(1), ...base }); ok(r.ok && r.isNew && !r.card.signed && r.card.medal === 'silver', JSON.stringify(r)); const id = r.card.id;
ok(!(await api('/wm/sign', { pid: P(1), id, nick: 'Me', ok: true })).ok, 'self');
r = await api('/wm/sign', { pid: P(2), id, nick: 'Kev', ok: true }); ok(r.ok && r.card.signed, 'signed');
r = await api('/wm/sign', { pid: P(2), id, nick: 'Kev', ok: true }); ok(r.card.signs === 1, 'one each');
r = await api('/wm/card', { pid: P(1), ...base, nick: 'Gazza' }); ok(r.card.signed && r.card.nick === 'Gazza' && r.card.id === id, 'rename keeps signature');
r = await api('/wm/card', { pid: P(1), ...base, pts: 44 }); ok(!r.card.signed, 'changed score needs signing again');
r = await api('/wm/card', { pid: P(1), ...base, pts: 47 }); ok(r.card.need === 2, 'big score two mates');
await api('/wm/sign', { pid: P(2), id, nick: 'Kev', ok: true }); r = await api('/wm/c?id=' + id + '&pid=' + P(2)); ok(!r.card.signed && r.did && r.by[0] === 'Kev', 'half signed');
r = await api('/wm/sign', { pid: P(3), id, nick: 'Phil', ok: false }); ok(r.card.nos === 1, 'disputed');
for (const [b, m] of [[{ hcp: 55 }, 'hcp'], [{ hcp: '' }, 'hcp blank'], [{ pts: 61 }, 'pts'], [{ pts: '' }, 'pts blank'], [{ holes: 9, pts: 31 }, 'nine'], [{ day: '2027-02-05' }, 'friday'], [{ day: '2027-02-07' }, 'future'], [{ nick: '' }, 'nick'], [{ cname: '' }, 'course'], [{ strokes: [4, 4] }, 'short card']]) { r = await api('/wm/card', { pid: P(4), ...base, ...b }); ok(!r.ok && r.error, m + JSON.stringify(r)); }
const pars = [4,4,3,5,4,4,3,4,5,4,4,3,5,4,4,3,4,5], si = [1,3,17,5,7,9,15,11,13,2,4,18,6,8,10,16,12,14];
r = await api('/wm/card', { pid: P(4), ...base, hcp: 18, strokes: pars.map(p => p + 1), pars, si }); ok(r.card.pts === 36, 'bogey golf off 18 = 36: ' + r.card.pts);
r = await api('/wm/card', { pid: P(4), ...base, hcp: -2, strokes: pars, pars, si }); ok(r.card.pts === 34, 'plus handicap ' + r.card.pts);
r = await api('/wm/card', { pid: P(5), ...base, holes: 9, pts: 20 }); ok(r.card.total === 38 && r.card.medal === 'silver', 'nine holes');
r = await api('/wm/board?pid=' + P(1)); ok(!r.open && !r.rows.length && !JSON.stringify(r).includes('"n"'), 'hidden when small');
clearLimits();
for (let i = 10; i < 75; i++) { clearLimits(); const c = await api('/wm/card', { pid: P(i), ...base, nick: 'G' + i, pts: 20 + (i % 22), hcp: i % 30 }); await api('/wm/sign', { pid: P(i + 1000), id: c.card.id, nick: 'M' + i, ok: true }); }
r = await api('/wm/board?pid=' + P(10)); ok(r.open && r.rows.length === 50 && r.rows.every((x, i, a) => !i || a[i - 1].total > x.total || (a[i - 1].total === x.total && a[i - 1].hcp <= x.hcp)), 'order');
const low = P(10 + [...Array(65).keys()].find(i => (i + 10) % 22 === 0)); r = await api('/wm/board?pid=' + low); ok(r.you && r.you.pos > 50, 'my place ' + JSON.stringify(r.you)); ok(!r.rows.some(x => x.nick === 'Gazza'), 'disputed left out');
clearLimits(); let lim; for (let i = 10; i < 20; i++) { clearLimits(); const c = await api('/wm/c?id=' + (await api('/wm/my?pid=' + P(i))).cards[0].id); lim = await api('/wm/sign', { pid: P(999), id: c.card.id, nick: 'Serial', ok: true }); } ok(!lim.ok, 'eight a weekend');
setTime('2027-02-07T20:45:00Z'); clearLimits(); ok(!(await api('/wm/card', { pid: P(80), ...base })).ok, 'too late'); const c5 = (await api('/wm/my?pid=' + P(5))).cards[0]; ok((await api('/wm/sign', { pid: P(81), id: c5.id, nick: 'Late', ok: true })).ok, 'last signatures');
setTime('2027-02-07T21:05:00Z'); ok(!(await api('/wm/sign', { pid: P(82), id: c5.id, nick: 'X', ok: true })).ok, 'shut'); r = await api('/wm/board'); ok(r.done, 'done');
setTime('2027-02-13T10:00:00Z'); clearLimits(); r = await api('/wm/card', { pid: P(5), ...base, day: '2027-02-13', pts: 41 }); ok(r.card.id !== c5.id, 'new weekend new card'); r = await api('/wm/my?pid=' + P(5)); ok(r.cards.length === 2, 'history');
ok((await api('/wm/withdraw', { pid: P(6), id: r.cards[0].id })).ok && (await api('/wm/my?pid=' + P(5))).cards.length === 2, 'only mine to withdraw'); await api('/wm/withdraw', { pid: P(5), id: r.cards[0].id }); ok((await api('/wm/my?pid=' + P(5))).cards.length === 1, 'withdrawn');
r = await api('/wm/card', { pid: P(7), ...base, nick: '<b>x</b>', cname: '<script>alert(1)</script>', day: '2027-02-13' }); ok(!/[<>]/.test(JSON.stringify(r)), 'clean text');
// a live scorecard
clearLimits();
const q = await api('/lv/quick', { pid: P(200), pars, si, cname: 'Hallowes', fmt: 'stb', allowance: 95, players: [{ nick: 'Gaz', ch: 14, me: 1 }, { nick: 'Kev', ch: 20 }] }), tk = q.groups[0].token;
for (let h = 1; h <= 17; h++) { clearLimits(); await api('/lv/score?t=' + tk, { t: tk, hole: h, scores: { p1: pars[h - 1] + 1, p2: pars[h - 1] + 1 } }); }
let mine = (await api('/lv/mine?pid=' + P(200))).rounds[0]; r = await api('/wm/card', { pid: P(200), live: { e: mine.e, m: mine.m } }); ok(!r.ok && /finished/.test(r.error), 'unfinished ' + JSON.stringify(r));
await api('/lv/score?t=' + tk, { t: tk, hole: 18, scores: { p1: 5, p2: 6 } }); r = await api('/wm/card', { pid: P(200), live: { e: mine.e, m: mine.m }, nick: 'Gaz' }); ok(r.ok && r.card.signed && r.card.src === 'live' && r.card.hcp === 13, 'live ' + JSON.stringify(r));
ok(!(await api('/wm/card', { pid: P(201), live: { e: mine.e, m: 'p2' } })).ok, 'not my line');
r = await api('/wm/sign', { pid: P(202), id: r.card.id, nick: 'Kev', ok: true }); ok(r.card.signs === 2, 'live plus a mate');
for (const [nm, good] of [['Essex Golf Society', 1], ['Mid-Sussex Seniors', 1], ['Scunthorpe Swingers', 1], ['Dyke Golf Society', 1], ['Sex Pistols GC', 0], ['Big Cock Golf', 0], ['Dyke', 0], ['Fu ck it Golf', 0], ['Essexsex', 0]]) { clearLimits(); const x = await api('/soc/new', { pid: P(400), name: nm, area: 'Leeds', nick: 'Al' }); ok(!!x.ok === !!good || (good && !/clean|different name/i.test(x.error || '')), nm + ' ' + JSON.stringify(x)); if (nm === 'Essex Golf Society') console.log('society:', JSON.stringify(x).slice(0, 160)); }
const bad = JSON.parse(fs.readFileSync(new URL('../../data/courses/uk.json', import.meta.url))).courses, lost = []; for (const c of bad) { clearLimits(); const x = await api('/wm/card', { pid: P(300), ...base, day: '2027-02-13', cname: c.n, course: c.id }); if (!x.ok) lost.push(c.n + ': ' + x.error); } console.log('courses refused', lost.length, lost.slice(0, 8));
console.log(n, 'checks passed');
