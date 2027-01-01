// ACC-T9 [sev:high] A7: the skill and the desk run the same leaf code (F2a: "both call the same leaf").
// Proves: bin/limit-detect.mjs and bin/limit-process.mjs equal src/limit-detect.mjs and src/limit-process.mjs
// in the desk worktree named by LIMIT_DESK_WT (skips with a message when unset), after the leading // comment
// lines of both sides are dropped (the kit copy may carry a shorter header). Any body difference fails.
// The copies are made by the lead with cp; no writer edits them.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { SKILL_DIR } from './helpers.mjs';

const WT = process.env.LIMIT_DESK_WT;
const body = (p) => {
  const lines = readFileSync(p, 'utf8').split('\n');
  let i = 0;
  while (i < lines.length && lines[i].startsWith('//')) i++;
  return lines.slice(i).join('\n');
};

for (const name of ['limit-detect.mjs', 'limit-process.mjs']) {
  test(`ACC-T9 bin/${name} equals the desk src/${name}`, (t) => {
    if (!WT) { t.skip('LIMIT_DESK_WT unset: set it to the desk worktree (e.g. ~/code/dev-ai-desk)'); return; }
    const desk = join(WT, 'src', name);
    const skill = join(SKILL_DIR, 'bin', name);
    assert.ok(existsSync(desk), `desk file missing: ${desk}`);
    assert.ok(existsSync(skill), `skill copy missing: ${skill}`);
    assert.equal(body(skill), body(desk), `${name}: skill copy body differs from the desk file (lead: cp again)`);
  });
}
