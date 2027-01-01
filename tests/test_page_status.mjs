// Tests for artifact-page/page-status.mjs (PGA-T1h, T1i, T2h, T7h). Plain node, no browser. The helper runs as a child process.
// PAGE_STATUS_BIN replaces the helper path. Output: ok / NOT OK lines, exit 1 on any failure.
import { spawnSync } from 'node:child_process'; import { existsSync } from 'node:fs'; import { fileURLToPath } from 'node:url';
const BIN = process.env.PAGE_STATUS_BIN || fileURLToPath(new URL('../artifact-page/page-status.mjs', import.meta.url));
let bad = 0, count = 0; const ok = (w, is, more = '') => { count++; console.log(`${is ? 'ok ' : 'NOT OK'} ${w}${is ? '' : ' | ' + more}`); if (!is) bad++; };
const run = (...a) => { const r = spawnSync(process.execPath, [BIN, ...a], { encoding: 'utf8' }); let j = null; try { j = JSON.parse(r.stdout); } catch { /* not json */ } return { code: r.status, out: r.stdout, err: r.stderr, j }; };
const NOW = '2027-01-01T09:02:00Z'; const sameInstant = (s) => typeof s === 'string' && Date.parse(s) === Date.parse(NOW);
const refuses = (id, ...a) => { const r = run(...a); ok(`${id} refused: ${a.join(' ').slice(0, 60)}`, r.code === 2 && r.out === '' && r.err.trim().length > 0, JSON.stringify([r.code, r.out.slice(0, 40), r.err.slice(0, 80)])); };
ok('PGA-T1h the helper file exists', existsSync(BIN), BIN);

let r = run('set', 'Q3', 'done', '--round', '1', '--commit', 'abc1234', '--note', 'x', '--now', NOW);
const w = r.j?.writes?.[0];
ok('PGA-T1h set prints one write', r.code === 0 && r.j?.writes?.length === 1 && Array.isArray(r.j.deletes) && r.j.deletes.length === 0 && w?.path === 'status/Q3', JSON.stringify(r));
ok('PGA-T1h set doc shape', !!w && w.data.q === 'Q3' && w.data.state === 'done' && w.data.note === 'x' && w.data.commit === 'abc1234' && sameInstant(w.data.at) && Object.keys(w.data).sort().join() === 'at,commit,note,q,round,state', JSON.stringify(w));
ok('PGA-T1h round is a number', typeof w?.data?.round === 'number' && w.data.round === 1, JSON.stringify(w?.data));
r = run('set', 'Q3', ' Done ', '--round', '2', '--now', NOW); ok('PGA-T1h " Done " becomes done', r.code === 0 && r.j?.writes?.[0]?.data?.state === 'done' && r.j.writes[0].data.round === 2, JSON.stringify(r));
r = run('set', 'Q3', 'KEPT', '--round', '1', '--now', NOW); ok('PGA-T1h state upper case is lowered', r.j?.writes?.[0]?.data?.state === 'kept', JSON.stringify(r));
r = run('set', 'Q3', 'building', '--round', '1', '--note', 'n'.repeat(200), '--now', NOW); ok('PGA-T1h a note of 200 characters is accepted', r.code === 0 && r.j?.writes?.[0]?.data?.note.length === 200, JSON.stringify([r.code, r.err]));
refuses('PGA-T1h', 'set', 'Q3', 'done', '--now', NOW);
refuses('PGA-T1h', 'set', 'Q3', 'xyz', '--round', '1');
refuses('PGA-T1h', 'set', 'Q3', 'constructor', '--round', '1');
refuses('PGA-T1h', 'set', '1bad', 'done', '--round', '1');
refuses('PGA-T1h', 'set', 'a b', 'done', '--round', '1');
refuses('PGA-T1h', 'set', 'Q3', 'done', '--round', '1', '--note', 'n'.repeat(201));
refuses('PGA-T1h', 'set', 'Q3', 'done', '--round', 'abc');
refuses('PGA-T1h', 'frobnicate', '--round', '1');

