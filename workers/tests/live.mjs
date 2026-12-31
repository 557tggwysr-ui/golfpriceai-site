// Fourball Live room server, tested on Cloudflare's own engine. In an empty folder outside the repo: npm i wrangler ws, copy this file in, then: REPO=/path/to/repo node live.mjs
import { spawn } from 'child_process'; import WS from 'ws';
async function serve(port = 8799) { // the real config file, run on Cloudflare's own engine
  const p = spawn('npx', ['wrangler', 'dev', '--local', '--port', '' + port, '--var', 'DEV:1', '--show-interactive-dev-session=false'], { cwd: process.env.REPO + '/workers/live', env: { ...process.env, WRANGLER_SEND_METRICS: 'false', CI: '1' }, detached: true }); let log = '';
  p.stdout.on('data', (d) => log += d); p.stderr.on('data', (d) => log += d);
  const u = new URL('http://127.0.0.1:' + port); for (let i = 0; i < 80; i++) { try { if ((await fetch(new URL('/ok', u))).ok) return { ready: u, log: () => log, dispose: () => { try { process.kill(-p.pid); } catch (e) {} } }; } catch (e) {} await new Promise((r) => setTimeout(r, 250)); }
  throw new Error('server never came up: ' + log.slice(-1500));
}
const mf = await serve(), u = await mf.ready, O = { headers: { Origin: 'http://localhost:1' } }, ok = (n, v) => { console.log(v ? 'ok  ' : 'FAIL', n); }, nap = (t) => new Promise((r) => setTimeout(r, t));
const { code } = await (await fetch(new URL('/new', u), O)).json(); ok('room code ' + code, /^[B-Z]{6}$/.test(code)); ok('other sites refused', (await fetch(new URL('/new', u), { headers: { Origin: 'https://evil.com' } })).status === 403);
const join = (k, n = 'A', w = 'kev') => new Promise((res) => { const s = new WS(`ws://${u.host}/r/${code}?k=${k}&n=${encodeURIComponent(n)}&w=${w}`, O), L = []; s.L = L; s.on('message', (d) => L.push(JSON.parse(d))); s.on('close', (c) => { s.closed = c; }); s.on('open', () => setTimeout(() => res(s), 80)); s.on('error', () => {}); });
const a = await join('aaaaaaaa1', 'John<b>'), b = await join('bbbbbbbb1', 'Zoë'), c = await join('cccccccc1'), d = await join('dddddddd1'), e = await join('eeeeeeee1');
ok('seats', [a, b, c, d].map((x) => x.L[0].s).join() === '0,1,2,3'); ok('names cleaned', a.L[0].players[0].n === 'Johnb' && b.L[0].players[1].n === 'Zoë'); ok('fifth turned away', e.L[0].t === 'no' && e.L[0].why === 'full');
d.close(); await nap(120); ok('told someone left', a.L.some((m) => m.t === 'out' && m.s === 3));
b.send(JSON.stringify({ t: 'start', mode: 'team', seed: 1 })); await nap(80); ok('only the first player starts', !a.L.some((m) => m.t === 'start'));
a.send(JSON.stringify({ t: 'start', mode: 'race', seed: 77, at: Date.now() + 3000 })); await nap(80); ok('everyone starts together', [a, b, c].every((x) => x.L.some((m) => m.t === 'start' && m.seed === 77 && m.mode === 'race')));
const f = await join('ffffffff1'); ok('door locked once started', f.L[0].why === 'started');
b.send(JSON.stringify({ t: 'b', m: [['h', '1.2', 1]] })); await nap(60); ok('passed on, not echoed', a.L.at(-1).s === 1 && c.L.at(-1).m[0][1] === '1.2' && !b.L.some((m) => m.t === 'b'));
b.terminate(); await nap(200); const b2 = await join('bbbbbbbb1', 'Zoë'); ok('dropped phone gets its seat back', b2.L[0].s === 1 && b2.L[0].playing); ok('others told it is back', a.L.some((m) => m.t === 'in' && m.back));
a.send(JSON.stringify({ t: 'ping', c: 5 })); await nap(60); ok('clock', a.L.at(-1).t === 'pong' && Math.abs(a.L.at(-1).now - Date.now()) < 500);
a.close(); await nap(100); b2.send(JSON.stringify({ t: 'open' })); await nap(60); ok('next player takes over the door', c.L.some((m) => m.t === 'open'));
for (let i = 0; i < 70; i++) c.send('{"t":"b","m":[]}'); await nap(200); ok('floods are cut off', c.closed === 4003); await mf.dispose(); process.exit(0);
