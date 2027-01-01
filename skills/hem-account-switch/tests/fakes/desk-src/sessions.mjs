// fake of the desk src/sessions.mjs (LIMIT_DESK_SRC points here). Same exports the skill uses:
// openRestarter({ exec, ... }) -> { scan, restart } and realExec. restart() logs its options to FAKE_LOG
// ({ tool: 'restarter', opts }) and answers 'restarted' for each asked pane. It types nothing anywhere.
// When !o.dryRun and FAKE_TMUX_STATE is set, each asked pane gets the running screen of the fake tmux
// (FAKE_TMUX_AFTER_ENTER ?? 'Working (esc to interrupt)'), written back in place (same path, no new file).
import { appendFileSync, readFileSync, writeFileSync } from 'node:fs';

const log = (o) => { if (process.env.FAKE_LOG) appendFileSync(process.env.FAKE_LOG, JSON.stringify(o) + '\n'); };

export const BUSY = /esc to interrupt/i;

export function realExec(cmd, args) {
  log({ tool: 'realExec', cmd, args });
  return Promise.resolve({ code: 0, stdout: '', stderr: '' });
}

export function openRestarter(opts = {}) {
  log({ tool: 'openRestarter', keys: Object.keys(opts).sort() });
  return {
    async scan() { log({ tool: 'restarter-scan' }); return { panes: [] }; },
    async restart(o = {}) {
      log({ tool: 'restarter', opts: o });
      const panes = Array.isArray(o.panes) ? o.panes : [];
      const statePath = process.env.FAKE_TMUX_STATE;
      if (!o.dryRun && statePath && panes.length) {
        const state = JSON.parse(readFileSync(statePath, 'utf8'));
        const running = process.env.FAKE_TMUX_AFTER_ENTER ?? 'Working (esc to interrupt)';
        for (const s of state.sessions ?? []) for (const p of s.panes ?? []) if (panes.includes(p.id)) p.text = running;
        writeFileSync(statePath, JSON.stringify(state));
      }
      const sessions = panes.map((pane) => ({ pane, result: 'restarted' }));
      return { dryRun: !!o.dryRun, counts: { restarted: sessions.length, skipped_busy: 0, failed: 0 }, sessions };
    },
  };
}