r = run('ack', '--round', '1', '--by', 'sess', '--q', 'Q1,Q2', '--now', NOW);
const by = (p) => r.j?.writes?.find((x) => x.path === p)?.data;
ok('PGA-T2h ack writes meta/ack', r.code === 0 && by('meta/ack')?.kind === 'ack' && by('meta/ack').round === 1 && typeof by('meta/ack').round === 'number' && by('meta/ack').by === 'sess' && sameInstant(by('meta/ack').receivedAt), JSON.stringify(r.j));
ok('PGA-T2h ack writes received for each --q', ['Q1', 'Q2'].every((q) => by('status/' + q)?.state === 'received' && by('status/' + q).q === q && by('status/' + q).round === 1 && typeof by('status/' + q).round === 'number') && r.j.writes.length === 3, JSON.stringify(r.j));
r = run('ack', '--round', '1', '--by', 'sess', '--now', NOW); ok('PGA-T2h ack with no --q writes only meta/ack', r.code === 0 && r.j?.writes?.length === 1 && r.j.writes[0].path === 'meta/ack', JSON.stringify(r.j));
refuses('PGA-T2h', 'ack', '--by', 'sess', '--q', 'Q1');

r = run('done', '--round', '1', '--session', 's', '--ticket', 'KIT-1', '--now', NOW); const d = r.j?.writes?.[0];
ok('PGA-T7h done writes meta/done via chat', r.code === 0 && r.j.writes.length === 1 && d?.path === 'meta/done' && d.data.kind === 'done' && d.data.round === 1 && typeof d.data.round === 'number' && d.data.session === 's' && d.data.ticket === 'KIT-1' && d.data.via === 'chat' && sameInstant(d.data.at) && r.j.deletes.length === 0, JSON.stringify(r.j));
refuses('PGA-T7h', 'done', '--session', 's', '--ticket', 'KIT-1');
r = run('reopen'); ok('PGA-T7h reopen deletes meta/archived, writes nothing', r.code === 0 && Array.isArray(r.j?.writes) && r.j.writes.length === 0 && JSON.stringify(r.j.deletes) === '["meta/archived"]', JSON.stringify(r));
// PGA-T1i: --key=value form (split on the first "=" only); the old form is unchanged.
r = run('set', 'Q3', 'done', '--round=1', '--note=--force flag removed', `--now=${NOW}`); ok('PGA-T1i --key=value: exit 0, note exact', r.code === 0 && r.j?.writes?.[0]?.data?.note === '--force flag removed' && r.j.writes[0].data.round === 1 && sameInstant(r.j.writes[0].data.at), JSON.stringify([r.code, r.err, r.j]));
r = run('set', 'Q3', 'done', '--round=1', '--note=a=b=c', '--now', NOW); ok('PGA-T1i split on the first = only', r.code === 0 && r.j?.writes?.[0]?.data?.note === 'a=b=c', JSON.stringify([r.code, r.err, r.j]));
r = run('set', 'Q3', 'done', '--round', '1', '--commit=abc1234', '--now', NOW); ok('PGA-T1i mixed forms in one call', r.code === 0 && r.j?.writes?.[0]?.data?.round === 1 && r.j.writes[0].data.commit === 'abc1234', JSON.stringify([r.code, r.err, r.j]));
r = run('set', 'Q3', 'done', '--round', '1', '--note=', '--now', NOW); ok('PGA-T1i --note= gives an empty note', r.code === 0 && r.j?.writes?.[0]?.data?.note === '', JSON.stringify([r.code, r.err, r.j]));
refuses('PGA-T1i', 'set', 'Q3', 'done', '--round=', '--now', NOW);
r = run('set', 'Q3', 'done', '--round', '1', '--note', '--force', '--now', NOW); ok('PGA-T1i old form: --note "--force" refused, message names --note=', r.code === 2 && r.out === '' && r.err.includes('--note='), JSON.stringify([r.code, r.err]));
refuses('PGA-T1i', 'set', 'Q3', 'done', '--round', '1', '--note=' + 'n'.repeat(201));
console.log(bad ? `${bad} failed of ${count}` : `all ok (${count})`); process.exit(bad ? 1 : 0);
