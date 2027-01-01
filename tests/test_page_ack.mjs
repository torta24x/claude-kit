// Page status and close tests (PGA-T1..T9). Run: node test_page_ack.mjs   (kept in the kit tests folder).
// A stand-in plays the page host: a small db with collection().where().onSnapshot, a window.close stub, comments.
// window.__put(path, value) and window.__del(path) play the session that owns the page. No real page is touched.
// Without PLAYWRIGHT_DIR the test prints a skip line and exits 0. PAGES="name=path,name=path" replaces the pages; EXTRA_PAGES adds some.
// SHOTS=<folder> saves 1920 wide PNGs. T8 and T9d are guards: they pass before and after the build.
import { createRequire } from 'node:module'; import { homedir } from 'node:os'; import { mkdirSync, existsSync } from 'node:fs'; import { spawnSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
if (!process.env.PLAYWRIGHT_DIR) { console.log('skip page status tests: set PLAYWRIGHT_DIR to a folder that has @playwright/test'); process.exit(0); }
const { chromium } = createRequire(process.env.PLAYWRIGHT_DIR.replace(/\/?$/, '/'))('@playwright/test');
const KIT = fileURLToPath(new URL('..', import.meta.url)).replace(/\/$/, ''); const H = homedir();
const pairs = (s) => s.split(',').filter(Boolean).map((x) => { const i = x.indexOf('='); return [x.slice(0, i), x.slice(i + 1)]; });
const PAGES = pairs(process.env.PAGES ?? `kit-grill=${KIT}/grill-page/index.html,template=${KIT}/artifact-page/template.html`).concat(pairs(process.env.EXTRA_PAGES ?? ''));
const SHOTS = process.env.SHOTS; if (SHOTS) mkdirSync(SHOTS, { recursive: true });
let bad = 0, count = 0; const ok = (w, is, more = '') => { count++; console.log(`${is ? 'ok ' : 'NOT OK'} ${w}${is ? '' : ' | ' + more}`); if (!is) bad++; };
const br = await chromium.launch();
const stand = (mode) => {
  const L = (window.__log = { docs: {}, order: [], sets: [], closes: 0, comments: [] }); const store = {}; const subs = [];
  for (const [k, v] of Object.entries(mode.seed || {})) store[k] = JSON.parse(JSON.stringify(v));
  const snap = (s) => { const docs = Object.keys(store).filter((k) => k.startsWith(s.c + '/') && !k.slice(s.c.length + 1).includes('/') && store[k][s.f] === s.v).map((k) => { const d = { data: () => JSON.parse(JSON.stringify(store[k])) }; if (!mode.noId) d.id = k.slice(s.c.length + 1); return d; }); s.cb({ docs }); };
  const notify = () => subs.slice().forEach((s) => setTimeout(() => { if (subs.includes(s)) snap(s); }, 5));
  const db = {
    doc: (p) => ({ set: async (v) => { if (mode.dbFails) throw { code: 'forbidden' }; if (mode.archiveFails && p === 'meta/archived') throw { code: 'forbidden' }; store[p] = JSON.parse(JSON.stringify(v)); L.docs[p] = JSON.parse(JSON.stringify(v)); L.order.push(p); L.sets.push(p); notify(); }, get: async () => ({ exists: p in store, data: () => store[p] }) }),
    collection: (c) => ({ where: (f, op, v) => ({ onSnapshot: (cb) => { const s = { c, f, v, cb }; if (op !== '==') return () => {}; subs.push(s); setTimeout(() => { if (subs.includes(s)) snap(s); }, 5); return () => { const i = subs.indexOf(s); if (i >= 0) subs.splice(i, 1); }; } }) }),
  };
  const comments = { canSendToClaude: async () => mode.can, anchorFor: async (el) => ({ path: el.id, x: 1, y: 1 }), sendToClaude: async (t) => { L.comments.push(t); return { threadId: 't', commentId: 'c' }; } };
  window.claude = { use: async (n) => (n === 'db' ? db : n === 'comments' ? comments : null) };
  window.__put = (p, v) => { store[p] = JSON.parse(JSON.stringify(v)); notify(); }; window.__del = (p) => { delete store[p]; notify(); };
  window.close = () => { L.closes++; if (mode.closeThrows) throw new Error('close refused'); };
};
async function open(file, mode = {}, size = [1920, 1080]) { const ctx = await br.newContext({ viewport: { width: size[0], height: size[1] }, reducedMotion: 'reduce', timezoneId: 'Asia/Kolkata', locale: 'en-GB' }); const p = await ctx.newPage(); p.ctx = ctx; p.errs = []; p.on('pageerror', (e) => p.errs.push(e.message)); await p.addInitScript(stand, { can: 'available', ...mode }); await p.goto('file://' + file); await p.waitForTimeout(350); return p; }
const idsOf = async (file) => { const p = await open(file); const ids = await p.evaluate(() => [...document.querySelectorAll('.q')].map((q) => q.id)); await p.ctx.close(); return ids; };
const put = (p, path, v) => p.evaluate(([a, b]) => window.__put(a, b), [path, v]); const del = (p, path) => p.evaluate((a) => window.__del(a), path);
const AT = '2027-01-01T09:00:00Z';
const st = (q, state, more = {}) => ({ q, round: 1, state, note: '', commit: '', at: AT, ...more });
const ans = (q) => ({ q, round: 1, choice: 's', answered: true, at: AT, comment: '' });
const ack = { kind: 'ack', round: 1, receivedAt: '2027-01-01T09:02:00Z', by: 'sess' };
const mdone = { kind: 'done', at: AT, round: 1, session: 'sess', ticket: 'KIT-1' };
const settle = (p, ms = 200) => p.waitForTimeout(ms);
const untick = (p) => p.evaluate(() => { const o = document.getElementById('onlyOpen'); if (o && o.checked) { o.checked = false; o.dispatchEvent(new Event('change', { bubbles: true })); } });
const answerAll = async (p, ids) => { for (const id of ids) await put(p, 'answers/' + id, ans(id)); await untick(p); await settle(p); };
const chip = (p, id) => p.evaluate((id) => { const c = document.getElementById(id)?.querySelector('.stt'); if (!c) return { exists: false }; return { exists: true, hidden: c.hidden, state: c.dataset.state || '', ico: !!c.querySelector('svg.ico'), lbl: c.querySelector('.lbl')?.textContent || '', sha: c.querySelector('.sha')?.textContent || '', title: c.title }; }, id);
const cell = (p, id) => p.evaluate((id) => { const t = document.getElementById('decT'); if (!t) return null; const r = [...t.querySelectorAll('tbody tr')].find((x) => x.cells[0]?.textContent.trim() === id); const c = r?.querySelector('td.stc'); return c ? { text: c.textContent.trim(), img: !!c.querySelector('img'), nt: c.querySelector('.nt')?.textContent ?? null } : null; }, id);
const ackState = (p) => p.evaluate(() => { const a = document.getElementById('ack'); return a ? { exists: true, hidden: a.hidden, text: a.textContent.trim(), vis: a.offsetParent !== null } : { exists: false }; });
const closedState = (p) => p.evaluate(() => { const c = document.getElementById('closed'); if (!c) return { exists: false }; const h = c.querySelector('h1'); return { exists: true, hidden: c.hidden, vis: c.offsetParent !== null || getComputedStyle(c).display !== 'none', h1: h?.textContent.trim() ?? '', ticket: c.querySelector('#clTicket')?.textContent.trim() ?? null, count: c.querySelector('#clCount')?.textContent.trim() ?? null, date: c.querySelector('#clDate')?.textContent.trim() ?? null, bodyClosed: document.body.classList.contains('closed'), title: document.title }; });
const visibleInPage = (p) => p.evaluate(() => ({ cards: [...document.querySelectorAll('.q')].filter((q) => q.offsetParent !== null).length, done: document.getElementById('doneBtn')?.offsetParent !== null, btns: [...document.querySelectorAll('.bar button, .bar label')].filter((b) => b.offsetParent !== null).length }));
const waitFn = async (p, fn, arg, ms = 2000) => { try { await p.waitForFunction(fn, arg, { timeout: ms }); return true; } catch { return false; } };
const shot = async (p, name, suffix) => { if (SHOTS) await p.screenshot({ path: `${SHOTS}/${name}-${suffix}.png` }); };
const logOf = (p) => p.evaluate(() => window.__log);
const closeAll = async (p, ids, kept = false) => { for (const [i, id] of ids.entries()) await put(p, 'status/' + id, st(id, kept && i % 2 === 1 ? 'kept' : 'done', { commit: 'abc1234def' })); };
const lum = `const parse=(s)=>{const m=s.match(/rgba?\\(([^)]+)\\)/);if(!m)return null;const a=m[1].split(/[ ,\\/]+/).filter(Boolean).map(Number);return{r:a[0],g:a[1],b:a[2],a:a[3]??1};};
const blend=(f,b)=>({r:f.r*f.a+b.r*(1-f.a),g:f.g*f.a+b.g*(1-f.a),b:f.b*f.a+b.b*(1-f.a)});
const rl=(c)=>{const f=(v)=>{v/=255;return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4);};return 0.2126*f(c.r)+0.7152*f(c.g)+0.0722*f(c.b);};
const bgOf=(el)=>{const ls=[];for(let e=el;e;e=e.parentElement){const c=parse(getComputedStyle(e).backgroundColor);if(c&&c.a>0){ls.push(c);if(c.a>=1)break;}}let b={r:255,g:255,b:255};for(const l of ls.reverse())b=blend(l,b);return b;};
const ratio=(el)=>{const fg0=parse(getComputedStyle(el).color);if(!fg0)return 0;const bg=bgOf(el);const fg=blend(fg0,bg);const a=rl(fg),b=rl(bg);return (Math.max(a,b)+0.05)/(Math.min(a,b)+0.05);};`;
const contrast = (p, sel, theme) => p.evaluate(({ sel, theme, lum }) => { document.documentElement.dataset.theme = theme; const el = document.querySelector(sel); if (!el) return { found: false }; return { found: true, r: new Function('el', lum + 'return ratio(el);')(el) }; }, { sel, theme, lum });
const geometry = (p) => p.evaluate(() => { const b = document.getElementById('doneBtn').getBoundingClientRect(), bar = document.querySelector('.bar').getBoundingClientRect(), a = document.getElementById('ack')?.getBoundingClientRect(); const side = [...document.querySelector('.bar').querySelectorAll('button,label')].filter((x) => x.id !== 'doneBtn' && x.offsetParent).map((x) => x.getBoundingClientRect()).filter((x) => x.top < b.bottom && x.bottom > b.top); return { inBar: b.top >= bar.top - 1 && b.bottom <= bar.bottom + 1 && b.top >= 0 && b.top < 260, right: b.right <= innerWidth, last: side.every((x) => x.left < b.left), over: document.documentElement.scrollWidth - innerWidth, ackIn: !!a && a.width > 0 && a.left >= bar.left - 1 && a.right <= bar.right + 1 && a.top >= bar.top - 1 && a.bottom <= bar.bottom + 1 }; });
const LBL = { received: 'Received', building: 'Building', done: 'Done', kept: 'Kept' };

for (const [name, file] of PAGES) try {
  const N = `${name} `; const ids = await idsOf(file); const n = ids.length; const id0 = ids[0];
  ok(`${N}cards found`, n > 0, String(n));
  const run = async (tid, mode, fn, size) => { const p = await open(file, mode, size); try { await fn(p); } catch (e) { ok(`${N}${tid} ran`, false, e.message); } ok(`${N}${tid} no page error`, !p.errs.length, p.errs.join()); await p.ctx.close(); };

  await run('PGA-T1a', {}, async (p) => { await answerAll(p, ids); await put(p, 'status/' + id0, st(id0, 'done', { commit: 'abcdef1234567', note: 'built' })); await settle(p); const c = await chip(p, id0);
    ok(`${N}PGA-T1a chip on the card`, c.exists && !c.hidden && c.state === 'done' && c.ico && c.lbl === 'Done' && c.sha === 'abcdef1' && c.title === 'built', JSON.stringify(c));
    ok(`${N}PGA-T1a chip is seen`, c.exists && await p.locator(`#${id0} .stt`).isVisible(), JSON.stringify(c));
    if (n > 1) { await put(p, 'status/' + ids[1], st(ids[1], 'building')); await put(p, 'status/' + ids[n - 1], st(ids[n - 1], 'kept')); await settle(p); await shot(p, name, 'card-states'); } else await shot(p, name, 'card-states'); });

  await run('PGA-T1b', {}, async (p) => { await answerAll(p, ids); await put(p, 'status/' + id0, st(id0, 'done')); await settle(p); await put(p, 'status/' + id0, st(id0, 'building')); await settle(p);
    let c = await chip(p, id0); ok(`${N}PGA-T1b next write wins`, c.exists && !c.hidden && c.state === 'building' && c.lbl === 'Building', JSON.stringify(c));
    if (n > 1) { await put(p, 'status/' + ids[1], st(ids[1], 'done')); await settle(p); const a = await chip(p, id0), b = await chip(p, ids[1]); ok(`${N}PGA-T1b cards differ`, a.state === 'building' && b.state === 'done', JSON.stringify([a, b])); } });

  await run('PGA-T1c', {}, async (p) => { await answerAll(p, ids); await put(p, 'status/' + id0, st(id0, ' Done ')); await settle(p); let c = await chip(p, id0); ok(`${N}PGA-T1c " Done " is done`, c.exists && !c.hidden && c.state === 'done' && c.lbl === 'Done', JSON.stringify(c));
    for (const bad of ['constructor', 'xyz']) { await put(p, 'status/' + id0, st(id0, bad)); await settle(p); c = await chip(p, id0); ok(`${N}PGA-T1c "${bad}" shows no chip`, c.exists && (c.hidden || c.state === '') && !c.lbl, JSON.stringify(c)); } });

  await run('PGA-T1d', {}, async (p) => { await answerAll(p, ids); await put(p, 'status/' + id0, { ...st(id0, 'done'), round: '1' }); await settle(p); const c = await chip(p, id0); ok(`${N}PGA-T1d a string round shows no chip`, c.exists && c.hidden && !c.lbl, JSON.stringify(c)); });

  await run('PGA-T2a', {}, async (p) => { await put(p, 'meta/ack', ack); await put(p, 'status/' + id0, st(id0, 'done')); await settle(p); const a = await ackState(p);
    ok(`${N}PGA-T2a bar text`, a.exists && !a.hidden && a.vis && a.text === `Received 14:32, Done 1 of ${n}`, JSON.stringify(a)); await shot(p, name, 'bar'); });

  await run('PGA-T2b', {}, async (p) => { const a = await ackState(p); const bar = await p.evaluate(() => document.querySelector('.bar, .bin')?.textContent || '');
    ok(`${N}PGA-T2b hidden and empty`, a.exists && a.hidden && a.text === '' && !/Received/.test(bar), JSON.stringify(a)); });

  await run('PGA-T2c', { noId: true }, async (p) => { await put(p, 'meta/ack', ack); await put(p, 'status/' + id0, st(id0, 'done')); await settle(p); const a = await ackState(p);
    ok(`${N}PGA-T2c works with no doc id`, a.exists && a.text === `Received 14:32, Done 1 of ${n}`, JSON.stringify(a)); const c = await chip(p, id0); ok(`${N}PGA-T2c chip with no doc id`, c.state === 'done', JSON.stringify(c)); });

  await run('PGA-T3', {}, async (p) => { await answerAll(p, [id0]); await put(p, 'status/' + id0, st(id0, 'done', { note: 'live' }));
    const got = await waitFn(p, (id) => document.getElementById(id)?.querySelector('.stt')?.dataset.state === 'done' && /Done/.test(document.querySelector('#decT td.stc')?.textContent || '') && new RegExp('^Done 1 of').test(document.getElementById('ack')?.textContent.trim() || ''), id0);
    ok(`${N}PGA-T3 card, State cell and bar change in 2 s`, got, JSON.stringify([await chip(p, id0), await cell(p, id0), await ackState(p)]));
    await del(p, 'status/' + id0); const back = await waitFn(p, (id) => document.getElementById(id)?.querySelector('.stt')?.hidden === true && document.getElementById('ack')?.hidden === true && document.querySelector('#decT td.stc')?.textContent.trim() === '-', id0);
    ok(`${N}PGA-T3 delete reverts`, back, JSON.stringify([await chip(p, id0), await cell(p, id0), await ackState(p)])); });

  await run('PGA-T4a', {}, async (p) => { await answerAll(p, ids); const th = await p.evaluate(() => [...document.querySelectorAll('#decT thead th')].map((x) => x.textContent.trim())); ok(`${N}PGA-T4a five columns`, th.length === 5 && th[4] === 'State', JSON.stringify(th));
    for (const s of ['received', 'building', 'done', 'kept']) { await put(p, 'status/' + id0, st(id0, s, { note: 'note-' + s })); await settle(p); const c = await cell(p, id0); ok(`${N}PGA-T4a ${s}`, !!c && c.text.includes(LBL[s]) && c.nt === 'note-' + s, JSON.stringify(c)); }
    await shot(p, name, 'state-column'); });

  await run('PGA-T4b', {}, async (p) => { await answerAll(p, ids); let c = await cell(p, id0); ok(`${N}PGA-T4b no ack, no status: "-"`, !!c && c.text === '-', JSON.stringify(c)); await put(p, 'meta/ack', ack); await settle(p); c = await cell(p, id0); ok(`${N}PGA-T4b ack: Received`, !!c && c.text.includes('Received'), JSON.stringify(c)); });

  await run('PGA-T4c', {}, async (p) => { await answerAll(p, ids); await put(p, 'status/' + id0, st(id0, 'done', { note: '<img src=x onerror="window.__x=1">' })); await settle(p); const c = await cell(p, id0); const x = await p.evaluate(() => window.__x);
    ok(`${N}PGA-T4c note is text`, !!c && !c.img && c.text.includes('<img') && x === undefined, JSON.stringify([c, x])); });

  await run('PGA-T5', {}, async (p) => { const t0 = await p.evaluate(() => document.title); await closeAll(p, ids, true); await put(p, 'meta/done', mdone); await settle(p, 500); const c = await closedState(p), v = await visibleInPage(p);
    const k = ids.filter((_, i) => i % 2 === 1).length, d = n - k;
    ok(`${N}PGA-T5 closed screen`, c.exists && c.vis && !c.hidden && c.h1 === 'All done, closed' && c.bodyClosed && (c.ticket || '').includes(t0) && c.count === `${n} of ${n} closed: ${d} done, ${k} kept` && /^Closed \d{1,2} [A-Z][a-z]{2} \d{4}$/.test(c.date || ''), JSON.stringify([c, t0]));
    ok(`${N}PGA-T5 nothing else shows`, c.exists && v.cards === 0 && !v.done && v.btns === 0 && c.title === 'Closed: ' + t0, JSON.stringify([v, c.title]));
    await shot(p, name, 'closed'); });

  await run('PGA-T6a', {}, async (p) => { await closeAll(p, ids); await put(p, 'status/' + id0, st(id0, 'building')); await put(p, 'meta/done', mdone); await settle(p, 400); const c = await closedState(p);
    ok(`${N}PGA-T6a one building: page stays`, c.exists && !c.vis && !c.bodyClosed && !c.title.startsWith('Closed:'), JSON.stringify(c)); });

  await run('PGA-T6b', {}, async (p) => { await closeAll(p, ids); await settle(p, 400); let c = await closedState(p); ok(`${N}PGA-T6b no meta/done: page stays`, c.exists && !c.vis && !c.bodyClosed, JSON.stringify(c));
    await p.locator('#doneBtn').click(); const sh = await waitFn(p, () => document.body.classList.contains('closed'), null, 3000); c = await closedState(p); ok(`${N}PGA-T6b Done click closes`, sh && c.vis, JSON.stringify(c)); });

  await run('PGA-T6c', {}, async (p) => { const t0 = await p.evaluate(() => document.title); await closeAll(p, ids); await put(p, 'meta/done', mdone); await settle(p, 400); let c = await closedState(p); ok(`${N}PGA-T6c closed first`, c.exists && c.bodyClosed, JSON.stringify(c));
    await put(p, 'status/' + id0, st(id0, 'building')); await settle(p, 400); c = await closedState(p); ok(`${N}PGA-T6c page comes back`, c.exists && !c.bodyClosed && !c.vis && c.title === t0, JSON.stringify([c, t0])); });

  await run('PGA-T7a', {}, async (p) => { await closeAll(p, ids); await put(p, 'meta/done', mdone); await settle(p, 500); await put(p, 'status/' + id0, st(id0, 'done', { note: 'again' })); await settle(p, 400); const L = await logOf(p); const a = L.docs['meta/archived'] || {};
    ok(`${N}PGA-T7a one archive write, one close`, L.sets.filter((x) => x === 'meta/archived').length === 1 && L.closes === 1 && a.kind === 'archived' && !Number.isNaN(Date.parse(a.at)) && a.round === 1 && typeof a.session === 'string' && typeof a.ticket === 'string', JSON.stringify([L.sets, L.closes, a])); });

  const sd = Object.fromEntries(ids.map((id) => ['status/' + id, st(id, 'done')])); const arch = { kind: 'archived', at: '2027-01-01T10:00:00Z', round: 1, session: 'sess', ticket: 'KIT-1' };
  await run('PGA-T7b', { seed: { ...sd, 'meta/done': mdone, 'meta/archived': arch } }, async (p) => { await settle(p, 500); const L = await logOf(p), c = await closedState(p);
    ok(`${N}PGA-T7b second load: no write, one close`, L.sets.filter((x) => x === 'meta/archived').length === 0 && L.closes === 1 && c.bodyClosed && c.date === 'Closed 1 Jan 2027', JSON.stringify([L.sets, L.closes, c])); });

  for (const [w, m] of [['close throws', { closeThrows: true }], ['archive write refused', { archiveFails: true }]])
    await run('PGA-T7c ' + w, m, async (p) => { await closeAll(p, ids); await put(p, 'meta/done', mdone); await settle(p, 500); const c = await closedState(p), L = await logOf(p); ok(`${N}PGA-T7c ${w}: closed screen shown`, c.exists && c.bodyClosed && c.vis && L.closes === 1, JSON.stringify([c, L.closes])); });

  await run('PGA-T9a 1920', {}, async (p) => { await put(p, 'meta/ack', ack); for (const id of ids) await put(p, 'status/' + id, st(id, id === id0 ? 'done' : 'building')); await settle(p); const g = await geometry(p); ok(`${N}PGA-T9a at 1920`, g.inBar && g.right && g.over <= 0 && g.last && g.ackIn, JSON.stringify(g)); });
  await run('PGA-T9a 400', {}, async (p) => { await put(p, 'meta/ack', ack); for (const id of ids) await put(p, 'status/' + id, st(id, id === id0 ? 'done' : 'building')); await settle(p); const g = await geometry(p); ok(`${N}PGA-T9a at 400`, g.inBar && g.right && g.over <= 0 && g.ackIn, JSON.stringify(g)); await p.evaluate(() => scrollTo(0, 0)); await shot(p, name, 'bar-400'); }, [400, 850]);

  for (const [w, h] of [[1920, 1080], [400, 850]]) await run('PGA-T9b ' + w, {}, async (p) => { await closeAll(p, ids); await put(p, 'meta/done', mdone); await settle(p, 500); const g = await p.evaluate(() => { const h = document.querySelector('#closed h1'); if (!h) return null; const r = h.getBoundingClientRect(); return { off: Math.abs((r.left + r.right) / 2 - innerWidth / 2) / innerWidth, w: r.width }; });
    ok(`${N}PGA-T9b heading centred at ${w}`, !!g && g.w > 0 && g.off <= 0.02, JSON.stringify(g)); if (w === 400) await shot(p, name, 'closed-400'); }, [w, h]);

  await run('PGA-T9c', {}, async (p) => { await answerAll(p, ids); await put(p, 'meta/ack', ack); await put(p, 'status/' + id0, st(id0, 'building')); await settle(p);
    for (const th of ['light', 'dark']) for (const sel of [`#${id0} .stt .lbl`, '#ack']) { const c = await contrast(p, sel, th); ok(`${N}PGA-T9c ${th} ${sel} contrast`, c.found && c.r >= 4.5, JSON.stringify(c)); }
    await closeAll(p, ids); await put(p, 'meta/done', mdone); await settle(p, 400);
    for (const th of ['light', 'dark']) { const c = await contrast(p, '#closed h1', th); ok(`${N}PGA-T9c ${th} closed heading contrast`, c.found && c.r >= 4.5, JSON.stringify(c)); } });

  if (name === 'template') await run('PGA-T9d', {}, async (p) => { const has = await p.evaluate(() => { const m = document.querySelector('main'); if (!m || !document.getElementById('lb')) return false; const i = document.createElement('img'); i.alt = 'x'; i.width = 40; i.height = 40; i.src = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7'; m.prepend(i); return true; });
    if (!has) { console.log('skip PGA-T9d: this page has no gallery'); return; } await p.locator('main img').first().click(); await settle(p, 150); ok(`${N}PGA-T9d gallery still opens (guard)`, await p.evaluate(() => document.getElementById('lb').classList.contains('on'))); });
} catch (e) { ok(name, false, e.message); }

// T8 guard: the Done button test still passes, with the same pages
const doneTest = `${KIT}/tests/test_done_button.mjs`;
if (!existsSync(doneTest)) console.log('skip PGA-T8: no test_done_button.mjs next to this file'); else { const r = spawnSync('node', [doneTest], { env: { ...process.env, PAGES: PAGES.map(([a, b]) => `${a}=${b}`).join(',') }, encoding: 'utf8', timeout: 300000 }); ok('PGA-T8 the Done button test passes (guard)', r.status === 0, (r.stdout + r.stderr).split('\n').filter((l) => /NOT OK|failed|Error/.test(l)).slice(0, 4).join(' ; ')); }
await br.close(); console.log(bad ? `${bad} failed of ${count}` : `all ok (${count})`); process.exit(bad ? 1 : 0);
