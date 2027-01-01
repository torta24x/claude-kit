// import.mjs writes an exported JSON back into agents/*.md. Run: node --test agents/__tests__
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseAgentFile, renderAgentFile, buildExport, importJson } from '../import.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const agentsDir = path.join(here, '..');
const mdFiles = fs.readdirSync(agentsDir).filter((f) => f.endsWith('.md')).sort();

test('IMP-T1 every real role file round-trips byte for byte', () => {
  assert.ok(mdFiles.length >= 12);
  for (const f of mdFiles) {
    const text = fs.readFileSync(path.join(agentsDir, f), 'utf8');
    assert.equal(renderAgentFile(parseAgentFile(text)), text, f);
  }
});

test('IMP-T2 import writes edited fields and body, leaves others alone', () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'imp-'));
  for (const f of mdFiles) fs.copyFileSync(path.join(agentsDir, f), path.join(tmp, f));
  const data = buildExport(agentsDir);
  const e = data.files.find((x) => x.file === 'chain-build.md');
  e.fields.model = 'opus';
  e.body = e.body + '\n- extra rule\n';
  const res = importJson(data, tmp);
  assert.deepEqual(res.written, ['chain-build.md']);
  const out = fs.readFileSync(path.join(tmp, 'chain-build.md'), 'utf8');
  assert.match(out, /^model: opus$/m);
  assert.match(out, /- extra rule\n$/);
  assert.equal(fs.readFileSync(path.join(tmp, 'chain-plan.md'), 'utf8'), fs.readFileSync(path.join(agentsDir, 'chain-plan.md'), 'utf8'));
});

test('IMP-T3 refuses path traversal and bad file names', () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'imp-'));
  const bad = { format: 'chain-agents', version: 1, files: [{ file: '../evil.md', fields: { name: 'x' }, body: 'x' }] };
  assert.throws(() => importJson(bad, tmp), /file name/);
  assert.equal(fs.existsSync(path.join(tmp, '..', 'evil.md')), false);
});

test('IMP-T4 refuses a wrong format and a file with no name field', () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'imp-'));
  assert.throws(() => importJson({ format: 'nope', files: [] }, tmp), /format/);
  assert.throws(() => importJson({ format: 'chain-agents', version: 1, files: [{ file: 'a.md', fields: {}, body: '' }] }, tmp), /name/);
});

test('IMP-T5 nothing is written when one entry is invalid', () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'imp-'));
  const data = { format: 'chain-agents', version: 1, files: [
    { file: 'ok.md', fields: { name: 'ok' }, body: 'b\n' },
    { file: 'bad name.md', fields: { name: 'x' }, body: 'b\n' } ] };
  assert.throws(() => importJson(data, tmp));
  assert.equal(fs.existsSync(path.join(tmp, 'ok.md')), false);
});
