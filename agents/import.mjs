#!/usr/bin/env node
// write an exported JSON (from the role-editor artifact page) back into agents/*.md.
// Usage: node import.mjs <export.json> [agentsDir]   then: bash ~/code/claude-kit/sync.sh
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const FORMAT = 'chain-agents';
const NAME_RE = /^[a-z0-9][a-z0-9-]*\.md$/;

export function parseAgentFile(text) {
  const m = /^---\n([\s\S]*?)\n---\n/.exec(text);
  if (!m) throw new Error('no frontmatter');
  const fields = {};
  for (const line of m[1].split('\n')) {
    const i = line.indexOf(':');
    if (i < 1) throw new Error('bad frontmatter line: ' + line);
    fields[line.slice(0, i).trim()] = line.slice(i + 1).trim();
  }
  return { fields, body: text.slice(m[0].length) };
}

export function renderAgentFile({ fields, body }) {
  const head = Object.entries(fields).map(([k, v]) => `${k}: ${String(v).replace(/\n/g, ' ')}`).join('\n');
  return `---\n${head}\n---\n${body}`;
}

export function buildExport(dir) {
  const files = fs.readdirSync(dir).filter((f) => NAME_RE.test(f)).sort().map((file) => ({
    file, ...parseAgentFile(fs.readFileSync(path.join(dir, file), 'utf8')),
  }));
  return { format: FORMAT, version: 1, files };
}

export function importJson(data, dir) {
  if (!data || data.format !== FORMAT || !Array.isArray(data.files)) throw new Error('wrong format');
  const plan = data.files.map((e) => {
    if (typeof e.file !== 'string' || !NAME_RE.test(e.file)) throw new Error('bad file name: ' + e.file);
    if (!e.fields || !String(e.fields.name || '').trim()) throw new Error('missing name in ' + e.file);
    if (typeof e.body !== 'string') throw new Error('missing body in ' + e.file);
    return [path.join(dir, e.file), e.file, renderAgentFile(e)];
  });
  const written = [];
  for (const [p, file, text] of plan) {
    if (fs.existsSync(p) && fs.readFileSync(p, 'utf8') === text) continue;
    fs.writeFileSync(p, text);
    written.push(file);
  }
  return { written };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const [src, dir = path.dirname(fileURLToPath(import.meta.url))] = process.argv.slice(2);
  if (!src) { console.error('Usage: node import.mjs <export.json> [agentsDir]'); process.exit(2); }
  const { written } = importJson(JSON.parse(fs.readFileSync(src, 'utf8')), dir);
  console.log(written.length ? 'Wrote: ' + written.join(', ') : 'No change.');
  if (written.length) console.log('Next: bash ~/code/claude-kit/sync.sh');
}
