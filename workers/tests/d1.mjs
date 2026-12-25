// Runs the real worker against a real SQLite database, with a clock we can move.
import { DatabaseSync } from 'node:sqlite'; import fs from 'node:fs'; import http from 'node:http';
export let clock = { ms: 0 }; const RD = Date;
globalThis.Date = class extends RD { constructor(...a) { a.length ? super(...a) : super(RD.now() + clock.ms); } static now() { return RD.now() + clock.ms; } };
export function setTime(iso) { clock.ms = RD.parse(iso) - RD.now(); }
const store = new Map(); globalThis.caches = { default: { match: async k => store.has(k.url) ? new Response(store.get(k.url)) : undefined, put: async (k, r) => { store.set(k.url, await r.text()); } } };
export const clearLimits = () => store.clear();
const sq = new DatabaseSync(':memory:');
const st = (sql, args = []) => ({ bind: (...a) => st(sql, a.map(x => x === undefined ? null : typeof x === 'boolean' ? +x : x)),
  first: async c => { const r = sq.prepare(sql).get(...args); return r ? (c ? r[c] : r) : null; }, all: async () => ({ results: sq.prepare(sql).all(...args) }),
  run: async () => { const r = sq.prepare(sql).run(...args); return { meta: { changes: Number(r.changes) } }; } });
export const DB = { prepare: s => st(s), batch: async l => { for (const x of l) await x.run(); } };
export const env = { DEMAND: DB, ALLOWED_ORIGINS: '*', STATS_KEY: 'k' };
export async function worker(path = new URL('../alerts-worker.js', import.meta.url).pathname) { fs.copyFileSync(path, '/tmp/worker-under-test.mjs'); return (await import('/tmp/worker-under-test.mjs')).default; }
export function caller(w) { return async (p, body, ip = '1.1.1.1') => { const r = await w.fetch(new Request('https://x.dev' + p, body ? { method: 'POST', body: JSON.stringify(body), headers: { 'cf-connecting-ip': ip, origin: 'https://golfpriceai.com' } } : { headers: { origin: 'https://golfpriceai.com' } }), env, { waitUntil() {} }); return r.json(); }; }
export async function serve(port) { const w = await worker(); http.createServer(async (q, s) => { let b = ''; for await (const c of q) b += c; const r = await w.fetch(new Request('http://localhost:' + port + q.url, { method: q.method, headers: { ...q.headers, 'cf-connecting-ip': '9.9.9.9', origin: 'https://golfpriceai.com' }, ...(q.method === 'POST' ? { body: b } : {}) }), env, { waitUntil() {} }); const h = Object.fromEntries(r.headers); h['access-control-allow-origin'] = '*'; h['access-control-allow-headers'] = 'content-type'; s.writeHead(r.status, h); s.end(await r.text()); }).listen(port); }
