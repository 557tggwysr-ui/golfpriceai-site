/* Golf Vs UFOs: Fourball Live. One small room per game, up to four players, who are only ever passed each other's
   messages. Nothing is kept: no names, scores or addresses are written anywhere, and a room vanishes when it's empty.
     GET  /new            { code }           a fresh room code
     GET  /r/<code>?k=&n=&w=   (WebSocket)   join: k = this phone's own random key (so it can come back), n = name, w = golfer
     GET  /ok             "ok"
   Phones send {t:'ping',c} (answered with the room's clock), {t:'start',...} (first player only: locks the door),
   {t:'open'} (first player only: back to the lobby) and {t:'b',m:[...]} (passed on to the others). */
const LETTERS = 'BCDFGHJKLMNPQRSTVWXZ', SEATS = 4, MAX = 4096, PER_SEC = 25, HELD = 60000;
const HOME = /^https:\/\/(www\.)?golfpriceai\.com$/;
const golfers = ['dave', 'phil', 'gaz', 'kev']; // never Steve: he turns up when he's needed

function allowed(req, env) { const o = req.headers.get('Origin') || ''; return HOME.test(o) || (env.DEV && /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(o)); }

export default {
  async fetch(req, env) {
    const url = new URL(req.url), o = req.headers.get('Origin') || '';
    if (url.pathname === '/ok') return new Response('ok');
    if (!allowed(req, env)) return new Response('Not from here', { status: 403 });
    if (url.pathname === '/new') {
      const b = crypto.getRandomValues(new Uint8Array(6));
      return Response.json({ code: [...b].map((x) => LETTERS[x % LETTERS.length]).join('') }, { headers: { 'Access-Control-Allow-Origin': o, 'Cache-Control': 'no-store' } });
    }
    const m = url.pathname.match(/^\/r\/([B-Z]{6})$/);
    if (!m) return new Response('Not found', { status: 404 });
    if (req.headers.get('Upgrade') !== 'websocket') return new Response('Expected a WebSocket', { status: 426 });
    return env.ROOMS.get(env.ROOMS.idFromName(m[1])).fetch(req);
  }
};

export class Room {
  constructor(ctx) { this.ctx = ctx; this.rate = new Map(); this.held = {}; } // held: seats kept for a phone that dropped out mid-game
  players() { return this.ctx.getWebSockets().filter((w) => w.readyState === 1).map((w) => [w, w.deserializeAttachment()]).filter((x) => x[1]).sort((a, b) => a[1].s - b[1].s); }
  roster() { return this.players().map(([, a]) => ({ s: a.s, n: a.n, w: a.w })); }
  tell(msg, not) { const t = JSON.stringify(msg); for (const [w] of this.players()) if (w !== not) { try { w.send(t); } catch (e) { /* gone */ } } }
  locked() { return this.players().some(([, a]) => a.lock); }

  async fetch(req) {
    const q = new URL(req.url).searchParams, key = (q.get('k') || '').slice(0, 24), now = Date.now();
    const name = (q.get('n') || '').replace(/[^\p{L}\p{N} '.-]/gu, '').trim().slice(0, 14), who = golfers.includes(q.get('w')) ? q.get('w') : 'dave';
    const [client, server] = Object.values(new WebSocketPair());
    const refuse = (why) => { server.accept(); server.send(JSON.stringify({ t: 'no', why })); server.close(4000, why); return new Response(null, { status: 101, webSocket: client }); };
    if (!/^[a-z0-9]{8,24}$/i.test(key)) return refuse('key');
    let mine = null;
    for (const [w, a] of this.players()) if (a.k === key) { mine = a; try { w.close(4001, 'same phone'); } catch (e) { /* gone */ } }
    for (const k in this.held) if (this.held[k].until < now) delete this.held[k];
    const back = mine || (this.held[key] && this.held[key].a) || null, others = this.players().filter(([, a]) => a.k !== key);
    if (!back && others.some(([, a]) => a.lock)) return refuse('started');
    const taken = new Set([...others.map(([, a]) => a.s), ...Object.keys(this.held).filter((k) => k !== key).map((k) => this.held[k].a.s)]);
    let seat = back ? back.s : [0, 1, 2, 3].find((i) => !taken.has(i));
    if (seat === undefined || others.length >= SEATS) return refuse('full');
    delete this.held[key];
    const lock = others.some(([, a]) => a.lock), a = { k: key, s: seat, n: name, w: who, lock };
    this.ctx.acceptWebSocket(server); server.serializeAttachment(a);
    server.send(JSON.stringify({ t: 'hi', s: seat, now, players: [...others.map(([, x]) => ({ s: x.s, n: x.n, w: x.w })), { s: seat, n: name, w: who }].sort((x, y) => x.s - y.s), playing: lock }));
    this.tell({ t: 'in', s: seat, n: name, w: who, back: !!back }, server);
    return new Response(null, { status: 101, webSocket: client });
  }

  webSocketMessage(ws, raw) {
    const a = ws.deserializeAttachment(), now = Date.now(); if (!a || typeof raw !== 'string' || raw.length > MAX) { ws.close(4002, 'bad'); return; }
    const r = this.rate.get(ws) || { t: now, n: 0 }; if (now - r.t > 2000) { r.t = now; r.n = 0; } r.n++; this.rate.set(ws, r); if (r.n > PER_SEC * 2) { ws.close(4003, 'too fast'); return; }
    let m; try { m = JSON.parse(raw); } catch (e) { return; }
    if (m.t === 'ping') { ws.send(JSON.stringify({ t: 'pong', c: m.c, now })); return; }
    if (m.t === 'b' && Array.isArray(m.m)) { this.tell({ t: 'b', s: a.s, m: m.m.slice(0, 60) }, ws); return; }
    const first = this.players()[0]; if (!first || first[0] !== ws) return; // only the first player runs the door
    if (m.t === 'start' || m.t === 'open') {
      for (const [w, x] of this.players()) w.serializeAttachment({ ...x, lock: m.t === 'start' }); this.held = {};
      this.tell(m.t === 'start' ? { t: 'start', mode: m.mode === 'race' ? 'race' : 'team', seed: m.seed >>> 0, at: Math.min(now + 15000, Math.max(now, +m.at || now)) } : { t: 'open' });
    }
  }
  webSocketClose(ws) { this.left(ws); try { ws.close(1000); } catch (e) { /* already shut */ } }
  webSocketError(ws) { this.left(ws); }
  left(ws) {
    const a = ws.deserializeAttachment(); this.rate.delete(ws); if (!a || a.gone) return; ws.serializeAttachment({ ...a, gone: 1 });
    if (this.players().some(([w, x]) => w !== ws && x.k === a.k)) return; // already back on a new line
    if (a.lock) this.held[a.k] = { a, until: Date.now() + HELD };
    this.tell({ t: 'out', s: a.s }, ws);
  }
}
