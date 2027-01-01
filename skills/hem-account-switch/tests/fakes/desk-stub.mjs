// desk stub: a tiny HTTP server on 127.0.0.1, port 0 (never 4780 or 4800, never the real store).
// It records every request ({ method, path, user, body, at }) and answers the few routes the skill reads/writes:
//   GET  /api/system/usage     -> opts.usage (the /api/system/usage view shape)
//   GET  /api/accounts/live    -> { verified, slot } with slot = current name of the fake cc-account state
//   GET  /api/board            -> { tickets }
//   GET  /api/tickets/T-n      -> the ticket (fields merged per key, as src/store.mjs does)
//   PATCH /api/tickets/T-n     -> merges body.fields; opts.failPatch = [keys] answers 500 for those keys
// Any other route: 404 (still recorded). opts.onRequest(call) runs before the answer (call-order tests).
import http from 'node:http';
import { readFileSync } from 'node:fs';

export async function startDeskStub(opts = {}) {
  const calls = [];
  const tickets = new Map((opts.tickets ?? []).map((t) => [t.key, structuredClone(t)]));
  const o = { ...opts };
  const server = http.createServer(async (req, res) => {
    let raw = ''; for await (const c of req) raw += c;
    let body = null; try { body = raw ? JSON.parse(raw) : null; } catch { body = raw; }
    const url = new URL(req.url, 'http://127.0.0.1');
    const call = { method: req.method, path: url.pathname, query: url.search, user: req.headers['x-desk-user'] ?? null, host: req.headers.host, body, at: Date.now() };
    calls.push(call);
    try { o.onRequest?.(call); } catch { /* a probe must not break the stub */ }
    const send = (code, obj) => { res.writeHead(code, { 'content-type': 'application/json' }); res.end(JSON.stringify(obj)); };
    if (o.down) { res.destroy(); return; }
    if (req.method === 'GET' && url.pathname === '/api/system/usage') return send(200, o.usage ?? { now: Date.now(), limitPct: 91, accounts: [] });
    if (req.method === 'GET' && url.pathname === '/api/accounts/live') {
      if (o.live) return send(200, o.live);
      let slot = null; try { slot = JSON.parse(readFileSync(o.accState, 'utf8')).current; } catch { /* none */ }
      return send(200, { verified: !!slot, slot, masked: 'o***@example.org', plan: 'max', problem: null });
    }
    if (req.method === 'GET' && url.pathname === '/api/board') return send(200, { tickets: [...tickets.values()] });
    const m = /^\/api\/tickets\/(KIT-\d+)$/.exec(url.pathname);
    if (m && tickets.has(m[1])) {
      const t = tickets.get(m[1]);
      if (req.method === 'GET') return send(200, t);
      if (req.method === 'PATCH') {
        if ((o.failPatch ?? []).includes(m[1])) return send(500, { error: 'stub_fail', message: 'refused by the stub' });
        t.fields = { ...(t.fields ?? {}), ...(body?.fields ?? {}) };
        for (const [k, v] of Object.entries(body ?? {})) if (k !== 'fields') t[k] = v;
        return send(200, t);
      }
    }
    return send(404, { error: 'not_found' });
  });
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  const { port } = server.address();
  return {
    url: `http://127.0.0.1:${port}`, port, calls, tickets, opts: o,
    set(patch) { Object.assign(o, patch); },
    close: () => new Promise((r) => { server.closeAllConnections?.(); server.close(() => r()); }),
  };
}
